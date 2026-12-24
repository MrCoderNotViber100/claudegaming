"""The Ashen Pass: five shelters, each with something of its own."""
import math

import pytest

from dragonspire.chapters import AshenPass
from dragonspire.game import Game
from dragonspire.player import InputState
from dragonspire.renderer import Beam, Decal, Stripe

DT = 1 / 30


@pytest.fixture(scope="module")
def shared(tmp_path_factory):
    with pytest.MonkeyPatch.context() as m:
        m.setenv("DRAGONSPIRE_HOME", str(tmp_path_factory.mktemp("home")))
        yield Game(headless=True, quality="low")


@pytest.fixture
def g(shared):
    shared.begin_vengeance()
    shared.top_scene().finish()
    shared.tale.go(4)
    shared.open_gate()
    shared.player.god = True
    return shared


def go_to(g, s, dx=0.0, dy=0.0, yaw=0.0):
    x, y = s.x + dx, s.y + dy
    g.player.respawn(x, y, g.world.surface_at(x, y, s.z + 0.5), yaw)
    g.step(DT, InputState())


def run(g, seconds):
    for _ in range(int(seconds / DT)):
        g.step(DT, InputState())


def roofed(g, s):
    return sum(bool(g.world.hollow[x, y]) for x, y in s.cells)


# ---------------------------------------------------------------- the shelters
def test_one_roof_is_half_gone(g):
    whole, half = g.tale.ground.shelters[0], g.tale.ground.shelters[1]
    assert roofed(g, whole) == len(whole.cells) and 0.3 < roofed(g, half) / len(half.cells) < 0.7
    open_ = [(x + 0.5, y + 0.5) for x, y in half.cells if not g.world.hollow[x, y]]
    assert all(g.tale.ground.shelter_at(x, y, g.world.surface_at(x, y, half.z + 1.0)) is None for x, y in open_)


def test_there_is_a_gap_in_the_road_that_can_be_jumped(g):
    """Two metres across, two deep: jumped it costs nothing, fallen into it costs time."""
    a, b = g.tale.ground.shelters[2:4]
    mind, w, p = g.dragon.mind, g.world, g.player
    start, end = mind.along(a.x + 2.0, a.y), mind.along(b.x - 2.0, b.y)
    floor = [w.height_at(*mind.at(start + k * 0.25)) for k in range(int((end - start) / 0.25))]
    drop = min(floor)
    assert floor[0] - drop > 1.0 and 1.5 < 0.25 * sum(z < drop + 0.6 for z in floor) < 3.2
    s = start
    p.respawn(*mind.at(s), w.height_at(*mind.at(s)), 0.0)
    lowest = 99.0
    for _ in range(int(6 / DT)):
        x, y = mind.at(mind.along(p.x, p.y) + 2.0)
        p.yaw = math.atan2(y - p.y, x - p.x)
        edge = w.height_at(p.x + 0.45 * math.cos(p.yaw), p.y + 0.45 * math.sin(p.yaw)) < p.z - 0.8
        g.step(DT, InputState(forward=1.0, jump=edge and p.on_ground, jump_held=True))
        lowest = min(lowest, p.z)
        if p.x > b.x - 2.0:
            break
    assert p.x > b.x - 2.0 and lowest > drop + 1.0


def test_one_roof_gives_way_and_gives_her_a_reason_to_look(g):
    s = g.tale.ground.shelters[3]
    run(g, 2.0)
    assert not g.tale.chapter.bars()                              # it waits until somebody is under it
    go_to(g, s)
    assert g.world.indoors(g.player.x, g.player.y, g.player.z + 0.1)
    run(g, 1.0)
    assert any("roof" in b[0].lower() for b in g.tale.chapter.bars())
    run(g, AshenPass.HOLDS + 0.2)
    assert roofed(g, s) == 0 and not g.world.indoors(g.player.x, g.player.y, g.player.z + 0.1)
    assert g.tale.ground.shelter_at(s.x, s.y, s.z) is None
    assert g.dragon.mind.plan == "listen" or g.dragon.mind.exposure > 0
    assert g.world.max_height_in_circle(s.x, s.y, 0.4) < s.z + 1.0    # one can still walk out
    g.draw()


def test_after_a_defeat_the_roof_is_whole_again(g):
    s = g.tale.ground.shelters[3]
    go_to(g, s)
    run(g, AshenPass.HOLDS + 0.5)
    g.player.god = False
    g.player.damage(9999)
    run(g, 2.5)
    g.top_scene().rise()
    assert roofed(g, s) == len(s.cells)
    run(g, 0.5)
    assert g.world.indoors(g.player.x, g.player.y, g.player.z + 0.1)
    assert not any("roof" in b[0].lower() and b[1] < 0.8 for b in g.tale.chapter.bars())


# ------------------------------------------------------------------ humming to it
def test_under_a_roof_one_can_hum_and_the_egg_keeps_still(g):
    ch, s = g.tale.chapter, g.tale.ground.shelters[2]
    g.state.set_flag("mark:2")
    go_to(g, s)
    ch.knock_in, ch.stirring = 1.5, True
    target = g.interact_target()
    assert "hum" in target.prompt.lower()
    target.action()
    run(g, AshenPass.HUM + 0.2)
    assert ch.knock_in > 13 and not ch.stirring and not ch.knocked
    assert g.interact_target() is None or "hum" not in g.interact_target().prompt.lower()     # once under each roof
    go_to(g, g.tale.ground.shelters[4])
    g.state.set_flag("mark:4")
    assert "hum" in g.interact_target().prompt.lower()


def test_nobody_hums_in_the_open_or_while_walking_away(g):
    ch, s = g.tale.chapter, g.tale.ground.shelters[2]
    g.state.set_flag("mark:2")
    go_to(g, s, dx=5.0)
    assert g.interact_target() is None
    go_to(g, s)
    ch.knock_in = 8.0
    g.interact_target().action()
    run(g, 0.3)
    go_to(g, s, dx=5.0)
    run(g, AshenPass.HUM)
    assert ch.knock_in < 8.0


# --------------------------------------------------------------- what they wrote
def test_the_wardens_scratched_something_under_every_roof(g):
    from dragonspire.vengeance_story import MARKS
    said = []
    for i, s in enumerate(g.tale.ground.shelters):
        go_to(g, s, dx=s.mark[0] - s.x, dy=(s.mark[1] - s.y) * 0.3)
        target = g.interact_target()
        assert "scratched" in target.prompt, i
        target.action()
        said.append(g.tale.chapter.thought()[0])
        assert g.state.flag(f"mark:{i}")
        assert g.world.indoors(*s.mark, s.z + 0.2)
    assert len(set(said)) == len(MARKS) == 5
    images = [x.image for x in g.tale.chapter.sprites(g.player.camera(), lambda *a: True)]
    assert images.count(g.prop_images["waystone"][0]) == 5
    g.draw()


# ------------------------------------------------------------------ what one sees
def test_where_she_looks_has_an_edge(g):
    ch, mind = g.tale.chapter, g.dragon.mind
    rim = [d for d in ch.decals() if isinstance(d, Decal)]
    assert len(rim) == 1 and rim[0].color and rim[0].deep > 1.0
    assert rim[0].r == pytest.approx(mind.RADIUS, abs=0.3)
    calm = rim[0].color
    mind.exposure = 0.5
    assert [d for d in ch.decals() if isinstance(d, Decal)][0].color != calm


def test_the_cloak_can_be_seen_to_help(shared):
    g = shared
    seen = {}
    for cloak in (False, True):
        g.begin_vengeance()
        g.top_scene().finish()
        if cloak:
            g.state.set_flag("cloaked")
        g.tale.go(4)
        ch, mind = g.tale.chapter, g.dragon.mind
        mind.exposure = 0.3
        seen[cloak] = mind.PATIENCE, [b[3] for b in ch.bars() if b[0] == "eye"], ch.held()[0], mind.RADIUS
    assert seen[True][0] >= 1.4 * seen[False][0]
    assert "cloak" in seen[True][1][0].lower() and "cloak" not in seen[False][1][0].lower()
    assert seen[True][2] != seen[False][2]                        # grey sleeves round the egg
    assert seen[True][3] < 0.75 * seen[False][3]                  # and one can see how much less she sees
    g.draw()


def test_her_eyes_can_be_seen(g):
    d = g.dragon
    beam = [x for x in g.tale.chapter.decals() if isinstance(x, Beam)]
    assert len(beam) == 1
    assert math.dist((beam[0].x0, beam[0].y0, beam[0].z0), d.head_pos()) < 0.5
    assert math.dist((beam[0].x1, beam[0].y1), d.mind.gaze) < 0.1 and beam[0].r == pytest.approx(d.mind.RADIUS, abs=0.3)
    g.draw()


# ----------------------------------------------------------------- she comes down
def seen_at(g, x, seconds=6.0):
    """Stand at ``x`` on the road until she has come down."""
    mind, w = g.dragon.mind, g.world
    y = mind.at(mind.along(x, 30.5))[1]
    g.player.respawn(x, y, w.surface_at(x, y, w.height_at(x, y) + 0.5), 0.0)
    mind.g, mind.gaze = mind.along(x, y), (x, y)
    mind.s = mind.g + 9.0
    g.dragon.x, g.dragon.y = mind.at(mind.s)
    g.dragon.z = w.height_at(x, y) + mind.HEIGHT
    mind.exposure = 0.95
    for _ in range(int(seconds / DT)):
        g.step(DT, InputState())
        if mind.plan == "block":
            return mind
    raise AssertionError(mind.plan)


def test_whoever_is_seen_finds_her_in_the_way(g):
    shelter = g.tale.ground.shelters[0]
    mind = seen_at(g, shelter.x + 5.0)
    assert g.dragon.x > g.player.x + 4.0 and g.dragon.z < g.player.z + 3.0
    assert not any(isinstance(d, Beam) for d in g.tale.chapter.decals())
    run(g, 0.8)
    assert any(isinstance(d, Stripe) for d in g.tale.chapter.decals())
    assert any("road" in b[0].lower() and "roof" in b[3] for b in g.tale.chapter.bars())
    g.draw()
    go_to(g, shelter)
    run(g, 0.3)
    assert mind.plan == "block"
    g.tale.chapter.hum(0)
    run(g, AshenPass.HUM + 3.0)
    assert mind.plan in ("leave", "sweep") and g.dragon.state == "fly"


def test_after_a_defeat_she_is_in_the_air(g):
    seen_at(g, g.tale.ground.shelters[1].x + 5.0)
    g.player.god = False
    g.player.damage(1000.0)
    g.tale.chapter.rise()
    assert g.dragon.state == "fly" and g.dragon.mind.plan == "sweep" and g.dragon.z > 6.0


def test_nobody_simply_walks_through(g):
    """Always onward, never waiting: that was possible once."""
    p, w, mind = g.player, g.world, g.dragon.mind
    for seed in range(4):
        g.tale.go(4)
        mind = g.dragon.mind
        mind.rng.seed(seed)
        g.player.god = False
        run(g, seed * 2.0)
        p.respawn(93.0, 30.6, w.surface_at(93.0, 30.6, 0.0), 0.0)
        t, worst = 0.0, 0.0
        while g.tale.stage == 4 and p.alive and t < 45:
            t += DT
            x, y = mind.at(mind.along(p.x, p.y) + 3.0)
            nxt = next((s for s in g.tale.ground.shelters if 0.4 < s.x - p.x < 4.5), None)
            x, y = (nxt.x + 0.3, nxt.y) if nxt else (x, y)
            p.yaw = math.atan2(y - p.y, x - p.x)
            edge = w.surface_at(p.x + math.cos(p.yaw) * 0.45, p.y + math.sin(p.yaw) * 0.45, p.z + 0.2) < p.z - 1.2
            rise = max(w.surface_at(p.x + math.cos(p.yaw) * k, p.y + math.sin(p.yaw) * k, p.z + 0.2) for k in (0.5, 0.8)) - p.z
            g.step(DT, InputState(forward=1.0, jump=(rise > 0.38 or edge) and p.on_ground, jump_held=rise > 0.3 or not p.on_ground))
            worst = max(worst, p.x)
        assert g.tale.stage == 4, f"seed {seed}: through after {t:.0f} s"
