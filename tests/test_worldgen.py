from collections import deque

import pytest

from dragonspire.config import PLAYER_RADIUS, STEP_HEIGHT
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
    assert (w.w, w.h) == (128, 128)
    sx, sy, sz = town.spawn[:3]
    assert w.max_height_in_circle(sx, sy, PLAYER_RADIUS) <= sz + 1e-6


def test_points_of_interest_inside_map(town):
    for name, (x, y) in town.poi.items():
        assert 2 <= x < 126 and 2 <= y < 126, name


def test_north_gate_opens(town):
    gx, gy = town.poi["north_gate"]
    assert town.world.height_at(gx, gy) > 4.0
    town.open_north_gate()
    assert town.world.height_at(gx, gy) < 0.5


def test_props_stand_on_the_surface(town):
    w = town.world
    for p in town.props:
        assert abs(w.height_at(p.x, p.y) - p.z) < 1e-6, p.kind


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
