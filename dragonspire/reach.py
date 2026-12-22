"""Approximate freerunner reachability over the heightmap (for placing pickups and
checking that courses can be completed).

From a cell you can step/climb onto a neighbour up to ``max_rise`` higher (a jump
plus a ledge grab), drop down up to ``max_drop``, or jump straight across a gap of
lower cells up to ``jump`` cells long.  Lava is never entered.
"""

from __future__ import annotations

from collections import deque

import numpy as np

from .materials import M


def reachable(world, start, max_rise: float = 3.0, max_drop: float = 6.5, jump: int = 4) -> np.ndarray:
    h = world.heights - world.crop
    W, H = world.w, world.h
    lava = world.top == int(M.LAVA)
    seen = np.zeros((W, H), bool)
    sx, sy = int(start[0]), int(start[1])
    seen[sx, sy] = True
    q = deque([(sx, sy)])
    rise_for_gap = {2: 2.6, 3: 2.2, 4: 1.5, 5: 0.5}
    while q:
        x, y = q.popleft()
        hz = h[x, y]
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nx, ny = x + dx, y + dy
            if not (0 <= nx < W and 0 <= ny < H):
                continue
            if not seen[nx, ny] and not lava[nx, ny]:
                dh = h[nx, ny] - hz
                if dh <= max_rise and -dh <= max_drop:
                    seen[nx, ny] = True
                    q.append((nx, ny))
            # jumps over gaps of lower cells
            for k in range(2, jump + 1):
                mx, my = x + dx * k, y + dy * k
                if not (0 <= mx < W and 0 <= my < H):
                    break
                ix, iy = x + dx * (k - 1), y + dy * (k - 1)
                if h[ix, iy] > hz - 0.3:
                    break
                if seen[mx, my] or lava[mx, my]:
                    continue
                dh = h[mx, my] - hz
                if dh <= rise_for_gap[k] and -dh <= max_drop:
                    seen[mx, my] = True
                    q.append((mx, my))
    return seen
