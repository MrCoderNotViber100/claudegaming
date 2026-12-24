"""Villagers move like people: posed skeletons, jobs, greetings and dances."""

import math
import random

import pygame
import pytest

from dragonspire import story
from dragonspire.npc import NPC
from dragonspire.npc_anim import ACTIONS, skeleton
from dragonspire.npc_art import NpcArt, render_view
from dragonspire.player import Player
from dragonspire.world import World

STYLE = story.STYLES["farmer"]
JOINTS = ("hip", "neck", "head", "elbow_l", "elbow_r", "hand_l", "hand_r", "knee_l", "knee_r", "foot_l", "foot_r")


def make(**kw):
    kw.setdefault("wander", 0.0)
    return NPC("v", "Villager", 10.5, 10.5, style=STYLE, dialogue="villager", **kw)


def far_player():
    return Player(28.0, 28.0, 0.0)


# --------------------------------------------------------------------- poses
@pytest.mark.parametrize("name", sorted(ACTIONS))
def test_every_action_moves_smoothly_and_never_jumps(name):
    act = ACTIONS[name]
    n = 120
    frames = [skeleton(STYLE, act.pose(k / n)) for k in range(n + (0 if act.loop else 1))]
    travel = 0.0
    for k in range(len(frames) - (0 if act.loop else 1)):
        a, b = frames[k], frames[(k + 1) % len(frames)]
        for j in JOINTS:
            d = math.dist(a[j], b[j])
            assert d < 9.0, (name, j, k)
            travel = max(travel, d)
    assert travel > 0.02, name                                   # nobody is a statue


@pytest.mark.parametrize("name", sorted(ACTIONS))
def test_feet_stand_on_the_ground_and_bones_keep_their_length(name):
    act = ACTIONS[name]
    arm = leg = None
    for k in range(24):
        pose = act.pose(k / 24)
        s = skeleton(STYLE, pose)
        assert min(s["foot_l"][2], s["foot_r"][2]) == pytest.approx(pose.air, abs=0.01), name
        lengths = (math.dist(s["shoulder_r"], s["elbow_r"]), math.dist(s["elbow_r"], s["hand_r"]),
                   math.dist(s["shoulder_l"], s["elbow_l"]), math.dist(s["elbow_l"], s["hand_l"]))
        bones = (math.dist(s["hip_r"], s["knee_r"]), math.dist(s["knee_r"], s["foot_r"]),
                 math.dist(s["hip_l"], s["knee_l"]), math.dist(s["knee_l"], s["foot_l"]))
        arm, leg = arm or lengths, leg or bones
        assert lengths == pytest.approx(arm, abs=0.01) and bones == pytest.approx(leg, abs=0.01), name


# ------------------------------------------------------------------- drawing
@pytest.mark.parametrize("name", sorted(ACTIONS))
def test_drawings_fit_their_canvas_and_change_from_frame_to_frame(name):
    act = ACTIONS[name]
    for view in ("front", "side", "back"):
        pictures = set()
        for f in range(act.frames):
            s = render_view(STYLE, view, name, f, scale=2)
            box = pygame.mask.from_surface(s).get_bounding_rects()
            for r in box:
                assert r.left > 0 and r.top > 0 and r.right < s.get_width() and r.bottom <= s.get_height(), (name, view)
            pictures.add(pygame.image.tobytes(s, "RGBA"))
        assert len(pictures) >= max(2, act.frames // 3), (name, view)


def test_sprites_are_drawn_once_and_keep_people_the_same_size():
    art = NpcArt()
    a = art.sprite("farmer", STYLE, "front", ("idle", 0))
    assert art.sprite("farmer", STYLE, "front", ("idle", 0)) is a
    up = art.sprite("farmer", STYLE, "front", ("cheer", 2))
    assert up.height > a.height * 1.05                           # room for the arms, not a stretched body
    assert 0.95 < a.height < 1.15 and abs(a.base) < 0.06
    left, right = (art.sprite("farmer", STYLE, v, ("walk", 1)) for v in ("side", "side_m"))
    assert left.image is not right.image and left.height == right.height


def test_every_style_can_be_drawn_in_every_pose_it_needs():
    for key, st in story.STYLES.items():
        for name in ("idle", "walk", "talk", "wave", "cheer"):
            for view in ("front", "back", "side"):
                assert render_view(st, view, name, 1, scale=1).get_bounding_rect().h > 40, (key, name)


# ----------------------------------------------------------------- behaviour
def test_the_walk_cycle_follows_the_ground_covered():
    w = World(32, 32)
    npc = make(wander=4.0)
    rng = random.Random(2)
    p = far_player()
    seen, last = set(), None
    for _ in range(900):
        x, y = npc.x, npc.y
        npc.update(1 / 30, w, p, rng)
        moved = math.hypot(npc.x - x, npc.y - y)
        if npc.moving:
            assert npc.frame()[0] == "walk" and moved > 0
            seen.add(npc.frame()[1])
        last = npc.frame()
    assert len(seen) == ACTIONS["walk"].frames and last is not None


def test_workers_work_and_stop_to_talk():
    w = World(32, 32)
    npc = make(job="hoe")
    rng = random.Random(2)
    for _ in range(60):
        npc.update(1 / 30, w, far_player(), rng)
    assert npc.frame()[0] == "hoe"
    npc.talking = True
    npc.update(1 / 30, w, Player(12.0, 10.5, 0.0), rng)
    assert npc.frame()[0] == "talk"


def test_villagers_wave_at_a_visitor_once():
    w = World(32, 32)
    npc = make(job="sweep")
    p = Player(15.0, 10.5, 0.0)
    rng = random.Random(2)
    actions = []
    for _ in range(300):
        npc.update(1 / 30, w, p, rng)
        actions.append(npc.frame()[0])
    assert "wave" in actions and actions[-1] == "sweep"
    starts = sum(1 for a, b in zip(actions, actions[1:]) if b == "wave" and a != "wave")
    assert starts <= 1


def test_everyone_cheers_when_the_dragon_is_dead():
    w = World(32, 32)
    npc = make(job="hoe")
    npc.festive = True
    p = Player(13.5, 10.5, 0.0)
    rng = random.Random(2)
    seen = set()
    for _ in range(900):
        npc.update(1 / 30, w, p, rng)
        seen.add(npc.frame()[0])
    assert "cheer" in seen or "clap" in seen


def test_children_dance_in_a_ring_and_stop_for_the_player():
    w = World(32, 32)
    npc = NPC("k", "Kid", 13.5, 10.5, style=STYLE, dialogue="villager", orbit=(10.5, 10.5, 3.0, 1.6), gait="dance")
    rng = random.Random(2)
    angles = set()
    for _ in range(600):
        npc.update(1 / 30, w, far_player(), rng)
        assert math.hypot(npc.x - 10.5, npc.y - 10.5) == pytest.approx(3.0, abs=0.35)
        angles.add(int(math.degrees(math.atan2(npc.y - 10.5, npc.x - 10.5)) // 45))
    assert len(angles) == 8 and npc.frame()[0] == "dance"
    npc.talking = True
    x, y = npc.x, npc.y
    for _ in range(30):
        npc.update(1 / 30, w, Player(npc.x + 1.2, npc.y, 0.0), rng)
    assert (npc.x, npc.y) == (x, y) and npc.frame()[0] == "talk"


def test_errands_lead_round_people_in_the_way():
    w = World(40, 20)
    walker = NPC("p", "Porter", 4.5, 10.5, style=STYLE, dialogue="villager", path=[(4.5, 10.5), (34.5, 10.5)],
                 gait="carry")
    blocker = NPC("b", "Bystander", 18.5, 10.5, style=STYLE, dialogue="villager", wander=0.0)
    rng = random.Random(4)
    p = Player(38.0, 2.0, 0.0)
    best, actions = 0.0, set()
    for _ in range(1800):
        for n in (blocker, walker):
            n.update(1 / 30, w, p, rng)
        best = max(best, walker.x)
        actions.add(walker.frame()[0])
        assert math.hypot(walker.x - blocker.x, walker.y - blocker.y) > 0.5
    assert best > 33.5 and "carry" in actions
    assert walker.x < 25.0                                       # and it is on the way back


# ---------------------------------------------------------------- the people
def test_the_cast_is_busy_and_well_dressed():
    ids = [c[0] for c in story.CAST]
    assert len(ids) == len(set(ids)) >= 42
    for (nid, name, title, spot, wander, style, dlg, barks) in story.CAST:
        assert style in story.STYLES and dlg in story.DIALOGUES and len(barks) >= 1, nid
    for nid, life in story.LIFE.items():
        assert nid in ids, nid
        for key in ("job", "gait"):
            assert life.get(key, "idle") in ACTIONS, nid
    jobs = {life["job"] for life in story.LIFE.values() if "job" in life}
    assert len(jobs) >= 14


# ------------------------------------------------------- pictures are painted ahead of need, a few at a time
STYLES = story.STYLES


def test_a_budget_spreads_painting_over_frames():
    art = NpcArt()
    style = STYLES["guard"]
    art.sprite("guard", style, "front", ("walk", 0))            # known already
    art.next_frame()
    painted = len(art.cache)
    shown = [art.sprite("guard", style, "front", ("walk", i)) for i in range(1, 6)]
    assert len(art.cache) <= painted + 1                        # one new picture at the most ...
    assert all(s.image is not None for s in shown)              # ... yet there is something to show for each
    for _ in range(60):
        art.next_frame()
        for i in range(6):
            art.sprite("guard", style, "front", ("walk", i))
    pics = {id(art.sprite("guard", style, "front", ("walk", i)).image) for i in range(6)}
    assert len(pics) == 6                                       # in the end every step has its own


def test_a_stand_in_shows_the_same_person_from_the_same_side():
    art = NpcArt()
    for key in ("guard", "farmer"):
        art.sprite(key, STYLES[key], "front", ("idle", 0))
        art.sprite(key, STYLES[key], "back", ("idle", 0))
    art.next_frame()
    art.sprite("guard", STYLES["guard"], "back", ("walk", 1))   # uses up the budget
    got = art.sprite("farmer", STYLES["farmer"], "back", ("walk", 3))
    assert got is art.cache[("farmer", "back", ("idle", 0))]


def test_without_a_budget_every_picture_is_exact():
    art = NpcArt()
    a, b = (art.sprite("guard", STYLES["guard"], "front", ("walk", i)) for i in (0, 3))
    assert a is not b and len(art.cache) == 2
