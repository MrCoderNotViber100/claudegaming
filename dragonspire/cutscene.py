"""Cutscenes: a stage with its own people, dragon, fires and camera.

While one plays, the simulation stands still and nothing on the stage touches it: the
stage only *looks* at the world.  So a cutscene can be skipped at any moment.  The scripts
themselves are in :mod:`dragonspire.cutscenes`.
"""

from __future__ import annotations

import copy
import math
import random
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Callable

import pygame

from . import flames, story
from .config import MAX_DIST
from .dragon import Dragon
from .dragon_anim import DragonAnimator
from .dragon_art import paint_dragon
from .npc import NPC, _angle_diff, view_from
from .npc_anim import ACTIONS
from .particles import Particles
from .renderer import Camera, Decal, Glow
from .sprites import SpriteInstance
from .ui import Scene
from .ui.theme import CREAM, GOLD, font, wrap

SKIP_KEYS = (pygame.K_SPACE, pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_ESCAPE)
SKIP_GRACE = 0.5               # the click that started the game must not skip its opening


def smooth(t: float) -> float:
    t = min(1.0, max(0.0, t))
    return t * t * (3 - 2 * t)


def mix(a, b, k: float) -> tuple:
    return tuple(p + (q - p) * k for p, q in zip(a, b, strict=True))


def look(eye, at) -> Camera:
    """A camera at ``eye`` looking at the point ``at``."""
    dx, dy, dz = at[0] - eye[0], at[1] - eye[1], at[2] - eye[2]
    return Camera(*eye, math.atan2(dy, dx), math.atan2(dz, math.hypot(dx, dy)))


# ---------------------------------------------------------------------- actors
class Actor:
    """Somebody on the stage.  Does as the script says and walks where it sends them."""

    def __init__(self, world, style: str, x: float, y: float, face: float = 0.0, action: str = "idle",
                 phase: float = 0.0, z: float = 0.0):
        """``z`` says on which floor: people stand on whatever is under that height."""
        self.world = world
        self.style_key = style
        self.style = story.STYLES[style]
        self.height = float(self.style.get("height", 1.78))
        self.x, self.y = x, y
        self.z = world.surface_at(x, y, z)
        self.facing = self.want = face
        self.action = action
        self.phase = phase
        self.hidden = False
        self.lit = False                # keep out of the gloom
        self.route: list = []
        self.loop: list = []            # walk these points round and round
        self.orbit = None               # (x, y, radius, speed)
        self.speed = 1.1
        self.then = ("idle", None)
        self.held = None                # a function that says where somebody else carries them

    @classmethod
    def like(cls, world, npc: NPC) -> "Actor":
        """A stand-in for one of the townsfolk, doing what they do all day."""
        x, y = (npc.x, npc.y) if npc.orbit else npc.home
        a = cls(world, npc.style_key, x, y, npc.rest_facing, npc.job or "idle", npc.phase)
        a.orbit = npc.orbit
        if npc.path:
            a.go(npc.path, npc.gait, npc.speed)
            a.loop = list(npc.path)
        elif npc.orbit:
            a.action = npc.gait
        return a

    def do(self, action: str, face: float | None = None, phase: float = 0.0) -> "Actor":
        self.route, self.loop, self.orbit = [], [], None
        self.action, self.phase = action, phase
        if face is not None:
            self.want = face
        return self

    def go(self, points, action: str = "walk", speed: float = 1.1, then: str = "idle", face=None) -> "Actor":
        self.loop, self.orbit = [], None
        self.route = [tuple(p) for p in points]
        self.action, self.speed, self.then = action, speed, (then, face)
        return self

    def face_to(self, x: float, y: float) -> "Actor":
        self.want = math.atan2(y - self.y, x - self.x)
        return self

    def update(self, dt: float) -> None:
        step = 0.0
        if self.orbit is not None:
            cx, cy, r, speed = self.orbit
            step = speed * dt
            a = math.atan2(self.y - cy, self.x - cx) + step / r
            self.x, self.y, self.want = cx + math.cos(a) * r, cy + math.sin(a) * r, a + math.pi / 2
        elif self.route:
            tx, ty = self.route[0]
            d = math.hypot(tx - self.x, ty - self.y)
            step = min(d, self.speed * dt)
            if d > 1e-6:
                self.want = math.atan2(ty - self.y, tx - self.x)
                self.x += (tx - self.x) * step / d
                self.y += (ty - self.y) * step / d
            if d - step < 0.05:
                self.route.pop(0)
                if not self.route:
                    if self.loop:
                        self.route = list(self.loop)
                    else:
                        self.do(*self.then)
        if self.held is not None:
            self.x, self.y, self.z = self.held()
        else:
            ground = self.world.surface_at(self.x, self.y, self.z)      # under arches, not on them
            self.z += (ground - self.z) * min(1.0, dt * 14.0)
        act = ACTIONS[self.action]
        self.phase += step / (act.stride * self.height) if act.stride else dt * act.rate
        self.phase = self.phase % 1.0 if act.loop else min(self.phase, 0.9999)
        turn = 7.0 * dt
        self.facing += max(-turn, min(turn, _angle_diff(self.want, self.facing)))

    def frame(self) -> tuple:
        return self.action, int(self.phase * ACTIONS[self.action].frames)

    def view_for(self, cam_x: float, cam_y: float):
        return view_from(self.x, self.y, self.facing, cam_x, cam_y)


# ---------------------------------------------------------------------- dragon
class Flight:
    """A smooth way through some points, ``seconds`` long."""

    def __init__(self, points, seconds: float):
        p = [tuple(map(float, q)) for q in points]
        first = tuple(2 * a - b for a, b in zip(p[0], p[1], strict=True))
        last = tuple(2 * a - b for a, b in zip(p[-1], p[-2], strict=True))
        self.points = [first, *p, last]
        self.seconds = seconds

    def at(self, t: float) -> tuple:
        n = len(self.points) - 3
        s = min(max(t / self.seconds, 0.0), 1.0) * n
        i = min(int(s), n - 1)
        u = s - i
        a, b, c, d = self.points[i:i + 4]
        return tuple(0.5 * (2 * q + (r - p) * u + (2 * p - 5 * q + 4 * r - s_) * u * u
                            + (3 * q - p - 3 * r + s_) * u ** 3) for p, q, r, s_ in zip(a, b, c, d, strict=True))


class Puppet:
    """A dragon on strings: it flies where the script says and never thinks."""

    def __init__(self, stage: "Stage", x: float, y: float, z: float, yaw: float = 0.0, state: str = "fly", hide=None,
                 size: float = 1.0):
        self.stage = stage
        self.d = Dragon(x, y, z)
        self.d.hide, self.d.size = hide, size
        self.d.yaw = yaw
        self.d.state = state
        self.anim = DragonAnimator()
        self.flight: Flight | None = None
        self.t = 0.0
        self.anim.update(0.0, self.d)

    def act(self, state: str) -> None:
        self.flight = None
        self.d.state, self.d.timer = state, 0.0
        self.d.pitch = self.d.roll = self.d.vz = 0.0

    def fly(self, points, seconds: float) -> None:
        self.flight, self.t = Flight(points, seconds), 0.0
        self.d.state, self.d.timer = "fly", 0.0
        self._move(0.0)

    def _move(self, dt: float) -> None:
        d, f = self.d, self.flight
        e = 0.05
        now, ahead = f.at(self.t), f.at(self.t + e)
        if ahead == now:
            now, ahead = f.at(self.t - e), now
        vx, vy, d.vz = ((q - p) / e for p, q in zip(now, ahead, strict=True))
        d.x, d.y, d.z = f.at(self.t)
        yaw = math.atan2(vy, vx)
        turn = _angle_diff(yaw, d.yaw) / dt if dt > 0 else 0.0
        d.yaw = yaw
        k = 1.0 - math.exp(-4.0 * dt) if dt > 0 else 1.0
        d.pitch += (max(-0.6, min(0.6, math.atan2(d.vz, math.hypot(vx, vy)))) * 0.8 - d.pitch) * k
        d.roll += (max(-0.7, min(0.7, turn * 0.8)) - d.roll) * k

    def update(self, dt: float) -> None:
        d = self.d
        d.timer += dt
        self.t += dt
        if self.flight is not None:
            self._move(dt)
            before = math.sin(d.flap)
            d.flap += dt * (7.0 if d.vz > 1.0 else 5.6)
            if before < 0 <= math.sin(d.flap):
                self.stage.sound("wing", d.x, d.y, 0.9 * d.size)
        if d.breathing > 0:
            d.breathing = max(0.0, d.breathing - dt)
            self._breathe()
        self.anim.update(dt, d)

    def claws(self) -> tuple:
        """Where something hangs that it carries off."""
        d = self.d
        return d.x - 0.2 * math.cos(d.yaw), d.y - 0.2 * math.sin(d.yaw), d.z - 1.0 * d.size

    def scorching(self) -> tuple:
        """Where the fire it breathes comes down."""
        d = self.d
        r = 5.0 + 0.25 * d.z
        return d.x + math.cos(d.yaw) * r, d.y + math.sin(d.yaw) * r

    def _breathe(self) -> None:
        mx, my, mz = self.anim.head_world(self.d, ahead=0.75, up=-0.2)
        tx, ty = self.scorching()
        aim = (tx - mx, ty - my, self.stage.world.height_at(tx, ty) - mz)
        reach = math.sqrt(sum(c * c for c in aim))
        self.stage.particles.emit(mx, my, mz, 44, (255, 226, 130), color_end=(200, 50, 12), speed=max(15.0, reach * 2.6),
                                  life=0.75, spread=0.2, size=0.34, drag=1.0, direction=aim, cone=0.2)


# ----------------------------------------------------------------------- stage
@dataclass
class Fire:
    x: float
    y: float
    z: float
    size: float
    age: float = 0.0


@dataclass
class Thing:
    """Something that is not alive: an egg, a kite, a star."""
    image: object
    x: float
    y: float
    z: float
    size: float
    bright: bool = False
    hidden: bool = False
    held: Callable | None = None
    blend: str = "normal"
    flames: list = field(default_factory=list)       # it burns: [(across, up, size, since)], metres from its foot as one sees it


class Stage:
    """Everything a cutscene shows besides the world itself."""

    def __init__(self, game):
        self.game = game
        self.world = game.world
        self.town = game.town
        self.rng = random.Random(11)
        self.time = 0.0
        self.actors: list[Actor] = []
        self.who: dict[str, Actor] = {}
        self.hero: Actor | None = None
        self.animals = [copy.deepcopy(a) for a in game.animals]
        self.dragon: Puppet | None = None
        self.others: list[Puppet] = []   # more dragons
        self.things: dict[str, Thing] = {}
        self.glows: list = []            # firelight on walls and ground
        self.cut = True                  # the next picture is the first of a shot
        self.fires: list[Fire] = []
        self.particles = Particles(seed=3)
        self.sword_stuck = None          # (x, y, z) of a sword standing in the dragon
        self.shake = 0.0
        self.listener = (0.0, 0.0, 0.0)

    # ------------------------------------------------------------- set-up
    def bring_townsfolk(self) -> None:
        """Stand-ins for everybody who is out of doors."""
        for npc in self.game.npcs:
            if npc.id not in story.INDOORS:
                self.who[npc.id] = self.add(Actor.like(self.world, npc))

    def add(self, actor: Actor) -> Actor:
        self.actors.append(actor)
        return actor

    def actor(self, style: str, x: float, y: float, face: float = 0.0, action: str = "idle", z: float = 0.0) -> Actor:
        return self.add(Actor(self.world, style, x, y, face, action, self.rng.random(), z))

    def thing(self, name: str, image, x: float, y: float, z: float, size: float, bright: bool = False) -> Thing:
        self.things[name] = Thing(image, x, y, z, size, bright)
        return self.things[name]

    def clear(self) -> None:
        self.actors, self.who = [], {}

    def strike(self) -> None:
        """An empty stage for the next scene."""
        self.clear()
        self.dragon = self.hero = self.sword_stuck = None
        self.others, self.things, self.fires, self.glows = [], {}, [], []
        self.particles.clear()

    def ignite(self, x: float, y: float, size: float = 2.0, z: float | None = None) -> None:
        z = float(self.world.heights[int(x), int(y)]) if z is None else z
        self.fires.append(Fire(x, y, z - 0.1, size))
        self.particles.emit(x, y, z + 0.5, 14, (255, 200, 90), color_end=(120, 30, 10), speed=3.0, life=0.8, spread=0.4,
                            up=1.5, gravity=2.0, size=0.1)

    def firework(self, x: float, y: float, z: float) -> None:
        firework(self.particles, self.rng, x, y, z)
        self.sound("explosion", x, y, 0.35)

    # ------------------------------------------------------------- sounds
    def sound(self, name: str, x: float, y: float, volume: float = 1.0) -> None:
        self.game.audio.play_at(name, x, y, self.listener, volume, ref=9.0, max_dist=90.0)

    def noise(self, name: str, volume: float = 1.0) -> None:
        self.game.sfx(name, volume)

    # ------------------------------------------------------------- time
    def update(self, dt: float) -> None:
        self.time += dt
        self.shake = max(0.0, self.shake - dt * 1.4)
        for a in self.actors:
            a.update(dt)
        for beast in self.animals:
            beast.update(dt, self.world)
        for puppet in self._dragons():
            puppet.update(dt)
        for thing in self.things.values():
            if thing.held is not None:
                thing.x, thing.y, thing.z = thing.held()
        pt, rng = self.particles, self.rng
        for f in self.fires:
            f.age += dt
            if rng.random() < dt * 7:
                g = rng.randint(34, 62)
                on = self.game.light.on
                pt.emit(f.x, f.y, f.z + f.size * 0.8, 1, on((g, g - 3, g - 6)), color_end=on((96, 92, 90)), speed=0.5, life=3.4,
                        spread=f.size * 0.25, up=2.1, size=0.34, drag=0.1)
            if rng.random() < dt * 4:
                pt.emit(f.x, f.y, f.z + f.size * 0.6, 1, (255, 190, 80), color_end=(150, 40, 10), speed=0.9, life=1.6,
                        spread=f.size * 0.3, up=1.9, size=0.06)
        pt.update(dt)

    def _dragons(self) -> list:
        return ([self.dragon] if self.dragon is not None else []) + self.others

    # ------------------------------------------------------------- pictures
    def decals(self) -> list:
        out = list(self.glows)
        flicker = 1.0 + 0.05 * math.sin(self.time * 12.0)
        lights = []
        for f in reversed(self.fires):                       # the latest six; fires close together shine as one
            if len(lights) < 6 and all(math.hypot(f.x - o.x, f.y - o.y) > 2.5 for o in lights):
                lights.append(f)
        out += [Glow(f.x, f.y, f.z + 0.8, (3.5 + 1.3 * f.size) * flicker) for f in lights]
        for puppet in self._dragons():
            d = puppet.d
            if puppet.flight is not None:
                g = self.world.height_at(d.x, d.y)
                out.append(Decal(d.x, d.y, 3.6 * d.size, g, strength=0.55 * max(0.0, 1.0 - (d.z - g) / 34.0)))
        return out

    def sprites(self, cam) -> list:
        g = self.game
        out = list(g.sail_sprites(cam, self.time))
        visible = cam.field(MAX_DIST, g.renderer.h / g.renderer.w)
        nearby = cam.field(40.0, g.renderer.h / g.renderer.w)
        near = sorted(((a.x - cam.x) ** 2 + (a.y - cam.y) ** 2, i) for i, a in enumerate(self.actors)
                      if not a.hidden and visible(a.x, a.y))
        for far, i in near:                                  # the nearest get new pictures first
            a = self.actors[i]
            out.append(g.npc_art.billboard(a, cam, now=self.cut and far < 100.0))
            out[-1].fullbright = a.lit
        self.cut = False
        out += [g.beast_sprite(a, cam) for a in self.animals if nearby(a.x, a.y)]
        for i, f in enumerate(self.fires):
            if visible(f.x, f.y):
                out += flames.fire(g, f, i, self.time, cam, smooth(f.age / 0.8))
        if self.sword_stuck:
            x, y, z = self.sword_stuck
            out.append(SpriteInstance(x, y, z, 0.62, g.fx_images["stuck_sword"], fullbright=True))
        for t in self.things.values():
            if t.hidden or not visible(t.x, t.y):
                continue
            out.append(SpriteInstance(t.x, t.y, t.z, t.size, t.image, fullbright=t.bright, blend=t.blend))
            c, s = math.cos(cam.yaw), math.sin(cam.yaw)
            for i, (across, up, size, since) in enumerate(t.flames):
                tall = size * smooth((self.time - since) / 0.8) + 0.02
                bank = i % 2 == 1
                out.append(SpriteInstance(t.x - s * across - 0.2 * c, t.y + c * across - 0.2 * s, t.z + up, tall,
                                          flames.picture(g.bank_images if bank else g.flame_images, self.time, i),
                                          width=tall * 1.25 if bank else None, fullbright=True))
        wide = cam.field(MAX_DIST + 12, g.renderer.h / g.renderer.w, margin=12.0)
        for puppet in self._dragons():
            d = puppet.d
            if wide(d.x, d.y) or math.hypot(d.x - cam.x, d.y - cam.y) < 10:
                picture = paint_dragon(puppet.anim, d, g.renderer, cam)
                if picture is not None:
                    out.append(picture)
        return out


def firework(particles, rng, x: float, y: float, z: float) -> None:
    col = rng.choice([(255, 90, 70), (255, 210, 90), (120, 200, 255), (180, 255, 140), (255, 140, 230)])
    pale = tuple((c + 255) // 2 for c in col)
    particles.emit(x, y, z, 110, col, color_end=pale, speed=8.0, life=1.6, spread=0.2, gravity=3.0, size=0.2, drag=1.2)


@lru_cache(maxsize=1)
def _dusk() -> pygame.Surface:
    """A soft patch of darkness."""
    s = pygame.Surface((64, 32), pygame.SRCALPHA)
    for x in range(64):
        for y in range(32):
            u, v = abs(x - 31.5) / 32, abs(y - 15.5) / 16
            s.set_at((x, y), (14, 7, 6, int(225 * smooth(3.0 - 3.0 * u) * smooth(1.9 - 1.9 * v))))
    return s


# ----------------------------------------------------------------------- shots
@dataclass
class Shot:
    seconds: float
    camera: Callable                      # (stage, u 0..1, t seconds) -> Camera
    subject: Callable                     # (stage) -> the point the picture is about
    start: Callable | None = None         # (stage) sets the scene
    tick: Callable | None = None          # (stage, t, dt) every frame
    cues: list = field(default_factory=list)      # [(t, fn(stage))]
    caption: str = ""
    caption_at: float = 0.4
    title: tuple = ()                     # (big line, small line)
    grade: tuple = ((255, 255, 255), (255, 255, 255))     # light at the start and the end
    fade_in: float = 0.0
    fade_out: float = 0.0
    release: bool = False                 # the black bars open towards the end
    light: object = None                  # the hour, from this shot on (see dragonspire.light)


class Cutscene(Scene):
    pause_world = True
    freeze_player = True
    show_hud = False
    wants_mouse = False

    def __init__(self, game, shots, on_done, prepare=None, music: str | None = None):
        super().__init__(game)
        self.shots = list(shots)
        self.on_done = on_done
        self.stage = Stage(game)
        self.index = 0
        self.t = 0.0                      # into the current shot
        self.total = 0.0
        if music:
            game.audio.play_music(music)
        if prepare is not None:
            prepare(self.stage)
        self._begin()

    @property
    def shot(self) -> Shot:
        return self.shots[self.index]

    def _begin(self) -> None:
        self.t = 0.0
        self.stage.cut = True
        self.waiting = sorted(self.shot.cues, key=lambda c: c[0])
        if self.shot.light is not None:
            self.game.set_light(self.shot.light)
        if self.shot.start is not None:
            self.shot.start(self.stage)

    # ------------------------------------------------------------- flow
    def on_event(self, e) -> None:
        if self.total < SKIP_GRACE:
            return
        if (e.type == pygame.KEYDOWN and e.key in SKIP_KEYS) or (e.type == pygame.MOUSEBUTTONDOWN and e.button == 1):
            self.finish()

    def finish(self) -> None:
        if not self.closed:
            self.close()
            self.on_done()

    def update(self, dt: float) -> None:
        if self.closed:
            return
        self.t += dt
        self.total += dt
        if self.t >= self.shot.seconds:
            if self.index + 1 >= len(self.shots):
                self.finish()
                return
            self.index += 1
            self._begin()
        cam = self.camera()
        self.stage.listener = (cam.x, cam.y, cam.yaw)
        while self.waiting and self.waiting[0][0] <= self.t:
            self.waiting.pop(0)[1](self.stage)
        if self.shot.tick is not None:
            self.shot.tick(self.stage, self.t, dt)
        self.stage.update(dt)
        self.game.audio.update(dt)

    # ------------------------------------------------------------- picture
    def camera(self) -> Camera:
        s = self.shot
        cam = s.camera(self.stage, min(1.0, self.t / s.seconds), self.t)
        k = self.stage.shake
        if k > 0.01:
            t = self.total * 47.0
            cam.yaw += 0.010 * k * math.sin(t)
            cam.pitch += 0.010 * k * math.sin(t * 1.31 + 1.0)
        return cam

    def caption(self) -> str:
        s = self.shot
        return s.caption if s.caption_at <= self.t < s.seconds - 0.15 else ""

    def _alpha(self, start: float, end: float, ramp: float = 0.6) -> float:
        return smooth(min((self.t - start) / ramp, (end - self.t) / ramp))

    def tone(self) -> tuple:
        """The light of the scene, fading included, as a colour to multiply the picture with."""
        s = self.shot
        tone = mix(*s.grade, min(1.0, self.t / s.seconds))
        dark = 1.0
        if s.fade_in:
            dark = min(dark, smooth(self.t / s.fade_in))
        if s.fade_out:
            dark = min(dark, smooth((s.seconds - self.t) / s.fade_out))
        return tuple(int(max(0, min(255, c * dark))) for c in tone)

    def draw(self, surf) -> None:
        s = self.shot
        W, H = surf.get_size()
        left = s.seconds - self.t
        bar = H * 0.115 * (smooth(left / 0.9) if s.release else 1.0)
        bar *= smooth(self.t / 0.7) if self.index == 0 else 1.0
        bar = int(bar)
        surf.fill((0, 0, 0), (0, 0, W, bar))
        surf.fill((0, 0, 0), (0, H - bar, W, bar))
        if s.title:
            self._draw_title(surf, self._alpha(1.2, s.seconds - 1.0, 0.9))
        if self.caption():
            self._draw_caption(surf, s.caption, self._alpha(s.caption_at, s.seconds - 0.15))
        if self.total > 1.0 and not s.release:
            hint = font(16).render("Space - skip", True, (170, 160, 140))
            hint.set_alpha(150)
            surf.blit(hint, hint.get_rect(bottomright=(W - 18, H - 8)))

    @staticmethod
    def _draw_caption(surf, line: str, alpha: float) -> None:
        W, H = surf.get_size()
        f = font(25)
        rows = wrap(line, f, int(W * 0.74))
        y = H * 0.945 - 15 * len(rows)
        for row in rows:
            for colour, off in (((0, 0, 0), 2), (CREAM, 0)):
                img = f.render(row, True, colour)
                img.set_alpha(int(255 * alpha))
                surf.blit(img, img.get_rect(midtop=(W // 2 + off, int(y) + off)))
            y += 30

    def _draw_title(self, surf, alpha: float) -> None:
        W, H = surf.get_size()
        shadow = pygame.transform.smoothscale(_dusk(), (int(W * 1.04), int(H * 0.36)))        # whatever is behind it, it can be read
        shadow.set_alpha(int(255 * alpha))
        surf.blit(shadow, shadow.get_rect(center=(W // 2, int(H * 0.405))))
        for line, size, y, colour in ((self.shot.title[0], 92, 0.36, GOLD), (self.shot.title[1], 32, 0.47, CREAM)):
            f = font(size, bold=size > 50)
            for c, off in (((20, 10, 4), 4), (colour, 0)):
                img = f.render(line, True, c)
                img.set_alpha(int(255 * alpha))
                surf.blit(img, img.get_rect(center=(W // 2 + off, int(H * y) + off)))
