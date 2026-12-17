import math
import random

from dragonspire.config import STEP_HEIGHT
from dragonspire.npc import NPC
from dragonspire.player import Player
from dragonspire.world import World


def boxed_world():
    w = World(32, 32)
    w.set_rect(10, 10, 20, 11, 3.0)
    w.set_rect(10, 19, 20, 20, 3.0)
    w.set_rect(10, 10, 11, 20, 3.0)
    w.set_rect(19, 10, 20, 20, 3.0)
    w.set_rect(14, 14, 15, 15, 2.0)     # a pillar in the middle
    return w


def test_npc_wander_stays_in_radius_and_out_of_walls():
    w = boxed_world()
    npc = NPC("v", "Villager", 13.5, 13.5, style={}, dialogue="villager", wander=2.5)
    p = Player(2.5, 2.5, 0.0)
    rng = random.Random(3)
    for _ in range(1200):
        npc.update(1 / 30, w, p, rng)
        assert math.hypot(npc.x - 13.5, npc.y - 13.5) <= 2.5 + 0.6
        npc.collider.active = False          # ignore the NPC's own body
        assert w.max_height_in_circle(npc.x, npc.y, 0.25) <= npc.z + STEP_HEIGHT
        npc.collider.active = True
    assert npc.walked > 1.0                  # it actually wandered


def test_npc_faces_player_when_talking():
    w = World(32, 32)
    npc = NPC("v", "Villager", 10.5, 10.5, style={}, dialogue="villager", wander=0.0)
    p = Player(14.5, 10.5, 0.0)
    npc.talking = True
    npc.update(0.5, w, p, random.Random(1))
    assert abs(math.atan2(p.y - npc.y, p.x - npc.x) - npc.facing) < 0.05


def test_npc_sprite_instance_has_height():
    w = World(32, 32)
    npc = NPC("v", "Villager", 10.5, 10.5, style={}, dialogue="villager", wander=0.0)
    npc.update(0.1, w, Player(1.5, 1.5, 0.0), random.Random(1))
    assert npc.height > 1.0


def test_npc_never_walks_into_the_player():
    w = World(32, 32)
    npc = NPC("v", "Villager", 10.5, 10.5, style={}, dialogue="villager", wander=3.0)
    p = Player(11.3, 10.5, 0.0)
    rng = random.Random(5)
    for _ in range(900):
        npc.update(1 / 30, w, p, rng)
        assert math.hypot(npc.x - p.x, npc.y - p.y) >= 0.55
