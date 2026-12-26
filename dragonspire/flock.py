"""Edda's strays: three sheep out in the lanes, to be driven home on foot.

A sheep walks away from whoever comes near.  Get behind it and walk, and it goes where you want; run, and
it goes everywhere at once.  Near a gap in the wall of its pasture it remembers what that is for.
"""

from __future__ import annotations

import math

from .animals import Animal
from .npc import _angle_diff

PEN = (129, 142, 148, 151)                                    # her pasture, wall included
_MX, _MY = float((PEN[0] + PEN[2]) // 2), float((PEN[1] + PEN[3]) // 2)
GATES = (((_MX, PEN[1] + 0.5), (0, 1)), ((PEN[2] - 0.5, _MY), (-1, 0)), ((PEN[0] + 0.5, _MY), (1, 0)))
SPOTS = ((152.5, 135.0), (153.0, 158.0), (168.0, 130.0))      # where they stand about
KNOWS, DRIVEN = 8.0, 9.0                                      # metres to a gap it goes for; to a sheep one is driving
LOST, UNSEEN = 14.0, 40.0                                     # so far from its spot, and from the player, it comes back
PRAISE = ("That's one! Slowly, slowly!", "Two! You've a gift for this!", "Forty-five! All of them! Come here, you!")


def nearest_gate(x: float, y: float) -> tuple:
    """((x, y), the way in) of the gap in the wall nearest to a place."""
    return min(GATES, key=lambda g: math.hypot(g[0][0] - x, g[0][1] - y))


class Stray(Animal):
    def __init__(self, number: int, x: float, y: float, safe: bool = False):
        super().__init__("stray", x, y, roam=3.0, seed=90 + number)
        self.number = number
        self.spot = (x, y)
        self.safe = safe
        self.scared = False                                   # this moment
        self.bold = 0.0                                       # seconds in which it minds nobody
        self.world = None

    def update(self, dt: float, world, player=None) -> None:
        self.world = world
        self.bold = max(0.0, self.bold - dt)
        super().update(dt, world, player if self.bold <= 0 else None)
        self.fleeing = max(self.fleeing, self.bold)

    def _way(self, a: float) -> float:
        """How many metres it could go in a direction, up to three."""
        n = 1
        while n <= 6 and self._open(self.world, self.x + 0.5 * n * math.cos(a), self.y + 0.5 * n * math.sin(a)):
            n += 1
        return 0.5 * (n - 1)

    def _refuge(self, dx: float, dy: float, player) -> tuple:
        if self.safe:
            return super()._refuge(dx, dy, player)
        self.scared = True
        self.home = (self.x, self.y)                          # it lives wherever it has been driven to
        spread = 0.2 if math.hypot(player.vx, player.vy) < 4.2 else 1.2
        away = math.atan2(dy, dx) + self.rng.uniform(-spread, spread)
        (gx, gy), (ix, iy) = nearest_gate(self.x, self.y)
        tx, ty = gx - self.x, gy - self.y
        if math.hypot(tx, ty) < KNOWS and abs(_angle_diff(math.atan2(ty, tx), away)) < 1.3:
            outside = tx * ix + ty * iy                       # metres before the gap; and how far beside it
            if abs(tx * iy) + abs(ty * ix) > 0.6 and outside > 0.4:
                return gx - 1.2 * ix, gy - 1.2 * iy
            return gx + 3.0 * ix, gy + 3.0 * iy
        ways = [(self._way(a), a) for a in (away + 0.45 * k for k in range(-3, 4))]
        if max(w for w, _ in ways) < 1.0:                     # cornered: out, and be it past one's legs
            away = max((away + math.pi / 8 * k for k in range(16)), key=self._way)
            self.bold = 1.4
        else:
            away = max(ways, key=lambda w: 0.4 * w[0] + math.cos(w[1] - away))[1]
        return self.x + 3.0 * math.cos(away), self.y + 3.0 * math.sin(away)

    def settle(self) -> None:
        self.safe = True
        self.roam = 3.0
        self.home = (max(PEN[0] + 4.0, min(PEN[2] - 4.0, self.x)), max(PEN[1] + 3.5, min(PEN[3] - 3.5, self.y)))


class Flock:
    def __init__(self, game):
        self.game = game
        self.strays: list[Stray] = []
        self.bleat = 3.0

    @staticmethod
    def inside(x: float, y: float) -> bool:
        return PEN[0] + 1.2 < x < PEN[2] - 1.2 and PEN[1] + 1.2 < y < PEN[3] - 1.2

    @property
    def tame(self) -> bool:
        """They do not run from a friend."""
        return self.game.state.quest_stage("flock") >= 3

    def goal(self) -> tuple | None:
        """(x, y, what it is) of where to go next: to a stray, or with it to the gap in the wall."""
        p = self.game.player
        out = [s for s in self.strays if not s.safe]
        if not out:
            return None
        s = min(out, key=lambda s: math.hypot(s.x - p.x, s.y - p.y))
        if math.hypot(s.x - p.x, s.y - p.y) < DRIVEN:
            return (*nearest_gate(s.x, s.y)[0], "Gap in the pasture wall")
        return s.x, s.y, "A stray sheep"

    def update(self, dt: float) -> None:
        g, st = self.game, self.game.state
        self._voices(dt)
        if st.quest_stage("flock") < 1:
            return
        if not self.strays:
            self._turn_out()
        p = g.player
        for s in self.strays:
            if s.safe:
                continue
            if math.hypot(s.x - p.x, s.y - p.y) > UNSEEN and math.hypot(s.x - s.spot[0], s.y - s.spot[1]) > LOST:
                (s.x, s.y), s.target = s.spot, None
                s.home, s.z = s.spot, g.world.height_at(*s.spot)
            if not self.inside(s.x, s.y):
                continue
            s.settle()
            st.set_flag(f"stray_{s.number}")
            home = sum(q.safe for q in self.strays)
            g.add_toast(f"A stray is home ({home}/{len(self.strays)})", seconds=3.0)
            g.sfx("checkpoint")
            edda = g.npc("edda")
            if edda is not None:
                edda.say(PRAISE[home - 1], 4.5)
        if st.quest_stage("flock") == 1 and all(s.safe for s in self.strays):
            st.set_stage("flock", 2)

    def _turn_out(self) -> None:
        g = self.game
        for i, (x, y) in enumerate(SPOTS):
            safe = g.state.flag(f"stray_{i}")
            if safe:
                x, y = _MX - 2.0 + 2.0 * i, _MY + 0.5
            s = Stray(i, *g.find_spot(x, y), safe)
            s.update(0.0, g.world)
            self.strays.append(s)
        g.animals += self.strays

    def _voices(self, dt: float) -> None:
        g, p = self.game, self.game.player
        self.bleat -= dt
        for s in self.strays:
            if s.scared and self.bleat < 2.0:
                self.bleat = g.rng.uniform(2.5, 4.0)
                g.sfx_at("bleat", s.x, s.y, 0.8)
            s.scared = False
        if self.bleat <= 0:
            self.bleat = g.rng.uniform(4.0, 11.0)
            near = [a for a in g.animals if a.kind in ("sheep", "stray") and (a.x - p.x) ** 2 + (a.y - p.y) ** 2 < 25 * 25]
            if near:
                a = g.rng.choice(near)
                g.sfx_at("bleat", a.x, a.y, 0.6)
