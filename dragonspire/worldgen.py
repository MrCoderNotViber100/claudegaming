"""Builds the walled town of Eldmoor, its countryside and the Dragonspire crags.

Map overview (176 x 128 cells, x = east, y = south)::

      mountains all around the edge
      NW pine forest            the Dragonspire crags + the dragon's arena (110, 16)
      west     | OLD TOWN x34..94, y40..100  | NEW QUARTER x94..138       | east meadow +
      forest   |  keep (north), chapel (west)|  fountain court (centre)   | ruined watchtower
               |  market square (centre)     |  library, inn, bakery      | (outside the
               |  freerunner guild (east)    |  rows of town houses       |  east gate)
      farms + windmill (south-west), river with bridges (south)

The old east wall still stands between the two halves of the town; arches lead through
it.  Every house is hollow: a doorway, windows, furniture and a fire inside.

The stairs to the dragon's lair start outside the north gate, which stays shut
(an iron portcullis) until Lord Aldric orders it opened.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field

import numpy as np

from .materials import M
from .world import World

MAP_W, MAP_H = 176, 128
TOWN = (34, 40, 138, 100)      # outer walls: x0, y0, x1, y1
OLD_EAST = 94                 # the old town's east wall ends here
ARENA = (110.5, 16.5)
ARENA_FLOOR = 8.0
ARENA_R = 11.0
WALL_H = 6.5


@dataclass
class Prop:
    kind: str
    x: float
    y: float
    z: float
    height: float
    radius: float = 0.0          # collider radius (0 = walk-through)


@dataclass
class Town:
    world: World
    spawn: tuple                 # (x, y, z, yaw)
    poi: dict
    props: list
    paths: dict = field(default_factory=dict)
    houses: list = field(default_factory=list)       # (x0, y0, x1, y1, height)
    gate_cells: list = field(default_factory=list)
    tower_tops: list = field(default_factory=list)   # arena ballista spots (x, y, z)
    corner_towers: list = field(default_factory=list)  # town wall corner tower tops (x, y, z)
    gate_open: bool = False
    rooms: list = field(default_factory=list)        # interiors: dicts with kind, rect, door, out, treasure
    bounds: tuple = TOWN

    def open_north_gate(self) -> None:
        if self.gate_open:
            return
        for (x, y) in self.gate_cells:
            self.world.set_cell(x, y, 0.0, M.STONE_BRICK, M.COBBLE)
        self.gate_open = True
        self.world.compute_shadows()

    def close_north_gate(self) -> None:
        for (x, y) in self.gate_cells:
            self.world.set_cell(x, y, 6.0, M.IRON_BARS, M.STONE_BRICK)
        self.gate_open = False


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------

def _smooth_noise(w, h, cells, seed):
    rng = np.random.default_rng(seed)
    g = rng.random((cells + 1, cells + 1))
    xs = np.linspace(0, cells, w, endpoint=False)
    ys = np.linspace(0, cells, h, endpoint=False)
    xi = xs.astype(int)
    yi = ys.astype(int)
    fx = xs - xi
    fy = ys - yi
    fx = (fx * fx * (3 - 2 * fx))[:, None]
    fy = (fy * fy * (3 - 2 * fy))[None, :]
    a = g[np.ix_(xi, yi)]
    b = g[np.ix_(xi + 1, yi)]
    c = g[np.ix_(xi, yi + 1)]
    d = g[np.ix_(xi + 1, yi + 1)]
    return (a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy


def _crenellate(w: World, x0, y0, x1, y1, base_h, merlon=0.75, face=M.STONE_BRICK):
    """Raise alternating rim cells of a rectangle to form battlements."""
    for x in range(x0, x1):
        for y in range(y0, y1):
            rim = x in (x0, x1 - 1) or y in (y0, y1 - 1)
            if rim and (x + y) % 2 == 0:
                w.set_cell(x, y, base_h + merlon, face, M.STONE_BRICK)


class _Builder:
    def __init__(self, seed: int):
        self.rng = random.Random(seed)
        self.w = World(MAP_W, MAP_H)
        self.props: list[Prop] = []
        self.poi: dict = {}
        self.houses: list = []
        self.reserved = np.zeros((MAP_W, MAP_H), bool)   # no props here
        self.paths: dict = {}
        self.rooms: list = []
        self.door_fronts: set = set()     # keep these cells clear

    # ---------------------------------------------------------------- terrain
    def terrain(self):
        w = self.w
        w.set_rect(0, 0, MAP_W, MAP_H, 0.0, M.DIRT, M.GRASS)
        # gentle hills outside the walls (quantised, slopes <= 0.25 per cell)
        n = _smooth_noise(MAP_W, MAP_H, 8, 11)
        hills = np.round(np.clip((n - 0.45) * 4.0, 0, 1.5) / 0.25) * 0.25
        xx, yy = np.meshgrid(np.arange(MAP_W), np.arange(MAP_H), indexing="ij")
        town = (xx >= 30) & (xx < TOWN[2] + 4) & (yy >= 36) & (yy < 104)
        hills[town] = 0.0
        hills[14:35, 87:101] = 0.0               # level ground for the mill and farmhouse
        # limit neighbour differences to 0.25 so everything stays walkable
        for _ in range(6):
            lo = np.minimum.reduce([np.roll(hills, s, a) for s in (-1, 1) for a in (0, 1)])
            hills = np.minimum(hills, lo + 0.25)
        w.heights[:] = hills.astype(np.float32)
        # mountains around the edge
        edge = np.minimum.reduce([xx, yy, MAP_W - 1 - xx, MAP_H - 1 - yy]).astype(float)
        m = _smooth_noise(MAP_W, MAP_H, 14, 5)
        peaks = _smooth_noise(MAP_W, MAP_H, 9, 21)
        mount = np.clip(10.5 - edge, 0, None) * (1.1 + 1.9 * peaks) + (m - 0.5) * 5.0
        mount = np.where(edge < 10.5, np.maximum(mount, 0), 0)
        mount = np.round(mount / 0.5) * 0.5
        sel = mount > w.heights
        w.heights[sel] = mount[sel]
        w.face[sel] = M.ROCK
        w.top[sel] = np.where(mount[sel] > 15, M.SNOW, np.where(mount[sel] > 7, M.ROCK, M.GRASS))
        w.version += 1

    def crags(self):
        """The Dragonspire massif and the dragon's arena (north-east)."""
        w = self.w
        cx, cy = ARENA
        xx, yy = np.meshgrid(np.arange(MAP_W) + 0.5, np.arange(MAP_H) + 0.5, indexing="ij")
        r = np.hypot(xx - cx, yy - cy)
        noise = _smooth_noise(MAP_W, MAP_H, 20, 9)
        rim = ARENA_FLOOR + (r - ARENA_R) * 1.9 + (noise - 0.5) * 3.0
        rim = np.minimum(rim, (37.7 - yy) * 6.0)             # sheer cliffs end short of the town wall
        rim = np.round(rim / 0.5) * 0.5
        zone = (r >= ARENA_R) & (r < 24)
        sel = zone & (rim > w.heights)
        w.heights[sel] = rim[sel]
        w.face[sel] = M.ROCK
        w.top[sel] = np.where(rim[sel] > 15, M.SNOW, M.ROCK)
        floor = r < ARENA_R
        w.heights[floor] = ARENA_FLOOR
        w.face[floor] = M.DARK_STONE
        w.top[floor] = np.where(noise[floor] > 0.55, M.SCORCHED, M.DARK_STONE)
        w.version += 1
        # lava pools
        for (lx, ly) in ((104, 12), (116, 20), (108, 22), (114, 10)):
            w.set_rect(lx, ly, lx + 2, ly + 2, ARENA_FLOOR - 0.3, M.DARK_STONE, M.LAVA)
        # the dragon's perch: a rock spire at the north edge of the arena
        w.set_rect(109, 4, 112, 7, 19.0, M.ROCK, M.ROCK)
        # four ruined towers with rubble stairs, ballistae on top
        tops = []
        for i, (dx, dy) in enumerate(((-6, -6), (6, -6), (-6, 6), (6, 6))):
            tx, ty = int(cx + dx) - 1, int(cy + dy) - 1
            top = ARENA_FLOOR + 6.0
            w.set_rect(tx, ty, tx + 3, ty + 3, top, M.DARK_STONE, M.STONE_BRICK)
            _crenellate(w, tx, ty, tx + 3, ty + 3, top, 0.7, M.DARK_STONE)
            w.set_cell(tx + 1, ty + 1, top, M.DARK_STONE, M.STONE_BRICK)
            # rubble steps leading up on the side facing the arena centre
            # rubble climb: 3 blocks stepping toward the tower along x
            bx = tx + (3 if dx < 0 else -1)
            for k, hh in enumerate((4.6, 3.2, 1.6)):
                x = bx + (k if dx < 0 else -k)
                w.set_rect(x, ty + 1, x + 1, ty + 2, ARENA_FLOOR + hh, M.MOSSY_STONE, M.STONE_BRICK)
            tops.append((tx + 1.5, ty + 1.5, top))
        self.tower_tops = tops
        # stair canyon from outside the north gate up to the arena (19 steps of 0.4 m)
        path = []
        n_steps = 19
        for i in range(n_steps):
            x = 87 + i
            h = round(ARENA_FLOOR * (i + 1) / (n_steps + 1), 2)
            w.set_rect(x, 29, x + 1, 33, h, M.STONE_BRICK, M.COBBLE)
            w.set_rect(x, 28, x + 1, 29, h + 1.1, M.STONE_BRICK, M.STONE_BRICK)
            w.set_rect(x, 33, x + 1, 34, h + 1.1, M.STONE_BRICK, M.STONE_BRICK)
            path.append((x, 31))
        # level causeway turning north into the arena
        w.set_rect(106, 24, 111, 33, ARENA_FLOOR, M.DARK_STONE, M.COBBLE)
        w.set_rect(105, 24, 106, 28, ARENA_FLOOR + 1.1, M.STONE_BRICK, M.STONE_BRICK)
        w.set_rect(111, 24, 112, 33, ARENA_FLOOR + 1.1, M.STONE_BRICK, M.STONE_BRICK)
        w.set_rect(106, 33, 112, 34, ARENA_FLOOR + 1.1, M.STONE_BRICK, M.STONE_BRICK)
        for y in range(32, 24, -1):
            path.append((108, y))
        path.append((int(cx), int(cy)))
        self.paths["dragon_stairs"] = path
        self.poi["arena_center"] = (cx, cy)
        self.poi["arena_entrance"] = (108.5, 26.5)
        self.poi["stairs_base"] = (87.5, 31.0)
        self.poi["dragon_perch"] = (110.5, 5.5)

    def river(self):
        w = self.w
        for x in range(0, MAP_W):
            yc = 108.5 + 2.2 * math.sin(x / 9.0) + 1.0 * math.sin(x / 3.7)
            for y in range(int(yc) - 2, int(yc) + 3):
                if w.heights[x, y] > 6:
                    continue
                d = abs(y + 0.5 - yc)
                if d < 1.6:
                    w.set_cell(x, y, -0.5, M.DIRT, M.WATER)
                elif d < 2.6:
                    w.set_cell(x, y, 0.0, M.DIRT, M.SAND)
        # bridges (south road and east road)
        for bx in (62, 100, 150):
            for y in range(102, 116):
                if w.top[bx + 1, y] in (M.WATER, M.SAND):
                    w.set_rect(bx, y, bx + 4, y + 1, 0.2, M.PLANKS, M.PLANKS)
                    w.set_cell(bx, y, 1.0, M.PLANKS, M.PLANKS)
                    w.set_cell(bx + 3, y, 1.0, M.PLANKS, M.PLANKS)
        self.poi["bridge_south"] = (64.0, 108.5)

    def roads_outside(self):
        w = self.w
        # south road from the gate to the mountains
        for y in range(100, 121):
            for x in range(62, 66):
                if w.top[x, y] not in (M.WATER, M.PLANKS) and w.heights[x, y] < 3:
                    w.set_cell(x, y, 0.0, M.DIRT, M.DIRT)
        # road from the north gate up to the stairs
        for y in range(29, 40):
            for x in range(83, 88):
                w.set_cell(x, y, 0.0, M.DIRT, M.DIRT)
        self.reserved[83:88, 29:40] = True
        # east road to the meadow
        for x in range(TOWN[2], 163):
            for y in range(70, 73):
                if w.heights[x, y] < 3:
                    w.set_cell(x, y, 0.0, M.DIRT, M.DIRT)

    # ---------------------------------------------------------------- town
    def _wall_ring(self, x0, y0, x1, y1):
        """A rectangle of 2-cell thick walls with corner towers around bare ground."""
        w = self.w
        w.set_rect(x0, y0, x1, y1, 0.0, M.DIRT, M.GRASS)
        w.set_rect(x0 + 2, y0 + 2, x1 - 2, y1 - 2, 0.0, M.DIRT, M.DIRT)
        # the inner row is the wall-walk, the outer row is crenellated
        for (ax0, ay0, ax1, ay1) in ((x0, y0, x1, y0 + 2), (x0, y1 - 2, x1, y1),
                                     (x0, y0, x0 + 2, y1), (x1 - 2, y0, x1, y1)):
            w.set_rect(ax0, ay0, ax1, ay1, WALL_H, M.STONE_BRICK, M.STONE_BRICK)
        for x in range(x0, x1):
            if x % 2 == 0:
                w.set_cell(x, y0, WALL_H + 0.8, M.STONE_BRICK, M.STONE_BRICK)
                w.set_cell(x, y1 - 1, WALL_H + 0.8, M.STONE_BRICK, M.STONE_BRICK)
        for y in range(y0, y1):
            if y % 2 == 0:
                w.set_cell(x0, y, WALL_H + 0.8, M.STONE_BRICK, M.STONE_BRICK)
                w.set_cell(x1 - 1, y, WALL_H + 0.8, M.STONE_BRICK, M.STONE_BRICK)
        for (tx, ty) in ((x0 - 1, y0 - 1), (x1 - 5, y0 - 1), (x0 - 1, y1 - 5), (x1 - 5, y1 - 5)):
            w.set_rect(tx, ty, tx + 6, ty + 6, 10.0, M.CASTLE_WINDOW, M.STONE_BRICK)
            _crenellate(w, tx, ty, tx + 6, ty + 6, 10.0)

    def walls(self):
        w = self.w
        tx0, y0, tx1, y1 = TOWN
        w.set_rect(tx0 - 2, y0 - 2, tx1 + 2, y1 + 2, 0.0, M.DIRT, M.GRASS)
        self._wall_ring(OLD_EAST - 2, y0, tx1, y1)
        # the old town last, so that its corner towers stand proud of the newer walls
        self._wall_ring(tx0, y0, OLD_EAST, y1)
        x1 = OLD_EAST
        # arches through the old wall
        for ay in (56, 84):
            w.carve(x1 - 2, ay, x1, ay + 3, 0.0, 4.2, M.COBBLE, M.STONE_BRICK)
            w.inner[x1 - 2:x1, ay - 1:ay + 4] = M.STONE_BRICK
            w.shut[x1 - 2:x1, ay:ay + 3] = M.DARK_STONE
        # south gate with gatehouse towers
        w.set_rect(62, y1 - 2, 66, y1, WALL_H, M.STONE_BRICK, M.STONE_BRICK)
        w.carve(62, y1 - 2, 66, y1, 0.0, 4.4, M.COBBLE, M.STONE_BRICK)
        w.inner[61:67, y1 - 2:y1] = M.STONE_BRICK
        w.shut[62:66, y1 - 2:y1] = M.DARK_STONE
        for gx in (58, 66):
            w.set_rect(gx, y1 - 3, gx + 4, y1 + 1, 9.0, M.CASTLE_WINDOW, M.STONE_BRICK)
            _crenellate(w, gx, y1 - 3, gx + 4, y1 + 1, 9.0)
        # north gate (portcullis) east of the keep
        self.gate_cells = [(x, y) for x in range(84, 87) for y in range(y0, y0 + 2)]
        for (gx, gy) in self.gate_cells:
            w.set_cell(gx, gy, 6.0, M.IRON_BARS, M.STONE_BRICK)
        for gx in (81, 87):
            w.set_rect(gx, y0 - 1, gx + 3, y0 + 3, 8.5, M.CASTLE_WINDOW, M.STONE_BRICK)
            _crenellate(w, gx, y0 - 1, gx + 3, y0 + 3, 8.5)
        # east gate, out of the new quarter
        w.carve(tx1 - 2, 70, tx1, 73, 0.0, 4.2, M.COBBLE, M.STONE_BRICK)
        w.inner[tx1 - 2:tx1, 69:74] = M.STONE_BRICK
        w.shut[tx1 - 2:tx1, 70:73] = M.DARK_STONE
        for gy in (67, 73):
            w.set_rect(tx1 - 3, gy, tx1 + 1, gy + 3, 9.0, M.CASTLE_WINDOW, M.STONE_BRICK)
            _crenellate(w, tx1 - 3, gy, tx1 + 1, gy + 3, 9.0)
        self.poi["east_gate"] = (float(tx1 - 1), 71.5)
        self.poi["south_gate"] = (64.0, 99.0)
        self.poi["north_gate"] = (85.5, 41.0)
        # stairs up to the wall walk (inside, west of the south gate and east of it)
        for i in range(15):
            h = round(min(WALL_H, 0.43 * (i + 1)), 2)
            w.set_rect(57 - i, 96, 58 - i, 98, h, M.STONE_BRICK, M.STONE_BRICK)
            w.set_rect(70 + i, 96, 71 + i, 98, h, M.STONE_BRICK, M.STONE_BRICK)
            w.set_rect(117 + i, 96, 118 + i, 98, h, M.STONE_BRICK, M.STONE_BRICK)
        self.reserved[40:95, 95:100] = True
        self.reserved[116:136, 95:100] = True
        self.poi["wall_stairs"] = (57.5, 97.0)

    def streets(self):
        w = self.w
        cob = lambda x0, y0, x1, y1: w.set_rect(x0, y0, x1, y1, 0.0, M.DIRT, M.COBBLE)
        cob(62, 56, 66, 98)        # main street
        cob(36, 84, 92, 87)        # cross street
        cob(36, 56, 92, 59)        # road in front of the keep
        cob(46, 59, 49, 98)        # west road
        cob(79, 59, 82, 98)        # east road
        cob(82, 42, 87, 59)        # lane to the north gate
        cob(54, 64, 74, 78)        # market square
        cob(36, 92, 92, 96)        # inner ring road along the south wall
        for (x0, y0, x1, y1) in ((62, 56, 66, 98), (36, 84, 92, 87), (36, 56, 92, 59),
                                 (46, 59, 49, 98), (79, 59, 82, 98), (82, 42, 87, 59),
                                 (54, 64, 74, 78)):
            self.reserved[x0:x1, y0:y1] = True
        self.poi["market_square"] = (64.0, 74.5)
        # the new quarter: two streets from the arches, an avenue and the fountain court
        for (x0, y0, x1, y1) in ((94, 56, 136, 59), (94, 84, 136, 87), (112, 42, 116, 66), (112, 78, 116, 98),
                                 (104, 66, 125, 79), (125, 70, 136, 73)):
            cob(x0, y0, x1, y1)
            self.reserved[x0:x1, y0:y1] = True
        self.poi["fountain_court"] = (114.5, 72.5)

    def room(self, kind, rect, inner, doors, out, ceil=2.8, floor=0.0, door_h=2.25, stone=False,
             floor_mat=None, ceil_mat=None, wall_mat=None):
        """Hollow out ``inner`` within the building ``rect`` and open its door cells.

        ``out`` is the direction from the doors to the street.
        """
        w = self.w
        floor_mat = floor_mat if floor_mat is not None else (M.FLAGSTONE if stone else M.FLOORBOARDS)
        x0, y0, x1, y1 = rect
        w.inner[x0:x1, y0:y1] = wall_mat if wall_mat is not None else M.PLASTER
        w.carve(*inner, floor, ceil, floor_mat, ceil_mat if ceil_mat is not None else M.CEILING)
        for (dx, dy) in doors:
            w.carve(dx, dy, dx + 1, dy + 1, floor, door_h, floor_mat, M.PLANKS)
            w.shut[dx, dy] = M.STONE_DOOR if stone else M.TIMBER_DOOR
            for k in (1, 2):
                self.door_fronts.add((dx + out[0] * k, dy + out[1] * k))
        r = dict(kind=kind, rect=tuple(rect), inner=tuple(inner), door=doors[len(doors) // 2], doors=list(doors),
                 out=out, ceil=ceil, floor=floor, stone=stone, lights=[], treasure=[])
        self.rooms.append(r)
        return r

    def house(self, x0, y0, x1, y1, h, style=None, door_side="s"):
        w = self.w
        rng = self.rng
        style = style or rng.choice(["timber", "timber", "timber", "stone"])
        roof = rng.choice([M.ROOF_RED, M.ROOF_RED, M.THATCH, M.ROOF_SLATE]) if style == "timber" \
            else rng.choice([M.ROOF_SLATE, M.ROOF_RED])
        w.set_rect(x0, y0, x1, y1, h, M.TIMBER if style == "timber" else M.STONE_BRICK, roof)
        for x in range(x0, x1):
            for y in range(y0, y1):
                edge = x in (x0, x1 - 1) or y in (y0, y1 - 1)
                if not edge:
                    continue
                if style == "timber":
                    mat = M.TIMBER_WINDOW if rng.random() < 0.55 else M.TIMBER
                else:
                    mat = M.CASTLE_WINDOW if rng.random() < 0.4 else M.STONE_BRICK
                w.face[x, y] = mat
        # a doorway on the street side, and a room behind it
        cx, cy = (x0 + x1) // 2, (y0 + y1) // 2
        door, out = {"s": ((cx, y1 - 1), (0, 1)), "n": ((cx, y0), (0, -1)),
                     "e": ((x1 - 1, cy), (1, 0)), "w": ((x0, cy), (-1, 0))}[door_side]
        ceil = round(min(2.8, h - 0.7), 2)
        self.room("house", (x0, y0, x1, y1), (x0 + 1, y0 + 1, x1 - 1, y1 - 1), [door], out, ceil=ceil,
                  door_h=2.25, stone=style != "timber")
        w.face[door] = M.TIMBER if style == "timber" else M.STONE_BRICK
        # chimney
        if rng.random() < 0.6 and x1 - x0 >= 3 and y1 - y0 >= 3:
            cx = rng.randrange(x0 + 1, x1 - 1)
            cy = rng.randrange(y0 + 1, y1 - 1)
            self.stack(cx, cy, h + 1.3)
        self.houses.append((x0, y0, x1, y1, h))
        self.reserved[x0:x1, y0:y1] = True

    def stack(self, x, y, top):
        """Raise a chimney on a roof, leaving any room below it alone."""
        w = self.w
        w.heights[x, y] = top
        w.face[x, y] = w.top[x, y] = M.STONE_BRICK
        w.version += 1

    def row_of_houses(self, x0, y0, x1, y1, axis, door_side, hmin=3.5, hmax=6.0, lo=5, hi=7):
        """Fill a strip with houses separated by 1-2 cell alleys."""
        rng = self.rng
        pos = x0 if axis == "x" else y0
        end = x1 if axis == "x" else y1
        while end - pos >= lo:
            left = end - pos
            size = rng.randint(lo, hi)
            if left <= hi + 2 or left < 2 * lo + 1:
                size = left                          # the last house takes what remains
            else:
                size = min(size, left - lo - 1)
            h = round(rng.uniform(hmin, hmax) * 2) / 2
            if axis == "x":
                self.house(pos, y0, pos + size, y1, h, door_side=door_side)
            else:
                self.house(x0, pos, x1, pos + size, h, door_side=door_side)
            pos += size + rng.choice([1, 1, 2])

    def buildings(self):
        w = self.w
        # ---- the keep (north centre)
        w.set_rect(50, 42, 78, 55, 9.0, M.CASTLE_WINDOW, M.STONE_BRICK)
        _crenellate(w, 50, 42, 78, 55, 9.0, 0.8)
        w.set_rect(58, 45, 70, 53, 15.0, M.CASTLE_WINDOW, M.STONE_BRICK)
        _crenellate(w, 58, 45, 70, 53, 15.0, 0.9)
        for (tx, ty) in ((50, 42), (74, 42), (50, 51), (74, 51)):
            w.set_rect(tx, ty, tx + 4, ty + 4, 12.0, M.CASTLE_WINDOW, M.STONE_BRICK)
            _crenellate(w, tx, ty, tx + 4, ty + 4, 12.0)
        # the great hall: open doors, a carpet to the throne, pillars and banners
        hall = self.room("keep", (50, 42, 78, 55), (55, 46, 73, 54), [(x, 54) for x in range(62, 66)], (0, 1),
                         ceil=5.6, floor=0.3, door_h=3.6, stone=True, floor_mat=M.FLAGSTONE,
                         ceil_mat=M.CEILING, wall_mat=M.CARVED_STONE)
        for px in (59, 68):
            for py in (48, 51):
                w.set_cell(px, py, w.heights[px, py])        # solid again: a pillar
        w.carve(62, 46, 66, 48, 0.6, 5.6, M.MARBLE)          # the dais
        w.floor_mat[63:65, 48:55] = M.RUG
        w.floor_mat[63:65, 46:48] = M.RUG
        for bx in (57, 60, 67, 70):
            w.inner[bx, 45] = M.CLOTH_RED
        w.inner[54, 49:51] = M.HEARTH
        w.inner[73, 49:51] = M.HEARTH
        hall["lights"] += [(55.3, 50.0, 3.0, 0.7), (72.7, 50.0, 3.0, 0.7), (64.0, 54.0, 3.5, 0.9), (64.0, 47.5, 3.0, 0.5)]
        self.props.append(Prop("throne", 64.0, 46.5, 0.6, 1.9, 0.35))
        for (cx, cy) in ((61.5, 46.6), (66.5, 46.6)):
            self.props.append(Prop("candle", cx, cy, float(w.floor[int(cx), int(cy)]), 0.9, 0.0))
        for tx in (56, 70):
            w.carve(tx, 52, tx + 2, 53, 1.1, 5.6, M.TABLETOP)
            w.inner[tx:tx + 2, 52] = M.PLANKS
        hall["treasure"] += [(56.5, 47.0), (71.5, 47.0), (57.0, 52.5)]
        hall["done"] = True
        # banners / steps in front of the keep door
        w.set_rect(61, 55, 67, 56, 0.3, M.STONE_BRICK, M.MARBLE)
        self.reserved[50:78, 42:56] = True
        self.poi["keep_door"] = (64.0, 56.6)
        self.poi["keep_top"] = (64.0, 49.0)

        # ---- chapel with bell tower (west)
        w.set_rect(37, 64, 45, 80, 7.0, M.CHAPEL_STONE, M.ROOF_SLATE)
        for y in range(65, 79, 2):
            w.face[37, y] = M.STAINED_GLASS
            w.face[44, y] = M.STAINED_GLASS
        nave = self.room("chapel", (37, 64, 45, 80), (38, 65, 44, 79), [(40, 79), (41, 79)], (0, 1), ceil=6.0,
                         door_h=3.0, stone=True, wall_mat=M.CARVED_STONE)
        for y in range(65, 79, 2):
            for wx in (37, 44):
                w.inner[wx, y] = M.STAINED_GLASS
                nave["lights"].append((wx + 0.5, y + 0.5, 1.6, 0.28))
        w.floor_mat[40:42, 67:80] = M.RUG
        w.carve(38, 65, 44, 67, 0.3, 6.0, M.MARBLE)                       # chancel step and altar
        w.carve(40, 65, 42, 66, 1.2, 6.0, M.CLOTH_BLUE)
        w.inner[40:42, 65] = M.MARBLE
        for py in range(69, 77, 2):                                       # pews
            for (ax, bx) in ((38, 40), (42, 44)):
                w.carve(ax, py, bx, py + 1, 0.5, 6.0, M.PLANKS)
                w.inner[ax:bx, py] = M.PLANKS
        for cx in (40.4, 41.6):
            self.props.append(Prop("candle", cx, 65.5, 1.2, 0.5, 0.0))
        for (cx, cy) in ((38.5, 66.5), (43.5, 66.5)):
            self.props.append(Prop("candle", cx, cy, 0.3, 1.0, 0.0))
        nave["lights"] += [(41.0, 65.8, 2.5, 0.7), (41.0, 79.0, 2.5, 0.8)]
        nave["treasure"] += [(38.5, 77.5), (43.5, 77.5)]
        nave["done"] = True
        w.set_rect(38, 59, 43, 64, 18.0, M.CHAPEL_STONE, M.ROOF_SLATE)
        _crenellate(w, 38, 59, 43, 64, 18.0, 0.8, M.CHAPEL_STONE)
        w.set_cell(40, 61, 18.0, M.CHAPEL_STONE, M.GOLD)          # the bell platform
        # buttress ledges spiralling up the bell tower (parkour climb)
        ledges = [(43, 63, 8.6), (43, 62, 10.2), (43, 61, 11.8), (43, 60, 13.4), (43, 59, 15.0),
                  (42, 58, 16.6)]
        for (lx, ly, lh) in ledges:
            w.set_cell(lx, ly, lh, M.CHAPEL_STONE, M.STONE_BRICK)
        # builders' scaffolding up the chapel's east wall
        for (sx, sy, sh) in ((45, 71, 1.4), (45, 70, 2.8), (45, 69, 4.2), (45, 68, 5.6)):
            w.set_cell(sx, sy, sh, M.PLANKS, M.PLANKS)
        self.reserved[36:46, 57:84] = True
        self.poi["chapel_door"] = (40.5, 81.0)
        self.poi["bell_tower_top"] = (40.5, 61.5)
        self.poi["bell_tower_base"] = (45.5, 72.5)
        # graveyard south of the chapel
        for gx in range(38, 45, 2):
            for gy in (81, 83):
                self.props.append(Prop("grave", gx + 0.5, gy + 0.5, 0.0, 0.9, 0.25))

        # ---- forge (west of the square)
        w.set_rect(49, 65, 54, 71, 3.6, M.STONE_BRICK, M.ROOF_SLATE)
        self.room("forge", (49, 65, 54, 71), (50, 66, 53, 70), [(53, 69)], (1, 0), ceil=2.8, stone=True,
                  wall_mat=M.STONE_BRICK)
        w.set_rect(50, 66, 51, 67, 7.0, M.STONE_BRICK, M.SCORCHED)   # chimney above the furnace
        w.inner[50, 66] = M.HEARTH
        w.set_rect(54, 66, 55, 69, 1.0, M.STONE_BRICK, M.SCORCHED)   # anvil bench
        self.houses.append((49, 65, 54, 71, 3.6))
        self.reserved[49:55, 65:71] = True
        self.poi["forge"] = (55.6, 67.5)

        # ---- tavern "The Gilded Wyvern" (east of the square)
        w.set_rect(74, 64, 79, 74, 5.5, M.TIMBER, M.ROOF_RED)
        for y in range(64, 74):
            w.face[74, y] = M.TIMBER_WINDOW
        w.face[74, 68:70] = M.TIMBER
        bar = self.room("tavern", (74, 64, 79, 74), (75, 65, 78, 73), [(74, 68), (74, 69)], (-1, 0), ceil=3.0,
                        door_h=2.4)
        w.carve(76, 67, 78, 68, 1.0, 3.0, M.TABLETOP)                    # Greta's bar
        w.inner[76:78, 67] = M.CRATE
        w.inner[78, 65:67] = M.CUPBOARD
        w.inner[76:78, 64] = M.CUPBOARD
        w.inner[78, 70] = M.HEARTH
        for (tx, ty) in ((75, 71), (77, 72)):
            w.carve(tx, ty, tx + 1, ty + 1, 0.8, 3.0, M.TABLETOP)
            w.inner[tx, ty] = M.PLANKS
            self.props.append(Prop("candle", tx + 0.7, ty + 0.3, 0.8, 0.35, 0.0))
        self.props.append(Prop("stool", 76.4, 71.6, 0.0, 0.5, 0.0))
        self.props.append(Prop("stool", 76.5, 72.6, 0.0, 0.5, 0.0))
        self.props.append(Prop("barrel", 75.35, 65.4, 0.0, 1.0, 0.3))
        bar["lights"] += [(77.7, 70.5, 2.6, 0.8), (74.5, 69.0, 2.5, 0.8), (76.5, 66.5, 1.8, 0.45)]
        bar["treasure"] += [(77.5, 72.5)]
        bar["done"] = True
        self.stack(77, 66, 6.8)
        self.houses.append((74, 64, 79, 74, 5.5))
        self.reserved[74:79, 64:74] = True
        self.poi["tavern"] = (73.4, 68.5)

        # ---- houses
        self.row_of_houses(49, 59, 62, 63, "x", "s", 3.5, 5.5)
        self.row_of_houses(66, 59, 79, 63, "x", "s", 3.5, 5.5)
        self.row_of_houses(49, 72, 53, 84, "y", "e", 3.5, 5.0)
        self.row_of_houses(75, 75, 79, 84, "y", "w", 3.5, 5.5)
        self.row_of_houses(55, 79, 62, 84, "x", "n", 3.5, 4.5)
        self.row_of_houses(66, 79, 74, 84, "x", "n", 3.5, 4.5)
        self.row_of_houses(36, 87, 46, 91, "x", "n", 3.5, 5.0)
        self.row_of_houses(49, 87, 62, 91, "x", "n", 3.5, 6.0)
        self.row_of_houses(66, 87, 79, 91, "x", "n", 3.5, 6.0)
        self.row_of_houses(82, 87, 92, 91, "x", "n", 3.5, 5.0)
        self.row_of_houses(36, 42, 49, 47, "x", "s", 3.5, 5.0)
        self.row_of_houses(36, 49, 49, 55, "x", "s", 3.5, 6.5)
        self.row_of_houses(87, 42, 92, 55, "y", "w", 3.5, 5.0)

        # ---- freerunner guild yard (east): wooden training structures
        x0, y0 = 82, 59
        w.set_rect(x0, y0, 92, 84, 0.0, M.DIRT, M.SAND)
        course = [(83, 61, 1, 1, 1.0), (85, 61, 1, 1, 2.0), (87, 61, 1, 1, 3.0), (89, 61, 2, 2, 4.0),
                  (89, 64, 2, 1, 4.0), (89, 66, 2, 1, 4.0), (86, 66, 2, 2, 2.5), (83, 66, 2, 2, 1.2),
                  (83, 70, 1, 6, 4.5), (86, 70, 1, 6, 4.5), (89, 70, 2, 2, 1.5), (89, 73, 2, 2, 3.0),
                  (89, 76, 2, 2, 4.5), (84, 79, 4, 1, 1.0), (84, 81, 1, 1, 1.0)]
        for (cx, cy, cw, ch, hh) in course:
            mat = M.CRATE if hh <= 1.5 else M.PLANKS
            w.set_rect(cx, cy, cx + cw, cy + ch, hh, mat, mat)
        self.reserved[82:92, 59:84] = True
        self.poi["guild_yard"] = (85.0, 64.0)
        self.poi["wallrun_lane"] = (84.5, 73.0)

        # ---- market stalls and the well
        stalls = [(56, 65, M.CLOTH_RED), (60, 65, M.CLOTH_BLUE), (67, 65, M.CLOTH_GREEN),
                  (71, 65, M.CLOTH_RED), (56, 76, M.CLOTH_BLUE), (70, 76, M.CLOTH_GREEN)]
        for (sx, sy, cloth) in stalls:
            w.set_rect(sx, sy, sx + 2, sy + 1, 1.3, cloth, cloth)
        w.set_rect(63, 70, 65, 72, 0.9, M.MOSSY_STONE, M.WATER)
        self.poi["well"] = (64.0, 71.0)
        # crates and barrels around for climbing
        for (bx, by, hh) in ((61, 63, 1.0), (54, 63, 1.2), (66, 63, 1.0), (73, 79, 1.2),
                             (54, 79, 1.0), (62, 91, 1.2), (75, 91, 1.0), (45, 85, 1.1)):
            if (bx, by) not in self.door_fronts:
                w.set_cell(bx, by, hh, M.CRATE, M.CRATE)
        for (bx, by) in ((57, 63.5), (58, 63.5), (70.5, 63.6), (71.5, 63.6), (54.6, 77.4)):
            if (w.height_at(bx, by) == 0.0 and w.top_at(bx, by) == M.COBBLE
                    and (int(bx), int(by)) not in self.door_fronts):
                self.props.append(Prop("barrel", bx, by, 0.0, 1.0, 0.33))

    def new_quarter(self):
        """The newer half of town, east of the old wall."""
        w = self.w
        # ---- fountain court
        w.set_rect(112, 70, 117, 75, 0.6, M.MARBLE, M.MARBLE)
        w.set_rect(113, 71, 116, 74, 0.45, M.MARBLE, M.WATER)
        w.set_cell(114, 72, 2.2, M.MARBLE, M.GOLD)
        for (px, py) in ((105.5, 67.5), (105.5, 77.5), (123.5, 67.5), (123.5, 77.5)):      # tree boxes
            w.set_rect(int(px), int(py), int(px) + 1, int(py) + 1, 0.4, M.MOSSY_STONE, M.GRASS)
            self.props.append(Prop("oak", px, py, 0.4, 4.4, 0.3))
        for (bx, by) in ((109, 68), (118, 68), (109, 77), (118, 77)):                      # benches
            w.set_rect(bx, by, bx + 2, by + 1, 0.5, M.PLANKS, M.PLANKS)
        for (sx, sy, cloth) in ((106, 71, M.CLOTH_GREEN), (106, 74, M.CLOTH_RED), (121, 68, M.CLOTH_BLUE)):
            w.set_rect(sx, sy, sx + 1, sy + 2, 1.3, cloth, cloth)

        # ---- the library
        w.set_rect(96, 67, 103, 78, 7.0, M.STONE_BRICK, M.ROOF_SLATE)
        for y in range(67, 78):
            w.face[102, y] = w.face[96, y] = M.CASTLE_WINDOW if y % 2 else M.STONE_BRICK
        lib = self.room("library", (96, 67, 103, 78), (97, 68, 102, 77), [(102, 72), (102, 73)], (1, 0), ceil=4.4,
                        door_h=3.0, stone=True, floor_mat=M.FLOORBOARDS)
        w.face[102, 72:74] = M.STONE_BRICK
        w.inner[96, 68:77] = M.BOOKSHELF
        w.inner[97:102, 67] = M.BOOKSHELF
        w.inner[97:102, 77] = M.BOOKSHELF
        w.inner[96, 72:74] = M.HEARTH
        for sy in (69, 75):                                              # free-standing shelves
            w.carve(98, sy, 101, sy + 1, 2.2, 4.4, M.PLANKS)
            w.inner[98:101, sy] = M.BOOKSHELF
        w.carve(99, 72, 100, 74, 0.8, 4.4, M.TABLETOP)
        w.inner[99, 72:74] = M.PLANKS
        w.floor_mat[100:102, 72:74] = M.RUG
        self.props += [Prop("candle", 99.5, 72.5, 0.8, 0.4, 0.0), Prop("stool", 98.5, 73.5, 0.0, 0.5, 0.0)]
        lib["lights"] += [(97.3, 73.0, 3.0, 0.8), (102.0, 73.0, 3.0, 0.8), (99.5, 72.5, 2.0, 0.4)]
        lib["treasure"] += [(97.5, 68.5), (101.5, 76.5)]
        lib["done"] = True
        self.houses.append((96, 67, 103, 78, 7.0))
        self.reserved[96:103, 67:78] = True
        self.poi["library"] = (104.5, 73.0)

        # ---- the inn
        w.set_rect(126, 74, 135, 83, 6.0, M.TIMBER, M.THATCH)
        for x in range(126, 135):
            for y in range(74, 83):
                w.face[x, y] = M.TIMBER_WINDOW if (x + y) % 2 else M.TIMBER
        inn = self.room("inn", (126, 74, 135, 83), (127, 75, 134, 82), [(129, 74), (130, 74)], (0, -1), ceil=3.2,
                        door_h=2.4)
        w.face[129:131, 74] = M.TIMBER
        for (tx, ty) in ((127, 77), (129, 78), (127, 80), (130, 80)):
            w.carve(tx, ty, tx + 1, ty + 1, 0.8, 3.2, M.TABLETOP)
            w.inner[tx, ty] = M.PLANKS
            self.props.append(Prop("candle", tx + 0.3, ty + 0.3, 0.8, 0.35, 0.0))
            self.props.append(Prop("stool", tx + 1.4, ty + 0.5, 0.0, 0.5, 0.0))
        w.carve(132, 76, 133, 80, 1.0, 3.2, M.TABLETOP)                  # the bar
        w.inner[132, 76:80] = M.CRATE
        w.inner[134, 75:82] = M.CUPBOARD
        w.inner[126, 78:80] = M.HEARTH
        w.floor_mat[128:131, 75:77] = M.RUG
        inn["lights"] += [(127.3, 79.0, 3.0, 0.8), (130.0, 74.8, 2.5, 0.8), (132.5, 78.0, 2.5, 0.45),
                          (130.0, 81.0, 2.0, 0.35)]
        inn["treasure"] += [(133.5, 81.5), (127.5, 81.5)]
        inn["done"] = True
        self.houses.append((126, 74, 135, 83, 6.0))
        self.reserved[126:135, 74:83] = True
        self.poi["inn"] = (130.0, 72.0)

        # ---- the bakery
        self.house(126, 66, 134, 70, 4.0, "timber", "s")
        self.rooms[-1]["kind"] = "bakery"
        self.poi["bakery"] = (130.5, 71.0)

        # ---- town houses
        self.row_of_houses(96, 48, 111, 55, "x", "s", 4.0, 6.5, 6, 8)
        self.row_of_houses(117, 48, 134, 55, "x", "s", 4.0, 6.5, 6, 8)
        self.row_of_houses(96, 60, 111, 65, "x", "n", 4.0, 6.0, 6, 8)
        self.row_of_houses(117, 60, 134, 65, "x", "n", 4.0, 6.0, 6, 8)
        self.row_of_houses(96, 79, 111, 84, "x", "s", 4.0, 6.0, 6, 8)
        self.row_of_houses(117, 79, 125, 84, "x", "s", 4.0, 5.0, 6, 8)
        self.row_of_houses(96, 88, 111, 94, "x", "n", 4.0, 6.5, 6, 8)
        self.row_of_houses(117, 88, 134, 94, "x", "n", 4.0, 6.5, 6, 8)
        # gardens behind the outer rows
        for (gx0, gy0, gx1, gy1) in ((96, 42, 111, 47), (117, 42, 133, 47), (96, 95, 111, 98)):
            w.set_rect(gx0, gy0, gx1, gy1, 0.0, M.DIRT, M.GRASS)
            for x in range(gx0 + 1, gx1 - 1, 5):
                w.set_cell(x, gy0 + 1, 0.9, M.HEDGE, M.HEDGE)
        for (x, y) in ((99.5, 44.8), (106.5, 45.2), (121.5, 45.0), (129.0, 45.2), (103.5, 96.8), (109.0, 96.6)):
            self.props.append(Prop("oak", x, y, 0.0, 4.6, 0.35))
        for (bx, by, hh) in ((125, 77, 1.1), (125, 78, 2.4), (111, 86, 1.0), (104, 79, 1.2), (118, 87, 1.1)):
            if (bx, by) not in self.door_fronts and w.heights[bx, by] < 0.3:
                w.set_cell(bx, by, hh, M.CRATE, M.CRATE)

    # ---------------------------------------------------------------- interiors
    def furnish_rooms(self):
        """Windows, fireplaces, furniture and light for every room."""
        w = self.w
        for r in self.rooms:
            if not r.get("done"):
                self._windows(r)
                self._furnish(r)
            if not r["lights"]:
                r["lights"].append((r["door"][0] + 0.5, r["door"][1] + 0.5, 2.0, 0.8))
        w.light_rooms([(*r["rect"], r["lights"]) for r in self.rooms])
        w.version += 1

    def _windows(self, r):
        w, rng = self.w, self.rng
        x0, y0, x1, y1 = r["rect"]
        spots = [((x, y), n) for x in range(x0 + 1, x1 - 1) for (y, n) in ((y0, (0, -1)), (y1 - 1, (0, 1)))]
        spots += [((x, y), n) for y in range(y0 + 1, y1 - 1) for (x, n) in ((x0, (-1, 0)), (x1 - 1, (1, 0)))]
        rng.shuffle(spots)
        chosen = []
        want = 2 if (x1 - x0) * (y1 - y0) < 36 else 4
        r["windows"] = chosen
        for (c, n) in spots:
            if len(chosen) >= want:
                break
            if c in r["doors"] or any(abs(c[0] - ox) + abs(c[1] - oy) <= 1 for ox, oy in chosen + r["doors"]):
                continue
            ox, oy = c[0] + n[0], c[1] + n[1]
            if w.heights[ox, oy] > 0.5 or w.heights[ox + n[0], oy + n[1]] > 1.4:
                continue                                    # nothing to look out at
            w.carve(c[0], c[1], c[0] + 1, c[1] + 1, 1.05, 2.05, M.PLANKS, M.PLANKS)
            w.shut[c] = M.CASTLE_WINDOW if r["stone"] else M.TIMBER_WINDOW
            w.face[c] = M.STONE_BRICK if r["stone"] else M.TIMBER
            chosen.append(c)
            r["lights"].append((c[0] + 0.5, c[1] + 0.5, 1.5, 0.5))

    def _furnish(self, r):
        w, rng = self.w, self.rng
        x0, y0, x1, y1 = r["inner"]
        ceil = r["ceil"]
        ox, oy = r["out"]
        door = r["door"]
        r["lights"].append((door[0] + 0.5, door[1] + 0.5, 1.9, 0.75))
        entry = {(dx - ox, dy - oy) for dx, dy in r["doors"]}
        cells = {(x, y) for x in range(x0, x1) for y in range(y0, y1) if w.hollow[x, y]}
        free = set(cells)

        def connected(left):
            start = next(iter(entry))
            seen, todo = {start}, [start]
            while todo:
                x, y = todo.pop()
                for c in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                    if c in left and c not in seen:
                        seen.add(c)
                        todo.append(c)
            return seen == left

        def place(group, height, top, side):
            """Turn cells into a piece of furniture if everyone can still get around."""
            group = set(group)
            if not group <= free or group & entry or not connected(free - group):
                return False
            for (x, y) in group:
                w.carve(x, y, x + 1, y + 1, height, ceil, top)
                w.inner[x, y] = side
            free.difference_update(group)
            return True

        # wall cells around the room, with the floor cell in front of each
        walls = [((x, y0 - 1), (x, y0)) for x in range(x0, x1)] + [((x, y1), (x, y1 - 1)) for x in range(x0, x1)]
        walls += [((x0 - 1, y), (x0, y)) for y in range(y0, y1)] + [((x1, y), (x1 - 1, y)) for y in range(y0, y1)]
        walls = [(c, f) for c, f in walls if not w.hollow[c] and f in cells]
        # a hearth, opposite the door when possible
        far = sorted(walls, key=lambda q: -abs((q[0][0] - door[0]) * ox + (q[0][1] - door[1]) * oy)
                     + 0.3 * abs((q[0][0] - door[0]) * oy) + 0.3 * abs((q[0][1] - door[1]) * ox))
        if r["kind"] != "forge" and far:
            c, f = far[0]
            w.inner[c] = M.HEARTH
            r["lights"].append((f[0] + 0.5, f[1] + 0.5, 1.8, 0.75))
            walls.remove(far[0])
            w.floor_mat[f] = M.FLAGSTONE
            keep_clear = {f}
        else:
            r["lights"].append((x0 + 0.6, y0 + 0.6, 2.0, 0.8))
            keep_clear = set()
        for (c, f) in walls:
            if rng.random() < 0.34:
                w.inner[c] = rng.choice([M.CUPBOARD, M.BOOKSHELF, M.CUPBOARD])
        side_mat = M.PLANKS
        area = len(cells)
        # a bed in a corner
        corners = [(x, y) for x in (x0, x1 - 1) for y in (y0, y1 - 1) if (x, y) in free - keep_clear - entry]
        rng.shuffle(corners)
        if r["kind"] == "house" and area >= 6:
            for (bx, by) in corners:
                step = (1 if bx == x0 else -1, 0) if x1 - x0 >= y1 - y0 else (0, 1 if by == y0 else -1)
                bed = [(bx, by), (bx + step[0], by + step[1])]
                if not set(bed) & keep_clear and place(bed, 0.5, M.BLANKET, side_mat):
                    break
        # tables with a candle
        spots = sorted(free - keep_clear - entry, key=lambda c: rng.random())
        wanted = 1 if area < 14 else 2
        for c in spots:
            if wanted == 0:
                break
            if place([c], 0.8, M.TABLETOP, side_mat):
                wanted -= 1
                self.props.append(Prop("candle", c[0] + 0.7, c[1] + 0.3, 0.8, 0.35, 0.0))
                r["lights"].append((c[0] + 0.5, c[1] + 0.5, 1.4, 0.3))
                r["treasure"].append((c[0] + 0.4, c[1] + 0.6))
        # odds and ends that never block the way
        for c in sorted(free - keep_clear - entry, key=lambda c: rng.random())[:1 + area // 10]:
            kind = "sacks" if r["kind"] == "bakery" else rng.choice(["stool", "sacks", "stool"])
            self.props.append(Prop(kind, c[0] + rng.uniform(0.3, 0.7), c[1] + rng.uniform(0.3, 0.7), r["floor"],
                                   0.5 if kind == "stool" else 0.55, 0.0))
        rugs = [c for c in free - keep_clear if c not in entry]
        if rugs and rng.random() < 0.7:
            mid = min(rugs, key=lambda c: abs(c[0] + 0.5 - (x0 + x1) / 2) + abs(c[1] + 0.5 - (y0 + y1) / 2))
            w.floor_mat[mid] = M.RUG
        if not r["treasure"]:
            spare = sorted(free - entry) or sorted(free)
            c = spare[rng.randrange(len(spare))]
            r["treasure"].append((c[0] + 0.5, c[1] + 0.5))

    # ---------------------------------------------------------------- countryside
    def countryside(self):
        w = self.w
        # farms south-west with wheat and hay
        for fx0, fy0, fx1, fy1 in ((12, 100, 24, 106), (26, 100, 32, 106), (12, 114, 30, 118)):
            for x in range(fx0, fx1):
                for y in range(fy0, fy1):
                    if w.heights[x, y] < 2 and w.top[x, y] not in (M.WATER, M.SAND):
                        w.set_cell(x, y, 0.15 if (x % 2 == 0) else 0.0, M.DIRT,
                                   M.WHEAT if x % 2 == 0 else M.DIRT)
        for (hx, hy) in ((25, 98), (27, 98), (11, 99)):
            w.set_rect(hx, hy, hx + 1, hy + 1, 1.2, M.HAY, M.HAY)
        # windmill (round-ish tower)
        cx, cy = 20.5, 95.5
        for x in range(17, 25):
            for y in range(92, 100):
                if (x + 0.5 - cx) ** 2 + (y + 0.5 - cy) ** 2 < 9.5:
                    w.set_cell(x, y, 9.5, M.TIMBER, M.THATCH)
        mill = self.room("windmill", (17, 92, 25, 100), (19, 94, 22, 98), [(20, 98)], (0, 1), ceil=3.0)
        mill["kind"] = "windmill"
        w.face[20, 98] = M.TIMBER
        self.poi["windmill"] = (20.5, 99.5)
        self.reserved[16:26, 91:100] = True
        # farmhouse
        self.house(27, 90, 32, 96, 3.5, "timber", "s")
        # ruined watchtower in the east meadow
        ex = 149
        ring = [(x, 71) for x in range(ex, ex + 6)] + [(ex + 5, y) for y in range(70, 65, -1)] + \
               [(x, 66) for x in range(ex + 4, ex - 1, -1)] + [(ex, y) for y in range(67, 71)]
        profile = [1.2, 2.4, 3.6, 2.2, 4.4, 5.6, 6.8, 5.4, 7.0, 8.2, 9.4, 10.2, 8.6, 7.0, 5.0, 3.0,
                   4.2, 1.5, 0.0, 2.6]
        for (x, y), h in zip(ring, profile):
            w.set_cell(x, y, h, M.MOSSY_STONE, M.MOSSY_STONE)
        w.set_rect(ex + 2, 68, ex + 4, 70, 0.0, M.DIRT, M.DIRT)
        self.reserved[ex - 1:ex + 7, 65:73] = True
        self.poi["watchtower"] = (ex + 3.0, 69.0)
        # a pond in the meadow
        for x in range(142, 151):
            for y in range(83, 91):
                if (x - 146.0) ** 2 / 16 + (y - 86.5) ** 2 / 9 < 1:
                    w.set_cell(x, y, -0.5, M.DIRT, M.WATER)
        self.poi["pond"] = (146.0, 86.5)
        # stone circle north-west (old ruins)
        for k in range(8):
            a = k / 8 * 2 * math.pi
            x, y = int(24 + 4 * math.cos(a)), int(30 + 4 * math.sin(a))
            w.set_cell(x, y, 2.5 + (k % 3) * 0.6, M.MOSSY_STONE, M.MOSSY_STONE)
        self.reserved[18:30, 24:36] = True
        self.poi["stone_circle"] = (24.0, 30.0)

    def lamp(self, x: float, y: float) -> None:
        """Stand a lamp post on open street as near (x, y) as possible, never on a roof."""
        w = self.w
        best = None
        for i in range(-12, 13):
            for j in range(-12, 13):
                px, py = x + i * 0.25, y + j * 0.25
                d = i * i + j * j
                if best is not None and d >= best[0]:
                    continue
                if abs(w.height_at(px, py)) > 0.2 or w.liquid_at(px, py) is not None:
                    continue
                if w.max_height_in_circle(px, py, 0.2) > 0.2 or (int(px), int(py)) in self.door_fronts:
                    continue
                best = (d, px, py)
        if best is not None:
            _, px, py = best
            self.props.append(Prop("lamp", px, py, w.height_at(px, py), 2.7, 0.1))

    def vegetation(self):
        w = self.w
        rng = self.rng
        def ok_ground(x, y):
            cx, cy = int(x), int(y)
            if not w.in_bounds(cx, cy) or self.reserved[cx, cy]:
                return False
            if w.top[cx, cy] not in (M.GRASS,):
                return False
            if w.heights[cx, cy] > 2.0:
                return False
            # keep a clear ring so trees do not intrude into walls
            for nx in (cx - 1, cx, cx + 1):
                for ny in (cy - 1, cy, cy + 1):
                    if w.cell_height(nx, ny) > w.heights[cx, cy] + 0.3:
                        return False
            return True

        placed = []

        def place(kind, x, y, height, radius, min_d=2.2):
            if not ok_ground(x, y):
                return False
            for (px, py) in placed:
                if (px - x) ** 2 + (py - y) ** 2 < min_d * min_d:
                    return False
            z = w.height_at(x, y)
            self.props.append(Prop(kind, x, y, z, height, radius))
            placed.append((x, y))
            return True

        # west forest (oaks and pines)
        for _ in range(900):
            x, y = rng.uniform(9, 31), rng.uniform(14, 100)
            kind = "pine" if y < 50 or rng.random() < 0.3 else "oak"
            place(kind, x, y, 6.5 if kind == "pine" else 5.2 * rng.uniform(0.85, 1.15), 0.35, 2.4)
        # north woods between town and mountains
        for _ in range(400):
            x, y = rng.uniform(12, 80) if rng.random() < 0.7 else rng.uniform(134, 166), rng.uniform(12, 37)
            place("pine", x, y, 6.5 * rng.uniform(0.8, 1.2), 0.35, 2.6)
        # east meadow scattered oaks + bushes
        for _ in range(200):
            x, y = rng.uniform(141, 166), rng.uniform(20, 104)
            place("oak", x, y, 5.0 * rng.uniform(0.8, 1.2), 0.35, 4.5)
        for _ in range(420):
            x, y = rng.uniform(8, MAP_W - 8), rng.uniform(8, 120)
            place("bush", x, y, 1.0, 0.0, 1.5)
        for _ in range(140):
            x, y = rng.uniform(8, MAP_W - 8), rng.uniform(8, 120)
            place("rock", x, y, 0.8, 0.45, 3.0)
        for _ in range(160):
            x, y = rng.uniform(8, MAP_W - 8), rng.uniform(8, 120)
            place("flowers", x, y, 0.45, 0.0, 1.2)
        # a few trees in town gardens
        for (x, y) in ((47.5, 49.5), (79.5, 47.5), (35.6, 60.5), (35.6, 75.5), (91.2, 86.0)):
            if ok_ground(x, y):
                self.props.append(Prop("oak", x, y, w.height_at(x, y), 4.6, 0.35))
        # lamp posts along streets
        for (x, y) in ((61.4, 60.5), (66.6, 60.5), (61.4, 80.5), (66.6, 80.5), (61.4, 90.5),
                       (66.6, 90.5), (49.6, 85.5), (78.4, 85.5), (53.6, 70.0), (74.4, 77.5),
                       (104.5, 58.6), (124.5, 58.6), (111.4, 52.0), (116.6, 62.5), (108.0, 66.6), (121.0, 66.6),
                       (108.0, 78.4), (121.0, 78.4), (104.5, 84.6), (124.5, 86.4), (111.4, 91.0), (116.6, 92.0),
                       (134.5, 69.4), (133.0, 73.5)):
            self.lamp(x, y)
        # scarecrows in the fields, signposts
        self.props.append(Prop("scarecrow", 18.5, 103.0, w.height_at(18.5, 103.0), 2.1, 0.2))
        self.props.append(Prop("scarecrow", 22.5, 116.0, w.height_at(22.5, 116.0), 2.1, 0.2))
        self.props.append(Prop("sign", 67.0, 101.5, w.height_at(67.0, 101.5), 1.7, 0.12))
        self.props.append(Prop("sign", 88.5, 36.5, w.height_at(88.5, 36.5), 1.7, 0.12))
        self.props.append(Prop("cart", 68.5, 103.0, w.height_at(68.5, 103.0), 1.4, 0.7))

    def parkour_aids(self):
        """Steps and crate stacks so the quest spots and most rooftops can be climbed."""
        from .reach import reachable
        w = self.w
        # stone steps from the wall-walk up onto each corner tower
        for (x, y) in ((39, 41), (88, 41), (39, 98), (88, 98), (132, 41), (132, 98)):
            w.set_cell(x, y, 8.3, M.STONE_BRICK, M.STONE_BRICK)
        self.corner_towers = [(35.0, 40.5, 10.0), (92.0, 41.5, 10.0), (35.5, 97.5, 10.0), (92.0, 97.5, 10.0)]
        # buttresses up the keep's donjon
        w.set_cell(57, 51, 11.0, M.STONE_BRICK, M.STONE_BRICK)
        w.set_cell(57, 50, 13.0, M.STONE_BRICK, M.STONE_BRICK)
        # crates behind the tavern (Pip's kite is on its roof)
        w.set_cell(80, 72, 1.1, M.CRATE, M.CRATE)
        w.set_cell(80, 71, 2.6, M.CRATE, M.CRATE)
        # crate stacks against houses nobody can climb yet
        reach = reachable(w, (64, 94))
        prop_cells = {(int(p.x), int(p.y)) for p in self.props}
        ground = {int(M.COBBLE), int(M.DIRT), int(M.GRASS), int(M.SAND)}

        def free(x, y):
            return (0 <= x < w.w and 0 <= y < w.h and w.heights[x, y] < 0.3 and int(w.top[x, y]) in ground
                    and (x, y) not in prop_cells and (x, y) not in self.door_fronts)

        for (x0, y0, x1, y1, h) in self.houses:
            cx, cy = (x0 + x1) // 2, (y0 + y1) // 2
            if reach[cx, cy] or h < 3.0:
                continue
            c1h = round(h - 2.4, 2)
            c2h = round(c1h - 1.9, 2) if c1h > 2.6 else None
            sides = []
            for x in range(x0 + 1, x1 - 1):
                sides.append(((x, y1), (0, 1)))
                sides.append(((x, y0 - 1), (0, -1)))
            for y in range(y0 + 1, y1 - 1):
                sides.append(((x1, y), (1, 0)))
                sides.append(((x0 - 1, y), (-1, 0)))
            for (ax, ay), (dx, dy) in sides:
                cells = [(ax, ay), (ax + dx, ay + dy), (ax + 2 * dx, ay + 2 * dy), (ax + 3 * dx, ay + 3 * dy)]
                side_cells = [(ax - dy, ay - dx), (ax + dy, ay + dx)]
                if not all(free(*c) for c in cells + side_cells):
                    continue
                if not reach[cells[2]]:
                    continue
                w.set_cell(ax, ay, c1h, M.CRATE, M.CRATE)
                if c2h is not None:
                    w.set_cell(ax + dx, ay + dy, max(0.9, c2h), M.CRATE, M.CRATE)
                break

    def finish(self) -> Town:
        w = self.w
        # colliders for solid props
        for p in self.props:
            if p.radius > 0:
                w.add_collider(p.x, p.y, p.radius, p.z + p.height)
        w.compute_shadows()
        spawn = (64.0, 94.5, 0.0, -math.pi / 2)
        return Town(world=w, spawn=spawn, poi=self.poi, props=self.props, paths=self.paths,
                    houses=self.houses, gate_cells=self.gate_cells,
                    tower_tops=getattr(self, "tower_tops", []),
                    corner_towers=getattr(self, "corner_towers", []), rooms=self.rooms)


def build_eldmoor(seed: int = 1234) -> Town:
    b = _Builder(seed)
    b.terrain()
    b.walls()
    b.streets()
    b.buildings()
    b.new_quarter()
    b.roads_outside()
    b.crags()
    b.river()
    b.countryside()
    b.vegetation()
    b.parkour_aids()
    b.furnish_rooms()
    return b.finish()
