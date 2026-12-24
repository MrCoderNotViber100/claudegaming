"""The conversation overlay: portrait, typewriter text and numbered choices."""

from __future__ import annotations

import pygame

from . import Scene
from .theme import CREAM, GOLD, INK, INK_SOFT, draw_panel, font, frame_image, plain, runs, text, wrap, write

CPS = 70.0        # typewriter characters per second


class DialogueScene(Scene):
    pause_world = False
    freeze_player = True
    show_hud = False

    def __init__(self, game, npc, runner, portrait):
        super().__init__(game)
        self.npc = npc
        self.runner = runner
        self.portrait = portrait
        self.hover = -1
        self.sel = 0
        self._new_node()
        npc.talking = True

    def _new_node(self) -> None:
        self.said = runs(self.runner.text)
        self.full = plain(self.runner.text)
        self.shown = 0.0
        self.sel = 0
        self.option_rects: list = []
        self.game.sfx("blip")

    @property
    def typing(self) -> bool:
        return self.shown < len(self.full)

    def choose(self, i: int) -> None:
        opts = self.runner.options()
        if not (0 <= i < len(opts)):
            return
        self.game.sfx("click")
        self.runner.choose(i)
        if self.runner.done:
            self.close()
        else:
            self._new_node()

    def close(self) -> None:
        self.npc.talking = False
        super().close()
        self.game.after_dialogue()

    # ------------------------------------------------------------------ input
    def on_event(self, e) -> None:
        opts = self.runner.options()
        if e.type == pygame.KEYDOWN:
            if e.key == pygame.K_ESCAPE:
                self.close()
                return
            if self.typing and e.key in (pygame.K_SPACE, pygame.K_RETURN, pygame.K_e, pygame.K_KP_ENTER):
                self.shown = len(self.full)
                return
            if pygame.K_1 <= e.key <= pygame.K_9 and not self.typing:
                self.choose(e.key - pygame.K_1)
            elif e.key in (pygame.K_UP, pygame.K_w):
                self.sel = (self.sel - 1) % len(opts)
                self.game.sfx("tick")
            elif e.key in (pygame.K_DOWN, pygame.K_s):
                self.sel = (self.sel + 1) % len(opts)
                self.game.sfx("tick")
            elif e.key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_e, pygame.K_KP_ENTER) and not self.typing:
                self.choose(self.sel)
        elif e.type == pygame.MOUSEMOTION:
            for i, r in enumerate(self.option_rects):
                if r.collidepoint(e.pos):
                    if self.sel != i:
                        self.game.sfx("tick")
                    self.sel = i
        elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            if self.typing:
                self.shown = len(self.full)
                return
            for i, r in enumerate(self.option_rects):
                if r.collidepoint(e.pos):
                    self.choose(i)
                    return

    def update(self, dt: float) -> None:
        if self.typing:
            before = int(self.shown)
            self.shown = min(len(self.full), self.shown + CPS * dt)
            if int(self.shown) // 6 != before // 6:
                self.game.sfx("type")
        # ease the camera toward the speaker
        self.game.look_at(self.npc.x, self.npc.y, self.npc.z + self.npc.height * 0.9, dt)

    # ------------------------------------------------------------------- draw
    def _piece(self, a: int, b: int) -> list:
        """The words from letter a to letter b, with their stresses."""
        out, at = [], 0
        for words, stressed in self.said:
            piece = words[max(0, a - at):max(0, b - at)]
            if piece:
                out.append((piece, stressed))
            at += len(words)
        return out

    def draw(self, surf) -> None:
        W, H = surf.get_size()
        box = pygame.Rect(60, H - 270, W - 120, 250)
        draw_panel(surf, box)
        frame_image(surf, self.portrait, (box.x + 24, box.y + 30))
        name = self.runner.speaker or self.npc.name
        nx = box.x + 24 + self.portrait.get_width() + 30
        tr = text(surf, name, font(30, bold=True), (110, 30, 24), (nx, box.y + 18))
        if self.npc.title and not self.runner.speaker:
            text(surf, "- " + self.npc.title, font(20), INK_SOFT, (tr.right + 12, tr.y + 8))
        tw = box.right - nx - 28
        body = font(22)
        y, at = box.y + 60, 0
        for line in wrap(self.full, body, tw):                       # where it ends does not change while it is typed
            write(surf, self._piece(at, min(at + len(line), int(self.shown))), 22, INK, nx, y)
            at += len(line) + 1
            y += body.get_linesize()
        self.option_rects = []
        if not self.typing:
            opts = self.runner.options()
            of = font(22, bold=True)
            oy = max(y + 8, box.bottom - 18 - len(opts) * 30)
            if oy + len(opts) * 30 > box.bottom - 8:
                # options do not fit under the text: draw them in a second panel above the box
                ob = pygame.Rect(nx - 16, box.y - 18 - len(opts) * 32, tw + 32, len(opts) * 32 + 14)
                draw_panel(surf, ob, style="dark", alpha=225)
                oy = ob.y + 8
                colors = (CREAM, GOLD)
            else:
                colors = (INK, (150, 40, 24))
            for i, o in enumerate(opts):
                label = f"{i + 1}.  {o['text']}"
                r = pygame.Rect(nx - 8, oy - 2, tw, 28)
                if i == self.sel:
                    hl = pygame.Surface(r.size, pygame.SRCALPHA)
                    hl.fill((255, 220, 120, 70))
                    surf.blit(hl, r.topleft)
                text(surf, label, of, colors[1] if i == self.sel else colors[0], (nx, oy))
                self.option_rects.append(r)
                oy += 30 if colors[0] == INK else 32
        else:
            hint = font(16)
            text(surf, "Space / click to skip", hint, INK_SOFT, (box.right - 24, box.bottom - 14),
                 anchor="bottomright")
