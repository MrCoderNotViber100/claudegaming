"""The heightmap world: per-cell heights and materials plus spatial queries.

Arrays are indexed ``[x, y]``.  Every cell is a solid column from -infinity up to
``heights[x, y]``.  Cells can also be *hollow*: they then have a gap between
``floor[x, y]`` and ``ceil[x, y]`` (a room, a doorway, a window) underneath the solid
roof that reaches up to ``heights``.  A cell may carry a standing ``crop``: ``heights``
includes it (so it is drawn and casts a shadow) but people wade through it.  Queries without a ``z`` treat hollow cells as
solid, so rooftops work the same whether or not there is a room below.  Round props
(trees, wells, the dragon) are registered as vertical cylinder colliders.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from .config import BODY_HEIGHT, BORDER_HEIGHT, SHADOW_RES, SUN_AZIMUTH, SUN_ELEVATION
from .materials import LIQUIDS, M


@dataclass(eq=False)
class Collider:
    x: float
    y: float
    r: float
    top: float          # absolute z of the collider's top
    active: bool = True


class World:
    def __init__(self, w: int, h: int):
        self.w = w
        self.h = h
        self.heights = np.zeros((w, h), np.float32)
        self.face = np.full((w, h), int(M.STONE_BRICK), np.uint8)
        self.top = np.full((w, h), int(M.GRASS), np.uint8)
        self.crop = np.zeros((w, h), np.float32)     # how much of ``heights`` is a standing crop
        # hollow cells: rooms, doorways and windows under a roof
        self.hollow = np.zeros((w, h), bool)
        self.floor = np.zeros((w, h), np.float32)
        self.ceil = np.zeros((w, h), np.float32)
        self.floor_mat = np.full((w, h), int(M.PLANKS), np.uint8)
        self.ceil_mat = np.full((w, h), int(M.PLANKS), np.uint8)
        self.inner = np.full((w, h), int(M.PLASTER), np.uint8)   # wall faces seen from indoors
        self.shut = np.full((w, h), int(M.TIMBER_DOOR), np.uint8)  # openings seen from afar
        self.indoor_light = None    # per shadow-map sample brightness of rooms
        self.colliders: list[Collider] = []
        self._col_grid: dict[tuple[int, int], list[Collider]] = {}
        self.shadow = None
        self.shadow_res = SHADOW_RES
        self.version = 0            # bumped whenever geometry changes

    # ------------------------------------------------------------------ edits
    def set_rect(self, x0: int, y0: int, x1: int, y1: int, height: float,
                 face: int | None = None, top: int | None = None) -> None:
        """Fill cells [x0, x1) x [y0, y1) (clipped to the map)."""
        x0, x1 = max(0, int(x0)), min(self.w, int(x1))
        y0, y1 = max(0, int(y0)), min(self.h, int(y1))
        if x0 >= x1 or y0 >= y1:
            return
        self.heights[x0:x1, y0:y1] = height
        self.crop[x0:x1, y0:y1] = 0.0
        self.hollow[x0:x1, y0:y1] = False
        if face is not None:
            self.face[x0:x1, y0:y1] = int(face)
        if top is not None:
            self.top[x0:x1, y0:y1] = int(top)
        self.version += 1

    def set_cell(self, x: int, y: int, height: float, face: int | None = None,
                 top: int | None = None) -> None:
        self.set_rect(x, y, x + 1, y + 1, height, face, top)

    def plant(self, x0: int, y0: int, x1: int, y1: int, crop: float, face: int, top: int) -> None:
        """Grow a crop on cells [x0, x1) x [y0, y1), whatever the lie of the land."""
        area = (slice(max(0, int(x0)), min(self.w, int(x1))), slice(max(0, int(y0)), min(self.h, int(y1))))
        self.heights[area] += crop - self.crop[area]
        self.crop[area] = crop
        self.face[area] = int(face)
        self.top[area] = int(top)
        self.version += 1

    def carve(self, x0: int, y0: int, x1: int, y1: int, floor: float, ceil: float,
              floor_mat: int | None = None, ceil_mat: int | None = None) -> None:
        """Hollow out cells [x0, x1) x [y0, y1) between ``floor`` and ``ceil``."""
        x0, x1 = max(0, int(x0)), min(self.w, int(x1))
        y0, y1 = max(0, int(y0)), min(self.h, int(y1))
        if x0 >= x1 or y0 >= y1:
            return
        self.hollow[x0:x1, y0:y1] = True
        self.floor[x0:x1, y0:y1] = floor
        self.ceil[x0:x1, y0:y1] = ceil
        if floor_mat is not None:
            self.floor_mat[x0:x1, y0:y1] = int(floor_mat)
        if ceil_mat is not None:
            self.ceil_mat[x0:x1, y0:y1] = int(ceil_mat)
        self.version += 1

    def add_collider(self, x: float, y: float, r: float, top: float) -> Collider:
        c = Collider(float(x), float(y), float(r), float(top))
        self.colliders.append(c)
        for cx in range(int(math.floor(x - r)), int(math.floor(x + r)) + 1):
            for cy in range(int(math.floor(y - r)), int(math.floor(y + r)) + 1):
                self._col_grid.setdefault((cx, cy), []).append(c)
        return c

    def _collider_cells(self, x: float, y: float, r: float):
        for cx in range(int(math.floor(x - r)), int(math.floor(x + r)) + 1):
            for cy in range(int(math.floor(y - r)), int(math.floor(y + r)) + 1):
                yield cx, cy

    def move_collider(self, c: Collider, x: float, y: float, top: float | None = None) -> None:
        """Re-register a (moving) collider at a new position (and optional new top)."""
        old = set(self._collider_cells(c.x, c.y, c.r))
        new = set(self._collider_cells(x, y, c.r))
        for key in old - new:
            lst = self._col_grid.get(key)
            if lst:
                for i, other in enumerate(lst):
                    if other is c:
                        del lst[i]
                        break
        for key in new - old:
            self._col_grid.setdefault(key, []).append(c)
        c.x, c.y = float(x), float(y)
        if top is not None:
            c.top = float(top)

    def remove_collider(self, c: Collider) -> None:
        for key in self._collider_cells(c.x, c.y, c.r):
            lst = self._col_grid.get(key)
            if lst:
                for i, other in enumerate(lst):
                    if other is c:
                        del lst[i]
                        break
        for i, other in enumerate(self.colliders):
            if other is c:
                del self.colliders[i]
                break

    # ---------------------------------------------------------------- queries
    def in_bounds(self, cx: int, cy: int) -> bool:
        return 0 <= cx < self.w and 0 <= cy < self.h

    def cell_height(self, cx: int, cy: int) -> float:
        """Height of the ground, roof or wall top of a cell (a standing crop does not count)."""
        if 0 <= cx < self.w and 0 <= cy < self.h:
            return float(self.heights[cx, cy] - self.crop[cx, cy])
        return BORDER_HEIGHT

    def height_at(self, x: float, y: float) -> float:
        return self.cell_height(int(math.floor(x)), int(math.floor(y)))

    def top_at(self, x: float, y: float) -> int:
        cx, cy = int(math.floor(x)), int(math.floor(y))
        if self.in_bounds(cx, cy):
            return int(self.top[cx, cy])
        return int(M.ROCK)

    def liquid_at(self, x: float, y: float):
        t = self.top_at(x, y)
        return M(t) if t in LIQUIDS else None

    def surface_at(self, x: float, y: float, z: float) -> float:
        """The surface under a point at height z: a room's floor, else the ground or roof."""
        cx, cy = int(math.floor(x)), int(math.floor(y))
        if self.in_bounds(cx, cy) and self.hollow[cx, cy] and z < self.ceil[cx, cy]:
            return float(self.floor[cx, cy])
        return self.cell_height(cx, cy)

    def solid_at(self, x: float, y: float, z: float) -> bool:
        cx, cy = int(math.floor(x)), int(math.floor(y))
        if z >= self.cell_height(cx, cy):
            return False
        if self.in_bounds(cx, cy) and self.hollow[cx, cy]:
            return not (self.floor[cx, cy] <= z < self.ceil[cx, cy])
        return True

    def indoors(self, x: float, y: float, z: float) -> bool:
        cx, cy = int(math.floor(x)), int(math.floor(y))
        return bool(self.in_bounds(cx, cy) and self.hollow[cx, cy] and z < self.ceil[cx, cy])

    def ceiling_in_circle(self, x: float, y: float, r: float, z: float) -> float:
        """Lowest ceiling above a body at height z that overlaps the circle (inf outdoors)."""
        best = math.inf
        r2 = r * r
        for cx in range(int(math.floor(x - r)), int(math.floor(x + r)) + 1):
            for cy in range(int(math.floor(y - r)), int(math.floor(y + r)) + 1):
                if not self.in_bounds(cx, cy) or not self.hollow[cx, cy]:
                    continue
                nx = min(max(x, cx), cx + 1) - x
                ny = min(max(y, cy), cy + 1) - y
                if nx * nx + ny * ny < r2 and z < self.ceil[cx, cy]:
                    best = min(best, float(self.ceil[cx, cy]))
        return best

    def max_height_in_circle(self, x: float, y: float, r: float, z: float | None = None,
                             headroom: float = BODY_HEIGHT) -> float:
        """Highest obstacle (cell or collider) overlapping the circle at (x, y).

        With the body's feet height ``z``, hollow cells count as their floor when a
        body ``headroom`` tall fits under the ceiling; otherwise they are solid.
        """
        best = -1e9
        r2 = r * r
        x0, x1 = int(math.floor(x - r)), int(math.floor(x + r))
        y0, y1 = int(math.floor(y - r)), int(math.floor(y + r))
        for cx in range(x0, x1 + 1):
            nx = min(max(x, cx), cx + 1) - x
            for cy in range(y0, y1 + 1):
                ny = min(max(y, cy), cy + 1) - y
                if nx * nx + ny * ny < r2 or (cx == math.floor(x) and cy == math.floor(y)):
                    h = self.cell_height(cx, cy)
                    if (z is not None and self.in_bounds(cx, cy) and self.hollow[cx, cy]
                            and z + headroom <= self.ceil[cx, cy] + 0.02):
                        h = float(self.floor[cx, cy])
                    if h > best:
                        best = h
                cols = self._col_grid.get((cx, cy))
                if cols:
                    for c in cols:
                        if not c.active or c.top <= best:
                            continue
                        dx, dy = c.x - x, c.y - y
                        rr = c.r + r
                        if dx * dx + dy * dy < rr * rr:
                            best = c.top
        return best

    def line_of_sight(self, x0, y0, z0, x1, y1, z1, step: float = 0.25) -> bool:
        """True when the straight segment between the points clears all cells."""
        dx, dy, dz = x1 - x0, y1 - y0, z1 - z0
        dist = math.sqrt(dx * dx + dy * dy + dz * dz)
        n = max(1, int(dist / step))
        for i in range(1, n):
            t = i / n
            if self.solid_at(x0 + dx * t, y0 + dy * t, z0 + dz * t):
                return False
        return True

    # ---------------------------------------------------------------- shadows
    def compute_shadows(self, sun_azimuth: float = SUN_AZIMUTH,
                        sun_elevation: float = SUN_ELEVATION,
                        max_len: float = 26.0) -> None:
        """Build the sun 'shadow height' map (SHADOW_RES samples per cell).

        A point (x, y, z) is in shadow when z < shadow_height(x, y).  Only geometry
        inside the map casts shadows; shadows are limited to ``max_len`` metres.
        """
        res = self.shadow_res
        hs = np.repeat(np.repeat(self.heights, res, axis=0), res, axis=1)
        tan_e = math.tan(sun_elevation)
        dx, dy = math.cos(sun_azimuth), math.sin(sun_azimuth)
        steps = int(max_len * res)
        pad = steps + 2
        padded = np.pad(hs, pad, mode="constant", constant_values=-1e3)
        W, H = hs.shape
        shadow = np.full(hs.shape, -1e3, np.float32)
        last = None
        for k in range(1, steps + 1):
            sx = int(round(k * dx))
            sy = int(round(k * dy))
            if (sx, sy) == last:
                continue
            last = (sx, sy)
            t = math.hypot(sx, sy) / res
            sl = padded[pad + sx:pad + sx + W, pad + sy:pad + sy + H]
            np.maximum(shadow, sl - t * tan_e, out=shadow)
        self.shadow = shadow

    def light_rooms(self, rooms, ambient: float = 0.36) -> None:
        """Bake the brightness of rooms: ``rooms`` is a list of (x0, y0, x1, y1, lights)
        with lights (x, y, radius, strength), e.g. doors, windows, hearths and candles."""
        res = self.shadow_res
        light = np.full((self.w * res, self.h * res), 0.62, np.float32)
        for (x0, y0, x1, y1, lights) in rooms:
            xs = (np.arange(x0 * res, x1 * res) + 0.5) / res
            ys = (np.arange(y0 * res, y1 * res) + 0.5) / res
            val = np.full((len(xs), len(ys)), ambient, np.float32)
            for (lx, ly, r, k) in lights:
                d2 = (xs[:, None] - lx) ** 2 + (ys[None, :] - ly) ** 2
                val += k / (1.0 + d2 / (r * r))
            light[x0 * res:x1 * res, y0 * res:y1 * res] = 1.08 * (1.0 - np.exp(-1.35 * val))
        self.indoor_light = light

    def room_light(self, x: float, y: float) -> float:
        """Brightness of the room at (x, y), as baked by :meth:`light_rooms`."""
        lm = self.indoor_light
        if lm is None:
            return 0.62
        res = self.shadow_res
        return float(lm[min(max(int(x * res), 0), lm.shape[0] - 1), min(max(int(y * res), 0), lm.shape[1] - 1)])

    def shadow_height(self, x: float, y: float) -> float:
        if self.shadow is None:
            return -1e3
        res = self.shadow_res
        sx = min(max(int(x * res), 0), self.shadow.shape[0] - 1)
        sy = min(max(int(y * res), 0), self.shadow.shape[1] - 1)
        return float(self.shadow[sx, sy])
