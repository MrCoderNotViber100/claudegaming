import math

import numpy as np
import pytest

from dragonspire.blaze import Blaze
from dragonspire.lair import ARENA, ARENA_FLOOR, ARENA_R, _along_pass
from dragonspire.reach import reachable
from dragonspire.vengeance_world import ROAD_END, ROAD_START, crumble, prepare, shatter
from dragonspire.worldgen import build_eldmoor


@pytest.fixture(scope="module")
def made():
    town = build_eldmoor()
    ground = prepare(town)
    town.open_north_gate()
    return town, ground


@pytest.fixture(scope="module")
def reach(made):
    town, _ = made
    return reachable(town.world, town.spawn[:2])


def test_everybody_on_the_roofs_can_be_reached(made, reach):
    town, g = made
    assert len(g.souls) == 6
    for s in g.souls:
        assert s.z == pytest.approx(town.world.height_at(s.x, s.y)) and s.z > 3.0
        assert reach[int(s.x), int(s.y)], s.id
        assert town.world.max_height_in_circle(s.x, s.y, 0.4) == pytest.approx(s.z)
    assert reach[int(g.pip[0]), int(g.pip[1])] and town.world.height_at(*g.pip) > 14


def test_fires_burn_on_roofs_near_the_people_and_can_be_reached(made, reach):
    town, g = made
    assert len(g.fires) >= 10
    for f in g.fires:
        assert f.z == pytest.approx(town.world.height_at(f.x, f.y))
        x, y = int(f.x), int(f.y)
        assert reach[x - 2:x + 3, y - 2:y + 3].any()
    for s in g.souls:
        near = [math.hypot(f.x - s.x, f.y - s.y) for f in g.fires if abs(f.z - s.z) < 1.0]
        assert all(d > 1.9 for d in near)                        # beside them, not on them
    assert sum(any(math.hypot(f.x - s.x, f.y - s.y) < 9 for f in g.fires) for s in g.souls) >= 5


def test_the_fire_has_roofs_left_to_jump_to(made):
    town, g = made
    fresh = [f for f in g.fires if f.fresh]
    assert len(fresh) >= 6 and not any(f.burning for f in fresh)
    for f in fresh:
        assert f.z > 3.0
        assert min(math.hypot(f.x - o.x, f.y - o.y) for o in g.fires if o is not f) > 6.0
        assert min(math.hypot(f.x - s.x, f.y - s.y) for s in g.souls) > 3.0
    assert sum(f.burning for f in g.fires) >= 12


def test_flames_lick_out_of_the_walls_of_a_burning_house(made):
    town, g = made
    w = town.world
    some = 0
    for f in g.fires:
        some += len(f.licks) >= 3
        for x, y, z, size in f.licks:
            assert math.hypot(x - f.x, y - f.y) < 4.5
            assert w.height_at(x, y) < f.z - 1.5                               # outside, over the street
            assert w.height_at(x, y) - 0.1 < z < f.z
            assert min(abs(x - round(x)), abs(y - round(y))) < 0.25            # and close to the wall
    assert some >= len(g.fires) - 5
    assert g.hay.licks == ()


def test_the_way_up_the_keep_can_be_climbed(made):
    """From one scrap of red cloth to the next, without going back down to the street."""
    town, g = made
    w = town.world
    assert len(g.climb) >= 6
    for x, y, z in g.climb:
        assert z == pytest.approx(w.height_at(x, y), abs=0.01)
        assert w.max_height_in_circle(x, y, 0.4) == pytest.approx(z, abs=0.01)          # there is room to stand
    assert g.climb[0][2] < 0.5 and math.dist(g.climb[-1][:2], g.pip) < 9 and g.climb[-1][2] >= 9.0
    for a, b in zip(g.climb, g.climb[1:]):
        assert 5 < math.dist(a[:2], b[:2]) < 24
        assert reachable(w, a[:2])[int(b[0]), int(b[1])]


def test_there_is_water_within_reach_of_every_fire(made, reach):
    town, g = made
    b = Blaze(g.fires, g.souls, g.water)

    class P:
        pass
    for x, y, z in g.water:
        p, ok = P(), False
        for i in range(-2, 3):
            for j in range(-2, 3):
                p.x, p.y = int(x) + i + 0.5, int(y) + j + 0.5
                p.z = town.world.height_at(p.x, p.y)
                ok |= bool(reach[int(p.x), int(p.y)] and b.water_near(p) and town.world.liquid_at(p.x, p.y) is None)
        assert ok, (x, y, z)
    for f in g.fires:
        assert min(math.hypot(x - f.x, y - f.y) for x, y, _ in g.water) < 22, (f.x, f.y)


def test_the_pass_has_shelters_with_open_road_between_them(made):
    town, g = made
    w = town.world
    assert 4 <= len(g.shelters) <= 7
    xs = [s.x for s in g.shelters]
    assert xs == sorted(xs)
    for a, b in zip(g.shelters, g.shelters[1:]):
        assert 9 < b.x - a.x < 20
    for s in g.shelters:
        assert w.indoors(s.x, s.y, s.z + 0.2)
        assert w.max_height_in_circle(s.x, s.y, 0.45, s.z) <= s.z + 0.25
        assert g.shelter_at(s.x, s.y, s.z) is s
        assert g.shelter_at(s.x, s.y, s.z + 5) is None           # not on its roof
    assert g.shelter_at(100.0, 80.0, 0.0) is None


def test_one_can_walk_and_climb_all_the_way_up(made):
    """No sprinting with an egg: every step on the way is one that can be climbed from standing."""
    town, g = made
    w = town.world
    xx, yy = np.meshgrid(np.arange(w.w) + 0.5, np.arange(w.h) + 0.5, indexing="ij")
    road = (_along_pass(xx, yy)[0] < 2.6) & (xx > 88) & (xx < 156)
    ground = np.where(w.hollow, w.floor, w.heights)
    seen = {(int(ROAD_START[0]), int(ROAD_START[1]))}
    todo = list(seen)
    steps = []
    while todo:
        x, y = todo.pop()
        for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if (nx, ny) in seen or not road[nx, ny]:
                continue
            up = ground[nx, ny] - ground[x, y]
            if up < 2.3:
                steps.append(up)
                seen.add((nx, ny))
                todo.append((nx, ny))
    assert (int(ROAD_END[0]), int(ROAD_END[1])) in seen
    walls = 0
    for x in range(95, 150):                                    # some of it wants climbing, from wall to wall
        col = [ground[x, y] - ground[x - 1, y] for y in range(w.h) if road[x, y] and road[x - 1, y]]
        walls += bool(col) and min(col) > 0.8
    assert walls >= 2


def test_nothing_stands_in_the_shelters(made):
    town, g = made
    for p in town.props:
        assert not (town.world.hollow[int(p.x), int(p.y)] and p.x > 90 and p.y < 40 and p.x < 156), p.kind


def test_the_crater_is_cleared_for_a_duel(made):
    town, g = made
    w = town.world
    assert len(g.stones) == 5
    for s in g.stones:
        assert w.height_at(s.x, s.y) > ARENA_FLOOR + 5
        for dx in (-3, 3):                                       # the rubble stairs are gone
            assert w.height_at(s.x + dx, s.y) < ARENA_FLOOR + 0.1 or abs(dx) < 3
    kinds = {p.kind for p in town.props}
    assert {"great_skull", "ribs", "water_butt"} <= kinds


def test_a_tower_crumbles_to_a_stump():
    town = build_eldmoor()
    g = prepare(town)
    w = town.world
    s = g.stones[0]
    crumble(w, s)
    around = [w.height_at(s.x + i, s.y + j) for i in (-1, 0, 1) for j in (-1, 0, 1)]
    assert all(ARENA_FLOOR + 0.9 < h < ARENA_FLOOR + 3.0 for h in around)


def test_a_pillar_shatters_but_a_tower_does_not():
    town = build_eldmoor()
    g = prepare(town)
    w = town.world
    cx, cy = ARENA
    low = [(x, y) for x in range(int(cx - ARENA_R), int(cx + ARENA_R)) for y in range(int(cy - 5), int(cy + ARENA_R))
           if math.hypot(x + .5 - cx, y + .5 - cy) < 15 and ARENA_FLOOR + 1 < w.heights[x, y] < ARENA_FLOOR + 3.6]
    x, y = low[0]
    assert shatter(w, x + 0.5, y + 0.5, g.stones)
    assert w.heights[x, y] == ARENA_FLOOR
    s = g.stones[0]
    assert not shatter(w, s.x, s.y, g.stones)
    assert w.height_at(s.x, s.y) > ARENA_FLOOR + 5
