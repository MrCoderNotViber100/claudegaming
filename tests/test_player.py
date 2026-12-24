import math

import pytest

from dragonspire.config import EYE_HEIGHT, PLAYER_RADIUS
from dragonspire.player import InputState, Player
from dragonspire.world import World

DT = 1 / 60


def run(p, w, seconds, inp=None, script=None):
    """Advance the player; ``script(t) -> InputState`` overrides ``inp``."""
    events = []
    t = 0.0
    while t < seconds:
        i = script(t) if script else (inp or InputState())
        events += p.update(DT, i, w)
        t += DT
    return events


def flat(n=48):
    return World(n, n)


def test_falls_and_lands():
    w = flat()
    p = Player(10.5, 10.5, 2.0)
    events = run(p, w, 1.5)
    assert abs(p.z) < 1e-6
    assert p.on_ground
    assert "land" in events
    assert p.health == 100


def test_steps_up_small_ledge():
    w = flat()
    w.set_rect(6, 0, 48, 48, 0.3)
    p = Player(4.5, 10.5, 0.0, yaw=0.0)
    run(p, w, 1.5, InputState(forward=1.0))
    assert p.x > 6.5
    assert abs(p.z - 0.3) < 1e-6


def test_blocked_by_tall_wall():
    w = flat()
    w.set_rect(6, 0, 7, 48, 3.0)
    p = Player(4.5, 10.5, 0.0, yaw=0.0)
    run(p, w, 2.0, InputState(forward=1.0))
    assert p.x <= 6.0 - PLAYER_RADIUS + 1e-3
    assert p.z == 0.0


def test_jump_apex_height():
    w = flat()
    p = Player(10.5, 10.5, 0.0)
    apex = 0.0
    events = []
    for k in range(90):
        events += p.update(DT, InputState(jump=(k == 0), jump_held=(k < 20)), w)
        apex = max(apex, p.z)
    assert "jump" in events
    assert 1.15 < apex < 1.45
    assert p.on_ground


def _push_and_jump(t):
    return InputState(forward=1.0, jump=(0.295 <= t < 0.295 + DT))


def test_mantle_ledge_within_reach():
    w = flat()
    w.set_rect(6, 0, 40, 48, 1.8)
    p = Player(4.6, 10.5, 0.0, yaw=0.0)
    events = run(p, w, 2.0, script=_push_and_jump)
    assert "mantle" in events or "vault" in events
    assert abs(p.z - 1.8) < 1e-3
    assert p.x > 6.0


def test_mantle_onto_rough_rock():
    """A stone a hand higher beside the ledge is no reason to let go of it."""
    w = flat()
    for y in range(48):
        w.set_rect(6, y, 8, y + 1, 1.9 + 0.3 * (y % 2))
    for y in (10.1, 10.5, 10.9, 11.5):
        p = Player(4.6, y, 0.0, yaw=0.0)
        run(p, w, 4.0, script=lambda t: InputState(forward=1.0, jump=t % 0.8 < DT, jump_held=True))
        assert p.x > 7.0, y


def test_no_mantle_onto_a_ledge_with_a_wall_on_it():
    w = flat()
    w.set_rect(6, 0, 7, 48, 1.5)
    w.set_rect(7, 0, 48, 48, 2.6)
    p = Player(4.6, 10.5, 0.0, yaw=0.0)
    run(p, w, 1.2, script=_push_and_jump)
    assert p.z < 2.0


def test_no_mantle_beyond_reach():
    w = flat()
    w.set_rect(6, 0, 9, 48, 3.6)
    p = Player(4.6, 10.5, 0.0, yaw=0.0)
    run(p, w, 2.0, script=_push_and_jump)
    assert p.z == 0.0
    assert p.x < 6.0


def test_wall_kick_extends_reach():
    w = flat()
    w.set_rect(6, 0, 40, 48, 3.6)
    p = Player(5.2, 10.5, 0.0, yaw=0.0)

    def script(t):
        return InputState(forward=1.0, jump=(t < DT / 2) or (0.245 <= t < 0.245 + DT))

    events = run(p, w, 2.5, script=script)
    assert "wallkick" in events
    assert abs(p.z - 3.6) < 1e-3


def test_wallrun_and_walljump():
    w = flat(64)
    w.set_rect(0, 10, 64, 11, 5.0)          # long wall north of the runner
    p = Player(3.5, 11.5, 0.0, yaw=0.0)     # runs east, wall on the left
    seen = {"wallrun": False, "air": 0.0}

    def script(t):
        return InputState(forward=1.0, sprint=True, jump=(0.795 <= t < 0.795 + DT))

    events = []
    t = 0.0
    while t < 2.2:
        events += p.update(DT, script(t), w)
        if p.state == "wallrun":
            seen["wallrun"] = True
        if not p.on_ground:
            seen["air"] += DT
        t += DT
    assert seen["wallrun"]
    assert seen["air"] > 1.0                 # a plain jump lasts ~0.7 s
    # now jump off the wall
    if p.state != "wallrun":
        p2 = Player(3.5, 11.5, 0.0, yaw=0.0)
        events = []
        t = 0.0
        while t < 2.0 and p2.state != "wallrun":
            events += p2.update(DT, script(t), w)
            t += DT
        p = p2
    assert p.state == "wallrun"
    ev = p.update(DT, InputState(forward=1.0, sprint=True, jump=True), w)
    assert "walljump" in ev
    assert p.vy > 2.0                         # pushed away from the wall (south)


def test_fall_damage_and_roll():
    w = flat()
    p = Player(10.5, 10.5, 8.0)
    events = run(p, w, 2.0)
    assert "land_hard" in events
    assert p.health < 100

    p2 = Player(10.5, 10.5, 8.0)
    events = []
    while not p2.on_ground or not events:
        crouch = p2.z < 1.0 and p2.vz < 0
        events += p2.update(DT, InputState(crouch=crouch, crouch_held=crouch), w)
        if p2.on_ground:
            break
    assert "roll" in events
    assert p2.health == 100


def test_stamina_drain_and_regen():
    w = flat(80)
    p = Player(5.5, 40.5, 0.0, yaw=0.0)
    run(p, w, 3.0, InputState(forward=1.0, sprint=True))
    assert p.stamina < 80
    run(p, w, 4.0, InputState())
    assert p.stamina == 100


def test_slide():
    w = flat(80)
    p = Player(5.5, 40.5, 0.0, yaw=0.0)
    run(p, w, 1.0, InputState(forward=1.0, sprint=True))
    ev = p.update(DT, InputState(forward=1.0, sprint=True, crouch=True, crouch_held=True), w)
    assert "slide" in ev
    assert p.state == "slide"
    run(p, w, 0.3, InputState(forward=1.0, crouch_held=True))
    assert p.camera().z < p.z + EYE_HEIGHT - 0.3


def test_no_tunnelling_at_high_speed():
    w = flat()
    w.set_rect(20, 0, 21, 48, 4.0)
    p = Player(18.0, 10.5, 0.0, yaw=0.0)
    p.vx = 60.0
    for _ in range(10):
        p.update(0.05, InputState(), w)
    assert p.x <= 20.0 - PLAYER_RADIUS + 1e-3


def test_corner_slide_does_not_stick():
    w = flat()
    w.set_rect(20, 0, 21, 48, 4.0)
    p = Player(18.0, 10.5, 0.0, yaw=math.radians(30))   # diagonal into the wall
    y0 = p.y
    run(p, w, 2.0, InputState(forward=1.0))
    assert p.y > y0 + 2.0                    # slid along the wall
    assert p.x <= 20.0 - PLAYER_RADIUS + 1e-3


def test_camera_follows_player():
    w = flat()
    p = Player(10.5, 10.5, 0.0)
    run(p, w, 0.5)
    cam = p.camera()
    assert abs(cam.x - 10.5) < 1e-6
    assert abs(cam.z - EYE_HEIGHT) < 0.05


def test_sprint_jumping_exhausts_stamina_like_running():
    w = flat(400)

    def hop(t):
        return InputState(forward=1.0, sprint=True, jump=True, jump_held=True)

    p = Player(10.5, 200.5, 0.0, yaw=0.0)
    lowest = 100.0
    exhausted_at = None
    t = 0.0
    while t < 14.0:
        p.update(DT, hop(t), w)
        t += DT
        lowest = min(lowest, p.stamina)
        if p.exhausted and exhausted_at is None:
            exhausted_at = t
    assert exhausted_at is not None and exhausted_at < 11.5     # no slower than plain running

    # once winded, hopping must not keep sprint speed alive
    p = Player(10.5, 200.5, 0.0, yaw=0.0)
    p.stamina, p.exhausted, p.vx = 0.0, True, 6.8
    run(p, w, 3.0, script=lambda t: InputState(forward=1.0, sprint=True, jump=True))
    assert p.speed < 4.2


def test_stamina_does_not_refill_in_mid_air():
    w = flat()
    p = Player(10.5, 10.5, 60.0)
    p.stamina = 40.0
    p.stamina_delay = 0.0
    run(p, w, 1.0)
    assert not p.on_ground
    assert p.stamina == 40.0


def test_standing_still_refills_stamina():
    w = flat()
    p = Player(10.5, 10.5, 0.0)
    p.stamina = 40.0
    run(p, w, 1.5)
    assert p.stamina > 60.0


@pytest.mark.parametrize("fps", [20, 30, 60, 144, 400])
def test_jumps_are_the_same_at_every_frame_rate(fps):
    world = World(40, 40)
    p = Player(20.0, 20.0, 0.0, 0.0)
    top, landed = 0.0, None
    for i in range(int(1.5 * fps)):
        p.update(1 / fps, InputState(jump=i == 0), world)
        top = max(top, p.z)
        if i > 1 and landed is None and p.on_ground:
            landed = i / fps
    assert top == pytest.approx(1.383, abs=0.03)
    assert landed == pytest.approx(0.709, abs=0.06)
