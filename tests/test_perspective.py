"""The renderer must behave like a real camera at every pitch, indoors and out.

A slow but obviously correct per-pixel ray tracer serves as the reference.
"""
import math

import numpy as np
import pytest

from dragonspire.materials import M
from dragonspire.renderer import Camera, Renderer
from dragonspire.sprites import SpriteImage, SpriteInstance
from dragonspire.textures import build_sky, build_textures
from dragonspire.world import World

W, H = 96, 54
F = (W / 2) / 0.8


@pytest.fixture(scope="module")
def assets():
    return build_textures(32), build_sky(256, 128), build_sky(256, 128, haze_only=True)


def make(world, assets):
    return Renderer(world, *assets, W, H)


def axes(cam):
    cy, sy, cp, sp = math.cos(cam.yaw), math.sin(cam.yaw), math.cos(cam.pitch), math.sin(cam.pitch)
    return (np.array([cy * cp, sy * cp, sp]), np.array([-sy, cy, 0.0]), np.array([-cy * sp, -sy * sp, cp]))


def solid(world, p):
    x, y, z = p[..., 0], p[..., 1], p[..., 2]
    cx, cy = np.floor(x).astype(int), np.floor(y).astype(int)
    ok = (cx >= 0) & (cx < world.w) & (cy >= 0) & (cy < world.h)
    cx, cy = np.where(ok, cx, 0), np.where(ok, cy, 0)
    gap = world.hollow[cx, cy] & (z >= world.floor[cx, cy]) & (z < world.ceil[cx, cy])
    return ok & (z < world.heights[cx, cy]) & ~gap


def trace(world, cam, px, py, max_t=25.0, step=0.01):
    """Depth of the first solid point along each pixel's ray, in tiny steps."""
    fwd, right, up = axes(cam)
    d = fwd + right * ((px + 0.5 - W / 2) / F)[:, None] + up * ((H / 2 - py - 0.5) / F)[:, None]
    o = np.array([cam.x, cam.y, cam.z])
    ts = np.arange(1, int(max_t / step)) * step
    hit = solid(world, o + d[:, None, :] * ts[None, :, None])
    return np.where(hit.any(axis=1), ts[hit.argmax(axis=1)], np.inf)


def compare(world, assets, cam, min_ok=0.96):
    r = make(world, assets)
    r.render(cam, [], 0.0)
    px, py = (a.ravel() for a in np.meshgrid(np.arange(2, W, 7), np.arange(1, H, 5), indexing="ij"))
    want = trace(world, cam, px, py)
    got = r.depth[px, py]
    far = np.isinf(want)
    good = np.where(far, got > 24.0, np.abs(got - np.where(far, 0, want)) < 0.06 + 0.03 * np.where(far, 0, want))
    assert good.mean() >= min_ok, f"{good.mean():.3f} of rays agree (pitch {cam.pitch})"


def city():
    rng = np.random.default_rng(4)
    w = World(48, 48)
    for _ in range(40):
        x, y = rng.integers(2, 44, 2)
        if abs(x - 24) < 3 and abs(y - 24) < 3:
            continue
        w.set_rect(x, y, x + rng.integers(1, 4), y + rng.integers(1, 4), float(rng.uniform(0.5, 7)))
    w.set_rect(22, 22, 27, 27, 0.0)
    return w


@pytest.mark.parametrize("pitch", [-1.3, -0.8, -0.35, 0.0, 0.35, 0.8, 1.3])
def test_every_pitch_matches_a_true_perspective_camera(assets, pitch):
    w = city()
    for yaw in (0.4, 2.9):
        compare(w, assets, Camera(24.4, 24.6, 1.6, yaw, pitch))
    compare(w, assets, Camera(24.4, 24.6, 9.0, 5.2, pitch))


@pytest.mark.parametrize("pitch", [-1.2, -0.5, 0.0, 0.6, 1.2])
def test_projection_is_a_rotation_not_a_shear(assets, pitch):
    """A point ``a`` radians above the line of sight lands f*tan(a) above the centre."""
    r = make(World(32, 32), assets)
    cam = Camera(10.0, 10.0, 5.0, 0.7, pitch)
    fwd, right, up = axes(cam)
    for a in (-0.3, 0.0, 0.25):
        for b in (-0.4, 0.3):
            p = np.array([cam.x, cam.y, cam.z]) + 6.0 * (fwd + up * math.tan(a) + right * math.tan(b))
            sx, sy, depth = r.project(cam, *p)
            assert sx == pytest.approx(W / 2 + F * math.tan(b), abs=1e-3)
            assert sy == pytest.approx(H / 2 - F * math.tan(a), abs=1e-3)
            assert depth == pytest.approx(6.0, abs=1e-6)


@pytest.mark.parametrize("pitch", [-0.9, 0.0, 0.7])
def test_sprites_line_up_with_the_projection(assets, pitch):
    rgb = np.zeros((8, 16, 3), np.uint8)
    rgb[..., 0] = 255
    img = SpriteImage(rgb, np.ones((8, 16), bool))
    r = make(World(64, 64), assets)
    z = 20.0
    cam = Camera(32.0, 32.0, z, 0.0, pitch)
    fwd, _, _ = axes(cam)
    c = np.array([cam.x, cam.y, cam.z]) + fwd * 6.0
    s = SpriteInstance(c[0], c[1] + 0.8, c[2] - 1.0, 2.0, img, fullbright=True)
    out = r.render(cam, [s], 0.0).astype(int)
    red = (out[..., 0] > 200) & (out[..., 1] < 60) & (out[..., 2] < 60)
    xs, ys = np.nonzero(red)
    cx, cy, _ = r.project(cam, c[0], c[1] + 0.8, c[2])
    _, top, _ = r.project(cam, c[0], c[1] + 0.8, c[2] + 1.0)
    _, bot, _ = r.project(cam, c[0], c[1] + 0.8, c[2] - 1.0)
    assert red.any()
    assert xs.mean() + 0.5 == pytest.approx(cx, abs=1.2)
    assert ys.min() == pytest.approx(top, abs=1.1)
    assert ys.max() + 1 == pytest.approx(bot, abs=1.1)


# ---------------------------------------------------------------- hollow houses
def house_world():
    w = World(40, 40)
    w.set_rect(14, 12, 22, 20, 4.5, M.TIMBER, M.ROOF_RED)
    w.carve(15, 13, 21, 19, 0.0, 2.8)
    w.carve(17, 19, 18, 20, 0.0, 2.2)          # door in the south wall
    w.carve(21, 15, 22, 16, 1.0, 2.0)          # window in the east wall
    w.set_rect(28, 10, 31, 18, 6.0)            # something to see through the window
    w.set_rect(10, 26, 26, 28, 3.0)            # and through the door
    return w


@pytest.mark.parametrize("cam", [
    Camera(17.5, 14.5, 1.6, math.pi / 2, 0.0),          # inside, looking out of the door
    Camera(16.0, 15.5, 1.6, 0.0, 0.0),                  # inside, looking out of the window
    Camera(18.2, 16.0, 1.6, 2.2, 0.9),                  # inside, looking up at the ceiling
    Camera(18.2, 16.0, 1.6, 4.0, -0.9),                 # inside, looking at the floor
    Camera(17.4, 23.0, 1.6, -math.pi / 2, 0.0),         # outside, looking in through the door
    Camera(19.0, 22.0, 1.6, -math.pi / 2 - 0.4, 0.2),   # outside, at an angle
    Camera(17.5, 19.5, 1.6, -math.pi / 2, 0.1),         # standing in the doorway
    Camera(26.0, 16.0, 1.6, math.pi, 0.0),              # through the window from outside
    Camera(18.0, 16.0, 6.1, 0.5, -0.5),                 # standing on the roof
])
def test_hollow_houses_match_the_reference(assets, cam):
    compare(house_world(), assets, cam)


@pytest.mark.parametrize("pitch", [-1.1, -0.4, 0.0, 0.5, 1.2])
def test_field_of_view_test_never_drops_anything_on_the_screen(assets, pitch):
    r = make(World(64, 64), assets)
    cam = Camera(32.0, 32.0, 6.0, 0.8, pitch)
    seen = cam.field(40.0, H / W)
    rng = np.random.default_rng(3)
    dropped = 0
    for x, y, z in rng.uniform((0, 0, 0), (64, 64, 12), (3000, 3)):
        p = r.project(cam, x, y, z)
        on_screen = p is not None and 0 <= p[0] < W and 0 <= p[1] < H and math.hypot(x - 32, y - 32) < 40
        dropped += not seen(x, y)
        assert seen(x, y) or not on_screen
    if abs(pitch) < 0.5:
        assert dropped > 1500                   # and most of what is not


@pytest.fixture(scope="module")
def eldmoor():
    from dragonspire.worldgen import build_eldmoor
    return build_eldmoor().world


@pytest.mark.parametrize("x,y,yaw,pitch", [
    (64.0, 94.5, -1.57, 0.0), (76.3, 71.4, -1.55, 0.0), (76.3, 71.4, 1.2, 0.4), (112.3, 98.3, 2.19, -0.53),
    (203.03, 98.76, 1.45, 0.42),        # right below the eaves of a house
])
def test_the_town_matches_the_reference(assets, eldmoor, x, y, yaw, pitch):
    compare(eldmoor, assets, Camera(x, y, float(eldmoor.height_at(x, y)) + 1.6, yaw, pitch))
