"""What a newcomer is told while playing: each move once, when it would help."""
import math

import pygame
import pytest

from dragonspire.game import Game
from dragonspire.player import InputState

DT = 1 / 30


@pytest.fixture(scope="module")
def shared(tmp_path_factory):
    import os
    os.environ["DRAGONSPIRE_HOME"] = str(tmp_path_factory.mktemp("home"))
    return Game(headless=True, quality="low")


@pytest.fixture
def game(shared):
    g = shared
    g.settings.hints = True
    g.start_new_game()
    g.scenes.clear()
    return g


def run(g, seconds, until=None, **keys):
    """The words of all lessons seen in so many seconds."""
    seen = []
    for _ in range(int(seconds / DT)):
        g.step(DT, InputState(**keys))
        said = g.lessons.said()
        if said is not None and said[0] not in seen:
            seen.append(said[0])
        if until is not None and until():
            break
    return seen


def know(g, *but):
    from dragonspire.lessons import LESSONS
    for lesson in LESSONS:
        if lesson.key not in but:
            g.lessons.learn(lesson.key)


def test_first_one_learns_to_walk_and_then_to_run(game):
    assert any("[W A S D]" in s for s in run(game, 3.0))
    p = game.player
    p.yaw = -math.pi / 2                                       # up the street
    run(game, 2.5, forward=1.0)
    assert game.state.flag("learnt:walk") and not game.state.flag("learnt:run")
    assert any("[Shift]" in s for s in run(game, 8.0))
    run(game, 2.0, forward=1.0, sprint=True)
    assert game.state.flag("learnt:run")
    run(game, 1.0)
    assert game.lessons.said() is None


def test_nobody_is_told_the_same_for_ever(game):
    know(game, "walk")
    told = 0
    was = False
    for _ in range(int(90 / DT)):
        game.step(DT, InputState())
        now = game.lessons.said() is not None
        told += now and not was
        was = now
    assert told == 2 and not was


def test_before_a_wall_one_learns_to_climb(game):
    know(game, "up")
    p, w = game.player, game.world
    spot = next((x + 0.5, y + 0.5) for x in range(30, 140) for y in range(50, 90)
                if w.height_at(x + 0.5, y + 0.5) < 0.3 and 1.4 < w.height_at(x + 1.5, y + 0.5) < 2.4 and not w.indoors(x + 0.5, y + 0.5, 0.1)
                and w.max_height_in_circle(x + 0.4, y + 0.5, 0.3) < 0.3)
    p.respawn(*spot, w.max_height_in_circle(*spot, 0.3), 0.0)
    assert any("ledge" in s for s in run(game, 3.0, forward=1.0))
    game.step(DT, InputState(forward=1.0, jump=True))
    run(game, 1.5, forward=1.0)
    assert game.state.flag("learnt:up")


def test_who_has_fallen_hard_learns_to_roll(game):
    know(game, "roll")
    p = game.player
    assert not run(game, 2.0)
    p.z += 7.5
    p.on_ground = False
    seen = run(game, 4.0)
    assert p.health < p.max_health and any("[Ctrl]" in s and "roll" in s for s in seen)
    game.lessons.learn("roll")
    p.respawn(p.x, p.y, p.z + 7.5)
    assert not run(game, 6.0)[1:]


def test_the_wounded_are_told_what_they_carry(game):
    know(game, "heal")
    p = game.player
    p.health = 30.0
    assert not run(game, 2.0)                                  # nothing in the pack
    game.state.give("bread")
    assert any("[Q]" in s for s in run(game, 3.0))
    game.frame(DT, [pygame.event.Event(pygame.KEYDOWN, key=pygame.K_q, mod=0, unicode="q", scancode=0)])
    assert game.state.flag("learnt:heal")


def test_the_map_and_the_log_are_mentioned_once_there_is_something_in_them(game):
    know(game, "map")
    assert not run(game, 2.0)
    game.state.set_stage("main", 2)
    assert any("[M]" in s and "[J]" in s for s in run(game, 3.0))
    game.frame(DT, [pygame.event.Event(pygame.KEYDOWN, key=pygame.K_m, mod=0, unicode="m", scancode=0)])
    assert game.state.flag("learnt:map")
    game.scenes.clear()


def test_what_one_can_do_already_is_never_explained(game):
    know(game, "wallrun", "roll")
    game.lessons.update(DT, InputState(), ["wallrun", "roll"])
    assert game.state.flag("learnt:wallrun") and game.state.flag("learnt:roll")


def test_lessons_can_be_turned_off_and_are_saved_with_the_game(game):
    from dragonspire.settings import Settings
    from dragonspire.state import GameState
    game.settings.hints = False
    assert not run(game, 4.0)
    assert Settings().hints is True
    game.lessons.learn("roll")
    assert GameState.from_dict(game.state.to_dict()).flag("learnt:roll")


def test_the_second_tale_does_not_teach_walking_to_a_dragon_slayer(game):
    from dragonspire import save as savefile
    savefile.remember_first_story()
    game.begin_vengeance()
    game.top_scene().finish()
    game.scenes.clear()
    assert not run(game, 4.0)
    game.tale = None


def test_a_lesson_is_drawn_with_its_keys(game):
    run(game, 2.0)
    assert game.lessons.said() is not None
    game.draw()
    with_words = pygame.surfarray.array3d(game.screen).copy()
    game.settings.hints = False
    game.lessons.showing = None
    game.draw()
    changed = (pygame.surfarray.array3d(game.screen) != with_words).any(axis=2)
    xs, ys = changed.nonzero()
    W, H = game.screen.get_size()
    assert changed.sum() > 3000 and 0.7 * H < ys.min() and ys.max() < H - 90 and abs((xs.min() + xs.max()) / 2 - W / 2) < 12


# ------------------------------------------------------------------ signs one can read
def test_the_compass_names_where_it_points(game):
    names = []
    for stage in (1, 2, 4, 5, 7):
        game.state.set_stage("main", stage)
        names.append(game.compass_markers()[0][3])
    assert names == ["Lord Aldric", "Master Wren", "Dragon scale", "Bram", "The Dragonspire"]
    game.state.set_stage("main", 9)
    for quest, stage, name in (("walls", 1, "Corner tower"), ("bell", 1, "The bell"), ("kite", 1, "Pip's kite"), ("pages", 1, "A lost page")):
        for q in ("walls", "bell", "kite", "pages"):
            game.state.set_stage(q, 0)
        game.state.set_stage(quest, stage)
        assert game.compass_markers()[0][3] == name


def test_the_letters_of_the_compass_stay_on_it(game):
    from dragonspire.ui import hud
    surf = pygame.Surface((1280, 720))
    W = surf.get_width()
    for i in range(48):
        game.player.yaw = i * math.tau / 48
        surf.fill((0, 0, 0))
        hud.draw_compass(game, surf)
        px = pygame.surfarray.array3d(surf).sum(axis=2)
        left, right = W // 2 - hud.COMPASS_W // 2, W // 2 + hud.COMPASS_W // 2
        assert not px[:left - 9, 12:42].any() and not px[right + 9:, 12:42].any()     # 9: the arrows to what is behind one
        assert not (px[left - 9:left, 12:18] > 200).any()


def test_names_on_the_map_lie_on_something_light(game):
    from dragonspire.ui.screens import MapScene
    m = MapScene(game)
    m.draw(game.screen)
    for label, r in m.label_spots(game.screen):
        px = pygame.surfarray.array3d(game.screen.subsurface(r)).sum(axis=2) / 3
        assert float((px > 140).mean()) > 0.5, label


def test_why_a_tale_is_closed_can_be_read():
    from dragonspire.ui.widgets import Menu, MenuItem
    for colour in ((240, 235, 220), (120, 110, 96), (20, 20, 20)):
        surf = pygame.Surface((1280, 720))
        surf.fill(colour)
        m = Menu([MenuItem("Play", lambda: None), MenuItem("Closed", lambda: None, enabled=False, hint="Slay the dragon first")], (640, 360), width=320)
        m.draw(surf)
        r = m.rects[1]
        px = pygame.surfarray.array3d(surf.subsurface((r.right + 14, r.y + 6, 120, r.h - 12))).sum(axis=2) / 3
        assert px.max() - px.min() > 110 and float((px < 80).mean()) > 0.5


def test_the_sign_leaves_the_face_free_of_whoever_one_talks_to(game):
    from dragonspire.ui import hud
    for who in ("tomas", "bram", "granny", "mirela"):
        n, p = game.npc(who), game.player
        p.respawn(n.x - 2.0, n.y, n.z, 0.0)
        chin = game.to_screen(n.x, n.y, n.z + 0.84 * n.height)
        assert hud.prompt_rect(game, game.screen, n).top > chin[1], who


def test_nobody_starts_a_chat_in_the_middle_of_a_race(game):
    game.state.set_stage("main", 2)
    game.start_trial("rooftop")
    game.scenes.clear()
    n, p = game.npc("wren"), game.player
    p.respawn(n.x - 1.5, n.y, n.z, 0.0)
    assert game.trial.active and game.interact_target() is None
    game.trial.active = False
    assert game.interact_target() is n


def test_a_race_can_be_run_again_at_once_or_given_up(game):
    def press(key):
        game.frame(DT, [pygame.event.Event(pygame.KEYDOWN, key=key, mod=0, unicode="", scancode=0)])
    press(pygame.K_r)                                           # no race, nothing happens
    press(pygame.K_x)
    game.state.set_stage("main", 2)
    game.start_trial("rooftop")
    t, p = game.trial, game.player
    run(game, 5.0)
    p.respawn(70.5, 70.5, 0.0, 0.0)
    assert t.t > 1.5
    press(pygame.K_r)
    assert t.active and t.t < -2.5 and math.hypot(p.x - t.start_pos[0], p.y - t.start_pos[1]) < 0.5
    run(game, 4.0)
    p.respawn(70.5, 70.5, 0.0, 0.0)
    press(pygame.K_x)
    assert not t.active and abs(p.x - 70.5) < 0.5 and game.state.quest_stage("main") == 2


def test_the_race_says_how_to_run_it_again(game):
    from dragonspire.ui.screens import CONTROLS
    assert any(k == "R / X" for k, _ in CONTROLS)


# ------------------------------------------------------------------ the title
def test_who_has_a_journey_goes_on_with_it_and_loses_it_only_knowingly(monkeypatch, tmp_path):
    from dragonspire import save as savefile
    from dragonspire.ui import screens
    monkeypatch.setenv("DRAGONSPIRE_HOME", str(tmp_path))
    g = Game(headless=True, quality="low")
    g.boot()
    title = g.top_scene()
    assert title.menu.items[title.menu.index].label == "New Game"
    title.new_game()                                            # nothing to lose: it begins at once
    assert not isinstance(g.top_scene(), (screens.TitleScene, screens.StartOverScene))
    g.scenes.clear()
    assert g.save() and savefile.has_save()
    g.boot()
    title = g.top_scene()
    assert title.menu.items[title.menu.index].label == "Continue"
    title.new_game()
    ask = g.top_scene()
    assert isinstance(ask, screens.StartOverScene)
    g.draw()
    assert ask.menu.items[ask.menu.index].label == "Keep it"
    ask.menu.activate()
    assert g.top_scene() is title
    title.new_game()
    g.top_scene().menu.items[1].action()
    assert not any(isinstance(s, (screens.TitleScene, screens.StartOverScene)) for s in g.scenes)


def test_the_tale_too_is_begun_anew_only_knowingly(monkeypatch, tmp_path):
    from dragonspire import save as savefile
    from dragonspire.ui import screens
    monkeypatch.setenv("DRAGONSPIRE_HOME", str(tmp_path))
    g = Game(headless=True, quality="low")
    g.boot()
    monkeypatch.setattr(savefile, "has_save", lambda *a: True)
    begun = []
    monkeypatch.setattr(g, "begin_vengeance", lambda load=False: begun.append(load))
    s = screens.VengeanceScene(g)
    g.push_scene(s)
    s.menu.items[1].action()
    assert not begun and isinstance(g.top_scene(), screens.StartOverScene)
    g.top_scene().menu.items[1].action()
    assert begun == [False]


def test_what_a_race_shows_lies_clear_of_the_news(game):
    from dragonspire.ui import hud
    game.settings.hints = False
    game.state.set_stage("main", 2)
    game.start_trial("rooftop")
    game.scenes.clear()
    run(game, 4.5)
    game.toasts.clear()

    def bright():
        surf = pygame.Surface((1280, 720))
        hud.draw_hud(game, surf)
        return pygame.surfarray.array3d(surf).sum(axis=2)[400:880, 70:260]
    without = bright()
    game.add_toast("Something or other has happened somewhere", (255, 255, 255), 5.0)
    game.toasts.update(0.1)
    assert game.toasts.shown
    ys = (bright() != without).any(axis=0).nonzero()[0]
    race = (without > 0).any(axis=0).nonzero()[0]
    assert ys.min() > race.max()


def test_a_lesson_lies_clear_of_the_sign_to_whom_one_talks(game):
    from dragonspire.ui import hud
    n = game.npc("aldric")
    run(game, 2.0)
    assert game.lessons.said() is not None
    surf = pygame.Surface((1280, 720))
    hud.draw_lesson(surf, game.lessons.said(), 720 - 114)
    top = (pygame.surfarray.array3d(surf).sum(axis=2) > 0).any(axis=0).nonzero()[0].min()
    assert top > hud.prompt_rect(game, surf, n).bottom


def test_neither_oneself_nor_the_goal_hides_a_name_on_the_map(game):
    from dragonspire.ui.screens import MapScene
    m = MapScene(game)
    box = m.map_box(game.screen)
    k = box.w / game.world.w
    x, y = game.town.poi["market_square"][:2]
    game.player.respawn(x, y, 0.0, 0.0)
    marks = [(q[0], q[1]) for q in game.compass_markers()] + [(x, y)]
    assert len(marks) == 2
    for label, r in m.label_spots(game.screen):
        for mx, my in marks:
            assert not r.collidepoint(box.x + mx * k, box.y + my * k), label
