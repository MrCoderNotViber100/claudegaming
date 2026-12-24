import math
from collections import deque

import numpy as np
import pytest

from dragonspire.config import BODY_HEIGHT, PLAYER_RADIUS, STEP_HEIGHT
from dragonspire.materials import M
from dragonspire.player import InputState, Player
from dragonspire.worldgen import build_eldmoor


@pytest.fixture(scope="module")
def town():
    return build_eldmoor()


def walk_reachable(world, start, goal):
    """BFS over cells: you may step up at most STEP_HEIGHT, drop any amount."""
    sx, sy = int(start[0]), int(start[1])
    gx, gy = int(goal[0]), int(goal[1])
    seen = {(sx, sy)}
    q = deque([(sx, sy)])
    while q:
        x, y = q.popleft()
        if (x, y) == (gx, gy):
            return True
        h = world.cell_height(x, y)
        for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if (nx, ny) in seen or not world.in_bounds(nx, ny):
                continue
            if world.cell_height(nx, ny) - h <= STEP_HEIGHT + 1e-6:
                seen.add((nx, ny))
                q.append((nx, ny))
    return False


def test_map_size_and_spawn_is_open(town):
    w = town.world
    assert w.w >= 170 and w.h >= 128
    sx, sy, sz = town.spawn[:3]
    assert w.max_height_in_circle(sx, sy, PLAYER_RADIUS) <= sz + 1e-6


def test_points_of_interest_inside_map(town):
    for name, (x, y) in town.poi.items():
        assert 2 <= x < town.world.w - 2 and 2 <= y < town.world.h - 2, name


def test_north_gate_opens(town):
    gx, gy = town.poi["north_gate"]
    assert town.world.height_at(gx, gy) > 4.0
    town.open_north_gate()
    assert town.world.height_at(gx, gy) < 0.5


def test_props_stand_on_the_surface(town):
    w = town.world
    for p in town.props:
        assert abs(w.surface_at(p.x, p.y, p.z + 0.01) - p.z) < 1e-6, p.kind


def test_square_and_arena_walk_reachable_after_gate_opens(town):
    town.open_north_gate()
    w = town.world
    assert walk_reachable(w, town.spawn, town.poi["market_square"])
    assert walk_reachable(w, town.spawn, town.poi["keep_door"])
    assert walk_reachable(w, town.spawn, town.poi["arena_center"])
    assert w.height_at(*town.poi["arena_center"]) >= 8.0      # raised plateau


def test_lamp_posts_stand_on_the_street(town):
    """Lamp posts belong on the ground, never on a roof, wall or crate."""
    w = town.world
    lamps = [p for p in town.props if p.kind == "lamp"]
    assert len(lamps) >= 8
    for p in lamps:
        assert p.z < 0.5, (p.x, p.y, p.z)
        assert w.max_height_in_circle(p.x, p.y, 0.05) <= p.z + 2.7 + 1e-6
        assert not any(x0 <= p.x < x1 and y0 <= p.y < y1 for x0, y0, x1, y1, _ in town.houses), (p.x, p.y)


# ---------------------------------------------------------------- the larger town and its interiors
def walkable(world, start):
    """Cells you can walk to at street level, going through doorways and arches."""
    def level(x, y, z):
        if world.hollow[x, y]:
            return float(world.floor[x, y]) if z + BODY_HEIGHT <= world.ceil[x, y] + 0.02 else None
        return world.cell_height(x, y)                       # people wade through crops

    x, y = int(start[0]), int(start[1])
    seen = {(x, y): 0.0}
    q = deque([(x, y)])
    while q:
        x, y = q.popleft()
        z = seen[(x, y)]
        for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if (nx, ny) in seen or not world.in_bounds(nx, ny):
                continue
            nz = level(nx, ny, z)
            if nz is not None and abs(nz - z) <= STEP_HEIGHT + 1e-6:
                seen[(nx, ny)] = nz
                q.append((nx, ny))
    return seen


def test_town_is_much_larger(town):
    x0, y0, x1, y1 = town.bounds
    assert (x1 - x0) * (y1 - y0) >= 1.7 * 60 * 60        # the first town was 60 x 60 m
    assert len(town.houses) >= 40
    # there really are houses all over the new part
    assert sum(1 for h in town.houses if h[0] >= 94) >= 14


def test_every_house_has_a_room_you_can_walk_into(town):
    w = town.world
    seen = walkable(w, town.spawn)
    rects = {tuple(r["rect"]) for r in town.rooms}
    for (x0, y0, x1, y1, h) in town.houses:
        assert (x0, y0, x1, y1) in rects, f"house at {(x0, y0)} is solid"
    for r in town.rooms:
        x0, y0, x1, y1 = r["rect"]
        inside = [(x, y) for x in range(x0, x1) for y in range(y0, y1) if w.hollow[x, y] and w.floor[x, y] < 0.4]
        reached = [c for c in inside if c in seen]
        assert len(reached) >= 3, f"{r['kind']} at {(x0, y0)} cannot be entered"
        assert len(reached) >= 0.9 * len(inside), f"{r['kind']} at {(x0, y0)} has closed-off corners"


def test_player_can_physically_walk_through_every_door(town):
    w = town.world
    for r in town.rooms:
        (dx, dy), (ox, oy) = r["door"], r["out"]          # a door cell and the direction outside
        z = float(w.floor[dx, dy])
        p = Player(dx + 0.5 + ox, dy + 0.5 + oy, 0.0, yaw=math.atan2(-oy, -ox))
        p.on_ground = True
        for _ in range(60):
            p.update(1 / 30, InputState(forward=1.0), w)
        assert w.indoors(p.x, p.y, p.z), f"stuck outside the {r['kind']} at {r['rect'][:2]}: {(p.x, p.y, p.z)}"
        assert abs((p.x - dx - 0.5) * ox + (p.y - dy - 0.5) * oy) > 0.8, r["rect"]
        assert abs(p.z - z) < 0.6


def test_rooms_are_furnished_and_lit(town):
    w = town.world
    assert w.indoor_light is not None
    kinds = {r["kind"] for r in town.rooms}
    assert {"house", "tavern", "chapel", "keep", "forge", "library", "inn"} <= kinds
    hearths = (w.inner == int(M.HEARTH)).sum()
    assert hearths >= 15
    assert any(p.kind == "candle" for p in town.props)


def test_arches_connect_the_quarters(town):
    seen = walkable(town.world, town.spawn)
    assert (int(town.poi["fountain_court"][0]) - 5, int(town.poi["fountain_court"][1])) in seen
    assert (145, 71) in seen                              # out of the east gate into the meadow


def test_holes_are_only_ever_in_something(town):
    """A window carved next to a wall instead of into it would leave a plank hanging in the air."""
    w = town.world
    stray = w.hollow & (w.heights <= w.ceil)
    assert [tuple(map(int, c)) for c in np.argwhere(stray)] == []


def test_nothing_stands_in_the_great_hall_but_its_pillars(town):
    solid = {(x, y) for x in range(55, 73) for y in range(46, 54) if not town.world.hollow[x, y]}
    assert solid == {(59, 48), (59, 51), (68, 48), (68, 51)}
    assert town.world.heights[57, 50] > 12                     # the steps up the donjon are still there
