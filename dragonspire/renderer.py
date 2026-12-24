"""Numpy raycaster with a true perspective camera.

How a frame is built
--------------------
1. ``visibility`` casts rays over a table of (azimuth, elevation) cells covering the view
   and says which piece of floor, wall, ceiling or sky fills each cell.
2. Each screen pixel looks up its cell.  Its own ray, from a pinhole camera tilted by the
   pitch, is then intersected exactly with that surface.  Because the camera really tilts
   (instead of the picture sliding up and down), nothing stretches when looking up or down.
3. Texturing, sun shadows, ambient occlusion and fog are worked out for a strip of the
   screen at a time.  Everything that is the same all over a surface is prepared per
   surface, and colours are packed into integers (see ``sprites``), so that a pixel costs
   few and cheap operations.
4. Sprites (upright billboards) and particles are drawn against the depth buffer.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace

import numpy as np

from .config import FOG_START, MAX_DIST, PLANE_LEN
from .light import DAY, Light
from .materials import M, VSCALE
from .sprites import G, RB, ScreenSprite, SpriteList, blend, draw_picture, draw_sprites, pack
from .textures import SKY_ELEV_BOTTOM, SKY_ELEV_TOP, SKY_HORIZON_FRAC, lamplight, sky_row_elevation
from .visibility import CEIL, FACE_X, FACE_Y, SKY, TOP, Grid, arctan, look_around

F4, I4, U4 = np.float32, np.int32, np.uint32
STRIP = 22_500                   # pixels shaded at a time: few enough to stay in the processor's cache
CELL_W, CELL_H = 0.9, 0.75        # size of a cell of the visibility table, in pixels at the centre of the screen
SHIFT = 16384                    # keeps texture coordinates positive; a multiple of every texture size
GLOW = 1.4                       # lava and embers outshine the sun: their textures are stored brighter
AO_FOOT, AO_RISE = 0.72, 0.28 / 0.6      # walls darken towards their foot
SHADED = np.array((0.92, 1.0, 1.07))     # tint of what lies in the shade ...
EMBERS = (134, 52, 20)           # what a burning town makes of the sky just above it
INDOORS = np.array((1.06, 0.98, 0.86))   # ... and of candle light
MASKS = (0xFF0000, 0xFF00, 0xFF, 0)      # how colours are packed, for pygame surfaces


@dataclass
class Camera:
    x: float
    y: float
    z: float                 # eye height (absolute)
    yaw: float
    pitch: float = 0.0       # radians, positive looks up
    plane: float = PLANE_LEN
    roll: float = 0.0        # radians; applied by the game after rendering

    def field(self, reach: float, aspect: float = 0.5625, margin: float = 2.5):
        """A quick test ``f(x, y)``: could something that stands there be in the picture?

        ``margin`` is half the width of the widest thing asked about, in metres.
        """
        fx, fy, cx, cy = math.cos(self.yaw), math.sin(self.yaw), self.x, self.y
        # the corner of the picture that looks furthest to the side
        ahead = math.cos(self.pitch) - abs(math.sin(self.pitch)) * self.plane * aspect
        limit = reach * reach
        if ahead < 0.05:
            return lambda x, y: (x - cx) ** 2 + (y - cy) ** 2 <= limit
        side = self.plane / ahead

        def seen(x, y):
            dx, dy = x - cx, y - cy
            a = dx * fx + dy * fy
            return a >= -1.0 and dx * dx + dy * dy <= limit and abs(dy * fx - dx * fy) <= side * max(a, 0.0) + margin
        return seen


@dataclass
class Decal:
    """A soft round shadow or scorch mark on top surfaces."""
    x: float
    y: float
    r: float
    z: float                     # surface height it lies on
    strength: float = 0.5
    color: tuple | None = None   # a glowing ring of this colour instead
    deep: float = 0.35           # it lies on what is no further than this above or below
    band: tuple = (0.75, 0.95)   # from where to where the ring goes, as parts of the radius


@dataclass
class Stripe:
    """A glowing band on the ground and across the roofs, from one point to another."""
    x0: float
    y0: float
    x1: float
    y1: float
    half: float                  # half its width
    color: tuple
    strength: float = 0.6
    march: float = 0.0           # bars run along it; how far they have come, in metres


@dataclass
class Glow:
    """The light of a fire on the walls and the ground around it."""
    x: float
    y: float
    z: float
    r: float
    color: tuple = (3.6, 1.8, 0.5)       # how much brighter each colour gets close by, in the dark


@dataclass
class Beam:
    """A cone of light in the air, from one point to another."""
    x0: float
    y0: float
    z0: float
    x1: float
    y1: float
    z1: float
    r: float                     # how wide it is at its far end
    color: tuple
    strength: float = 0.3        # how much of the picture it covers where it is thickest

    def balls(self, n: int = 14) -> list:
        """It lies within these, for knowing where in the picture it is."""
        least = math.dist((self.x0, self.y0, self.z0), (self.x1, self.y1, self.z1)) / n
        at = [i / (n - 1) for i in range(n)]
        return [Decal(self.x0 + (self.x1 - self.x0) * k, self.y0 + (self.y1 - self.y0) * k, max(self.r * k, least),
                      self.z0 + (self.z1 - self.z0) * k, deep=0.0) for k in at]


class Renderer:
    def __init__(self, world, textures: np.ndarray, sky: np.ndarray, haze: np.ndarray, width: int, height: int,
                 light: Light = DAY):
        self.world = world
        self.tex_size = textures.shape[1]
        self.vscale = np.asarray(VSCALE, F4)
        self.max_dist = MAX_DIST
        self.fog_start = FOG_START
        self.relight(textures, sky, haze, light)
        self.face_in = np.asarray((0.94, 0.88, 1.0, 0.92), F4)          # indoor walls by normal
        self._off_x = np.asarray((-0.13, 0.13, 0.0, 0.0), F4)
        self._off_y = np.asarray((0.0, 0.0, -0.13, 0.13), F4)
        self.portal_dist = 34.0          # doors and windows further away look closed
        self.grid = None
        self.set_resolution(width, height)

    def relight(self, textures: np.ndarray, sky: np.ndarray, haze: np.ndarray, light: Light) -> None:
        """Another time of day."""
        self.light = light
        self._pack_textures(textures, light)
        self.sky_shape = sky.shape[:2]
        self._plain_sky, self.embers = (sky, haze[0]), 0.0
        self._pack_sky(sky, haze[0])
        # face brightness by normal id (W, E, N, S) for sunlit / shadowed faces
        sx, sy = math.cos(light.azimuth), math.sin(light.azimuth)
        facing = [nx * sx + ny * sy for nx, ny in ((-1, 0), (1, 0), (0, -1), (0, 1))]
        away, toward = light.sun_wall
        self.face_lit = np.asarray([away + toward * max(0.0, f) * math.cos(light.elevation) for f in facing], F4)
        self.face_dark = np.asarray([light.dark_wall + 0.07 * f for f in facing], F4)
        self._view_key = None                                           # it holds the old haze

    def _pack_sky(self, sky: np.ndarray, haze: np.ndarray) -> None:
        self.sky = np.tile(pack(sky), (3, 1)).ravel()                   # thrice, so that no column is out of range
        self.haze = pack(haze)

    def set_embers(self, k: float) -> None:
        """A town burns below this sky: how much of it (0..1) shines on the clouds and in the haze."""
        k = round(min(1.0, max(0.0, k)) * 8) / 8                        # in steps: this takes some milliseconds
        if k == self.embers:
            return
        self.embers = k
        low = np.exp(-np.maximum(sky_row_elevation(self.sky_shape[1]), 0.0) / 0.32).astype(F4)[:, None] * F4(k)
        glow = low * np.asarray(EMBERS, F4)

        def lit(rgb: np.ndarray) -> np.ndarray:
            return np.minimum(rgb * (1 - F4(0.45) * low) + glow, 255).astype(np.uint8)
        sky, haze = self._plain_sky
        self._pack_sky(*(self._plain_sky if k == 0 else (lit(sky), lit(haze))))
        self._view_key = None

    def _pack_textures(self, textures: np.ndarray, light: Light) -> None:
        """One flat atlas: every texture as it is, in the shade, and indoors."""
        base = textures.astype(np.float64)
        outside = base * np.asarray(light.tone)
        if light.lamps:
            for m, (panes, colours) in lamplight(textures).items():
                outside[int(m)][panes] = colours[panes]
        outside[int(M.LAVA)] = base[int(M.LAVA)] = base[int(M.LAVA)] * GLOW
        base[int(M.HEARTH)] *= GLOW
        self.tex = np.concatenate([pack(np.clip(a, 0, 255).astype(np.uint8)).ravel()
                                   for a in (outside, outside * SHADED, base * INDOORS)])
        self.variant = len(self.tex) // 3

    # ------------------------------------------------------------- utilities
    def set_resolution(self, width: int, height: int) -> None:
        W, H = self.w, self.h = int(width), int(height)
        self.px = np.zeros((W, H), U4)                                  # the picture, packed
        self.depth = np.full((W, H), np.inf, F4)
        self.surface = np.zeros((W, H), F4)                             # height of the ground seen by each pixel
        self.flat = np.zeros((W, H), np.uint8)                          # ... where it is ground (or roof) at all
        self.frame = self.px.view(np.uint8).reshape(W, H, 4)[..., 2::-1]
        n = max(1, round(W * H / STRIP))
        edges = [W * i // n * H for i in range(n + 1)]
        self.strips = [slice(a, b) for a, b in zip(edges, edges[1:])]
        size = max(s.stop - s.start for s in self.strips)
        self._f = [np.empty(size, F4) for _ in range(12)]
        self._i = [np.empty(size, I4) for _ in range(4)]
        self._u = [np.empty(size, U4) for _ in range(6)]
        self._p = [np.empty(size, np.intp) for _ in range(3)]
        self._geo = np.empty((size, 8), F4)
        self._paint = np.empty(size, np.complex64)
        self._view_key = None
        self._view_data = None

    @property
    def is_top(self) -> np.ndarray:
        return self.flat == 1

    @property
    def surf_h(self) -> np.ndarray:
        return self.surface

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

    def fog(self, dist):
        """How much of the haze veils something ``dist`` metres away (0..1)."""
        k = np.clip((dist - self.fog_start) / (self.max_dist - self.fog_start), 0.0, 1.0)
        return k * k * (3 - 2 * k)

    def _refresh_maps(self) -> None:
        """Padded copies of the maps, so that no lookup needs a bounds check."""
        wm = self.world
        if self.grid is not None and self.grid.key == Grid.key_of(wm):
            return
        self.grid = Grid(wm, self.max_dist)
        self._light_maps = (None, None)

    def _light_map(self):
        """(sun shadow heights, room brightness, row length, offset) as flat padded maps."""
        wm = self.world
        key = (id(wm.shadow), id(wm.indoor_light))
        if self._light_maps[0] != key:
            res, pad = wm.shadow_res, self.grid.pad
            shape = (wm.w * res, wm.h * res)
            shadow = wm.shadow if wm.shadow is not None else np.full(shape, -1e3, F4)
            rooms = wm.indoor_light if wm.indoor_light is not None else np.full(shape, 0.62, F4)
            maps = tuple(np.pad(a, pad * res, mode="edge").ravel().astype(F4) for a in (shadow, rooms))
            row = shape[1] + 2 * pad * res
            self._light_maps = (key, (*maps, row, res, pad * res))
        return self._light_maps[1]

    def _shadow_at(self, x, y):
        shadow, _, row, res, off = self._light_map()
        return shadow.take(((x * res + off).astype(np.intp)) * row + (y * res + off).astype(np.intp), mode="clip")

    # ------------------------------------------------------------------ main
    def _view(self, cam: Camera) -> dict:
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
        lat = ((np.arange(W, dtype=F4) + F4(0.5)) - F4(W / 2)) * F4(1 / f)
        up = (F4(H / 2) - (np.arange(H, dtype=F4) + F4(0.5))) * F4(1 / f)
        ahead, rise = F4(cp) - up * F4(sp), F4(sp) + up * F4(cp)
        # the picture is left/right symmetric: work out the right half (and the middle column)
        half = lat[W // 2:]
        inv = 1 / np.sqrt(np.maximum((half * half)[:, None] + (ahead * ahead)[None, :], F4(1e-10)))
        slope = rise * inv
        elev = arctan(slope)
        if ahead.min() > 0.05:
            az = arctan(half[:, None] / ahead)
        else:
            az = np.arctan2(half[:, None], ahead[None, :])
        az_max = min(math.pi, float(az.max()) + 1e-3)
        cols = int(min(2.25 * W, math.ceil(2 * az_max * f / CELL_W)))
        hi, lo = min(math.pi / 2 - 1e-5, float(elev.max()) + 1e-3), max(1e-5 - math.pi / 2, float(elev.min()) - 1e-3)
        rows = int(math.ceil((hi - lo) * f / CELL_H))
        rk = rows / (hi - lo)                                           # table rows per radian
        per_col = F4(cols / (2 * az_max))
        right = np.minimum(((az + F4(az_max)) * per_col).astype(np.intp), cols - 1) * rows
        left = np.maximum(((F4(az_max) - az) * per_col).astype(np.intp), 0) * rows
        ri = np.clip(((F4(hi) - elev) * F4(rk)).astype(np.intp), 0, rows - 1)
        # the sky panorama (and the haze that fog fades into) by elevation
        sky_w, sky_h = self.sky_shape
        hz = sky_h * SKY_HORIZON_FRAC
        srow = (F4(hz) - np.maximum(elev, 0) * F4(hz / SKY_ELEV_TOP)
                + np.minimum(elev, 0) * F4((sky_h - hz) / SKY_ELEV_BOTTOM)).astype(np.intp)
        np.clip(srow, 0, sky_h - 1, out=srow)

        def full(a, b=None):
            """Both halves of the picture, as one flat array."""
            b = a if b is None else b
            return np.concatenate([b[::-1][:W // 2], a]).ravel()

        haze = full(self.haze.take(srow))
        self._view_data = dict(
            lat=lat, ahead=ahead, ahead1=np.maximum(ahead, F4(1e-3)), rise=rise,
            along=full(ahead * inv), across=full(half[:, None] * inv, -half[:, None] * inv),       # per metre of way
            slope=full(slope), inv=full(inv), lut=full(right + ri, left + ri),
            az=full(az, -az) * F4(sky_w / (2 * math.pi)), srow=full(srow), haze=haze, haze2=haze.reshape(W, H),
            haze_rb=haze & RB, haze_g=haze & G,
            cols=cols, rows=rows, rk=rk, row0=hi * rk, az_max=az_max, low=math.tan(lo), high=math.tan(hi))
        self._view_key = key
        return self._view_data

    def _surfaces(self, segs, eye: float, px: float, py: float, t: float) -> dict:
        """Everything a pixel needs to know about the surface it sees, by segment."""
        kind, mat, d, h, nid = segs.kind, segs.mat, segs.d, segs.h, segs.nid
        level, sky = (kind == TOP) | (kind == CEIL), kind == SKY
        in_x, in_y = kind == FACE_X, kind == FACE_Y
        face = in_x | in_y
        gap = np.where(level, h - F4(eye), np.where(in_x, segs.plane - F4(px), segs.plane - F4(py)))
        gap = np.where(np.abs(gap) < 1e-5, F4(1e-5), gap)
        T = self.tex_size
        scale = self.vscale.take(mat)
        area = mat * (T * T)
        glow = (mat == int(M.LAVA)) | (mat == int(M.HEARTH))
        glass = (mat == int(M.STAINED_GLASS)) & face
        # brightness and texture, first in the shade and then in the sun
        light = np.empty((len(d), 2), F4)
        light[:, 0] = np.where(face, self.face_dark.take(nid), F4(self.light.shade / AO_FOOT))
        light[:, 1] = np.where(face, self.face_lit.take(nid), F4(1.0 / AO_FOOT))
        light[glass] = 0.97 / AO_FOOT
        lava = mat == int(M.LAVA)
        light[lava] = np.where(face[lava], 1.0, 1.25 / AO_FOOT)[:, None]
        light[glow] /= GLOW
        look = np.empty((len(d), 2), I4)
        look[:, 0] = area + self.variant * (~segs.inside & ~lava)
        look[:, 1] = area
        look[segs.inside] = (area[segs.inside] + 2 * self.variant)[:, None]
        # pixels that straddle an edge stay close to the ray that found the surface
        nearest = np.where(face, 1 / (d * 1.08 + F4(0.02)), 1 / (d * 1.02 + F4(0.03)))
        furthest = np.where(face, 1 / np.maximum(d * 0.93 - F4(0.02), 1e-3), 1e3)
        flags = in_x * 1 + face * 2 + sky * 4 + segs.inside * 8 \
            + ((mat == int(M.WATER)) | lava) * 16 + (segs.closed | (mat == int(M.HEARTH))) * 32
        # eight numbers per surface side by side: a pixel fetches them all at once
        geo = np.empty((len(d), 8), F4)
        geo[:, 0] = np.where(sky, 0, 1 / gap)
        geo[:, 1] = np.where(sky, 1, nearest)
        geo[:, 2] = np.where(sky, 1, furthest)
        geo[:, 3] = np.where(face, segs.base, h)                        # its lowest and its highest point
        geo[:, 4] = np.where(face, h - F4(1e-3), h)
        geo[:, 5] = np.where(face, -T / scale, T)                       # texture rows per metre
        geo[:, 6] = segs.shadow
        geo.view(I4)[:, 7] = flags + (kind == TOP) * 64
        paint = np.empty((2 * len(d), 2), F4)                           # brightness and texture side by side, too
        paint[:, 0] = light.ravel()
        paint.view(I4)[:, 1] = look.ravel()
        return dict(geo=geo, paint=paint.reshape(-1).view(np.complex64),
                    other=self._other_material(segs) if (flags & 32).any() else None,
                    room=self._room_surfaces(segs) if segs.inside.any() else None)

    def render(self, cam: Camera, sprites, t: float, decals=(), scenery: SpriteList | None = None) -> np.ndarray:
        """Draw the world as ``cam`` sees it; the picture is in ``frame`` (RGB) and ``px`` (packed)."""
        wm = self.world
        self._refresh_maps()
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
        table, segs = look_around(self.grid, view, cam.yaw, px, py, eye, self.max_dist, self.portal_dist,
                                  self._shadow_at)
        surf = self._surfaces(segs, eye, px, py, t)
        beams = [d for d in decals if isinstance(d, Beam)]
        boxed = [(d, self._box(cam, d)) for d in decals if not isinstance(d, Beam)]
        boxed = [(d, box) for d, box in boxed if box is not None]
        for strip in self.strips:
            self._shade(strip, cam, view, table, segs, surf, px, py, eye, t, boxed)
        for beam in beams:
            self._beam(cam, beam)
        self._draw_sprites(cam, sprites, view, scenery, [d for d in decals if isinstance(d, Glow)])
        return self.frame

    def _shade(self, s: slice, cam, view, table, segs, surf, px, py, eye, t, decals) -> None:
        """Work out the colour and depth of one strip of pixels."""
        n = s.stop - s.start
        f = [a[:n] for a in self._f]
        i0, i1, i2, i3 = (a[:n] for a in self._i)
        p0, p1, p2 = (a[:n] for a in self._p)
        u0, u1, u2, u3, u4, u5 = (a[:n] for a in self._u)
        mul, add, take = np.multiply, np.add, np.take
        T = self.tex_size

        seg = take(table, view["lut"][s], out=p0, mode="clip")
        geo = take(surf["geo"], seg, axis=0, out=self._geo[:n], mode="clip")
        per_gap, nearest, furthest, bottom, top, v_scale, face_shadow = (geo[:, k] for k in range(7))
        np.copyto(i0, geo.view(I4)[:, 7])
        flags = i0.astype(np.uint8)
        some = int(np.bitwise_or.reduce(flags))                         # kinds of surfaces in this strip
        # all-ones or all-zero words that select by integer arithmetic
        is_x = np.negative(np.bitwise_and(i0, 1, out=i1), out=i1)
        is_face = np.negative(np.bitwise_and(np.right_shift(i0, 1, out=i2), 1, out=i2), out=i2)

        def select(mask, a, b, out):
            """``a`` where the mask is set, else ``b`` (floats, by their bits)."""
            o, bi = out.view(I4), b.view(I4)
            np.bitwise_xor(a.view(I4), bi, out=i3)
            np.bitwise_and(i3, mask, out=i3)
            np.bitwise_xor(i3, bi, out=o)
            return out

        # ---- where each pixel's own ray meets its surface
        cyaw, syaw = F4(math.cos(cam.yaw)), F4(math.sin(cam.yaw))
        along, across, slope = view["along"][s], view["across"][s], view["slope"][s]
        dir_x = np.subtract(mul(along, cyaw, out=f[0]), mul(across, syaw, out=f[2]), out=f[0])
        dir_y = add(mul(along, syaw, out=f[1]), mul(across, cyaw, out=f[2]), out=f[1])
        rate = select(is_x, dir_x, dir_y, f[2])
        rate = select(is_face, rate, slope, f[2])
        mul(rate, per_gap, out=rate)                                                     # 1 / distance
        np.maximum(rate, nearest, out=rate)
        np.minimum(rate, furthest, out=rate)
        dist = np.divide(F4(1), rate, out=f[2])
        depth = self.depth.reshape(-1)[s]
        mul(dist, view["inv"][s], out=depth)
        wx, wy = mul(dir_x, dist, out=f[0]), mul(dir_y, dist, out=f[1])
        wx += F4(px)
        wy += F4(py)
        z = mul(slope, dist, out=f[3])
        z += F4(eye)
        np.maximum(z, bottom, out=z)
        np.minimum(z, top, out=z)

        # ---- texture coordinates
        shadow, _, row, res, off = self._light_map()
        # the sun's shadow falls on the ground at (x, y); walls know theirs already
        np.copyto(i0, add(mul(wx, F4(res), out=f[5]), F4(off), out=f[5]), casting="unsafe")
        i0 *= row
        np.copyto(i3, add(mul(wy, F4(res), out=f[5]), F4(off), out=f[5]), casting="unsafe")
        i0 += i3
        np.copyto(p1, i0)
        shade = take(shadow, p1, out=f[5], mode="clip")
        np.copyto(f[6], face_shadow)
        shade = select(is_face, f[6], shade, f[5])
        shade -= F4(0.04)
        lit = np.greater_equal(z, shade)
        if some & 16:
            wx, wy = self._ripple(np.flatnonzero(flags & 16), seg, segs, wx, wy, t, f[8], f[9])
        u = select(is_x, wy, wx, f[5])
        v = select(is_face, z, wy, f[6])
        v *= v_scale
        u *= F4(T)
        u += F4(SHIFT)
        v += F4(SHIFT)
        np.copyto(i0, u, casting="unsafe")
        np.copyto(i3, v, casting="unsafe")
        i0 &= T - 1
        i3 &= T - 1
        i0 *= T
        i0 += i3

        # ---- lighting; the texture of a surface in the shade is a cooler one
        two = add(seg, seg, out=p1)
        two += lit
        paint = take(surf["paint"], two, out=self._paint[:n], mode="clip").view(F4)
        i0 += paint.view(I4)[1::2]
        light = np.subtract(z, bottom, out=f[6])
        light *= F4(AO_RISE)
        light += F4(AO_FOOT)
        np.minimum(light, F4(1), out=light)
        light *= paint[0::2]
        if some & 16:
            j = np.flatnonzero(flags & 16)
            j = j[segs.mat[seg[j]] == int(M.LAVA)]
            light[j] *= 1 + F4(0.12) * np.sin(F4(t * 3.0) + f[0][j] * 2)
        if some & 32:
            self._openings(np.flatnonzero(flags & 32), seg, segs, surf["other"], z, light, i0)
        if some & 8:
            self._light_indoors(np.flatnonzero(flags & 8), seg, segs, surf["room"], light, f[0], f[1], z, t)
        flat = np.right_shift(flags, 6, out=self.flat.reshape(-1)[s])
        self.surface.reshape(-1)[s] = z
        c0, c1 = s.start // self.h, s.stop // self.h                    # the columns of this strip
        for dcl, box in decals:
            if isinstance(dcl, Decal) and dcl.color is None and box[0] < c1 and box[1] > c0:
                self._apply_shadow(dcl, box, c0, c1, light, flat, z, f[0], f[1])

        # ---- fog toward the haze gradient, and out as packed colours
        fog = np.subtract(dist, F4(self.fog_start), out=f[7])
        fog *= F4(1 / (self.max_dist - self.fog_start))
        np.maximum(fog, F4(0), out=fog)
        np.minimum(fog, F4(1), out=fog)
        k = np.subtract(F4(3), add(fog, fog, out=f[4]), out=f[4])
        fog *= fog
        fog *= k
        np.minimum(light, F4(1), out=light)                             # with the haze it must not run over the top
        light *= np.subtract(F4(256), mul(fog, F4(256), out=fog), out=f[4])
        np.copyto(i3, light, casting="unsafe")
        a = i3.view(U4)
        np.copyto(i1, fog, casting="unsafe")
        b = i1.view(U4)
        np.copyto(p1, i0)
        c = take(self.tex, p1, out=u0, mode="clip")
        rb, g = np.bitwise_and(c, RB, out=u1), np.bitwise_and(c, G, out=u2)
        rb *= a
        g *= a
        rb += mul(view["haze_rb"][s], b, out=u3)
        g += mul(view["haze_g"][s], b, out=u3)
        rb >>= 8
        g >>= 8
        rb &= RB
        g &= G
        out = np.bitwise_or(rb, g, out=self.px.reshape(-1)[s])
        here = [(dcl, box) for dcl, box in decals if box[0] < c1 and box[1] > c0]
        glows = [d for d in here if isinstance(d[0], Glow)]
        if glows:
            self._firelight(glows, c0, c1, out, z, f[0], f[1])
        for dcl, box in here:
            if isinstance(dcl, Glow):
                continue
            if isinstance(dcl, Stripe):
                self._apply_stripe(dcl, out, flat, f[0], f[1])
            elif dcl.color is not None:
                self._apply_ring(dcl, box, c0, c1, out, flat, z, f[0], f[1])

        # ---- sky pixels
        if some & 4:
            j = np.flatnonzero(flags & 4)
            if len(j):
                sky_w, sky_h = self.sky_shape
                col = (view["az"][s].take(j) + F4((cam.yaw % (2 * math.pi)) * sky_w / (2 * math.pi) + sky_w))
                spot = col.astype(np.intp)
                spot *= sky_h
                spot += view["srow"][s].take(j)
                out[j] = self.sky.take(spot)
                depth[j] = np.inf

    # ------------------------------------------------------- special surfaces
    def _ripple(self, j, seg, segs, wx, wy, t, out_x, out_y):
        """Water and lava flow: shift the texture under the pixels ``j``."""
        np.copyto(out_x, wx)
        np.copyto(out_y, wy)
        x, y = wx[j], wy[j]
        lava = segs.mat[seg[j]] == int(M.LAVA)
        out_x[j] = x + np.where(lava, F4(t * 0.04), F4(t * 0.13 % 64) + F4(0.05) * np.sin(F4(t * 1.3) + y * F4(1.7)))
        out_y[j] = y + np.where(lava, F4(0.03) * np.sin(F4(t * 0.7) + x), F4(0.04) * np.sin(F4(t * 1.1) + x * F4(2.1)))
        return out_x, out_y

    def _openings(self, j, seg, segs, other, z, light, texel) -> None:
        """Part of a surface may be of another material: see ``_other_material``."""
        if not len(j):
            return
        s, zj = seg[j], z[j]
        low, high, mat = other
        k = np.flatnonzero((zj > low.take(s)) & (zj < high.take(s)))
        if not len(k):
            return
        j, s, zj = j[k], s[k], zj[k]
        T = self.tex_size
        old, new = segs.mat.take(s), mat.take(s)
        at = texel[j]
        row = ((SHIFT - zj * T / self.vscale.take(new)).astype(I4)) & (T - 1)
        texel[j] = at - (at & (T - 1)) + row + (new - old) * T * T
        light[j[old == int(M.HEARTH)]] *= GLOW                          # that texture is not stored brighter

    def _other_material(self, segs):
        """From which to which height surfaces show another material than their own, and which.

        Distant doors and windows look shut, and fire burns at the foot of a chimney only.
        """
        hearth = segs.mat == int(M.HEARTH)
        low = np.where(segs.closed, self.grid.floor.take(segs.next), F4(2.8))
        high = np.where(segs.closed, self.grid.ceil.take(segs.next), np.where(hearth, F4(1e6), F4(-1e6)))
        return low, high, np.where(segs.closed, self.grid.shut.take(segs.next), int(M.STONE_BRICK))

    def _room_surfaces(self, segs) -> np.ndarray:
        """For each surface: where to sample the light just in front of it (dx, dy), how much
        of it comes back, and the foot of a wall."""
        face, nid = segs.kind >= FACE_X, segs.nid
        out = np.empty((len(nid), 4), F4)
        out[:, 0] = np.where(face, self._off_x.take(nid), F4(0))
        out[:, 1] = np.where(face, self._off_y.take(nid), F4(0))
        out[:, 2] = np.where(face, self.face_in.take(nid), np.where(segs.kind == CEIL, F4(0.78), F4(1)))
        out[:, 3] = np.where(face, segs.base, F4(-1e3))
        return out

    def _light_indoors(self, j, seg, segs, room, light, wx, wy, z, t) -> None:
        """Rooms are lit by their door, windows, hearth and candles, never by the sun."""
        if not len(j):
            return
        _, rooms, row, res, off = self._light_map()
        s, zj = seg[j], z[j]
        q = room.take(s, axis=0)
        x, y = wx[j], wy[j]
        x += q[:, 0]
        y += q[:, 1]
        x *= F4(res)
        y *= F4(res)
        x += F4(off)
        y += F4(off)
        at = x.astype(I4)
        at *= row
        at += y.astype(I4)
        lv = rooms.take(at, mode="clip")
        lv *= q[:, 2]
        foot = zj - q[:, 3]
        foot *= F4(0.4)
        foot += F4(0.8)
        lv *= np.minimum(foot, F4(1), out=foot)
        fire = np.flatnonzero(segs.mat.take(s) == int(M.HEARTH))
        if len(fire):
            fire = fire[(zj[fire] <= 2.8) & (segs.kind[s[fire]] >= FACE_X)]
            lv[fire] = (1.12 + 0.1 * math.sin(t * 9.0) * math.sin(t * 5.3)) / GLOW
        light[j] = lv

    # ------------------------------------------------------------- decals
    def _box(self, cam: Camera, d):
        """The part of the picture that something round can be in: (first column, end, first row, end), or None."""
        W, H = self.w, self.h
        if isinstance(d, Stripe):
            return 0, W, 0, H
        if isinstance(d, Glow) and self.light.gloom <= 0:
            return None                                                 # by day nobody notices a fire's light
        r = d.r if isinstance(d, Glow) else math.hypot(d.r, d.deep)
        cy, sy, cp, sp = math.cos(cam.yaw), math.sin(cam.yaw), math.cos(cam.pitch), math.sin(cam.pitch)
        rx, ry, rz = d.x - cam.x, d.y - cam.y, d.z - cam.z
        ahead = rx * cy + ry * sy
        depth, f = ahead * cp + rz * sp, self.focal(cam)
        out = []
        for off, size in ((ry * cy - rx * sy, W), (ahead * sp - rz * cp, H)):
            far = math.hypot(off, depth)
            if far < r * 1.02:
                out += [0, size]                                        # the viewer is in the midst of it
                continue
            a, b = math.atan2(off, depth), math.asin(r / far)
            lo, hi = a - b, a + b
            if lo > 1.55 or hi < -1.55:
                return None
            first = 0 if lo < -1.55 else int(max(0.0, min(size, size / 2 + f * math.tan(lo) - 3)))
            end = size if hi > 1.55 else int(max(0.0, min(size, size / 2 + f * math.tan(hi) + 4)))
            if first >= end:
                return None
            out += [first, end]
        return tuple(out)

    def _within(self, d, box, c0: int, c1: int, wx, wy):
        """Pixels of a strip (columns ``c0`` to ``c1``) that are less than ``d.r`` from it in plan, and how far (squared)."""
        H = self.h
        a, b, y0, y1 = max(box[0], c0) - c0, min(box[1], c1) - c0, box[2], box[3]
        dd = wx.reshape(-1, H)[a:b, y0:y1] - F4(d.x)
        dy = wy.reshape(-1, H)[a:b, y0:y1] - F4(d.y)
        dd *= dd
        dy *= dy
        dd += dy
        dd = dd.reshape(-1)
        j = np.flatnonzero(dd < d.r * d.r)
        dd = dd[j]
        if y1 - y0 != H:
            col, row = np.divmod(j, y1 - y0)
            col *= H
            col += row
            j = col + y0
        return j + a * H, dd

    def _under(self, d: Decal, box, c0, c1, flat, z, wx, wy):
        """Pixels on which a decal lies, and how far each is from its centre."""
        j, dd = self._within(d, box, c0, c1, wx, wy)
        on = np.flatnonzero((flat[j] == 1) & (np.abs(z[j] - F4(d.z)) < F4(d.deep)))
        return j[on], np.sqrt(dd[on]) / F4(d.r)

    def _apply_shadow(self, d: Decal, box, c0, c1, light, flat, z, wx, wy) -> None:
        j, k = self._under(d, box, c0, c1, flat, z, wx, wy)
        if len(j):
            light[j] *= 1 - d.strength * np.minimum((1 - k) * 1.6, 1)

    def _apply_ring(self, d: Decal, box, c0, c1, out, flat, z, wx, wy) -> None:
        j, k = self._under(d, box, c0, c1, flat, z, wx, wy)
        j = j[(k > d.band[0]) & (k < d.band[1])]
        if len(j):
            w = U4(max(0.0, min(1.0, d.strength)) * 256)
            out[j] = blend(out[j], U4(256) - w, U4(d.color[0] << 16 | d.color[1] << 8 | d.color[2]), w)

    @staticmethod
    def _apply_stripe(d: Stripe, out, flat, wx, wy) -> None:
        """Both edges glow; between them bars run towards the far end."""
        dx, dy = d.x1 - d.x0, d.y1 - d.y0
        length = math.hypot(dx, dy)
        if length < 0.01:
            return
        dx, dy = dx / length, dy / length
        off = np.abs((wy - F4(d.y0)) * F4(dx) - (wx - F4(d.x0)) * F4(dy))
        j = np.flatnonzero(off < d.half)
        if not len(j):
            return
        along = (wx[j] - F4(d.x0)) * F4(dx) + (wy[j] - F4(d.y0)) * F4(dy)
        k = off[j] / F4(d.half)
        w = np.where(k > 0.8, F4(1.0), np.where((along - F4(d.march) + k * F4(d.half)) % F4(2.4) < 0.7, F4(0.7), F4(0.22)))
        w *= F4(max(0.0, min(1.0, d.strength)) * 256)
        w[flat[j] != 1] *= F4(0.35)                              # up the walls as well, but faintly
        w[(along < 0) | (along > length)] = 0
        w = w.astype(U4)
        out[j] = blend(out[j], U4(256) - w, U4(d.color[0] << 16 | d.color[1] << 8 | d.color[2]), w)

    def _firelight(self, glows, c0, c1, out, z, wx, wy) -> None:
        """Fires near the same spot add up; then their light falls on the picture, once for each colour."""
        H, n = self.h, len(out)
        for color in dict.fromkeys(d.color for d, _ in glows):
            total = self._f[9][:n]
            total.fill(0)
            for d, (a, b, y0, y1) in glows:
                if d.color != color:
                    continue
                part = slice(max(a, c0) - c0, min(b, c1) - c0), slice(y0, y1)
                shape = part[0].stop - part[0].start, y1 - y0
                k, e = (self._f[i][:shape[0] * shape[1]].reshape(shape) for i in (10, 11))
                k.fill(1.0)
                for pos, at in ((wx, d.x), (wy, d.y), (z, d.z)):
                    np.subtract(pos.reshape(-1, H)[part], F4(at), out=e)
                    e *= F4(1 / d.r)
                    e *= e
                    k -= e
                np.maximum(k, F4(0), out=k)
                k *= k
                total.reshape(-1, H)[part] += k
            j = np.flatnonzero(total > F4(0.004))
            if not len(j):
                continue
            k, c = np.minimum(total[j], F4(1)), out[j]                  # any more would only wash the colours out
            lit = [np.minimum(((c >> U4(at)) & U4(255)) * (1 + F4(gain * self.light.gloom) * k), F4(255)).astype(U4) << U4(at)
                   for at, gain in zip((16, 8, 0), color, strict=True)]
            out[j] = lit[0] | lit[1] | lit[2]

    def _beam(self, cam: Camera, d: Beam) -> None:
        """Light in the air: thickest where the line of sight comes closest to the middle of the cone."""
        boxes = [box for ball in d.balls() if (box := self._box(cam, ball)) is not None]
        if not boxes:
            return
        a, y0 = (min(box[i] for box in boxes) for i in (0, 2))
        b, y1 = (max(box[i] for box in boxes) for i in (1, 3))
        step = 2 if (b - a) * (y1 - y0) < 60000 else 4                  # it is soft: every few pixels will do
        f, sp, cp = self.focal(cam), math.sin(cam.pitch), math.cos(cam.pitch)
        cy, sy = math.cos(cam.yaw), math.sin(cam.yaw)
        lat = ((np.arange(a, b, step, dtype=F4) + F4(step / 2 - self.w / 2)) / F4(f))[:, None]
        up = ((F4(self.h / 2 - step / 2) - np.arange(y0, y1, step, dtype=F4)) / F4(f))[None, :]
        ahead, rise = F4(cp) - up * F4(sp), F4(sp) + up * F4(cp)
        ray = ahead * F4(cy) - lat * F4(sy), ahead * F4(sy) + lat * F4(cy), rise
        n = math.dist((d.x0, d.y0, d.z0), (d.x1, d.y1, d.z1)) or 1.0
        axis = (d.x1 - d.x0) / n, (d.y1 - d.y0) / n, (d.z1 - d.z0) / n
        away = d.x0 - cam.x, d.y0 - cam.y, d.z0 - cam.z                 # from the eye to the tip
        rr = lat * lat + ahead * ahead + rise * rise
        ra = sum(r * F4(c) for r, c in zip(ray, axis, strict=True))
        rw = sum(r * F4(c) for r, c in zip(ray, away, strict=True))
        aw = F4(sum(p * q for p, q in zip(axis, away, strict=True)))
        s = np.clip((ra * rw - rr * aw) / np.maximum(rr - ra * ra, F4(1e-6)), F4(0), F4(n))
        t = np.maximum((rw + s * ra) / rr, F4(0.05))                    # how far along the line of sight, as depth
        off = sum((r * t - F4(w) - s * F4(c)) ** 2 for r, w, c in zip(ray, away, axis, strict=True))
        wide = F4(d.r / n) * s + F4(0.12)
        k = np.maximum(F4(1) - off / (wide * wide), F4(0))
        k = k * k * k * (F4(1.6) - s * F4(1.0 / n)) * F4(d.strength * 256)     # a bright core, brightest near the tip
        np.minimum(k, F4(230), out=k)
        if not k.any():
            return
        k, t = (np.repeat(np.repeat(v, step, 0), step, 1)[:b - a, :y1 - y0] for v in (k, t))
        part = slice(a, b), slice(y0, y1)
        i, j = np.nonzero((k > 1) & (self.depth[part] > t))
        k, spot = k[i, j].astype(np.int32), self.frame[part]
        old = spot[i, j].astype(np.int32)
        old += ((np.asarray(d.color, np.int32) - old) * k[:, None]) >> 8
        spot[i, j] = old

    # ------------------------------------------------------------- sprites
    def _draw_sprites(self, cam: Camera, sprites, view, scenery, fires=()) -> None:
        boards = []
        for s in sprites:
            if isinstance(s, ScreenSprite):
                draw_picture(self.px, self.depth, view, self.world, s, self.fog)
            else:
                boards.append(s)
        lists = [scenery] if scenery is not None and len(scenery.items) else []
        if boards:
            lists.append(SpriteList(self.world, boards, self.light.figures, fires))
        draw_sprites(self.px, self.depth, cam, view, lists, self.focal(cam), self.fog, self.max_dist)

    # ------------------------------------------------------------- particles
    def draw_particles(self, cam: Camera, pts: np.ndarray, colors: np.ndarray, sizes: np.ndarray) -> None:
        """Splat particles (N, 3 world positions) as small squares with a depth test.

        ``sizes`` are world radii.
        """
        if len(pts) == 0:
            return
        W, H = self.w, self.h
        f = self.focal(cam)
        dirx, diry = math.cos(cam.yaw), math.sin(cam.yaw)
        cp, sp = math.cos(cam.pitch), math.sin(cam.pitch)
        rx, ry, rz = pts[:, 0] - cam.x, pts[:, 1] - cam.y, pts[:, 2] - cam.z
        ahead = rx * dirx + ry * diry
        depth = ahead * cp + rz * sp
        ok = np.flatnonzero(depth > 0.2)
        depth = depth[ok]
        k = f / depth
        x = W / 2 + (-rx * diry + ry * dirx)[ok] * k
        y = H / 2 - (rz * cp - ahead * sp)[ok] * k
        on = np.flatnonzero((x > -8) & (x < W + 8) & (y > -8) & (y < H + 8))
        if not len(on):
            return
        ok, depth, x, y = ok[on], depth[on], x[on], y[on]
        size = np.maximum(1, np.round(np.clip(sizes[ok] * k[on], 0.5, 6.0))).astype(np.intp)
        # one entry per pixel of every square
        n = size * size
        who = np.repeat(np.arange(len(n)), n)
        i, j = np.divmod(np.arange(len(who)) - np.repeat(np.cumsum(n) - n, n), size[who])
        X = x.astype(np.intp)[who] - (size // 2)[who] + i
        Y = y.astype(np.intp)[who] - (size // 2)[who] + j
        inside = np.flatnonzero((X >= 0) & (X < W) & (Y >= 0) & (Y < H))
        who, spot = who[inside], X[inside] * H + Y[inside]
        vis = np.flatnonzero(depth[who] < self.depth.ravel()[spot])
        self.px.ravel()[spot[vis]] = pack(colors[ok])[who[vis]]
