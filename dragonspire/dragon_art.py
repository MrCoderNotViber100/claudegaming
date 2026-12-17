"""Vyrmathax's sprites, rendered from a tiny 3D model.

The dragon is described as body-frame primitives (x forward, y to its right, z up,
metres): a spine of overlapping spheres, legs, horned head, and membrane wings.
Each pose is projected orthographically from 5 view angles (front ... back) and
painted back-to-front into a billboard; the left-side views are mirror images.
"""

from __future__ import annotations

import math

import pygame

from .renderer import SpriteImage

PX_PER_M = 22          # final sprite resolution
SS = 2                 # supersampling while drawing

BODY = (112, 26, 22)
BODY_HI = (176, 56, 38)
BODY_DK = (64, 14, 12)
BELLY = (214, 132, 62)
MEMBRANE = (128, 36, 30)
BONE = (58, 14, 12)
HORN = (226, 206, 168)
EYE = (255, 214, 70)
MOUTH = (255, 150, 40)

VIEW_ANGLES = [0, 45, 90, 135, 180]       # degrees: camera direction in the dragon's frame
FRAMES = ["stand", "roar", "breath", "fly_up", "fly_mid", "fly_down", "stunned", "dead"]


def _lerp(a, b, t):
    return a + (b - a) * t


def _mix(c0, c1, t):
    return tuple(int(_lerp(a, b, t)) for a, b in zip(c0, c1))


def _shade(c, k):
    return tuple(max(0, min(255, int(v * k))) for v in c)


# ------------------------------------------------------------------ the model
def _catmull(points, step=0.14):
    """Densify (x, z, r) control points along a Catmull-Rom spline."""
    out = []
    pts = [points[0]] + list(points) + [points[-1]]
    for i in range(1, len(pts) - 2):
        p0, p1, p2, p3 = pts[i - 1], pts[i], pts[i + 1], pts[i + 2]
        seg = math.hypot(p2[0] - p1[0], p2[1] - p1[1])
        n = max(1, int(seg / step))
        for k in range(n):
            t = k / n
            t2, t3 = t * t, t * t * t
            v = []
            for j in range(3):
                v.append(0.5 * (2 * p1[j] + (-p0[j] + p2[j]) * t + (2 * p0[j] - 5 * p1[j] + 4 * p2[j] - p3[j]) * t2
                                + (-p0[j] + 3 * p1[j] - 3 * p2[j] + p3[j]) * t3))
            out.append(tuple(v))
    out.append(points[-1])
    return out


def _pose(name: str) -> dict:
    """Control points for a pose."""
    lift = {"fly_up": 1.5, "fly_mid": 0.1, "fly_down": -1.3}.get(name, 0.0)
    flying = name.startswith("fly")
    lying = name in ("stunned", "dead")
    jaw = 0.0
    if flying:
        spine = [(-6.9, 2.0, 0.12), (-5.8, 2.05, 0.22), (-4.7, 2.1, 0.32), (-3.6, 2.15, 0.45), (-2.5, 2.2, 0.65),
                 (-1.5, 2.2, 0.95), (-0.5, 2.25, 1.15), (0.5, 2.3, 1.15), (1.3, 2.45, 0.95), (2.0, 2.7, 0.7),
                 (2.6, 2.9, 0.55), (3.1, 3.0, 0.48)]
        head = (3.55, 3.05, 0.0)
        legs = {"front": [(0.7, 0.75, 1.8), (0.4, 0.85, 1.3), (0.0, 0.85, 1.15)],
                "hind": [(-1.5, 0.85, 1.9), (-2.1, 0.95, 1.45), (-2.9, 0.85, 1.35)]}
        S, T = (0.3, 0.9, 2.9), (-2.0, 1.0, 2.4)
        E = (-0.4, 3.4, 3.4 + lift * 0.8)
        W = (-0.9, 5.8, 3.2 + lift * 1.8)
        F1, F2, F3 = (-1.7, 7.7, 2.6 + lift * 2.3), (-3.0, 6.7, 1.9 + lift * 2.0), (-3.6, 4.6, 1.8 + lift * 1.2)
        if name == "fly_down":
            F3 = (-3.4, 4.6, 1.9 + lift * 1.0)
    elif lying:
        spine = [(-6.7, 0.25, 0.12), (-5.7, 0.35, 0.22), (-4.6, 0.5, 0.32), (-3.6, 0.7, 0.45), (-2.6, 1.0, 0.65),
                 (-1.6, 1.25, 0.95), (-0.5, 1.4, 1.1), (0.5, 1.4, 1.1), (1.4, 1.3, 0.9), (2.1, 1.1, 0.65),
                 (2.7, 0.95, 0.55), (3.2, 0.9, 0.48)]
        head = (3.65, 0.85, -0.2 if name == "dead" else 0.0)
        legs = {"front": [(0.7, 0.9, 0.9), (1.2, 1.5, 0.4), (1.7, 1.6, 0.2)],
                "hind": [(-1.6, 0.95, 0.9), (-1.0, 1.6, 0.45), (-1.5, 1.9, 0.2)]}
        S, T = (0.3, 0.9, 1.8), (-2.0, 1.0, 1.2)
        if name == "dead":
            E, W = (-0.3, 3.0, 1.0), (-0.8, 5.0, 0.35)
            F1, F2, F3 = (-1.6, 6.9, 0.12), (-3.1, 6.0, 0.1), (-3.6, 4.2, 0.12)
        else:
            E, W = (-0.6, 1.7, 2.9), (-1.6, 1.6, 3.2)
            F1, F2, F3 = (-3.6, 1.8, 2.4), (-3.9, 1.7, 1.4), (-3.2, 1.5, 0.8)
        jaw = 0.25 if name == "dead" else 0.0
    else:
        spine = [(-6.6, 0.55, 0.12), (-5.8, 0.65, 0.22), (-4.9, 0.85, 0.32), (-4.0, 1.15, 0.45), (-3.1, 1.5, 0.62),
                 (-2.2, 1.85, 0.85), (-1.4, 2.1, 1.05), (-0.5, 2.25, 1.2), (0.4, 2.35, 1.2), (1.2, 2.6, 1.0)]
        if name == "roar":
            spine += [(1.7, 3.3, 0.75), (2.0, 4.1, 0.6), (2.3, 4.8, 0.52), (2.6, 5.3, 0.48)]
            head = (2.95, 5.6, 0.55)
            jaw = 0.55
        elif name == "breath":
            spine += [(1.9, 2.9, 0.75), (2.5, 3.1, 0.6), (3.1, 3.0, 0.52), (3.5, 2.85, 0.48)]
            head = (3.95, 2.7, -0.25)
            jaw = 0.5
        else:
            spine += [(1.8, 3.1, 0.75), (2.2, 3.6, 0.6), (2.6, 4.1, 0.52), (3.0, 4.35, 0.48)]
            head = (3.4, 4.45, 0.0)
        legs = {"front": [(0.7, 0.75, 2.0), (0.9, 0.95, 1.1), (1.15, 0.95, 0.25)],
                "hind": [(-1.5, 0.85, 1.9), (-0.9, 1.05, 1.0), (-1.4, 1.0, 0.25)]}
        S, T = (0.4, 0.9, 3.0), (-1.8, 1.0, 2.5)
        if name == "roar":
            E, W = (-0.4, 2.6, 4.9), (-1.2, 4.2, 5.6)
            F1, F2, F3 = (-2.4, 5.4, 4.8), (-3.4, 4.6, 3.4), (-3.4, 3.0, 2.6)
        else:
            E, W = (-0.6, 1.6, 4.3), (-1.6, 1.4, 4.9)
            F1, F2, F3 = (-3.6, 1.5, 4.2), (-3.8, 1.3, 3.2), (-3.2, 1.15, 2.4)
    return {"spine": spine, "head": head, "legs": legs, "jaw": jaw,
            "wing": (S, E, W, F1, F2, F3, T), "flying": flying, "lying": lying, "name": name}


def _primitives(pose: dict) -> list:
    """Body-frame primitives: ("sphere", (x,y,z), r, kind) and ("poly", [pts], colour, kind)."""
    prims = []
    spine = _catmull([(x, z, r) for (x, z, r) in pose["spine"]])
    for i, (x, z, r) in enumerate(spine):
        prims.append(("sphere", (x, 0.0, z), r, "body"))
        # dorsal spikes
        if i % 4 == 0 and r > 0.2:
            h = 0.25 + r * 0.45
            prims.append(("poly", [(x + 0.18, 0.0, z + r * 0.85), (x - 0.22, 0.0, z + r * 0.85),
                                   (x - 0.32, 0.0, z + r + h)], BODY_DK, "spike"))
    # tail blade
    tx, tz, _ = pose["spine"][0]
    prims.append(("poly", [(tx + 0.5, 0.0, tz + 0.15), (tx - 0.7, 0.0, tz + 0.55), (tx - 0.4, 0.0, tz - 0.35)],
                  BODY_DK, "spike"))
    # head
    hx, hz, tilt = pose["head"]
    ct, st = math.cos(tilt), math.sin(tilt)

    def hp(dx, dy, dz):            # head-local -> body (tilt about the y axis)
        return (hx + dx * ct - dz * st, dy, hz + dx * st + dz * ct)

    prims.append(("sphere", hp(-0.05, 0, 0.05), 0.52, "body"))
    for k in range(6):
        t = k / 5
        prims.append(("sphere", hp(0.25 + 0.6 * t, 0, 0.02 - 0.1 * t), 0.42 - 0.17 * t, "body"))
    ja = pose["jaw"]
    cj, sj = math.cos(-ja), math.sin(-ja)
    for k in range(5):
        t = k / 4
        dx, dz = 0.2 + 0.65 * t, -0.25
        prims.append(("sphere", hp(-0.1 + dx * cj - dz * sj, 0, -0.05 + dx * sj + dz * cj), 0.3 - 0.12 * t, "jaw"))
    if ja > 0.2:
        prims.append(("sphere", hp(0.45, 0, -0.2), 0.22, "mouth"))
    for side in (-1, 1):
        prims.append(("poly", [hp(-0.15, side * 0.22, 0.42), hp(0.1, side * 0.28, 0.38),
                               hp(-0.85, side * 0.45, 0.95)], HORN, "horn"))
        prims.append(("poly", [hp(-0.3, side * 0.35, 0.2), hp(-0.1, side * 0.4, 0.15),
                               hp(-0.75, side * 0.62, 0.45)], HORN, "horn"))
        prims.append(("sphere", hp(0.32, side * 0.27, 0.2), 0.085, "eye"))
    # legs
    for (seg, pts) in pose["legs"].items():
        for side in (-1, 1):
            chain = [(x, side * y, z) for (x, y, z) in pts]
            for i in range(len(chain) - 1):
                a, b = chain[i], chain[i + 1]
                ra = (0.5 if seg == "hind" else 0.38) * (1.0 - 0.35 * i)
                for k in range(5):
                    t = k / 4
                    prims.append(("sphere", tuple(_lerp(a[j], b[j], t) for j in range(3)), ra * (1 - 0.25 * t), "body"))
            fx, fy, fz = chain[-1]
            for c in (-0.12, 0.0, 0.12):
                prims.append(("poly", [(fx + 0.15, fy + c - 0.05, fz), (fx + 0.15, fy + c + 0.05, fz),
                                       (fx + 0.45, fy + c, fz - 0.12)], HORN, "claw"))
    # wings
    S, E, W, F1, F2, F3, T = pose["wing"]
    for side in (-1, 1):
        def m(p):
            return (p[0], side * p[1], p[2])
        s_, e_, w_, f1, f2, f3, t_ = (m(p) for p in (S, E, W, F1, F2, F3, T))
        prims.append(("poly", [s_, e_, w_, f3, t_], MEMBRANE, "membrane"))
        prims.append(("poly", [w_, f1, f2], MEMBRANE, "membrane"))
        prims.append(("poly", [w_, f2, f3], MEMBRANE, "membrane"))
        for a, b, wdt in ((s_, e_, 0.2), (e_, w_, 0.16), (w_, f1, 0.08), (w_, f2, 0.07), (w_, f3, 0.07)):
            prims.append(("bone", a, b, wdt))
        prims.append(("poly", [(w_[0] + 0.1, w_[1], w_[2] + 0.1), (w_[0] - 0.1, w_[1], w_[2] + 0.1),
                               (w_[0] + 0.35, w_[1], w_[2] + 0.45)], HORN, "claw"))
    return prims


# ------------------------------------------------------------------ drawing
LIGHT = (0.35, -0.45, 0.82)


def _render(pose_name: str, view_deg: float):
    """Paint one pose from one direction. Returns (surface, z_bottom, z_top, half_width) in metres."""
    pose = _pose(pose_name)
    prims = _primitives(pose)
    phi = math.radians(view_deg)
    cx_, cy_ = math.cos(phi), math.sin(phi)
    right = (cy_, -cx_)

    def proj(p):
        return p[0] * right[0] + p[1] * right[1], p[2], p[0] * cx_ + p[1] * cy_   # sx, up, nearness

    # bounds
    xs, zs = [], []
    for pr in prims:
        if pr[0] == "sphere":
            sx, up, _ = proj(pr[1])
            xs += [abs(sx) + pr[2]]
            zs += [up - pr[2], up + pr[2]]
        elif pr[0] == "poly":
            for p in pr[1]:
                sx, up, _ = proj(p)
                xs.append(abs(sx))
                zs.append(up)
        else:
            for p in (pr[1], pr[2]):
                sx, up, _ = proj(p)
                xs.append(abs(sx) + 0.1)
                zs.append(up)
    half = max(xs) + 0.15
    zb, zt = min(zs) - 0.1, max(zs) + 0.15
    k = PX_PER_M * SS
    W, H = int(math.ceil(half * 2 * k)), int(math.ceil((zt - zb) * k))
    surf = pygame.Surface((W, H), pygame.SRCALPHA)

    def to_px(p):
        sx, up, _ = proj(p)
        return (W / 2 + sx * k, H - (up - zb) * k)

    items = []
    for pr in prims:
        if pr[0] == "sphere":
            items.append((proj(pr[1])[2], pr))
        elif pr[0] == "poly":
            items.append((sum(proj(p)[2] for p in pr[1]) / len(pr[1]), pr))
        else:
            items.append(((proj(pr[1])[2] + proj(pr[2])[2]) / 2 + 0.02, pr))
    items.sort(key=lambda it: it[0])            # far (small nearness) first

    lx, ly = -0.55, -0.75                       # screen-space highlight direction
    for _, pr in items:
        if pr[0] == "sphere":
            _, c, r, kind = pr
            px, py = to_px(c)
            rr = max(1.0, r * k)
            if kind == "eye":
                pygame.draw.circle(surf, (255, 120, 30), (px, py), rr * 1.6)
                pygame.draw.circle(surf, EYE, (px, py), rr)
                continue
            if kind == "mouth":
                pygame.draw.circle(surf, MOUTH, (px, py), rr)
                pygame.draw.circle(surf, (255, 230, 150), (px, py), rr * 0.5)
                continue
            base = BODY_DK if kind == "jaw" else BODY
            pygame.draw.circle(surf, _shade(base, 0.8), (px, py), rr)
            if kind == "body" and r > 0.3:
                pygame.draw.circle(surf, _mix(BELLY, base, 0.25), (px - lx * rr * 0.2, py + rr * 0.42), rr * 0.55)
            pygame.draw.circle(surf, base, (px + lx * rr * 0.12, py + ly * rr * 0.12), rr * 0.82)
            pygame.draw.circle(surf, BODY_HI, (px + lx * rr * 0.35, py + ly * rr * 0.35), rr * 0.42)
        elif pr[0] == "poly":
            _, pts, col, kind = pr
            if kind == "membrane":
                a, b, c = pts[0], pts[1], pts[2]
                u = [b[i] - a[i] for i in range(3)]
                v = [c[i] - a[i] for i in range(3)]
                n = (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])
                nl = math.sqrt(sum(q * q for q in n)) or 1.0
                lit = abs(sum(n[i] * LIGHT[i] for i in range(3))) / nl
                facing = abs(n[0] * cx_ + n[1] * cy_) / nl
                col = _shade(col, 0.55 + 0.45 * lit)
                col = _mix(col, (70, 18, 16), 0.35 * (1 - facing))
            ppx = [to_px(p) for p in pts]
            pygame.draw.polygon(surf, col, ppx)
            if kind == "membrane":
                pygame.draw.polygon(surf, _shade(col, 0.7), ppx, max(1, SS))
        else:
            _, a, b, wdt = pr
            pygame.draw.line(surf, BONE, to_px(a), to_px(b), max(2, int(wdt * k)))
    small = pygame.transform.smoothscale(surf, (max(1, W // SS), max(1, H // SS)))
    return small, zb, zt, half


class DragonSprite:
    """One rendered frame: the image plus its placement relative to the dragon's feet."""

    def __init__(self, image: SpriteImage, z_bottom: float, height: float, width: float):
        self.image = image
        self.z_bottom = z_bottom
        self.height = height
        self.width = width


def build_dragon_sprites(frames=FRAMES) -> dict:
    """{(frame, view_index 0..7): DragonSprite}; views 5..7 mirror 3..1."""
    out = {}
    for fr in frames:
        for vi, deg in enumerate(VIEW_ANGLES):
            surf, zb, zt, half = _render(fr, deg)
            img = SpriteImage.from_surface(surf)
            ds = DragonSprite(img, zb, zt - zb, half * 2)
            out[(fr, vi)] = ds
            if 0 < vi < 4:
                out[(fr, 8 - vi)] = DragonSprite(img.flipped(), zb, zt - zb, half * 2)
    return out


def view_index(dragon_yaw: float, dragon_x: float, dragon_y: float, cam_x: float, cam_y: float) -> int:
    """Which of the 8 views the camera sees (0 = facing the camera, 4 = from behind)."""
    vx, vy = cam_x - dragon_x, cam_y - dragon_y
    f = (math.cos(dragon_yaw), math.sin(dragon_yaw))
    r = (-f[1], f[0])
    phi = math.atan2(vx * r[0] + vy * r[1], vx * f[0] + vy * f[1])
    return int(round(phi / (math.pi / 4))) % 8


def billboard_point(origin_x: float, origin_y: float, point, cam_x: float, cam_y: float):
    """Where a 3D point of the model appears on the dragon's billboard.

    The sprites are orthographic renders placed on a plane through the dragon's origin and
    facing the camera, so a point's depth along the view direction is flattened onto that
    plane while its sideways offset and height are kept.  Effects that must line up with
    the drawing (fire leaving the drawn mouth) start from here.
    """
    px, py, pz = point
    vx, vy = origin_x - cam_x, origin_y - cam_y
    n = math.hypot(vx, vy)
    if n < 1e-6:
        return px, py, pz
    vx, vy = vx / n, vy / n
    ox, oy = px - origin_x, py - origin_y
    along = ox * vx + oy * vy
    return origin_x + ox - along * vx, origin_y + oy - along * vy, pz


def _to_surface(img: SpriteImage) -> pygame.Surface:
    s = pygame.Surface((img.w, img.h), pygame.SRCALPHA)
    rgb = pygame.surfarray.pixels3d(s)
    rgb[:] = img.rgb
    del rgb
    a = pygame.surfarray.pixels_alpha(s)
    a[:] = img.mask * 255
    del a
    return s


def contact_sheet(sprites: dict, frames=FRAMES) -> pygame.Surface:
    """All frames x 8 views on one sheet (for checking the art)."""
    cell_w = max(s.image.w for s in sprites.values()) + 8
    cell_h = max(s.image.h for s in sprites.values()) + 8
    sheet = pygame.Surface((cell_w * 8, cell_h * len(frames)))
    sheet.fill((96, 120, 150))
    for row, fr in enumerate(frames):
        for vi in range(8):
            s = sprites[(fr, vi)]
            sheet.blit(_to_surface(s.image), (vi * cell_w + 4, row * cell_h + cell_h - 4 - s.image.h))
    return sheet
