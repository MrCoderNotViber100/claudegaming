"""The chapters of Dragon's Vengeance: what one does in each, and what the game shows of it."""

from __future__ import annotations

import math

from . import flames
from . import vengeance_story as words
from .blaze import Blaze
from .cindrath import Cindrath, Duel, Raid, Watch, way_out
from .combat import FirePatch
from .dragon import STUN_BREAK
from .lair import ARENA, ARENA_FLOOR, ARENA_R, NEST, NEST_FLOOR, PASS
from .light import GLOAM, NIGHT, SUNRISE
from .npc import _angle_diff
from .renderer import Beam, Decal, Glow, Stripe
from .rescues import rescues
from .sprites import SpriteInstance
from .ui.theme import ALARM, CREAM, GOLD
from .keepsakes import Orphan
from .vengeance_world import CRACKED, PYRE, ROAD_END, ROAD_START, bring_down, crumble, put_up, shatter

EGG = "dragon_egg"                            # in the pack, while it is in one's arms
SHARP = 270.0                                 # of her strength that one fall costs her, once Bram has seen to the sword
FIRE_ORANGE, SAFE_GOLD, GAZE = (255, 84, 24), (255, 214, 90), (255, 236, 170)
SHINE = (3.2, 2.5, 0.7)                       # of a tower that will stop her
PALE = (0.9, 1.1, 1.3)                        # the first of the day, on her, while she listens
SMOKE = ((64, 60, 58), (100, 96, 94))
GLOWS = 4                                     # so many fires light their surroundings: the nearest


class Chapter:
    light, music = GLOAM, "lament"
    start = (64.0, 80.0, -math.pi / 2)        # where the player begins it
    keeps_place = True                        # go on from where one saved, or from the start?
    hands_full = False                        # no running, no sword
    pace = 1.0                                # how fast one walks
    solemn = True                             # nobody waves at one
    hush = 0.0                                # 0..1: nothing but the picture on the screen
    defeat = ""                               # heading when it is lost without dying
    tips = ("Crouch (Ctrl) just before landing from a height to roll.",)
    sounds = (("bird", 0.25),)                # what one hears now and then: (sound, volume)

    def __init__(self, tale):
        self.tale = tale
        self.game = tale.game
        self.time = 0.0
        self.thoughts = []                    # [words, seconds left], one after the other
        self.heard_lines = []                 # what was called out to one, newest last

    # ---- to be filled in
    def enter(self, data: dict) -> None:
        """Set the scene; ``data`` is what :meth:`to_dict` once returned."""

    def reach(self, stage: int) -> None:
        """A stage of the quest that belongs to this chapter begins."""

    def update(self, dt: float) -> None:
        self.time += dt
        if self.thoughts:
            self.thoughts[0][1] -= dt
            if self.thoughts[0][1] <= 0:
                del self.thoughts[0]

    def player_events(self, events) -> None:
        pass

    def dragon_event(self, e) -> bool:
        return False

    def strike(self) -> bool:
        """A swing of the sword; returns whether it meant something else here."""
        return False

    def targets(self):
        """Things to use with E."""
        return ()

    def markers(self) -> list:
        return []

    def sprites(self, cam, visible) -> list:
        return []

    def decals(self) -> list:
        return []

    def bars(self) -> list:
        """For the screen: (what, how full 0..1, colour, words)."""
        return []

    def held(self):
        """What one carries: (thing, how much there is to it 0..1), or None."""
        return None

    def rise(self) -> None:
        """Back on one's feet after a defeat."""
        if self.game.dragon is not None:
            self.game.dragon.mind.reset()
            self.game.dragon.breathing = 0.0

    def to_dict(self) -> dict:
        return {}

    # ---- shared
    def egg_in_arms(self) -> str:
        """What the egg looks like in one's hands: with Mirela's sleeves round it, or without."""
        return "cloaked_egg" if self.game.state.flag("cloaked") else "egg"

    def think(self, *lines, seconds: float = 4.2) -> None:
        """Something to read at the bottom of the picture, line after line."""
        self.thoughts += [[line, seconds] for line in lines]

    def tell(self, *lines, seconds: float = 4.2) -> None:
        """The same, but now: whatever else was to be read has had its time."""
        self.thoughts.clear()
        self.think(*lines, seconds=seconds)

    def thought(self):
        """(words, how clearly to be seen 0..1), or None."""
        if not self.thoughts:
            return None
        words_, left = self.thoughts[0]
        return words_, max(0.0, min(1.0, left * 2.0))

    def danger(self):
        """The way (dx, dy) off the ground that will burn, for who stands on it."""
        g = self.game
        p, stripe = g.player, g.dragon.mind.danger if g.dragon is not None else None
        if stripe is None or not p.alive or p.spared or g.world.indoors(p.x, p.y, p.z + 0.1):
            return None
        return way_out(stripe, p.x, p.y, g.world, p.z)

    def her_mark(self) -> list:
        """Where she comes from, once she has chosen where to burn."""
        d = self.game.dragon
        return [(d.x, d.y, ALARM, "Cindrath")] if d is not None and d.mind.stripe is not None else []

    def burning_run(self, e) -> bool:
        """What it looks and sounds like when she burns a stripe of ground."""
        g, kind, d = self.game, e[0], self.game.dragon
        if kind == "warn":
            g.sfx_at("roar", d.x, d.y, 1.4)
        elif kind == "breath_start":
            g.sfx_at("breath", d.x, d.y, 1.6)
        elif kind == "player_hit":
            g._event_effects(e[2])
            g.shake = max(g.shake, 0.8)
        elif kind == "scorch":
            _, x, y = e
            z = g.world.height_at(x, y)
            if g.world.liquid_at(x, y) is None:
                g.fire_patches.append(FirePatch(x, y, z, 1.35, 6.0, 12.0))
            g.particles.emit(x, y, z + 0.4, 12, (255, 200, 90), color_end=(120, 30, 10), speed=3.4, life=0.8, spread=0.5,
                             up=1.6, gravity=2.0, size=0.11)
            if math.hypot(x - g.player.x, y - g.player.y) < 9:
                g.shake = max(g.shake, 0.5)
        else:
            return False
        return True

    def place(self, x: float, y: float, yaw: float, z: float | None = None) -> None:
        g = self.game
        p = g.player
        if z is None:
            z = g.world.max_height_in_circle(x, y, p.radius)
        p.respawn(x, y, z, yaw)
        self.remember(x, y, yaw, z)

    def remember(self, x: float, y: float, yaw: float, z: float) -> None:
        """Where one rises again."""
        self.game.respawn_point = (x, y, z, yaw)

    def her(self, x: float, y: float, z: float, mind) -> Cindrath:
        g = self.game
        g.dragon = self.tale.dress(Cindrath(x, y, z, arena=(*ARENA, ARENA_FLOOR, ARENA_R), seed=11, mind=mind))
        g.fresh_dragon_pose()
        return g.dragon

    def stripe(self) -> list:
        """The glowing ground that says where she is coming."""
        mind = self.game.dragon.mind
        if mind.stripe is None:
            return []
        gold = getattr(mind, "baited", False)
        pulse = 0.62 + 0.22 * math.sin(self.time * 9.0)
        return [Stripe(*mind.stripe[:4], mind.stripe[4], SAFE_GOLD if gold else FIRE_ORANGE, pulse, march=self.time * 7.0)]

    def unheard(self, but=None) -> list:
        """Marks for those who have something to say and have not been asked."""
        return [(n.x, n.y, (150, 200, 240), "") for n in self.game.npcs
                if n.dialogue and n is not but and not self.game.state.flag("heard:" + n.dialogue)]

    def straw(self, visible) -> list:
        """What is left of the dragon that they burned before the other one came."""
        x, y = PYRE
        return [SpriteInstance(x, y, 0.0, 1.05, self.game.prop_images["straw_dragon"][1])] if visible(x, y) else []

    def flame_glows(self, spots) -> list:
        """Light on the walls round the nearest of some fires (x, y, z, size)."""
        p = self.game.player
        near = sorted(spots, key=lambda f: (f[0] - p.x) ** 2 + (f[1] - p.y) ** 2)[:GLOWS]
        return [Glow(x, y, z + 0.8, 4.0 + 1.1 * size * (0.94 + 0.06 * math.sin(self.time * 11.0 + i * 2.1)))
                for i, (x, y, z, size) in enumerate(near) if (x - p.x) ** 2 + (y - p.y) ** 2 < 55 * 55]

    def smoke(self, dt: float, x: float, y: float, z: float, size: float, rate: float = 5.0) -> None:
        g = self.game
        if g.rng.random() < dt * rate:
            g.particles.emit(x, y, z, 1, g.light.on(SMOKE[0]), color_end=g.light.on(SMOKE[1]), speed=0.5, life=3.6, spread=size * 0.25, up=2.0,
                             size=0.32, drag=0.1)

    def lose(self, why: str) -> None:
        """Lost without dying: the town, say."""
        from .ui.screens import DeathScene
        g = self.game
        if not any(isinstance(s, DeathScene) for s in g.scenes):
            g.push_scene(DeathScene(g, self.defeat, why))


# ------------------------------------------------------------------ I. the fire
class NightOfFire(Chapter):
    """Six people on burning roofs, one bucket, and somebody up there with a grudge."""
    light, music = NIGHT, "ember"
    defeat = "Eldmoor is lost"
    tips = ("Get off the glowing ground, or get a roof over your head, before she comes down.",
            "A hard landing spills the bucket. Crouch just before you land to roll.",
            "Every fire you put out buys the others time. Rain butts stand on the roofs.",
            "The compass shows who is still up there. The rooftops are the shortest way.")
    IDLE = 7.0                                                   # so long somebody may stand on the wall before she comes for them
    sounds = (("bell", 0.5), ("bell", 0.4), ("scream", 0.3))

    def enter(self, data: dict) -> None:
        ground = self.tale.ground
        self.blaze = Blaze(ground.fires, ground.souls, ground.water)
        self.blaze.load(data)
        self.back = None                                         # whom one carries
        self.told = 0
        self.hint_in = 7.0
        self.taken = False
        self.step, self.idle = 0, 0.0                            # which scrap of red cloth comes next
        self.leapt = 0
        self.tale.cast(words.FOLK_NIGHT)
        for s in self.blaze.souls:
            if s.safe:
                self._settle(self.tale.add(s.id, words.REFUGE))
            else:
                self.stand(s)
        self.rescues = rescues(self, data.get("rescues"))
        for r in self.rescues.values():
            if not r.soul.safe:                                  # some may have come to another place
                self.tale.move(r.person, r.soul.x, r.soul.y, r.soul.z, face=r.person.facing, job="wave")
        self.place(*self.start)
        self.her(74.0, 20.0, 34.0, Raid((84.0, 72.0), radius=36.0, height=31.0, pause=8.5, first=6.0)).begin()

    def stand(self, soul) -> None:
        """Up there, waving."""
        self.tale.add(soul.id, (soul.x, soul.y), z=soul.z, job="wave", face=math.atan2(80 - soul.y, 72 - soul.x)).carries = 40.0

    @property
    def hands_full(self) -> bool:
        return self.back is not None

    @property
    def pace(self) -> float:
        return 1.0 if self.back is None else 0.78

    def _settle(self, npc) -> None:
        n = sum(s.safe for s in self.blaze.souls)
        self.tale.move(npc, words.REFUGE[0] + 1.5 * (n % 3), words.REFUGE[1] + 1.3 * (n // 3), face=-math.pi / 2,
                       job=("sit", "gaze", "sit")[n % 3])

    def reach(self, stage: int) -> None:
        g = self.game
        if stage == 1:
            g.add_toast("Get them down from the burning roofs!", GOLD, 5.0)
        elif stage == 2:
            self.blaze.chains = True
            self.blaze.spill()
            mind = g.dragon.mind
            mind.pause, mind.cx, mind.cy, mind.radius = 12.0, 56.0, 56.0, 30.0       # round the keep: she has seen him too
            x, y = self.tale.ground.pip
            if g.npc("pip") is None:
                self.tale.add("pip", (x, y), z=g.world.height_at(x, y), job="gaze", face=math.pi / 2)
            g.add_toast("That is everyone. The whole town is passing buckets.", GOLD, 5.0)
            g.add_toast("\"Pip! He's on top of the keep! He's got his KITE!\"", ALARM, 7.0)
            g.add_toast("He has tied scraps of red cloth along his way up. The first is by the chapel.", CREAM, 7.0)

    # ------------------------------------------------------------- playing
    def update(self, dt: float) -> None:
        super().update(dt)
        g, b, p = self.game, self.blaze, self.game.player
        if p.spared:                                             # she keeps her distance while people talk
            g.dragon.mind.wait = max(g.dragon.mind.wait, 3.0)
        for kind, *what in b.update(dt, p, calm=p.spared):
            if kind == "lost":
                self.lose("The fire has gone from roof to roof. You save whom you can, and begin again.")
            elif kind == "burnt":
                g._event_effects(what[0])
            elif kind == "out":
                self._hiss(what[0])
            elif kind == "caught":
                self._leapt(what[0])
        g.state.stats["saved"] = b.saved
        for f in b.burning:
            if (f.x - p.x) ** 2 + (f.y - p.y) ** 2 < 60 * 60:
                if g.rng.random() < dt * 5:
                    g.particles.emit(f.x, f.y, f.z + f.size * 0.6, 1, (255, 190, 80), color_end=(150, 40, 10), speed=0.9,
                                     life=1.8, spread=f.size * 0.3, up=2.0, size=0.05)
        g.renderer.set_embers(max(b.level / 90.0, len(b.burning) / 24.0))
        for r in self.rescues.values():
            if not r.soul.safe:
                r.update(dt)
                r.asked = r.asked or r.near() < 13.0
        self._cries(dt)
        if self.tale.stage == 1 and b.all_safe:
            self.tale.go(2)
        elif self.tale.stage == 2 and p.alive:
            self._up_the_keep(dt)
        pip = g.npc("pip")
        if (self.tale.stage == 2 and not self.taken and pip is not None and p.alive and abs(p.z - pip.z) < 2.0
                and math.hypot(p.x - pip.x, p.y - pip.y) < 4.0 and g.top_scene() is None):
            self.taken = True
            self.tale.she_takes_pip()

    def _cries(self, dt: float) -> None:
        """Whoever is nearest on a roof calls out."""
        g, p = self.game, self.game.player
        self.hint_in -= dt
        if self.hint_in > 0:
            return
        self.hint_in = 6.0
        left = [n for n in g.npcs if any(s.id == n.id and not s.safe for s in self.blaze.souls)]
        if left:
            n = min(left, key=lambda n: math.hypot(n.x - p.x, n.y - p.y))
            n.say(self.rescues[n.id].call(), 4.0)

    def _leapt(self, fire) -> None:
        """Another roof has caught."""
        g = self.game
        self.leapt += 1
        g.sfx_at("breath", fire.x, fire.y, 0.9)
        g.particles.emit(fire.x, fire.y, fire.z + 0.8, 40, (255, 190, 80), color_end=(150, 40, 10), speed=2.4, life=1.6, spread=1.2, up=2.6, size=0.09)
        if self.leapt <= 3:
            g.add_toast("The fire has leapt to another roof!", ALARM, 3.5)

    def _up_the_keep(self, dt: float) -> None:
        """From one scrap of cloth to the next, with her fire at one's heels."""
        p, way, mind = self.game.player, self.tale.ground.climb, self.game.dragon.mind
        at = next((i for i in reversed(range(len(way))) if math.hypot(way[i][0] - p.x, way[i][1] - p.y) < 3.4 and abs(way[i][2] - p.z) < 1.3), None)
        if p.z < 2.5:
            if p.on_ground:                                      # down in the street: from the beginning
                self.step = 1 if at == 0 else 0
            return
        self.idle += dt
        if at is not None and at >= self.step and at > 0:
            self.step, self.idle = at + 1, 0.0
            x, y, z = way[at]
            nx, ny = self._next()
            self.remember(x, y, math.atan2(ny - y, nx - x), z)
            if at > 1:
                mind.lure(x, y, 0.0, along=(y - ny, nx - x))
        elif self.step > 1 and self.idle > self.IDLE:
            nx, ny = self._next()
            self.idle = 0.0
            mind.lure(p.x, p.y, 0.0, along=(p.y - ny, nx - p.x + 1e-6))
        if self.step > 1 and mind.plan == "circle" and not mind.lured:
            mind.wait = max(mind.wait, 1.0)                      # she comes when somebody has passed, or lingers

    def danger(self):
        way = super().danger()
        if way is not None and self.tale.stage == 2 and self.step > 1:
            x, y = self._next()                                  # on the wall there is one way out, and that is on
            return x - self.game.player.x, y - self.game.player.y
        return way

    def _next(self) -> tuple:
        """Where the way goes on: the next scrap of cloth, and at last the boy himself."""
        way = self.tale.ground.climb
        return way[self.step][:2] if self.step < len(way) else self.tale.ground.pip

    def _hiss(self, fire) -> None:
        g = self.game
        g.sfx_at("splash", fire.x, fire.y, 0.9)
        g.particles.emit(fire.x, fire.y, fire.z + 0.8, 34, g.light.on((210, 216, 222)), color_end=g.light.on((140, 142, 146)), speed=1.4, life=1.8,
                         spread=0.5, up=2.2, size=0.22, drag=0.8)

    def rescue(self, soul) -> None:
        g, tale = self.game, self.tale
        self.blaze.save(soul)
        g.state.stats["saved"] = self.blaze.saved
        npc = g.npc(soul.id) or tale.add(soul.id, words.REFUGE)
        tale.blink = 0.7
        self._settle(npc)
        npc.barks, npc.carries = ("Thank you! Thank you!", "Is everybody down?"), 12.0
        g.add_toast(words.SOUL_THANKS[soul.id], CREAM, 5.0)
        g.callouts.append([f"{words.SOUL_NAMES[soul.id].upper()} IS SAFE", 1.6])
        g.sfx("checkpoint")
        x, y = g.find_spot(soul.x, soul.y + 6.0, 6.0)
        self.remember(x, y, -math.pi / 2, g.world.max_height_in_circle(x, y, g.player.radius))
        g.pending_autosave = g.autosave

    def douse(self, fire) -> None:
        g = self.game
        if self.blaze.douse(fire):
            self._hiss(fire)
            g.callouts.append(["FIRE OUT", 1.2])
        else:
            g.sfx("deny", 0.6)
            g.add_toast("The bucket is empty. Fill it at a rain butt, the well or the fountain.", CREAM, 3.0)

    def fill(self) -> None:
        self.game.sfx("splash", 0.6)
        self.blaze.fill()

    def player_events(self, events) -> None:
        if self.back is not None and "land_hard" in events:
            self.back.jolt()
        if any(e in ("land_hard", "splash", "death") for e in events) and self.blaze.spill():
            self.game.add_toast("The bucket spills!", CREAM, 2.5)

    def dragon_event(self, e) -> bool:
        g, kind = self.game, e[0]
        if kind == "warn" and self.told < 3:
            self.told += 1
            g.add_toast("The ground glows where her fire will fall. Get off it!", ALARM, 3.5)
        elif kind == "scorch":
            self.blaze.scorch(*e[1:])
        elif kind == "player_hit" and self.blaze.spill():
            g.add_toast("The bucket goes flying!", CREAM, 2.5)
        return self.burning_run(e)

    def rise(self) -> None:
        super().rise()
        self.blaze.again()
        self.blaze.spill()
        for r in self.rescues.values():
            r.again()

    # ------------------------------------------------------------- showing
    def targets(self):
        from .game import Interactable
        if self.hands_full or self.tale.stage == 2:
            return
        p, b = self.game.player, self.blaze
        fire, water = b.fire_near(p), b.water_near(p)

        def far(x, y) -> float:
            """Nearer, and in front of one, comes first."""
            d = math.hypot(x - p.x, y - p.y)
            return d - 0.9 * ((x - p.x) * math.cos(p.yaw) + (y - p.y) * math.sin(p.yaw)) / max(d, 0.3)
        found = []
        for r in self.rescues.values():
            for x, y, z, reach, prompt, how, action in ([] if r.soul.safe else r.reach() + r.things()):
                if math.hypot(x - p.x, y - p.y) < reach and abs(z - p.z) < 1.5:
                    found.append((far(x, y), Interactable(r.soul.id, prompt, action, how)))
        if fire is not None and b.bucket:
            found.append((far(fire.x, fire.y), Interactable("fire", "Empty the bucket on the fire", lambda: self.douse(fire))))
        if water is not None and not b.bucket:
            found.append((far(*water[:2]), Interactable("water", "Fill the bucket", self.fill)))
        for _, target in sorted(found, key=lambda f: f[0]):
            yield target
        if fire is not None and not b.bucket:
            yield Interactable("fire", "Fire! You need water", lambda: self.douse(fire), "Wells, the fountain and rain butts")

    def markers(self) -> list:
        g, p = self.game, self.game.player
        if self.tale.stage == 2:
            x, y = self.tale.ground.pip
            if self.step >= len(self.tale.ground.climb):
                return [(x, y, GOLD, "Pip"), *self.her_mark()]
            return [(*self._next(), GOLD, "The way up to Pip" if self.step == 0 else "The way up"), (x, y, (240, 90, 80), ""), *self.her_mark()]
        left = sorted((s for s in self.blaze.souls if not s.safe), key=lambda s: math.hypot(s.x - p.x, s.y - p.y))
        out = []
        for i, s in enumerate(left):
            x, y, name = s.x, s.y, words.SOUL_NAMES[s.id]
            if i == 0 and s.foot is not None and p.z < s.z - 1.8 and math.hypot(x - p.x, y - p.y) < 30:
                (x, y), name = s.foot, f"{name}: the way up"
            out.append((x, y, GOLD if i == 0 else (240, 170, 90), name if i == 0 else ""))
        if self.back is not None:
            out.clear()
        for r in self.rescues.values():
            if r.asked and not r.soul.safe and (r.near() < 26.0 if self.back is None else r is self.back):
                out += [(x, y, (250, 224, 150), name) for x, y, name in r.marks()]
        if not self.blaze.bucket and g.player.alive and self.back is None:
            x, y, _ = min(self.blaze.water, key=lambda w: math.hypot(w[0] - p.x, w[1] - p.y))
            out.append((x, y, (110, 170, 230), ""))
        return out + self.her_mark()

    def sprites(self, cam, visible) -> list:
        g, out = self.game, []
        for i, f in enumerate(self.blaze.fires):
            if f.burning and visible(f.x, f.y):
                k = min(1.0, 0.2 + 0.4 * f.age)
                out += flames.fire(g, f, i, self.time, cam, k)
                if (f.x - cam.x) ** 2 + (f.y - cam.y) ** 2 < 45 * 45:
                    out += flames.licks(g, f, i, self.time, k)
                out.append(flames.smoke(g, f.x, f.y, f.z + 0.5 * f.size, 3.4 * f.size * k, i, self.time))
        if self.tale.stage == 2:
            cloth = g.fx_images["red_cloth"]
            out += [SpriteInstance(x, y, z, 1.5, cloth, fullbright=True) for x, y, z in self.tale.ground.climb if visible(x, y)]
        return out + self.straw(visible) + [s for r in self.rescues.values() for s in r.sprites() if visible(s.x, s.y)]

    def decals(self) -> list:
        fires = [(f.x, f.y, f.z, f.size) for f in self.blaze.burning] + [(f.x, f.y, f.z, 1.4) for f in self.game.fire_patches]
        return self.flame_glows(fires) + self.stripe()

    def bars(self) -> list:
        b = self.blaze
        if self.tale.stage == 2:
            return []
        out = [("The blaze", b.level / 100.0, (230, 96, 24) if b.level < 75 else (240, 40, 20),
                "The town is burning down!" if b.level >= 75 else f"{len(b.burning)} fires burning")]
        return out + [bar for r in self.rescues.values() if not r.soul.safe for bar in r.bars()]

    def held(self):
        if self.tale.stage == 2:
            return None                                          # both hands for the wall
        return ("tomas", 0.0) if self.back is not None else ("bucket", float(self.blaze.bucket))

    def to_dict(self) -> dict:
        return {**self.blaze.to_dict(), "rescues": {name: r.to_dict() for name, r in self.rescues.items()}}


# ------------------------------------------------------------------ II. counsel
class QuietHour(Chapter):
    """Smoke and embers.  Everybody has an opinion about what the sword is for."""
    light, music = GLOAM, "lament"
    start = (64.0, 82.0, -math.pi / 2)
    hands_full = True
    tips = ("Sister Maeve can see to your wounds.",)

    def enter(self, data: dict) -> None:
        g = self.game
        g.dragon = None
        g.state.items[EGG] = 1
        for f in self.tale.ground.fires:
            f.burning = False
        self.tale.cast(words.FOLK_QUIET)
        self.place(*self.start)

    def reach(self, stage: int) -> None:
        self.game.add_toast("Hear them out, if you like. Captain Hilde waits at the north gate.", CREAM, 7.0)

    def update(self, dt: float) -> None:
        super().update(dt)
        g, p = self.game, self.game.player
        for _, f in self.tale.ground.roofs():
            if (f.x - p.x) ** 2 + (f.y - p.y) ** 2 < 55 * 55:
                self.smoke(dt, f.x, f.y, f.z + 0.3, 2.0, 4.0)
        if g.rng.random() < dt * 5:
            a, r = g.rng.uniform(0, math.tau), g.rng.uniform(2, 12)
            g.particles.emit(p.x + r * math.cos(a), p.y + r * math.sin(a), p.z + g.rng.uniform(0.5, 4.0), 1, (255, 150, 60),
                             color_end=(110, 40, 20), speed=0.4, life=2.6, spread=0.2, up=0.5, size=0.03)

    def held(self):
        return self.egg_in_arms(), 0.0

    def sprites(self, cam, visible) -> list:
        return self.straw(visible)

    def markers(self) -> list:
        h = self.game.npc("hilde")
        out = [(h.x, h.y, GOLD, "Captain Hilde")] if h is not None else []
        return out + self.unheard(h)


# ------------------------------------------------------------------ III. the pass
class AshenPass(Chapter):
    """With the egg, from shelter to shelter, while she searches the road."""
    light, music = GLOAM, "hush"
    start = (87.5, 31.0, 0.0)
    keeps_place = False
    hands_full = True
    pace = 0.8
    tips = ("The light on the ground is where she is looking. Go when it has gone by.",
            "She cannot see you under the wardens' stone roofs.",
            "Hum to the egg under a roof, just before you go: it will keep still for a while.",
            "When the egg knocks she comes to look. Be under a roof by then.",
            "If she sees you she comes down on the road. Nobody gets past her: go back under a roof and hum.")
    KNOCK = (12.0, 16.0)                      # seconds from one knock to the next
    STIR = 3.0                                # ... of which the egg can be felt stirring
    HUM = 1.8                                 # it takes so long to calm it
    CALM = 16.0                               # ... and then it keeps still for so long
    HOLDS = 9.0                               # seconds that the cracked roof stays up once somebody is under it

    def enter(self, data: dict) -> None:
        g, ground = self.game, self.tale.ground
        g.state.items[EGG] = 1
        self.tale.cast({k: v for k, v in words.FOLK_QUIET.items() if k in ("hilde", "guard_n", "wren", "washer")})
        g.npc("hilde").dialogue = ""
        g.npc("hilde").barks = ("Go quietly.", "Bring him down.")
        self.reached = -1
        self.knock_in = 14.0
        self.knocked = False
        self.stirring = False
        self.hummed = set()                                      # under which roofs one has
        self.humming = None                                      # (seconds to go, where)
        self.roof = None                                         # seconds that the cracked roof has left
        mind = Watch([ROAD_START, *[p for p in PASS if ROAD_START[0] < p[0] < ROAD_END[0]], ROAD_END])
        if g.state.flag("cloaked"):
            mind.PATIENCE, mind.RADIUS = mind.PATIENCE * 1.5, mind.RADIUS * 0.7
        d = self.her(140.0, 31.0, 26.0, mind)
        d.begin()
        n = data.get("shelter")
        if data and isinstance(n, int) and 0 <= n < len(ground.shelters):
            self.reached = n
            s = ground.shelters[n]
            self.place(s.x, s.y, 0.0, s.z)
        elif data:
            self.place(*self.start)
        else:
            x, y, yaw = self.start
            self.remember(x, y, yaw, g.world.surface_at(x, y, 0.0))

    def reach(self, stage: int) -> None:
        g = self.game
        g.add_toast("The egg is warm, and heavier than it looks. No running.", GOLD, 6.0)
        g.add_toast("Where the light is, she is looking.", CREAM, 7.0)

    def update(self, dt: float) -> None:
        super().update(dt)
        g, p, ground = self.game, self.game.player, self.tale.ground
        self.knocked = False
        if not p.alive or g.top_scene() is not None:
            return
        on_road = p.x > ROAD_START[0] and p.y < 40
        if on_road:
            self._egg(dt)
        s = ground.shelter_at(p.x, p.y, p.z)
        if s is not None and ground.shelters.index(s) > self.reached:
            self.reached = ground.shelters.index(s)
            self.remember(s.x, s.y, 0.0, s.z)
            g.sfx("checkpoint", 0.7)
            g.callouts.append([f"SHELTER {self.reached + 1}/{len(ground.shelters)}", 1.6])
            g.pending_autosave = g.autosave
        self._hum(dt)
        self._cracked_roof(dt, s)
        if p.x > ROAD_END[0] and p.y < 40:                       # the fields lie east of there as well
            self.tale.go(5)

    def _hum(self, dt: float) -> None:
        if self.humming is None:
            return
        g, p = self.game, self.game.player
        left, x, y, i = self.humming
        if math.hypot(p.x - x, p.y - y) > 0.8:
            self.humming = None
            return
        left -= dt
        self.humming = left, x, y, i
        if left <= 0:
            self.humming, self.stirring = None, False
            self.knock_in = self.CALM
            self.hummed.add(i)
            g.dragon.mind.lose_interest()
            g.particles.emit(p.x + 0.5 * math.cos(p.yaw), p.y + 0.5 * math.sin(p.yaw), p.z + 1.1, 8, (255, 214, 130),
                             color_end=(170, 90, 40), speed=0.3, life=1.4, spread=0.2, up=0.4, size=0.025)
            self.tell("It keeps still, as if it were listening. Now would be the time to go.", seconds=3.5)

    def hum(self, i: int) -> None:
        if self.humming is None:
            p = self.game.player
            self.humming = self.HUM, p.x, p.y, i
            self.game.sfx("hum", 0.7)

    def read(self, i: int) -> None:
        self.game.state.set_flag(f"mark:{i}")
        self.game.sfx("page", 0.5)
        self.tell(words.MARKS[i], seconds=7.0)

    def targets(self):
        from .game import Interactable
        g, p, shelters = self.game, self.game.player, self.tale.ground.shelters
        s = shelters.index(under) if (under := self.tale.ground.shelter_at(p.x, p.y, p.z)) is not None else None
        if s is None:
            return
        near = math.hypot(p.x - shelters[s].mark[0], p.y - shelters[s].mark[1]) < 2.4
        read = g.state.flag(f"mark:{s}")
        if near and not read:
            yield Interactable("mark", "Read what is scratched here", lambda: self.read(s), "A warden's hand")
        if self.humming is None and (s not in self.hummed or g.dragon.mind.plan == "block"):
            what = "She hears a dragon's lullaby, and nobody who sings it" if g.dragon.mind.on_road else "It will keep still for a while"
            yield Interactable("egg", "Hum to the egg", lambda: self.hum(s), what)
        if near and read:
            yield Interactable("mark", "Read it again", lambda: self.read(s), "A warden's hand")

    def _cracked_roof(self, dt: float, under) -> None:
        """One of the five does not hold for long."""
        g, p, s = self.game, self.game.player, self.tale.ground.shelters[CRACKED]
        if s.gone:
            return
        if self.roof is None:
            if under is s:
                self.roof = self.HOLDS
                g.sfx_at("crumble", s.x, s.y, 0.6)
                g.shake = max(g.shake, 0.3)
                g.add_toast("This roof will not hold for long!", ALARM, 3.5)
            return
        before, self.roof = self.roof, self.roof - dt
        if int(before / 1.5) != int(self.roof / 1.5):
            g.sfx_at("crumble", s.x, s.y, 0.25)
            x, y = s.cells[g.rng.randrange(len(s.cells))]
            g.particles.emit(x + 0.5, y + 0.5, s.z + 2.5, 22, (150, 146, 136), color_end=(90, 88, 84), speed=0.6, life=1.1, spread=0.5, gravity=5.0, size=0.06)
        if self.roof > 0:
            return
        caught = (int(p.x), int(p.y)) in s.cells and abs(p.z - s.z) < 2.0
        bring_down(g.world, s)
        g.sfx_at("crumble", s.x, s.y, 1.5)
        g.shake = max(g.shake, 1.0)
        g.particles.emit(s.x, s.y, s.z + 1.0, 90, (160, 156, 146), color_end=(90, 88, 84), speed=3.0, life=1.6, spread=1.6, up=1.2, gravity=3.0, size=0.12)
        if caught:
            p.z = max(p.z, g.world.max_height_in_circle(p.x, p.y, p.radius))
            p.damage(12.0)
        g.dragon.mind.call(s.x, s.y)

    def _egg(self, dt: float) -> None:
        g, p = self.game, self.game.player
        self.knock_in -= dt
        if self.knock_in <= self.STIR and not self.stirring:
            self.stirring = True
            g.sfx("egg_stir", 0.8)
            g.callouts.append(["THE EGG STIRS - HIDE!", 2.0])
        if self.knock_in <= 0:
            self.knock_in = g.rng.uniform(*self.KNOCK)
            self.stirring, self.knocked = False, True
            g.sfx("egg_knock", 1.0)
            g.particles.emit(p.x + 0.4 * math.cos(p.yaw), p.y + 0.4 * math.sin(p.yaw), p.z + 1.1, 12, (255, 190, 90),
                             color_end=(150, 60, 20), speed=0.8, life=0.9, spread=0.15, up=0.4, size=0.03)
            g.dragon.mind.call(p.x, p.y)

    def dragon_event(self, e) -> bool:
        g, kind = self.game, e[0]
        if kind == "spotted":
            g.sfx_at("roar", g.dragon.x, g.dragon.y, 1.5)
            g.add_toast("She has seen you! Back under a roof!", ALARM, 3.0)
            g.shake = max(g.shake, 0.6)
        elif kind == "landed":
            g.sfx_at("stomp", g.dragon.x, g.dragon.y, 1.4)
            g.shake = max(g.shake, 0.7)
            g.particles.emit(g.dragon.x, g.dragon.y, g.dragon.z + 0.3, 40, (150, 140, 128), color_end=(90, 86, 80), speed=4.0, life=1.0, spread=1.2, up=0.8, gravity=3.0, size=0.12)
        elif kind == "shoved":
            g._event_effects(e[1])
            g.sfx_at("hit", g.dragon.x, g.dragon.y, 1.0)
            g.shake = max(g.shake, 0.6)
        elif kind == "gone":
            g.add_toast("She is off again, on ahead.", CREAM, 3.0)
        else:
            return kind in ("warn", "breath_start", "player_hit") and g.dragon.mind.plan == "block" and self.burning_run(e)
        return True

    def rise(self) -> None:
        super().rise()
        d = self.game.dragon
        d.x, d.y = d.mind.at(d.mind.length)
        d.z, d.vx, d.vy, d.vz = d.mind.HEIGHT + 8.0, 0.0, 0.0, 0.0
        d.begin()
        self.knock_in, self.stirring = 12.0, False
        self.humming, self.roof = None, None
        self.hummed.clear()
        put_up(self.game.world, self.tale.ground.shelters[CRACKED])

    def markers(self) -> list:
        p, shelters = self.game.player, self.tale.ground.shelters
        ahead = [s for s in shelters if s.x0 > p.x]
        if not ahead:
            return [(*ARENA, ALARM, "The crater")]
        return [(ahead[0].x, ahead[0].y, GOLD, "Shelter")]

    def decals(self) -> list:
        d, mind = self.game.dragon, self.game.dragon.mind
        if mind.on_road:
            return self.stripe()
        x, y = mind.gaze
        z = self.game.world.surface_at(x, y, 0.0)
        hot = mind.exposure > 0.05 or mind.plan != "sweep"
        beat = 0.85 + 0.15 * math.sin(self.time * (14.0 if hot else 4.0))
        gain = (3.4, 1.2, 0.5) if hot else (2.4, 2.0, 1.2)
        beam = Beam(*d.head_pos(), x, y, z, mind.RADIUS, FIRE_ORANGE if hot else GAZE, 0.55 if hot else 0.45)
        return [Glow(x, y, z, mind.RADIUS * 1.35, tuple(c * beat for c in gain)), beam,
                Decal(x, y, mind.RADIUS, z, strength=0.75 if hot else 0.5, color=FIRE_ORANGE if hot else GAZE, deep=2.6, band=(0.94, 1.0))]

    def sprites(self, cam, visible) -> list:
        image = self.game.prop_images["waystone"][0]
        return [SpriteInstance(*s.mark, s.z, 1.25, image) for s in self.tale.ground.shelters if not s.gone and visible(*s.mark)]

    def bars(self) -> list:
        mind = self.game.dragon.mind
        out = []
        if self.humming is not None:
            out.append(("You hum to it", 1.0 - self.humming[0] / self.HUM, (240, 200, 120), "Stay where you are"))
        elif self.stirring:
            out.append(("The egg stirs", 1.0 - self.knock_in / self.STIR, (240, 170, 60), "She will hear it"))
        if self.roof is not None and self.roof > 0:
            out.append(("The roof", self.roof / self.HOLDS, (240, 150, 50) if self.roof > 3 else (240, 60, 30), "It is coming down!"))
        if mind.on_road:
            out.append(("She bars the road", min(1.0, mind.alone / mind.WAITS), ALARM, "She will go off again" if mind.alone else "Get back under a roof, and hum"))
        elif mind.exposure > 0.02 or mind.plan in ("strike", "listen"):
            seen, heard = mind.plan == "strike", mind.plan == "listen"
            looking = "She is looking... the grey cloak blurs you" if self.game.state.flag("cloaked") else "She is looking..."
            out.append(("eye", 1.0 if seen else mind.exposure, ALARM if seen else (250, 200, 90),
                        "She sees you!" if seen else "She hears something..." if heard else looking))
        return out

    def held(self):
        return self.egg_in_arms(), max(0.0, 1.0 - self.knock_in / self.STIR) if self.stirring else 0.0

    def to_dict(self) -> dict:
        return {"shelter": self.reached}


# ------------------------------------------------------------------ IV. the duel
class FathersBones(Chapter):
    """No ballistae.  She charges, and the towers still stand.  And when she cannot rise, there is an egg, and a sword."""
    light, music = GLOAM, "hush"
    keeps_place = False
    sounds = (("wing", 0.2),)
    tips = ("Stand with a tower at your back. When the stripe stops moving, step aside.",
            "The stripe turns gold when a tower is in her way.",
            "Broken towers still stop her. Small pillars do not.",
            "She breathes at anyone who climbs. Keep your feet on the ground.")
    SHOUTS = {"aim": ("\"Get a tower behind you!\"", "\"She's going to run at you!\"", "\"Behind you! No - put it BEHIND you!\""),
              "warn": ("\"The ground's glowing! Like in the square!\"", "\"She's coming round again!\""),
              "lock": ("\"Jump aside! NOW!\"", "\"NOW!\"", "\"Move!\""),
              "rammed": ("\"Get up! Please get up!\"",),
              "crash_stone": ("\"She hit it! She hit the tower!\"", "\"Is she all right?\"", "\"Don't... don't hurt her too much!\""),
              "wary": ("\"She thinks it's a TRICK! Put it somewhere safe!\"",),
              "listen": ("\"Wait! WAIT! She can HEAR it!\"",),
              "heard": ("\"Did you see? She was LISTENING!\"",),
              "struck": ("\"She wasn't even looking at you!\"",)}
    KNOCKS = (0.6, 1.5, 3.4, 5.0)             # when the egg knocks while she listens
    REACH = 3.4                               # how close to her one has to be, in the end
    HOLD = 2.4                                # seconds that E is held before the sword falls
    PAUSE = 1.0                               # between one click and the next, before either means anything but the fight

    def __init__(self, tale):
        super().__init__(tale)
        self.carrying = True                  # the egg is in one's arms
        self.blade = None                     # seconds since the sword was raised over her
        self.held_for = None                  # seconds that E has been down; None until it has been let go
        self.turning = None                   # when one's eyes began to go to her; False: they have been there
        self.hacking = 0.0                    # seconds until a hand that was fighting is a hand again

    @property
    def hands_full(self) -> bool:
        return self.carrying

    @property
    def pace(self) -> float:
        return AshenPass.pace if self.carrying else 1.0

    def enter(self, data: dict) -> None:
        g, ground = self.game, self.tale.ground
        d = self.her(*NEST, NEST_FLOOR, Duel(ground.stones))
        d.window = SHARP if g.state.flag("keen") else STUN_BREAK
        self.shout_in, self.heard, self.met = 0.0, {}, 0.0
        self.knock_at, self.pushed = 0.0, 0.0
        self.crumbs(data.get("broken"))
        try:
            d.hp = max(1.0, min(d.max_hp, float(data.get("hp", d.max_hp))))
            d.mind.falls = max(0, min(3, int(data.get("falls", 0))))
        except (TypeError, ValueError, OverflowError):
            d.hp, d.mind.falls = d.max_hp, 0
        d.enraged = d.mind.falls >= 2
        d.mind.listened = g.state.flag("waited") or g.state.flag("struck")
        self.tale.cast({})
        self.tale.add("pip", (NEST[0] - 1.6, NEST[1] + 2.6), z=NEST_FLOOR, job="wave", face=math.pi / 2).carries = 60.0
        s = self.haven = ground.shelters[-1]
        self.egg = SpriteInstance(s.x - 0.9, s.y + 1.1, s.z, 0.62, g.prop_images["dragon_egg"][0])
        d.mind.sound = (self.egg.x, self.egg.y)
        if data:
            self.place(s.x, s.y, 0.0, s.z)
        else:
            self.remember(s.x, s.y, 0.0, s.z)
        self._take(not data.get("laid", bool(data)))

    def _take(self, carrying: bool) -> None:
        """Have the egg in one's arms, or leave it where it lies."""
        self.carrying = carrying
        if carrying:
            self.game.state.items[EGG] = 1
        else:
            self.game.state.items.pop(EGG, None)

    def crumbs(self, broken) -> None:
        """Towers that had already fallen."""
        stones = self.tale.ground.stones
        for i in broken if isinstance(broken, list) else ():
            if isinstance(i, int) and 0 <= i < len(stones):
                crumble(self.game.world, stones[i])

    def reach(self, stage: int) -> None:
        g = self.game
        if stage == 5 and self.carrying:
            self.think("There is the nest. There is Pip, waving with both arms.", "And there is she.", seconds=2.8)
        elif stage == 6:
            d = g.dragon
            if not d.beaten:                                     # out of a save
                d.hp, d.beaten = 0.0, True
                x, y = ARENA
                d.force_stun(x, y, g.world)
            self._take(False)
            self.hacking = self.PAUSE
            g.toasts.clear()
            g.sword_swing, g.sword_shown = None, 0.0
            g.set_light(SUNRISE)
            g.audio.play_music("lament")
            g.projectiles, g.fire_patches = [], []
            self.tell(*(line if isinstance(line, str) else next(said for cond, said in line if g.state.check(cond)) for line in words.CANNOT_RISE))

    # ------------------------------------------------------------- playing
    def update(self, dt: float) -> None:
        super().update(dt)
        g, d, p = self.game, self.game.dragon, self.game.player
        self.shout_in -= dt
        if self.tale.stage == 6:
            self._afterwards(dt)
        elif self.carrying:
            self._beware(dt)
        elif p.alive and g.in_arena() and (d.state == "dormant" or d.mind.plan in ("come", "wary")):
            self.thoughts.clear()
            if d.state == "dormant":
                d.wake()
            else:
                d.mind.rouse(d)
                g.sfx_at("roar", d.x, d.y, 1.4)
            g.audio.play_music("cindrath")
            g.add_toast("Cindrath, Daughter of Ash", ALARM, 4.0)
            g.add_toast("The ballistae are ashes. The towers still stand.", CREAM, 6.0)
        self._hush(dt)
        if d.listening:
            self.knock_at += dt
            if any(self.knock_at - dt < k <= self.knock_at for k in self.KNOCKS):
                g.sfx("egg_knock", 0.8)

    def _hush(self, dt: float) -> None:
        """While she listens there is light on her, and the screen is empty.  As soon as the mouse rests one's eyes go to her;
        whoever moves it then looks where they like."""
        g, d, p = self.game, self.game.dragon, self.game.player
        on = d.listening and p.alive
        self.hush = d.shine = max(0.0, min(1.0, self.hush + (dt * 1.2 if on else -dt * 2.5)))
        if not on:
            self.turning = None
        elif self.turning is None:
            self.turning = d.mind.t if g.still > 0.35 and d.mind.t < 4.0 else None
        elif self.turning is not False and g.still > d.mind.t - self.turning:
            hx, hy, hz = d.head_pos()
            off = _angle_diff(math.atan2(hy - p.y, hx - p.x), p.yaw)
            pace = 2.2 * dt * min(1.0, 2.0 * (d.mind.t - self.turning))
            p.yaw += max(-pace, min(pace, off * 0.12))
            up = math.atan2(hz - p.z - 1.6, max(1.0, math.hypot(hx - p.x, hy - p.y)))
            p.pitch += max(-0.4 * pace, min(0.4 * pace, (up - p.pitch) * 0.12))
            if abs(off) < 0.06:
                self.turning = False
        else:
            self.turning = False

    def _beware(self, dt: float) -> None:
        """She has seen an egg held up beside a blade before."""
        g, d, p = self.game, self.game.dragon, self.game.player
        self.pushed -= dt
        if d.state == "dormant" and p.alive and g.in_arena() and (not self.thoughts or math.hypot(p.x - d.x, p.y - d.y) < 13):
            d.mind.beware(d, g.world, p)
            self.met = 0.0
            g.sfx_at("wing", d.x, d.y, 1.0)
            self.tell("She has seen the egg.")
        if d.mind.plan != "wary":
            return
        before, self.met = self.met, self.met + dt
        if before < 0.4 <= self.met:
            g.sfx_at("growl", d.x, d.y, 0.8)
            self.tell("She stretches out her neck towards it. She is making a very small sound.", "Then she sees the sword.")
        if before < 6.0 <= self.met:
            g.sfx_at("roar", d.x, d.y, 1.6)
            g.shake = max(g.shake, 1.0)
            self.shout("wary")
            g.state.set_flag("refused")
        away = math.hypot(p.x - d.x, p.y - d.y)
        if away < 7.5 and self.pushed <= 0:                      # no closer
            self.pushed = 1.2
            g.sfx_at("roar", d.x, d.y, 1.4)
            g.shake = max(g.shake, 0.9)
            p.vx += (p.x - d.x) / max(away, 0.5) * 9.0
            p.vy += (p.y - d.y) / max(away, 0.5) * 9.0
            p.vz = max(p.vz, 3.0)

    def _afterwards(self, dt: float) -> None:
        g, d = self.game, self.game.dragon
        self.hacking = max(0.0, self.hacking - dt)
        if self.blade is not None:
            self.blade += dt
            if self._away() > self.REACH + 1.4:
                self.blade = None
                self.tell("You lower it.", seconds=2.0)
                return
            if not g.using:
                self.held_for = 0.0
            elif self.held_for is not None and not self.thoughts:
                self.held_for += dt
                if self.held_for >= self.HOLD:
                    self.tale.finish("vengeance")
                    return
        if g.rng.random() < dt * 8:
            x, y, z = d.center()
            g.particles.emit(x, y, z, 1, (255, 170, 90), color_end=(120, 80, 70), speed=0.4, life=2.4, spread=1.1, up=0.9, size=0.035)
        self.knock_at += dt
        if self.knock_at > 6.5:
            self.knock_at = 0.0
            if self.carrying:
                g.sfx("egg_knock", 0.7)
            else:
                g.sfx_at("egg_knock", self.egg.x, self.egg.y, 1.0)

    def _away(self) -> float:
        """How far one stands from her head, or from her side."""
        p, d = self.game.player, self.game.dragon
        hx, hy, _ = d.head_pos()
        return min(math.hypot(p.x - hx, p.y - hy), math.hypot(p.x - d.x, p.y - d.y))

    # --------------------------------------------------------------- deeds
    def lay_down(self) -> None:
        """Out of harm's way."""
        self._take(False)
        self.game.sfx("set_down", 0.8)
        self.tell("You lay it where no fire can reach it.", seconds=3.0)
        self.game.pending_autosave = self.game.autosave

    def take_up(self) -> None:
        self._take(True)
        self.game.sfx("egg_stir", 0.7)
        self._remember("egg")

    def raise_blade(self) -> None:
        if self.blade is None and not self.thoughts:
            self.blade, self.held_for = 0.0, None
            self.game.sword_swing = None
            self.game.sfx("strain", 0.4)
            self._remember("blade")

    def strike(self) -> bool:
        """The clicks left over from the fight are no decision: only one that comes after a pause."""
        if self.tale.stage != 6:
            return False
        tired, self.hacking = self.hacking > 0, self.PAUSE
        if self._away() < self.REACH and not tired:
            self.raise_blade()
        return True

    def _remember(self, what: str) -> None:
        """What people said in the quiet hour, to who listened to them."""
        said = [line for who, line in words.MEMORIES[what] if who is None or self.game.state.flag("heard:" + who)]
        self.tell(*said[:7], seconds=4.4 if what == "egg" else 3.4)

    # -------------------------------------------------------------- events
    def shout(self, what: str) -> None:
        """Pip, from the nest."""
        lines = self.SHOUTS[what]
        n = self.heard.get(what, 0)
        urgent = what in ("wary", "listen", "heard", "struck")
        if self.shout_in > 0 and not urgent or n >= len(lines) + 2:
            return
        self.heard[what] = n + 1
        self.shout_in = 2.5
        line = lines[n % len(lines)]
        self.heard_lines.append(line)
        self.game.add_toast("Pip: " + line, (150, 205, 250), 4.0 if urgent else 3.0)
        if self.game.npc("pip") is not None:
            self.game.npc("pip").say(line.strip('"'), 2.5)

    def dragon_event(self, e) -> bool:
        g, d, kind = self.game, self.game.dragon, e[0]
        pt = g.particles
        if kind in ("aim", "lock"):
            self.shout(kind)
            g.sfx_at("growl" if kind == "aim" else "roar", d.x, d.y, 0.9)
            return True
        if kind == "charge":
            g.sfx_at("stomp", d.x, d.y, 1.0)
            return True
        if kind == "rammed":
            g._event_effects(e[2])
            g.sfx_at("hit", d.x, d.y, 1.4)
            g.shake = max(g.shake, 1.0)
            self.shout(kind)
            return True
        if kind == "smash":
            if shatter(g.world, e[1], e[2], self.tale.ground.stones):
                g.sfx_at("crumble", e[1], e[2], 1.0)
                pt.emit(e[1], e[2], ARENA_FLOOR + 1.2, 40, g.light.on((130, 122, 110)), color_end=g.light.on((70, 66, 60)), speed=5.0, life=1.0,
                        spread=0.6, up=1.6, gravity=7.0, size=0.12)
            return True
        if kind == "crash_stone":
            s = e[1]
            crumble(g.world, s)
            g.sfx_at("crumble", s.x, s.y, 1.6)
            g.shake = 1.3
            pt.emit(s.x, s.y, ARENA_FLOOR + 3.0, 110, g.light.on((150, 142, 128)), color_end=g.light.on((84, 78, 72)), speed=6.0, life=1.6, spread=1.6,
                    up=1.4, gravity=6.0, size=0.16)
            self.shout(kind)
            g.pending_autosave = g.autosave
            return True
        if kind == "listen":
            self.knock_at = 0.0
            g.audio.play_music("hush")
            self.shout(kind)
            self.tell("Down the road, something knocks. She has stopped.", seconds=5.0)
            return True
        if kind in ("heard", "struck"):
            g.state.set_flag("waited" if kind == "heard" else "struck")
            self.thoughts.clear()
            if kind == "heard":
                d.mind.patience = 1.3                            # her heart is not in it any more
            g.sfx_at("roar", d.x, d.y, 0.7 if kind == "heard" else 1.5)
            g.audio.play_music("cindrath")
            self.shout(kind)
            g.pending_autosave = g.autosave
            return True
        if kind == "stunned":
            g.add_toast("She is dazed! Strike her head!", GOLD, 3.0)
            return True
        if kind == "shake_off":
            g.sfx_at("roar", d.x, d.y, 1.3)
            g.shake = max(g.shake, 0.8)
            g.add_toast("She throws you off!" if e[1] else "She is up again!", ALARM, 2.5)
            return True
        if kind == "enrage":
            g.sfx_at("roar", d.x, d.y, 1.6)
            g.add_toast("She will not stop at one charge now!", ALARM, 4.0)
            return True
        if kind == "leave":
            g.audio.play_music("hush")
            return True
        if kind == "beaten":
            g.sfx_at("roar", d.x, d.y, 0.8)
            self.tale.go(6)
            return True
        if kind == "warn":
            self.shout(kind)
        return (kind in ("warn", "scorch") or d.mind.plan == "burn") and self.burning_run(e)

    # ------------------------------------------------------------- showing
    def targets(self):
        from .game import Interactable
        p, s, e = self.game.player, self.haven, self.egg
        if self.carrying and self.tale.stage == 5:
            if math.hypot(p.x - s.x, p.y - s.y) < 2.6 and abs(p.z - s.z) < 1.5:
                yield Interactable("egg", "Lay the egg down", self.lay_down, "No fire can reach it here")
        elif self.tale.stage == 6:
            if self.carrying:
                if self._away() < self.REACH:
                    yield Interactable("Cindrath", "Set the egg down before her", lambda: self.tale.finish("mercy"), "And take your hands away")
            elif math.hypot(p.x - e.x, p.y - e.y) < 2.4 and abs(p.z - e.z) < 1.5:
                yield Interactable("egg", "Take the egg", self.take_up, "To her")
            elif self._away() < self.REACH and not self.thoughts:
                if self.blade is None:
                    yield Interactable("Cindrath", "Raise Dragonbane", self.raise_blade, "She cannot rise")
                else:
                    yield Interactable("Cindrath", "Hold: let it fall", lambda: None, "Step back to lower it")

    def markers(self) -> list:
        d, s = self.game.dragon, self.haven
        if self.tale.stage == 6:
            her = (d.x, d.y, GOLD, "Cindrath")
            return [her] if self.carrying else [(self.egg.x, self.egg.y, GOLD, "The egg"), her]
        if self.carrying and d.mind.plan == "wary":
            return [(s.x, s.y, GOLD, "Somewhere safe")]
        if self.carrying or d.state == "dormant" or d.mind.plan in ("come", "wary"):
            return [(*ARENA, ALARM, "The crater")]
        return self.her_mark() if d.mind.plan == "burn" else []

    def sprites(self, cam, visible) -> list:
        return [self.egg] if not self.carrying and visible(self.egg.x, self.egg.y) else []

    def decals(self) -> list:
        mind = self.game.dragon.mind
        if self.tale.stage != 5:
            return []
        out = self.stripe()
        if self.hush > 0:
            d = self.game.dragon
            out.append(Glow(d.x, d.y, ARENA_FLOOR + 1.0, 9.0, tuple(c * self.hush for c in PALE)))
        if out and mind.baited and mind.target is not None:      # the tower itself says so, too
            beat = 0.8 + 0.2 * math.sin(self.time * 12.0)
            out.append(Glow(mind.target.x, mind.target.y, ARENA_FLOOR + 3.2, 6.5, tuple(c * beat for c in SHINE)))
        return out

    def held(self):
        if self.carrying:
            return self.egg_in_arms(), 0.0
        if self.blade is not None:
            return "blade", min(1.0, self.blade / 0.7)
        return None

    def bars(self) -> list:
        if self.blade is None or not self.held_for:
            return []
        return [("", self.held_for / self.HOLD, (214, 60, 44), "Let go to stay your hand")]

    def rise(self) -> None:
        g = self.game
        if not g.dragon.beaten:
            g.dragon.reset_to_perch()
            g.audio.play_music("hush")

    def to_dict(self) -> dict:
        d = self.game.dragon
        return {"hp": d.hp, "falls": d.mind.falls, "laid": not self.carrying,
                "broken": [i for i, s in enumerate(self.tale.ground.stones) if s.broken]}


# ------------------------------------------------------------------ the morning after
class Aftermath(Chapter):
    """Eldmoor by daylight, and what people say to you now."""
    light, music = SUNRISE, "lament"
    start = (64.0, 86.0, -math.pi / 2)
    sounds = (("bird", 0.6),)

    def enter(self, data: dict) -> None:
        g = self.game
        g.dragon = None
        g.state.items.pop(EGG, None)
        for f in self.tale.ground.fires:
            f.burning = False
        self.ending = "mercy" if g.state.flag("mercy") else "vengeance"
        self.solemn = self.ending == "vengeance"
        self.tale.cast({**words.FOLK_AFTER, **words.FOLK_AFTER_BY[self.ending]})
        for n in g.npcs:
            n.barks = words.BARKS_AFTER[self.ending]
        self.egg = Orphan(g) if self.ending == "vengeance" else None
        self.place(*self.start)
        g.audio.play_music("town" if self.ending == "mercy" else "lament")

    def update(self, dt: float) -> None:
        super().update(dt)
        if self.egg is not None:
            self.egg.update(dt)

    def targets(self):
        if self.egg is not None and self.egg.within_reach():
            from .game import Interactable
            yield Interactable("egg", "Put a hand on the egg", lambda: self.egg.touch(self), "It is still warm")

    def markers(self) -> list:
        out = self.unheard()
        if self.egg is not None and not self.game.state.flag("knocked"):
            out.insert(0, (self.egg.x, self.egg.y, GOLD, "The great hall"))
        return out

    def sprites(self, cam, visible) -> list:
        if self.egg is not None:
            return self.straw(visible) + [self.egg.sprite()]
        pip = self.game.npc("pip")                               # he has kept both halves
        halves = self.game.prop_images["open_egg"]
        return [SpriteInstance(pip.home[0] + 0.9, pip.home[1] - 0.5, 0.0, 0.42, halves[0]),
                SpriteInstance(pip.home[0] + 0.55, pip.home[1] - 0.85, 0.0, 0.24, halves[1])] if pip is not None else []


CHAPTERS = {1: NightOfFire, 2: NightOfFire, 3: QuietHour, 4: AshenPass, 5: FathersBones, 6: FathersBones, 7: Aftermath}
