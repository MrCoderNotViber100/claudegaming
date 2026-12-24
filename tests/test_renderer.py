import math

import numpy as np
import pytest

from dragonspire.materials import M
from dragonspire.renderer import Camera, Renderer
from dragonspire.sprites import SpriteImage, SpriteInstance
from dragonspire.textures import build_sky, build_textures
from dragonspire.world import World

W, H = 160, 90          # focal length f = (W/2)/0.8 = 100 px, horizon row 45


@pytest.fixture(scope="module")
def assets():
    return build_textures(32), build_sky(256, 128), build_sky(256, 128, haze_only=True)


def make(world, assets, w=W, h=H):
    tex, sky, haze = assets
    return Renderer(world, tex, sky, haze, w, h)


def red_sprite():
    rgb = np.zeros((8, 16, 3), np.uint8)
    rgb[..., 0] = 255
    return SpriteImage(rgb, np.ones((8, 16), bool))


def test_render_shape_dtype(assets):
    r = make(World(32, 32), assets)
    img = r.render(Camera(16, 16, 1.6, 0.0, 0.0), [], 0.0)
    assert img.shape == (W, H, 3)
    assert img.dtype == np.uint8
    assert r.depth.shape == (W, H)


def test_wall_ahead_fills_center_column(assets):
    w = World(32, 32)
    w.set_rect(20, 0, 21, 32, 10.0, M.STONE_BRICK, M.STONE_BRICK)
    r = make(w, assets)
    r.render(Camera(16.5, 16.5, 1.6, 0.0, 0.0), [], 0.0)
    assert abs(r.depth[W // 2, H // 2] - 3.5) < 0.05
    assert r.depth[W // 2, 3] < 4.0          # 10 m wall reaches the top of the screen


def test_sky_above_horizon_in_open_world(assets):
    # 128-cell map: the 40 m border cliff is 64 m away, beyond the 46 m view distance
    r = make(World(128, 128), assets)
    r.render(Camera(64, 64, 1.6, 0.0, 0.0), [], 0.0)
    assert np.isinf(r.depth[:, 10]).all()
    assert np.isfinite(r.depth[:, 80]).all()


def test_ground_distance_matches_projection(assets):
    r = make(World(64, 64), assets)
    r.render(Camera(32, 32, 1.6, 0.0, 0.0), [], 0.0)
    y = 70                                   # pixel centre 70.5 -> 25.5 px below horizon
    expected = 1.6 * 100 / (y + 0.5 - 45)
    assert abs(r.depth[W // 2, y] - expected) < 0.05


def test_rooftop_seen_from_above(assets):
    w = World(32, 32)
    w.set_rect(18, 10, 24, 22, 2.0, M.TIMBER, M.ROOF_RED)
    r = make(w, assets)
    r.render(Camera(16.5, 16.5, 5.0, 0.0, -0.4), [], 0.0)
    # the roof top surface is visible: some pixel at roof height
    assert r.is_top.any()
    assert np.isclose(r.surf_h[r.is_top & (r.depth < 8)], 2.0).any()


def test_sprite_hidden_behind_low_wall(assets):
    w = World(32, 32)
    w.set_rect(20, 0, 21, 32, 1.0)
    r = make(w, assets)
    spr = SpriteInstance(24.5, 16.5, 0.0, 2.0, red_sprite())
    out = r.render(Camera(16.5, 16.5, 1.6, 0.0, 0.0), [spr], 0.0)
    col = out[W // 2].astype(int)
    red = (col[:, 0] > 150) & (col[:, 1] < 90) & (col[:, 2] < 90)
    rows = np.nonzero(red)[0]
    assert rows.size > 10
    # sprite top at row 40; the 1 m wall top is at row 62.1, hiding the sprite below it
    assert rows.min() <= 41
    assert rows.max() <= 62


def test_sprite_in_front_of_wall_visible(assets):
    w = World(32, 32)
    w.set_rect(20, 0, 21, 32, 4.0)
    r = make(w, assets)
    spr = SpriteInstance(18.5, 16.5, 0.0, 1.0, red_sprite())
    out = r.render(Camera(16.5, 16.5, 1.6, 0.0, 0.0), [spr], 0.0)
    # sprite spans rows 75..90 (1 m tall at 2 m); the wall behind is at 3.5 m
    assert out[W // 2, 82, 0] > 150 and out[W // 2, 82, 1] < 90


def test_render_extreme_pitch_and_flush_wall(assets):
    w = World(32, 32)
    w.set_rect(20, 0, 21, 32, 30.0)
    r = make(w, assets)
    for pitch in (-1.3, 1.3):
        for yaw in (0.0, 0.3, math.pi):
            r.render(Camera(19.72, 16.5, 1.6, yaw, pitch), [], 0.0)
            assert not np.isnan(r.depth).any()
            assert (r.depth > 0).all()


def test_set_resolution_changes_output(assets):
    r = make(World(16, 16), assets)
    r.set_resolution(80, 45)
    img = r.render(Camera(8, 8, 1.6, 0.0, 0.0), [], 0.0)
    assert img.shape == (80, 45, 3)


def test_project_point_ahead_is_screen_centre(assets):
    r = make(World(32, 32), assets)
    cam = Camera(10.0, 10.0, 1.6, 0.0, 0.0)
    sx, sy, depth = r.project(cam, 15.0, 10.0, 1.6)
    assert abs(sx - W / 2) < 1e-6
    assert abs(sy - H / 2) < 1e-6
    assert abs(depth - 5.0) < 1e-6
    assert r.project(cam, 5.0, 10.0, 1.6) is None     # behind the camera


def test_soft_pictures_let_through_what_is_behind(assets):
    """Smoke: half of it is the wall behind, and it hides nothing that is drawn later."""
    w = World(32, 32)
    w.set_rect(24, 0, 25, 32, 6.0)
    r = make(w, assets)
    cam = Camera(16.5, 16.5, 1.6, 0.0, 0.0)
    plain = r.render(cam, [], 0.0)[W // 2, H // 2].astype(int)
    grey = np.full((8, 8, 3), 40, np.uint8)
    img = SpriteImage.soft(grey, np.full((8, 8), 128, np.uint8))
    puff = SpriteInstance(20.5, 16.5, 0.0, 4.0, img, blend="soft", fullbright=True)
    out = r.render(cam, [puff], 0.0)[W // 2, H // 2].astype(int)
    assert np.all(np.abs(out - (plain + 40) / 2) < 14)
    assert r.depth[W // 2, H // 2] > 6.0                                       # the smoke has left no depth
    clear = SpriteInstance(20.5, 16.5, 0.0, 4.0, SpriteImage.soft(grey, np.zeros((8, 8), np.uint8)), blend="soft")
    assert np.array_equal(r.render(cam, [clear], 0.0)[W // 2, H // 2].astype(int), plain)


def test_embers_redden_the_sky_and_the_haze(assets):
    w = World(32, 32)
    r = make(w, assets)
    cam = Camera(16.5, 16.5, 1.6, 0.0, 0.25)
    before = r.render(cam, [], 0.0).astype(int)
    r.set_embers(1.0)
    after = r.render(cam, [], 0.0).astype(int)
    low = before[W // 2, H // 2 - 4], after[W // 2, H // 2 - 4]
    assert low[1][0] - low[0][0] > 15 or low[1][0] == 255                      # redder near the horizon
    r.set_embers(0.0)
    assert np.array_equal(r.render(cam, [], 0.0).astype(int), before)


def test_a_bank_of_fire_is_wider_than_one_tongue():
    from dragonspire.fx_art import build_bank_images, build_flame_images, build_smoke_images
    bank, tongue = build_bank_images(), build_flame_images()
    assert len(bank) == len(tongue)
    for img in bank:
        cols = img.mask.any(axis=1)
        assert img.aspect > 1.3 and cols.mean() > 0.9                          # it burns from end to end
        tops = img.h - img.mask.sum(axis=1)
        assert tops.std() > 4                                                  # in tongues of different height
    assert not np.array_equal(bank[0].packed, bank[3].packed)
    smoke = build_smoke_images()
    a = np.concatenate([(s.packed >> 24).ravel() for s in smoke])
    assert 6 <= len(smoke) and a.max() < 200 and 0.1 < (a > 8).mean() < 0.9
    for s in smoke:                                                            # no hard edge anywhere
        alpha = (s.packed >> 24).astype(int)
        assert alpha[0].max() < 12 and alpha[-1].max() < 12 and alpha[:, 0].max() < 12
