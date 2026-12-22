"""Render headless screenshots of Dragonspire from fixed viewpoints.

Usage: python tools/screenshot.py OUTDIR [quality]
"""

import math
import os
import sys

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pygame  # noqa: E402

from dragonspire.game import Game  # noqa: E402

VIEWS = {
    "01_south_gate": (64.0, 94.5, None, -math.pi / 2, 0.02),
    "02_market": (60.0, 80.0, None, -1.2, 0.05),
    "03_rooftops": (57.0, 88.5, 6.5, -0.9, -0.25),
    "04_chapel": (52.0, 76.0, None, -2.6, 0.25),
    "05_keep": (64.0, 66.0, None, -math.pi / 2, 0.22),
    "06_outside": (64.0, 104.0, None, -math.pi / 2, 0.05),
    "07_forest": (34.0, 70.0, None, math.pi, 0.0),
    "08_arena": (170.5, 44.5, 14.0, -math.pi / 2, -0.12),
    "09_wall_walk": (40.0, 97.0, 6.5, -0.6, -0.1),
    "10_village": (87.0, 136.0, None, 2.6, 0.04),
    "11_farmland": (36.0, 150.5, 4.5, -2.3, -0.05),
}


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else "screenshots"
    quality = sys.argv[2] if len(sys.argv) > 2 else "high"
    os.makedirs(out, exist_ok=True)
    g = Game(headless=True, quality=quality)
    g.start_new_game()
    g.scenes = []
    hook = getattr(g, "screenshot_setup", None)
    for name, (x, y, z, yaw, pitch) in VIEWS.items():
        p = g.player
        p.respawn(x, y, z if z is not None else g.world.max_height_in_circle(x, y, p.radius), yaw)
        if z is not None:
            p.z = max(z, g.world.max_height_in_circle(x, y, p.radius))
        p.pitch = pitch
        p.on_ground = True
        p.state = "ground"
        if hook:
            hook(name)
        g.draw()
        pygame.image.save(g.screen, os.path.join(out, name + ".png"))
        print("saved", name)


if __name__ == "__main__":
    main()
