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
