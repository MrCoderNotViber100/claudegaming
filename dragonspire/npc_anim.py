"""How people move: a small 3D skeleton and one pure pose function per action.

A pose is a handful of joint angles for a moment ``t`` in 0..1 of an action's cycle.
``skeleton`` turns it into joint positions (forward, right, up) in drawing units, of
which a person is 80 high; the lowest foot always stands on the ground.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace
from typing import Callable

TAU = 2 * math.pi
H_U = 80                       # height of a person in drawing units


@dataclass(frozen=True)
class Arm:
    pitch: float = 0.0         # upper arm: 0 hangs down, pi/2 forward, pi straight up
    out: float = 0.08          # upper arm: away from the body
    bend: float = 0.2          # elbow, turns the forearm on toward forward and up
    turn: float = 0.0          # forearm: outward (+) or across the chest (-)


@dataclass(frozen=True)
class Leg:
    pitch: float = 0.0
    knee: float = 0.0
    out: float = 0.03


@dataclass(frozen=True)
class Pose:
    left: Arm = Arm()
    right: Arm = Arm()
    leg_l: Leg = Leg()
    leg_r: Leg = Leg()
    lean: float = 0.0          # torso forward
    tilt: float = 0.0          # torso to the right
    twist: float = 0.0         # right shoulder forward
    nod: float = 0.0           # head forward
    air: float = 0.0           # feet off the ground
    tool: tuple = (0.3, 0.0)   # (pitch, out) of what the right hand holds
    grip: float | None = None  # where along the tool the left hand holds on
    mouth: float = 0.0         # 0 shut .. 1 wide open
    bare: float = 1.0          # how much of the sword is out of the dragon


@dataclass(frozen=True)
class Action:
    pose: Callable[[float], Pose]
    frames: int = 8
    rate: float = 0.5          # cycles per second (gaits follow the ground covered instead)
    tool: str | None = None    # what the action needs in hand
    hold: bool = False         # may keep the person's own staff, mug, basket ... in hand
    loop: bool = True
    stride: float = 0.0        # gaits: cycle length in body heights


def keys(t: float, *frames) -> float:
    """Smoothly interpolate (time, value) keyframes round a cycle."""
    t %= 1.0
    frames = list(frames) + [(frames[0][0] + 1.0, frames[0][1])]
    if t < frames[0][0]:
        t += 1.0
    for (t0, v0), (t1, v1) in zip(frames, frames[1:]):
        if t0 <= t <= t1:
            k = (t - t0) / max(1e-6, t1 - t0)
            return v0 + (v1 - v0) * k * k * (3 - 2 * k)
    return frames[-1][1]


def once(t: float, *frames) -> float:
    """Like ``keys`` for an action that ends instead of repeating."""
    return frames[-1][1] if t >= frames[-1][0] else keys(t, *frames)


def wave(t: float, n: float = 1.0, shift: float = 0.0) -> float:
    return math.sin(TAU * (t * n + shift))


# --------------------------------------------------------------------- gaits
def _gait(t, amp=0.46, arm=0.42, knee=0.75, lean=0.05, bend=0.25, air=0.0, mouth=0.0):
    s, c = math.sin(TAU * t), math.cos(TAU * t)
    return Pose(left=Arm(arm * s, 0.08, bend), right=Arm(-arm * s, 0.08, bend),
                leg_l=Leg(-amp * s, 0.08 + knee * max(0.0, -c)), leg_r=Leg(amp * s, 0.08 + knee * max(0.0, c)),
                lean=lean, twist=0.1 * s, air=air * abs(c), nod=0.02 * math.cos(2 * TAU * t), mouth=mouth)


def _carry(t):
    return replace(_gait(t, amp=0.4, lean=0.2), right=Arm(2.1 + 0.03 * wave(t, 2), 0.25, 1.1, -0.1), nod=0.12)


def _cradle(t):
    """Something heavy and precious, in both arms."""
    arm = 0.62 + 0.03 * wave(t, 2)
    return replace(_gait(t, amp=0.34, lean=-0.03), left=Arm(arm, 0.12, 1.0, -0.42), right=Arm(arm, 0.12, 1.0, -0.42), nod=0.14)


def _hold_egg(t):
    s = 0.02 * wave(t)
    return Pose(left=Arm(0.62 + s, 0.12, 1.0, -0.42), right=Arm(0.62 + s, 0.12, 1.0, -0.42), lean=-0.02, nod=0.2 + s, **STANCE)


def _set_down(t):
    """Down on one knee with it, and slowly out of the arms."""
    k = once(t, (0, 0.0), (0.55, 1.0))
    low = Arm(0.62 + 0.25 * k, 0.12, 1.0 - 0.75 * k, -0.42 + 0.12 * k)
    return Pose(left=low, right=low, lean=0.62 * k, nod=0.2 + 0.2 * k, leg_l=Leg(1.3 * k, 1.5 * k, 0.08), leg_r=Leg(0.1 * k, 1.35 * k, 0.08))


def _fetch(t):
    p = _gait(t, amp=0.4)
    return replace(p, right=Arm(0.06 * wave(t), 0.16, 0.05, 0.12), left=Arm(0.1, 0.55, 0.2, 0.5), tilt=-0.07)


def _flee(t):
    p = _gait(t, amp=0.66, knee=1.6, lean=0.2, air=3.0, mouth=1.0)
    return replace(p, left=Arm(2.5 + 0.35 * wave(t), 0.35, 0.5, 0.2), right=Arm(2.5 - 0.35 * wave(t), 0.35, 0.5, 0.2))


def _dance(t):
    a, b = 0.5 + 0.5 * wave(t), 0.5 - 0.5 * wave(t)
    return Pose(left=Arm(0.4 + 2.2 * a, 0.5, 0.5, 0.3), right=Arm(0.4 + 2.2 * b, 0.5, 0.5, 0.3),
                leg_l=Leg(0.75 * a, 1.0 * a), leg_r=Leg(0.75 * b, 1.0 * b), tilt=0.1 * wave(t),
                air=4.0 * abs(wave(t)), mouth=0.7)


# ------------------------------------------------------------------ standing
STANCE = dict(leg_l=Leg(0.0, 0.0, 0.05), leg_r=Leg(0.0, 0.0, 0.05))
STRIDE = dict(leg_l=Leg(0.36, 0.22, 0.05), leg_r=Leg(-0.24, 0.12, 0.05))


def _idle(t):
    s = wave(t)
    return Pose(left=Arm(0.05 + 0.05 * s, 0.1, 0.24), right=Arm(0.05 - 0.05 * s, 0.1, 0.24), lean=0.012 * s,
                tilt=0.035 * s, nod=0.04 * wave(t, 1, 0.2), **STANCE)


def _talk(t):
    return Pose(left=Arm(0.15, 0.12, 0.9 + 0.15 * wave(t), -0.2),
                right=Arm(0.45 + 0.2 * wave(t), 0.25, 1.2 + 0.4 * wave(t, 2), 0.25 + 0.35 * wave(t, 1, 0.3)),
                nod=0.07 * wave(t, 2), tilt=0.03 * wave(t), mouth=max(0.0, wave(t, 3)) * 0.8, **STANCE)


def _wave(t):
    return Pose(right=Arm(0.35, 1.2, math.pi - 0.35, 0.12 + 0.5 * wave(t)), left=Arm(0.05, 0.1, 0.25),
                tilt=-0.05, mouth=0.4, **STANCE)


def _cheer(t):
    s = abs(wave(t, 0.5))
    k = wave(t, 1, 0.25)
    return Pose(left=Arm(2.75 + 0.2 * k, 0.35, 0.25, 0.3), right=Arm(2.75 - 0.2 * k, 0.35, 0.25, 0.3), air=6.0 * s,
                leg_l=Leg(0.1, 0.25 * s), leg_r=Leg(0.0, 0.35 * s), nod=-0.12, mouth=1.0)


def _clap(t):
    c = 0.5 + 0.5 * wave(t, 1, 0.25)
    return Pose(left=Arm(0.65, 0.2, 1.0, -0.62 + 0.42 * c), right=Arm(0.65, 0.2, 1.0, -0.62 + 0.42 * c),
                nod=0.05 * c, mouth=0.5, **STANCE)


def _point(t):
    return Pose(right=Arm(1.75 + 0.1 * wave(t), 0.1 + 0.05 * wave(t), 0.08), left=Arm(-0.1, 0.2, 0.5 + 0.2 * wave(t)), lean=0.1, nod=-0.12,
                mouth=0.8, **STRIDE)


def _gaze(t):
    """Shading the eyes to look up at something in the sky."""
    return Pose(right=Arm(1.5, 0.75, 1.75, -0.75), left=Arm(0.0, 0.15, 0.2), nod=-0.2 + 0.03 * wave(t),
                tilt=0.03 * wave(t), mouth=0.35, **STANCE)


def _pray(t):
    s = wave(t)
    return Pose(left=Arm(0.4, 0.05, 1.7, -0.55), right=Arm(0.4, 0.05, 1.7, -0.55), nod=0.34 + 0.05 * s,
                lean=0.06 + 0.03 * s, tilt=0.035 * s, **STANCE)


def _bow(t):
    k = 0.5 - 0.5 * math.cos(TAU * t)
    return Pose(left=Arm(-0.2 * k, 0.2, 0.3), right=Arm(0.5 * k + 0.1, 0.1, 0.3 + 1.4 * k, -0.5 * k), lean=0.75 * k,
                nod=0.3 * k, **STANCE)


def _cower(t):
    s = 0.045 * wave(t)
    return Pose(left=Arm(2.35 + s, 0.2, 1.15, -0.45), right=Arm(2.35 - s, 0.2, 1.15, -0.45), lean=0.62 + s, nod=0.45,
                leg_l=Leg(1.35, 2.0, 0.08), leg_r=Leg(1.1, 2.1, 0.08), mouth=0.5)


def _sit(t):
    s = wave(t)
    return Pose(left=Arm(0.45, 0.12, 0.8 + 0.06 * s, -0.25), right=Arm(0.45, 0.12, 0.8 - 0.06 * s, -0.25),
                leg_l=Leg(1.5, 1.5, 0.1), leg_r=Leg(1.42, 1.3 + 0.05 * s, 0.1), lean=0.06 + 0.03 * s,
                nod=0.1 + 0.06 * wave(t, 2))


# ---------------------------------------------------------------------- work
def _hoe(t):
    return Pose(right=Arm(keys(t, (0, 1.0), (0.32, 1.95), (0.5, 0.75), (0.8, 0.4)), 0.1,
                          keys(t, (0, 0.7), (0.32, 0.8), (0.5, 0.25), (0.8, 0.8)), -0.2),
                left=Arm(0.8, 0.1, 0.4), grip=15.0, tool=(keys(t, (0, 1.4), (0.32, 2.5), (0.5, 0.95), (0.8, 0.7)), 0.0),
                lean=keys(t, (0, 0.28), (0.32, 0.08), (0.5, 0.52), (0.8, 0.42)), nod=0.2, **STRIDE)


def _scythe(t):
    k = keys(t, (0, 1.0), (0.45, -1.0), (0.6, -0.9))                # out to the right, then across
    return Pose(right=Arm(0.45, 0.1 + 0.3 * k, 0.4, 0.35 * k), left=Arm(0.8, 0.2, 0.4), grip=17.0,
                tool=(0.72, 0.62 * k), twist=-0.45 * k, lean=0.36, tilt=0.06 * k, nod=0.15,
                leg_l=Leg(0.2, 0.2, 0.16), leg_r=Leg(-0.05, 0.15, 0.16))


def _rake(t):
    k = keys(t, (0, 1.0), (0.55, -1.0), (0.75, -0.8))
    return Pose(right=Arm(0.45 + 0.4 * k, 0.1, 0.75 - 0.35 * k, -0.15), left=Arm(0.9, 0.1, 0.4), grip=16.0,
                tool=(0.8 + 0.14 * k, 0.0), lean=0.28 + 0.14 * k, nod=0.15, **STRIDE)


def _fork(t):
    k = keys(t, (0, 0.0), (0.2, 0.0), (0.55, 1.0), (0.72, 1.0))     # dig in, lift, toss
    return Pose(right=Arm(0.45 + 1.1 * k, 0.1, 0.7, -0.2), left=Arm(0.9, 0.1, 0.4), grip=17.0,
                tool=(0.8 + 1.5 * k, 0.15 * k), lean=0.48 - 0.42 * k, twist=0.2 * k, nod=0.2 - 0.25 * k, **STRIDE)


def _sow(t):
    k = keys(t, (0, 0.0), (0.25, 0.0), (0.5, 1.0), (0.7, 0.8))
    return Pose(left=Arm(0.2, 0.1, 1.35, -0.3), right=Arm(0.45 + 0.75 * k, 0.1 + 0.7 * k, 1.15 - 1.0 * k, -0.7 + 1.5 * k),
                twist=0.15 - 0.3 * k, nod=0.12, leg_l=Leg(0.22 * k, 0.1), leg_r=Leg(-0.18 * k, 0.05))


def _pick(t):
    """Bent over a row of plants, hands taking turns."""
    a, b = 0.5 + 0.5 * wave(t), 0.5 - 0.5 * wave(t)
    return Pose(left=Arm(0.45 + 0.5 * a, 0.1, 0.1 + 0.9 * b, -0.25), right=Arm(0.45 + 0.5 * b, 0.1, 0.1 + 0.9 * a, -0.25),
                lean=1.12 + 0.05 * wave(t, 2), nod=0.2, leg_l=Leg(0.42, 0.6, 0.12), leg_r=Leg(0.2, 0.55, 0.12))


def _reach(t):
    """Picking apples: one arm up in the branches, then down to the basket."""
    k = keys(t, (0, 0.0), (0.4, 1.0), (0.62, 1.0))
    return Pose(left=Arm(0.2, 0.15, 1.35, -0.2), right=Arm(0.5 + 2.2 * k, 0.15, 1.0 - 0.8 * k, -0.5 + 0.55 * k),
                nod=0.1 - 0.35 * k, tilt=-0.05 * k, leg_l=Leg(0.0, 0.0, 0.06), leg_r=Leg(-0.12 * k, 0.25 * k, 0.06))


def _hammer(t):
    k = keys(t, (0, 0.0), (0.45, 1.0), (0.62, 0.0), (0.72, 0.12))
    return Pose(right=Arm(0.75 + 1.25 * k, 0.15, 0.6 + 0.85 * k, -0.1), left=Arm(0.75, 0.1, 0.55, -0.3),
                tool=(1.75 + 1.25 * k, 0.0), lean=0.28 - 0.14 * k, nod=0.25, **STRIDE)


def _saw(t):
    k = wave(t)
    return Pose(right=Arm(0.45 + 0.4 * k, 0.15, 0.8 - 0.5 * k, -0.1), left=Arm(0.95, 0.15, 0.2, -0.1),
                tool=(1.05, 0.0), lean=0.46 + 0.05 * k, twist=0.16 * k, nod=0.2, **STRIDE)


def _sweep(t):
    k = wave(t)
    return Pose(right=Arm(0.75, 0.1 + 0.2 * k, 0.95, -0.3 + 0.2 * k), left=Arm(0.6, 0.1, 0.4), grip=17.0,
                tool=(0.45, 0.42 * k), twist=-0.2 * k, lean=0.16, nod=0.22, **STANCE)


def _strum(t):
    return Pose(left=Arm(0.5, 0.55, 1.15, 0.3 + 0.06 * wave(t)), right=Arm(0.15, 0.3, 1.15 + 0.22 * wave(t, 3), -0.65),
                tilt=0.07 * wave(t), nod=0.08 * wave(t, 2), mouth=max(0.0, wave(t, 2)) * 0.6,
                leg_l=Leg(0.12, 0.2 * max(0.0, wave(t, 2)), 0.05), leg_r=Leg(0.0, 0.0, 0.05))


def _read(t):
    k = keys(t, (0, 0.0), (0.72, 0.0), (0.84, 1.0))                 # turns a page now and then
    return Pose(left=Arm(0.4, 0.05, 1.25, -0.5), right=Arm(0.4, 0.05 + 0.1 * k, 1.25 + 0.2 * k, -0.5 + 0.45 * k),
                nod=0.24 + 0.05 * wave(t, 2), **STANCE)


def _drink(t):
    k = keys(t, (0, 0.0), (0.35, 0.0), (0.55, 1.0), (0.75, 1.0))
    return Pose(right=Arm(0.3 + 0.75 * k, 0.12 + 0.2 * k, 1.25 + 0.85 * k, -0.1 - 0.5 * k), left=Arm(0.05, 0.15, 0.3),
                nod=0.03 - 0.22 * k, **STANCE)


def _stir(t):
    return Pose(right=Arm(0.6 + 0.1 * wave(t), 0.15, 0.85, -0.25 + 0.28 * wave(t, 1, 0.25)), left=Arm(0.1, 0.45, 1.3, -0.6),
                tool=(0.35 + 0.15 * wave(t), 0.25 * wave(t, 1, 0.25)), lean=0.14, nod=0.2, **STANCE)


def _knead(t):
    k = wave(t)
    return Pose(right=Arm(0.65 + 0.2 * k, 0.1, 0.45 - 0.2 * k, -0.15), left=Arm(0.65 - 0.2 * k, 0.1, 0.45 + 0.2 * k, -0.15),
                lean=0.24 + 0.04 * wave(t, 2), nod=0.2, **STANCE)


def _fish(t):
    k = keys(t, (0, 0.0), (0.7, 0.0), (0.78, 1.0), (0.86, 0.0))     # a bite!
    return Pose(right=Arm(0.65 + 0.3 * k, 0.1, 0.75, -0.2), left=Arm(0.5, 0.1, 0.8), grip=-7.0,
                tool=(1.95 + 0.3 * k + 0.03 * wave(t), 0.0), nod=0.15, lean=0.03 - 0.1 * k, **STANCE)


def _guard(t):
    s = wave(t)
    return Pose(left=Arm(0.05, 0.4, 1.0, -0.75), right=Arm(0.05, 0.12, 0.3), tilt=0.03 * s, lean=0.025 * s, nod=0.05 * wave(t, 2),
                leg_l=Leg(0.0, 0.0, 0.1), leg_r=Leg(0.0, 0.0, 0.1))


# ---------------------------------------------------------------- the ending
def _draw_sword(t):
    """Both hands on the hilt: strain, and out it comes (plays once)."""
    shake = 0.03 * wave(t, 14) if 0.2 < t < 0.66 else 0.0
    k = once(t, (0.0, 0.0), (0.2, 0.06), (0.66, 0.2), (0.9, 1.0), (1.0, 1.0))
    crouch = once(t, (0.0, 0.0), (0.2, 1.0), (0.66, 0.85), (0.9, 0.0), (1.0, 0.0))
    return Pose(right=Arm(0.55 + 1.25 * k + shake, 0.1, 0.55 + 0.5 * k, -0.42), left=Arm(0.6, 0.1, 0.6, -0.4), grip=-4.5,
                tool=(0.12 - 0.1 * k, 0.0), lean=0.4 - 0.45 * k + 0.12 * crouch + shake, nod=0.25 - 0.3 * k,
                leg_l=Leg(0.4 * crouch + 0.1, 0.65 * crouch + 0.05, 0.12), leg_r=Leg(-0.1, 0.4 * crouch, 0.12),
                mouth=0.7 * crouch, bare=0.12 + 0.88 * k)


def _raise_sword(t):
    """From the pulled-out sword to a sword held high (plays once)."""
    k = once(t, (0.0, 0.0), (0.6, 1.0), (1.0, 1.0))
    return Pose(right=Arm(1.8 + 1.15 * k, 0.1 + 0.12 * k, 1.05 - 0.95 * k, -0.42 + 0.5 * k),
                left=Arm(0.6 - 0.5 * k, 0.1 + 0.4 * k, 0.6 + 0.7 * k, -0.4 - 0.3 * k),
                tool=(0.02 + 3.1 * k, 0.0), lean=-0.05 - 0.05 * k, nod=-0.05 - 0.12 * k, mouth=0.6 * k,
                leg_l=Leg(0.1, 0.05, 0.12), leg_r=Leg(-0.1, 0.0, 0.12))


def _hero(t):
    """Standing with the sword held high."""
    p = _raise_sword(1.0)
    return replace(p, right=replace(p.right, pitch=p.right.pitch + 0.06 * wave(t)), tilt=0.03 * wave(t))


ACTIONS: dict[str, Action] = {
    "idle": Action(_idle, 8, 0.3, hold=True),
    "walk": Action(_gait, 8, hold=True, stride=0.74),
    "run": Action(lambda t: _gait(t, 0.64, 0.8, 1.4, 0.16, 1.3, 3.0), 8, stride=1.15),
    "flee": Action(_flee, 8, stride=1.15),
    "carry": Action(_carry, 8, tool="sack", stride=0.66),
    "fetch": Action(_fetch, 8, tool="bucket", stride=0.66),
    "cradle": Action(_cradle, 8, tool="egg", stride=0.6),
    "hold_egg": Action(_hold_egg, 6, 0.3, tool="egg"),
    "set_down": Action(_set_down, 20, 0.35, tool="egg", loop=False),
    "dance": Action(_dance, 10, stride=0.95),
    "talk": Action(_talk, 12, 0.45, hold=True),
    "wave": Action(_wave, 8, 1.3, hold=True),
    "cheer": Action(_cheer, 10, 1.2),
    "clap": Action(_clap, 6, 2.2),
    "point": Action(_point, 4, 0.8),
    "gaze": Action(_gaze, 4, 0.4),
    "pray": Action(_pray, 6, 0.2),
    "bow": Action(_bow, 12, 0.3),
    "cower": Action(_cower, 6, 2.6),
    "sit": Action(_sit, 8, 0.3),
    "hoe": Action(_hoe, 14, 0.5, tool="hoe"),
    "scythe": Action(_scythe, 14, 0.45, tool="scythe"),
    "rake": Action(_rake, 10, 0.5, tool="rake"),
    "fork": Action(_fork, 14, 0.42, tool="fork"),
    "sow": Action(_sow, 12, 0.5, tool="seedbag"),
    "pick": Action(_pick, 8, 0.6),
    "reach": Action(_reach, 12, 0.35, tool="basket_l"),
    "hammer": Action(_hammer, 12, 1.0, tool="hammer"),
    "saw": Action(_saw, 8, 1.0, tool="saw"),
    "sweep": Action(_sweep, 10, 0.7, tool="broom"),
    "strum": Action(_strum, 12, 0.6, tool="lute"),
    "read": Action(_read, 12, 0.18, tool="book"),
    "drink": Action(_drink, 12, 0.22, tool="mug"),
    "stir": Action(_stir, 10, 0.6, tool="ladle"),
    "knead": Action(_knead, 8, 0.9),
    "fish": Action(_fish, 24, 0.14, tool="rod"),
    "guard": Action(_guard, 8, 0.16, hold=True),
    "draw_sword": Action(_draw_sword, 40, 0.25, tool="dragonbane", loop=False),
    "raise_sword": Action(_raise_sword, 16, 0.7, tool="dragonbane", loop=False),
    "hero": Action(_hero, 6, 0.3, tool="dragonbane"),
}


# ------------------------------------------------------------------ skeleton
def layout(st: dict) -> tuple:
    """Head height, then the y of head top, chin, shoulders and hips (0 = top of a standing person)."""
    hh = st.get("head", 12.0)
    head_top = 2.0
    chin = head_top + hh
    shoulder = chin + 2.0
    return hh, head_top, chin, shoulder, shoulder + (H_U - shoulder) * 0.45


def _dir(pitch, out, side=1.0):
    return math.sin(pitch) * math.cos(out), side * math.sin(out), -math.cos(pitch) * math.cos(out)


def _add(p, d, n):
    return p[0] + d[0] * n, p[1] + d[1] * n, p[2] + d[2] * n


def _reach_for(shoulder, target, a, b, side):
    """Elbow and hand of a two-bone arm that reaches for ``target`` (elbow down and out)."""
    v = tuple(t - s for t, s in zip(target, shoulder))
    n = math.sqrt(sum(c * c for c in v)) or 1e-6
    d = min(max(n, abs(a - b) + 0.5), (a + b) * 0.995)
    u = tuple(c / n for c in v)
    along = (a * a - b * b + d * d) / (2 * d)
    off = math.sqrt(max(0.0, a * a - along * along))
    pole = (-0.25, side * 0.55, -0.8)
    k = sum(p * c for p, c in zip(pole, u))
    q = tuple(p - k * c for p, c in zip(pole, u))
    m = math.sqrt(sum(c * c for c in q)) or 1e-6
    elbow = tuple(s + c * along + e / m * off for s, c, e in zip(shoulder, u, q))
    return elbow, tuple(s + c * d for s, c in zip(shoulder, u))


def skeleton(st: dict, pose: Pose) -> dict:
    """Joint positions as (forward, right, up) in drawing units."""
    hh, _, chin, sh, hip_y = layout(st)
    build = st.get("build", 1.0)
    leg = (H_U - hip_y) / 2
    torso = hip_y - sh
    arm = torso - 3.2
    half = 7.2 * build + 0.9
    legs = {}
    low = 0.0
    for name, lg, side in (("l", pose.leg_l, -1), ("r", pose.leg_r, 1)):
        top = (0.0, side * 2.4 * min(build, 1.2), 0.0)
        knee = _add(top, _dir(lg.pitch, lg.out, side), leg)
        foot = _add(knee, _dir(lg.pitch - lg.knee, lg.out, side), leg)
        legs[name] = (top, knee, foot)
        low = min(low, foot[2])
    lift = pose.air - low
    out = {"hip": (0.0, 0.0, lift)}
    for name, pts in legs.items():
        for joint, p in zip(("hip", "knee", "foot"), pts):
            out[f"{joint}_{name}"] = (p[0], p[1], p[2] + lift)
    up = (math.sin(pose.lean) * math.cos(pose.tilt), math.sin(pose.tilt), math.cos(pose.lean) * math.cos(pose.tilt))
    neck = _add(out["hip"], up, torso)
    out["neck"] = neck
    hl = pose.lean * 0.6 + pose.nod * 0.8
    out["head"] = _add(neck, (math.sin(hl), math.sin(pose.tilt * 0.6), math.cos(hl)), 2.0 + hh / 2)
    for name, a, side in (("l", pose.left, -1), ("r", pose.right, 1)):
        s = (neck[0] + half * math.sin(pose.twist) * side - up[0] * 2.2, neck[1] + half * math.cos(pose.twist) * side,
             neck[2] - up[2] * 2.2)
        elbow = _add(s, _dir(a.pitch, a.out, side), arm * 0.51)
        hand = _add(elbow, _dir(a.pitch + a.bend, a.turn, side), arm * 0.49)
        out[f"shoulder_{name}"], out[f"elbow_{name}"], out[f"hand_{name}"] = s, elbow, hand
    out["tool"] = _dir(*pose.tool)
    if pose.grip is not None:
        target = _add(out["hand_r"], out["tool"], pose.grip)
        out["elbow_l"], out["hand_l"] = _reach_for(out["shoulder_l"], target, arm * 0.51, arm * 0.49, -1)
    return out
