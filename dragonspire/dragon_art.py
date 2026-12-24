"""Painting a dragon: a small 3D model drawn straight into the camera's view.

The pose from :mod:`dragon_anim` becomes spheres, membranes, bones and horns.  They
are projected with the real camera, painted far to near, and handed to the renderer
as a screen-space picture with its own depth map, so walls, pillars and the ground
hide exactly the parts they should.
"""

from __future__ import annotations

import math

import numpy as np
import pygame

from .dragon_anim import SHOULDER, tilt
from .sprites import OPAQUE, ScreenSprite, pack, unpack

NEAR = 0.35                                   # nothing closer than this is drawn
LIGHT = np.array([-0.45, -0.35, 0.82])        # towards the sun, world axes
ARGB = (0xFF0000, 0xFF00, 0xFF, 0xFF000000)
DEPTH_UNIT = 200.0                            # depth map steps per metre


SPLINE = 5                # balls between two points of the spine
SHOULDERS = SHOULDER * SPLINE
ROUND = 9.0               # pixels of radius from which a ball is shaded in steps
LIFT = 0.3                # a dragon is painted that much lighter than the stones around it, or one would lose it by night


def _mix(c0, c1, t):
    return tuple(int(a + (b - a) * t) for a, b in zip(c0, c1))


def _shade(c, k):
    return tuple(max(0, min(255, int(v * k))) for v in c)


class Hide:
    """The colours of a dragon, and the shades of them that its painter needs."""

    def __init__(self, body, light, belly, jaw, spike, membrane, bone, horn=(226, 206, 168), eye=(255, 214, 70),
                 glow=(255, 120, 30), mouth=(255, 150, 40), fire=((255, 210, 120), (255, 245, 190))):
        self.skin = dict(body=body, light=light, belly=belly, jaw=jaw, spike=spike, membrane=membrane, bone=bone, horn=horn)
        self.fires = dict(eye=eye, glow=glow, mouth=mouth, fire=fire)
        self.under: dict = {}               # tone of the light -> this hide in that light
        self.spike, self.membrane, self.bone, self.horn = spike, membrane, bone, horn
        self.eye, self.glow, self.mouth, self.fire = eye, glow, mouth, fire
        self.bone_light = _mix(bone, light, 0.45)
        # each kind of ball: its dark side, itself, the lit spot, the belly
        self.ball = {kind: (_shade(c, 0.76), c, _mix(c, light, 0.75), _mix(belly, c, 0.35))
                     for kind, c in (("body", body), ("head", body), ("leg", _mix(body, spike, 0.25)), ("jaw", jaw))}

    def toned(self, tone) -> "Hide":
        """The same hide by night, say: the skin is darker, the eyes and the fire are not."""
        if tuple(tone) == (1.0, 1.0, 1.0):
            return self
        if tone not in self.under:
            skin = {k: tuple(min(255, int(v * t)) for v, t in zip(c, tone)) for k, c in self.skin.items()}
            self.under[tone] = Hide(**skin, **self.fires)
        return self.under[tone]


VYRMATHAX = Hide(body=(124, 30, 24), light=(190, 66, 42), belly=(214, 138, 70), jaw=(88, 22, 18), spike=(70, 16, 14),
                 membrane=(150, 44, 34), bone=(72, 18, 15))
CINDRATH = Hide(body=(120, 118, 132), light=(214, 210, 220), belly=(232, 170, 130), jaw=(84, 80, 96), spike=(58, 54, 70),
                membrane=(206, 92, 62), bone=(76, 72, 88), horn=(240, 232, 220), eye=(120, 236, 255), glow=(70, 170, 220),
                mouth=(255, 170, 70))
HATCHLING = Hide(body=(196, 84, 54), light=(255, 176, 120), belly=(255, 214, 150), jaw=(150, 54, 40), spike=(120, 44, 40),
                 membrane=(240, 140, 90), bone=(130, 52, 40), eye=(255, 236, 120))


def _spline(points: np.ndarray, per: int) -> np.ndarray:
    """Catmull-Rom through the rows of ``points`` with ``per`` samples a segment."""
    p = np.concatenate([points[:1], points, points[-1:]])
    t = (np.arange(per) / per)[None, :, None]
    p0, p1, p2, p3 = (p[i:len(p) - 3 + i, None, :] for i in range(4))
    out = 0.5 * (2 * p1 + (p2 - p0) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t
                 + (3 * p1 - p0 - 3 * p2 + p3) * t ** 3)
    return np.concatenate([out.reshape(-1, points.shape[1]), points[-1:]])


def build_model(pose: dict, hide: Hide = VYRMATHAX) -> tuple:
    """(spheres, polygons, bones) in the body frame.

    spheres: list of (x, y, z, r, kind); polygons: (points, colour, kind); bones: (a, b, width).
    """
    balls, polys, bones = [], [], []
    SPIKE, MEMBRANE, HORN = hide.spike, hide.membrane, hide.horn
    jaw, eyes, lean = pose["face"]
    cl, sl = math.cos(lean), math.sin(lean)
    spine = _spline(pose["spine"], SPLINE)
    n = len(spine)
    along = np.gradient(spine[:, :3], axis=0)
    along /= np.linalg.norm(along, axis=1)[:, None] + 1e-9
    for i in range(n):
        x, y, z, r = spine[i]
        balls.append((x, y, z, r, "body"))
        if i % 3 == 1 and r > 0.14 and i < n - 2:                     # spikes down the back
            fx, fy, fz = along[i]
            ux, uy, uz = -fx * fz, -fy * fz, 1.0 - fz * fz            # up, square to the spine
            ul = math.sqrt(ux * ux + uy * uy + uz * uz) + 1e-9
            u = np.array([ux, uy, uz]) / ul
            if abs(lean) > 0.02:                                         # lying on its side
                u = u * cl + np.array([-fy, fx, 0.0]) * sl
            c, f = np.array([x, y, z]), along[i]
            h = 0.20 + r * 0.42
            polys.append(([c + u * r * 0.86 + f * 0.2, c + u * r * 0.86 - f * 0.22, c + u * (r + h) - f * 0.36],
                          SPIKE, "flat"))
    # tail blade
    tip, f = spine[0, :3], along[0]
    side = np.array([-f[1], f[0], 0.0])
    polys.append(([tip + f * 0.5, tip - f * 0.35 + side * 0.4, tip - f * 1.0, tip - f * 0.35 - side * 0.4],
                  SPIKE, "flat"))
    polys.append(([tip + f * 0.4 + (0, 0, 0.1), tip - f * 0.8 + (0, 0, 0.5), tip - f * 0.5 - (0, 0, 0.05)],
                  SPIKE, "flat"))

    # head
    hx, hy, hz, pitch, yaw = pose["head"]
    cp, sp, cy, sy = math.cos(pitch), math.sin(pitch), math.cos(yaw), math.sin(yaw)

    def hp(dx, dy, dz):                       # head frame -> body frame
        dy, dz = dy * cl + dz * sl, dz * cl - dy * sl
        fx, fz = dx * cp - dz * sp, dx * sp + dz * cp
        return hx + fx * cy - dy * sy, hy + fx * sy + dy * cy, hz + fz

    balls.append((*hp(-0.05, 0, 0.05), 0.50, "head"))
    for side_ in (-1, 1):
        balls.append((*hp(0.12, side_ * 0.2, 0.16), 0.27, "head"))    # brows
    for k in range(6):
        t = k / 5
        balls.append((*hp(0.25 + 0.72 * t, 0, 0.03 - 0.1 * t), 0.40 - 0.17 * t, "head"))
    cj, sj = math.cos(-jaw), math.sin(-jaw)
    for k in range(5):
        t = k / 4
        dx, dz = 0.2 + 0.68 * t, -0.24
        balls.append((*hp(-0.1 + dx * cj - dz * sj, 0, -0.05 + dx * sj + dz * cj), 0.28 - 0.12 * t, "jaw"))
    if jaw > 0.15:
        balls.append((*hp(0.42, 0, -0.18 - 0.08 * jaw), 0.12 + 0.18 * min(jaw, 0.7), "mouth"))
        for side_ in (-1, 1):                                           # fangs
            for fx in (0.62, 0.85):
                polys.append(([hp(fx - 0.05, side_ * 0.15, -0.08), hp(fx + 0.05, side_ * 0.15, -0.08),
                               hp(fx, side_ * 0.15, -0.30)], HORN, "flat"))
    for side_ in (-1, 1):
        polys.append(([hp(-0.12, side_ * 0.2, 0.44), hp(0.12, side_ * 0.28, 0.36), hp(-0.5, side_ * 0.42, 0.80),
                       hp(-1.05, side_ * 0.46, 0.92), hp(-0.5, side_ * 0.36, 0.62)], HORN, "flat"))
        polys.append(([hp(-0.3, side_ * 0.35, 0.16), hp(-0.1, side_ * 0.42, 0.10), hp(-0.8, side_ * 0.66, 0.36)],
                      HORN, "flat"))
        if eyes > 0.25:
            balls.append((*hp(0.33, side_ * 0.31, 0.19), 0.085 * min(1.0, 0.4 + eyes * 0.6), "eye"))

    # legs
    for i, chain in enumerate(pose["legs"]):
        thick = (0.36, 0.25, 0.18, 0.17) if i < 2 else (0.52, 0.36, 0.21, 0.19)
        for j in range(3):
            a, b = chain[j], chain[j + 1]
            m = 4 if j < 2 else 3
            for k in range(m):
                t = k / m
                q = a + (b - a) * t
                balls.append((q[0], q[1], q[2], thick[j] + (thick[j + 1] - thick[j]) * t, "leg"))
        fx, fy, fz = chain[3]
        balls.append((fx, fy, fz, thick[3], "leg"))
        balls.append((fx + 0.16, fy, fz - 0.02, thick[3] * 0.85, "leg"))
        for c in (-0.13, 0.0, 0.13):
            polys.append(([(fx + 0.2, fy + c - 0.05, fz + 0.04), (fx + 0.2, fy + c + 0.05, fz + 0.04),
                           (fx + 0.52, fy + c * 1.5, fz - 0.12)], HORN, "flat"))

    # wings: scalloped membranes stretched between the fingers
    for (s, e, w, f1, f2, f3, root) in pose["wings"]:
        def dip(a, b, k=0.24):
            return (a + b) / 2 * (1 - k) + w * k
        polys.append(([s, e, w, root], MEMBRANE, "membrane"))
        polys.append(([w, f3, (f3 + root) / 2 * 0.86 + e * 0.14, root], MEMBRANE, "membrane"))
        polys.append(([w, f1, dip(f1, f2), f2], MEMBRANE, "membrane"))
        polys.append(([w, f2, dip(f2, f3), f3], MEMBRANE, "membrane"))
        for a, b, wide in ((s, e, 0.30), (e, w, 0.22), (w, f1, 0.11), (w, f2, 0.09), (w, f3, 0.09)):
            bones.append((a, b, wide))
        polys.append(([w + (0.1, 0, 0.08), w + (-0.1, 0, 0.08), w + (0.4, 0, 0.42)], HORN, "flat"))
    return balls, polys, bones


def paint_dragon(anim, d, renderer, cam):
    """The dragon as the camera sees it: a :class:`ScreenSprite`, or None when out of view."""
    lift = LIFT + 0.9 * round(d.shine * 8) / 8
    tone = tuple(round(t + (1.0 - t) * lift, 3) for t in renderer.light.tone)
    hide, size = (d.hide or VYRMATHAX).toned(tone), d.size
    balls, polys, bones = build_model(anim.pose, hide)
    W, H = renderer.w, renderer.h
    f = renderer.focal(cam)

    # every point of the model in one array: body -> world -> camera
    pts = [b[:3] for b in balls]
    for (q, _, _) in polys:
        pts.extend(q)
    for (a, b, _) in bones:
        pts += [a, b]
    P = np.array(pts, float) * size
    bx, by, bz = tilt(P[:, 0], P[:, 1], P[:, 2], d.pitch, d.roll)
    c, s = math.cos(d.yaw), math.sin(d.yaw)
    rx, ry, rz = d.x + bx * c - by * s - cam.x, d.y + bx * s + by * c - cam.y, d.z + bz - cam.z
    cy, sy = math.cos(cam.yaw), math.sin(cam.yaw)
    cp, sp = math.cos(cam.pitch), math.sin(cam.pitch)
    ahead = rx * cy + ry * sy
    depth = ahead * cp + rz * sp
    if depth.max() < NEAR or depth.min() > renderer.max_dist:
        return None
    k = f / np.maximum(depth, NEAR)
    sx = W / 2 + (-rx * sy + ry * cy) * k
    sy_ = H / 2 - (rz * cp - ahead * sp) * k
    seen = depth > NEAR

    # the part of the screen it covers
    nb = len(balls)
    rad = np.array([b[3] for b in balls]) * size
    pad = np.zeros(len(P))
    pad[:nb] = rad * k[:nb] * 1.1
    pad[nb:] = 0.12 * size * k[nb:]
    x0 = max(0, int(math.floor((sx - pad)[seen].min())) - 1)
    x1 = min(W, int(math.ceil((sx + pad)[seen].max())) + 2)
    y0 = max(0, int(math.floor((sy_ - pad)[seen].min())) - 1)
    y1 = min(H, int(math.ceil((sy_ + pad)[seen].max())) + 2)
    if x0 >= x1 or y0 >= y1:
        return None
    w, h = x1 - x0, y1 - y0
    ss = 2 if w * h < 0.55 * W * H else 1               # smooth edges, except when it fills the view
    colour = pygame.Surface((w * ss, h * ss), pygame.SRCALPHA, 32, ARGB)
    zmap = pygame.Surface((w, h), 0, 32)
    X, Y = (sx - x0) * ss, (sy_ - y0) * ss
    Zx, Zy = sx - x0, sy_ - y0

    # sunlight and "down" as directions on the screen
    lx = -LIGHT[0] * sy + LIGHT[1] * cy
    la = LIGHT[0] * cy + LIGHT[1] * sy
    ly = -(LIGHT[2] * cp - la * sp)
    ll = math.hypot(lx, ly) + 1e-9
    lx, ly = lx / ll, ly / ll
    world_light = LIGHT / np.linalg.norm(LIGHT)

    # painter's order; a neck that runs along the picture is painted from the shoulders to the head, or its nearest ball would stick out
    order = depth[:nb].tolist()
    n = sum(b[4] == "body" for b in balls)
    for i in range(SHOULDERS + 1, n):
        if order[i] > order[i - 1]:
            if depth[i] - depth[i - 1] > 0.6 * math.dist(pts[i], pts[i - 1]) * size:
                break
            order[i] = order[i - 1] - 0.001
    items = [(order[i], 0, i, i) for i in range(nb) if seen[i]]
    groups = [(1, i, len(q)) for i, (q, _, _) in enumerate(polys)] + [(2, i, 2) for i in range(len(bones))]
    sizes = np.array([m for _, _, m in groups])
    starts = nb + np.cumsum(sizes) - sizes
    whole = np.logical_and.reduceat(seen, starts)
    mean = np.add.reduceat(depth, starts) / sizes
    for (what, i, _), j, ok, z in zip(groups, starts.tolist(), whole.tolist(), mean.tolist()):
        if ok:
            items.append((z - 0.03 if what == 2 else z, what, i, j))
    items.sort(key=lambda it: -it[0])

    # the part of the back that is nearest: no rim, or it would look like a ball stuck to the body
    crown = {i for i in range(1, n - 1) if order[i] <= order[i - 1] and order[i] <= order[i + 1]}

    # how the light falls on each piece of the wings
    wings = [(i, j) for _, what, i, j in items if what == 1 and polys[i][2] == "membrane"]
    lit = {}
    if wings:
        at = np.array([j for _, j in wings])
        nrm = np.cross(P[at + 1] - P[at], P[at + 2] - P[at])
        nrm /= np.linalg.norm(nrm, axis=1)[:, None] + 1e-9
        turned = np.stack([nrm[:, 0] * c - nrm[:, 1] * s, nrm[:, 0] * s + nrm[:, 1] * c, nrm[:, 2]], 1)
        lit = dict(zip((i for i, _ in wings), np.abs(turned @ world_light).tolist()))
    X, Y, Zx, Zy, k, rad = (a.tolist() for a in (X, Y, Zx, Zy, k, rad))     # plain numbers are quicker one by one
    grain = max(1, ss)

    circle, polygon = pygame.draw.circle, pygame.draw.polygon
    glow = 0.5 + 0.5 * math.sin(anim.t * 5.0)
    for z, what, i, j in items:
        zi = max(1, int(z * DEPTH_UNIT))
        if what == 0:
            kind = balls[i][4]
            px, py = X[j], Y[j]
            r = max(1.0, rad[i] * k[j] * ss)
            rz_ = max(1.0, rad[i] * k[j])
            if r > 4000 or z < 0.7 + rad[i] * 0.5:
                continue                        # inside the camera
            circle(zmap, max(1, int((z - rad[i] * 0.5) * DEPTH_UNIT)), (Zx[j], Zy[j]), rz_)
            if kind == "eye":
                circle(colour, hide.glow, (px, py), r * 1.55)
                circle(colour, hide.eye, (px, py), r)
                continue
            if kind == "mouth":
                circle(colour, hide.mouth, (px, py), r)
                circle(colour, _mix(*hide.fire, glow), (px, py), r * 0.55)
                continue
            dark, base, light, belly = hide.ball[kind]
            if i in crown:
                circle(colour, base, (px, py), r)
            else:
                circle(colour, dark, (px, py), r)
                circle(colour, base, (px + lx * r * 0.14, py + ly * r * 0.14), r * 0.84)
            if kind == "body" and rad[i] > 0.22 * size and i < n - 1 and i not in crown:
                circle(colour, belly, (px, py + r * 0.6), r * 0.36)
            if r < ROUND:
                circle(colour, light, (px + lx * r * 0.4, py + ly * r * 0.4), r * 0.42)
                continue
            steps = min(8, 2 + int(r / 12))                             # from close by: round, not a disc on a disc
            for step in range(1, steps + 1):
                q = step / steps
                circle(colour, _mix(base, light, 0.6 * q), (px + lx * r * (0.14 + 0.3 * q), py + ly * r * (0.14 + 0.3 * q)), r * (0.84 - 0.62 * q))
        elif what == 1:
            q, col, kind = polys[i]
            m = len(q)
            shape = list(zip(X[j:j + m], Y[j:j + m]))
            if max(max(abs(a), abs(b)) for a, b in shape) > 12000:
                continue
            if kind == "membrane":
                col = _shade(col, 0.52 + 0.62 * lit[i])
            polygon(colour, col, shape)
            if kind == "membrane":
                polygon(colour, _shade(col, 0.72), shape, grain)
            polygon(zmap, zi, list(zip(Zx[j:j + m], Zy[j:j + m])))
        else:
            wide = bones[i][2] * size
            for a, b in ((j, j + 1),):
                ra = max(1.0, wide * 0.5 * k[a])
                rb = max(1.0, wide * 0.38 * k[b])
                ax, ay, bx_, by_ = X[a], Y[a], X[b], Y[b]
                if max(abs(ax), abs(ay), abs(bx_), abs(by_)) > 12000:
                    continue
                dx, dy = bx_ - ax, by_ - ay
                ln = math.hypot(dx, dy) + 1e-6
                nx, ny = -dy / ln, dx / ln
                quad = [(ax + nx * ra * ss, ay + ny * ra * ss), (bx_ + nx * rb * ss, by_ + ny * rb * ss),
                        (bx_ - nx * rb * ss, by_ - ny * rb * ss), (ax - nx * ra * ss, ay - ny * ra * ss)]
                polygon(colour, hide.bone, quad)
                circle(colour, hide.bone, (ax, ay), ra * ss)
                circle(colour, hide.bone, (bx_, by_), rb * ss)
                pygame.draw.line(colour, hide.bone_light, (ax + lx * ra * ss * 0.4, ay + ly * ra * ss * 0.4),
                                 (bx_ + lx * rb * ss * 0.4, by_ + ly * rb * ss * 0.4), max(1, int(rb * ss * 0.6)))
                polygon(zmap, zi, [(u / ss, v / ss) for u, v in quad])
    if ss > 1:
        # pre-fill the transparent parts so that the edges do not fade to black
        colour = pygame.transform.smoothscale(colour, (w, h))
    px = pygame.surfarray.array2d(colour).view(np.uint32)               # 0xAARRGGBB
    dep = pygame.surfarray.array2d(zmap).astype(np.float32) / DEPTH_UNIT
    alpha = px >> 24
    on = (alpha > 110) & (dep > 0)
    if ss > 1:
        # colours at the edges are mixed with the empty background: undo that
        edge = np.nonzero(on & (alpha < 250))
        rgb = unpack(px[edge]).astype(np.float32) * (255.0 / alpha[edge])[:, None]
        px[edge] = pack(np.minimum(255, rgb).astype(np.uint8))
    return ScreenSprite(d.x, d.y, d.z + 2.0, x0, y0, np.where(on, px | OPAQUE, 0).astype(np.uint32), dep,
                        flash=d.hit_flash * 0.55, tag=d)


def build_dragon_portrait(hide: Hide, size: int) -> pygame.Surface:
    """The head of a dragon in profile, for the conversation window."""
    k = 3                                                # drawn large, for smooth edges
    s = pygame.Surface((150 * k, 150 * k))
    skin = hide.skin
    for y in range(150 * k):
        pygame.draw.line(s, _mix((70, 60, 84), (214, 150, 118), y / (150 * k)), (0, y), (150 * k, y))

    def P(*pts):
        return [(x * k, y * k) for x, y in pts]

    def poly(colour, *pts):
        pygame.draw.polygon(s, colour, P(*pts))
    dark = _shade(skin["body"], 0.62)
    poly(dark, (150, 62), (112, 46), (96, 74), (104, 112), (128, 150), (150, 150))                    # neck
    poly(skin["body"], (150, 74), (116, 56), (104, 80), (114, 112), (138, 150), (150, 150))
    poly(skin["belly"], (104, 104), (112, 104), (142, 150), (122, 150))
    for i in range(4):                                                                               # spikes
        x, y = 116 + 10 * i, 46 + 7 * i
        poly(skin["spike"], (x - 5, y + 5), (x + 7, y - 13), (x + 9, y + 9))
    poly(_shade(skin["horn"], 0.72), (92, 50), (128, 14), (138, 12), (108, 58))                       # horns
    poly(skin["horn"], (92, 48), (124, 18), (136, 12), (102, 54))
    poly(dark, (18, 84), (30, 66), (62, 48), (92, 42), (112, 54), (114, 86), (96, 106), (64, 104), (28, 98))
    poly(skin["body"], (18, 82), (32, 66), (62, 50), (90, 45), (108, 56), (108, 80), (84, 88), (40, 90))
    poly(skin["light"], (34, 68), (62, 52), (88, 48), (96, 54), (66, 60), (40, 74))
    poly(skin["jaw"], (30, 98), (66, 102), (96, 100), (90, 112), (60, 112), (36, 106))                # the jaw
    pygame.draw.lines(s, _shade(skin["body"], 0.35), False, P((20, 88), (42, 94), (70, 92), (94, 96)), 2 * k)
    for x, y in ((28, 90), (38, 92), (48, 93), (58, 92), (68, 91), (78, 92)):
        poly((244, 238, 222), (x, y), (x + 5, y), (x + 2, y + 6))
    pygame.draw.circle(s, _shade(skin["body"], 0.3), (27 * k, 78 * k), 3 * k)                         # nostril
    poly(_shade(skin["body"], 0.4), (66, 66), (76, 57), (92, 60), (86, 72), (72, 73))                 # eye
    pygame.draw.circle(s, hide.fires["glow"], (79 * k, 66 * k), 6 * k)
    pygame.draw.circle(s, hide.fires["eye"], (79 * k, 66 * k), int(4.6 * k))
    poly((12, 12, 18), (79, 61), (81, 66), (79, 71), (77, 66))
    rng = np.random.default_rng(4)                                                                   # scales
    for x, y in rng.uniform((40, 52), (142, 140), (260, 2)):
        c = s.get_at((int(x * k), int(y * k)))[:3]
        if c in (skin["body"], dark):
            pygame.draw.arc(s, _shade(c, 0.8), (int((x - 3) * k), int((y - 3) * k), 6 * k, 5 * k), math.pi, 2 * math.pi, k)
    return pygame.transform.smoothscale(s, (size, size))
