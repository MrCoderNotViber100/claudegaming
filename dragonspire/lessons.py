"""What a newcomer is told while playing: each move once, when it would help, and never to somebody who has done it."""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass

from .config import MANTLE_REACH, WALK_SPEED

RESTORATIVES = ("tonic", "bread", "ale")
SHOWN, REST = 8.0, 3.0         # seconds that a lesson is to be read, and before the next
TIMES = 2                      # nobody is told more often than that
WALKED, RUN = 4.0, 1.0         # metres walked, and seconds run, that show one can


@dataclass(frozen=True)
class Lesson:
    key: str
    words: str                 # what stands in [ ] is a key
    wanted: Callable           # (lessons) -> would it help now?
    hold: float = 0.0          # ... for so many seconds on end
    event: str = ""            # what the player does that shows it is known
    stat: str = ""             # ... and what counts how often that has been done


def _wall_ahead(ls) -> float:
    """How high the wall is that one stands before, looking at it; 0 if there is none."""
    p, w = ls.game.player, ls.game.world
    if not p.on_ground:
        return 0.0
    fx, fy = math.cos(p.yaw), math.sin(p.yaw)
    x, y = p.x + 0.9 * fx, p.y + 0.9 * fy
    if not (1 < x < w.w - 1 and 1 < y < w.h - 1):
        return 0.0
    return w.surface_at(x, y, p.z + 0.5) - p.z


def _beside_a_wall(ls) -> bool:
    """Running, with a wall at one's shoulder?"""
    p, w = ls.game.player, ls.game.world
    if p.speed < WALK_SPEED + 1.0 or not p.on_ground:
        return False
    fx, fy = p.vx / p.speed, p.vy / p.speed
    return any(w.surface_at(p.x + side * fy * 0.7, p.y - side * fx * 0.7, p.z + 0.5) > p.z + 2.5 for side in (-1, 1))


LESSONS = (
    Lesson("walk", "[W A S D]  walk      [Mouse]  look around", lambda ls: True, hold=0.8),
    Lesson("heal", "[Q]  drink or eat something: you are hurt", lambda ls: ls.game.player.health < 0.5 * ls.game.player.max_health
           and any(ls.game.state.count(i) for i in RESTORATIVES)),
    Lesson("roll", "Press [Ctrl] just before you land: you roll, and it does not hurt", lambda ls: ls.fell, event="roll", stat="rolls"),
    Lesson("run", "Hold [Shift] to run, while your breath lasts: the yellow bar", lambda ls: ls.knows("walk"), hold=1.5),
    Lesson("map", "[M]  the map      [J]  what there is to do", lambda ls: ls.game.state.quest_stage("main") > 1, hold=1.0),
    Lesson("up", "[Space]  at a ledge: you pull yourself up", lambda ls: 1.25 < _wall_ahead(ls) <= MANTLE_REACH + 0.6, hold=0.5, event="mantle", stat="mantles"),
    Lesson("wallrun", "Run along a wall and press [Space]: you run on the wall. [Space] again leaps off it", _beside_a_wall, hold=0.6,
           event="wallrun", stat="wallruns"),
    Lesson("wallkick", "Jump at a high wall and press [Space] again: you kick yourself higher",
           lambda ls: ls.game.state.quest_stage("main") > 1 and MANTLE_REACH + 0.6 < _wall_ahead(ls) < 5.0, hold=1.2, event="wallkick"),
)


class Lessons:
    """Watches one play, and says the next thing one might like to know."""

    def __init__(self, game):
        self.game = game
        self.showing: Lesson | None = None
        self.left, self.rest = 0.0, 0.0
        self.fell = False
        self.told: dict = {}
        self.held: dict = {}
        self.ran = 0.0
        self.start = game.player.stats["distance"]

    def knows(self, key: str) -> bool:
        return self.game.state.flag("learnt:" + key)

    def learn(self, key: str) -> None:
        self.game.state.set_flag("learnt:" + key)

    def said(self):
        """(words, how clearly to be seen 0..1), or None."""
        if self.showing is None:
            return None
        return self.showing.words, max(0.0, min(1.0, self.left * 2.5, (SHOWN - self.left) * 4.0 + 0.1))

    def update(self, dt: float, inp, events) -> None:
        self._watch(dt, inp, events)
        tale = self.game.tale
        if not self.game.settings.hints or tale is not None and (tale.stage > 5 or not self.game.state.flag("newcomer")):
            self.showing = None
            return
        if self.showing is not None:
            self.left -= dt
            if self.knows(self.showing.key):
                self.left = min(self.left, 0.4)
            if self.left <= 0:
                self.showing, self.rest = None, REST
            return
        self.rest -= dt
        for lesson in LESSONS:
            if self.knows(lesson.key) or self.told.get(lesson.key, 0) >= TIMES:
                continue
            self.held[lesson.key] = self.held.get(lesson.key, 0.0) + dt if lesson.wanted(self) else 0.0
            if self.held[lesson.key] > lesson.hold and self.rest <= 0:
                self.showing, self.left = lesson, SHOWN
                self.told[lesson.key] = self.told.get(lesson.key, 0) + 1
                self.held.clear()
                self.fell = False
                return

    def _watch(self, dt: float, inp, events) -> None:
        """What somebody has done need not be explained to them."""
        p = self.game.player
        self.fell = self.fell or "land_hard" in events
        for lesson in LESSONS:
            if lesson.event in events or p.stats.get(lesson.stat):
                self.learn(lesson.key)
        if not self.knows("walk") and p.stats["distance"] - self.start > WALKED:
            self.learn("walk")
        if not self.knows("run"):
            self.ran += dt if inp.sprint and p.speed > WALK_SPEED + 1.0 else 0.0
            if self.ran > RUN:
                self.learn("run")
