"""What the fire has left of the town, what the endings leave behind, and what was in the hall all along."""
import math

import pytest

from dragonspire import story
from dragonspire.dialogue import DialogueRunner
from dragonspire.game import Game
from dragonspire.materials import M
from dragonspire.player import InputState

DT = 1 / 30


@pytest.fixture(scope="module")
def shared(tmp_path_factory):
    with pytest.MonkeyPatch.context() as m:
        m.setenv("DRAGONSPIRE_HOME", str(tmp_path_factory.mktemp("home")))
        yield Game(headless=True, quality="low")


def tale(g, stage, ending=None):
    g.begin_vengeance()
    g.top_scene().finish()
    if ending:
        g.state.set_flag(ending)
    if stage > 1:
        g.tale.go(stage)
    g.player.god = True
    return g.tale


def run(g, seconds):
    for _ in range(int(seconds / DT)):
        g.step(DT, InputState())


def stand(g, x, y, z, at):
    g.player.respawn(x, y, z, math.atan2(at[1] - y, at[0] - x))
    g.step(DT, InputState())


def burnt(g):
    """How many cells of roof are charred near each of the twelve fires."""
    w = g.world
    return [sum(w.top[x, y] in (M.EMBERS, M.CHARRED) for x in range(int(f.x) - 2, int(f.x) + 3) for y in range(int(f.y) - 2, int(f.y) + 3))
            for _, f in g.tale.ground.roofs()]


def test_the_town_shows_where_it_burned(shared):
    g = shared
    tale(g, 1)
    assert not any(burnt(g))
    before = g.world.heights.copy()
    g.tale.go(3)
    assert all(n >= 3 for n in burnt(g))
    w = g.world
    assert (w.heights < before - 0.3).sum() >= 12                 # beams have come down
    rooms = w.hollow & (w.heights < before)
    assert (w.heights[rooms] > w.ceil[rooms] + 0.2).all()         # but no room lies open
    assert (w.face == M.EMBERS).sum() > 40                        # soot on the walls
    g.draw()


def test_some_of_it_is_mended_after_three_days(shared):
    g = shared
    tale(g, 3)
    worst = sum(burnt(g))
    g.state.set_flag("mercy")
    g.tale.go(7)
    assert 0 < sum(burnt(g)) < 0.75 * worst


def test_the_bakery_stays_fallen(shared):
    g = shared
    tale(g, 1)
    r = g.tale.chapter.rescues["nell"]
    r.left = 0.01
    run(g, 0.1)
    assert r.fallen
    g.tale.go(3)
    data = {"state": g.state.to_dict()}
    assert "bakery_fell" in data["state"]["flags"]
    x, y = r.soul.x, r.soul.y
    assert g.world.height_at(x, y) < 1.0
    tale(g, 1)
    assert g.world.height_at(x, y) > 3.0                          # another night, another try


def test_what_is_left_of_the_straw_dragon(shared):
    g = shared
    crushed = g.prop_images["straw_dragon"][1]
    for stage, ending, there in ((1, None, True), (3, None, True), (7, "vengeance", True), (7, "mercy", False)):
        tale(g, stage, ending)
        found = [s for s in g.tale.chapter.sprites(g.player.camera(), lambda *a: True) if s.image is crushed]
        assert bool(found) == there, (stage, ending)


def test_after_the_sword_the_egg_lies_by_the_fire_and_answers(shared):
    g = shared
    t = tale(g, 7, "vengeance")
    ch = t.chapter
    egg = g.prop_images["dragon_egg"][0]
    spot = next((s.x, s.y) for s in ch.sprites(g.player.camera(), lambda *a: True) if s.image is egg)
    assert g.world.indoors(*spot, 0.5)
    assert ch.markers()[0][:2] == spot
    aldric = g.npc("aldric")
    assert math.hypot(aldric.x - spot[0], aldric.y - spot[1]) < 3          # "I sit with it."
    stand(g, spot[0] + 1.4, spot[1] + 0.4, 0.3, spot)
    heard = []
    g.sfx_at = lambda name, *a: heard.append(name)
    try:
        target = g.interact_target()
        assert "egg" in target.prompt
        target.action()
        run(g, 3.0)
    finally:
        del g.sfx_at
    assert heard.count("egg_knock") == 2
    assert ch.thought() is not None and g.state.flag("knocked")


def test_after_mercy_there_is_only_the_shell(shared):
    g = shared
    t = tale(g, 7, "mercy")
    images = [s.image for s in t.chapter.sprites(g.player.camera(), lambda *a: True)]
    assert g.prop_images["dragon_egg"][0] not in images and g.prop_images["open_egg"][0] in images
    assert not g.world.indoors(g.npc("aldric").x, g.npc("aldric").y, 0.5)


def test_the_endings_put_people_in_different_places(shared):
    where = {}
    for ending in ("mercy", "vengeance"):
        tale(shared, 7, ending)
        where[ending] = {n.id: (round(n.home[0]), round(n.home[1]), n.job) for n in shared.npcs}
    differ = [n for n in where["mercy"] if where["mercy"][n] != where["vengeance"].get(n)]
    assert len(differ) >= 5


# ------------------------------------------------------------------- the first game
def test_something_was_in_the_hall_all_along(shared):
    g = shared
    g.start_new_game()
    basket = next(p for p in g.town.props if p.kind == "covered_basket")
    assert g.world.indoors(basket.x, basket.y, 0.5)
    aldric = g.npc("aldric")
    assert "basket" not in str([o["text"] for o in talk(g)])
    stand(g, basket.x + 1.2, basket.y + 0.2, 0.3, (basket.x, basket.y))
    target = g.interact_target()
    assert "cloth" in target.prompt
    target.action()
    assert g.state.flag("basket") and aldric.bark is not None
    options = [o for o in talk(g) if "basket" in o["text"]]
    assert len(options) == 1
    tale(g, 1)
    assert not any(p.kind == "covered_basket" for p in g.town.props)


def talk(g):
    return DialogueRunner(story.DIALOGUES["aldric"], g.state).options()


def test_one_can_hear_it_knock_if_one_waits(shared):
    g = shared
    g.start_new_game()
    basket = next(p for p in g.town.props if p.kind == "covered_basket")
    stand(g, basket.x + 2.0, basket.y, 0.3, (basket.x, basket.y))
    heard = []
    g.sfx_at = lambda name, *a: heard.append(name)
    try:
        run(g, 40.0)
        near = heard.count("egg_knock")
        stand(g, 64.0, 80.0, 0.0, (64, 90))
        run(g, 40.0)
    finally:
        del g.sfx_at
    assert 1 <= near <= 3 and heard.count("egg_knock") == near


def test_the_walls_stop_glowing(shared):
    """Embers in the soot on the morning after; none three days later."""
    import numpy as np
    from dragonspire.textures import build_textures

    def glow(m):
        px = np.asarray(build_textures()[int(m)], int).reshape(-1, 3)
        return int(((px[:, 0] > 150) & (px[:, 2] < 60)).sum())
    assert glow(M.EMBERS) > 30 and glow(M.CHARRED) == 0
    g = shared
    tale(g, 4)
    w = g.world
    assert (w.face == M.EMBERS).sum() > 40
    g.state.set_flag("mercy")
    g.tale.go(7)
    assert not (w.face == M.EMBERS).any() and not (w.top == M.EMBERS).any() and (w.face == M.CHARRED).sum() > 40
