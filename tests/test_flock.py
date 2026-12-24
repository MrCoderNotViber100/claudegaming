"""Edda's strays: three sheep to be driven home on foot, and how one sees who has work to give."""
import math
import os

import numpy as np
import pygame
import pytest

from dragonspire.dialogue import DialogueRunner
from dragonspire.game import Game
from dragonspire.player import InputState

DT = 1 / 30


@pytest.fixture(scope="module")
def shared(tmp_path_factory):
    os.environ["DRAGONSPIRE_HOME"] = str(tmp_path_factory.mktemp("home"))
    return Game(headless=True, quality="low")


@pytest.fixture
def game(shared):
    shared.start_new_game()
    shared.scenes.clear()
    shared.player.god = True
    return shared


def turn_to(p, x, y):
    p.yaw = math.atan2(y - p.y, x - p.x)


def drive(g, stray, seconds, pace=1.0):
    """Get behind a sheep, seen from the gap in the wall it should go through, and walk."""
    from dragonspire.flock import nearest_gate
    p = g.player
    for k in range(int(seconds / DT)):
        if stray.safe:
            return True
        (gx, gy), _ = nearest_gate(stray.x, stray.y)
        away = math.atan2(stray.y - gy, stray.x - gx)
        bx, by = stray.x + 2.4 * math.cos(away), stray.y + 2.4 * math.sin(away)
        if math.hypot(p.x - bx, p.y - by) > 1.2 and math.hypot(p.x - gx, p.y - gy) < math.hypot(stray.x - gx, stray.y - gy) + 1.0:
            side = math.atan2(p.y - stray.y, p.x - stray.x)                       # around it in a wide bow
            turn = math.remainder(away - side, math.tau)
            side += max(-0.6, min(0.6, turn))
            bx, by = stray.x + 5.0 * math.cos(side), stray.y + 5.0 * math.sin(side)
        turn_to(p, bx, by)
        near = math.hypot(p.x - bx, p.y - by) < 0.4
        g.step(DT, InputState(forward=0.0 if near else pace, jump=p.contact is not None and k % 20 == 0))
        g.scenes.clear()
    return stray.safe


def test_strays_are_out_in_the_lanes_and_can_reach_the_pasture(game):
    from dragonspire.flock import PEN
    g = game
    assert not g.flock.strays
    g.state.set_stage("flock", 1)
    g.step(DT, InputState())
    assert len(g.flock.strays) == 3 and all(s in g.animals for s in g.flock.strays)
    for s in g.flock.strays:
        assert not s.safe and 12 < math.hypot(s.x - 138, s.y - 146) < 45
        assert not (PEN[0] <= s.x < PEN[2] and PEN[1] <= s.y < PEN[3])
        x, y = s.x, s.y
        for _ in range(300):
            s.update(DT, g.world, None)
        assert math.hypot(s.x - x, s.y - y) < 8.0                                 # it waits to be found


def test_a_sheep_goes_away_from_who_walks_up_to_it(game):
    g = game
    g.state.set_stage("flock", 1)
    g.step(DT, InputState())
    s = g.flock.strays[0]
    p = g.player
    p.respawn(s.x - 2.5, s.y, s.z, 0.0)
    x = s.x
    for _ in range(45):
        s.update(DT, g.world, p)
        p.x = s.x - 2.5
    assert s.x > x + 2.0


@pytest.mark.parametrize("which", (0, 1, 2))
def test_each_stray_can_be_driven_home_at_a_walk(game, which):
    g = game
    g.state.set_stage("flock", 1)
    g.step(DT, InputState())
    s = g.flock.strays[which]
    from dragonspire.flock import nearest_gate
    (gx, gy), _ = nearest_gate(s.x, s.y)
    a = math.atan2(s.y - gy, s.x - gx)
    x, y = g.find_spot(s.x + 5 * math.cos(a), s.y + 5 * math.sin(a))
    g.player.respawn(x, y, g.world.max_height_in_circle(x, y, 0.3), 0.0)
    assert drive(g, s, 150)
    assert g.state.flag(f"stray_{which}") and "(1/3)" in __import__("dragonspire.quests").quests.objective(g.state, "flock")
    for _ in range(300):
        g.step(DT, InputState())
    assert g.flock.inside(s.x, s.y)


def test_the_quest_from_the_first_word_to_the_reward(game):
    g = game
    st = g.state
    n = g.npc("edda")

    def talk(*choices):
        r = DialogueRunner(__import__("dragonspire.story").story.DIALOGUES["shepherd"], st)
        for words in choices:
            i = next(i for i, o in enumerate(r.options()) if words in o["text"])
            r.choose(i)
        return r
    talk("missing", "bring them home")
    assert st.quest_stage("flock") == 1
    g.step(DT, InputState())
    for i, s in enumerate(g.flock.strays):
        s.x, s.y = 135.0 + i, 146.0
        s.z = g.world.height_at(s.x, s.y)
    n.bark = None
    g.player.respawn(138.5, 139.5, g.world.max_height_in_circle(138.5, 139.5, 0.3), 1.5)
    for _ in range(10):
        g.step(DT, InputState())
    assert st.quest_stage("flock") == 2 and n.bark is not None
    gold = st.gold
    talk("Glad")
    assert st.quest_stage("flock") == 3 and st.gold == gold + 35
    # and from now on they know one
    s = next(a for a in g.animals if a.kind == "sheep" and a.x > 100)
    g.player.respawn(s.x + 0.9, s.y, s.z, math.pi)
    for _ in range(20):
        g.step(DT, InputState())
    assert s.fleeing == 0


def test_who_is_home_stays_home_in_a_saved_game(game):
    from dragonspire.state import GameState
    g = game
    g.state.set_stage("flock", 1)
    g.state.set_flag("stray_1")
    g.state = GameState.from_dict(g.state.to_dict())
    g.step(DT, InputState())
    assert [s.safe for s in g.flock.strays] == [False, True, False]
    s = g.flock.strays[1]
    assert g.flock.inside(s.x, s.y)


def test_the_compass_leads_to_the_stray_and_then_to_the_gap_in_the_wall(game):
    g = game
    g.state.set_stage("main", 0)
    g.state.set_stage("flock", 1)
    g.player.respawn(138.5, 128.5, 0.0, 0.0)
    g.step(DT, InputState())
    m = g.compass_markers()[0]
    assert m[3] == "A stray sheep" and any(math.hypot(s.x - m[0], s.y - m[1]) < 0.1 for s in g.flock.strays)
    s = g.flock.strays[0]
    g.player.respawn(s.x - 3, s.y, s.z, 0.0)
    m = g.compass_markers()[0]
    assert m[3] == "Gap in the pasture wall" and math.hypot(s.x - m[0], s.y - m[1]) > 4


def test_a_sheep_with_a_red_mark_and_a_voice():
    from dragonspire import audio
    from dragonspire.animals import build_animal_art
    assert "bleat" in audio.SOUND_NAMES
    art = build_animal_art()
    for view in ("front", "back", "side", "side_m"):
        plain, marked = art[("sheep", "stand", 0, view)], art[("stray", "stand", 0, view)]
        rgb = marked.rgb.astype(int)
        red = marked.mask & (rgb[..., 0] > 140) & (rgb[..., 1] < 90)
        assert red.sum() >= 12, view
        assert (plain.mask == marked.mask).mean() > 0.95


def test_there_are_no_strays_in_the_second_tale(game):
    g = game
    g.begin_vengeance()
    g.top_scene().finish()
    g.scenes.clear()
    for _ in range(5):
        g.step(DT, InputState())
    assert g.flock is None and not any(a.kind == "stray" for a in g.animals)
    g.tale = None


# ------------------------------------------------------------------ who has work to give
def test_who_has_work_for_you_carries_a_mark(game):
    from dragonspire.quests import calls
    st = game.state
    assert all(calls(st, who) for who in ("hilde", "maeve", "tomas", "pip", "edda"))
    assert not any(calls(st, who) for who in ("bram", "greta", "guard_s", "aldric"))
    for who, quest in (("hilde", "walls"), ("maeve", "bell"), ("tomas", "pages"), ("pip", "kite"), ("edda", "flock")):
        for stage, marked in ((1, False), (2, True), (3, False)):
            st.set_stage(quest, stage)
            assert calls(st, who) == marked, (who, stage)


def test_the_mark_is_seen_over_the_head_and_on_the_maps(game):
    from dragonspire.ui import hud
    from dragonspire.ui.screens import MapScene
    g = game
    n = g.npc("edda")
    x, y = n.x, n.y + 6.0
    g.player.respawn(x, y, g.world.max_height_in_circle(x, y, 0.3), -math.pi / 2)

    def shots():
        g.draw()
        hudded = pygame.surfarray.array3d(g.screen).astype(int)
        mini = pygame.Surface((1280, 720))
        hud.draw_minimap(g, mini)
        big = pygame.Surface((1280, 720))
        MapScene(g).draw(big)
        return [hudded] + [pygame.surfarray.array3d(s).astype(int) for s in (mini, big)]
    n.bark = None
    marked = shots()
    g.state.set_stage("flock", 9)
    plain = shots()
    g.state.set_stage("flock", 0)
    head = g.to_screen(n.x, n.y, n.z + n.height)
    d = np.abs(marked[0] - plain[0]).sum(axis=2) > 60
    xs, ys = d[:, :int(head[1])].nonzero()
    assert len(xs) > 40 and abs(np.median(xs) - head[0]) < 12 and ys.max() < head[1] + 2
    for a, b in zip(marked[1:], plain[1:]):
        assert 8 < (np.abs(a - b).sum(axis=2) > 60).sum() < 900


def test_nobody_calls_in_the_second_tale(game):
    from dragonspire.ui import hud
    game.begin_vengeance()
    game.top_scene().finish()
    game.scenes.clear()
    assert not hud.callers(game)
    game.tale = None


def test_the_compass_names_the_side_errand_one_looks_towards(game):
    g = game
    g.state.set_stage("main", 1)
    g.state.set_stage("bell", 1)
    bx, by = g.town.poi["bell_tower_top"][:2]
    turn_to(g.player, bx, by)
    assert "The bell" in [m[3] for m in g.compass_markers()]
    g.player.yaw += math.pi
    assert [m[3] for m in g.compass_markers()] == ["Lord Aldric", ""]


def test_a_cornered_sheep_bolts_past_you(game):
    """In a dead end between hedges, with somebody standing in the way out."""
    from dragonspire.flock import Stray
    from dragonspire.materials import M
    from dragonspire.world import World
    w = World(30, 30)
    w.set_rect(0, 0, 30, 30, 0.0, M.GRASS, M.GRASS)
    w.set_rect(10, 10, 20, 11, 1.0, M.HEDGE, M.HEDGE)
    w.set_rect(10, 12, 20, 13, 1.0, M.HEDGE, M.HEDGE)
    w.set_rect(19, 10, 20, 13, 1.0, M.HEDGE, M.HEDGE)
    s = Stray(0, 18.0, 11.5)
    p = game.player
    p.respawn(16.4, 11.5, 0.0, 0.0)
    for _ in range(int(4 / DT)):
        s.update(DT, w, p)
        p.x = min(p.x, 16.4)
    assert s.x < 15.0


def test_a_sheep_lost_in_the_fields_finds_its_way_back_to_the_lane_unseen(game):
    from dragonspire.flock import SPOTS
    g = game
    g.state.set_stage("flock", 1)
    g.step(DT, InputState())
    s = g.flock.strays[0]
    s.x, s.y = 117.5, 151.5
    s.home = (s.x, s.y)
    g.player.respawn(s.x + 8, s.y, 3.0, 0.0)
    for _ in range(30):
        g.step(DT, InputState())
    assert math.hypot(s.x - 117.5, s.y - 151.5) < 6                              # not while one looks
    g.player.respawn(60.5, 80.5, 0.0, 0.0)
    for _ in range(5):
        g.step(DT, InputState())
    assert math.hypot(s.x - SPOTS[0][0], s.y - SPOTS[0][1]) < 4
