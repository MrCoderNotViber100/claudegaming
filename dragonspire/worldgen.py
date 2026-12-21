"""Builds the walled town of Eldmoor, its countryside and the Dragonspire crags.

Map overview (128 x 128 cells, x = east, y = south)::

      mountains all around the edge
      NW pine forest            NE: Dragonspire crags + the dragon's arena (110, 16)
      west forest  | TOWN WALLS x34..94, y40..100 |  east meadow + ruined watchtower
                   |  keep (north), chapel (west), |
                   |  market square (centre),      |
                   |  freerunner guild (east)      |
      farms + windmill (south-west), river with two bridges (south)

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

MAP_W = MAP_H = 128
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

    # ---------------------------------------------------------------- terrain
    def terrain(self):
        w = self.w
        w.set_rect(0, 0, MAP_W, MAP_H, 0.0, M.DIRT, M.GRASS)
        # gentle hills outside the walls (quantised, slopes <= 0.25 per cell)
        n = _smooth_noise(MAP_W, MAP_H, 8, 11)
        hills = np.round(np.clip((n - 0.45) * 4.0, 0, 1.5) / 0.25) * 0.25
        xx, yy = np.meshgrid(np.arange(MAP_W), np.arange(MAP_H), indexing="ij")
        town = (xx >= 30) & (xx < 98) & (yy >= 36) & (yy < 104)
        hills[town] = 0.0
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
        for bx in (62, 100):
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
        for x in range(94, 118):
            for y in range(70, 73):
                if w.heights[x, y] < 3:
                    w.set_cell(x, y, 0.0, M.DIRT, M.DIRT)

    # ---------------------------------------------------------------- town
    def walls(self):
        w = self.w
        x0, y0, x1, y1 = 34, 40, 94, 100
        w.set_rect(x0 - 2, y0 - 2, x1 + 2, y1 + 2, 0.0, M.DIRT, M.GRASS)
        w.set_rect(x0, y0, x1, y1, 0.0, M.DIRT, M.GRASS)
        w.set_rect(x0 + 2, y0 + 2, x1 - 2, y1 - 2, 0.0, M.DIRT, M.DIRT)
        # 2-cell thick walls: inner row is the walk, outer row is crenellated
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
        # corner towers
        for (tx, ty) in ((x0 - 1, y0 - 1), (x1 - 5, y0 - 1), (x0 - 1, y1 - 5), (x1 - 5, y1 - 5)):
            w.set_rect(tx, ty, tx + 6, ty + 6, 10.0, M.CASTLE_WINDOW, M.STONE_BRICK)
            _crenellate(w, tx, ty, tx + 6, ty + 6, 10.0)
        # south gate with gatehouse towers
        w.set_rect(62, y1 - 2, 66, y1, 0.0, M.STONE_BRICK, M.COBBLE)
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
        self.poi["south_gate"] = (64.0, 99.0)
        self.poi["north_gate"] = (85.5, 41.0)
        # stairs up to the wall walk (inside, west of the south gate and east of it)
        for i in range(15):
            h = round(min(WALL_H, 0.43 * (i + 1)), 2)
            w.set_rect(57 - i, 96, 58 - i, 98, h, M.STONE_BRICK, M.STONE_BRICK)
            w.set_rect(70 + i, 96, 71 + i, 98, h, M.STONE_BRICK, M.STONE_BRICK)
        self.reserved[40:95, 95:100] = True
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
        # a door on the street side
        if door_side == "s":
            dx, dy = (x0 + x1) // 2, y1 - 1
        elif door_side == "n":
            dx, dy = (x0 + x1) // 2, y0
        elif door_side == "e":
            dx, dy = x1 - 1, (y0 + y1) // 2
        else:
            dx, dy = x0, (y0 + y1) // 2
        w.face[dx, dy] = M.TIMBER_DOOR if style == "timber" else M.STONE_DOOR
        # chimney
        if rng.random() < 0.6 and x1 - x0 >= 3 and y1 - y0 >= 3:
            cx = rng.randrange(x0 + 1, x1 - 1)
            cy = rng.randrange(y0 + 1, y1 - 1)
            w.set_cell(cx, cy, h + 1.3, M.STONE_BRICK, M.STONE_BRICK)
        self.houses.append((x0, y0, x1, y1, h))
        self.reserved[x0:x1, y0:y1] = True

    def row_of_houses(self, x0, y0, x1, y1, axis, door_side, hmin=3.0, hmax=6.0):
        """Fill a strip with houses separated by 1-2 cell alleys."""
        rng = self.rng
        pos = x0 if axis == "x" else y0
        end = x1 if axis == "x" else y1
        while pos < end - 2:
            size = rng.randint(3, 6)
            size = min(size, end - pos)
            if size < 3:
                break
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
        for x in range(62, 66):
            w.face[x, 54] = M.STONE_DOOR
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
        w.face[41, 79] = M.STONE_DOOR
        w.face[40, 79] = M.STONE_DOOR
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
        w.face[53, 67] = M.STONE_DOOR
        w.set_rect(50, 66, 51, 67, 7.0, M.STONE_BRICK, M.SCORCHED)   # chimney
        w.set_rect(54, 66, 55, 69, 1.0, M.STONE_BRICK, M.SCORCHED)   # anvil bench
        self.houses.append((49, 65, 54, 71, 3.6))
        self.reserved[49:55, 65:71] = True
        self.poi["forge"] = (55.6, 67.5)

        # ---- tavern "The Gilded Wyvern" (east of the square)
        w.set_rect(74, 64, 79, 74, 5.5, M.TIMBER, M.ROOF_RED)
        for y in range(64, 74):
            w.face[74, y] = M.TIMBER_WINDOW
        w.face[74, 68] = M.TIMBER_DOOR
        w.face[74, 69] = M.TIMBER_DOOR
        w.set_cell(77, 66, 6.8, M.STONE_BRICK, M.STONE_BRICK)
        self.houses.append((74, 64, 79, 74, 5.5))
        self.reserved[74:79, 64:74] = True
        self.poi["tavern"] = (73.4, 68.5)

        # ---- houses
        self.row_of_houses(49, 59, 62, 63, "x", "s", 3.0, 5.5)
        self.row_of_houses(66, 59, 79, 63, "x", "s", 3.0, 5.5)
        self.row_of_houses(49, 72, 53, 84, "y", "e", 3.0, 5.0)
        self.row_of_houses(75, 75, 79, 84, "y", "w", 3.0, 5.5)
        self.row_of_houses(55, 79, 62, 84, "x", "n", 3.0, 4.5)
        self.row_of_houses(66, 79, 74, 84, "x", "n", 3.0, 4.5)
        self.row_of_houses(36, 87, 46, 91, "x", "n", 3.0, 5.0)
        self.row_of_houses(49, 87, 62, 91, "x", "n", 3.5, 6.0)
        self.row_of_houses(66, 87, 79, 91, "x", "n", 3.5, 6.0)
        self.row_of_houses(82, 87, 92, 91, "x", "n", 3.0, 5.0)
        self.row_of_houses(36, 42, 49, 47, "x", "s", 3.0, 5.0)
        self.row_of_houses(36, 49, 49, 55, "x", "s", 3.5, 6.5)
        self.row_of_houses(87, 42, 92, 55, "y", "w", 3.0, 5.0)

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
            w.set_cell(bx, by, hh, M.CRATE, M.CRATE)
        for (bx, by) in ((57, 63.5), (58, 63.5), (70.5, 63.6), (71.5, 63.6), (54.6, 77.4)):
            if w.height_at(bx, by) == 0.0 and w.top_at(bx, by) == M.COBBLE:
                self.props.append(Prop("barrel", bx, by, 0.0, 1.0, 0.33))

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
        w.face[20, 98] = M.TIMBER_DOOR
        self.poi["windmill"] = (20.5, 99.5)
        self.reserved[16:26, 91:100] = True
        # farmhouse
        self.house(27, 90, 32, 96, 3.5, "timber", "s")
        # ruined watchtower in the east meadow
        ring = [(x, 71) for x in range(105, 111)] + [(110, y) for y in range(70, 65, -1)] + \
               [(x, 66) for x in range(109, 104, -1)] + [(105, y) for y in range(67, 71)]
        profile = [1.2, 2.4, 3.6, 2.2, 4.4, 5.6, 6.8, 5.4, 7.0, 8.2, 9.4, 10.2, 8.6, 7.0, 5.0, 3.0,
                   4.2, 1.5, 0.0, 2.6]
        for (x, y), h in zip(ring, profile):
            w.set_cell(x, y, h, M.MOSSY_STONE, M.MOSSY_STONE)
        w.set_rect(107, 68, 109, 70, 0.0, M.DIRT, M.DIRT)
        self.reserved[104:112, 65:73] = True
        self.poi["watchtower"] = (108.0, 69.0)
        # a pond in the meadow
        for x in range(98, 104):
            for y in range(84, 89):
                if (x - 100.5) ** 2 / 9 + (y - 86.5) ** 2 / 4 < 1:
                    w.set_cell(x, y, -0.5, M.DIRT, M.WATER)
        self.poi["pond"] = (100.5, 86.5)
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
                if w.max_height_in_circle(px, py, 0.2) > 0.2:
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
            x, y = rng.uniform(12, 80), rng.uniform(12, 37)
            place("pine", x, y, 6.5 * rng.uniform(0.8, 1.2), 0.35, 2.6)
        # east meadow scattered oaks + bushes
        for _ in range(200):
            x, y = rng.uniform(97, 118), rng.uniform(42, 104)
            place("oak", x, y, 5.0 * rng.uniform(0.8, 1.2), 0.35, 4.5)
        for _ in range(300):
            x, y = rng.uniform(8, 120), rng.uniform(8, 120)
            place("bush", x, y, 1.0, 0.0, 1.5)
        for _ in range(140):
            x, y = rng.uniform(8, 120), rng.uniform(8, 120)
            place("rock", x, y, 0.8, 0.45, 3.0)
        for _ in range(160):
            x, y = rng.uniform(8, 120), rng.uniform(8, 120)
            place("flowers", x, y, 0.45, 0.0, 1.2)
        # a few trees in town gardens
        for (x, y) in ((47.5, 49.5), (79.5, 47.5), (35.6, 60.5), (35.6, 75.5), (91.2, 86.0)):
            if ok_ground(x, y):
                self.props.append(Prop("oak", x, y, w.height_at(x, y), 4.6, 0.35))
        # lamp posts along streets
        for (x, y) in ((61.4, 60.5), (66.6, 60.5), (61.4, 80.5), (66.6, 80.5), (61.4, 90.5),
                       (66.6, 90.5), (49.6, 85.5), (78.4, 85.5), (53.6, 70.0), (74.4, 77.5)):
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
        for (x, y) in ((39, 41), (88, 41), (39, 98), (88, 98)):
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
                    and (x, y) not in prop_cells)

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
                    corner_towers=getattr(self, "corner_towers", []))


def build_eldmoor(seed: int = 1234) -> Town:
    b = _Builder(seed)
    b.terrain()
    b.walls()
    b.streets()
    b.buildings()
    b.roads_outside()
    b.crags()
    b.river()
    b.countryside()
    b.vegetation()
    b.parkour_aids()
    return b.finish()
