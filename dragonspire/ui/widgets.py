"""Menus: keyboard + mouse navigable lists of buttons, sliders, toggles and choices."""

from __future__ import annotations

import pygame

from .theme import CREAM, GOLD, GOLD_DARK, font


class MenuItem:
    def __init__(self, label: str, action=None, enabled: bool = True, kind: str = "button",
                 get=None, set=None, lo: float = 0.0, hi: float = 1.0, step: float = 0.1,
                 choices=None, fmt=None, hint: str = ""):
        self.label = label
        self.action = action
        self.enabled = enabled
        self.kind = kind            # button | slider | toggle | choice
        self.get = get
        self.set = set
        self.lo, self.hi, self.step = lo, hi, step
        self.choices = list(choices or [])
        self.fmt = fmt
        self.hint = hint

    def value_text(self) -> str:
        if self.kind == "toggle":
            return "On" if self.get() else "Off"
        if self.kind == "choice":
            return str(self.get()).title()
        if self.kind == "slider":
            v = self.get()
            return self.fmt(v) if self.fmt else f"{v:.2f}"
        return ""


class Menu:
    def __init__(self, items, center, width: int = 380, item_h: int = 46, gap: int = 10,
                 font_size: int = 26, on_change=None):
        self.items = list(items)
        self.center = center
        self.width = width
        self.item_h = item_h
        self.gap = gap
        self.font_size = font_size
        self.on_change = on_change
        self.index = next((i for i, it in enumerate(self.items) if it.enabled), 0)
        self.dragging = None
        self.sound = None            # callable(name) for UI sounds
        self.layout()

    def layout(self) -> None:
        n = len(self.items)
        total = n * self.item_h + (n - 1) * self.gap
        x = self.center[0] - self.width // 2
        y = self.center[1] - total // 2
        self.rects = [pygame.Rect(x, y + i * (self.item_h + self.gap), self.width, self.item_h)
                      for i in range(n)]

    def _snd(self, name):
        if self.sound:
            self.sound(name)

    def move(self, d: int) -> None:
        n = len(self.items)
        for k in range(1, n + 1):
            j = (self.index + d * k) % n
            if self.items[j].enabled:
                if j != self.index:
                    self._snd("tick")
                self.index = j
                return

    def adjust(self, d: int, item=None) -> None:
        it = item or self.items[self.index]
        if not it.enabled:
            return
        if it.kind == "slider":
            v = it.get() + d * it.step
            v = round(v / it.step) * it.step
            it.set(min(max(v, it.lo), it.hi))
        elif it.kind == "choice" and it.choices:
            cur = it.get()
            i = it.choices.index(cur) if cur in it.choices else 0
            it.set(it.choices[(i + d) % len(it.choices)])
        elif it.kind == "toggle":
            it.set(not it.get())
        else:
            return
        self._snd("tick")
        if self.on_change:
            self.on_change(it)

    def activate(self) -> None:
        it = self.items[self.index]
        if not it.enabled:
            return
        if it.kind == "button":
            self._snd("click")
            if it.action:
                it.action()
        else:
            self.adjust(1, it)

    def _slider_from_x(self, it, rect, x) -> None:
        bar = self._bar_rect(rect)
        f = min(max((x - bar.x) / max(1, bar.w), 0.0), 1.0)
        v = it.lo + f * (it.hi - it.lo)
        v = round(v / it.step) * it.step
        it.set(min(max(v, it.lo), it.hi))
        if self.on_change:
            self.on_change(it)

    def _bar_rect(self, rect) -> pygame.Rect:
        return pygame.Rect(rect.x + int(rect.w * 0.5), rect.centery - 5, int(rect.w * 0.34), 10)

    def handle(self, e) -> bool:
        if e.type == pygame.KEYDOWN:
            if e.key in (pygame.K_UP, pygame.K_w):
                self.move(-1)
            elif e.key in (pygame.K_DOWN, pygame.K_s):
                self.move(1)
            elif e.key in (pygame.K_LEFT, pygame.K_a):
                self.adjust(-1)
            elif e.key in (pygame.K_RIGHT, pygame.K_d):
                self.adjust(1)
            elif e.key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_KP_ENTER):
                self.activate()
            else:
                return False
            return True
        if e.type == pygame.MOUSEMOTION:
            if self.dragging is not None:
                self._slider_from_x(self.items[self.dragging], self.rects[self.dragging], e.pos[0])
                return True
            for i, r in enumerate(self.rects):
                if r.collidepoint(e.pos) and self.items[i].enabled and i != self.index:
                    self.index = i
                    self._snd("tick")
            return False
        if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            for i, r in enumerate(self.rects):
                if r.collidepoint(e.pos) and self.items[i].enabled:
                    self.index = i
                    it = self.items[i]
                    if it.kind == "slider":
                        self.dragging = i
                        self._slider_from_x(it, r, e.pos[0])
                    elif it.kind == "choice":
                        self.adjust(-1 if e.pos[0] < r.x + r.w * 0.67 else 1, it)
                    else:
                        self.activate()
                    return True
            return False
        if e.type == pygame.MOUSEBUTTONUP and e.button == 1:
            self.dragging = None
        if e.type == pygame.MOUSEWHEEL:
            it = self.items[self.index]
            if it.kind in ("slider", "choice"):
                self.adjust(1 if e.y > 0 else -1)
                return True
        return False

    def draw(self, surf) -> None:
        self.layout()
        f = font(self.font_size, bold=True)
        fv = font(self.font_size - 4)
        for i, (it, r) in enumerate(zip(self.items, self.rects)):
            sel = i == self.index
            bg = pygame.Surface(r.size, pygame.SRCALPHA)
            bg.fill((70, 46, 26, 225) if sel else (28, 20, 15, 200))
            surf.blit(bg, r.topleft)
            pygame.draw.rect(surf, GOLD if sel else GOLD_DARK, r, 2, border_radius=5)
            col = (CREAM if sel else (210, 196, 170)) if it.enabled else (110, 100, 90)
            if it.kind == "button":
                img = f.render(it.label, True, col)
                surf.blit(img, img.get_rect(center=r.center))
                if it.hint and not it.enabled:               # why it cannot be chosen
                    img = font(17).render(it.hint, True, (222, 208, 180))
                    plate = pygame.Surface((img.get_width() + 24, r.h - 10), pygame.SRCALPHA)
                    plate.fill((28, 20, 15, 215))
                    plate.blit(img, img.get_rect(center=plate.get_rect().center))
                    surf.blit(plate, plate.get_rect(midleft=(r.right + 8, r.centery)))
            else:
                img = f.render(it.label, True, col)
                surf.blit(img, img.get_rect(midleft=(r.x + 16, r.centery)))
                if it.kind == "slider":
                    bar = self._bar_rect(r)
                    pygame.draw.rect(surf, (20, 14, 10), bar.inflate(4, 4), border_radius=4)
                    frac = (it.get() - it.lo) / max(1e-9, it.hi - it.lo)
                    pygame.draw.rect(surf, GOLD if sel else GOLD_DARK,
                                     (bar.x, bar.y, int(bar.w * frac), bar.h), border_radius=4)
                    knob = (bar.x + int(bar.w * frac), bar.centery)
                    pygame.draw.circle(surf, CREAM, knob, 8)
                    pygame.draw.circle(surf, (60, 40, 20), knob, 8, 2)
                vimg = fv.render(it.value_text() if it.kind != "choice" else f"<  {it.value_text()}  >",
                                 True, col)
                surf.blit(vimg, vimg.get_rect(midright=(r.right - 14, r.centery)))
