"""How Vyrmathax moves: key poses blended together, with procedural motion on top.

Pure numbers, no drawing.  A pose is a dict of arrays in the dragon's body frame
(x forward, y to its right, z up, metres, origin between its feet):

``spine``  (14, 4)     x, y, z, radius from the tail tip (0) over hip (6) and shoulders (9) to the neck
``head``   (5,)        x, y, z, pitch, yaw
``legs``   (4, 4, 3)   front right, front left, hind right, hind left: hip, knee, ankle, foot
``wings``  (2, 7, 3)   right, left: shoulder, elbow, wrist, three finger tips, root of the membrane
``face``   (3,)        jaw opening, eyes open, how far it lies over: on its right side, or (negative) on its left

:class:`DragonAnimator` watches the :class:`~dragonspire.dragon.Dragon` and works out the
pose for every frame, so nothing ever snaps from one picture to the next.
"""

from __future__ import annotations

import math

import numpy as np

HIP, SHOULDER = 6, 9
RADII = [0.10, 0.17, 0.25, 0.34, 0.48, 0.70, 0.98, 1.14, 1.20, 1.0, 0.76, 0.62, 0.53, 0.48]
PIVOT_Z = 2.2            # pitch and roll turn the body about this height


def tilt(x, y, z, pitch: float, roll: float):
    """Turn body-frame coordinates by the flight attitude (nose up, right wing down)."""
    z = z - PIVOT_Z
    cr, sr = math.cos(roll), math.sin(roll)
    y, z = y * cr + z * sr, z * cr - y * sr
    cp, sp = math.cos(pitch), math.sin(pitch)
    return x * cp - z * sp, y, x * sp + z * cp + PIVOT_Z


# ------------------------------------------------------------------ key poses
def _key(spine, head, front, hind, wing, jaw=0.0, eyes=1.0, wing_left=None, lean=0.0, legs=None):
    sp = [(p[0], p[1], p[2], r) if len(p) == 3 else (p[0], 0.0, p[1], r) for p, r in zip(spine, RADII, strict=True)]

    def pair(chain):
        return [chain, [(x, -y, z) for x, y, z in chain]]
    left = [(x, -y, z) for x, y, z in (wing_left or wing)]
    return {"spine": np.array(sp, float), "head": np.array(head, float),
            "legs": np.array(legs or pair(front) + pair(hind), float), "wings": np.array([wing, left], float),
            "face": np.array([jaw, eyes, lean], float)}


FRONT = [(0.75, 0.75, 2.0), (0.45, 1.0, 1.2), (0.85, 1.0, 0.55), (1.05, 1.0, 0.16)]
HIND = [(-1.5, 0.85, 1.95), (-0.85, 1.15, 1.2), (-1.65, 1.1, 0.62), (-1.3, 1.1, 0.16)]
FRONT_FLY = [(0.75, 0.75, 1.85), (0.2, 0.95, 1.4), (0.6, 0.9, 1.05), (0.2, 0.9, 0.9)]
HIND_FLY = [(-1.5, 0.85, 1.85), (-1.7, 1.0, 1.25), (-2.5, 0.95, 1.35), (-2.9, 0.9, 1.15)]
FRONT_LIE = [(0.75, 0.85, 1.0), (0.9, 1.5, 0.75), (1.45, 1.55, 0.3), (1.8, 1.6, 0.15)]
HIND_LIE = [(-1.5, 0.95, 1.0), (-0.9, 1.6, 0.8), (-1.6, 1.8, 0.35), (-1.2, 1.9, 0.15)]

WING_FOLD = [(0.4, 0.9, 3.0), (-0.7, 1.6, 4.2), (0.3, 1.75, 4.9), (-3.7, 1.55, 3.9), (-3.9, 1.4, 3.1),
             (-3.3, 1.25, 2.5), (-1.8, 1.0, 2.5)]
WING_SPREAD = [(0.4, 0.9, 3.0), (-0.3, 2.8, 4.8), (0.2, 5.0, 6.2), (-1.9, 7.0, 5.6), (-3.1, 5.6, 4.1),
               (-3.3, 3.4, 2.9), (-1.8, 1.0, 2.5)]
WING_LIE = [(0.3, 0.9, 1.8), (-0.6, 2.1, 2.7), (0.1, 3.4, 1.9), (-2.8, 4.6, 0.35), (-3.7, 3.5, 0.3),
            (-3.3, 2.2, 0.5), (-1.8, 1.0, 1.4)]
WING_DEAD = [(0.3, 0.9, 1.6), (-0.3, 3.0, 1.0), (0.2, 5.0, 0.4), (-1.6, 7.0, 0.15), (-3.1, 6.0, 0.12),
             (-3.6, 4.2, 0.14), (-1.8, 1.0, 1.1)]
WING_SLEEP = [(0.3, 0.9, 1.7), (-0.6, 1.8, 2.4), (0.5, 2.1, 2.1), (-3.2, 2.3, 0.9), (-3.4, 1.9, 0.6),
              (-3.0, 1.6, 0.6), (-1.7, 1.0, 1.3)]
WING_TUCK = [(0.3, 0.9, 2.8), (-0.2, 2.7, 3.2), (-1.0, 4.1, 3.0), (-4.4, 4.3, 2.8), (-4.3, 3.0, 2.6),
             (-3.7, 1.9, 2.5), (-1.9, 1.0, 2.4)]
WING_FLAIL = [(0.3, 0.9, 2.9), (-0.2, 2.6, 4.4), (-0.6, 3.9, 6.2), (-2.4, 4.7, 7.7), (-3.2, 3.9, 6.4),
              (-3.2, 2.7, 4.6), (-1.9, 1.0, 2.4)]

TAIL = [(-7.2, 0.45), (-6.3, 0.5), (-5.4, 0.62), (-4.5, 0.85), (-3.5, 1.25), (-2.5, 1.7)]
TORSO = [(-1.4, 2.08), (-0.5, 2.25), (0.4, 2.35), (1.2, 2.6)]
TAIL_LIE = [(-7.0, 0.14), (-6.1, 0.2), (-5.2, 0.28), (-4.3, 0.4), (-3.3, 0.6), (-2.4, 0.9)]
TORSO_LIE = [(-1.4, 1.2), (-0.5, 1.32), (0.4, 1.32), (1.2, 1.22)]

KEYS = {
    "stand": _key(TAIL + TORSO + [(1.75, 3.1), (2.15, 3.6), (2.5, 4.05), (2.9, 4.32)],
                  (3.3, 0, 4.42, 0.0, 0), FRONT, HIND, WING_FOLD),
    "crouch": _key(TAIL + [(-1.4, 1.65), (-0.5, 1.75), (0.4, 1.8), (1.2, 1.95), (1.8, 2.35), (2.25, 2.7),
                           (2.65, 3.0), (3.05, 3.2)],
                   (3.45, 0, 3.3, 0.2, 0),
                   [(0.75, 0.75, 1.5), (0.2, 1.1, 1.0), (0.85, 1.05, 0.45), (1.05, 1.0, 0.16)],
                   [(-1.5, 0.85, 1.55), (-0.6, 1.25, 1.0), (-1.7, 1.15, 0.45), (-1.3, 1.1, 0.16)], WING_SPREAD),
    "roar": _key([(x, z + 0.1) for x, z in TAIL] + [(-1.4, 2.0), (-0.5, 2.3), (0.4, 2.6), (1.15, 3.0), (1.6, 3.65),
                                                  (1.95, 4.3), (2.3, 4.85), (2.65, 5.2)],
                 (3.05, 0, 5.45, 0.5, 0), FRONT, HIND, WING_SPREAD, jaw=0.62),
    "rear": _key(TAIL + [(-1.4, 2.02), (-0.5, 2.25), (0.4, 2.45), (1.1, 2.8), (1.3, 3.45), (1.35, 4.05),
                         (1.65, 4.5), (2.1, 4.65)],
                 (2.55, 0, 4.6, -0.2, 0), FRONT, HIND,
                 [(0.4, 0.9, 3.0), (-0.5, 2.0, 4.6), (0.3, 2.9, 5.5), (-3.2, 3.3, 4.4), (-3.7, 2.7, 3.4),
                  (-3.3, 1.9, 2.6), (-1.8, 1.0, 2.5)], jaw=0.3),
    "bite": _key([(x, z + 0.25) for x, z in TAIL] + [(-1.4, 2.15), (-0.5, 2.2), (0.4, 2.15), (1.4, 2.2), (2.2, 2.35),
                                                   (2.95, 2.45), (3.6, 2.4), (4.15, 2.2)],
                 (4.6, 0, 2.05, -0.3, 0), FRONT, HIND, WING_FOLD, jaw=0.06),
    "breath": _key(TAIL + TORSO + [(1.9, 2.85), (2.5, 3.02), (3.05, 2.98), (3.5, 2.85)],
                   (3.92, 0, 2.72, -0.25, 0), FRONT, HIND,
                   [(0.4, 0.9, 3.0), (-0.6, 1.9, 4.5), (0.2, 2.6, 5.3), (-3.3, 3.0, 4.3), (-3.7, 2.4, 3.3),
                    (-3.3, 1.7, 2.6), (-1.8, 1.0, 2.5)], jaw=0.55),
    # for the stage: bent over something on the ground, and eye to eye with somebody as tall as a man
    "mourn": _key(TAIL + [(-1.4, 2.08), (-0.5, 2.2), (0.4, 2.2), (1.3, 2.2), (2.05, 2.15), (2.7, 1.85), (3.2, 1.45), (3.55, 1.1)],
                  (3.9, 0, 0.78, -0.75, 0), FRONT, HIND, WING_FOLD, eyes=0.75),
    "meet": _key(TAIL + TORSO + [(1.95, 2.8), (2.6, 2.85), (3.2, 2.7), (3.7, 2.5)], (4.15, 0, 2.4, -0.12, 0), FRONT, HIND, WING_FOLD),
    "fly": _key([(-7.6, 2.05), (-6.6, 2.05), (-5.6, 2.08), (-4.6, 2.12), (-3.6, 2.15), (-2.5, 2.2), (-1.4, 2.2),
                 (-0.5, 2.25), (0.4, 2.3), (1.2, 2.45), (1.85, 2.68), (2.4, 2.86), (2.9, 2.96), (3.35, 3.0)],
                (3.8, 0, 3.02, 0.0, 0), FRONT_FLY, HIND_FLY, WING_TUCK),
    "fall": _key([(-6.6, 3.7), (-6.0, 3.3), (-5.2, 2.95), (-4.4, 2.65), (-3.5, 2.4), (-2.5, 2.25), (-1.4, 2.15),
                  (-0.5, 2.2), (0.4, 2.25), (1.2, 2.45), (1.8, 2.85), (2.25, 3.25), (2.65, 3.6), (3.05, 3.8)],
                 (3.45, 0, 3.95, 0.45, 0),
                 [(0.75, 0.75, 1.85), (1.1, 1.2, 1.3), (1.7, 1.3, 1.2), (2.0, 1.3, 1.45)],
                 [(-1.5, 0.85, 1.85), (-1.0, 1.4, 1.1), (-1.5, 1.6, 0.6), (-1.1, 1.7, 0.4)], WING_FLAIL, jaw=0.5),
    "lying": _key(TAIL_LIE + TORSO_LIE + [(1.8, 1.05), (2.3, 0.88), (2.75, 0.76), (3.2, 0.7)],
                  (3.6, 0, 0.72, -0.05, 0), FRONT_LIE, HIND_LIE, WING_LIE, jaw=0.18, eyes=0.5),
    "agony": _key(TAIL_LIE + [(-1.4, 1.3), (-0.5, 1.5), (0.4, 1.7), (1.2, 2.0), (1.65, 2.6), (1.95, 3.2),
                              (2.3, 3.65), (2.7, 3.9)],
                  (3.1, 0, 4.1, 0.55, 0), FRONT_LIE, HIND_LIE, WING_SPREAD, jaw=0.65),
    "dead": _key([(-6.8, 0.6, 0.12), (-6.0, 0.75, 0.17), (-5.1, 0.6, 0.24), (-4.2, 0.3, 0.34), (-3.3, 0.1, 0.5),
                  (-2.4, 0.0, 0.75)] + [(-1.4, 1.0), (-0.5, 1.12), (0.4, 1.12), (1.2, 1.0)] +
                 [(1.8, -0.1, 0.75), (2.3, -0.3, 0.6), (2.75, -0.55, 0.52), (3.15, -0.85, 0.48)],
                 (3.5, -1.1, 0.46, -0.08, -0.6), FRONT_LIE, HIND_LIE, WING_DEAD, jaw=0.3, eyes=0.0),
    # slain: over on its left side with its neck along the ground, legs and one wing behind it, the other wing spread out before its back
    "slain": _key([(-6.5, -1.9, 0.10), (-5.9, -1.5, 0.15), (-5.1, -1.0, 0.22), (-4.2, -0.5, 0.30), (-3.3, -0.15, 0.44), (-2.4, 0.0, 0.62)] +
                  [(-1.4, 0.80), (-0.5, 0.92), (0.4, 0.94), (1.2, 0.80)] +
                  [(1.85, -0.1, 0.62), (2.45, -0.2, 0.52), (3.0, -0.25, 0.44), (3.45, -0.2, 0.40)],
                  (3.9, -0.1, 0.38, -0.04, 0.2), FRONT_LIE, HIND_LIE,
                  [(0.3, 0.3, 1.6), (-0.9, 0.9, 2.0), (-0.5, 2.4, 1.2), (-2.9, 3.9, 0.2), (-3.6, 3.0, 0.3), (-3.4, 1.8, 0.6), (-1.8, 0.3, 1.3)],
                  jaw=0.22, eyes=0.0, lean=-1.1,
                  wing_left=[(0.3, 1.0, 0.7), (-0.4, 2.9, 0.42), (0.7, 4.7, 0.16), (-1.6, 6.8, 0.06), (-3.2, 5.7, 0.06), (-3.5, 3.8, 0.06), (-1.8, 1.0, 0.5)],
                  legs=[[(0.75, 0.70, 0.6), (1.2, 1.45, 0.35), (1.8, 1.80, 0.2), (2.25, 2.05, 0.16)],
                        [(0.75, 0.45, 1.25), (0.65, 1.35, 0.75), (1.2, 2.10, 0.36), (1.6, 2.65, 0.2)],
                        [(-1.5, 0.80, 0.6), (-0.6, 1.55, 0.4), (-1.2, 2.10, 0.22), (-0.8, 2.55, 0.16)],
                        [(-1.5, 0.50, 1.2), (-1.3, 1.60, 0.8), (-2.1, 2.25, 0.38), (-2.0, 2.95, 0.2)]]),
    # roosting on its pillar: tail hanging down behind, head tucked along the flank
    "sleep": _key([(-2.9, 0.3, -3.3), (-3.1, 0.2, -2.4), (-3.15, 0.1, -1.5), (-3.0, 0.0, -0.6), (-2.7, 0.0, 0.25),
                   (-2.1, 0.0, 0.85)] + [(-1.3, 1.1), (-0.5, 1.22), (0.3, 1.22), (1.0, 1.12)] +
                  [(1.65, 0.3, 1.05), (1.95, 0.95, 0.85), (1.7, 1.5, 0.66), (1.2, 1.72, 0.55)],
                  (0.75, 1.72, 0.5, -0.05, 2.95),
                  [(0.7, 0.8, 0.95), (0.7, 1.15, 0.8), (1.2, 1.1, 0.3), (1.5, 1.0, 0.15)],
                  [(-1.3, 0.85, 1.0), (-0.7, 1.35, 0.8), (-1.3, 1.4, 0.35), (-1.0, 1.4, 0.15)], WING_SLEEP, eyes=0.0),
}


def _flap_wing(phase: float, amp: float) -> np.ndarray:
    """The right wing during a beat: the elbow leads, wrist and fingers follow later,
    and the wing folds a little on its way up."""
    a1 = 0.18 + 0.72 * amp * math.sin(phase)
    a2 = 0.08 + 0.95 * amp * math.sin(phase - 0.65)
    a3 = 0.02 + 1.1 * amp * math.sin(phase - 1.25)
    up = max(0.0, math.cos(phase)) * amp
    s = np.array([0.35, 0.9, 2.85])
    e = s + 2.6 * (1 - 0.10 * up) * np.array([-0.1, math.cos(a1), math.sin(a1)])
    w = e + 2.7 * (1 - 0.18 * up) * np.array([0.12 - 0.35 * up, math.cos(a2), math.sin(a2)])
    f1 = w + 2.7 * (1 - 0.12 * up) * np.array([-0.5 - 0.35 * up, math.cos(a3) * 0.88, math.sin(a3)])
    f2 = w + np.array([-2.6, 1.2 * math.cos(a3), 1.35 * math.sin(a3) - 0.1])
    f3 = w + np.array([-2.9, -0.75, 0.55 * math.sin(a3) - 0.35])
    t = np.array([-1.9, 0.95, 2.35])
    return np.stack([s, e, w, f1, f2, f3, t])


MIRROR = np.array([1.0, -1.0, 1.0])


def _smooth(t: float) -> float:
    t = min(1.0, max(0.0, t))
    return t * t * (3 - 2 * t)


class DragonAnimator:
    """Follows a dragon and keeps ``pose`` up to date."""

    def __init__(self):
        self.base: dict | None = None      # blended key pose
        self.pose: dict | None = None      # what to draw
        self.t = 0.0
        self.flight = 0.0                  # 0 standing .. 1 flapping
        self.tuck = 0.0                    # wings folded back for a dive
        self.amp = 1.0
        self.look = 0.0
        self.alive = 1.0                   # idle motion fades out in death
        self.wave = 0.0                    # phase of the tail's idle wave
        self.reach = 9.0                   # how far forward the head may go
        self.breath = 0.0
        self.falling = 0.0                 # wings flailing
        self.step = 0.0
        self.stepping = 0.0
        self.bend = 0.0                    # the tail trails behind in turns
        self.sweep = 0.0                   # tail strike angle
        self.sweep_side = 1.0
        self.jaw = 0.0
        self.after = 9.0                   # time since the last attack landed
        self.last_action = None
        self.yaw = None

    # ------------------------------------------------------------ choosing
    def _target(self, d):
        """The key pose for this moment and how fast to go there."""
        st, t = d.state, d.timer
        if st == "dormant":
            return "sleep", 2.0
        if st == "intro":
            return ("stand", 6.0) if t < 0.4 else (("roar", 7.0) if t < 2.1 else ("crouch", 8.0))
        if st == "takeoff":
            return ("crouch", 9.0) if t < 0.12 else ("fly", 5.0)
        if st == "dead":
            return "slain" if d.action is not None and d.action[0] == "slain" else "dead", 3.0
        if d.fall is not None:
            return "fall", 7.0
        if st == "dying":
            return ("agony", 6.0) if t < 1.2 else ("dead", 3.2)
        if st == "stunned":
            return "lying", 6.5
        if st == "ground":
            if d.breathing > 0:
                return "breath", 11.0
            if d.action is not None:
                name, left = d.action
                if name in ("mourn", "meet"):
                    return name, 3.2
                if name == "bite":
                    return ("rear", 13.0) if left > 0.14 else ("bite", 24.0)
                if name in ("breath", "spit"):
                    return "rear", 8.0
                if name == "charge":
                    return "crouch", 9.0
            if self.last_action == "bite" and self.after < 0.18:
                return "bite", 22.0
            return "stand", 5.0
        return "fly", 4.5

    # ------------------------------------------------------------- update
    def update(self, dt: float, d, player=None) -> None:
        self.t += dt
        name, rate = self._target(d)
        key = KEYS[name]
        if self.base is None:
            self.base = {k: v.copy() for k, v in key.items()}
            self.flight = 1.0 if d.airborne and d.state != "intro" else 0.0
            self.alive = 0.0 if d.state == "dead" else 1.0
        else:
            k = 1.0 - math.exp(-rate * dt)
            for part, v in self.base.items():
                v += (key[part] - v) * k

        def ease(value, goal, speed):
            return value + (goal - value) * (1.0 - math.exp(-speed * dt))

        flapping = d.state in ("takeoff", "fly", "dive")
        self.flight = ease(self.flight, 1.0 if flapping else 0.0, 3.6 if d.state == "takeoff" else 5.5)
        diving = d.state == "dive" and d.vz < -2.0 and d.breathing <= 0
        self.falling = ease(self.falling, 0.0 if d.fall is None else 1.0, 6.0)
        self.breath += dt * (1.1 if d.state == "dormant" else (3.4 if d.state == "stunned" or d.enraged else 1.9))
        self.wave += dt * (1.5 + 1.1 * self.flight)
        self.tuck = ease(self.tuck, 1.0 if diving else 0.0, 6.0)
        glide = _smooth(math.sin(self.t * 0.6) * 1.6 - 0.4) if d.state == "fly" and d.vz < 1.5 else 0.0
        self.amp = ease(self.amp, 1.0 - 0.72 * glide if d.breathing <= 0 else 0.35, 3.0)
        resting = d.state in ("dead",) or (d.state == "dying" and d.fall is None and d.timer > 1.2)
        self.alive = ease(self.alive, 0.0 if resting else 1.0, 2.0)

        # turning: the tail trails, the feet step
        turn = 0.0
        if self.yaw is not None and dt > 0:
            turn = ((d.yaw - self.yaw + math.pi) % (2 * math.pi) - math.pi) / dt
        self.yaw = d.yaw
        turn = max(-3.0, min(3.0, turn))
        self.bend = ease(self.bend, -turn * 0.32, 4.0)
        walking = d.state == "ground" and d.breathing <= 0
        self.stepping = ease(self.stepping, min(1.0, abs(turn) / 0.6) if walking else 0.0, 8.0)
        self.step += dt * (3.0 + 4.5 * self.stepping)

        # looking at the player
        want = 0.0
        if player is not None and d.state in ("ground", "fly", "intro") and getattr(player, "alive", True):
            ang = math.atan2(player.y - d.y, player.x - d.x) - d.yaw
            ang = (ang + math.pi) % (2 * math.pi) - math.pi
            if abs(ang) < 2.2:
                want = max(-0.5, min(0.5, ang))
        self.look = ease(self.look, want, 4.0)

        # the jaws stop just short of whoever stands before them
        room = 9.0
        if player is not None and d.state == "ground":
            room = max(2.3, (math.hypot(player.x - d.x, player.y - d.y) - 1.7) / d.size)
        self.reach = ease(self.reach, min(room, 6.0), 14.0)

        # attacks
        if d.action is not None:
            self.last_action, self.after = d.action[0], 0.0
        else:
            self.after += dt
        goal, speed = 0.0, 4.0
        if d.action is not None and d.action[0] == "tail":
            if d.action[1] > 0.4 and player is not None:
                side = -(player.x - d.x) * math.sin(d.yaw) + (player.y - d.y) * math.cos(d.yaw)
                self.sweep_side = 1.0 if side >= 0 else -1.0
            # coil to the far side, then lash across
            goal, speed = (-1.0, 9.0) if d.action[1] > 0.16 else (1.25, 14.0)
        elif self.last_action == "tail" and self.after < 0.22:
            goal, speed = 1.25, 14.0
        self.sweep = ease(self.sweep, goal * self.sweep_side, speed)
        jaw = 0.0
        if d.breathing > 0:
            jaw = 0.55
        elif d.spat > 0:
            jaw = 0.6
        elif d.action is not None and d.action[0] == "bite":
            jaw = 0.75 if d.action[1] > 0.06 else 0.2
        self.jaw = ease(self.jaw, jaw, 18.0)
        self.pose = self._layers(d)

    # ------------------------------------------------------- procedural part
    def _layers(self, d) -> dict:
        t, live, fl = self.t, self.alive, self.flight
        p = {k: v.copy() for k, v in self.base.items()}
        spine, head, legs, wings = p["spine"], p["head"], p["legs"], p["wings"]
        sleeping = d.state == "dormant"
        calm = 0.12 if sleeping else (0.3 if d.state == "stunned" else 1.0)

        # breathing swells the chest and lifts the neck
        br = math.sin(self.breath) * live
        spine[5:11, 3] *= 1.0 + 0.035 * br
        spine[7:10, 2] += 0.03 * br
        lift = 0.05 * br * calm
        spine[10:, 2] += lift * np.array([0.3, 0.6, 0.9, 1.0])
        head[2] += lift
        if d.state in ("stunned",):
            head[1] += 0.12 * math.sin(t * 1.7) * live         # a dazed head lolls from side to side
            head[4] += 0.22 * math.sin(t * 1.7) * live
            spine[13, 1] += 0.08 * math.sin(t * 1.7) * live

        # tail: a wave running to the tip, the lag in turns, and the strike
        s = (HIP - np.arange(HIP + 1)) / HIP                      # 1 at the tip, 0 at the hip
        wave = np.sin(self.wave - 2.6 * s) * s ** 1.5
        spine[:HIP + 1, 1] += wave * (0.75 - 0.15 * fl) * live * calm
        spine[:HIP + 1, 2] += np.sin(t * 2.1 - 2.2 * s) * s ** 1.6 * (0.10 + 0.35 * fl) * live * calm
        curl = (self.bend + 1.15 * self.sweep) * s ** 0.8
        hx, hy = spine[HIP, 0], spine[HIP, 1]
        dx, dy = spine[:HIP + 1, 0] - hx, spine[:HIP + 1, 1] - hy
        c, sn = np.cos(-curl), np.sin(-curl)
        spine[:HIP + 1, 0], spine[:HIP + 1, 1] = hx + dx * c - dy * sn, hy + dx * sn + dy * c
        low = 0.0 if d.state in ("stunned", "ground", "dying", "dead") else -9.0
        np.maximum(spine[:, 2], spine[:, 3] * 0.8 + low, out=spine[:, 2])

        # neck and head turn towards the player, and sway a little
        yaw = self.look + 0.10 * math.sin(t * 0.8) * live * calm * (1 - fl)
        x0, y0 = spine[SHOULDER, 0], spine[SHOULDER, 1]
        for i, k in zip(range(SHOULDER + 1, 14), (0.25, 0.5, 0.75, 0.9), strict=True):
            a = yaw * k
            ddx, ddy = spine[i, 0] - x0, spine[i, 1] - y0
            spine[i, 0] = x0 + ddx * math.cos(a) - ddy * math.sin(a)
            spine[i, 1] = y0 + ddx * math.sin(a) + ddy * math.cos(a)
        ddx, ddy = head[0] - x0, head[1] - y0
        head[0] = x0 + ddx * math.cos(yaw) - ddy * math.sin(yaw)
        head[1] = y0 + ddx * math.sin(yaw) + ddy * math.cos(yaw)
        head[4] += yaw * 1.15
        gone = math.hypot(head[0], head[1])
        if d.state == "ground" and gone > self.reach:
            k = max(0.0, (self.reach - x0) / max(0.1, gone - x0))
            spine[SHOULDER + 1:, 0] = x0 + (spine[SHOULDER + 1:, 0] - x0) * k
            head[0] = x0 + (head[0] - x0) * k
        # in the air the head stays level while the body pitches
        head[3] -= 0.6 * d.pitch * fl
        p["face"][0] = max(p["face"][0], self.jaw)

        # stepping round: diagonal pairs of feet take turns
        if self.stepping > 0.01:
            for i, off in enumerate((0.0, math.pi, math.pi, 0.0)):
                ph = self.step + off
                up = max(0.0, math.sin(ph)) * 0.42 * self.stepping
                fwd = math.cos(ph) * 0.28 * self.stepping
                for j, k in ((1, 0.35), (2, 0.8), (3, 1.0)):
                    legs[i, j, 2] += up * k
                    legs[i, j, 0] += fwd * k
            spine[SHOULDER - 2:, 2] += 0.05 * math.sin(self.step * 2) * self.stepping
        if fl > 0.02:
            legs[:, 1:, 0] += 0.08 * fl * np.sin(t * 2.3 + np.arange(4))[:, None]

        # wings: beat, glide, tuck; folded wings shift with each breath
        if fl > 0.002:
            beat = _flap_wing(d.flap + math.pi, self.amp)
            tuck = KEYS["fly"]["wings"][0]
            wing = beat + (tuck - beat) * _smooth(self.tuck)
            flying = np.stack([wing, wing * MIRROR])
            wings += (flying - wings) * fl
        if self.falling > 0.01:
            wob = self.falling * np.sin(t * 13.0 + np.arange(7) * 0.5)
            wings[0, 1:6, 2] += 0.35 * wob[1:6]
            wings[1, 1:6, 2] -= 0.35 * wob[1:6]
        idle = 0.06 * br * calm * (1 - fl)
        wings[:, 1:6, 2] += idle
        wings[:, 1:6, 1] += (idle * np.array([1.0, -1.0]))[:, None]

        # the body rises on the down-beat and bounces when it crashes
        bob = -0.26 * self.amp * fl * math.sin(d.flap + math.pi - 0.5) * (1 - self.tuck)
        if d.state in ("stunned", "dying") and d.fall is None and d.timer < 1.5:
            bob += 0.45 * abs(math.sin(d.timer * 9.0)) * math.exp(-4.5 * d.timer) if d.state == "stunned" else 0.0
        if bob:
            for a in (spine[:, 2], legs[..., 2], wings[..., 2]):
                a += bob
            head[2] += bob
        return p

    # ------------------------------------------------------------- queries
    def head_world(self, d, ahead: float = 0.0, up: float = 0.0):
        """World position of the drawn head, or of a point ``ahead`` of it along the snout."""
        x, y, z, pitch, yaw = (float(v) for v in self.pose["head"])
        x += ahead * math.cos(pitch) * math.cos(yaw)
        y += ahead * math.cos(pitch) * math.sin(yaw)
        z += ahead * math.sin(pitch) + up
        x, y, z = (v * d.size for v in tilt(x, y, z, d.pitch, d.roll))
        c, s = math.cos(d.yaw), math.sin(d.yaw)
        return d.x + x * c - y * s, d.y + x * s + y * c, d.z + z
