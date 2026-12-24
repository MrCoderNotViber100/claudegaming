"""Cindrath, Daughter of Ash: the young dragon of Dragon's Vengeance (pure logic, no pygame).

She flies and falls like any :class:`~dragonspire.dragon.Dragon` but thinks for herself, with
one of three minds: ``Raid`` burns stripes across a town, ``Watch`` searches a road, and
``Duel`` charges at whoever stands in the crater.  Nothing hurts her unless she lies dazed.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass

from .dragon import Dragon, _angle_diff

SIZE = 0.72
MAX_HP = 800.0                   # as much as four falls take
RUN_DAMAGE = 26.0
CHARGE_DAMAGE = 30.0
LISTEN_HURT = 60.0                # what a stroke does to her while she is listening to something else
REFUGE = 1.9                      # who stands higher than this above the crater floor is breathed at, not charged


def hermite(p0, v0, p1, v1, seconds: float, t: float) -> tuple:
    """Smoothly from ``p0`` moving at ``v0`` to ``p1`` moving at ``v1``."""
    u = min(1.0, max(0.0, t / seconds))
    a, b = (1 + 2 * u) * (1 - u) ** 2, u * (1 - u) ** 2 * seconds
    c, d = u * u * (3 - 2 * u), u * u * (u - 1) * seconds
    return tuple(a * p + b * v + c * q + d * w for p, v, q, w in zip(p0, v0, p1, v1, strict=True))


def over(world, d, x: float, y: float, z: float, dt: float) -> tuple:
    """On the way to a point: high enough for what stands there and just ahead."""
    n = math.hypot(x - d.x, y - d.y) or 1.0
    ux, uy = (x - d.x) / n, (y - d.y) / n
    ahead = [(x + ux * k, y + uy * k) for k in (-2, 0, 3, 6, 9, 12)]
    top = max((world.height_at(*at) for at in ahead if 0 <= at[0] < world.w and 0 <= at[1] < world.h), default=0.0) + 3.0
    return x, y, max(z, min(top, d.z + 26.0 * dt))


def beside(stripe, x: float, y: float) -> tuple:
    """(metres along a stripe, metres to its side) of a point."""
    x0, y0, x1, y1 = stripe[:4]
    n = math.hypot(x1 - x0, y1 - y0) or 1.0
    ux, uy = (x1 - x0) / n, (y1 - y0) / n
    return (x - x0) * ux + (y - y0) * uy, (y - y0) * ux - (x - x0) * uy


def way_out(stripe, x: float, y: float, world=None, z: float = 0.0):
    """Which way to run to get off a stripe, as (dx, dy); None for who does not stand on it."""
    along, side = beside(stripe, x, y)
    x0, y0, x1, y1, half = stripe
    n = math.hypot(x1 - x0, y1 - y0) or 1.0
    if not -1.0 < along < n + 1.0 or abs(side) > half + 0.25:
        return None
    vx, vy = -(y1 - y0) / n, (x1 - x0) / n
    ways = [(half - s * side, (vx * s, vy * s)) for s in (1.0, -1.0)]

    def cost(way) -> float:
        far, (dx, dy) = way
        if world is None:
            return far
        ground = [world.height_at(x + dx * k, y + dy * k) for k in (far * 0.5, far, far + 0.6)]
        return far + 8.0 * (max(ground) > z + 1.3) + 5.0 * (min(ground) < z - 4.2)
    return min(ways, key=cost)[1]


class Cindrath(Dragon):
    name = "Cindrath"
    title = "Cindrath, Daughter of Ash"

    def __init__(self, x: float, y: float, z: float = 0.0, arena=(170.5, 31.5, 8.0, 19.0), seed: int = 0, mind=None):
        self.mind = mind
        self.beaten = False                 # she cannot rise any more; what now is up to the hero
        super().__init__(x, y, z, arena=arena, seed=seed)
        self.hp = self.max_hp = MAX_HP
        self.size = SIZE

    def begin(self) -> None:
        """Be in the air, about her business."""
        self._set("fly")
        self.mind.begin(self)

    def reset_to_perch(self) -> None:
        super().reset_to_perch()
        if self.mind is not None:
            self.mind.reset()

    # ----------------------------------------------------------- queries
    @property
    def hittable(self) -> bool:
        return (self.state == "stunned" or self.listening) and not self.beaten

    @property
    def listening(self) -> bool:
        return getattr(self.mind, "plan", None) == "listen" and isinstance(self.mind, Duel)

    @property
    def show_bar(self) -> bool:
        return isinstance(self.mind, Duel) and self.state != "dormant" and self.mind.plan not in ("come", "wary") and not self.beaten

    @property
    def notches(self) -> tuple:
        """Where on her bar the falls are that it takes, 0..1."""
        n = math.ceil(self.max_hp / self.window - 1e-6)
        return tuple(1.0 - self.window * k / self.max_hp for k in range(n - 1, 0, -1))

    @property
    def state_label(self) -> str:
        if self.state == "stunned":
            return "Dazed - strike her head!"
        return self.mind.label if self.mind is not None else ""

    def take_damage(self, amount: float, kind: str, part: str = "body") -> float:
        if not self.hittable or amount <= 0:
            return 0.0
        if self.listening:                      # she was not even looking
            self.mind.struck = True
            dealt = min(self.hp - 1.0, amount, LISTEN_HURT)
        else:
            dealt = min(self.hp, amount * (2.0 if part == "head" else 1.0), self.window - self.stun_damage)
            self.stun_damage += dealt
        self.hp -= dealt
        self.hit_flash = 1.0
        if self.hp <= 0:
            self.beaten = True
            self._pending.append(("beaten",))
        return dealt

    # ------------------------------------------------------------ thinking
    def _think(self, dt: float, world, player, ev: list) -> None:
        st = self.state
        if self.beaten or st == "dormant":
            return
        if st == "intro":
            self._intro(ev)
        elif st == "takeoff":
            self._takeoff(dt)
            if self.state == "fly":
                self.mind.begin(self)
        elif st == "stunned":
            if self._dazed(player, ev):
                self._set("takeoff")
                ev.append(("takeoff",))
        else:
            self.mind.think(self, dt, world, player, ev)

    def move_to(self, x: float, y: float, z: float, dt: float, turn: bool = True) -> None:
        """Be there now, and look and lean the way that led there."""
        if dt > 0:
            self.vx, self.vy, self.vz = (x - self.x) / dt, (y - self.y) / dt, (z - self.z) / dt
        if turn and math.hypot(x - self.x, y - self.y) > 1e-4:
            self.yaw += _angle_diff(math.atan2(y - self.y, x - self.x), self.yaw) * min(1.0, dt * 9.0)
        self.x, self.y, self.z = x, y, z

    def _sync_colliders(self, world) -> None:
        super()._sync_colliders(world)
        p = getattr(self, "_last_player", None)
        for c in self.colliders:                # never close around somebody who stands where she falls
            if c.active and p is not None and math.hypot(p.x - c.x, p.y - c.y) < c.r + 0.3 and p.z < c.top - 0.1:
                c.active = False


# --------------------------------------------------------------------- raiding
class Raid:
    """Circle over a town; now and then burn a stripe through where somebody is, or is heading."""

    LENGTH = 30.0                 # of a stripe
    HALF = 2.2                    # half its width
    SPEED = 24.0
    RUN_UP = 17.0                 # she starts this far before the stripe
    LEAD = 7.0                    # the fire comes down this far ahead of her

    def __init__(self, centre, radius: float = 34.0, height: float = 28.0, pause: float = 9.0, first: float = 4.0, seed: int = 3):
        self.cx, self.cy = centre
        self.radius, self.height, self.pause = radius, height, pause
        self.rng = random.Random(seed)
        self.first = first
        self.stripe = None               # (x0, y0, x1, y1, half width) of the ground about to burn
        self._lure = None
        self.reset()

    def reset(self) -> None:
        self.plan, self.wait, self.stripe, self.a = "circle", self.first, None, 0.0

    @property
    def label(self) -> str:
        return ""

    @property
    def danger(self):
        """The stripe one had better not stand on."""
        return self.stripe

    def begin(self, d) -> None:
        self.plan, self.a = "circle", math.atan2(d.y - self.cy, d.x - self.cx)

    def lure(self, x: float, y: float, within: float = 1.0, along: tuple | None = None) -> None:
        """Something loud over there: that is where she goes next, ``within`` seconds.

        ``along``: which way the stripe is to run, or the other way round.
        """
        self._lure = (x, y, along)
        if self.plan == "circle":
            self.wait = min(self.wait, within)

    @property
    def lured(self) -> bool:
        return self._lure is not None

    def think(self, d, dt: float, world, player, ev: list) -> None:
        if self.plan == "circle":
            self.a += 14.0 / self.radius * dt
            d._seek(self.cx + self.radius * math.cos(self.a), self.cy + self.radius * math.sin(self.a),
                    self.height + 1.5 * math.sin(d.t * 0.6), 17.0, dt, turn=2.0)
            self.wait -= dt
            if self.wait <= 0 and (self._lure is not None or getattr(player, "alive", True)):
                self.warn(d, world, player, ev)
        elif self.plan == "approach":
            self.t += dt
            d.move_to(*over(world, d, *hermite(self.p0, self.v0, self.p1, self.v1, self.seconds, self.t), dt), dt)
            if self.t >= self.seconds:
                self.plan, self.s, self.burnt, self.hit = "run", 0.0, 0.0, False
        else:
            self._run(d, dt, world, player, ev)
        self._keep_clear(d, dt, world)

    def warn(self, d, world, player, ev: list) -> None:
        """Choose a stripe, show it, and come."""
        along = None
        if self._lure is not None:
            tx, ty, along = self._lure
            self._lure = None
        else:
            tx, ty = player.x + getattr(player, "vx", 0.0) * 0.9, player.y + getattr(player, "vy", 0.0) * 0.9
        tx, ty = min(max(tx, 4.0), world.w - 4.0), min(max(ty, 4.0), world.h - 4.0)
        n = math.hypot(tx - d.x, ty - d.y)
        ux, uy = ((tx - d.x) / n, (ty - d.y) / n) if n > 1 else (math.cos(d.yaw), math.sin(d.yaw))
        if along is not None:
            k = math.copysign(1.0 / math.hypot(*along), along[0] * ux + along[1] * uy)
            ux, uy = along[0] * k, along[1] * k
        half = self.LENGTH / 2
        self.u = ux, uy
        self.stripe = (tx - ux * half, ty - uy * half, tx + ux * half, ty + uy * half, self.HALF)
        x, y = tx - ux * (half + self.RUN_UP), ty - uy * (half + self.RUN_UP)
        self.levels = self._levels(world, x, y)
        self.p0, self.v0 = (d.x, d.y, d.z), (d.vx, d.vy, d.vz)
        self.p1, self.v1 = (x, y, self.levels[0]), (ux * self.SPEED, uy * self.SPEED, 0.0)
        self.seconds = max(2.0, math.dist(self.p0, self.p1) / 22.0)
        self.plan, self.t = "approach", 0.0
        ev.append(("warn", self.stripe))

    def _levels(self, world, x: float, y: float) -> list:
        """How high to fly along the run, every two metres: well above the roofs."""
        ux, uy = self.u
        n = int((self.LENGTH + 2 * self.RUN_UP) / 2) + 2
        tops = [max(world.height_at(x + ux * 2 * i - uy * k, y + uy * 2 * i + ux * k) for k in (-3, 0, 3)) for i in range(n)]
        high = [max(tops[max(0, i - 5):i + 6]) + 7.0 for i in range(n)]
        return [sum(high[max(0, i - 3):i + 4]) / len(high[max(0, i - 3):i + 4]) for i in range(n)]

    def _run(self, d, dt: float, world, player, ev: list) -> None:
        self.s += self.SPEED * dt
        i = min(int(self.s / 2), len(self.levels) - 2)
        z = self.levels[i] + (self.levels[i + 1] - self.levels[i]) * (self.s / 2 - i)
        x, y, _ = self.p1
        d.move_to(x + self.u[0] * self.s, y + self.u[1] * self.s, d.z + (z - d.z) * min(1.0, dt * 6.0), dt)
        done = min(self.LENGTH, self.s + self.LEAD - self.RUN_UP)        # metres of the stripe on fire
        if self.stripe is not None and done > -2.0:
            if d.breathing <= 0:
                ev.append(("breath_start",))
            d.breathing = 0.3
        if self.stripe is not None and done > self.burnt:
            x0, y0 = self.stripe[:2]
            for k in range(math.ceil(self.burnt / 2.5), math.ceil(done / 2.5)):
                ev.append(("scorch", x0 + self.u[0] * k * 2.5, y0 + self.u[1] * k * 2.5))
            along, side = beside(self.stripe, player.x, player.y)
            if (not self.hit and self.burnt - 0.6 < along < done + 0.6 and abs(side) < self.HALF + 0.2
                    and getattr(player, "alive", True) and not world.indoors(player.x, player.y, player.z + 0.1)):
                self.hit = True
                ev.append(("player_hit", RUN_DAMAGE, player.damage(RUN_DAMAGE * (1.0 - d.fire_resist))))
            self.burnt = done
        if done >= self.LENGTH and self.stripe is not None:
            self.stripe, d.breathing = None, 0.0
        if self.s >= self.LENGTH + 2 * self.RUN_UP - 2.0:
            self.plan, self.wait = "circle", self.pause * self.rng.uniform(0.85, 1.2)
            self.a = math.atan2(d.y - self.cy, d.x - self.cx) + 0.5

    @staticmethod
    def _keep_clear(d, dt: float, world) -> None:
        """Climb over what stands in the way."""
        fx, fy = math.cos(d.yaw), math.sin(d.yaw)
        top = max(world.height_at(d.x + fx * k, d.y + fy * k) for k in (0, 4, 8, 12)
                  if 0 <= d.x + fx * k < world.w and 0 <= d.y + fy * k < world.h) if (
                      0 <= d.x < world.w and 0 <= d.y < world.h) else 0.0
        if d.z < top + 4.5:
            d.z = min(top + 4.5, d.z + 16.0 * dt)
            d.vz = max(d.vz, 0.0)


# -------------------------------------------------------------------- watching
class Watch:
    """Fly up and down a road and look for somebody on it.

    Whoever she is sure of finds her on the road ahead of them: she comes down there and burns
    what lies before her, until they are back under a roof and she has lost interest.
    """

    RADIUS = 5.0                  # of the ground she sees
    SPEED = 8.0                   # of her gaze along the road
    HEIGHT = 11.0                 # low enough to be seen from the road
    PATIENCE = 0.55               # seconds in her gaze before she is sure
    DAMAGE = 36.0                 # of each ball of fire: this road is for hiding, not for running
    LINGER = 2.6                  # ... and that she goes on looking where she last saw somebody
    AHEAD, NEAR, FAR = 9, 6, 14   # metres before somebody at which she comes down: best, least and most
    COME = 1.3                    # seconds that takes
    WARN, BURN, REST = 1.1, 0.8, 1.3          # she shows where she will burn, burns it, and draws breath
    HALF, REACH = 2.4, 18.0       # half the width of that stripe, and its length
    CLOSE = 3.6                   # nobody gets nearer to her than this
    WAITS = 4.0                   # seconds that she stays once there is nobody to be seen
    label, danger = "", None

    def __init__(self, path, seed: int = 5):
        self.path = [tuple(map(float, p)) for p in path]
        self.lengths = [math.dist(a, b) for a, b in zip(self.path, self.path[1:])]
        self.length = sum(self.lengths)
        self.rng = random.Random(seed)
        self.reset()

    def reset(self) -> None:
        self.plan, self.g, self.dir, self.pause = "sweep", self.length, -1.0, 0.0
        self.s = self.g
        self.gaze = self.at(self.g)
        self.exposure = 0.0               # 0..1: how sure she is
        self.volley, self.cooldown, self.timer = 0, 0.0, 0.0
        self.at_sound, self.stay, self.waited = self.gaze, 1.6, 0.0
        self.stripe, self.burnt, self.alone, self.shoved = None, False, 0.0, 0.0
        self.doubt = self._doubt()

    def _doubt(self) -> list:
        """Where on this way along the road she will turn her head back, and from where on again."""
        if self.rng.random() < 0.35:
            return []
        at = self.length * self.rng.uniform(0.25, 0.75)
        return [at, at - self.dir * self.rng.uniform(8.0, 13.0)]

    def begin(self, d) -> None:
        pass

    def call(self, x: float, y: float) -> None:
        """Something is heard at (x, y): she hurries to look there."""
        if self.plan == "sweep":
            self.plan, self.timer, self.waited, self.at_sound, self.stay = "listen", 0.0, 0.0, (x, y), 1.6

    def lose_interest(self) -> None:
        """There is nothing here after all: she will soon be off."""
        if self.plan == "block":
            self.alone = max(self.alone, self.WAITS - 0.5)

    @property
    def on_road(self) -> bool:
        return self.plan in ("come", "block")

    def at(self, s: float) -> tuple:
        """The point ``s`` metres along the road."""
        s = min(max(s, 0.0), self.length)
        for (ax, ay), (bx, by), n in zip(self.path, self.path[1:], self.lengths):
            if s <= n:
                return ax + (bx - ax) * s / n, ay + (by - ay) * s / n
            s -= n
        return self.path[-1]

    def along(self, x: float, y: float) -> float:
        """The nearest point of the road, in metres from its start."""
        best, done = (1e9, 0.0), 0.0
        for (ax, ay), (bx, by), n in zip(self.path, self.path[1:], self.lengths):
            k = min(1.0, max(0.0, ((x - ax) * (bx - ax) + (y - ay) * (by - ay)) / (n * n)))
            best = min(best, (math.hypot(x - ax - (bx - ax) * k, y - ay - (by - ay) * k), done + k * n))
            done += n
        return best[1]

    def sees(self, d, world, player) -> bool:
        if not getattr(player, "alive", True) or world.indoors(player.x, player.y, player.z + 0.1):
            return False
        if math.hypot(player.x - self.gaze[0], player.y - self.gaze[1]) > self.RADIUS:
            return False
        return world.line_of_sight(*d.head_pos(), player.x, player.y, player.z + 1.2)

    def _room(self, world, player):
        """Where on the road ahead of somebody she can stand, as (x, y, z); None if nowhere."""
        s, roof, best = self.along(player.x, player.y), False, None
        for ahead in range(1, self.FAR + 1):
            x, y = self.at(s + ahead)
            if world.hollow[int(x), int(y)]:
                roof = True                                      # past it she bars the way on, but not the way to it
                continue
            around = [world.height_at(x + dx, y + dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1)]
            if ahead < self.NEAR or s + ahead > self.length - 1.0 or max(around) - min(around) > 0.8:
                continue
            if best is None or (roof, abs(ahead - self.AHEAD)) < best[0]:
                best = (roof, abs(ahead - self.AHEAD)), (x, y, world.height_at(x, y))
        return best and best[1]

    def think(self, d, dt: float, world, player, ev: list) -> None:
        if self.plan in ("come", "block", "leave"):
            getattr(self, "_" + self.plan)(d, dt, world, player, ev)
            return
        seen = self.sees(d, world, player)
        if self.plan == "sweep":
            if self.pause > 0:
                self.pause -= dt
            else:
                before = self.g
                self.g += self.dir * self.SPEED * dt
                if self.doubt and min(before, self.g) <= self.doubt[0] <= max(before, self.g):
                    self.doubt.pop(0)
                    self.dir, self.pause = -self.dir, 0.5
                elif not 0.0 < self.g < self.length:
                    self.g = min(max(self.g, 0.0), self.length)
                    self.dir, self.pause = -self.dir, 1.0
                    self.doubt = self._doubt()
            self._look(self.at(self.g), dt)
        elif self.plan == "listen":
            self._look(self.at_sound, dt)
            near = math.hypot(d.x - self.gaze[0], d.y - self.gaze[1]) < 13.0
            self.waited += dt
            if math.dist(self.gaze, self.at_sound) < 0.5 and (near or self.waited > 6.0):
                self.timer += dt
                if self.timer > self.stay:                       # nothing here: whoever it was has gone on, or back
                    self.plan, self.g, self.doubt = "sweep", self.along(*self.gaze), []
                    self.dir = 1.0 if (self.along(player.x, player.y) > self.g) == (self.rng.random() < 0.75) else -1.0
        else:
            self._strike(d, dt, seen, player, ev)
            self._fly(d, dt, world)
            return
        self.exposure = min(1.0, self.exposure + dt / self.PATIENCE) if seen else max(0.0, self.exposure - dt / 1.2)
        if self.exposure >= 1.0:
            ev.append(("spotted",))
            self.timer, room = 0.0, self._room(world, player)
            if room is None:
                self.plan, self.volley, self.cooldown = "strike", 4, 0.1
            else:
                self.plan, self.p0, self.v0, self.p1 = "come", (d.x, d.y, d.z), (d.vx, d.vy, d.vz), room
                return
        self._fly(d, dt, world)

    def _face(self, d, player, dt: float) -> None:
        d.yaw += _angle_diff(math.atan2(player.y - d.y, player.x - d.x), d.yaw) * min(1.0, dt * 6.0)

    def _come(self, d, dt: float, world, player, ev: list) -> None:
        """Down onto the road."""
        self.timer += dt
        d.move_to(*hermite(self.p0, self.v0, self.p1, (0.0, 0.0, -5.0), self.COME, self.timer), dt, turn=False)
        self._face(d, player, dt)
        self.gaze = player.x, player.y
        if self.timer >= self.COME:
            d.x, d.y, d.z = self.p1
            d.vx = d.vy = d.vz = 0.0
            d._set("ground")
            self.plan, self.timer, self.alone, self.stripe = "block", -0.4, 0.0, None
            ev.append(("landed",))

    def _block(self, d, dt: float, world, player, ev: list) -> None:
        """Nobody gets past.  A stripe glows, burns, and after a breath it begins again."""
        n = math.hypot(player.x - d.x, player.y - d.y)
        hidden = not player.alive or world.indoors(player.x, player.y, player.z + 0.1) or n > 24.0
        self.alone = self.alone + dt if hidden else 0.0
        self.shoved = max(0.0, self.shoved - dt)
        if n < self.CLOSE and not hidden:
            back = self.along(player.x, player.y) - 6.0                    # back the way they came, wherever they stand
            bx, by = self.at(back)
            k = math.hypot(bx - player.x, by - player.y) or 1.0
            player.vx, player.vy = (bx - player.x) / k * 9.0, (by - player.y) / k * 9.0
            if self.shoved <= 0:
                self.shoved = 1.0
                ev.append(("shoved", player.damage(10.0 * (1.0 - d.fire_resist))))
        self.timer += dt
        if self.stripe is None:
            self._face(d, player, dt)
            self.gaze = player.x, player.y
            if self.alone >= self.WAITS:
                self._up(d, world, ev)
            elif self.timer >= 0 and not hidden:
                ux, uy = (player.x - d.x) / max(n, 0.1), (player.y - d.y) / max(n, 0.1)
                self.stripe = d.x + ux * 2.0, d.y + uy * 2.0, d.x + ux * self.REACH, d.y + uy * self.REACH, self.HALF
                self.timer, self.burnt = 0.0, False
                ev.append(("warn", self.stripe))
            return
        if self.timer < self.WARN:
            return
        if d.breathing <= 0:
            ev.append(("breath_start",))
        d.breathing = 0.2
        along, side = beside(self.stripe, player.x, player.y)
        if not self.burnt and not hidden and -1.0 < along < self.REACH and abs(side) < self.HALF + 0.2:
            self.burnt = True
            ev.append(("player_hit", self.DAMAGE, player.damage(self.DAMAGE * (1.0 - d.fire_resist))))
        if self.timer >= self.WARN + self.BURN:
            self.stripe, self.timer, d.breathing = None, -self.REST, 0.0

    def _up(self, d, world, ev: list) -> None:
        self.gaze = d.x, d.y
        self.dir = 1.0                                           # on ahead: whoever hides behind her has a moment
        self.g = self.s = self.along(d.x, d.y)
        x, y = self.at(self.g + 7.0)
        self.p0, self.v0 = (d.x, d.y, d.z), (0.0, 0.0, 2.0)
        self.p1 = x, y, min(world.height_at(x, y), 12.0) + self.HEIGHT
        self.plan, self.timer, self.exposure, self.stripe, d.breathing = "leave", 0.0, 0.0, None, 0.0
        d._set("fly")
        d.flap = 1.5 * math.pi
        ev += [("takeoff",), ("gone",)]

    def _leave(self, d, dt: float, world, player, ev: list) -> None:
        self.timer += dt
        d.move_to(*hermite(self.p0, self.v0, self.p1, (4.0, 0.0, 0.0), 2.0, self.timer), dt)
        self.gaze = d.x, d.y
        if self.timer >= 2.0:
            self.plan, self.pause = "sweep", 0.0
            self.g = self.s = self.along(d.x, d.y)

    def _strike(self, d, dt: float, seen: bool, player, ev: list) -> None:
        """Throw fire for as long as she sees anybody."""
        self.timer += dt
        self.cooldown -= dt
        if seen:
            self._look((player.x, player.y), dt)
            if self.cooldown <= 0 and self.volley > 0:
                shot = d._fireball(player, 0.8)
                shot.damage = self.DAMAGE
                ev.append(("fireball", shot))
                self.volley -= 1
                self.cooldown = 0.5
        if self.timer > 3.2 or (not seen and self.timer > 1.2) or (self.volley == 0 and self.cooldown <= 0):
            self.plan, self.exposure = "listen", 0.4             # where did they go?
            self.timer, self.waited, self.at_sound, self.stay = 0.0, 0.0, self.gaze, self.LINGER

    def _look(self, at, dt: float) -> None:
        dx, dy = at[0] - self.gaze[0], at[1] - self.gaze[1]
        n = math.hypot(dx, dy)
        step = min(n, 11.0 * dt)
        if n > 1e-6:
            self.gaze = self.gaze[0] + dx / n * step, self.gaze[1] + dy / n * step

    def _fly(self, d, dt: float, world) -> None:
        want = self.along(*self.gaze) - self.dir * 9.0
        self.s += max(-13.0 * dt, min(13.0 * dt, want - self.s))
        x, y = self.at(self.s)
        z = world.height_at(x, y) if world.liquid_at(x, y) is None else 0.0
        k = min(1.0, dt * 1.8)
        d.move_to(d.x + (x - d.x) * k, d.y + (y - d.y) * k,
                  d.z + (min(z, 12.0) + self.HEIGHT + math.sin(d.t * 0.8) - d.z) * k, dt, turn=False)
        aim = math.atan2(self.gaze[1] - d.y, self.gaze[0] - d.x)
        d.yaw += _angle_diff(aim, d.yaw) * min(1.0, dt * 2.2)


# --------------------------------------------------------------------- duelling
@dataclass(eq=False)
class Stone:
    """A tower, whole or broken: the one thing that stops her."""
    x: float
    y: float
    r: float = 1.5
    broken: bool = False


class Duel:
    """Circle and throw fire, land, take aim, charge.  A charge follows a straight line."""

    HALF = 1.7                    # half the width of the stripe
    BURNS = (0, 1, 1, 2)          # stripes she burns before she lands, by falls: one new thing after each
    LISTEN = 7.0                  # seconds
    PATIENCE = 1.1                # ... before she looks for somebody from another place
    spit = 2                      # fireballs before she lands, at most
    TIMES = {"circle": (4.2, 3.4, 2.6), "aim": (1.8, 1.45, 1.2), "lock": (0.55, 0.5, 0.42), "charge": (19.0, 22.0, 25.0)}
    LABELS = {"circle": "She is choosing her line", "burn": "Get off the glowing ground!", "settle": "She is coming down!", "back": "She is coming round!",
              "aim": "She takes aim - get a tower behind you!", "lock": "NOW - step aside!", "charge": "NOW - step aside!",
              "skid": "She is turning round!", "listen": "She is listening to something", "dive": "Get off that tower!"}

    def __init__(self, stones, seed: int = 9):
        self.stones = list(stones)
        self.rng = random.Random(seed)
        self.falls = 0                    # how often she has been brought down
        self.raid = Raid((0.0, 0.0), seed=seed)     # once hurt she burns a stripe or two first
        self.sound = (0.0, 0.0)           # where the egg is
        self.listened, self.patience = False, 1.0
        self.reset()

    def reset(self) -> None:
        self.plan, self.t, self.stripe, self.baited = None, 0.0, None, False
        self.left, self.away, self.rammed, self.runs = 0, 0.0, False, 0
        self.hark = self.struck = self.again = False
        self.blind = 0.0                  # seconds since she lost sight of whom she aims at

    @property
    def label(self) -> str:
        if self.plan == "aim" and self.blind > 0.15:
            return "She cannot see you: step out, and get a tower behind you"
        if self.baited and self.plan == "aim":
            return "A tower is in her way - stand still!"
        return self.LABELS.get(self.plan, "")

    @property
    def danger(self):
        """The stripe one had better not stand on.  While she aims it follows one about, and that is as it should be."""
        return self.stripe if self.plan in ("burn", "lock", "charge") else None

    def timing(self, what: str) -> float:
        return self.TIMES[what][min(self.falls, 2)] * (self.patience if what == "aim" else 1.0)

    def begin(self, d) -> None:
        self._circle(d)
        if self.again:                                           # only to look from somewhere else
            self.again, self.seconds, self.shots, self.runs = False, 0.5, 0, 0

    # ------------------------------------------------------------ on the nest
    def beware(self, d, world, player) -> None:
        """Somebody comes with an egg in their arms and a sword on their back: she comes down to see."""
        d.vx = d.vy = 0.0
        for d.vz in (9.0, 14.0, 20.0):                           # over the edge of the nest
            spot = self._landing(d, world, player, gap=10.0)
            if spot is not None:
                break
        else:
            d._set("ground")
            self._set("wary")
            return
        d._set("fly")
        self.p0, self.v0, self.p1 = (d.x, d.y, d.z), (0.0, 0.0, d.vz), (*spot, d.floor)
        self.seconds = self._landing_time(d, self.p1)
        self._set("come")

    def _do_come(self, d, dt, world, player, ev) -> None:
        d.move_to(*hermite(self.p0, self.v0, self.p1, (0.0, 0.0, 0.0), self.seconds, self.t), dt)
        if self.t >= self.seconds:
            d.x, d.y, d.z = self.p1
            d._set("ground")
            self._set("wary")
            ev.append(("wary",))

    def rouse(self, d) -> None:
        """Enough of that."""
        if self.plan in ("come", "wary"):
            self._set(None)
            d._set("takeoff")

    def _do_wary(self, d, dt, world, player, ev) -> None:
        d.vx = d.vy = d.vz = 0.0
        d.yaw += max(-3.0 * dt, min(3.0 * dt, _angle_diff(math.atan2(player.y - d.y, player.x - d.x), d.yaw)))

    def _set(self, plan: str) -> None:
        self.plan, self.t = plan, 0.0

    def _circle(self, d, seconds: float | None = None) -> None:
        self._set("circle")
        self.stripe = None
        self.seconds = self.timing("circle") if seconds is None else seconds
        self.a = math.atan2(d.y - d.cy, d.x - d.cx)
        self.shots, self.shot_in = min(self.spit, 1 + min(self.falls, 1)), 0.9
        self.runs = self.BURNS[min(self.falls, 3)]

    def think(self, d, dt: float, world, player, ev: list) -> None:
        self.t += dt
        far = math.hypot(player.x - d.cx, player.y - d.cy) > d.radius + 14.0
        self.away = self.away + dt if far else 0.0
        if self.away > 6.0:
            d.reset_to_perch()
            ev.append(("leave",))
            return
        getattr(self, "_do_" + self.plan)(d, dt, world, player, ev)

    # ------------------------------------------------------------- in the air
    def _do_circle(self, d, dt, world, player, ev) -> None:
        R = min(d.radius - 4.5, 14.5)
        speed = 9.0 + 1.5 * min(self.falls, 2)
        self.a += speed / R * dt * d.orbit_dir
        d._seek(d.cx + R * math.cos(self.a), d.cy + R * math.sin(self.a), d.floor + 9.0 + math.sin(d.t), speed * 1.25, dt)
        alive = getattr(player, "alive", True)
        self.shot_in -= dt
        if self.shots > 0 and self.shot_in <= 0 and alive:
            ev.append(("fireball", d._fireball(player, 0.6)))
            self.shots -= 1
            self.shot_in = 0.4
        if self.t < self.seconds or not alive:
            return
        if player.z > d.floor + REFUGE:
            d._start_dive(player)                                # nobody hides on a tower
            self._set("dive")
            ev.append(("dive",))
        elif self.runs > 0 and not self._last(d):
            self._burn(d, world, player, ev)
        else:
            self._land(d, world, player)

    def _last(self, d) -> bool:
        """Is one more fall enough, and has she not listened yet?"""
        return not self.listened and d.hp <= d.window

    def _burn(self, d, world, player, ev) -> None:
        self.runs -= 1
        self._set("burn")
        self.raid.warn(d, world, player, ev)

    def _do_burn(self, d, dt, world, player, ev) -> None:
        self.raid.think(d, dt, world, player, ev)
        self.stripe = self.raid.stripe
        if self.raid.plan == "approach" or self.stripe is not None:
            return                                               # once it has burnt there is nothing more to wait for
        if self.runs > 0 and getattr(player, "alive", True):
            self._burn(d, world, player, ev)
        else:
            self._back(d)

    def _back(self, d) -> None:
        """A run ends beyond the rim: first come back over it, high enough."""
        n = math.hypot(d.x - d.cx, d.y - d.cy) or 1.0
        ux, uy = (d.x - d.cx) / n, (d.y - d.cy) / n
        self.p0, self.v0 = (d.x, d.y, d.z), (d.vx, d.vy, d.vz)
        self.p1, self.v1 = (d.cx + 7.0 * ux, d.cy + 7.0 * uy, d.floor + 13.0), (-9.0 * ux, -9.0 * uy, -5.0)
        self.seconds = max(1.6, math.dist(self.p0, self.p1) / 21.0)
        self._set("back")

    def _do_back(self, d, dt, world, player, ev) -> None:
        d.move_to(*over(world, d, *hermite(self.p0, self.v0, self.p1, self.v1, self.seconds, self.t), dt), dt)
        if self.t >= self.seconds:
            self._land(d, world, player)

    def _land(self, d, world, player) -> None:
        spot = self._landing(d, world, player)
        if spot is None:
            runs = self.runs
            self._circle(d, 1.2)
            self.runs = runs
            return
        self.p0, self.v0, self.p1 = (d.x, d.y, d.z), (d.vx, d.vy, d.vz), (*spot, d.floor)
        self.seconds = self._landing_time(d, self.p1)
        self.left = 1 if self.falls >= 2 else 0
        self.hark = self._last(d)
        self._set("settle")

    def _do_dive(self, d, dt, world, player, ev) -> None:
        d._dive(dt, world, player, ev)
        if d.state == "fly":
            self._circle(d)

    def _landing(self, d, world, player, gap: float = 17.0):
        """A clear spot with a clear line to the player and some way to go: near the rim, or as close as ``gap`` says."""
        best, want = None, gap
        rim = d.radius - 4.2
        for i in range(24 if want > 12.0 else 72):
            a, r = i * math.pi / 12, rim * (1.0, 0.7, 0.4)[i // 24]
            x, y = d.cx + r * math.cos(a), d.cy + r * math.sin(a)
            gap = math.hypot(player.x - x, player.y - y)
            if gap < 9.0 or any(math.hypot(s.x - x, s.y - y) < s.r + 2.2 for s in self.stones):
                continue
            if world.max_height_in_circle(x, y, 1.6) > d.floor + 0.3 or world.liquid_at(x, y) is not None:
                continue
            if not world.line_of_sight(x, y, d.floor + 1.5, player.x, player.y, player.z + 1.0):
                continue
            if not self._free(d, world, (x, y, d.floor)):
                continue
            score = abs(gap - want) + 0.25 * math.hypot(d.x - x, d.y - y) + self.rng.uniform(0.0, 5.0)
            if best is None or score < best[0]:
                best = (score, x, y)
        return best[1:] if best is not None else None

    @staticmethod
    def _landing_time(d, spot) -> float:
        return max(1.1, math.dist((d.x, d.y, d.z), spot) / 13.0)

    def _free(self, d, world, spot) -> bool:
        """Is there nothing between her and a landing spot?"""
        seconds = self._landing_time(d, spot)
        for i in range(1, 15):
            x, y, z = hermite((d.x, d.y, d.z), (d.vx, d.vy, d.vz), spot, (0.0, 0.0, 0.0), seconds, seconds * i / 15)
            if z < world.max_height_in_circle(x, y, 0.8) - 0.1:
                return False
        return True

    def _do_settle(self, d, dt, world, player, ev) -> None:
        d.move_to(*hermite(self.p0, self.v0, self.p1, (0.0, 0.0, 0.0), self.seconds, self.t), dt)
        if self.t >= self.seconds:
            d.x, d.y, d.z = self.p1
            if self.hark:
                self._listen(d, ev)
            else:
                self._aim(d, ev)

    def _listen(self, d, ev: list) -> None:
        """There is something she has to hear."""
        d._set("ground")
        d.vx = d.vy = d.vz = 0.0
        self.hark, self.listened, self.struck = False, True, False
        self._set("listen")
        ev.append(("listen",))

    def _do_listen(self, d, dt, world, player, ev) -> None:
        want = math.atan2(self.sound[1] - d.y, self.sound[0] - d.x)
        d.yaw += max(-2.4 * dt, min(2.4 * dt, _angle_diff(want, d.yaw)))
        if self.struck:
            ev.append(("struck",))
        elif self.t >= self.LISTEN:
            ev.append(("heard",))
        else:
            return
        self._up(d, ev)

    # ----------------------------------------------------------- on the ground
    def _aim(self, d, ev: list, share: float = 1.0) -> None:
        d._set("ground")
        d.vx = d.vy = d.vz = 0.0
        self.seconds, self.blind = self.timing("aim") * share, 0.0
        self._set("aim")
        ev.append(("aim",))

    def _do_aim(self, d, dt, world, player, ev) -> None:
        want = math.atan2(player.y - d.y, player.x - d.x)
        turn = 4.2 * dt
        d.yaw += max(-turn, min(turn, _angle_diff(want, d.yaw)))
        d.action = ("charge", max(0.05, self.seconds - self.t))
        self._line(d, world)
        lost = player.z > d.floor + REFUGE or not world.line_of_sight(d.x, d.y, d.floor + 1.5, player.x, player.y, player.z + 1.0)
        self.blind = self.blind + dt if lost else 0.0
        if self.blind > self.PATIENCE:
            self.again = player.z <= d.floor + REFUGE            # she does not charge at what she cannot see
            self._up(d, ev)
        elif self.t >= self.seconds and not lost:
            self._set("lock")
            ev.append(("lock",))

    def _up(self, d, ev: list) -> None:
        d.action, self.stripe, self.baited = None, None, False
        d.vx, d.vy = d.vx * 0.2, d.vy * 0.2
        d._set("takeoff")
        ev.append(("takeoff",))

    def _line(self, d, world) -> None:
        """Where a charge would lead, and whether there is a tower in the way."""
        ux, uy = math.cos(d.yaw), math.sin(d.yaw)
        end, wall = 0.0, 0.0
        while end < 2 * d.radius:
            x, y = d.x + ux * end, d.y + uy * end
            if end > 3.0 and math.hypot(x - d.cx, y - d.cy) > d.radius - 3.2:
                break
            # she breaks through what is thin and pulls up before what is not
            wall = wall + 0.5 if world.height_at(x, y) > d.floor + 0.5 and self._stone_at(x, y) is None else 0.0
            if wall > 2.6:
                end -= wall + 2.0
                break
            end += 0.5
        self.end, self.target = max(3.0, end), None
        for s in self.stones:
            along, side = (s.x - d.x) * ux + (s.y - d.y) * uy, (s.y - d.y) * ux - (s.x - d.x) * uy
            stop = along - math.sqrt(max(0.0, (s.r + 0.9) ** 2 - side * side))
            if along > 0 and abs(side) < s.r + 0.9 and stop < self.end + 2.5:
                self.end, self.target = stop, s
        self.baited = self.target is not None
        reach = self.end + (0.0 if self.baited else 2.0)
        self.stripe = (d.x + ux, d.y + uy, d.x + ux * reach, d.y + uy * reach, self.HALF)

    def _stone_at(self, x: float, y: float):
        return next((s for s in self.stones if abs(x - s.x) <= s.r + 0.5 and abs(y - s.y) <= s.r + 0.5), None)

    def _do_lock(self, d, dt, world, player, ev) -> None:
        d.action = ("charge", 0.05)
        if self.t >= self.timing("lock"):
            d.action = None
            d._set("dive")                                       # low over the ground, wings out
            self._set("charge")
            self.speed, self.way, self.rammed = 6.0, 0.0, False
            self.u = math.cos(d.yaw), math.sin(d.yaw)
            ev.append(("charge",))

    def _do_charge(self, d, dt, world, player, ev) -> None:
        self.speed = min(self.timing("charge"), self.speed + 70.0 * dt)
        ux, uy = self.u
        nose = 2.4                                               # her head is this far ahead of her
        step = min(self.speed * dt, max(0.0, self.end - nose - self.way))
        self.way += step
        d.move_to(d.x + ux * step, d.y + uy * step, d.z + (d.floor + 0.15 - d.z) * min(1.0, dt * 10), dt)
        d.yaw = math.atan2(uy, ux)
        px, py = player.x - d.x, player.y - d.y
        along, side = px * ux + py * uy, py * ux - px * uy
        if (not self.rammed and -1.0 < along < nose + 0.8 and abs(side) < self.HALF - 0.1 and player.z <= d.floor + REFUGE
                and getattr(player, "alive", True)):
            self.rammed = True
            ev.append(("rammed", CHARGE_DAMAGE, player.damage(CHARGE_DAMAGE)))
            away = 1.0 if side >= 0 else -1.0
            player.vx += ux * 5.0 - uy * away * 6.0
            player.vy += uy * 5.0 + ux * away * 6.0
            player.vz = max(player.vz, 5.0)
        hx, hy = d.x + ux * nose, d.y + uy * nose
        if world.height_at(hx, hy) > d.floor + 0.5 and self._stone_at(hx, hy) is None:
            ev.append(("smash", hx, hy))
        if self.way < self.end - nose - 0.01:
            return
        self.stripe = None
        if self.target is not None:
            self._crash(d, player, ev)
        elif self.left > 0:
            self.left -= 1
            d._set("ground")
            self._set("skid")
        else:
            self._up(d, ev)

    def _do_skid(self, d, dt, world, player, ev) -> None:
        d.vx = d.vy = d.vz = 0.0
        d.z = d.floor
        want = math.atan2(player.y - d.y, player.x - d.x)
        d.yaw += max(-7.0 * dt, min(7.0 * dt, _angle_diff(want, d.yaw)))
        if self.t >= 0.5:
            self._aim(d, ev, 0.6)

    def _crash(self, d, player, ev: list) -> None:
        stone, self.target = self.target, None
        ev += [("crash_stone", stone), ("crash",), ("stunned",)]
        stone.broken = True
        self.falls += 1
        if self.falls == 2:
            d.enraged = True
            ev.append(("enrage",))
        self.reset()
        d.z = d.floor
        d.vx = d.vy = d.vz = 0.0
        d.stun_time, d.stun_damage = 6.5, 0.0
        d._set("stunned")
