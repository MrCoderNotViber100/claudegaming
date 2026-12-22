"""Numpy-vectorized raycaster with a true perspective camera.

How a frame is built
--------------------
1. Rays are cast over a table of (azimuth, elevation) cells covering the view.  Every
   azimuth is one ray, marched *in lockstep* with all others through the grid with DDA
   (one numpy operation per step for all rays).
2. Each step yields vertical "spans": floors and rising walls cover a ray's elevations
   from the bottom up, ceilings and lintels from the top down.  Hollow cells (rooms)
   are solid to a ray outdoors; the doorways and windows it meets are filled in by a
   second march through the opening.
3. The table says which surface each screen pixel sees.  The pixel's own ray, from a
   pinhole camera tilted by the pitch, is then intersected exactly with that surface.
   Because the camera really tilts (instead of the picture sliding up and down), nothing
   stretches when looking up or down.
4. Texturing, sun shadows, ambient occlusion and fog are computed for all pixels at
   once, and sprites (upright billboards) are composited against the depth buffer.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace

import numpy as np

from .config import (FOG_START, MAX_DIST, MAX_STEPS, PLANE_LEN,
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
class ScreenSprite:
    """A picture already drawn for this camera, with a depth for every pixel."""
    x: float                  # world position (for sorting, shade and fog)
    y: float
    z: float
    x0: int                   # where it goes on the screen
    y0: int
    rgb: np.ndarray           # (w, h, 3) uint8
    mask: np.ndarray          # (w, h) bool
    depth: np.ndarray         # (w, h) distance along the camera axis
    flash: float = 0.0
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
        self.face_in = np.asarray((0.94, 0.88, 1.0, 0.92), np.float32)  # indoor walls by normal
        self._nx = np.asarray((-0.13, 0.13, 0.0, 0.0), np.float32)
        self._ny = np.asarray((0.0, 0.0, -0.13, 0.13), np.float32)
        self.portal_dist = 34.0          # doors and windows further away look closed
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
        self._view_key = None
        self._view_data = None

    def focal(self, cam: Camera) -> float:
        return (self.w / 2) / cam.plane

    def project(self, cam: Camera, x: float, y: float, z: float):
        """World point -> (screen x, screen y, depth) or None if behind the camera."""
        cy, sy = math.cos(cam.yaw), math.sin(cam.yaw)
        cp, sp = math.cos(cam.pitch), math.sin(cam.pitch)
        rx, ry, rz = x - cam.x, y - cam.y, z - cam.z
        ahead = rx * cy + ry * sy
        depth = ahead * cp + rz * sp
        if depth <= 0.05:
            return None
        lateral = -rx * sy + ry * cy
        k = self.focal(cam) / depth
        return self.w / 2 + lateral * k, self.h / 2 - (rz * cp - ahead * sp) * k, depth

    def _ensure_padded(self) -> None:
        """Flat copies of the world arrays padded with border cliffs so that rays
        never need bounds checks."""
        wm = self.world
        key = (wm.version, wm.w, wm.h, id(wm.heights))
        if getattr(self, "_pad_key", None) == key:
            return
        P = int(self.max_dist) + 4
        Hp = wm.h + 2 * P
        # replicate the map edge outwards so mountain ridges keep their silhouette
        hp = np.pad(wm.heights.astype(np.float32), P, mode="edge")
        fp = np.pad(wm.face.astype(np.int32), P, mode="edge")
        tp = np.pad(wm.top.astype(np.int32), P, mode="edge")
        self._P, self._stride = P, Hp
        self._hp, self._fp, self._tp = hp.ravel(), fp.ravel(), tp.ravel()
        self._any_hollow = bool(wm.hollow.any())
        self._hol = np.pad(wm.hollow, P).ravel()
        self._flo, self._cei = np.pad(wm.floor, P).ravel(), np.pad(wm.ceil, P).ravel()
        self._flm, self._cem, self._inn, self._shut = (
            np.pad(a.astype(np.int32), P).ravel() for a in (wm.floor_mat, wm.ceil_mat, wm.inner, wm.shut))
        self._pad_key = key

    def _shadow_lookup(self, x, y):
        sh = self.world.shadow
        if sh is None:
            return np.full(np.shape(x), -1e3, np.float32)
        res = self.world.shadow_res
        sx = np.clip((x * res).astype(np.int32), 0, sh.shape[0] - 1)
        sy = np.clip((y * res).astype(np.int32), 0, sh.shape[1] - 1)
        return sh.ravel().take(sx.astype(np.intp) * sh.shape[1] + sy)

    # ------------------------------------------------------------------ main
    def _view(self, cam: Camera):
        """Per-pixel viewing directions for a pitch and field of view (cached).

        A pixel's ray is ``forward + sx * right + sy * up`` with the camera tilted by
        the pitch, i.e. a real pinhole camera.  Relative to the yaw direction it runs
        ``ahead`` metres forward, ``lat`` metres sideways and ``rise`` metres up per unit
        of depth.  Its azimuth and elevation pick a cell of the visibility table.
        """
        W, H = self.w, self.h
        f = self.focal(cam)
        key = (cam.pitch, cam.plane, W, H)
        if self._view_key == key:
            return self._view_data
        sp, cp = math.sin(cam.pitch), math.cos(cam.pitch)
        lat = ((np.arange(W, dtype=np.float32) + 0.5) - W / 2) * np.float32(1 / f)
        sy = (H / 2 - (np.arange(H, dtype=np.float32) + 0.5)) * np.float32(1 / f)
        ahead = np.float32(cp) - sy * np.float32(sp)
        rise = np.float32(sp) + sy * np.float32(cp)
        flat_len = np.sqrt((lat * lat)[:, None] + (ahead * ahead)[None, :])
        np.maximum(flat_len, 1e-5, out=flat_len)
        elev = np.arctan(rise[None, :] / flat_len)
        # the picture is left/right symmetric: work out one half of the azimuths
        half = lat[W // 2:]
        az_r = np.arctan2(half[:, None], ahead[None, :])
        az = np.concatenate([-az_r[::-1][:W // 2], az_r]) if W % 2 == 0 else \
            np.arctan2(lat[:, None], ahead[None, :])
        az_max = min(math.pi, float(np.abs(az).max()) + 1e-3)
        cols = int(min(2.25 * W, math.ceil(2 * az_max * f / 0.72)))
        hi, lo = float(elev.max()) + 1e-3, float(elev.min()) - 1e-3
        rows = int(math.ceil((hi - lo) * f / 0.6))
        rk = rows / (hi - lo)                                  # table rows per radian
        ci = ((az + np.float32(az_max)) * np.float32(cols / (2 * az_max))).astype(np.int32)
        ri = ((np.float32(hi) - elev) * np.float32(rk)).astype(np.int32)
        np.clip(ci, 0, cols - 1, out=ci)
        np.clip(ri, 0, rows - 1, out=ri)
        # the sky panorama (and the haze that fog fades into) by elevation
        sky_h = self.sky.shape[1]
        hz = sky_h * SKY_HORIZON_FRAC
        srow = np.where(elev >= 0, hz - elev * np.float32(hz / SKY_ELEV_TOP),
                        hz + elev * np.float32((sky_h - hz) / SKY_ELEV_BOTTOM))
        srow = np.clip(srow.astype(np.int32), 0, sky_h - 1)
        self._view_data = dict(lat=lat, ahead=ahead, rise=rise, flat_len=flat_len, az=az, az_max=az_max,
                               cols=cols, rows=rows, rk=rk, row0=hi * rk, lut=(ci * rows + ri).astype(np.intp), srow=srow,
                               haze=self.haze[0].astype(np.float32)[srow])
        self._view_key = key
        return self._view_data

    def _march(self, ray, idx, sdx, sdy, ybot, ytop, inside, eye, row0, rk, portals):
        """Walk rays (columns of the visibility table) through the grid in lockstep.

        ``ybot``/``ytop`` bound the still uncovered rows of each column: floors and
        walls grow from the bottom, ceilings and lintels from the top.  ``inside`` marks
        rays travelling through hollow cells; the others see hollow cells as solid.  The
        first doorway or window each outdoor ray meets is noted in ``portals``.
        """
        ddx, ddy, stx, sty = ray["ddx"], ray["ddy"], ray["stx"], ray["sty"]
        hp, hol, flo, cei = self._hp, self._hol, self._flo, self._cei
        off = np.float32(row0 - 0.5)
        rk = np.float32(rk)
        any_in = bool(inside.any())
        cur_f = np.where(inside, flo[idx], hp[idx]) if any_in else hp[idx]
        cur_c = np.where(inside, cei[idx], np.float32(np.inf)) if any_in else None
        live = ybot > ytop
        found = np.zeros(len(idx), bool)
        steps = []
        for k in range(self.max_steps):
            d = np.minimum(sdx, sdy)
            inv = 1.0 / np.maximum(d, np.float32(1e-4))
            # floor (or roof) of the current cell
            cand = np.ceil(off - rk * np.arctan((cur_f - eye) * inv))
            yb1 = np.where(live & (cur_f < eye), np.minimum(ybot, np.maximum(cand, ytop)), ybot)
            yt1 = ytop
            if any_in:
                cand = np.ceil(off - rk * np.arctan((cur_c - eye) * inv))
                yt1 = np.where(live & inside & (cur_c > eye), np.maximum(ytop, np.minimum(cand, yb1)), ytop)
            # step into the next cell
            side = sdx < sdy
            nxt = idx + np.where(live, np.where(side, stx, sty), 0)
            sdx = np.where(side, sdx + ddx, sdx)
            sdy = np.where(side, sdy, sdy + ddy)
            nh = hp[nxt]
            hollow = hol[nxt]
            n_in = None
            if any_in:
                n_in = inside & hollow
                n_f = np.where(n_in, flo[nxt], nh)
                n_c = np.where(n_in, cei[nxt], np.float32(np.inf))
            else:
                n_f = nh
            if portals is not None:
                hit = hollow & live & ~found & (d < self.portal_dist)
                if any_in:
                    hit &= ~inside
                if hit.any():
                    j = np.nonzero(hit)[0]
                    c = nxt[j]
                    lo_z, hi_z = np.maximum(flo[c], cur_f[j]), cei[c]
                    pb = np.minimum(yb1[j], np.maximum(np.ceil(off - rk * np.arctan((lo_z - eye) * inv[j])), 0))
                    pt = np.maximum(yt1[j], np.ceil(off - rk * np.arctan((hi_z - eye) * inv[j])))
                    ok = pt < pb
                    if ok.any():
                        j = j[ok]
                        found[j] = True
                        portals.append((j, nxt[j], sdx[j], sdy[j], pb[ok], pt[ok]))
            # wall rising into the next cell
            cand = np.ceil(off - rk * np.arctan((n_f - eye) * inv))
            yb2 = np.where(live & (n_f > cur_f), np.minimum(yb1, np.maximum(cand, yt1)), yb1)
            yt2 = yt1
            if any_in:
                # lintel hanging down to a lower ceiling
                cand = np.ceil(off - rk * np.arctan((n_c - eye) * inv))
                yt2 = np.where(live & n_in & (n_c < cur_c), np.maximum(yt1, np.minimum(cand, yb2)), yt1)
            steps.append((d, side, idx, nxt, cur_f, n_f, yb1, yb2, yt1, yt2, inside,
                          cur_c, n_c if any_in else None))
            ybot, ytop, idx, cur_f = yb2, yt2, nxt, n_f
            if any_in:
                inside, cur_c = n_in, n_c
                if (k & 3) == 3 and not inside.any():
                    any_in = False
            live = live & (ybot > ytop) & (d <= self.max_dist)
            if (k & 3) == 3 and not live.any():
                break
        return steps

    # segment kinds
    _SKY, _TOP, _CEIL, _FACE_X, _FACE_Y = range(5)

    def _segments(self, steps, ray, ytop0, ybot0, first_id, px, py):
        """Turn the spans found by a march into a table of segment ids plus the
        geometry of every visible segment."""
        rows = self._rows
        n, W = len(steps), len(ybot0)
        with_top = any(s[11] is not None for s in steps)
        col_ids = [np.stack([s[i] for s in steps]) for i in range(6)]
        D, SIDE, PREV, NEXT, CURF, NF = col_ids
        yb = np.empty((2 * n + 1, W), np.float32)
        yb[0] = ybot0
        yb[1::2] = [s[6] for s in steps]
        yb[2::2] = [s[7] for s in steps]
        blocks = [ytop0[None, :]]                             # rows above the window
        kinds, ks = [-1], [0]
        if with_top:
            yt = np.empty((2 * n + 1, W), np.float32)
            yt[0] = ytop0
            yt[1::2] = [s[8] for s in steps]
            yt[2::2] = [s[9] for s in steps]
            blocks.append(yt[1:] - yt[:-1])
            kinds += [self._CEIL, 5] * n                      # 5 = lintel face
            ks += [k for k in range(n) for _ in (0, 1)]
            end_top = yt[-1]
        else:
            end_top = ytop0
        blocks.append((yb[-1] - end_top)[None, :])
        kinds.append(self._SKY)
        ks.append(0)
        blocks.append((yb[:-1] - yb[1:])[::-1])
        kinds += [6, self._TOP] * n                           # 6 = wall face
        ks += [k for k in range(n - 1, -1, -1) for _ in (0, 1)]
        blocks.append((rows - ybot0)[None, :])                # rows below the window
        kinds.append(-1)
        ks.append(0)
        length = np.vstack(blocks).T                          # (W, S), top to bottom
        S = length.shape[1]
        flat = length.ravel()
        nz = np.flatnonzero(flat > 0)
        cnt = flat[nz].astype(np.int64)
        col = nz // S
        s = nz - col * S
        kd = np.asarray(kinds, np.int32)[s]
        K = np.asarray(ks, np.int64)[s]
        ids = np.arange(first_id, first_id + len(nz), dtype=np.int32)
        ids[kd == -1] = -1
        table = np.repeat(ids, cnt).reshape(W, rows)

        # geometry of the visible segments
        d, side, prev, nxt = D[K, col], SIDE[K, col], PREV[K, col], NEXT[K, col]
        cur_f, n_f = CURF[K, col], NF[K, col]
        if with_top:
            INS = np.stack([s_[10] if s_[11] is not None else np.zeros(W, bool) for s_ in steps])
            inf = np.full(W, np.inf, np.float32)
            CURC = np.stack([s_[11] if s_[11] is not None else inf for s_ in steps])
            NC = np.stack([s_[12] if s_[12] is not None else inf for s_ in steps])
            inside, cur_c, n_c = INS[K, col], CURC[K, col], NC[K, col]
        else:
            inside = np.zeros(len(nz), bool)
            cur_c = n_c = np.full(len(nz), np.inf, np.float32)
        face, lintel, top, ceil = kd == 6, kd == 5, kd == self._TOP, kd == self._CEIL
        wall = face | lintel
        rdx, rdy = ray["rdx"][col], ray["rdy"][col]
        negx, negy = rdx < 0, rdy < 0
        cx, cy = nxt // self._stride - self._P, nxt % self._stride - self._P
        hitx, hity = px + rdx * d, py + rdy * d
        mat = np.where(top, np.where(inside, self._flm[prev], self._tp[prev]), 0)
        mat = np.where(face, np.where(inside, self._inn[nxt], self._fp[nxt]), mat)
        mat = np.where(lintel, self._inn[nxt], mat)
        mat = np.where(ceil, self._cem[prev], mat)
        kind = np.where(wall, np.where(side, self._FACE_X, self._FACE_Y), np.maximum(kd, 0))
        sgnx, sgny = np.where(negx, -0.06, 0.06), np.where(negy, -0.06, 0.06)
        shadow = np.full(len(nz), -1e3, np.float32)
        lit = wall & ~inside
        if lit.any():
            shadow[lit] = self._shadow_lookup((hitx - np.where(side, sgnx, 0.0))[lit],
                                              (hity - np.where(side, 0.0, sgny))[lit])
        closed = face & ~inside & self._hol[nxt]             # an opening too far away to look into
        return table, dict(
            gap_lo=np.where(closed, self._flo[nxt], 1.0).astype(np.float32),
            gap_hi=np.where(closed, self._cei[nxt], 0.0).astype(np.float32), shut=self._shut[nxt],
            kind=kind.astype(np.int8), mat=mat.astype(np.int32), d=d,
            h=np.where(face, np.minimum(n_f, cur_c), np.where(top, cur_f, np.where(ceil | lintel, cur_c, 0.0))).astype(np.float32),
            base=np.where(lintel, n_c, cur_f).astype(np.float32),
            plane=np.where(side, cx + negx, cy + negy).astype(np.float32),
            cell=np.where(side, cy, cx).astype(np.float32),
            # normal ids: 0 = faces west (-x), 1 = east, 2 = north (-y), 3 = south
            nid=np.where(side, np.where(negx, 1, 0), np.where(negy, 3, 2)).astype(np.int8),
            shadow=shadow, inside=inside)

    def _visibility(self, cam: Camera, view, px, py, eye):
        """Which surface fills each (azimuth, elevation) cell around the camera."""
        cols, rows = view["cols"], view["rows"]
        self._rows = rows
        P, stride = self._P, self._stride
        az = cam.yaw + ((np.arange(cols, dtype=np.float64) + 0.5) / cols * 2 - 1) * view["az_max"]
        rdx, rdy = np.cos(az).astype(np.float32), np.sin(az).astype(np.float32)
        mx0, my0 = int(math.floor(px)), int(math.floor(py))
        ddx = (1.0 / np.maximum(np.abs(rdx), 1e-9)).astype(np.float32)
        ddy = (1.0 / np.maximum(np.abs(rdy), 1e-9)).astype(np.float32)
        negx, negy = rdx < 0, rdy < 0
        sdx = np.where(negx, (px - mx0) * ddx, (mx0 + 1.0 - px) * ddx).astype(np.float32)
        sdy = np.where(negy, (py - my0) * ddy, (my0 + 1.0 - py) * ddy).astype(np.float32)
        ray = dict(rdx=rdx, rdy=rdy, ddx=ddx, ddy=ddy, stx=np.where(negx, -stride, stride).astype(np.int64),
                   sty=np.where(negy, -1, 1).astype(np.int64))
        start = (mx0 + P) * stride + (my0 + P)
        indoors = bool(self._hol[start]) and eye < self._cei[start]
        ybot, ytop = np.full(cols, float(rows), np.float32), np.zeros(cols, np.float32)
        portals = [] if self._any_hollow else None
        steps = self._march(ray, np.full(cols, start, np.int64), sdx, sdy, ybot, ytop,
                            np.full(cols, indoors), eye, view["row0"], view["rk"], portals)
        table, geo = self._segments(steps, ray, ytop, ybot, 0, px, py)
        if portals:
            # look through the doorways and windows
            j, idx, psx, psy, pb, pt = (np.concatenate([p[i] for p in portals]) for i in range(6))
            sub = {k: v[j] for k, v in ray.items()}
            steps = self._march(sub, idx, psx, psy, pb, pt, np.ones(len(j), bool), eye,
                                view["row0"], view["rk"], None)
            t2, g2 = self._segments(steps, sub, pt, pb, len(geo["d"]), px, py)
            old = table[j]
            table[j] = np.where(t2 >= 0, t2, old)
            geo = {k: np.concatenate([geo[k], g2[k]]) for k in geo}
        return table, geo

    def render(self, cam: Camera, sprites, t: float, decals=()) -> np.ndarray:
        wm = self.world
        self._ensure_padded()
        eye = float(cam.z)
        # keep the camera inside the padded area
        px = min(max(float(cam.x), 0.01), wm.w - 0.01)
        py = min(max(float(cam.y), 0.01), wm.h - 0.01)
        cx, cy = int(px), int(py)
        if wm.hollow[cx, cy] and wm.ceil[cx, cy] <= eye + 0.04 < wm.ceil[cx, cy] + 0.3:
            eye = float(wm.ceil[cx, cy]) - 0.04           # never poke through a ceiling
        if wm.crop[cx, cy] > 0:
            eye = max(eye, float(wm.heights[cx, cy]) + 0.06)     # look over the ears of a crop
        if eye != cam.z:
            cam = replace(cam, z=eye)
        view = self._view(cam)
        table, geo = self._visibility(cam, view, px, py, eye)
        seg = table.ravel().take(view["lut"]).astype(np.intp)      # (W, H)

        def pick(name):
            return geo[name].take(seg)

        kind = pick("kind")
        p_h, p_mat, p_d = pick("h"), pick("mat"), pick("d")
        is_sky = kind == self._SKY
        is_top = kind == self._TOP
        is_ceil = kind == self._CEIL
        face_x = kind == self._FACE_X
        is_face = kind >= self._FACE_X
        inside = pick("inside")
        any_in = inside.any()

        # ---- where each pixel's own ray meets its surface
        lat, ahead, rise, flat_len = view["lat"], view["ahead"], view["rise"], view["flat_len"]
        cyaw, syaw = np.float32(math.cos(cam.yaw)), np.float32(math.sin(cam.yaw))
        dir_x = (cyaw * ahead)[None, :] - (syaw * lat)[:, None]
        dir_y = (syaw * ahead)[None, :] + (cyaw * lat)[:, None]
        with np.errstate(divide="ignore", invalid="ignore"):
            t_flat = (p_h - np.float32(eye)) / rise[None, :] * flat_len
            t_face = np.where(face_x, (pick("plane") - np.float32(px)) / dir_x,
                              (pick("plane") - np.float32(py)) / dir_y) * flat_len
        # horizontal distance; pixels straddling an edge stay close to the ray that was marched
        far = p_d * 1.02 + 0.03
        dist = np.where(is_face, np.clip(np.nan_to_num(t_face, nan=0.0), p_d * 0.93 - 0.02, p_d * 1.08 + 0.02),
                        np.where((t_flat > 0) & (t_flat < far), t_flat, far))
        dist = np.maximum(dist, np.float32(1e-3))
        depth = dist / flat_len
        depth[is_sky] = np.inf
        safe = np.where(is_sky, np.float32(0.0), depth)
        wx = dir_x * safe + np.float32(px)
        wy = dir_y * safe + np.float32(py)

        # ---- texture coordinates
        T = self.tex_size
        tmask = T - 1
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
        p_base = pick("base")
        z = np.float32(eye) + rise[None, :] * safe
        z = np.where(is_face, np.minimum(np.maximum(z, p_base), p_h - np.float32(1e-3)), p_h)
        if self._any_hollow:
            gap_hi = pick("gap_hi")
            if gap_hi.any():
                p_mat = np.where(is_face & (z < gap_hi) & (z > pick("gap_lo")), pick("shut"), p_mat)
            # chimney breasts: the fire burns at the foot of the wall only
            p_mat = np.where((p_mat == int(M.HEARTH)) & (z > 2.8), int(M.STONE_BRICK), p_mat)
        along = np.where(face_x, wy, wx) - pick("cell")
        fu = (np.clip(along, 0.0, 0.999) * T).astype(np.int32)
        fv = (((-z / self.vscale.take(p_mat)) % 1.0) * T).astype(np.int32) & tmask
        u_idx = np.where(is_face, fu, tu)
        v_idx = np.where(is_face, fv, tv)
        color = self.tex.reshape(-1, 3).take((p_mat.astype(np.intp) * T + u_idx) * T + v_idx, axis=0).astype(np.float32)

        # ---- lighting
        lit_top = p_h >= self._shadow_lookup(wx, wy) - 0.04
        lit_face = z >= pick("shadow") - 0.04
        nid = pick("nid")
        face_light = np.where(lit_face, self.face_lit.take(nid), self.face_dark.take(nid))
        face_light *= 0.72 + 0.28 * np.clip((z - p_base) * (1 / 0.6), 0.0, 1.0)
        light = np.where(is_face, face_light, np.where(lit_top, np.float32(1.0), np.float32(SHADOW_DARKEN)))
        if any_lava:
            light = np.where(lava & is_top, 1.25 + 0.15 * np.sin(t * 3.0 + wx * 2.0), light)
            light = np.where(lava & is_face, np.maximum(light, 1.0), light)
        glass = (p_mat == int(M.STAINED_GLASS)) & is_face
        light = np.where(glass, np.maximum(light, 0.95), light).astype(np.float32)
        shadowed = np.where(is_face, ~lit_face, ~lit_top & is_top)
        if any_in:
            self._light_indoors(inside, light, color, wx, wy, nid, is_face, is_ceil, p_mat, z, p_base, t)
            shadowed &= ~inside

        # ---- decals on top surfaces
        for dcl in decals:
            self._apply_decal(dcl, color, is_top, p_h, wx, wy, depth)

        # ---- fog toward the haze gradient
        haze = view["haze"]
        fog = np.clip((dist - self.fog_start) * (1.0 / (self.max_dist - self.fog_start)), 0.0, 1.0)
        fog = fog * fog * (3 - 2 * fog)
        color *= (light * (1.0 - fog))[..., None]
        if shadowed.any():
            color[..., 0] *= np.where(shadowed, np.float32(0.92), np.float32(1.0))
            color[..., 2] *= np.where(shadowed, np.float32(1.07), np.float32(1.0))
        color += haze * fog[..., None]

        # ---- sky pixels
        if is_sky.any():
            sky_w = self.sky.shape[0]
            az = cam.yaw + view["az"][is_sky]
            scol = ((az * (1 / (2 * math.pi))) % 1.0 * sky_w).astype(np.int32) % sky_w
            color[is_sky] = self.sky[scol, view["srow"][is_sky]]

        self.depth = depth
        self.is_top = is_top
        self.surf_h = p_h
        self.wx, self.wy = wx, wy
        self.haze_px = haze

        if sprites:
            self._draw_sprites(color, cam, sprites, view)
        np.minimum(color, 255.0, out=color)
        np.maximum(color, 0.0, out=color)
        self.frame = color.astype(np.uint8)
        return self.frame

    def _indoor_lookup(self, x, y):
        lm = self.world.indoor_light
        if lm is None:
            return np.full(np.shape(x), 0.62, np.float32)
        res = self.world.shadow_res
        sx = np.clip((x * res).astype(np.int32), 0, lm.shape[0] - 1)
        sy = np.clip((y * res).astype(np.int32), 0, lm.shape[1] - 1)
        return lm[sx, sy]

    def _light_indoors(self, inside, light, color, wx, wy, nid, is_face, is_ceil, mat, z, base, t) -> None:
        """Rooms are lit by their door, windows, hearth and candles, never by the sun."""
        m = np.nonzero(inside)
        n = nid[m]
        face = is_face[m]
        # sample just in front of walls, not inside them
        ox = np.where(face, self._nx[n], 0.0)
        oy = np.where(face, self._ny[n], 0.0)
        lv = self._indoor_lookup(wx[m] + ox, wy[m] + oy)
        lv = lv * np.where(face, self.face_in[n] * (0.8 + 0.2 * np.clip((z[m] - base[m]) * 2.0, 0, 1)),
                           np.where(is_ceil[m], 0.78, 1.0))
        glow = mat[m] == int(M.HEARTH)
        lv = np.where(glow & face, 1.12 + 0.1 * math.sin(t * 9.0) * math.sin(t * 5.3), lv)
        light[m] = lv
        color[m] *= np.asarray((1.06, 0.98, 0.86), np.float32)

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
    def _draw_sprites(self, out, cam: Camera, sprites, view) -> None:
        """Upright billboards that turn with the yaw, seen through the tilted camera."""
        W, H = self.w, self.h
        f = self.focal(cam)
        dirx, diry = math.cos(cam.yaw), math.sin(cam.yaw)
        cp, sp = math.cos(cam.pitch), math.sin(cam.pitch)
        ahead_px, rise_px, lat_px = view["ahead"], view["rise"], view["lat"]
        items = []
        for s in sprites:
            rx, ry = s.x - cam.x, s.y - cam.y
            dist = rx * dirx + ry * diry
            if isinstance(s, ScreenSprite):
                items.append((dist, 0.0, s))
                continue
            if dist < 0.2 or dist > self.max_dist:
                continue
            lateral = -rx * diry + ry * dirx
            if abs(lateral) > dist * 6 + 8:
                continue
            items.append((dist, lateral, s))
        items.sort(key=lambda it: -it[0])             # far to near
        for dist, lateral, s in items:
            if isinstance(s, ScreenSprite):
                self._draw_picture(out, cam, s)
                continue
            img = s.image
            width = s.width if s.width is not None else s.height * img.aspect
            z0 = s.z - cam.z
            z1 = z0 + s.height
            # screen rows of the billboard's top and bottom edge
            d0, d1 = dist * cp + z0 * sp, dist * cp + z1 * sp        # their camera depths
            if d0 <= 0.05 and d1 <= 0.05:
                continue
            top = H / 2 - (z1 * cp - dist * sp) / d1 * f if d1 > 0.05 else (0.0 if sp < 0 else H)
            bot = H / 2 - (z0 * cp - dist * sp) / d0 * f if d0 > 0.05 else (H if sp > 0 else 0.0)
            y0 = max(0, int(math.ceil(top - 0.5)))
            y1 = min(H, int(math.ceil(bot - 0.5)))
            if y0 >= y1:
                continue
            # depth along the view axis, per row (constant when the camera is level)
            depth = dist / np.maximum(ahead_px[y0:y1], 1e-3)
            near, far = float(depth.min()), float(depth.max())
            l0, l1 = lateral - width / 2, lateral + width / 2
            left = W / 2 + min(l0 / near, l0 / far) * f
            right = W / 2 + max(l1 / near, l1 / far) * f
            x0 = max(0, int(math.ceil(left - 0.5)))
            x1 = min(W, int(math.ceil(right - 0.5)))
            if x0 >= x1:
                continue
            zbuf = self.depth[x0:x1, y0:y1]
            if near >= float(zbuf.max()):
                continue                                 # completely behind walls
            ty = ((z1 - rise_px[y0:y1] * depth) / s.height * img.h).astype(np.int32)
            np.clip(ty, 0, img.h - 1, out=ty)
            lat = lat_px[x0:x1]
            if (far / near - 1.0) * max(abs(left - W / 2), abs(right - W / 2)) < 0.6:
                tx = ((lat * ((near + far) / 2) - l0) / width * img.w).astype(np.int32)
                np.clip(tx, 0, img.w - 1, out=tx)
                pick = np.ix_(tx, ty)
                mask = img.mask[pick]
            else:
                txf = (lat[:, None] * depth[None, :] - l0) / width * img.w
                tx = txf.astype(np.int32)
                on = (txf >= 0) & (tx < img.w)
                np.clip(tx, 0, img.w - 1, out=tx)
                pick = (tx, np.broadcast_to(ty[None, :], tx.shape))
                mask = img.mask[pick] & on
            depth2 = np.broadcast_to(depth[None, :], zbuf.shape)
            mask = mask & (depth2 < zbuf)
            if not mask.any():
                continue
            region = out[x0:x1, y0:y1]
            if s.blend == "shadow":
                region[mask] *= (1.0 - 0.45 * s.shade)
                continue
            c = img.rgb[pick][mask].astype(np.float32)
            shade = s.shade
            if not s.fullbright:
                if self._any_hollow and self.world.indoors(s.x, s.y, s.z + 0.2):
                    shade *= float(self._indoor_lookup(np.float32(s.x), np.float32(s.y)))
                elif self.world.shadow is not None and \
                        s.z + s.height * 0.6 < self.world.shadow_height(s.x, s.y):
                    shade *= SHADOW_DARKEN + 0.1
            c *= shade
            if s.tint is not None:
                c *= np.asarray(s.tint, np.float32) / 255.0
            if s.flash > 0:
                c = c * (1 - s.flash) + 255.0 * s.flash
            away = math.hypot(dist, lateral)
            fog = min(1.0, max(0.0, (away - self.fog_start) / (self.max_dist - self.fog_start)))
            fog = fog * fog * (3 - 2 * fog)
            if s.blend == "add":
                region[mask] += c * (1 - fog)
                continue
            if fog > 0:
                c = c * (1 - fog) + self.haze_px[x0:x1, y0:y1][mask] * fog
            region[mask] = c
            zbuf[mask] = depth2[mask]

    def _draw_picture(self, out, cam: Camera, s: ScreenSprite) -> None:
        area = np.s_[s.x0:s.x0 + s.mask.shape[0], s.y0:s.y0 + s.mask.shape[1]]
        zbuf = self.depth[area]
        mask = s.mask & (s.depth < zbuf + 0.25)          # feet and bellies may sink into the ground a little
        if not mask.any():
            return
        c = s.rgb[mask].astype(np.float32)
        if self.world.shadow is not None and s.z < self.world.shadow_height(s.x, s.y):
            c *= SHADOW_DARKEN + 0.1
        if s.flash > 0:
            c = c * (1 - s.flash) + 255.0 * s.flash
        depth = s.depth[mask]
        fog = np.clip((depth - self.fog_start) / (self.max_dist - self.fog_start), 0.0, 1.0)
        fog = (fog * fog * (3 - 2 * fog))[:, None]
        out[area][mask] = c * (1 - fog) + self.haze_px[area][mask] * fog
        zbuf[mask] = np.minimum(zbuf[mask], depth)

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
        dirx, diry = math.cos(cam.yaw), math.sin(cam.yaw)
        cp, sp = math.cos(cam.pitch), math.sin(cam.pitch)
        rx = pts[:, 0] - cam.x
        ry = pts[:, 1] - cam.y
        rz = pts[:, 2] - cam.z
        ahead = rx * dirx + ry * diry
        depth = ahead * cp + rz * sp
        ok = depth > 0.2
        if not ok.any():
            return
        k = f / depth[ok]
        sx = W / 2 + (-rx * diry + ry * dirx)[ok] * k
        sy = H / 2 - (rz * cp - ahead * sp)[ok] * k
        depth = depth[ok]
        cols = colors[ok]
        rad = np.clip(sizes[ok] * k, 0.5, 6.0)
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
