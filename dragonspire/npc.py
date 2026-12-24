"""Townsfolk: at work, on errands, dancing, turning to face you, talking."""

from __future__ import annotations

import math
import random as _random

from .config import PLAYER_RADIUS, STEP_HEIGHT
from .npc_anim import ACTIONS

NPC_RADIUS = 0.3
WALK_SPEED = 1.05
TURN_RATE = 5.0
GREET_AGAIN = 45.0             # seconds before waving at the player again
SIDESTEPS = (0.0, 0.7, 1.25, 1.75)  # ways round something in the path, on the side tried last


def _angle_diff(a: float, b: float) -> float:
    return (a - b + math.pi) % (2 * math.pi) - math.pi


def view_from(x, y, facing, cam_x, cam_y) -> tuple:
    """Which side of somebody at (x, y) the camera sees: ('front'|'back'|'side', mirrored)."""
    vx, vy = x - cam_x, y - cam_y
    rel = abs(_angle_diff(facing, math.atan2(-vy, -vx)))
    if rel < math.pi * 0.27:
        return "front", False
    if rel > math.pi * 0.73:
        return "back", False
    # screen-right vector of a camera looking along v is (-vy, vx)
    return "side", math.cos(facing) * -vy + math.sin(facing) * vx < 0


class NPC:
    def __init__(self, id: str, name: str, x: float, y: float, style: dict, dialogue: str,
                 wander: float = 2.0, z: float | None = None, facing: float = 0.0,
                 title: str = "", barks: tuple = (), job: str | None = None, gait: str = "walk",
                 speed: float = WALK_SPEED, path=None, orbit=None):
        """``job`` is what they do between walks, ``gait`` how they walk (names in ``ACTIONS``).

        ``path`` sends them along waypoints and back, ``orbit`` (x, y, radius, speed) round a ring.
        """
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
        self.walked = 0.0
        self.job = job
        self.gait = gait
        self.speed = speed
        self.path = list(path) if path else None
        self.leg = 1
        self.orbit = orbit
        self.dodge = (0.0, 0.0)      # (turn, seconds left) while walking round something
        self.dodge_side = 1.0
        self.action = job or "idle"
        self.phase = 0.0             # 0..1 through the action's cycle
        self.greeting = 0.0          # seconds of waving left
        self.greet_cooldown = 2.0
        self.solemn = False          # no waving
        self.festive = False         # the dragon is dead: cheer!
        self.party = None            # (action, seconds left)
        self.bark = None             # (text, seconds left)
        self.bark_cooldown = 4.0
        self.carries = 12.0          # how far away what they say can be read

    # ---------------------------------------------------------------- update
    def _ground(self, world, x, y):
        if self.collider is not None:
            self.collider.active = False
        g = world.max_height_in_circle(x, y, NPC_RADIUS, self.z)
        if self.collider is not None:
            self.collider.active = True
        return g

    def _can_stand(self, world, player, x, y) -> bool:
        if self.path is None and self.orbit is None:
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

    def _step_to(self, world, player, nx, ny, step) -> None:
        self.z = self._ground(world, nx, ny)
        self.x, self.y = nx, ny
        world.move_collider(self.collider, nx, ny, self.z + self.height * 0.92)
        self.moving = True
        self.walked += step

    def _play(self, action: str, dt: float, step: float) -> None:
        """Advance the animation: gaits with the ground covered, the rest with time."""
        if action != self.action:
            self.action, self.phase = action, 0.0
        act = ACTIONS[action]
        self.phase += step / (act.stride * self.height) if act.stride else dt * act.rate
        self.phase = self.phase % 1.0 if act.loop else min(self.phase, 0.9999)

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
        self.greet_cooldown = max(0.0, self.greet_cooldown - dt)
        self.greeting = max(0.0, self.greeting - dt)
        dist = math.hypot(player.x - self.x, player.y - self.y) if player is not None else 99.0

        want, step = None, 0.0
        self.moving = False
        if self.talking:
            action = "talk"
            want = math.atan2(player.y - self.y, player.x - self.x)
            self.target = None
        else:
            action = self.job or "idle"
            if (self.greet_cooldown <= 0 and not self.solemn and 2.0 < dist < 6.0 and self.target is None and self.orbit is None
                    and self._sees(world, player)):
                self.greeting, self.greet_cooldown = 2.2, GREET_AGAIN
            if self.festive and self.target is None and self.orbit is None:
                action = self._celebrate(dt, rng, action)
            if self.greeting > 0:
                action = "wave"
                want = math.atan2(player.y - self.y, player.x - self.x)
                self.target = None
                self.pause = max(self.pause, 0.6)
            elif self.orbit is not None:
                step = self._ring(dt, world, player)
                want = self._ring_heading()
            elif self.target is None:
                self.pause -= dt
                if dist < 2.6 and self._sees(world, player):
                    want = math.atan2(player.y - self.y, player.x - self.x)
                    self.pause = max(self.pause, 0.4)
                    if not self.festive:
                        action = "idle"
                elif self.pause <= 0:
                    self._pick_target(rng)
                elif self.wander <= 0.05 and self.path is None:
                    want = self.rest_facing
            if self.target is not None:
                want, step = self._walk(dt, world, player, rng)
            if self.moving:
                action = self.gait
        self._play(action, dt, step)
        if want is not None:
            diff = _angle_diff(want, self.facing)
            turn = TURN_RATE * dt
            self.facing += max(-turn, min(turn, diff))

    def _sees(self, world, player) -> bool:
        return (player is not None and player.alive and abs(player.z - self.z) < 2.5
                and world.line_of_sight(self.x, self.y, self.z + self.height * 0.9, player.x, player.y, player.z + 1.5, 0.1))

    def _walk(self, dt, world, player, rng) -> tuple:
        """Go on toward the target; returns (heading, distance covered)."""
        tx, ty = self.target
        dx, dy = tx - self.x, ty - self.y
        d = math.hypot(dx, dy)
        if d < 0.12:
            self.target = None
            self.pause = rng.uniform(5.0, 13.0) if self.job else rng.uniform(1.2, 4.0)
            return None, 0.0
        step = min(d, self.speed * dt)
        heading = math.atan2(dy, dx)
        held, left = self.dodge
        side = self.dodge_side
        turns = [side * t for t in SIDESTEPS] + [-side * t for t in SIDESTEPS[1:]]
        if left > 0:
            turns.insert(0, held)
        for turn in turns:
            a = heading + turn
            nx, ny = self.x + math.cos(a) * step, self.y + math.sin(a) * step
            if self._can_stand(world, player, nx, ny):
                if turn != held or left <= 0:
                    left = 0.4 if turn else 0.0
                    self.dodge_side = math.copysign(1.0, turn) if turn else side
                self.dodge = (turn, left - dt)
                self._step_to(world, player, nx, ny, step)
                return a, step
        if self.path is None:
            self.target = None
            self.pause = rng.uniform(0.4, 1.6)
        return heading, 0.0

    def _ring(self, dt, world, player) -> float:
        """Dance on round the ring, unless somebody stands in the way."""
        cx, cy, r, speed = self.orbit
        a = math.atan2(self.y - cy, self.x - cx) + speed * dt / r
        nx, ny = cx + math.cos(a) * r, cy + math.sin(a) * r
        if not self._can_stand(world, player, nx, ny):
            return 0.0
        self._step_to(world, player, nx, ny, speed * dt)
        return speed * dt

    def _ring_heading(self) -> float:
        cx, cy, *_ = self.orbit
        return math.atan2(self.y - cy, self.x - cx) + math.pi / 2

    def _celebrate(self, dt, rng, action) -> str:
        """Between chores people keep breaking into cheers."""
        if self.party is None or self.party[1] <= 0:
            self.party = (rng.choice(("cheer", "clap", "cheer", action, action)), rng.uniform(2.5, 6.0))
        self.party = (self.party[0], self.party[1] - dt)
        return self.party[0]

    def _pick_target(self, rng) -> None:
        if self.path:
            self.target = self.path[self.leg]
            self.leg = (self.leg + 1) % len(self.path)
            return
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

    def frame(self) -> tuple:
        """(action, picture number) to show now."""
        return self.action, int(self.phase * ACTIONS[self.action].frames)

    def view_for(self, cam_x: float, cam_y: float):
        """Which drawing to use from the camera: ('front'|'back'|'side', mirrored)."""
        return view_from(self.x, self.y, self.facing, cam_x, cam_y)
