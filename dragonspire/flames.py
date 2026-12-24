"""How a fire is put together from pictures: a bank of flames, a tall tongue, and smoke above it."""

from __future__ import annotations

import math

from .sprites import SpriteInstance

FLAME_RATE = 11.0              # pictures per second
SMOKE_RATE = 7.0
WIDE = 1.5                     # a bank is so many times as wide as the fire is tall


def picture(images: list, time: float, i: int, rate: float = FLAME_RATE):
    return images[int(time * rate + i * 3) % len(images)]


def fire(game, f, i: int, time: float, cam, k: float = 1.0) -> list:
    """A fire as tall as ``f.size``, seen from ``cam``; ``k`` 0..1 while it catches."""
    dx, dy = cam.x - f.x, cam.y - f.y
    n = math.hypot(dx, dy)
    tall = f.size * k + 0.05
    if n > 60.0 or f.size < 1.2:                                        # far away one tongue will do
        img = picture(game.flame_images if f.size < 1.2 else game.bank_images, time, i)
        return [SpriteInstance(f.x, f.y, f.z, tall * (0.9 if f.size >= 1.2 else 1.0), img, fullbright=True)]
    dx, dy = dx / max(n, 0.5), dy / max(n, 0.5)
    near = min(0.8, 0.3 * f.size, n * 0.3)
    return [SpriteInstance(f.x - 0.3 * dx, f.y - 0.3 * dy, f.z, tall, picture(game.flame_images, time, i), fullbright=True),
            SpriteInstance(f.x, f.y, f.z, tall * 0.68, picture(game.bank_images, time, i + 1), width=tall * WIDE, fullbright=True),
            SpriteInstance(f.x + near * dx, f.y + near * dy, f.z, tall * 0.36, picture(game.bank_images, time * 1.15, i + 5),
                           width=tall * WIDE * 0.78, fullbright=True)]


def licks(game, f, i: int, time: float, k: float = 1.0) -> list:
    """The flames that come out of the walls below."""
    return [SpriteInstance(x, y, z, size * k * (0.85 + 0.15 * math.sin(time * 5.0 + 2.0 * j + i)), picture(game.flame_images, time, i + 4 * j),
                           width=0.95 * k, fullbright=True) for j, (x, y, z, size) in enumerate(f.licks)]


def smoke(game, x: float, y: float, z: float, size: float, i: int, time: float, shade: float = 1.0) -> SpriteInstance:
    """A column of smoke ``size`` metres tall."""
    return SpriteInstance(x, y, z, size, picture(game.smoke_images, time, i * 2 + 1, SMOKE_RATE), width=size * 0.42, shade=shade,
                          blend="soft", fullbright=True)
