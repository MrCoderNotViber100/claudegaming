"""Procedural 'paper doll' art for townsfolk: billboard views of any pose, and portraits.

``npc_anim`` says where the joints are; this module dresses them.  People are drawn with
pygame primitives at high resolution on a canvas with room for raised arms and tools,
scaled down smoothly and cropped.  A style dict picks skin, hair, beard, headwear,
clothing, colours and a held prop.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace

import pygame

from .npc_anim import ACTIONS, H_U, Arm, _dir, layout, skeleton
from .sprites import SpriteImage, SpriteInstance

W_U = 32                       # width of a standing person; the middle is x = 16
OX, OY = 64, 56                # room beside and above the person for arms and tools
CANVAS = (W_U + 2 * OX, H_U + OY + 4)
DRAW_SCALE = 4
SPRITE_SCALE = 2               # pixels per unit in the finished sprite
POLES = ("staff", "spear")

SKIN = {"fair": (236, 200, 170), "rosy": (230, 182, 156), "tan": (204, 150, 108),
        "brown": (150, 100, 70), "dark": (104, 68, 48), "pale": (240, 214, 192)}
WOOD, WOOD_DARK, IRON, STEEL = (138, 98, 60), (96, 66, 40), (126, 128, 136), (206, 212, 222)


def _c(c, f=1.0, add=0):
    return tuple(max(0, min(255, int(v * f + add))) for v in c[:3])


def _skin(st):
    skin = st.get("skin", "fair")
    return SKIN.get(skin, SKIN["fair"]) if isinstance(skin, str) else skin


class _Pen:
    def __init__(self, surf, s):
        self.surf = surf
        self.s = s
        self.ow = max(1, int(round(s * 0.42)))
        self.xs, self.ys = [], []          # everything drawn so far lies about these

    def p(self, x, y):
        x, y = (x + OX) * self.s, (y + OY) * self.s
        self.xs.append(x)
        self.ys.append(y)
        return x, y

    def poly(self, col, pts, outline=True):
        pp = [self.p(x, y) for x, y in pts]
        pygame.draw.polygon(self.surf, col, pp)
        if outline:
            pygame.draw.polygon(self.surf, _c(col, 0.5), pp, self.ow)

    def ellipse(self, col, cx, cy, w, h, outline=True):
        r = pygame.Rect(0, 0, max(1, int(w * self.s)), max(1, int(h * self.s)))
        r.center = tuple(int(v) for v in self.p(cx, cy))
        pygame.draw.ellipse(self.surf, col, r)
        if outline:
            pygame.draw.ellipse(self.surf, _c(col, 0.5), r, self.ow)

    def circle(self, col, cx, cy, rad, outline=True):
        pygame.draw.circle(self.surf, col, self.p(cx, cy), max(1, rad * self.s))
        if outline:
            pygame.draw.circle(self.surf, _c(col, 0.5), self.p(cx, cy), max(1, rad * self.s), self.ow)

    def line(self, col, a, b, w):
        pygame.draw.line(self.surf, col, self.p(*a), self.p(*b), max(1, int(w * self.s)))

    def limb(self, col, a, b, w, outline=True):
        (x0, y0), (x1, y1) = a, b
        dx, dy = x1 - x0, y1 - y0
        d = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / d * w / 2, dx / d * w / 2
        pts = [(x0 + nx, y0 + ny), (x1 + nx, y1 + ny), (x1 - nx, y1 - ny), (x0 - nx, y0 - ny)]
        self.poly(col, pts, outline)
        self.circle(col, x0, y0, w / 2 * 0.98, False)
        self.circle(col, x1, y1, w / 2 * 0.98, False)

    def rect(self, col, x, y, w, h, outline=True):
        self.poly(col, [(x, y), (x + w, y), (x + w, y + h), (x, y + h)], outline)


# ----------------------------------------------------------- heads
def _face(pen, st, cx, cy, hh, mouth=0.0):
    hair = st.get("brow", st.get("hair", (90, 60, 30)))
    eye_y = cy - hh * 0.02
    for side in (-1, 1):
        ex = cx + side * hh * 0.19
        pen.ellipse((250, 250, 245), ex, eye_y, 2.0, 1.4, False)
        pen.circle(st.get("eyes", (60, 50, 40)), ex, eye_y, 0.62, False)
        pen.line(_c(hair, 0.8), (ex - 1.2, eye_y - 1.5 - st.get("brow_tilt", 0) * side),
                 (ex + 1.2, eye_y - 1.5 + st.get("brow_tilt", 0) * side), 0.55)
    skin = _skin(st)
    pen.line(_c(skin, 0.75), (cx, eye_y + 0.6), (cx + 0.5, eye_y + 2.3), 0.5)
    mouth_y = cy + hh * 0.24
    mood = st.get("mood", "smile")
    if mouth > 0.15:
        pen.ellipse((96, 34, 34), cx, mouth_y, 2.6, 0.8 + 2.0 * mouth, False)
    elif mood == "smile":
        x, y = pen.p(cx - 1.7, mouth_y - 1.6)
        pygame.draw.arc(pen.surf, (130, 60, 50), pygame.Rect(int(x), int(y), int(3.4 * pen.s), int(2.2 * pen.s)),
                        math.pi * 1.1, math.pi * 1.9, max(1, int(0.55 * pen.s)))
    else:
        pen.line((130, 60, 50), (cx - 1.5, mouth_y), (cx + 1.5, mouth_y), 0.55)
    if st.get("blush"):
        for side in (-1, 1):
            pen.ellipse(_c(skin, 0.94, 12), cx + side * hh * 0.25, cy + hh * 0.12, 2.0, 1.2, False)
    beard = st.get("beard")
    if beard:
        bcol = st.get("beard_color", st.get("hair", (90, 60, 30)))
        if beard == "full":
            pen.poly(bcol, [(cx - hh * 0.40, cy + hh * 0.05), (cx + hh * 0.40, cy + hh * 0.05),
                            (cx + hh * 0.32, cy + hh * 0.55), (cx, cy + hh * 0.75),
                            (cx - hh * 0.32, cy + hh * 0.55)])
            pen.ellipse(_c(skin, 0.9), cx, mouth_y - 0.2, 3.4, 1.5, False)
        elif beard == "long":
            pen.poly(bcol, [(cx - hh * 0.40, cy + hh * 0.05), (cx + hh * 0.40, cy + hh * 0.05),
                            (cx + hh * 0.30, cy + hh * 0.9), (cx, cy + hh * 1.35),
                            (cx - hh * 0.30, cy + hh * 0.9)])
            pen.ellipse(_c(skin, 0.9), cx, mouth_y - 0.2, 3.0, 1.3, False)
        elif beard == "goatee":
            pen.poly(bcol, [(cx - 1.6, mouth_y + 0.8), (cx + 1.6, mouth_y + 0.8), (cx, mouth_y + 3.5)])
        if beard in ("full", "long", "mustache", "goatee"):
            pen.poly(bcol, [(cx - 2.6, mouth_y - 0.6), (cx + 2.6, mouth_y - 0.6), (cx + 1.0, mouth_y - 1.7),
                            (cx - 1.0, mouth_y - 1.7)], False)


def _hair_front(pen, st, cx, cy, hh, back):
    style = st.get("hair_style", "short")
    hair = st.get("hair", (90, 60, 30))
    hat = st.get("hat")
    if hat in ("hood", "wimple", "coif"):
        return
    top = cy - hh / 2
    if style == "bald":
        return
    if style == "wild":       # balding with a fringe around the sides
        for side in (-1, 1):
            pen.ellipse(hair, cx + side * hh * 0.40, cy - hh * 0.05, 2.8, hh * 0.45)
        return
    if back:
        pen.ellipse(hair, cx, cy - hh * 0.02, hh * 0.86, hh * 0.98)
        if style in ("long",):
            pen.poly(hair, [(cx - hh * 0.42, cy), (cx + hh * 0.42, cy), (cx + hh * 0.48, cy + hh * 0.95),
                            (cx - hh * 0.48, cy + hh * 0.95)])
        if style == "braid":
            for k in range(5):
                pen.ellipse(_c(hair, 0.95 - 0.04 * (k % 2)), cx, cy + hh * 0.55 + k * 2.4, 3.0, 3.0)
        if style == "bun":
            pen.circle(hair, cx, cy - hh * 0.18, 2.8)
        return
    # front: a cap of hair over the forehead and down the sides
    pen.poly(hair, [(cx - hh * 0.44, cy + hh * 0.05), (cx - hh * 0.46, cy - hh * 0.2),
                    (cx - hh * 0.30, top + 0.3), (cx, top - 0.5), (cx + hh * 0.30, top + 0.3),
                    (cx + hh * 0.46, cy - hh * 0.2), (cx + hh * 0.44, cy + hh * 0.05),
                    (cx + hh * 0.33, cy - hh * 0.22), (cx, cy - hh * 0.30), (cx - hh * 0.33, cy - hh * 0.22)])
    if style == "messy":
        for k in range(-2, 3):
            pen.poly(hair, [(cx + k * 1.8 - 1.0, cy - hh * 0.25), (cx + k * 1.8 + 1.0, cy - hh * 0.25),
                            (cx + k * 1.8 + 0.4, cy - hh * 0.08)], False)
    if style == "bun":
        pen.circle(hair, cx, top + 0.2, 2.6)


def _hat(pen, st, cx, cy, hh, back, mouth=0.0, nod=0.0):
    hat = st.get("hat")
    if not hat:
        return
    col = st.get("hat_color", (90, 70, 50))
    top = cy - hh / 2
    skin = _skin(st)
    if hat in ("hood", "coif", "wimple"):
        outer = col if hat != "wimple" else st.get("veil", (40, 40, 60))
        pen.ellipse(outer, cx, cy + 0.2, hh * 1.04, hh * 1.18)
        pen.poly(outer, [(cx - hh * 0.55, cy + hh * 0.3), (cx + hh * 0.55, cy + hh * 0.3),
                         (cx + hh * 0.62, cy + hh * 0.72), (cx - hh * 0.62, cy + hh * 0.72)])
        if hat == "coif":
            for yy in range(int(top), int(cy + hh * 0.7), 2):
                for xx in range(int(cx - hh * 0.5), int(cx + hh * 0.5) + 1, 2):
                    pen.circle(_c(outer, 0.75), xx + (1 if (yy // 2) % 2 else 0), yy, 0.3, False)
        if not back:
            if hat == "wimple":
                pen.ellipse((240, 240, 236), cx, cy + 0.6, hh * 0.78, hh * 0.92)
            pen.ellipse(skin, cx, cy + 0.5, hh * 0.62, hh * 0.76, False)
            _face(pen, st, cx, cy + 0.5 + nod, hh * 0.86, mouth)
        elif hat == "hood":
            pen.poly(outer, [(cx - 2.2, cy + hh * 0.4), (cx + 2.2, cy + hh * 0.4), (cx, cy + hh * 1.3)])
        return
    if hat == "helmet":
        pen.poly(col, [(cx - hh * 0.50, cy - hh * 0.02), (cx - hh * 0.46, top + 1.6), (cx, top - 1.4),
                       (cx + hh * 0.46, top + 1.6), (cx + hh * 0.50, cy - hh * 0.02)])
        pen.rect(_c(col, 0.8), cx - hh * 0.52, cy - hh * 0.10, hh * 1.04, 1.6)
        if not back:
            pen.rect(_c(col, 0.85), cx - 0.6, cy - hh * 0.1, 1.2, hh * 0.38)
        return
    if hat == "crown":
        gold = st.get("hat_color", (226, 186, 70))
        pts = [(cx - hh * 0.44, top + 3.4)]
        for k in range(5):
            x = cx - hh * 0.44 + k * hh * 0.22
            pts += [(x, top + 0.6), (x + hh * 0.11, top + 2.4)]
        pts += [(cx + hh * 0.44, top + 0.6), (cx + hh * 0.44, top + 3.4)]
        pen.poly(gold, pts)
        if not back:
            pen.circle((200, 30, 40), cx, top + 2.4, 0.8, False)
        return
    if hat == "cap":
        pen.ellipse(col, cx + 0.6, top + 1.2, hh * 0.95, 4.2)
        if st.get("feather"):
            pen.limb(st["feather"], (cx + hh * 0.3, top + 0.8), (cx + hh * 0.75, top - 4.5), 1.3)
        return
    if hat in ("straw", "feathered"):
        pen.ellipse(col, cx, top + 2.2, hh * 1.5, 3.0)
        pen.ellipse(col, cx, top + 0.6, hh * 0.86, 4.8)
        band = st.get("band", _c(col, 0.6))
        pen.rect(band, cx - hh * 0.43, top + 1.0, hh * 0.86, 1.1, False)
        if hat == "feathered":
            pen.limb(st.get("feather", (200, 40, 40)), (cx + hh * 0.2, top + 0.6),
                     (cx + hh * 0.85, top - 5.0), 1.4)
        return
    if hat == "kerchief":
        pen.poly(col, [(cx - hh * 0.47, cy - hh * 0.05), (cx - hh * 0.40, top + 1.0), (cx, top - 0.6),
                       (cx + hh * 0.40, top + 1.0), (cx + hh * 0.47, cy - hh * 0.05),
                       (cx + hh * 0.30, cy - hh * 0.25), (cx - hh * 0.30, cy - hh * 0.25)])
        if back:
            pen.poly(col, [(cx - 1.5, cy + hh * 0.1), (cx + 1.5, cy + hh * 0.1), (cx, cy + hh * 0.55)])
        return


def _side_head(pen, st, hcx, hcy, hh, mouth, nod):
    """Head in profile, looking right."""
    skin = _skin(st)
    pen.ellipse(skin, hcx, hcy, hh * 0.80, hh)
    fy = hcy + nod
    pen.poly(skin, [(hcx + hh * 0.36, fy - 1.0), (hcx + hh * 0.36 + 1.8, fy + 1.5), (hcx + hh * 0.36, fy + 2.0)], False)
    pen.circle(st.get("eyes", (60, 50, 40)), hcx + hh * 0.22, fy - 0.2, 0.6, False)
    if mouth > 0.15:
        pen.ellipse((96, 34, 34), hcx + hh * 0.31, fy + hh * 0.26, 2.0, 0.8 + 1.8 * mouth, False)
    else:
        pen.line((130, 60, 50), (hcx + hh * 0.22, fy + hh * 0.25), (hcx + hh * 0.36, fy + hh * 0.24), 0.5)
    pen.ellipse(_c(skin, 0.9), hcx - hh * 0.05, hcy + 0.4, 2.0, 3.0)
    hair = st.get("hair", (90, 60, 30))
    style = st.get("hair_style", "short")
    hat = st.get("hat")
    beard = st.get("beard")
    if beard:
        bcol = st.get("beard_color", hair)
        long = beard == "long"
        if beard in ("full", "long"):
            pen.poly(bcol, [(hcx - hh * 0.05, hcy + hh * 0.05), (hcx + hh * 0.38, hcy + hh * 0.2),
                            (hcx + hh * 0.30, hcy + hh * (1.2 if long else 0.6)),
                            (hcx + hh * 0.05, hcy + hh * (0.95 if long else 0.5))])
        elif beard in ("goatee", "mustache"):
            pen.rect(bcol, hcx + hh * 0.2, hcy + hh * 0.17, 2.4, 0.9, False)
    if hat in ("hood", "coif", "wimple"):
        outer = st.get("hat_color", (90, 70, 50)) if hat != "wimple" else st.get("veil", (40, 40, 60))
        pen.poly(outer, [(hcx + hh * 0.18, hcy - hh * 0.55), (hcx - hh * 0.5, hcy - hh * 0.45),
                         (hcx - hh * 0.62, hcy + hh * 0.6),
                         (hcx - hh * 0.2 + (2 if hat == "hood" else 0), hcy + hh * 0.75),
                         (hcx + hh * 0.1, hcy + hh * 0.2), (hcx + hh * 0.22, hcy - hh * 0.25)])
        if hat == "wimple":
            pen.poly((240, 240, 236), [(hcx + hh * 0.1, hcy - hh * 0.5), (hcx + hh * 0.28, hcy - hh * 0.42),
                                       (hcx + hh * 0.2, hcy + hh * 0.7), (hcx - hh * 0.05, hcy + hh * 0.7)], False)
        return
    if style == "wild":
        pen.ellipse(hair, hcx - hh * 0.25, hcy - hh * 0.05, 4.0, hh * 0.5)
    elif style != "bald":
        low = 0.6 if style == "long" else 0.12
        pen.poly(hair, [(hcx + hh * 0.30, hcy - hh * 0.40), (hcx, hcy - hh * 0.54), (hcx - hh * 0.40, hcy - hh * 0.36),
                        (hcx - hh * 0.42, hcy + hh * low), (hcx - hh * 0.15, hcy + hh * (low - 0.04)),
                        (hcx - hh * 0.05, hcy - hh * 0.22), (hcx + hh * 0.30, hcy - hh * 0.26)])
        if style == "braid":
            for k in range(4):
                pen.ellipse(_c(hair, 0.95), hcx - hh * 0.42, hcy + hh * 0.3 + k * 2.4, 2.8, 2.8)
        if style == "bun":
            pen.circle(hair, hcx - hh * 0.45, hcy - hh * 0.15, 2.6)
    if hat == "kerchief":
        col, top = st.get("hat_color", (90, 70, 50)), hcy - hh / 2
        pen.poly(col, [(hcx + hh * 0.34, hcy - hh * 0.2), (hcx + hh * 0.2, top + 0.4), (hcx - hh * 0.2, top - 0.6),
                       (hcx - hh * 0.46, hcy - hh * 0.2), (hcx - hh * 0.62, hcy + hh * 0.42), (hcx - hh * 0.3, hcy + hh * 0.05)])
    elif hat:
        _hat(pen, st, hcx, hcy, hh, True)


# ----------------------------------------------------------- the figure
class _Figure:
    """One person in one pose from one side."""

    def __init__(self, pen, st, view, action, t):
        act = ACTIONS[action]
        self.pen, self.st, self.view = pen, st, view
        pose = act.pose(t)
        self.tool = act.tool
        prop = st.get("prop")
        if act.hold and prop:
            pose, self.tool = self._with_prop(pose, prop, action), prop
        self.pose = pose
        self.sk = skeleton(st, pose)
        self.build = st.get("build", 1.0)
        self.outfit = st.get("outfit", "tunic")      # tunic | robe | dress | armor
        self.tunic = st.get("tunic", (120, 90, 60))
        self.body = self.tunic if self.outfit != "armor" else st.get("armor", (150, 152, 158))
        self.skin = _skin(st)
        self.gowned = self.outfit in ("robe", "dress")

    @staticmethod
    def _with_prop(pose, prop, action):
        """Keep the person's own staff, mug or basket in the right hand and gesture with the left."""
        if action in ("talk", "wave"):
            pose = replace(pose, left=pose.right, right=pose.left, tilt=-pose.tilt)
        if prop in POLES:
            return replace(pose, right=Arm(0.3, 0.28, 1.0, 0.12))
        if prop == "mug":
            return replace(pose, right=Arm(0.25 + 0.2 * pose.right.pitch, 0.12, 1.25, -0.1))
        if prop == "basket":
            return replace(pose, right=Arm(0.15 + 0.2 * pose.right.pitch, 0.2, 1.3, -0.25))
        if prop == "book":
            return replace(pose, right=Arm(0.3, 0.05, 1.45, -0.6))
        if prop == "lute":
            return replace(pose, right=Arm(0.15, 0.3, 1.15, -0.65))
        return pose

    def pt(self, p):
        f, s, u = p
        if self.view == "side":
            return W_U / 2 + f, H_U - u
        if self.view == "back":
            return W_U / 2 + s, H_U - u - f * 0.10
        return W_U / 2 - s, H_U - u + f * 0.10

    def nearness(self, p):
        """Larger is nearer to the viewer."""
        return p[1] if self.view == "side" else (p[0] if self.view == "front" else -p[0])

    # ------------------------------------------------------ parts
    def leg(self, name, shade=1.0):
        pen, st, sk = self.pen, self.st, self.sk
        legs, boots = _c(st.get("legs", (80, 70, 60)), shade), _c(st.get("boots", (70, 50, 35)), shade)
        w = 4.2 * min(self.build, 1.15)
        hip, knee, foot = (self.pt(sk[f"{j}_{name}"]) for j in ("hip", "knee", "foot"))
        pen.limb(legs, hip, knee, w)
        ankle = (knee[0] + (foot[0] - knee[0]) * 0.86, knee[1] + (foot[1] - knee[1]) * 0.86)
        pen.limb(legs, knee, ankle, w * 0.95)
        cuff = (knee[0] + (foot[0] - knee[0]) * 0.55, knee[1] + (foot[1] - knee[1]) * 0.55)
        pen.limb(boots, cuff, ankle, w * 1.08)
        fx, fy = foot
        if self.view == "side":
            pen.poly(boots, [(fx - 2.3, fy - 3.0), (fx + 1.8, fy - 3.4), (fx + 4.4, fy - 1.6), (fx + 4.4, fy),
                             (fx - 2.3, fy)])
        else:
            pen.poly(boots, [(fx - w * 0.55, fy - 3.6), (fx + w * 0.55, fy - 3.6), (fx + w * 0.62, fy),
                             (fx - w * 0.62, fy)])

    def arm(self, name, shade=1.0):
        pen, st, sk = self.pen, self.st, self.sk
        a, b, c = (self.pt(sk[f"{j}_{name}"]) for j in ("shoulder", "elbow", "hand"))
        sleeve = _c(self.body, shade)
        pen.limb(sleeve, a, b, 3.7)
        pen.limb(sleeve, b, c, 3.4)
        pen.line(sleeve, a, b, 2.8)
        pen.circle(_c(st.get("gloves") or self.skin, shade), c[0], c[1], 1.75)

    def skirt(self):
        pen, st, sk = self.pen, self.st, self.sk
        nx, ny = self.pt(sk["neck"])
        hx, hy = self.pt(sk["hip"])
        side = self.view == "side"
        hw = (4.6 if side else 7.2) * self.build
        feet = [self.pt(sk["foot_l"]), self.pt(sk["foot_r"])]
        knees = [self.pt(sk["knee_l"]), self.pt(sk["knee_r"])]
        ground = max(f[1] for f in feet)
        bottom = ground - (3.0 if self.outfit == "robe" else 5.0)
        spread = 2.6 if side else 3.0
        mid = (feet[0][0] + feet[1][0]) / 2 * 0.6 + hx * 0.4
        left = min(mid - hw - spread, min(f[0] for f in feet) - 1.6)
        right = max(mid + hw + spread, max(f[0] for f in feet) + 1.6)
        k = 0.3
        tx, ty = nx + (hx - nx) * k, ny + (hy - ny) * k
        kl, kr = min(k_[0] for k_ in knees) - 2.6, max(k_[0] for k_ in knees) + 2.6
        ky = sum(k_[1] for k_ in knees) / 2
        pts = [(tx - hw * 0.92, ty), (tx + hw * 0.92, ty), (max(hx + hw, kr), max(hy + 3, ky - 2)), (right, bottom),
               (left, bottom), (min(hx - hw, kl), max(hy + 3, ky - 2))]
        pen.poly(self.tunic, pts)
        pen.line(_c(self.tunic, 0.8), (hx, hy + 4), (mid + 1.5, bottom - 1), 0.6)
        pen.line(_c(self.tunic, 0.8), (hx - hw * 0.4, hy + 5), (mid - hw * 0.7, bottom - 1), 0.5)
        if st.get("trim"):
            pen.poly(st["trim"], [(left, bottom), (right, bottom), (right - 0.4, bottom - 1.8), (left + 0.4, bottom - 1.8)],
                     False)

    def torso(self):
        pen, st, sk, b = self.pen, self.st, self.sk, self.body
        nx, ny = self.pt(sk["neck"])
        hx, hy = self.pt(sk["hip"])
        low = hy + (0.0 if self.gowned else 2.5)
        back = self.view == "back"
        if self.view == "side":
            hw = 4.6 * self.build
            cx, cy = nx + (hx - nx) * 0.3, ny + (hy - ny) * 0.3
            pen.poly(b, [(nx - hw, ny + 1.4), (nx + hw * 0.9, ny + 1.0), (cx + hw * 1.08, cy), (hx + hw * 0.88, low),
                         (hx - hw * 0.9, low), (cx - hw * 1.02, cy)])
            if self.outfit == "armor" and st.get("tabard"):
                pen.poly(st["tabard"], [(nx - hw * 0.3, ny + 1.5), (nx + hw * 0.92, ny + 1.5), (hx + hw * 0.95, hy + 9),
                                        (hx - hw * 0.3, hy + 9)])
            if st.get("apron"):
                pen.poly(st["apron"], [(cx + hw * 0.6, cy), (cx + hw * 1.12, cy + 1), (hx + hw * 1.15, hy + 12),
                                       (hx + hw * 0.55, hy + 12)])
            pen.rect(st.get("belt", (70, 46, 28)), hx - hw * 0.95, hy - 1.2, hw * 1.9, 2.0, False)
            return
        hw = 7.2 * self.build
        ny = min(ny, hy - 5)
        pen.poly(b, [(nx - hw, ny + 1.2), (nx + hw, ny + 1.2), (hx + hw * 0.86, low), (hx - hw * 0.86, low)])
        if self.outfit == "armor":
            for yy in range(int(ny + 3), int(low), 2):
                for xx in range(int(nx - hw + 1), int(nx + hw), 2):
                    pen.circle(_c(b, 0.72), xx + (0.9 if (yy // 2) % 2 else 0), yy, 0.35, False)
            if st.get("tabard"):
                pen.poly(st["tabard"], [(nx - hw * 0.55, ny + 1.5), (nx + hw * 0.55, ny + 1.5), (hx + hw * 0.6, hy + 9),
                                        (hx - hw * 0.6, hy + 9)])
                if not back:
                    pen.poly(st.get("emblem", (230, 200, 80)), [(nx, ny + 6), (nx + 2.2, ny + 9), (nx, ny + 12),
                                                                (nx - 2.2, ny + 9)])
        elif not back and st.get("trim"):
            pen.poly(st["trim"], [(nx - 1.8, ny + 1.2), (nx + 1.8, ny + 1.2), (nx, ny + 6)], False)
        if st.get("apron") and not back:
            pen.poly(st["apron"], [(nx - hw * 0.7, ny + 6), (nx + hw * 0.7, ny + 6), (hx + hw * 0.9, hy + 12),
                                   (hx - hw * 0.9, hy + 12)])
        pen.rect(st.get("belt", (70, 46, 28)), hx - hw * 0.88, hy - 1.2, hw * 1.76, 2.0, False)
        if not back:
            pen.rect(st.get("buckle", (200, 180, 90)), hx - 0.9, hy - 1.3, 1.8, 2.2, False)

    def cloak(self):
        col = self.st.get("cloak")
        if not col:
            return
        pen, sk = self.pen, self.sk
        nx, ny = self.pt(sk["neck"])
        hx, hy = self.pt(sk["hip"])
        swing = (sk["foot_r"][0] - sk["foot_l"][0]) * 0.12
        hem = H_U - 8 - self.pose.air
        if self.view == "side":
            hw = 4.6 * self.build
            pen.poly(col, [(nx + 1.0, ny + 0.5), (nx - hw - 0.3, ny + 1.8), (hx - hw - 1.5, hy),
                           (hx - hw - 3.5 - abs(swing) * 2, hem), (hx + 1.0, hem - 1)])
            return
        hw = 7.2 * self.build
        back = self.view == "back"
        pen.poly(col if back else _c(col, 0.8), [(nx - hw - 0.7, ny + 0.5), (nx + hw + 0.7, ny + 0.5),
                                                 (hx + hw + 2.5 + swing, hem), (hx - hw - 2.5 + swing, hem)])
        if back:
            for k in (-0.4, 0.1, 0.5):
                pen.line(_c(col, 0.8), (nx + hw * k, ny + 5), (hx + hw * k * 1.3 + swing, hem - 1), 0.6)
            if self.st.get("hat") != "hood":
                pen.rect(_c(col, 0.8), nx - hw - 0.8, ny, 2 * hw + 1.6, 2.0, False)

    def head(self):
        pen, st, sk = self.pen, self.st, self.sk
        hh = layout(st)[0]
        nx, ny = self.pt(sk["neck"])
        cx, cy = self.pt(sk["head"])
        nod = max(-1.6, min(2.2, (self.pose.nod + self.pose.lean * 0.4) * 5.0))
        pen.limb(_c(self.skin, 0.86), (nx, ny + 1.5), (cx, cy + hh * 0.3), 3.8, False)
        if self.view == "side":
            _side_head(pen, st, cx + 0.6, cy, hh, self.pose.mouth, nod)
            return
        back = self.view == "back"
        pen.ellipse(self.skin, cx, cy, hh * 0.84, hh)
        if not back:
            pen.ellipse(self.skin, cx - hh * 0.42, cy + 0.4, 1.8, 3.0)
            pen.ellipse(self.skin, cx + hh * 0.42, cy + 0.4, 1.8, 3.0)
            _face(pen, st, cx, cy + nod, hh, self.pose.mouth)
        _hair_front(pen, st, cx, cy, hh, back)
        _hat(pen, st, cx, cy, hh, back, self.pose.mouth, nod)

    # ------------------------------------------------------ all together
    def draw(self):
        sk, st, side = self.sk, self.st, self.view == "side"
        if side:
            self.cloak()
            if self.tool in LEFT_TOOLS:
                self.draw_tool()
            self.arm("l", 0.72)
            self.leg("l", 0.72)
            self.leg("r")
            if self.gowned:
                self.skirt()
            self.torso()
            self.head()
            if self.tool and self.tool not in LEFT_TOOLS:
                self.draw_tool()
            self.arm("r")
            return
        back = self.view == "back"
        busy = {n: self.nearness(sk[f"hand_{n}"]) > -2.5 for n in "lr"}
        tool_near = busy["l"] if self.tool in LEFT_TOOLS else busy["r"]
        if self.tool == "sack":
            tool_near = back
        elif self.tool in ("lute", "seedbag"):
            tool_near = not back
        if not back:
            self.cloak()
            if st.get("hair_style") in ("long", "braid"):
                hh, ht, _, sh, _ = layout(st)
                (cx, cy), (nx, ny) = self.pt(sk["head"]), self.pt(sk["neck"])
                pen_y = cy - hh / 2 + 4
                self.pen.poly(_c(st.get("hair", (90, 60, 30)), 0.85), [(cx - 5.6, pen_y), (cx + 5.6, pen_y),
                                                                      (nx + 6.2, ny + 5), (nx - 6.2, ny + 5)])
        if self.tool and not tool_near:
            self.draw_tool()
        for n in "lr":
            if not busy[n]:
                self.arm(n, 0.86)
        bent = self.pose.lean > 0.5
        if back and bent:
            self.head()
        for n in sorted("lr", key=lambda n: self.nearness(sk[f"knee_{n}"])):
            self.leg(n, 1.0 if self.nearness(sk[f"foot_{n}"]) > -3 else 0.85)
        if self.gowned:
            self.skirt()
        self.torso()
        if back:
            self.cloak()
        if not (back and bent):
            self.head()
        if self.tool and tool_near:
            self.draw_tool()
        for n in "lr":
            if busy[n]:
                self.arm(n)

    # ------------------------------------------------------ tools
    def draw_tool(self):
        TOOLS[self.tool](self)


class _Held:
    """Maps tool coordinates to the picture: along the handle, in its swing plane, and across."""

    def __init__(self, fig, d=None, flat=False):
        self.fig = fig
        self.o = fig.sk["hand_r"]
        self.d = d or fig.sk["tool"]
        if flat:                                              # the plane of the ground: scythes
            e = (0.35, -1.0, -0.1)
        else:
            pitch = math.atan2(self.d[0], -self.d[2])
            e = _dir(pitch - math.pi / 2, 0.0)
        k = sum(a * b for a, b in zip(e, self.d))
        e = tuple(a - k * b for a, b in zip(e, self.d))
        n = math.sqrt(sum(c * c for c in e)) or 1.0
        self.e = tuple(c / n for c in e)
        a, b = self.d, self.e
        self.c = (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])

    def __call__(self, a, e=0.0, c=0.0):
        return self.fig.pt(tuple(o + a * d + e * x + c * y for o, d, x, y in zip(self.o, self.d, self.e, self.c)))


def _t_hoe(fig):
    m = _Held(fig)
    fig.pen.limb(WOOD, m(-10), m(35), 1.5)
    fig.pen.poly(IRON, [m(34, 0, -2.6), m(34, 0, 2.6), m(36, 8, 3.0), m(36, 8, -3.0), m(33, 0.5), m(37, 0.5), m(37, 8)])


def _t_scythe(fig):
    m = _Held(fig, flat=True)
    fig.pen.limb(WOOD, m(-12), m(38), 1.5)
    fig.pen.limb(WOOD_DARK, m(3), m(3, 4), 1.2)
    fig.pen.poly(STEEL, [m(37), m(40), m(41, 9), m(37, 19), m(31, 26), m(35, 17), m(37, 9)])


def _t_rake(fig):
    m = _Held(fig)
    fig.pen.limb(WOOD, m(-10), m(37), 1.4)
    fig.pen.limb(WOOD_DARK, m(37, 0, -6.5), m(37, 0, 6.5), 1.4)
    for c in (-6, -3, 0, 3, 6):
        fig.pen.line(WOOD_DARK, m(37, 0, c), m(37.5, 4, c), 0.8)


def _t_fork(fig):
    m = _Held(fig)
    fig.pen.limb(WOOD, m(-12), m(33), 1.4)
    fig.pen.line(IRON, m(33, 0, -3), m(33, 0, 3), 1.0)
    for c in (-3, 0, 3):
        fig.pen.line(IRON, m(33, 0, c), m(43, -1.5, c), 0.9)
    if fig.pose.tool[0] > 1.05:                               # a load of hay
        x, y = m(40, -1)
        fig.pen.ellipse((206, 172, 88), x, y, 12, 7)
        for k in range(-3, 4):
            fig.pen.line((236, 208, 124), (x + k * 1.7, y - 2.5), (x + k * 2.4, y + 3.5), 0.6)


def _t_broom(fig):
    m = _Held(fig)
    fig.pen.limb(WOOD, m(-20), m(24), 1.4)
    for e, c in ((1, 0), (0, 1)):
        fig.pen.poly((196, 160, 84), [m(24, -1.6 * e, -1.6 * c), m(24, 1.6 * e, 1.6 * c), m(38, 4.5 * e, 4.5 * c),
                                      m(38, -4.5 * e, -4.5 * c)])
        fig.pen.line((130, 60, 40), m(27, -2.2 * e, -2.2 * c), m(27, 2.2 * e, 2.2 * c), 1.0)


def _t_hammer(fig):
    m = _Held(fig)
    fig.pen.limb(WOOD, m(-3), m(12), 1.5)
    fig.pen.limb(IRON, m(12.5, -3.6), m(12.5, 3.6), 4.2)


def _t_hanging_hammer(fig):
    x, y = fig.pt(fig.sk["hand_r"])
    fig.pen.limb(WOOD, (x, y - 3), (x + 0.4, y + 8), 1.4)
    fig.pen.rect(IRON, x - 2.3, y + 7, 5.4, 3.2)


def _t_saw(fig):
    m = _Held(fig)
    fig.pen.poly(STEEL, [m(2, -2.4), m(26, -1.0), m(26, 1.0), m(2, 2.6)])
    for k in range(4, 26, 3):
        fig.pen.line(IRON, m(k, 1.6), m(k + 1, 3.0), 0.5)
    fig.pen.limb(WOOD, m(0, -2.5), m(0, 2.5), 2.6)


def _t_pole(fig, top, tip):
    f, s, u = fig.sk["hand_r"]
    x, y0 = fig.pt((f, s, 0.8))
    _, y1 = fig.pt((f, s, top))
    fig.pen.limb((120, 86, 50), (x, y0), (x, y1), 1.4)
    if tip == "spear":
        fig.pen.poly(STEEL, [(x - 1.5, y1 + 1.5), (x + 1.5, y1 + 1.5), (x, y1 - 6)])
    else:
        fig.pen.circle((120, 86, 50), x, y1, 1.4)


def _t_lute(fig):
    f, s, u = fig.sk["hip"]
    b = (f + 6.5, s + 2.0, u + 8.0)
    n = (f + 9.0, s - 15.0, u + 17.0)
    (x0, y0), (x1, y1) = fig.pt(b), fig.pt(n)
    fig.pen.limb((104, 66, 36), (x0, y0), (x1, y1), 1.6)
    fig.pen.limb((70, 44, 26), (x1, y1), (x1 + (1.5 if x1 > x0 else -1.5), y1 + 2.5), 1.8)
    w = 6.0 if fig.view == "side" else 10.5
    fig.pen.ellipse((176, 116, 58), x0, y0, w, 8.4)
    if fig.view == "front":
        fig.pen.circle((60, 36, 20), x0 + 0.6, y0 - 0.4, 1.4, False)
        fig.pen.line((230, 214, 170), (x0 - 2.5, y0 + 0.6), (x1, y1), 0.4)


def _t_book(fig):
    a, b = fig.sk["hand_l"], fig.sk["hand_r"]
    both = math.dist(a, b) < 9
    mid = tuple((p + q) / 2 for p, q in zip(a, b)) if both else b
    x, y = fig.pt((mid[0] + 1.5, mid[1], mid[2] + 3.0))
    if fig.view == "side":
        fig.pen.poly((110, 40, 36), [(x - 2.6, y + 2.6), (x + 3.0, y - 3.8), (x + 4.0, y - 3.0), (x - 1.4, y + 3.4)])
        fig.pen.poly((236, 226, 196), [(x - 3.2, y + 1.6), (x + 2.2, y - 4.4), (x + 3.0, y - 3.8), (x - 2.6, y + 2.6)])
        return
    fig.pen.rect((110, 40, 36), x - 5.0, y - 3.6, 10.0, 7.0)
    if fig.view == "front":
        fig.pen.line((70, 24, 22), (x, y - 3.4), (x, y + 3.2), 0.8)
        fig.pen.line((214, 176, 90), (x - 3.4, y - 1.6), (x - 1.4, y - 1.6), 0.6)
        fig.pen.line((214, 176, 90), (x + 1.4, y - 1.6), (x + 3.4, y - 1.6), 0.6)


def _t_egg(fig):
    """A dragon's egg between both hands."""
    a, b = fig.sk["hand_l"], fig.sk["hand_r"]
    x, y = fig.pt(((a[0] + b[0]) / 2 + 2.0, (a[1] + b[1]) / 2, (a[2] + b[2]) / 2 + 5.0))
    if fig.view == "back":
        return
    dark, light = (58, 16, 20), (206, 82, 52)               # the same egg as in props.py
    for i in range(6):
        t = i / 5
        c = tuple(int(a + (b - a) * t ** 0.8) for a, b in zip(dark, light))
        fig.pen.ellipse(c, x - 1.6 * t, y - 3.2 * t, 14.0 * (1 - 0.8 * t), 18.5 * (1 - 0.8 * t), i == 0)
    for i in range(6):
        w = 5.6 * math.sqrt(1 - ((i - 2.5) / 3.4) ** 2)
        fig.pen.line((104, 30, 28), (x - w, y - 6.2 + i * 2.6), (x + w, y - 6.2 + i * 2.6), 0.5)


def _t_mug(fig):
    x, y = fig.pt(fig.sk["hand_r"])
    fig.pen.rect((150, 110, 70), x - 1.7, y - 3.4, 3.6, 4.4)
    fig.pen.ellipse((246, 240, 220), x + 0.1, y - 3.4, 4.0, 1.6, False)
    fig.pen.line((110, 78, 48), (x - 1.7, y - 1.2), (x + 1.9, y - 1.2), 0.5)


def _basket(fig, x, y):
    fig.pen.line(WOOD_DARK, (x - 3.2, y + 3), (x, y - 2.4), 0.8)
    fig.pen.line(WOOD_DARK, (x + 3.2, y + 3), (x, y - 2.4), 0.8)
    for dx, c in ((-1.8, (210, 60, 50)), (0.4, (96, 160, 70)), (2.2, (222, 160, 60))):
        fig.pen.ellipse(c, x + dx, y + 2.4, 2.4, 2.4, False)
    fig.pen.poly((174, 132, 74), [(x - 4, y + 2.8), (x + 4, y + 2.8), (x + 3, y + 7), (x - 3, y + 7)])
    fig.pen.line((128, 92, 48), (x - 3.6, y + 4.8), (x + 3.6, y + 4.8), 0.5)


def _t_bucket(fig):
    x, y = fig.pt(fig.sk["hand_r"])
    fig.pen.line(IRON, (x - 3.0, y + 5), (x, y), 0.6)
    fig.pen.line(IRON, (x + 3.0, y + 5), (x, y), 0.6)
    fig.pen.poly(WOOD, [(x - 3.6, y + 5), (x + 3.6, y + 5), (x + 2.8, y + 12), (x - 2.8, y + 12)])
    fig.pen.line(IRON, (x - 3.3, y + 7.4), (x + 3.3, y + 7.4), 0.7)
    fig.pen.ellipse((150, 190, 220), x, y + 5, 6.6, 1.6, False)


def _t_sack(fig):
    f, s, u = fig.sk["neck"]
    x, y = fig.pt((f - 5.0, s + 6.0, u + 3.0))
    fig.pen.ellipse((186, 156, 108), x, y, 13, 17)
    fig.pen.ellipse((206, 178, 130), x - 1.5, y - 2, 7, 10, False)
    hx, hy = fig.pt(fig.sk["hand_r"])
    fig.pen.limb((170, 140, 94), (x, y - 7), (hx, hy), 2.2)


def _t_seedbag(fig):
    f, s, u = fig.sk["hip"]
    x, y = fig.pt((f + 4.0, s - 6.0, u + 3.0))
    nx, ny = fig.pt(fig.sk["shoulder_r"])
    fig.pen.line((150, 120, 80), (nx, ny), (x, y - 3), 1.0)
    fig.pen.ellipse((196, 170, 122), x, y, 8.5, 9.5)
    fig.pen.ellipse((226, 196, 120), x, y - 3.2, 6.0, 2.0, False)
    k = fig.pose.right.out                                    # a handful of seed in the air
    if k > 0.45:
        f, s, u = fig.sk["hand_r"]
        for i in range(9):
            x, y = fig.pt((f + 2 + (i * 5) % 9, s + (i * 7) % 11 - 2, u - 3 - (i * 13) % 17))
            fig.pen.circle((232, 200, 110), x, y, 0.5, False)


def _t_ladle(fig):
    m = _Held(fig)
    fig.pen.limb(WOOD, m(-5), m(16), 1.2)
    fig.pen.circle(WOOD_DARK, *m(17), 2.2)


def _t_rod(fig):
    m = _Held(fig)
    fig.pen.limb((150, 118, 70), m(-9), m(14), 1.3)
    tip = m(33)
    fig.pen.line((150, 118, 70), m(14), tip, 0.7)
    f, s, u = (o + 33 * d for o, d in zip(fig.sk["hand_r"], fig.sk["tool"]))
    fig.pen.line((226, 226, 230), tip, fig.pt((f, s, 1.0)), 0.3)


def _t_dragonbane(fig):
    """The hero's sword; ``bare`` hides what is still inside the dragon."""
    m = _Held(fig)
    n = 5 + 31 * fig.pose.bare
    pts = [m(5, 0, -1.9), m(5, 0, 1.9), m(n, 0, 1.6), m(n, 0, -1.6), m(5, -1.4), m(5, 1.4), m(n, 1.2), m(n, -1.2)]
    fig.pen.poly((255, 178, 96), pts[:4])
    fig.pen.poly((255, 178, 96), pts[4:])
    if fig.pose.bare > 0.95:
        fig.pen.poly((255, 206, 140), [m(n, 0, -1.6), m(n, 0, 1.6), m(n + 5)])
    fig.pen.line((255, 240, 210), m(5), m(n + (3 if fig.pose.bare > 0.95 else 0)), 0.9)
    fig.pen.limb((214, 176, 72), m(4.5, 0, -5), m(4.5, 0, 5), 1.7)
    fig.pen.limb((214, 176, 72), m(4.5, -3.5), m(4.5, 3.5), 1.7)
    fig.pen.limb((84, 30, 26), m(-5), m(4), 1.7)
    fig.pen.circle((230, 60, 40), *m(-6), 1.6)


def _t_sword(fig):
    f, s, u = fig.sk["hip"]
    (x0, y0), (x1, y1) = fig.pt((f + 2, s - 7.5, u + 1)), fig.pt((f - 5, s - 8.5, u - 16))
    fig.pen.limb((60, 44, 30), (x0, y0), (x1, y1), 1.7)
    fig.pen.limb((200, 170, 80), (x0 - 1.8, y0 - 0.6), (x0 + 1.8, y0 - 0.6), 1.0)
    fig.pen.limb((90, 60, 40), (x0, y0 - 1), (x0 + 0.5, y0 - 4), 1.2)


LEFT_TOOLS = ("basket_l", "seedbag")
TOOLS = {
    "hoe": _t_hoe, "scythe": _t_scythe, "rake": _t_rake, "fork": _t_fork, "broom": _t_broom, "saw": _t_saw,
    "hammer": lambda f: (_t_hammer if f.pose.lean > 0.1 and f.pose.tool != (0.3, 0.0) else _t_hanging_hammer)(f),
    "spear": lambda f: _t_pole(f, 84, "spear"), "staff": lambda f: _t_pole(f, 78, "staff"),
    "lute": _t_lute, "egg": _t_egg, "book": _t_book, "mug": _t_mug, "bucket": _t_bucket, "sack": _t_sack, "seedbag": _t_seedbag,
    "basket": lambda f: _basket(f, *f.pt(f.sk["hand_r"])), "basket_l": lambda f: _basket(f, *f.pt(f.sk["hand_l"])),
    "ladle": _t_ladle, "rod": _t_rod, "dragonbane": _t_dragonbane, "sword": _t_sword,
}


# --------------------------------------------------------------------- public
def render_view(style: dict, view: str, action: str = "idle", frame: int = 0, scale: int = DRAW_SCALE) -> pygame.Surface:
    """One drawing on the full canvas; the person's feet are ``4 * scale`` pixels above its bottom edge."""
    return _paint(style, view, action, frame, scale).surf


def _paint(style, view, action, frame, scale) -> _Pen:
    act = ACTIONS[action]
    pen = _Pen(pygame.Surface((CANVAS[0] * scale, CANVAS[1] * scale), pygame.SRCALPHA, 32), scale)
    n = act.frames if act.loop else max(1, act.frames - 1)
    _Figure(pen, style, view, action, frame / n).draw()
    return pen


@dataclass
class NpcSprite:
    image: SpriteImage
    height: float              # of the picture, in heights of the person
    base: float                # bottom of the picture above the ground, likewise


class NpcArt:
    """Draws the townsfolk on demand and remembers every picture.

    Painting one takes most of a millisecond.  Once the game counts frames with
    :meth:`next_frame`, new pictures are painted a few at a time, and meanwhile the
    nearest step of the same movement stands in.
    """

    PER_FRAME = 0.5                 # new pictures per frame, on average

    def __init__(self):
        self.cache: dict = {}
        self.latest: dict = {}      # (who, view) -> picture shown last, whatever they were doing
        self.budget: float | None = None

    def next_frame(self) -> None:
        self.budget = min(1.0, (self.budget or 0.0) + self.PER_FRAME)

    def prepare(self, people) -> None:
        """Have at least one picture of everybody from each side."""
        budget, self.budget = self.budget, None
        for who in people:
            for view in ("front", "back", "side", "side_m"):
                self.sprite(who.style_key, who.style, view, who.frame())
        self.budget = budget

    def _stand_in(self, key: str, view: str, frame: tuple):
        action, i = frame
        act = ACTIONS[action]
        for step in range(1, act.frames):
            for j in (i - step, i + step):
                if act.loop:
                    j %= act.frames
                out = self.cache.get((key, view, (action, j)))
                if out is not None:
                    return out
        return self.latest.get((key, view))

    def sprite(self, key: str, style: dict, view: str, frame: tuple) -> NpcSprite:
        """``view``: front | back | side | side_m (mirrored); ``frame``: (action, index)."""
        k = (key, view, frame)
        out = self.cache.get(k)
        if out is None:
            if self.budget is not None:
                if self.budget < 1.0:
                    out = self._stand_in(key, view, frame)
                    if out is not None:
                        return out
                if view != "side_m":                        # those are only mirrored
                    self.budget -= 1.0
            if view == "side_m":
                src = self.sprite(key, style, "side", frame)
                out = NpcSprite(src.image.flipped(), src.height, src.base)
            else:
                out = self._draw(style, view, frame)
            self.cache[k] = out
        self.latest[key, view] = out
        return out

    def billboard(self, who, cam, now: bool = False) -> SpriteInstance:
        """Somebody (an NPC, or an actor in a cutscene) as the camera sees them;
        ``now``: never in an older pose while the right one waits to be painted."""
        view, mirror = who.view_for(cam.x, cam.y)
        budget = self.budget
        if now:
            self.budget = None
        pic = self.sprite(who.style_key, who.style, view + "_m" if mirror else view, who.frame())
        self.budget = budget
        return SpriteInstance(who.x, who.y, who.z + pic.base * who.height, pic.height * who.height, pic.image, tag=who)

    @staticmethod
    def _draw(style, view, frame) -> NpcSprite:
        q = DRAW_SCALE // SPRITE_SCALE
        pen = _paint(style, view, *frame, DRAW_SCALE)
        # shrink only the part that was drawn on, evenly about the person's middle
        w, h = CANVAS[0] * SPRITE_SCALE, CANVAS[1] * SPRITE_SCALE
        room = 14 * DRAW_SCALE                                # the widest brush, a sack, is about that
        half = min(w // 2, int(max(w * q / 2 - min(pen.xs), max(pen.xs) - w * q / 2) + room) // q)
        top, bottom = max(0, int(min(pen.ys) - room) // q), min(h, int(max(pen.ys) + room) // q)
        part = pen.surf.subsurface(pygame.Rect((w // 2 - half) * q, top * q, 2 * half * q, (bottom - top) * q))
        small = pygame.transform.smoothscale(part, (2 * half, bottom - top))
        box = small.get_bounding_rect(min_alpha=100)
        k = max(half - box.left, box.right - half, 4)
        unit = SPRITE_SCALE * H_U
        return NpcSprite(SpriteImage.from_surface(small.subsurface(pygame.Rect(half - k, box.top, 2 * k, box.h))),
                         box.h / unit, ((OY + H_U) * SPRITE_SCALE - box.bottom - top) / unit)


def build_portrait(style: dict, size: int = 150) -> pygame.Surface:
    """Head-and-shoulders portrait on a painted backdrop."""
    s = 10
    big = render_view({**style, "prop": None}, "front", "idle", 0, scale=s)
    shoulder = layout(style)[3]
    crop = int(min(H_U, shoulder + 14) * s)
    region = pygame.Rect((big.get_width() - crop) // 2, OY * s, crop, crop).clip(big.get_rect())
    face = big.subsurface(region).copy()
    bg = pygame.Surface((region.w, region.h))
    top_c = style.get("backdrop", (96, 70, 52))
    for y in range(region.h):
        f = y / max(1, region.h - 1)
        pygame.draw.line(bg, _c(top_c, 1.15 - 0.5 * f), (0, y), (region.w, y))
    bg.blit(face, (0, int(region.h * 0.06)))
    return pygame.transform.smoothscale(bg, (size, size))
