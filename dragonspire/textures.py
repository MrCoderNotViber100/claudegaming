"""Procedural texture atlas and sky panorama, generated with numpy.

Every texture is an array indexed ``[u, v, rgb]`` (u = horizontal, v = vertical,
v = 0 at the top), matching ``pygame.surfarray`` ordering.  Nothing is loaded from
disk: each material has a small recipe built from tileable value noise, bricks,
voronoi cells and simple shapes.
"""

from __future__ import annotations

import math

import numpy as np

from .light import DAY, Light
from .materials import M

# Fraction of the sky image height that lies above the horizon (row of 0 degrees).
SKY_HORIZON_FRAC = 0.78
SKY_ELEV_TOP = math.pi / 2          # elevation of sky row 0
SKY_ELEV_BOTTOM = -math.radians(25)  # elevation of the last sky row


# ----------------------------------------------------------------------------
# noise and shape helpers
# ----------------------------------------------------------------------------

def _grid(s: int):
    u = np.arange(s, dtype=np.float32)[:, None] + 0.5
    v = np.arange(s, dtype=np.float32)[None, :] + 0.5
    return np.broadcast_to(u, (s, s)), np.broadcast_to(v, (s, s))


def _vnoise(s: int, cu: int, cv: int, rng) -> np.ndarray:
    """Tileable smooth value noise in [0, 1] with cu x cv lattice cells."""
    cu, cv = max(1, min(cu, s)), max(1, min(cv, s))
    g = rng.random((cu, cv)).astype(np.float32)
    tu = (np.arange(s) + 0.5) * cu / s
    tv = (np.arange(s) + 0.5) * cv / s
    iu = np.floor(tu).astype(int)
    iv = np.floor(tv).astype(int)
    fu = (tu - iu).astype(np.float32)
    fv = (tv - iv).astype(np.float32)
    iu1, iv1 = (iu + 1) % cu, (iv + 1) % cv
    iu, iv = iu % cu, iv % cv
    fu = fu * fu * (3 - 2 * fu)
    fv = fv * fv * (3 - 2 * fv)
    a = g[np.ix_(iu, iv)]
    b = g[np.ix_(iu1, iv)]
    c = g[np.ix_(iu, iv1)]
    d = g[np.ix_(iu1, iv1)]
    fu = fu[:, None]
    fv = fv[None, :]
    return (a * (1 - fu) + b * fu) * (1 - fv) + (c * (1 - fu) + d * fu) * fv


def _fbm(s: int, cu: int, cv: int, octaves: int, rng, gain: float = 0.5) -> np.ndarray:
    out = np.zeros((s, s), np.float32)
    amp, tot = 1.0, 0.0
    for _ in range(octaves):
        out += amp * _vnoise(s, cu, cv, rng)
        tot += amp
        amp *= gain
        cu *= 2
        cv *= 2
    return out / tot


def _mix(n, c0, c1) -> np.ndarray:
    n = np.clip(n, 0.0, 1.0)[..., None]
    return np.asarray(c0, np.float32) * (1 - n) + np.asarray(c1, np.float32) * n


def _voronoi(s: int, n: int, rng):
    pts = rng.random((n, 2)).astype(np.float32) * s
    u, v = _grid(s)
    du = np.abs(u[..., None] - pts[:, 0])
    du = np.minimum(du, s - du)
    dv = np.abs(v[..., None] - pts[:, 1])
    dv = np.minimum(dv, s - dv)
    d = np.sqrt(du * du + dv * dv)
    part = np.partition(d, 1, axis=2)
    idx = np.argmin(d, axis=2)
    return idx, part[..., 0], part[..., 1]


def _bricks(s, rows, cols, base, var, mortar, rng, mortar_px=2, stagger=True,
            grime=0.18):
    u, v = _grid(s)
    bh = s / rows
    bw = s / cols
    row = np.floor(v / bh).astype(int)
    off = np.where(row % 2 == 1, bw / 2, 0.0) if stagger else 0.0
    uu = (u + off) % s
    col = np.floor(uu / bw).astype(int)
    ids = row * (cols + 2) + col
    colors = np.asarray(base, np.float32) + rng.normal(0, var, (rows * (cols + 2) + cols + 4, 1)) \
        + rng.normal(0, var * 0.3, (rows * (cols + 2) + cols + 4, 3))
    img = colors[ids]
    lu = uu % bw
    lv = v % bh
    # bevel: light top-left edge, dark bottom-right edge
    edge_hi = (lv < mortar_px + 1.5) | (lu < mortar_px + 1.5)
    edge_lo = (lv > bh - 1.5) | (lu > bw - 1.5)
    img = img * np.where(edge_hi, 1.12, 1.0)[..., None]
    img = img * np.where(edge_lo, 0.82, 1.0)[..., None]
    n = _fbm(s, 8, 8, 3, rng)
    img = img * (1 - grime + grime * 2 * n)[..., None]
    m = (lu < mortar_px) | (lv < mortar_px)
    img[m] = np.asarray(mortar, np.float32) * (0.9 + 0.2 * n[m])[..., None]
    return img


def _speckle(img, rng, prob, factor):
    m = rng.random(img.shape[:2]) < prob
    img[m] *= factor
    return img


def _rect(img, u0, v0, u1, v1, color):
    img[int(u0):int(u1), int(v0):int(v1)] = color
    return img


def _wood_grain(s, rng, base, dark, cu=2, cv=24):
    n = _fbm(s, cu, cv, 3, rng)
    rings = 0.5 + 0.5 * np.sin(n * 28.0)
    return _mix(rings * 0.6 + n * 0.4, dark, base)


# ----------------------------------------------------------------------------
# material recipes  (each returns float32 (s, s, 3))
# ----------------------------------------------------------------------------

def _grass(s, rng):
    n = _fbm(s, 4, 4, 4, rng)
    img = _mix(n, (50, 98, 36), (98, 148, 56))
    blades = rng.random((s, s))
    img[blades > 0.92] *= 1.28
    img[blades < 0.07] *= 0.72
    flowers = rng.random((s, s)) > 0.996
    img[flowers] = (230, 220, 120)
    return img


def _dirt(s, rng):
    n = _fbm(s, 4, 4, 4, rng)
    img = _mix(n, (96, 72, 48), (140, 110, 76))
    pebbles = rng.random((s, s)) > 0.975
    img[pebbles] = (150, 142, 130)
    return _speckle(img, rng, 0.06, 0.8)


def _cobble(s, rng):
    idx, d1, d2 = _voronoi(s, 18, rng)
    tone = rng.normal(0, 14, (18, 1)).astype(np.float32) + rng.normal(0, 5, (18, 3))
    base = np.asarray((122, 116, 108), np.float32) + tone[idx]
    edge = np.clip((d2 - d1) / 7.0, 0.55, 1.0)
    img = base * edge[..., None]
    n = _fbm(s, 8, 8, 3, rng)
    img *= (0.85 + 0.3 * n)[..., None]
    gap = (d2 - d1) < 1.8
    img[gap] = (52, 48, 44)
    return img


def _stone_brick(s, rng):
    return _bricks(s, 4, 2, (130, 126, 120), 10, (80, 76, 70), rng)


def _timber_base(s, rng):
    u, v = _grid(s)
    n = _fbm(s, 8, 8, 3, rng)
    img = _mix(n, (206, 192, 162), (232, 222, 196))
    img = _speckle(img, rng, 0.04, 0.93)
    grain = _wood_grain(s, rng, (92, 62, 38), (58, 38, 24), cu=2, cv=16)
    beam = (u < 5) | (v < 5) | (v > s - 5) | ((v > 30) & (v < 35))
    img[beam] = grain[beam]
    return img, grain, u, v


def _timber(s, rng):
    img, grain, u, v = _timber_base(s, rng)
    # diagonal brace in the lower panel
    brace = (v > 34) & (np.abs((u - 5) - (s - 5 - v) * (s - 10) / (s - 39)) < 3.2)
    img[brace] = grain[brace]
    return img


def _lattice_window(u, v):
    """(the window in a timber wall's upper panel, the lattice across it)"""
    return ((u > 17) & (u < 47) & (v > 9) & (v < 28),
            (np.abs(((u + v) % 7) - 3.5) < 0.6) | (np.abs(((u - v) % 7) - 3.5) < 0.6))


def _timber_window(s, rng):
    img, grain, u, v = _timber_base(s, rng)
    win, lattice = _lattice_window(u, v)
    frame = (u > 14) & (u < 50) & (v > 6) & (v < 31) & ~win
    img[frame] = grain[frame] * 1.1
    glass = _mix(_fbm(s, 4, 4, 2, rng), (36, 46, 60), (70, 92, 112))
    img[win] = glass[win]
    img[win & lattice] = (40, 34, 30)
    # warm glow in some panes
    glow = win & (v > 18) & (u > 22) & (u < 42) & ~lattice
    img[glow] = img[glow] * 0.5 + np.asarray((230, 170, 80), np.float32) * 0.5
    # flower box
    box = (u > 15) & (u < 49) & (v >= 31) & (v < 34)
    img[box] = (96, 60, 34)
    flowers = (u > 16) & (u < 48) & (v > 27) & (v < 31) & (rng.random((s, s)) > 0.45)
    img[flowers] = np.where(rng.random((s, s, 1)) > 0.5, (200, 50, 60), (230, 200, 70))[flowers]
    # brace in the lower panel
    brace = (v > 34) & (np.abs((u - 5) - (s - 5 - v) * (s - 10) / (s - 39)) < 3.2)
    img[brace] = grain[brace]
    return img


def _timber_door(s, rng):
    u, v = _grid(s)
    n = _fbm(s, 8, 8, 3, rng)
    img = _mix(n, (206, 192, 162), (232, 222, 196))
    grain = _wood_grain(s, rng, (92, 62, 38), (58, 38, 24), cu=2, cv=16)
    beam = (u < 5) | (v < 4) | ((v > 18) & (v < 22))
    img[beam] = grain[beam]
    # arched door, bottom 2/3 of the 3 m texture
    cx, top, r = 32.0, 34.0, 15.0
    door = (np.abs(u - cx) < r) & (v > top) | (((u - cx) ** 2 + (v - top) ** 2) < r * r)
    door &= v > 22
    frame = (np.abs(u - cx) < r + 3) & (v > top) | (((u - cx) ** 2 + (v - top) ** 2) < (r + 3) ** 2)
    frame &= (v > 21) & ~door
    planks = _mix(_fbm(s, 2, 20, 3, rng), (88, 56, 32), (128, 86, 50))
    seams = (np.abs(((u - cx + r) % 7.5)) < 1.0)
    img[frame] = (70, 66, 62)
    img[door] = planks[door]
    img[door & seams] *= 0.6
    hinge = door & ((np.abs(v - 40) < 1.6) | (np.abs(v - 56) < 1.6)) & (u < cx + 4)
    img[hinge] = (40, 40, 44)
    ring = door & (np.abs(np.hypot(u - (cx + 8), v - 47) - 2.4) < 0.9)
    img[ring] = (150, 140, 90)
    return img


def _roof_red(s, rng):
    u, v = _grid(s)
    th, tw = 8.0, 8.0
    row = np.floor(v / th).astype(int)
    off = np.where(row % 2 == 1, tw / 2, 0.0)
    uu = (u + off) % s
    col = np.floor(uu / tw).astype(int)
    ids = (row * 9 + col) % 97
    tone = rng.normal(0, 12, (97, 1)).astype(np.float32) + rng.normal(0, 4, (97, 3))
    base = np.asarray((168, 70, 44), np.float32) + tone[ids]
    lv = (v % th) / th
    lu = (uu % tw) / tw - 0.5
    curve = 1.0 - 0.75 * lu * lu
    shade = 0.72 + 0.4 * lv * curve
    img = base * shade[..., None]
    gap = (lv > 0.9) | (np.abs(lu) > 0.46)
    img[gap] *= 0.55
    moss = _fbm(s, 4, 4, 3, rng) > 0.68
    img[moss] = img[moss] * 0.5 + np.asarray((80, 96, 50), np.float32) * 0.5
    return img


def _thatch(s, rng):
    n = _fbm(s, 24, 3, 3, rng)
    img = _mix(n, (140, 110, 56), (214, 184, 106))
    streak = _fbm(s, 32, 2, 2, rng) > 0.62
    img[streak] *= 0.78
    return _speckle(img, rng, 0.05, 1.12)


def _planks(s, rng):
    u, v = _grid(s)
    ph = s / 5
    row = np.floor(v / ph).astype(int)
    tone = rng.normal(0, 12, (6, 1)).astype(np.float32)
    grain = _wood_grain(s, rng, (150, 106, 64), (104, 70, 42), cu=2, cv=20)
    grain = np.transpose(grain, (1, 0, 2)) if False else grain
    img = grain + tone[row]
    gap = (v % ph) < 1.3
    img[gap] = (52, 36, 24)
    nails = ((np.abs(u - 4) < 1.0) | (np.abs(u - 60) < 1.0)) & (np.abs((v % ph) - ph / 2) < 1.0)
    img[nails] = (60, 60, 64)
    return img


def _rock(s, rng):
    n = _fbm(s, 4, 4, 5, rng)
    ridged = 1 - np.abs(2 * _fbm(s, 3, 6, 4, rng) - 1)
    img = _mix(n, (88, 82, 76), (146, 138, 126))
    img *= (0.8 + 0.25 * ridged)[..., None]
    crack = ridged > 0.93
    img[crack] *= 0.55
    u, v = _grid(s)
    strata = (np.sin(v * 0.45 + n * 5) > 0.92)
    img[strata] *= 0.82
    return img


def _snow(s, rng):
    n = _fbm(s, 4, 4, 4, rng)
    img = _mix(n, (205, 214, 228), (246, 248, 252))
    return _speckle(img, rng, 0.03, 1.04)


def _water(s, rng):
    u, v = _grid(s)
    n = _fbm(s, 4, 4, 4, rng)
    img = _mix(n, (30, 74, 120), (54, 112, 160))
    wave = np.sin(u * 0.35 + n * 7.0) * np.sin(v * 0.21 + n * 5.0)
    img[wave > 0.72] = img[wave > 0.72] * 0.4 + np.asarray((170, 210, 235), np.float32) * 0.6
    return img


def _lava(s, rng):
    r = 1 - np.abs(2 * _fbm(s, 4, 4, 5, rng) - 1)
    img = _mix(np.clip((r - 0.55) / 0.45, 0, 1), (70, 16, 8), (236, 96, 20))
    hot = r > 0.9
    img[hot] = (255, 222, 110)
    return img


def _cloth(color):
    def make(s, rng):
        u, v = _grid(s)
        stripe = (np.floor(u / 16).astype(int) % 2) == 0
        cream = np.asarray((228, 216, 186), np.float32)
        col = np.asarray(color, np.float32)
        img = np.where(stripe[..., None], col, cream)
        fold = 0.82 + 0.18 * np.sin(u * 2 * math.pi / 16 + 1.0)
        weave = 0.94 + 0.06 * ((u.astype(int) + v.astype(int)) % 2)
        img = img * (fold * weave)[..., None]
        hem = v > s - 6
        img[hem] *= 0.75
        return img * (0.9 + 0.2 * _fbm(s, 4, 4, 2, rng))[..., None]
    return make


def _crate(s, rng):
    u, v = _grid(s)
    img = _wood_grain(s, rng, (168, 124, 74), (120, 84, 48), cu=2, cv=18)
    border = (u < 6) | (u > s - 6) | (v < 6) | (v > s - 6)
    diag = np.abs(u - v) < 3.5
    dark = _wood_grain(s, rng, (130, 92, 54), (92, 62, 36), cu=18, cv=2)
    img[border | diag] = dark[border | diag]
    edge = (u < 1.5) | (u > s - 1.5) | (v < 1.5) | (v > s - 1.5)
    img[edge] = (50, 36, 24)
    nails = ((np.abs(u - 3) < 1) | (np.abs(u - s + 3) < 1)) & ((np.abs(v - 3) < 1) | (np.abs(v - s + 3) < 1))
    img[nails] = (70, 70, 74)
    return img


def _hay(s, rng):
    n = _fbm(s, 20, 4, 3, rng)
    img = _mix(n, (170, 136, 60), (226, 196, 108))
    u, v = _grid(s)
    tie = (np.abs(v - 20) < 1.5) | (np.abs(v - 44) < 1.5)
    img[tie] = (110, 80, 40)
    return _speckle(img, rng, 0.08, 0.8)


def _mossy_stone(s, rng):
    img = _bricks(s, 4, 2, (116, 118, 110), 10, (74, 76, 66), rng)
    moss = _fbm(s, 4, 4, 4, rng)
    m = moss > 0.52
    k = np.clip((moss - 0.52) * 5, 0, 1)[..., None]
    green = np.asarray((70, 104, 48), np.float32) * (0.8 + 0.4 * rng.random((s, s, 1)))
    img = np.where(m[..., None], img * (1 - k) + green * k, img)
    return img


def _dark_stone(s, rng):
    img = _bricks(s, 3, 2, (62, 56, 60), 8, (30, 24, 26), rng, mortar_px=2)
    crack = (1 - np.abs(2 * _fbm(s, 4, 4, 4, rng) - 1)) > 0.95
    img[crack] = (150, 50, 20)
    return img


def _sand(s, rng):
    n = _fbm(s, 6, 6, 4, rng)
    img = _mix(n, (186, 164, 118), (218, 198, 150))
    return _speckle(img, rng, 0.1, 0.9)


def _wheat(s, rng):
    n = _fbm(s, 32, 3, 3, rng)
    img = _mix(n, (150, 120, 44), (226, 196, 92))
    stalk = _fbm(s, 48, 2, 2, rng) > 0.6
    img[stalk] = img[stalk] * 1.12
    green = rng.random((s, s)) > 0.97
    img[green] = (120, 140, 60)
    return img


def _chapel_stone(s, rng):
    return _bricks(s, 6, 3, (198, 186, 158), 8, (150, 140, 120), rng, mortar_px=1, grime=0.12)


def _gothic_window(u, v, s):
    cx, top, r = 32.0, 22.0, 13.0
    inside_rect = (np.abs(u - cx) < r) & (v > top) & (v < s - 6)
    # pointed arch from two offset circles
    arch = (v <= top) & (v > top - 2 * r) & \
        (((u - (cx - r * 0.45)) ** 2 + (v - top) ** 2) < (r * 1.45) ** 2) & \
        (((u - (cx + r * 0.45)) ** 2 + (v - top) ** 2) < (r * 1.45) ** 2) & (np.abs(u - cx) < r)
    return inside_rect | arch


def _stained_glass(s, rng):
    u, v = _grid(s)
    img = _bricks(s, 12, 3, (196, 184, 156), 7, (148, 138, 118), rng, mortar_px=1, grime=0.1)
    win = _gothic_window(u, v, s)
    frame = np.zeros_like(win)
    for du in (-2, -1, 1, 2):
        frame |= np.roll(win, du, axis=0)
    for dv in (-2, -1, 1, 2):
        frame |= np.roll(win, dv, axis=1)
    frame &= ~win
    idx, d1, d2 = _voronoi(s, 22, rng)
    palette = np.asarray([(180, 30, 40), (40, 70, 170), (220, 170, 40), (40, 130, 70),
                          (150, 60, 150), (230, 220, 190)], np.float32)
    glass = palette[idx % len(palette)] * (0.85 + 0.3 * _fbm(s, 4, 4, 2, rng))[..., None]
    lead = (d2 - d1) < 1.3
    img[frame] = (110, 104, 92)
    img[win] = glass[win]
    img[win & lead] = (30, 28, 26)
    return img


def _hedge(s, rng):
    n = _fbm(s, 6, 6, 4, rng)
    img = _mix(n, (28, 66, 26), (66, 118, 46))
    leaves = rng.random((s, s))
    img[leaves > 0.9] *= 1.3
    img[leaves < 0.12] *= 0.6
    return img


def _roof_slate(s, rng):
    u, v = _grid(s)
    th, tw = 8.0, 10.67
    row = np.floor(v / th).astype(int)
    off = np.where(row % 2 == 1, tw / 2, 0.0)
    uu = (u + off) % s
    col = np.floor(uu / tw).astype(int)
    ids = (row * 7 + col) % 89
    tone = rng.normal(0, 9, (89, 1)).astype(np.float32)
    img = np.asarray((78, 86, 102), np.float32) + tone[ids]
    lv = (v % th) / th
    img *= (0.78 + 0.32 * lv)[..., None]
    gap = (lv > 0.88) | ((uu % tw) < 1.0)
    img[gap] *= 0.5
    return img


def _iron_bars(s, rng):
    u, v = _grid(s)
    img = np.zeros((s, s, 3), np.float32) + _mix(_fbm(s, 4, 4, 2, rng), (16, 14, 14), (34, 30, 28))
    bar_v = (u % 11) < 4
    bar_h = (np.abs(v - 18) < 2.2) | (np.abs(v - 46) < 2.2)
    iron = _mix(_fbm(s, 8, 8, 2, rng), (70, 70, 76), (112, 112, 118))
    hi = (u % 11) < 1.2
    m = bar_v | bar_h
    img[m] = iron[m]
    img[bar_v & hi] *= 1.3
    rivet = bar_v & bar_h & ((u % 11) > 1) & ((u % 11) < 3)
    img[rivet] = (150, 150, 156)
    return img


def _scorched(s, rng):
    n = _fbm(s, 5, 5, 4, rng)
    img = _mix(n, (28, 24, 22), (70, 62, 56))
    embers = rng.random((s, s)) > 0.985
    img[embers] = (220, 90, 30)
    return img


def _gold(s, rng):
    idx, d1, d2 = _voronoi(s, 26, rng)
    shade = np.clip(1.0 - d1 / 7.0, 0.3, 1.0)
    img = np.asarray((214, 168, 52), np.float32) * (0.6 + 0.6 * shade)[..., None]
    img[d1 < 1.2] = (255, 244, 180)
    return img


def _marble(s, rng):
    u, v = _grid(s)
    n = _fbm(s, 4, 4, 5, rng)
    veins = np.abs(np.sin((u + v * 0.6) / 7.0 + n * 9.0))
    img = _mix(n, (208, 204, 196), (236, 234, 228))
    img[veins < 0.08] *= 0.72
    return img


def _arrow_slit(u, v):
    return ((np.abs(u - 32) < 2.5) & (v > 10) & (v < 54)) | ((np.abs(v - 30) < 2.0) & (np.abs(u - 32) < 9))


def _castle_window(s, rng):
    u, v = _grid(s)
    img = _bricks(s, 8, 2, (130, 126, 120), 10, (80, 76, 70), rng)
    slit = _arrow_slit(u, v)
    surround = np.zeros_like(slit)
    for d in (-2, 2):
        surround |= np.roll(slit, d, axis=0) | np.roll(slit, d, axis=1)
    surround &= ~slit
    img[surround] = (150, 146, 138)
    img[slit] = (14, 12, 12)
    return img


def _bark(s, rng):
    n = _fbm(s, 16, 2, 4, rng)
    img = _mix(n, (58, 40, 26), (112, 82, 54))
    groove = _fbm(s, 24, 2, 2, rng) > 0.64
    img[groove] *= 0.6
    return img


def _stone_door(s, rng):
    u, v = _grid(s)
    img = _bricks(s, 6, 2, (130, 126, 120), 10, (80, 76, 70), rng)
    cx, top, r = 32.0, 34.0, 19.0
    door = ((np.abs(u - cx) < r) & (v > top)) | (((u - cx) ** 2 + (v - top) ** 2) < r * r)
    arch = ((np.abs(u - cx) < r + 4) & (v > top)) | (((u - cx) ** 2 + (v - top) ** 2) < (r + 4) ** 2)
    arch &= ~door
    img[arch] = _bricks(s, 10, 6, (150, 144, 132), 6, (90, 86, 80), rng)[arch]
    planks = _mix(_fbm(s, 2, 24, 3, rng), (72, 46, 28), (116, 78, 46))
    img[door] = planks[door]
    seam = door & (np.abs(u - cx) < 1.0)
    img[seam] = (30, 22, 16)
    band = door & ((np.abs(v - 32) < 1.8) | (np.abs(v - 46) < 1.8) | (np.abs(v - 58) < 1.8))
    img[band] = (48, 48, 52)
    stud = band & ((u.astype(int) % 5) == 0)
    img[stud] = (140, 140, 140)
    return img


# ---- indoors ---------------------------------------------------------------

def _plaster(s, rng):
    """Whitewashed wall over a wainscot of upright boards (2.8 m tall)."""
    u, v = _grid(s)
    img = _mix(_fbm(s, 8, 8, 3, rng), (198, 184, 156), (226, 214, 188))
    img = _speckle(img, rng, 0.03, 0.93)
    boards = _wood_grain(s, rng, (126, 86, 52), (88, 58, 36), cu=20, cv=2)
    low = v > s * 0.66
    img[low] = boards[low]
    img[low & ((u % 8) < 1.0)] *= 0.55
    img[(v > s * 0.64) & (v < s * 0.69)] = (74, 48, 30)
    img[v > s - 2.5] = (62, 42, 28)
    img[v < 3] = (84, 58, 36)
    return img


def _floorboards(s, rng):
    u, v = _grid(s)
    w = s / 4
    row = np.floor(v / w).astype(int)
    tone = rng.normal(0, 9, (5, 1)).astype(np.float32)
    img = _wood_grain(s, rng, (138, 94, 58), (100, 66, 40), cu=2, cv=22) + tone[row]
    img[(v % w) < 1.0] = (54, 36, 24)
    joint = np.abs(u - (row * 23 + 9) % s) < 0.8
    img[joint] = (60, 40, 26)
    return img


def _ceiling(s, rng):
    u, v = _grid(s)
    img = _wood_grain(s, rng, (128, 92, 60), (94, 64, 42), cu=2, cv=20)
    img[(v % (s / 4)) < 1.2] *= 0.55
    beam = (u < 11)
    dark = _wood_grain(s, rng, (84, 56, 34), (56, 36, 22), cu=20, cv=2)
    img[beam] = dark[beam]
    img[(u >= 11) & (u < 14)] *= 0.6             # shade beside the beam
    return img


def _flagstone(s, rng):
    return _bricks(s, 2, 2, (138, 130, 118), 9, (78, 72, 66), rng, mortar_px=1.5)


def _hearth(s, rng):
    u, v = _grid(s)
    img = _bricks(s, 9, 3, (122, 112, 102), 9, (70, 64, 58), rng)
    img[(v > 26) & (v < 32)] = _wood_grain(s, rng, (104, 70, 42), (70, 46, 28))[(v > 26) & (v < 32)]
    hole = (np.abs(u - 32) < 20) & (v > 36) | (((u - 32) / 20) ** 2 + ((v - 40) / 6) ** 2 < 1)
    img[hole] = (22, 14, 12)
    n = _fbm(s, 10, 6, 3, rng)
    height = np.clip((v - 40) / 22.0, 0, 1)
    flame = hole & (n * 0.9 + height * 0.75 - np.abs(u - 32) / 34.0 > 0.62)
    img[flame] = _mix(np.clip(height * 1.3 - 0.2, 0, 1), (236, 96, 24), (255, 226, 120))[flame]
    logs = hole & (v > 57) & (((u + v * 0.6) % 13) < 9)
    img[logs] = (74, 40, 24)
    return img


def _shelves(s, rng, items):
    u, v = _grid(s)
    wood = _wood_grain(s, rng, (112, 74, 44), (78, 50, 30), cu=2, cv=16)
    img = wood * 0.42
    items(img, u, v)
    frame = (u < 3) | (u > s - 3) | (v < 3) | ((v % 16) < 2.2) | (v > s - 3)
    img[frame] = wood[frame]
    return img


def _bookshelf(s, rng):
    colors = [(128, 40, 36), (44, 66, 110), (56, 96, 54), (150, 110, 48), (92, 58, 100), (110, 82, 60)]

    def books(img, u, v):
        for row in range(4):
            x = 3
            base = (row + 1) * 16
            while x < s - 4:
                w = int(rng.integers(3, 6))
                if rng.random() < 0.88:
                    h = int(rng.integers(9, 13))
                    c = np.asarray(colors[int(rng.integers(len(colors)))], np.float32)
                    _rect(img, x, base - h, min(x + w, s - 3), base, c * rng.uniform(0.8, 1.15))
                    _rect(img, x, base - h, x + 1, base, c * 0.55)
                    _rect(img, x, base - h + 2, min(x + w, s - 3), base - h + 3, (214, 184, 100))
                x += w
    return _shelves(s, rng, books)


def _cupboard(s, rng):
    def jars(img, u, v):
        for row in range(4):
            x = 6
            base = (row + 1) * 16
            while x < s - 9:
                r = int(rng.integers(3, 5))
                c = [(180, 120, 76), (150, 160, 170), (206, 196, 172), (112, 134, 92)][int(rng.integers(4))]
                pot = ((u - x - r) / r) ** 2 + ((v - base + 4.5) / 4.8) ** 2 < 1
                img[pot] = np.asarray(c, np.float32) * 0.95
                img[pot & (u < x + r - 1)] *= 1.12
                x += 2 * r + int(rng.integers(2, 5))
    return _shelves(s, rng, jars)


def _rug(s, rng):
    u, v = _grid(s)
    n = _fbm(s, 24, 24, 2, rng)
    img = _mix(n, (126, 30, 34), (156, 44, 44))
    d = np.abs((u % 32) - 16) + np.abs((v % 32) - 16)
    img[(d > 9) & (d < 12)] = (206, 170, 90)
    img[d < 4] = (52, 66, 110)
    return img * (0.9 + 0.1 * ((v.astype(int) % 2) == 0))[..., None]


def _blanket(s, rng):
    u, v = _grid(s)
    img = _mix(_fbm(s, 6, 6, 3, rng), (72, 92, 140), (96, 116, 164))
    patch = ((np.floor(u / 16) + np.floor(v / 16)) % 2) == 0
    img[patch] = _mix(_fbm(s, 6, 6, 3, rng), (168, 70, 60), (190, 92, 78))[patch]
    img[((u % 16) < 1.2) | ((v % 16) < 1.2)] = (214, 200, 170)
    return img


def _tabletop(s, rng):
    u, v = _grid(s)
    img = _wood_grain(s, rng, (160, 110, 66), (118, 78, 46), cu=2, cv=22)
    img[((v % 16) < 1.0)] *= 0.6
    edge = (u < 2) | (u > s - 2) | (v < 2) | (v > s - 2)
    img[edge] *= 0.6
    plate = np.hypot(u - 20, v - 22)
    img[plate < 8] = (196, 192, 182)
    img[plate < 5.5] = (170, 120, 70)
    mug = np.hypot(u - 46, v - 42)
    img[mug < 5] = (120, 88, 56)
    img[mug < 3.4] = (232, 214, 160)
    return img


def _carved_stone(s, rng):
    u, v = _grid(s)
    img = _bricks(s, 6, 2, (166, 158, 144), 6, (118, 110, 98), rng, grime=0.1)
    img[(v > 50) & (v < 53)] = (196, 186, 166)
    pillar = (u < 6) | (u > s - 6)
    img[pillar] = _mix(_fbm(s, 4, 8, 3, rng), (182, 174, 158), (208, 200, 182))[pillar]
    img[(np.abs(u - 6) < 0.8) | (np.abs(u - s + 6) < 0.8)] = (112, 104, 92)
    return img


def _nest(s, rng):
    """Branches and bones woven every which way."""
    u, v = _grid(s)
    img = _mix(_fbm(s, 6, 6, 3, rng), (40, 30, 22), (70, 52, 36))
    for _ in range(46):
        a = rng.uniform(-0.5, 0.5) + (math.pi / 2 if rng.random() < 0.3 else 0.0)
        cu, cv, w = rng.random() * s, rng.random() * s, rng.uniform(1.0, 2.6)
        du = (u - cu + s / 2) % s - s / 2
        dv = (v - cv + s / 2) % s - s / 2
        along, across = du * math.cos(a) + dv * math.sin(a), dv * math.cos(a) - du * math.sin(a)
        on = (np.abs(across) < w) & (np.abs(along) < rng.uniform(12, 26))
        bone = rng.random() < 0.08
        tone = np.asarray((206, 196, 170) if bone else (122, 90, 58), np.float32) * rng.uniform(0.6, 1.1)
        img[on] = tone * (1.0 - 0.45 * np.clip(across[on] / w, -1, 1))[..., None]
    return img


def _stalks(root, mid, ear, ears_at=22.0):
    """A standing crop from the side: dark at the roots, ears at the top."""
    def make(s, rng):
        u, v = _grid(s)
        k = np.clip(v / s, 0, 1)
        img = _mix(k ** 1.5, mid, root) * (0.72 + 0.5 * _fbm(s, 32, 2, 2, rng))[..., None]
        for _ in range(60):
            cu, top = rng.random() * s, rng.uniform(0, ears_at)
            du = np.abs((u - cu + s / 2) % s - s / 2)
            stem = (du < 0.7) & (v > top)
            img[stem] = _mix(k, mid, root)[stem] * rng.uniform(0.95, 1.3)
            head = (du < 1.7) & (np.abs(v - top - 5) < 5)
            img[head] = np.asarray(ear, np.float32) * rng.uniform(0.8, 1.15)
        return img
    return make


def _field(lo, hi, fleck=None, amount=0.0):
    """A crop from above: ears in rows, with optional flowers."""
    def make(s, rng):
        img = _mix(_fbm(s, 32, 5, 3, rng), lo, hi)
        img[_fbm(s, 48, 4, 2, rng) > 0.62] *= 1.14
        img[rng.random((s, s)) < 0.08] *= 0.7
        if fleck is not None:
            big = np.repeat(np.repeat(rng.random((s // 2, s // 2)), 2, 0), 2, 1) < amount
            img[big] = np.asarray(fleck, np.float32) * (0.8 + 0.4 * rng.random((s, s, 1)))[big]
        return img
    return make


def _cabbage(s, rng):
    """Two plump heads per metre on dark earth."""
    u, v = _grid(s)
    img = _mix(_fbm(s, 8, 8, 3, rng), (70, 50, 32), (104, 78, 50))
    for cu, cv in ((16, 16), (48, 16), (16, 48), (48, 48)):
        cu, cv = cu + rng.uniform(-2, 2), cv + rng.uniform(-2, 2)
        r = np.hypot(u - cu, v - cv)
        a = np.arctan2(v - cv, u - cu)
        edge = 12.5 + 1.6 * np.sin(a * 5 + rng.uniform(0, 6))
        k = np.clip(r / edge, 0, 1)
        head = r < edge
        leaf = _mix(k, (176, 206, 130), (62, 112, 60)) * (0.9 + 0.16 * np.sin(a * 9 + r))[..., None]
        img[head] = leaf[head]
    return img


def _furrow(s, rng):
    u, v = _grid(s)
    ridge = 0.5 + 0.5 * np.cos(u / s * 2 * math.pi * 3)
    img = _mix(0.7 * ridge + 0.3 * _fbm(s, 8, 8, 4, rng), (66, 44, 28), (132, 96, 62))
    return _speckle(img, rng, 0.1, 0.8)


def _stubble(s, rng):
    img = _mix(_fbm(s, 24, 12, 3, rng), (142, 112, 62), (206, 178, 112))
    dots = rng.random((s, s)) < 0.12
    img[dots] = (228, 206, 140)
    img[rng.random((s, s)) < 0.06] = (96, 74, 44)
    return img


def _charred(s, rng):
    """A timber wall after a dragon's visit."""
    img = _timber(s, rng) * 0.3
    soot = _fbm(s, 4, 6, 4, rng)
    return img * (0.5 + 1.1 * soot)[..., None] + np.asarray((12, 10, 9), np.float32)


def _embers(s, rng):
    """... on the morning after."""
    img = _charred(s, rng)
    ember = (1 - np.abs(2 * _fbm(s, 5, 7, 4, rng) - 1)) > 0.965
    img[ember] = (196, 74, 24)
    return img


_RECIPES = {
    M.GRASS: _grass,
    M.DIRT: _dirt,
    M.COBBLE: _cobble,
    M.STONE_BRICK: _stone_brick,
    M.TIMBER: _timber,
    M.TIMBER_WINDOW: _timber_window,
    M.TIMBER_DOOR: _timber_door,
    M.ROOF_RED: _roof_red,
    M.THATCH: _thatch,
    M.PLANKS: _planks,
    M.ROCK: _rock,
    M.SNOW: _snow,
    M.WATER: _water,
    M.LAVA: _lava,
    M.CLOTH_RED: _cloth((176, 40, 44)),
    M.CLOTH_BLUE: _cloth((44, 72, 160)),
    M.CRATE: _crate,
    M.HAY: _hay,
    M.MOSSY_STONE: _mossy_stone,
    M.DARK_STONE: _dark_stone,
    M.SAND: _sand,
    M.WHEAT: _wheat,
    M.CHAPEL_STONE: _chapel_stone,
    M.STAINED_GLASS: _stained_glass,
    M.HEDGE: _hedge,
    M.ROOF_SLATE: _roof_slate,
    M.IRON_BARS: _iron_bars,
    M.SCORCHED: _scorched,
    M.GOLD: _gold,
    M.MARBLE: _marble,
    M.CLOTH_GREEN: _cloth((46, 120, 62)),
    M.CASTLE_WINDOW: _castle_window,
    M.BARK: _bark,
    M.STONE_DOOR: _stone_door,
    M.PLASTER: _plaster,
    M.FLOORBOARDS: _floorboards,
    M.CEILING: _ceiling,
    M.FLAGSTONE: _flagstone,
    M.HEARTH: _hearth,
    M.BOOKSHELF: _bookshelf,
    M.CUPBOARD: _cupboard,
    M.RUG: _rug,
    M.BLANKET: _blanket,
    M.TABLETOP: _tabletop,
    M.CARVED_STONE: _carved_stone,
    M.NEST: _nest,
    M.WHEAT_SIDE: _stalks((112, 84, 34), (206, 170, 78), (236, 206, 112)),
    M.CROP_SIDE: _stalks((40, 66, 26), (104, 142, 58), (150, 176, 86)),
    M.BARLEY: _field((134, 130, 58), (206, 198, 112)),
    M.GREEN_CORN: _field((56, 98, 38), (112, 156, 64)),
    M.FLAX: _field((60, 104, 58), (112, 150, 88), (98, 124, 214), 0.34),
    M.CABBAGE: _cabbage,
    M.FURROW: _furrow,
    M.STUBBLE: _stubble,
    M.CHARRED: _charred,
    M.EMBERS: _embers,
}


def build_textures(size: int = 64) -> np.ndarray:
    """Return the texture atlas, shape (len(M), size, size, 3) uint8 indexed [mat, u, v]."""
    atlas = np.zeros((len(M), size, size, 3), np.uint8)
    for m in M:
        rng = np.random.default_rng(1009 + 31 * int(m))
        img = _RECIPES[m](size, rng)
        atlas[int(m)] = np.clip(img, 0, 255).astype(np.uint8)
    return atlas


def material_colors(atlas: np.ndarray) -> np.ndarray:
    """Average colour of every material (for the minimap), shape (len(M), 3) uint8."""
    return atlas.reshape(atlas.shape[0], -1, 3).mean(axis=1).astype(np.uint8)


# ----------------------------------------------------------------------------
# sky
# ----------------------------------------------------------------------------

def sky_row_elevation(rows: int) -> np.ndarray:
    """Elevation angle (radians) of each sky row."""
    hz = rows * SKY_HORIZON_FRAC
    r = np.arange(rows, dtype=np.float32) + 0.5
    above = SKY_ELEV_TOP * (hz - r) / hz
    below = SKY_ELEV_BOTTOM * (r - hz) / (rows - hz)
    return np.where(r < hz, above, below)


def lamplight(textures: np.ndarray) -> dict:
    """What lit windows look like: material -> (which texels are panes, their colours)."""
    size = textures.shape[1]
    u, v = _grid(size)
    win, lattice = _lattice_window(u, v)
    slit, glass = _arrow_slit(u, v), textures[int(M.STAINED_GLASS)].astype(np.float32)
    candle = 0.78 + 0.22 * np.exp(-(((u - 32) / 11) ** 2 + ((v - 21) / 7) ** 2))[..., None]
    warm = np.asarray((255, 190, 96), np.float32) * candle
    return {M.TIMBER_WINDOW: (win & ~lattice, warm),
            M.CASTLE_WINDOW: (slit, np.broadcast_to(np.asarray((255, 172, 84), np.float32), warm.shape)),
            M.STAINED_GLASS: (_gothic_window(u, v, size) & (glass.max(-1) > 40), np.minimum(255, glass * 1.35))}


def build_sky(width: int = 1024, height: int = 512, haze_only: bool = False, light: Light = DAY) -> np.ndarray:
    """Sky panorama indexed [azimuth column, elevation row, rgb].

    Column c covers azimuth 2*pi*c/width (world yaw), row 0 is the zenith and row
    ``height*SKY_HORIZON_FRAC`` is the horizon.  ``haze_only`` returns the plain
    gradient used as the fog colour (no clouds, sun or mountains).  ``light`` is the hour.
    """
    rng = np.random.default_rng(77)
    elev = sky_row_elevation(height)[None, :]                    # (1, H)
    az = (np.arange(width, dtype=np.float32) + 0.5) / width * 2 * math.pi
    az = az[:, None]                                             # (W, 1)
    t = np.clip(elev / (math.pi / 2), 0, 1) ** 0.55
    zenith = np.asarray(light.zenith, np.float32)
    horizon = np.asarray(light.horizon, np.float32)
    img = horizon * (1 - t[..., None]) + zenith * t[..., None]
    img = np.broadcast_to(img, (width, height, 3)).copy()
    below = (elev < 0)[0]
    img[:, below] = horizon
    if haze_only:
        return np.clip(img, 0, 255).astype(np.uint8)

    if light.stars:
        img += _stars(width, height, light.stars)[..., None]

    # sun (or moon) glow and disc
    sx, sy = math.cos(light.azimuth), math.sin(light.azimuth)
    ce, se = math.cos(light.elevation), math.sin(light.elevation)
    dx = np.cos(az) * np.cos(elev)
    dy = np.sin(az) * np.cos(elev)
    dz = np.sin(elev) * np.ones_like(az)
    dot = dx * sx * ce + dy * sy * ce + dz * se
    glow = np.clip(dot, 0, 1) ** light.spread
    img += glow[..., None] * np.asarray(light.glow, np.float32)
    disc = dot > math.cos(light.disc_size)
    img[disc] = light.disc

    # clouds: tileable along azimuth via value noise on a wide lattice
    cloud_w = width
    n = _cloud_noise(cloud_w, height, rng)
    band = np.clip(elev / 0.2, 0, 1) * np.clip((1.25 - elev) / 0.6, 0, 1)
    cover = np.clip((n - 0.52) / 0.2, 0, 1) * band
    cloud_col = np.asarray(light.cloud, np.float32) * (0.82 + 0.18 * n[..., None])
    cover = cover[..., None] * light.cover
    img = img * (1 - cover) + cloud_col * cover

    # distant mountain silhouettes near the horizon (hazy)
    prof_rng = np.random.default_rng(5)
    prof = np.zeros(width, np.float32)
    for k, amp in ((3, 0.05), (7, 0.03), (17, 0.015), (41, 0.007)):
        phase = prof_rng.random() * 2 * math.pi
        prof += amp * (0.5 + 0.5 * np.sin(np.arange(width) * 2 * math.pi * k / width + phase))
    prof = prof[:, None]
    mount = (elev < prof) & (elev > -0.02)
    mcol = np.asarray(light.hills, np.float32)
    shade = np.clip((prof - elev) / 0.08, 0, 1)
    mixc = horizon * (1 - 0.55 * (1 - shade[..., None] * 0.4)) + mcol * 0.55 * (1 - shade[..., None] * 0.4)
    img = np.where(mount[..., None], mixc, img)
    return np.clip(img, 0, 255).astype(np.uint8)


def _stars(w: int, h: int, strength: float) -> np.ndarray:
    """Some hundred points of light, a few of them bright; as many low in the sky as overhead."""
    rng = np.random.default_rng(1234)
    out = np.zeros((w, h), np.float32)
    n = 900
    elev = np.arcsin(rng.random(n))                              # evenly over the dome
    rows = np.searchsorted(-sky_row_elevation(h), -elev)
    cols = rng.integers(0, w, n)
    size = 40 + 215 * rng.random(n) ** 5
    np.maximum.at(out, (cols, np.clip(rows, 0, h - 1)), size * strength)
    return out


def _cloud_noise(w: int, h: int, rng) -> np.ndarray:
    out = np.zeros((w, h), np.float32)
    amp, tot = 1.0, 0.0
    cu, cv = 12, 6
    for _ in range(5):
        g = rng.random((cu, cv)).astype(np.float32)
        tu = (np.arange(w) + 0.5) * cu / w
        tv = (np.arange(h) + 0.5) * cv / h
        iu = np.floor(tu).astype(int)
        iv = np.floor(tv).astype(int)
        fu = tu - iu
        fv = tv - iv
        fu = (fu * fu * (3 - 2 * fu))[:, None]
        fv = (fv * fv * (3 - 2 * fv))[None, :]
        iu1 = (iu + 1) % cu
        iv1 = np.minimum(iv + 1, cv - 1)
        iu %= cu
        a = g[np.ix_(iu, iv)]
        b = g[np.ix_(iu1, iv)]
        c = g[np.ix_(iu, iv1)]
        d = g[np.ix_(iu1, iv1)]
        out += amp * ((a * (1 - fu) + b * fu) * (1 - fv) + (c * (1 - fu) + d * fu) * fv)
        tot += amp
        amp *= 0.5
        cu *= 2
        cv *= 2
    return out / tot
