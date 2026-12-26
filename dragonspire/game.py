"""Game object: owns the window, assets, the world simulation and the scene stack."""

from __future__ import annotations

import math
import os
import random

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

import numpy as np  # noqa: E402
import pygame  # noqa: E402

from . import flames, story  # noqa: E402
from .blaze import Fire  # noqa: E402
from .animals import Animal, build_animal_art  # noqa: E402
from .audio import Audio  # noqa: E402
from .challenges import RooftopRun  # noqa: E402
from .combat import Ballista, FirePatch, sword_strike, update_fire, update_projectiles  # noqa: E402
from .config import (DEFAULT_QUALITY, MAX_DIST, QUALITY_PRESETS, TEX_SIZE,  # noqa: E402
                     TITLE, WINDOW_SIZE)
from .cutscene import Cutscene, firework  # noqa: E402
from .cutscenes import HERO_SPOT, ending, opening  # noqa: E402
from .dialogue import DialogueRunner  # noqa: E402
from .dragon import Dragon  # noqa: E402
from .dragon_anim import DragonAnimator  # noqa: E402
from .dragon_art import build_dragon_portrait, paint_dragon  # noqa: E402
from .fx_art import build_bank_images, build_flame_images, build_fx_images, build_smoke_images  # noqa: E402
from .items import item_name  # noqa: E402
from .light import DAY  # noqa: E402
from .npc import NPC  # noqa: E402
from .npc_art import NpcArt, build_portrait  # noqa: E402
from .particles import Particles  # noqa: E402
from .player import InputState, Player  # noqa: E402
from .props import build_prop_images, build_sail_images  # noqa: E402
from .quests import QUESTS, QuestTracker, active_quests, objective  # noqa: E402
from .renderer import MASKS, Decal, Renderer  # noqa: E402
from .sprites import SpriteInstance, SpriteList  # noqa: E402
from .state import GameState, finite  # noqa: E402
from .textures import build_sky, build_textures  # noqa: E402
from . import save as savefile  # noqa: E402
from .inventory import quick_use  # noqa: E402
from .settings import Settings  # noqa: E402
from .ui import hud, screens, weapon  # noqa: E402
from .ui.dialogue_box import DialogueScene  # noqa: E402
from .ui.theme import ALARM, CREAM, GOLD, rich  # noqa: E402
from .ui.toasts import Toasts  # noqa: E402
from .keepsakes import Basket  # noqa: E402
from .flock import Flock  # noqa: E402
from .lessons import Lessons  # noqa: E402
from .lair import ARENA_FLOOR, ARENA_R  # noqa: E402
from .vengeance import Vengeance  # noqa: E402
from .worldgen import MAP_VERSION, build_eldmoor, in_old_crags  # noqa: E402

MOVE_CALLOUTS = {
    "vault": "VAULT", "mantle": "CLIMB", "wallrun": "WALL RUN", "walljump": "WALL JUMP",
    "wallkick": "WALL KICK", "slide": "SLIDE", "roll": "ROLL",
}

# player event -> (sound, volume)
EVENT_SOUNDS = {
    "step": ("step", 0.42), "swim": ("swim", 0.5), "jump": ("jump", 0.55), "land": ("land", 0.6),
    "land_hard": ("land_hard", 0.9), "roll": ("roll", 0.75), "slide": ("slide", 0.6), "splash": ("splash", 0.8),
    "vault": ("vault", 0.6), "mantle": ("vault", 0.5), "wallrun": ("wallrun", 0.6), "wallstep": ("step", 0.38),
    "walljump": ("jump", 0.7), "wallkick": ("vault", 0.7), "hurt": ("hurt", 0.8), "death": ("death", 0.9),
    "burn": ("fireball", 0.3),
}

PICKUP_SIZE = {"coin": 0.42, "dragon_scale": 0.62, "page": 0.5, "kite": 1.0}
PICKUP_SPARK = {"coin": (235, 235, 245), "dragon_scale": (255, 130, 50), "page": (250, 240, 200),
                "kite": (250, 210, 70)}
SWORD_DAMAGE, DRAGONBANE_DAMAGE, KEEN_DAMAGE = 25.0, 50.0, 70.0
FOLK_NEAR = 45.0               # people and animals farther away are updated in turns
SAIL_R = 6.0                   # length of a windmill's sails
CELEBRATION_BARKS = ["Hail the Dragonslayer!", "Free ale at the Swan & Lantern tonight!", "You did it!",
                     "The Ash-Wing is dead!", "Three cheers for the hero of Eldmoor!", "Finn's writing you a song!"]
BELL_SHOUTS = ["The bell!", "Who's up the bell tower?", "Hark - the bell!", "Saints preserve us!",
               "Is it the dragon?!", "Ring it again!"]


class Interactable:
    """Something in the world (not a person) that E does something to."""

    def __init__(self, name: str, prompt: str, action, title: str = ""):
        self.name = name
        self.prompt = prompt
        self.action = action
        self.title = title


def _angle_diff(a: float, b: float) -> float:
    return (a - b + math.pi) % (2 * math.pi) - math.pi


class Game:
    def __init__(self, headless: bool = False, quality: str | None = None):
        pygame.mixer.pre_init(22050, -16, 2, 512)
        pygame.init()
        self.headless = headless
        self.screen = pygame.display.set_mode(WINDOW_SIZE)
        pygame.display.set_caption(TITLE)
        self.clock = pygame.time.Clock()
        self.settings = Settings.load()
        if quality:
            self.settings.quality = quality
        self.quality = self.settings.quality or DEFAULT_QUALITY
        self.autosave = not headless
        self.textures = build_textures(TEX_SIZE)
        self.light = DAY
        self.skies: dict = {}            # name of a light -> (sky, haze)
        self.prop_images = build_prop_images()
        self.fx_images = build_fx_images()
        self.flame_images, self.bank_images, self.smoke_images = build_flame_images(), build_bank_images(), build_smoke_images()
        self.animal_art = build_animal_art()
        self.sail_images = build_sail_images()
        self.audio = Audio(enabled=not headless, warm=not headless)
        self.particles = Particles()
        self.tracker: QuestTracker | None = None
        self.basket: Basket | None = None       # by the fire in the great hall
        self.trial = None
        self.amb_timer = 3.0
        self.bell_cooldown = 0.0
        self.dragon: Dragon | None = None
        self.dragon_anim = DragonAnimator()
        self.ballistae: list = []
        self.projectiles: list = []
        self.fire_patches: list = []
        self.sword_swing = None          # seconds into the current swing, or None
        self.sword_cd = 0.0
        self.last_ballista = self.shot_from = None       # the last one fired; the one that brought the dragon down
        self.told_of_scales = False      # why it does so little to strike a dragon that is on its feet
        self.sword_struck = False
        self.using = False               # is E, or the button of the sword, held down?
        self.sword_shown = 0.0
        self.shake = 0.0
        self.victory_timer = None
        self.firework_timer = 2.0
        self.font_small = pygame.font.Font(None, 22)
        self.font = pygame.font.Font(None, 28)
        self.font_big = pygame.font.Font(None, 54)
        self.tale: Vengeance | None = None      # Dragon's Vengeance, while that is what is played
        self.town = None
        self.world = None
        self.player = None
        self.renderer = None
        self.state: GameState | None = None
        self.npcs: list[NPC] = []
        self.animals: list[Animal] = []
        self.npc_art = NpcArt()
        self.portraits: dict = {}
        self.rng = random.Random(1)
        self.time = 0.0
        self.folk_tick = 0
        self.show_fps = False
        self.running = True
        self.entered = False          # past the title screen and the opening
        self.mouse_sens = 0.0026
        self.still = 0.0              # seconds since the mouse was last moved
        self.callouts: list = []      # [text, time_left]
        self.toasts = Toasts()
        self.pending: list = []       # callables to run once the current dialogue closes
        self.dead_timer = 0.0
        self.fps = 0.0
        self.scenes: list = []
        self._map_cache = None
        self._mini_cache = None

    # ------------------------------------------------------------------ setup
    def start_new_game(self, tale: Vengeance | None = None) -> None:
        """A fresh world: that of the first game, or of the tale that comes after it."""
        self.tale = tale
        self.light = DAY
        self.town = build_eldmoor()
        self.world = self.town.world
        if tale is not None:
            tale.prepare(self.town)
        sx, sy, sz, yaw = self.town.spawn
        self.player = Player(sx, sy, sz, yaw)
        self.respawn_point = (sx, sy, sz, yaw)
        self.renderer = None
        self.set_quality(self.quality)
        self._build_prop_index()
        self.time = 0.0
        self.state = GameState()
        if tale is None:
            self.state.set_stage("main", 1)
            self.state.notices.clear()
        self._install_hooks()
        self.lessons = Lessons(self)
        self.flock = Flock(self) if tale is None else None
        self.tracker = QuestTracker(self.town, self.state) if tale is None else None
        self.basket = next((Basket(self, p) for p in self.town.props if p.kind == "covered_basket"), None)
        self.trial = None
        self.particles.clear()
        self._bell_target = Interactable("Chapel bell", "Ring the bell", self.ring_bell, "The Silent Bell")
        self.npcs = []
        if tale is None:
            self._setup_boss()
            self._spawn_npcs()
        else:
            self.dragon, self.victory_timer = None, None
            self.ballistae, self.projectiles, self.fire_patches = [], [], []
        self.pending = []
        self.shake = 0.0
        self.sword_swing, self.sword_shown = None, 0.0
        self._spawn_animals()
        self.scenes = []
        self.toasts = Toasts()
        self.callouts = []
        self.dead_timer = 0.0
        self._map_cache = None
        self._mini_cache = None
        self.apply_settings()

    # ------------------------------------------------------------ lifecycle
    def boot(self) -> None:
        """Fresh world behind the title screen."""
        self.entered = False
        self.start_new_game()
        self.push_scene(screens.TitleScene(self, savefile.has_save()))
        self.audio.play_music("town")

    def begin_play(self, load: bool = False) -> None:
        """Leave the title screen and start playing (optionally from the save)."""
        if load:
            data = savefile.load_game()
            if data is not None:
                self.apply_save(data)
        self.scenes = []
        if load:
            self._enter_world("Welcome back to Eldmoor")
        else:
            self.push_scene(opening(self, lambda: self._enter_world("Eldmoor")))

    def begin_vengeance(self, load: bool = False) -> None:
        """Start the tale that comes after the first game, or go on with it."""
        data = savefile.load_game(savefile.VENGEANCE) if load else None
        self.entered = False
        self.start_new_game(Vengeance(self))
        if data is not None and self.tale.resume(data):
            self.add_toast("Welcome back to Eldmoor", GOLD, 4.0)
            return
        if load:
            savefile.set_aside(savefile.VENGEANCE)
        self.tale.begin()
        if load:
            self.add_toast("The save file was damaged - starting afresh.", ALARM, 5.0)

    def _enter_world(self, greeting: str) -> None:
        self.entered = True
        self._mouse_mode()
        self.audio.play_music("town")
        self.add_toast(greeting, GOLD, 4.0)
        self.add_toast("Objective: " + objective(self.state, "main"), CREAM, 6.0)

    def worth_saving(self) -> bool:
        """Has anything been played yet?  Not on the title screen, nor during the opening."""
        return self.entered

    def quit(self) -> None:
        self.running = False

    def save_payload(self) -> dict:
        p = self.player
        return {
            "version": savefile.SAVE_VERSION,
            "state": self.state.to_dict(),
            "player": {"x": p.x, "y": p.y, "z": p.z, "yaw": p.yaw, "health": p.health,
                       "max_health": p.max_health, "stats": dict(p.stats)},
            "respawn": list(self.respawn_point),
            "gate_open": bool(self.town.gate_open),
            "map": MAP_VERSION,
            "dragon_hp": self.dragon.hp if self.dragon is not None else None,
            "time": self.time,
        }

    def save(self) -> bool:
        if self.player is None or self.state is None or not self.player.alive:
            return False
        if self.tale is not None:
            if not self.entered:
                return False
            return savefile.save_game({**self.save_payload(), "tale": self.tale.payload()}, savefile.VENGEANCE)
        return savefile.save_game(self.save_payload())

    def apply_save(self, data: dict) -> None:
        try:
            st = GameState.from_dict(data.get("state", {}))
            pd = data.get("player", {})
            old_map = data.get("map") != MAP_VERSION
            finite(pd)
            x, y = float(pd.get("x", self.player.x)), float(pd.get("y", self.player.y))
            if old_map and in_old_crags(x, y):
                x, y = self.town.poi["stairs_base"]
                pd = {**pd, "z": 0.0}
            if not (0.5 < x < self.world.w - 0.5 and 0.5 < y < self.world.h - 0.5):
                raise ValueError("player outside the map")
            self.state = st
            self._install_hooks()
            self.tracker = QuestTracker(self.town, self.state)
            self.trial = None
            p = self.player
            p.max_health = float(pd.get("max_health", 100.0))
            z = float(pd.get("z", 0.0))
            z = max(z, self.world.max_height_in_circle(x, y, p.radius, z))
            p.respawn(x, y, z, float(pd.get("yaw", 0.0)))
            p.health = max(1.0, min(p.max_health, float(pd.get("health", p.max_health))))
            p.stats.update({k: v for k, v in dict(pd.get("stats", {})).items() if k in p.stats})
            rp = data.get("respawn")
            if isinstance(rp, list) and len(rp) == 4:
                self.respawn_point = tuple(float(v) for v in rp)
                if old_map and in_old_crags(*self.respawn_point[:2]):
                    self.respawn_point = (*self.town.poi["stairs_base"], 0.0, 0.0)
            if data.get("gate_open"):
                self.town.open_north_gate()
            self.time = float(data.get("time", 0.0))
            self.on_load()
            hp = data.get("dragon_hp")
            if isinstance(hp, (int, float)) and math.isfinite(hp) and self.dragon.state != "dead":
                self.dragon.hp = max(1.0, min(self.dragon.max_hp, float(hp)))
        except (TypeError, ValueError, AttributeError, OverflowError):
            savefile.set_aside()
            self.add_toast("The save file was damaged - starting fresh.", ALARM, 5.0)

    def on_load(self) -> None:
        """Re-apply world changes recorded in the state (pickups taken, etc.)."""
        self._setup_boss()
        for npc in self.npcs:
            npc.festive = self.state.flag("dragon_slain")

    def fresh_dragon_pose(self) -> None:
        """Another dragon, or the same one somewhere else: forget how it last moved."""
        self.dragon_anim = DragonAnimator()

    def dragon_portrait(self):
        """The head of the dragon, for a conversation with it."""
        hide = self.dragon.hide
        if hide not in self.portraits:
            self.portraits[hide] = build_dragon_portrait(hide, 150)
        return self.portraits[hide]

    # --------------------------------------------------------------- boss
    def _setup_boss(self) -> None:
        town = self.town
        px, py = town.poi["dragon_perch"]
        cx, cy = town.poi["arena_center"]
        self.dragon = Dragon(px, py, self.world.height_at(px, py), arena=(cx, cy, ARENA_FLOOR, ARENA_R), seed=7)
        self.dragon_anim = DragonAnimator()
        self.ballistae = [Ballista(x, y, z) for (x, y, z) in town.tower_tops]
        self.last_ballista = self.shot_from = None
        self.projectiles = []
        self.fire_patches = []
        self.victory_timer = None
        if self.state is not None and self.state.flag("dragon_slain"):
            d = self.dragon
            d.force_stun(cx, cy, self.world)
            d.hp = 0.0
            d.state = "dead"
            d.death_reported = True
            if self.state.flag("ending_due"):        # saved between the last blow and the ending
                self.victory_timer = 1.0

    def _fight_checkpoint(self) -> tuple:
        """Where to rise again during the fight: on the pass, just outside the crater."""
        x, y = self.town.poi["fight_checkpoint"]
        cx, cy = self.town.poi["arena_center"]
        return x, y, self.world.height_at(x, y), math.atan2(cy - y, cx - x)

    def in_arena(self) -> bool:
        p = self.player
        cx, cy = self.town.poi["arena_center"]
        return math.hypot(p.x - cx, p.y - cy) < ARENA_R + 0.5 and p.z > ARENA_FLOOR - 2.0

    @property
    def fight_active(self) -> bool:
        d = self.dragon
        return d is not None and d.state not in ("dormant", "dead") and (self.tale is None or d.show_bar)

    def fire_resist(self) -> float:
        return 0.4 if self.state.flag("salved") else 0.0

    def fire_ballista(self, b) -> None:
        if not b.ready:
            self.sfx("deny", 0.6)
            return
        cam = self.player.camera()
        d = self.dragon
        bolt = b.fire(cam.yaw, cam.pitch, target=d if d is not None and d.hittable else None)
        if bolt is not None:
            self.last_ballista = b
            self.projectiles.append(bolt)
            self.sfx("ballista")
            self.shake = max(self.shake, 0.35)

    def attack(self) -> None:
        p = self.player
        if p is None or not p.alive or self.sword_cd > 0:
            return
        if self.tale is not None and (self.tale.chapter.hands_full or self.tale.chapter.strike()):
            return
        self.sword_cd = 0.45
        self.sword_swing = 0.0
        self.sword_struck = False
        self.sword_shown = 4.0
        self.sfx("swing", 0.7)

    def _update_sword(self, dt: float) -> None:
        self.sword_cd = max(0.0, self.sword_cd - dt)
        self.sword_shown = max(0.0, self.sword_shown - dt)
        if self.fight_active:
            self.sword_shown = max(self.sword_shown, 1.0)
        if self.sword_swing is None:
            return
        self.sword_swing += dt
        if not self.sword_struck and self.sword_swing >= 0.1:
            self.sword_struck = True
            dmg = DRAGONBANE_DAMAGE if self.state.count("dragonbane") else SWORD_DAMAGE
            if self.state.flag("keen"):
                dmg = KEEN_DAMAGE
            hit, part, dealt = sword_strike(self.player, self.dragon, dmg)
            if hit:
                x, y, z = self.dragon.head_pos() if part == "head" else self.dragon.center()
                self.sfx_at("hit", x, y, 1.0)
                self.particles.emit(x, y, z, 22, (255, 200, 120), color_end=(120, 20, 10), speed=4.0, life=0.5,
                                    spread=0.2, up=1.0, gravity=6.0, size=0.05)
                glanced = self.tale is None and dealt < dmg and self.dragon.state in ("intro", "ground", "takeoff")
                self.callouts.append(["Its scales turn the blade" if glanced else
                                      f"-{int(dealt)}" + ("  HEAD!" if part == "head" and dealt > dmg else ""), 1.0])
                if glanced and not self.told_of_scales:
                    self.told_of_scales = True
                    self.add_toast("Its scales turn the blade. Shoot it down again, and strike while it lies there.", GOLD, 6.0)
                self.shake = max(self.shake, 0.25)
        if self.sword_swing > 0.42:
            self.sword_swing = None

    def _update_boss(self, dt: float) -> None:
        d = self.dragon
        p = self.player
        st = self.state
        if (d is not None and d.state == "dormant" and p.alive and st.quest_stage("main") >= 7
                and not st.flag("dragon_slain") and self.in_arena()):
            d.wake()
            self.respawn_point = self._fight_checkpoint()
            self.audio.play_music("boss")
            self.add_toast("Vyrmathax, the Ash-Wing!", ALARM, 4.0)
            self.add_toast("Man the ballistae on the towers to bring it down.", CREAM, 6.0)
        if d is not None:
            d.fire_resist = self.fire_resist()
            for e in d.update(dt, self.world, p):
                self._dragon_event(e)
            self.dragon_anim.update(dt, d, p)
        for b in self.ballistae:
            b.update(dt)
        for e in update_projectiles(self.projectiles, dt, self.world, p, d, self.fire_resist()):
            self._projectile_event(e)
        self._event_effects(update_fire(self.fire_patches, dt, p, self.fire_resist()))
        self._boss_particles(dt)
        if self.victory_timer is not None:
            self.victory_timer -= dt
            if self.victory_timer <= 0 and p.alive and self.top_scene() is None:
                self.victory_timer = None
                self.push_scene(ending(self, self._after_ending))

    def _after_ending(self) -> None:
        """The hero is among the villagers now; the credits roll over their feast."""
        p = self.player
        x, y = self.find_spot(*HERO_SPOT)
        p.respawn(x, y, self.world.max_height_in_circle(x, y, p.radius), math.pi / 2)
        self.state.clear_flag("ending_due")
        self.pending_autosave = self.autosave
        self.projectiles, self.fire_patches = [], []
        self.shake = 0.0
        self.particles.clear()
        self.audio.play_music("victory")
        self.push_scene(screens.VictoryScene(self, dict(p.stats)))

    def _dragon_event(self, e) -> None:
        if self.tale is not None and self.tale.dragon_event(e):
            return
        d = self.dragon
        kind = e[0]
        hx, hy, _ = d.head_pos()
        if kind == "roar":
            self.sfx_at("roar", d.x, d.y, 1.6)
            self.shake = max(self.shake, 0.9)
        elif kind in ("takeoff", "flap"):
            self.sfx_at("wing", d.x, d.y, 1.0 if kind == "takeoff" else 0.6)
            if kind == "takeoff" and self.shot_from is not None:
                self._burn_ballista(self.shot_from)
                self.shot_from = None
        elif kind == "fireball":
            self.projectiles.append(e[1])
            self.sfx_at("fireball", hx, hy, 0.9)
        elif kind == "dive":
            self.sfx_at("roar", d.x, d.y, 0.8)
        elif kind == "breath_start":
            self.sfx_at("breath", hx, hy, 1.2)
        elif kind == "player_hit":
            self._event_effects(e[2])
        elif kind in ("bite", "tail"):
            self.sfx_at("hit" if e[1] else "swing", hx if kind == "bite" else d.x, hy if kind == "bite" else d.y)
            if e[1]:
                self.shake = max(self.shake, 0.5)
        elif kind == "crash":
            self.sfx_at("stomp", d.x, d.y, 1.6)
            self.shake = max(self.shake, 1.0)
            self.particles.emit(d.x, d.y, d.z + 0.3, 70, (120, 108, 96), color_end=(60, 54, 48), speed=6.0,
                                life=1.2, spread=1.5, up=1.0, gravity=3.0, size=0.12, drag=1.5)
        elif kind == "stunned":
            self.add_toast("It's down! Strike its head!", GOLD, 3.0)
        elif kind == "shake_off":
            self.sfx_at("roar", d.x, d.y, 1.4)
            self.sfx_at("stomp", d.x, d.y, 1.0)
            self.shake = max(self.shake, 0.8)
            self.particles.emit(d.x, d.y, d.z + 0.3, 50, (120, 108, 96), color_end=(60, 54, 48), speed=5.0,
                                life=1.0, spread=1.6, up=1.0, gravity=3.0, size=0.11, drag=1.5)
            self.add_toast("It heaves you off! Back to the ballistae!" if e[1] else "Vyrmathax shakes off the blows!",
                           ALARM, 3.0)
        elif kind == "enrage":
            self.add_toast("Vyrmathax is enraged! The lava rises!", ALARM, 4.0)
            self.sfx_at("roar", d.x, d.y, 1.6)
            self.shake = max(self.shake, 1.0)
            self._raise_lava()
        elif kind == "death":
            self.sfx_at("roar", d.x, d.y, 1.8)
            self.shake = max(self.shake, 1.2)
            self.add_toast("Vyrmathax falls!", GOLD, 4.0)
        elif kind == "dead":
            st = self.state
            st.set_flag("dragon_slain")
            st.set_flag("ending_due")
            savefile.remember_first_story()
            for npc in self.npcs:
                npc.festive = True
            if st.quest_stage("main") < 8:
                st.set_stage("main", 8)
            self.projectiles = []
            self.audio.play_music("victory")
            self.sfx("fanfare")
            self.respawn_point = (self.town.spawn[0], self.town.spawn[1], self.town.spawn[2], self.town.spawn[3])
            self.victory_timer = 2.0
        elif kind == "leave":
            self.audio.play_music("town")
            self.add_toast("Vyrmathax returns to its perch.", CREAM, 4.0)

    def after_victory(self) -> None:
        self.audio.play_music("town")

    def _burn_ballista(self, b) -> None:
        """It remembers where the bolt came from: the next one has to come from elsewhere."""
        d = self.dragon
        hx, hy, hz = d.head_pos()
        b.burning = b.BURNS
        self.fire_patches.append(FirePatch(b.x, b.y, b.z, 1.9, b.BURNS, 9.0))
        self.sfx_at("breath", hx, hy, 1.3)
        way = b.x - hx, b.y - hy, b.z + 1.0 - hz
        self.particles.emit(hx, hy, hz, 90, (255, 220, 120), color_end=(150, 30, 10), speed=math.hypot(*way) * 1.6, life=0.9,
                            spread=0.2, gravity=-1.0, size=0.14, drag=0.6, direction=way, cone=0.08)
        self.particles.emit(b.x, b.y, b.z + 0.8, 70, (255, 200, 90), color_end=(120, 30, 10), speed=3.5, life=1.3, spread=0.6, up=1.6, size=0.11)
        self.add_toast("It has set that ballista on fire! Use another!", ALARM, 4.5)

    def _projectile_event(self, e) -> None:
        kind = e[0]
        if kind == "explode":
            _, x, y, z = e
            self.sfx_at("explosion", x, y, 1.1)
            self.particles.emit(x, y, z, 50, (255, 190, 80), color_end=(90, 30, 10), speed=5.0, life=0.7,
                                spread=0.3, up=1.5, gravity=2.0, size=0.08)
            self.particles.emit(x, y, z + 0.4, 20, (70, 64, 60), color_end=(40, 38, 36), speed=1.2, life=1.6,
                                spread=0.4, up=1.6, size=0.12, drag=0.8)
            ground = self.world.height_at(x, y)
            if z - ground < 0.8 and self.world.liquid_at(x, y) is None:
                self.fire_patches.append(FirePatch(x, y, ground))
            p = self.player
            if math.hypot(p.x - x, p.y - y) < 6:
                self.shake = max(self.shake, 0.5)
        elif kind == "bolt_hit":
            _, part, dealt, x, y, z = e
            self.sfx_at("hit", x, y, 1.4)
            self.sfx_at("roar", x, y, 1.0)
            self.particles.emit(x, y, z, 40, (255, 120, 60), color_end=(80, 10, 10), speed=5.0, life=0.8,
                                spread=0.3, up=1.0, gravity=5.0, size=0.07)
            if dealt > 0:
                if dealt >= 50:
                    self.shot_from = self.last_ballista
                    self.add_toast(f"Direct hit! -{int(dealt)}", GOLD, 2.5)
                else:
                    self.add_toast(f"The bolt glances off its hide. -{int(dealt)}", CREAM, 2.5)
        elif kind == "bolt_stuck":
            _, x, y, z = e
            self.sfx_at("hit", x, y, 0.5)
            self.particles.emit(x, y, z, 10, (160, 140, 120), speed=2.0, life=0.4, spread=0.05, gravity=6.0,
                                size=0.04)
        elif kind == "player_hit":
            self._event_effects(e[2])

    def _boss_particles(self, dt: float) -> None:
        d = self.dragon
        pt = self.particles
        if d is not None and d.breathing > 0:
            hx, hy, hz = d.head_pos()
            fx, fy = math.cos(d.yaw), math.sin(d.yaw)
            # aim the gout at the player when they stand before the jaws, else at the ground ahead
            p = self.player
            tx, ty, tz = p.x - hx, p.y - hy, p.z + 1.0 - hz
            th = math.hypot(tx, ty)
            if 0.5 < th < 12.0 and (tx * fx + ty * fy) / th > 0.8:
                aim = (tx, ty, tz)
            else:
                gx, gy = hx + fx * 6.0, hy + fy * 6.0
                aim = (fx * 6.0, fy * 6.0, self.world.height_at(gx, gy) - hz)
            # start from the jaws as they are drawn
            mx, my, mz = self.dragon_anim.head_world(d, ahead=0.75, up=-0.2)
            aim = (aim[0] + hx - mx, aim[1] + hy - my, aim[2] + hz - mz)
            reach = math.sqrt(aim[0] ** 2 + aim[1] ** 2 + aim[2] ** 2)
            pt.emit(mx, my, mz, 16, (255, 220, 120), color_end=(150, 30, 10), speed=max(13.0, reach * 2.4),
                    life=0.75, spread=0.1, gravity=-1.0, size=0.12, drag=1.0, direction=aim, cone=0.2)
        if d is not None and (d.state == "dying" or (d.state == "dead" and self.rng.random() < 0.3)):
            x, y, z = d.center()
            pt.emit(x, y, z, 3, (255, 150, 60), color_end=(60, 20, 10), speed=1.0, life=1.6, spread=1.2,
                    up=1.6, size=0.05)
        for s in self.projectiles:
            if s.kind == "fireball":
                pt.emit(s.x, s.y, s.z, 3, (255, 170, 60), color_end=(80, 30, 10), speed=0.6, life=0.45, spread=0.15,
                        size=0.09)
            else:
                pt.emit(s.x, s.y, s.z, 1, (220, 210, 190), speed=0.1, life=0.25, spread=0.02, size=0.03)
        for f in self.fire_patches:
            if self.rng.random() < dt * 30:
                pt.emit(f.x, f.y, f.z + 0.1, 2, (255, 160, 50), color_end=(90, 20, 10), speed=0.5, life=0.6,
                        spread=f.r * 0.45, up=1.8, size=0.07)

    def _raise_lava(self) -> None:
        """Enraged: the lava pools in the arena spill over their edges."""
        from .materials import M
        w = self.world
        cx, cy = self.town.poi["arena_center"]
        cells = []
        for x in range(int(cx - ARENA_R), int(cx + ARENA_R) + 1):
            for y in range(int(cy - ARENA_R), int(cy + ARENA_R) + 1):
                if w.liquid_at(x + 0.5, y + 0.5) is not None:
                    cells.append((x, y))
        grow = set()
        for (x, y) in cells:
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    nx, ny = x + dx, y + dy
                    if abs(float(w.heights[nx, ny]) - ARENA_FLOOR) < 0.01 and w.liquid_at(nx + 0.5, ny + 0.5) is None:
                        grow.add((nx, ny))
        for (x, y) in grow:
            w.set_cell(x, y, ARENA_FLOOR - 0.3, M.DARK_STONE, M.LAVA)

    def apply_settings(self) -> None:
        s = self.settings.clamp()
        self.mouse_sens = 0.0026 * s.sensitivity
        self.invert_y = s.invert_y
        if self.player is not None:
            self.player.base_plane = s.plane
            self.player.bob_scale = 1.0 if s.head_bob else 0.0
        if self.world is not None and s.quality != self.quality:
            self.set_quality(s.quality)
        self.quality = s.quality
        self.apply_audio_settings()

    def apply_audio_settings(self) -> None:
        s = self.settings
        audio = getattr(self, "audio", None)
        if audio is not None:
            audio.set_volumes(s.master_volume, s.music_volume, s.sfx_volume)

    def set_quality(self, quality: str) -> None:
        self.quality = quality if quality in QUALITY_PRESETS else DEFAULT_QUALITY
        rw, rh = QUALITY_PRESETS[self.quality]
        if self.renderer is None or self.renderer.world is not self.world:
            self.renderer = Renderer(self.world, self.textures, *self._sky(self.light), rw, rh, self.light)
        else:
            self.renderer.set_resolution(rw, rh)
        self.frame_surf = pygame.Surface((rw, rh), 0, 32, MASKS)

    def _sky(self, light) -> tuple:
        """The sky and the haze under a light."""
        if light.name not in self.skies:
            self.skies[light.name] = (build_sky(1024, 512, light=light), build_sky(1024, 512, haze_only=True, light=light))
        return self.skies[light.name]

    def set_light(self, light) -> None:
        """Another time of day."""
        if light is self.light:
            return
        self.light = light
        if light.cast:
            self.world.compute_shadows(light.azimuth, light.elevation)
        else:
            self.world.shadow = None
        self.renderer.relight(self.textures, *self._sky(light), light)
        self._build_prop_index()

    def _build_prop_index(self) -> None:
        """Everything that stands still, as one list for the renderer."""
        out = []
        lit = self.light.lamps
        for i, p in enumerate(self.town.props):
            if p.kind == "lamp":
                out.append(SpriteInstance(p.x, p.y, p.z, p.height, self.prop_images[p.kind][0 if lit else 1], fullbright=lit))
                continue
            variants = self.prop_images[p.kind]
            out.append(SpriteInstance(p.x, p.y, p.z, p.height, variants[i % len(variants)]))
        self.scenery = SpriteList(self.world, out, self.light.figures)

    def find_spot(self, x: float, y: float, radius: float = 3.0, clearance: float = 0.45):
        """Nearest flat, dry, unobstructed standing spot near (x, y) at street level."""
        w = self.world
        steps = int(radius / 0.25)
        base = min((w.height_at(x + i * 0.5, y + j * 0.5) for i in range(-4, 5) for j in range(-4, 5)
                    if w.liquid_at(x + i * 0.5, y + j * 0.5) is None), default=w.height_at(x, y))
        best = None
        for i in range(-steps, steps + 1):
            for j in range(-steps, steps + 1):
                cx, cy = x + i * 0.25, y + j * 0.25
                d = i * i + j * j
                if best is not None and d >= best[0]:
                    continue
                h = w.height_at(cx, cy)
                if abs(h - base) > 0.3 or w.liquid_at(cx, cy) is not None:
                    continue
                if w.max_height_in_circle(cx, cy, clearance) > h + 0.05:
                    continue
                best = (d, cx, cy)
        if best is None:
            return x, y
        return best[1], best[2]

    def find_room_spot(self, x: float, y: float, z: float):
        """Nearest clear bit of floor to (x, y) inside the same building."""
        w = self.world
        spots = [(i * i + j * j, x + i * 0.2, y + j * 0.2) for i in range(-12, 13) for j in range(-12, 13)]
        for _, cx, cy in sorted(spots):
            if w.indoors(cx, cy, z + 0.1) and w.max_height_in_circle(cx, cy, 0.4, z) <= z + 0.02:
                return cx, cy
        return x, y

    def _spawn_npcs(self) -> None:
        self.npcs = []
        for (nid, name, title, (x, y), wander, style_key, dlg, barks) in story.CAST:
            indoors = story.INDOORS.get(nid)
            life = dict(story.LIFE.get(nid, {}))
            face = life.pop("face", None)
            if "orbit" in life or "path" in life:
                sx, sy = x, y
            else:
                sx, sy = self.find_spot(x, y) if indoors is None else self.find_room_spot(x, y, indoors[0])
            if face is None:
                face = self.rng.uniform(-math.pi, math.pi) if indoors is None else indoors[1]
            npc = NPC(nid, name, sx, sy, story.STYLES[style_key], dlg, wander=wander, title=title,
                      barks=barks, facing=face, z=None if indoors is None else indoors[0], **life)
            npc.festive = self.state.flag("dragon_slain")
            npc.phase = self.rng.random()
            npc.style_key = style_key
            npc.update(0.0, self.world, self.player, self.rng)
            self.npcs.append(npc)
        self.npc_art.prepare(self.npcs)

    def _spawn_animals(self) -> None:
        self.animals = []
        for i, (kind, x, y, roam) in enumerate(self.town.animals):
            if kind != "duck":
                x, y = self.find_spot(x, y)
            a = Animal(kind, x, y, roam, seed=i)
            a.update(0.0, self.world)
            self.animals.append(a)

    def _update_folk(self, dt: float) -> None:
        """People and animals; those far out of sight take turns."""
        p = self.player
        self.folk_tick = (self.folk_tick + 1) % 4
        for i, who in enumerate(self.npcs + self.animals):
            if (who.x - p.x) ** 2 + (who.y - p.y) ** 2 > FOLK_NEAR * FOLK_NEAR:
                if i % 4 != self.folk_tick:
                    continue
                k = 4 * dt
            else:
                k = dt
            if isinstance(who, NPC):
                who.update(k, self.world, p, self.rng)
            else:
                friend = self.flock is not None and self.flock.tame and who.kind in ("sheep", "stray")
                who.update(k, self.world, None if friend else p)
        if self.flock is not None:
            self.flock.update(dt)

    def npc(self, nid: str) -> NPC | None:
        for n in self.npcs:
            if n.id == nid:
                return n
        return None

    def portrait_for(self, npc: NPC):
        p = self.portraits.get(npc.style_key)
        if p is None:
            p = build_portrait(npc.style, 150)
            self.portraits[npc.style_key] = p
        return p

    # ------------------------------------------------------------- hooks
    def _install_hooks(self) -> None:
        st = self.state
        st.hooks["open_gate"] = lambda arg: self.open_gate()
        st.hooks["heal"] = lambda arg: self.player.heal(float(arg or 100))
        st.hooks["bless"] = lambda arg: self.bless()
        st.hooks["start_trial"] = lambda arg: self.pending.append(lambda: self.start_trial(arg))
        st.hooks["open_shop"] = lambda arg: self.pending.append(lambda: self.open_shop(arg))
        st.hooks["play_song"] = lambda arg: self.play_song(arg)
        if self.tale is not None:
            st.hooks["tale"] = self.tale.act

    def open_gate(self) -> None:
        if not self.town.gate_open:
            self.town.open_north_gate()
            self.add_toast("The north gate grinds open!", GOLD, 4.0)
            self.sfx("gate")

    def bless(self) -> None:
        self.player.max_health += 25
        self.player.health = self.player.max_health
        self.state.set_flag("blessed")
        self.add_toast("Blessed: +25 maximum health", GOLD, 4.0)

    @property
    def racing(self) -> bool:
        return self.trial is not None and self.trial.active

    def start_trial(self, name) -> None:
        if self.trial is None:
            self.trial = RooftopRun(self.town, self.state)
        t = self.trial
        x, y, z, yaw = t.start_pos
        p = self.player
        p.respawn(x, y, max(z, self.world.max_height_in_circle(x, y, p.radius)), yaw)
        t.start(p)
        self.add_toast(f"{t.name}: follow the banners! Gold under {int(t.gold_time)} s.", GOLD, 4.5)

    def ring_bell(self) -> None:
        if self.bell_cooldown > 0:
            return
        self.bell_cooldown = 2.2
        self.tracker.ring_bell()
        bx, by, bz = self.tracker.bell
        self.sfx("bell", 1.0)
        self.particles.emit(bx, by, bz + 1.6, 30, (255, 220, 140), speed=2.5, life=1.0, spread=0.2, up=0.5,
                            gravity=1.0, size=0.05)
        for npc in self.npcs:
            if not npc.talking and math.hypot(npc.x - bx, npc.y - by) < 50 and self.rng.random() < 0.55:
                npc.say(self.rng.choice(BELL_SHOUTS), 3.0)

    def open_shop(self, shop) -> None:
        self.push_scene(screens.ShopScene(self, shop or "mirela"))

    def play_song(self, name) -> None:
        self.sfx("lute")

    def sfx(self, name: str, volume: float = 1.0) -> None:
        self.audio.play(name, volume)

    def sfx_at(self, name: str, x: float, y: float, volume: float = 1.0) -> None:
        cam = self.player.camera()
        self.audio.play_at(name, x, y, (cam.x, cam.y, cam.yaw), volume)

    def after_dialogue(self) -> None:
        todo, self.pending = self.pending, []
        for fn in todo:
            fn()

    # ------------------------------------------------------------- scenes
    def push_scene(self, scene) -> None:
        self.scenes.append(scene)
        self._mouse_mode()

    def pop_scene(self, scene) -> None:
        if scene in self.scenes:
            self.scenes.remove(scene)
        self._mouse_mode()

    def top_scene(self):
        return self.scenes[-1] if self.scenes else None

    def _mouse_mode(self) -> None:
        self.set_mouse_capture(not any(s.wants_mouse for s in self.scenes))

    def talk_to(self, npc: NPC) -> None:
        tree = story.DIALOGUES[npc.dialogue] if self.tale is None else self.tale.dialogue(npc)
        runner = DialogueRunner(tree, self.state)
        npc.bark = None
        self.push_scene(DialogueScene(self, npc, runner, self.portrait_for(npc)))

    def look_at(self, x: float, y: float, z: float, dt: float) -> None:
        p = self.player
        cam = p.camera()
        want_yaw = math.atan2(y - cam.y, x - cam.x)
        d = math.hypot(x - cam.x, y - cam.y)
        want_pitch = max(-0.6, min(0.6, math.atan2(z - cam.z, max(d, 0.3)) * 0.8))
        k = min(1.0, dt * 5.0)
        p.yaw += _angle_diff(want_yaw, p.yaw) * k
        p.pitch += (want_pitch - p.pitch) * k

    # ----------------------------------------------------------------- world
    def beast_sprite(self, a: Animal, cam) -> SpriteInstance:
        img = self.animal_art[(a.kind, *a.frame(), a.view_for(cam.x, cam.y))]
        return SpriteInstance(a.x, a.y, a.z, a.height, img, tag=a)

    def sail_sprites(self, cam, t: float):
        """The windmills' sails, which face south."""
        fx, fy = math.cos(cam.yaw), math.sin(cam.yaw)
        for (x, y, top) in self.town.windmills:
            dx, dy = x - cam.x, y + 3.7 - cam.y
            d = math.hypot(dx, dy)
            if d <= MAX_DIST and dx * fx + dy * fy >= -1.0:
                img = self.sail_images[int((t * 0.45 + x) % 1.0 * len(self.sail_images))]
                yield SpriteInstance(x, y + 3.7, top - 1.3 - SAIL_R, 2 * SAIL_R, img,
                                     width=2 * SAIL_R * max(0.1, abs(dy) / max(0.1, d)), tag="sails")

    def stage(self):
        """What a running cutscene shows instead of the living world, or None."""
        top = self.top_scene()
        return top.stage if isinstance(top, Cutscene) else None

    def dynamic_sprites(self, cam) -> list:
        stage = self.stage()
        if stage is not None:
            return stage.sprites(cam)
        out = []
        fx, fy = math.cos(cam.yaw), math.sin(cam.yaw)
        visible = cam.field(MAX_DIST, self.renderer.h / self.renderer.w)
        for npc in self.npcs:
            if not visible(npc.x, npc.y):
                continue
            out.append(self.npc_art.billboard(npc, cam))
        for a in self.animals:
            if visible(a.x, a.y) and (a.x - cam.x) ** 2 + (a.y - cam.y) ** 2 < 40 * 40:
                out.append(self.beast_sprite(a, cam))
        fx_img = self.fx_images
        t = self.time
        out += self.sail_sprites(cam, t)
        if self.tracker is not None:
            for pk in self.tracker.pickups:
                if pk.taken or not visible(pk.x, pk.y):
                    continue
                img = fx_img[pk.kind]
                ph = pk.x * 1.37 + pk.y * 0.71
                size = PICKUP_SIZE[pk.kind]
                spin = 0.15 + 0.85 * abs(math.cos(t * 2.2 + ph)) if pk.kind in ("coin", "dragon_scale") else 1.0
                bob = 0.12 * math.sin(t * 2.4 + ph)
                out.append(SpriteInstance(pk.x, pk.y, pk.z + 0.3 + bob, size, img, width=size * img.aspect * spin,
                                          fullbright=pk.kind != "page", tag=pk))
                if pk.kind == "dragon_scale":
                    out.append(SpriteInstance(pk.x, pk.y, pk.z, 4.5, fx_img["beam"], width=1.1, blend="add",
                                              fullbright=True))
            bx, by, bz = self.tracker.bell
            if visible(bx, by):
                out.append(SpriteInstance(bx, by, bz, 2.5, fx_img["bell"], width=1.9))
        if self.tale is not None:
            out += self.tale.chapter.sprites(cam, visible)
        d = self.dragon
        if d is not None:
            dx, dy = d.x - cam.x, d.y - cam.y
            if dx * dx + dy * dy <= (MAX_DIST + 12) ** 2 and dx * fx + dy * fy >= -9.0:
                if self.dragon_anim.pose is None:
                    self.dragon_anim.update(0.0, d, self.player)
                picture = paint_dragon(self.dragon_anim, d, self.renderer, cam)
                if picture is not None:
                    out.append(picture)
        for b in self.ballistae:
            if visible(b.x, b.y) and math.hypot(b.x - cam.x, b.y - cam.y) > 2.5:
                out.append(SpriteInstance(b.x, b.y, b.z, 1.4, fx_img["ballista"]))
        for i, f in enumerate(self.fire_patches):
            if visible(f.x, f.y):
                out += flames.fire(self, Fire(f.x, f.y, f.z - 0.1, 1.2 * f.r), i, self.time, cam, min(1.0, 0.25 + f.life))
        for s in self.projectiles:
            if visible(s.x, s.y):
                if s.kind == "fireball":
                    out.append(SpriteInstance(s.x, s.y, s.z - 0.45, 0.9, fx_img["fireball"], fullbright=True))
                else:
                    out.append(SpriteInstance(s.x, s.y, s.z - 0.1, 0.2, fx_img["bolt"], width=0.8))
        trial = self.trial if self.trial is not None else None
        cps = trial.checkpoints if trial is not None else ()
        nxt = trial.next_index if trial is not None and trial.active else -1
        for i, (x, y, z) in enumerate(cps):
            if not visible(x, y):
                continue
            last = i == len(cps) - 1
            out.append(SpriteInstance(x + 0.35, y + 0.35, z, 1.7, fx_img["pennant_gold" if last else "pennant"]))
            if i == nxt:
                out.append(SpriteInstance(x, y, z, 7.0, fx_img["beam"], width=1.6, blend="add", fullbright=True))
            elif i == nxt + 1:
                out.append(SpriteInstance(x, y, z, 4.0, fx_img["beam_blue"], width=0.9, blend="add",
                                          fullbright=True))
        return out

    def interact_target(self):
        """The NPC or object the player would use by pressing E, if any."""
        p = self.player
        if p is None or not p.alive or self.racing:
            return None
        fx, fy = math.cos(p.yaw), math.sin(p.yaw)
        best, bd = None, 2.7
        for npc in self.npcs:
            dx, dy = npc.x - p.x, npc.y - p.y
            d = math.hypot(dx, dy)
            if d > bd or abs(npc.z - p.z) > 1.7 or not npc.dialogue:
                continue
            if d > 0.05 and (dx * fx + dy * fy) / d < 0.5:
                continue
            if not self.world.line_of_sight(p.x, p.y, p.z + 1.6, npc.x, npc.y, npc.z + npc.height * 0.9, 0.1):
                continue                       # no chatting through walls
            best, bd = npc, d
        if best is not None:
            return best
        for target in self.object_targets():
            return target
        return None

    def object_targets(self):
        """Usable objects in reach, nearest first."""
        p = self.player
        if self.tale is not None:
            yield from self.tale.chapter.targets()
        if self.basket is not None and self.basket.within_reach():
            yield Interactable("basket", "Lift the cloth", self.basket.lift_the_cloth, "A basket, set where it is warm")
        if self.tracker is not None and self.tracker.bell_in_reach(p):
            yield self._bell_target
        for b in self.ballistae:
            if math.hypot(p.x - b.x, p.y - b.y) < 2.0 and p.z >= b.z - 0.6:
                prompt = ("Fire the ballista" if b.ready else f"The ballista is on fire... {b.burning:.0f}s" if b.burning > 0
                          else f"Ballista reloading... {b.cooldown:.0f}s")
                yield Interactable("Ballista", prompt, lambda b=b: self.fire_ballista(b),
                                   "Use one of the others" if b.burning > 0 else "Aim at the dragon")

    def manned_ballista(self):
        p = self.player
        for b in self.ballistae:
            if math.hypot(p.x - b.x, p.y - b.y) < 1.3 and p.z >= b.z - 0.6:
                return b
        return None

    def interact(self) -> None:
        target = self.interact_target()
        if isinstance(target, NPC):
            self.talk_to(target)
        elif isinstance(target, Interactable):
            target.action()

    def step(self, dt: float, inp: InputState) -> list:
        self.time += dt
        self.using = inp.use
        self.still = 0.0 if inp.look_dx or inp.look_dy else self.still + dt
        p = self.player
        p.spared = isinstance(self.top_scene(), DialogueScene)
        trial = self.trial
        if trial is not None and trial.counting_down:
            inp = InputState(look_dx=inp.look_dx, look_dy=inp.look_dy)
        if self.tale is not None:
            p.pace = self.tale.chapter.pace
            if self.tale.chapter.hands_full:
                inp.sprint = False
        events = p.update(dt, inp, self.world)
        for e in events:
            if e in MOVE_CALLOUTS:
                self.callouts.append([MOVE_CALLOUTS[e], 1.0])
        self._event_effects(events)
        self.lessons.update(dt, inp, events)
        self.callouts = [[t, life - dt] for t, life in self.callouts if life - dt > 0][-4:]
        self._update_folk(dt)
        self._barks(dt)
        self.bell_cooldown = max(0.0, self.bell_cooldown - dt)
        if self.tracker is not None:
            self.tracker.update(p, dt)
            self._tracker_events(dt)
        if trial is not None:
            trial.update(p, dt)
            self._trial_events()
        if self.tale is not None:
            self.tale.player_events(events)
            self.tale.update(dt)
        self._update_boss(dt)
        self._update_sword(dt)
        self.shake = max(0.0, self.shake - dt * 1.8)
        self.particles.update(dt, self.world)
        self._ambience(dt)
        if self.basket is not None:
            self.basket.update(dt)
        self._drain_notices()
        self.toasts.update(dt)
        if not p.alive:
            self.dead_timer += dt
            if self.dead_timer > 1.3 and not any(isinstance(sc, screens.DeathScene) for sc in self.scenes):
                self.push_scene(screens.DeathScene(self))
        # fell out of the world somehow
        if p.z < -20:
            self.respawn()
        return events

    def _event_effects(self, events) -> None:
        p = self.player
        for e in events:
            snd = EVENT_SOUNDS.get(e)
            if snd is not None:
                self.sfx(*snd)
            if e in ("land_hard", "roll"):
                self.particles.emit(p.x, p.y, p.z + 0.05, 18, (150, 132, 108), speed=1.6, life=0.6, spread=0.2,
                                    up=0.6, gravity=2.5, size=0.06, drag=2.0)
            elif e == "splash":
                self.particles.emit(p.x, p.y, p.z + 0.1, 40, (190, 220, 240), speed=2.4, life=0.8, spread=0.2,
                                    up=2.6, gravity=9.0, size=0.04)
            elif e == "burn":
                self.particles.emit(p.x, p.y, p.z + 0.2, 10, (255, 170, 60), color_end=(90, 30, 10), speed=0.6,
                                    life=0.8, spread=0.25, up=1.2, size=0.04)

    def _tracker_events(self, dt: float) -> None:
        tr = self.tracker
        for kind, arg in tr.events:
            if kind == "collect":
                pk = arg
                self.particles.emit(pk.x, pk.y, pk.z + 0.6, 26, PICKUP_SPARK[pk.kind], speed=2.2, life=0.7,
                                    spread=0.1, up=1.2, gravity=3.0, size=0.04)
            elif kind == "tower":
                self.sfx("checkpoint")
        tr.events.clear()
        # glinting dragon scales nearby
        p = self.player
        for pk in tr.pickups:
            if pk.kind == "dragon_scale" and not pk.taken and self.rng.random() < dt * 6:
                if abs(pk.x - p.x) < 40 and abs(pk.y - p.y) < 40:
                    self.particles.emit(pk.x, pk.y, pk.z + 0.6, 1, (255, 190, 90), color_end=(120, 40, 10),
                                        speed=0.4, life=1.2, spread=0.25, up=0.7, size=0.035)

    def _trial_events(self) -> None:
        t = self.trial
        for kind, arg in t.events:
            if kind == "beep":
                self.sfx("beep")
            elif kind == "go":
                self.sfx("go")
            elif kind == "checkpoint":
                self.sfx("checkpoint")
                x, y, z = t.checkpoints[arg - 1]
                self.particles.emit(x, y, z + 1.0, 30, (255, 214, 110), speed=2.5, life=0.8, spread=0.3, up=1.0,
                                    gravity=2.0, size=0.05)
            elif kind == "finish":
                self.sfx("fanfare")
            elif kind == "fail":
                self.sfx("deny")
        t.events.clear()

    def _ambience(self, dt: float) -> None:
        p = self.player
        inside = self.world.indoors(p.x, p.y, p.z)
        self.audio.set_ambience(0.0 if inside else max(0.1, min(1.0, (p.z - 2.0) / 12.0)))
        self.amb_timer -= dt
        if self.amb_timer <= 0:
            self.amb_timer = self.rng.uniform(3.5, 9.0)
            a = self.rng.uniform(0, math.tau)
            d = self.rng.uniform(6, 20)
            name, loud = ("bird", 0.7) if self.tale is None else self.rng.choice(self.tale.chapter.sounds)
            self.sfx_at(name, p.x + math.cos(a) * d, p.y + math.sin(a) * d, loud * (0.3 if inside else 1.0))
        self.audio.update(dt)

    def _barks(self, dt: float) -> None:
        p = self.player
        party = self.state.flag("dragon_slain")
        for npc in self.npcs:
            if npc.talking or npc.bark is not None or npc.bark_cooldown > 0 or not npc.barks:
                continue
            d = math.hypot(npc.x - p.x, npc.y - p.y)
            if 1.5 < d < 7.0 and self.rng.random() < dt * 0.5:
                lines = CELEBRATION_BARKS if party and self.rng.random() < 0.6 else npc.barks
                npc.say(self.rng.choice(lines))
        if party:
            self._fireworks(dt)

    def _fireworks(self, dt: float) -> None:
        """After the dragon falls, Eldmoor celebrates over the market square and the village green."""
        p = self.player
        mx, my = min((self.town.poi[k][:2] for k in ("market_square", "village_green")),
                     key=lambda q: math.hypot(p.x - q[0], p.y - q[1]))
        if math.hypot(p.x - mx, p.y - my) > 60:
            return
        self.firework_timer -= dt
        if self.firework_timer > 0:
            return
        self.firework_timer = self.rng.uniform(1.2, 3.0)
        x, y = mx + self.rng.uniform(-14, 14), my + self.rng.uniform(-14, 14)
        firework(self.particles, self.rng, x, y, 24 + self.rng.uniform(0, 8))
        self.sfx_at("explosion", x, y, 0.35)

    def add_toast(self, msg: str, color=CREAM, seconds: float = 3.5) -> None:
        self.toasts.add(msg, color, seconds)

    def _drain_notices(self) -> None:
        st = self.state
        if st is None:
            return
        for kind, payload in st.notices:
            if kind == "item":
                item, n = payload
                self.add_toast(f"+ {item_name(item)}" + (f" x{n}" if n > 1 else ""), GOLD)
                self.sfx("pickup")
            elif kind == "item_lost":
                item, n = payload
                self.add_toast(f"- {item_name(item)}" + (f" x{n}" if n > 1 else ""), (220, 190, 170))
            elif kind == "gold":
                self.add_toast(f"{'+' if payload > 0 else ''}{payload} gold", (255, 214, 90))
                self.sfx("coin")
            elif kind == "quest":
                qid, stage = payload
                q = QUESTS.get(qid)
                if q is None:
                    continue
                if stage >= q["final"]:
                    if self.tale is None:                        # no fanfare for how that one ends
                        self.add_toast(f"Quest complete: {q['title']}", GOLD, 5.0)
                        self.sfx("fanfare")
                else:
                    self.sfx("quest")
                    if self.tale is not None:                    # there the chapters say it themselves
                        pass
                    elif stage == 1 and qid != "main":
                        self.add_toast(f"New quest: {q['title']}", GOLD, 5.0)
                    else:
                        self.add_toast(objective(st, qid), CREAM, 5.0)
                if self.autosave:
                    self.pending_autosave = True
            elif kind == "text":
                self.add_toast(str(payload), CREAM)
        st.notices.clear()
        if getattr(self, "pending_autosave", False) and self.top_scene() is None:
            self.pending_autosave = False
            self.save()

    # ----------------------------------------------------------- objectives
    QUEST_TARGETS = {
        ("main", 1): "npc:aldric", ("main", 2): "npc:wren", ("main", 3): "npc:aldric",
        ("main", 4): "pickup:dragon_scale", ("main", 5): "npc:bram", ("main", 6): "npc:aldric",
        ("main", 7): "poi:arena_center", ("main", 8): "npc:aldric",
        ("pages", 1): "pickup:page", ("pages", 2): "npc:tomas",
        ("kite", 1): "pickup:kite", ("kite", 2): "npc:pip",
        ("flock", 1): "stray", ("flock", 2): "npc:edda",
        ("walls", 1): "towers", ("walls", 2): "npc:hilde",
        ("bell", 1): "poi:bell_tower_top", ("bell", 2): "npc:maeve",
    }

    def objective_target(self, qid: str):
        """World (x, y) the compass should point at for a quest, or None."""
        spec = self.QUEST_TARGETS.get((qid, self.state.quest_stage(qid)))
        if spec is None:
            return None
        kind, _, arg = spec.partition(":")
        if kind == "npc":
            n = self.npc(arg)
            return (n.x, n.y) if n else None
        if kind == "poi":
            v = self.town.poi.get(arg)
            return (v[0], v[1]) if v else None
        if kind == "pickup":
            return self.nearest_pickup(arg)
        if kind == "towers":
            return self.nearest_tower()
        if kind == "stray":
            goal = self.flock.goal()
            return goal[:2] if goal else None
        return None

    PLACE_NAMES = {"arena_center": "The Dragonspire", "bell_tower_top": "The bell", "dragon_scale": "Dragon scale", "page": "A lost page",
                   "kite": "Pip's kite", "towers": "Corner tower"}

    def objective_name(self, qid: str) -> str:
        """Whom or what the compass points at for a quest."""
        kind, _, arg = self.QUEST_TARGETS[(qid, self.state.quest_stage(qid))].partition(":")
        if kind == "stray":
            return self.flock.goal()[2]
        return self.npc(arg).name if kind == "npc" else self.PLACE_NAMES[arg or kind]

    def nearest_pickup(self, kind: str):
        if self.tracker is None:
            return None
        pk = self.tracker.nearest(kind, self.player.x, self.player.y)
        return (pk.x, pk.y) if pk is not None else None

    def nearest_tower(self):
        if self.tracker is None:
            return None
        return self.tracker.next_tower(self.player.x, self.player.y)

    def compass_markers(self) -> list:
        if self.tale is not None:
            return self.tale.chapter.markers()
        out = []
        trial = self.trial
        if trial is not None and trial.active:
            x, y, _ = trial.next_checkpoint()
            out.append((x, y, GOLD, f"Checkpoint {trial.next_index + 1}/{len(trial.checkpoints)}"))
        d, p = self.dragon, self.player
        if d is not None and self.fight_active and d.state in ("intro", "takeoff", "fly", "dive", "ground"):
            for b in sorted((b for b in self.ballistae if b.burning <= 0), key=lambda b: math.hypot(b.x - p.x, b.y - p.y)):
                out.append((b.x, b.y, GOLD, "" if out else "Ballista"))
            return out
        goals = [(q, t) for q in active_quests(self.state) if (t := self.objective_target(q)) is not None]
        errands = sorted(goals[1:], key=lambda g: math.hypot(g[1][0] - p.x, g[1][1] - p.y))
        for i, (qid, t) in enumerate(goals[:1] + errands[:2]):
            first = i == 0 and not out
            # the others are named only when one looks towards them
            looked_at = abs(math.remainder(math.atan2(t[1] - p.y, t[0] - p.x) - p.yaw, math.tau)) < 0.25
            out.append((t[0], t[1], GOLD if first else (150, 200, 240), self.objective_name(qid) if first or looked_at else ""))
        return out

    def map_surface(self):
        if self._map_cache is None or self._map_cache[0] != self.world.version:
            self._map_cache = (self.world.version, hud.build_map_surface(self.world, self.textures))
        return self._map_cache[1]

    def minimap_surface(self):
        if self._mini_cache is None or self._mini_cache[0] != self.world.version:
            base = self.map_surface()
            k = hud.MINI_SCALE
            self._mini_cache = (self.world.version,
                                pygame.transform.scale(base, (base.get_width() * k, base.get_height() * k)))
        return self._mini_cache[1]

    def death_tip(self) -> str:
        tips = ["Crouch (Ctrl) just before landing from a height to roll.",
                "Falls from above about four metres hurt. Roll, or climb down.",
                "Sister Maeve at the chapel heals the wounded.",
                "Press Q to drink a tonic when you are hurt.",
                "Wall-run along walls to cross gaps you cannot jump."]
        if self.tale is not None:
            tips = self.tale.chapter.tips
        return tips[int(self.time * 7) % len(tips)]

    def respawn(self) -> None:
        if self.tale is not None:
            self.projectiles, self.fire_patches = [], []
            self.tale.chapter.rise()
        elif self.fight_active and self.dragon.state != "dying":
            self.dragon.reset_to_perch()
            self.projectiles = []
            self.fire_patches = []
            self.shot_from = None
            for b in self.ballistae:
                b.cooldown = b.burning = 0.0
            self.audio.play_music("town")
        x, y, z, yaw = self.respawn_point
        self.player.respawn(x, y, z, yaw)
        self.dead_timer = 0.0

    # ----------------------------------------------------------------- draw
    def current_camera(self):
        for sc in reversed(self.scenes):
            cam_fn = getattr(sc, "camera", None)
            if cam_fn is not None:
                return cam_fn()
        return self.player.camera()

    def decals(self) -> list:
        if self.stage() is not None:
            return self.stage().decals()
        out = []
        d = self.dragon
        if d is not None and d.state != "dormant":
            g = self.world.height_at(d.x, d.y)
            alt = d.z - g
            if alt > 0.5:
                out.append(Decal(d.x, d.y, 3.2 * d.size, g, strength=0.5 * max(0.0, 1.0 - alt / 30.0)))
        for f in self.fire_patches:
            out.append(Decal(f.x, f.y, f.r, f.z, strength=0.55))
        if self.tale is not None:
            out += self.tale.chapter.decals()
        return out

    def render_view(self, cam, t: float | None = None):
        """The world as seen by a camera, without the interface: an RGB picture [x, y]."""
        self.npc_art.next_frame()
        return self.renderer.render(cam, self.dynamic_sprites(cam), self.time if t is None else t, self.decals(),
                                    self.scenery)

    def draw_world(self) -> None:
        cam = self.current_camera()
        if self.shake > 0.01 and not self.scenes:
            k = self.shake
            cam.z += self.rng.uniform(-0.08, 0.08) * k
            cam.yaw += self.rng.uniform(-0.012, 0.012) * k
            cam.pitch += self.rng.uniform(-0.012, 0.012) * k
        show = self.stage() or self
        self.render_view(cam, show.time)
        show.particles.draw(self.renderer, cam)
        pygame.surfarray.blit_array(self.frame_surf, self.renderer.px.view(np.int32))
        view = self.frame_surf
        if show is not self:
            tone = self.top_scene().tone()
            if tone != (255, 255, 255):
                view.fill(tone, special_flags=pygame.BLEND_RGB_MULT)
        if abs(cam.roll) > 0.004:
            w, h = view.get_size()
            rot = pygame.transform.rotozoom(view, math.degrees(cam.roll), 1.12)
            rw, rh = rot.get_size()
            view = rot.subsurface(((rw - w) // 2, (rh - h) // 2, w, h))
        pygame.transform.scale(view, self.screen.get_size(), self.screen)

    def to_screen(self, x: float, y: float, z: float):
        """Project a world point to window pixels, or None if behind the camera."""
        cam = self.player.camera()
        pr = self.renderer.project(cam, x, y, z)
        if pr is None:
            return None
        sx, sy, depth = pr
        W, H = self.screen.get_size()
        return sx * W / self.renderer.w, sy * H / self.renderer.h, depth

    def draw_barks(self) -> None:
        s = self.screen
        cam = self.player.camera()
        for npc in self.npcs:
            if npc.bark is None or npc.talking:
                continue
            d = math.hypot(npc.x - cam.x, npc.y - cam.y)
            if d > npc.carries:
                continue
            head = npc.z + npc.height + 0.3
            if not self.world.line_of_sight(cam.x, cam.y, cam.z, npc.x, npc.y, head):
                continue
            pr = self.to_screen(npc.x, npc.y, head)
            if pr is None:
                continue
            sx, sy, _ = pr
            msg, life = npc.bark
            img = rich(msg, 18, (40, 28, 18))
            box = img.get_rect(midbottom=(int(sx), int(sy))).inflate(18, 10)
            alpha = int(255 * max(0.0, min(1.0, life * 2.0)))
            bubble = pygame.Surface(box.size, pygame.SRCALPHA)
            pygame.draw.rect(bubble, (246, 236, 210, int(alpha * 0.92)), bubble.get_rect(), border_radius=8)
            pygame.draw.rect(bubble, (90, 60, 30, alpha), bubble.get_rect(), 2, border_radius=8)
            img.set_alpha(alpha)
            bubble.blit(img, (9, 5))
            s.blit(bubble, box.topleft)

    def draw_hud(self) -> None:
        hud.draw_hud(self, self.screen)

    def draw_weapon(self) -> None:
        if self.player is None or not self.player.alive or self.scenes:
            return
        held = self.tale.chapter.held() if self.tale is not None else None
        if held is not None and (held[0] != "bucket" or (self.sword_shown <= 0 and self.sword_swing is None)):
            weapon.draw_held(self, *held, self.screen)
            return
        b = self.manned_ballista()
        if b is not None and b.burning <= 0:
            weapon.draw_ballista_view(self, b, self.screen)
        elif self.sword_shown > 0 or self.sword_swing is not None:
            weapon.draw_sword(self, self.screen)

    def draw(self) -> None:
        if self.world is not None and not any(sc.opaque for sc in self.scenes):
            self.draw_world()
            if all(sc.show_hud for sc in self.scenes):
                self.draw_weapon()
                self.draw_hud()
        for sc in list(self.scenes):
            sc.draw(self.screen)

    # ----------------------------------------------------------------- loop
    def set_mouse_capture(self, on: bool) -> None:
        if self.headless:
            return
        pygame.event.set_grab(on)
        pygame.mouse.set_visible(not on)
        pygame.mouse.get_rel()

    def poll_play_input(self, events) -> InputState:
        inp = InputState()
        mdx = mdy = 0
        for e in events:
            if e.type == pygame.MOUSEMOTION and pygame.event.get_grab():
                mdx += e.rel[0]
                mdy += e.rel[1]
            elif e.type == pygame.KEYDOWN:
                if e.key == pygame.K_SPACE:
                    inp.jump = True
                elif e.key in (pygame.K_LCTRL, pygame.K_c, pygame.K_RCTRL):
                    inp.crouch = True
            elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
                if pygame.event.get_grab() or self.headless:
                    self.attack()
                else:
                    self.set_mouse_capture(True)
        keys = pygame.key.get_pressed()
        inp.forward = (1.0 if keys[pygame.K_w] or keys[pygame.K_UP] else 0.0) - \
            (1.0 if keys[pygame.K_s] or keys[pygame.K_DOWN] else 0.0)
        inp.strafe = (1.0 if keys[pygame.K_d] else 0.0) - (1.0 if keys[pygame.K_a] else 0.0)
        if keys[pygame.K_LEFT]:
            mdx -= 6
        if keys[pygame.K_RIGHT]:
            mdx += 6
        inp.jump_held = bool(keys[pygame.K_SPACE])
        inp.sprint = bool(keys[pygame.K_LSHIFT] or keys[pygame.K_RSHIFT])
        inp.crouch_held = bool(keys[pygame.K_LCTRL] or keys[pygame.K_c] or keys[pygame.K_RCTRL])
        inp.use = bool(keys[pygame.K_e] or keys[pygame.K_f] or pygame.mouse.get_pressed()[0])
        inp.look_dx = mdx * self.mouse_sens
        inp.look_dy = (mdy if self.invert_y else -mdy) * self.mouse_sens
        return inp

    def handle_play_key(self, e) -> None:
        """Keys pressed while playing (no overlay open)."""
        if e.key == pygame.K_ESCAPE:
            self.sfx("click")
            self.push_scene(screens.PauseScene(self))
        elif e.key == pygame.K_e:
            self.interact()
        elif e.key == pygame.K_m:
            self.sfx("page")
            self.lessons.learn("map")
            self.push_scene(screens.MapScene(self))
        elif e.key == pygame.K_j:
            self.sfx("page")
            self.lessons.learn("map")
            self.push_scene(screens.QuestLogScene(self))
        elif e.key in (pygame.K_i, pygame.K_TAB):
            self.sfx("page")
            self.push_scene(screens.InventoryScene(self))
        elif e.key == pygame.K_f:
            self.attack()
        elif e.key == pygame.K_r and self.racing:
            self.start_trial(self.trial.name)
        elif e.key == pygame.K_x and self.racing:
            self.trial.cancel()
            self.add_toast("You leave the race. Master Wren will start it again for you.", CREAM, 3.0)
        elif e.key == pygame.K_q:
            msg = quick_use(self)
            if msg:
                self.lessons.learn("heal")
                self.add_toast(msg, CREAM, 2.0)

    def frame(self, dt: float, events) -> None:
        """Advance one frame: route input, simulate, draw."""
        play_events = []
        for e in events:
            if e.type == pygame.QUIT:
                self.running = False
                continue
            if e.type == pygame.KEYDOWN and e.key == pygame.K_F3:
                self.show_fps = not self.show_fps
                continue
            if e.type == pygame.KEYDOWN and e.key == pygame.K_F11:
                pygame.display.toggle_fullscreen()
                continue
            top = self.top_scene()
            if top is not None:
                top.on_event(e)
            else:
                play_events.append(e)
                if e.type == pygame.KEYDOWN:
                    self.handle_play_key(e)
        top = self.top_scene()
        if top is not None:
            top.update(dt)
        top = self.top_scene()
        if self.world is not None and not (top is not None and top.pause_world):
            frozen = top is not None and top.freeze_player
            inp = InputState() if frozen else self.poll_play_input(play_events)
            self.step(dt, inp)
        self.draw()

    def run(self) -> None:
        self.boot()
        while self.running:
            dt = min(self.clock.tick(self.settings.max_fps) / 1000.0, 0.05)
            self.fps = self.clock.get_fps()
            self.frame(dt, pygame.event.get())
            pygame.display.flip()
        if self.worth_saving():
            self.save()
        self.settings.save()
        pygame.quit()


def main() -> None:
    Game().run()
