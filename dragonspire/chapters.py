"""The chapters of Dragon's Vengeance: what one does in each, and what the game shows of it."""

from __future__ import annotations

import math

from . import vengeance_story as words
from .blaze import Blaze
from .cindrath import Cindrath, Duel, Raid, Watch
from .combat import FirePatch
from .cutscene import FLAME_RATE
from .dragon import STUN_BREAK
from .lair import ARENA, ARENA_FLOOR, ARENA_R, NEST, NEST_FLOOR, PASS
from .light import GLOAM, NIGHT, SUNRISE
from .renderer import Glow, Stripe
from .sprites import SpriteInstance
from .ui.theme import ALARM, CREAM, GOLD
from .vengeance_world import ROAD_END, ROAD_START, crumble, shatter

EGG = "dragon_egg"                            # in the pack, while it is in one's arms
SHARP = 270.0                                 # of her strength that one fall costs her, once Bram has seen to the sword
FIRE_ORANGE, SAFE_GOLD, GAZE = (255, 84, 24), (255, 214, 90), (255, 236, 170)
SMOKE = ((64, 60, 58), (100, 96, 94))
GLOWS = 4                                     # so many fires light their surroundings: the nearest


class Chapter:
    light, music = GLOAM, "lament"
    start = (64.0, 80.0, -math.pi / 2)        # where the player begins it
    keeps_place = True                        # go on from where one saved, or from the start?
    hands_full = False                        # no running, no sword
    pace = 1.0                                # how fast one walks
    defeat = ""                               # heading when it is lost without dying
    tips = ("Crouch (Ctrl) just before landing from a height to roll.",)
    sounds = (("bird", 0.25),)                # what one hears now and then: (sound, volume)

    def __init__(self, tale):
        self.tale = tale
        self.game = tale.game
        self.time = 0.0

    # ---- to be filled in
    def enter(self, data: dict) -> None:
        """Set the scene; ``data`` is what :meth:`to_dict` once returned."""

    def reach(self, stage: int) -> None:
        """A stage of the quest that belongs to this chapter begins."""

    def update(self, dt: float) -> None:
        self.time += dt

    def player_events(self, events) -> None:
        pass

    def dragon_event(self, e) -> bool:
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
    sounds = (("bell", 0.5), ("bell", 0.4), ("scream", 0.3))

    def enter(self, data: dict) -> None:
        ground = self.tale.ground
        self.blaze = Blaze(ground.fires, ground.souls, ground.water)
        self.blaze.load(data)
        self.told = 0
        self.hint_in = 7.0
        self.taken = False
        self.tale.cast(words.FOLK_NIGHT)
        for s in self.blaze.souls:
            if s.safe:
                self._settle(self.tale.add(s.id, words.REFUGE))
            else:
                self.tale.add(s.id, (s.x, s.y), z=s.z, job="wave", face=math.atan2(80 - s.y, 72 - s.x)).carries = 40.0
        self.place(*self.start)
        self.her(74.0, 20.0, 34.0, Raid((84.0, 72.0), radius=36.0, height=31.0, pause=8.5, first=6.0)).begin()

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
            g.dragon.mind.pause = 12.0
            x, y = self.tale.ground.pip
            if g.npc("pip") is None:
                self.tale.add("pip", (x, y), z=g.world.height_at(x, y), job="gaze", face=math.pi / 2)
            g.add_toast("That is everyone. The whole town is passing buckets.", GOLD, 5.0)
            g.add_toast("\"Pip! He's on top of the keep! He's got his KITE!\"", ALARM, 7.0)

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
        g.state.stats["saved"] = b.saved
        for f in b.burning:
            if (f.x - p.x) ** 2 + (f.y - p.y) ** 2 < 60 * 60:
                self.smoke(dt, f.x, f.y, f.z + f.size * 0.8, f.size)
                if g.rng.random() < dt * 5:
                    g.particles.emit(f.x, f.y, f.z + f.size * 0.6, 1, (255, 190, 80), color_end=(150, 40, 10), speed=0.9,
                                     life=1.8, spread=f.size * 0.3, up=2.0, size=0.05)
        self._cries(dt)
        if self.tale.stage == 1 and b.all_safe:
            self.tale.go(2)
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
            n.say(words.SOUL_CALLS[n.id], 4.0)

    def _hiss(self, fire) -> None:
        g = self.game
        g.sfx_at("splash", fire.x, fire.y, 0.9)
        g.particles.emit(fire.x, fire.y, fire.z + 0.8, 34, g.light.on((210, 216, 222)), color_end=g.light.on((140, 142, 146)), speed=1.4, life=1.8,
                         spread=0.5, up=2.2, size=0.22, drag=0.8)

    def rescue(self, soul) -> None:
        g, tale = self.game, self.tale
        self.blaze.save(soul)
        g.state.stats["saved"] = self.blaze.saved
        npc = g.npc(soul.id)
        tale.blink = 0.7
        if npc is not None:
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

    # ------------------------------------------------------------- showing
    def targets(self):
        from .game import Interactable
        p, b = self.game.player, self.blaze
        soul, fire, water = b.soul_near(p), b.fire_near(p), b.water_near(p)

        def far(x, y) -> float:
            """Nearer, and in front of one, comes first."""
            d = math.hypot(x - p.x, y - p.y)
            return d - 0.9 * ((x - p.x) * math.cos(p.yaw) + (y - p.y) * math.sin(p.yaw)) / max(d, 0.3)
        found = []
        if soul is not None:
            found.append((far(soul.x, soul.y), Interactable(soul.id, f"Bring {words.SOUL_NAMES[soul.id]} down", lambda: self.rescue(soul),
                                                            "Before the roof goes")))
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
            return [(x, y, ALARM, "Pip")]
        left = sorted((s for s in self.blaze.souls if not s.safe), key=lambda s: math.hypot(s.x - p.x, s.y - p.y))
        out = [(s.x, s.y, GOLD if i == 0 else (240, 170, 90), words.SOUL_NAMES[s.id] if i == 0 else "") for i, s in enumerate(left)]
        if not self.blaze.bucket and g.player.alive:
            x, y, _ = min(self.blaze.water, key=lambda w: math.hypot(w[0] - p.x, w[1] - p.y))
            out.append((x, y, (110, 170, 230), ""))
        return out

    def sprites(self, cam, visible) -> list:
        g, out = self.game, []
        flames = g.flame_images
        for i, f in enumerate(self.blaze.fires):
            if f.burning and visible(f.x, f.y):
                img = flames[int(self.time * FLAME_RATE + i * 3) % len(flames)]
                k = min(1.0, 0.2 + f.age)
                out.append(SpriteInstance(f.x, f.y, f.z - 0.1, f.size * k, img, fullbright=True))
        for i, f in enumerate(g.fire_patches):
            if visible(f.x, f.y):
                img = flames[int(self.time * FLAME_RATE + i * 5) % len(flames)]
                out.append(SpriteInstance(f.x, f.y, f.z - 0.1, 1.6 * min(1.0, f.life), img, fullbright=True))
        return out

    def decals(self) -> list:
        fires = [(f.x, f.y, f.z, f.size) for f in self.blaze.burning] + [(f.x, f.y, f.z, 1.4) for f in self.game.fire_patches]
        return self.flame_glows(fires) + self.stripe()

    def bars(self) -> list:
        b = self.blaze
        out = [("The blaze", b.level / 100.0, (230, 96, 24) if b.level < 75 else (240, 40, 20),
                "The town is burning down!" if b.level >= 75 else f"{len(b.burning)} fires burning")]
        return out

    def held(self):
        return "bucket", float(self.blaze.bucket)

    def to_dict(self) -> dict:
        return self.blaze.to_dict()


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
        for f in self.tale.ground.fires:
            if (f.x - p.x) ** 2 + (f.y - p.y) ** 2 < 55 * 55:
                self.smoke(dt, f.x, f.y, f.z + 0.3, 2.0, 4.0)
        if g.rng.random() < dt * 5:
            a, r = g.rng.uniform(0, math.tau), g.rng.uniform(2, 12)
            g.particles.emit(p.x + r * math.cos(a), p.y + r * math.sin(a), p.z + g.rng.uniform(0.5, 4.0), 1, (255, 150, 60),
                             color_end=(110, 40, 20), speed=0.4, life=2.6, spread=0.2, up=0.5, size=0.03)

    def held(self):
        return "egg", 0.0

    def markers(self) -> list:
        h = self.game.npc("hilde")
        out = [(h.x, h.y, GOLD, "Captain Hilde")] if h is not None else []
        return out + [(n.x, n.y, (150, 200, 240), "") for n in self.game.npcs      # who has not been heard yet
                      if n.dialogue and n is not h and not self.game.state.flag("heard:" + n.dialogue)]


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
            "When the egg knocks she comes to look. Be under a roof by then.",
            "Fire, once thrown, does not turn: keep moving, then hide.")
    KNOCK = (12.0, 16.0)                      # seconds from one knock to the next
    STIR = 3.0                                # ... of which the egg can be felt stirring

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
        mind = Watch([ROAD_START, *[p for p in PASS if ROAD_START[0] < p[0] < ROAD_END[0]], ROAD_END])
        if g.state.flag("cloaked"):
            mind.PATIENCE = mind.PATIENCE * 1.5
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
        if p.x > ROAD_END[0] and p.y < 40:                       # the fields lie east of there as well
            self.tale.go(5)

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
            g.add_toast("She has seen you! Get under a roof!", ALARM, 3.0)
            g.shake = max(g.shake, 0.6)
            return True
        return False

    def rise(self) -> None:
        super().rise()
        self.knock_in, self.stirring = 12.0, False

    def markers(self) -> list:
        p, shelters = self.game.player, self.tale.ground.shelters
        ahead = [s for s in shelters if s.x0 > p.x]
        if not ahead:
            return [(*ARENA, ALARM, "The crater")]
        return [(ahead[0].x, ahead[0].y, GOLD, "Shelter")]

    def decals(self) -> list:
        mind = self.game.dragon.mind
        x, y = mind.gaze
        z = self.game.world.surface_at(x, y, 0.0)
        hot = mind.exposure > 0.05 or mind.plan != "sweep"
        beat = 0.85 + 0.15 * math.sin(self.time * (14.0 if hot else 4.0))
        gain = (3.4, 1.2, 0.5) if hot else (2.4, 2.0, 1.2)
        return [Glow(x, y, z, mind.RADIUS * 1.35, tuple(c * beat for c in gain))]

    def bars(self) -> list:
        mind = self.game.dragon.mind
        out = []
        if self.stirring:
            out.append(("The egg stirs", 1.0 - self.knock_in / self.STIR, (240, 170, 60), "She will hear it"))
        if mind.exposure > 0.02 or mind.plan != "sweep":
            seen, heard = mind.plan == "strike", mind.plan == "listen"
            out.append(("eye", 1.0 if seen else mind.exposure, ALARM if seen else (250, 200, 90),
                        "She sees you!" if seen else "She hears something..." if heard else "She is looking..."))
        return out

    def held(self):
        return "egg", max(0.0, 1.0 - self.knock_in / self.STIR) if self.stirring else 0.0

    def to_dict(self) -> dict:
        return {"shelter": self.reached}


# ------------------------------------------------------------------ IV. the duel
class FathersBones(Chapter):
    """No ballistae.  She charges, and the towers still stand."""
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
              "crash_stone": ("\"She hit it! She hit the tower!\"", "\"Is she all right?\"", "\"Don't... don't hurt her too much!\"")}

    def enter(self, data: dict) -> None:
        g, ground = self.game, self.tale.ground
        g.state.items.pop(EGG, None)
        d = self.her(*NEST, NEST_FLOOR, Duel(ground.stones))
        d.window = SHARP if g.state.flag("keen") else STUN_BREAK
        self.shout_in, self.heard = 0.0, {}
        self.crumbs(data.get("broken"))
        try:
            d.hp = max(1.0, min(d.max_hp, float(data.get("hp", d.max_hp))))
            d.mind.falls = max(0, min(3, int(data.get("falls", 0))))
        except (TypeError, ValueError, OverflowError):
            d.hp, d.mind.falls = d.max_hp, 0
        d.mind.spit, d.enraged = 1 + d.mind.falls, d.mind.falls >= 2
        self.tale.cast({})
        self.tale.add("pip", (NEST[0] - 1.6, NEST[1] + 2.6), z=NEST_FLOOR, job="wave", face=math.pi / 2).carries = 60.0
        s = ground.shelters[-1]
        self.egg = SpriteInstance(s.x - 0.9, s.y + 1.1, s.z, 0.75, g.prop_images["dragon_egg"][0])
        if data:
            self.place(s.x, s.y, 0.0, s.z)
        else:
            self.remember(s.x, s.y, 0.0, s.z)

    def crumbs(self, broken) -> None:
        """Towers that had already fallen."""
        stones = self.tale.ground.stones
        for i in broken if isinstance(broken, list) else ():
            if isinstance(i, int) and 0 <= i < len(stones):
                crumble(self.game.world, stones[i])

    def reach(self, stage: int) -> None:
        g = self.game
        if stage == 5:
            g.add_toast("You lay the egg in the last shelter, out of harm's way.", GOLD, 6.0)
        elif stage == 6:
            d = g.dragon
            if not d.beaten:                                     # out of a save
                d.hp, d.beaten = 0.0, True
                x, y = ARENA
                d.force_stun(x, y, g.world)
            g.set_light(SUNRISE)
            g.audio.play_music("lament")
            g.projectiles, g.fire_patches = [], []

    def update(self, dt: float) -> None:
        super().update(dt)
        g, d, p = self.game, self.game.dragon, self.game.player
        self.shout_in -= dt
        if d.state == "dormant" and self.tale.stage == 5 and p.alive and g.in_arena():
            d.wake()
            g.audio.play_music("cindrath")
            g.add_toast("Cindrath, Daughter of Ash", ALARM, 4.0)
            g.add_toast("The ballistae are ashes. The towers still stand.", CREAM, 6.0)
        if self.tale.stage == 6:
            if g.rng.random() < dt * 8:
                x, y, z = d.center()
                g.particles.emit(x, y, z, 1, (255, 170, 90), color_end=(120, 80, 70), speed=0.4, life=2.4, spread=1.1, up=0.9,
                                 size=0.035)

    def shout(self, what: str) -> None:
        """Pip, from the nest."""
        lines = self.SHOUTS[what]
        n = self.heard.get(what, 0)
        if self.shout_in > 0 or n >= len(lines) + 2:
            return
        self.heard[what] = n + 1
        self.shout_in = 2.5
        self.game.add_toast("Pip: " + lines[n % len(lines)], (150, 205, 250), 3.0)
        if self.game.npc("pip") is not None:
            self.game.npc("pip").say(lines[n % len(lines)].strip('"'), 2.5)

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
            g.add_toast("Cindrath cannot rise.", GOLD, 6.0)
            self.tale.go(6)
            return True
        if kind == "warn":
            self.shout(kind)
        return (kind in ("warn", "scorch") or d.mind.plan == "burn") and self.burning_run(e)

    def ask(self) -> None:
        """What is the sword for?"""
        from .dialogue import DialogueRunner
        from .ui.dialogue_box import DialogueScene
        g = self.game
        g.push_scene(DialogueScene(g, _Head(g.dragon), DialogueRunner(words.TALK["question"], g.state), g.dragon_portrait()))

    def targets(self):
        from .game import Interactable
        g = self.game
        if self.tale.stage == 6:
            hx, hy, _ = g.dragon.head_pos()
            if min(math.hypot(g.player.x - hx, g.player.y - hy), math.hypot(g.player.x - g.dragon.x, g.player.y - g.dragon.y)) < 3.4:
                yield Interactable("Cindrath", "Decide", self.ask, "She cannot rise")

    def markers(self) -> list:
        d = self.game.dragon
        if self.tale.stage == 6:
            return [(d.x, d.y, GOLD, "Cindrath")]
        return [(*ARENA, ALARM, "The crater")] if d.state == "dormant" else []

    def sprites(self, cam, visible) -> list:
        return [self.egg] if visible(self.egg.x, self.egg.y) else []

    def decals(self) -> list:
        return self.stripe() if self.tale.stage == 5 else []

    def rise(self) -> None:
        g = self.game
        if not g.dragon.beaten:
            g.dragon.reset_to_perch()
            g.audio.play_music("hush")

    def to_dict(self) -> dict:
        d = self.game.dragon
        return {"hp": d.hp, "falls": d.mind.falls, "broken": [i for i, s in enumerate(self.tale.ground.stones) if s.broken]}


class _Head:
    """Whom one talks to when the other one cannot answer."""
    name, title, id = "Cindrath", "Daughter of Ash", "cindrath"

    def __init__(self, dragon):
        self.x, self.y, z = dragon.head_pos()
        self.z, self.height, self.talking = z - 0.6, 1.0, False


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
        self.tale.cast(words.FOLK_AFTER)
        for n in g.npcs:
            n.barks = words.BARKS_AFTER[self.ending]
        self.place(*self.start)
        g.audio.play_music("town" if self.ending == "mercy" else "lament")


CHAPTERS = {1: NightOfFire, 2: NightOfFire, 3: QuietHour, 4: AshenPass, 5: FathersBones, 6: FathersBones, 7: Aftermath}
