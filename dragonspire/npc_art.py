"""Procedural 'paper doll' art for townsfolk: billboard views, walk frames, portraits.

Characters are drawn with pygame primitives on a 32 x 80 unit canvas at high
resolution and smooth-scaled down, which gives soft anti-aliased edges.  A style
dict picks skin, hair, beard, headwear, clothing, colours and a held prop.
"""

from __future__ import annotations

import math

import pygame

from .renderer import SpriteImage

W_U, H_U = 32, 80
SPRITE_PX = (48, 120)
DRAW_SCALE = 4

SKIN = {"fair": (236, 200, 170), "rosy": (230, 182, 156), "tan": (204, 150, 108),
        "brown": (150, 100, 70), "dark": (104, 68, 48), "pale": (240, 214, 192)}


def _c(c, f=1.0, add=0):
    return tuple(max(0, min(255, int(v * f + add))) for v in c[:3])


class _Pen:
    def __init__(self, surf, s):
        self.surf = surf
        self.s = s
        self.ow = max(1, int(round(s * 0.42)))

    def p(self, x, y):
        return (x * self.s, y * self.s)

    def poly(self, col, pts, outline=True):
        pp = [self.p(x, y) for x, y in pts]
        pygame.draw.polygon(self.surf, col, pp)
        if outline:
            pygame.draw.polygon(self.surf, _c(col, 0.5), pp, self.ow)

    def ellipse(self, col, cx, cy, w, h, outline=True):
        r = pygame.Rect(0, 0, max(1, int(w * self.s)), max(1, int(h * self.s)))
        r.center = (int(cx * self.s), int(cy * self.s))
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


def _layout(st):
    hh = st.get("head", 12.0)
    head_top = 2.0
    head_bot = head_top + hh
    sh = head_bot + 2.0
    hip = sh + (H_U - sh) * 0.45
    return hh, head_top, head_bot, sh, hip


# --------------------------------------------------------------------- views
def _draw_front(pen, st, frame, back=False):
    b = st.get("build", 1.0)
    skin = SKIN.get(st.get("skin", "fair"), st.get("skin")) if isinstance(st.get("skin", "fair"), str) \
        else st["skin"]
    tunic = st.get("tunic", (120, 90, 60))
    legs = st.get("legs", (80, 70, 60))
    boots = st.get("boots", (70, 50, 35))
    hair = st.get("hair", (90, 60, 30))
    outfit = st.get("outfit", "tunic")        # tunic | robe | dress | armor
    hh, ht, hb, sh, hip = _layout(st)
    cx = W_U / 2
    hw = 7.2 * b                              # half shoulder width
    # cloak behind the body
    cloak = st.get("cloak")
    if cloak and not back:
        pen.poly(_c(cloak, 0.8), [(cx - hw - 0.6, sh + 0.5), (cx + hw + 0.6, sh + 0.5),
                                  (cx + hw + 2.4, H_U - 8), (cx - hw - 2.4, H_U - 8)])
    if st.get("hair_style") in ("long", "braid") and not back:
        pen.poly(_c(hair, 0.85), [(cx - 5.6, ht + 4), (cx + 5.6, ht + 4), (cx + 6.2, sh + 5),
                                  (cx - 6.2, sh + 5)])
    # legs
    lift = {0: (0.0, 0.0), 1: (2.6, 0.0), 2: (0.0, 2.6)}[frame]
    leg_w = 4.2 * min(b, 1.15)
    for i, side in enumerate((-1, 1)):
        lx = cx + side * 2.4 * min(b, 1.2)
        foot = H_U - 1.5 - lift[i]
        pen.limb(legs, (lx, hip), (lx, foot - 4), leg_w)
        pen.rect(boots, lx - leg_w / 2 - 0.2, foot - 7, leg_w + 0.4, 7.5)
    # skirt / robe
    if outfit in ("robe", "dress"):
        bottom = H_U - 3.5 if outfit == "robe" else H_U - 5.5
        sway = {0: 0.0, 1: 0.6, 2: -0.6}[frame]
        pen.poly(tunic, [(cx - hw + 0.6, sh + 8), (cx + hw - 0.6, sh + 8),
                         (cx + hw + 3.0 + sway, bottom), (cx - hw - 3.0 + sway, bottom)])
        trim = st.get("trim")
        if trim:
            pen.rect(trim, cx - hw - 3.0 + sway, bottom - 1.8, 2 * hw + 6.0, 1.8, False)
    # torso
    torso_bot = hip + 2.5 if outfit not in ("robe", "dress") else hip
    body = tunic if outfit != "armor" else st.get("armor", (150, 152, 158))
    pen.poly(body, [(cx - hw, sh + 1.2), (cx + hw, sh + 1.2), (cx + hw * 0.86, torso_bot),
                    (cx - hw * 0.86, torso_bot)])
    if outfit == "armor":
        for yy in range(int(sh + 3), int(torso_bot), 2):
            for xx in range(int(cx - hw + 1), int(cx + hw), 2):
                pen.circle(_c(body, 0.72), xx + (0.9 if (yy // 2) % 2 else 0), yy, 0.35, False)
        tabard = st.get("tabard")
        if tabard:
            pen.poly(tabard, [(cx - hw * 0.55, sh + 1.5), (cx + hw * 0.55, sh + 1.5),
                              (cx + hw * 0.6, hip + 9), (cx - hw * 0.6, hip + 9)])
            if not back:
                emb = st.get("emblem", (230, 200, 80))
                pen.poly(emb, [(cx, sh + 6), (cx + 2.2, sh + 9), (cx, sh + 12), (cx - 2.2, sh + 9)])
    elif not back:
        trim = st.get("trim")
        if trim:
            pen.poly(trim, [(cx - 1.8, sh + 1.2), (cx + 1.8, sh + 1.2), (cx, sh + 6)], False)
    apron = st.get("apron")
    if apron and not back:
        pen.poly(apron, [(cx - hw * 0.7, sh + 6), (cx + hw * 0.7, sh + 6), (cx + hw * 0.9, hip + 12),
                         (cx - hw * 0.9, hip + 12)])
    belt = st.get("belt", (70, 46, 28))
    pen.rect(belt, cx - hw * 0.88, hip - 1.2, hw * 1.76, 2.0, False)
    if not back:
        pen.rect(st.get("buckle", (200, 180, 90)), cx - 0.9, hip - 1.3, 1.8, 2.2, False)
    # arms
    swing = {0: (0.0, 0.0), 1: (-1.6, 1.6), 2: (1.6, -1.6)}[frame]
    sleeve = body if outfit != "robe" else tunic
    for i, side in enumerate((-1, 1)):
        ax = cx + side * (hw + 0.9)
        hand_y = hip - 1.0 + swing[i]
        pen.limb(sleeve, (ax, sh + 2.2), (ax + side * 0.8, hand_y - 1.0), 3.5)
        pen.circle(skin if not st.get("gloves") else st["gloves"], ax + side * 0.8, hand_y + 0.6, 1.6)
    # neck + head
    pen.rect(_c(skin, 0.86), cx - 1.9, hb - 1.5, 3.8, 4.0, False)
    head_cx, head_cy = cx, ht + hh / 2
    pen.ellipse(skin, head_cx, head_cy, hh * 0.84, hh)
    if not back:
        pen.ellipse(skin, cx - hh * 0.42, head_cy + 0.4, 1.8, 3.0)
        pen.ellipse(skin, cx + hh * 0.42, head_cy + 0.4, 1.8, 3.0)
        _face(pen, st, head_cx, head_cy, hh)
    _hair_front(pen, st, head_cx, head_cy, hh, back)
    if back and cloak:
        pen.poly(cloak, [(cx - hw - 0.8, sh + 0.5), (cx + hw + 0.8, sh + 0.5),
                         (cx + hw + 2.6, H_U - 7), (cx - hw - 2.6, H_U - 7)])
        hood = st.get("hat") == "hood"
        if not hood:
            pen.rect(_c(cloak, 0.8), cx - hw - 0.8, sh, 2 * hw + 1.6, 2.0, False)
    _hat(pen, st, head_cx, head_cy, hh, back)
    _prop(pen, st, cx + hw + 1.7, hip, frame, back, side_view=False)


def _face(pen, st, cx, cy, hh):
    hair = st.get("brow", st.get("hair", (90, 60, 30)))
    eye_y = cy - hh * 0.02
    for side in (-1, 1):
        ex = cx + side * hh * 0.19
        pen.ellipse((250, 250, 245), ex, eye_y, 2.0, 1.4, False)
        pen.circle(st.get("eyes", (60, 50, 40)), ex, eye_y, 0.62, False)
        pen.line(_c(hair, 0.8), (ex - 1.2, eye_y - 1.5 - st.get("brow_tilt", 0) * side),
                 (ex + 1.2, eye_y - 1.5 + st.get("brow_tilt", 0) * side), 0.55)
    skin = SKIN.get(st.get("skin", "fair"), (236, 200, 170)) if isinstance(st.get("skin", "fair"), str) \
        else st["skin"]
    pen.line(_c(skin, 0.75), (cx, eye_y + 0.6), (cx + 0.5, eye_y + 2.3), 0.5)
    mouth_y = cy + hh * 0.24
    mood = st.get("mood", "smile")
    if mood == "smile":
        pygame.draw.arc(pen.surf, (130, 60, 50),
                        pygame.Rect(int((cx - 1.7) * pen.s), int((mouth_y - 1.6) * pen.s),
                                    int(3.4 * pen.s), int(2.2 * pen.s)), math.pi * 1.1, math.pi * 1.9,
                        max(1, int(0.55 * pen.s)))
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


def _hat(pen, st, cx, cy, hh, back):
    hat = st.get("hat")
    if not hat:
        return
    col = st.get("hat_color", (90, 70, 50))
    top = cy - hh / 2
    skin = SKIN.get(st.get("skin", "fair"), (236, 200, 170)) if isinstance(st.get("skin", "fair"), str) \
        else st["skin"]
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
            _face(pen, st, cx, cy + 0.5, hh * 0.86)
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


def _prop(pen, st, hx, hy, frame, back, side_view):
    prop = st.get("prop")
    if not prop:
        return
    if prop == "hammer":
        pen.limb((110, 76, 44), (hx, hy - 3), (hx + 0.5, hy + 8), 1.4)
        pen.rect((120, 120, 128), hx - 2.2, hy + 7, 5.2, 3.0)
    elif prop in ("staff", "spear"):
        pen.limb((120, 86, 50), (hx + 0.3, H_U - 1.0), (hx + 0.3, 2.0 if prop == "staff" else 0.0), 1.3)
        if prop == "spear":
            pen.poly((190, 194, 204), [(hx - 0.9, 4.5), (hx + 1.5, 4.5), (hx + 0.3, -2.0)])
        else:
            pen.circle((120, 86, 50), hx + 0.3, 2.4, 1.2)
    elif prop == "lute" and not back:
        cx = W_U / 2
        pen.limb((120, 76, 40), (cx + 2.0, hy - 6), (cx + 9.0, hy - 16), 1.5)
        pen.ellipse((176, 116, 58), cx + 0.8, hy - 4.0, 8.5, 7.0)
        pen.circle((60, 36, 20), cx + 1.2, hy - 4.6, 1.2, False)
    elif prop == "book":
        if not back:
            cx = W_U / 2
            pen.rect((110, 40, 36), cx - 3.0, hy - 9.0, 6.0, 7.0)
            pen.rect((236, 226, 196), cx - 2.4, hy - 8.4, 4.8, 0.8, False)
    elif prop == "basket":
        pen.ellipse((170, 128, 70), hx + 0.8, hy + 2.2, 6.0, 4.4)
        pen.ellipse((210, 60, 50), hx - 0.4, hy + 0.6, 1.8, 1.8, False)
        pen.ellipse((90, 160, 70), hx + 1.6, hy + 0.5, 1.8, 1.6, False)
    elif prop == "mug":
        pen.rect((150, 110, 70), hx - 1.4, hy - 1.2, 2.8, 3.4)
        pen.rect((246, 240, 220), hx - 1.4, hy - 1.6, 2.8, 0.8, False)
    elif prop == "sword":
        pen.limb((60, 44, 30), (hx - 1.0, hy - 1.0), (hx + 0.2, hy + 14.0), 1.5)
        pen.rect((200, 170, 80), hx - 2.0, hy - 2.0, 3.2, 0.9, False)


def _draw_side(pen, st, frame):
    """Profile facing +x (right)."""
    b = st.get("build", 1.0)
    skin = SKIN.get(st.get("skin", "fair"), (236, 200, 170)) if isinstance(st.get("skin", "fair"), str) \
        else st["skin"]
    tunic = st.get("tunic", (120, 90, 60))
    legs = st.get("legs", (80, 70, 60))
    boots = st.get("boots", (70, 50, 35))
    outfit = st.get("outfit", "tunic")
    body = tunic if outfit != "armor" else st.get("armor", (150, 152, 158))
    hh, ht, hb, sh, hip = _layout(st)
    cx = W_U / 2
    hw = 4.6 * b
    ang = {0: 0.0, 1: 0.38, 2: -0.38}[frame]
    leg_len = H_U - 2.0 - hip
    cloak = st.get("cloak")
    if cloak:
        pen.poly(cloak, [(cx - 1.0, sh + 0.5), (cx - hw - 0.5, sh + 2.0), (cx - hw - 3.5 - abs(ang) * 3, H_U - 8),
                         (cx - 1.0, H_U - 9)])
    # far arm and leg (darker)
    for sign, shade in ((-1, 0.72), (1, 1.0)):
        a = ang * sign
        fx = cx + math.sin(a) * leg_len
        fy = hip + math.cos(a) * leg_len
        if outfit not in ("robe", "dress") or True:
            pen.limb(_c(legs, shade), (cx, hip), (fx, fy - 2.5), 4.0)
            pen.poly(_c(boots, shade), [(fx - 2.0, fy - 6.0), (fx + 2.0, fy - 6.0), (fx + 2.4, fy - 1.6),
                                        (fx + 4.2, fy - 1.4), (fx + 4.2, fy + 0.4), (fx - 2.2, fy + 0.4)])
        if sign == -1:
            aa = -a * 0.9
            hx, hy = cx + math.sin(aa) * 12.0, sh + 2.5 + math.cos(aa) * 12.0
            pen.limb(_c(body, 0.72), (cx, sh + 2.5), (hx, hy), 3.4)
            pen.circle(_c(skin, 0.75), hx, hy + 0.6, 1.5)
    if outfit in ("robe", "dress"):
        bottom = H_U - 3.5 if outfit == "robe" else H_U - 5.5
        pen.poly(tunic, [(cx - hw, sh + 7), (cx + hw, sh + 7), (cx + hw + 2.5 + ang * 3, bottom),
                         (cx - hw - 2.5 + ang * 3, bottom)])
    torso_bot = hip + 2.5 if outfit not in ("robe", "dress") else hip
    pen.poly(body, [(cx - hw, sh + 1.0), (cx + hw * 0.9, sh + 1.0), (cx + hw * 1.05, sh + 9),
                    (cx + hw * 0.85, torso_bot), (cx - hw * 0.9, torso_bot)])
    if outfit == "armor" and st.get("tabard"):
        pen.poly(st["tabard"], [(cx - hw * 0.3, sh + 1.5), (cx + hw * 0.95, sh + 1.5),
                                (cx + hw * 0.95, hip + 9), (cx - hw * 0.3, hip + 9)])
    if st.get("apron"):
        pen.poly(st["apron"], [(cx + hw * 0.6, sh + 6), (cx + hw * 1.15, sh + 7),
                               (cx + hw * 1.2, hip + 12), (cx + hw * 0.6, hip + 12)])
    pen.rect(st.get("belt", (70, 46, 28)), cx - hw * 0.95, hip - 1.2, hw * 1.9, 2.0, False)
    # near arm
    aa = ang * 0.9
    hx, hy = cx + math.sin(aa) * 12.0, sh + 2.5 + math.cos(aa) * 12.0
    pen.limb(body if outfit != "robe" else tunic, (cx, sh + 2.5), (hx, hy), 3.6)
    pen.circle(skin if not st.get("gloves") else st["gloves"], hx, hy + 0.6, 1.6)
    _prop(pen, st, hx + 0.5, hy - 0.5, frame, False, True)
    # head in profile
    pen.rect(_c(skin, 0.86), cx - 1.6, hb - 1.6, 3.4, 4.0, False)
    hcx, hcy = cx + 0.6, ht + hh / 2
    pen.ellipse(skin, hcx, hcy, hh * 0.80, hh)
    pen.poly(skin, [(hcx + hh * 0.36, hcy - 1.0), (hcx + hh * 0.36 + 1.8, hcy + 1.5),
                    (hcx + hh * 0.36, hcy + 2.0)], False)
    pen.circle(st.get("eyes", (60, 50, 40)), hcx + hh * 0.22, hcy - 0.2, 0.6, False)
    pen.line((130, 60, 50), (hcx + hh * 0.22, hcy + hh * 0.25), (hcx + hh * 0.36, hcy + hh * 0.24), 0.5)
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
                            (hcx + hh * 0.30, hcy + hh * (1.2 if long else 0.6)), (hcx + hh * 0.05,
                                                                                hcy + hh * (0.95 if long else 0.5))])
        elif beard in ("goatee", "mustache"):
            pen.rect(bcol, hcx + hh * 0.2, hcy + hh * 0.17, 2.4, 0.9, False)
    if hat in ("hood", "coif", "wimple"):
        outer = st.get("hat_color", (90, 70, 50)) if hat != "wimple" else st.get("veil", (40, 40, 60))
        pen.poly(outer, [(hcx + hh * 0.18, hcy - hh * 0.55), (hcx - hh * 0.5, hcy - hh * 0.45),
                         (hcx - hh * 0.62, hcy + hh * 0.6), (hcx - hh * 0.2 + (2 if hat == "hood" else 0),
                                                            hcy + hh * 0.75),
                         (hcx + hh * 0.1, hcy + hh * 0.2), (hcx + hh * 0.22, hcy - hh * 0.25)])
        if hat == "wimple":
            pen.poly((240, 240, 236), [(hcx + hh * 0.1, hcy - hh * 0.5), (hcx + hh * 0.28, hcy - hh * 0.42),
                                       (hcx + hh * 0.2, hcy + hh * 0.7), (hcx - hh * 0.05, hcy + hh * 0.7)],
                     False)
    else:
        if style not in ("bald",):
            if style == "wild":
                pen.ellipse(hair, hcx - hh * 0.25, hcy - hh * 0.05, 4.0, hh * 0.5)
            else:
                pen.poly(hair, [(hcx + hh * 0.30, hcy - hh * 0.40), (hcx, hcy - hh * 0.54),
                                (hcx - hh * 0.40, hcy - hh * 0.36), (hcx - hh * 0.42, hcy + hh * (
                                    0.6 if style == "long" else 0.12)), (hcx - hh * 0.15, hcy + hh * (
                                        0.55 if style == "long" else 0.1)), (hcx - hh * 0.05, hcy - hh * 0.22),
                                (hcx + hh * 0.30, hcy - hh * 0.26)])
                if style == "braid":
                    for k in range(4):
                        pen.ellipse(_c(hair, 0.95), hcx - hh * 0.42, hcy + hh * 0.3 + k * 2.4, 2.8, 2.8)
                if style == "bun":
                    pen.circle(hair, hcx - hh * 0.45, hcy - hh * 0.15, 2.6)
        if hat:
            _hat(pen, st, hcx, hcy, hh, True)


# --------------------------------------------------------------------- public
def render_view(style: dict, view: str, frame: int, scale: int = DRAW_SCALE) -> pygame.Surface:
    surf = pygame.Surface((W_U * scale, H_U * scale), pygame.SRCALPHA)
    pen = _Pen(surf, scale)
    if view == "side":
        _draw_side(pen, style, frame)
    else:
        _draw_front(pen, style, frame, back=(view == "back"))
    return surf


def build_npc_sprites(style: dict) -> dict:
    """{(view, frame): SpriteImage} for views front/back/side and frames 0..2."""
    out = {}
    for view in ("front", "back", "side"):
        for frame in (0, 1, 2):
            big = render_view(style, view, frame)
            small = pygame.transform.smoothscale(big, SPRITE_PX)
            out[(view, frame)] = SpriteImage.from_surface(small)
    for frame in (0, 1, 2):
        out[("side_m", frame)] = out[("side", frame)].flipped()
    return out


def build_portrait(style: dict, size: int = 150) -> pygame.Surface:
    """Head-and-shoulders portrait on a painted backdrop."""
    s = 10
    big = render_view(style, "front", 0, scale=s)
    hh, ht, hb, sh, hip = _layout(style)
    crop_h = int(min(H_U, sh + 14) * s)
    crop_w = crop_h
    x0 = (W_U * s - crop_w) // 2
    region = pygame.Rect(x0, 0, crop_w, crop_h).clip(big.get_rect())
    face = big.subsurface(region).copy()
    bg = pygame.Surface((region.w, region.h))
    top_c = style.get("backdrop", (96, 70, 52))
    for y in range(region.h):
        f = y / max(1, region.h - 1)
        pygame.draw.line(bg, _c(top_c, 1.15 - 0.5 * f), (0, y), (region.w, y))
    bg.blit(face, (0, int(region.h * 0.06)))
    return pygame.transform.smoothscale(bg, (size, size))
