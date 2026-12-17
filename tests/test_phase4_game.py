import math

import pygame

from dragonspire.game import Game
from dragonspire.player import InputState
from dragonspire.quests import Pickup


def _key(k):
    return pygame.event.Event(pygame.KEYDOWN, key=k, mod=0, unicode="", scancode=0)


def _game():
    g = Game(headless=True, quality="low")
    g.start_new_game()
    return g


def _stand(g, x, y, yaw=0.0):
    p = g.player
    p.respawn(x, y, g.world.max_height_in_circle(x, y, p.radius), yaw)


def test_walking_onto_a_coin_collects_it():
    g = _game()
    coin = next(p for p in g.tracker.pickups if p.kind == "coin")
    _stand(g, coin.x, coin.y)
    g.step(1 / 30, InputState())
    assert coin.taken and g.state.gold == 5
    cam = g.player.camera()
    assert all(s.tag is not coin for s in g.dynamic_sprites(cam))


def test_pickups_show_up_as_sprites():
    g = _game()
    scale = next(p for p in g.tracker.pickups if p.kind == "dragon_scale")
    _stand(g, scale.x - 3.0, scale.y, 0.0)            # 3 m west, looking east at it
    g.player.z = scale.z
    cam = g.player.camera()
    tags = [s.tag for s in g.dynamic_sprites(cam)]
    assert any(isinstance(t, Pickup) and t is scale for t in tags)


def test_wren_starts_the_rooftop_run_and_finishing_advances_the_quest():
    g = _game()
    g.state.set_stage("main", 2)
    g.state.do("start_trial:rooftop")
    g.after_dialogue()
    trial = g.trial
    assert trial is not None and trial.active
    sx, sy, _, _ = trial.start_pos
    assert math.hypot(g.player.x - sx, g.player.y - sy) < 0.6
    # the countdown holds the player still
    g.step(0.5, InputState(forward=1.0, sprint=True))
    assert math.hypot(g.player.x - sx, g.player.y - sy) < 0.6
    for _ in range(6):
        g.step(0.5, InputState())
    for (x, y, z) in trial.checkpoints:
        g.player.respawn(x, y, z, 0.0)
        g.step(1 / 30, InputState())
    assert not trial.active
    assert g.state.flag("trial_rooftop_done")
    assert g.state.quest_stage("main") == 3


def test_ringing_the_bell_with_e():
    g = _game()
    g.state.set_stage("bell", 1)
    bx, by, bz = g.tracker.bell
    g.player.respawn(bx - 1.0, by, bz, 0.0)
    target = g.interact_target()
    assert target is not None and "bell" in target.prompt.lower()
    g.frame(1 / 30, [_key(pygame.K_e)])
    assert g.state.flag("bell_rung")
    assert g.state.quest_stage("bell") == 2


def test_save_and_load_keeps_taken_pickups():
    g = _game()
    coin = next(p for p in g.tracker.pickups if p.kind == "coin")
    _stand(g, coin.x, coin.y)
    g.step(1 / 30, InputState())
    data = g.save_payload()
    g2 = _game()
    g2.apply_save(data)
    same = next(p for p in g2.tracker.pickups if p.id == coin.id)
    assert same.taken and g2.state.gold == 5


def test_player_sounds_play_through_a_live_mixer():
    from dragonspire.audio import Audio
    g = _game()
    g.audio = Audio(enabled=True)
    g.apply_audio_settings()
    for i in range(40):
        g.step(1 / 30, InputState(forward=1.0, sprint=True, jump=(i % 12 == 0)))
    g.sfx("bell")
    g.sfx_at("roar", g.player.x + 10, g.player.y)
    assert g.player.alive
