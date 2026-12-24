"""Shared look: fonts, colours, parchment panels, text wrapping."""

from __future__ import annotations

import numpy as np
import pygame

INK = (52, 34, 20)
INK_SOFT = (96, 70, 46)
GOLD = (232, 196, 96)
GOLD_DARK = (150, 110, 40)
CREAM = (246, 234, 206)
ALARM = (255, 122, 98)           # a red that can still be read against the night
PARCH = (226, 208, 170)
DARK = (24, 18, 14)

_FONTS: dict = {}
SERIF = "georgia,palatinolinotype,bookantiqua,garamond,timesnewroman,dejavuserif,liberationserif,freeserif"


def font(size: int, bold: bool = False, serif: bool = True, italic: bool = False) -> pygame.font.Font:
    key = (size, bold, serif, italic)
    f = _FONTS.get(key)
    if f is None:
        try:
            f = pygame.font.SysFont(SERIF if serif else "dejavusans,arial,liberationsans", size, bold=bold, italic=italic)
        except Exception:
            f = pygame.font.Font(None, int(size * 1.3))
        _FONTS[key] = f
    return f


_PARCH_TEX = None


def _parchment(w: int, h: int) -> pygame.Surface:
    global _PARCH_TEX
    if _PARCH_TEX is None:
        rng = np.random.default_rng(7)
        n = rng.random((64, 64)).astype(np.float32)
        # cheap smooth noise: upsample and blur a few times
        big = np.kron(n, np.ones((8, 8), np.float32))
        for _ in range(3):
            big = (big + np.roll(big, 3, 0) + np.roll(big, -3, 0) + np.roll(big, 3, 1) + np.roll(big, -3, 1)) / 5
        fine = rng.random((512, 512)).astype(np.float32)
        v = 0.9 + 0.05 * (big - big.mean()) / (big.std() + 1e-6) + (fine - 0.5) * 0.04
        rgb = np.clip(np.stack([v * PARCH[0], v * PARCH[1], v * PARCH[2]], -1), 0, 255).astype(np.uint8)
        _PARCH_TEX = pygame.surfarray.make_surface(rgb)
    if w <= 512 and h <= 512:
        return _PARCH_TEX.subsurface((0, 0, w, h)).copy()
    return pygame.transform.smoothscale(_PARCH_TEX, (w, h))


def draw_panel(surf: pygame.Surface, rect, style: str = "parchment", alpha: int = 235) -> None:
    rect = pygame.Rect(rect)
    if style == "parchment":
        tex = _parchment(rect.w, rect.h)
        # darken the edges a little
        edge = pygame.Surface(rect.size, pygame.SRCALPHA)
        for i in range(10):
            pygame.draw.rect(edge, (90, 60, 30, 16), edge.get_rect().inflate(-i * 2, -i * 2), 2,
                             border_radius=6)
        tex.blit(edge, (0, 0))
        tex.set_alpha(alpha)
        surf.blit(tex, rect.topleft)
        pygame.draw.rect(surf, (92, 60, 30), rect, 3, border_radius=4)
        pygame.draw.rect(surf, GOLD_DARK, rect.inflate(-10, -10), 1, border_radius=3)
    else:
        ov = pygame.Surface(rect.size, pygame.SRCALPHA)
        ov.fill((20, 15, 12, alpha))
        surf.blit(ov, rect.topleft)
        pygame.draw.rect(surf, GOLD_DARK, rect, 2, border_radius=4)
        pygame.draw.rect(surf, (70, 52, 30), rect.inflate(-8, -8), 1, border_radius=3)


def wrap(text: str, fnt: pygame.font.Font, width: int) -> list[str]:
    lines = []
    for para in text.split("\n"):
        words = para.split(" ")
        cur = ""
        for w in words:
            trial = (cur + " " + w) if cur else w
            if fnt.size(trial)[0] <= width or not cur:
                cur = trial
            else:
                lines.append(cur)
                cur = w
        lines.append(cur)
    return lines


def runs(s: str) -> list:
    """The pieces of a text and whether they are stressed: ``*like this*``."""
    parts = s.split("*")
    if len(parts) % 2 == 0:                      # one star too many: then it is a star
        return [(s, False)]
    return [(p, i % 2 == 1) for i, p in enumerate(parts) if p]


def plain(s: str) -> str:
    """A text without the marks for stress."""
    return "".join(p for p, _ in runs(s))


def write(surf, said: list, size: int, color, x: int, y: int) -> int:
    """Write a line that :func:`runs` took apart; returns where it ends."""
    for words, stressed in said:
        x = text(surf, words, font(size, italic=stressed), color, (x, y)).right
    return x


def rich(s: str, size: int, color) -> pygame.Surface:
    """A line with its stresses, as a picture."""
    said = runs(s)
    imgs = [rendered(font(size, italic=stressed), words, color) for words, stressed in said]
    out = pygame.Surface((sum(i.get_width() for i in imgs), max(i.get_height() for i in imgs)), pygame.SRCALPHA)
    x = 0
    for img in imgs:
        out.blit(img, (x, 0))
        x += img.get_width()
    return out


_WORDS: dict = {}


def rendered(fnt, s: str, color) -> pygame.Surface:
    """Text as a picture.  What is on the screen now will be there in the next frame, so keep it."""
    key = (fnt, s, tuple(color))
    img = _WORDS.pop(key, None)
    if img is None:
        img = fnt.render(s, True, color)
        if len(_WORDS) > 600:
            for old in list(_WORDS)[:200]:                  # the longest unused ones
                del _WORDS[old]
    _WORDS[key] = img
    return img


def text(surf, s: str, fnt, color, pos, anchor: str = "topleft", shadow=None) -> pygame.Rect:
    img = rendered(fnt, s, color)
    r = img.get_rect(**{anchor: pos})
    if shadow:
        surf.blit(rendered(fnt, s, shadow), r.move(2, 2))
    surf.blit(img, r)
    return r


def frame_image(surf, img, pos) -> pygame.Rect:
    r = img.get_rect(topleft=pos)
    pygame.draw.rect(surf, (60, 40, 20), r.inflate(10, 10), border_radius=4)
    pygame.draw.rect(surf, GOLD, r.inflate(10, 10), 2, border_radius=4)
    surf.blit(img, r)
    pygame.draw.rect(surf, (40, 26, 14), r, 1)
    return r
