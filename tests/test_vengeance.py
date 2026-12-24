import math

import pygame
import pytest

from dragonspire import save as savefile
from dragonspire.cindrath import Cindrath, Duel, Raid, Watch
from dragonspire.cutscene import Cutscene
from dragonspire.game import Game
from dragonspire.light import DAY, GLOAM, NIGHT, SUNRISE
from dragonspire.npc import NPC
from dragonspire.quests import objective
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
def test_it_is_locked_until_the_first_story_is_over(game):
    assert not savefile.vengeance_unlocked()
    game.boot()
    item = next(i for i in game.top_scene().menu.items if "Vengeance" in i.label)
    assert not item.enabled
    game.start_new_game()
    game._dragon_event(("dead",))
    assert savefile.vengeance_unlocked()
    game.boot()
    item = next(i for i in game.top_scene().menu.items if "Vengeance" in i.label)
    assert item.enabled


def test_an_old_save_with_a_dead_dragon_unlocks_it_too():
    savefile.save_game({"state": {"flags": ["dragon_slain"]}})
    assert savefile.vengeance_unlocked()


def test_a_new_game_does_not_lock_it_again():
    savefile.unlock_vengeance()
    savefile.save_game({"state": {"flags": []}})
    assert savefile.vengeance_unlocked()


def test_a_damaged_profile_is_no_disaster(home):
    (home / "profile.json").write_text('{"vengeance": 3, "endings": 12')
    assert not savefile.vengeance_unlocked() and savefile.endings_seen() == ()
    (home / "profile.json").write_text('{"endings": [4, "mercy", {}]}')
    assert savefile.endings_seen() == ("mercy",)
    savefile.remember_ending("vengeance")
    assert savefile.endings_seen() == ("mercy", "vengeance")


def test_from_the_title_to_the_burning_town(game):
    savefile.unlock_vengeance()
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
    assert game.compass_markers()[0][:2] == pytest.approx((game.npc("pip").x, game.npc("pip").y))
    put(game, t.ground.pip[0] + 1.5, t.ground.pip[1] + 1.0)
    frames(game, 3)
    assert isinstance(game.top_scene(), Cutscene)
    skip(game)
    assert t.stage == 3 and game.light is GLOAM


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
    """Follow the road with the egg; (seconds it took, health lost), or None if it ended badly."""
    from dragonspire.player import InputState
    t = begin(game, 4)
    game.open_gate()
    p, w, mind, ch = game.player, game.world, game.dragon.mind, t.chapter
    p.god = False
    p.respawn(87.5, 31.0, w.surface_at(87.5, 31.0, 0.0), 0.0)
    spent, lost = 0.0, 0.0
    while t.stage == 4 and spent < seconds:
        spent += DT
        here = t.ground.shelter_at(p.x, p.y, p.z)
        go = True
        if careful and here is not None and abs(p.x - here.x) < 0.8:
            gone = mind.gaze[0] < p.x - 7 or mind.gaze[0] > p.x + 22 or (mind.dir > 0 and mind.gaze[0] > p.x + 7)
            go = mind.plan == "sweep" and ch.knock_in > 6.0 and gone
        inp = InputState()
        if go:
            x, y = mind.at(mind.along(p.x, p.y) + 3.0) if p.x > 93.5 else (95.0, 30.8)
            p.yaw = math.atan2(y - p.y, x - p.x)
            rise = max(w.surface_at(p.x + math.cos(p.yaw) * k, p.y + math.sin(p.yaw) * k, p.z + 0.2) for k in (0.5, 0.8)) - p.z
            inp = InputState(forward=1.0, jump=rise > 0.38 and p.on_ground, jump_held=rise > 0.3 or not p.on_ground)
        before = p.health
        game.step(DT, inp)
        lost += max(0.0, before - p.health)
        if not p.alive:
            return None
    return (spent, lost) if t.stage == 5 else None


def test_the_pass_is_no_stroll(game):
    """Whoever simply walks through is burnt; whoever goes from roof to roof is not."""
    out = _through_the_pass(game, careful=False)
    assert game.player.x > 100 and (out is None or out[1] >= 40)


def test_from_roof_to_roof_one_gets_through_unhurt(game):
    out = _through_the_pass(game, careful=True)
    assert out is not None and out[1] == 0 and 30 < out[0] < 120


def test_the_end_of_the_pass_is_the_crater(game):
    t = begin(game, 4)
    put(game, 153.0, 31.5)
    frames(game, 3)
    assert t.stage == 5 and isinstance(game.dragon.mind, Duel)
    assert game.npc("pip") is not None


# --------------------------------------------------------------- the duel
def test_a_tower_comes_down(game):
    t = begin(game, 5)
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
    x, y = g.town.poi["arena_center"]
    put(g, x, y - 6)
    frames(g, 2)
    g.dragon.force_stun(x, y, g.world)
    g.dragon.hp = 20.0
    g.dragon.take_damage(50, "sword", "body")
    frames(g, 5)
    return t


def test_when_she_cannot_rise_there_is_a_question(game):
    t = beaten(game)
    assert t.stage == 6 and game.light is SUNRISE
    hx, hy, _ = game.dragon.head_pos()
    put(game, hx + 1.2, hy)
    game.player.yaw = math.pi
    target = game.interact_target()
    assert target is not None
    game.interact()
    scene = game.top_scene()
    assert isinstance(scene, DialogueScene)
    first = [o["text"] for o in scene.runner.options()]
    assert len(first) == 3
    scene.choose(2)                                              # not yet
    assert game.top_scene() is None and t.stage == 6


@pytest.mark.parametrize("which, ending", [(0, "mercy"), (1, "vengeance")])
def test_both_answers_lead_to_an_ending(game, which, ending):
    t = beaten(game)
    t.chapter.ask()
    game.top_scene().choose(which)
    assert isinstance(game.top_scene(), DialogueScene)          # are you sure?
    game.top_scene().choose(0)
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
    savefile.unlock_vengeance()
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
    begin(game, 5)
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
        said = [t[0] for t in game.toasts]
        assert said and objective(game.state, "vengeance") not in said


def test_yesterdays_messages_do_not_follow_into_the_next_chapter(game):
    begin(game, 1)
    game.add_toast("The bucket spills!")
    game.tale.go(3)
    assert "The bucket spills!" not in [t[0] for t in game.toasts]
    assert not any(t[0].startswith("New quest") for t in game.toasts)
