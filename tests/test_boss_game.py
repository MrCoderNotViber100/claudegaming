import math

import pygame

from dragonspire.cutscene import Cutscene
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
        if isinstance(g.top_scene(), Cutscene):
            g.top_scene().finish()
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


def test_saves_from_the_old_crater_wake_up_at_the_foot_of_the_pass():
    """The nest used to lie elsewhere; those spots are solid mountain now."""
    g = _arena_game()
    data = g.save_payload()
    data.pop("map", None)                                      # what older versions wrote
    data["player"].update(x=110.5, y=20.0, z=8.0)
    data["respawn"] = [108.5, 31.5, 8.0, -math.pi / 2]
    g2 = Game(headless=True, quality="low")
    g2.start_new_game()
    g2.apply_save(data)
    foot = g2.town.poi["stairs_base"]
    for (x, y, z) in ((g2.player.x, g2.player.y, g2.player.z), g2.respawn_point[:3]):
        assert math.hypot(x - foot[0], y - foot[1]) < 3.0 and z < 0.6
    # a new save made in the new crater is left alone
    cx, cy = g.town.poi["arena_center"]
    g.player.respawn(cx, cy, g.world.height_at(cx, cy), 0.0)
    g2.apply_save(g.save_payload())
    assert math.hypot(g2.player.x - cx, g2.player.y - cy) < 0.5


def test_the_dragons_wounds_survive_saving_and_loading():
    g = _arena_game()
    cx, cy = g.town.poi["arena_center"]
    g.player.respawn(cx, cy + 4.0, g.world.height_at(cx, cy + 4.0), -math.pi / 2)
    g.step(1 / 30, InputState())
    g.dragon.take_damage(300.0, "bolt")
    data = g.save_payload()
    g2 = Game(headless=True, quality="low")
    g2.start_new_game()
    g2.apply_save(data)
    assert g2.dragon.hp == g.dragon.hp == 700.0 and g2.dragon.state == "dormant"
    g2.apply_save({**data, "dragon_hp": "nonsense"})
    assert g2.dragon.hp == g2.dragon.max_hp                    # a damaged value never breaks the fight


def test_one_is_told_that_its_scales_turn_the_blade():
    g = _arena_game()
    g.state.give("dragonbane")
    d, p = g.dragon, g.player
    cx, cy = g.town.poi["arena_center"]
    p.god = True
    d.force_stun(cx, cy, g.world)
    d.stun_time = 0.0
    said = []
    for i in range(150):
        hx, hy, _ = d.center()
        p.respawn(hx + 2.4, hy, d.z, math.pi)
        if i % 15 == 0 and d.state == "ground":
            g.attack()
        g.step(1 / 30, InputState())
        said += [words for words, *_ in g.toasts if "scales" in words and words not in said]
    assert len(said) == 1


def _brought_down(g, b):
    """Shoot it down from ``b``, and let it come to its feet and fly up again; what is said meanwhile."""
    d, p, said = g.dragon, g.player, []
    p.god = True
    p.respawn(b.x, b.y, b.z, 0.0)
    g.last_ballista = b
    g._projectile_event(("bolt_hit", "body", 80.0, d.x, d.y, d.z))
    d.force_stun(*g.town.poi["arena_center"], g.world)
    d.stun_time = 0.0
    p.respawn(d.x + 9.0, d.y, d.z, math.pi)
    for _ in range(30 * 14):
        g.step(1 / 30, InputState())
        said += [words for words, *_ in g.toasts if words not in said]
        if d.state == "fly":
            break
    return said


def test_it_sets_fire_to_the_ballista_that_brought_it_down():
    g = _arena_game()
    b, other = g.ballistae[0], g.ballistae[1]
    said = _brought_down(g, b)
    assert b.burning > 10.0 and not b.ready and other.ready
    assert any("ballista" in words and "another" in words for words in said)
    g.player.respawn(b.x, b.y, b.z, 0.0)
    assert "fire" in g.interact_target().prompt.lower()
    before = len(g.projectiles)
    g.fire_ballista(b)
    assert not any(s.kind == "bolt" for s in g.projectiles[before:])
    g.draw()
    names = [(m[0], m[1]) for m in g.compass_markers()]
    assert (b.x, b.y) not in names and (other.x, other.y) in names
    for _ in range(int(b.burning * 30) + 40):
        b.update(1 / 30)
    assert b.ready
    _brought_down(g, other)
    assert other.burning > 0 and b.burning == 0


def test_after_a_defeat_every_ballista_can_be_used():
    g = _arena_game()
    _brought_down(g, g.ballistae[2])
    assert g.ballistae[2].burning > 0
    g.player.god = False
    g.player.damage(1e4)
    g.respawn()
    assert all(b.ready for b in g.ballistae)


def test_burning_ground_is_seen_to_burn():
    from dragonspire.combat import FirePatch
    g = _arena_game()
    cx, cy = g.town.poi["arena_center"]
    g.player.respawn(cx, cy + 4.0, g.world.height_at(cx, cy + 4.0), -math.pi / 2)
    z = g.world.height_at(cx, cy)

    def flames():
        return [s for s in g.dynamic_sprites(g.player.camera()) if any(getattr(s, "image", None) is f for f in g.flame_images)]
    assert not flames()
    g.fire_patches = [FirePatch(cx, cy, z), FirePatch(cx, cy - 3, z, r=2.0, life=20.0)]
    small, large = sorted(flames(), key=lambda s: s.y, reverse=True)
    assert small.fullbright and large.height > small.height > 0.8
    g.fire_patches[0].life = 0.3                                 # it dies down
    assert max(flames(), key=lambda s: s.y).height < small.height
