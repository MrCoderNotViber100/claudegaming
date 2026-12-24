"""Farm animals: they graze, amble about near home and scatter when somebody runs at them."""

from __future__ import annotations

import math
import random

import pygame

from .npc import _angle_diff, view_from
from .sprites import SpriteImage

# height in metres, walking speed, how near a walker may come before they step aside
KINDS = {
    "sheep": dict(height=0.95, speed=0.6, shy=1.6, run=3.2),
    "stray": dict(height=0.95, speed=0.5, shy=2.6, run=3.0),
    "cow": dict(height=1.5, speed=0.5, shy=1.3, run=1.4),
    "pig": dict(height=0.75, speed=0.6, shy=1.2, run=2.6),
    "chicken": dict(height=0.45, speed=0.7, shy=1.5, run=4.0),
    "duck": dict(height=0.36, speed=0.45, shy=2.2, run=1.6),
}


class Animal:
    def __init__(self, kind: str, x: float, y: float, roam: float = 4.0, seed: int = 0):
        self.kind = kind
        self.spec = KINDS[kind]
        self.height = self.spec["height"]
        self.home = (x, y)
        self.x, self.y = x, y
        self.z = None
        self.roam = roam
        self.rng = random.Random(seed)
        self.facing = self.rng.uniform(-math.pi, math.pi)
        self.action = "stand"
        self.timer = self.rng.uniform(0.5, 4.0)
        self.phase = self.rng.random()
        self.target = None
        self.fleeing = 0.0
        self.walked = 0.0

    def _open(self, world, x, y) -> bool:
        hx, hy = self.home
        if math.hypot(x - hx, y - hy) > self.roam + 0.5 or not world.in_bounds(int(x), int(y)):
            return False
        if (world.liquid_at(x, y) is not None) != (self.kind == "duck"):
            return False
        if world.crop[int(x), int(y)] > 0:
            return False
        r = 0.45 if self.kind in ("cow", "sheep", "stray") else 0.2
        return self.kind == "duck" or world.max_height_in_circle(x, y, r, self.z) <= self.z + 0.3

    def _refuge(self, dx: float, dy: float, player) -> tuple:
        """Where to run from somebody who is (-dx, -dy) away."""
        away = math.atan2(dy, dx) + self.rng.uniform(-0.5, 0.5)
        return self.x + 3.0 * math.cos(away), self.y + 3.0 * math.sin(away)

    def update(self, dt: float, world, player=None) -> None:
        if self.z is None:
            self.z = world.height_at(self.x, self.y)
        rng = self.rng
        self.fleeing = max(0.0, self.fleeing - dt)
        if player is not None and abs(player.z - self.z) < 2.5:
            dx, dy = self.x - player.x, self.y - player.y
            d = math.hypot(dx, dy) or 0.01
            if d < self.spec["shy"] + 0.35 * math.hypot(player.vx, player.vy):
                self.target = self._refuge(dx, dy, player)
                self.fleeing = 0.8
        if self.target is None:
            self.phase = (self.phase + dt * 0.7) % 1.0
            self.timer -= dt
            if self.timer <= 0:
                if rng.random() < 0.45:
                    a, r = rng.uniform(-math.pi, math.pi), self.roam * math.sqrt(rng.random())
                    self.target = (self.home[0] + r * math.cos(a), self.home[1] + r * math.sin(a))
                else:
                    self.action = "graze" if self.action == "stand" else "stand"
                self.timer = rng.uniform(1.5, 7.0)
            return
        dx, dy = self.target[0] - self.x, self.target[1] - self.y
        d = math.hypot(dx, dy)
        step = min(d, dt * self.spec["run" if self.fleeing > 0 else "speed"])
        heading = math.atan2(dy, dx)
        for turn in (0.0, 0.8, -0.8, 1.6, -1.6) if self.fleeing > 0 else (0.0,):
            nx, ny = self.x + math.cos(heading + turn) * step, self.y + math.sin(heading + turn) * step
            if d > 0.1 and self._open(world, nx, ny):
                self.x, self.y = nx, ny
                self.z = world.height_at(nx, ny)
                diff = _angle_diff(heading + turn, self.facing)
                self.facing += max(-6 * dt, min(6 * dt, diff)) if self.fleeing <= 0 else diff
                self.action = "walk"
                self.walked += step
                self.phase = (self.phase + step / (0.9 * self.height)) % 1.0
                return
        self.target = None
        self.action = rng.choice(("stand", "graze"))

    def frame(self) -> tuple:
        if self.action == "walk":
            return "walk", int(self.phase * 4) % 4
        if self.action == "graze":
            return "graze", int(self.phase * 2) % 2
        return "stand", 0

    def view_for(self, cam_x, cam_y):
        view, mirror = view_from(self.x, self.y, self.facing, cam_x, cam_y)
        return "side_m" if mirror else view


# ------------------------------------------------------------------- pictures
S = 4


def _dark(c, k=0.6):
    return tuple(int(v * k) for v in c)


class _Pad:
    """A canvas in small units; y runs down and the ground is at the bottom edge."""

    def __init__(self, w, h):
        self.s = pygame.Surface((w * S, h * S), pygame.SRCALPHA)
        self.w, self.h = w, h

    def oval(self, c, x, y, w, h, line=True):
        r = pygame.Rect(0, 0, int(w * S), int(h * S))
        r.center = (int(x * S), int(y * S))
        pygame.draw.ellipse(self.s, c, r)
        if line:
            pygame.draw.ellipse(self.s, _dark(c), r, 2)

    def line(self, c, a, b, w):
        pygame.draw.line(self.s, c, (a[0] * S, a[1] * S), (b[0] * S, b[1] * S), max(1, int(w * S)))

    def poly(self, c, pts):
        pp = [(x * S, y * S) for x, y in pts]
        pygame.draw.polygon(self.s, c, pp)
        pygame.draw.polygon(self.s, _dark(c), pp, 2)

    def done(self):
        return SpriteImage.from_surface(pygame.transform.smoothscale(self.s, (self.w * 2, self.h * 2)))


def _legs_side(p, c, xs, top, w, action, f):
    """Two pairs of legs; diagonal pairs swing together."""
    a = {0: 1.0, 1: 0.0, 2: -1.0, 3: 0.0}[f] if action == "walk" else 0.0
    n = p.h - top
    for i, x in enumerate(xs):
        far = i % 2 == 0
        swing = a * n * 0.38 * (1 if i in (0, 3) else -1)
        lift = n * 0.12 if action == "walk" and f in (1, 3) and (i in (0, 3)) == (f == 1) else 0.0
        p.line(_dark(c, 0.7) if far else c, (x, top), (x + swing, p.h - 0.6 - lift), w)


def _quad(view, action, f, body, head, leg, size, wool=False, spots=None, horns=False, snout=None):
    """Sheep, cows and pigs: a barrel on four legs, a head that goes down to graze."""
    w, h = size
    down = action == "graze"
    nib = 0.6 * f if down else 0.0
    if view == "side":
        p = _Pad(w, h)
        by, bh, bw = h * 0.46, h * 0.46, w * 0.62
        bx = w * 0.42
        _legs_side(p, leg, (bx - bw * 0.36, bx - bw * 0.28, bx + bw * 0.28, bx + bw * 0.36), by + bh * 0.25, w * 0.045,
                   action, f)
        p.line(_dark(body, 0.8), (bx - bw * 0.48, by - bh * 0.2), (bx - bw * 0.56, by + bh * 0.4), 0.9)
        hx, hy = bx + bw * 0.66, (h * 0.80 - nib if down else h * 0.27)
        p.poly(body if not wool else head, [(bx + bw * 0.28, by - bh * 0.36), (bx + bw * 0.34, by + bh * 0.2),
                                            (hx, hy + h * 0.07), (hx - w * 0.02, hy - h * 0.08)])
        if wool:
            for k in range(9):
                a = k / 9 * 2 * math.pi
                p.oval(body, bx + math.cos(a) * bw * 0.38, by + math.sin(a) * bh * 0.30, bw * 0.30, bh * 0.46)
            p.oval(body, bx, by, bw * 0.92, bh * 0.86, False)
        else:
            p.oval(body, bx, by, bw * 1.06, bh)
        for (sx, sy, sw, sh, c) in spots or ():
            p.oval(c, bx + sx * bw, by + sy * bh, sw * bw, sh * bh, False)
        p.oval(head, hx + w * 0.02, hy + (h * 0.03 if down else 0), w * 0.19, h * 0.19)
        p.oval(snout or _dark(head, 0.85), hx + w * 0.09, hy + h * (0.07 if down else 0.03), w * 0.08, h * 0.12, False)
        p.oval(_dark(head, 0.8), hx - w * 0.05, hy - h * 0.05, w * 0.08, h * 0.07, False)
        p.oval((20, 16, 14), hx + w * 0.03, hy - h * 0.02, 0.9, 0.9, False)
        if horns:
            p.line((226, 216, 190), (hx - w * 0.02, hy - h * 0.08), (hx + w * 0.01, hy - h * 0.17), 0.8)
            p.oval((236, 170, 160), bx - bw * 0.22, by + bh * 0.5, bw * 0.2, bh * 0.22, False)
        return p.done()
    vw = int(w * 0.62)
    p = _Pad(vw, h)
    cx, by, bw, bh = vw / 2, h * 0.46, vw * 0.66, h * 0.50
    a = {0: 1.0, 1: 0.0, 2: -1.0, 3: 0.0}[f] if action == "walk" else 0.0
    for side in (-1, 1):
        lift = max(0.0, a * side) * h * 0.07
        p.line(_dark(leg, 0.7), (cx + side * bw * 0.26, by), (cx + side * bw * 0.26, h - 2.0), w * 0.045)
        p.line(leg, (cx + side * bw * 0.34, by), (cx + side * bw * 0.34, h - 0.6 - lift), w * 0.05)
    hy = (h * 0.76 - nib if down else h * 0.25)

    def draw_head():
        p.oval(head, cx, hy, vw * 0.32, h * 0.24)
        for side in (-1, 1):
            p.oval(_dark(head, 0.85), cx + side * vw * 0.19, hy - h * 0.04, vw * 0.13, h * 0.07, False)
            if horns:
                p.line((226, 216, 190), (cx + side * vw * 0.08, hy - h * 0.1), (cx + side * vw * 0.17, hy - h * 0.17), 0.8)
        if view == "front":
            p.oval(snout or _dark(head, 0.85), cx, hy + h * 0.07, vw * 0.2, h * 0.1, False)
            for side in (-1, 1):
                p.oval((20, 16, 14), cx + side * vw * 0.08, hy - h * 0.02, 0.9, 0.9, False)

    if view == "back":
        draw_head()
    if wool:
        for k in range(8):
            t = k / 8 * 2 * math.pi
            p.oval(body, cx + math.cos(t) * bw * 0.32, by + math.sin(t) * bh * 0.30, bw * 0.42, bh * 0.44)
        p.oval(body, cx, by, bw * 0.9, bh * 0.86, False)
    else:
        p.oval(body, cx, by, bw, bh)
    if spots:
        p.oval(spots[0][4], cx - bw * 0.2, by - bh * 0.1, bw * 0.4, bh * 0.5, False)
    if view == "back":
        p.line(_dark(body, 0.8), (cx, by - bh * 0.3), (cx + 0.6 + a, by + bh * 0.3), 0.9)
    else:
        draw_head()
    return p.done()


def _bird(view, action, f, body, wing, head, beak, comb, swims):
    p = _Pad(26, 24)
    down = action == "graze"
    bob = 0.8 * f if down else 0.0
    ground = 23.4
    if not swims:
        a = {0: 1.0, 1: 0.0, 2: -1.0, 3: 0.0}[f] if action == "walk" else 0.0
        for side in (-1, 1):
            x = 12 + (side * a * 2.4 if view == "side" else side * 2.4)
            lift = max(0.0, a * side) * 1.6 if view != "side" else 0.0
            p.line((214, 150, 50), (12 + (0 if view == "side" else side * 2.0), 16), (x, ground - lift), 0.9)
    y = 14.0 if not swims else 18.5 + (0.5 if action == "walk" and f % 2 else 0.0)
    if view == "side":
        p.poly(wing, [(5, y - 1), (1.0, y - 7), (4.5, y - 7.4), (9, y - 3)])
        p.oval(body, 12, y, 15, 10)
        p.oval(wing, 11, y - 0.4, 9, 6)
        hx, hy = (20.5, y + 5.5 - bob) if down else (19.0 + (0.8 if action == "walk" and f % 2 else 0), y - 8.0)
        p.line(body, (17, y - 1), (hx - 0.4, hy), 4.0)
        p.oval(head, hx, hy, 6, 5.4)
        p.poly(beak, [(hx + 2.4, hy - 0.8), (hx + (5.8 if swims else 4.8), hy + 0.5), (hx + 2.4, hy + 1.4)])
        if comb:
            p.oval((206, 40, 36), hx - 0.2, hy - 3.0, 3.4, 2.2, False)
            p.oval((206, 40, 36), hx + 2.0, hy + 2.6, 1.6, 2.2, False)
        p.oval((16, 12, 10), hx + 1.0, hy - 0.6, 1.0, 1.0, False)
        return p.done()
    hy = (y + 4.0 - bob) if down else y - 8.0
    if view == "back":
        p.oval(head, 13, hy, 5.6, 5.4)
    p.oval(body, 13, y, 12, 10.5)
    if view == "back":
        p.poly(wing, [(10.5, y - 1), (13, y - 7.5), (15.5, y - 1)])
    else:
        p.oval(head, 13, hy, 5.6, 5.4)
        p.poly(beak, [(12.0, hy + 0.2), (14.0, hy + 0.2), (13, hy + 2.4)])
        for side in (-1, 1):
            p.oval((16, 12, 10), 13 + side * 1.6, hy - 0.6, 0.9, 0.9, False)
    if comb:
        p.oval((206, 40, 36), 13, hy - 3.0, 2.0, 2.4, False)
    return p.done()


def _draw(kind, view, action, f):
    if kind == "sheep":
        return _quad(view, action, f, (232, 226, 208), (60, 52, 48), (66, 56, 50), (44, 34), wool=True)
    if kind == "stray":                                     # Edda's mark on its back
        return _quad(view, action, f, (232, 226, 208), (60, 52, 48), (66, 56, 50), (44, 34), wool=True,
                     spots=[(-0.12, -0.24, 0.42, 0.34, (196, 44, 40))])
    if kind == "cow":
        brown = (96, 58, 38)
        return _quad(view, action, f, (226, 214, 196), (110, 70, 48), (190, 176, 158), (58, 42), horns=True,
                     spots=[(-0.25, -0.12, 0.34, 0.5, brown), (0.18, 0.08, 0.26, 0.4, brown)], snout=(226, 176, 160))
    if kind == "pig":
        return _quad(view, action, f, (232, 164, 150), (226, 156, 142), (206, 136, 124), (40, 28), snout=(240, 180, 168))
    if kind == "chicken":
        return _bird(view, action, f, (222, 200, 170), (170, 104, 56), (226, 206, 178), (232, 170, 50), True, False)
    return _bird(view, action, f, (226, 220, 206), (140, 120, 98), (40, 96, 66), (236, 170, 50), False, True)


def build_animal_art() -> dict:
    """{(kind, action, frame, view): SpriteImage}"""
    out = {}
    for kind in KINDS:
        for action, n in (("stand", 1), ("graze", 2), ("walk", 4)):
            for f in range(n):
                for view in ("front", "back", "side"):
                    out[(kind, action, f, view)] = _draw(kind, view, action, f)
                out[(kind, action, f, "side_m")] = out[(kind, action, f, "side")].flipped()
    return out
