"""The dragon's nest: a wide arena, the nest itself and the guarded pass that leads there."""

import math
from collections import deque

import pytest

from dragonspire.config import STEP_HEIGHT
from dragonspire.dragon import Dragon
from dragonspire.lair import ARENA, ARENA_FLOOR, ARENA_R
from dragonspire.materials import M
from dragonspire.reach import reachable
from dragonspire.worldgen import build_eldmoor


@pytest.fixture()
def town():
    return build_eldmoor()


def flat_floor(w):
    cx, cy = ARENA
    r = int(ARENA_R)
    return [(x, y) for x in range(int(cx) - r, int(cx) + r + 1) for y in range(int(cy) - r, int(cy) + r + 1)
            if math.hypot(x + 0.5 - cx, y + 0.5 - cy) < r and abs(w.height_at(x + 0.5, y + 0.5) - ARENA_FLOOR) < 0.01
            and w.liquid_at(x + 0.5, y + 0.5) is None]


def test_the_arena_has_far_more_fighting_room(town):
    assert len(flat_floor(town.world)) >= 2.2 * math.pi * 11 ** 2     # the first arena was 11 m across the radius


def test_the_middle_of_the_arena_is_open(town):
    cx, cy = ARENA
    w = town.world
    for k in range(24):
        for r in (1.0, 3.0, 5.0, 6.0):
            x, y = cx + r * math.cos(k * math.pi / 12), cy + r * math.sin(k * math.pi / 12)
            assert abs(w.height_at(x, y) - ARENA_FLOOR) < 0.01 and w.liquid_at(x, y) is None, (x, y)


def test_ballista_towers_ring_the_arena(town):
    cx, cy = ARENA
    tops = town.tower_tops
    assert len(tops) >= 5
    for (x, y, z) in tops:
        assert 9.0 < math.hypot(x - cx, y - cy) < ARENA_R - 3.0 and z >= ARENA_FLOOR + 5.0
    for i, a in enumerate(tops):
        assert min(math.dist(a[:2], b[:2]) for j, b in enumerate(tops) if j != i) < 15.0     # one sprint apart


def test_the_dragon_sleeps_in_a_nest_where_eggs_have_been(town):
    w = town.world
    nx, ny = town.poi["dragon_perch"]
    assert math.hypot(nx - ARENA[0], ny - ARENA[1]) < ARENA_R
    assert ARENA_FLOOR + 0.5 < w.height_at(nx, ny) < ARENA_FLOOR + 4.0
    rim = [(x, y) for x in range(int(nx) - 8, int(nx) + 9) for y in range(int(ny) - 8, int(ny) + 9)
           if w.top[x, y] == int(M.NEST) and w.heights[x, y] > w.height_at(nx, ny) + 0.4]
    assert len(rim) >= 12                                       # a woven rim all around the bowl
    shells = [p for p in town.props if p.kind == "egg_shell"]
    assert len(shells) >= 3 and all(math.hypot(p.x - nx, p.y - ny) < 6.0 for p in shells)
    assert not [p for p in town.props if p.kind == "dragon_egg"]          # the one that had not hatched is gone


def test_the_pass_is_barred_until_the_gate_opens(town):
    w = town.world
    cx, cy = int(ARENA[0]), int(ARENA[1])
    assert not reachable(w, town.spawn[:2])[cx, cy]             # no way round, not even over the roofs and rocks
    town.open_north_gate()
    # an easy walk once it is open
    start = tuple(int(v) for v in town.poi["stairs_base"])
    seen, todo = {start}, deque([start])
    while todo:
        x, y = todo.popleft()
        for c in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if c not in seen and w.in_bounds(*c) and abs(w.cell_height(*c) - w.cell_height(x, y)) <= STEP_HEIGHT:
                seen.add(c)
                todo.append(c)
    assert (cx, cy) in seen


def test_the_dragon_circles_inside_the_crater(town):
    """In the wide arena the dragon stays within ballista range and out of the cliffs."""
    class Far:
        x, y, z, alive = ARENA[0], ARENA[1] + 6.0, ARENA_FLOOR, True

        def damage(self, amount):
            return []

    nx, ny = town.poi["dragon_perch"]
    d = Dragon(nx, ny, town.world.height_at(nx, ny), arena=(*ARENA, ARENA_FLOOR, ARENA_R), seed=2)
    d.wake()
    far = 0.0
    for _ in range(30 * 40):
        d.update(1 / 30, town.world, Far())
        if d.state in ("fly", "dive"):
            far = max(far, math.hypot(d.x - ARENA[0], d.y - ARENA[1]))
            assert town.world.height_at(d.x, d.y) < d.z, (d.x, d.y, d.z)
    assert 11.0 < far < ARENA_R + 0.5
