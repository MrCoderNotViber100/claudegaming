"""Render the screenshots used by the README (headless).

Usage: python tools/readme_shots.py [OUTDIR] [SHOT ...]
       (default: every shot, into docs/screenshots; a shot is a function's name, such as boss)
"""

import math
import os
import sys
import tempfile

os.environ["DRAGONSPIRE_HOME"] = tempfile.mkdtemp(prefix="dragonspire-shots-")      # never touch a real save
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import pygame  # noqa: E402

from dragonspire import cutscenes  # noqa: E402
from dragonspire.game import Game  # noqa: E402
from dragonspire.player import InputState  # noqa: E402
from dragonspire.ui import screens  # noqa: E402
from dragonspire.lair import ARENA_FLOOR  # noqa: E402

DT = 1 / 30


def save(g, out, name):
    g.draw()
    pygame.image.save(g.screen, os.path.join(out, name + ".png"))
    print("saved", name)


def place(g, x, y, yaw, pitch, z=None):
    p = g.player
    w = g.world
    p.respawn(x, y, z if z is not None else w.max_height_in_circle(x, y, p.radius), yaw)
    p.pitch = pitch


def fresh(quality="high"):
    g = Game(headless=True, quality=quality)
    g.settings.hints = False
    g.start_new_game()
    g.scenes = []
    return g


def title(out):
    g = fresh()
    g.push_scene(screens.TitleScene(g, False))
    for _ in range(45):
        g.frame(DT, [])
    save(g, out, "01_title")


def rooftops(out):
    g = fresh()
    place(g, 57.0, 88.5, -0.9, -0.12, 6.5)
    g.player.z = max(6.5, g.world.max_height_in_circle(57.0, 88.5, g.player.radius))
    for _ in range(3):
        g.step(DT, InputState())
    save(g, out, "02_rooftops")


def dialogue(out):
    g = fresh()
    npc = next(n for n in g.npcs if n.name == "Captain Hilde")
    a = math.atan2(g.player.y - npc.y, g.player.x - npc.x)
    x, y = npc.x + math.cos(a) * 2.2, npc.y + math.sin(a) * 2.2
    place(g, x, y, math.atan2(npc.y - y, npc.x - x), 0.0)
    g.step(DT, InputState())
    g.talk_to(npc)
    for _ in range(90):
        g.frame(DT, [])
    save(g, out, "03_dialogue")


def town_map(out):
    g = fresh()
    g.push_scene(screens.MapScene(g))
    for _ in range(5):
        g.frame(DT, [])
    save(g, out, "04_map")


def rooftop_run(out):
    g = fresh()
    g.start_trial("rooftop")
    t = g.trial
    p = g.player
    for _ in range(int(30 * 3.6)):
        g.step(DT, InputState())
    # run the first two banners, then look down the route at the third
    for i in range(2):
        x, y, z = t.checkpoints[i]
        p.respawn(x, y, max(z, g.world.max_height_in_circle(x, y, p.radius)), 0.0)
        for _ in range(int(30 * 4.5)):
            g.step(DT, InputState())
            if t.next_index > i:
                break
    for _ in range(int(30 * 2.0)):            # let the "GO!" fade while the clock runs
        g.step(DT, InputState())
    nx, ny, nz = t.checkpoints[t.next_index]
    p.yaw = math.atan2(ny - p.y, nx - p.x)
    p.pitch = math.atan2(nz - (p.z + 1.6), math.hypot(nx - p.x, ny - p.y)) + 0.12
    g.toasts.clear()
    g.step(DT, InputState())
    save(g, out, "05_rooftop_run")


def boss(out):
    g = fresh()
    g.state.set_stage("main", 7)
    g.state.give("dragonbane")
    g.open_gate()
    g.player.god = True
    d, p = g.dragon, g.player
    cx, cy = g.town.poi["arena_center"]
    # in the air, seen from a ballista tower
    tx, ty, tz = g.town.tower_tops[2]
    place(g, tx, ty, -math.pi / 2, 0.25)
    for i in range(30 * 6):
        g.step(DT, InputState())
        if g.projectiles and i > 100:
            break
    p.yaw = math.atan2(d.y - p.y, d.x - p.x)
    p.pitch = math.atan2(d.z + 2 - (p.z + 1.6), math.hypot(d.x - p.x, d.y - p.y))
    g.toasts.clear()
    save(g, out, "06_dragon_ballista")
    # on the ground, breathing fire at the player
    g.projectiles = []
    p.respawn(cx, cy + 6.5, ARENA_FLOOR, -math.pi / 2)
    d.force_stun(cx, cy - 1.0, g.world)
    d.stun_time = 0.0
    for _ in range(30 * 8):
        p.x, p.y = cx + 0.5, cy + 8.5
        p.yaw = math.atan2(d.y - p.y, d.x - p.x)
        g.step(DT, InputState())
        if 0 < d.breathing < 1.2:
            break
    p.pitch = 0.05
    g.toasts.clear()
    g.step(DT, InputState())
    save(g, out, "07_dragon_breath")


def indoors(out):
    g = fresh()
    place(g, 76.3, 71.4, -1.55, -0.04, 0.0)
    for _ in range(3):
        g.step(DT, InputState())
    g.player.pitch = -0.04
    save(g, out, "08_tavern")


def new_quarter(out):
    g = fresh()
    place(g, 122.5, 76.5, 3.45, 0.06)
    g.step(DT, InputState())
    save(g, out, "09_new_quarter")


def farmland(out):
    g = fresh()
    for _ in range(30 * 8):
        g.step(DT, InputState())
    place(g, 36.0, 150.5, -2.3, -0.05, 4.5)
    g.toasts.clear()
    save(g, out, "10_farmland")


def village(out):
    g = fresh()
    place(g, 87.0, 136.0, 2.6, 0.04)
    for _ in range(30 * 8):
        g.step(DT, InputState())
    g.toasts.clear()
    save(g, out, "11_village_green")


def film(out, scene, moments):
    """Stills from a cutscene: {shot number: (share of the shot, file name)}"""
    g = fresh()
    sc = scene(g, lambda: None)
    g.push_scene(sc)
    left = dict(moments)
    while left and not sc.closed:
        share, still = left.get(sc.index, (2.0, None))
        if sc.t >= share * sc.shot.seconds:
            save(g, out, still)
            del left[sc.index]
        sc.update(DT)


def opening(out):
    film(out, cutscenes.opening, {3: (0.62, "12_opening"), 4: (0.5, "13_flight")})


def ending(out):
    film(out, cutscenes.ending, {1: (0.8, "14_sword"), 4: (0.6, "15_grateful_village")})


def tale(stage):
    """Dragon's Vengeance, at a stage of its story."""
    g = Game(headless=True, quality="high")
    g.begin_vengeance()
    g.top_scene().finish()
    g.scenes.clear()
    if stage > 1:
        g.open_gate()
        g.tale.go(stage)
        g.scenes.clear()
    g.pending.clear()
    g.player.god = True
    return g


def look_at(g, x, y, z):
    p = g.player
    p.yaw = math.atan2(y - p.y, x - p.x)
    p.pitch = math.atan2(z - (p.z + 1.6), math.hypot(x - p.x, y - p.y))


def night_of_fire(out):
    g = tale(1)
    g.tale.chapter.fill()
    place(g, 60.6, 82.6, -1.3, 0.0)
    d, p = g.dragon, g.player
    for _ in range(30 * 40):
        g.step(DT, InputState())
        if d.mind.plan == "run" and d.mind.burnt > 3 and d.x > p.x and d.y < p.y and 12 < math.hypot(d.x - p.x, d.y - p.y) < 30:
            break
    look_at(g, d.x, d.y, 0.72 * d.z)
    g.toasts.clear()
    save(g, out, "16_night_of_fire")


def ashen_pass(out):
    """Before the third shelter, while the light goes by on the other side of it."""
    g = tale(4)
    mind, d, w = g.dragon.mind, g.dragon, g.world
    x, y = mind.at(26.0)
    gaze = mind.at(32.0)
    place(g, x, y, math.atan2(gaze[1] - y, gaze[0] - x), 0.34, w.height_at(x, y))
    mind.dir, mind.g, mind.s, mind.gaze, mind.doubt = -1.0, 32.0, 41.0, gaze, []
    d.x, d.y = mind.at(mind.s)
    d.z = w.height_at(d.x, d.y) + mind.HEIGHT
    for _ in range(3):
        g.step(DT, InputState())
    g.toasts.clear()
    g.callouts.clear()
    save(g, out, "17_ashen_pass")


def fathers_bones(out):
    g = tale(5)
    s = g.tale.ground.shelters[-1]
    place(g, s.x, s.y, 0.0, 0.0, s.z)
    g.tale.chapter.lay_down()
    place(g, 179.0, 34.0, -1.5, 0.0)
    d, p = g.dragon, g.player
    for _ in range(30 * 120):
        g.step(DT, InputState())
        n = math.hypot(d.x - p.x, d.y - p.y)
        ux, uy = (d.x - p.x) / n, (d.y - p.y) / n
        if d.mind.plan == "lock" and d.mind.baited and n < 13 and all(
                g.world.line_of_sight(p.x, p.y, p.z + 1.6, d.x - uy * k, d.y + ux * k, d.z + 2.0) for k in (-2, 0, 2, 4)):
            break
        if d.mind.plan == "burn":
            d.mind.runs = 0
    look_at(g, d.x, d.y, d.z + 2)
    g.toasts.clear()
    save(g, out, "18_fathers_bones")


SHOTS = (title, rooftops, dialogue, town_map, rooftop_run, boss, indoors, new_quarter, farmland, village, opening, ending,
         night_of_fire, ashen_pass, fathers_bones)


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "docs", "screenshots")
    os.makedirs(out, exist_ok=True)
    wanted = sys.argv[2:]
    for shot in SHOTS:
        if not wanted or shot.__name__ in wanted:
            shot(out)


if __name__ == "__main__":
    main()
