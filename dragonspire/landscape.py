"""Small tools shared by the modules that build the world."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .materials import M
from .world import World


@dataclass
class Prop:
    kind: str
    x: float
    y: float
    z: float
    height: float
    radius: float = 0.0          # collider radius (0 = walk-through)


def smooth_noise(w, h, cells, seed):
    """Value noise in [0, 1] over a w x h grid with cells x cells lattice cells."""
    rng = np.random.default_rng(seed)
    g = rng.random((cells + 1, cells + 1))
    xs = np.linspace(0, cells, w, endpoint=False)
    ys = np.linspace(0, cells, h, endpoint=False)
    xi = xs.astype(int)
    yi = ys.astype(int)
    fx = xs - xi
    fy = ys - yi
    fx = (fx * fx * (3 - 2 * fx))[:, None]
    fy = (fy * fy * (3 - 2 * fy))[None, :]
    a = g[np.ix_(xi, yi)]
    b = g[np.ix_(xi + 1, yi)]
    c = g[np.ix_(xi, yi + 1)]
    d = g[np.ix_(xi + 1, yi + 1)]
    return (a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy


def crenellate(w: World, x0, y0, x1, y1, base_h, merlon=0.75, face=M.STONE_BRICK):
    """Raise alternating rim cells of a rectangle to form battlements."""
    for x in range(x0, x1):
        for y in range(y0, y1):
            rim = x in (x0, x1 - 1) or y in (y0, y1 - 1)
            if rim and (x + y) % 2 == 0:
                w.set_cell(x, y, base_h + merlon, face, M.STONE_BRICK)
