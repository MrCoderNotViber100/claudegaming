"""The two cutscenes: how the Ash-Wing came to Eldmoor, and what happened when it was dead.

Both are lists of :class:`~dragonspire.cutscene.Shot` played on a :class:`~dragonspire.cutscene.Stage`.
Coordinates are those of the map (x east, y south); see ``farmland.py`` for the village.
"""

from __future__ import annotations

import math

from .cutscene import Cutscene, Puppet, Shot, look, mix, smooth
from .renderer import Camera

NORTH, SOUTH, WEST = -math.pi / 2, math.pi / 2, math.pi
DAY, GOLDEN, EMBER = (255, 255, 255), (255, 232, 200), (255, 206, 172)
DUSK, DAWN = (206, 156, 150), (255, 226, 190)
MAYPOLE = (77.5, 141.5)
# where the roofs along the green catch fire, from east to west
HEARTH_ROOFS = ((96.0, 125.0), (89.0, 124.0), (87.0, 125.8), (84.6, 123.4), (79.6, 125.6), (77.8, 123.0), (75.8, 125.4),
                (72.4, 125.6), (70.6, 122.8), (68.4, 125.4), (58.5, 124.5), (54.5, 125.2), (51.5, 122.5))
WEST_ROOFS = ((58.5, 134.5), (55.5, 137.0), (58.0, 142.5), (57.0, 146.0), (58.5, 151.5), (47.0, 144.0))


def glide(eye0, eye1, at0, at1=None, ease=smooth):
    """A camera sliding from one place to another while its gaze goes from ``at0`` to ``at1``."""
    at1 = at1 or at0

    def cam(st, u, t):
        k = ease(u)
        return look(mix(eye0, eye1, k), mix(at0, at1, k))
    return cam


def _dragon_at(st) -> tuple:
    d = st.dragon.d
    return d.x, d.y, d.z + 2.2


def _hero_at(st) -> tuple:
    h = st.hero
    return h.x, h.y, h.z + 1.3


# ==================================================================== opening
def _harvest(st) -> None:
    st.bring_townsfolk()
    for i, (x, y) in enumerate(((21.5, 140.4), (24.0, 138.6), (27.0, 140.2))):
        st.actor(("reaper", "reaper2", "farmer")[i], x, y, WEST, "scythe").phase = i * 0.3
    st.actor("farmwife", 28.6, 143.2, NORTH, "rake")
    st.actor("farmgirl", 19.0, 143.0).go([(33.0, 141.4), (37.5, 141.4), (37.5, 130.5)], "carry", 1.0)


def _omen(st) -> None:
    """The dancing stops; everybody looks north."""
    for i, nid in enumerate(("tib", "nan", "col", "wyn")):
        st.who[nid].do("gaze", NORTH, 0.2 * i)
    for nid, x, y, action in (("reeve", 73.6, 139.6, "point"), ("gwen", 80.4, 138.4, "gaze"), ("isolde", 71.2, 137.4, "gaze"),
                              ("dunstan", 82.6, 139.8, "point")):
        a = st.who[nid].do(action, NORTH)
        a.x, a.y = x, y
    st.dragon = Puppet(st, 96.0, 84.0, 36.0)
    st.dragon.fly([(96, 84, 36), (90, 100, 27), (83, 118, 18), (78, 136, 13.5), (74, 158, 14)], 6.0)


def _burning_run(st) -> None:
    """West along the cottages, breathing fire; the roofs catch where it has passed."""
    st.unlit = list(HEARTH_ROOFS)
    st.dragon.fly([(116, 128, 19), (102, 125.5, 13), (88, 124.5, 11), (74, 124.5, 11), (60, 125, 12), (42, 129, 20)], 6.4)
    runs = (("gwen", 86.0, 129.6, 82.0, 147.0), ("isolde", 78.0, 128.6, 74.2, 146.0), ("reeve", 73.4, 130.0, 73.0, 147.4),
            ("dunstan", 83.4, 128.6, 83.2, 147.4), ("tib", 80.0, 134.0, 79.2, 148.0), ("nan", 76.0, 133.0, 76.2, 148.4),
            ("col", 74.0, 136.0, 72.6, 148.0), ("wyn", 82.0, 133.0, 80.6, 147.6))
    for i, (nid, x, y, tx, ty) in enumerate(runs):
        a = st.who[nid].go([(tx, ty)], "flee", 3.0 + 0.3 * (i % 3), then="cower")
        a.x, a.y, a.facing = x, y, SOUTH
    st.who["granny"].do("cower", SOUTH)
    extra = st.actor("townsman", 66.5, 128.5)
    extra.go([(64.0, 134.0), (63.5, 160.0)], "flee", 3.4)


def _burn(st, t, dt) -> None:
    d = st.dragon.d
    if 0.9 < t < 5.4:
        d.breathing = 0.25
    x, _ = st.dragon.scorching()
    for spot in list(st.unlit):
        if x < spot[0] + 1.0 and t > 1.0:
            st.unlit.remove(spot)
            st.ignite(*spot, 3.6 + 1.5 * st.rng.random())
            st.sound("fireball", *spot, 0.8)


def _flight(st) -> None:
    """Down the south road, away from the flames."""
    for x, y in WEST_ROOFS:
        st.ignite(x, y, 4.2)
    st.dragon.fly([(50, 104, 26), (60, 118, 17), (66, 132, 13), (66, 150, 14), (60, 176, 22)], 5.2)
    lanes = ((62.2, 141.0), (63.4, 138.5), (64.6, 142.5), (65.2, 136.0), (62.8, 134.0), (64.2, 131.5), (65.6, 145.0))
    for (x, y), nid in zip(lanes, ("gwen", "tib", "reeve", "isolde", "dunstan", "wyn", "col"), strict=True):
        a = st.who[nid].go([(x, y + 9.0), (x + 0.4, 163.5)], "flee", 3.6 + 0.4 * st.rng.random(), then="cower")
        a.x, a.y, a.facing = x, y, SOUTH
    a = st.who["granny"].do("cower", SOUTH)
    a.x, a.y = 66.6, 149.5


def _landing(st) -> None:
    st.dragon.act("ground")
    d = st.dragon.d
    d.x, d.y, d.z = 75.5, 133.5, 0.0
    d.yaw = math.atan2(147.0 - d.y, 69.0 - d.x)
    st.dragon.act("intro")
    d.timer = 0.15
    st.shake = 1.2
    st.sound("stomp", d.x, d.y, 1.6)
    st.particles.emit(d.x, d.y, 0.3, 90, (132, 118, 100), color_end=(70, 62, 54), speed=6.5, life=1.4, spread=1.8, up=1.0,
                      gravity=3.0, size=0.14, drag=1.5)
    for nid, x, y in (("granny", 71.6, 143.6), ("nan", 72.8, 144.4), ("reeve", 68.6, 141.0)):
        a = st.who[nid].do("cower", math.atan2(y - d.y, x - d.x))
        a.x, a.y, a.facing = x, y, a.want


def _roar(st) -> None:
    st.noise("roar", 1.0)
    st.shake = 1.4


def _homeward(st) -> None:
    st.dragon.fly([(73, 136, 5), (78, 129, 11), (86, 119, 17), (98, 106, 23), (116, 88, 31), (142, 66, 40)], 8.5)
    for a in st.who.values():
        if a.action in ("flee", "cower") and a.y > 126:
            a.do("gaze" if a.style_key != "granny" else "cower", -0.9)
    for nid, x, y in (("gwen", 70.0, 146.0), ("isolde", 73.4, 147.2), ("dunstan", 66.0, 143.0), ("tib", 74.6, 146.4),
                      ("wyn", 72.0, 147.8), ("col", 68.0, 147.0)):
        st.who[nid].x, st.who[nid].y = x, y


def _stranger(st) -> None:
    """Days later the ruins still smoke, and somebody comes up the road."""
    st.dragon, st.fires = None, []
    st.particles.clear()
    st.clear()
    st.bring_townsfolk()
    for x, y in ((44.5, 115.0), (54.0, 115.5), (56.0, 114.2)):
        st.ignite(x, y, 0.8)
    st.hero = st.actor("hero", 63.6, 122.0, NORTH)
    st.hero.go([(63.6, 90.0)], "walk", 1.55)


def _gate(st) -> None:
    st.hero.x, st.hero.y = 64.0, 109.2
    st.hero.go([(64.0, 94.7)], "walk", 2.0)


def _through_the_gate(eye):
    """Following the stranger, closer and closer, until we see through the stranger's eyes."""
    start = (64.0, 114.6, 2.7)

    def cam(st, u, t):
        k = smooth(min(1.0, u / 0.96))
        x, y, z = mix(start, (eye.x, eye.y, eye.z), k)
        st.hero.hidden = y - st.hero.y < 1.15
        return Camera(x, y, z, eye.yaw, eye.pitch - 0.03 * (1 - k), eye.plane)
    return cam


def opening(game, on_done) -> Cutscene:
    """New game: the attack on Lower Eldmoor, and the stranger who came afterwards."""
    eye = game.player.camera()

    def dance(st, u, t):
        a = 1.15 + 0.75 * smooth(u)
        return look((MAYPOLE[0] + 6.4 * math.cos(a), MAYPOLE[1] + 6.4 * math.sin(a), 1.7 + 0.5 * u), (*MAYPOLE, 1.6))

    def upward(st, u, t):
        d = st.dragon.d
        return look((79.0, 144.6 + 0.8 * u, 1.5), mix((78.0, 130.0, 2.4), (d.x, d.y, d.z + 1.0), smooth((t - 0.9) / 1.9)))

    def panning(st, u, t):
        d = st.dragon.d
        return look((79.6 - 1.2 * u, 137.4, 1.7), mix((92.0, 124.0, 6.5), (d.x, d.y, 0.66 * d.z), smooth(t / 1.0)))

    shots = [
        Shot(6.0, glide((26.5, 147.6, 2.9), (24.8, 145.2, 2.2), (23.6, 137.0, 1.4), (24.6, 137.0, 1.5)), lambda st: (24.4, 139.0, 1.6),
             start=_harvest, caption="It was the last week of the harvest, and Eldmoor was singing.", fade_in=1.4,
             grade=(GOLDEN, GOLDEN), cues=[(0.5, lambda st: st.noise("bird", 0.5)), (3.6, lambda st: st.noise("bird", 0.4))]),
        Shot(5.6, dance, lambda st: (*MAYPOLE, 1.2), caption="Nobody watched the mountain. Nobody had needed to for a hundred years.",
             grade=(GOLDEN, GOLDEN), cues=[(0.4, lambda st: st.noise("lute", 0.5))]),
        Shot(5.6, upward, _dragon_at, start=_omen, caption="Then the birds went quiet.", caption_at=0.2,
             grade=(GOLDEN, EMBER), cues=[(0.0, lambda st: st.game.audio.play_music("boss")),
                                          (1.4, lambda st: st.sound("roar", *_dragon_at(st)[:2], 3.0)),
                                          (4.6, lambda st: st.noise("scream", 0.6))]),
        Shot(6.4, panning, _dragon_at, start=_burning_run, tick=_burn, grade=(EMBER, EMBER),
             caption="Vyrmathax, the Ash-Wing, fell upon Lower Eldmoor.",
             cues=[(0.8, lambda st: st.sound("breath", *_dragon_at(st)[:2], 2.0)), (1.6, lambda st: st.noise("scream", 0.8)),
                   (3.0, lambda st: st.sound("breath", *_dragon_at(st)[:2], 2.0)), (4.2, lambda st: st.noise("scream", 0.6)),
                   (4.4, lambda st: st.sound("roar", *_dragon_at(st)[:2], 2.0))]),
        Shot(4.6, glide((64.2, 157.5, 1.5), (64.2, 159.0, 1.5), (63.6, 140.0, 3.0), (63.8, 140.0, 3.6)), lambda st: (63.7, 144.0, 2.0),
             start=_flight, grade=(EMBER, EMBER), cues=[(0.3, lambda st: st.noise("scream", 0.8)),
                                                      (2.2, lambda st: st.noise("bell", 0.6))]),
        Shot(4.4, glide((68.6, 147.6, 1.15), (69.2, 146.4, 1.25), (75.0, 135.0, 3.6), (74.6, 135.6, 4.4)), _dragon_at,
             start=_landing, grade=(EMBER, EMBER), cues=[(0.55, _roar), (2.4, lambda st: st.noise("scream", 0.5))]),
        Shot(6.6, glide((66.0, 163.0, 9.0), (64.0, 166.5, 12.0), (76.0, 132.0, 6.0), (86.0, 122.0, 10.0)), lambda st: (76.0, 133.0, 5.0),
             start=_homeward, grade=(EMBER, DUSK), fade_out=1.0,
             caption="By dusk it had flown home to its nest on the Dragonspire. It would be back."),
        Shot(6.0, glide((70.4, 114.4, 2.2), (69.4, 111.8, 2.0), (63.0, 118.6, 1.2), (61.6, 111.6, 1.4)), _hero_at,
             start=_stranger, grade=(DAWN, DAWN), fade_in=1.0, caption="Three days later a stranger came up the south road.",
             cues=[(0.0, lambda st: st.game.audio.play_music("town")), (0.8, lambda st: st.noise("bird", 0.4))]),
        Shot(8.0, _through_the_gate(eye), lambda st: (64.0, 88.0, 1.6), start=_gate, grade=(DAWN, DAY),
             title=("DRAGONSPIRE", "Rooftops of Eldmoor"), release=True),
    ]
    return Cutscene(game, shots, on_done, music="town")


# ===================================================================== ending
SKULL, REACH = 0.32, 0.57       # how far before the neck the sword stands, and the hero from it


def _nest(st) -> None:
    """The dead dragon, Dragonbane in its skull, and the one who put it there."""
    cx, cy = st.town.poi["arena_center"]
    st.dragon = Puppet(st, cx - 3.0, cy, st.world.height_at(cx, cy), 0.0, "dead")
    hx, hy, hz = st.dragon.anim.head_world(st.dragon.d)
    st.sword_stuck = (hx + SKULL, hy + 0.12, hz + 0.20)
    st.hero = st.actor("hero", hx + 6.8, hy + 1.8, WEST)
    st.hero.lit = True
    st.hero.go([(hx + SKULL + REACH, hy + 0.1)], "walk", 1.25, then="idle", face=WEST)


def _smoulder(st, t, dt) -> None:
    d = st.dragon.d
    if st.rng.random() < dt * 22:
        st.particles.emit(d.x - 0.5, d.y, d.z + 1.0, 1, (255, 150, 60), color_end=(70, 24, 10), speed=0.7, life=2.4, spread=1.6,
                          up=1.3, size=0.045)
    if st.rng.random() < dt * 5:
        st.particles.emit(d.x + 3.6, d.y - 1.0, d.z + 0.7, 1, (92, 88, 86), color_end=(130, 126, 122), speed=0.2, life=2.6,
                          spread=0.2, up=0.9, size=0.16)


def _grip(st) -> None:
    hx, hy, _ = st.dragon.anim.head_world(st.dragon.d)
    st.hero.x, st.hero.y, st.hero.facing = hx + SKULL + REACH, hy + 0.1, WEST
    st.hero.do("idle", WEST)


def _pull(st) -> None:
    st.sword_stuck = None
    st.hero.do("draw_sword", WEST)
    st.noise("strain", 0.7)


def _free(st) -> None:
    """Out it comes."""
    h = st.hero
    st.noise("unsheathe", 0.9)
    st.shake = 0.6
    st.particles.emit(h.x - 0.55, h.y, h.z + 1.0, 60, (255, 226, 140), color_end=(190, 70, 20), speed=4.2, life=0.9, spread=0.08,
                      up=1.8, gravity=6.0, size=0.045)


def _aloft(st) -> None:
    h = st.hero
    st.hero.do("raise_sword", WEST)
    st.game.audio.play_music("victory")
    st.particles.emit(h.x, h.y, h.z + 2.6, 40, (255, 240, 190), color_end=(255, 190, 80), speed=1.6, life=1.6, spread=0.25,
                      size=0.04, drag=0.6)


CROWD = ("reeve", "farmer", "woman", "reaper", "carpenter", "alewife", "townsman", "farmwife", "reaper2", "ploughman",
         "farmgirl", "miller", "shepherd", "carpenter2", "granny", "angler", "guard", "rosalind", "tobin", "monk", "finn",
         "bram", "greta", "wren", "tomas", "hilde", "mirela", "maeve")
CHILDREN = ("kid_red", "kid_blue", "kid_green", "kid_gold", "pip")
HERO_SPOT = (77.0, 136.8)


def _news(st) -> None:
    """Bells; people run together from the roads and the fields."""
    st.clear()
    st.dragon = st.hero = None
    st.particles.clear()
    st.hero = st.actor("hero", 63.6, 121.0, SOUTH)
    st.hero.go([(64.0, 129.6), (68.4, 137.8), HERO_SPOT], "walk", 1.5, face=SOUTH)
    lanes = ((60.0, 129.5), (56.0, 130.4), (51.0, 129.2), (63.4, 139.0), (64.4, 142.0), (63.0, 144.0), (65.0, 147.0),
             (53.0, 130.5), (70.0, 129.4), (74.0, 130.2), (66.0, 136.0), (78.0, 129.6))
    for i, (x, y) in enumerate(lanes):
        a = st.actor((CROWD + CHILDREN)[(i * 5 + 1) % 33], x, y)
        a.go([(62.6 + 0.9 * (i % 4), 130.4 + 0.5 * (i % 3))], "run", 2.7 + 0.2 * (i % 4), then=("cheer", "clap")[i % 2], face=NORTH)


def _open(st, x: float, y: float) -> bool:
    w = st.world
    if w.liquid_at(x, y) is not None or w.max_height_in_circle(x, y, 0.4) > 0.3:
        return False
    return all(math.hypot(x - p.x, y - p.y) > 0.9 for p in st.town.props
               if p.radius > 0 and abs(p.x - x) < 1 and abs(p.y - y) < 1)


def _grateful(st) -> None:
    """All of Eldmoor on the green, in rings round the hero."""
    st.clear()
    hx, hy = HERO_SPOT
    st.hero = st.actor("hero", hx, hy, SOUTH)
    st.hero.do("idle", SOUTH)
    cast = list(CHILDREN[:4]) + list(CROWD) + list(CROWD[:16])
    glad = ("cheer", "clap", "cheer", "wave", "cheer", "clap", "bow", "cheer")
    i = 0
    for r in (4.2, 5.6, 7.1, 8.7, 10.4, 12.2):
        n = int(r * 1.75)
        for k in range(n):
            a = SOUTH + (k + 0.5 - n / 2) / n * 2.5 + st.rng.uniform(-0.05, 0.05)
            x, y = hx + math.cos(a) * r, hy + math.sin(a) * r
            if i < len(cast) and _open(st, x, y) and math.hypot(x - 78.6, y - 140.4) > 1.5:      # there stands a camera
                style = cast[i]
                st.actor(style, x, y, action="dance" if style in CHILDREN and k % 2 else glad[(i * 3 + k) % 8]).face_to(hx, hy)
                st.actors[-1].facing = st.actors[-1].want
                i += 1


def _bow_to_them(st) -> None:
    st.hero.do("wave", SOUTH)


def _hold_high(st) -> None:
    st.hero.do("raise_sword", SOUTH)
    st.noise("cheer", 1.0)


def _confetti(st, t, dt) -> None:
    colours = ((240, 90, 80), (250, 210, 90), (110, 180, 240), (150, 220, 130), (240, 150, 220))
    if st.rng.random() < dt * 26:
        x, y = HERO_SPOT[0] + st.rng.uniform(-8, 8), HERO_SPOT[1] + st.rng.uniform(1, 10)
        st.particles.emit(x, y, 6.5, 2, st.rng.choice(colours), speed=0.8, life=4.5, spread=0.5, gravity=0.9, size=0.05, drag=0.9)


def _celebrate(st, t, dt) -> None:
    _confetti(st, t, dt)
    if st.rng.random() < dt * 2.2:
        st.firework(77.0 + st.rng.uniform(-18, 18), 112.0 + st.rng.uniform(-6, 6), 10.0 + st.rng.uniform(0, 8))


def ending(game, on_done) -> Cutscene:
    """The dragon is dead: the sword comes free, and the village says thank you."""
    cx, cy = game.town.poi["arena_center"]
    z = game.world.height_at(cx, cy)

    def aloft(st, u, t):
        k = smooth(u)
        return look((cx + 1.6 - 0.5 * k, cy + 2.9, z + 1.0 - 0.45 * k), (cx + 1.0, cy - 1.1, z + 1.3 + 1.1 * k))

    shots = [
        Shot(6.4, glide((cx + 7.5, cy + 8.0, z + 3.4), (cx + 3.4, cy + 6.0, z + 1.9), (cx - 0.6, cy - 0.4, z + 1.0),
                        (cx + 0.9, cy - 0.8, z + 1.0)), lambda st: (cx + 0.5, cy - 0.8, z + 1.2),
             start=_nest, tick=_smoulder, caption="The Ash-Wing was dead, and the crater was quiet.", fade_in=1.4,
             grade=(DAY, DAY)),
        Shot(6.0, glide((cx + 2.0, cy + 2.5, z + 1.45), (cx + 1.6, cy + 1.75, z + 1.3), (cx + 0.95, cy - 1.0, z + 0.98)),
             _hero_at, start=_grip, tick=_smoulder, grade=(DAY, DAY), cues=[(0.7, _pull), (3.6, _free)],
             caption="Dragonbane had gone in to the hilt."),
        Shot(4.6, aloft, lambda st: (st.hero.x, st.hero.y, z + 2.2), start=_aloft, tick=_smoulder, grade=(DAY, DAWN),
             fade_out=0.8),
        Shot(6.0, glide((70.5, 139.6, 3.6), (69.0, 137.4, 2.4), (62.0, 128.0, 1.4), (63.4, 128.0, 1.4)), lambda st: (63.6, 129.0, 1.4),
             start=_news, grade=(DAWN, DAWN), fade_in=0.8, caption="The bells of Eldmoor rang it down the valley.",
             cues=[(0.2, lambda st: st.noise("bell", 0.9)), (2.0, lambda st: st.noise("bell", 0.8)),
                   (3.4, lambda st: st.noise("cheer", 0.5)), (4.0, lambda st: st.noise("bell", 0.7))]),
        Shot(7.4, glide((75.4, 131.6, 3.1), (75.9, 133.0, 2.6), (77.6, 142.0, 1.2), (77.5, 142.0, 1.4)), lambda st: (77.4, 142.0, 1.4),
             start=_grateful, tick=_confetti, grade=(DAWN, DAY), caption="And everyone who had run from the fire came running back.",
             cues=[(0.3, lambda st: st.noise("cheer", 1.0)), (1.6, _bow_to_them), (4.6, lambda st: st.hero.do("bow", SOUTH)),
                   (4.4, lambda st: st.noise("cheer", 0.8))]),
        Shot(5.6, glide((79.0, 141.0, 1.2), (78.2, 139.8, 1.1), (77.0, 136.8, 1.7), (77.0, 136.8, 2.3)), _hero_at,
             tick=_celebrate, grade=(DAY, DAY), cues=[(0.7, _hold_high)]),
        Shot(8.0, glide((80.0, 148.4, 3.8), (81.5, 161.0, 13.0), (77.4, 141.0, 1.2), (77.0, 137.0, 1.2)), lambda st: (77.0, 137.0, 1.6),
             tick=_celebrate, grade=(DAY, DAWN), fade_out=1.3,
             caption="The roofs were mended by winter. The songs lasted rather longer.",
             cues=[(0.1, lambda st: st.hero.do("hero", SOUTH)), (0.6, lambda st: st.noise("cheer", 0.8)),
                   (4.5, lambda st: st.noise("cheer", 0.6))]),
    ]
    return Cutscene(game, shots, on_done)
