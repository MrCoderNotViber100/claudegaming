"""What a year and a night of fire have done to the map: the grounds of Dragon's Vengeance.

:func:`prepare` changes a freshly built Eldmoor (pure logic, no pygame): water butts stand
about the town, the wardens' stone shelters roof the Ashen Pass, rock has fallen on the road,
and the crater holds Vyrmathax' bones.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from .blaze import Fire, Soul
from .cindrath import Stone
from .lair import ARENA, ARENA_FLOOR, ARENA_R, PASS_WIDTH, _along_pass
from .landscape import Prop
from .materials import M

# who is stuck on which roof
SOULS = (("greta", 76.6, 70.4), ("finn", 57.0, 81.0), ("monk", 41.5, 62.4), ("tomas", 99.4, 72.6), ("nell", 131.0, 68.2),
         ("rosalind", 107.4, 64.4))
# crates to climb by: who for, the street they start from, and (x, y, height) of each
WAYS_UP = (("greta", (79.5, 73.7), ((79, 72, 1.4), (79, 71, 2.8), (79, 70, 4.2))),
           ("finn", (54.5, 84.6), ((54, 83, 1.5), (54, 82, 3.0))),
           ("tomas", (103.6, 72.7), ((103, 71, 1.4), (103, 70, 2.8), (103, 69, 4.2), (103, 68, 5.6))),
           ("nell", (125.5, 69.7), ((125, 68, 1.3), (125, 67, 2.6))),
           ("monk", (45.5, 72.6), ()))
PYRE = (64.2, 75.6)                                    # where Eldmoor burns the Ash-Wing in straw
BELL = (40.5, 61.5)
LUTE = (50.4, 80.6)                                    # where Finn left it
CART = ((115.4, 65.9), (107.4, 65.9))                  # where the hay cart stands, and where it is wanted
FALLEN = (130.4, 67.5)                                 # where one ends up when the bakery roof gives way
FIRES = ((75.2, 66.0, 3.4), (77.8, 73.0, 3.2), (60.6, 80.2, 3.0), (51.6, 67.6, 3.4), (69.0, 61.0, 3.0), (97.4, 69.0, 3.6),
         (101.6, 76.2, 3.2), (104.4, 61.4, 2.8), (127.6, 67.2, 3.0), (130.2, 80.2, 3.6), (121.0, 62.4, 3.2), (76.4, 89.0, 3.0))
LEAPS = ((60.5, 60.5, 2.8), (58.5, 88.5, 3.0), (97.5, 82.5, 3.2), (97.5, 92.5, 2.8), (105.5, 89.5, 3.0), (118.5, 92.5, 3.2),
         (132.5, 61.5, 3.0), (68.5, 80.5, 3.0))         # roofs that catch as it gets worse
HAY = (111.4, 65.9, 1.7)                               # what has fallen off the cart, and burns in the lane
# the way Pip went up the keep: by the chapel's scaffolding, along the walls, over the roof of the hall
CLIMB = ((46.6, 71.6), (42.6, 68.0), (38.0, 65.5), (34.9, 60.5), (34.6, 54.5), (35.5, 47.5), (41.5, 41.5), (48.5, 41.5), (55.5, 44.5),
         (55.6, 50.5))
BUTTS = ((81.3, 74.6), (56.0, 82.8), (54.6, 73.2), (67.0, 62.2), (100.8, 70.2), (109.6, 64.0), (126.6, 71.6), (124.2, 63.8),
         (73.2, 86.0), (134.2, 82.2), (101.6, 87.6))
WELL = (64.0, 71.0)
FOUNTAIN = (114.5, 72.5)
PIP = (64.0, 49.0)                                     # the top of the keep
SHELTERS = (97, 110, 123, 136, 147)                    # west edge of each, three metres deep
HALF, CRACKED = 1, 3                                    # one has lost half its roof; one will not hold for long
ROCKFALLS = ((104, 1.4), (117, 2.0), (142, 2.0))       # (x, height) of rock across the road
GAP = 130                                              # here the road has fallen away, two metres of it
ROAD_START, ROAD_END = (93.5, 30.5), (152.5, 31.5)
WINDOWS = (M.TIMBER_WINDOW, M.CASTLE_WINDOW)
BONES = (("ribs", 185.9, 31.2, 4.4), ("great_skull", 184.4, 32.9, 2.6))


@dataclass(eq=False)
class Shelter:
    """A stone roof over the road."""
    x: float
    y: float
    z: float
    x0: int
    x1: int
    cells: tuple = ()
    bare: frozenset = frozenset()                      # those of them that have lost their roof
    mark: tuple = ()                                   # where the wardens scratched something
    gone: bool = False


@dataclass
class Grounds:
    fires: list = field(default_factory=list)
    souls: list = field(default_factory=list)
    water: list = field(default_factory=list)
    shelters: list = field(default_factory=list)
    stones: list = field(default_factory=list)
    pip: tuple = PIP
    climb: list = field(default_factory=list)          # (x, y, z) of the scraps of red cloth on the way to him
    hay: Fire | None = None
    scars: dict = field(default_factory=dict)          # {(x, y): (height, roof, wall) before the fire}

    def roofs(self) -> list:
        """(number, fire) of every roof that has burned."""
        return [(i, f) for i, f in enumerate(self.fires) if not f.fresh and f is not self.hay]

    def recall(self, state) -> None:
        """Which roofs the fire leapt to belongs to the tale, long after it is out."""
        for i, f in enumerate(self.fires):
            if i > len(FIRES):
                f.fresh = f.fresh and not state.flag(f"roof_{i}")
                if not f.fresh:
                    state.set_flag(f"roof_{i}")

    def shelter_at(self, x: float, y: float, z: float):
        """The shelter somebody at (x, y, z) stands in, or None."""
        cell = int(x), int(y)
        return next((s for s in self.shelters if cell in s.cells and cell not in s.bare and not s.gone and s.z - 1.0 < z < s.z + 2.5), None)


def prepare(town) -> Grounds:
    w = town.world
    town.props[:] = [p for p in town.props if p.kind != "covered_basket"]      # nobody hides it any more
    g = Grounds()
    feet = {nid: foot for nid, foot, _ in WAYS_UP}
    g.souls = [Soul(nid, x, y, w.height_at(x, y), foot=feet.get(nid)) for nid, x, y in SOULS]
    for _, _, crates in WAYS_UP:
        for x, y, height in crates:
            w.set_cell(x, y, height, M.CRATE, M.CRATE)
    g.hay = Fire(*HAY[:2], w.height_at(*HAY[:2]), HAY[2])
    g.fires = [Fire(x, y, w.height_at(x, y), size) for x, y, size in FIRES] + [g.hay]
    g.fires += [Fire(x, y, w.height_at(x, y), size, burning=False, fresh=True) for x, y, size in LEAPS]
    for f in g.fires:
        f.licks = _licks(w, f)
    g.climb = [(x, y, w.height_at(x, y)) for x, y in CLIMB]
    g.water = [(*WELL, 0.0), (*FOUNTAIN, 0.0)]
    for x, y in BUTTS:
        z = w.height_at(x, y)
        _put(town, Prop("water_butt", x, y, z, 1.05, 0.34))
        g.water.append((x, y, z))
    _roof_the_pass(town, g)
    _lay_out_the_crater(town, g)
    w.compute_shadows()
    return g


def _licks(w, fire: Fire) -> tuple:
    """Where flames come out from under the eaves and out of the windows of a burning house."""
    fx, fy, out = int(fire.x), int(fire.y), []
    if fire.z < 2.5:
        return ()
    for x in range(fx - 3, fx + 4):
        for y in range(fy - 3, fy + 4):
            if math.hypot(x + 0.5 - fire.x, y + 0.5 - fire.y) > 3.4 or abs(w.cell_height(x, y) - fire.z) > 0.4:
                continue
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                ground = w.cell_height(x + dx, y + dy)
                if ground < fire.z - 2.4:
                    window = int(w.face[x, y]) in WINDOWS and fire.z - 1.9 > ground
                    out.append(((x * 7 + y * 11 + dx) % 13 + 9 * (not window), x + 0.5 + 0.62 * dx, y + 0.5 + 0.62 * dy, fire.z - (1.75 if window else 0.55),
                                1.15 if window else 1.35))
    found = []
    for _, x, y, z, size in sorted(out):
        if len(found) < 8 and all(math.hypot(x - a, y - b) > 1.3 for a, b, *_ in found):
            found.append((x, y, z, size))
    return tuple(found)


def _put(town, prop: Prop) -> None:
    town.props.append(prop)
    if prop.radius > 0:
        town.world.add_collider(prop.x, prop.y, prop.radius, prop.z + prop.height)


def _clear(town, cells) -> None:
    """Take away the props that stand on some cells."""
    w = town.world
    gone = [p for p in town.props if (int(p.x), int(p.y)) in cells]
    town.props[:] = [p for p in town.props if (int(p.x), int(p.y)) not in cells]
    for p in gone:
        for c in [c for c in w.colliders if p.radius > 0 and abs(c.x - p.x) < 1e-6 and abs(c.y - p.y) < 1e-6]:
            w.remove_collider(c)


def _roof_the_pass(town, g: Grounds) -> None:
    w = town.world
    xx, yy = np.meshgrid(np.arange(w.w) + 0.5, np.arange(w.h) + 0.5, indexing="ij")
    off, level = _along_pass(xx, yy)
    road = off < PASS_WIDTH
    taken = set()

    def across(x0: int, x1: int) -> list:
        return [(x, int(y)) for x in range(x0, x1) for y in np.flatnonzero(road[x])]
    for i, x0 in enumerate(SHELTERS):
        cells = across(x0, x0 + 3)
        z = round(float(np.mean([level[c] for c in cells])), 1)
        ys = [y for _, y in cells]
        middle = (min(ys) + max(ys) + 1) / 2
        bare = frozenset(c for c in cells if i == HALF and c[1] + 0.5 > middle)
        under = [y for c, y in zip(cells, ys) if c not in bare]
        north = min(y for x, y in cells if x == x0 + 1)
        s = Shelter(x0 + 1.5, (min(under) + max(under) + 1) / 2, z, x0, x0 + 3, tuple(cells), bare, (x0 + 1.5, north + 0.4))
        put_up(w, s)
        g.shelters.append(s)
        taken |= set(cells)
    for x, y in across(GAP, GAP + 2):
        w.set_cell(x, y, round(float(level[x, y]), 1) - 2.0 + 0.2 * ((x + y) % 2), M.ROCK, M.ROCK)
        taken.add((x, y))
    for x0, height in ROCKFALLS:
        cells = across(x0, x0 + 2)
        for x, y in cells:
            rough = 0.3 * ((x * 7 + y * 13) % 3 - 1)
            w.set_cell(x, y, round(float(level[x, y]), 1) + height + rough, M.ROCK, M.ROCK)
        taken |= set(cells)
    _clear(town, taken)


def put_up(world, s: Shelter) -> None:
    """The stone roof of a shelter, as it stood when the tale began."""
    for x, y in s.cells:
        if (x, y) in s.bare:
            _rubble(world, s, x, y)
            continue
        world.set_cell(x, y, s.z + 3.4 + (0.35 if (x + y) % 2 else 0.0), M.MOSSY_STONE, M.STONE_BRICK)
        world.carve(x, y, x + 1, y + 1, s.z, s.z + 2.6, M.DARK_STONE, M.PLANKS)
        world.shut[x, y] = int(M.MOSSY_STONE)
        world.inner[x - 1:x + 2, y - 1:y + 2] = M.STONE_BRICK          # what one sees from under the roof
    s.gone = False


def bring_down(world, s: Shelter) -> None:
    """... and what is left of it."""
    for x, y in s.cells:
        _rubble(world, s, x, y)
    s.gone = True


def _rubble(world, s: Shelter, x: int, y: int) -> None:
    world.set_cell(x, y, round(s.z + 0.12 * ((x * 5 + y * 3) % 5), 2), M.MOSSY_STONE, M.STONE_BRICK)


def _lay_out_the_crater(town, g: Grounds) -> None:
    w = town.world
    for x, y, _ in town.tower_tops:
        g.stones.append(Stone(x, y, 1.5))
        # the rubble that led up to the ballistae is gone
        w.set_rect(int(x) - 4, int(y), int(x) - 1, int(y) + 1, ARENA_FLOOR, M.DARK_STONE, M.SCORCHED)
        w.set_rect(int(x) + 2, int(y), int(x) + 5, int(y) + 1, ARENA_FLOOR, M.DARK_STONE, M.SCORCHED)
    for kind, x, y, height in BONES:
        town.props.append(Prop(kind, x, y, ARENA_FLOOR, height))


def ruin(town, g: Grounds, days: int = 0, bakery: bool = False) -> None:
    """The morning after the fire, or some ``days`` later: charred roofs, beams down, soot on the walls.

    May be called again as time goes by.  ``bakery``: did its roof fall?
    """
    w = town.world
    first = not g.scars
    burnt = M.EMBERS if days == 0 else M.CHARRED
    for i, f in g.roofs():
        mended = days > 0 and i % 2 == 0
        fx, fy = int(f.x), int(f.y)
        for x in range(fx - 3, fx + 4):
            for y in range(fy - 3, fy + 4):
                d = math.hypot(x + 0.5 - f.x, y + 0.5 - f.y)
                if first and abs(float(w.heights[x, y]) - f.z) < 0.4 and d < 3.2:
                    g.scars.setdefault((x, y), (float(w.heights[x, y]), int(w.top[x, y]), int(w.face[x, y])))
                if (x, y) not in g.scars or d >= 3.2:
                    continue
                height, top, face = g.scars[x, y]
                rough = (x * 7 + y * 13 + i) % 5
                edge = min(float(w.heights[x + a, y + b]) for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1))) < f.z - 2.0
                w.top[x, y] = M.PLANKS if mended and d < 2.1 else burnt if d < 1.5 + 0.22 * rough else top
                w.heights[x, y] = height
                w.face[x, y] = burnt if edge and d < (1.5 if mended else 2.4) else face      # soot, all the way down
                if d < 1.6 and rough < 4 and not mended:                        # beams have come down, but no room lies open
                    least = float(w.ceil[x, y]) + 0.4 if w.hollow[x, y] else 0.0
                    w.heights[x, y] = max(least, height - 0.5 - 0.22 * rough)
    if bakery:
        cave_in(w)
    w.version += 1


def cave_in(world) -> None:
    """The middle of the bakery roof comes down into the shop."""
    for x, y, rubble in ((130, 67, 0.2), (131, 67, 0.75), (130, 68, 0.0), (131, 68, 0.4)):
        world.set_cell(x, y, rubble, M.CHARRED, M.PLANKS if rubble < 0.1 else M.CHARRED)


def crumble(world, stone: Stone) -> None:
    """A tower comes down to a stump, which is still enough to stop a dragon."""
    stone.broken = True
    x0, y0 = int(stone.x) - 1, int(stone.y) - 1
    for i in range(3):
        for j in range(3):
            h = 2.6 if i == j == 1 else 1.3 + 0.35 * ((i * 5 + j * 3) % 4)
            world.set_cell(x0 + i, y0 + j, ARENA_FLOOR + h, M.STONE_BRICK, M.ROCK)


def shatter(world, x: float, y: float, stones) -> bool:
    """A pillar or boulder in her way breaks to pieces; returns whether there was one."""
    start = int(math.floor(x)), int(math.floor(y))
    todo, seen = [start], set()

    def small(c) -> bool:
        cx, cy = c
        if math.hypot(cx + 0.5 - ARENA[0], cy + 0.5 - ARENA[1]) > ARENA_R - 0.5:
            return False
        if any(abs(cx + 0.5 - s.x) < 2.0 and abs(cy + 0.5 - s.y) < 2.0 for s in stones):
            return False
        return ARENA_FLOOR + 0.5 < world.cell_height(cx, cy) < ARENA_FLOOR + 4.0
    while todo and len(seen) < 6:
        c = todo.pop()
        if c in seen or not small(c):
            continue
        seen.add(c)
        todo += [(c[0] + 1, c[1]), (c[0] - 1, c[1]), (c[0], c[1] + 1), (c[0], c[1] - 1)]
    for cx, cy in seen:
        world.set_cell(cx, cy, ARENA_FLOOR, M.DARK_STONE, M.SCORCHED)
    return bool(seen)
