"""Procedurally drawn billboard art for world props (trees, barrels, lamps ...)."""

from __future__ import annotations

import math
import random

import pygame

from .renderer import SpriteImage


def _surf(w: int, h: int) -> pygame.Surface:
    return pygame.Surface((w, h), pygame.SRCALPHA)


def _lerp(c0, c1, t):
    return tuple(int(a + (b - a) * t) for a, b in zip(c0, c1))


def draw_oak(seed: int = 0) -> pygame.Surface:
    rng = random.Random(seed)
    s = _surf(96, 112)
    # trunk + roots
    pygame.draw.polygon(s, (78, 54, 34), [(40, 112), (56, 112), (53, 58), (45, 58)])
    pygame.draw.polygon(s, (98, 70, 44), [(46, 112), (52, 112), (51, 60), (47, 60)])
    pygame.draw.line(s, (78, 54, 34), (48, 74), (30, 52), 5)
    pygame.draw.line(s, (78, 54, 34), (49, 70), (68, 50), 5)
    # canopy: dark back layer, then lighter blobs toward the sun (upper left)
    dark, mid, light = (34, 72, 30), (56, 104, 42), (98, 148, 64)
    blobs = []
    for _ in range(26):
        blobs.append((48 + rng.gauss(0, 17), 40 + rng.gauss(0, 12), rng.randint(11, 18)))
    for (x, y, r) in blobs:
        pygame.draw.circle(s, dark, (int(x), int(y)), r)
    for (x, y, r) in blobs:
        pygame.draw.circle(s, mid, (int(x - 2), int(y - 3)), int(r * 0.8))
    for (x, y, r) in blobs:
        if y < 44 and x < 56:
            pygame.draw.circle(s, light, (int(x - 4), int(y - 5)), int(r * 0.45))
    for _ in range(60):
        x, y = int(48 + rng.gauss(0, 18)), int(40 + rng.gauss(0, 13))
        if s.get_at((max(0, min(95, x)), max(0, min(111, y)))).a:
            s.set_at((max(0, min(95, x)), max(0, min(111, y))), (124, 170, 80, 255))
    return s


def draw_pine(seed: int = 0) -> pygame.Surface:
    rng = random.Random(seed)
    s = _surf(64, 128)
    pygame.draw.rect(s, (74, 50, 32), (28, 96, 8, 32))
    for k in range(6):
        y = 6 + k * 17
        half = 9 + k * 4.5
        col = _lerp((26, 70, 46), (40, 92, 58), k / 5)
        pygame.draw.polygon(s, col, [(32, y), (32 - half, y + 26), (32 + half, y + 26)])
        pygame.draw.polygon(s, _lerp(col, (90, 140, 90), 0.35),
                            [(32, y + 2), (32 - half * 0.6, y + 22), (30, y + 22)])
    for _ in range(40):
        x, y = rng.randint(4, 60), rng.randint(8, 110)
        if s.get_at((x, y)).a:
            s.set_at((x, y), (20, 54, 36, 255))
    return s


def draw_bush(seed: int = 0) -> pygame.Surface:
    rng = random.Random(seed)
    s = _surf(48, 30)
    for _ in range(9):
        x, y, r = 24 + rng.gauss(0, 9), 18 + rng.gauss(0, 3), rng.randint(7, 11)
        pygame.draw.circle(s, (40, 86, 34), (int(x), int(y)), r)
    for _ in range(9):
        x, y, r = 22 + rng.gauss(0, 8), 15 + rng.gauss(0, 3), rng.randint(4, 7)
        pygame.draw.circle(s, (70, 124, 50), (int(x), int(y)), r)
    for _ in range(5):
        pygame.draw.circle(s, (200, 60, 70), (rng.randint(8, 40), rng.randint(8, 24)), 1)
    return s


def draw_rock(seed: int = 0) -> pygame.Surface:
    rng = random.Random(seed)
    s = _surf(48, 34)
    pts = []
    for k in range(9):
        a = math.pi + k / 8 * math.pi
        r = rng.uniform(17, 23)
        pts.append((24 + math.cos(a) * r, 33 + math.sin(a) * r * 1.3))
    pygame.draw.polygon(s, (104, 100, 94), pts)
    pygame.draw.polygon(s, (138, 134, 126), [(p[0] * 0.8 + 3, p[1] * 0.8 + 4) for p in pts[:6]])
    pygame.draw.line(s, (70, 66, 62), (14, 22), (26, 30), 2)
    return s


def draw_flowers(seed: int = 0) -> pygame.Surface:
    rng = random.Random(seed)
    s = _surf(32, 18)
    colors = [(230, 80, 90), (240, 210, 80), (170, 120, 220), (250, 250, 250)]
    for _ in range(9):
        x = rng.randint(2, 29)
        h = rng.randint(6, 14)
        pygame.draw.line(s, (60, 120, 50), (x, 17), (x, 17 - h), 1)
        pygame.draw.circle(s, rng.choice(colors), (x, 17 - h), 2)
    return s


def draw_barrel() -> pygame.Surface:
    s = _surf(30, 38)
    pygame.draw.ellipse(s, (120, 80, 46), (1, 0, 28, 38))
    pygame.draw.rect(s, (120, 80, 46), (3, 4, 24, 30))
    for x in range(5, 27, 5):
        pygame.draw.line(s, (96, 62, 36), (x, 3), (x, 35), 1)
    for y in (6, 30):
        pygame.draw.rect(s, (60, 60, 64), (2, y, 26, 3))
    pygame.draw.line(s, (160, 116, 70), (8, 4), (8, 34), 2)
    return s


def draw_lamp(lit: bool = True) -> pygame.Surface:
    s = _surf(14, 56)
    pygame.draw.rect(s, (46, 42, 40), (6, 12, 3, 44))
    pygame.draw.rect(s, (46, 42, 40), (2, 52, 11, 4))
    pygame.draw.rect(s, (40, 36, 34), (2, 2, 11, 12))
    pygame.draw.rect(s, (255, 214, 120) if lit else (90, 80, 60), (4, 4, 7, 8))
    pygame.draw.polygon(s, (40, 36, 34), [(1, 3), (13, 3), (7, 0)])
    return s


def draw_candle() -> pygame.Surface:
    s = _surf(14, 22)
    pygame.draw.circle(s, (255, 190, 90, 255), (7, 5), 4)
    pygame.draw.polygon(s, (255, 240, 180), [(7, 0), (9, 6), (5, 6)])
    pygame.draw.rect(s, (238, 230, 206), (5, 8, 4, 10))
    pygame.draw.rect(s, (196, 160, 80), (2, 18, 10, 3))
    return s


def draw_stool() -> pygame.Surface:
    s = _surf(24, 24)
    pygame.draw.rect(s, (150, 104, 62), (2, 4, 20, 5))
    pygame.draw.rect(s, (182, 132, 84), (2, 4, 20, 2))
    for x0, x1 in ((5, 3), (18, 20), (11, 11)):
        pygame.draw.line(s, (104, 70, 42), (x0, 9), (x1, 23), 2)
    return s


def draw_throne() -> pygame.Surface:
    s = _surf(52, 92)
    pygame.draw.polygon(s, (196, 156, 62), [(6, 92), (6, 14), (26, 0), (46, 14), (46, 92)])
    pygame.draw.polygon(s, (134, 26, 36), [(12, 62), (12, 18), (26, 8), (40, 18), (40, 62)])
    pygame.draw.rect(s, (158, 38, 46), (8, 58, 36, 14))
    pygame.draw.rect(s, (110, 78, 44), (8, 72, 36, 20))
    for x in (2, 42):
        pygame.draw.rect(s, (170, 130, 52), (x, 48, 8, 44))
        pygame.draw.circle(s, (232, 200, 110), (x + 4, 48), 5)
    pygame.draw.circle(s, (232, 200, 110), (26, 5), 4)
    return s


def draw_sacks() -> pygame.Surface:
    s = _surf(40, 26)
    for (x, y, c) in ((11, 16, (176, 148, 104)), (28, 16, (160, 134, 92)), (20, 9, (190, 162, 116))):
        pygame.draw.ellipse(s, c, (x - 10, y - 7, 20, 17))
        pygame.draw.line(s, (120, 96, 62), (x - 3, y - 6), (x + 3, y - 6), 2)
    return s


def draw_grave(seed: int = 0) -> pygame.Surface:
    s = _surf(24, 28)
    col = (128, 126, 120) if seed % 2 else (110, 112, 108)
    pygame.draw.rect(s, col, (3, 10, 18, 18))
    pygame.draw.circle(s, col, (12, 10), 9)
    pygame.draw.line(s, (80, 80, 78), (12, 6), (12, 20), 2)
    pygame.draw.line(s, (80, 80, 78), (8, 10), (16, 10), 2)
    pygame.draw.line(s, (156, 154, 148), (5, 12), (5, 26), 1)
    return s


def draw_scarecrow() -> pygame.Surface:
    s = _surf(40, 56)
    pygame.draw.rect(s, (110, 80, 50), (19, 14, 3, 42))
    pygame.draw.rect(s, (110, 80, 50), (4, 20, 32, 3))
    pygame.draw.polygon(s, (150, 60, 50), [(12, 20), (28, 20), (30, 38), (10, 38)])
    pygame.draw.circle(s, (214, 190, 120), (20, 12), 6)
    pygame.draw.polygon(s, (170, 140, 70), [(8, 8), (32, 8), (20, 0)])
    for x in (4, 6, 34, 36):
        pygame.draw.line(s, (220, 196, 110), (x, 22), (x - 1, 27), 1)
    return s


def draw_sign() -> pygame.Surface:
    s = _surf(28, 40)
    pygame.draw.rect(s, (96, 66, 40), (12, 10, 4, 30))
    pygame.draw.rect(s, (140, 100, 62), (1, 2, 26, 13))
    pygame.draw.rect(s, (96, 66, 40), (1, 2, 26, 13), 1)
    for y in (6, 10):
        pygame.draw.line(s, (60, 40, 26), (5, y), (22, y), 1)
    return s


def draw_cart() -> pygame.Surface:
    s = _surf(64, 40)
    pygame.draw.rect(s, (130, 92, 56), (6, 10, 50, 16))
    for x in range(8, 56, 8):
        pygame.draw.line(s, (100, 70, 42), (x, 10), (x, 26), 1)
    pygame.draw.rect(s, (220, 190, 110), (10, 4, 40, 8))  # hay load
    for cx in (16, 46):
        pygame.draw.circle(s, (70, 48, 30), (cx, 30), 9)
        pygame.draw.circle(s, (120, 86, 52), (cx, 30), 6, 2)
    pygame.draw.line(s, (100, 70, 42), (56, 22), (63, 30), 3)
    return s


def draw_bones(seed: int = 0) -> pygame.Surface:
    rng = random.Random(seed)
    s = _surf(56, 24)
    pale, dark = (214, 204, 178), (150, 138, 112)
    if seed == 0:                                    # a rib cage
        for k in range(6):
            x = 9 + k * 7
            pygame.draw.arc(s, dark, (x - 6, 3 + abs(k - 2), 16, 34), 0.4, 2.7, 3)
            pygame.draw.arc(s, pale, (x - 7, 2 + abs(k - 2), 16, 34), 0.4, 2.7, 2)
        pygame.draw.line(s, pale, (4, 20), (50, 21), 3)
    else:
        for _ in range(7):
            x, y = rng.randint(6, 34), rng.randint(12, 20)
            dx, dy = rng.randint(8, 16), rng.randint(-6, 3)
            pygame.draw.line(s, dark, (x, y + 1), (x + dx, y + dy + 1), 4)
            pygame.draw.line(s, pale, (x, y), (x + dx, y + dy), 3)
            for (ex, ey) in ((x, y), (x + dx, y + dy)):
                pygame.draw.circle(s, pale, (ex, ey - 1), 2)
                pygame.draw.circle(s, pale, (ex, ey + 2), 2)
    return s


def draw_skull(seed: int = 0) -> pygame.Surface:
    """An ox skull, horns and all."""
    s = _surf(44, 34)
    pale, dark = (222, 212, 188), (92, 80, 64)
    for side in (-1, 1):
        pygame.draw.lines(s, (170, 156, 128), False, [(22 + side * 7, 9), (22 + side * 15, 7), (22 + side * 19, 1)], 4)
    pygame.draw.polygon(s, pale, [(12, 7), (32, 7), (30, 18), (27, 31), (17, 31), (14, 18)])
    pygame.draw.polygon(s, (240, 232, 212), [(15, 8), (22, 8), (20, 29), (17, 29), (15, 18)])
    for x in (17, 27):
        pygame.draw.ellipse(s, dark, (x - 3, 12, 6, 7))
    pygame.draw.line(s, dark, (20, 27), (20, 30), 2)
    pygame.draw.line(s, dark, (24, 27), (24, 30), 2)
    return s


def draw_dragon_egg(seed: int = 0) -> pygame.Surface:
    rng = random.Random(40 + seed)
    s = _surf(46, 60)
    base = [(150, 44, 34), (96, 40, 52), (170, 92, 40)][seed % 3]
    for k in range(18):
        t = k / 17
        c = _lerp(tuple(int(v * 0.45) for v in base), tuple(min(255, int(v * 1.35)) for v in base), t)
        w, h = 44 * (1 - t * 0.8), 58 * (1 - t * 0.8)
        pygame.draw.ellipse(s, c, (23 - w / 2 - t * 5, 31 - h / 2 - t * 8, w, h))
    for row in range(9):                             # scales
        for col in range(7):
            x = 4 + col * 7 + (row % 2) * 3
            y = 6 + row * 6
            if 0 <= x < 46 and s.get_at((min(45, x), y)).a:
                pygame.draw.arc(s, tuple(int(v * 0.5) for v in base), (x - 4, y - 3, 8, 7), math.pi, 2 * math.pi, 1)
    for _ in range(5):
        pygame.draw.circle(s, (255, 190, 110), (rng.randint(12, 26), rng.randint(12, 30)), 1)
    return s


def draw_charred_tree(seed: int = 0) -> pygame.Surface:
    rng = random.Random(70 + seed)
    s = _surf(64, 96)

    def limb(x, y, a, n, w):
        if n < 7 or w < 1:
            return
        x2, y2 = x + math.cos(a) * n, y + math.sin(a) * n
        pygame.draw.line(s, (34, 28, 26), (x, y), (x2, y2), int(w))
        pygame.draw.line(s, (66, 56, 50), (x - w * 0.2, y), (x2 - w * 0.2, y2), max(1, int(w * 0.35)))
        for _ in range(2 if w > 3 else 1 + (rng.random() < 0.5)):
            limb(x2, y2, a + rng.uniform(-0.75, 0.75), n * rng.uniform(0.6, 0.82), w * 0.62)

    limb(32, 96, -math.pi / 2 + rng.uniform(-0.1, 0.1), 32, 8)
    for _ in range(6):
        x, y = rng.randint(24, 40), rng.randint(40, 94)
        if s.get_at((x, y)).a:
            s.set_at((x, y), (230, 100, 40, 255))
    return s


def build_prop_images() -> dict:
    """kind -> list of SpriteImage variants."""
    out = {
        "oak": [SpriteImage.from_surface(draw_oak(i)) for i in range(4)],
        "pine": [SpriteImage.from_surface(draw_pine(i)) for i in range(3)],
        "bush": [SpriteImage.from_surface(draw_bush(i)) for i in range(3)],
        "rock": [SpriteImage.from_surface(draw_rock(i)) for i in range(3)],
        "flowers": [SpriteImage.from_surface(draw_flowers(i)) for i in range(3)],
        "barrel": [SpriteImage.from_surface(draw_barrel())],
        "lamp": [SpriteImage.from_surface(draw_lamp())],
        "candle": [SpriteImage.from_surface(draw_candle())],
        "stool": [SpriteImage.from_surface(draw_stool())],
        "throne": [SpriteImage.from_surface(draw_throne())],
        "sacks": [SpriteImage.from_surface(draw_sacks())],
        "grave": [SpriteImage.from_surface(draw_grave(i)) for i in range(2)],
        "scarecrow": [SpriteImage.from_surface(draw_scarecrow())],
        "sign": [SpriteImage.from_surface(draw_sign())],
        "cart": [SpriteImage.from_surface(draw_cart())],
        "bones": [SpriteImage.from_surface(draw_bones(i)) for i in range(3)],
        "skull": [SpriteImage.from_surface(draw_skull())],
        "dragon_egg": [SpriteImage.from_surface(draw_dragon_egg(i)) for i in range(3)],
        "charred_tree": [SpriteImage.from_surface(draw_charred_tree(i)) for i in range(3)],
    }
    return out
