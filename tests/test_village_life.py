"""The living countryside: errands that work out, animals, turning mills."""

import math

import pytest

from dragonspire import story
from dragonspire.animals import KINDS, Animal, build_animal_art
from dragonspire.game import Game
from dragonspire.player import Player
from dragonspire.world import World


@pytest.fixture(scope="module")
def game():
    g = Game(headless=True, quality="low")
    g.start_new_game()
    return g


def test_everyone_on_an_errand_gets_around(game):
    g = game
    g.player.respawn(200.5, 30.5, 0.0, 0.0)                     # out of everybody's way
    start = {n.id: n.walked for n in g.npcs}
    spots = {n.id: set() for n in g.npcs if n.path}
    for k in range(150 * 15):
        for n in g.npcs:
            if n.path or n.orbit:
                n.update(1 / 15, g.world, g.player, g.rng)
                if n.path:
                    for i, (x, y) in enumerate(n.path):
                        if math.hypot(n.x - x, n.y - y) < 0.6:
                            spots[n.id].add(i)
    for n in g.npcs:
        if n.path or n.orbit:
            assert n.walked - start[n.id] > 60, n.id
        if n.path:
            assert len(spots[n.id]) == len(n.path), (n.id, spots[n.id])


def test_people_stand_where_their_work_is(game):
    g = Game(headless=True, quality="low")
    g.start_new_game()
    for n, (nid, _, _, (x, y), *_r) in zip(g.npcs, story.CAST):
        assert n.id == nid and math.hypot(n.x - x, n.y - y) < 2.2, nid
        assert g.world.liquid_at(n.x, n.y) is None, nid
    fields = {"wat": "wheat", "hamo": "wheat", "joan": "furrow", "perrin": "furrow", "cate": "cabbage", "ralf": "stubble",
              "edda": "pasture", "marjory": "pasture", "piers": "orchard", "farmer": "wheat"}
    for nid, kind in fields.items():
        n = g.npc(nid)
        assert any(k == kind and x0 <= n.x < x1 and y0 <= n.y < y1 for k, x0, y0, x1, y1 in g.town.fields), nid


# ------------------------------------------------------------------- animals
def test_pastures_and_farmyards_have_animals(game):
    kinds = {a.kind for a in game.animals}
    assert {"sheep", "cow", "chicken", "pig", "duck"} <= kinds <= set(KINDS)
    assert len(game.animals) >= 40
    for a in game.animals:
        wet = game.world.liquid_at(a.x, a.y) is not None
        assert wet == (a.kind == "duck"), a.kind


def test_animals_graze_wander_and_stay_near_home():
    w = World(40, 40)
    a = Animal("sheep", 20.5, 20.5, roam=4.0, seed=3)
    far = Player(2.5, 2.5, 0.0)
    actions = set()
    for _ in range(3000):
        a.update(1 / 30, w, far)
        actions.add(a.frame()[0])
        assert math.hypot(a.x - 20.5, a.y - 20.5) < 5.0
    assert actions == {"stand", "graze", "walk"} and a.walked > 3.0


def test_chickens_scatter_when_you_run_at_them():
    w = World(40, 40)
    a = Animal("chicken", 20.5, 20.5, roam=5.0, seed=3)
    p = Player(19.6, 20.5, 0.0)
    p.vx = 6.0
    for _ in range(45):
        a.update(1 / 30, w, p)
    assert math.hypot(a.x - p.x, a.y - p.y) > 2.0


def test_every_animal_has_pictures_for_every_side():
    art = build_animal_art()
    for kind, spec in KINDS.items():
        for action, n in (("stand", 1), ("graze", 2), ("walk", 4)):
            for view in ("front", "back", "side", "side_m"):
                pics = {id(art[(kind, action, f, view)]) for f in range(n)}
                assert len(pics) == n, (kind, action, view)


# ----------------------------------------------------------------- windmills
def test_mill_sails_turn_and_show_their_edge_from_the_side(game):
    g = game
    x, y, top = g.town.windmills[0]

    def sails(cx, cy, t):
        g.time = t
        cam = Player(cx, cy, 0.0, math.atan2(y - cy, x - cx)).camera()
        found = [s for s in g.dynamic_sprites(cam) if s.tag == "sails" and math.hypot(s.x - x, s.y - y) < 6]
        assert len(found) == 1
        return found[0]
    a, b = sails(x, y + 16, 0.0), sails(x, y + 16, 0.7)
    assert a.image is not b.image                               # turning
    side = sails(x + 16, y, 0.0)
    assert (side.width or side.height) < 0.4 * (a.width or a.height)
    assert a.y > y + 2.5 and a.z > 1.5                          # in front of the mill, clear of heads
