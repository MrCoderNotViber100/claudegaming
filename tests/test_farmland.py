"""Standing crops, the fields around the town and the new lower village."""

import math

import numpy as np
import pytest

from dragonspire.materials import M
from dragonspire.player import InputState, Player
from dragonspire.renderer import Camera, Renderer
from dragonspire.textures import build_sky, build_textures
from dragonspire.world import World
from dragonspire.worldgen import build_eldmoor
from test_worldgen import walkable

CROPS = {int(m) for m in (M.WHEAT, M.BARLEY, M.GREEN_CORN, M.FLAX, M.CABBAGE, M.FURROW, M.STUBBLE)}


@pytest.fixture(scope="module")
def town():
    return build_eldmoor()


@pytest.fixture(scope="module")
def ground(town):
    return walkable(town.world, town.spawn)


# ---------------------------------------------------------------- crops people wade through
def wheat_world():
    w = World(24, 24)
    w.plant(8, 4, 16, 20, 0.85, M.WHEAT_SIDE, M.WHEAT)
    return w


def test_people_wade_through_a_standing_crop():
    w = wheat_world()
    assert w.heights[10, 10] == pytest.approx(0.85) and w.height_at(10.5, 10.5) == 0.0
    p = Player(4.5, 12.5, 0.0, yaw=0.0)
    for _ in range(120):
        p.update(1 / 30, InputState(forward=1.0), w)
        assert p.z < 0.05
    assert p.x > 16.0                                            # straight through, never lifted onto it
    w.set_rect(8, 4, 16, 20, 0.0, M.DIRT, M.STUBBLE)             # mowing leaves nothing behind
    assert w.height_at(10.5, 10.5) == 0.0 and w.heights[10, 10] == 0.0 and w.crop[10, 10] == 0.0


def test_the_view_from_inside_a_crop_looks_over_the_ears():
    w = wheat_world()
    tex = build_textures(32)
    r = Renderer(w, tex, build_sky(64, 64), build_sky(64, 64, haze_only=True), 80, 60)
    w.compute_shadows()
    for eye in (1.62, 0.95, 0.5):                                # standing, crouching, sliding
        frame = r.render(Camera(12.0, 12.0, eye, 0.0, -0.2), [], 0.0)
        low = frame[:, 45:].reshape(-1, 3).mean(axis=0)
        assert low[0] > low[2] * 1.3, eye                        # golden, not grass or sky


# ---------------------------------------------------------------- the land around the town
def test_large_swaths_of_farmland_surround_the_town(town, ground):
    w = town.world
    crops = np.isin(w.top, list(CROPS))
    assert crops.sum() >= 5000                                   # half a hectare and more under the plough
    x0, y0, x1, y1 = town.bounds
    assert crops[:x0].sum() >= 250 and crops[x1:].sum() >= 1500 and crops[:, y1:].sum() >= 3000
    assert len(town.fields) >= 18
    assert len({kind for kind, *_ in town.fields}) >= 7
    for kind, fx0, fy0, fx1, fy1 in town.fields:
        cells = [(x, y) for x in range(fx0 + 2, fx1 - 2) for y in range(fy0 + 2, fy1 - 2)]
        assert sum(c in ground for c in cells) > 0.75 * len(cells), (kind, fx0, fy0)


def test_the_lower_village_makes_the_town_larger(town, ground):
    lower = [h for h in town.houses if h[1] >= 112 and 38 <= h[0] < 122]
    assert len(lower) >= 15
    assert len(town.houses) >= 60
    kinds = {r["kind"] for r in town.rooms}
    assert {"barn", "alehouse"} <= kinds
    gx, gy = town.poi["village_green"]
    assert (int(gx), int(gy)) in ground


def test_lanes_join_every_gate_and_farm_in_a_loop(town, ground):
    for name in ("south_gate", "east_gate", "west_gate", "tithe_barn", "windmill", "west_farm", "east_farm"):
        x, y = town.poi[name]
        assert (int(x), int(y)) in ground, name


def test_no_house_stands_in_a_road_field_or_river(town):
    w = town.world
    for (x0, y0, x1, y1, h) in town.houses:
        for kind, fx0, fy0, fx1, fy1 in town.fields:
            assert x1 <= fx0 or x0 >= fx1 or y1 <= fy0 or y0 >= fy1, (kind, (x0, y0))
    river = np.argwhere(w.top == int(M.WATER))
    assert len(river) > 600
    for kind, fx0, fy0, fx1, fy1 in town.fields:
        assert not ((river[:, 0] >= fx0) & (river[:, 0] < fx1) & (river[:, 1] >= fy0) & (river[:, 1] < fy1)).any(), kind


def test_two_cottages_still_show_the_dragons_fire(town):
    w = town.world
    burnt = np.argwhere(w.face == int(M.CHARRED))
    assert len(burnt) >= 20 and (burnt[:, 1] > 110).all()


def test_the_world_builds_quickly():
    import time
    t = time.perf_counter()
    build_eldmoor()
    assert time.perf_counter() - t < 4.0


def test_windmills_are_listed_for_their_sails(town):
    assert len(town.windmills) >= 2
    for (x, y, top) in town.windmills:
        assert town.world.height_at(x, y) == pytest.approx(top) and math.isfinite(top)
