"""Billboard art for collectibles, course markers and effects (drawn procedurally)."""

from __future__ import annotations

import math

import numpy as np
import pygame

from .renderer import SpriteImage


def _surf(w: int, h: int) -> pygame.Surface:
    return pygame.Surface((w, h), pygame.SRCALPHA)


def _lerp(c0, c1, t):
    return tuple(int(a + (b - a) * t) for a, b in zip(c0, c1))


def draw_scale() -> pygame.Surface:
    """A dragon scale: a ridged, glossy crimson-and-gold teardrop."""
    s = _surf(40, 48)
    pts = []
    for i in range(40):
        a = math.pi * 2 * i / 40
        r = 15 + 4 * math.cos(a)
        x = 20 + math.sin(a) * r * 0.82
        y = 26 - math.cos(a) * r * (1.15 if math.cos(a) > 0 else 1.0)
        pts.append((x, y))
    pygame.draw.polygon(s, (92, 16, 14), pts)
    inner = [(20 + (x - 20) * 0.82, 27 + (y - 27) * 0.82) for x, y in pts]
    pygame.draw.polygon(s, (176, 38, 26), inner)
    core = [(20 + (x - 20) * 0.55, 29 + (y - 27) * 0.55) for x, y in pts]
    pygame.draw.polygon(s, (226, 96, 40), core)
    for k in range(5):                                   # growth ridges
        y = 14 + k * 6
        pygame.draw.arc(s, (120, 22, 18), (8 + k, y - 4, 24 - 2 * k, 10), math.pi * 0.1, math.pi * 0.9, 1)
    pygame.draw.line(s, (255, 214, 120), (20, 8), (20, 40), 2)          # gold central rib
    pygame.draw.circle(s, (255, 236, 190), (14, 18), 3)                 # gloss
    pygame.draw.circle(s, (255, 250, 230), (13, 17), 1)
    return s


def draw_page() -> pygame.Surface:
    """A loose manuscript page with ink lines and a red wax seal."""
    s = _surf(32, 40)
    pygame.draw.polygon(s, (150, 126, 88), [(3, 3), (29, 1), (30, 37), (2, 38)])
    pygame.draw.polygon(s, (236, 222, 186), [(4, 4), (28, 2), (29, 36), (3, 37)])
    pygame.draw.polygon(s, (214, 196, 154), [(22, 2), (28, 2), (28, 8)])           # dog-ear
    for k in range(7):
        y = 8 + k * 4
        pygame.draw.line(s, (70, 52, 40), (7, y), (24 - (k % 3) * 3, y - 1), 1)
    pygame.draw.rect(s, (150, 40, 30), (6, 6, 4, 5))                                # illuminated capital
    pygame.draw.circle(s, (160, 26, 24), (22, 31), 4)
    pygame.draw.circle(s, (204, 60, 48), (21, 30), 2)
    return s


def draw_kite() -> pygame.Surface:
    """Pip's kite: a diamond of red and yellow cloth with a bowed tail."""
    s = _surf(48, 84)
    top, left, right, bottom = (24, 2), (4, 20), (44, 20), (24, 52)
    pygame.draw.polygon(s, (200, 40, 34), [top, left, (24, 20)])
    pygame.draw.polygon(s, (240, 196, 60), [top, right, (24, 20)])
    pygame.draw.polygon(s, (240, 196, 60), [left, bottom, (24, 20)])
    pygame.draw.polygon(s, (200, 40, 34), [right, bottom, (24, 20)])
    pygame.draw.polygon(s, (90, 50, 30), [top, right, bottom, left], 2)
    pygame.draw.line(s, (110, 74, 44), top, bottom, 2)
    pygame.draw.line(s, (110, 74, 44), left, right, 2)
    prev = bottom
    for k in range(6):                                  # the tail
        x = 24 + math.sin(k * 1.3) * 5
        y = 56 + k * 4.6
        pygame.draw.line(s, (80, 60, 40), prev, (x, y), 1)
        c = (40, 90, 190) if k % 2 else (230, 230, 220)
        pygame.draw.polygon(s, c, [(x - 4, y - 2), (x + 4, y + 2), (x + 4, y - 2), (x - 4, y + 2)])
        prev = (x, y)
    return s


def draw_coin() -> pygame.Surface:
    """A silver penny with a stamped cross."""
    s = _surf(32, 32)
    pygame.draw.circle(s, (110, 112, 120), (16, 16), 15)
    pygame.draw.circle(s, (196, 200, 210), (16, 16), 13)
    pygame.draw.circle(s, (160, 164, 176), (16, 16), 10, 1)
    pygame.draw.line(s, (130, 134, 146), (16, 8), (16, 24), 3)
    pygame.draw.line(s, (130, 134, 146), (8, 16), (24, 16), 3)
    pygame.draw.circle(s, (240, 244, 250), (11, 10), 3)
    return s


def draw_beam(color=(255, 196, 70)) -> pygame.Surface:
    """A soft vertical shaft of light, drawn additively (black = no change)."""
    w, h = 24, 128
    s = pygame.Surface((w, h))
    s.fill((0, 0, 0))
    for y in range(h):
        fade = (y / h) ** 0.7                                  # brightest at the bottom
        for x in range(w):
            across = 1.0 - abs(x - (w - 1) / 2) / (w / 2)
            k = max(0.0, across) ** 1.5 * fade * 0.75
            s.set_at((x, y), tuple(int(c * k) for c in color))
    return s


def draw_pennant(color=(178, 34, 34)) -> pygame.Surface:
    """A swallow-tailed banner on a short pole (course checkpoint)."""
    s = _surf(40, 72)
    pygame.draw.rect(s, (92, 62, 36), (4, 0, 4, 72))
    pygame.draw.circle(s, (230, 190, 80), (6, 3), 4)
    dark = _lerp(color, (0, 0, 0), 0.35)
    pygame.draw.polygon(s, color, [(8, 8), (38, 12), (30, 24), (38, 36), (8, 40)])
    pygame.draw.polygon(s, dark, [(8, 8), (38, 12), (30, 24), (38, 36), (8, 40)], 2)
    pygame.draw.line(s, (240, 200, 90), (12, 12), (12, 36), 2)
    pygame.draw.circle(s, (240, 200, 90), (21, 24), 5, 2)
    return s


def draw_bell() -> pygame.Surface:
    """The chapel bell hanging in a timber frame."""
    s = _surf(72, 96)
    wood, wood_l = (88, 58, 34), (120, 84, 50)
    pygame.draw.rect(s, wood, (6, 6, 8, 90))
    pygame.draw.rect(s, wood, (58, 6, 8, 90))
    pygame.draw.rect(s, wood_l, (2, 4, 68, 9))
    pygame.draw.line(s, (60, 40, 24), (36, 13), (36, 22), 3)
    bronze, bronze_d, bronze_l = (176, 124, 52), (110, 72, 30), (226, 184, 104)
    body = [(28, 22), (44, 22), (47, 32), (49, 50), (56, 62), (16, 62), (23, 50), (25, 32)]
    pygame.draw.polygon(s, bronze, body)
    pygame.draw.polygon(s, bronze_d, body, 2)
    pygame.draw.rect(s, bronze_d, (14, 60, 44, 5), border_radius=2)
    pygame.draw.line(s, bronze_l, (30, 26), (26, 56), 3)
    pygame.draw.circle(s, (70, 50, 30), (36, 68), 4)                     # clapper
    pygame.draw.line(s, (60, 40, 24), (36, 62), (36, 66), 2)
    return s


def draw_glint() -> pygame.Surface:
    """Four-pointed sparkle for additive blending."""
    s = pygame.Surface((16, 16))
    s.fill((0, 0, 0))
    for i in range(16):
        d = abs(i - 7.5) / 7.5
        k = max(0.0, 1.0 - d) ** 2
        c = (int(255 * k), int(236 * k), int(170 * k))
        s.set_at((i, 7), c)
        s.set_at((i, 8), c)
        s.set_at((7, i), c)
        s.set_at((8, i), c)
    pygame.draw.circle(s, (255, 250, 220), (8, 8), 2)
    return s


def draw_fireball() -> pygame.Surface:
    s = _surf(32, 32)
    for r, c in ((15, (150, 30, 10)), (12, (230, 80, 20)), (9, (255, 150, 40)), (6, (255, 220, 120)),
                 (3, (255, 250, 220))):
        pygame.draw.circle(s, c, (16, 16), r)
    return s


def draw_bolt() -> pygame.Surface:
    """A ballista bolt seen side-on (it is small; the trail sells the motion)."""
    s = _surf(48, 12)
    pygame.draw.rect(s, (96, 66, 40), (6, 5, 34, 3))
    pygame.draw.polygon(s, (150, 150, 160), [(40, 2), (47, 6), (40, 10)])
    pygame.draw.polygon(s, (200, 200, 190), [(0, 1), (8, 5), (8, 7), (0, 11)])
    return s


def draw_ballista() -> pygame.Surface:
    """A siege crossbow on a timber trestle."""
    s = _surf(96, 72)
    wood, wood_d, iron = (120, 82, 48), (82, 54, 30), (90, 92, 100)
    pygame.draw.polygon(s, wood_d, [(30, 72), (38, 40), (44, 40), (40, 72)])
    pygame.draw.polygon(s, wood_d, [(66, 72), (58, 40), (52, 40), (56, 72)])
    pygame.draw.rect(s, wood, (20, 34, 56, 10))                     # the stock, end-on-ish
    pygame.draw.arc(s, wood_d, (2, 8, 92, 52), math.pi * 0.08, math.pi * 0.92, 6)   # bow arms
    pygame.draw.line(s, (220, 210, 180), (8, 30), (48, 40), 2)       # string
    pygame.draw.line(s, (220, 210, 180), (88, 30), (48, 40), 2)
    pygame.draw.rect(s, iron, (44, 30, 8, 16))
    pygame.draw.polygon(s, iron, [(44, 30), (48, 22), (52, 30)])     # bolt head
    return s


FLAME_FRAMES = 10


def draw_flame(k: int) -> pygame.Surface:
    """A tongue of fire, picture ``k`` of a loop."""
    w, h = 44, 64
    x = np.linspace(-1.0, 1.0, w)[:, None]
    y = np.linspace(1.0, 0.0, h)[None, :]                     # height above the ground
    ph = 2 * math.pi * k / FLAME_FRAMES
    mid = 0.22 * y * np.sin(4.2 * y - ph) + 0.10 * y * np.sin(9.0 * y - 2 * ph + 1.0)
    wide = 0.78 * np.sqrt(y + 0.12) * np.clip(1.0 - y, 0, 1) ** 0.8 * 1.75
    ragged = 0.30 * y * np.sin(8.0 * x + 7.0 * y - 2 * ph) + 0.16 * y * np.sin(15.0 * x - ph)
    heat = 1.0 - np.abs(x - mid) / np.maximum(wide, 1e-3) + ragged - 0.25 * y
    s = _surf(w, h)
    rgb, alpha = pygame.surfarray.pixels3d(s), pygame.surfarray.pixels_alpha(s)
    for least, colour in ((0.02, (196, 48, 16)), (0.20, (240, 104, 24)), (0.40, (255, 176, 48)), (0.66, (255, 236, 150))):
        rgb[heat > least] = colour
    alpha[:] = np.where(heat > 0.02, 255, 0)
    del rgb, alpha
    return s


def draw_stuck_sword() -> pygame.Surface:
    """Dragonbane's hilt and the little of its blade that shows above a dragon's skull."""
    s = _surf(26, 62)
    pygame.draw.polygon(s, (255, 214, 130), [(10, 27), (16, 27), (16, 61), (10, 61)])
    pygame.draw.line(s, (255, 248, 214), (12, 28), (12, 61), 2)
    pygame.draw.rect(s, (60, 34, 24), (11, 7, 4, 17))
    for y in range(9, 23, 4):
        pygame.draw.line(s, (150, 104, 60), (11, y), (14, y + 1))
    pygame.draw.rect(s, (118, 80, 22), (2, 23, 22, 5), border_radius=2)
    pygame.draw.rect(s, (240, 196, 84), (2, 23, 22, 3), border_radius=2)
    pygame.draw.circle(s, (118, 30, 22), (13, 5), 5)
    pygame.draw.circle(s, (222, 66, 44), (12, 4), 3)
    return s


def build_flame_images() -> list:
    return [SpriteImage.from_surface(draw_flame(k)) for k in range(FLAME_FRAMES)]


def _add_image(surface: pygame.Surface) -> SpriteImage:
    """Sprite whose black pixels are transparent (for additive effects)."""
    import numpy as np
    rgb = pygame.surfarray.array3d(surface)
    mask = rgb.max(axis=2) > 6
    return SpriteImage(rgb, mask & np.ones_like(mask))


def build_fx_images() -> dict:
    return {
        "dragon_scale": SpriteImage.from_surface(draw_scale()),
        "page": SpriteImage.from_surface(draw_page()),
        "kite": SpriteImage.from_surface(draw_kite()),
        "coin": SpriteImage.from_surface(draw_coin()),
        "beam": _add_image(draw_beam()),
        "beam_blue": _add_image(draw_beam((90, 170, 255))),
        "pennant": SpriteImage.from_surface(draw_pennant()),
        "pennant_gold": SpriteImage.from_surface(draw_pennant((214, 168, 40))),
        "bell": SpriteImage.from_surface(draw_bell()),
        "glint": _add_image(draw_glint()),
        "fireball": SpriteImage.from_surface(draw_fireball()),
        "bolt": SpriteImage.from_surface(draw_bolt()),
        "ballista": SpriteImage.from_surface(draw_ballista()),
        "stuck_sword": SpriteImage.from_surface(draw_stuck_sword()),
    }
