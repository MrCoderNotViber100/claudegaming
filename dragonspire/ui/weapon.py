"""First-person overlays: the sword in your hand and the ballista you are manning."""

from __future__ import annotations

import math

import pygame

_CACHE: dict = {}


def _sword_image(dragonbane: bool) -> pygame.Surface:
    key = ("sword", dragonbane)
    if key in _CACHE:
        return _CACHE[key]
    w, h = 90, 360
    s = pygame.Surface((w, h), pygame.SRCALPHA)
    cx = w // 2
    if dragonbane:
        edge, core, glow = (255, 150, 70), (190, 60, 40), (255, 90, 30, 70)
    else:
        edge, core, glow = (232, 236, 244), (160, 168, 182), None
    blade_top, blade_bot = 6, 250
    if glow:
        pygame.draw.polygon(s, glow, [(cx, blade_top - 6), (cx + 17, blade_top + 30), (cx + 15, blade_bot),
                                      (cx - 15, blade_bot), (cx - 17, blade_top + 30)])
    pygame.draw.polygon(s, core, [(cx, blade_top), (cx + 12, blade_top + 28), (cx + 11, blade_bot),
                                  (cx - 11, blade_bot), (cx - 12, blade_top + 28)])
    pygame.draw.polygon(s, edge, [(cx, blade_top), (cx + 12, blade_top + 28), (cx + 11, blade_bot),
                                  (cx + 6, blade_bot), (cx + 6, blade_top + 30)])
    pygame.draw.line(s, (90, 40, 30) if dragonbane else (120, 126, 140), (cx, blade_top + 30), (cx, blade_bot - 4), 3)
    if dragonbane:
        for k in range(6):                                  # glowing runes
            y = blade_top + 50 + k * 30
            pygame.draw.line(s, (255, 220, 120), (cx - 4, y), (cx + 4, y + 8), 2)
            pygame.draw.line(s, (255, 220, 120), (cx + 4, y), (cx - 4, y + 8), 2)
    guard = (214, 168, 60) if dragonbane else (110, 104, 96)
    pygame.draw.rect(s, guard, (cx - 40, blade_bot, 80, 14), border_radius=6)
    pygame.draw.circle(s, (170, 30, 30) if dragonbane else (80, 76, 70), (cx, blade_bot + 7), 6)
    grip = (110, 24, 20) if dragonbane else (92, 60, 36)
    pygame.draw.rect(s, grip, (cx - 8, blade_bot + 14, 16, 74))
    for k in range(7):
        y = blade_bot + 18 + k * 10
        pygame.draw.line(s, (60, 30, 20), (cx - 8, y), (cx + 8, y + 6), 2)
    pygame.draw.circle(s, guard, (cx, blade_bot + 94), 12)
    pygame.draw.circle(s, (255, 230, 160) if dragonbane else (160, 156, 150), (cx - 3, blade_bot + 90), 4)
    _CACHE[key] = s
    return s


def draw_sword(game, surf) -> None:
    """The sword: lowered at rest, sweeping right-to-left during a swing."""
    W, H = surf.get_size()
    st = game.state
    img = _sword_image(st.count("dragonbane") > 0)
    p = game.player
    bob = math.sin(p.bob_phase) * 10 * p.bob_amount
    t = game.sword_swing
    if t is None:
        ang, x, y = -28.0, W * 0.80, H * 0.86 + bob
        k = max(0.0, min(1.0, game.sword_shown / 0.4))
        y += (1.0 - k) * H * 0.5
    else:
        u = min(1.0, t / 0.26)
        e = u * u * (3 - 2 * u)
        ang = -60.0 + 135.0 * e
        x = W * (0.84 - 0.42 * e)
        y = H * (0.80 - 0.10 * math.sin(e * math.pi))
    rot = pygame.transform.rotozoom(img, ang, H / 720.0)
    surf.blit(rot, rot.get_rect(center=(int(x), int(y))))
    if t is not None and 0.04 < t < 0.3:
        a = int(140 * (1.0 - abs(t - 0.15) / 0.15)) if abs(t - 0.15) < 0.15 else 0
        if a > 0:
            arc = pygame.Surface((W, H), pygame.SRCALPHA)
            r = pygame.Rect(int(W * 0.22), int(H * 0.30), int(W * 0.56), int(H * 0.7))
            pygame.draw.arc(arc, (255, 240, 210, a), r, math.radians(25), math.radians(155), 5)
            surf.blit(arc, (0, 0))


def draw_ballista_view(game, ballista, surf) -> None:
    """Manning a ballista: its stock, arms and (if loaded) bolt fill the lower screen."""
    W, H = surf.get_size()
    cx = W // 2
    wood, wood_d, iron = (120, 82, 48), (78, 52, 30), (100, 102, 110)
    base_y = H + 10
    pygame.draw.polygon(surf, wood_d, [(cx - 90, base_y), (cx + 90, base_y), (cx + 26, H * 0.66),
                                       (cx - 26, H * 0.66)])
    pygame.draw.polygon(surf, wood, [(cx - 70, base_y), (cx + 70, base_y), (cx + 18, H * 0.67), (cx - 18, H * 0.67)])
    arm_y = int(H * 0.74)
    pygame.draw.arc(surf, wood_d, (cx - W * 0.42, arm_y - 70, W * 0.84, 220), math.radians(18), math.radians(162), 14)
    pygame.draw.line(surf, (226, 216, 186), (cx - W * 0.39, arm_y + 2), (cx, H * 0.86), 3)
    pygame.draw.line(surf, (226, 216, 186), (cx + W * 0.39, arm_y + 2), (cx, H * 0.86), 3)
    if ballista.ready:
        pygame.draw.rect(surf, (96, 66, 40), (cx - 5, int(H * 0.64), 10, int(H * 0.26)))
        pygame.draw.polygon(surf, iron, [(cx - 14, int(H * 0.645)), (cx, int(H * 0.58)), (cx + 14, int(H * 0.645))])
    else:
        frac = 1.0 - ballista.cooldown / ballista.RELOAD
        bw = 220
        pygame.draw.rect(surf, (20, 14, 10), (cx - bw // 2, int(H * 0.60), bw, 12), border_radius=5)
        pygame.draw.rect(surf, (214, 168, 60), (cx - bw // 2 + 2, int(H * 0.60) + 2, int((bw - 4) * frac), 8),
                         border_radius=4)
