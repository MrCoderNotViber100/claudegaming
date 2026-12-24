"""Procedurally drawn billboard art for world props (trees, barrels, lamps ...)."""

from __future__ import annotations

import math
import random

import pygame

from .sprites import SpriteImage


def _surf(w: int, h: int) -> pygame.Surface:
    return pygame.Surface((w, h), pygame.SRCALPHA)


def _lerp(c0, c1, t):
    return tuple(int(a + (b - a) * t) for a, b in zip(c0, c1))


def _within(blobs, w: int) -> list:
    """The leaves of a tree moved in where they would stick out of its picture."""
    return [(min(max(x, r + 1), w - r - 2), max(y, r + 1), r) for x, y, r in blobs]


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
    blobs = _within(blobs, 96)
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
    for x, y, r in _within([(24 + rng.gauss(0, 9), 18 + rng.gauss(0, 3), rng.randint(7, 11)) for _ in range(9)], 48):
        pygame.draw.circle(s, (40, 86, 34), (int(x), int(y)), r)
    for x, y, r in _within([(22 + rng.gauss(0, 8), 15 + rng.gauss(0, 3), rng.randint(4, 7)) for _ in range(9)], 46):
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
    pygame.draw.rect(s, (255, 214, 120) if lit else (122, 118, 100), (4, 4, 7, 8))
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


def draw_hay_cart() -> pygame.Surface:
    """A farm cart with hay enough to jump into."""
    rng = random.Random(8)
    s = _surf(132, 92)
    hay = ((150, 112, 50), (196, 152, 72), (226, 188, 98), (246, 218, 138))
    for _ in range(900):
        x = rng.gauss(64, 24)
        top = 12 + ((x - 64) / 27) ** 2 * 9
        y = rng.uniform(top, 52)
        if not 10 < x < 118:
            continue
        a, m = rng.gauss(0.0, 0.7), rng.uniform(4, 9)
        c = hay[min(3, max(0, int(3.6 - (y - top) / 14 + rng.uniform(-0.8, 0.8))))]
        pygame.draw.line(s, c, (x - m * math.cos(a), y - m * math.sin(a)), (x + m * math.cos(a), y + m * math.sin(a)), 1)
    wood, light, dark = (112, 76, 44), (146, 104, 62), (66, 44, 28)
    pygame.draw.polygon(s, wood, [(10, 42), (118, 42), (112, 62), (16, 62)])
    for y in (47, 54):
        pygame.draw.line(s, dark, (12, y), (116, y), 1)
    pygame.draw.line(s, light, (10, 42), (118, 42), 2)
    for x in (18, 46, 78, 108):
        pygame.draw.line(s, dark, (x, 34), (x, 62), 4)
        pygame.draw.line(s, light, (x - 1, 34), (x - 1, 62), 1)
    pygame.draw.line(s, wood, (112, 58), (131, 74), 5)
    for cx in (36, 92):
        pygame.draw.circle(s, dark, (cx, 70), 21)
        pygame.draw.circle(s, wood, (cx, 70), 20, 5)
        pygame.draw.circle(s, light, (cx, 70), 20, 1)
        for i in range(8):
            a = i * math.pi / 4 + 0.2
            pygame.draw.line(s, wood, (cx, 70), (cx + 16 * math.cos(a), 70 + 16 * math.sin(a)), 3)
        pygame.draw.circle(s, light, (cx, 70), 4)
    return s


def draw_covered_basket() -> pygame.Surface:
    """Wicker, and a cloth over something round."""
    rng = random.Random(4)
    s = _surf(96, 84)
    dark, mid, light = (92, 62, 34), (146, 102, 58), (190, 144, 88)
    pygame.draw.arc(s, dark, (14, 2, 68, 84), 0.25, math.pi - 0.25, 6)
    pygame.draw.arc(s, light, (15, 3, 66, 82), 0.3, math.pi - 0.3, 2)
    pygame.draw.polygon(s, dark, [(8, 42), (88, 42), (78, 82), (18, 82)])
    for row in range(6):
        y = 45 + row * 6
        inset = row * 1.7
        for i in range(9):
            x0 = 9 + inset + i * (78 - 2 * inset) / 9
            pygame.draw.ellipse(s, light if (i + row) % 2 else mid, (x0, y, (78 - 2 * inset) / 9 + 1, 6))
    wool, shade, fold = (196, 188, 170), (150, 140, 124), (222, 216, 200)
    pygame.draw.ellipse(s, shade, (12, 14, 72, 42))
    pygame.draw.ellipse(s, wool, (14, 12, 68, 38))
    pygame.draw.polygon(s, wool, [(10, 38), (86, 38), (92, 52), (74, 48), (60, 56), (44, 48), (28, 57), (16, 49), (4, 54)])
    pygame.draw.ellipse(s, fold, (26, 14, 34, 16))
    for _ in range(9):
        x = rng.randint(16, 78)
        pygame.draw.line(s, shade, (x, rng.randint(26, 36)), (x + rng.randint(-5, 5), 48), 1)
    return s


def draw_waystone() -> pygame.Surface:
    """A slab leaning at the wall, with rows of something scratched into it."""
    rng = random.Random(9)
    s = _surf(88, 112)
    edge, face, light = (58, 60, 64), (108, 110, 112), (146, 148, 146)
    shape = [(12, 110), (8, 34), (18, 12), (46, 4), (72, 12), (80, 36), (78, 110)]
    pygame.draw.polygon(s, edge, shape)
    pygame.draw.polygon(s, face, [(16, 108), (13, 36), (22, 16), (46, 9), (68, 16), (74, 38), (73, 108)])
    pygame.draw.lines(s, light, False, [(14, 60), (14, 36), (23, 17), (46, 10), (66, 16)], 3)
    for _ in range(26):
        x, y = rng.randint(18, 68), rng.randint(16, 104)
        s.set_at((x, y), edge)
    for row in range(6):                                         # not to be read from afar
        x, y = 22, 30 + row * 12
        while x < 62:
            n = rng.randint(3, 8)
            pygame.draw.line(s, (214, 208, 190), (x, y + rng.randint(-1, 1)), (x + n, y + rng.randint(-1, 1)), 2)
            if rng.random() < 0.5:
                pygame.draw.line(s, (214, 208, 190), (x + n // 2, y - 3), (x + n // 2, y + 3), 1)
            x += n + rng.randint(3, 6)
    pygame.draw.ellipse(s, (66, 92, 52), (10, 98, 34, 14))
    pygame.draw.ellipse(s, (84, 112, 62), (54, 102, 26, 10))
    return s


def draw_lute() -> pygame.Surface:
    """Finn's lute, leaning on nothing much."""
    s = _surf(64, 96)
    neck, dark, body, light = (92, 58, 34), (58, 36, 22), (178, 118, 60), (224, 170, 98)
    pygame.draw.line(s, neck, (34, 52), (46, 12), 7)
    pygame.draw.line(s, (132, 90, 54), (33, 52), (45, 12), 2)
    pygame.draw.line(s, neck, (46, 12), (58, 16), 6)
    for i in range(4):
        pygame.draw.circle(s, (226, 204, 160), (48 + 3 * i, 9 + i), 1)
    pygame.draw.ellipse(s, dark, (7, 38, 44, 54))
    pygame.draw.ellipse(s, body, (9, 40, 40, 50))
    pygame.draw.ellipse(s, light, (13, 43, 26, 34))
    pygame.draw.ellipse(s, body, (17, 46, 26, 34))
    pygame.draw.circle(s, dark, (30, 60), 7)
    pygame.draw.circle(s, (232, 196, 120), (30, 60), 8, 1)
    pygame.draw.line(s, dark, (18, 78), (36, 82), 3)
    for i in range(3):
        pygame.draw.line(s, (244, 232, 200), (22 + 4 * i, 79 + i), (43 + 2 * i, 13), 1)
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


def draw_ribs() -> pygame.Surface:
    """What is left of a very large dragon: ribs standing in a row, a spine, one wing."""
    s = _surf(230, 120)
    dark, mid, pale = (104, 96, 84), (170, 160, 138), (222, 214, 190)
    for (c, o) in ((dark, 2), (mid, 0)):                                     # finger bones of the wing
        for tip in ((8, 22), (30, 6), (58, 2)):
            pygame.draw.lines(s, c, False, [(72 + o, 84 + o), ((72 + tip[0]) / 2 - 6 + o, 40 + tip[1] * 0.4 + o), (tip[0] + o, tip[1] + o)], 4)
        pygame.draw.line(s, c, (72 + o, 84 + o), (92 + o, 108 + o), 6)
    for side, colour, shift in ((0, dark, 7), (1, pale, 0)):                 # the far ribs, then the near ones
        for i in range(8):
            u = i / 7
            x = 84 + i * 15 + shift
            high = 74 * math.sin(math.pi * (0.22 + 0.62 * u))
            lean = -9 + 20 * u
            pts = [(x + lean * t ** 1.6 + 13 * math.sin(t * math.pi), 114 - high * t) for t in (k / 9 for k in range(10))]
            for k in range(9):
                pygame.draw.line(s, colour, pts[k], pts[k + 1], max(2, 6 - k // 2))
            if side:
                pygame.draw.line(s, mid, (pts[1][0] + 2, pts[1][1]), (pts[5][0] + 2, pts[5][1]), 1)
    for i in range(20):                                                      # backbone and tail
        x, y = 74 + i * 8, 112 - 3 * math.sin(i * 0.4)
        r = 6 if i < 14 else 6 - (i - 13) * 0.7
        pygame.draw.circle(s, dark, (int(x), int(y + 2)), int(r))
        pygame.draw.circle(s, pale, (int(x), int(y)), max(1, int(r - 1)))
        pygame.draw.line(s, mid, (x, y - r), (x + 2, y - r - 5), 3)
    return s


def draw_great_skull() -> pygame.Surface:
    """Vyrmathax, a year later."""
    s = _surf(132, 92)
    dark, mid, pale = (96, 88, 76), (176, 166, 144), (226, 218, 196)
    for o, c in ((3, dark), (0, (196, 180, 146))):                           # horns, swept back
        pygame.draw.polygon(s, c, [(84, 32 + o), (112, 6 + o), (130, 2 + o), (104, 44 + o)])
        pygame.draw.polygon(s, c, [(78, 26 + o), (98, 4 + o), (112, 0 + o), (92, 34 + o)])
    pygame.draw.polygon(s, dark, [(8, 72), (52, 78), (100, 70), (104, 84), (60, 91), (14, 88)])         # jaw
    pygame.draw.polygon(s, mid, [(10, 74), (52, 80), (98, 72), (98, 80), (58, 87), (16, 84)])
    pygame.draw.polygon(s, mid, [(2, 60), (14, 46), (52, 32), (84, 22), (108, 34), (110, 62), (90, 74), (46, 74), (10, 70)])
    pygame.draw.polygon(s, pale, [(4, 58), (16, 46), (52, 33), (82, 25), (100, 34), (96, 48), (56, 58), (16, 64)])
    pygame.draw.ellipse(s, (38, 30, 26), (66, 38, 24, 17))                   # eye socket
    pygame.draw.ellipse(s, (38, 30, 26), (15, 50, 9, 6))
    pygame.draw.polygon(s, (54, 44, 36), [(94, 56), (104, 50), (102, 64)])
    for i in range(9):
        x = 14 + i * 8
        pygame.draw.polygon(s, pale, [(x, 71), (x + 5, 72), (x + 2, 80)])
        pygame.draw.polygon(s, mid, [(x + 3, 82), (x + 8, 82), (x + 5, 75)])
    pygame.draw.line(s, dark, (70, 26), (76, 38), 2)                         # where the sword went in
    pygame.draw.line(s, (40, 32, 28), (73, 24), (74, 32), 3)
    return s


def draw_water_butt() -> pygame.Surface:
    """An open barrel, full to the brim."""
    s = _surf(40, 48)
    for x in range(4, 36):
        t = (x - 4) / 31
        k = 0.55 + 0.55 * math.sin(math.pi * min(1.0, t * 1.15 + 0.08))
        pygame.draw.line(s, tuple(int(v * k) for v in (126, 88, 54)), (x, 8), (x, 46 - int(2 * (2 * t - 1) ** 2)))
    for x in (10, 16, 22, 28):
        pygame.draw.line(s, (78, 54, 34), (x, 10), (x, 45), 1)
    for y in (16, 36):
        pygame.draw.rect(s, (84, 88, 98), (3, y, 34, 4))
        pygame.draw.line(s, (140, 146, 158), (6, y + 1), (20, y + 1), 1)
    pygame.draw.ellipse(s, (92, 64, 40), (3, 2, 34, 13))
    pygame.draw.ellipse(s, (58, 110, 156), (6, 4, 28, 9))
    pygame.draw.arc(s, (190, 226, 244), (10, 5, 16, 6), 0.4, 2.6, 1)
    return s


EGG_DARK, EGG_LIGHT = (58, 16, 20), (206, 82, 52)        # the shade and the lit side of a dragon's egg, wherever it is seen
EGG_FIRE = ((150, 40, 20), (255, 176, 70), (255, 244, 190))


def _crack(rng, n: int, x: float, y: float, a: float, step: float) -> list:
    pts = [(x, y)]
    for i in range(n):
        d = a + (0.75 if i % 2 else -0.75) + rng.uniform(-0.25, 0.25)
        x, y = x + math.cos(d) * step, y + math.sin(d) * step
        pts.append((x, y))
    return pts


def draw_dragon_egg(cracks: int = 0) -> pygame.Surface:
    """An egg, whole or about to be left: light falls out of the cracks."""
    rng = random.Random(41)
    s = _surf(92, 120)
    cx, cy = 46, 62
    for k in range(34):                              # rounded by light from above
        t = k / 33
        w, h = 88 * (1 - 0.86 * t), 114 * (1 - 0.86 * t)
        pygame.draw.ellipse(s, _lerp(EGG_DARK, EGG_LIGHT, t ** 0.8), (cx - w / 2 - 10 * t, cy - h / 2 - 20 * t, w, h))
    for row in range(16):                            # scales
        for col in range(13):
            x, y = 3 + col * 7 + (row % 2) * 3.5, 6 + row * 7
            if 2 <= x < 90 and y < 118 and s.get_at((int(x), int(y))).a:
                here = s.get_at((int(x), int(y)))[:3]
                pygame.draw.arc(s, tuple(int(v * 0.55) for v in here), (x - 4, y - 3, 8, 7), math.pi, 2 * math.pi, 1)
                pygame.draw.arc(s, tuple(min(255, int(v * 1.22)) for v in here), (x - 4, y - 4, 8, 7), 1.15 * math.pi, 1.8 * math.pi, 1)
    if cracks:
        lines = [_crack(rng, 9, 8, 50, 0.02, 11), _crack(rng, 5, 40, 50, 1.3, 10), _crack(rng, 4, 58, 46, -1.2, 9),
                 _crack(rng, 6, 20, 52, -1.0, 9), _crack(rng, 5, 66, 54, 1.0, 10)][:1 + 2 * (cracks - 1) + (cracks > 1)]
        shape = pygame.mask.from_surface(s)
        glow = _surf(92, 120)
        for wide, c in zip((9, 5, 2) if cracks > 1 else (5, 3, 1), EGG_FIRE):
            for pts in lines:
                pygame.draw.lines(glow, c, False, pts, wide)
        glow.blit(shape.to_surface(setcolor=(255, 255, 255, 255), unsetcolor=(0, 0, 0, 0)), (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
        s.blit(glow, (0, 0))
    return s


def draw_open_egg(half: int = 0) -> pygame.Surface:
    """What a hatchling leaves: the lower half of its egg, or the cap of it."""
    whole = draw_dragon_egg()
    s = _surf(92, 66 if half == 0 else 46)
    rng = random.Random(5)
    rim = [(92 * i / 10, (18 if half == 0 else 30) + rng.uniform(-3, 3) + (7 if i % 2 else -4)) for i in range(11)]
    if half == 0:
        s.blit(whole, (0, -54))
        cut = pygame.mask.from_surface(s)
        pygame.draw.polygon(s, (0, 0, 0, 0), [(0, 0), (92, 0), *reversed(rim)])
        inner = [(x, y) for x, y in rim if cut.get_at((int(min(91, x)), int(y)))]
        pygame.draw.ellipse(s, (120, 58, 44), (9, 8, 74, 20))                            # the far wall, seen from inside
        pygame.draw.ellipse(s, (236, 184, 140), (13, 11, 66, 15))
        pygame.draw.polygon(s, (120, 40, 32), [*inner, (inner[-1][0], 26), (inner[0][0], 26)])
        pygame.draw.lines(s, (244, 206, 168), False, inner, 3)
    else:
        s.blit(whole, (0, 0))
        pygame.draw.polygon(s, (0, 0, 0, 0), [(0, 46), (92, 46), *reversed(rim)])
        shape = pygame.mask.from_surface(s)
        inner = [(x, y) for x, y in rim if shape.get_at((int(min(91, x)), max(0, int(y) - 3)))]
        pygame.draw.lines(s, (244, 206, 168), False, inner, 3)
    return s


def draw_straw_dragon(crushed: bool = False) -> pygame.Surface:
    """The Ash-Wing as Eldmoor remembers him: straw, sacking and a pole.  Firelit from below."""
    rng = random.Random(12)
    straw = ((150, 112, 50), (196, 152, 72), (232, 194, 104), (248, 220, 140))
    sack, sack_dark, wood, wood_light = (160, 118, 74), (112, 80, 50), (88, 60, 36), (134, 94, 56)

    def bundle(s, points, widths) -> None:
        """Straw bound round a stick."""
        for i in range(len(points) - 1):
            (x0, y0), (x1, y1) = points[i], points[i + 1]
            n = max(1, int(math.hypot(x1 - x0, y1 - y0) / 1.2))
            along = math.atan2(y1 - y0, x1 - x0)
            for k in range(n + 1):
                t = k / n
                x, y, r = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, widths[i] + (widths[i + 1] - widths[i]) * t
                pygame.draw.circle(s, straw[0], (x, y), r * 0.8)
                for _ in range(7):
                    q = rng.uniform(-1, 1)
                    px, py = x - math.sin(along) * q * r, y + math.cos(along) * q * r
                    a, m = along + rng.gauss(0, 0.35), rng.uniform(5, 12)
                    low = 0.5 + 0.5 * q * (1 if math.cos(along) > 0 else -1)                     # lit from below
                    c = straw[min(3, max(0, int(low * 3 + rng.uniform(0, 1.2))))]
                    pygame.draw.line(s, c, (px - math.cos(a) * m / 2, py - math.sin(a) * m / 2), (px + math.cos(a) * m / 2, py + math.sin(a) * m / 2), 1)

    def rope(s, x, y, r, a) -> None:
        dx, dy = -math.sin(a) * r, math.cos(a) * r
        pygame.draw.line(s, (92, 58, 32), (x - dx, y - dy), (x + dx, y + dy), 3)
        pygame.draw.line(s, (170, 120, 70), (x - dx, y - dy), (x + dx, y + dy), 1)

    if crushed:
        s = _surf(240, 70)
        pygame.draw.polygon(s, sack_dark, [(120, 60), (170, 22), (232, 40), (214, 62)])
        pygame.draw.polygon(s, sack, [(126, 62), (172, 30), (222, 44), (206, 62)])
        for x0, y0, x1, y1 in ((60, 60, 128, 24), (150, 62, 92, 34), (176, 60, 214, 18)):
            pygame.draw.line(s, wood, (x0, y0), (x1, y1), 6)
            pygame.draw.line(s, wood_light, (x0, y0 - 1), (x1, y1 - 1), 2)
        bundle(s, [(28, 56), (90, 50), (150, 54), (200, 60)], [8, 15, 13, 5])
        head = (22, 40)
    else:
        s = _surf(260, 280)
        pygame.draw.line(s, wood, (134, 280), (134, 110), 9)
        pygame.draw.line(s, wood_light, (132, 280), (132, 110), 3)
        for x in (104, 166):                                 # stays
            pygame.draw.line(s, wood, (x, 280), (134, 196), 6)
            pygame.draw.line(s, wood_light, (x - 1, 280), (133, 196), 2)
        for side in (-1, 1):                                 # wings: sacking on sticks, patched
            root, tip = (134 + side * 10, 118), (134 + side * 118, 30)
            fingers = [tip, (134 + side * 122, 92), (134 + side * 92, 126), (134 + side * 54, 146)]
            pygame.draw.polygon(s, sack_dark, [root, *fingers, (134 + side * 16, 150)])
            for f0, f1 in zip(fingers, fingers[1:]):
                pygame.draw.polygon(s, _lerp(sack, sack_dark, rng.random() * 0.5), [root, f0, f1])
            for f in fingers:
                pygame.draw.line(s, wood, root, f, 4)
                pygame.draw.line(s, wood_light, root, f, 1)
            px, py = 134 + side * 78, 92
            pygame.draw.polygon(s, (134, 52, 40), [(px - 11, py - 9), (px + 10, py - 11), (px + 12, py + 9), (px - 9, py + 11)])
            for k in range(4):
                pygame.draw.line(s, (226, 200, 150), (px - 11 + 6 * k, py - 12), (px - 11 + 6 * k, py - 7), 1)
        bundle(s, [(190, 204), (222, 226), (246, 216), (254, 196)], [11, 8, 5, 2])
        bundle(s, [(112, 130), (134, 152), (158, 178), (190, 204)], [18, 27, 24, 11])
        bundle(s, [(112, 130), (92, 100), (84, 70), (70, 52)], [18, 13, 11, 11])
        for x, y, r, a in ((122, 142, 25, 0.8), (148, 168, 27, 0.8), (98, 110, 15, 1.0), (86, 80, 12, 1.4), (186, 200, 14, 0.7), (222, 224, 9, 0.2)):
            rope(s, x, y, r, a)
        for x, y in ((116, 178), (160, 206)):                # stumps of legs
            bundle(s, [(x, y - 18), (x - 6, y + 14)], [8, 6])
        head = (58, 44)
    x, y = head                                              # a sack, a grin of nails, one eye bigger than the other
    pygame.draw.polygon(s, sack_dark, [(x + 24, y - 14), (x + 8, y - 20), (x - 26, y - 6), (x - 34, y + 6), (x - 10, y + 16), (x + 22, y + 16)])
    pygame.draw.polygon(s, _lerp(sack, (240, 180, 110), 0.35), [(x + 20, y - 10), (x + 6, y - 15), (x - 24, y - 3), (x - 30, y + 5), (x - 10, y + 12), (x + 18, y + 12)])
    pygame.draw.polygon(s, (74, 26, 20), [(x - 28, y + 6), (x + 6, y + 6), (x - 8, y + 15)])
    for k in range(6):
        pygame.draw.line(s, (236, 228, 206), (x - 25 + 5 * k, y + 5), (x - 24 + 5 * k, y + 10), 2)
    for ex, r in ((x - 6, 6), (x + 9, 4)):
        pygame.draw.circle(s, (240, 232, 210), (ex, y - 3), r)
        pygame.draw.circle(s, (30, 20, 16), (ex - 1, y - 3), r // 2)
    for hx in (x + 6, x + 18):
        pygame.draw.line(s, wood_light, (hx, y - 14), (hx + 10, y - 30), 4)
    return s


def draw_egg_shell(seed: int = 0) -> pygame.Surface:
    """What is left of an egg somebody has climbed out of: grey with age, open at the top."""
    rng = random.Random(60 + seed)
    s = _surf(46, 34)
    outside, inside = [((116, 88, 82), (204, 184, 164)), ((92, 82, 90), (186, 176, 172)), ((128, 100, 76), (212, 192, 160))][seed % 3]
    rim = [(2 + 42 * i / 10, 12 + rng.choice((-7, -3, 0, 3)) + (4 if i % 2 else 0)) for i in range(11)]
    pygame.draw.ellipse(s, tuple(int(c * 0.62) for c in inside), (3, 6, 40, 18))          # the far wall
    pygame.draw.polygon(s, outside, [*rim, (42, 24), (33, 32), (13, 32), (4, 24)])
    pygame.draw.polygon(s, tuple(int(c * 0.7) for c in outside), [(42, 24), (33, 32), (13, 32), (4, 24), (14, 27), (32, 27)])
    pygame.draw.lines(s, inside, False, rim, 2)
    for _ in range(9):
        x, y = rng.randint(7, 38), rng.randint(17, 28)
        pygame.draw.arc(s, tuple(int(c * 0.6) for c in outside), (x - 4, y - 3, 8, 6), math.pi, 2 * math.pi, 1)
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


def draw_maypole() -> pygame.Surface:
    s = _surf(120, 168)
    pygame.draw.line(s, (120, 88, 56), (60, 167), (60, 14), 5)
    pygame.draw.line(s, (168, 130, 86), (59, 167), (59, 14), 2)
    for k in range(11):                              # painted bands
        pygame.draw.line(s, (198, 60, 52), (58, 30 + k * 12), (62, 25 + k * 12), 3)
    colours = [(214, 70, 60), (240, 206, 92), (88, 136, 206), (240, 236, 224), (110, 170, 86), (176, 96, 186)]
    for k, c in enumerate(colours):                  # ribbons hanging in swags
        side = (k - 2.5) / 2.5
        pts = [(60 + side * 54 * t ** 0.8, 20 + 116 * t + 14 * math.sin(t * math.pi)) for t in (i / 12 for i in range(13))]
        pygame.draw.lines(s, tuple(int(v * 0.7) for v in c), False, [(x + 1, y + 1) for x, y in pts], 2)
        pygame.draw.lines(s, c, False, pts, 2)
    pygame.draw.ellipse(s, (58, 104, 46), (42, 12, 36, 13), 5)
    for k in range(9):
        a = k / 9 * 2 * math.pi
        pygame.draw.circle(s, colours[k % 6], (int(60 + 16 * math.cos(a)), int(18 + 5 * math.sin(a))), 2)
    pygame.draw.circle(s, (236, 196, 84), (60, 8), 5)
    pygame.draw.circle(s, (255, 236, 160), (58, 6), 2)
    return s


def draw_apple_tree(seed: int = 0) -> pygame.Surface:
    rng = random.Random(200 + seed)
    s = _surf(88, 92)
    pygame.draw.polygon(s, (92, 70, 50), [(39, 92), (50, 92), (47, 50), (41, 50)])
    pygame.draw.line(s, (92, 70, 50), (43, 62), (24, 42), 4)
    pygame.draw.line(s, (92, 70, 50), (45, 60), (64, 40), 4)
    blobs = _within([(44 + rng.gauss(0, 15), 32 + rng.gauss(0, 8), rng.randint(9, 14)) for _ in range(20)], 88)
    for c, dx, dy, k in (((46, 88, 36), 0, 0, 1.0), ((76, 124, 50), -2, -2, 0.8), ((116, 160, 72), -4, -4, 0.4)):
        for (x, y, r) in blobs:
            pygame.draw.circle(s, c, (int(x + dx), int(y + dy)), int(r * k))
    for _ in range(26):
        x, y = int(44 + rng.gauss(0, 15)), int(34 + rng.gauss(0, 9))
        if 0 <= x < 88 and 0 <= y < 92 and s.get_at((x, y)).a:
            pygame.draw.circle(s, (150, 30, 28), (x, y), 2)
            s.set_at((x - 1, y - 1), (240, 120, 90, 255))
    return s


def draw_beehive() -> pygame.Surface:
    """A straw skep on a little bench."""
    s = _surf(40, 44)
    for x in (8, 28):
        pygame.draw.rect(s, (86, 62, 40), (x, 32, 4, 12))
    pygame.draw.rect(s, (122, 90, 58), (3, 29, 34, 5))
    for k in range(7):
        w = 28 * math.sqrt(max(0.08, 1 - ((6 - k) / 7) ** 2.0))
        pygame.draw.ellipse(s, (150, 112, 52), (20 - w / 2, 3 + k * 4, w, 7))
        pygame.draw.ellipse(s, (212, 172, 92), (20 - w / 2, 2 + k * 4, w, 6))
    pygame.draw.ellipse(s, (44, 30, 20), (16, 24, 8, 5))
    for (x, y) in ((7, 10), (33, 15), (28, 5), (4, 20)):
        s.set_at((x, y), (40, 30, 16, 255))
        s.set_at((x + 1, y), (236, 190, 60, 255))
    return s


def draw_sheaf(seed: int = 0) -> pygame.Surface:
    """Corn stooked in the field to dry."""
    rng = random.Random(300 + seed)
    s = _surf(44, 52)
    for _ in range(80):
        foot, top = rng.uniform(4, 40), rng.uniform(6, 38)
        c = _lerp((166, 124, 52), (240, 208, 118), rng.random())
        x2, y2 = 22 + (top - 22) * 0.95, rng.uniform(3, 12)
        pygame.draw.lines(s, c, False, [(foot, 51), (22 + (foot - 22) * 0.35, 26), (x2, y2)], 1)
        pygame.draw.circle(s, _lerp(c, (250, 224, 140), 0.5), (int(x2), int(y2)), 1)
    pygame.draw.line(s, (120, 80, 36), (14, 27), (30, 26), 3)
    return s


def draw_trough() -> pygame.Surface:
    s = _surf(60, 28)
    pygame.draw.polygon(s, (104, 76, 50), [(2, 8), (58, 8), (53, 24), (7, 24)])
    pygame.draw.polygon(s, (140, 106, 70), [(2, 8), (58, 8), (57, 12), (3, 12)])
    pygame.draw.ellipse(s, (70, 112, 150), (5, 5, 50, 7))
    pygame.draw.ellipse(s, (150, 190, 214), (12, 6, 18, 3))
    for x in (10, 46):
        pygame.draw.rect(s, (74, 54, 36), (x, 22, 5, 6))
    return s


def draw_wheelbarrow() -> pygame.Surface:
    s = _surf(64, 34)
    pygame.draw.line(s, (92, 66, 42), (2, 14), (52, 22), 4)
    pygame.draw.polygon(s, (134, 98, 62), [(16, 6), (50, 6), (45, 22), (22, 20)])
    for x in (24, 33, 42):
        pygame.draw.line(s, (96, 70, 44), (x, 7), (x, 20), 1)
    pygame.draw.ellipse(s, (204, 170, 90), (18, 0, 30, 12))
    pygame.draw.circle(s, (70, 50, 34), (54, 25), 9, 3)
    pygame.draw.circle(s, (70, 50, 34), (54, 25), 2)
    pygame.draw.line(s, (92, 66, 42), (20, 18), (17, 33), 3)
    return s


SAIL_STEPS = 24                # pictures for a quarter turn; four sails look the same after that


def draw_sails(turn: float) -> pygame.Surface:
    """A windmill's four lattice sails, ``turn`` quarter turns round."""
    n = 320
    s = _surf(n, n)
    c = n / 2
    for k in range(4):
        a = (k + turn) * math.pi / 2
        ux, uy = math.sin(a), -math.cos(a)
        vx, vy = -uy, ux

        def at(r, w, ux=ux, uy=uy, vx=vx, vy=vy):
            return c + ux * r * c + vx * w * c, c + uy * r * c + vy * w * c
        pygame.draw.polygon(s, (222, 210, 182), [at(0.26, 0.01), at(0.97, 0.01), at(0.97, 0.2), at(0.26, 0.17)])
        pygame.draw.polygon(s, (188, 174, 146), [at(0.26, 0.1), at(0.97, 0.12), at(0.97, 0.2), at(0.26, 0.17)])
        for j in range(8):
            r = 0.26 + j * 0.101
            pygame.draw.line(s, (112, 80, 52), at(r, -0.02), at(r, 0.17 + 0.03 * j / 7), 3)
        for w in (0.0, 0.09, 0.185):
            pygame.draw.line(s, (112, 80, 52), at(0.26, w), at(0.97, w), 2)
        pygame.draw.line(s, (86, 60, 40), at(0.0, 0.0), at(0.99, 0.0), 8)
        pygame.draw.line(s, (128, 94, 62), at(0.0, -0.008), at(0.99, -0.008), 3)
    pygame.draw.circle(s, (70, 50, 34), (c, c), 17)
    pygame.draw.circle(s, (134, 100, 66), (c - 3, c - 3), 10)
    return pygame.transform.smoothscale(s, (n // 2, n // 2))


def build_sail_images() -> list:
    return [SpriteImage.from_surface(draw_sails(k / SAIL_STEPS)) for k in range(SAIL_STEPS)]


def build_prop_images() -> dict:
    """kind -> list of SpriteImage variants."""
    out = {
        "oak": [SpriteImage.from_surface(draw_oak(i)) for i in range(4)],
        "pine": [SpriteImage.from_surface(draw_pine(i)) for i in range(3)],
        "bush": [SpriteImage.from_surface(draw_bush(i)) for i in range(3)],
        "rock": [SpriteImage.from_surface(draw_rock(i)) for i in range(3)],
        "flowers": [SpriteImage.from_surface(draw_flowers(i)) for i in range(3)],
        "barrel": [SpriteImage.from_surface(draw_barrel())],
        "lamp": [SpriteImage.from_surface(draw_lamp(lit)) for lit in (True, False)],
        "candle": [SpriteImage.from_surface(draw_candle())],
        "stool": [SpriteImage.from_surface(draw_stool())],
        "throne": [SpriteImage.from_surface(draw_throne())],
        "sacks": [SpriteImage.from_surface(draw_sacks())],
        "grave": [SpriteImage.from_surface(draw_grave(i)) for i in range(2)],
        "scarecrow": [SpriteImage.from_surface(draw_scarecrow())],
        "sign": [SpriteImage.from_surface(draw_sign())],
        "cart": [SpriteImage.from_surface(draw_cart())],
        "hay_cart": [SpriteImage.from_surface(draw_hay_cart())],
        "waystone": [SpriteImage.from_surface(draw_waystone())],
        "covered_basket": [SpriteImage.from_surface(draw_covered_basket())],
        "lute": [SpriteImage.from_surface(draw_lute())],
        "maypole": [SpriteImage.from_surface(draw_maypole())],
        "apple_tree": [SpriteImage.from_surface(draw_apple_tree(i)) for i in range(3)],
        "beehive": [SpriteImage.from_surface(draw_beehive())],
        "sheaf": [SpriteImage.from_surface(draw_sheaf(i)) for i in range(3)],
        "trough": [SpriteImage.from_surface(draw_trough())],
        "wheelbarrow": [SpriteImage.from_surface(draw_wheelbarrow())],
        "bones": [SpriteImage.from_surface(draw_bones(i)) for i in range(3)],
        "skull": [SpriteImage.from_surface(draw_skull())],
        "dragon_egg": [SpriteImage.from_surface(draw_dragon_egg(i)) for i in range(4)],
        "open_egg": [SpriteImage.from_surface(draw_open_egg(i)) for i in range(2)],
        "straw_dragon": [SpriteImage.from_surface(draw_straw_dragon(bool(i))) for i in range(2)],
        "egg_shell": [SpriteImage.from_surface(draw_egg_shell(i)) for i in range(3)],
        "water_butt": [SpriteImage.from_surface(draw_water_butt())],
        "ribs": [SpriteImage.from_surface(draw_ribs())],
        "great_skull": [SpriteImage.from_surface(draw_great_skull())],
        "charred_tree": [SpriteImage.from_surface(draw_charred_tree(i)) for i in range(3)],
    }
    return out
