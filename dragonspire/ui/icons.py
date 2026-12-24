"""Little procedural icons for items."""

from __future__ import annotations

import pygame

from ..items import ITEMS

_CACHE: dict = {}


def item_icon(item_id: str, size: int = 48) -> pygame.Surface:
    key = (item_id, size)
    if key in _CACHE:
        return _CACHE[key]
    S = 4
    n = size * S
    s = pygame.Surface((n, n), pygame.SRCALPHA)
    col, shape = ITEMS.get(item_id, {}).get("icon", ((200, 200, 200), "page"))
    dark = tuple(int(c * 0.55) for c in col)
    u = n / 16.0

    def R(x, y, w, h):
        return pygame.Rect(int(x * u), int(y * u), int(w * u), int(h * u))

    if shape == "potion":
        pygame.draw.ellipse(s, col, R(3.5, 6, 9, 9))
        pygame.draw.rect(s, (200, 220, 230), R(6.5, 2.5, 3, 4.5))
        pygame.draw.rect(s, (140, 90, 50), R(6, 1.5, 4, 1.6))
        pygame.draw.ellipse(s, (255, 255, 255, 120), R(5, 8, 2.5, 3))
        pygame.draw.ellipse(s, dark, R(3.5, 6, 9, 9), int(u * 0.6))
    elif shape == "bread":
        pygame.draw.ellipse(s, col, R(1.5, 5, 13, 8))
        for k in range(3):
            pygame.draw.line(s, dark, (int((4 + k * 3) * u), int(6 * u)), (int((5.5 + k * 3) * u), int(11 * u)),
                             int(u * 0.7))
        pygame.draw.ellipse(s, dark, R(1.5, 5, 13, 8), int(u * 0.6))
    elif shape == "mug":
        pygame.draw.rect(s, (150, 104, 60), R(3, 4, 8, 10), border_radius=int(u))
        pygame.draw.rect(s, (246, 240, 220), R(3, 3, 8, 2.5), border_radius=int(u))
        pygame.draw.arc(s, (110, 76, 40), R(9.5, 6, 5, 6), -1.6, 1.6, int(u * 1.2))
        pygame.draw.rect(s, (90, 60, 30), R(3, 4, 8, 10), int(u * 0.6), border_radius=int(u))
    elif shape == "jar":
        pygame.draw.rect(s, col, R(4, 5, 8, 9), border_radius=int(u * 2))
        pygame.draw.rect(s, (120, 80, 50), R(4.5, 3, 7, 2.5))
        pygame.draw.rect(s, (240, 220, 180), R(5.5, 8, 5, 3))
        pygame.draw.rect(s, dark, R(4, 5, 8, 9), int(u * 0.6), border_radius=int(u * 2))
    elif shape == "scale":
        pts = [(8, 1.5), (14, 6), (12, 13), (8, 15), (4, 13), (2, 6)]
        pygame.draw.polygon(s, col, [(x * u, y * u) for x, y in pts])
        pygame.draw.polygon(s, (230, 110, 60), [(x * u, y * u) for x, y in [(8, 3.5), (11.5, 7), (8, 12)]])
        pygame.draw.polygon(s, dark, [(x * u, y * u) for x, y in pts], int(u * 0.6))
    elif shape == "sword":
        pygame.draw.polygon(s, col, [(x * u, y * u) for x, y in [(13.5, 1), (15, 2.5), (5.5, 12), (4, 10.5)]])
        pygame.draw.line(s, (90, 200, 255), (int(13.5 * u), int(2.2 * u)), (int(5 * u), int(11 * u)), int(u * 0.5))
        pygame.draw.line(s, (200, 160, 60), (int(3 * u), int(8.5 * u)), (int(7.5 * u), int(13 * u)), int(u * 1.3))
        pygame.draw.line(s, (90, 60, 30), (int(4.5 * u), int(11.5 * u)), (int(1.5 * u), int(14.5 * u)), int(u * 1.5))
    elif shape == "page":
        pygame.draw.rect(s, col, R(3.5, 2, 9, 12))
        for k in range(5):
            pygame.draw.line(s, (120, 100, 80), (int(5 * u), int((4.5 + k * 2) * u)), (int(11 * u), int((4.5 + k * 2) * u)),
                             max(1, int(u * 0.4)))
        pygame.draw.rect(s, (150, 120, 80), R(3.5, 2, 9, 12), int(u * 0.5))
    elif shape == "kite":
        pts = [(8, 1), (14, 7), (8, 14), (2, 7)]
        pygame.draw.polygon(s, col, [(x * u, y * u) for x, y in pts])
        pygame.draw.polygon(s, (240, 200, 60), [(x * u, y * u) for x, y in [(8, 1), (14, 7), (8, 7)]])
        pygame.draw.polygon(s, (240, 200, 60), [(x * u, y * u) for x, y in [(8, 14), (2, 7), (8, 7)]])
        pygame.draw.line(s, (80, 60, 40), (int(8 * u), int(14 * u)), (int(12 * u), int(15.5 * u)), int(u * 0.5))
    elif shape == "egg":
        pygame.draw.ellipse(s, col, R(3.5, 1.5, 9, 13))
        for k in range(4):
            for j in range(3):
                pygame.draw.arc(s, dark, R(4 + j * 2.8 + (k % 2), 3.5 + k * 2.6, 3, 3), 3.3, 6.1, int(u * 0.5))
        pygame.draw.ellipse(s, (255, 190, 120, 150), R(5.5, 3.5, 2.5, 4))
        pygame.draw.ellipse(s, dark, R(3.5, 1.5, 9, 13), int(u * 0.6))
    elif shape == "marble":
        pygame.draw.circle(s, col, (n // 2, n // 2), int(5 * u))
        pygame.draw.circle(s, (255, 255, 255, 150), (int(6.5 * u), int(6.5 * u)), int(1.5 * u))
        pygame.draw.circle(s, dark, (n // 2, n // 2), int(5 * u), int(u * 0.5))
    else:
        pygame.draw.circle(s, col, (n // 2, n // 2), int(5 * u))
    img = pygame.transform.smoothscale(s, (size, size))
    _CACHE[key] = img
    return img


def coin_icon(size: int = 22) -> pygame.Surface:
    key = ("coin", size)
    if key in _CACHE:
        return _CACHE[key]
    S = 4
    s = pygame.Surface((size * S, size * S), pygame.SRCALPHA)
    c = size * S // 2
    pygame.draw.circle(s, (150, 110, 30), (c, c), c - 1)
    pygame.draw.circle(s, (240, 200, 80), (c, c), int(c * 0.86))
    pygame.draw.circle(s, (200, 160, 50), (c, c), int(c * 0.55), max(1, S))
    img = pygame.transform.smoothscale(s, (size, size))
    _CACHE[key] = img
    return img
