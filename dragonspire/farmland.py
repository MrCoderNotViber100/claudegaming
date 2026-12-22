"""The land around the walled town: Lower Eldmoor, the village south of the river, and the farms.

Everything is laid out in fixed rectangles so that lanes, fields and houses never
collide.  Fields are hedged or walled, with a gap in the middle of every side, and
hold standing crops that people can wade through (``World.plant``).
"""

from __future__ import annotations

import math

from .landscape import Prop
from .materials import M

# (x0, y0, x1, y1): dirt roads and lanes
ROADS = [
    (62, 100, 66, 163),        # south road, from the gate through the lower village
    (12, 128, 214, 131),       # the long street, west fields to far farms
    (66, 101, 104, 103),       # river path to the middle bridge
    (100, 102, 104, 128),
    (150, 73, 154, 160),       # east lane, over the third bridge
    (138, 70, 214, 73),        # east road
    (12, 56, 34, 59),          # west road, from the west gate
    (12, 59, 16, 128),         # west lane, past the mill
    (16, 101, 26, 104),        # to the mill's door
]
BRIDGES = (12, 62, 100, 150)   # west edges of the 4 m wide bridges

# kind, x0, y0, x1, y1, border (the rectangle includes its hedge or wall)
FIELDS = [
    ("wheat", 18, 61, 32, 74, "hedge"),
    ("cabbage", 18, 76, 32, 88, "wall"),
    ("pasture", 14, 36, 32, 46, "hedge"),
    ("flax", 18, 114, 40, 119, "none"),
    ("wheat", 12, 133, 39, 149, "hedge"),
    ("barley", 14, 151, 39, 168, "wall"),
    ("cabbage", 120, 115, 148, 126, "hedge"),
    ("wheat", 107, 133, 127, 150, "hedge"),
    ("pasture", 129, 142, 148, 151, "wall"),
    ("corn", 107, 152, 127, 168, "hedge"),
    ("stubble", 129, 153, 148, 168, "hedge"),
    ("wheat", 157, 114, 181, 126, "hedge"),
    ("barley", 157, 133, 181, 149, "hedge"),
    ("furrow", 157, 151, 181, 168, "wall"),
    ("wheat", 183, 133, 213, 149, "hedge"),
    ("flax", 183, 151, 213, 168, "hedge"),
    ("corn", 184, 113, 213, 118, "none"),
    ("cabbage", 41, 160, 60, 169, "none"),
    ("corn", 68, 158, 99, 169, "hedge"),
    ("wheat", 157, 75, 179, 87, "hedge"),
    ("barley", 157, 89, 179, 103, "hedge"),
    ("corn", 181, 75, 197, 87, "wall"),
    ("flax", 199, 75, 213, 87, "hedge"),
    ("stubble", 181, 89, 197, 102, "hedge"),
    ("pasture", 157, 63, 176, 69, "wall"),
    ("orchard", 197, 60, 213, 69, "hedge"),
    ("barley", 204, 40, 219, 57, "wall"),
    ("cabbage", 139, 91, 149, 103, "wall"),
]
CROPS = {
    "wheat": (0.85, M.WHEAT_SIDE, M.WHEAT), "barley": (0.72, M.WHEAT_SIDE, M.BARLEY),
    "corn": (0.5, M.CROP_SIDE, M.GREEN_CORN), "flax": (0.6, M.CROP_SIDE, M.FLAX),
    "cabbage": (0.22, M.CROP_SIDE, M.CABBAGE), "furrow": (0.0, M.DIRT, M.FURROW),
    "stubble": (0.0, M.DIRT, M.STUBBLE),
}
# farmhouse, barn, side of their doors, name of the place
FARMS = [
    ((17, 48, 23, 54), (25, 47, 32, 54), "s", "west_farm"),
    ((178, 63, 184, 69), (186, 62, 194, 69), "s", "east_farm"),
    ((24, 121, 30, 127), (32, 120, 39, 127), "s", "mill_farm"),
    ((130, 133, 136, 139), (138, 133, 146, 140), "n", "south_farm"),
    ((184, 121, 190, 127), (192, 120, 200, 127), "s", "far_farm"),
]
VILLAGE = (38, 112, 106, 160)
MILLS = [(20.5, 95.5), (205.5, 95.5)]
# ground kept level, so that houses and roads need no steps
FLAT = ROADS + [VILLAGE, (104, 114, 122, 130), (14, 87, 36, 101), (199, 89, 212, 102)] + \
    [(min(h[0], b[0]) - 1, min(h[1], b[1]) - 1, max(h[2], b[2]) + 1, max(h[3], b[3]) + 1) for h, b, *_ in FARMS]


def build_farmland(b) -> None:
    lay_roads(b)
    _lower_village(b)
    for farmhouse, barn, side, name in FARMS:
        _farm(b, farmhouse, barn, side, name)
    for (cx, cy) in MILLS:
        _windmill(b, cx, cy)
    for f in FIELDS:
        _field(b, *f)
    b.fields = [f[:5] for f in FIELDS]


def lay_roads(b) -> None:
    w = b.w
    for (x0, y0, x1, y1) in ROADS:
        for x in range(x0, x1):
            for y in range(y0, y1):
                if w.top[x, y] not in (M.WATER, M.PLANKS) and w.heights[x, y] < 3:
                    w.set_cell(x, y, 0.0, M.DIRT, M.DIRT)
                    b.reserved[x, y] = True


# -------------------------------------------------------------------- fields
def _field(b, kind, x0, y0, x1, y1, border) -> None:
    w, rng = b.w, b.rng
    b.reserved[x0:x1, y0:y1] = True
    mx, my = (x0 + x1) // 2, (y0 + y1) // 2
    inner = (x0, y0, x1, y1)
    if border != "none":
        for x in range(x0, x1):
            for y in range(y0, y1):
                if x not in (x0, x1 - 1) and y not in (y0, y1 - 1):
                    continue
                if x in (mx - 1, mx) or y in (my - 1, my):
                    continue                                       # the way in
                h = w.height_at(x, y)
                if border == "hedge":
                    w.set_cell(x, y, h + rng.choice((0.9, 1.0, 1.0, 1.15)), M.HEDGE, M.HEDGE)
                else:
                    w.set_cell(x, y, h + rng.choice((0.7, 0.8, 0.8, 0.9)), M.MOSSY_STONE, M.MOSSY_STONE)
        inner = (x0 + 1, y0 + 1, x1 - 1, y1 - 1)
    ix0, iy0, ix1, iy1 = inner
    if kind in CROPS:
        crop, face, top = CROPS[kind]
        w.plant(ix0, iy0, ix1, iy1, crop, face, top)
        if crop > 0.4:                                             # a cart track along the middle
            for x in range(ix0, ix1):
                w.plant(x, my - 1, x + 1, my, 0.0, M.DIRT, M.DIRT)

    def prop(kind_, x, y, height, radius=0.0):
        b.props.append(Prop(kind_, x, y, w.height_at(x, y), height, radius))

    if kind == "orchard":
        b.poi["orchard"] = (mx, my)
        for x in range(ix0 + 1, ix1 - 1, 4):
            for y in range(iy0 + 1, iy1, 3):
                prop("apple_tree", x + 0.5, y + 0.5, 3.4 * rng.uniform(0.9, 1.1), 0.25)
        prop("beehive", ix1 - 1.5, iy0 + 2.0, 1.0, 0.3)
        prop("beehive", ix1 - 1.6, iy0 + 3.6, 1.0, 0.3)
    elif kind == "stubble":
        for (x, y) in ((ix0 + 2, iy0 + 2), (ix1 - 4, iy1 - 4)):    # hayricks to climb
            z = w.height_at(x, y)
            w.set_rect(x, y, x + 3, y + 3, z + 1.2, M.HAY, M.HAY)
            w.set_cell(x + 1, y + 1, z + 2.4, M.HAY, M.HAY)
        for x in range(ix0 + 2, ix1 - 1, 3):
            for y in range(iy0 + 1, iy1 - 1, 3):
                px, py = x + rng.uniform(0.2, 0.8), y + rng.uniform(0.2, 0.8)
                if rng.random() < 0.75 and abs(y - my) > 1 and w.max_height_in_circle(px, py, 0.7) < w.height_at(px, py) + 0.6:
                    prop("sheaf", px, py, 1.15)
    elif kind in ("wheat", "cabbage", "barley", "furrow") and rng.random() < 0.8:
        prop("scarecrow", mx + 3.5, my + 2.5, 2.1, 0.2)
    elif kind == "pasture":
        prop("trough", mx + 0.5, iy0 + 1.0, 0.7, 0.4)
        herd = "cow" if y0 == 63 else "sheep"
        for _ in range(5 if herd == "cow" else 8):
            b.animals.append((herd, rng.uniform(ix0 + 1.5, ix1 - 1.5), rng.uniform(iy0 + 1.5, iy1 - 1.5), 5.0))


# -------------------------------------------------------------------- buildings
def _barn(b, rect, side, name="barn", h=5.6, roof=M.THATCH):
    """A tall barn: double doors, hay stacked inside as steps up to a loft."""
    w = b.w
    x0, y0, x1, y1 = rect
    w.set_rect(x0, y0, x1, y1, h, M.PLANKS, roof)
    mx = (x0 + x1) // 2
    dy, out = (y1 - 1, (0, 1)) if side == "s" else (y0, (0, -1))
    r = b.room(name, rect, (x0 + 1, y0 + 1, x1 - 1, y1 - 1), [(mx - 1, dy), (mx, dy)], out, ceil=4.6, door_h=3.2,
               floor_mat=M.DIRT, ceil_mat=M.CEILING, wall_mat=M.PLANKS)
    w.shut[mx - 1:mx + 1, dy] = M.TIMBER_DOOR
    far = y0 + 1 if side == "s" else y1 - 2
    for x, top in ((x0 + 1, 2.4), (x0 + 2, 1.2), (x1 - 2, 1.6)):
        w.carve(x, far, x + 1, far + 1, top, 4.6, M.HAY, M.CEILING)
        w.inner[x, far] = M.HAY
    r["lights"] += [(mx, dy + 0.5, 3.5, 0.9), (mx, (y0 + y1) / 2, 3.0, 0.4)]
    r["treasure"] += [(x0 + 1.5, far + 0.5), (x1 - 1.5, (y0 + y1) // 2 + 0.5)]
    r["done"] = True
    b.props.append(Prop("sacks", x1 - 1.6, (y0 + y1) / 2 + (0.8 if side == "n" else -0.8), 0.0, 0.6, 0.0))
    b.houses.append((x0, y0, x1, y1, h))
    b.reserved[x0:x1, y0:y1] = True
    return r


def _farm(b, farmhouse, barn, side, name) -> None:
    w, rng = b.w, b.rng
    x0, x1 = min(farmhouse[0], barn[0]) - 1, max(farmhouse[2], barn[2]) + 1
    y0, y1 = min(farmhouse[1], barn[1]) - 1, max(farmhouse[3], barn[3]) + 1
    w.set_rect(x0, y0, x1, y1, 0.0, M.DIRT, M.DIRT)
    b.reserved[x0:x1, y0:y1] = True
    b.house(*farmhouse, 3.8, "timber", side, roof=M.THATCH)
    _barn(b, barn, side)
    yard = farmhouse[3] + 0.6 if side == "s" else farmhouse[1] - 0.6
    gap = (farmhouse[2] + barn[0]) / 2
    b.poi[name] = (gap, yard)
    back = -1 if side == "s" else 1
    # odds and ends between the buildings, clear of both doors
    mid = (farmhouse[1] + farmhouse[3]) / 2
    b.props.append(Prop("barrel", gap, mid + back * 1.5, 0.0, 1.0, 0.33))
    b.props.append(Prop("wheelbarrow", gap, mid - back * 0.3, 0.0, 0.8, 0.0))
    out = 1.6 if side == "s" else -1.6
    for k in range(rng.randint(3, 5)):
        b.animals.append(("chicken", gap - 3 + 1.5 * k, yard + out * rng.uniform(0.2, 0.9), 4.0))
    b.animals.append(("pig", farmhouse[0] - 0.5 if farmhouse[0] < 170 else barn[2] + 0.5, mid, 3.0))


def _windmill(b, cx, cy) -> None:
    w = b.w
    x0, y0 = int(cx) - 3, int(cy) - 3
    for x in range(x0, x0 + 8):
        for y in range(y0, y0 + 8):
            if (x + 0.5 - cx) ** 2 + (y + 0.5 - cy) ** 2 < 9.5:
                w.set_cell(x, y, 9.5, M.TIMBER, M.THATCH)
    door = (int(cx), y0 + 6)
    b.room("windmill", (x0, y0, x0 + 8, y0 + 8), (x0 + 2, y0 + 2, x0 + 5, y0 + 6), [door], (0, 1), ceil=3.0)
    w.face[door] = M.TIMBER
    b.reserved[x0 - 1:x0 + 8, y0 - 1:y0 + 8] = True
    b.windmills.append((cx, cy, 9.5))
    b.poi.setdefault("windmill", (cx, y0 + 7.5))


# -------------------------------------------------------------------- the lower village
def _lower_village(b) -> None:
    w = b.w
    x0, y0, x1, y1 = VILLAGE
    b.reserved[x0:x1, y0:y1] = True
    # cottages along the street, the south road and around the green
    rows = [(41, 121, 61, 127, "x", "s"), (67, 121, 91, 127, "x", "s"), (41, 133, 61, 139, "x", "n"),
            (68, 150, 99, 156, "x", "n"), (55, 141, 61, 159, "y", "e"), (42, 142, 48, 158, "y", "e")]
    for (rx0, ry0, rx1, ry1, axis, side) in rows:
        b.row_of_houses(rx0, ry0, rx1, ry1, axis, side, 3.2, 4.3, 6, 7, roof=M.THATCH)
    for (gx0, gy0, gx1, gy1) in ((41, 119, 61, 121), (67, 119, 91, 121), (49, 142, 54, 158), (68, 156, 99, 158)):
        _gardens(b, gx0, gy0, gx1, gy1)
    for (sx0, sy0, sx1, sy1) in ((41, 139, 54, 141), (48, 140, 50, 158)):      # paths to the back cottages
        w.set_rect(sx0, sy0, sx1, sy1, 0.0, M.DIRT, M.DIRT)
    w.set_rect(54, 139, 62, 141, 0.0, M.DIRT, M.DIRT)

    # ---- the alehouse
    ax0, ay0, ax1, ay1 = 92, 119, 99, 127
    w.set_rect(ax0, ay0, ax1, ay1, 5.0, M.TIMBER, M.ROOF_RED)
    for x in range(ax0, ax1):
        for y in range(ay0, ay1):
            w.face[x, y] = M.TIMBER_WINDOW if (x + y) % 2 else M.TIMBER
    pub = b.room("alehouse", (ax0, ay0, ax1, ay1), (ax0 + 1, ay0 + 1, ax1 - 1, ay1 - 1), [(95, 126)], (0, 1),
                 ceil=3.0, door_h=2.4)
    w.face[95, 126] = M.TIMBER
    w.carve(93, 122, 95, 123, 1.0, 3.0, M.TABLETOP)                            # the bar
    w.inner[93:95, 122] = M.CRATE
    w.inner[93:98, 119] = M.CUPBOARD
    w.inner[98, 121:123] = M.HEARTH
    for (tx, ty) in ((97, 124), (93, 124)):
        w.carve(tx, ty, tx + 1, ty + 1, 0.8, 3.0, M.TABLETOP)
        w.inner[tx, ty] = M.PLANKS
        b.props.append(Prop("candle", tx + 0.5, ty + 0.3, 0.8, 0.35, 0.0))
    pub["lights"] += [(97.8, 122.0, 3.0, 0.8), (95.5, 126.0, 2.5, 0.8), (94.0, 124.5, 1.6, 0.35)]
    pub["treasure"] += [(93.5, 120.5), (97.5, 125.5)]
    pub["done"] = True
    b.houses.append((ax0, ay0, ax1, ay1, 5.0))
    b.poi["alehouse"] = (95.5, 128.0)

    # ---- the tithe barn
    _barn(b, (106, 116, 118, 126), "s", h=6.8, roof=M.ROOF_RED)
    b.reserved[104:120, 114:128] = True
    w.set_rect(107, 126, 117, 128, 0.0, M.DIRT, M.DIRT)
    b.poi["tithe_barn"] = (112.0, 127.0)
    b.props.append(Prop("cart", 108.4, 127.2, 0.0, 1.4, 0.6))

    # ---- the green: pond, well, maypole, stalls, benches, an old oak
    for x in range(84, 95):
        for y in range(136, 145):
            if (x + 0.5 - 89.5) ** 2 / 20 + (y + 0.5 - 140.5) ** 2 / 9 < 1:
                w.set_cell(x, y, -0.5, M.DIRT, M.WATER)
    for (dx, dy) in ((-2.5, 0.6), (0.4, -1.2), (2.2, 0.8), (-0.6, 1.5)):
        b.animals.append(("duck", 89.5 + dx, 140.5 + dy, 3.5))
    w.set_rect(70, 134, 72, 136, 0.9, M.MOSSY_STONE, M.WATER)
    b.props.append(Prop("maypole", 77.5, 141.5, 0.0, 7.0, 0.2))
    b.props.append(Prop("oak", 71.5, 146.5, 0.0, 6.4, 0.5))
    b.props.append(Prop("oak", 96.5, 134.5, 0.0, 5.4, 0.4))
    for (bx, by) in ((74, 147), (80, 147), (83, 134)):
        w.set_rect(bx, by, bx + 2, by + 1, 0.5, M.PLANKS, M.PLANKS)
    for (sx, sy, cloth) in ((75, 133, M.CLOTH_GREEN), (79, 133, M.CLOTH_RED)):
        w.set_rect(sx, sy, sx + 2, sy + 1, 1.3, cloth, cloth)
    for k in range(10):
        a = k / 10 * 2 * math.pi
        b.props.append(Prop("flowers", 77.5 + 3.6 * math.cos(a), 141.5 + 3.6 * math.sin(a), 0.0, 0.45))
    b.poi["village_green"] = (77.5, 138.5)

    # ---- what the dragon left of the ferryman's row
    _burnt_cottage(b, 42, 113, 48, 118)
    _burnt_cottage(b, 52, 113, 58, 118)
    b.animals += [("chicken", 50.5 + k, 140.0 + k % 2, 3.0) for k in range(4)]
    for (x, y) in ((60.5, 131.8), (67.4, 131.8), (61.2, 146.0), (67.2, 145.0), (80.0, 127.6), (99.6, 131.6),
                   (82.5, 146.6)):
        b.lamp(x, y)
    b.props.append(Prop("sign", 67.3, 127.4, 0.0, 1.7, 0.12))
    b.props.append(Prop("cart", 60.7, 163.8, w.height_at(60.7, 163.8), 1.4, 0.6))


def _gardens(b, x0, y0, x1, y1) -> None:
    """Kitchen gardens: strips of cabbages, flowers and the odd bush."""
    w, rng = b.w, b.rng
    for x in range(x0, x1):
        for y in range(y0, y1):
            if w.heights[x, y] == 0.0 and (x, y) not in b.door_fronts and (x // 3) % 2 == 0:
                w.plant(x, y, x + 1, y + 1, 0.2, M.CROP_SIDE, M.CABBAGE)
    for _ in range((x1 - x0) // 4):
        x, y = rng.uniform(x0 + 0.5, x1 - 0.5), rng.uniform(y0 + 0.5, y1 - 0.5)
        if w.height_at(x, y) == 0.0 and (int(x), int(y)) not in b.door_fronts:
            b.props.append(Prop(rng.choice(("flowers", "bush")), x, y, 0.0, 0.6))


def _burnt_cottage(b, x0, y0, x1, y1) -> None:
    """Charred walls without a roof, open to the south, with new timber stacked beside."""
    w, rng = b.w, b.rng
    w.set_rect(x0 - 1, y0, x1 + 1, y1 + 1, 0.0, M.DIRT, M.SCORCHED)
    for x in range(x0, x1):
        for y in range(y0, y1):
            if x in (x0, x1 - 1) or y == y0 or (y == y1 - 1 and not x0 + 1 < x < x1 - 2):
                corner = x in (x0, x1 - 1) and y in (y0, y1 - 1)
                w.set_cell(x, y, 3.2 if corner else rng.choice((0.8, 1.4, 2.0, 2.6)), M.CHARRED, M.CHARRED)
    w.set_rect(x1, y1 - 1, x1 + 1, y1 + 1, 0.6, M.PLANKS, M.PLANKS)
