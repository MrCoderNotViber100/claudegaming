"""Projectiles, ballistae, sword strikes and burning ground (pure logic, no pygame)."""

from __future__ import annotations

import math

SWORD_REACH = 2.3              # metres from the eye to a hit sphere's surface
SWORD_ARC = math.cos(math.radians(65))
BOLT_SPEED = 48.0
BOLT_DAMAGE = 80.0
AIM_ASSIST = math.radians(15)


class Projectile:
    """A ballista bolt or a dragon's fireball."""

    def __init__(self, kind: str, x: float, y: float, z: float, vx: float, vy: float, vz: float,
                 damage: float, radius: float = 0.3, gravity: float = 0.0, life: float = 4.0,
                 splash: float = 0.0):
        self.kind = kind
        self.x, self.y, self.z = float(x), float(y), float(z)
        self.vx, self.vy, self.vz = float(vx), float(vy), float(vz)
        self.damage = float(damage)
        self.radius = float(radius)
        self.gravity = float(gravity)
        self.life = float(life)
        self.splash = float(splash)
        self.age = 0.0
        self.alive = True


def _segment_sphere(p0, p1, c, r):
    """Smallest t in [0, 1] where the segment p0->p1 comes within r of c, or None."""
    dx, dy, dz = p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2]
    fx, fy, fz = p0[0] - c[0], p0[1] - c[1], p0[2] - c[2]
    a = dx * dx + dy * dy + dz * dz
    b = 2 * (fx * dx + fy * dy + fz * dz)
    cc = fx * fx + fy * fy + fz * fz - r * r
    if cc <= 0:
        return 0.0
    if a < 1e-12:
        return None
    disc = b * b - 4 * a * cc
    if disc < 0:
        return None
    t = (-b - math.sqrt(disc)) / (2 * a)
    return t if 0.0 <= t <= 1.0 else None


def _world_hit(world, p0, p1):
    """Parameter where the segment first enters solid ground (or leaves the map), or None."""
    dx, dy, dz = p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2]
    n = max(1, int(math.sqrt(dx * dx + dy * dy + dz * dz) / 0.2) + 1)
    for i in range(1, n + 1):
        t = i / n
        x, y, z = p0[0] + dx * t, p0[1] + dy * t, p0[2] + dz * t
        if not (0.0 <= x < world.w and 0.0 <= y < world.h):
            return t
        if world.solid_at(x, y, z):
            return t
    return None


def _player_alive(player) -> bool:
    return player is not None and getattr(player, "alive", True)


def update_projectiles(shots: list, dt: float, world, player, dragon, fire_resist: float = 0.0) -> list:
    """Move every projectile, resolve hits and remove spent ones (in place).

    Events: ("explode", x, y, z), ("bolt_hit", part, dealt, x, y, z),
    ("bolt_stuck", x, y, z), ("player_hit", damage, player_events).
    """
    events = []
    for s in shots:
        if not s.alive:
            continue
        s.age += dt
        if s.age > s.life:
            s.alive = False
            continue
        p0 = (s.x, s.y, s.z)
        s.vz -= s.gravity * dt
        p1 = (s.x + s.vx * dt, s.y + s.vy * dt, s.z + s.vz * dt)
        hits = []
        tw = _world_hit(world, p0, p1)
        if tw is not None:
            hits.append((tw, "world", None))
        if s.kind == "bolt" and dragon is not None and dragon.hittable:
            for (cx, cy, cz, r, part) in dragon.hit_spheres():
                t = _segment_sphere(p0, p1, (cx, cy, cz), r + s.radius)
                if t is not None:
                    hits.append((t, "dragon", part))
        if s.kind == "fireball" and _player_alive(player):
            for zoff in (0.45, 1.25):
                t = _segment_sphere(p0, p1, (player.x, player.y, player.z + zoff), 0.55 + s.radius)
                if t is not None:
                    hits.append((t, "player", None))
        if not hits:
            s.x, s.y, s.z = p1
            continue
        t, what, part = min(hits, key=lambda h: h[0])
        s.x = p0[0] + (p1[0] - p0[0]) * t
        s.y = p0[1] + (p1[1] - p0[1]) * t
        s.z = p0[2] + (p1[2] - p0[2]) * t
        s.alive = False
        if s.kind == "bolt":
            if what == "dragon":
                dealt = dragon.take_damage(s.damage, "bolt", part)
                events.append(("bolt_hit", part, dealt, s.x, s.y, s.z))
            else:
                events.append(("bolt_stuck", s.x, s.y, s.z))
            continue
        # fireball: explode, hurting the player if near
        events.append(("explode", s.x, s.y, s.z))
        if _player_alive(player):
            if what == "player":
                dmg = s.damage
            else:
                d = math.sqrt((player.x - s.x) ** 2 + (player.y - s.y) ** 2 + (player.z + 0.9 - s.z) ** 2)
                dmg = s.damage * (1.0 - d / s.splash) if s.splash > 0 and d < s.splash else 0.0
            dmg *= 1.0 - fire_resist
            if dmg > 0.5:
                pev = player.damage(dmg)
                events.append(("player_hit", dmg, pev))
    shots[:] = [s for s in shots if s.alive]
    return events


class Ballista:
    """A siege crossbow on a tower top. Fire it with E; it needs time to reload."""

    RELOAD = 4.5
    BURNS = 24.0                 # seconds that nobody can use it after the dragon has set it on fire

    def __init__(self, x: float, y: float, z: float):
        self.x, self.y, self.z = float(x), float(y), float(z)
        self.cooldown = 0.0
        self.burning = 0.0
        self.yaw = 0.0

    @property
    def ready(self) -> bool:
        return self.cooldown <= 0.0 and self.burning <= 0.0

    def update(self, dt: float) -> None:
        self.cooldown = max(0.0, self.cooldown - dt)
        self.burning = max(0.0, self.burning - dt)

    def muzzle(self):
        return self.x, self.y, self.z + 1.25

    def lead(self, target, speed: float):
        """Where to aim so a bolt fired now meets the target (linear prediction)."""
        mx, my, mz = self.muzzle()
        tx, ty, tz = target.center()
        vx, vy, vz = target.velocity()
        t = 0.0
        for _ in range(3):
            px, py, pz = tx + vx * t, ty + vy * t, tz + vz * t
            t = math.sqrt((px - mx) ** 2 + (py - my) ** 2 + (pz - mz) ** 2) / speed
        return tx + vx * t, ty + vy * t, tz + vz * t + 0.5 * 2.0 * t * t

    def fire(self, yaw: float, pitch: float, target=None):
        if not self.ready:
            return None
        mx, my, mz = self.muzzle()
        d = (math.cos(yaw) * math.cos(pitch), math.sin(yaw) * math.cos(pitch), math.sin(pitch))
        if target is not None and getattr(target, "hittable", False):
            ax, ay, az = self.lead(target, BOLT_SPEED)
            to = (ax - mx, ay - my, az - mz)
            n = math.sqrt(to[0] ** 2 + to[1] ** 2 + to[2] ** 2)
            if n > 0.1:
                to = (to[0] / n, to[1] / n, to[2] / n)
                dot = max(-1.0, min(1.0, d[0] * to[0] + d[1] * to[1] + d[2] * to[2]))
                if math.acos(dot) < AIM_ASSIST:
                    d = to
        self.cooldown = self.RELOAD
        self.yaw = math.atan2(d[1], d[0])
        return Projectile("bolt", mx, my, mz, d[0] * BOLT_SPEED, d[1] * BOLT_SPEED, d[2] * BOLT_SPEED,
                          damage=BOLT_DAMAGE, radius=0.25, gravity=2.0, life=2.5)


def sword_strike(player, dragon, damage: float):
    """Swing at the dragon. Returns (hit, part, damage dealt)."""
    if dragon is None or not dragon.hittable:
        return False, None, 0.0
    ex, ey, ez = player.x, player.y, player.z + 1.5
    fx, fy = math.cos(player.yaw), math.sin(player.yaw)
    best = None
    for (cx, cy, cz, r, part) in dragon.hit_spheres():
        dx, dy, dz = cx - ex, cy - ey, cz - ez
        dist = math.sqrt(dx * dx + dy * dy + dz * dz)
        reach = dist - r
        if reach > SWORD_REACH:
            continue
        dh = math.hypot(dx, dy)
        if dh > max(0.3, r * 0.8) and (dx * fx + dy * fy) / dh < SWORD_ARC:
            continue
        score = reach - (0.6 if part == "head" else 0.0)
        if best is None or score < best[0]:
            best = (score, part)
    if best is None:
        return False, None, 0.0
    part = best[1]
    return True, part, dragon.take_damage(damage, "sword", part)


class FirePatch:
    """Burning ground left by a fireball."""

    def __init__(self, x: float, y: float, z: float, r: float = 1.3, life: float = 3.5, dps: float = 14.0):
        self.x, self.y, self.z = x, y, z
        self.r = r
        self.life = life
        self.dps = dps


def update_fire(patches: list, dt: float, player, fire_resist: float = 0.0) -> list:
    """Age the patches and burn the player standing in one. Returns the player's damage events."""
    events = []
    for f in patches:
        f.life -= dt
    patches[:] = [f for f in patches if f.life > 0]
    if not _player_alive(player):
        return events
    for f in patches:
        if math.hypot(player.x - f.x, player.y - f.y) < f.r and abs(player.z - f.z) < 0.6:
            events += player.damage(f.dps * dt * (1.0 - fire_resist))
            break
    return events
