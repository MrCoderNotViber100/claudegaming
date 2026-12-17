"""User interface: scenes (overlays on top of the world), widgets, HUD and screens."""

from __future__ import annotations


class Scene:
    """An overlay on the scene stack.  The top scene receives input.

    pause_world:   the simulation does not advance while this scene is open.
    freeze_player: the world runs, but the player receives no input.
    show_hud:      draw the in-game HUD underneath.
    opaque:        nothing underneath is drawn (full-screen menus).
    """
    pause_world = True
    freeze_player = True
    show_hud = False
    opaque = False
    wants_mouse = True

    def __init__(self, game):
        self.game = game
        self.closed = False

    def on_event(self, e) -> None:
        pass

    def update(self, dt: float) -> None:
        pass

    def draw(self, surf) -> None:
        pass

    def close(self) -> None:
        self.closed = True
        self.game.pop_scene(self)
