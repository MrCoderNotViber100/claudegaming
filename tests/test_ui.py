import math

import pygame

from dragonspire.settings import Settings
from dragonspire.ui.widgets import Menu, MenuItem


def key(k):
    return pygame.event.Event(pygame.KEYDOWN, key=k, mod=0, unicode="", scancode=0)


def click(pos):
    return pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=pos)


def test_menu_keyboard_navigation_skips_disabled():
    pygame.init()
    hits = []
    m = Menu([MenuItem("New Game", lambda: hits.append("new")),
              MenuItem("Continue", lambda: hits.append("cont"), enabled=False),
              MenuItem("Quit", lambda: hits.append("quit"))], center=(400, 300))
    assert m.index == 0
    m.handle(key(pygame.K_DOWN))
    assert m.index == 2
    m.handle(key(pygame.K_RETURN))
    assert hits == ["quit"]
    m.handle(key(pygame.K_DOWN))          # wraps around to the first enabled item
    assert m.index == 0


def test_menu_mouse_click_activates_item():
    pygame.init()
    surf = pygame.Surface((800, 600))
    hits = []
    m = Menu([MenuItem("A", lambda: hits.append("a")), MenuItem("B", lambda: hits.append("b"))],
             center=(400, 300))
    m.draw(surf)
    m.handle(click(m.rects[1].center))
    assert hits == ["b"]


def test_slider_and_choice_items_adjust_with_left_right():
    pygame.init()
    box = {"v": 0.5, "q": "medium"}
    m = Menu([MenuItem("Volume", kind="slider", get=lambda: box["v"],
                       set=lambda v: box.__setitem__("v", v), lo=0.0, hi=1.0, step=0.1),
              MenuItem("Quality", kind="choice", get=lambda: box["q"],
                       set=lambda v: box.__setitem__("q", v), choices=["low", "medium", "high"])],
             center=(400, 300))
    m.handle(key(pygame.K_RIGHT))
    assert math.isclose(box["v"], 0.6)
    m.handle(key(pygame.K_DOWN))
    m.handle(key(pygame.K_LEFT))
    assert box["q"] == "low"


def test_pause_menu_opens_and_resumes(tmp_path, monkeypatch):
    monkeypatch.setenv("DRAGONSPIRE_HOME", str(tmp_path))
    from dragonspire.game import Game
    from dragonspire.ui.screens import PauseScene
    g = Game(headless=True, quality="low")
    g.start_new_game()
    g.frame(1 / 30, [key(pygame.K_ESCAPE)])
    assert isinstance(g.top_scene(), PauseScene)
    t = g.time
    g.frame(1 / 30, [])
    assert g.time == t                      # world paused
    g.frame(1 / 30, [key(pygame.K_ESCAPE)])
    assert g.top_scene() is None


def test_title_new_game_and_continue(tmp_path, monkeypatch):
    monkeypatch.setenv("DRAGONSPIRE_HOME", str(tmp_path))
    from dragonspire.game import Game
    from dragonspire.ui.screens import TitleScene
    g = Game(headless=True, quality="low")
    g.boot()
    title = g.top_scene()
    assert isinstance(title, TitleScene)
    assert not title.menu.items[1].enabled          # no save yet: Continue disabled
    g.frame(1 / 30, [key(pygame.K_RETURN)])         # New Game
    for _ in range(20):
        g.frame(1 / 30, [])
    g.frame(1 / 30, [key(pygame.K_SPACE)])          # skip the opening
    assert g.top_scene() is None and g.player is not None
    g.state.gold = 77
    g.player.x += 3.0
    assert g.save()
    x = g.player.x
    g.boot()
    title = g.top_scene()
    assert title.menu.items[1].enabled
    g.frame(1 / 30, [key(pygame.K_DOWN), key(pygame.K_RETURN)])     # Continue
    g.frame(1 / 30, [])
    assert g.state.gold == 77 and abs(g.player.x - x) < 1e-6


def test_overlay_screens_open_and_draw(tmp_path, monkeypatch):
    monkeypatch.setenv("DRAGONSPIRE_HOME", str(tmp_path))
    from dragonspire.game import Game
    from dragonspire.ui import screens
    g = Game(headless=True, quality="low")
    g.start_new_game()
    g.state.give("tonic", 2)
    for k, cls in ((pygame.K_m, screens.MapScene), (pygame.K_j, screens.QuestLogScene),
                   (pygame.K_i, screens.InventoryScene)):
        g.frame(1 / 30, [key(k)])
        assert isinstance(g.top_scene(), cls)
        g.frame(1 / 30, [])
        g.frame(1 / 30, [key(pygame.K_ESCAPE)])
        assert g.top_scene() is None
    g.open_shop("mirela")
    assert isinstance(g.top_scene(), screens.ShopScene)
    g.state.gold = 30
    g.top_scene().buy("tonic")
    assert g.state.count("tonic") == 3 and g.state.gold == 5


def test_quick_use_heals_with_tonic(tmp_path, monkeypatch):
    monkeypatch.setenv("DRAGONSPIRE_HOME", str(tmp_path))
    from dragonspire.game import Game
    g = Game(headless=True, quality="low")
    g.start_new_game()
    g.state.give("tonic", 1)
    g.player.health = 20
    g.frame(1 / 30, [key(pygame.K_q)])
    assert g.player.health > 70 and g.state.count("tonic") == 0


def test_victory_record_fits_in_two_short_lines():
    from dragonspire.ui.screens import record_lines

    stats = {"jumps": 12, "wallruns": 3, "mantles": 4, "vaults": 2, "rolls": 1,
             "distance": 1234.5, "deaths": 2, "walljumps": 5}
    lines = record_lines(stats)
    assert len(lines) == 2
    joined = "   ".join(lines)
    for part in ("Distance 1.23 km", "Jumps 12", "Wall-runs 3", "Wall-jumps 5", "Climbs 4",
                 "Vaults 2", "Rolls 1", "Falls 2"):
        assert part in joined
    assert all(len(line) <= 64 for line in lines)


def test_map_labels_never_cover_each_other(tmp_path, monkeypatch):
    monkeypatch.setenv("DRAGONSPIRE_HOME", str(tmp_path))
    from dragonspire.game import Game
    from dragonspire.ui import screens
    g = Game(headless=True, quality="low")
    g.start_new_game()
    sc, surf = screens.MapScene(g), pygame.Surface((1280, 720))
    box, spots = sc.map_box(surf), sc.label_spots(surf)
    assert len(spots) == len(screens.MAP_LABELS)
    for i, (label, r) in enumerate(spots):
        assert box.contains(r), label
        assert [other for other, q in spots[i + 1:] if r.colliderect(q)] == [], label
    for (label, r), (_, poi, dy) in zip(spots, screens.MAP_LABELS):
        x, y = g.town.poi[poi][:2]
        k = box.w / g.world.w
        assert math.hypot(r.centerx - box.x - x * k, r.centery - box.y - (y + dy) * k) < 40, label


def test_frame_limit_setting(monkeypatch, tmp_path):
    monkeypatch.setenv("DRAGONSPIRE_HOME", str(tmp_path))
    s = Settings()
    assert s.max_fps == 120                         # a fast machine may show it, and an idle one stays cool
    for choice, fps in (("60", 60), ("unlimited", 0), ("144", 144)):
        s.frame_limit = choice
        assert s.clamp().max_fps == fps
    s.save()
    assert Settings.load().max_fps == 144
    s.frame_limit = "a million"
    assert s.clamp().max_fps == 120


def test_the_quest_box_stays_clear_of_the_compass():
    from types import SimpleNamespace

    from dragonspire.quests import QUESTS
    from dragonspire.state import GameState
    from dragonspire.ui import hud
    pygame.init()
    for qid, q in QUESTS.items():
        for stage in range(1, len(q["stages"]) + 1):
            st = GameState()
            st.set_stage(qid, stage)
            surf = pygame.Surface((1280, 720))
            hud.draw_objectives(SimpleNamespace(state=st), surf)
            lit = pygame.surfarray.array3d(surf).max(-1).max(-1).nonzero()[0]
            assert not len(lit) or lit.max() < 640 - hud.COMPASS_W // 2, (qid, stage)


def test_a_menu_with_another_on_top_shows_nothing_of_itself():
    import numpy as np

    from dragonspire.game import Game
    from dragonspire.ui import screens
    g = Game(headless=True, quality="low")
    g.boot()

    def brightest(scene):
        surf = pygame.Surface((1280, 720))
        scene.draw(surf)
        return int(np.max(pygame.surfarray.array3d(surf)))
    title = g.top_scene()
    assert brightest(title) > 200
    g.push_scene(screens.VengeanceScene(g))
    assert brightest(title) < 40
    g.start_new_game()
    g.scenes.clear()
    g.push_scene(screens.PauseScene(g))
    pause = g.top_scene()
    assert brightest(pause) > 200
    g.push_scene(screens.SettingsScene(g))
    assert brightest(pause) < 40 and brightest(g.top_scene()) > 200


def test_warnings_can_be_read_on_a_dark_scene():
    """Contrast with a night sky and with the crater's rock."""
    from dragonspire.ui.theme import ALARM

    def lum(c):
        return sum(k * ((v / 255) ** 2.2) for k, v in zip((0.2126, 0.7152, 0.0722), c))
    for back in ((40, 32, 44), (62, 40, 34)):
        assert (lum(ALARM) + 0.05) / (lum(back) + 0.05) > 4.5


def written(monkeypatch, scene):
    """What a screen writes, and where: [(words, rect)]."""
    from dragonspire.ui import screens
    out, real = [], screens.text

    def note(surf, s, *a, **k):
        out.append((s, real(surf, s, *a, **k)))
        return out[-1][1]
    monkeypatch.setattr(screens, "text", note)
    scene.draw(pygame.Surface((1280, 720)))
    return out


def test_nothing_on_the_controls_page_runs_into_anything_else(monkeypatch):
    from dragonspire.game import Game
    from dragonspire.ui import screens
    scene = screens.ControlsScene(Game(headless=True, quality="low"))
    lines = written(monkeypatch, scene)
    page = pygame.Rect(scene.box).inflate(-24, -16)
    for i, (words, r) in enumerate(lines):
        assert page.contains(r), words
        for other, q in lines[i + 1:]:
            assert not r.colliderect(q), (words, other)
    assert any("bucket" in words for words, _ in lines)


def test_the_quest_log_counts_what_was_done(monkeypatch, tmp_path):
    monkeypatch.setenv("DRAGONSPIRE_HOME", str(tmp_path))
    from dragonspire.game import Game
    from dragonspire.ui import screens
    g = Game(headless=True, quality="low")
    g.start_new_game()
    g.state.set_stage("pages", 1)
    g.state.give("page", 2)
    log = screens.QuestLogScene(g)
    log.sel = log.quests.index("pages")
    said = " ".join(words for words, _ in written(monkeypatch, log))
    assert "(2/5)" in said and "(5/5)" not in said
    g.state.set_stage("pages", 2)                               # over and done: all of them
    said = " ".join(words for words, _ in written(monkeypatch, log))
    assert "(5/5)" in said


def test_stars_round_words_mean_stress():
    from dragonspire.ui.theme import plain, runs
    said = "Look *forward*. No, *there*!"
    assert plain(said) == "Look forward. No, there!"
    assert runs(said) == [("Look ", False), ("forward", True), (". No, ", False), ("there", True), ("!", False)]
    assert plain("2 * 3") == "2 * 3" and runs("2 * 3") == [("2 * 3", False)]           # one star is a star


def test_no_stars_on_the_screen(monkeypatch, tmp_path):
    monkeypatch.setenv("DRAGONSPIRE_HOME", str(tmp_path))
    from dragonspire.game import Game
    from dragonspire.ui import theme
    g = Game(headless=True, quality="low")
    g.start_new_game()
    drawn, real = [], theme.rendered
    monkeypatch.setattr(theme, "rendered", lambda f, s, c: (drawn.append(s), real(f, s, c))[1])
    g.talk_to(g.npc("bram"))
    box = g.top_scene()
    whole = ""
    for n in (3, 9, len(box.full)):                             # while it is being typed, too
        drawn.clear()
        box.shown = n
        box.draw(g.screen)
        whole = "".join(drawn)
        assert "*" not in whole
    assert "CLANG" in whole


def test_messages_take_turns():
    from dragonspire.ui.theme import ALARM, CREAM
    from dragonspire.ui.toasts import Toasts
    news = Toasts()
    for i in range(5):
        news.add(f"news {i}", CREAM, 2.0)
    assert [t[0] for t in news.shown] == ["news 0", "news 1", "news 2"]
    news.update(1.0)
    news.add("news 1", CREAM, 2.0)                               # said twice, shown once
    assert [t[0] for t in news.shown].count("news 1") == 1 and len(news) == 5
    news.update(1.5)
    assert [t[0] for t in news.shown] == ["news 1", "news 3", "news 4"]
    assert news.shown[-1][1] == 2.0                              # its time begins when it is seen
    news.add("Duck!", ALARM, 2.0)                                # what cannot wait does not
    assert news.shown[0][0] == "Duck!"


def test_a_prompt_can_be_read_against_a_fire(monkeypatch, tmp_path):
    monkeypatch.setenv("DRAGONSPIRE_HOME", str(tmp_path))
    from dragonspire.game import Game
    from dragonspire.ui import hud
    g = Game(headless=True, quality="low")
    g.start_new_game()
    n = g.npc("bram")
    monkeypatch.setattr(Game, "interact_target", lambda self: n)
    surf = pygame.Surface((1280, 720))
    surf.fill((255, 190, 90))
    hud.draw_hud(g, surf)
    r = hud.prompt_rect(g, surf)
    around = pygame.surfarray.array3d(surf)[r.left + 8:r.right - 8, r.top + 1:r.top + 4]
    assert around.mean() < 90
