import math

import pygame
import pytest

from dragonspire import save as savefile
from dragonspire.chapters import FathersBones
from dragonspire.cindrath import Cindrath, Duel, Raid, Watch
from dragonspire.cutscene import Cutscene
from dragonspire.game import Game
from dragonspire.light import DAY, GLOAM, NIGHT, SUNRISE
from dragonspire.materials import M
from dragonspire.npc import NPC
from dragonspire.player import InputState
from dragonspire.quests import objective
from dragonspire.renderer import Camera
from dragonspire.ui import screens
from dragonspire.ui.dialogue_box import DialogueScene

DT = 1 / 30


@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("DRAGONSPIRE_HOME", str(tmp_path))
    return tmp_path


@pytest.fixture(scope="module")
def game():
    return Game(headless=True, quality="low")


def key(k):
    return pygame.event.Event(pygame.KEYDOWN, key=k, unicode="", mod=0)


def skip(g):
    """Skip a cutscene that is playing."""
    assert isinstance(g.top_scene(), Cutscene)
    g.top_scene().finish()


def frames(g, n=1, events=()):
    for _ in range(n):
        g.frame(DT, list(events))


def begin(g, stage=1):
    """The tale at the start of one of its chapters."""
    g.begin_vengeance()
    skip(g)
    if stage > 1:
        g.tale.go(stage)
        if isinstance(g.top_scene(), Cutscene):
            skip(g)
    g.player.god = True
    return g.tale


def put(g, x, y, z=None):
    p = g.player
    p.respawn(x, y, g.world.max_height_in_circle(x, y, p.radius) if z is None else z, p.yaw)
    p.god = True


# -------------------------------------------------------------- the way in
def test_it_can_be_played_from_the_outset(game):
    assert not savefile.first_story_told()
    game.boot()
    item = next(i for i in game.top_scene().menu.items if "Vengeance" in i.label)
    assert item.enabled
    item.action()
    assert isinstance(game.top_scene(), screens.VengeanceScene)
    game.draw()
    game.top_scene().menu.items[1].action()
    skip(game)
    assert game.tale.stage == 1 and game.state.count("dragonbane") == 1 and game.player.max_health == 125


def test_the_first_story_is_remembered_once_it_is_over(game):
    game.start_new_game()
    game._dragon_event(("dead",))
    assert savefile.first_story_told()


def test_who_begins_with_the_second_story_is_taught_the_moves(game):
    for told in (False, True):
        if told:
            savefile.remember_first_story()
        begin(game)
        game.settings.hints = True
        said = []
        for _ in range(90):
            game.step(1 / 30, InputState())
            game.scenes.clear()
            if game.lessons.said() is not None:
                said.append(game.lessons.said()[0])
        game.draw()
        assert any("[W A S D]" in s for s in said) is not told


def test_an_old_save_with_a_dead_dragon_counts_too():
    savefile.save_game({"state": {"flags": ["dragon_slain"]}})
    assert savefile.first_story_told()


def test_a_new_game_does_not_make_one_forget():
    savefile.remember_first_story()
    savefile.save_game({"state": {"flags": []}})
    assert savefile.first_story_told()


def test_a_damaged_profile_is_no_disaster(home):
    (home / "profile.json").write_text('{"vengeance": 3, "endings": 12')
    assert not savefile.first_story_told() and savefile.endings_seen() == ()
    (home / "profile.json").write_text('{"endings": [4, "mercy", {}]}')
    assert savefile.endings_seen() == ("mercy",)
    savefile.remember_ending("vengeance")
    assert savefile.endings_seen() == ("mercy", "vengeance")


def test_from_the_title_to_the_burning_town(game):
    savefile.remember_first_story()
    game.boot()
    title = game.top_scene()
    i = next(i for i, it in enumerate(title.menu.items) if "Vengeance" in it.label)
    title.menu.items[i].action()
    frames(game, 2)
    assert isinstance(game.top_scene(), screens.VengeanceScene)
    frames(game, 1, [key(pygame.K_RETURN)])
    assert isinstance(game.top_scene(), Cutscene)
    skip(game)
    assert game.tale is not None and game.top_scene() is None
    assert game.light is NIGHT
    assert game.state.quest_stage("vengeance") == 1 and game.state.quest_stage("main") == 0
    assert isinstance(game.dragon, Cindrath) and isinstance(game.dragon.mind, Raid)
    assert not game.ballistae
    frames(game, 30)


def test_starting_the_first_game_again_brings_back_the_day(game):
    begin(game)
    game.boot()
    assert game.tale is None and game.light is DAY
    assert not isinstance(game.dragon, Cindrath)
    assert game.world.shadow is not None


def test_it_takes_along_what_was_earned(game):
    savefile.save_game({"state": {"gold": 88, "items": {"tonic": 3, "page": 2, "dragonbane": 1},
                                  "flags": ["dragon_slain", "blessed", "salved", "got:coin_1"], "quests": {"main": 9}},
                        "player": {"max_health": 125.0}})
    t = begin(game)
    st = game.state
    assert st.gold == 88 and st.count("tonic") == 3 and st.count("dragonbane") == 1 and st.count("page") == 0
    assert game.player.max_health == 125 and game.fire_resist() > 0
    assert not st.flag("dragon_slain") and t.stage == 1


def test_without_a_save_it_is_fair(game):
    begin(game)
    assert game.state.count("tonic") >= 2 and game.state.count("dragonbane") == 1


def test_its_saves_leave_the_first_game_alone(game):
    savefile.save_game({"state": {"gold": 5, "flags": ["dragon_slain"]}, "marker": "mine"})
    begin(game)
    assert game.save()
    assert savefile.load_game()["marker"] == "mine"
    assert savefile.has_save(savefile.VENGEANCE)


# ------------------------------------------------------------ the first night
def test_bringing_somebody_down_from_a_roof(game):
    t = begin(game)
    blaze = t.chapter.blaze
    soul = blaze.souls[0]
    for f in t.chapter.rescues[soul.id].fires():                # she will not walk through fire
        f.burning = False
    frames(game)
    who = game.npc(soul.id)
    assert who is not None and abs(who.z - soul.z) < 0.1
    put(game, soul.x + 1.2, soul.y)
    game.player.yaw = math.pi
    target = game.interact_target()
    assert target is not None and not isinstance(target, NPC)
    game.interact()
    frames(game, 40)
    assert soul.safe and blaze.saved == 1
    assert "1/6" in objective(game.state, "vengeance")
    assert math.hypot(who.x - soul.x, who.y - soul.y) > 5


def test_water_and_fire(game):
    t = begin(game)
    blaze = t.chapter.blaze
    x, y, z = blaze.water[2]
    put(game, x + 0.9, y, z)
    game.player.yaw = math.pi
    game.interact()
    assert blaze.bucket
    f = blaze.fires[0]
    put(game, f.x + 1.6, f.y)
    game.interact()
    assert not f.burning and not blaze.bucket
    put(game, x + 0.9, y, z)
    game.interact()
    game._event_effects(["land_hard"])
    t.player_events(["land_hard"])
    assert not blaze.bucket                                     # spilt


def test_her_runs_light_the_ground(game):
    t = begin(game)
    put(game, 64.0, 80.0)
    game.player.health = game.player.max_health
    seen = False
    for _ in range(int(14 / DT)):
        frames(game)
        seen |= any(type(d).__name__ == "Stripe" for d in game.decals())
    assert seen
    assert t.chapter.blaze.level > 25


def test_when_all_are_down_one_is_missing(game):
    t = begin(game)
    for s in t.chapter.blaze.souls:
        t.chapter.rescue(s)
    frames(game, 5)
    assert t.stage == 2 and t.chapter.blaze.chains
    assert game.npc("pip") is not None and game.npc("pip").z > 14
    marks = game.compass_markers()
    assert marks[0][:2] == pytest.approx(t.ground.climb[0][:2]) and "up" in marks[0][3].lower()
    assert any(m[:2] == pytest.approx((game.npc("pip").x, game.npc("pip").y)) for m in marks)
    put(game, t.ground.pip[0] + 1.5, t.ground.pip[1] + 1.0)
    frames(game, 3)
    assert isinstance(game.top_scene(), Cutscene)
    skip(game)
    assert t.stage == 3 and game.light is GLOAM


def climbing(g):
    """Everybody is down but Pip."""
    t = begin(g)
    for s in t.chapter.blaze.souls:
        t.chapter.rescue(s)
    frames(g, 3)
    assert t.stage == 2
    return t


def test_red_cloth_shows_the_way_up_the_keep(game):
    t = climbing(game)
    way = t.ground.climb
    cam = game.player.camera()
    seen = [s for s in t.chapter.sprites(cam, lambda x, y: True) if s.image is game.fx_images["red_cloth"]]
    assert len(seen) == len(way)
    for i, (x, y, z) in enumerate(way[:-1]):
        put(game, x, y, z)
        frames(game, 2)
        assert game.compass_markers()[0][:2] == pytest.approx(way[i + 1][:2])
        if z > 3:
            assert game.respawn_point[2] > 3.0                                 # a fall does not cost the whole climb
    put(game, *way[-1])
    frames(game, 2)
    assert game.compass_markers()[0][3] == "Pip"
    put(game, 64.0, 82.0)                                                      # back in the street: from the beginning
    frames(game, 2)
    assert game.compass_markers()[0][:2] == pytest.approx(way[0][:2])


def test_she_burns_the_wall_behind_whoever_climbs(game):
    t = climbing(game)
    way, mind, p = t.ground.climb, game.dragon.mind, game.player
    put(game, *way[1])
    frames(game, 2)
    put(game, *way[2])
    stripe = None
    for _ in range(int(6 / DT)):
        frames(game)
        if mind.stripe is not None:
            stripe = mind.stripe
            break
    assert stripe is not None
    x0, y0, x1, y1, half = stripe
    assert math.dist(((x0 + x1) / 2, (y0 + y1) / 2), way[2][:2]) < 1.0         # where one is now ...
    x, y, z = way[3]
    ux, uy = (x1 - x0) / 30.0, (y1 - y0) / 30.0
    assert abs(-(x - x0) * uy + (y - y0) * ux) > half + 1.5                    # ... and whoever goes on is out of it
    put(game, x, y, z)
    p.god, health = False, p.health
    run = False
    for _ in range(int(5 / DT)):
        frames(game)
        run |= mind.plan == "run"
        if run and mind.plan == "circle":
            break
    p.god = True
    assert run and p.health == health


def test_who_dawdles_on_the_wall_is_burnt_out_of_there(game):
    t = climbing(game)
    way, mind, p = t.ground.climb, game.dragon.mind, game.player
    put(game, *way[4])
    warned = 0
    for _ in range(int(25 / DT)):
        frames(game)
        p.health = p.max_health
        if mind.stripe is not None and math.dist(((mind.stripe[0] + mind.stripe[2]) / 2, (mind.stripe[1] + mind.stripe[3]) / 2), (p.x, p.y)) < 2.0:
            warned += 1
            nx, ny = way[5][0] - p.x, way[5][1] - p.y
            n = math.hypot(nx, ny)
            along = abs(((mind.stripe[2] - mind.stripe[0]) * nx + (mind.stripe[3] - mind.stripe[1]) * ny) / (30.0 * n))
            assert along < 0.35                                                # across the wall: running on is the way out
            wx, wy = t.chapter.danger()
            assert (wx * nx + wy * ny) / (math.hypot(wx, wy) * n) > 0.95       # and that is where the arrow points
    assert warned > 20


def test_no_bucket_and_no_bar_on_the_way_up(game):
    t = climbing(game)
    assert t.chapter.bars() == [] and t.chapter.held() is None
    x, y, z = t.chapter.blaze.water[0]
    put(game, x + 1.6, y + 1.0)
    frames(game, 2)
    assert not any("bucket" in (i.prompt or "") for i in t.chapter.targets())


def test_a_roof_that_caught_is_a_ruin_in_the_morning(game):
    t = begin(game)
    b = t.chapter.blaze
    b.level = 60.0
    frames(game, int(12 / DT))
    caught = [f for f in t.ground.fires if not f.fresh and f.z > 1]
    spared = [f for f in t.ground.fires if f.fresh]
    assert len(caught) > 12 and spared
    t.go(3)
    if isinstance(game.top_scene(), Cutscene):
        skip(game)

    def charred(f):
        x, y = int(f.x), int(f.y)
        return any(int(game.world.top[x + i, y + j]) in (int(M.CHARRED), int(M.EMBERS)) for i in (-1, 0, 1) for j in (-1, 0, 1))
    assert all(charred(f) for f in caught) and not any(charred(f) for f in spared)


def test_losing_the_town_gives_another_chance(game):
    t = begin(game)
    blaze = t.chapter.blaze
    t.chapter.rescue(blaze.souls[0])
    blaze.level = 99.99
    frames(game, 60)
    top = game.top_scene()
    assert isinstance(top, screens.DeathScene) and "Eldmoor" in top.heading
    top.rise()
    assert blaze.level <= 50 and blaze.saved == 1 and game.top_scene() is None
    frames(game, 10)


def test_dying_in_the_fire(game):
    t = begin(game)
    t.chapter.blaze.level = 80
    game.player.god = False
    game.player.damage(9999)
    frames(game, 60)
    assert isinstance(game.top_scene(), screens.DeathScene)
    assert game.death_tip() in t.chapter.tips
    game.top_scene().rise()
    assert game.player.alive and t.chapter.blaze.level <= 80


# ------------------------------------------------------------- the quiet hour
def test_people_have_something_to_say(game):
    t = begin(game, 3)
    assert game.dragon is None and game.light is GLOAM
    talkers = [n for n in game.npcs if n.dialogue]
    assert len(talkers) >= 10
    for n in talkers:
        put(game, n.x + 1.2, n.y, n.z)
        game.talk_to(n)
        scene = game.top_scene()
        assert isinstance(scene, DialogueScene) and len(scene.full) > 10
        scene.close()
    assert t.stage == 3


def test_counsel_helps(game):
    begin(game, 3)
    st = game.state
    st.flags.discard("salved")
    from dragonspire.dialogue import DialogueRunner

    def hear(nid):
        """Everything somebody has to say."""
        r, said = DialogueRunner(game.tale.dialogue(game.npc(nid)), st), set()
        while not r.done:
            opts = r.options()
            i = next((i for i, o in enumerate(opts) if o["text"] not in said and o.get("next")), len(opts) - 1)
            said.add(opts[i]["text"])
            r.choose(i)
    for nid in ("bram", "maeve", "mirela"):
        hear(nid)
    assert st.flag("keen") and st.flag("salved") and st.flag("cloaked")


def test_hilde_opens_the_gate(game):
    t = begin(game, 3)
    assert not game.town.gate_open
    game.state.do("tale:depart")
    game.after_dialogue()
    frames(game, 2)
    assert game.town.gate_open and t.stage == 4
    assert isinstance(game.dragon.mind, Watch)


# --------------------------------------------------------------- the pass
def test_nobody_runs_with_an_egg(game):
    begin(game, 4)
    put(game, 95.0, 30.0)
    from dragonspire.player import InputState
    game.player.yaw = 0.0
    for _ in range(40):
        game.step(DT, InputState(forward=1.0, sprint=True))
    assert game.player.speed < 5.5


def test_a_shelter_is_a_checkpoint(game):
    t = begin(game, 4)
    s = t.ground.shelters[2]
    put(game, s.x, s.y, s.z)
    frames(game, 2)
    game.player.god = False
    game.player.damage(9999)
    frames(game, 60)
    game.top_scene().rise()
    assert math.hypot(game.player.x - s.x, game.player.y - s.y) < 1.5
    assert game.world.indoors(game.player.x, game.player.y, game.player.z + 0.1)
    assert game.dragon.mind.exposure == 0


def test_the_egg_knocks_and_she_comes_to_look(game):
    t = begin(game, 4)
    s = t.ground.shelters[1]
    put(game, s.x, s.y, s.z)
    knocks = 0
    nearest = 99.0
    for _ in range(int(30 / DT)):
        frames(game)
        if t.chapter.knocked:
            knocks += 1
        nearest = min(nearest, math.dist(game.dragon.mind.gaze, (s.x, s.y)))
    assert knocks >= 1 and nearest < 3.0
    assert game.dragon.mind.exposure == 0.0


def _through_the_pass(game, careful, seconds=150.0):
    """Follow the road with the egg; (how it ended, seconds it took, health lost)."""
    from dragonspire.player import InputState
    t = begin(game, 4)
    game.open_gate()
    p, w, mind, ch = game.player, game.world, game.dragon.mind, t.chapter
    p.god = False
    p.respawn(87.5, 31.0, w.surface_at(87.5, 31.0, 0.0), 0.0)
    spent, lost, seen = 0.0, 0.0, []
    while t.stage == 4 and spent < seconds:
        spent += DT
        here = t.ground.shelter_at(p.x, p.y, p.z)
        go = True
        if careful and here is not None and abs(p.x - here.x) < 0.8:
            gone = mind.gaze[0] < p.x - 7 or mind.gaze[0] > p.x + 22 or (mind.dir > 0 and mind.gaze[0] > p.x + 7)
            go = mind.plan == "sweep" and ch.knock_in > 6.0 and gone or ch.roof is not None and ch.roof < 1.0
            if go and here not in seen and ch.roof is None:            # one more thing before one goes
                seen.append(here)
                ch.hum(t.ground.shelters.index(here))
            go = go and ch.humming is None
        inp = InputState()
        if go:
            x, y = mind.at(mind.along(p.x, p.y) + 3.0) if p.x > 93.5 else (95.0, 30.8)
            x, y = next(((s.x + 0.3, s.y) for s in t.ground.shelters if 0.4 < s.x - p.x < 4.5), (x, y))
            p.yaw = math.atan2(y - p.y, x - p.x)
            edge = w.surface_at(p.x + math.cos(p.yaw) * 0.45, p.y + math.sin(p.yaw) * 0.45, p.z + 0.2) < p.z - 1.2
            rise = max(w.surface_at(p.x + math.cos(p.yaw) * k, p.y + math.sin(p.yaw) * k, p.z + 0.2) for k in (0.5, 0.8)) - p.z
            inp = InputState(forward=1.0, jump=(rise > 0.38 or edge) and p.on_ground, jump_held=rise > 0.3 or not p.on_ground)
        before = p.health
        game.step(DT, inp)
        lost += max(0.0, before - p.health)
        if not p.alive:
            return "dead", spent, lost
    return "through" if t.stage == 5 else "stuck", spent, lost


def test_the_pass_is_no_stroll(game):
    """Whoever simply walks through is burnt; whoever goes from roof to roof is not."""
    how, _, lost = _through_the_pass(game, careful=False)
    assert how != "stuck" and lost >= 40


def test_from_roof_to_roof_one_gets_through_unhurt(game):
    how, seconds, lost = _through_the_pass(game, careful=True)
    assert how == "through" and lost == 0 and 30 < seconds < 120


def test_the_end_of_the_pass_is_the_crater(game):
    t = begin(game, 4)
    put(game, 153.0, 31.5)
    frames(game, 3)
    assert t.stage == 5 and isinstance(game.dragon.mind, Duel)
    assert game.npc("pip") is not None


# --------------------------------------------------------------- the duel
def lay_the_egg_down(g):
    c = g.tale.chapter
    s = g.tale.ground.shelters[-1]
    put(g, s.x, s.y, s.z)
    assert "egg" in g.interact_target().prompt
    g.interact()
    assert c.held() is None and not c.hands_full


def test_she_does_not_believe_in_an_egg_beside_a_sword(game):
    """She has seen that before, from the rocks: she will not have it, and she will not burn it either."""
    t = begin(game, 5)
    c, d, p = t.chapter, game.dragon, game.player
    assert c.held()[0] == "egg" and c.hands_full and game.state.count("dragon_egg") == 1
    p.god = False
    x, y = game.town.poi["arena_center"]
    p.respawn(x, y, game.world.max_height_in_circle(x, y, p.radius), 0.0)
    assert d.state == "dormant"
    frames(game, int(16 / DT))
    assert d.state == "ground" and d.mind.plan == "wary" and not d.show_bar
    assert 7.0 < math.hypot(d.x - p.x, d.y - p.y) < 14.0         # she came to see
    assert p.health == p.max_health and not game.projectiles
    assert any("trick" in line.lower() for line in c.heard_lines)
    assert "safe" in c.markers()[0][3].lower()
    lay_the_egg_down(game)
    assert game.state.count("dragon_egg") == 0 and c.sprites(None, lambda x, y: True)
    put(game, x, y)
    frames(game, int(4 / DT))
    assert d.show_bar and d.mind.plan not in (None, "wary")


@pytest.mark.parametrize("x, y", [(168.0, 39.0), (156.5, 31.5), (180.0, 36.0), (170.5, 24.5)])
def test_wherever_one_stands_she_comes_down_to_look_at_the_egg(game, x, y):
    begin(game, 5)
    put(game, x, y)
    frames(game, int(10 / DT))                                   # she lets one look at the nest first
    d = game.dragon
    assert d.mind.plan == "wary" and 6.0 < math.hypot(d.x - x, d.y - y) < 14.0 and d.z < 8.5


def test_with_the_egg_in_safety_first_the_duel_begins_at_once(game):
    begin(game, 5)
    lay_the_egg_down(game)
    put(game, *game.town.poi["arena_center"])
    frames(game, 5)
    assert game.dragon.show_bar


def test_a_tower_comes_down(game):
    t = begin(game, 5)
    lay_the_egg_down(game)
    x, y = game.town.poi["arena_center"]
    put(game, x, y)
    frames(game, 5)
    assert game.dragon.state != "dormant"
    s = t.ground.stones[0]
    game._dragon_event(("crash_stone", s))
    assert s.broken and game.world.height_at(s.x, s.y) < 12


def test_a_saved_duel_goes_on_where_it_was(game):
    t = begin(game, 5)
    game._dragon_event(("crash_stone", t.ground.stones[1]))
    game.dragon.hp = 350.0
    game.dragon.mind.falls = 1
    assert game.save()
    game.boot()
    game.begin_vengeance(load=True)
    t = game.tale
    assert game.top_scene() is None and t.stage == 5
    assert game.dragon.hp == 350.0 and game.dragon.mind.falls == 1
    assert t.ground.stones[1].broken and game.world.height_at(t.ground.stones[1].x, t.ground.stones[1].y) < 12


def beaten(g):
    t = begin(g, 5)
    lay_the_egg_down(g)
    x, y = g.town.poi["arena_center"]
    put(g, x, y - 6)
    frames(g, 2)
    g.dragon.force_stun(x, y, g.world)
    g.dragon.hp = 20.0
    g.dragon.take_damage(50, "sword", "body")
    frames(g, 5)
    return t


def test_when_she_cannot_rise_the_hero_is_not_asked_but_can_act(game):
    t = beaten(game)
    assert t.stage == 6 and game.light is SUNRISE
    assert game.top_scene() is None                              # no menu between them
    names = [m[3] for m in t.chapter.markers()]
    assert any("egg" in n for n in names) and "Cindrath" in names
    assert t.chapter.thought() is not None


def to_her_head(g, away=1.4):
    hx, hy, _ = g.dragon.head_pos()
    n = math.hypot(hx - g.dragon.x, hy - g.dragon.y)
    put(g, hx + (hx - g.dragon.x) / n * away, hy + (hy - g.dragon.y) / n * away)
    g.player.yaw = math.atan2(hy - g.player.y, hx - g.player.x)


def hold(g, seconds):
    """Keep E, or the button, pressed."""
    from dragonspire.player import InputState
    for _ in range(int(seconds / DT)):
        if g.top_scene() is None:
            g.step(DT, InputState(use=True))


def until_said(g):
    for _ in range(int(40 / DT)):
        frames(g)
        if not g.tale.chapter.thoughts:
            return
    raise AssertionError("still talking")


def test_whoever_goes_on_hitting_decides_nothing(game):
    """The fight ends in the middle of somebody's swing: the clicks that are left over are not an answer."""
    t = beaten(game)
    game.add_toast("She is dazed! Strike her head!", (255, 255, 255), 3.0)
    t.go(6)
    assert not any("Strike" in words for words, *_ in game.toasts)
    to_her_head(game)
    for i in range(int(45 / DT)):
        if i % 7 == 0:
            game.attack()
        hold(game, DT * 1.5) if i % 7 == 1 else frames(game)
    assert t.stage == 6 and game.top_scene() is None and t.chapter.held() is None
    frames(game, int(1.5 / DT))
    game.attack()                                                # one deliberate one, after a pause
    assert t.chapter.held()[0] == "blade"


def test_what_is_said_when_she_cannot_rise_agrees_with_what_happened(game):
    said = {}
    for flag in (None, "waited"):
        t = begin(game, 5)
        if flag:
            game.state.set_flag(flag)
        t.go(6)
        said[flag] = [line for line, _ in t.chapter.thoughts]
    assert "first time" in said[None][-1] and "first time" not in said["waited"][-1]


def test_on_arrival_one_hears_all_of_it(game):
    t = begin(game, 5)
    c = t.chapter
    x, y = game.town.poi["arena_center"]
    put(game, x - 12, y)
    heard = []
    for _ in range(int(14 / DT)):
        frames(game)
        if c.thought() and c.thought()[0] not in heard:
            heard.append(c.thought()[0])
    assert any("Pip" in h for h in heard) and any("And there is she" in h for h in heard)
    assert game.dragon.mind.plan in ("come", "wary")


def test_what_there_is_to_do_is_said_as_it_is(game):
    t = begin(game, 5)
    assert "egg" in objective(game.state, "vengeance") and "towers" not in objective(game.state, "vengeance")
    lay_the_egg_down(game)
    assert "towers" in objective(game.state, "vengeance")
    t.go(7)
    assert "Three days later" in objective(game.state, "vengeance")


def test_nobody_leaves_the_quiet_hour_by_pressing_one_key(game):
    from dragonspire.dialogue import DialogueRunner
    from dragonspire.vengeance_story import TALK
    begin(game, 3)
    first = DialogueRunner(TALK["hilde"], game.state).options()[0]
    assert "Open" not in first["text"]


def test_she_says_so_when_she_cannot_see_one(game):
    mind = Duel([])
    mind.plan, mind.baited = "aim", True
    assert "still" in mind.label
    mind.blind = 0.2
    assert "still" not in mind.label and "see" in mind.label


def fetch_the_egg(g):
    c = g.tale.chapter
    put(g, c.egg.x - 1.0, c.egg.y, c.egg.z)
    assert "egg" in g.interact_target().prompt
    g.interact()
    assert c.held()[0] == "egg" and c.hands_full and not c.sprites(None, lambda x, y: True)


def test_the_egg_is_carried_to_her(game):
    t = beaten(game)
    fetch_the_egg(game)
    assert t.stage == 6
    game.state.set_flag("heard:granny")
    to_her_head(game)
    game.attack()                                                # both hands are full
    assert t.stage == 6 and game.top_scene() is None
    game.interact()
    assert isinstance(game.top_scene(), Cutscene)
    skip(game)
    assert t.stage == 7 and game.state.flag("mercy")
    game.scenes.clear()


def test_the_sword_is_raised_before_it_falls(game):
    t = beaten(game)
    to_her_head(game)
    game.attack()                                                # still in the swing of the fight: that does not count
    assert t.chapter.held() is None and game.top_scene() is None
    until_said(game)
    game.attack()
    assert t.chapter.held()[0] == "blade"
    game.attack()                                                # a click is no decision, nor are two
    hold(game, 1.0)
    assert game.top_scene() is None and t.chapter.held()[0] == "blade"
    to_her_head(game, 9.0)
    frames(game, 2)
    assert t.chapter.held() is None                              # lowered again
    to_her_head(game)
    until_said(game)
    game.interact()
    until_said(game)
    hold(game, 1.2)                                              # ... begun, and thought better of
    frames(game, 5)
    assert game.top_scene() is None and "Hold" in game.interact_target().prompt
    hold(game, FathersBones.HOLD + 0.2)
    assert isinstance(game.top_scene(), Cutscene)
    skip(game)
    assert t.stage == 7 and game.state.flag("vengeance")
    game.scenes.clear()


def test_what_people_said_comes_back_on_the_way(game):
    beaten(game)
    game.state.set_flag("heard:granny")
    frames(game, int(20 / DT))
    fetch_the_egg(game)
    heard = set()
    for _ in range(int(30 / DT)):
        frames(game, 1)
        if game.tale.chapter.thought():
            heard.add(game.tale.chapter.thought()[0])
    assert any("ribs" in h for h in heard) and not any("cloth" in h for h in heard)


@pytest.mark.parametrize("ending", ["mercy", "vengeance"])
def test_both_deeds_lead_to_an_ending(game, ending):
    t = beaten(game)
    t.finish(ending)
    assert isinstance(game.top_scene(), Cutscene)
    skip(game)
    assert isinstance(game.top_scene(), screens.TaleOverScene)
    game.top_scene().draw(game.screen)
    game.top_scene().t = 9.0
    frames(game, 1, [key(pygame.K_SPACE)])
    assert t.stage == 7 and game.state.flag(ending)
    assert savefile.endings_seen() == (ending,)
    assert game.light is SUNRISE and game.dragon is None
    for n in [n for n in game.npcs if n.dialogue]:
        game.talk_to(n)
        assert len(game.top_scene().full) > 10
        game.top_scene().close()
    frames(game, 30)


# --------------------------------------------------------------- saving
@pytest.mark.parametrize("stage", [1, 2, 3, 4, 5, 6, 7])
def test_every_chapter_can_be_saved_and_continued(game, stage):
    t = begin(game, min(stage, 5))
    if stage == 6:
        t = beaten(game)
    if stage == 7:
        t = beaten(game)
        t.finish("mercy")
        skip(game)
        game.top_scene().done()
    if stage <= 2:
        t.chapter.blaze.level = 41.0
        if stage == 2:
            for s in t.chapter.blaze.souls:
                t.chapter.rescue(s)
            frames(game, 3)
    assert t.stage == stage
    game.state.gold = 123
    assert game.save()
    game.boot()
    assert game.tale is None
    game.begin_vengeance(load=True)
    assert game.tale.stage == stage and game.state.gold == 123 and game.top_scene() is None
    if stage == 1:
        assert game.tale.chapter.blaze.level == pytest.approx(41.0, abs=0.5)
    frames(game, 20)
    assert game.player.alive


def test_a_damaged_tale_starts_afresh(game):
    savefile.save_game({"state": 12, "tale": "nonsense"}, savefile.VENGEANCE)
    game.begin_vengeance(load=True)
    skip(game)
    assert game.tale.stage == 1
    frames(game, 5)


@pytest.mark.parametrize("stage", [1, 3, 4, 5])
def test_the_screens_work_in_every_chapter(game, stage):
    begin(game, stage)
    for k in (pygame.K_m, pygame.K_j, pygame.K_i, pygame.K_ESCAPE):
        frames(game, 1, [key(k)])
        assert game.top_scene() is not None
        frames(game, 2)
        frames(game, 1, [key(pygame.K_ESCAPE)])
        assert game.top_scene() is None


# ------------------------------------------------------- between the stories
def test_from_the_credits_straight_into_the_second_story(game):
    game.boot()
    game.start_new_game()
    game.scenes.clear()
    game.state.set_flag("dragon_slain")
    savefile.remember_first_story()
    game.push_scene(screens.VictoryScene(game, dict(game.player.stats)))
    frames(game, 5, [key(pygame.K_v)])
    assert game.tale is None and isinstance(game.top_scene(), screens.VictoryScene)      # not by accident
    frames(game, 70)
    frames(game, 1, [key(pygame.K_v)])
    assert game.tale is not None
    skip(game)
    assert game.tale.stage == 1
    assert savefile.load_game()["state"]["flags"].count("dragon_slain") == 1             # the first story was saved on the way


def test_nothing_of_the_egg_is_left_in_the_first_game(game):
    t = begin(game)
    game.open_gate()
    t.go(4)
    game.pending.clear()
    game.scenes.clear()
    frames(game, 5)
    assert game.player.pace < 1 and t.chapter.held()[0] == "egg"
    game.boot()
    game.start_new_game()
    game.scenes.clear()
    frames(game, 5)
    assert game.player.pace == 1.0


def test_what_one_carries_is_in_the_picture(game):
    begin(game)
    game.scenes.clear()

    def corner():
        frames(game, 1)
        return pygame.surfarray.array3d(game.screen)[1020:1180, 600:].astype(int)
    empty = corner()
    game.tale.chapter.fill()
    full = corner()
    blue = [int(((p[..., 2] > p[..., 0] + 50) & (p[..., 2] > 120)).sum()) for p in (empty, full)]
    assert blue[1] > blue[0] + 800                               # water can be seen in the bucket


# ---------------------------------------------------- what the first review found
def test_the_egg_is_in_your_arms_from_the_hall_to_the_crater(game):
    begin(game, 3)
    assert game.tale.chapter.held()[0] == "egg" and game.state.count("dragon_egg") == 1
    game.attack()
    assert game.sword_swing is None
    begin(game, 4)
    assert game.state.count("dragon_egg") == 1
    begin(game, 7)
    assert game.state.count("dragon_egg") == 0


def test_she_only_sees_what_she_sees(game):
    begin(game, 4)
    mind = game.dragon.mind
    put(game, 90.0, 31.0)
    mind.call(110.0, 31.0)
    words = {what: said for what, _, _, said in game.tale.chapter.bars()}
    assert "hear" in words["eye"].lower() and "sees you" not in words["eye"]
    mind.plan = "strike"
    words = {what: said for what, _, _, said in game.tale.chapter.bars()}
    assert "sees you" in words["eye"]


def test_sharpening_the_sword_shortens_the_duel(game):
    begin(game, 5)
    assert game.dragon.window == 200.0
    game.state.set_flag("keen")
    begin_with = game.state.flags
    game.tale.go(5, {})
    assert game.state.flags is begin_with and game.dragon.window == 270.0


def test_a_new_chapter_says_a_thing_once(game):
    """The box in the corner has the objective: no need to read it out as well."""
    for stage in (2, 4, 5):
        begin(game, stage)
        frames(game, 2)
        said = [t[0] for t in game.toasts] + [words for words, _ in game.tale.chapter.thoughts]
        assert said and objective(game.state, "vengeance") not in said


def test_yesterdays_messages_do_not_follow_into_the_next_chapter(game):
    begin(game, 1)
    game.add_toast("The bucket spills!")
    game.tale.go(3)
    assert "The bucket spills!" not in [t[0] for t in game.toasts]
    assert not any(t[0].startswith("New quest") for t in game.toasts)


def test_nothing_happens_to_those_who_talk(game):
    """She keeps her distance and the fire holds its breath while one is in a conversation."""
    from dragonspire.ui import screens as s
    t = begin(game, 1)
    game.player.god = False
    game.talk_to(game.npc("hilde"))
    game.dragon.mind.wait = 0.2
    level, health = t.chapter.blaze.level, game.player.health
    frames(game, int(25 / DT))
    assert isinstance(game.top_scene(), DialogueScene) and not isinstance(game.top_scene(), s.DeathScene)
    assert game.player.health == health and t.chapter.blaze.level == level
    game.top_scene().close()
    frames(game, int(30 / DT))                                   # ... and no longer
    assert game.player.health < health and t.chapter.blaze.level > level


def test_a_run_that_was_on_its_way_misses_who_starts_to_talk(game):
    begin(game, 1)
    p, mind = game.player, game.dragon.mind
    p.god = False
    mind.wait = 0.0
    frames(game, 5)
    assert mind.stripe is not None
    health = p.health
    game.talk_to(game.npc("hilde"))
    frames(game, int(9 / DT))
    assert mind.stripe is None and p.health == health
    game.top_scene().close()


def test_the_fields_are_no_way_round_the_pass(game):
    t = begin(game, 4)
    put(game, 152.8, 73.4)
    frames(game, 3)
    assert t.stage == 4


def test_flames_stop_when_a_night_begins_again(game):
    t = begin(game, 1)
    game.dragon.mind.wait = 0.0
    frames(game, 5)
    assert game.dragon.mind.plan == "approach"
    game.dragon.breathing = 0.3
    game.player.god = False
    t.chapter.lose("The fire has gone from roof to roof.")
    game.top_scene().rise()
    assert game.dragon.breathing == 0.0 and game.dragon.mind.plan == "circle"


def test_everybody_stands_on_the_street(game):
    """Nobody runs on the spot on top of a market stall."""
    w = game.world
    for stage in (1, 3, 4, 7):
        begin(game, stage)
        roofs = {s.id for s in game.tale.ground.souls} | {"pip"} if stage == 1 else set()
        walkers = {n: (n.x, n.y) for n in game.npcs if n.path}
        for n in game.npcs:
            if n.id not in roofs:
                street = min(w.surface_at(n.x + i * 0.6, n.y + j * 0.6, n.z) for i in (-2, -1, 0, 1, 2) for j in (-2, -1, 0, 1, 2))
                assert n.z - street < 0.45, (stage, n.id, n.z)
        far = dict.fromkeys(walkers, 0.0)
        put(game, 10.0, 170.0)
        for _ in range(int(14 / DT)):
            game._update_folk(DT)
            for n, (x, y) in walkers.items():
                far[n] = max(far[n], math.hypot(n.x - x, n.y - y))
        for n, d in far.items():
            assert d > 1.5, (stage, n.id, d)


def test_who_was_spoken_to_by_night_has_more_to_say_later(game):
    begin(game, 1)
    game.talk_to(game.npc("mirela"))
    game.top_scene().close()
    game.tale.go(3)
    m = game.npc("mirela")
    assert any(abs(x - m.x) < 0.01 and abs(y - m.y) < 0.01 for x, y, _, _ in game.tale.chapter.markers())
    game.talk_to(m)
    game.top_scene().close()
    assert not any(abs(x - m.x) < 0.01 and abs(y - m.y) < 0.01 for x, y, _, _ in game.tale.chapter.markers())


def test_a_beaten_dragon_stays_where_she_is(game):
    beaten(game)
    at = game.dragon.x, game.dragon.y
    game.player.god = False
    game.player.damage(9999)
    game.respawn()
    assert (game.dragon.x, game.dragon.y) == at and game.dragon.beaten


@pytest.mark.parametrize("where, what", [
    (("tale", "chapter", "hp"), 10 ** 400), (("tale", "chapter", "falls"), float("inf")), (("player", "yaw"), float("nan")),
    (("player", "z"), float("nan")), (("player", "health"), float("nan")), (("state", "gold"), float("inf")),
    (("player", "max_health"), float("inf")), (("tale", "chapter", "level"), float("nan"))], ids=[
        "hp", "falls", "yaw", "z", "health", "gold", "max_health", "level"])
def test_numbers_that_are_none_do_no_harm(game, where, what):
    import json
    for stage in (1, 5):
        begin(game, stage)
        assert game.save()
        path = savefile.save_path(savefile.VENGEANCE)
        data = json.loads(path.read_text())
        at = data
        for k in where[:-1]:
            at = at[k]
        if where[-1] not in at:                                  # not in this chapter
            continue
        at[where[-1]] = what
        path.write_text(json.dumps(data))
        game.boot()
        game.begin_vengeance(load=True)
        if isinstance(game.top_scene(), Cutscene):
            skip(game)
        frames(game, 5)
        assert math.isfinite(game.player.health) and math.isfinite(game.state.gold)


def test_a_save_one_cannot_read_is_put_aside_not_written_over(game):
    import json
    begin(game, 5)
    assert game.save()
    path = savefile.save_path(savefile.VENGEANCE)
    data = json.loads(path.read_text())
    data["map"] = -1
    path.write_text(json.dumps(data))
    game.boot()
    game.begin_vengeance(load=True)
    skip(game)
    assert game.save()
    kept = [json.loads(p.read_text()) for p in path.parent.glob("vengeance*.bak")]
    assert [d["tale"]["stage"] for d in kept] == [5]


def test_the_chapters_look_different(game):
    """What :meth:`Game.set_light` promises arrives in the picture."""
    import numpy as np

    def bright(stage):
        begin(game, stage)
        if game.dragon is not None:
            game.dragon.z = 400.0
        for f in game.tale.ground.fires:                         # the hour itself, without the light of the fires
            f.burning = False
        game.renderer.set_embers(0.0)
        put(game, 64.0, 80.0)
        game.player.yaw = -math.pi / 2
        game.particles.clear()
        return float(np.mean(game.render_view(game.player.camera())))
    night, gloam, morning = bright(1), bright(3), bright(7)
    assert night < 0.85 * gloam < 0.85 * 0.85 * morning


def test_no_long_wait_when_the_light_changes(game):
    """The skies are painted before the tale begins: each takes an eighth of a second."""
    game.skies.clear()
    game.begin_vengeance()
    assert {light.name for light in (DAY, GLOAM, NIGHT, SUNRISE)} <= set(game.skies)


def test_a_stripe_under_ones_feet_cannot_be_missed(game):
    """The way out is shown, whichever way one looks."""
    from dragonspire.ui import hud
    t = begin(game, 1)
    p, mind = game.player, game.dragon.mind
    put(game, 64.0, 80.0)
    assert t.chapter.danger() is None
    mind.stripe = (64.0, 60.0, 64.0, 90.0, 2.2)                  # along the street; the nearer edge is east
    p.x = 64.8
    ux, uy = t.chapter.danger()
    assert ux > 0.9 and abs(uy) < 0.1
    shots = []
    for shown in (True, False):
        surf = pygame.Surface((1280, 720))
        if not shown:
            mind.stripe = None
        hud.draw_hud(game, surf)
        shots.append(pygame.surfarray.array3d(surf)[:, :, 0].astype(int))
    changed = (shots[0] - shots[1]) > 40
    assert changed[:30].mean() > 0.5 and changed[-30:].mean() > 0.5           # the edge of the picture glows
    p.x = 70.0                                                   # beside it
    mind.stripe = (64.0, 60.0, 64.0, 90.0, 2.2)
    assert t.chapter.danger() is None


def test_the_compass_shows_where_she_comes_from(game):
    t = begin(game, 1)
    d = game.dragon
    assert not any(m[3] == "Cindrath" for m in t.chapter.markers())
    d.mind.wait = 0.0
    frames(game, 4)
    assert any(m[3] == "Cindrath" and (m[0], m[1]) == (d.x, d.y) for m in t.chapter.markers())


def test_a_tower_that_will_stop_her_shines(game):
    from dragonspire.renderer import Glow
    t = begin(game, 5)
    lay_the_egg_down(game)
    mind, stone = game.dragon.mind, t.ground.stones[0]
    mind.stripe, mind.baited, mind.target = (160, 30, 160, 40, 1.7), True, stone
    glows = [g for g in t.chapter.decals() if isinstance(g, Glow)]
    assert len(glows) == 1 and math.hypot(glows[0].x - stone.x, glows[0].y - stone.y) < 0.1
    mind.baited = False
    assert not [g for g in t.chapter.decals() if isinstance(g, Glow)]


def test_when_the_egg_knocks_in_the_middle_of_the_fight(game):
    """She stops and listens.  What one does then is remembered."""
    for deed, flag in ((False, "waited"), (True, "struck")):
        t = begin(game, 5)
        lay_the_egg_down(game)
        d = game.dragon
        put(game, 170.5, 36.0)
        d.hp = 190.0
        d.mind.falls = 3
        for _ in range(int(60 / DT)):
            frames(game, 1)
            if d.mind.plan == "listen":
                break
        assert d.mind.plan == "listen" and any("hear" in line.lower() for line in t.chapter.heard_lines)
        if deed:
            d.take_damage(50, "sword", "body")
        for _ in range(int(9 / DT)):
            frames(game, 1)
        assert d.mind.plan != "listen" and d.hp > 100
        assert game.state.flag(flag) and not game.state.flag({"waited": "struck", "struck": "waited"}[flag])


# ------------------------------------------------------------------ the moment in which she listens
def _she_listens(g):
    t = begin(g, 5)
    lay_the_egg_down(g)
    put(g, 170.5, 38.0)
    d = g.dragon
    d.hp, d.mind.falls = 190.0, 3
    for _ in range(int(60 / DT)):
        frames(g, 1)
        if d.mind.plan == "listen":
            return t, d
    raise AssertionError("she never listened")


def _off(g):
    p, d = g.player, g.dragon
    return abs((math.atan2(d.y - p.y, d.x - p.x) - p.yaw + math.pi) % math.tau - math.pi)


def test_one_turns_to_her_when_she_listens(game):
    """Gently, and not if one has something else to look at."""
    _, d = _she_listens(game)
    game.player.yaw = math.atan2(d.y - game.player.y, d.x - game.player.x) + 1.4
    frames(game, 1)
    assert _off(game) > 1.0                                              # not with a jerk
    frames(game, int(2.0 / DT))
    assert _off(game) < 0.3
    _, d = _she_listens(game)
    game.player.yaw = math.atan2(d.y - game.player.y, d.x - game.player.x) + 1.4
    for i in range(int(3.0 / DT)):
        game.step(DT, InputState(look_dx=0.01 if i == int(0.15 / DT) else 0.0))
    assert _off(game) > 1.0


def test_there_is_light_on_her_while_she_listens(game):
    from dragonspire.renderer import Glow
    t, d = _she_listens(game)

    def glow():
        return [g for g in t.chapter.decals() if isinstance(g, Glow) and math.hypot(g.x - d.x, g.y - d.y) < 1.0]
    frames(game, int(1.5 / DT))
    assert glow() and d.shine > 0.8
    d.take_damage(50, "sword", "body")
    frames(game, int(2.5 / DT))
    assert not glow() and d.shine < 0.2


def test_a_dragon_in_the_light_is_lighter(game):
    import numpy as np
    from dragonspire.dragon_art import paint_dragon
    _, d = _she_listens(game)
    cam = Camera(d.x + 9.0, d.y, d.z + 2.0, math.pi, 0.0)

    def light(shine):
        d.shine = shine
        px = paint_dragon(game.dragon_anim, d, game.renderer, cam).packed
        px = px[px >= 0xFF000000]
        return float(np.mean((px >> 16 & 255) + (px >> 8 & 255) + (px & 255)))
    assert light(1.0) > 1.3 * light(0.0)


def test_nothing_is_in_the_way_while_she_listens(game):
    """No bars, no map; only what is said."""
    t, _ = _she_listens(game)

    def health_shown():
        game.draw()
        r, g, b = game.screen.get_at((150, 720 - 46))[:3]
        return r > 150 and g < 90 and b < 90
    assert health_shown()
    frames(game, int(1.5 / DT))
    assert not health_shown() and t.chapter.thought() is not None
    frames(game, int(8.0 / DT))
    assert health_shown()


# ------------------------------------------------------------------ manners
def _waves(g, npc):
    """Does somebody wave when one comes by?"""
    put(g, npc.x + 3.0 * math.cos(npc.facing), npc.y + 3.0 * math.sin(npc.facing))
    npc.greet_cooldown = 0.0
    seen = set()
    for _ in range(int(2.0 / DT)):
        g.step(DT, InputState())
        seen.add(npc.action)
    return "wave" in seen


def test_nobody_waves_in_the_hour_of_mourning(game):
    begin(game, 3)
    assert not _waves(game, game.npc("rosalind")) and not _waves(game, game.npc("tomas"))
    game.state.set_flag("vengeance")
    game.tale.go(7)
    assert not _waves(game, game.npc("tomas"))


def test_they_wave_again_after_the_other_ending(game):
    begin(game, 3)
    game.state.set_flag("mercy")
    game.tale.go(7)
    assert _waves(game, game.npc("tomas"))


def test_one_looks_at_the_egg_one_knocks_on(game):
    begin(game, 3)
    game.state.set_flag("vengeance")
    game.tale.go(7)
    egg = game.tale.chapter.egg
    put(game, egg.x + 1.6, egg.y + 0.4, egg.z)
    p = game.player
    p.yaw, p.pitch = math.atan2(egg.y - p.y, egg.x - p.x) + 0.4, 0.1
    game.step(DT, InputState(look_dx=0.01))
    egg.touch(game.tale.chapter)
    for _ in range(int(1.4 / DT)):
        game.step(DT, InputState())
    x, y, _ = game.renderer.project(p.camera(), egg.x, egg.y, egg.z + 0.3)
    assert 0.2 * game.renderer.w < x < 0.8 * game.renderer.w and 0.2 * game.renderer.h < y < 0.85 * game.renderer.h


@pytest.mark.parametrize("struck", [True, False])
def test_what_one_reads_while_she_listens_goes_when_she_stops(game, struck):
    t, d = _she_listens(game)
    frames(game, int(1.0 / DT))
    assert "stopped" in t.chapter.thought()[0]
    if struck:
        d.take_damage(50, "sword", "body")
    for _ in range(int(9.0 / DT)):
        frames(game, 1)
        if not d.listening:
            break
    frames(game, 2)
    assert not d.listening and (t.chapter.thought() is None or "stopped" not in t.chapter.thought()[0])
