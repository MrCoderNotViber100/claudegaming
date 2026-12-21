from dragonspire.game import Game
from dragonspire.player import InputState


def test_game_runs_headless_frames():
    g = Game(headless=True, quality="low")
    g.start_new_game()
    for i in range(45):
        g.step(1 / 30, InputState(forward=1.0, sprint=True, jump=(i % 15 == 0)))
        g.draw()
    assert g.player.alive
    assert g.player.y < g.town.spawn[1]          # ran north up the main street


def _key(k):
    import pygame
    return pygame.event.Event(pygame.KEYDOWN, key=k, mod=0, unicode="", scancode=0)


def test_talk_to_npc_with_e_and_choose_options():
    import math
    import pygame
    from dragonspire.ui.dialogue_box import DialogueScene
    g = Game(headless=True, quality="low")
    g.start_new_game()
    hilde = g.npc("hilde")
    p = g.player
    # stand 1.5 m south of Hilde, looking at her
    p.respawn(hilde.x, hilde.y + 1.5, g.world.max_height_in_circle(hilde.x, hilde.y + 1.5, p.radius),
              -math.pi / 2)
    assert g.interact_target() is hilde
    g.frame(1 / 30, [_key(pygame.K_e)])
    scene = g.top_scene()
    assert isinstance(scene, DialogueScene) and hilde.talking
    g.frame(1 / 30, [_key(pygame.K_SPACE)])        # finish the typewriter
    g.frame(1 / 30, [_key(pygame.K_1)])            # "What does Lord Aldric want?"
    assert scene.runner.node_id == "why"
    for _ in range(4):
        g.frame(1 / 30, [_key(pygame.K_SPACE)])
        g.frame(1 / 30, [_key(pygame.K_2)])        # "I'm on my way."
    assert g.top_scene() is None and not hilde.talking
    assert g.state.flag("met_hilde")


def test_npcs_spawn_on_open_ground_and_render():
    g = Game(headless=True, quality="low")
    g.start_new_game()
    assert len(g.npcs) >= 10
    for npc in g.npcs:
        npc.collider.active = False
        assert g.world.max_height_in_circle(npc.x, npc.y, 0.3, npc.z) <= npc.z + 0.05, npc.id
        npc.collider.active = True
    cam = g.player.camera()
    assert any(s.tag is not None for s in g.dynamic_sprites(cam))
