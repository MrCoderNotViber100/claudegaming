import math

import pygame

from dragonspire.game import Game
from dragonspire.player import InputState
from dragonspire.ui import screens


def _key(k):
    return pygame.event.Event(pygame.KEYDOWN, key=k, mod=0, unicode="", scancode=0)


def _arena_game():
    g = Game(headless=True, quality="low")
    g.start_new_game()
    g.state.set_stage("main", 7)
    g.open_gate()
    return g


def test_dragon_waits_on_its_perch_until_the_player_enters_the_arena():
    g = _arena_game()
    d = g.dragon
    assert d is not None and d.state == "dormant" and not d.show_bar
    cx, cy = g.town.poi["arena_center"]
    g.player.respawn(cx, cy + 4.0, g.world.height_at(cx, cy + 4.0), -math.pi / 2)
    g.step(1 / 30, InputState())
    assert d.state == "intro" and d.show_bar
    assert g.audio._music_want == "boss"


def test_ballista_on_a_tower_fires_with_e():
    g = _arena_game()
    x, y, z = g.town.tower_tops[0]
    g.player.respawn(x, y, g.world.max_height_in_circle(x, y, g.player.radius), 0.0)
    target = g.interact_target()
    assert target is not None and "ballista" in target.prompt.lower()
    g.frame(1 / 30, [_key(pygame.K_e)])
    assert any(s.kind == "bolt" for s in g.projectiles)
    assert not g.ballistae[0].ready


def test_killing_the_dragon_finishes_the_fight():
    g = _arena_game()
    d = g.dragon
    cx, cy = g.town.poi["arena_center"]
    g.player.respawn(cx, cy + 6.0, g.world.height_at(cx, cy + 6.0), -math.pi / 2)
    g.step(1 / 30, InputState())
    d.hp = 1.0
    d.take_damage(80, "bolt")
    for _ in range(400):
        g.step(1 / 30, InputState())
        g.frame(1 / 30, [])
        if any(isinstance(s, screens.VictoryScene) for s in g.scenes):
            break
    assert d.state == "dead"
    assert g.state.quest_stage("main") == 8
    assert g.state.flag("dragon_slain")
    assert any(isinstance(s, screens.VictoryScene) for s in g.scenes)


def test_sword_swing_with_mouse_hits_a_stunned_dragon():
    g = _arena_game()
    d = g.dragon
    g.state.give("dragonbane")
    cx, cy = g.town.poi["arena_center"]
    d.wake()
    d.force_stun(cx, cy, g.world)
    hx, hy, _ = d.head_pos()
    fx, fy = math.cos(d.yaw), math.sin(d.yaw)
    px, py = hx + fx * 1.4, hy + fy * 1.4
    g.player.respawn(px, py, g.world.height_at(px, py), d.yaw + math.pi)
    hp0 = d.hp
    g.attack()
    for _ in range(10):
        g.step(1 / 30, InputState())
    assert d.hp == hp0 - 100          # Dragonbane, double damage on the stunned head


def test_fire_breath_flames_reach_the_player_in_front_of_the_jaws():
    g = _arena_game()
    d = g.dragon
    p = g.player
    p.god = True
    cx, cy = g.town.poi["arena_center"]
    p.respawn(cx, cy + 6.5, g.world.height_at(cx, cy + 6.5), -math.pi / 2)
    g.step(1 / 30, InputState())
    d.force_stun(cx, cy - 1.0, g.world)
    d.stun_time = 0.0
    seen_near = False
    for _ in range(30 * 8):
        p.x, p.y = cx + 0.5, cy + 6.0
        g.step(1 / 30, InputState())
        if d.breathing > 0:
            chest = (p.x, p.y, p.z + 1.0)
            dist = ((g.particles.pos - chest) ** 2).sum(axis=1) ** 0.5
            if len(dist) and dist.min() < 0.8:
                seen_near = True
                break
    assert seen_near


def test_fire_breath_aimed_away_from_the_player_does_not_crash():
    g = _arena_game()
    d = g.dragon
    p = g.player
    p.god = True
    cx, cy = g.town.poi["arena_center"]
    p.respawn(cx, cy + 6.5, g.world.height_at(cx, cy + 6.5), -math.pi / 2)
    g.step(1 / 30, InputState())
    d.force_stun(cx, cy - 1.0, g.world)
    d.stun_time = 0.0
    for _ in range(30 * 8):
        p.x, p.y = cx + 0.5, cy + 6.0
        g.step(1 / 30, InputState())
        if d.breathing > 0:
            break
    assert d.breathing > 0
    d.yaw += math.pi                        # the jaws now point away from the player
    for _ in range(10):
        g.step(1 / 30, InputState())
    assert len(g.particles) > 0
