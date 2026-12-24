"""An egg by the fire of the great hall: under a cloth in the first story, and there again after one ending of the second."""

from __future__ import annotations

import math

from .sprites import SpriteInstance
from .worldgen import HEARTH


class ByTheFire:
    """Something that knocks now and then, when somebody is near enough to hear it."""

    def __init__(self, game, x: float, y: float, z: float, loud: float = 0.6, first: float = 9.0, every=(16.0, 26.0), ear: float = 8.0):
        self.game = game
        self.x, self.y, self.z = x, y, z
        self.loud, self.every, self.ear = loud, every, ear
        self.wait = first
        self.jolt = 0.0

    def distance(self) -> float:
        p = self.game.player
        return math.hypot(p.x - self.x, p.y - self.y)

    def knock(self) -> None:
        self.jolt = 0.5
        self.wait = self.game.rng.uniform(*self.every)
        self.game.sfx_at("egg_knock", self.x, self.y, self.loud)

    def update(self, dt: float) -> None:
        self.jolt = max(0.0, self.jolt - dt)
        p = self.game.player
        if self.distance() < self.ear and self.game.world.indoors(p.x, p.y, p.z + 0.1):
            self.wait -= dt
            if self.wait <= 0:
                self.knock()

    def within_reach(self) -> bool:
        return self.distance() < 2.0 and abs(self.game.player.z - self.z) < 1.0


class Basket(ByTheFire):
    """The first story: nobody says what is in it."""

    def __init__(self, game, prop):
        super().__init__(game, prop.x, prop.y, prop.z, loud=0.35, first=14.0, every=(20.0, 34.0))

    def lift_the_cloth(self) -> None:
        g = self.game
        g.state.set_flag("basket")
        g.sfx("egg_stir", 0.5)
        g.add_toast("Wool, and more wool. Something in there is warm.", (236, 226, 200), 4.0)
        aldric = g.npc("aldric")
        if aldric is not None and math.hypot(aldric.x - self.x, aldric.y - self.y) < 14:
            aldric.say("Leave that be, if you please.", 4.0)


class Orphan(ByTheFire):
    """After the sword has fallen: it lies where it lay before, and somebody can knock back."""
    ANSWER = (1.5, 2.1)                       # seconds until it knocks, twice

    def __init__(self, game):
        super().__init__(game, *HEARTH, loud=0.8, first=5.0, every=(13.0, 20.0), ear=12.0)
        self.asked = None                     # seconds since somebody knocked

    def touch(self, chapter) -> None:
        g = self.game
        if self.asked is not None:
            return
        first = not g.state.flag("knocked")
        g.state.set_flag("knocked")
        self.asked, self.wait = 0.0, 30.0
        g.sfx("set_down", 0.4)
        chapter.tell("It is warm. You knock on the shell with one knuckle, twice." if first else "You knock, twice.", seconds=1.6)
        chapter.think("Something knocks back. Twice." if first else "It has learned to wait for you.", seconds=4.0)

    def update(self, dt: float) -> None:
        super().update(dt)
        if self.asked is None:
            return
        before, self.asked = self.asked, self.asked + dt
        if self.asked < 1.3 and self.game.still > self.asked - dt:                    # one looks at what one knocks on
            self.game.look_at(self.x, self.y, self.z + 0.3, dt)
        for t in self.ANSWER:
            if before < t <= self.asked:
                self.knock()
        if self.asked > self.ANSWER[-1] + 1.0:
            self.asked = None

    def sprite(self) -> SpriteInstance:
        shake = 0.05 * self.jolt * math.sin(self.jolt * 60.0)
        return SpriteInstance(self.x + shake, self.y + shake, self.z, 0.62, self.game.prop_images["dragon_egg"][0])
