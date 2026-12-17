"""Game object: owns the window, assets, the world simulation and the scene stack."""

from __future__ import annotations

import math
import os
from collections import defaultdict

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

import pygame  # noqa: E402

from .config import (DEFAULT_QUALITY, MAX_DIST, QUALITY_PRESETS, TARGET_FPS, TEX_SIZE,  # noqa: E402
                     TITLE, WINDOW_SIZE)
from .player import InputState, Player  # noqa: E402
from .props import build_prop_images  # noqa: E402
from .renderer import Renderer, SpriteInstance  # noqa: E402
from .textures import build_sky, build_textures  # noqa: E402
from .worldgen import build_eldmoor  # noqa: E402

MOVE_CALLOUTS = {
    "vault": "VAULT", "mantle": "CLIMB", "wallrun": "WALL RUN", "walljump": "WALL JUMP",
    "wallkick": "WALL KICK", "slide": "SLIDE", "roll": "ROLL",
}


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
        self.time = 0.0
        self.show_fps = False
        self.running = True
        self.mouse_sens = 0.0026
        self.callouts: list = []      # (text, time_left)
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
        self.set_quality(self.quality)
        self._build_prop_index()
        self.time = 0.0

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
        return []

    def step(self, dt: float, inp: InputState) -> list:
        self.time += dt
        p = self.player
        events = p.update(dt, inp, self.world)
        for e in events:
            if e in MOVE_CALLOUTS:
                self.callouts.append([MOVE_CALLOUTS[e], 1.0])
        self.callouts = [[t, life - dt] for t, life in self.callouts if life - dt > 0][-4:]
        if not p.alive:
            self.dead_timer += dt
            if self.dead_timer > 2.5:
                self.respawn()
        # fell out of the world somehow
        if p.z < -20:
            self.respawn()
        return events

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

    def draw_hud(self) -> None:
        s = self.screen
        W, H = s.get_size()
        p = self.player
        # crosshair
        pygame.draw.circle(s, (255, 255, 255), (W // 2, H // 2), 3, 1)
        # bars
        self._bar(24, H - 54, 260, 16, p.health / p.max_health, (196, 40, 40), "Health")
        self._bar(24, H - 30, 260, 12, p.stamina / 100.0, (220, 190, 60), None)
        # move callouts
        for i, (text, life) in enumerate(reversed(self.callouts)):
            a = max(0, min(255, int(255 * life)))
            img = self.font.render(text, True, (255, 236, 170))
            img.set_alpha(a)
            s.blit(img, (W // 2 - img.get_width() // 2, int(H * 0.62) + i * 26))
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
        self.draw_world()
        self.draw_hud()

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

    def run(self) -> None:
        self.start_new_game()
        self.set_mouse_capture(True)
        while self.running:
            dt = self.clock.tick(TARGET_FPS) / 1000.0
            self.fps = self.clock.get_fps()
            events = pygame.event.get()
            for e in events:
                if e.type == pygame.QUIT:
                    self.running = False
                elif e.type == pygame.KEYDOWN:
                    if e.key == pygame.K_ESCAPE:
                        if pygame.event.get_grab():
                            self.set_mouse_capture(False)
                        else:
                            self.running = False
                    elif e.key == pygame.K_F3:
                        self.show_fps = not self.show_fps
                    elif e.key == pygame.K_F11:
                        pygame.display.toggle_fullscreen()
            inp = self.poll_play_input(events)
            self.step(dt, inp)
            self.draw()
            pygame.display.flip()
        pygame.quit()


def main() -> None:
    Game().run()
