"""What can be seen from where: rays through the height map, whole matrices at a time.

Every azimuth around the viewer is one ray.  A ray crosses the grid lines of the map in a
known order (two arithmetic series, merged), so all crossings of all rays are laid out as
matrices of (step, ray) without walking.  The slope from the eye to each floor edge and
wall top follows directly, and a running maximum down each column says which of them rise
above everything nearer.  Only those few become *segments*; the table then lists, for
every (azimuth, elevation) cell, the segment seen there.

Hollow cells (rooms) are solid to a ray outdoors.  The first doorway or window such a ray
meets is looked through by a second set of rays that starts in the opening; those, and all
rays of a viewer indoors, also keep a running minimum of the ceilings above them.
"""

from __future__ import annotations

import math

import numpy as np

SKY, TOP, CEIL, FACE_X, FACE_Y = range(5)               # kinds of segments
_LINTEL, _FACE = 5, 6                                    # before they are told apart by direction
STAGES = (20, 24)                                        # steps in the first stages; often all rays end there
F4 = np.float32
INF = F4(np.inf)


def arctan(x: np.ndarray) -> np.ndarray:
    """Arc tangent of float32 to about a hundred-thousandth; much faster than
    the exact one where numpy has no vector code for that."""
    a = np.abs(x)
    steep = a > 1
    any_steep = steep.any()
    if any_steep:
        a = np.where(steep, 1 / np.maximum(a, F4(1e-9)), a)
    q = a * a
    r = q * F4(-0.01191911)
    for c in (0.05265332, -0.11643287, 0.19354346, -0.33262347):
        r += F4(c)
        r *= q
    r += F4(0.99997726)
    r *= a
    if any_steep:
        r = np.where(steep, F4(math.pi / 2) - r, r)
    return np.copysign(r, x)


class Grid:
    """Flat copies of the world's arrays, padded with border cliffs so that no ray
    ever needs a bounds check."""

    def __init__(self, world, reach: float):
        self.key = self.key_of(world)
        # a ray crosses the most grid lines per metre when it runs diagonally
        steps = math.ceil(reach * math.sqrt(2)) + 2
        self.strides = (*STAGES, max(1, steps - sum(STAGES)))
        P = sum(self.strides) + 2
        self.pad, self.stride = P, world.h + 2 * P
        # repeat the map's edge outwards so that mountain ridges keep their silhouette
        self.height = np.pad(world.heights.astype(F4), P, mode="edge").ravel()
        self.face = np.pad(world.face.astype(np.int32), P, mode="edge").ravel()
        self.top = np.pad(world.top.astype(np.int32), P, mode="edge").ravel()
        self.any_hollow = bool(world.hollow.any())
        self.hollow = np.pad(world.hollow, P).ravel()
        self.floor, self.ceil = np.pad(world.floor, P).ravel(), np.pad(world.ceil, P).ravel()
        self.floor_mat, self.ceil_mat, self.inner, self.shut = (
            np.pad(a.astype(np.int32), P).ravel() for a in (world.floor_mat, world.ceil_mat, world.inner, world.shut))

    @staticmethod
    def key_of(world) -> tuple:
        return world.version, world.w, world.h, id(world.heights)

    def index(self, cx: int, cy: int) -> int:
        return (cx + self.pad) * self.stride + cy + self.pad


class Rays:
    """Directions (one per column of the table) and where each ray stands on the grid."""

    def __init__(self, dx, dy, idx, sdx, sdy, stride: int):
        self.dx, self.dy = dx, dy
        self.adx, self.ady = np.maximum(np.abs(dx), F4(1e-9)), np.maximum(np.abs(dy), F4(1e-9))
        self.ddx, self.ddy = 1 / self.adx, 1 / self.ady          # way between two crossings in x and in y
        self.stx = np.where(dx < 0, -stride, stride).astype(np.intp)
        self.sty = np.where(dy < 0, -1, 1).astype(np.intp)
        self.idx, self.sdx, self.sdy = idx, sdx, sdy             # cell, and way to the next crossings

    @classmethod
    def fan(cls, az: np.ndarray, px: float, py: float, grid: Grid) -> "Rays":
        dx, dy = np.cos(az).astype(F4), np.sin(az).astype(F4)
        mx, my = int(math.floor(px)), int(math.floor(py))
        r = cls(dx, dy, np.full(len(az), grid.index(mx, my), np.intp), None, None, grid.stride)
        r.sdx = np.where(dx < 0, F4(px - mx), F4(mx + 1.0 - px)) * r.ddx
        r.sdy = np.where(dy < 0, F4(py - my), F4(my + 1.0 - py)) * r.ddy
        return r

    def branch(self, cols, idx, sdx, sdy) -> "Rays":
        """New rays in the directions of some of these, starting further out."""
        r = object.__new__(Rays)
        for name in ("dx", "dy", "adx", "ady", "ddx", "ddy", "stx", "sty"):
            setattr(r, name, getattr(self, name)[cols])
        r.idx, r.sdx, r.sdy = idx, sdx, sdy
        return r

    def advance(self, n: int):
        """The next ``n`` crossings: (distance, whether it is a crossing in x, cell entered,
        crossings in x so far)."""
        C = len(self.dx)
        k = np.arange(n, dtype=F4)[:, None]
        # the j-th crossing in y comes after all crossings in x that are nearer
        rank = np.ceil((self.sdy + k * self.ddy - self.sdx) * self.adx)
        np.maximum(rank, 0, out=rank)
        rank += k
        np.minimum(rank, n, out=rank)
        spot = rank.astype(np.intp)
        spot *= C
        spot += np.arange(C)
        side = np.ones((n + 1) * C, bool)
        side[spot.ravel()] = False
        side = side[:n * C].reshape(n, C)
        nx = side.astype(np.int32)
        for i in range(1, n):
            nx[i] += nx[i - 1]
        fx = nx.astype(F4)                                       # crossings in x up to and with this one
        in_x = side.astype(F4)
        d = (self.sdx + (fx - 1) * self.ddx) * in_x + (self.sdy + (k - fx) * self.ddy) * (1 - in_x)
        cell = nx * self.stx
        cell += (np.arange(1, n + 1, dtype=np.int32)[:, None] - nx) * self.sty
        cell += self.idx
        done = fx[-1]
        self.sdx = self.sdx + done * self.ddx
        self.sdy = self.sdy + (n - done) * self.ddy
        self.idx = cell[-1]
        return d, side, cell, nx


def _above(first, a, b, pick) -> np.ndarray:
    """Running extreme of ``first, a[0], b[0], a[1], b[1], ...`` down each column."""
    n = len(a)
    out = np.empty((2 * n + 1, a.shape[1]), F4)
    out[0] = first
    for i in range(n):
        pick(out[2 * i], a[i], out=out[2 * i + 1])
        pick(out[2 * i + 1], b[i], out=out[2 * i + 2])
    return out


class _Stage:
    """A run of steps of all rays: geometry of the crossings and the horizon after each."""
    __slots__ = ("d", "side", "prev", "next", "nx", "from_x", "from_y",
                 "f", "nf", "low", "c", "nc", "high", "inside")


def _march(grid: Grid, rays: Rays, low, high, inside, eye: float, reach: float, portals=None, near: float = 0.0):
    """Follow rays outwards.  ``low`` and ``high`` bound the slopes still open to each ray,
    ``inside`` marks rays that travel through hollow cells (or None)."""
    stages = []
    roofed = inside is not None
    eye = F4(eye)
    cell = rays.idx
    f = grid.height.take(cell)
    c = None
    if inside is not None:
        f = np.where(inside, grid.floor.take(cell), f)
        c = np.where(inside, grid.ceil.take(cell), INF)
    f = f - eye
    if c is not None:
        c = c - eye
    was = np.zeros(len(cell), F4)
    for n in grid.strides:
        s = _Stage()
        s.from_x, s.from_y = rays.sdx, rays.sdy
        s.d, s.side, s.next, s.nx = rays.advance(n)
        s.prev = np.concatenate([cell[None], s.next[:-1]])
        cell = s.next[-1]
        nf = grid.height.take(s.next)
        nc = None
        s.inside = None
        if inside is not None:
            hollow = grid.hollow.take(s.next)
            ins = np.empty((n + 1, len(cell)), bool)
            ins[0] = inside
            for i in range(n):
                np.logical_and(ins[i], hollow[i], out=ins[i + 1])
            nf = np.where(ins[1:], grid.floor.take(s.next), nf)
            nc = np.where(ins[1:], grid.ceil.take(s.next), INF) - eye
            s.inside = ins[:-1]
            inside = ins[-1]
        nf -= eye
        s.f = np.concatenate([f[None], nf[:-1]])
        s.nf = nf
        inv = 1 / np.maximum(s.d, F4(1e-4))
        floor, wall = s.f * inv, nf * inv
        over = s.d[-1].max() > reach
        if not stages:
            floor[0][f >= 0] = -INF                              # never the underside of the ground
        if over:
            gone = np.concatenate([was[None], s.d[:-1]]) > reach
            floor[gone] = -INF
            wall[gone] = -INF
        s.low = _above(low, floor, wall, np.maximum)
        if nc is None and roofed:
            np.minimum(s.low, high, out=s.low)                   # nothing shows above the doorway it is seen through
        s.c = s.nc = s.high = None
        if nc is not None:
            s.c = np.concatenate([c[None], nc[:-1]])
            s.nc = nc
            with np.errstate(invalid="ignore"):
                roof = np.where(s.c > 0, s.c * inv, INF)
                lintel = np.where((nc < s.c), nc * inv, INF)
            s.high = _above(high, roof, lintel, np.minimum)
            # where the two horizons meet the ray ends; what comes later is hidden
            met = s.low >= s.high
            at = met.argmax(axis=0)
            col = np.arange(len(cell))
            some = met[at, col]
            before = s.high[np.maximum(at - 1, 0), col]
            m = np.where(s.low[at, col] >= before, before, s.low[at, col])
            m = np.where(some, m, s.low[-1])
            np.minimum(s.low, m, out=s.low)
            np.maximum(s.high, m, out=s.high)
            high = s.high[-1]
            c = nc[-1]
            if not inside.any():
                inside = c = None                                # everyone is out in the open now
        f, low, was = nf[-1], s.low[-1], s.d[-1]
        stages.append(s)
        if portals is not None:
            _find_portals(grid, s, rays, high, eye, near, portals)
        if not ((low < high) & (was <= reach)).any():
            break
    return stages, high


def _find_portals(grid: Grid, s: _Stage, rays: Rays, high, eye, near: float, portals: list) -> None:
    """Note the doorways and windows that outdoor rays run into, nearest first for each ray."""
    hit = grid.hollow.take(s.next)
    hit &= s.d < near
    if s.inside is not None:
        hit &= ~s.inside
    hit &= s.low[1::2] < high
    k, col = np.nonzero(hit)
    if not len(k):
        return
    cell, d = s.next[k, col], s.d[k, col]
    inv = 1 / np.maximum(d, F4(1e-4))
    lo = np.maximum(s.low[2 * k + 1, col], (np.maximum(grid.floor.take(cell) - eye, s.f[k, col])) * inv)
    hi = np.minimum(high[col] if np.ndim(high) else high, (grid.ceil.take(cell) - eye) * inv)
    ok = lo < hi
    if ok.any():
        k, col = k[ok], col[ok]
        nx = s.nx[k, col].astype(F4)
        portals.append((col, cell[ok], s.from_x[col] + nx * rays.ddx[col],
                        s.from_y[col] + (k + 1 - nx).astype(F4) * rays.ddy[col], lo[ok], hi[ok]))


def _first_per_ray(portals: list, rows_of):
    """The first opening of each ray that shows at least one row of the table."""
    parts = [np.concatenate([p[i] for p in portals]) for i in range(6)]
    parts += [rows_of(parts[5]), rows_of(parts[4])]                     # top and bottom row
    ok = np.flatnonzero(parts[6] < parts[7])                            # still in the order of the steps
    first = ok[np.unique(parts[0][ok], return_index=True)[1]]
    return [p[first] for p in parts]


class Segments:
    """The visible pieces of floors, walls, ceilings and lintels, one entry each."""
    NAMES = ("kind", "mat", "d", "h", "base", "plane", "nid", "shadow", "inside", "closed", "next")

    def __init__(self, **kw):
        self.__dict__.update(kw)

    def joined(self, other: "Segments") -> "Segments":
        return Segments(**{n: np.concatenate([getattr(self, n), getattr(other, n)]) for n in self.NAMES})


def _collect(grid: Grid, rays: Rays, stages, high, top_row, bottom_row, rows_of, px, py, eye, shadow_at):
    """Segments of a march in reading order (ray by ray, from the top down), with the
    table row each starts on and the number of rows it fills."""
    C = len(rays.dx)
    rising = [s.low[1:] > s.low[:-1] for s in stages]
    roofed = [s for s in stages if s.high is not None]
    # one row per possible segment, as they follow each other from the top down
    shown = [s.high[1:] < s.high[:-1] for s in roofed]
    slopes = [s.high[:-1] for s in roofed]
    shown.append(np.ones((1, C), bool))                                 # what is left open: the sky
    slopes.append(np.broadcast_to(np.asarray(high, F4), (1, C)))
    shown += [r[::-1] for r in reversed(rising)]
    slopes += [s.low[:0:-1] for s in reversed(stages)]
    shown, slopes = np.concatenate(shown), np.concatenate(slopes)
    S = len(shown)
    flat = np.flatnonzero(shown.T)
    col = flat // S
    row = flat - col * S
    start = np.clip(rows_of(slopes[row, col]), top_row if np.ndim(top_row) == 0 else top_row[col],
                    bottom_row if np.ndim(bottom_row) == 0 else bottom_row[col]).astype(np.intp)
    end = np.empty_like(start)
    end[:-1] = start[1:]
    last = np.flatnonzero(np.append(col[1:] != col[:-1], True))
    end[last] = bottom_row if np.ndim(bottom_row) == 0 else bottom_row
    keep = np.flatnonzero(end > start)
    col, row, start, count = col[keep], row[keep], start[keep], (end - start)[keep]

    # which step of which ray each came from
    nt = 2 * sum(len(s.d) for s in roofed)
    n = sum(len(s.d) for s in stages)
    event = np.where(row < nt, row, 2 * n - (row - nt))                 # floors, walls (or ceilings, lintels) in turn
    is_sky = row == nt
    k = np.where(is_sky, 0, event // 2)
    odd = (event & 1).astype(bool)
    above = row < nt
    wall = odd & ~is_sky
    kind = np.where(is_sky, SKY, np.where(above, np.where(odd, _LINTEL, CEIL), np.where(odd, _FACE, TOP)))

    def pick(name, fill=None):
        parts = [getattr(s, name) if getattr(s, name) is not None else np.full((len(s.d), C), fill) for s in stages]
        return (np.concatenate(parts) if len(parts) > 1 else parts[0])[k, col]

    d, side, prev, nxt = pick("d"), pick("side"), pick("prev"), pick("next")
    f, nf = pick("f"), pick("nf")
    if roofed:
        inside, c, nc = pick("inside", False), pick("c", INF), pick("nc", INF)
    else:
        inside, c, nc = np.zeros(len(k), bool), INF, INF
    face, lintel, top, ceil = kind == _FACE, kind == _LINTEL, kind == TOP, kind == CEIL
    dx, dy = rays.dx[col], rays.dy[col]
    negx, negy = dx < 0, dy < 0
    cx, cy = nxt // grid.stride - grid.pad, nxt % grid.stride - grid.pad
    mat = np.zeros(len(k), np.int32)
    mat[top] = np.where(inside[top], grid.floor_mat.take(prev[top]), grid.top.take(prev[top]))
    mat[ceil] = grid.ceil_mat.take(prev[ceil])
    mat[face] = np.where(inside[face], grid.inner.take(nxt[face]), grid.face.take(nxt[face]))
    mat[lintel] = grid.inner.take(nxt[lintel])
    shadow = np.full(len(k), -1e3, F4)
    lit = np.flatnonzero(wall & ~inside)
    if len(lit):
        x, y, s = px + dx[lit] * d[lit], py + dy[lit] * d[lit], side[lit]
        shadow[lit] = shadow_at(x - np.where(s, np.where(negx[lit], -0.06, 0.06), 0.0),
                                y - np.where(s, 0.0, np.where(negy[lit], -0.06, 0.06)))
    h = np.where(face, np.minimum(nf, c), np.where(top, f, np.where(ceil | lintel, c, 0.0)))
    return col, start, count, Segments(
        kind=np.where(wall, np.where(side, FACE_X, FACE_Y), kind).astype(np.int8), mat=mat, d=d,
        h=(h + eye).astype(F4), base=(np.where(lintel, nc, f) + eye).astype(F4),
        plane=np.where(side, cx + negx, cy + negy).astype(F4),
        # which way a wall faces: 0 west (-x), 1 east, 2 north (-y), 3 south
        nid=np.where(side, np.where(negx, 1, 0), np.where(negy, 3, 2)).astype(np.intp),
        shadow=shadow, inside=inside,
        closed=face & ~inside & grid.hollow.take(nxt),                  # an opening too far away to look into
        next=nxt)


def look_around(grid: Grid, view: dict, yaw: float, px: float, py: float, eye: float, reach: float,
                portal_reach: float, shadow_at):
    """The visibility table around the camera and its segments.

    ``view`` describes the table: ``cols`` azimuths within ``az_max`` of the yaw, ``rows``
    elevations, row = ``row0 - rk * elevation``.
    """
    cols, rows, row0, rk = view["cols"], view["rows"], F4(view["row0"] - 0.5), F4(view["rk"])
    az = yaw + ((np.arange(cols) + 0.5) / cols * 2 - 1) * view["az_max"]
    rays = Rays.fan(az, px, py, grid)

    def rows_of(slope):
        return np.ceil(row0 - rk * arctan(slope))

    start = int(rays.idx[0])
    indoors = bool(grid.hollow[start]) and eye < grid.ceil[start]
    portals = [] if grid.any_hollow else None
    low, high = np.full(cols, F4(view["low"])), np.full(cols, F4(view["high"]))
    stages, high = _march(grid, rays, low, high, np.ones(cols, bool) if indoors else None, eye, reach,
                          portals, portal_reach)
    col, first, count, segs = _collect(grid, rays, stages, high, 0, rows, rows_of, px, py, eye, shadow_at)
    table = np.repeat(np.arange(len(count), dtype=np.intp), count)
    if portals:
        j, cell, sdx, sdy, lo, hi, top, bottom = _first_per_ray(portals, rows_of)
        if len(j):
            sub = rays.branch(j, cell, sdx, sdy)
            stages, high = _march(grid, sub, lo, hi, np.ones(len(j), bool), eye, reach)
            col, first, count, more = _collect(grid, sub, stages, high, top, bottom, rows_of, px, py, eye, shadow_at)
            begin = j[col] * rows + first
            before = np.cumsum(count) - count
            where = np.repeat(begin - before, count)
            where += np.arange(len(where))
            table[where] = np.repeat(np.arange(len(count)) + len(segs.d), count)
            segs = segs.joined(more)
    return table, segs
