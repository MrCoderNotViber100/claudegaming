"""First-person overlays: the sword in your hand, the ballista you are manning, what you carry."""

from __future__ import annotations

import math
from functools import lru_cache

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


def _arms_image() -> pygame.Surface:
    """Two forearms coming up from below and closing round a grip in the middle of the upper edge."""
    if "arms" in _CACHE:
        return _CACHE["arms"]
    w, h = 760, 640
    big = pygame.Surface((w, h), pygame.SRCALPHA)
    for side, top in ((1, 96), (-1, 40)):                   # the right hand holds the lower part of the grip
        a, b = pygame.Vector2(w / 2 + side * 14, top + 6), pygame.Vector2(w / 2 + side * 270, h + 40)
        d = (b - a).normalize()
        n = pygame.Vector2(-d.y, d.x)
        n = n if n.x > 0 else -n
        length = (b - a).length()
        for i in range(64):                                 # round, lit from the left
            u = i / 63 * 2 - 1
            shade = 0.50 + 0.5 * math.sqrt(max(0.0, 1 - (u * 0.95 + 0.35) ** 2)) if abs(u * 0.95 + 0.35) < 1 else 0.5
            for t0, t1, w0, w1, c in ((0.05, 0.36, 20, 33, (96, 66, 44)), (0.34, 1.0, 40, 78, (74, 80, 104))):
                p0, p1 = a + d * length * t0 + n * u * w0, a + d * length * t1 + n * u * w1
                pygame.draw.line(big, tuple(int(v * shade) for v in c), p0, p1, 4)
        for t, half in ((0.10, 23), (0.21, 28), (0.32, 33)):            # straps of the bracer
            m = a + d * length * t
            pygame.draw.line(big, (52, 34, 24), m - n * half, m + n * half, 7)
            pygame.draw.circle(big, (170, 140, 80), m - n * half * 0.2, 4)
        for t in (0.37, 0.52, 0.70, 0.88):                              # folds of the sleeve
            m = a + d * length * t
            half = 40 + (78 - 40) * (t - 0.34) / 0.66
            pygame.draw.arc(big, (46, 50, 68), (m.x - half, m.y - 16, half * 2, 34), math.pi * 1.05, math.pi * 1.95, 4)
        for k in range(4):                                              # fingers round the grip
            x, y = w / 2 + side * 4, top - 22 + k * 15
            pygame.draw.ellipse(big, (66, 44, 30), (x - 25, y - 8, 50, 18))
            pygame.draw.ellipse(big, (122, 86, 58), (x - 23, y - 8, 44, 13))
        pygame.draw.ellipse(big, (104, 72, 48), (w / 2 + side * 20 - 13, top - 28, 26, 58))
    _CACHE["arms"] = big
    return big


def draw_raised(game, amount: float, surf) -> None:
    """Dragonbane in both hands, lifted over somebody who cannot get up: point down.  ``amount``: how far it is up."""
    W, H = surf.get_size()
    k = H / 720.0
    e = amount * amount * (3 - 2 * amount)
    img = pygame.transform.rotozoom(_sword_image(True), 180.0, k * 1.35)
    x = W * 0.5 + math.sin(game.time * 23.0) * 1.6 * e + math.sin(game.time * 1.7) * 5
    top = H * (1.05 - 0.97 * e)                                 # of the grip, which is at the upper end now
    surf.blit(img, img.get_rect(midtop=(int(x), int(top))))
    arms = _arms_image()
    if k != 1.0:
        arms = pygame.transform.rotozoom(arms, 0.0, k)
    surf.blit(arms, arms.get_rect(midtop=(int(x), int(top + 6 * k))))


def _hand(s, x: int, y: int, side: int, cloak: bool = False) -> None:
    """A gloved hand under something, thumb up; ``side`` -1 is the left one."""
    if cloak:                                               # Mirela's grey wool, falling over the wrists
        pygame.draw.polygon(s, (52, 56, 64), [(x + side * 160, y + 150), (x - side * 10, y + 150), (x + side * 8, y + 62), (x + side * 74, y - 14),
                                              (x + side * 160, y - 40)])
        pygame.draw.polygon(s, (92, 98, 108), [(x + side * 160, y + 126), (x + side * 40, y + 138), (x + side * 24, y + 64), (x + side * 78, y),
                                               (x + side * 160, y - 26)])
        for a, b in ((36, 92), (64, 112), (92, 122)):
            pygame.draw.line(s, (66, 70, 80), (x + side * a, y + 50 - a // 3), (x + side * b, y + 134), 4)
        pygame.draw.line(s, (128, 134, 144), (x + side * 24, y + 62), (x + side * 78, y - 2), 4)
    pygame.draw.polygon(s, (72, 52, 40), [(x + side * 150, y + 130), (x + side * 80, y + 130), (x + side * 26, y + 40), (x + side * 66, y + 8)])
    pygame.draw.polygon(s, (96, 70, 52), [(x + side * 150, y + 118), (x + side * 104, y + 130), (x + side * 42, y + 42), (x + side * 64, y + 16)])
    for k in range(4):
        pygame.draw.circle(s, (92, 62, 42), (x - side * (4 + k * 3) + side * 22, y + 4 + k * 17), 13)
        pygame.draw.circle(s, (120, 84, 58), (x - side * (4 + k * 3) + side * 20, y + 1 + k * 17), 9)


def _egg_image(cloak: bool = False) -> pygame.Surface:
    key = ("egg", cloak)
    if key in _CACHE:
        return _CACHE[key]
    s = pygame.Surface((420, 380), pygame.SRCALPHA)
    cx, cy, w, h = 210, 200, 250, 330
    for k in range(40):                                     # rounded by light from above
        t = k / 39
        c = tuple(int(a + (b - a) * t ** 0.8) for a, b in zip((58, 16, 20), (206, 82, 52)))
        ew, eh = w * (1 - 0.86 * t), h * (1 - 0.86 * t)
        pygame.draw.ellipse(s, c, (cx - ew / 2 - 30 * t, cy - eh / 2 - 58 * t, ew, eh))
    mask = pygame.mask.from_surface(s)
    for row in range(17):                                   # scales
        for col in range(15):
            x, y = cx - 140 + col * 20 + (row % 2) * 10, cy - 158 + row * 20
            if 0 < x < 420 and 0 < y < 380 and mask.get_at((x, y)):
                base = s.get_at((x, y))
                pygame.draw.arc(s, tuple(int(v * 0.55) for v in base[:3]), (x - 11, y - 9, 22, 20), math.pi, 2 * math.pi, 2)
                pygame.draw.arc(s, tuple(min(255, int(v * 1.25)) for v in base[:3]), (x - 11, y - 11, 22, 20), math.pi * 1.15, 1.85 * math.pi, 1)
    _hand(s, cx - 92, 226, -1, cloak)
    _hand(s, cx + 92, 226, 1, cloak)
    _CACHE[key] = s
    return s


def _bucket_image(full: bool) -> pygame.Surface:
    key = ("bucket", full)
    if key in _CACHE:
        return _CACHE[key]
    s = pygame.Surface((240, 300), pygame.SRCALPHA)
    pygame.draw.arc(s, (70, 72, 80), (32, 10, 176, 220), 0.15, math.pi - 0.15, 7)
    pygame.draw.arc(s, (130, 134, 144), (34, 12, 172, 216), 0.6, 1.6, 3)
    for x in range(30, 210):
        t = (x - 30) / 179
        k = 0.45 + 0.6 * math.sin(math.pi * min(1.0, t * 1.1 + 0.06))
        inset = 22 * (1 - t * 2)
        pygame.draw.line(s, tuple(int(v * k) for v in (138, 98, 60)), (x, 122), (x + inset, 282 - 8 * (2 * t - 1) ** 2), 2)
    for x in (52, 80, 108, 136, 164, 190):
        t = (x - 30) / 179
        pygame.draw.line(s, (76, 52, 32), (x, 126), (x + 22 * (1 - t * 2), 280), 2)
    for y, r in ((150, 90), (232, 78)):
        pygame.draw.arc(s, (74, 78, 88), (120 - r, y - 14, 2 * r, 34), math.pi, 2 * math.pi, 9)
        pygame.draw.arc(s, (142, 148, 160), (120 - r, y - 16, 2 * r, 34), math.pi * 1.1, 1.6 * math.pi, 2)
    pygame.draw.ellipse(s, (104, 74, 46), (28, 100, 184, 44))
    pygame.draw.ellipse(s, (44, 88, 132) if full else (42, 28, 20), (38, 106, 164, 33))
    if full:
        pygame.draw.arc(s, (190, 226, 246), (56, 110, 90, 20), 0.5, 2.7, 3)
        pygame.draw.arc(s, (150, 200, 230), (110, 118, 74, 16), 3.4, 5.6, 2)
    else:
        pygame.draw.arc(s, (120, 86, 54), (40, 108, 160, 34), math.pi, 2 * math.pi, 3)
    pygame.draw.circle(s, (92, 62, 42), (120, 14), 20)
    for k in range(4):
        pygame.draw.circle(s, (120, 84, 58), (99 + k * 14, 17), 9)
    _CACHE[key] = s
    return s


@lru_cache(maxsize=1)
def _old_arms() -> pygame.Surface:
    """Two thin arms round one's neck, seen from between them."""
    s = pygame.Surface((560, 230), pygame.SRCALPHA)
    robe, shade, fold, skin, skin_dark = (96, 78, 112), (62, 50, 76), (124, 104, 142), (222, 178, 146), (178, 132, 104)
    for side in (-1, 1):
        def at(x, y, side=side):
            return 280 + side * x, y
        pygame.draw.polygon(s, shade, [at(280, 40), at(280, 175), at(96, 160), at(60, 112), at(110, 84)])
        pygame.draw.polygon(s, robe, [at(280, 46), at(280, 150), at(100, 146), at(68, 112), at(114, 90)])
        for k in range(3):
            pygame.draw.line(s, fold, at(262 - 40 * k, 66 + 10 * k), at(150 - 20 * k, 104 + 6 * k), 3)
        pygame.draw.polygon(s, fold, [at(114, 88), at(66, 110), at(74, 120), at(120, 98)])
        pygame.draw.polygon(s, skin_dark, [at(74, 106), at(96, 146), at(18, 142), at(0, 120), at(20, 104)])
        pygame.draw.polygon(s, skin, [at(72, 106), at(90, 138), at(20, 136), at(4, 118), at(22, 104)])
        for k in range(4):                                       # fingers holding on
            pygame.draw.line(s, skin_dark, at(12 - 9 * k * 0.9, 112 + 7 * k), at(-24 - 2 * k, 118 + 7 * k), 9)
            pygame.draw.line(s, skin, at(12 - 9 * k * 0.9, 111 + 7 * k), at(-23 - 2 * k, 117 + 7 * k), 6)
    return s


def draw_held(game, what: str, amount: float, surf) -> None:
    """Both hands round an egg, or a bucket at one's side.  ``amount``: how far it stirs, or how full it is."""
    if what == "blade":
        draw_raised(game, amount, surf)
        return
    W, H = surf.get_size()
    p = game.player
    sway = math.sin(p.bob_phase) * p.bob_amount
    k = H / 720.0
    if what in ("egg", "cloaked_egg"):
        img = _egg_image(what == "cloaked_egg")
        t = game.time
        shake = amount * 7.0 * math.sin(t * 46.0)
        beat = 0.5 + 0.5 * math.sin(t * (2.2 + 9.0 * amount))
        x, y = W / 2 + sway * 12 + shake, H * 0.98 + abs(sway) * 10
        glow = pygame.Surface(img.get_size(), pygame.SRCALPHA)
        for r in range(6):                                  # warm from inside
            pygame.draw.ellipse(glow, (255, 150, 60, int((6 + 16 * amount) * (0.4 + 0.6 * beat))),
                                (110 + 14 * r, 60 + 20 * r, 170 - 28 * r, 230 - 40 * r))
        img = img.copy()
        img.blit(glow, (0, 0))
    elif what == "tomas":
        img = _old_arms()
        x, y = W / 2 + sway * 8, H * 0.87 + abs(sway) * 16
    else:
        img = _bucket_image(amount > 0.5)
        x, y = W * 0.855 + sway * 9, H * 0.90 + abs(math.sin(p.bob_phase * 0.5)) * p.bob_amount * 12
    if k != 1.0:
        img = pygame.transform.rotozoom(img, 0.0, k)
    surf.blit(img, img.get_rect(center=(int(x), int(y))))
