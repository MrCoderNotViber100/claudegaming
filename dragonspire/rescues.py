"""Six people on six roofs: what keeps each of them up there, and what it takes to bring them down.

Greta will not walk through fire, Finn will not leave without his lute, Brother Anselm will not stop
before the bell has been heard, Old Tomas has to be carried, Nell's roof is giving way, and Rosalind
wants something soft to jump into.
"""

from __future__ import annotations

import math

from . import vengeance_story as words
from .sprites import SpriteInstance
from .ui.theme import ALARM, CREAM, GOLD
from .vengeance_world import BELL, CART, FALLEN, LUTE, cave_in

LATE = 10.0                        # how much worse it gets when the bakery comes down
HEARD = 6.0                        # ... and better when the farms have heard the bell


class Rescue:
    """Somebody who only has to be reached; what the others need comes on top of that."""

    def __init__(self, chapter, soul):
        self.chapter, self.soul = chapter, soul
        self.game = chapter.game
        self.lines = words.RESCUES[soul.id]
        self.asked = False                    # does one know what they want?

    # ---- to be filled in
    @property
    def ready(self) -> bool:
        """Would they come along now?"""
        return True

    def begin(self) -> None:
        """Once it is known how far this had got."""

    def update(self, dt: float) -> None:
        pass

    def things(self) -> list:
        """What there is to use: (x, y, z, reach, prompt, what is said below it, action)."""
        return []

    def marks(self) -> list:
        """What the compass should show besides: (x, y, words)."""
        return []

    def sprites(self) -> list:
        return []

    def bars(self) -> list:
        return []

    def again(self) -> None:
        """The hero has fallen and risen."""

    def to_dict(self) -> dict:
        return {}

    def load(self, data: dict) -> None:
        pass

    # ---- shared
    def call(self) -> str:
        """What they shout into the night."""
        return self.lines["ready" if self.ready else "call"]

    @property
    def person(self):
        return self.game.npc(self.soul.id)

    def near(self) -> float:
        """How far away the hero is, on the map."""
        return math.hypot(self.game.player.x - self.soul.x, self.game.player.y - self.soul.y)

    def refuse(self) -> None:
        self.asked = True
        self.game.sfx("deny", 0.5)
        if self.person is not None:
            self.person.say(self.lines["no"], 3.5)

    def bring(self) -> None:
        self.chapter.rescue(self.soul)

    def reach(self) -> list:
        """What one can do about the person themselves."""
        s, name = self.soul, words.SOUL_NAMES[self.soul.id]
        if self.ready:
            return [(s.x, s.y, s.z, 2.4, f"Bring {name} down", self.lines.get("hurry", "Before the roof goes"), self.bring)]
        return [(s.x, s.y, s.z, 2.4, self.lines["why"], self.lines["how"], self.refuse)]


class ThroughFire(Rescue):
    """Greta: what burns on her own roof has to be put out first."""
    AROUND = 6.0

    def fires(self) -> list:
        s = self.soul
        return [f for f in self.chapter.blaze.burning if abs(f.z - s.z) < 1.0 and math.hypot(f.x - s.x, f.y - s.y) < self.AROUND]

    @property
    def ready(self) -> bool:
        return not self.fires()

    def marks(self) -> list:
        return [(f.x, f.y, "") for f in self.fires()] if self.asked else []


class TheLute(Rescue):
    """Finn: it lies on the next roof."""

    def __init__(self, chapter, soul):
        super().__init__(chapter, soul)
        x, y = LUTE
        self.lute = x, y, chapter.game.world.height_at(x, y)
        self.found = False

    @property
    def ready(self) -> bool:
        return self.found

    def take_lute(self) -> None:
        self.found = True
        self.game.sfx("lute", 0.8)
        self.game.add_toast("You sling Finn's lute over your shoulder.", CREAM, 3.0)

    def things(self) -> list:
        return [] if self.found else [(*self.lute, 2.2, "Take Finn's lute", "It has seen worse nights", self.take_lute)]

    def marks(self) -> list:
        return [(*self.lute[:2], "Finn's lute")] if self.asked and not self.found else []

    def sprites(self) -> list:
        if self.found:
            return []
        x, y, z = self.lute
        glint = 0.5 + 0.5 * math.sin(self.chapter.time * 3.0)
        return [SpriteInstance(x, y, z, 0.95, self.game.prop_images["lute"][0], fullbright=glint > 0.75)]

    def to_dict(self) -> dict:
        return {"found": self.found}

    def load(self, data: dict) -> None:
        self.found = self.asked = bool(data.get("found"))


class TheBell(Rescue):
    """Brother Anselm: three strokes, so that the farms hear it.  So does she."""
    STROKES = 3
    SWING = 1.5                               # seconds until the rope can be pulled again
    HEEDS = 2.6                               # ... and until she comes for the first stroke

    def __init__(self, chapter, soul):
        super().__init__(chapter, soul)
        self.rung, self.rope = 0, 0.0

    @property
    def ready(self) -> bool:
        return self.rung >= self.STROKES

    def toll(self) -> None:
        if self.rope > 0 or self.ready:
            return
        g, s = self.game, self.soul
        self.asked = True
        self.rung, self.rope = self.rung + 1, self.SWING
        g.sfx("bell", 1.0)
        g.shake = max(g.shake, 0.25)
        if self.rung == 1:
            g.dragon.mind.lure(s.x, s.y, within=self.HEEDS)
            g.add_toast("She has turned her head. She heard that.", ALARM, 4.0)
        elif self.ready:
            self.chapter.blaze.relieve(HEARD)
            g.add_toast("Lights on the farm road! They are coming, with buckets.", GOLD, 5.0)

    def update(self, dt: float) -> None:
        self.rope = max(0.0, self.rope - dt)

    def reach(self) -> list:
        if self.ready:
            return super().reach()
        s, left = self.soul, self.STROKES - self.rung
        how = "The rope is on its way up" if self.rope > 0 else f"{('Once', 'Twice', 'Three times')[left - 1]}{' more' if self.rung else ''}, and the farms will hear it"
        return [(s.x, s.y, s.z, 2.8, self.lines["why"], how, self.toll)]

    def sprites(self) -> list:
        swing = 0.3 * math.sin(self.rope * 9.0) * self.rope
        return [SpriteInstance(BELL[0] + swing, BELL[1], self.soul.z + 0.1 * abs(swing), 2.5, self.game.fx_images["bell"], width=1.9)]

    def to_dict(self) -> dict:
        return {"rung": self.rung}

    def load(self, data: dict) -> None:
        self.rung = max(0, min(self.STROKES, int(data.get("rung", 0))))


class OnOnesBack(Rescue):
    """Old Tomas does not climb, and he does not run: he is carried all the way to the chapel.

    He weighs next to nothing, but he takes both hands.
    """
    STORY = (4.0, 19.0, 36.0)                 # after so many metres he says something
    DOOR = 6.0                                # so near the chapel he can be set down

    def __init__(self, chapter, soul):
        super().__init__(chapter, soul)
        self.carried, self.told, self.down = False, 0, 0.0

    def take(self) -> None:
        g = self.game
        self.carried, self.down, self.told = True, 0.0, 0
        self.chapter.blaze.spill()
        self.chapter.back = self
        self.chapter.tale.dismiss(self.person)
        self.chapter.tale.blink = 0.5
        g.sfx("strain", 0.6)
        g.add_toast("To the chapel with him, and mind his knees.", CREAM, 4.0)

    def again(self) -> None:
        if self.carried:
            s = self.soul
            self.carried, self.chapter.back = False, None
            self.chapter.stand(s)

    def jolt(self) -> None:
        self.chapter.tell(self.lines["ouch"], seconds=2.6)

    def update(self, dt: float) -> None:
        if not self.carried:
            return
        p = self.game.player
        if self.told < len(self.STORY) and self.near() > self.STORY[self.told]:
            self.chapter.think(self.lines["story"][self.told], seconds=5.0)
            self.told += 1
        there = math.hypot(p.x - words.REFUGE[0], p.y - words.REFUGE[1]) < self.DOOR
        self.down = self.down + dt if there and p.alive and p.on_ground and p.z < 1.0 else 0.0
        if self.down > 0.35:
            self.carried, self.chapter.back = False, None
            self.bring()

    def marks(self) -> list:
        if not self.carried:
            return []
        up_there = self.game.player.z > self.soul.z - 2.0 and self.near() < 12.0
        return [(*self.soul.foot, "The way down")] if up_there else [(*words.REFUGE, "The chapel")]

    def reach(self) -> list:
        s = self.soul
        return [] if self.carried else [(s.x, s.y, s.z, 2.4, self.lines["why"], self.lines["how"], self.take)]


class GivingWay(Rescue):
    """Nell: the bakery roof holds for so long, once somebody has come near it."""
    TIME = 30.0
    AWAKE, CLOSE, STAY = 12.0, 6.5, 4.0       # it begins when somebody is so near, or for so many seconds not far

    def __init__(self, chapter, soul):
        super().__init__(chapter, soul)
        self.left, self.fallen, self.stayed = None, False, 0.0

    def begin(self) -> None:
        if self.fallen:
            self._under_the_beams()

    def _under_the_beams(self) -> None:
        cave_in(self.game.world)
        s = self.soul
        s.x, s.y = FALLEN
        s.z = self.game.world.height_at(s.x, s.y)
        s.foot = None

    def update(self, dt: float) -> None:
        g, s = self.game, self.soul
        if self.fallen or g.player.spared or not g.player.alive:
            return
        if self.left is None:
            self.stayed = self.stayed + dt if self.near() < self.AWAKE else 0.0
            if self.near() < self.CLOSE or self.stayed > self.STAY:
                self.left = self.TIME
                g.sfx_at("crumble", s.x, s.y, 0.7)
                g.add_toast("The bakery roof is giving way under Nell!", ALARM, 4.0)
            return
        before, self.left = self.left, self.left - dt
        if int(before / 6.0) != int(self.left / 6.0):
            g.sfx_at("crumble", s.x, s.y, 0.5)
            g.particles.emit(s.x, s.y, s.z + 0.2, 16, (120, 96, 70), color_end=(60, 50, 44), speed=1.6, life=0.9, spread=1.2, up=0.8,
                             gravity=4.0, size=0.08)
        if self.left <= 0:
            x, y, z = s.x, s.y, s.z
            self.fallen = True
            g.state.set_flag("bakery_fell")
            self._under_the_beams()
            if self.person is not None:
                self.chapter.tale.move(self.person, s.x, s.y, s.z, face=math.pi / 2, job="cower")
            self.chapter.blaze.relieve(-LATE)
            g.sfx_at("crumble", x, y, 1.4)
            g.shake = max(g.shake, 1.2 if self.near() < 20 else 0.4)
            g.particles.emit(x, y, z, 90, (255, 180, 80), color_end=(90, 40, 20), speed=4.0, life=1.4, spread=1.2, up=2.6, gravity=4.0, size=0.12)
            g.add_toast("The roof is down! Nell is inside, under the beams. There is a door to the street.", ALARM, 6.0)

    def call(self) -> str:
        return self.lines["fallen"] if self.fallen else self.lines["call" if self.left is None else "ready"]

    def reach(self) -> list:
        s = self.soul
        if self.fallen:
            return [(s.x, s.y, s.z, 2.4, "Pull Nell out from under the beams", "Nothing broken but the bread", self.bring)]
        return super().reach()

    def bars(self) -> list:
        if self.left is None or self.fallen:
            return []
        return [("The bakery roof", self.left / self.TIME, (240, 150, 50) if self.left > 10 else (240, 60, 30), "Get Nell off it before it falls!")]

    def to_dict(self) -> dict:
        return {"left": self.left, "fallen": self.fallen}

    def load(self, data: dict) -> None:
        self.fallen = bool(data.get("fallen"))
        left = data.get("left")
        self.left = None if left is None else max(8.0, min(self.TIME, float(left)))


class IntoTheHay(Rescue):
    """Rosalind will not climb, but she will jump, if the hay cart stands below her."""
    SHOVE, ROLL = 1.75, 2.0                   # metres for one shove, and how fast it rolls
    HOT = 2.3                                 # nobody pushes a cart of hay any nearer to a fire
    LEAP, HEIGHT = 1.0, 2.2                   # seconds in the air, and how far up

    def __init__(self, chapter, soul):
        super().__init__(chapter, soul)
        (x0, y0), (x1, y1) = CART
        self.length = math.hypot(x1 - x0, y1 - y0)
        self.way = self.aim = 0.0             # metres it has come, and is to come
        self.wait = 0.7
        self.leap = None                      # seconds since she jumped
        self.collider = None
        self.hay = chapter.tale.ground.hay    # some of it has fallen in the lane, and burns

    @property
    def cart(self) -> tuple:
        (x0, y0), (x1, y1) = CART
        k = self.way / self.length
        return x0 + (x1 - x0) * k, y0 + (y1 - y0) * k

    @property
    def blocked(self) -> bool:
        """Is there fire just ahead?"""
        return self.hay.burning and 0.0 < self.cart[0] - self.hay.x < self.HOT

    @property
    def there(self) -> bool:
        return self.way >= self.length

    @property
    def ready(self) -> bool:
        return False                          # she comes by herself

    def begin(self) -> None:
        self.collider = self.game.world.add_collider(*self.cart, 0.7, 1.3)

    def shove(self) -> None:
        g = self.game
        x, y = self.cart
        if self.aim > self.way + 0.3:
            return
        self.asked = True
        if self.blocked:
            g.sfx("deny", 0.5)
            g.add_toast("Not through the fire. The whole cart would go up.", CREAM, 3.0)
            return
        self.aim = min(self.length, self.aim + self.SHOVE)
        g.sfx("strain", 0.45)
        g.sfx_at("stomp", x, y, 0.3)

    def update(self, dt: float) -> None:
        g, p, s = self.game, self.game.player, self.soul
        if self.way < self.aim:
            x, y = self.cart
            if p.z < 1.2 and x - 1.9 < p.x < x and abs(p.y - y) < 1.0:
                self.aim = self.way                              # somebody stands before it
                return
            if self.blocked:
                self.aim = self.way
                return
            self.way = min(self.aim, self.way + self.ROLL * dt)
            x, y = self.cart
            g.world.move_collider(self.collider, x, y)
            if g.rng.random() < dt * 14:
                g.particles.emit(x + 0.6, y, 0.6, 1, (230, 200, 110), speed=0.6, life=0.8, spread=0.3, up=0.6, gravity=3.0, size=0.05)
            return
        if not self.there or self.person is None:
            return
        self.wait -= dt
        if self.wait > 0:
            return
        who = self.person
        if self.leap is None:
            self.leap = 0.0
            who.job = "cheer"
            who.say(self.lines["leap"], 2.0)
        self.leap += dt
        x, y = self.cart
        k = min(1.0, self.leap / self.LEAP)
        who.x, who.y = s.x + (x - s.x) * k, s.y + (y - s.y) * k
        who.z = s.z + (0.9 - s.z) * k + 4.0 * self.HEIGHT * k * (1.0 - k)
        who.home = who.x, who.y
        g.world.move_collider(who.collider, who.x, who.y, who.z)
        if k >= 1.0 and self.leap - dt < self.LEAP:
            who.job = "sit"
            g.sfx_at("set_down", x, y, 1.0)
            g.particles.emit(x, y, 1.2, 70, (236, 206, 116), color_end=(170, 130, 60), speed=2.6, life=1.4, spread=0.6, up=2.4, gravity=3.0,
                             size=0.07, drag=1.0)
        if self.leap > self.LEAP + 1.0:
            self.bring()

    def push_from(self) -> bool:
        return self.game.player.x > self.cart[0] - 0.4

    def things(self) -> list:
        if self.there:
            return []
        x, y = self.cart
        how = ("Push from the other side" if not self.push_from() else "Burning hay lies in the lane. Put out the fire first" if self.blocked
               else "Under Rosalind's eaves with it")
        return [(x, y, 0.0, 2.6, "Put your shoulder to the hay cart", how, self.shove if self.push_from() else self.wrong_side)]

    def wrong_side(self) -> None:
        self.game.sfx("deny", 0.5)

    def reach(self) -> list:
        s = self.soul
        return [] if self.there else [(s.x, s.y, s.z, 2.4, self.lines["why"], self.lines["how"], self.refuse)]

    def marks(self) -> list:
        if self.there:
            return []
        return [(*self.cart, "Hay cart")] + ([(self.hay.x, self.hay.y, "")] if self.hay.burning and self.hay.x < self.cart[0] else [])

    def sprites(self) -> list:
        x, y = self.cart
        return [SpriteInstance(x, y, 0.0, 1.75, self.game.prop_images["hay_cart"][0])]

    def to_dict(self) -> dict:
        return {"way": self.way}

    def load(self, data: dict) -> None:
        self.way = self.aim = max(0.0, min(self.length, float(data.get("way", 0.0))))


RESCUES = {"greta": ThroughFire, "finn": TheLute, "monk": TheBell, "tomas": OnOnesBack, "nell": GivingWay, "rosalind": IntoTheHay}


def rescues(chapter, data) -> dict:
    """{who: their rescue}, as far as each had got."""
    out = {}
    for s in chapter.blaze.souls:
        r = out[s.id] = RESCUES[s.id](chapter, s)
        try:
            r.load(dict(data[s.id]))
        except (KeyError, TypeError, ValueError, OverflowError):
            out[s.id] = r = RESCUES[s.id](chapter, s)
        r.begin()
    return out
