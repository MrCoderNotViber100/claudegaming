"""Game object: owns the window, assets, the world simulation and the scene stack."""

from __future__ import annotations

import math
import os
import random
from collections import defaultdict

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

import pygame  # noqa: E402

from . import story  # noqa: E402
from .config import (DEFAULT_QUALITY, MAX_DIST, QUALITY_PRESETS, TARGET_FPS, TEX_SIZE,  # noqa: E402
                     TITLE, WINDOW_SIZE)
from .dialogue import DialogueRunner  # noqa: E402
from .items import item_name  # noqa: E402
from .npc import NPC  # noqa: E402
from .npc_art import build_npc_sprites, build_portrait  # noqa: E402
from .player import InputState, Player  # noqa: E402
from .props import build_prop_images  # noqa: E402
from .quests import QUESTS, objective  # noqa: E402
from .renderer import Renderer, SpriteInstance  # noqa: E402
from .state import GameState  # noqa: E402
from .textures import build_sky, build_textures  # noqa: E402
from .ui.dialogue_box import DialogueScene  # noqa: E402
from .ui.theme import CREAM, GOLD, font, text  # noqa: E402
from .worldgen import build_eldmoor  # noqa: E402

MOVE_CALLOUTS = {
    "vault": "VAULT", "mantle": "CLIMB", "wallrun": "WALL RUN", "walljump": "WALL JUMP",
    "wallkick": "WALL KICK", "slide": "SLIDE", "roll": "ROLL",
}


def _angle_diff(a: float, b: float) -> float:
    return (a - b + math.pi) % (2 * math.pi) - math.pi


class Game:
    def __init__(self, headless: bool = False, quality: str | None = None):
        pygame.init()
        self.headless = headless
        self.screen = pygame.display.set_mode(WINDOW_SIZE)
        pygame.display.set_caption(TITLE)
        self.clock = pygame.time.Clock()
        self.quality = quality or DEFAULT_QUALITY
        self.textures = build_textures(TEX_SIZE)
        self.sky = build_sky(1024, 512)
        self.haze = build_sky(1024, 512, haze_only=True)
        self.prop_images = build_prop_images()
        self.font_small = pygame.font.Font(None, 22)
        self.font = pygame.font.Font(None, 28)
        self.font_big = pygame.font.Font(None, 54)
        self.town = None
        self.world = None
        self.player = None
        self.renderer = None
        self.state: GameState | None = None
        self.npcs: list[NPC] = []
        self.npc_sprites: dict = {}
        self.portraits: dict = {}
        self.rng = random.Random(1)
        self.time = 0.0
        self.show_fps = False
        self.running = True
        self.mouse_sens = 0.0026
        self.callouts: list = []      # [text, time_left]
        self.toasts: list = []        # [text, time_left, colour]
        self.pending: list = []       # callables to run once the current dialogue closes
        self.dead_timer = 0.0
        self.fps = 0.0
        self.scenes: list = []

    # ------------------------------------------------------------------ setup
    def start_new_game(self) -> None:
        self.town = build_eldmoor()
        self.world = self.town.world
        sx, sy, sz, yaw = self.town.spawn
        self.player = Player(sx, sy, sz, yaw)
        self.respawn_point = (sx, sy, sz, yaw)
        self.renderer = None
        self.set_quality(self.quality)
        self._build_prop_index()
        self.time = 0.0
        self.state = GameState()
        self.state.set_stage("main", 1)
        self.state.notices.clear()
        self._install_hooks()
        self._spawn_npcs()
        self.scenes = []
        self.toasts = []
        self.add_toast("Eldmoor", GOLD, 4.0)
        self.add_toast("Objective: " + objective(self.state, "main"), CREAM, 6.0)

    def set_quality(self, quality: str) -> None:
        self.quality = quality if quality in QUALITY_PRESETS else DEFAULT_QUALITY
        rw, rh = QUALITY_PRESETS[self.quality]
        if self.renderer is None or self.renderer.world is not self.world:
            self.renderer = Renderer(self.world, self.textures, self.sky, self.haze, rw, rh)
        else:
            self.renderer.set_resolution(rw, rh)
        self.frame_surf = pygame.Surface((rw, rh))

    def _build_prop_index(self) -> None:
        self.prop_chunks = defaultdict(list)
        for i, p in enumerate(self.town.props):
            variants = self.prop_images[p.kind]
            img = variants[i % len(variants)]
            inst = SpriteInstance(p.x, p.y, p.z, p.height, img)
            self.prop_chunks[(int(p.x) // 8, int(p.y) // 8)].append(inst)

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

    def _spawn_npcs(self) -> None:
        self.npcs = []
        for (nid, name, title, (x, y), wander, style_key, dlg, barks) in story.CAST:
            sx, sy = self.find_spot(x, y)
            npc = NPC(nid, name, sx, sy, story.STYLES[style_key], dlg, wander=wander, title=title,
                      barks=barks, facing=self.rng.uniform(-math.pi, math.pi))
            npc.style_key = style_key
            if style_key not in self.npc_sprites:
                self.npc_sprites[style_key] = build_npc_sprites(story.STYLES[style_key])
            npc.update(0.0, self.world, self.player, self.rng)
            self.npcs.append(npc)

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

    def start_trial(self, name) -> None:          # replaced by the challenge system
        self.add_toast("Master Wren: 'The course isn't ready yet. Come back soon.'", CREAM, 4.0)

    def open_shop(self, shop) -> None:            # replaced by the shop screen
        self.add_toast("Mirela: 'My stall opens soon!'", CREAM, 3.0)

    def play_song(self, name) -> None:
        self.sfx("lute")

    def sfx(self, name: str, volume: float = 1.0) -> None:
        """Play a sound effect (no-op until the audio system is installed)."""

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
        runner = DialogueRunner(story.DIALOGUES[npc.dialogue], self.state)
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
    def visible_sprites(self, cam) -> list:
        out = []
        cx, cy = int(cam.x) // 8, int(cam.y) // 8
        rad = int(MAX_DIST // 8) + 1
        dx, dy = math.cos(cam.yaw), math.sin(cam.yaw)
        lim = (MAX_DIST + 6) ** 2
        for gx in range(cx - rad, cx + rad + 1):
            for gy in range(cy - rad, cy + rad + 1):
                chunk = self.prop_chunks.get((gx, gy))
                if not chunk:
                    continue
                ox, oy = gx * 8 + 4 - cam.x, gy * 8 + 4 - cam.y
                if ox * dx + oy * dy < -7 or ox * ox + oy * oy > lim:
                    continue
                out.extend(chunk)
        out.extend(self.dynamic_sprites(cam))
        return out

    def dynamic_sprites(self, cam) -> list:
        out = []
        lim = MAX_DIST * MAX_DIST
        fx, fy = math.cos(cam.yaw), math.sin(cam.yaw)
        for npc in self.npcs:
            dx, dy = npc.x - cam.x, npc.y - cam.y
            if dx * dx + dy * dy > lim or dx * fx + dy * fy < -1.0:
                continue
            view, mirror = npc.view_for(cam.x, cam.y)
            key = ("side_m" if mirror else "side") if view == "side" else view
            img = self.npc_sprites[npc.style_key][(key, npc.frame())]
            out.append(SpriteInstance(npc.x, npc.y, npc.z, npc.height, img, tag=npc))
        return out

    def interact_target(self):
        """The NPC the player would talk to by pressing E, if any."""
        p = self.player
        if p is None or not p.alive:
            return None
        fx, fy = math.cos(p.yaw), math.sin(p.yaw)
        best, bd = None, 2.7
        for npc in self.npcs:
            dx, dy = npc.x - p.x, npc.y - p.y
            d = math.hypot(dx, dy)
            if d > bd or abs(npc.z - p.z) > 1.7:
                continue
            if d > 0.05 and (dx * fx + dy * fy) / d < 0.5:
                continue
            best, bd = npc, d
        return best

    def interact(self) -> None:
        target = self.interact_target()
        if isinstance(target, NPC):
            self.talk_to(target)

    def step(self, dt: float, inp: InputState) -> list:
        self.time += dt
        p = self.player
        events = p.update(dt, inp, self.world)
        for e in events:
            if e in MOVE_CALLOUTS:
                self.callouts.append([MOVE_CALLOUTS[e], 1.0])
        self.callouts = [[t, life - dt] for t, life in self.callouts if life - dt > 0][-4:]
        for npc in self.npcs:
            npc.update(dt, self.world, p, self.rng)
        self._barks(dt)
        self._drain_notices()
        self.toasts = [[t, life - dt, c] for t, life, c in self.toasts if life - dt > 0]
        if not p.alive:
            self.dead_timer += dt
            if self.dead_timer > 2.5:
                self.respawn()
        # fell out of the world somehow
        if p.z < -20:
            self.respawn()
        return events

    def _barks(self, dt: float) -> None:
        p = self.player
        for npc in self.npcs:
            if npc.talking or npc.bark is not None or npc.bark_cooldown > 0 or not npc.barks:
                continue
            d = math.hypot(npc.x - p.x, npc.y - p.y)
            if 1.5 < d < 7.0 and self.rng.random() < dt * 0.5:
                npc.say(self.rng.choice(npc.barks))

    def add_toast(self, msg: str, color=CREAM, seconds: float = 3.5) -> None:
        self.toasts.append([msg, seconds, color])
        self.toasts = self.toasts[-6:]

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
                    self.add_toast(f"Quest complete: {q['title']}", GOLD, 5.0)
                    self.sfx("fanfare")
                elif stage == 1 and qid != "main":
                    self.add_toast(f"New quest: {q['title']}", GOLD, 5.0)
                    self.sfx("quest")
                else:
                    self.add_toast(objective(st, qid), CREAM, 5.0)
                    self.sfx("quest")
            elif kind == "text":
                self.add_toast(str(payload), CREAM)
        st.notices.clear()

    def respawn(self) -> None:
        x, y, z, yaw = self.respawn_point
        self.player.respawn(x, y, z, yaw)
        self.dead_timer = 0.0

    # ----------------------------------------------------------------- draw
    def draw_world(self) -> None:
        cam = self.player.camera()
        frame = self.renderer.render(cam, self.visible_sprites(cam), self.time)
        pygame.surfarray.blit_array(self.frame_surf, frame)
        view = self.frame_surf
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
        f = font(18)
        for npc in self.npcs:
            if npc.bark is None or npc.talking:
                continue
            d = math.hypot(npc.x - cam.x, npc.y - cam.y)
            if d > 12:
                continue
            head = npc.z + npc.height + 0.3
            if not self.world.line_of_sight(cam.x, cam.y, cam.z, npc.x, npc.y, head):
                continue
            pr = self.to_screen(npc.x, npc.y, head)
            if pr is None:
                continue
            sx, sy, _ = pr
            msg, life = npc.bark
            img = f.render(msg, True, (40, 28, 18))
            box = img.get_rect(midbottom=(int(sx), int(sy))).inflate(18, 10)
            alpha = int(255 * max(0.0, min(1.0, life * 2.0)))
            bubble = pygame.Surface(box.size, pygame.SRCALPHA)
            pygame.draw.rect(bubble, (246, 236, 210, int(alpha * 0.92)), bubble.get_rect(), border_radius=8)
            pygame.draw.rect(bubble, (90, 60, 30, alpha), bubble.get_rect(), 2, border_radius=8)
            img.set_alpha(alpha)
            bubble.blit(img, (9, 5))
            s.blit(bubble, box.topleft)

    def draw_hud(self) -> None:
        s = self.screen
        W, H = s.get_size()
        p = self.player
        # crosshair
        pygame.draw.circle(s, (255, 255, 255), (W // 2, H // 2), 3, 1)
        # bars
        self._bar(24, H - 54, 260, 16, p.health / p.max_health, (196, 40, 40), "Health")
        self._bar(24, H - 30, 260, 12, p.stamina / 100.0, (220, 190, 60), None)
        self.draw_barks()
        # interaction prompt
        target = self.interact_target()
        if target is not None and p.alive:
            label = f"[E]  Talk to {target.name}"
            r = text(s, label, font(24, bold=True), CREAM, (W // 2, H // 2 + 46), anchor="midtop",
                     shadow=(0, 0, 0))
            if target.title:
                text(s, target.title, font(18), (220, 200, 160), (W // 2, r.bottom + 2), anchor="midtop",
                     shadow=(0, 0, 0))
        # move callouts
        for i, (msg, life) in enumerate(reversed(self.callouts)):
            a = max(0, min(255, int(255 * life)))
            img = self.font.render(msg, True, (255, 236, 170))
            img.set_alpha(a)
            s.blit(img, (W // 2 - img.get_width() // 2, int(H * 0.62) + i * 26))
        # toasts
        y = 86
        for msg, life, color in self.toasts:
            img = font(22, bold=True).render(msg, True, color)
            sh = font(22, bold=True).render(msg, True, (0, 0, 0))
            a = int(255 * max(0.0, min(1.0, life * 1.5)))
            img.set_alpha(a)
            sh.set_alpha(int(a * 0.7))
            s.blit(sh, (W // 2 - img.get_width() // 2 + 2, y + 2))
            s.blit(img, (W // 2 - img.get_width() // 2, y))
            y += 30
        if p.hurt_flash > 0:
            ov = pygame.Surface((W, H), pygame.SRCALPHA)
            ov.fill((170, 0, 0, int(110 * min(1.0, p.hurt_flash))))
            s.blit(ov, (0, 0))
        if not p.alive:
            ov = pygame.Surface((W, H), pygame.SRCALPHA)
            ov.fill((40, 0, 0, 150))
            s.blit(ov, (0, 0))
            img = self.font_big.render("You have fallen...", True, (240, 220, 200))
            s.blit(img, (W // 2 - img.get_width() // 2, H // 2 - 40))
        if self.show_fps:
            img = self.font_small.render(f"{self.fps:5.1f} fps  {p.speed:4.1f} m/s  {p.state}",
                                         True, (255, 255, 255))
            s.blit(img, (W - img.get_width() - 12, H - 26))

    def _bar(self, x, y, w, h, frac, color, label) -> None:
        s = self.screen
        pygame.draw.rect(s, (20, 16, 14), (x - 2, y - 2, w + 4, h + 4))
        pygame.draw.rect(s, (60, 50, 44), (x, y, w, h))
        pygame.draw.rect(s, color, (x, y, int(w * max(0.0, min(1.0, frac))), h))
        if label:
            img = self.font_small.render(label, True, (240, 230, 210))
            s.blit(img, (x + 6, y))

    def draw(self) -> None:
        if self.world is not None and not any(sc.opaque for sc in self.scenes):
            self.draw_world()
            if all(sc.show_hud for sc in self.scenes):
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
            elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1 and not pygame.event.get_grab():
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
        inp.look_dx = mdx * self.mouse_sens
        inp.look_dy = -mdy * self.mouse_sens
        return inp

    def handle_play_key(self, e) -> None:
        """Keys pressed while playing (no overlay open)."""
        if e.key == pygame.K_ESCAPE:
            if pygame.event.get_grab():
                self.set_mouse_capture(False)
            else:
                self.running = False
        elif e.key == pygame.K_e:
            self.interact()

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
        self.start_new_game()
        self._mouse_mode()
        while self.running:
            dt = min(self.clock.tick(TARGET_FPS) / 1000.0, 0.05)
            self.fps = self.clock.get_fps()
            self.frame(dt, pygame.event.get())
            pygame.display.flip()
        pygame.quit()


def main() -> None:
    Game().run()
