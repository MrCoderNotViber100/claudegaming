"""A small numpy particle system: sparkles, dust, embers, smoke, fire and debris."""

from __future__ import annotations

import numpy as np

MAX_PARTICLES = 3000


class Particles:
    def __init__(self, capacity: int = MAX_PARTICLES, seed: int = 7):
        self.cap = capacity
        self.pos = np.zeros((0, 3), np.float32)
        self.vel = np.zeros((0, 3), np.float32)
        self.col = np.zeros((0, 3), np.float32)
        self.col_end = np.zeros((0, 3), np.float32)
        self.life = np.zeros(0, np.float32)
        self.max_life = np.zeros(0, np.float32)
        self.size = np.zeros(0, np.float32)
        self.grav = np.zeros(0, np.float32)
        self.drag = np.zeros(0, np.float32)
        self.rng = np.random.default_rng(seed)

    def __len__(self) -> int:
        return len(self.life)

    def clear(self) -> None:
        self.__init__(self.cap)

    def emit(self, x: float, y: float, z: float, n: int, color, speed: float = 1.0, life: float = 1.0,
             spread: float = 0.2, up: float = 0.0, gravity: float = 0.0, size: float = 0.05,
             color_end=None, drag: float = 0.0, direction=None, cone: float = 1.0) -> None:
        if n <= 0:
            return
        r = self.rng
        p = np.empty((n, 3), np.float32)
        p[:, 0] = x + r.normal(0, spread, n)
        p[:, 1] = y + r.normal(0, spread, n)
        p[:, 2] = z + r.normal(0, spread * 0.5, n)
        v = r.normal(0, 1, (n, 3)).astype(np.float32)
        v /= np.linalg.norm(v, axis=1, keepdims=True) + 1e-6
        if direction is not None:
            d = np.asarray(direction, np.float32)
            d = d / (np.linalg.norm(d) + 1e-6)
            v = d[None, :] + v * cone
            v /= np.linalg.norm(v, axis=1, keepdims=True) + 1e-6
        v *= (speed * r.uniform(0.4, 1.0, n))[:, None].astype(np.float32)
        v[:, 2] += up
        c0 = np.asarray(color, np.float32)
        c1 = np.asarray(color_end if color_end is not None else color, np.float32)
        lf = (life * r.uniform(0.6, 1.0, n)).astype(np.float32)
        self.pos = np.concatenate([self.pos, p])[-self.cap:]
        self.vel = np.concatenate([self.vel, v])[-self.cap:]
        self.col = np.concatenate([self.col, np.repeat(c0[None], n, 0)])[-self.cap:]
        self.col_end = np.concatenate([self.col_end, np.repeat(c1[None], n, 0)])[-self.cap:]
        self.life = np.concatenate([self.life, lf])[-self.cap:]
        self.max_life = np.concatenate([self.max_life, lf])[-self.cap:]
        self.size = np.concatenate([self.size, np.full(n, size, np.float32)])[-self.cap:]
        self.grav = np.concatenate([self.grav, np.full(n, gravity, np.float32)])[-self.cap:]
        self.drag = np.concatenate([self.drag, np.full(n, drag, np.float32)])[-self.cap:]

    def update(self, dt: float, world=None) -> None:
        if not len(self.life):
            return
        self.life -= dt
        keep = self.life > 0
        if not keep.all():
            for name in ("pos", "vel", "col", "col_end", "life", "max_life", "size", "grav", "drag"):
                setattr(self, name, getattr(self, name)[keep])
        if not len(self.life):
            return
        self.vel[:, 2] -= self.grav * dt
        if self.drag.any():
            self.vel *= np.maximum(0.0, 1.0 - self.drag * dt)[:, None]
        self.pos += self.vel * dt
        if world is not None:
            # settle on the ground instead of falling through it
            xi = np.clip(self.pos[:, 0].astype(np.int32), 0, world.w - 1)
            yi = np.clip(self.pos[:, 1].astype(np.int32), 0, world.h - 1)
            indoors = world.hollow[xi, yi] & (self.pos[:, 2] < world.ceil[xi, yi])
            floor = np.where(indoors, world.floor[xi, yi], world.heights[xi, yi])
            low = self.pos[:, 2] < floor
            if low.any():
                self.pos[low, 2] = floor[low]
                self.vel[low] *= 0.3
                self.vel[low, 2] = 0.0

    def colors(self) -> np.ndarray:
        k = (1.0 - self.life / np.maximum(self.max_life, 1e-4))[:, None]
        return (self.col * (1 - k) + self.col_end * k).clip(0, 255).astype(np.uint8)

    def draw(self, renderer, frame, cam) -> None:
        if len(self.life):
            renderer.draw_particles(frame, cam, self.pos, self.colors(), self.size)
