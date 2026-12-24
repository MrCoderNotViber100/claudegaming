"""A town on fire (pure logic): the fires, the people caught above them, and one bucket."""

from __future__ import annotations

import math
from dataclasses import dataclass

START, LOST = 25.0, 100.0      # how bad it is when it begins, and when the town cannot be saved
AGAIN = 50.0                   # ... and when somebody tries once more
SPREAD = 0.016                 # added every second by each fire
JUMP, JUMP_WAIT = 6.0, 4.0     # so much worse, and it leaps to another roof; seconds between two of them
RESCUE = 4.0                   # taken off by bringing somebody down
DOUSE = 3.0                    # ... and by putting out a fire
SOAKED = 60.0                  # seconds that wet thatch does not catch again
FLAME_R, FLAME_DPS = 1.15, 15.0
CHAIN_EVERY = 5.0              # seconds a bucket chain needs for a fire


@dataclass(eq=False)
class Fire:
    x: float
    y: float
    z: float
    size: float = 3.0
    burning: bool = True
    age: float = 9.0           # seconds since it was lit
    wet: float = 0.0           # seconds until it can burn again
    fresh: bool = False        # a roof that has not caught yet
    licks: tuple = ()          # (x, y, z, size) of the flames that come out below the roof


@dataclass(eq=False)
class Soul:
    """Somebody who cannot get down alone."""
    id: str
    x: float
    y: float
    z: float
    safe: bool = False
    foot: tuple | None = None  # where the way up begins


def _near(p, things, reach: float, height: float):
    """The nearest thing in reach that is on the player's level, or None."""
    best = None
    for t in things:
        d = math.hypot(t.x - p.x, t.y - p.y)
        if d < reach and abs(t.z - p.z) < height:
            best, reach = t, d
    return best


class Blaze:
    def __init__(self, fires, souls, water):
        self.fires: list[Fire] = list(fires)
        self.souls: list[Soul] = list(souls)
        self.spots = sum(f.fresh for f in self.fires)   # roofs it can still leap to
        self.water = [tuple(w) for w in water]          # (x, y, z) of wells and butts
        self.level = START
        self.bucket = False                             # full?
        self.chains = False                             # the whole town is fetching water
        self.wait = CHAIN_EVERY
        self.jump_in = 0.0                              # seconds until fire can leap again

    # ------------------------------------------------------------ questions
    @property
    def saved(self) -> int:
        return sum(s.safe for s in self.souls)

    @property
    def all_safe(self) -> bool:
        return all(s.safe for s in self.souls)

    @property
    def burning(self) -> list:
        return [f for f in self.fires if f.burning]

    def fire_near(self, p):
        return _near(p, self.burning, 3.2, 2.2)

    def soul_near(self, p):
        return _near(p, [s for s in self.souls if not s.safe], 2.4, 1.5)

    def water_near(self, p):
        near = [w for w in self.water if math.hypot(w[0] - p.x, w[1] - p.y) < 2.4 and abs(w[2] - p.z) < 1.8]
        return min(near, key=lambda w: math.hypot(w[0] - p.x, w[1] - p.y)) if near else None

    # --------------------------------------------------------------- deeds
    def fill(self) -> None:
        self.bucket = True

    def spill(self) -> bool:
        had, self.bucket = self.bucket, False
        return had

    def douse(self, fire: Fire) -> bool:
        if not self.bucket or not fire.burning:
            return False
        self.bucket = fire.burning = False
        fire.wet = SOAKED
        self._change(-DOUSE)
        return True

    def save(self, soul: Soul) -> None:
        if not soul.safe:
            soul.safe = True
            self._change(-RESCUE)

    def scorch(self, x: float, y: float) -> None:
        """Dragon fire comes down here."""
        self._change(0.12)
        for f in self.fires:
            if not f.burning and f.wet <= 0 and math.hypot(f.x - x, f.y - y) < 2.4:
                self._light(f)

    @staticmethod
    def _light(f: Fire) -> None:
        f.burning, f.age, f.fresh = True, 0.0, False

    def _leap(self, dt: float):
        """The worse it is, the more roofs have caught.  Returns the one that catches now, if any."""
        self.jump_in -= dt
        fresh, lit = [f for f in self.fires if f.fresh], self.burning
        caught = self.spots - len(fresh)
        if not fresh or not lit or self.jump_in > 0 or self.level < START + JUMP * (caught + 1):
            return None
        self.jump_in = JUMP_WAIT
        f = min(fresh, key=lambda f: min(math.hypot(f.x - o.x, f.y - o.y) for o in lit))
        self._light(f)
        return f

    def relieve(self, by: float) -> None:
        """Help has come from outside; or, below nothing, a new misfortune."""
        self._change(-by)

    def again(self) -> None:
        self.level = min(self.level, AGAIN)

    # ---------------------------------------------------------------- time
    def _change(self, by: float) -> None:
        self.level = min(LOST, max(0.0, self.level + by))

    def update(self, dt: float, player, calm: bool = False) -> list:
        """Events: ("lost",), ("out", fire), ("caught", fire), ("burnt", player events).  ``calm``: it grows no worse for now."""
        events = []
        for f in self.fires:
            f.age += dt
            f.wet = max(0.0, f.wet - dt)
        if self.chains:
            self._change(-4.0 * dt)
            self.wait -= dt
            if self.wait <= 0 and self.burning:
                self.wait = CHAIN_EVERY
                fire = min(self.burning, key=lambda f: math.hypot(f.x - player.x, f.y - player.y))
                fire.burning = False
                events.append(("out", fire))
        elif self.level < LOST and not calm:
            self._change(SPREAD * len(self.burning) * dt)
            new = self._leap(dt)
            if new is not None:
                events.append(("caught", new))
            if self.level >= LOST:
                events.append(("lost",))
        if getattr(player, "alive", True):
            for f in self.burning:
                if math.hypot(f.x - player.x, f.y - player.y) < FLAME_R and -0.6 < player.z - f.z < 1.6:
                    events.append(("burnt", player.damage(FLAME_DPS * dt)))
                    break
        return events

    # -------------------------------------------------------------- saving
    def to_dict(self) -> dict:
        return {"level": self.level, "safe": [s.id for s in self.souls if s.safe],
                "out": [i for i, f in enumerate(self.fires) if not f.burning and not f.fresh],
                "fresh": [i for i, f in enumerate(self.fires) if f.fresh], "chains": self.chains}

    def load(self, data: dict) -> None:
        try:
            level, safe, out = float(data["level"]), set(data["safe"]), set(data["out"])
            fresh = set(data["fresh"]) if "fresh" in data else {i for i, f in enumerate(self.fires) if f.fresh}
        except (KeyError, TypeError, ValueError, OverflowError):
            return
        if not math.isfinite(level):
            return
        self.level = max(0.0, level) if level < LOST - 1.0 else AGAIN
        self.chains = bool(data.get("chains"))
        for s in self.souls:
            s.safe = s.id in safe
        for i, f in enumerate(self.fires):
            f.fresh = f.fresh and i in fresh
            f.burning = i not in out and not f.fresh
