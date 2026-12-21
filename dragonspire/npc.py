"""Townsfolk: wandering, turning to face you, talking."""

from __future__ import annotations

import math
import random as _random

from .config import PLAYER_RADIUS, STEP_HEIGHT

NPC_RADIUS = 0.3
WALK_SPEED = 1.05
TURN_RATE = 5.0


def _angle_diff(a: float, b: float) -> float:
    return (a - b + math.pi) % (2 * math.pi) - math.pi


class NPC:
    def __init__(self, id: str, name: str, x: float, y: float, style: dict, dialogue: str,
                 wander: float = 2.0, z: float | None = None, facing: float = 0.0,
                 title: str = "", barks: tuple = ()):
        self.id = id
        self.name = name
        self.title = title
        self.style = style or {}
        self.dialogue = dialogue
        self.wander = wander
        self.home = (x, y)
        self.x, self.y = x, y
        self.z = z
        self.facing = facing
        self.rest_facing = facing
        self.height = float(self.style.get("height", 1.78))
        self.barks = tuple(barks)
        self.talking = False
        self.collider = None
        self.target = None
        self.pause = 0.5
        self.moving = False
        self.walk_phase = 0.0
        self.walked = 0.0
        self.bark = None             # (text, seconds left)
        self.bark_cooldown = 4.0
        self.visible = True

    # ---------------------------------------------------------------- update
    def _ground(self, world, x, y):
        if self.collider is not None:
            self.collider.active = False
        g = world.max_height_in_circle(x, y, NPC_RADIUS, self.z)
        if self.collider is not None:
            self.collider.active = True
        return g

    def _can_stand(self, world, player, x, y) -> bool:
        hx, hy = self.home
        if math.hypot(x - hx, y - hy) > self.wander + 0.5:
            return False
        if world.liquid_at(x, y) is not None:
            return False
        g = self._ground(world, x, y)
        if abs(g - self.z) > STEP_HEIGHT:
            return False
        if player is not None and player.z < self.z + self.height and player.z + 1.8 > self.z:
            if math.hypot(x - player.x, y - player.y) < PLAYER_RADIUS + NPC_RADIUS + 0.12:
                return False
        return True

    def update(self, dt: float, world, player, rng=None) -> None:
        rng = rng or _random
        if self.z is None:
            self.z = self._ground(world, self.x, self.y)
        if self.collider is None:
            self.collider = world.add_collider(self.x, self.y, NPC_RADIUS, self.z + self.height * 0.92)
        if self.bark is not None:
            text, life = self.bark
            self.bark = (text, life - dt) if life - dt > 0 else None
        self.bark_cooldown = max(0.0, self.bark_cooldown - dt)
        dist = math.hypot(player.x - self.x, player.y - self.y) if player is not None else 99.0

        want = None
        self.moving = False
        if self.talking:
            want = math.atan2(player.y - self.y, player.x - self.x)
            self.target = None
        else:
            if self.target is None:
                self.pause -= dt
                if dist < 3.2:
                    want = math.atan2(player.y - self.y, player.x - self.x)
                    self.pause = max(self.pause, 0.4)
                elif self.pause <= 0:
                    self._pick_target(rng)
                else:
                    want = self.rest_facing if self.wander <= 0.05 else None
            if self.target is not None:
                tx, ty = self.target
                dx, dy = tx - self.x, ty - self.y
                d = math.hypot(dx, dy)
                if d < 0.08:
                    self.target = None
                    self.pause = rng.uniform(1.2, 4.0)
                else:
                    step = min(d, WALK_SPEED * dt)
                    nx, ny = self.x + dx / d * step, self.y + dy / d * step
                    want = math.atan2(dy, dx)
                    if self._can_stand(world, player, nx, ny):
                        self.z = self._ground(world, nx, ny)
                        self.x, self.y = nx, ny
                        world.move_collider(self.collider, nx, ny, self.z + self.height * 0.92)
                        self.moving = True
                        self.walked += step
                        self.walk_phase = (self.walk_phase + step / 0.62) % 4.0
                    else:
                        self.target = None
                        self.pause = rng.uniform(0.4, 1.6)
        if not self.moving:
            # settle the legs back to standing
            frac = self.walk_phase % 2.0
            if 0.05 < frac < 1.95:
                self.walk_phase = (self.walk_phase + dt * 3.0) % 4.0
        if want is not None:
            diff = _angle_diff(want, self.facing)
            turn = TURN_RATE * dt
            self.facing += max(-turn, min(turn, diff))

    def _pick_target(self, rng) -> None:
        if self.wander <= 0.05:
            self.pause = 3.0
            return
        hx, hy = self.home
        a = rng.uniform(0, 2 * math.pi)
        r = self.wander * math.sqrt(rng.uniform(0.05, 1.0))
        self.target = (hx + math.cos(a) * r, hy + math.sin(a) * r)

    # ----------------------------------------------------------------- misc
    def say(self, text: str, seconds: float = 3.5) -> None:
        self.bark = (text, seconds)
        self.bark_cooldown = 14.0

    def frame(self) -> int:
        """Walk-cycle frame: 0 standing, 1 / 2 the two strides."""
        ph = self.walk_phase % 4.0
        if ph < 0.5 or 1.5 <= ph < 2.5 or ph >= 3.5:
            return 0
        return 1 if ph < 1.5 else 2

    def view_for(self, cam_x: float, cam_y: float):
        """Which drawing to use from the camera: ('front'|'back'|'side', mirrored)."""
        vx, vy = self.x - cam_x, self.y - cam_y
        to_cam = math.atan2(-vy, -vx)
        rel = abs(_angle_diff(self.facing, to_cam))
        if rel < math.pi * 0.27:
            return "front", False
        if rel > math.pi * 0.73:
            return "back", False
        # screen-right vector of a camera looking along v is (-vy, vx)
        fx, fy = math.cos(self.facing), math.sin(self.facing)
        right = fx * -vy + fy * vx
        return "side", right < 0
