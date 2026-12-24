"""Six people on six roofs, and what keeps each of them up there."""
import math

import pytest

from dragonspire.cutscene import Cutscene
from dragonspire.game import Game
from dragonspire.player import InputState
from dragonspire.ui import screens
from dragonspire.vengeance_story import REFUGE

DT = 1 / 30


@pytest.fixture(scope="module")
def shared(tmp_path_factory):
    with pytest.MonkeyPatch.context() as m:
        m.setenv("DRAGONSPIRE_HOME", str(tmp_path_factory.mktemp("home")))
        yield Game(headless=True, quality="low")


@pytest.fixture
def game(shared):
    g = shared
    g.begin_vengeance()
    assert isinstance(g.top_scene(), Cutscene)
    g.top_scene().finish()
    g.player.god = True
    g.dragon.mind.wait = 1e9                    # she leaves one alone
    return g


def run(g, seconds, inp=None):
    for _ in range(int(seconds / DT)):
        g.step(DT, inp or InputState())


def stand(g, x, y, z=None, at=None):
    p = g.player
    p.respawn(x, y, g.world.max_height_in_circle(x, y, p.radius) if z is None else z)
    p.god = True
    if at is not None:
        p.yaw = math.atan2(at[1] - y, at[0] - x)
    g.step(DT, InputState())


def beside(g, name, d=1.4):
    """Next to somebody who is still up there; returns (their rescue, what E would do)."""
    r = g.tale.chapter.rescues[name]
    s = r.soul
    for a in range(0, 360, 30):
        x, y = s.x + d * math.cos(math.radians(a)), s.y + d * math.sin(math.radians(a))
        if abs(g.world.max_height_in_circle(x, y, g.player.radius) - s.z) < 0.2:
            stand(g, x, y, at=(s.x, s.y))
            return r, g.interact_target()
    raise AssertionError(f"no room next to {name}")


def test_nobody_simply_comes_along(game):
    for name in ("greta", "finn", "monk", "tomas", "rosalind"):
        r, target = beside(game, name)
        assert target is not None, name
        target.action()
        assert not r.soul.safe, name
        r.again()
    assert len({type(r) for r in game.tale.chapter.rescues.values()}) == 6


def test_everybody_calls_for_what_they_need(game):
    calls = [r.call() for r in game.tale.chapter.rescues.values()]
    assert len(set(calls)) == 6
    assert "lute" in calls[1] and "cart" in calls[5]


def test_greta_will_not_walk_through_fire(game):
    b = game.tale.chapter.blaze
    r, target = beside(game, "greta")
    near = [f for f in b.burning if abs(f.z - r.soul.z) < 1 and math.hypot(f.x - r.soul.x, f.y - r.soul.y) < 6]
    assert len(near) == 2
    for f in near:
        assert not r.ready
        b.fill()
        game.tale.chapter.douse(f)
    assert r.ready
    _, target = beside(game, "greta")
    target.action()
    assert r.soul.safe


def test_water_for_greta_stands_in_the_street(game):
    """It has to be carried up to her: a hard landing, or a dragon, and one starts again."""
    ch = game.tale.chapter
    s = ch.rescues["greta"].soul
    near = [w for w in ch.blaze.water if math.dist(w[:2], (s.x, s.y)) < 9.0]
    assert near and all(w[2] < 1.0 for w in near)


def test_finn_wants_his_lute(game):
    ch = game.tale.chapter
    r, _ = beside(game, "finn")
    x, y, z = r.lute
    assert abs(game.world.height_at(x, y) - z) < 0.01 and z > 4
    assert any(m[3] == "Finn's lute" for m in ch.markers()) or r.asked is False
    stand(game, x + 1.0, y, at=(x, y))
    target = game.interact_target()
    assert "lute" in target.prompt
    target.action()
    assert r.ready and not any("lute" in (t.prompt or "") for t in ch.targets())
    _, target = beside(game, "finn")
    target.action()
    assert r.soul.safe


def test_the_bell_must_be_heard_and_she_hears_it_too(game):
    ch = game.tale.chapter
    r, target = beside(game, "monk")
    level = ch.blaze.level
    game.dragon.mind.wait = 5.0
    for i in range(3):
        assert not r.ready
        target = game.interact_target()
        assert "bell" in target.prompt.lower()
        target.action()
        target.action()                                        # the rope is still on its way up
        assert r.rung == i + 1
        run(game, r.SWING + 0.05)
    assert r.ready and ch.blaze.level < level - 3
    stripe = game.dragon.mind.stripe
    assert stripe is not None
    assert math.hypot((stripe[0] + stripe[2]) / 2 - r.soul.x, (stripe[1] + stripe[3]) / 2 - r.soul.y) < 3
    beside(game, "monk")
    game.interact_target().action()
    assert r.soul.safe


def test_there_is_time_to_leave_the_bell_tower(game):
    """She comes for the bell; three pulls and out must be possible, but only just."""
    r, _ = beside(game, "monk")
    game.dragon.mind.wait = 5.0
    r.toll()
    t = 0.0
    while game.dragon.breathing <= 0 and t < 15:
        run(game, DT)
        t += DT
    assert 2 * r.SWING + 1.5 < t < 2 * r.SWING + 6.0, t


def test_old_tomas_is_carried_to_the_chapel(game):
    ch = game.tale.chapter
    r, target = beside(game, "tomas")
    target.action()
    assert ch.hands_full and ch.pace < 0.9 and ch.held()[0] == "tomas"
    assert game.npc("tomas") is None and not r.soul.safe
    ch.blaze.bucket = False
    x, y, z = ch.blaze.water[6]
    stand(game, x + 0.8, y, z, at=(x, y))
    assert game.interact_target() is None                      # no hand free for a bucket
    run(game, 1.0)
    assert [m[3] for m in ch.markers()][0] == "The way down"
    stand(game, 104.6, 72.5)
    run(game, 1.0)
    assert not r.soul.safe                                      # the street burns too
    assert "chapel" in [m[3] for m in ch.markers()][0].lower()
    stand(game, REFUGE[0] + 4.0, REFUGE[1])
    run(game, 1.0)
    assert r.soul.safe and not ch.hands_full and game.npc("tomas") is not None


def test_tomas_tells_his_story_on_the_way(game):
    """The three things he has to say come one after the other, all of them before the door."""
    ch = game.tale.chapter
    r, target = beside(game, "tomas")
    target.action()
    ch.thoughts.clear()
    road = math.dist((r.soul.x, r.soul.y), REFUGE)
    told = []
    for k in range(1, 20):
        a = k / 20
        x, y = r.soul.x + (REFUGE[0] - r.soul.x) * a, r.soul.y + (REFUGE[1] - r.soul.y) * a
        before = r.told
        game.player.respawn(x, y, 12.0)
        r.update(DT)
        told += [a * road] * (r.told - before)
    assert len(told) == 3 and told[0] > 3.0 and told[1] - told[0] > 8.0 and told[2] - told[1] > 8.0


def test_who_falls_with_tomas_finds_him_on_the_roof_again(game):
    ch, p = game.tale.chapter, game.player
    r, target = beside(game, "tomas")
    target.action()
    p.god = False
    p.damage(9999)
    run(game, 2.0)
    top = game.top_scene()
    assert isinstance(top, screens.DeathScene)
    top.rise()
    assert not ch.hands_full and not r.soul.safe
    who = game.npc("tomas")
    assert who is not None and abs(who.z - r.soul.z) < 0.1


def test_the_bakery_roof_does_not_wait(game):
    ch = game.tale.chapter
    r = ch.rescues["nell"]
    run(game, 3.0)
    assert r.left is None                                      # not before one is there
    stand(game, 124.0, 74.0)
    run(game, r.STAY + 0.3)
    left = r.left
    assert 15 < left <= r.TIME and any("bakery" in b[0].lower() for b in ch.bars())
    _, target = beside(game, "nell")
    target.action()
    assert r.soul.safe and not any("bakery" in b[0].lower() for b in ch.bars())


def test_who_comes_too_late_finds_nell_under_the_beams(game):
    ch = game.tale.chapter
    r = ch.rescues["nell"]
    stand(game, 124.0, 74.0)
    level = ch.blaze.level
    run(game, r.STAY + r.TIME + 1.0)
    assert r.fallen and not r.soul.safe
    assert ch.blaze.level > level + 8
    who = game.npc("nell")
    assert abs(who.z - r.soul.z) < 0.1 and who.z < 1.5
    # through the door, along the floor
    stand(game, 130.5, 70.6, 0.0, at=(130.5, 68.0))
    p = game.player
    for _ in range(90):
        p.yaw = math.atan2(r.soul.y - p.y, r.soul.x - p.x)
        game.step(DT, InputState(forward=1.0))
        if math.hypot(r.soul.x - p.x, r.soul.y - p.y) < 1.3:
            break
    game.interact_target().action()
    assert r.soul.safe


def test_burning_hay_lies_in_the_way_of_the_cart(game):
    ch = game.tale.chapter
    r, b = ch.rescues["rosalind"], ch.blaze
    f = r.hay
    assert f.burning and f.z < 0.5 and r.cart[0] > f.x + 1.0
    for _ in range(8):
        r.shove()
        run(game, 1.1)
    assert not r.there and r.cart[0] > f.x + 0.8
    x, y = r.cart
    stand(game, x + 1.9, y, 0.0, at=(x, y))
    b.bucket = False
    target = game.interact_target()
    assert "cart" in target.prompt and "fire" in target.title.lower()
    assert any(math.dist(w[:2], (f.x, f.y)) < 9.0 and w[2] < 1.0 for w in b.water)     # and water is not far
    b.fill()
    assert b.douse(f)
    for _ in range(8):
        r.shove()
        run(game, 1.1)
    assert r.there


def test_rosalind_jumps_into_the_hay(game):
    ch = game.tale.chapter
    r = ch.rescues["rosalind"]
    ch.blaze.fill()
    ch.blaze.douse(r.hay)
    shoves = 0
    while not r.there and shoves < 12:
        x, y = r.cart
        assert game.world.height_at(x, y) < 0.3
        stand(game, x + 1.9, y, 0.0, at=(x, y))
        target = game.interact_target()
        assert "cart" in target.prompt
        target.action()
        shoves += 1
        run(game, 1.2)
    assert 3 <= shoves <= 8
    top = game.npc("rosalind").z
    zs = []
    for _ in range(int(3.0 / DT)):
        run(game, DT)
        if not r.soul.safe:
            n = game.npc("rosalind")
            zs.append(n.z)
            assert n.z > game.world.height_at(n.x, n.y) - 0.05
    assert max(zs) > top + 0.1 and min(zs) < 2.0
    assert r.soul.safe


@pytest.mark.parametrize("name", ["greta", "finn", "tomas", "nell"])
def test_there_is_a_way_up_that_anybody_can_climb(game, name):
    """From the foot of the way up, ledge by ledge, never higher than one can pull oneself up."""
    w, s = game.world, game.tale.chapter.rescues[name].soul
    x, y = s.foot
    assert w.max_height_in_circle(x, y, game.player.radius) < 0.5
    seen, todo = {(int(x), int(y))}, [(int(x), int(y))]
    while todo:
        cx, cy = todo.pop()
        z = w.cell_height(cx, cy)
        for nx, ny in ((cx + 1, cy), (cx - 1, cy), (cx, cy + 1), (cx, cy - 1)):
            if (nx, ny) not in seen and math.hypot(nx - s.x, ny - s.y) < 16 and -9 < w.cell_height(nx, ny) - z <= 1.6:
                seen.add((nx, ny))
                todo.append((nx, ny))
    assert (int(s.x), int(s.y)) in seen


def test_the_compass_leads_to_the_way_up(game):
    ch = game.tale.chapter
    s = ch.rescues["tomas"].soul
    stand(game, 106.0, 78.0, 0.0)
    x, y, _, label = ch.markers()[0]
    assert (x, y) == s.foot and "Tomas" in label and "up" in label.lower()
    beside(game, "tomas")
    x, y, _, label = ch.markers()[0]
    assert (x, y) == (s.x, s.y) and label == "Old Tomas"


def test_half_a_rescue_is_remembered(game):
    ch = game.tale.chapter
    ch.rescues["finn"].take_lute()
    for _ in range(2):
        ch.rescues["monk"].toll()
        run(game, 1.6)
    ch.rescues["rosalind"].shove()
    run(game, 1.5)
    ch.rescues["nell"].left = 0.01
    run(game, 0.2)
    ch.rescues["tomas"].take()
    data = game.tale.payload()
    at = ch.rescues["rosalind"].cart
    game.tale.go(1, data["chapter"])
    new = game.tale.chapter
    assert new is not ch
    assert new.rescues["finn"].ready and new.rescues["monk"].rung == 2 and new.rescues["nell"].fallen
    assert new.rescues["rosalind"].cart == pytest.approx(at)
    assert not new.hands_full and game.npc("tomas") is not None
    assert game.npc("nell").z < 1.5


def test_damaged_notes_about_the_rescues_do_no_harm(game):
    for bad in ({"finn": 3, "monk": {"rung": "x"}}, [], None, {"rosalind": {"way": float("nan")}, "nell": {"left": "soon"}}):
        data = game.tale.chapter.to_dict()
        data["rescues"] = bad
        game.tale.go(1, data)
        run(game, 0.2)
        assert game.tale.chapter.blaze.saved == 0


def test_it_can_all_be_drawn(game):
    ch = game.tale.chapter
    for name in ch.rescues:
        beside(game, name)
        game.draw()
        if name == "tomas":
            game.interact_target().action()
            game.draw()
            assert "tomas" == ch.held()[0]
            ch.rise()
    x, y = ch.rescues["rosalind"].cart
    stand(game, x + 4, y, 0.0, at=(x, y))
    cam = game.player.camera()
    kinds = [s.image for s in ch.sprites(cam, lambda *a: True)]
    assert game.prop_images["hay_cart"][0] in kinds and game.prop_images["lute"][0] in kinds
    game.draw()


def test_running_past_the_bakery_does_not_bring_its_roof_down(game):
    r = game.tale.chapter.rescues["nell"]
    s, p = r.soul, game.player
    for i in range(int(3.0 / DT)):                                   # along the street, 9 m away, as fast as one runs
        p.respawn(s.x - 11.0 + 7.4 * i * DT, s.y + 9.0, 0.0)
        p.god = True
        r.update(DT)
    assert r.left is None
    p.respawn(s.x, s.y + 9.0, 0.0)
    for _ in range(int(5.0 / DT)):                                   # who stays near has come for her
        r.update(DT)
    assert r.left is not None
