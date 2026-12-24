"""The dragon's animation: smooth, alive, and in agreement with its hit spheres."""
import math

import numpy as np
import pytest

from dragonspire.dragon import Dragon
from dragonspire.dragon_anim import DragonAnimator
from dragonspire.dragon_art import paint_dragon
from dragonspire.renderer import Camera, Renderer
from dragonspire.textures import build_sky, build_textures
from dragonspire.world import World

DT = 1 / 60
ARENA = (40.0, 40.0, 0.0, 11.0)


_assets = []


def make_renderer(world, w, h):
    if not _assets:
        _assets.extend([build_textures(32), build_sky(256, 128), build_sky(256, 128, haze_only=True)])
    return Renderer(world, *_assets, w, h)


class Dummy:
    alive = True

    def __init__(self, x, y, z=0.0):
        self.x, self.y, self.z = x, y, z
        self.vx = self.vy = self.vz = 0.0

    def damage(self, amount):
        return []


def flat_world():
    return World(80, 80)


def fight(seconds, player=None, setup=None, dt=DT):
    """Yield (dragon, animator, pose) for every frame of a scripted fight."""
    w, p = flat_world(), player or Dummy(40.0, 47.0)
    d = Dragon(40.0, 30.0, 0.0, arena=ARENA, seed=3)
    a = DragonAnimator()
    if setup:
        setup(d, w)
    for i in range(int(seconds / dt)):
        d.update(dt, w, p)
        a.update(dt, d, p)
        yield d, a, a.pose


def on_ground(d, w):
    d.force_stun(40.0, 40.0, w)
    d.stun_time = 0.0


def points(pose):
    return np.concatenate([pose["spine"][:, :3], pose["head"][None, :3], pose["legs"].reshape(-1, 3),
                           pose["wings"].reshape(-1, 3)])


def test_motion_is_continuous_through_a_whole_fight():
    """No popping between frames, whatever state the dragon goes through."""
    last, seen, hit = None, set(), False
    for d, a, pose in fight(40.0, setup=lambda d, w: d.wake()):
        seen.add(d.state)
        if d.state == "fly" and d.timer > 3 and not hit:
            hit = True
            d.take_damage(100, "bolt")
        if d.state == "ground" and d.timer > 5 and hit:
            d.hp = min(d.hp, 5.0)
            d.take_damage(50, "sword")
        pts = points(pose)
        if last is not None:
            jump = np.linalg.norm(pts - last, axis=1).max()
            assert jump < 0.85, (d.state, d.timer, jump)       # 50 m/s, a wing tip in full beat
        last = pts
    assert {"intro", "takeoff", "fly", "fall", "stunned", "ground", "dying", "dead"} <= seen


def test_wings_beat_through_many_different_shapes():
    tips = [round(float(pose["wings"][0, 3, 2]), 1) for d, a, pose in fight(9.0, setup=lambda d, w: d.wake())
            if d.state == "fly"]
    assert max(tips) - min(tips) > 3.0
    assert len(set(tips)) > 20


def test_it_breathes_while_asleep_and_lies_still_when_dead():
    z = [pose["spine"][7, 3] for d, a, pose in fight(4.0)]
    assert max(z) - min(z) > 0.02

    def dead(d, w):
        d.force_stun(40.0, 40.0, w)
        d.hp, d.state, d.death_reported = 0.0, "dead", True
    pts = [points(pose) for d, a, pose in fight(4.0, setup=dead)]
    assert np.abs(pts[-1] - pts[-60]).max() < 0.02


def test_drawn_head_agrees_with_the_head_you_can_hit():
    worst = {}
    for d, a, pose in fight(60.0, setup=lambda d, w: d.wake()):
        if d.state == "fly" and d.timer > 6:
            d.take_damage(60, "bolt")
        if d.state in ("stunned", "ground", "fly", "dive") and d.timer > 0.6:
            hx, hy, hz = a.head_world(d)
            sx, sy, sz = d.head_pos()
            off = math.dist((hx, hy, hz), (sx, sy, sz))
            if d.breathing > 1.3 or d.action is not None or a.after < 0.6:
                continue                        # striking: the head is on the move
            key = "breath" if d.breathing > 0 else d.state
            worst[key] = max(worst.get(key, 0.0), off)
    assert {"stunned", "ground", "fly"} <= set(worst)
    assert max(worst.values()) < 1.5, worst


def test_bite_lunges_forward_and_tail_sweeps_sideways():
    reach = [pose["head"][0] for d, a, pose in fight(6.0, Dummy(40.0, 46.2), on_ground)]
    # the head is thrown well past where it is carried
    assert max(reach) > 4.2 and max(reach) - min(reach[60:]) > 1.0
    p = Dummy(40.0, 45.0)
    side = []
    for d, a, pose in fight(6.0, p, on_ground):
        p.x, p.y = d.x - 4.5 * math.cos(d.yaw), d.y - 4.5 * math.sin(d.yaw)      # stay behind it
        side.append(pose["spine"][0, 1])
    assert max(side) - min(side) > 5.0


def test_it_banks_into_turns_and_noses_down_in_a_dive():
    rolls, dive = [], []
    for d, a, pose in fight(30.0, setup=lambda d, w: d.wake()):
        if d.state == "fly" and d.timer > 1.5:
            rolls.append(d.roll)
        if d.state == "dive":
            dive.append(d.pitch)
    assert max(rolls) > 0.12
    assert min(dive) < -0.2
    assert max(abs(r) for r in rolls) < 0.8


def test_painted_dragon_is_where_the_camera_should_see_it():
    d = Dragon(40.0, 40.0, 0.0, arena=ARENA)
    a = DragonAnimator()
    a.update(DT, d, None)
    r = make_renderer(flat_world(), 320, 180)
    cam = Camera(40.0, 55.0, 1.7, -math.pi / 2, 0.1)
    img = paint_dragon(a, d, r, cam)
    sx, sy, depth = r.project(cam, *a.head_world(d))
    assert img.x0 <= sx < img.x0 + img.mask.shape[0] and img.y0 <= sy < img.y0 + img.mask.shape[1]
    ix, iy = int(sx) - img.x0, int(sy) - img.y0
    assert img.mask[ix, iy]
    assert img.depth[ix, iy] == pytest.approx(depth, abs=1.2)
    behind = Camera(40.0, 55.0, 1.7, math.pi / 2, 0.0)
    assert paint_dragon(a, d, r, behind) is None


def test_dragon_is_hidden_by_walls_and_stands_in_front_of_others():
    w = flat_world()
    d = Dragon(40.0, 40.0, 0.0, arena=ARENA)
    a = DragonAnimator()
    a.update(DT, d, None)
    r = make_renderer(w, 320, 180)
    cam = Camera(40.0, 55.0, 1.7, -math.pi / 2, 0.0)
    empty = r.render(cam, [], 0.0).copy()
    seen = r.render(cam, [paint_dragon(a, d, r, cam)], 0.0).copy()
    assert (empty != seen).any(axis=2).sum() > 1000
    w.set_rect(20, 48, 60, 50, 14.0, 1, 1)
    wall = r.render(cam, [], 0.0).copy()
    assert np.array_equal(wall, r.render(cam, [paint_dragon(a, d, r, cam)], 0.0))


@pytest.mark.parametrize("dist", [0.0, 1.0, 3.0, 6.0, 40.0])
def test_painting_never_fails_at_any_distance_or_angle(dist):
    d = Dragon(40.0, 40.0, 0.0, arena=ARENA)
    a = DragonAnimator()
    a.update(DT, d, None)
    r = make_renderer(flat_world(), 160, 90)
    for k in range(8):
        for pitch in (-1.2, 0.0, 1.2):
            ang = k * math.pi / 4
            cam = Camera(40 + dist * math.cos(ang), 40 + dist * math.sin(ang), 1.7, ang + math.pi, pitch)
            r.render(cam, [s for s in [paint_dragon(a, d, r, cam)] if s is not None], 0.0)


def test_the_lunging_head_stops_short_of_the_player():
    """The jaws snap in front of the player's eyes, they do not swallow the camera."""
    p = Dummy(40.0, 44.2)
    bites = 0
    for d, a, pose in fight(6.0, p, on_ground):
        if d.action is not None and d.action[0] == "bite" and d.action[1] < 0.05:
            bites += 1
            x, y, z = a.head_world(d)
            assert math.dist((x, y), (p.x, p.y)) > 1.2
    assert bites


@pytest.mark.parametrize("dist", [6.0, 14.0])
def test_its_belly_is_lighter_from_wherever_one_stands(dist):
    """The plates down its front are there from close by, too."""
    from dragonspire.dragon_art import VYRMATHAX
    r = make_renderer(flat_world(), 480, 270)
    d = Dragon(40.0, 40.0, 0.0, arena=ARENA)
    d.state, d.yaw = "ground", 0.0
    a = DragonAnimator()
    for _ in range(40):
        a.update(DT, d, None)
    picture = paint_dragon(a, d, r, Camera(40.0 + dist, 40.0, 1.7, math.pi, 0.0)).packed
    tone = tuple(round(t + (1.0 - t) * 0.3, 3) for t in r.light.tone)
    red, green, blue = VYRMATHAX.toned(tone).ball["body"][3]
    plates = (picture & 0xFFFFFF) == (red << 16 | green << 8 | blue)
    assert plates.sum() > 0.004 * (picture >= 0xFF000000).sum()
