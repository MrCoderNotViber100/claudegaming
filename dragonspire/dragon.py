"""Vyrmathax the Ash-Wing: the dragon boss (pure logic, no pygame).

States: dormant -> intro -> takeoff -> fly <-> dive; a ballista bolt while airborne ->
fall -> stunned -> ground -> takeoff -> fly ...; at 0 HP -> dying -> dead.
Positions are world metres; ``z`` is the height of the dragon's feet.
"""

from __future__ import annotations

import math
import random

from .combat import Projectile
from .dragon_anim import tilt

MAX_HP = 1000.0
ENRAGE_AT = 0.35
ORBIT_ALT = 12.0              # above the arena floor
ORBIT_MAX = 15.0              # it circles no wider than this, in reach of the ballistae
BREATH_RANGE = 11.5
BREATH_HALF_ANGLE = math.radians(26)
STUN_BREAK = 200.0        # damage a stun window absorbs before the dragon throws the player off
GROUND_BOLT_MULT = 0.25   # bolts glance off a dragon on the ground: the ballistae are for the sky
GROUND_SWORD_MULT = {"head": 0.5}          # ... and so do swords while it is on its feet; elsewhere a quarter
GROUND_MAX = 40.0         # what it takes from swords before it has enough and flies up again
SPIT_RANGE = 30.0

# body-frame hit spheres per pose: (forward, side, up, radius, part)
POSE_SPHERES = {
    "stand": [(0.0, 0, 2.2, 1.6, "body"), (-1.6, 0, 2.0, 1.3, "body"), (1.0, 0, 2.4, 1.4, "body"),
              (2.1, 0, 3.5, 0.8, "neck"), (3.3, 0, 4.4, 0.9, "head"), (-3.6, 0, 1.2, 0.8, "tail")],
    # head thrust forward and down to breathe (matches the "breath" key pose in dragon_anim)
    "breath": [(0.0, 0, 2.2, 1.6, "body"), (-1.6, 0, 2.0, 1.3, "body"), (1.0, 0, 2.4, 1.4, "body"),
               (2.5, 0, 2.9, 0.8, "neck"), (3.95, 0, 2.7, 0.9, "head"), (-3.6, 0, 1.2, 0.8, "tail")],
    "fly": [(0.0, 0, 2.2, 2.0, "body"), (1.4, 0, 2.5, 1.5, "body"), (3.8, 0, 2.9, 0.9, "head"),
            (-3.5, 0, 2.0, 0.8, "tail"), (-0.6, 4.0, 3.2, 1.8, "wing"), (-0.6, -4.0, 3.2, 1.8, "wing")],
    "lying": [(0.0, 0, 1.4, 1.5, "body"), (-1.6, 0, 1.3, 1.2, "body"), (1.0, 0, 1.4, 1.3, "body"),
              (2.4, 0, 1.1, 0.7, "neck"), (3.6, 0, 0.9, 0.9, "head"), (-3.6, 0, 0.6, 0.7, "tail")],
}

LABELS = {
    "intro": "Vyrmathax awakens!",
    "fly": "Man a ballista on the towers - shoot it down!",
    "dive": "It's diving - get behind cover!",
    "fall": "Hit! It's falling!",
    "stunned": "Stunned - strike its head!",
    "ground": "Its scales turn the blade - back to the towers!",
    "takeoff": "It's taking to the air!",
    "dying": "Vyrmathax falls...",
}


def _angle_diff(a: float, b: float) -> float:
    return (a - b + math.pi) % (2 * math.pi) - math.pi


class Dragon:
    name = "Vyrmathax"
    title = "Vyrmathax, the Ash-Wing"

    def __init__(self, x: float, y: float, z: float = 0.0, arena=(170.5, 31.5, 8.0, 19.0), seed: int = 0):
        self.home = (float(x), float(y), float(z))
        self.cx, self.cy, self.floor, self.radius = (float(v) for v in arena)
        self.orbit_r = min(self.radius + 2.5, ORBIT_MAX)
        self.rng = random.Random(seed)
        self.hp = MAX_HP
        self.max_hp = MAX_HP
        self.hide = None              # its colours (see dragon_art); None is Vyrmathax' own red
        self.size = 1.0
        self.enraged = False
        self.colliders: list = []
        self._pending: list = []
        self.fire_resist = 0.0
        self.t = 0.0
        self.reset_to_perch()

    # ------------------------------------------------------------- set-up
    def reset_to_perch(self) -> None:
        """Back to the perch, keeping its wounds (the player died or fled)."""
        self.x, self.y, self.z = self.home
        self.vx = self.vy = self.vz = 0.0
        self.yaw = math.atan2(self.cy - self.y, self.cx - self.x)
        if self.hp > 0:
            self.state = "dormant"
        self.timer = 0.0
        self.orbit = math.atan2(self.y - self.cy, self.x - self.cx)
        self.orbit_dir = 1.0
        self.attack_timer = 2.5
        self.dive_timer = 9.0
        self.volley = 0
        self.volley_timer = 0.0
        self.dive = None
        self.fall = None
        self.action = None
        self.action_cd = 0.8
        self.breath_cd = 1.5
        self.breathing = 0.0
        self.stun_time = 0.0
        self.stun_damage = 0.0
        self.window = STUN_BREAK         # how much of it one stun lets through
        self.spit_cd = 2.0
        self.flap = 0.0
        self.pitch = 0.0                 # nose up (+) or down, radians
        self.roll = 0.0                  # banking, right wing down (+)
        self.spat = 0.0                  # jaws open for a moment after a fireball
        self._seen_yaw = self.yaw
        self.hit_flash = 0.0
        self.shine = 0.0              # 0..1: a light on her alone
        self.hacked = 0.0                # by swords since it last got to its feet
        self.away = 0.0
        self.death_reported = False
        for c in self.colliders:
            c.active = False

    def wake(self) -> None:
        if self.state == "dormant" and self.hp > 0:
            self._set("intro")
            self._pending.append(("roar",))

    def force_stun(self, x: float, y: float, world) -> None:
        """Put the dragon down on the ground at (x, y), stunned (tests, set pieces)."""
        self.x, self.y = float(x), float(y)
        self.z = world.height_at(x, y)
        self.vx = self.vy = self.vz = 0.0
        self.stun_time = self._stun_duration()
        self.stun_damage = 0.0
        self._set("stunned")

    # ----------------------------------------------------------- queries
    @property
    def airborne(self) -> bool:
        return self.state in ("intro", "takeoff", "fly", "dive", "fall") or (
            self.state == "dying" and self.fall is not None)

    @property
    def hittable(self) -> bool:
        return self.state not in ("dormant", "dying", "dead")

    @property
    def show_bar(self) -> bool:
        return self.state not in ("dormant", "dead")

    @property
    def state_label(self) -> str:
        if self.state == "ground" and self.breathing > 0:
            return "Fire! Get behind cover!"
        return LABELS.get(self.state, "")

    @property
    def pose(self) -> str:
        if self.state in ("stunned", "dying", "dead") and self.fall is None:
            return "lying"
        if self.state in ("dormant", "intro", "ground"):
            return "breath" if self.breathing > 0 else "stand"
        return "fly"

    def _basis(self):
        f = (math.cos(self.yaw), math.sin(self.yaw))
        r = (-f[1], f[0])
        return f, r

    def hit_spheres(self) -> list:
        f, r = self._basis()
        out = []
        for fw, sd, up, rad, part in POSE_SPHERES[self.pose]:
            if self.pitch or self.roll:
                fw, sd, up = tilt(fw, sd, up, self.pitch, self.roll)
            fw, sd, up, rad = (v * self.size for v in (fw, sd, up, rad))
            out.append((self.x + f[0] * fw + r[0] * sd, self.y + f[1] * fw + r[1] * sd, self.z + up, rad, part))
        return out

    def head_pos(self):
        for (x, y, z, _r, part) in self.hit_spheres():
            if part == "head":
                return x, y, z
        return self.x, self.y, self.z + 3.0

    def center(self):
        x, y, z, _r, _p = self.hit_spheres()[0]
        return x, y, z

    def velocity(self):
        return self.vx, self.vy, self.vz

    def breath_hits(self, world, player) -> bool:
        """Is the player inside the fire-breath cone with a clear line from the mouth?"""
        hx, hy, hz = self.head_pos()
        px, py, pz = player.x, player.y, player.z + 1.0
        dx, dy, dz = px - hx, py - hy, pz - hz
        dh = math.hypot(dx, dy)
        dist = math.sqrt(dh * dh + dz * dz)
        if dist > BREATH_RANGE:
            return False
        if dh > 0.4:
            limit = BREATH_HALF_ANGLE + (0.3 if dh < 3.0 else 0.0)
            if abs(_angle_diff(math.atan2(dy, dx), self.yaw)) > limit:
                return False
        if dz > 1.5:
            return False
        return world.line_of_sight(hx, hy, hz, px, py, pz)

    # ------------------------------------------------------------ damage
    def _stun_duration(self) -> float:
        return 4.5 if self.enraged else 6.0

    def take_damage(self, amount: float, kind: str, part: str = "body") -> float:
        if not self.hittable or amount <= 0:
            return 0.0
        mult = 2.0 if (kind == "sword" and part == "head" and self.state == "stunned") else 1.0
        if kind == "bolt" and not self.airborne:
            mult = GROUND_BOLT_MULT
        dealt = min(self.hp, amount * mult)
        if kind == "sword" and self.state in ("intro", "ground", "takeoff"):
            dealt = min(self.hp, amount * GROUND_SWORD_MULT.get(part, 0.25), max(0.0, GROUND_MAX - self.hacked))
            self.hacked += dealt
        self.hp -= dealt
        self.hit_flash = 1.0
        if self.state == "stunned":
            self.stun_damage += dealt
        if self.hp <= 0:
            self.hp = 0.0
            self._pending.append(("death",))
            if self.airborne:
                self._start_fall(None, dying=True)
            else:
                self.fall = None
            self._set("dying")
            return dealt
        if kind == "bolt" and self.airborne:
            self._start_fall(None)
            self._set("fall")
        return dealt

    # ------------------------------------------------------------ update
    def _set(self, state: str) -> None:
        self.state = state
        self.timer = 0.0
        if state == "stunned":
            self.hacked = 0.0
        if state == "takeoff":
            self.flap = 1.5 * math.pi        # wings raised, ready for the first down-beat

    def update(self, dt: float, world, player) -> list:
        ev, self._pending = self._pending, []
        self._last_player = player
        self.t += dt
        self.timer += dt
        self.hit_flash = max(0.0, self.hit_flash - dt * 4.0)
        self._ensure_colliders(world)
        if self.airborne and self.state != "intro":
            before = math.sin(self.flap)
            self.flap += dt * (7.5 if self.state == "takeoff" else 6.0)
            if before < 0 <= math.sin(self.flap):
                ev.append(("flap",))
        self._think(dt, world, player, ev)
        self._attitude(dt)
        self.spat = 0.35 if any(e[0] == "fireball" for e in ev) else max(0.0, self.spat - dt)
        self._sync_colliders(world)
        return ev

    def _intro(self, ev: list) -> None:
        if self.timer >= 2.6:
            self._set("takeoff")
            ev.append(("takeoff",))

    def _dazed(self, player, ev: list) -> bool:
        """Lying stunned; returns whether that is over."""
        broke = self.stun_damage >= self.window
        if not broke and self.timer < self.stun_time:
            return False
        ev.append(("recover",))
        if broke:
            ev.append(("shake_off", self._shake_off(player)))
        return True

    def _think(self, dt: float, world, player, ev: list) -> None:
        """What to do next, by state."""
        st = self.state
        if st == "dormant":
            pass
        elif st == "intro":
            self._intro(ev)
        elif st == "takeoff":
            self._takeoff(dt)
        elif st == "fly":
            self._fly(dt, world, player, ev)
        elif st == "dive":
            self._dive(dt, world, player, ev)
        elif st == "fall":
            self._fall(dt, world, ev)
        elif st == "stunned":
            if self._dazed(player, ev):
                self._set("ground")
                self.action = None
                self.action_cd = 0.6
                self.breath_cd = 1.2
        elif st == "ground":
            self._ground(dt, world, player, ev)
        elif st == "dying":
            if self.fall is not None:
                self._fall(dt, world, ev)
            elif self.timer >= 3.5 and not self.death_reported:
                self.death_reported = True
                self._set("dead")
                ev.append(("dead",))
        if not self.enraged and self.state != "dormant" and 0 < self.hp <= ENRAGE_AT * self.max_hp:
            self.enraged = True
            ev.append(("enrage",))
        # the fight is called off when the player runs far away
        if self.state not in ("dormant", "dying", "dead"):
            far = math.hypot(player.x - self.cx, player.y - self.cy) > self.radius + 22.0
            self.away = self.away + dt if far else 0.0
            if self.away > 5.0:
                self.reset_to_perch()
                ev.append(("leave",))

    def _attitude(self, dt: float) -> None:
        """Lean into turns and follow the flight path with the nose."""
        turn = _angle_diff(self.yaw, self._seen_yaw) / dt if dt > 0 else 0.0
        self._seen_yaw = self.yaw
        pitch = roll = 0.0
        if self.fall is not None:
            pitch, roll = -0.3, 0.45 * math.sin(self.fall["t"] * 8.0)
        elif self.state in ("fly", "dive"):
            pitch = max(-0.5, min(0.4, 0.8 * math.atan2(self.vz, max(3.0, math.hypot(self.vx, self.vy)))))
            roll = max(-0.6, min(0.6, turn * 0.42))
        elif self.state == "takeoff":
            pitch = 0.3 * min(1.0, self.timer * 2.0)
        k = 1.0 - math.exp(-(5.0 if self.airborne else 9.0) * dt)
        self.pitch += (pitch - self.pitch) * k
        self.roll += (roll - self.roll) * k
        if not self.airborne and abs(self.pitch) + abs(self.roll) < 1e-3:
            self.pitch = self.roll = 0.0

    # ---------------------------------------------------------- behaviours
    def _seek(self, tx: float, ty: float, tz: float, speed: float, dt: float, turn: float = 2.6) -> None:
        dx, dy, dz = tx - self.x, ty - self.y, tz - self.z
        d = math.sqrt(dx * dx + dy * dy + dz * dz)
        if d > 0.01:
            k = speed / d
            wx, wy, wz = dx * k, dy * k, dz * k
        else:
            wx = wy = wz = 0.0
        a = min(1.0, dt * turn)
        self.vx += (wx - self.vx) * a
        self.vy += (wy - self.vy) * a
        self.vz += (wz - self.vz) * a
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.z += self.vz * dt
        if math.hypot(self.vx, self.vy) > 0.5:
            want = math.atan2(self.vy, self.vx)
            self.yaw += _angle_diff(want, self.yaw) * min(1.0, dt * 5.0)

    def _takeoff(self, dt: float) -> None:
        self.vx *= max(0.0, 1.0 - dt * 3.0)
        self.vy *= max(0.0, 1.0 - dt * 3.0)
        self.vz = 7.0
        self.z += self.vz * dt
        self.x += self.vx * dt
        self.y += self.vy * dt
        if self.timer >= 1.1:
            self.orbit = math.atan2(self.y - self.cy, self.x - self.cx)
            self.attack_timer = 1.5
            self._set("fly")

    def _speed(self) -> float:
        return 11.0 if self.enraged else 8.5

    def _player_in_arena(self, player) -> bool:
        return math.hypot(player.x - self.cx, player.y - self.cy) < self.radius + 4.0

    def _fly(self, dt: float, world, player, ev: list) -> None:
        spd = self._speed()
        R = self.orbit_r
        self.orbit += spd / R * dt * self.orbit_dir
        tx = self.cx + R * math.cos(self.orbit)
        ty = self.cy + R * math.sin(self.orbit)
        tz = self.floor + ORBIT_ALT + 1.5 * math.sin(self.t * 0.7)
        self._seek(tx, ty, tz, spd * 1.25, dt)
        alive = getattr(player, "alive", True)
        self.attack_timer -= dt
        if self.attack_timer <= 0 and alive and self._player_in_arena(player):
            self.volley = 4 if self.enraged else 2
            self.volley_timer = 0.0
            self.attack_timer = 2.4 if self.enraged else 3.4
        if self.volley > 0:
            self.volley_timer -= dt
            if self.volley_timer <= 0:
                spread = 0.0 if self.volley == (4 if self.enraged else 2) else 1.4
                ev.append(("fireball", self._fireball(player, spread)))
                self.volley -= 1
                self.volley_timer = 0.3
        self.dive_timer -= dt
        if self.dive_timer <= 0 and alive and self._player_in_arena(player) and self.volley == 0:
            self._start_dive(player)
            ev.append(("dive",))

    def _shake_off(self, player) -> bool:
        """Battered awake: the dragon heaves up and flings away anyone close by."""
        dx, dy = player.x - self.x, player.y - self.y
        dist = math.hypot(dx, dy)
        if dist > 6.5 or player.z > self.z + 3.0 or not hasattr(player, "vx"):
            return False
        if dist < 0.1:
            dx, dy, dist = math.cos(self.yaw), math.sin(self.yaw), 1.0
        player.vx += dx / dist * 9.0
        player.vy += dy / dist * 9.0
        player.vz = max(getattr(player, "vz", 0.0), 5.0)
        return True

    def _fireball(self, player, spread: float) -> Projectile:
        hx, hy, hz = self.head_pos()
        speed, grav = 17.0, 4.0
        tx, ty, tz = player.x, player.y, player.z + 1.0
        dist = math.sqrt((tx - hx) ** 2 + (ty - hy) ** 2 + (tz - hz) ** 2)
        tof = dist / speed
        tx += getattr(player, "vx", 0.0) * tof * 0.8 + self.rng.uniform(-spread, spread)
        ty += getattr(player, "vy", 0.0) * tof * 0.8 + self.rng.uniform(-spread, spread)
        dx, dy, dz = tx - hx, ty - hy, tz - hz
        d = math.sqrt(dx * dx + dy * dy + dz * dz) or 1.0
        tof = d / speed
        return Projectile("fireball", hx, hy, hz, dx / d * speed, dy / d * speed, dz / d * speed + 0.5 * grav * tof,
                          damage=20.0, radius=0.45, gravity=grav, life=5.0, splash=2.2)

    def _start_dive(self, player) -> None:
        ax, ay = player.x, player.y
        az = max(self.floor + 4.0, player.z + 2.8)
        dx, dy = ax - self.x, ay - self.y
        l1 = max(4.0, math.hypot(dx, dy))
        ux, uy = dx / l1, dy / l1
        ex, ey = ax + ux * 8.0, ay + uy * 8.0
        # keep the climb-out inside the crater so it never flies into the cliffs
        er = math.hypot(ex - self.cx, ey - self.cy)
        lim = self.orbit_r - 0.5
        if er > lim:
            ex = self.cx + (ex - self.cx) * lim / er
            ey = self.cy + (ey - self.cy) * lim / er
        self.dive = {"start": (self.x, self.y, self.z), "aim": (ax, ay, az), "end": (ex, ey, self.floor + 10.0),
                     "s": 0.0, "l1": l1, "l2": max(2.0, math.hypot(ex - ax, ey - ay))}
        self.breathing = 0.0
        self._set("dive")

    def _dive(self, dt: float, world, player, ev: list) -> None:
        dv = self.dive
        speed = 18.0 if self.enraged else 15.0
        dv["s"] += speed * dt
        s, l1, l2 = dv["s"], dv["l1"], dv["l2"]
        sx, sy, sz = dv["start"]
        ax, ay, az = dv["aim"]
        ex, ey, ez = dv["end"]
        if s <= l1:
            k = s / l1
            nx, ny = sx + (ax - sx) * k, sy + (ay - sy) * k
            nz = sz + (az - sz) * (1 - (1 - k) ** 2)
        else:
            k = min(1.0, (s - l1) / l2)
            nx, ny = ax + (ex - ax) * k, ay + (ey - ay) * k
            nz = az + (ez - az) * k * k
        self.vx, self.vy, self.vz = (nx - self.x) / dt, (ny - self.y) / dt, (nz - self.z) / dt
        if math.hypot(nx - self.x, ny - self.y) > 1e-4:
            self.yaw = math.atan2(ny - self.y, nx - self.x)
        self.x, self.y, self.z = nx, ny, nz
        was = self.breathing > 0
        self.breathing = 1.0 if l1 - 10.0 < s < l1 + 2.0 else 0.0
        if self.breathing and not was:
            ev.append(("breath_start",))
        if self.breathing:
            self._breath_damage(dt, world, player, ev)
        if s >= l1 + l2:
            self.breathing = 0.0
            self.dive = None
            self.orbit = math.atan2(self.y - self.cy, self.x - self.cx)
            self.dive_timer = 7.0 if self.enraged else 10.0
            self.attack_timer = 2.0
            self._set("fly")

    def _breath_damage(self, dt: float, world, player, ev: list) -> None:
        if getattr(player, "alive", True) and self.breath_hits(world, player):
            dps = 38.0 if self.enraged else 30.0
            pev = player.damage(dps * dt * (1.0 - self.fire_resist))
            if pev:
                ev.append(("player_hit", dps * dt, pev))

    def _landing_spot(self, world, avoid=None, min_gap: float = 4.5):
        """A flat, dry spot in the arena for the dragon to come down on."""
        for c in self.colliders:
            c.active = False
        x0, y0 = self.x, self.y
        r0 = math.hypot(x0 - self.cx, y0 - self.cy)
        lim = self.radius - 3.5
        if r0 > lim:
            x0 = self.cx + (x0 - self.cx) * lim / r0
            y0 = self.cy + (y0 - self.cy) * lim / r0
        cands = [(x0, y0)]
        for ring in (2.0, 4.0, 6.0, 8.0):
            for k in range(12):
                a = k * math.pi / 6
                cands.append((x0 + ring * math.cos(a), y0 + ring * math.sin(a)))
        cands.append((self.cx, self.cy))
        best = None
        for (x, y) in cands:
            if math.hypot(x - self.cx, y - self.cy) > self.radius - 2.5:
                continue
            if world.max_height_in_circle(x, y, 2.4) > self.floor + 0.3:
                continue
            if any(world.liquid_at(x + ox, y + oy) is not None for ox, oy in ((0, 0), (1.5, 0), (-1.5, 0),
                                                                              (0, 1.5), (0, -1.5))):
                continue
            if avoid is not None and math.hypot(x - avoid.x, y - avoid.y) < min_gap:
                continue
            best = (x, y)
            break
        if best is None:
            best = (self.cx, self.cy)
        return best

    def _start_fall(self, player, dying: bool = False) -> None:
        self.fall = {"from": (self.x, self.y, self.z), "to": None, "t": 0.0, "dying": dying}
        self.breathing = 0.0
        self.dive = None
        self.volley = 0

    def _fall(self, dt: float, world, ev: list) -> None:
        fl = self.fall
        if fl["to"] is None:
            avoid = getattr(self, "_last_player", None)
            x, y = self._landing_spot(world, avoid)
            fl["to"] = (x, y, world.height_at(x, y))
        fl["t"] += dt
        T = 1.2
        k = min(1.0, fl["t"] / T)
        (x0, y0, z0), (x1, y1, z1) = fl["from"], fl["to"]
        nx, ny = x0 + (x1 - x0) * k, y0 + (y1 - y0) * k
        nz = z0 + (z1 - z0) * k * k
        self.vx, self.vy, self.vz = (nx - self.x) / dt, (ny - self.y) / dt, (nz - self.z) / dt
        self.x, self.y, self.z = nx, ny, nz
        if k >= 1.0:
            self.vx = self.vy = self.vz = 0.0
            self.fall = None
            ev.append(("crash",))
            if fl["dying"]:
                self.timer = 0.0
            else:
                self.stun_time = self._stun_duration()
                self.stun_damage = 0.0
                self._set("stunned")
                ev.append(("stunned",))

    def _ground(self, dt: float, world, player, ev: list) -> None:
        alive = getattr(player, "alive", True)
        dx, dy = player.x - self.x, player.y - self.y
        dist = math.hypot(dx, dy)
        ang = _angle_diff(math.atan2(dy, dx), self.yaw)
        turn = (2.4 if self.enraged else 1.7) * dt
        if self.action is None and self.breathing <= 0:
            self.yaw += max(-turn, min(turn, ang))
        self.action_cd -= dt
        self.breath_cd -= dt
        self.spit_cd -= dt
        high = player.z > self.z + 3.5                       # up on a tower, out of jaw and breath reach
        hx, hy, hz = self.head_pos()
        dhead = math.hypot(player.x - hx, player.y - hy)
        jaw_reach = -4.4 < player.z + 0.9 - hz < 2.2 and not high     # the neck lunges down, not up a tower
        tail_reach = player.z < self.z + 2.5
        if self.breathing > 0:
            self.breathing -= dt
            self.yaw += max(-turn * 0.4, min(turn * 0.4, ang))
            self._breath_damage(dt, world, player, ev)
            if self.breathing <= 0:
                self.breathing = 0.0
                self.action_cd = 0.8
                self.breath_cd = 3.5 if self.enraged else 4.5
        elif self.action is not None:
            name, left = self.action
            left -= dt
            if left > 0:
                self.action = (name, left)
            else:
                self.action = None
                self.action_cd = 0.9
                if name == "bite":
                    hit = alive and dhead < 3.4 and abs(ang) < 1.0 and jaw_reach
                    if hit:
                        pev = player.damage(18.0)
                        ev.append(("player_hit", 18.0, pev))
                    ev.append(("bite", hit))
                elif name == "tail":
                    hit = alive and dist < 6.8 and abs(ang) > 1.9 and tail_reach
                    if hit:
                        pev = player.damage(18.0)
                        ev.append(("player_hit", 18.0, pev))
                        if dist > 0.1 and hasattr(player, "vz"):
                            player.vx += dx / dist * 7.0
                            player.vy += dy / dist * 7.0
                            player.vz = max(player.vz, 4.0)
                    ev.append(("tail", hit))
                elif name == "breath":
                    self.breathing = 1.6
                    ev.append(("breath_start",))
                elif name == "spit":
                    self.spit_cd = 2.2 if self.enraged else 3.2
                    ev.append(("fireball", self._fireball(player, 0.3)))
        elif self.action_cd <= 0 and alive:
            if dist < 6.8 and abs(ang) > 1.9 and tail_reach:
                self.action = ("tail", 0.5)
                ev.append(("windup", "tail"))
            elif dhead < 3.2 and abs(ang) < 0.9 and jaw_reach:
                self.action = ("bite", 0.45)
                ev.append(("windup", "bite"))
            elif self.breath_cd <= 0 and dist < 13.0 and abs(ang) < 0.6 and not high:
                self.action = ("breath", 0.6)
                ev.append(("windup", "breath"))
            elif high and self.spit_cd <= 0 and dist < SPIT_RANGE and abs(ang) < 0.5:
                self.action = ("spit", 0.5)
                ev.append(("windup", "spit"))
        enough = self.timer >= (6.0 if self.enraged else 8.0) or self.hacked >= GROUND_MAX
        if enough and self.action is None and self.breathing <= 0:
            self._set("takeoff")
            ev.append(("takeoff",))

    # ---------------------------------------------------------- colliders
    def _ensure_colliders(self, world) -> None:
        if not self.colliders and hasattr(world, "add_collider"):
            c = world.add_collider(self.x, self.y, 1.8 * self.size, self.z + 3.0 * self.size)
            c.active = False
            self.colliders.append(c)

    def _sync_colliders(self, world) -> None:
        if not self.colliders:
            return
        c = self.colliders[0]
        grounded = self.state in ("stunned", "ground") or (self.state in ("dying", "dead") and self.fall is None)
        if grounded:
            top = self.z + (2.2 if self.pose == "lying" else 3.0) * self.size
            if abs(c.x - self.x) > 1e-3 or abs(c.y - self.y) > 1e-3 or abs(c.top - top) > 1e-3:
                world.move_collider(c, self.x, self.y, top)
            c.active = True
        else:
            c.active = False
