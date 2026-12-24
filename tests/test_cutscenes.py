import copy
import math

import pygame
import pytest

from dragonspire import cutscenes, vengeance_scenes
from dragonspire.cutscene import Cutscene
from dragonspire.dragon_art import VYRMATHAX
from dragonspire.game import Game
from dragonspire.lair import ARENA_FLOOR
from dragonspire.npc_anim import ACTIONS
from dragonspire.player import InputState
from dragonspire.ui import screens
from dragonspire.ui.dialogue_box import DialogueScene

DT = 0.05


def _key(k):
    return pygame.event.Event(pygame.KEYDOWN, key=k, mod=0, unicode="", scancode=0)


CLICK = pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=(10, 10))


@pytest.fixture
def game():
    g = Game(headless=True, quality="low")
    g.start_new_game()
    return g


@pytest.fixture(scope="module")
def shared():
    g = Game(headless=True, quality="low")
    g.start_new_game()
    return g


def _snapshot(g):
    p = g.player
    return dict(
        state=copy.deepcopy(g.state.to_dict()), player=(p.x, p.y, p.z, p.yaw, p.pitch, p.health, dict(p.stats)),
        folk=[(n.id, n.x, n.y, n.facing, n.phase) for n in g.npcs], beasts=[(a.x, a.y, a.phase) for a in g.animals],
        ground=g.world.heights.tobytes(), version=g.world.version, colliders=len(g.world.colliders), time=g.time,
        dragon=(g.dragon.x, g.dragon.y, g.dragon.state, g.dragon.hp), sparks=len(g.particles), rng=g.rng.getstate(),
        respawn=g.respawn_point)


def _play(scene, dt=DT):
    """Let a cutscene run to its end, yielding after every tick."""
    for _ in range(int(120 / dt)):
        if scene.closed:
            return
        yield scene
        scene.update(dt)
    raise AssertionError("the cutscene never ended")


SCENES = {"opening": cutscenes.opening, "ending": cutscenes.ending, "one_star": vengeance_scenes.one_star,
          "ash_and_feathers": vengeance_scenes.ash_and_feathers, "mercy": vengeance_scenes.mercy,
          "sword_falls": vengeance_scenes.sword_falls}


class Tick:
    """What the stage looked like at one moment."""

    def __init__(self, sc):
        st = sc.stage
        self.index, self.cam = sc.index, sc.camera()
        self.subject = sc.shot.subject(st)
        self.actors = [copy.copy(a) for a in st.actors if not a.hidden]
        self.hero = copy.copy(st.hero)
        self.fires = len(st.fires)
        self.sword_stuck = bool(st.sword_stuck)
        self.head = self.dragon = None
        if st.dragon is not None:
            self.dragon = copy.copy(st.dragon.d)
            self.head = st.dragon.anim.head_world(st.dragon.d)


@pytest.fixture(scope="module")
def films(shared):
    """Every cutscene played once from beginning to end: {name: (scene, ticks, what changed in the game)}"""
    out = {}
    for name, make in SCENES.items():
        before = _snapshot(shared)
        done = []
        sc = make(shared, lambda done=done: done.append(1))
        shared.push_scene(sc)
        ticks = [Tick(sc) for _ in _play(sc)]
        assert done == [1] and shared.top_scene() is None
        after = _snapshot(shared)
        out[name] = sc, ticks, [k for k in before if before[k] != after[k]]
    return out


# ------------------------------------------------------------------ in general
@pytest.mark.parametrize("name", SCENES)
def test_a_cutscene_leaves_the_game_as_it_was(films, name):
    assert films[name][2] == []


@pytest.mark.parametrize("name", SCENES)
def test_a_cutscene_is_neither_too_short_nor_too_long(films, name):
    assert 25 <= sum(s.seconds for s in films[name][0].shots) <= 60


@pytest.mark.parametrize("name", SCENES)
def test_the_camera_never_enters_a_wall_and_the_subject_is_in_the_picture(shared, films, name):
    w, r = shared.world, shared.renderer
    sc, ticks, _ = films[name]
    seen: dict = {}
    for t in ticks:
        cam = t.cam
        assert w.in_bounds(int(cam.x), int(cam.y)), t.index
        assert cam.z > w.max_height_in_circle(cam.x, cam.y, 0.12, cam.z) + 0.15, (t.index, cam)
        pr = r.project(cam, *t.subject)
        ok = pr is not None and 0 <= pr[0] < r.w and 0 <= pr[1] < r.h
        ok = ok and w.line_of_sight(cam.x, cam.y, cam.z, *t.subject, 0.1)
        seen.setdefault(t.index, []).append(ok)
    assert len(seen) == len(sc.shots)
    share = {i: round(sum(v) / len(v), 2) for i, v in seen.items()}
    assert min(share.values()) > 0.6, share


@pytest.mark.parametrize("name", SCENES)
def test_actors_stand_on_open_ground(shared, films, name):
    w = shared.world
    for t in films[name][1]:
        for a in t.actors:
            assert a.action in ACTIONS
            if a.held:
                continue                                    # up in the air, in her claws
            assert abs(w.surface_at(a.x, a.y, a.z) - a.z) < 0.75, (t.index, a.style_key, a.x, a.y)
            assert a.z < 2.2 + 13.0 * (a.y < 60), (t.index, a.style_key, a.x, a.y)
            assert w.liquid_at(a.x, a.y) is None, (t.index, a.style_key, a.x, a.y)


@pytest.mark.parametrize("event", [_key(pygame.K_SPACE), _key(pygame.K_RETURN), _key(pygame.K_ESCAPE), CLICK])
def test_skipping(shared, event):
    done = []
    sc = cutscenes.opening(shared, lambda: done.append(1))
    shared.push_scene(sc)
    sc.on_event(event)
    assert not sc.closed                     # the click that chose "New Game" must not skip it
    for _ in range(20):
        shared.frame(DT, [])
    shared.frame(DT, [event])
    assert sc.closed and done == [1] and shared.top_scene() is None
    sc.on_event(event)
    assert done == [1]


def test_captions_and_every_shot_can_be_drawn(shared):
    for make in SCENES.values():
        sc = make(shared, lambda: None)
        shared.push_scene(sc)
        said = []
        while not sc.closed:
            shared.draw()
            said.append(sc.caption())
            for _ in range(8):
                sc.update(0.1)
        assert len({c for c in said if c}) >= 4


# --------------------------------------------------------------------- opening
@pytest.mark.parametrize("name", SCENES)
def test_nobody_near_starts_a_shot_in_an_old_pose(shared, name):
    """New pictures of people are painted a few per frame; a cut must not show last shot's."""
    g = shared
    sc = SCENES[name](g, lambda: None)
    g.push_scene(sc)
    g.npc_art.cache.clear()
    g.npc_art.latest.clear()
    index = -1
    for _ in range(40):
        if sc.closed:
            break
        if sc.index != index:
            index = sc.index
            cam = sc.camera()
            seen = cam.field(9.0, g.renderer.h / g.renderer.w)
            g.draw()
            for a in sc.stage.actors:
                if not a.hidden and seen(a.x, a.y):
                    view, mirror = a.view_for(cam.x, cam.y)
                    assert (a.style_key, view + "_m" * mirror, a.frame()) in g.npc_art.cache, (index, a.style_key, a.action)
        sc.update(sc.shot.seconds - sc.t + 1e-3)
    if not sc.closed:
        sc.finish()
    while g.scenes:
        g.scenes[-1].close()
        g.scenes.pop()


def test_a_new_game_opens_with_the_attack_and_hands_over_smoothly():
    g = Game(headless=True, quality="low")
    g.boot()
    g.begin_play(load=False)
    sc = g.top_scene()
    assert isinstance(sc, Cutscene) and not g.toasts
    cam = None
    for _ in _play(sc):
        cam = sc.camera()
    assert g.top_scene() is None and any("Objective" in t[0] for t in g.toasts)
    eye = g.player.camera()
    assert math.dist((cam.x, cam.y, cam.z), (eye.x, eye.y, eye.z)) < 0.25
    assert abs(cam.yaw - eye.yaw) < 0.05 and abs(cam.pitch - eye.pitch) < 0.05
    assert g.audio._music_want == "town"


def test_the_dragon_burns_the_village_and_people_run(films):
    ticks = films["opening"][1]
    over = [t.dragon for t in ticks if t.dragon is not None and 38 < t.dragon.x < 106 and 112 < t.dragon.y < 160]
    assert {"scythe", "dance", "point", "flee", "cower", "walk"} <= {a.action for t in ticks for a in t.actors}
    assert max(t.fires for t in ticks) >= 8
    assert any(d.breathing > 0 for d in over) and min(d.z for d in over) < 14.0


def test_continuing_a_save_does_not_replay_the_opening(tmp_path, monkeypatch):
    monkeypatch.setenv("DRAGONSPIRE_HOME", str(tmp_path))
    g = Game(headless=True, quality="low")
    g.boot()
    g.begin_play(load=False)
    g.top_scene().finish()
    assert g.save()
    g.boot()
    g.begin_play(load=True)
    assert g.top_scene() is None


def test_leaving_during_the_opening_keeps_the_old_save(tmp_path, monkeypatch):
    monkeypatch.setenv("DRAGONSPIRE_HOME", str(tmp_path))
    g = Game(headless=True, quality="low")
    g.boot()
    for _ in range(5):
        g.frame(DT, [])                      # the world lives on behind the title
    g.begin_play(load=False)
    assert not g.worth_saving()
    g.top_scene().finish()
    assert g.worth_saving()
    g.boot()
    assert not g.worth_saving()


# ---------------------------------------------------------------------- ending
def _slay(g):
    g.state.set_stage("main", 7)
    g.open_gate()
    cx, cy = g.town.poi["arena_center"]
    g.player.respawn(cx, cy + 8.0, g.world.height_at(cx, cy + 8.0), -math.pi / 2)
    g.step(1 / 30, InputState())
    g.dragon.hp = 1.0
    g.dragon.take_damage(80, "bolt")
    for _ in range(600):
        g.step(1 / 30, InputState())
        if g.state.flag("dragon_slain"):
            return
    raise AssertionError("the dragon would not die")


def _until(g, cond, seconds=10.0):
    for _ in range(int(seconds * 30)):
        if cond():
            return True
        g.frame(1 / 30, [])
    return cond()


def _cutscenes(g):
    return [s for s in g.scenes if isinstance(s, Cutscene)]


def _victories(g):
    return [s for s in g.scenes if isinstance(s, screens.VictoryScene)]


def test_the_sword_is_pulled_out_and_the_village_cheers(films):
    ticks = [t for t in films["ending"][1]]
    actions = [t.hero.action for t in ticks]
    assert 0 < actions.index("draw_sword") < actions.index("raise_sword")
    glad = ("cheer", "clap", "wave", "dance", "bow")
    crowd = max(sum(a.action in glad and 1 < math.hypot(a.x - t.hero.x, a.y - t.hero.y) < 14 for a in t.actors) for t in ticks)
    assert crowd >= 30


def test_the_sword_stands_in_the_dragon_until_it_is_drawn(films):
    ticks = films["ending"][1]
    stuck = [t.sword_stuck for t in ticks]
    drawn = [t.hero.action for t in ticks].index("draw_sword")
    assert all(stuck[:drawn]) and not any(stuck[drawn + 1:])
    hero, head = ticks[drawn].hero, ticks[drawn].head
    assert math.hypot(hero.x - head[0], hero.y - head[1]) < 1.6


def test_ending_then_victory_then_play_among_the_villagers(game):
    g = game
    _slay(g)
    assert _until(g, lambda: _cutscenes(g))
    assert len(_cutscenes(g)) == 1 and not _victories(g)
    g.top_scene().finish()
    assert len(_victories(g)) == 1 and len(g.scenes) == 1
    p = g.player
    gx, gy = g.town.poi["village_green"]
    assert math.hypot(p.x - gx, p.y - gy) < 14 and p.alive
    assert g.world.max_height_in_circle(p.x, p.y, p.radius) <= p.z + 0.01
    _until(g, lambda: False, 5.0)
    assert len(g.scenes) == 1 and not g.state.flag("ending_due")
    g.frame(1 / 30, [_key(pygame.K_SPACE)])
    assert g.top_scene() is None
    _until(g, lambda: False, 5.0)
    assert not g.scenes


def test_the_ending_waits_until_the_player_is_free(game):
    g = game
    _slay(g)
    g.push_scene(screens.InventoryScene(g))
    g.scenes[-1].pause_world = False
    _until(g, lambda: False, 4.0)
    assert not _cutscenes(g) and not _victories(g)
    g.pop_scene(g.top_scene())
    assert _until(g, lambda: _cutscenes(g))


def test_dying_together_with_the_dragon_still_shows_the_ending(game):
    g = game
    _slay(g)
    g.player.damage(1000.0)
    assert not g.player.alive
    assert _until(g, lambda: any(isinstance(s, screens.DeathScene) for s in g.scenes))
    _until(g, lambda: False, 3.0)
    assert not _cutscenes(g)
    g.top_scene().rise()
    assert _until(g, lambda: _cutscenes(g))


def test_a_save_made_before_the_ending_plays_it_after_loading(game):
    g = game
    _slay(g)
    data = copy.deepcopy(g.save_payload())
    h = Game(headless=True, quality="low")
    h.start_new_game()
    h.apply_save(data)
    assert _until(h, lambda: _cutscenes(h))
    h.top_scene().finish()
    h.scenes = []
    k = Game(headless=True, quality="low")
    k.start_new_game()
    k.apply_save(copy.deepcopy(h.save_payload()))
    _until(k, lambda: False, 5.0)
    assert not k.scenes


def test_the_ending_waits_for_a_conversation(game):
    g = game
    _slay(g)
    npc = g.npcs[0]
    g.talk_to(npc)
    assert isinstance(g.top_scene(), DialogueScene)
    _until(g, lambda: False, 3.0)
    assert not _cutscenes(g)



# --------------------------------------------------------------- key moments of the second story
def _at(g, name, shot, t):
    """The stage of a cutscene ``t`` seconds into one of its shots."""
    sc = SCENES[name](g, lambda: None)
    while (sc.index, sc.t) < (shot, t):
        assert not sc.closed and sc.index <= shot
        sc.update(DT)
    return sc


def test_the_straw_dragon_is_made_of_straw_and_does_not_last(shared):
    sc = _at(shared, "one_star", 0, 1.0)
    st = sc.stage
    straw = st.things["straw"]
    assert not st.others and straw.size > 3.5 and any(math.hypot(f.x - straw.x, f.y - straw.y) < 1.5 for f in st.fires)
    sc = _at(shared, "one_star", 5, 1.0)
    assert sc.stage.things["straw"].size < 1.6                    # crushed
    assert sc.stage.things["straw"].image is not straw.image


def test_she_looks_down_at_the_straw_before_she_roars(shared):
    sc = _at(shared, "one_star", 5, 1.6)
    st, r = sc.stage, shared.renderer
    head, straw = st.dragon.anim.head_world(st.dragon.d), st.things["straw"]
    assert head[2] < 1.6 and math.hypot(head[0] - straw.x, head[1] - straw.y) < 2.0
    for at in (head, (straw.x, straw.y, 0.4)):
        x, y, _ = r.project(sc.camera(), *at)
        assert 0.1 * r.w < x < 0.9 * r.w and 0.1 * r.h < y < 0.9 * r.h
    st = _at(shared, "one_star", 5, 4.2).stage
    assert st.dragon.anim.head_world(st.dragon.d)[2] > 3.0


def test_the_egg_cracks_before_it_opens(shared):
    pictures = []
    for t in (0.3, 2.4, 3.0):
        pictures.append(_at(shared, "mercy", 2, t).stage.things["egg"].image)
    assert len({id(p) for p in pictures}) == 3
    st = _at(shared, "mercy", 2, 4.6).stage
    assert "egg" not in st.things and "shell" in st.things and st.others


def test_they_look_each_other_in_the_eye(shared):
    sc = _at(shared, "mercy", 3, 3.5)
    st, r = sc.stage, shared.renderer
    head, h = st.dragon.anim.head_world(st.dragon.d), st.hero
    eyes = h.x, h.y, h.z + 1.65
    assert abs(head[2] - eyes[2]) < 0.5 and 1.0 < math.dist(head[:2], eyes[:2]) < 3.2
    a, b = r.project(sc.camera(), *head), r.project(sc.camera(), *eyes)
    assert 0.1 * r.w < b[0] < a[0] - 0.12 * r.w and a[0] < 0.9 * r.w


def test_nothing_hides_her_eyes_when_the_sword_is_raised(shared):
    for t in (1.0, 2.5, 4.0):
        sc = _at(shared, "sword_falls", 0, t)
        st, r = sc.stage, shared.renderer
        head, h = st.dragon.anim.head_world(st.dragon.d), st.hero
        x, y, near = r.project(sc.camera(), *head)
        assert 0 < x < r.w and 0 < y < r.h
        hx, _, far = r.project(sc.camera(), h.x, h.y, h.z + 1.0)
        assert far > near or abs(hx - x) > 0.45 * r.focal(sc.camera()) / far
        assert 0 < hx < r.w and r.project(sc.camera(), h.x, h.y, h.z + 2.4)[1] > 0


def test_the_egg_knocks_where_it_is(shared):
    sc = _at(shared, "ash_and_feathers", 6, 5.55)
    st = sc.stage
    st.particles.clear()
    sc.update(DT * 2)
    n = len(st.particles)
    assert n
    xs = st.particles.pos[:, 0]
    a, h = st.who["aldric"], st.hero
    assert abs(float(xs.mean()) - h.x) < abs(float(xs.mean()) - a.x)


@pytest.mark.parametrize("name", ["mercy", "sword_falls"])
def test_the_endings_remember_how_she_was_met(shared, name):
    """She stopped once, to listen: did one let her, or strike her then?  Nobody is told off for it, but it is not forgotten."""
    told = {}
    for flag in (None, "waited", "struck"):
        shared.state.flags -= {"waited", "struck"}
        if flag:
            shared.state.set_flag(flag)
        told[flag] = [s.caption for s in SCENES[name](shared, lambda: None).shots]
    shared.state.flags -= {"waited", "struck"}
    assert len({tuple(c) for c in told.values()}) == 3
    for flag in ("waited", "struck"):
        assert sum(a != b for a, b in zip(told[flag], told[None])) <= 2


# ------------------------------------------------------------------ what the pictures show
def _on_screen(game, sc, x, y, z):
    """Where a point is in the picture between the black bars, 0..1 across and down; None if it is not there."""
    r = game.renderer
    p = r.project(sc.camera(), x, y, z)
    if p is None or not 0 <= p[0] < r.w or not 0.115 * r.h <= p[1] < 0.885 * r.h:
        return None
    return p[0] / r.w, p[1] / r.h


def test_the_straw_dragon_burns(shared):
    """It says so in the caption."""
    def flames(t, shot=0):                                      # how high they reach
        st = _at(shared, "one_star", shot, t).stage
        s = st.things["straw"]
        return [0.0] + [up + size for _, up, size, _ in s.flames]
    early, late = flames(0.6), flames(6.2)
    assert len(late) >= len(early) + 3 and max(late) > max(early) + 1.0
    assert max(flames(1.0, shot=3)) >= max(late) - 0.1                 # and goes on burning


def test_the_star_shines(shared):
    """A light, not a disc: bright in the middle, and thinner and thinner outwards."""
    star = _at(shared, "one_star", 3, 1.0).stage.things["star"]
    thick = star.image.packed >> 24
    w, h = thick.shape
    assert star.blend == "soft" and thick[w // 2, h // 2] > 200
    assert len(set(thick[w // 2:, h // 2].tolist())) > 8 and thick[0, 0] == 0


def test_one_sees_who_is_speaking(shared):
    for t in (0.9, 2.0, 3.5, 4.8):
        sc = _at(shared, "one_star", 3, t)
        pip, star = sc.stage.who["pip"], sc.stage.things["star"]
        assert _on_screen(shared, sc, pip.x, pip.y, 1.2) and _on_screen(shared, sc, pip.x, pip.y, 0.75), t
        assert _on_screen(shared, sc, star.x, star.y, star.z), t


def test_a_title_can_be_read_over_a_fire(shared):
    import numpy as np
    sc = _at(shared, "one_star", 6, 4.0)
    surf = pygame.Surface((1280, 720))
    surf.fill((255, 190, 80))
    sc.draw(surf)
    px = pygame.surfarray.array3d(surf).astype(int).sum(2) / 3
    for y in (0.36, 0.47):                                      # each of the two lines
        band = px[400:880, int(720 * y) - 12:int(720 * y) + 12]
        assert np.percentile(band, 25) < 80, y
    assert px[640, 560] > 150                                   # and the rest is not hidden


def test_the_wardens_are_named(shared):
    told = " ".join(s.caption for s in SCENES["ash_and_feathers"](shared, lambda: None).shots)
    assert "One of the wardens" in told and "One of them" not in told


def test_he_went_from_roof_to_roof(shared):
    """Over the town, then: not sitting in his nest."""
    sc = SCENES["ash_and_feathers"](shared, lambda: None)
    i = next(i for i, s in enumerate(sc.shots) if "roof to roof" in s.caption)
    seconds = sc.shots[i].seconds
    places = []
    for k in (0.3, 0.5, 0.7):
        sc = _at(shared, "ash_and_feathers", i, seconds * k)
        d = sc.stage.dragon.d
        assert d.hide is VYRMATHAX and d.x < 93 and d.z > shared.world.height_at(d.x, d.y) + 1.0
        assert _on_screen(shared, sc, d.x, d.y, d.z + 1.5), k
        places.append((d.x, d.y))
    assert math.dist(places[0], places[-1]) > 6.0


def test_a_hatchling_fits_into_its_egg(shared):
    from dragonspire.dragon_anim import KEYS
    egg = _at(shared, "mercy", 1, 5.5).stage.things["egg"]
    sc = SCENES["mercy"](shared, lambda: None)
    small = _at(shared, "mercy", 2, sc.shots[2].seconds - 0.2).stage.others[0]
    spine = KEYS["stand"]["spine"][:, :3]
    long = sum(math.dist(a, b) for a, b in zip(spine, spine[1:])) * small.d.size
    assert long < 1.35 * egg.size                               # rolled up, tail and all


def test_her_breath_opens_the_egg(shared):
    """It says so in the margin: an egg will not open without a dragon's breath on it."""
    sc = _at(shared, "mercy", 2, 0.05)
    whole, warm = sc.stage.things["egg"].image, 0
    while sc.stage.things["egg"].image is whole:
        sc.update(DT)
        st = sc.stage
        hx, hy, _ = st.head
        x, y = st.spot
        p = st.particles.pos
        if len(p):
            between = (p[:, 0] > x) & (p[:, 0] < hx) & (abs(p[:, 1] - y) < 0.8) & (p[:, 2] < ARENA_FLOOR + 1.6)
            warm = max(warm, int(between.sum()))
    assert sc.t > 1.0 and warm > 12


def test_she_lies_flat_at_the_end(shared):
    """Dead, and not about to get up: no higher than her own body is thick, and her legs beside her."""
    from dragonspire.dragon_anim import KEYS
    st = _at(shared, "sword_falls", 1, 3.0).stage
    pose = st.dragon.anim.pose
    spine, legs = pose["spine"], pose["legs"]
    assert (spine[:, 2] < spine[:, 3] + 0.12).all()
    assert (abs(legs[:, 3, 1] - legs[:, 0, 1]) > 1.2).all() and (legs[:, 3, 2] < 0.4).all()
    assert pose["face"][1] < 0.1 and (KEYS["stand"]["face"][2:] == 0).all()


def test_a_face_in_the_dark_is_not_blue(shared):
    """Lord Aldric, a pace away from the camera, by night."""
    import numpy as np
    sc = _at(shared, "one_star", 2, 2.5)
    shared.push_scene(sc)
    shared.npc_art.next_frame, shared.npc_art.budget = (lambda: None), None
    try:
        view = shared.render_view(sc.camera())
    finally:
        del shared.npc_art.next_frame
        shared.pop_scene(sc)
    a, r = sc.stage.who["aldric"], shared.renderer
    x, y, _ = r.project(sc.camera(), a.x, a.y, a.z + 1.62)
    red, _, blue = np.asarray(view)[int(x) - 2:int(x) + 3, int(y) - 1:int(y) + 2].reshape(-1, 3).mean(0)
    assert red >= blue, (red, blue)
