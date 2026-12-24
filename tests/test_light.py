import numpy as np
import pytest

from dragonspire.light import DAY, GLOAM, NIGHT, SUNRISE
from dragonspire.materials import M
from dragonspire.renderer import Camera, Decal, Glow, Renderer, Stripe
from dragonspire.sprites import SpriteImage, SpriteInstance, SpriteList
from dragonspire.textures import SKY_HORIZON_FRAC, build_sky, build_textures
from dragonspire.world import World

W, H = 160, 90


@pytest.fixture(scope="module")
def tex():
    return build_textures(32)


def make(world, tex, light=DAY, **kw):
    return Renderer(world, tex, build_sky(256, 128, light=light), build_sky(256, 128, haze_only=True, light=light), W, H,
                    light=light)


def picture(r, cam, *a, **kw):
    return r.render(cam, *(a or ([], 0.0)), **kw).astype(int).copy()


DOWN = Camera(16.5, 16.5, 1.6, 0.0, -0.6)


def test_after_a_night_the_day_is_as_it_was(tex):
    a = make(World(32, 32), tex, DAY)
    b = make(World(32, 32), tex, NIGHT)
    assert not np.array_equal(picture(a, DOWN), picture(b, DOWN))
    b.relight(tex, build_sky(256, 128), build_sky(256, 128, haze_only=True), DAY)
    assert np.array_equal(picture(a, DOWN), picture(b, DOWN))


def test_night_is_darker_and_bluer(tex):
    day = picture(make(World(32, 32), tex), DOWN)[:, 60:].mean((0, 1))
    night = picture(make(World(32, 32), tex, NIGHT), DOWN)[:, 60:].mean((0, 1))
    assert night.sum() < 0.6 * day.sum()
    assert night[2] / night[0] > 1.2 * day[2] / day[0]
    assert night.max() > 25                                    # but one can still see where to put one's feet


def test_rooms_stay_warm_at_night(tex):
    def room(light):
        w = World(32, 32)
        w.set_rect(10, 10, 24, 24, 6.0, M.TIMBER, M.THATCH)
        w.carve(11, 11, 23, 23, 0.0, 3.0)
        w.light_rooms([(11, 11, 23, 23, [(17, 17, 4.0, 1.0)])])
        return picture(make(w, tex, light), DOWN)[60:100, 50:]
    assert np.array_equal(room(DAY), room(NIGHT))


def test_lava_glows_at_night_as_by_day(tex):
    def lava(light):
        w = World(32, 32)
        w.set_rect(0, 0, 32, 32, 0.0, M.ROCK, M.LAVA)
        return picture(make(w, tex, light), DOWN)[:, 70:].mean()
    assert lava(NIGHT) == pytest.approx(lava(DAY), rel=0.05)


def test_windows_are_lit_at_night(tex):
    def wall(light):
        w = World(32, 32)
        w.set_rect(20, 0, 21, 32, 6.0, M.TIMBER_WINDOW, M.STONE_BRICK)
        return picture(make(w, tex, light), Camera(17.5, 16.5, 1.6, 0.0, 0.1))
    p = wall(NIGHT)
    panes = (p[..., 0] > 150) & (p[..., 0] > p[..., 2] + 50)
    assert panes.mean() > 0.02
    assert p[~panes].mean() < 0.6 * wall(DAY).mean()


def grey(**kw):
    return SpriteInstance(20.0, 16.5, 0.0, 2.0, SpriteImage(np.full((8, 16, 3), 200, np.uint8), np.ones((8, 16), bool)), **kw)


def test_people_are_dimmed_by_the_night_but_fires_are_not(tex):
    r = make(World(32, 32), tex, NIGHT)
    cam = Camera(16.5, 16.5, 1.2, 0.0, 0.0)
    man = picture(r, cam, [grey()], 0.0)[W // 2, H // 2]
    fire = picture(r, cam, [grey(fullbright=True)], 0.0)[W // 2, H // 2]
    assert fire.min() > 190
    assert man.max() < 0.8 * fire.max() and man[2] > man[0]


def test_people_indoors_are_not_blue(tex):
    w = World(32, 32)
    w.set_rect(10, 10, 24, 24, 6.0, M.TIMBER, M.THATCH)
    w.carve(11, 11, 23, 23, 0.0, 3.0)
    man = picture(make(w, tex, NIGHT), Camera(16.5, 16.5, 1.2, 0.0, 0.0), [grey()], 0.0)[W // 2, H // 2]
    assert man[0] == man[2]


def test_scenery_is_dimmed_too(tex):
    w = World(32, 32)
    r = make(w, tex, NIGHT)
    cam = Camera(16.5, 16.5, 1.2, 0.0, 0.0)
    a = picture(r, cam, [grey()], 0.0)
    b = picture(r, cam, [], 0.0, scenery=SpriteList(w, [grey()], NIGHT.figures))
    assert np.array_equal(a, b)


def test_the_night_sky_has_stars_and_a_moon():
    day, night = build_sky(512, 256), build_sky(512, 256, light=NIGHT)
    horizon = int(256 * SKY_HORIZON_FRAC)
    up = night[:, :horizon].astype(int)
    assert up.mean() < 0.45 * day[:, :horizon].mean()
    bright = up.min(-1) > 150
    assert 40 < bright.sum() < 0.03 * bright.size
    # the moon is the largest bright patch
    x, y = np.nonzero(up.min(-1) > 200)
    assert len(x) > 12
    haze = build_sky(512, 256, haze_only=True, light=NIGHT)
    assert np.ptp(haze[:, horizon + 10].astype(int), axis=0).max() == 0


@pytest.mark.parametrize("light", [DAY, NIGHT, GLOAM, SUNRISE])
def test_the_haze_meets_the_sky_at_the_horizon(light):
    horizon = int(256 * SKY_HORIZON_FRAC)
    sky, haze = build_sky(256, 256, light=light), build_sky(256, 256, haze_only=True, light=light)
    gap = np.abs(sky[:, horizon + 6].astype(int) - haze[:, horizon + 6]).max(-1)
    away = np.abs((np.arange(256) / 256 * 2 * np.pi - light.azimuth + np.pi) % (2 * np.pi) - np.pi) > 1.4
    assert gap[away].max() < 12                                 # a low sun may outshine it


# ------------------------------------------------------------------- decals
def test_a_stripe_runs_from_one_end_to_the_other_and_over_roofs(tex):
    w = World(40, 40)
    w.set_rect(24, 12, 28, 21, 2.0, M.TIMBER, M.ROOF_RED)
    r = make(w, tex)
    cam = Camera(20.5, 28.5, 12.0, -np.pi / 2, -0.9)
    bare = picture(r, cam)
    lines = picture(r, cam, [], 0.0, [Stripe(14.0, 16.5, 32.0, 16.5, 1.0, (255, 60, 20))])
    changed = np.abs(lines - bare).max(-1) > 25

    def at(x, y, z):
        sx, sy, _ = r.project(cam, x, y, z)
        return changed[int(sx) - 2:int(sx) + 3, int(sy) - 2:int(sy) + 3].any()
    assert at(16.0, 15.7, 0.0) and at(16.0, 17.3, 0.0)         # its edges
    assert at(26.0, 15.7, 2.0)                                  # on the roof
    assert not at(16.0, 14.0, 0.0) and not at(12.0, 16.5, 0.0) and not at(34.0, 16.5, 0.0)


def test_firelight_warms_walls_and_ground_nearby(tex):
    w = World(40, 40)
    w.set_rect(24, 0, 25, 40, 5.0, M.STONE_BRICK, M.STONE_BRICK)
    r = make(w, tex, NIGHT)
    cam = Camera(17.0, 20.5, 1.6, 0.0, 0.0)
    dark = picture(r, cam)
    lit = picture(r, cam, [], 0.0, [Glow(23.0, 20.5, 1.0, 3.4)])
    wall, floor = (W // 2, 35), (W // 2, 75)
    for spot in (wall, floor):
        gain = lit[spot] - dark[spot]
        assert gain[0] > 15 and gain[0] > gain[2]
    assert np.array_equal(lit[2, 88], dark[2, 88])              # far to the side at the player's feet


def test_shadows_still_work_beside_the_new_marks(tex):
    r = make(World(32, 32), tex)
    a = picture(r, DOWN)
    b = picture(r, DOWN, [], 0.0, [Decal(18.5, 16.5, 1.0, 0.0), Stripe(17, 20, 20, 20, 0.5, (255, 0, 0)), Glow(30, 30, 0, 2)])
    assert b.sum() < a.sum()


def test_smoke_takes_the_colour_of_the_hour():
    assert DAY.on((100, 100, 100)) == (100, 100, 100)
    r, g, b = NIGHT.on((100, 100, 100))
    assert r < g < b < 100
    assert max(SUNRISE.on((255, 255, 255))) == 255


def test_people_by_a_fire_are_lit_by_it(tex):
    grey = SpriteImage(np.full((8, 16, 3), 150, np.uint8), np.ones((8, 16), bool))
    cam = Camera(10.5, 16.5, 1.6, 0.0, 0.0)

    def middle(light, glows):
        r = make(World(32, 32), tex, light)
        return picture(r, cam, [SpriteInstance(14.5, 16.5, 0.0, 3.0, grey)], 0.0, glows)[W // 2, H // 2]
    dark = middle(NIGHT, [])
    fire = middle(NIGHT, [Glow(14.5, 17.5, 0.8, 6.0)])
    far = middle(NIGHT, [Glow(24.5, 26.5, 0.8, 6.0)])
    assert dark[2] > dark[0]                                   # blue in the night
    assert fire[0] > fire[2] and fire[0] > dark[0] + 40        # and orange by the fire
    assert np.array_equal(far, dark)
    assert np.array_equal(middle(DAY, [Glow(14.5, 17.5, 0.8, 6.0)]), middle(DAY, []))


def test_marks_are_looked_for_only_where_they_can_be_and_all_of_them_are_found(tex, monkeypatch):
    """The box on the screen that a mark is searched in must hold every pixel of it."""
    import random
    w = World(40, 40)
    w.set_rect(18, 12, 22, 18, 3.0)
    r = make(w, tex, NIGHT)
    rng = random.Random(4)
    boxes = Renderer._box
    smaller = 0
    for _ in range(60):
        marks = [Glow(rng.uniform(8, 32), rng.uniform(8, 32), rng.uniform(0, 3.5), rng.uniform(1.5, 7)) for _ in range(3)]
        for _ in range(3):
            x, y = rng.uniform(8, 32), rng.uniform(8, 32)
            marks.append(Decal(x, y, rng.uniform(0.5, 4), w.height_at(x, y), color=rng.choice([None, (255, 80, 20)])))
        cam = Camera(rng.uniform(5, 35), rng.uniform(5, 35), rng.uniform(1.2, 7.0), rng.uniform(-3.1, 3.1), rng.uniform(-1.3, 1.2))
        cam.z += w.height_at(cam.x, cam.y)
        quick = r.render(cam, [], 0.0, marks).copy()
        for m in marks:
            box = boxes(r, cam, m)
            smaller += box is None or (box[1] - box[0]) * (box[3] - box[2]) < 0.5 * r.w * r.h
        monkeypatch.setattr(Renderer, "_box", lambda self, cam, d: (0, self.w, 0, self.h))
        assert np.array_equal(quick, r.render(cam, [], 0.0, marks))
        monkeypatch.setattr(Renderer, "_box", boxes)
    assert smaller > 180                                         # of 360


def test_the_light_of_two_fires_adds_up(tex):
    r = make(World(40, 40), tex, NIGHT)
    cam = Camera(17.0, 20.5, 1.6, 0.0, -0.5)
    one, two = Glow(20.0, 20.5, 2.4, 3.4, (0.5, 0.3, 0.1)), Glow(20.0, 20.5, 2.4, 3.4, (1.0, 0.6, 0.2))
    assert np.abs(picture(r, cam, [], 0.0, [one, one]) - picture(r, cam, [], 0.0, [two])).max() <= 1
    assert picture(r, cam, [], 0.0, [two]).sum() > picture(r, cam, [], 0.0, [one]).sum() + 1000


def test_firelight_falls_the_same_with_water_in_the_picture(tex):
    dry, wet = World(40, 40), World(40, 40)
    wet.set_rect(20, 22, 26, 26, 0.0, top=M.WATER)
    cam = Camera(17.0, 20.5, 1.6, 0.0, -0.5)
    fires = [Glow(20.0, 19.5, 0.5, 2.0), Glow(21.0, 19.0, 0.5, 2.0)]
    a, b = (picture(make(w, tex, NIGHT), cam, [], 0.0, fires) for w in (dry, wet))
    left = slice(0, W // 2 - 5)                                  # the pond is on the right
    assert np.array_equal(a[left], b[left])
    assert not np.array_equal(a, b)


@pytest.mark.parametrize("light", (DAY, NIGHT, GLOAM, SUNRISE), ids=lambda v: v.name)
def test_the_brightest_walls_do_not_turn_green_in_the_haze(light):
    """White paint in full sun, seen through the haze, once ran over the top and lost its red."""
    away = light.azimuth + np.pi                                 # looking at the walls that face the sun
    seen = 0
    for far in range(4, 64, 4):
        w = World(240, 240)
        x, y = (120 + far if step > 0 else 116 - far for step in (np.cos(away), np.sin(away)))
        w.set_rect(x, 0, x + 4, 240, 30.0)
        w.set_rect(0, y, 240, y + 4, 30.0)
        r = make(w, tex_white(), light)
        r.tex[:] = 0xFFFFFF                                      # lamplit panes are as bright at night
        p = picture(r, Camera(120.5, 120.5, 1.6, away, 0.1))
        wall = np.isfinite(r.depth) & (r.flat == 0)
        seen += int(wall.sum())
        if wall.any():
            assert (p.max(-1) - p.min(-1))[wall].max() < 120, far
    assert seen > 40_000


def tex_white():
    return np.full((len(M), 32, 32, 3), 255, np.uint8)


def test_many_fires_do_not_wash_the_colours_out(tex):
    w = World(40, 40)
    w.set_rect(0, 0, 40, 40, 0.0, top=M.STONE_BRICK)
    r = make(w, tex, NIGHT)
    cam = Camera(17.0, 20.5, 1.6, 0.0, -0.5)
    dark, lit = (picture(r, cam, [], 0.0, [Glow(20.0, 20.5, 0.5, 4.0)] * n).reshape(-1, 3) for n in (0, 12))
    near = (lit - dark)[:, 0] > 60
    assert near.sum() > 500
    red, green, blue = lit[near].mean(0)
    assert red > 1.3 * green and green > blue


def test_street_lamps_burn_by_night_and_not_by_day(tmp_path, monkeypatch):
    monkeypatch.setenv("DRAGONSPIRE_HOME", str(tmp_path))
    from dragonspire.game import Game
    from dragonspire.light import DAY, GLOAM, NIGHT, SUNRISE
    g = Game(headless=True, quality="low")
    g.start_new_game()
    i = next(i for i, p in enumerate(g.town.props) if p.kind == "lamp")

    def pane():
        img = g.scenery.images[i]
        return int(img.rgb[img.mask].astype(int).sum(-1).max()) * g.scenery.data[5][i]
    assert g.light is DAY
    day = pane()
    for light in (NIGHT, GLOAM):
        g.set_light(light)
        assert pane() > 550 > 1.4 * day                          # nothing of the night's blue on it
    g.set_light(SUNRISE)
    assert pane() < 400


# ------------------------------------------------------------------- the beam
def test_a_beam_of_light_hangs_in_the_air_and_walls_cut_it_off(tex):
    from dragonspire.renderer import Beam
    w = World(40, 40)
    cam = Camera(20.0, 30.0, 1.6, -np.pi / 2, 0.0)
    beam = Beam(20.0, 14.0, 12.0, 20.0, 18.0, 0.0, 3.0, (255, 236, 170), 0.5)
    r = make(w, tex, GLOAM)
    changed = (picture(r, cam, [], 0.0, [beam]) != picture(r, cam, [], 0.0)).any(axis=2)
    mid = W // 2
    assert changed[mid - 3:mid + 3, :H // 2].any()               # against the sky
    assert not changed[:4].any() and not changed[-4:].any()      # and not everywhere
    w.set_rect(0, 24, 40, 26, 30.0, M.ROCK, M.ROCK)
    r = make(w, tex, GLOAM)
    assert np.array_equal(picture(r, cam, [], 0.0, [beam]), picture(r, cam, [], 0.0))     # behind a wall nobody sees it
