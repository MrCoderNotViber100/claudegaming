"""The Dragonspire: Vyrmathax's crater and nest, and the pass that climbs up to it.

The crater floor is a wide disc with the nest on a mound at its north edge and five
ballista towers in a ring.  The Ashen Pass winds up from the north gate through the
mountains; an iron gate at its foot opens together with the town's north gate, and the
cliffs on both sides are too steep to climb, so there is no other way in.
"""

from __future__ import annotations

import math

import numpy as np

from .landscape import Prop, crenellate, smooth_noise
from .materials import M

ARENA = (170.5, 31.5)
ARENA_FLOOR = 8.0
ARENA_R = 19.0
NEST = (170.5, 18.0)                     # centre of the nest mound
NEST_FLOOR = ARENA_FLOOR + 1.6
TOWER_RING = 12.5
TOWER_ANGLES = (-150, -30, 30, 90, 150)  # degrees; the nest lies at -90, the way in at 180
PASS = [(84.0, 30.5), (93.0, 30.5), (99.0, 29.0), (105.0, 24.5), (114.0, 23.5), (122.0, 27.5), (134.0, 28.0),
        (142.0, 31.5), (155.0, 31.5)]
PASS_WIDTH = 2.7                         # half the width of the road
PASS_LEVEL = 9.5                         # metres of road before it starts to climb
GATE_X = 91


def _along_pass(xx, yy):
    """Distance to the road's centre line and the road's height at the nearest point."""
    best = np.full(xx.shape, 1e9)
    height = np.zeros(xx.shape)
    lengths = [math.dist(a, b) for a, b in zip(PASS, PASS[1:])]
    total = sum(lengths)
    done = 0.0
    for (ax, ay), (bx, by), n in zip(PASS, PASS[1:], lengths):
        t = np.clip(((xx - ax) * (bx - ax) + (yy - ay) * (by - ay)) / (n * n), 0.0, 1.0)
        d = np.hypot(xx - ax - (bx - ax) * t, yy - ay - (by - ay) * t)
        s = done + t * n
        h = ARENA_FLOOR * np.clip((s - PASS_LEVEL) / (total - PASS_LEVEL - 7.0), 0.0, 1.0)
        closer = d < best
        best[closer], height[closer] = d[closer], h[closer]
        done += n
    return best, np.round(height / 0.1) * 0.1


def build_lair(b) -> None:
    w = b.w
    xx, yy = np.meshgrid(np.arange(w.w) + 0.5, np.arange(w.h) + 0.5, indexing="ij")
    _mountain(b, w, xx, yy)
    _crater_floor(b, w, xx, yy)
    _towers(b, w)
    _nest(b, w, xx, yy)
    _dressing(b, w)
    cx, cy = ARENA
    b.poi["arena_center"] = (cx, cy)
    b.poi["arena_entrance"] = (cx - ARENA_R + 1.0, cy)
    b.poi["fight_checkpoint"] = (cx - ARENA_R - 4.0, cy)
    b.poi["stairs_base"] = (87.5, 31.0)
    b.poi["pass_gate"] = (GATE_X + 1.0, 30.5)
    b.poi["dragon_perch"] = NEST


def _mountain(b, w, xx, yy) -> None:
    """The massif around the crater and along the pass, with the road cut into it."""
    cx, cy = ARENA
    r = np.hypot(xx - cx, yy - cy)
    noise = smooth_noise(w.w, w.h, 34, 9)
    fine = smooth_noise(w.w, w.h, 90, 17)
    road, level = _along_pass(xx, yy)
    south = 33.0 + 1.0 * (fine > 0.55)                       # sheer cliffs end well short of the town wall
    ridge = (xx >= GATE_X) & (xx < cx) & (yy < south)
    crater = (r >= ARENA_R) & (r < 30.0 + 2.5 * (noise - 0.5))
    zone = ridge | crater
    # the crater's rim climbs away from the arena and breaks off in tall ledges outside
    rim = ARENA_FLOOR + 13.0 + np.clip(r - ARENA_R, 0, 7) * 1.1 + noise * 4.0
    outer = np.floor((34.0 - r) * 2.4 / 4.5) * 4.5 + 8.0
    rim = np.minimum(rim, np.maximum(outer, 8.0))
    peak = level + 8.0 + noise * 8.0 + np.clip(south - yy, 0, 12) * 0.35 + fine * 1.5
    rock = np.where(crater, rim, peak)
    rock = np.where(crater & (road < 12), np.maximum(rock, level + 8.0), rock)
    # on the high stretch the south side opens to a view over the town
    view = ridge & (yy > 28.0) & (level >= 4.8) & (xx < 146)
    rock = np.where(view, level - 0.4, rock)
    rock = np.where(view & (road < PASS_WIDTH + 1.0), level + 1.1, rock)
    rock = np.round(rock / 0.5) * 0.5
    way = (road < PASS_WIDTH) & (r >= ARENA_R - 1.0)
    sel = zone & ~way & (rock > w.heights)
    w.heights[sel] = rock[sel]
    w.face[sel] = np.where(view[sel] & (road[sel] < PASS_WIDTH + 1.0), M.STONE_BRICK, M.ROCK)
    w.top[sel] = np.where(rock[sel] > 19.5, M.SNOW, np.where(view[sel], M.STONE_BRICK, M.ROCK))
    w.heights[way] = level[way]
    w.face[way] = M.DARK_STONE
    w.top[way] = np.where(fine[way] > 0.62, M.SCORCHED, np.where(level[way] < 0.05, M.DIRT, M.COBBLE))
    b.reserved |= zone | way
    w.version += 1
    path = []
    for (ax, ay), (bx, by) in zip(PASS, PASS[1:]):
        n = max(1, int(math.dist((ax, ay), (bx, by))))
        path += [(int(ax + (bx - ax) * k / n), int(ay + (by - ay) * k / n)) for k in range(n)]
    b.paths["dragon_stairs"] = path + [(int(cx), int(cy))]
    # the wardens' gate across the foot of the pass
    for y0, y1 in ((25, 28), (33, 35)):
        w.set_rect(GATE_X - 1, y0, GATE_X + 3, y1, 9.0, M.CASTLE_WINDOW, M.STONE_BRICK)
        crenellate(w, GATE_X - 1, y0, GATE_X + 3, y1, 9.0)
    b.gate_cells += [(x, y) for x in (GATE_X, GATE_X + 1) for y in range(28, 33)]
    for (x, y) in b.gate_cells:
        w.set_cell(x, y, 6.0, M.IRON_BARS, M.STONE_BRICK)


def _crater_floor(b, w, xx, yy) -> None:
    cx, cy = ARENA
    burnt = smooth_noise(w.w, w.h, 60, 12)
    floor = np.hypot(xx - cx, yy - cy) < ARENA_R
    w.heights[floor] = ARENA_FLOOR
    w.face[floor] = M.DARK_STONE
    w.top[floor] = np.where(burnt[floor] > 0.52, M.SCORCHED, M.DARK_STONE)
    b.reserved[floor] = True
    # lava seeps up in pools along the edge
    for (dx, dy) in ((13, -1), (8, 13), (-7, 14), (12, -12), (-13, -11), (-15, 7), (14, 7)):
        x, y = int(cx) + dx, int(cy) + dy
        w.set_rect(x, y, x + 2, y + 2, ARENA_FLOOR - 0.3, M.DARK_STONE, M.LAVA)
    # broken pillars and boulders to hide behind
    for ang, r, size, h in ((0, 9, 1, 3.2), (62, 9, 1, 2.6), (118, 9, 1, 3.4), (242, 8, 1, 2.8), (298, 8, 1, 3.4),
                            (10, 16.5, 2, 2.4), (48, 16.5, 2, 2.0), (76, 17, 2, 2.6), (112, 17, 2, 2.2),
                            (160, 16, 2, 2.0), (200, 16, 2, 2.4), (-14, 17, 2, 2.0)):
        a = math.radians(ang)
        x, y = int(cx + r * math.cos(a)), int(cy + r * math.sin(a))
        for i in range(size):
            for j in range(size):
                if w.liquid_at(x + i + 0.5, y + j + 0.5) is None:
                    w.set_cell(x + i, y + j, ARENA_FLOOR + h - 0.5 * ((i + j) % 2),
                               M.DARK_STONE if size > 1 else M.MOSSY_STONE, M.ROCK if size > 1 else M.STONE_BRICK)


def _towers(b, w) -> None:
    """Ruined towers with ballistae on top; rubble leads up on the side facing the middle."""
    cx, cy = ARENA
    top = ARENA_FLOOR + 6.0
    tops = []
    for ang in TOWER_ANGLES:
        a = math.radians(ang)
        dx, dy = TOWER_RING * math.cos(a), TOWER_RING * math.sin(a)
        tx, ty = int(math.floor(cx + dx)) - 1, int(math.floor(cy + dy)) - 1
        # clear the ground around it first
        w.set_rect(tx - 1, ty - 1, tx + 4, ty + 4, ARENA_FLOOR, M.DARK_STONE, M.DARK_STONE)
        for x in range(tx, tx + 3):
            for y in range(ty, ty + 3):
                rim = (x - tx, y - ty) != (1, 1) and (x + y) % 2 == 0
                w.set_cell(x, y, top + (0.7 if rim else 0.0), M.DARK_STONE, M.STONE_BRICK)
        side = 1 if dx < -1 else -1
        bx = tx + (3 if side > 0 else -1)
        for k, h in enumerate((4.6, 3.2, 1.6)):
            w.set_cell(bx + k * side, ty + 1, ARENA_FLOOR + h, M.MOSSY_STONE, M.STONE_BRICK)
        tops.append((tx + 1.5, ty + 1.5, top))
    b.tower_tops = tops


def _nest(b, w, xx, yy) -> None:
    """A mound of rubble with a bowl of woven branches, where the dragon broods."""
    nx, ny = NEST
    r = np.hypot(xx - nx, yy - ny)
    ang = np.arctan2(yy - ny, xx - nx)
    r = r + 0.25 * np.sin(ang * 5.0) + 0.12 * np.sin(ang * 11.0 + 1.0)
    inside = np.hypot(xx - ARENA[0], yy - ARENA[1]) < ARENA_R
    for lo, hi, h, face, top in ((6.3, 7.1, 0.6, M.ROCK, M.SCORCHED), (5.5, 6.3, 1.3, M.ROCK, M.NEST),
                                 (4.6, 5.5, 2.9, M.NEST, M.NEST), (0.0, 4.6, 1.6, M.NEST, M.HAY)):
        ring = (r >= lo) & (r < hi) & inside
        w.heights[ring] = ARENA_FLOOR + h
        w.face[ring] = face
        w.top[ring] = top
    rng = b.rng
    rim = (r >= 4.6) & (r < 5.5) & inside
    for x, y in zip(*np.nonzero(rim)):
        w.heights[x, y] += rng.choice((-0.3, 0.0, 0.0, 0.4))
    # a gap in the rim toward the arena, and the hoard spilling out of it
    w.set_rect(int(nx) - 1, int(ny) + 4, int(nx) + 2, int(ny) + 6, NEST_FLOOR, M.NEST, M.NEST)
    for (dx, dy, h) in ((-3, 2, 0.4), (-4, 1, 0.8), (-3, 1, 0.6), (3, 2, 0.4), (3, 1, 0.7), (-3, -2, 0.5), (1, 4, 0.2)):
        w.set_cell(int(nx) + dx, int(ny) + dy, NEST_FLOOR + h, M.GOLD, M.GOLD)
    for (dx, dy, h) in ((2.4, -2.6, 0.75), (3.2, -1.5, 0.6), (1.2, -3.4, 0.7), (-1.6, -3.3, 0.8)):      # long hatched and flown
        x, y = nx + dx, ny + dy
        b.props.append(Prop("egg_shell", x, y, w.height_at(x, y), h, 0.0))
    w.version += 1


def _dressing(b, w) -> None:
    """Bones, skulls and charred trees along the pass and in the crater."""
    cx, cy = ARENA
    rng = b.rng

    def clear(x, y, r=0.5):
        return w.liquid_at(x, y) is None and w.max_height_in_circle(x, y, r) <= w.height_at(x, y) + 0.11

    for kind, n, height, lo, hi in (("bones", 16, 0.55, 8.0, 18.0), ("skull", 6, 0.8, 9.0, 17.5)):
        placed = 0
        for _ in range(400):
            a, r = rng.uniform(0, 2 * math.pi), rng.uniform(lo, hi)
            x, y = cx + r * math.cos(a), cy + r * math.sin(a)
            if clear(x, y) and abs(w.height_at(x, y) - ARENA_FLOOR) < 0.01:
                b.props.append(Prop(kind, x, y, ARENA_FLOOR, height * rng.uniform(0.8, 1.2)))
                placed += 1
                if placed == n:
                    break
    for (ax, ay), (bx, by) in zip(PASS[2:], PASS[3:]):
        n = math.dist((ax, ay), (bx, by))
        nx, ny = -(by - ay) / n, (bx - ax) / n
        for k in range(1, int(n / 3.0)):
            t, side = k * 3.0 / n, rng.choice((-1, 1)) * rng.uniform(1.7, 2.2)
            x, y = ax + (bx - ax) * t + nx * side, ay + (by - ay) * t + ny * side
            kind, h = rng.choice((("bones", 0.5), ("charred_tree", 3.6), ("charred_tree", 3.0), ("skull", 0.7)))
            if x < cx - ARENA_R and clear(x, y, 0.3):
                b.props.append(Prop(kind, x, y, w.height_at(x, y), h, 0.15 if kind == "charred_tree" else 0.0))
