"""Numpy-vectorized heightmap raycaster.

How a frame is built
--------------------
1. Every screen column casts one ray.  All rays are marched *in lockstep* through
   the grid with DDA (one numpy operation per step for all columns).
2. Each step yields two vertical "spans" per column, filled from the bottom of the
   screen upwards (front-to-back): the visible top surface of the current cell and
   the wall face of the next cell when it is taller.  A per-column ``clip`` row
   tracks how much of the column is already covered.
3. Span lengths are turned into a per-pixel segment index with a single
   ``np.repeat``.  Texturing, sun shadows, ambient occlusion and fog are then
   computed for all pixels at once.
4. Sprites (billboards) are composited per pixel against the depth buffer, so a
   low wall hides only the bottom of an NPC standing behind it.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from .config import (BORDER_HEIGHT, FOG_START, MAX_DIST, MAX_STEPS, PLANE_LEN,
                     SHADOW_DARKEN, SUN_AZIMUTH, SUN_ELEVATION)
from .materials import M, VSCALE
from .textures import SKY_ELEV_BOTTOM, SKY_ELEV_TOP, SKY_HORIZON_FRAC


@dataclass
class Camera:
    x: float
    y: float
    z: float                 # eye height (absolute)
    yaw: float
    pitch: float = 0.0       # radians, positive looks up
    plane: float = PLANE_LEN
    roll: float = 0.0        # radians; applied by the game after rendering


class SpriteImage:
    """An RGB image plus opacity mask, indexed [u, v]."""

    def __init__(self, rgb: np.ndarray, mask: np.ndarray):
        self.rgb = np.ascontiguousarray(rgb, dtype=np.uint8)
        self.mask = np.ascontiguousarray(mask, dtype=bool)
        self.w, self.h = self.mask.shape
        self.aspect = self.w / self.h

    @classmethod
    def from_surface(cls, surface) -> "SpriteImage":
        import pygame
        rgb = pygame.surfarray.array3d(surface)
        try:
            alpha = pygame.surfarray.array_alpha(surface)
            mask = alpha > 127
        except (ValueError, pygame.error):
            mask = np.ones(rgb.shape[:2], bool)
        return cls(rgb, mask)

    def flipped(self) -> "SpriteImage":
        return SpriteImage(self.rgb[::-1], self.mask[::-1])


@dataclass
class SpriteInstance:
    x: float
    y: float
    z: float                  # bottom of the sprite (absolute)
    height: float             # world height of the sprite
    image: SpriteImage
    width: float | None = None    # world width (default: from the image aspect)
    shade: float = 1.0
    flash: float = 0.0            # 0..1 whiteness (hit flash)
    tint: tuple | None = None     # multiply colour
    blend: str = "normal"         # normal | add | shadow
    fullbright: bool = False      # ignore sun shadows (fire, magic)
    tag: object = None


@dataclass
class Decal:
    """A flat circle painted on top surfaces (shadows, fire, markers)."""
    x: float
    y: float
    r: float
    z: float                     # surface height it lies on
    color: tuple = (0, 0, 0)
    strength: float = 0.5
    mode: str = "darken"         # darken | add | ring


@dataclass
class _Frame:
    pass


class Renderer:
    def __init__(self, world, textures: np.ndarray, sky: np.ndarray, haze: np.ndarray,
                 width: int, height: int):
        self.world = world
        self.tex = textures
        self.tex_size = textures.shape[1]
        self.sky = sky
        self.haze = haze
        self.vscale = np.asarray(VSCALE, np.float32)
        self.max_dist = MAX_DIST
        self.fog_start = FOG_START
        self.max_steps = MAX_STEPS
        # face brightness by normal id (W, E, N, S) for sunlit / shadowed faces
        sx, sy = math.cos(SUN_AZIMUTH), math.sin(SUN_AZIMUTH)
        normals = [(-1, 0), (1, 0), (0, -1), (0, 1)]
        ce = math.cos(SUN_ELEVATION)
        self.face_lit = np.asarray([0.66 + 0.42 * max(0.0, (nx * sx + ny * sy)) * ce
                                    for nx, ny in normals], np.float32)
        self.face_dark = np.asarray([0.50 + 0.07 * (nx * sx + ny * sy) for nx, ny in normals],
                                    np.float32)
        self.ambient_tint = np.asarray((0.92, 0.95, 1.06), np.float32)  # bluish shadows
        self.set_resolution(width, height)

    # ------------------------------------------------------------- utilities
    def set_resolution(self, width: int, height: int) -> None:
        self.w, self.h = int(width), int(height)
        self.depth = np.full((self.w, self.h), np.inf, np.float32)
        self.frame = np.zeros((self.w, self.h, 3), np.uint8)
        self.is_top = np.zeros((self.w, self.h), bool)
        self.surf_h = np.zeros((self.w, self.h), np.float32)
        self.wx = np.zeros((self.w, self.h), np.float32)
        self.wy = np.zeros((self.w, self.h), np.float32)
        self.f = (self.w / 2) / PLANE_LEN
        self.horizon = self.h / 2

    def focal(self, cam: Camera) -> float:
        return (self.w / 2) / cam.plane

    def horizon_row(self, cam: Camera) -> float:
        return self.h / 2 + math.tan(max(-1.45, min(1.45, cam.pitch))) * self.focal(cam)

    def project(self, cam: Camera, x: float, y: float, z: float):
        """World point -> (screen x, screen y, depth) or None if behind the camera."""
        dx, dy = math.cos(cam.yaw), math.sin(cam.yaw)
        rx, ry = x - cam.x, y - cam.y
        depth = rx * dx + ry * dy
        if depth <= 0.05:
            return None
        lateral = -rx * dy + ry * dx
        f = self.focal(cam)
        sx = self.w / 2 + lateral / depth * f
        sy = self.horizon_row(cam) + (cam.z - z) * f / depth
        return sx, sy, depth

    def _ensure_padded(self) -> None:
        """Flat copies of the world arrays padded with border cliffs so that rays
        never need bounds checks."""
        wm = self.world
        key = (wm.version, wm.w, wm.h, id(wm.heights))
        if getattr(self, "_pad_key", None) == key:
            return
        P = int(self.max_dist) + 4
        Wp, Hp = wm.w + 2 * P, wm.h + 2 * P
        hp = np.full((Wp, Hp), BORDER_HEIGHT, np.float32)
        hp[P:P + wm.w, P:P + wm.h] = wm.heights
        fp = np.full((Wp, Hp), int(M.ROCK), np.int32)
        fp[P:P + wm.w, P:P + wm.h] = wm.face
        tp = np.full((Wp, Hp), int(M.ROCK), np.int32)
        tp[P:P + wm.w, P:P + wm.h] = wm.top
        self._P, self._stride = P, Hp
        self._hp, self._fp, self._tp = hp.ravel(), fp.ravel(), tp.ravel()
        self._pad_key = key

    def _shadow_lookup(self, x, y):
        sh = self.world.shadow
        if sh is None:
            return np.full(np.shape(x), -1e3, np.float32)
        res = self.world.shadow_res
        sx = np.clip((x * res).astype(np.int32), 0, sh.shape[0] - 1)
        sy = np.clip((y * res).astype(np.int32), 0, sh.shape[1] - 1)
        return sh[sx, sy]

    # ------------------------------------------------------------------ main
    def render(self, cam: Camera, sprites, t: float, decals=()) -> np.ndarray:
        W, H = self.w, self.h
        wm = self.world
        self._ensure_padded()
        P, stride = self._P, self._stride
        hp, fp, tp = self._hp, self._fp, self._tp
        f = self.focal(cam)
        horizon = self.horizon_row(cam)
        eye = float(cam.z)
        # keep the camera inside the padded area
        px = min(max(float(cam.x), -P + 2.0), wm.w + P - 2.0)
        py = min(max(float(cam.y), -P + 2.0), wm.h + P - 2.0)
        dirx, diry = math.cos(cam.yaw), math.sin(cam.yaw)
        planex, planey = -diry * cam.plane, dirx * cam.plane

        camx = (2.0 * (np.arange(W, dtype=np.float32) + 0.5) / W - 1.0)
        rdx = (dirx + planex * camx).astype(np.float32)
        rdy = (diry + planey * camx).astype(np.float32)

        mx0, my0 = int(math.floor(px)), int(math.floor(py))
        with np.errstate(divide="ignore"):
            ddx = np.where(rdx == 0, 1e30, np.abs(1.0 / rdx)).astype(np.float32)
            ddy = np.where(rdy == 0, 1e30, np.abs(1.0 / rdy)).astype(np.float32)
        negx, negy = rdx < 0, rdy < 0
        sdx = np.where(negx, (px - mx0) * ddx, (mx0 + 1.0 - px) * ddx).astype(np.float32)
        sdy = np.where(negy, (py - my0) * ddy, (my0 + 1.0 - py) * ddy).astype(np.float32)
        step_ix = np.where(negx, -stride, stride).astype(np.int64)
        step_iy = np.where(negy, -1, 1).astype(np.int64)

        idx = np.full(W, (mx0 + P) * stride + (my0 + P), np.int64)
        cur_h = hp[idx]
        clip = np.full(W, float(H), np.float32)
        done = np.zeros(W, bool)
        K = self.max_steps
        CLIP = np.empty((2 * K, W), np.float32)
        PREV = np.empty((K, W), np.int64)
        NEXT = np.empty((K, W), np.int64)
        CURH = np.empty((K, W), np.float32)
        NH = np.empty((K, W), np.float32)
        D = np.empty((K, W), np.float32)
        SIDE = np.empty((K, W), bool)
        max_dist = self.max_dist
        n = 0
        for k in range(K):
            d = np.minimum(sdx, sdy)
            inv = f / np.maximum(d, 1e-4)
            # top surface of the current cell (visible from above)
            cand = np.maximum(np.ceil((eye - cur_h) * inv + (horizon - 0.5)), 0.0)
            ok = (cur_h < eye) & ~done
            clip = np.where(ok, np.minimum(clip, cand), clip)
            CLIP[2 * k] = clip
            PREV[k] = idx
            CURH[k] = cur_h
            # step into the next cell
            side = sdx < sdy
            idx = idx + np.where(side, step_ix, step_iy)
            np.add(sdx, ddx, out=sdx, where=side)
            np.add(sdy, ddy, out=sdy, where=~side)
            nh = hp[idx]
            # wall face of the next cell where it rises above the current one
            cand = np.maximum(np.ceil((eye - nh) * inv + (horizon - 0.5)), 0.0)
            ok = (nh > cur_h) & ~done
            clip = np.where(ok, np.minimum(clip, cand), clip)
            CLIP[2 * k + 1] = clip
            NEXT[k] = idx
            NH[k] = nh
            D[k] = d
            SIDE[k] = side
            cur_h = nh
            n = k + 1
            done |= (clip <= 0) | (d > max_dist)
            if (k & 3) == 3 and done.all():
                break

        # ------------------------------------------------ per-segment params
        CLIP, PREV, NEXT, CURH, NH, D, SIDE = (CLIP[:2 * n], PREV[:n], NEXT[:n], CURH[:n],
                                               NH[:n], D[:n], SIDE[:n])
        hitx = px + rdx[None, :] * D
        hity = py + rdy[None, :] * D
        u = np.where(SIDE, hity, hitx)
        u -= np.floor(u)
        sgnx = np.where(negx, -1.0, 1.0)[None, :]
        sgny = np.where(negy, -1.0, 1.0)[None, :]
        # normal ids: 0 = faces west (-x), 1 = east, 2 = north (-y), 3 = south
        nid = np.where(SIDE, np.where(negx, 1, 0)[None, :], np.where(negy, 3, 2)[None, :])
        sh_face = self._shadow_lookup(hitx - np.where(SIDE, sgnx * 0.06, 0.0),
                                      hity - np.where(SIDE, 0.0, sgny * 0.06))
        S = 2 * n + 1
        params = np.zeros((S, W, 7), np.float32)
        top_rows = params[0:2 * n:2]
        face_rows = params[1:2 * n:2]
        top_rows[..., 0] = CURH
        top_rows[..., 1] = tp[PREV]
        face_rows[..., 0] = NH
        face_rows[..., 1] = fp[NEXT]
        face_rows[..., 2] = D
        face_rows[..., 3] = u
        face_rows[..., 4] = nid
        face_rows[..., 5] = CURH
        face_rows[..., 6] = sh_face
        top_rows[..., 6] = -1e3

        # ------------------------------------------------ spans -> pixel segments
        before = np.vstack([np.full((1, W), H, np.float32), CLIP[:-1]])
        lengths = np.vstack([before - CLIP, CLIP[-1:]]).astype(np.int64)   # (S, W)
        ids = np.arange(W * S, dtype=np.int64).reshape(W, S)
        flat = np.repeat(ids.ravel(), lengths.T.ravel())
        pix = flat.reshape(W, H)[:, ::-1]               # row 0 = top of screen
        seg = pix % S
        col = pix // S
        pp = params.reshape(S * W, 7)[seg * W + col]    # (W, H, 7)
        p_h = pp[..., 0]
        p_mat = pp[..., 1].astype(np.int32)
        p_d = pp[..., 2]
        p_u = pp[..., 3]
        p_n = pp[..., 4].astype(np.int32)
        p_base = pp[..., 5]
        p_sh = pp[..., 6]

        is_sky = seg == (S - 1)
        is_face = ((seg & 1) == 1) & ~is_sky
        is_top = ~is_face & ~is_sky

        rows = (np.arange(H, dtype=np.float32) + 0.5)[None, :]
        dy = rows - np.float32(horizon)                  # (1, H)
        T = self.tex_size
        tmask = T - 1

        # ---- top surfaces: floor-cast each pixel back to the world
        with np.errstate(divide="ignore", invalid="ignore"):
            dist_top = (eye - p_h) * (np.float32(f) / dy)
        dist_top = np.where(is_top & (dist_top > 0), dist_top, np.float32(0.0))
        wx = rdx[:, None] * dist_top + np.float32(px)
        wy = rdy[:, None] * dist_top + np.float32(py)
        ax, ay = wx, wy
        water = p_mat == int(M.WATER)
        lava = p_mat == int(M.LAVA)
        any_water, any_lava = water.any(), lava.any()
        if any_water or any_lava:
            ax = wx + np.where(water, t * 0.13 + 0.05 * np.sin(t * 1.3 + wy * 1.7), 0.0) \
                + np.where(lava, t * 0.04, 0.0)
            ay = wy + np.where(water, 0.04 * np.sin(t * 1.1 + wx * 2.1), 0.0) \
                + np.where(lava, 0.03 * np.sin(t * 0.7 + wx), 0.0)
        tu = (ax * T).astype(np.int32) & tmask
        tv = (ay * T).astype(np.int32) & tmask

        # ---- wall faces
        z = eye - dy * p_d * np.float32(1.0 / f)
        vs = self.vscale[p_mat]
        fu = (p_u * T).astype(np.int32) & tmask
        fv = (((-z / vs) % 1.0) * T).astype(np.int32) & tmask

        u_idx = np.where(is_face, fu, tu)
        v_idx = np.where(is_face, fv, tv)
        tex_flat = self.tex.reshape(-1, 3)
        color = tex_flat[(p_mat * T + u_idx) * T + v_idx].astype(np.float32)

        # ---- lighting
        sh_top = self._shadow_lookup(wx, wy)
        lit_top = p_h >= sh_top - 0.04
        lit_face = z >= p_sh - 0.04
        face_light = np.where(lit_face, self.face_lit[p_n], self.face_dark[p_n])
        face_light *= 0.72 + 0.28 * np.clip((z - p_base) * (1 / 0.6), 0.0, 1.0)
        light = np.where(is_face, face_light, np.where(lit_top, np.float32(1.0), np.float32(SHADOW_DARKEN)))
        if any_lava:
            light = np.where(lava & is_top, 1.25 + 0.15 * np.sin(t * 3.0 + wx * 2.0), light)
            light = np.where(lava & is_face, np.maximum(light, 1.0), light)
        glass = (p_mat == int(M.STAINED_GLASS)) & is_face
        light = np.where(glass, np.maximum(light, 0.95), light).astype(np.float32)
        shadowed = np.where(is_face, ~lit_face, ~lit_top & is_top)

        # ---- depth buffer
        depth = np.where(is_face, p_d, np.where(is_top, dist_top, np.float32(np.inf)))
        depth = np.where(depth <= 0, np.float32(1e-3), depth).astype(np.float32)

        # ---- decals on top surfaces
        for dcl in decals:
            self._apply_decal(dcl, color, is_top, p_h, wx, wy, depth)

        # ---- fog toward the haze gradient (depends on the row only)
        sky_w, sky_h = self.sky.shape[0], self.sky.shape[1]
        elev = np.arctan(-(rows[0] - horizon) / f)
        hz = sky_h * SKY_HORIZON_FRAC
        srow = np.where(elev >= 0, hz - elev / SKY_ELEV_TOP * hz,
                        hz + elev / SKY_ELEV_BOTTOM * (sky_h - hz))
        srow = np.clip(srow.astype(np.int32), 0, sky_h - 1)
        haze_row = self.haze[0, srow].astype(np.float32)          # (H, 3)
        fog = np.clip((depth - self.fog_start) * (1.0 / (self.max_dist - self.fog_start)), 0.0, 1.0)
        fog = fog * fog * (3 - 2 * fog)
        color *= (light * (1.0 - fog))[..., None]
        if shadowed.any():
            color[..., 0] *= np.where(shadowed, np.float32(0.92), np.float32(1.0))
            color[..., 2] *= np.where(shadowed, np.float32(1.07), np.float32(1.0))
        color += haze_row[None, :, :] * fog[..., None]

        # ---- sky pixels
        if is_sky.any():
            az = cam.yaw + np.arctan(camx * cam.plane)
            scol = ((az / (2 * math.pi)) % 1.0 * sky_w).astype(np.int32) % sky_w
            xs, ys = np.nonzero(is_sky)
            color[xs, ys] = self.sky[scol[xs], srow[ys]]

        self.depth = depth
        self.is_top = is_top
        self.surf_h = p_h
        self.wx, self.wy = wx, wy
        self.haze_px = np.broadcast_to(haze_row[None, :, :], (W, H, 3))
        self._cam = cam
        self._horizon = horizon
        self._f = f

        if sprites:
            self._draw_sprites(color, cam, sprites)
        np.minimum(color, 255.0, out=color)
        np.maximum(color, 0.0, out=color)
        self.frame = color.astype(np.uint8)
        return self.frame

    # ------------------------------------------------------------- decals
    def _apply_decal(self, d: Decal, color, is_top, p_h, wx, wy, depth):
        dd = (wx - d.x) ** 2 + (wy - d.y) ** 2
        m = is_top & (dd < d.r * d.r) & (np.abs(p_h - d.z) < 0.35)
        if not m.any():
            return
        k = d.strength
        if d.mode == "darken":
            fall = np.clip(1.0 - np.sqrt(dd[m]) / d.r, 0, 1) * 1.6
            color[m] *= (1 - k * np.clip(fall, 0, 1))[:, None]
        elif d.mode == "ring":
            ring = np.abs(np.sqrt(dd[m]) - d.r * 0.8) < d.r * 0.18
            c = color[m]
            c[ring] = c[ring] * (1 - k) + np.asarray(d.color, np.float32) * k
            color[m] = c
        else:  # add
            fall = np.clip(1.0 - np.sqrt(dd[m]) / d.r, 0, 1)
            color[m] += np.asarray(d.color, np.float32) * (k * fall)[:, None]

    # ------------------------------------------------------------- sprites
    def _draw_sprites(self, out, cam: Camera, sprites) -> None:
        W, H = self.w, self.h
        f = self._f
        horizon = self._horizon
        dirx, diry = math.cos(cam.yaw), math.sin(cam.yaw)
        items = []
        for s in sprites:
            rx, ry = s.x - cam.x, s.y - cam.y
            depth = rx * dirx + ry * diry
            if depth < 0.2 or depth > self.max_dist:
                continue
            items.append((depth, rx, ry, s))
        items.sort(key=lambda it: -it[0])             # far to near
        for depth, rx, ry, s in items:
            lateral = -rx * diry + ry * dirx
            img = s.image
            sh = s.height * f / depth
            sw = (s.width if s.width is not None else s.height * img.aspect) * f / depth
            cx = W / 2 + lateral / depth * f
            top = horizon + (cam.z - (s.z + s.height)) * f / depth
            left = cx - sw / 2
            x0 = max(0, int(math.ceil(left - 0.5)))
            x1 = min(W, int(math.ceil(left + sw - 0.5)))
            y0 = max(0, int(math.ceil(top - 0.5)))
            y1 = min(H, int(math.ceil(top + sh - 0.5)))
            if x0 >= x1 or y0 >= y1:
                continue
            tx = ((np.arange(x0, x1) + 0.5 - left) / sw * img.w).astype(np.int32)
            ty = ((np.arange(y0, y1) + 0.5 - top) / sh * img.h).astype(np.int32)
            np.clip(tx, 0, img.w - 1, out=tx)
            np.clip(ty, 0, img.h - 1, out=ty)
            zbuf = self.depth[x0:x1, y0:y1]
            mask = img.mask[np.ix_(tx, ty)] & (depth < zbuf)
            if not mask.any():
                continue
            region = out[x0:x1, y0:y1]
            if s.blend == "shadow":
                region[mask] *= (1.0 - 0.45 * s.shade)
                continue
            c = img.rgb[np.ix_(tx, ty)][mask].astype(np.float32)
            shade = s.shade
            if not s.fullbright and self.world.shadow is not None:
                if s.z + s.height * 0.6 < self.world.shadow_height(s.x, s.y):
                    shade *= SHADOW_DARKEN + 0.1
            c *= shade
            if s.tint is not None:
                c *= np.asarray(s.tint, np.float32) / 255.0
            if s.flash > 0:
                c = c * (1 - s.flash) + 255.0 * s.flash
            fog = min(1.0, max(0.0, (depth - self.fog_start) / (self.max_dist - self.fog_start)))
            fog = fog * fog * (3 - 2 * fog)
            if s.blend == "add":
                region[mask] += c * (1 - fog)
                continue
            if fog > 0:
                c = c * (1 - fog) + self.haze_px[x0:x1, y0:y1][mask] * fog
            region[mask] = c
            zbuf[mask] = depth

    # ------------------------------------------------------------- particles
    def draw_particles(self, frame: np.ndarray, cam: Camera, pts: np.ndarray,
                       colors: np.ndarray, sizes: np.ndarray) -> None:
        """Splat particles (N,3 world positions) as small squares with a depth test.

        ``frame`` is the uint8 frame returned by :meth:`render` (modified in place).
        ``sizes`` are world radii.
        """
        if len(pts) == 0:
            return
        W, H = self.w, self.h
        f = self.focal(cam)
        horizon = self.horizon_row(cam)
        dirx, diry = math.cos(cam.yaw), math.sin(cam.yaw)
        rx = pts[:, 0] - cam.x
        ry = pts[:, 1] - cam.y
        depth = rx * dirx + ry * diry
        ok = depth > 0.2
        if not ok.any():
            return
        rx, ry, depth = rx[ok], ry[ok], depth[ok]
        pz = pts[ok, 2]
        cols = colors[ok]
        sz = sizes[ok]
        lateral = -rx * diry + ry * dirx
        sx = W / 2 + lateral / depth * f
        sy = horizon + (cam.z - pz) * f / depth
        rad = np.clip(sz * f / depth, 0.5, 6.0)
        r_int = np.maximum(1, np.round(rad)).astype(np.int32)
        for r in np.unique(r_int):
            sel = r_int == r
            offs = np.arange(-(r // 2), r - r // 2)
            ox, oy = np.meshgrid(offs, offs, indexing="ij")
            X = (sx[sel][:, None].astype(np.int32) + ox.ravel()[None, :])
            Y = (sy[sel][:, None].astype(np.int32) + oy.ravel()[None, :])
            D = np.repeat(depth[sel][:, None], X.shape[1], axis=1)
            C = np.repeat(cols[sel][:, None, :], X.shape[1], axis=1)
            inside = (X >= 0) & (X < W) & (Y >= 0) & (Y < H)
            X, Y, D, C = X[inside], Y[inside], D[inside], C[inside]
            vis = D < self.depth[X, Y]
            frame[X[vis], Y[vis]] = C[vis]
