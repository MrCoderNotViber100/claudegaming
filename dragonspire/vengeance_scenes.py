"""The three cutscenes of Dragon's Vengeance; the last one has two versions.

One star too many over the feast; what Aldric did; and how it ends, by mercy or by the sword.
"""

from __future__ import annotations

import math

import numpy as np

from .cutscene import Cutscene, Puppet, Shot, look, mix, smooth
from .cutscenes import NORTH, SOUTH, WEST, glide
from .dragon_art import CINDRATH, HATCHLING, VYRMATHAX
from .lair import ARENA, ARENA_FLOOR, NEST, NEST_FLOOR
from .light import DAY, GLOAM, NIGHT, SUNRISE
from .renderer import Camera, Glow
from .sprites import SpriteImage
from .vengeance_world import PYRE

EAST = 0.0
PLAIN, FIRELIT, OLD, PALE = (255, 255, 255), (255, 226, 196), (236, 204, 158), (222, 216, 226)
SMALL = 0.72                                    # Cindrath, beside her father
KEEP = (64.0, 49.0, 15.0)
HALL_FIRE = (55.4, 50.0, 0.3)                   # the western hearth of the great hall
EMBERS = (0.7, 0.34, 0.1)                       # ... burning low


def _voice(name: str, volume: float = 1.0):
    return lambda st: st.noise(name, volume)


def _music(name: str):
    return lambda st: st.game.audio.play_music(name)


def _egg(st, x: float, y: float, z: float, size: float = 0.62):
    return st.thing("egg", st.game.prop_images["dragon_egg"][0], x, y, z, size)


def _star_image(n: int = 96) -> SpriteImage:
    """A light in the sky: a white core, a red halo and four rays."""
    c = (np.arange(n) - (n - 1) / 2) / (n / 2)
    x, y = np.meshgrid(c, c, indexing="ij")
    r = np.hypot(x, y)
    core, halo = np.clip(1.5 - r / 0.11, 0, 1), np.clip(1 - r, 0, 1) ** 3.2
    rays = sum(np.clip(1 - np.abs(a) / 0.022, 0, 1) * np.clip(1 - np.abs(b), 0, 1) ** 1.7 for a, b in ((x, y), (y, x)))
    hot = np.clip(core + 0.8 * rays + 0.5 * halo, 0, 1)[..., None]
    rgb = np.array((255, 112, 48)) * (1 - hot) + np.array((255, 248, 224)) * hot
    return SpriteImage.soft(rgb, np.clip(255 * (core + 0.75 * halo + 0.9 * rays), 0, 255))


# ==================================================================== I. one star too many
def _feast(st) -> None:
    """The market square by night: a straw dragon on a pyre, and everybody round it."""
    x, y = PYRE
    st.thing("straw", st.game.prop_images["straw_dragon"][0], x, y, 0.0, 5.4, bright=True)
    st.pyre = [(x - 0.7, y - 0.2), (x + 0.6, y + 0.3), (x + 0.1, y - 0.6), (x - 0.1, y + 0.7)]
    for px, py in st.pyre:
        st.ignite(px, py, 1.1)
    st.glows = [Glow(x, y, 0.8, 7.0)]
    st.who["finn"] = st.actor("finn", 59.3, 77.45, 0.0, "strum")
    st.who["pip"] = st.actor("pip", 60.2, 78.2, 0.2, "dance")
    st.who["aldric"] = st.actor("aldric", 62.9, 61.8, SOUTH, "idle")
    ring = ("tib", "nan", "col", "wyn", "gwen", "townsman", "rosalind")
    styles = ("kid_red", "kid_blue", "kid_green", "kid_gold", "farmgirl", "townsman", "rosalind")
    for i, (nid, style) in enumerate(zip(ring, styles, strict=True)):
        a = i * math.tau / len(ring)
        who = st.actor(style, x + 3.0 * math.cos(a), y + 3.0 * math.sin(a), a + math.pi / 2, "dance")
        who.orbit = (x, y, 3.0, 1.6)
        st.who[nid] = who
    around = (("greta", 59.4, 72.4, "drink"), ("bram", 58.4, 74.2, "drink"), ("nell", 69.4, 73.8, "clap"),
              ("tomas", 69.6, 77.9, "drink"), ("monk", 68.3, 78.5, "clap"), ("guard", 69.0, 71.6, "cheer"),
              ("woman", 61.0, 70.8, "clap"), ("farmer", 66.8, 70.4, "cheer"), ("reaper", 70.4, 74.9, "clap"),
              ("alewife", 57.8, 71.2, "wave"))
    for nid, ax, ay, act in around:
        st.who[nid] = st.actor(nid, ax, ay, 0.0, act).face_to(x, y)
        st.who[nid].facing = st.who[nid].want


# where it catches, one place after the other: seconds, metres to the side and up, size
CATCHES = ((1.0, 0.2, 0.9, 1.3), (1.8, -0.4, 1.5, 1.4), (2.6, 0.7, 1.4, 1.2), (3.4, -0.5, 2.3, 1.5), (4.2, 1.3, 1.1, 1.0), (4.8, -0.9, 3.0, 1.3),
           (5.4, 1.6, 3.1, 1.1), (5.9, -1.7, 3.2, 1.0))


def _it_catches(st, t, dt) -> None:
    """They burn him again, in straw."""
    _sparks(st, t, dt)
    straw = st.things["straw"]
    while len(straw.flames) < len(CATCHES) and t >= CATCHES[len(straw.flames)][0]:
        _, across, up, size = CATCHES[len(straw.flames)]
        straw.flames.append((across, up, size, st.time))
        st.noise("fireball", 0.12)


def _sparks(st, t, dt) -> None:
    x, y = PYRE
    if st.rng.random() < dt * 34:
        st.particles.emit(x, y, 1.4, 1, (255, 190, 90), color_end=(170, 50, 16), speed=1.1, life=2.6, spread=1.0, up=2.8, size=0.05)


def _song(st) -> None:
    st.who["pip"].do("cheer", 0.2)
    st.thing("kite", st.game.fx_images["kite"], 60.3, 76.95, 0.75, 1.0)
    st.glows = [Glow(61.4, 77.2, 1.2, 4.4), Glow(*PYRE, 0.8, 7.0)]
    for a in st.actors:
        if a.orbit:                              # out of the picture
            a.orbit = (*PYRE, 2.1, 1.6)


def _apart(st) -> None:
    st.glows = [Glow(*PYRE, 0.8, 7.0), Glow(63.6, 61.0, 2.0, 3.4, (0.5, 0.3, 0.14))]      # the lamp at the corner
    a = st.who["aldric"]
    a.facing = NORTH + 0.4
    a.do("idle", NORTH + 0.4)
    hero = st.actor("hero", 65.0, 64.6, NORTH, "idle")
    hero.face_to(a.x, a.y)
    st.hero = hero


STAR_FROM, STAR_TO = (77.0, 49.0, 17.5), (70.2, 60.4, 10.6)


def _too_bright(st) -> None:
    del st.things["kite"]
    pip, finn = st.who["pip"], st.who["finn"]
    pip.x, pip.y, pip.facing = 60.8, 75.7, 0.25
    pip.do("point", 0.25)                                    # his arm to the right, where one can see it
    finn.x, finn.y = 56.6, 74.0
    st.hero.hidden = True
    st.thing("star", _star_image(), *STAR_FROM, 1.3, bright=True).blend = "soft"


def _nearer(st, t, dt) -> None:
    k = min(1.0, t / 5.0) ** 1.7
    s = st.things["star"]
    s.x, s.y, s.z = mix(STAR_FROM, STAR_TO, k)
    s.size = 4.0 + 10.0 * k + (0.4 + 0.8 * k) * math.sin(t * 23.0)


ROOFS = ((99.4, 72.6), (92.0, 70.0), (76.6, 70.4), (77.0, 66.4), (77.6, 77.4), (69.6, 81.0), (58.0, 81.0), (51.4, 67.6), (51.0, 74.5))


def _first_run(st) -> None:
    """Out of the dark, from the east, straight over the square."""
    del st.things["star"]
    st.dragon = Puppet(st, 118, 70, 24, hide=CINDRATH, size=SMALL)
    st.dragon.fly([(122, 68, 24), (104, 71, 14.0), (88, 73.0, 10.5), (72, 75.0, 9.2), (58, 76.5, 10.5), (36, 76, 22)], 5.0)
    st.unlit = list(ROOFS)
    south, east, north = ((63.4, 78.4), (63.4, 84.6)), ((74.5, 78.4),), ((62.0, 72.0), (62.0, 69.0))
    for nid, way, goal in (("tib", south, (63.0, 95.0)), ("nan", south, (64.8, 94.0)), ("col", north, (63.6, 61.0)), ("wyn", north, (65.0, 60.0)),
                           ("gwen", south, (56.0, 85.4)), ("townsman", east, (74.4, 86.0)), ("rosalind", south, (64.4, 92.4)),
                           ("nell", east, (74.6, 85.0)), ("woman", north[1:], (62.8, 61.0)), ("reaper", east, (74.5, 83.6)),
                           ("farmer", (), (64.4, 60.2))):
        st.who[nid].go([*way, goal], "flee", 3.4 + 0.5 * st.rng.random(), then="cower")
    for nid in ("greta", "bram", "monk", "tomas", "alewife", "guard"):
        st.who[nid].do("cower")
    st.who["finn"].do("cower")
    st.who["pip"].do("gaze", 0.0)


def _run_burns(st, t, dt) -> None:
    _sparks(st, t, dt)
    if 0.4 < t < 4.2:
        st.dragon.d.breathing = 0.25
    x, _ = st.dragon.scorching()
    for spot in list(st.unlit):
        if t > 0.5 and x < spot[0] + 1.0:
            st.unlit.remove(spot)
            st.ignite(*spot, 3.0 + 1.2 * st.rng.random())
            st.sound("fireball", *spot, 0.8)


def _she_lands(st) -> None:
    """On the pyre, on top of her father made of straw.  She looks at what it was."""
    x, y = PYRE
    st.dragon.act("ground")
    d = st.dragon.d
    d.x, d.y, d.z, d.yaw = x + 1.6, y - 0.9, 0.0, math.atan2(0.9, -1.6)
    d.action = ("mourn", 9.0)
    st.dragon.anim.base = None                               # no trace of the flight
    st.dragon.anim.update(0.0, d)
    st.dragon.anim.flight = 0.0
    hx, hy, _ = st.dragon.anim.head_world(d)
    st.fires = [f for f in st.fires if math.hypot(f.x - x, f.y - y) > 2.0]     # that was that fire
    st.thing("straw", st.game.prop_images["straw_dragon"][1], hx - 0.35, hy + 0.2, 0.0, 1.15, bright=True).flames = [(1.0, 0.25, 0.55, -1.0), (1.45, 0.12, 0.4, -1.0)]
    st.glows = [Glow(hx, hy, 0.4, 5.0, EMBERS)]
    st.shake = 1.0
    st.sound("stomp", x, y, 1.5)
    st.particles.emit(x, y, 0.6, 120, (240, 200, 110), color_end=(120, 60, 24), speed=6.0, life=1.5, spread=1.2, up=1.8, gravity=3.0,
                      size=0.10, drag=1.2)
    for nid in ("greta", "bram", "alewife", "woman"):        # out of the picture
        st.who[nid].hidden = True
    pip = st.who["pip"]
    pip.x, pip.y, pip.facing = 60.4, 78.3, -0.4
    pip.do("cower", -0.4)


def _she_roars(st) -> None:
    d = st.dragon.d
    d.action = None
    st.dragon.act("intro")
    d.timer = 0.45
    st.noise("roar", 1.0)
    st.shake = 1.3


def _she_leaves(st) -> None:
    d = st.dragon.d
    st.glows = []
    for nid in ("greta", "bram", "alewife", "woman"):
        st.who[nid].hidden = False
    st.dragon.fly([(d.x, d.y, 1.0), (62, 70, 9), (68, 58, 20), (86, 58, 28), (104, 66, 32), (112, 80, 32)], 8.0)
    for x, y in ((60.6, 80.2), (69.0, 61.0), (76.4, 89.0), (101.6, 76.2)):
        st.ignite(x, y, 3.2)
    for nid, tx, ty in (("greta", 60.0, 72.0), ("bram", 61.8, 71.0), ("guard", 66.2, 70.4), ("monk", 67.6, 69.2)):      # round the well
        st.who[nid].go([(tx, ty)], "run", 3.0, then="gaze", face=NORTH)
    st.hero.hidden = True


def one_star(game, on_done) -> Cutscene:
    """A year to the day: the feast, the song, and one star that gets bigger."""
    x, y = PYRE

    def over_the_shoulder(st, u, t):
        s = st.things["star"]
        eye = mix((58.6, 78.7, 0.8), (58.75, 78.55, 0.86), u)
        c = look(eye, mix((66.0, 70.6, 2.2), (s.x, s.y, s.z), 0.2 + 0.2 * smooth((t - 0.4) / 2.6)))
        c.plane *= 1.15
        return c

    def follow(st, u, t):
        """From the north side of the square: over the straw one, and along the roofs that she burns."""
        d = st.dragon.d
        c = look((57.4, 66.6, 1.5), mix((78.0, 73.0, 7.5), (d.x, d.y, d.z * 0.62), smooth(t / 0.7)))
        c.plane *= 1.18
        return c

    def over_the_straw(st, u, t):
        k = smooth((t - 2.6) / 1.4)
        return look(mix((58.7, 71.6, 1.25), (57.8, 70.5, 1.1), k), mix((63.4, 75.6, 1.25), (64.6, 75.6, 2.7), k))

    def into_the_hero(st, u, t):
        """Down out of the smoke and into somebody's eyes, on the square, looking north."""
        k = smooth(min(1.0, u / 0.97))
        cx, cy, cz = mix((70.0, 97.0, 13.0), (64.0, 80.0, 1.62), k)
        return Camera(cx, cy, cz, -math.pi / 2 - 0.20 * (1 - k), -0.26 * (1 - k))

    shots = [
        Shot(6.6, glide((64.9, 86.4, 6.4), (64.3, 80.6, 2.3), (x, y, 1.4), (x, y - 1.0, 1.9)), lambda st: (x, y, 1.6),
             start=_feast, tick=_it_catches, light=NIGHT, fade_in=1.6, grade=(FIRELIT, FIRELIT),
             caption="A year to the day after the fall of the Ash-Wing, Eldmoor burned him again, in straw.",
             cues=[(0.2, _voice("lute", 0.6)), (1.6, _voice("cheer", 0.6)), (4.6, _voice("lute", 0.5))]),
        Shot(5.0, glide((62.6, 78.7, 1.3), (62.2, 78.6, 1.3), (59.6, 77.7, 1.12)), lambda st: (59.6, 77.7, 1.2), start=_song, tick=_sparks,
             grade=(FIRELIT, FIRELIT), caption="Finn had got as far as verse thirty-one. Pip had a new kite.",
             cues=[(0.2, _voice("lute", 0.7)), (2.6, _voice("lute", 0.5))]),
        Shot(5.4, glide((64.4, 58.2, 1.5), (64.0, 58.7, 1.5), (63.6, 62.4, 1.45)), lambda st: (63.0, 61.8, 1.5), start=_apart, tick=_sparks,
             grade=(PLAIN, PLAIN), caption="Lord Aldric did not dance. He had never once asked you how the dragon died."),
        Shot(5.4, over_the_shoulder, lambda st: (st.things["star"].x, st.things["star"].y, st.things["star"].z), start=_too_bright, tick=_nearer,
             caption="Pip:  \"That star's getting bigger.\"", caption_at=0.8, cues=[(0.0, _music("ember")), (4.4, lambda st: st.sound("roar", 76, 64, 3.0))]),
        Shot(5.0, follow, lambda st: (st.dragon.d.x, st.dragon.d.y, st.dragon.d.z), start=_first_run, tick=_run_burns, grade=(FIRELIT, FIRELIT),
             cues=[(0.2, _voice("scream", 0.8)), (0.5, _voice("breath", 0.8)), (2.2, _voice("scream", 0.7)), (2.8, _voice("breath", 0.6))]),
        Shot(6.4, over_the_straw, lambda st: (x + 0.4, y - 0.2, 1.6), start=_she_lands, tick=_sparks, grade=(FIRELIT, FIRELIT),
             caption="The Ash-Wing had a daughter.", caption_at=1.0, cues=[(3.1, _she_roars)]),
        Shot(8.0, into_the_hero, lambda st: (64.0, 72.0, 2.0), start=_she_leaves, grade=(FIRELIT, PLAIN),
             title=("DRAGON'S VENGEANCE", "Cindrath, Daughter of Ash"), release=True,
             cues=[(0.4, _voice("bell", 0.7)), (1.8, _voice("scream", 0.5)), (2.8, _voice("bell", 0.6)), (5.2, _voice("bell", 0.6))]),
    ]
    return Cutscene(game, shots, on_done, music="town")


# ==================================================================== II. ash and feathers
def _roof_of_the_keep(st) -> None:
    """The town burns below; what light there is comes from there."""
    kx, ky, kz = KEEP
    st.who["pip"] = st.actor("pip", kx, ky + 0.4, SOUTH, "wave", z=kz)
    st.hero = st.actor("hero", kx + 2.6, ky + 2.2, 0.0, "idle", z=kz)
    st.glows = [Glow(kx + 0.6, ky + 3.4, kz + 1.6, 9.0, (1.5, 0.75, 0.28)), Glow(kx - 3.0, ky + 1.0, kz + 0.8, 5.0, (0.8, 0.36, 0.12))]
    for a in st.actors:
        a.lit = True
    st.hero.face_to(kx, ky)
    st.hero.facing = st.hero.want
    st.thing("kite", st.game.fx_images["kite"], kx - 0.7, ky + 0.6, kz + 0.75, 1.0)
    for x, y, size in ((69.0, 61.0, 3.0), (77.0, 66.0, 3.2), (51.6, 67.6, 3.2), (76.6, 88.0, 3.0), (101.6, 76.2, 3.0), (60.6, 80.2, 3.0)):
        st.ignite(x, y, size)
    st.dragon = Puppet(st, kx - 4, ky - 14, kz - 9, hide=CINDRATH, size=SMALL)
    st.dragon.d.hide = CINDRATH


def _town_below(st, t, dt) -> None:
    """Sparks come up over the battlements."""
    kx, ky, kz = KEEP
    for _ in range(int(dt * 40 + st.rng.random())):
        side = st.rng.choice((-1, 1))
        st.particles.emit(kx + side * st.rng.uniform(5.5, 11), ky + st.rng.uniform(-10, 3), kz - 1.5, 1, (255, 180, 80), color_end=(150, 40, 14),
                          speed=0.9, life=3.4, spread=0.6, up=2.2, size=0.06)


def _behind_him(st) -> None:
    kx, ky, kz = KEEP
    st.dragon.fly([(kx - 5, ky - 15, kz - 10), (kx - 3, ky - 11, kz - 3), (kx - 1, ky - 8.0, kz + 2.6), (kx, ky - 6.0, kz + 3.6)], 3.0)


def _snatch(st) -> None:
    kx, ky, kz = KEEP
    d = st.dragon
    d.fly([(kx - 1, ky - 6.0, kz + 3.4), (kx, ky + 0.4, kz + 1.7), (kx + 6, ky + 4, kz + 5), (kx + 20, ky + 1, kz + 11), (kx + 46, ky - 10, kz + 18),
           (kx + 80, ky - 18, kz + 24)], 5.2)
    st.who["pip"].do("cower", SOUTH)


def _in_her_claws(st, t, dt) -> None:
    kx, ky, kz = KEEP
    _town_below(st, t, dt)
    pip = st.who["pip"]
    if t > 1.0 and pip.held is None:
        pip.held = st.dragon.claws
        pip.do("flee")
        st.noise("scream", 0.7)
        kite = st.things["kite"]
        st.kite_from = kite.x, kite.y, kite.z
    if t > 1.0:                                  # the kite is left to the wind
        u = t - 1.0
        x, y, z = st.kite_from
        kite = st.things["kite"]
        kite.x, kite.y, kite.z = x + 0.9 * u + 0.4 * math.sin(3 * u), y + 0.35 * u, z + 1.5 * math.sin(min(1.6, u) * 1.2) - 0.05 * u * u
    st.hero.face_to(st.dragon.d.x, st.dragon.d.y)
    if t > 0.9:
        st.hero.action = "reach" if t < 2.2 else "gaze"


def _as_it_went(game, plain: str, waited: str = "", struck: str = "") -> str:
    """What is said depends on what one did when she stopped to listen."""
    return waited if waited and game.state.flag("waited") else struck if struck and game.state.flag("struck") else plain


def _by_the_hearth(st) -> None:
    st.strike()
    hx, hy, hz = HALL_FIRE
    st.who["aldric"] = st.actor("aldric", hx + 2.2, hy + 0.6, WEST, "idle", z=hz)
    st.hero = st.actor("hero", hx + 5.0, hy + 0.3, WEST, "idle", z=hz)
    st.who["hilde"] = st.actor("hilde", hx + 3.3, hy + 2.6, WEST, "guard", z=hz)
    _egg(st, hx + 0.6, hy + 0.1, hz)
    st.glows = [Glow(hx, hy, hz + 0.6, 4.5, EMBERS)]


def _the_theft(st) -> None:
    """Four winters ago, up on the Dragonspire."""
    st.strike()
    nx, ny = NEST
    st.actor("guard", nx - 0.4, ny + 6.6, SOUTH, z=ARENA_FLOOR + 1.0).go([(nx - 0.6, ny + 12.0), (nx - 2.4, ny + 18.0)], "cradle", 0.8)
    a = st.actor("guard2", nx - 2.9, ny + 5.6, SOUTH, z=ARENA_FLOOR + 1.0)
    a.go([(nx - 4.4, ny + 9.4), (nx - 6.4, ny + 16.0)], "walk", 0.95)
    st.actor("guard", nx - 5.6, ny + 9.4, NORTH, "point", z=ARENA_FLOOR).face_to(nx - 0.4, ny + 6)
    hidden = Puppet(st, nx + 6.5, ny + 4.4, ARENA_FLOOR, 0.0, "ground", CINDRATH, 0.3)     # behind a pillar: a head, and one eye
    hidden.d.yaw = math.atan2(ny + 9 - hidden.d.y, nx - 2 - hidden.d.x)
    st.others = [hidden]


def _the_empty_nest(st) -> None:
    st.strike()
    nx, ny = NEST
    st.dragon = Puppet(st, nx - 1.0, ny + 0.5, NEST_FLOOR, SOUTH, "ground", VYRMATHAX, 1.0)
    st.dragon.d.yaw = SOUTH - 0.5
    small = Puppet(st, nx + 3.4, ny + 6.6, ARENA_FLOOR + 0.2, NORTH - 0.6, "ground", CINDRATH, 0.3)
    st.others = [small]


def _snow(st, t, dt, around, wide: float = 9.0) -> None:
    """Four winters ago: it came down in flakes."""
    x, y, z = around
    n, high = (260, lambda: st.rng.uniform(0.0, 7.0)) if t <= dt else (int(dt * 60 + st.rng.random()), lambda: 7.0)
    for _ in range(n):
        st.particles.emit(x + st.rng.uniform(-wide, wide), y + st.rng.uniform(-wide, wide), z + high(), 1, (236, 236, 240), speed=0.5, life=6.5,
                          spread=0.1, up=-1.15, size=0.03)


def _snow_up_there(st, t, dt) -> None:
    _snow(st, t, dt, (NEST[0] + 0.5, NEST[1] + 9.0, ARENA_FLOOR))


def _roof_to_roof(st) -> None:
    """Low over Eldmoor.  They thought that he had come to burn it."""
    st.strike()
    st.dragon = Puppet(st, 90, 60, 20, hide=VYRMATHAX, size=1.0)
    st.dragon.fly([(92, 66, 19), (80, 62, 15.0), (69, 60.0, 12.6), (58, 60.5, 12.4), (47, 62, 14.5), (36, 58, 19)], 6.4)
    for style, x, y, way in (("woman", 63.0, 75.4, "cower"), ("kid_blue", 62.3, 75.8, "cower"), ("farmer", 66.2, 74.8, "gaze"), ("greta", 60.0, 70.0, "cower"),
                             ("guard2", 67.8, 68.2, "gaze"), ("townsman", 65.6, 66.4, "cower")):
        st.who[style] = st.actor(style, x, y, NORTH, way)


def _snow_down_here(st, t, dt) -> None:
    _snow(st, t, dt, (64.0, 72.0, 0.0), 8.0)


def _cry(st) -> None:
    st.dragon.act("intro")
    st.dragon.d.timer = 0.35
    st.noise("roar", 1.0)
    st.shake = 0.9


def _handed_over(st) -> None:
    _by_the_hearth(st)
    hx, hy, hz = HALL_FIRE
    st.things.clear()
    a = st.who["aldric"]
    a.x, a.y, a.facing = hx + 1.8, hy + 0.2, EAST
    a.do("hold_egg", EAST)
    st.hero.x, st.hero.y, st.hero.facing = hx + 3.1, hy + 0.2, WEST
    st.hero.do("idle", WEST)
    st.who["hilde"].face_to(hx + 2, hy)


def _taken(st) -> None:
    st.who["aldric"].do("idle", EAST)
    st.hero.do("hold_egg", WEST)


def _knock(st) -> None:
    st.noise("egg_knock", 1.0)
    h = next(a for a in st.actors if a.action == "hold_egg")
    st.particles.emit(h.x + 0.5 * math.cos(h.facing), h.y, h.z + 1.2, 14, (255, 200, 110), color_end=(170, 70, 24), speed=0.8, life=1.0, spread=0.15, up=0.5, size=0.03)


def ash_and_feathers(game, on_done) -> Cutscene:
    """She takes Pip, Aldric says what he should have said four winters ago, and the hero is given an egg to carry."""
    kx, ky, kz = KEEP
    hx, hy, hz = HALL_FIRE
    nx, ny = NEST
    f = ARENA_FLOOR

    def rising(st, u, t):
        d = st.dragon.d
        return look((kx + 1.9, ky + 3.7, kz + 1.2 - 0.1 * u), mix((kx - 0.1, ky, kz + 1.0), (d.x, d.y, d.z + 0.6), 0.55 * smooth((t - 1.4) / 1.6)))

    def carried_off(st, u, t):
        d = st.dragon.d
        return look((kx - 3.6, ky + 3.2, kz + 1.7), mix((kx, ky, kz + 1.4), (d.x, d.y, d.z), smooth((t - 0.2) / 0.9)))

    def over_the_square(st, u, t):
        """From between the people who hide from him."""
        d = st.dragon.d
        c = look((64.2, 79.6, 1.1), mix((65.0, 66.0, 5.4), (d.x, d.y, d.z - 1.6), 0.5))
        c.plane *= 1.2
        return c

    shots = [
        Shot(4.6, rising, lambda st: (kx, ky, kz + 1.2), start=_roof_of_the_keep, tick=_town_below, light=NIGHT, grade=(FIRELIT, FIRELIT), fade_in=0.4,
             caption="Pip:  \"You can see EVERYTHING from up here! You can see all of it on f-\"",
             cues=[(1.2, _behind_him), (2.6, lambda st: st.sound("wing", kx, ky, 1.5))]),
        Shot(5.2, carried_off, lambda st: (st.dragon.d.x, st.dragon.d.y, st.dragon.d.z), start=_snatch, tick=_in_her_claws, grade=(FIRELIT, FIRELIT),
             fade_out=0.9, caption="She did not burn him. She did not even hurt him. She took him.", caption_at=2.0,
             cues=[(0.7, lambda st: st.noise("roar", 0.8)), (1.5, _voice("strain", 0.5))]),
        Shot(6.6, glide((hx + 2.4, hy - 3.6, hz + 1.5), (hx + 2.0, hy - 2.9, hz + 1.4), (hx + 1.7, hy + 0.4, hz + 0.95)),
             lambda st: (hx + 1.6, hy, hz + 1.0), start=_by_the_hearth, light=GLOAM, fade_in=1.0,
             caption="Aldric:  \"Fair is fair, she'll be thinking. I took one of theirs first.\"", cues=[(0.0, _music("lament"))]),
        Shot(6.4, glide((nx + 1.6, ny + 15.8, f + 2.3), (nx + 2.6, ny + 13.6, f + 1.8), (nx + 0.6, ny + 7.0, f + 1.1), (nx + 3.0, ny + 6.0, f + 1.0)),
             lambda st: (nx - 1.0, ny + 8.0, f + 1.0), start=_the_theft, tick=_snow_up_there, light=DAY, grade=(OLD, OLD), fade_in=0.8,
             caption="Four winters ago the harvest failed, and an egg was worth four hundred crowns. One of the wardens saw a small grey dragon in the rocks. He wrote it down."),
        Shot(4.8, glide((nx - 1.4, ny + 16.4, f + 1.5), (nx - 0.8, ny + 14.6, f + 1.6), (nx + 0.6, ny + 2.0, f + 3.5)), lambda st: (nx, ny + 2, f + 2.6),
             start=_the_empty_nest, tick=_snow_up_there, grade=(OLD, OLD),
             caption="When he came home, there was a warm place in the straw, and nothing in it.", cues=[(1.3, _cry)]),
        Shot(6.2, over_the_square, lambda st: (st.dragon.d.x, st.dragon.d.y, st.dragon.d.z + 1.0), start=_roof_to_roof, tick=_snow_down_here,
             grade=(OLD, OLD), fade_out=0.9, caption="He was not hunting, that winter. He went from roof to roof, looking.",
             cues=[(0.5, lambda st: st.sound("wing", st.dragon.d.x, st.dragon.d.y, 1.2)), (2.2, lambda st: st.noise("roar", 0.45)),
                   (3.4, lambda st: st.sound("wing", st.dragon.d.x, st.dragon.d.y, 1.2))]),
        Shot(7.6, glide((hx + 2.6, hy - 3.2, hz + 1.5), (hx + 2.5, hy - 1.9, hz + 1.35), (hx + 2.45, hy + 0.2, hz + 1.15)), lambda st: (hx + 2.4, hy, hz + 1.1),
             start=_handed_over, light=GLOAM, fade_in=0.9, fade_out=1.0, caption="Aldric:  \"It's still warm. Please. Take it home.\"",
             cues=[(1.6, _knock), (3.8, _taken), (5.6, _knock)]),
    ]
    return Cutscene(game, shots, on_done, music="ember")


# ==================================================================== III. mercy
HER = (ARENA[0] + 1.5, ARENA[1] - 2.0)          # where she lies in both endings, looking west


def _before_her(st) -> None:
    st.strike()
    x, y = HER
    st.dragon = Puppet(st, x, y, ARENA_FLOOR, WEST, "stunned", CINDRATH, SMALL)
    st.head = st.dragon.anim.head_world(st.dragon.d)
    hx, hy, _ = st.head
    st.spot = hx - 1.75, hy + 0.35                  # where the egg is put down
    st.hero = st.actor("hero", hx - 8.2, hy + 1.2, EAST, z=ARENA_FLOOR)
    st.hero.go([(st.spot[0] - 0.75, st.spot[1])], "cradle", 1.15, then="hold_egg", face=EAST)


def _breath(st, t, dt) -> None:
    """She is alive: embers over her."""
    if st.dragon is not None and st.rng.random() < dt * 7:
        x, y, z = st.dragon.d.center()
        st.particles.emit(x, y, z, 1, (255, 176, 96), color_end=(120, 80, 70), speed=0.4, life=2.2, spread=1.1, up=0.8, size=0.03)


def _down(st) -> None:
    st.hero.route = []
    st.hero.x, st.hero.y, st.hero.facing = st.spot[0] - 0.75, st.spot[1], EAST
    st.hero.do("set_down", EAST)


def _let_go(st) -> None:
    st.hero.do("idle", EAST)
    st.hero.go([(st.spot[0] - 3.4, st.spot[1] + 0.9)], "walk", 0.9, then="idle", face=EAST)
    st.hero.facing = EAST
    _egg(st, st.spot[0], st.spot[1], ARENA_FLOOR)


def _tap(st, cracks: int = 0) -> None:
    st.noise("egg_knock", 1.0)
    st.jolt = 0.5
    if cracks:                                               # light comes out
        st.things["egg"].image = st.game.prop_images["dragon_egg"][cracks]
        st.glows = [Glow(*st.spot, ARENA_FLOOR + 0.6, 1.6 + cracks, (0.8 * cracks, 0.45 * cracks, 0.14 * cracks))]
    st.particles.emit(*st.spot, ARENA_FLOOR + 0.6, 10, (255, 210, 130), color_end=(170, 80, 30), speed=0.9, life=0.8, spread=0.15, up=0.6, size=0.025)


def _shaking(st, t, dt) -> None:
    _breath(st, t, dt)
    st.jolt = max(0.0, getattr(st, "jolt", 0.0) - dt)
    if "egg" in st.things:
        st.things["egg"].x = st.spot[0] + 0.05 * math.sin(t * 60.0) * (st.jolt > 0)


def _she_breathes(st, t, dt) -> None:
    """What it was waiting for: a dragon's breath, warm, and no fire in it."""
    _shaking(st, t, dt)
    x, y = st.spot
    if 0.3 < t < 1.9:
        hx, hy, hz = st.head
        aim = x - hx, y - hy, ARENA_FLOOR + 0.45 - hz
        st.particles.emit(hx - 0.95, hy, hz - 0.1, 1 + int(dt * 60), (255, 206, 150), color_end=(196, 92, 56), speed=1.5, life=0.75, spread=0.07, up=0.05,
                          size=0.028, direction=aim, cone=0.16)
    if t < 2.0:
        k = smooth((t - 0.5) / 1.5)
        st.glows = [Glow(x, y, ARENA_FLOOR + 0.5, 1.2 + 1.6 * k, (0.8 * k, 0.45 * k, 0.14 * k))]


def _hatch(st) -> None:
    st.things.clear()
    x, y = st.spot
    small = Puppet(st, x + 0.1, y + 0.12, ARENA_FLOOR, EAST, "ground", HATCHLING, 0.065)
    st.others = [small]
    opened = st.game.prop_images["open_egg"]
    st.thing("shell", opened[0], x - 0.3, y - 0.25, ARENA_FLOOR, 0.34)
    cap = st.thing("cap", opened[1], x, y, ARENA_FLOOR, 0.13)
    cap.held = lambda: tuple(v + dv for v, dv in zip(small.anim.head_world(small.d), (-0.02, 0.07, 0.0)))      # on its head, like a hat
    st.glows = [Glow(x, y, ARENA_FLOOR + 0.5, 4.0, (1.4, 0.8, 0.3))]
    st.noise("egg_knock", 0.6)
    st.particles.emit(x, y, ARENA_FLOOR + 0.4, 60, (214, 96, 60), color_end=(110, 36, 30), speed=2.6, life=1.1, spread=0.2, up=1.4, gravity=6.0, size=0.05)
    st.particles.emit(x, y, ARENA_FLOOR + 0.5, 30, (255, 230, 170), color_end=(255, 170, 80), speed=1.0, life=1.6, spread=0.2, up=0.6, size=0.03)


def _nose_to_nose(st) -> None:
    """She lifts her head, and looks one in the eye."""
    if not st.others:                                        # a picture skipped
        _hatch(st)
    st.glows = []
    st.dragon.act("ground")
    d = st.dragon.d
    d.timer, d.action = 0.0, ("meet", 9.0)
    hx, hy, _ = st.head
    d.yaw = WEST
    h = st.hero
    h.route = []
    h.x, h.y = hx - 2.5, hy + 0.1
    h.facing = EAST
    h.do("idle", EAST)
    small = st.others[0]
    small.d.x, small.d.y = hx - 1.05, hy + 0.35
    small.d.yaw = -2.2
    if "cap" in st.things:
        del st.things["cap"]


def _sneeze(st) -> None:
    x, y = st.spot
    if "cap" in st.things:                                   # off goes the hat
        cap = st.things["cap"]
        cap.held, cap.x, cap.y, cap.z = None, x + 0.75, y + 0.35, ARENA_FLOOR
    st.noise("fireball", 0.25)
    st.particles.emit(x + 0.35, y, ARENA_FLOOR + 0.45, 26, (255, 230, 130), color_end=(220, 80, 30), speed=2.4, life=0.5, spread=0.05, size=0.05,
                      direction=(1.0, 0.0, 0.25), cone=0.3)


def _together(st) -> None:
    h = st.hero
    st.who["pip"] = st.actor("pip", h.x - 0.4, h.y - 3.8, SOUTH, z=ARENA_FLOOR)
    st.who["pip"].go([(h.x - 0.9, h.y - 0.5)], "run", 2.6, then="gaze", face=EAST)


def _northward(st) -> None:
    """Over Eldmoor, in the morning.  Nobody runs."""
    st.strike()
    st.dragon = Puppet(st, 116, 56, 22, hide=CINDRATH, size=SMALL)
    st.dragon.fly([(124, 55, 23), (104, 55, 16.5), (88, 56, 14.5), (72, 52, 20), (56, 42, 23), (40, 26, 27)], 9.0)
    small = Puppet(st, 116, 56, 21, hide=HATCHLING, size=0.24)
    small.fly([(128, 56, 21.4), (108, 56.4, 14.8), (92, 57.6, 12.6), (76, 54.4, 18), (60, 45, 21), (44, 29, 25)], 9.0)
    st.others = [small]
    folk = (("aldric", 64.4, 73.6), ("greta", 61.8, 74.8), ("bram", 60.4, 73.4), ("maeve", 66.4, 74.4), ("tomas", 67.6, 72.6), ("nell", 62.8, 76.0),
            ("finn", 66.8, 76.4), ("granny", 69.0, 74.6), ("hilde", 59.0, 75.4), ("rosalind", 60.6, 77.0), ("mirela", 69.6, 70.6), ("kid_red", 65.0, 75.6),
            ("kid_blue", 61.6, 72.4), ("guard", 58.0, 72.2), ("tobin", 68.6, 77.4), ("monk", 58.6, 70.4), ("woman", 70.4, 73.0))
    for i, (style, x, y) in enumerate(folk):
        a = st.actor(style, x, y, -0.4, "gaze")
        a.phase = i * 0.13
        st.who[style] = a


def _wave_back(st) -> None:
    for style in ("kid_red", "kid_blue", "greta", "tobin", "nell"):
        st.who[style].do("wave")


def _follow_with_their_eyes(st, t, dt) -> None:
    for a in st.actors:
        a.face_to(st.dragon.d.x, st.dragon.d.y)


def _from_the_keep(st) -> None:
    st.strike()
    kx, ky, kz = KEEP
    st.hero = st.actor("hero", kx - 0.4, ky - 1.6, NORTH, "idle", z=kz)
    st.who["pip"] = st.actor("pip", kx + 0.9, ky - 1.5, NORTH, "wave", z=kz)
    st.dragon = Puppet(st, 60, 20, 28, hide=CINDRATH, size=SMALL)
    st.dragon.fly([(60, 30, 21), (56, 18, 24), (51, 2, 28), (45, -16, 32)], 9.0)
    small = Puppet(st, 60, 20, 26, hide=HATCHLING, size=0.24)
    small.fly([(62.6, 33, 19.6), (59, 21, 22.4), (54, 5, 26.4), (48, -13, 30.6)], 9.0)
    st.others = [small]


def mercy(game, on_done) -> Cutscene:
    """The egg is set down."""
    x, y = HER
    f = ARENA_FLOOR
    kx, ky, kz = KEEP

    def on_the_egg(near, far, height=0.7):
        def cam(st, u, t):
            sx, sy = st.spot
            k = smooth(u)
            return look((sx - 0.8 + 0.4 * k, sy + mix((near,), (far,), k)[0], f + height), (sx + 0.15, sy, f + 0.42 + 0.1 * k))
        return cam

    def their_eyes(st, u, t):
        hx, hy, _ = st.head
        return look((hx - 1.3, hy + 4.3 - 0.6 * smooth(u), f + 1.3), (hx - 1.0, hy, f + 1.12))

    def watching(st, u, t):
        """Over people's heads, turning with them; low enough to keep them in the picture."""
        d = st.dragon.d
        x, y = 63.6, 78.8
        return Camera(x, y, 1.45, math.atan2(d.y - y, d.x - x) - 0.10, 0.27 + 0.05 * smooth(t / 4.0))

    shots = [
        Shot(7.0, glide((x - 11.5, y + 6.0, f + 2.6), (x - 8.6, y + 5.0, f + 1.8), (x - 5.6, y + 0.3, f + 0.9), (x - 3.4, y + 0.2, f + 0.9)),
             lambda st: (x - 3.5, y, f + 1.0), start=_before_her, tick=_breath, light=SUNRISE, fade_in=1.2,
             caption=_as_it_went(game, "You went back down the road for it. She did not take her eyes off your hands.",
                                 waited="You had let her listen, down there. You went back for it, and she let you come.",
                                 struck="You had struck her while she listened. You went back for it all the same. She did not take her eyes off your hands.")),
        Shot(6.0, on_the_egg(2.9, 2.5, 0.85), lambda st: (*st.spot, f + 0.6), start=_down, tick=_shaking, cues=[(2.3, _let_go), (3.6, _tap), (5.0, _tap)],
             caption="You set it down where she could reach it. Then you took your hands away.", caption_at=0.8),
        Shot(7.6, on_the_egg(1.9, 1.55, 0.6), lambda st: (*st.spot, f + 0.4), tick=_she_breathes,
             cues=[(0.3, _voice("breath", 0.3)), (2.0, lambda st: _tap(st, 1)), (2.8, lambda st: _tap(st, 2)), (3.4, lambda st: _tap(st, 3)), (4.0, _hatch),
                   (6.2, _sneeze)]),
        Shot(6.6, their_eyes, lambda st: (st.head[0] - 1.0, st.head[1], f + 1.5), start=_nose_to_nose, tick=_breath,
             caption=_as_it_went(game, "She could have burned you where you stood. She looked at you for a long time instead.",
                                 struck="She had every reason to burn you where you stood. She looked at you for a long time instead."),
             cues=[(0.6, _together), (2.2, lambda st: st.sound("growl", x, y, 0.4))], fade_out=0.8),
        Shot(8.4, watching, lambda st: (65.0, 77.0, 1.6), start=_northward, tick=_follow_with_their_eyes, fade_in=0.8,
             caption="They went north that morning, low over the roofs. Nobody ran.", cues=[(0.0, _music("town")), (3.8, _wave_back), (1.0, _voice("bird", 0.5))]),
        Shot(8.6, glide((kx + 0.8, ky + 2.7, kz + 1.6), (kx + 0.5, ky + 3.7, kz + 2.0), (kx + 0.1, ky - 6.0, kz + 2.6), (kx - 1.0, ky - 12.0, kz + 3.2)),
             lambda st: (kx + 0.2, ky - 1.5, kz + 1.2), start=_from_the_keep, fade_out=2.0,
             caption="Pip:  \"Do you think it'll remember us?\"", caption_at=2.0, cues=[(0.4, _voice("bird", 0.5)), (4.0, _voice("bird", 0.4))]),
    ]
    return Cutscene(game, shots, on_done, music="lament")


# ==================================================================== III. vengeance
def _raised(st) -> None:
    st.strike()
    x, y = HER
    st.dragon = Puppet(st, x, y, ARENA_FLOOR, WEST, "stunned", CINDRATH, SMALL)
    st.head = hx, hy, _ = st.dragon.anim.head_world(st.dragon.d)
    st.hero = st.actor("hero", hx - 0.7, hy + 1.35, -0.9, "raise_sword", z=ARENA_FLOOR)
    st.hero.lit = True


def _stroke(st) -> None:
    st.noise("swing", 0.9)


def _over(st) -> None:
    st.dragon.d.action = ("slain", 9.0)
    st.dragon.act("dead")
    st.dragon.anim.update(9.0, st.dragon.d)
    st.noise("stomp", 0.5)
    st.hero.do("idle", 0.0)
    h = st.hero
    h.x, h.y = h.x - 2.4, h.y + 0.9
    st.hero.lit = False
    st.who["pip"] = st.actor("pip", NEST[0] - 0.6, NEST[1] + 5.0, SOUTH, "idle", z=NEST_FLOOR)


def _home(st) -> None:
    """Through the north gate, with Pip, past people who do not know where to look."""
    st.strike()
    st.hero = st.actor("hero", 61.9, 68.2, SOUTH)
    st.hero.go([(62.0, 73.0), (63.4, 80.0)], "walk", 1.15)
    st.who["pip"] = st.actor("pip", 61.0, 67.9, SOUTH)
    st.who["pip"].go([(61.1, 73.2), (62.5, 79.8)], "walk", 1.15)
    rows = (("greta", 59.2, 70.4), ("bram", 58.8, 72.2), ("maeve", 59.4, 74.4), ("guard", 59.0, 76.6), ("tomas", 66.0, 70.4), ("nell", 66.6, 74.6),
            ("finn", 66.8, 73.0), ("granny", 65.8, 76.4), ("woman", 57.8, 71.2), ("townsman", 68.0, 71.6), ("tobin", 57.8, 75.0), ("rosalind", 67.6, 76.0))
    for i, (style, x, y) in enumerate(rows):
        a = st.actor(style, x, y, 0.0 if x < 64 else WEST, "idle")
        a.phase = i * 0.17
        st.who[style] = a
    st.who["nell"].go([(64.6, 74.8)], "walk", 1.0)


def _look_down(st) -> None:
    st.who["bram"].do("bow", EAST)
    st.who["tomas"].do("pray", WEST)
    st.who["maeve"].do("pray", EAST)


def _by_the_fire(st) -> None:
    st.strike()
    hx, hy, hz = HALL_FIRE
    st.spot = hx + 0.8, hy + 0.1
    _egg(st, *st.spot, hz)
    st.glows = [Glow(hx, hy, hz + 0.6, 6.5, (0.9, 0.36, 0.08))]
    st.thing("stool", st.game.prop_images["stool"][0], hx + 2.7, hy + 1.5, hz, 0.5)
    st.who["aldric"] = st.actor("aldric", hx + 2.6, hy + 1.5, WEST, "sit", z=hz)


def _tap_in_the_dark(st) -> None:
    hx, hy, hz = HALL_FIRE
    st.noise("egg_knock", 1.0)
    st.jolt = 0.45
    st.particles.emit(*st.spot, hz + 0.6, 8, (255, 190, 100), color_end=(170, 70, 24), speed=0.6, life=0.9, spread=0.15, up=0.5, size=0.025)


def _stirring(st, t, dt) -> None:
    st.jolt = max(0.0, getattr(st, "jolt", 0.0) - dt)
    st.things["egg"].x = st.spot[0] + 0.04 * math.sin(t * 60.0) * (st.jolt > 0)


def sword_falls(game, on_done) -> Cutscene:
    """The sword falls."""
    x, y = HER
    f = ARENA_FLOOR
    hx, hy, hz = HALL_FIRE

    def raised(st, u, t):
        """From where she looks: her eye, and beyond it the one with the sword."""
        hx, hy, _ = st.head
        k = smooth(u)
        return look((hx - 2.6 + 0.5 * k, hy - 2.7 + 0.3 * k, f + 0.55), (hx - 0.35, hy + 0.4, f + 1.35 + 0.1 * k))

    shots = [
        Shot(5.2, raised, lambda st: (st.hero.x, st.hero.y, f + 1.8), start=_raised, tick=_breath, light=SUNRISE, fade_in=1.0, fade_out=0.35,
             grade=(PLAIN, PALE), caption=_as_it_went(game, "She did not look away.", waited="She had stopped for you, once, to listen. She did not look away.",
                                                               struck="She had stopped, once, to listen, and you had not. She did not look away."), caption_at=1.2, cues=[(5.0, _stroke)]),
        Shot(7.4, glide((x - 8.0, y + 7.0, f + 3.0), (x - 10.5, y + 10.0, f + 5.2), (x - 1.0, y - 1.0, f + 0.8), (x - 1.0, y - 3.0, f + 0.8)),
             lambda st: (x - 1.0, y, f + 1.0), start=_over, grade=(PALE, PALE), fade_in=2.2, fade_out=0.8,
             caption=("It was quick. Bram had seen to that. " if game.state.flag("keen") else "It was not as quick as they say. ")
             + "Afterwards you could hear the wind, and Pip, not saying anything.", caption_at=2.0),
        Shot(8.0, glide((64.2, 82.4, 1.7), (64.0, 81.2, 1.6), (62.4, 71.0, 1.4), (62.8, 74.0, 1.35)), lambda st: (62.4, 74.0, 1.4), start=_home,
             grade=(PALE, PALE), fade_in=0.8, fade_out=0.8, caption="You brought him home. They had meant to cheer.", cues=[(2.0, _look_down)]),
        Shot(9.6, glide((hx + 3.0, hy - 3.7, hz + 1.9), (hx + 1.9, hy - 1.5, hz + 0.75), (hx + 1.5, hy + 0.5, hz + 0.7), (hx + 0.9, hy + 0.1, hz + 0.4)),
             lambda st: (*st.spot, hz + 0.5),
             start=_by_the_fire, tick=_stirring, light=NIGHT, grade=((120, 104, 118), (92, 78, 92)), fade_in=1.4, fade_out=1.6,
             caption="That winter, in the dark of the keep, something knocked.", caption_at=1.2,
             cues=[(3.4, _tap_in_the_dark), (5.6, _tap_in_the_dark), (8.6, _tap_in_the_dark)]),
    ]
    return Cutscene(game, shots, on_done, music="lament")
