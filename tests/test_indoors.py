"""Walking into, around and on top of houses."""
import math

from dragonspire.combat import _world_hit
from dragonspire.config import BODY_HEIGHT
from dragonspire.npc import NPC
from dragonspire.particles import Particles
from dragonspire.player import InputState, Player
from dragonspire.world import World

DT = 1 / 60


def hut(ceil=2.8, roof=4.0):
    """8 x 8 house at (10, 10) with a door in the middle of its west wall."""
    w = World(32, 32)
    w.set_rect(10, 10, 18, 18, roof)
    w.carve(11, 11, 17, 17, 0.0, ceil)
    w.carve(10, 13, 11, 15, 0.0, 2.3)
    w.carve(14, 17, 15, 18, 1.0, 2.0)       # a window in the south wall
    return w


def run(p, w, seconds, script):
    t = 0.0
    while t < seconds:
        p.update(DT, script(t), w)
        t += DT


def test_walk_in_through_the_door_and_out_again():
    w = hut()
    p = Player(7.0, 14.0, 0.0, yaw=0.0)
    run(p, w, 2.2, lambda t: InputState(forward=1.0))
    assert 12.0 < p.x < 17.0 and p.z == 0.0
    assert w.indoors(p.x, p.y, p.z)
    p.yaw = math.pi
    run(p, w, 3.0, lambda t: InputState(forward=1.0))
    assert p.x < 10.0 and p.z == 0.0


def test_house_walls_still_block():
    w = hut()
    p = Player(7.0, 12.0, 0.0, yaw=0.0)
    run(p, w, 2.0, lambda t: InputState(forward=1.0))
    assert p.x < 10.0


def test_jumping_indoors_bumps_the_ceiling():
    w = hut()
    p = Player(14.0, 14.0, 0.0, yaw=0.0)
    top = 0.0
    for _ in range(240):
        p.update(DT, InputState(jump=True, jump_held=True), w)
        top = max(top, p.z)
    assert 0.5 < top <= 2.8 - BODY_HEIGHT + 0.02


def test_no_climbing_through_the_ceiling():
    w = hut(ceil=2.8, roof=3.0)
    p = Player(14.0, 14.0, 0.0, yaw=0.0)
    run(p, w, 4.0, lambda t: InputState(forward=1.0, sprint=True, jump=True, jump_held=True))
    assert p.z < 1.2
    assert w.indoors(p.x, p.y, p.z)


def test_roof_carries_you():
    w = hut()
    p = Player(14.0, 14.0, 8.0, yaw=0.0)
    run(p, w, 1.5, lambda t: InputState())
    assert p.on_ground and p.z == 4.0
    run(p, w, 0.4, lambda t: InputState(forward=1.0))
    assert p.z == 4.0


def test_furniture_can_be_climbed():
    w = hut()
    w.carve(14, 13, 15, 15, 0.8, 2.8)
    p = Player(11.6, 14.0, 0.0, yaw=0.0)
    best = 0.0
    for _ in range(90):
        p.update(DT, InputState(forward=1.0, sprint=True, jump=True), w)
        best = max(best, p.z if p.on_ground else 0.0)
    assert best >= 0.79


def test_npc_lives_indoors():
    w = hut()
    n = NPC("a", "A", 14.0, 14.0, style={}, dialogue="villager", wander=1.5, z=0.0)
    far = Player(2.0, 2.0, 0.0)
    for _ in range(900):
        n.update(1 / 30, w, far)
    assert n.z == 0.0 and w.indoors(n.x, n.y, n.z)
    assert n.walked > 0.5


def test_bolts_stop_at_roofs_and_fly_through_doors():
    w = hut()
    assert _world_hit(w, (5, 14, 1.2), (15, 14, 1.2)) is None
    assert _world_hit(w, (5, 11.5, 1.2), (15, 11.5, 1.2)) is not None
    assert _world_hit(w, (14, 14, 1.2), (14, 14, 6.0)) is not None


def test_particles_stay_on_the_floor_of_a_room():
    w = hut()
    pt = Particles()
    pt.emit(14.0, 14.0, 0.4, 20, (255, 255, 255), speed=0.2, life=5.0, gravity=9.0)
    for _ in range(60):
        pt.update(DT, w)
    assert (pt.pos[:, 2] < 0.1).all()


# ---------------------------------------------------------------- the real town
def _game():
    from dragonspire.game import Game
    g = Game(headless=True, quality="low")
    g.start_new_game()
    g.scenes = []
    return g


def test_some_townsfolk_live_indoors_and_can_be_talked_to_only_from_inside():
    g = _game()
    w = g.world
    for _ in range(30):
        g.step(1 / 30, InputState())
    indoor = {n.id for n in g.npcs if w.indoors(n.x, n.y, n.z)}
    assert {"aldric", "greta", "monk", "odile", "bertram", "nell"} <= indoor
    greta = g.npc("greta")
    p = g.player
    p.respawn(greta.x, 63.7, 0.0, math.pi / 2)       # in the alley behind the tavern wall
    p.z = 0.0
    assert math.hypot(p.x - greta.x, p.y - greta.y) < 2.7
    assert g.interact_target() is not greta
    p.respawn(greta.x, greta.y + 2.4, 0.0, -math.pi / 2)
    assert g.interact_target() is greta


def test_coins_are_hidden_inside_houses():
    g = _game()
    w = g.world
    inside = [k for k in g.tracker.pickups if k.kind == "coin" and w.indoors(k.x, k.y, k.z)]
    assert len(inside) >= 25
    k = inside[0]
    g.player.respawn(k.x, k.y, k.z, 0.0)
    g.step(1 / 30, InputState())
    assert k.taken
    # standing on the roof right above must not collect it
    k = inside[1]
    g.player.respawn(k.x, k.y, w.height_at(k.x, k.y), 0.0)
    g.step(1 / 30, InputState())
    assert not k.taken


def test_saving_indoors_loads_indoors():
    g = _game()
    r = next(r for r in g.town.rooms if r["kind"] == "library")
    x, y = r["door"][0] - 0.5, r["door"][1] + 0.5
    g.player.respawn(x, y, 0.0, 0.0)
    data = g.save_payload()
    h = _game()
    h.apply_save(data)
    assert h.player.z < 0.5 and h.world.indoors(h.player.x, h.player.y, h.player.z)


def test_map_keeps_its_proportions():
    from dragonspire.ui import screens
    import pygame
    g = _game()
    sc = screens.MapScene(g)
    box = sc.map_box(pygame.Surface((1280, 720)))
    assert abs(box.w / box.h - g.world.w / g.world.h) < 0.02


def test_every_view_from_a_room_is_whole(monkeypatch):
    """Looking out past something taller than the doorway once shifted the whole picture."""
    import random

    import numpy as np

    from dragonspire import renderer
    from dragonspire.renderer import Camera, Renderer
    from dragonspire.textures import build_sky, build_textures
    from dragonspire.worldgen import build_eldmoor
    w = build_eldmoor().world
    r = Renderer(w, build_textures(16), build_sky(64, 32), build_sky(64, 32, haze_only=True), 96, 54)
    look_around, wrong = renderer.look_around, []

    def checked(grid, view, *args):
        table, segs = look_around(grid, view, *args)
        if len(table) != view["cols"] * view["rows"]:
            wrong.append(args[:4])
        return table, segs
    monkeypatch.setattr(renderer, "look_around", checked)
    rng = random.Random(5)
    rooms = np.argwhere(w.hollow)
    for _ in range(200):
        x, y = rooms[rng.randrange(len(rooms))]
        r.render(Camera(x + rng.random(), y + rng.random(), w.floor[x, y] + rng.uniform(0.8, 2.2), rng.uniform(-3.1, 3.1),
                        rng.uniform(-0.6, 0.4)), [], 0.0)
    assert not wrong
