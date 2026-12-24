"""Billboards: the pictures of everything that is not part of the height map.

Colours are packed into 32-bit integers, ``0xAARRGGBB``; a pixel of a picture is opaque
when its top byte is set.  Red and blue can be dimmed with one multiplication (they stay
clear of each other), green with another.

Most of the hundred-odd sprites in view cover only a few pixels.  Those are drawn all
together: one list of all their pixels, one lookup in an atlas of all pictures.  Only the
large ones are drawn one by one.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from .config import SHADOW_DARKEN

F4 = np.float32
RB, G, OPAQUE = np.uint32(0xFF00FF), np.uint32(0x00FF00), np.uint32(0xFF000000)
SOFT = np.uint32(6 << 24)               # smoke thinner than this is not to be seen
SMALL = 1500                    # pixels up to which a sprite is drawn together with the others
ATLAS_LIMIT = 12_000_000        # pixels kept in the atlas before it is started afresh
WHITE = (1.0, 1.0, 1.0)
FIRELIGHT = (1.0, 0.80, 0.58)


def pack(rgb: np.ndarray) -> np.ndarray:
    """(..., 3) uint8 -> packed uint32."""
    c = rgb.astype(np.uint32)
    return (c[..., 0] << 16) | (c[..., 1] << 8) | c[..., 2]


def unpack(px: np.ndarray) -> np.ndarray:
    return np.stack([(px >> 16) & 255, (px >> 8) & 255, px & 255], -1).astype(np.uint8)


def blend(px, light, haze, fog):
    """``px * light + haze * fog`` with weights in 0..256 (whose sum may not exceed 256)."""
    rb = ((px & RB) * light + (haze & RB) * fog) >> 8
    g = ((px & G) * light + (haze & G) * fog) >> 8
    return (rb & RB) | (g & G)


class SpriteImage:
    """A picture with an opacity mask, indexed [u, v]."""

    def __init__(self, rgb: np.ndarray, mask: np.ndarray):
        self.packed = np.ascontiguousarray(np.where(mask, pack(np.asarray(rgb, np.uint8)) | OPAQUE, 0), np.uint32)
        self.w, self.h = self.packed.shape
        self.aspect = self.w / self.h
        self.spot = (-1, 0)                 # (which atlas, where in it)
        self.other = {}                     # the picture in other lights: {tone: picture}

    @property
    def rgb(self) -> np.ndarray:
        return unpack(self.packed)

    @property
    def mask(self) -> np.ndarray:
        return self.packed >= OPAQUE

    @classmethod
    def from_surface(cls, surface) -> "SpriteImage":
        import pygame
        rgb = pygame.surfarray.array3d(surface)
        try:
            mask = pygame.surfarray.array_alpha(surface) > 127
        except (ValueError, pygame.error):
            mask = np.ones(rgb.shape[:2], bool)
        return cls(rgb, mask)

    @classmethod
    def soft(cls, rgb: np.ndarray, alpha: np.ndarray) -> "SpriteImage":
        """A picture one can see through, for ``blend="soft"``: the top byte says how thick it is."""
        out = cls(rgb, np.zeros(alpha.shape, bool))
        out.packed = np.ascontiguousarray(pack(np.asarray(rgb, np.uint8)) & np.uint32(0xFFFFFF) | np.asarray(alpha, np.uint32) << np.uint32(24))
        return out

    def flipped(self) -> "SpriteImage":
        out = object.__new__(SpriteImage)
        out.packed = np.ascontiguousarray(self.packed[::-1])
        out.w, out.h, out.aspect, out.spot, out.other = self.w, self.h, self.aspect, (-1, 0), {}
        return out

    def toned(self, tone: tuple) -> "SpriteImage":
        """The picture as it looks in light of this colour (the last two are remembered)."""
        out = self.other.get(tone)
        if out is None:
            c = self.packed
            rgb = [np.minimum(((c >> np.uint32(at)) & np.uint32(255)) * F4(k), F4(255)).astype(np.uint32) << np.uint32(at)
                   for at, k in zip((16, 8, 0), tone, strict=True)]
            out = object.__new__(SpriteImage)
            out.packed = np.ascontiguousarray((c & OPAQUE) | rgb[0] | rgb[1] | rgb[2])
            out.w, out.h, out.aspect, out.spot, out.other = self.w, self.h, self.aspect, (-1, 0), {}
            if len(self.other) > 1:
                self.other.pop(next(iter(self.other)))
            self.other[tone] = out
        return out


@dataclass
class SpriteInstance:
    x: float
    y: float
    z: float                      # bottom of the sprite (absolute)
    height: float                 # world height of the sprite
    image: SpriteImage
    width: float | None = None    # world width (default: from the image aspect)
    shade: float = 1.0
    flash: float = 0.0            # 0..1 whiteness (hit flash)
    blend: str = "normal"         # normal | add | soft
    fullbright: bool = False      # ignore sun shadows (fire, magic)
    tag: object = None


@dataclass
class ScreenSprite:
    """A picture already drawn for this camera, with a depth for every pixel."""
    x: float                      # world position (for shade)
    y: float
    z: float
    x0: int                       # where it goes on the screen
    y0: int
    packed: np.ndarray            # (w, h) uint32, opaque where the top byte is set
    depth: np.ndarray             # (w, h) distance along the camera axis
    flash: float = 0.0
    tag: object = None

    @property
    def mask(self) -> np.ndarray:
        return self.packed >= OPAQUE


class _Atlas:
    """All pictures that were ever drawn small, one after the other."""

    def __init__(self):
        self.number = 0
        self.clear()

    def clear(self) -> None:
        self.number += 1
        self.px = np.zeros(1 << 18, np.uint32)
        self.used = 0

    def place(self, img: SpriteImage) -> int:
        number, at = img.spot
        if number == self.number:
            return at
        n = img.packed.size
        if self.used + n > ATLAS_LIMIT:
            self.clear()
        if self.used + n > len(self.px):
            self.px = np.concatenate([self.px, np.zeros(max(n, len(self.px)), np.uint32)])
        at = self.used
        self.px[at:at + n] = img.packed.ravel()
        self.used += n
        img.spot = (self.number, at)
        return at


ATLAS = _Atlas()


def light_on(world, s) -> float:
    """How brightly a sprite is lit where it stands."""
    if s.fullbright:
        return s.shade
    if world.indoors(s.x, s.y, s.z + 0.2):
        return s.shade * world.room_light(s.x, s.y)
    if world.shadow is not None and s.z + s.height * 0.6 < world.shadow_height(s.x, s.y):
        return s.shade * (SHADOW_DARKEN + 0.1)
    return s.shade


def firelight(s: SpriteInstance, fires) -> float:
    """How brightly the fires round something light it, 0..1."""
    z, best = s.z + min(1.0, s.height / 2), 0.0
    for f in fires:
        best = max(best, 1.0 - ((s.x - f.x) ** 2 + (s.y - f.y) ** 2 + (z - f.z) ** 2) / (f.r * f.r))
    return 0.0 if best < 0.12 else min(1.0, best * 1.15)


class SpriteList:
    """Sprites as columns of numbers.  Scenery that never changes keeps its list.

    ``tone`` is the colour of the light out of doors, ``fires`` are glows that people may stand in.
    """

    def __init__(self, world, sprites, tone: tuple = WHITE, fires=()):
        self.items = np.empty(len(sprites), object)
        self.items[:] = sprites
        self.images, rows = [], []
        for s in sprites:
            image, light = s.image, light_on(world, s)
            if tone != WHITE and not s.fullbright and not world.indoors(s.x, s.y, s.z + 0.2):
                k = firelight(s, fires) if fires else 0.0
                if k > 0.0:
                    image, light = image.toned(FIRELIGHT), max(light * min(tone), 0.42 + 0.58 * k)
                else:
                    image = image.toned(tone)
            self.images.append(image)
            rows.append((s.x, s.y, s.z, s.height, s.width if s.width is not None else s.height * s.image.aspect, light))
        self.data = np.asarray(rows, np.float64).reshape(-1, 6).T
        self.plain = np.fromiter((s.blend == "normal" and not s.flash for s in sprites), bool, len(sprites))
        self.atlas = -1
        self.pictures()

    def pictures(self) -> np.ndarray:
        """Where in the atlas each picture is, its width and its height."""
        while self.atlas != ATLAS.number:                               # placing them may start a new one
            self.atlas = ATLAS.number
            self._pictures = np.asarray([(ATLAS.place(img), img.w, img.h) for img in self.images],
                                        np.intp).reshape(-1, 3).T
        return self._pictures


def draw_sprites(px, depth, cam, view, lists, focal: float, fog_of, max_dist: float) -> None:
    """Draw upright billboards that turn with the yaw, seen through the tilted camera.

    ``px`` (packed colours) and ``depth`` are (W, H) arrays; ``view`` holds the directions
    of the pixels.
    """
    W, H = px.shape
    if not lists:
        return
    for _ in range(2):                                                  # the second list may push out the first
        pictures = [a.pictures() for a in lists]
    items, plain = np.concatenate([a.items for a in lists]), np.concatenate([a.plain for a in lists])
    images = [img for a in lists for img in a.images]
    pictures = np.concatenate(pictures, axis=1)
    x, y, z, height, width, light = np.concatenate([a.data for a in lists], axis=1)
    dirx, diry = math.cos(cam.yaw), math.sin(cam.yaw)
    cp, sp = math.cos(cam.pitch), math.sin(cam.pitch)
    rx, ry = x - cam.x, y - cam.y
    dist = rx * dirx + ry * diry
    near = np.flatnonzero((dist >= 0.2) & (dist <= max_dist))
    if not len(near):
        return
    rx, ry, dist, height, width, light = (a[near] for a in (rx, ry, dist, height, width, light))
    lateral = ry * dirx - rx * diry
    z0 = z[near] - cam.z
    z1 = z0 + height
    # rows of the top and bottom edge
    d0, d1 = dist * cp + z0 * sp, dist * cp + z1 * sp
    front0, front1 = d0 > 0.05, d1 > 0.05
    top = np.where(front1, H / 2 - (z1 * cp - dist * sp) / np.where(front1, d1, 1.0) * focal, 0.0 if sp < 0 else H)
    bot = np.where(front0, H / 2 - (z0 * cp - dist * sp) / np.where(front0, d0, 1.0) * focal, H if sp > 0 else 0.0)
    y0 = np.ceil(np.clip(top - 0.5, 0, H)).astype(np.intp)
    y1 = np.ceil(np.clip(bot - 0.5, 0, H)).astype(np.intp)
    ok = (front0 | front1) & (y0 < y1)
    # depth along the camera axis runs evenly through a tilted billboard; its extremes give the columns
    ahead = np.maximum(view["ahead"], 1e-3)
    e0, e1 = ahead[np.minimum(y0, H - 1)], ahead[np.maximum(y1 - 1, 0)]
    close, far = dist / np.maximum(e0, e1), dist / np.minimum(e0, e1)
    l0, l1 = lateral - width / 2, lateral + width / 2
    x0 = np.ceil(np.clip(W / 2 + np.minimum(l0 / close, l0 / far) * focal - 0.5, 0, W)).astype(np.intp)
    x1 = np.ceil(np.clip(W / 2 + np.maximum(l1 / close, l1 / far) * focal - 0.5, 0, W)).astype(np.intp)
    ok &= x0 < x1
    seen = np.flatnonzero(ok)
    if not len(seen):
        return
    seen = seen[np.argsort(-dist[seen], kind="stable")]                 # far to near
    fog = fog_of(np.hypot(dist, lateral))
    lit = np.minimum(256, light * (1 - fog) * 256).astype(np.uint32)
    fog = (fog * 256).astype(np.uint32)
    geo = (dist, l0, width, z1, height, x0, x1, y0, y1, lit, fog)
    plain = plain[near[seen]]
    large = ((x1 - x0) * (y1 - y0))[seen] > SMALL
    small = seen[plain & ~large]
    if len(small):
        _draw_together(px, depth, view, pictures[:, near[small]], [a[small] for a in geo])
    for i in np.concatenate([seen[plain & large], seen[~plain]]):
        _draw_alone(px, depth, view, items[near[i]], images[near[i]], [a[i] for a in geo])


def _draw_together(px, depth, view, pictures, geo) -> None:
    H = px.shape[1]
    dist, l0, width, z1, height, x0, x1, y0, y1, lit, fog = geo
    at = pictures[0]
    iw, ih = pictures[1:].astype(np.int32)
    # one entry per pixel of all their boxes
    w, h = x1 - x0, y1 - y0
    n = w * h
    who = np.repeat(np.arange(len(n)), n)
    i = np.arange(len(who)) - np.repeat(np.cumsum(n) - n, n)
    col, row = np.divmod(i.astype(np.int32), h.astype(np.int32)[who])
    col, row = col + x0[who], row + y0[who]
    spot = col * H + row
    d = (dist.astype(F4)[who]) / view["ahead1"][row]
    zbuf = depth.ravel()
    vis = np.flatnonzero(d < zbuf[spot])
    if not len(vis):
        return
    who, col, row, spot, d = who[vis], col[vis], row[vis], spot[vis], d[vis]
    tx = ((view["lat"][col] * d - l0.astype(F4)[who]) * (iw / width).astype(F4)[who]).astype(np.int32)
    ty = ((z1.astype(F4)[who] - view["rise"][row] * d) * (ih / height).astype(F4)[who]).astype(np.int32)
    np.clip(ty, 0, ih[who] - 1, out=ty)
    wide = iw[who]
    on = (tx >= 0) & (tx < wide)
    tx[~on] = 0
    c = ATLAS.px[at[who] + tx * ih[who] + ty]
    vis = np.flatnonzero(on & (c >= OPAQUE))
    who, spot = who[vis], spot[vis]
    f = fog[who]
    # from far to near, so that the nearest is written last
    px.ravel()[spot] = blend(c[vis], lit[who], view["haze"][spot], f)
    zbuf[spot] = d[vis]


def _draw_alone(px, depth, view, s: SpriteInstance, img: SpriteImage, geo) -> None:
    dist, l0, width, z1, height, x0, x1, y0, y1, lit, fog = geo
    d = (F4(dist) / view["ahead1"][y0:y1])
    zbuf = depth[x0:x1, y0:y1]
    if d.min() >= zbuf.max():
        return                                                          # completely behind walls
    ty = ((F4(z1) - view["rise"][y0:y1] * d) * F4(img.h / height)).astype(np.intp)
    np.clip(ty, 0, img.h - 1, out=ty)
    lat = view["lat"][x0:x1]
    half = px.shape[0] / 2
    if (d.max() / d.min() - 1.0) * max(abs(x0 - half), abs(x1 - half)) < 0.6:
        tx = ((lat * d[len(d) // 2] - F4(l0)) * F4(img.w / width)).astype(np.intp)
        np.clip(tx, 0, img.w - 1, out=tx)
        c = img.packed[tx][:, ty]
    else:
        txf = (lat[:, None] * d[None, :] - F4(l0)) * F4(img.w / width)
        tx = txf.astype(np.intp)
        off = (txf < 0) | (tx >= img.w)
        tx[off] = 0
        c = img.packed.ravel()[tx * img.h + ty]
        c[off] = 0
    region = px[x0:x1, y0:y1]
    if s.blend == "soft":                                               # hides nothing: smoke has no depth
        i = np.flatnonzero((c >= SOFT) & (d[None, :] < zbuf))
        c = c.ravel()[i]
        k = c >> np.uint32(24)
        haze = view["haze2"][x0:x1, y0:y1].ravel()[i] if fog else np.uint32(0)
        i, j = np.divmod(i, y1 - y0)
        region[i, j] = blend(region[i, j], np.uint32(256) - k, blend(c, lit, haze, fog), k)
        return
    on = (c >= OPAQUE) & (d[None, :] < zbuf)
    if s.blend == "add":
        a = region[on]
        add = c[on]
        rb = (a & RB) + ((((add & RB) * lit) >> 8) & RB)
        g = (a & G) + ((((add & G) * lit) >> 8) & G)
        # a channel that has run over into the next bit is full
        rb |= ((rb >> 8) & np.uint32(0x010001)) * np.uint32(255)
        g |= ((g >> 8) & np.uint32(0x000100)) * np.uint32(255)
        region[on] = (rb & RB) | (g & G)
        return
    if s.flash > 0:
        white = np.uint32(min(1.0, s.flash) * 256)
        c = blend(c, np.uint32(256) - white, np.uint32(0xFFFFFF), white)
    haze = view["haze2"][x0:x1, y0:y1] if fog else np.uint32(0)
    np.copyto(region, blend(c, lit, haze, fog), where=on)
    np.copyto(zbuf, d[None, :], where=on)


def draw_picture(px, depth, view, world, s: ScreenSprite, fog_of) -> None:
    area = np.s_[s.x0:s.x0 + s.packed.shape[0], s.y0:s.y0 + s.packed.shape[1]]
    zbuf = depth[area]
    # feet and bellies may sink into the ground a little
    on = np.nonzero((s.packed >= OPAQUE) & (s.depth < zbuf + F4(0.25)))
    if not len(on[0]):
        return
    c, d = s.packed[on], s.depth[on]
    if s.flash > 0:
        white = np.uint32(min(1.0, s.flash) * 256)
        c = blend(c, np.uint32(256) - white, np.uint32(0xFFFFFF), white)
    light = SHADOW_DARKEN + 0.1 if world.shadow is not None and s.z < world.shadow_height(s.x, s.y) else 1.0
    fog = fog_of(d)
    px[area][on] = blend(c, ((1 - fog) * F4(light * 256)).astype(np.uint32), view["haze2"][area][on],
                         (fog * 256).astype(np.uint32))
    zbuf[on] = np.minimum(zbuf[on], d)
