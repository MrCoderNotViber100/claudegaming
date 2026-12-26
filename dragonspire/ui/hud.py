"""In-game HUD: bars, gold, compass, minimap, objective, prompts, toasts, timers, boss bar."""

from __future__ import annotations

import math
import re

import numpy as np
import pygame

from ..materials import M
from ..quests import QUESTS, active_quests, calls, objective
from ..textures import material_colors
from .icons import coin_icon
from .theme import CREAM, GOLD, GOLD_DARK, font, rendered, rich, text, wrap

MINI = 180          # minimap size in pixels
MINI_SCALE = 3      # pixels per metre on the minimap


def build_map_surface(world, textures) -> pygame.Surface:
    """Top-down painted map of the world (1 px per cell), parchment tinted."""
    cols = material_colors(textures).astype(np.float32)
    top = world.top.astype(np.int64)
    h = world.heights.astype(np.float32)
    rgb = cols[top]
    # hill shading (light from the north-west)
    gx = np.zeros_like(h)
    gy = np.zeros_like(h)
    gx[1:-1, :] = h[2:, :] - h[:-2, :]
    gy[:, 1:-1] = h[:, 2:] - h[:, :-2]
    shade = np.clip(1.0 - (gx + gy) * 0.06, 0.55, 1.35)
    lift = np.clip(h / 20.0, -0.2, 0.6)
    rgb = rgb * shade[..., None] * (1.0 + lift[..., None] * 0.35)
    # dark outlines where the height jumps (building edges, walls)
    edge = np.zeros_like(h, bool)
    edge[1:, :] |= np.abs(h[1:, :] - h[:-1, :]) > 1.2
    edge[:, 1:] |= np.abs(h[:, 1:] - h[:, :-1]) > 1.2
    rgb[edge] *= 0.55
    water = top == int(M.WATER)
    rgb[water] = rgb[water] * 0.4 + np.array([70, 110, 170], np.float32) * 0.6
    parch = np.array([226, 208, 170], np.float32)
    rgb = rgb * 0.78 + parch * 0.22
    return pygame.surfarray.make_surface(np.clip(rgb, 0, 255).astype(np.uint8))


def _angle_diff(a, b):
    return (a - b + math.pi) % (2 * math.pi) - math.pi


def _bar(surf, x, y, w, h, frac, color, label=None, value=None):
    pygame.draw.rect(surf, (16, 12, 10), (x - 3, y - 3, w + 6, h + 6), border_radius=4)
    pygame.draw.rect(surf, (54, 42, 34), (x, y, w, h), border_radius=3)
    fw = int(w * max(0.0, min(1.0, frac)))
    if fw > 0:
        pygame.draw.rect(surf, color, (x, y, fw, h), border_radius=3)
        hi = tuple(min(255, int(c * 1.25)) for c in color)
        pygame.draw.rect(surf, hi, (x, y, fw, max(2, h // 3)), border_radius=3)
    pygame.draw.rect(surf, GOLD_DARK, (x - 3, y - 3, w + 6, h + 6), 2, border_radius=4)
    if label:
        text(surf, label, font(15, bold=True), CREAM, (x + 8, y + h // 2), anchor="midleft", shadow=(0, 0, 0))
    if value:
        text(surf, value, font(15, bold=True), CREAM, (x + w - 8, y + h // 2), anchor="midright",
             shadow=(0, 0, 0))


COMPASS_W = 560


def draw_compass(game, surf) -> None:
    W = surf.get_width()
    p = game.player
    cw, ch = COMPASS_W, 34
    x0, y0 = W // 2 - cw // 2, 10
    bg = pygame.Surface((cw, ch), pygame.SRCALPHA)
    bg.fill((16, 12, 10, 150))
    surf.blit(bg, (x0, y0))
    pygame.draw.rect(surf, GOLD_DARK, (x0, y0, cw, ch), 1, border_radius=3)
    half = math.pi * 0.5

    def xpos(bearing):
        rel = _angle_diff(bearing, p.yaw)
        if abs(rel) > half:
            return None
        return x0 + cw / 2 + rel / half * (cw / 2)

    for k in range(16):
        b = -math.pi / 2 + k * math.pi / 8
        x = xpos(b)
        if x is None:
            continue
        if k % 4 == 0:
            label = "NESW"[k // 4]
            if abs(x - W / 2) < cw / 2 - 13:                                # not over the edge
                text(surf, label, font(22, bold=True), GOLD if label == "N" else CREAM, (x, y0 + ch // 2),
                     anchor="center", shadow=(0, 0, 0))
        elif k % 2 == 0:
            if abs(x - W / 2) < cw / 2 - 13:
                text(surf, ["NE", "SE", "SW", "NW"][k // 4], font(14), (200, 186, 160), (x, y0 + ch // 2),
                     anchor="center")
        else:
            pygame.draw.line(surf, (150, 130, 100), (x, y0 + 10), (x, y0 + ch - 10), 1)
    # markers
    rows = [[], []]                                          # what is written below, so that nothing is written over it
    for mx, my, color, label in game.compass_markers():
        b = math.atan2(my - p.y, mx - p.x)
        x = xpos(b)
        d = math.hypot(mx - p.x, my - p.y)
        if x is None:
            rel = _angle_diff(b, p.yaw)
            x = x0 + 8 if rel < 0 else x0 + cw - 8
            pts = [(x, y0 + ch // 2 - 7), (x + (-8 if rel < 0 else 8), y0 + ch // 2), (x, y0 + ch // 2 + 7)]
            pygame.draw.polygon(surf, color, pts)
            continue
        pts = [(x, y0 + ch - 2), (x - 7, y0 + ch + 9), (x + 7, y0 + ch + 9)]
        pygame.draw.polygon(surf, color, pts)
        pygame.draw.polygon(surf, (30, 20, 10), pts, 1)
        if label:
            label = f"{label}  {int(d)} m"
            w = font(15, bold=True).size(label)[0] / 2 + 5
            row = 0 if all(abs(x - at) > w + half_w for at, half_w in rows[0]) else 1
            rows[row].append((x, w))
            text(surf, label, font(15, bold=True), color, (x, y0 + ch + 11 + 16 * row), anchor="midtop", shadow=(0, 0, 0))
    pygame.draw.line(surf, GOLD, (W // 2, y0 - 2), (W // 2, y0 + 6), 2)


def callers(game) -> list:
    """Everybody who has work to give, or waits for news of it."""
    return [n for n in game.npcs if calls(game.state, n.id)] if game.tale is None else []


def draw_calls(game, surf) -> None:
    """A golden sign over the heads of people one ought to talk to."""
    cam = game.player.camera()
    for n in callers(game):
        d = math.hypot(n.x - cam.x, n.y - cam.y)
        top = n.z + n.height + 0.25
        if d > 26 or n.talking or n.bark is not None or not game.world.line_of_sight(cam.x, cam.y, cam.z, n.x, n.y, top):
            continue
        at = game.to_screen(n.x, n.y, top + 0.06 * math.sin(game.time * 2.5))
        if at is not None:
            text(surf, "!", font(int(max(22, min(46, 150 / max(d, 1.0)))), bold=True), GOLD, at[:2], anchor="midbottom", shadow=(40, 24, 8))


def draw_minimap(game, surf) -> None:
    W = surf.get_width()
    p = game.player
    big = game.minimap_surface()
    x0, y0 = W - MINI - 18, 16
    view = pygame.Surface((MINI, MINI))
    view.fill((40, 34, 28))
    sx = p.x * MINI_SCALE - MINI / 2
    sy = p.y * MINI_SCALE - MINI / 2
    view.blit(big, (-sx, -sy))
    # named NPC dots
    waiting = callers(game)
    for npc in game.npcs:
        if npc.title in ("Guard",):
            continue
        dx, dy = (npc.x * MINI_SCALE - sx), (npc.y * MINI_SCALE - sy)
        if 0 <= dx < MINI and 0 <= dy < MINI:
            pygame.draw.circle(view, (40, 30, 20), (int(dx), int(dy)), 4)
            pygame.draw.circle(view, GOLD if npc in waiting else (120, 190, 240), (int(dx), int(dy)), 3)
    for mx, my, color, label in game.compass_markers():
        dx, dy = mx * MINI_SCALE - sx, my * MINI_SCALE - sy
        cx, cy = MINI / 2, MINI / 2
        vx, vy = dx - cx, dy - cy
        lim = MINI / 2 - 8
        m = max(abs(vx), abs(vy))
        if m > lim:
            vx, vy = vx / m * lim, vy / m * lim
        px, py = int(cx + vx), int(cy + vy)
        pygame.draw.polygon(view, color, [(px, py - 7), (px + 6, py), (px, py + 7), (px - 6, py)])
        pygame.draw.polygon(view, (30, 20, 10), [(px, py - 7), (px + 6, py), (px, py + 7), (px - 6, py)], 1)
    # player arrow
    c = (MINI // 2, MINI // 2)
    fx, fy = math.cos(p.yaw), math.sin(p.yaw)
    rx, ry = -fy, fx
    pts = [(c[0] + fx * 9, c[1] + fy * 9), (c[0] - fx * 6 + rx * 6, c[1] - fy * 6 + ry * 6),
           (c[0] - fx * 3, c[1] - fy * 3), (c[0] - fx * 6 - rx * 6, c[1] - fy * 6 - ry * 6)]
    pygame.draw.polygon(view, (255, 250, 230), pts)
    pygame.draw.polygon(view, (30, 20, 10), pts, 2)
    surf.blit(view, (x0, y0))
    pygame.draw.rect(surf, (16, 12, 10), (x0 - 4, y0 - 4, MINI + 8, MINI + 8), 3, border_radius=4)
    pygame.draw.rect(surf, GOLD_DARK, (x0 - 2, y0 - 2, MINI + 4, MINI + 4), 2, border_radius=3)
    text(surf, "N", font(16, bold=True), GOLD, (x0 + MINI // 2, y0 + 2), anchor="midtop", shadow=(0, 0, 0))


def draw_objectives(game, surf) -> None:
    st = game.state
    qs = active_quests(st)
    if not qs:
        return
    y = 16
    x = 18
    room = surf.get_width() // 2 - COMPASS_W // 2 - x - 30        # as wide as fits beside the compass
    lines = []
    for i, qid in enumerate(qs[:3]):
        q = QUESTS[qid]
        lines.append((q["title"], GOLD if i == 0 else (214, 190, 130), 19 if i == 0 else 16))
        size = 17 if i == 0 else 15
        for line in wrap(objective(st, qid), font(size, bold=True), room):
            lines.append(("  " + line, CREAM if i == 0 else (210, 200, 180), size))
    w = max(font(s, bold=True).size(t)[0] for t, _, s in lines) + 26
    h = sum(font(s).get_linesize() for _, _, s in lines) + 16
    bg = pygame.Surface((w, h), pygame.SRCALPHA)
    bg.fill((16, 12, 10, 140))
    surf.blit(bg, (x - 8, y - 6))
    pygame.draw.line(surf, GOLD_DARK, (x - 8, y - 6), (x - 8, y - 6 + h), 3)
    for t, c, s in lines:
        r = text(surf, t, font(s, bold=(c == GOLD or s == 16)), c, (x, y), shadow=(0, 0, 0))
        y = r.bottom + 1


def _draw_eye(surf, cx: int, cy: int, frac: float, color) -> None:
    """An eye that fills as somebody becomes sure of what they see."""
    w, h = 74, 34
    lids = [(cx - w / 2 + w * i / 16, cy - h / 2 * math.sin(math.pi * i / 16)) for i in range(17)]
    lids += [(cx + w / 2 - w * i / 16, cy + h / 2 * math.sin(math.pi * i / 16)) for i in range(17)]
    pygame.draw.polygon(surf, (16, 12, 10), lids)
    old = surf.get_clip()
    surf.set_clip(pygame.Rect(cx - w // 2, cy + h // 2 - int(h * frac), w, int(h * frac) + 1))
    pygame.draw.polygon(surf, color, lids)
    surf.set_clip(old)
    pygame.draw.polygon(surf, CREAM, lids, 2)
    pygame.draw.ellipse(surf, (16, 12, 10), (cx - 5, cy - 14, 10, 28))
    pygame.draw.ellipse(surf, CREAM, (cx - 5, cy - 14, 10, 28), 1)


_EDGE: dict = {}


def _edge(size) -> pygame.Surface:
    """A picture that is orange all round its rim and clear in the middle."""
    if size not in _EDGE:
        _EDGE.clear()
        w, h = size
        x = np.minimum(np.arange(w), np.arange(w)[::-1])[:, None] / (h * 0.17)
        y = np.minimum(np.arange(h), np.arange(h)[::-1])[None, :] / (h * 0.17)
        k = np.clip(1.0 - np.minimum(x, y), 0.0, 1.0) ** 1.6
        s = pygame.Surface(size, pygame.SRCALPHA)
        s.fill((255, 104, 24, 0))
        pygame.surfarray.pixels_alpha(s)[:] = (k * 215).astype(np.uint8)
        _EDGE[size] = s
    return _EDGE[size]


def draw_danger(game, surf, way) -> None:
    """The ground one stands on will burn: the rim of the picture glows, and an arrow shows the way out."""
    W, H = surf.get_size()
    beat = 0.5 + 0.5 * math.sin(game.time * 14.0)
    edge = _edge((W, H))
    edge.set_alpha(int(190 + 65 * beat))
    surf.blit(edge, (0, 0))
    a = _angle_diff(math.atan2(way[1], way[0]), game.player.yaw)              # 0: straight ahead, up on the picture
    k = H / 720.0
    cx, cy = W / 2 + math.sin(a) * 120 * k, H / 2 - math.cos(a) * 120 * k
    r = (34 + 6 * beat) * k
    ux, uy = math.sin(a), -math.cos(a)
    points = [(ux * r, uy * r), (-ux * r * 0.55 - uy * r * 0.8, -uy * r * 0.55 + ux * r * 0.8), (-ux * r * 0.2, -uy * r * 0.2),
              (-ux * r * 0.55 + uy * r * 0.8, -uy * r * 0.55 - ux * r * 0.8)]
    points = [(cx + x, cy + y) for x, y in points]
    pygame.draw.polygon(surf, (255, 214, 120), points)
    pygame.draw.polygon(surf, (60, 16, 4), points, max(1, int(3 * k)))


def draw_thought(surf, said, y: int) -> None:
    """Something to read, at the bottom of the picture."""
    words, k = said
    img = rich(words, 23, (238, 226, 204))
    plate = pygame.Surface((img.get_width() + 44, img.get_height() + 16), pygame.SRCALPHA)
    plate.fill((14, 10, 8, 150))
    plate.blit(img, (22, 8))
    plate.set_alpha(int(255 * k))
    surf.blit(plate, plate.get_rect(midbottom=(surf.get_width() // 2, y)))


def draw_lesson(surf, said, y: int) -> None:
    """The next move worth knowing, with its keys drawn as keys."""
    words, k = said
    f, fk = font(21), font(18, bold=True)
    parts = [(p, i % 2 == 1) for i, p in enumerate(re.split(r"\[(.+?)\]", words)) if p]
    wide = [(fk if key else f).size(p)[0] + (18 if key else 0) for p, key in parts]
    plate = pygame.Surface((sum(wide) + 44, 42), pygame.SRCALPHA)
    plate.fill((14, 10, 8, 170))
    x = 22
    for (p, key), w in zip(parts, wide):
        if key:
            box = pygame.Rect(x, 8, w, 26)
            pygame.draw.rect(plate, (236, 222, 190), box, border_radius=5)
            pygame.draw.rect(plate, GOLD_DARK, box, 2, border_radius=5)
        img = rendered(fk if key else f, p, (52, 30, 16) if key else (238, 226, 204))
        plate.blit(img, img.get_rect(center=(x + w // 2, 21)))
        x += w
    plate.set_alpha(int(255 * k))
    surf.blit(plate, plate.get_rect(midbottom=(surf.get_width() // 2, y)))


def draw_tale(game, surf) -> None:
    """What the chapter of a tale has to show: how the fire spreads, whether one is seen ..."""
    W, H = surf.get_size()
    y = H - 70
    said = game.tale.chapter.thought()
    if said is not None:
        draw_thought(surf, said, H - 128)
    for what, frac, color, words in game.tale.chapter.bars():
        if what == "eye":
            _draw_eye(surf, W // 2, int(H * 0.27), frac, color)
            text(surf, words, font(18, bold=True), color, (W // 2, int(H * 0.27) + 22), anchor="midtop", shadow=(0, 0, 0))
            continue
        text(surf, what, font(22, bold=True), (240, 200, 160), (W // 2, y - 6), anchor="midbottom", shadow=(0, 0, 0))
        _bar(surf, W // 2 - 260, y, 520, 14, frac, color)
        text(surf, words, font(16, bold=True), CREAM, (W // 2, y + 22), anchor="midtop", shadow=(0, 0, 0))
        y -= 76
    if said is None and (lesson := game.lessons.said()) is not None:
        draw_lesson(surf, lesson, min(H - 114, y + 32))


def prompt_words(target) -> tuple:
    prompt = getattr(target, "prompt", None) or f"Talk to {target.name}"
    return f"[E]  {prompt}", getattr(target, "title", "")


def prompt_rect(game, surf, target) -> pygame.Rect:
    """The dark plate behind what E would do; low enough not to hide a face."""
    W, H = surf.get_size()
    said, sub = prompt_words(target)
    w, h = font(24, bold=True).size(said)
    if sub:
        w2, h2 = font(18).size(sub)
        w, h = max(w, w2), h + 2 + h2
    return pygame.Rect(W // 2 - w // 2 - 14, int(H * 0.69), w + 28, h + 12)


def draw_hud(game, surf) -> None:
    W, H = surf.get_size()
    p = game.player
    st = game.state
    s = game.settings
    hush = game.tale.chapter.hush if game.tale is not None else 0.0
    bare = surf.copy() if hush > 0 else None                  # the picture without any of this
    way = game.tale.chapter.danger() if game.tale is not None else None
    if way is not None:                                      # below everything else
        draw_danger(game, surf, way)
    # crosshair
    pygame.draw.circle(surf, (0, 0, 0), (W // 2, H // 2), 4, 1)
    pygame.draw.circle(surf, (255, 255, 255), (W // 2, H // 2), 3, 1)
    draw_compass(game, surf)
    if s.show_minimap:
        draw_minimap(game, surf)
    draw_objectives(game, surf)
    # vitals
    _bar(surf, 26, H - 58, 280, 18, p.health / p.max_health, (184, 34, 34), "Health",
         f"{int(math.ceil(p.health))}/{int(p.max_health)}")
    _bar(surf, 26, H - 31, 280, 11, p.stamina / 100.0, (220, 184, 56) if not p.exhausted else (150, 110, 60))
    surf.blit(coin_icon(22), (26, H - 92))
    text(surf, str(st.gold), font(22, bold=True), (255, 220, 110), (54, H - 81), anchor="midleft",
         shadow=(0, 0, 0))
    quick = [i for i in ("tonic", "bread", "ale") if st.count(i)]
    if quick:
        txt = "  ".join(f"{st.count(i)} {i}" for i in quick)
        text(surf, f"[Q] use  ({txt})", font(15), (220, 206, 180), (110, H - 81), anchor="midleft",
             shadow=(0, 0, 0))
    draw_calls(game, surf)
    game.draw_barks()
    # interaction prompt
    target = game.interact_target()
    if target is not None and p.alive:
        plate = prompt_rect(game, surf, target)
        bg = pygame.Surface(plate.size, pygame.SRCALPHA)
        pygame.draw.rect(bg, (16, 12, 10, 185), bg.get_rect(), border_radius=6)
        surf.blit(bg, plate)
        said, sub = prompt_words(target)
        r = text(surf, said, font(24, bold=True), CREAM, (W // 2, plate.y + 6), anchor="midtop", shadow=(0, 0, 0))
        if sub:
            text(surf, sub, font(18), (220, 200, 160), (W // 2, r.bottom + 2), anchor="midtop", shadow=(0, 0, 0))
    # move callouts
    for i, (msg, life) in enumerate(reversed(game.callouts)):
        a = max(0, min(255, int(255 * life)))
        img = font(22, bold=True).render(msg, True, (255, 236, 170))
        img.set_alpha(a)
        surf.blit(img, (W // 2 - img.get_width() // 2, int(H * 0.61) - i * 26))
    # trial timer / boss bar hooks
    trial = getattr(game, "trial", None)
    if trial is not None and trial.active:
        trial.draw_hud(surf)
    boss = getattr(game, "dragon", None)
    if boss is not None and boss.show_bar:
        bw = 640
        bx = W // 2 - bw // 2
        text(surf, boss.title, font(24, bold=True), (240, 200, 160), (W // 2, H - 76), anchor="midbottom",
             shadow=(0, 0, 0))
        _bar(surf, bx, H - 70, bw, 16, boss.hp / boss.max_hp, (170, 40, 30) if not boss.enraged else (230, 90, 20))
        for at in getattr(boss, "notches", ()):              # where she will fall
            x = bx + int(bw * at)
            pygame.draw.line(surf, (24, 14, 10), (x, H - 70), (x, H - 55), 4)
            pygame.draw.line(surf, (236, 200, 120), (x, H - 70), (x, H - 55), 2)
        if boss.state_label:
            text(surf, boss.state_label, font(17, bold=True), CREAM, (W // 2, H - 44), anchor="midtop",
                 shadow=(0, 0, 0))
    if bare is not None:
        bare.set_alpha(int(255 * hush))
        surf.blit(bare, (0, 0))
        game.draw_barks()
    if game.tale is not None:
        draw_tale(game, surf)
    elif (said := game.lessons.said()) is not None:
        draw_lesson(surf, said, H - 114)
    # toasts
    y = 94 if trial is None or not trial.active else 168      # below what the compass has to say
    for msg, life, color in game.toasts.shown:
        a = int(255 * max(0.0, min(1.0, life * 1.5)))
        f = font(22, bold=True)
        img = f.render(msg, True, color)
        sh = f.render(msg, True, (0, 0, 0))
        img.set_alpha(a)
        sh.set_alpha(int(a * 0.7))
        surf.blit(sh, (W // 2 - img.get_width() // 2 + 2, y + 2))
        surf.blit(img, (W // 2 - img.get_width() // 2, y))
        y += 30
    if game.tale is not None and game.tale.blink > 0:              # a moment of darkness
        ov = pygame.Surface((W, H), pygame.SRCALPHA)
        ov.fill((0, 0, 0, int(255 * min(1.0, game.tale.blink / 0.45))))
        surf.blit(ov, (0, 0))
    if p.hurt_flash > 0:
        ov = pygame.Surface((W, H), pygame.SRCALPHA)
        ov.fill((170, 0, 0, int(110 * min(1.0, p.hurt_flash))))
        surf.blit(ov, (0, 0))
    if s.show_fps or game.show_fps:
        text(surf, f"{game.fps:5.1f} fps  {p.speed:4.1f} m/s  {p.state}", font(15), (255, 255, 255),
             (W - 14, H - 12), anchor="bottomright", shadow=(0, 0, 0))
