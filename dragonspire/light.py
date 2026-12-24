"""The light of the day: what the sky looks like and how it falls on the town.

A light is worked into the textures once, when it changes, so night costs no more to draw
than day.  Rooms keep the light of their own hearth and candles.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from .config import HAZE_COLOR, SHADOW_DARKEN, SUN_AZIMUTH, SUN_ELEVATION


@dataclass(frozen=True)
class Light:
    name: str
    tone: tuple = (1.0, 1.0, 1.0)              # colour of what lies out of doors
    zenith: tuple = (58, 104, 186)
    horizon: tuple = HAZE_COLOR                # also the colour of the haze
    glow: tuple = (90, 70, 30)                 # round the sun or moon
    spread: float = 24.0                       # how tight that glow is
    disc: tuple = (255, 250, 228)
    disc_size: float = 0.0374                  # radius in radians
    cloud: tuple = (248, 248, 252)
    cover: float = 0.9                         # how opaque the clouds are
    hills: tuple = (132, 150, 172)
    stars: float = 0.0
    azimuth: float = SUN_AZIMUTH               # where the sun or moon stands
    elevation: float = SUN_ELEVATION
    cast: bool = True                          # does it throw shadows?
    sun_wall: tuple = (0.66, 0.42)             # brightness of walls: turned away, and what facing it adds
    dark_wall: float = 0.50                    # ... and in the shade
    shade: float = SHADOW_DARKEN               # brightness of ground in the shade
    lamps: bool = False                        # windows are lit

    @property
    def gloom(self) -> float:
        """How much a fire brightens what is near it: not at all by day."""
        return max(0.0, 1.8 * (1 - sum(self.tone) / 3))

    @property
    def figures(self) -> tuple:
        """Its colour on people and things: half as strong, for a blue face looks dead."""
        grey = sum(self.tone) / 3
        return tuple(round((t + grey) / 2, 3) for t in self.tone)

    def on(self, color) -> tuple:
        """What something of this colour looks like out of doors: smoke, dust ..."""
        return tuple(min(255, int(c * t)) for c, t in zip(color, self.tone))


DAY = Light("day")
NIGHT = Light("night", tone=(0.40, 0.46, 0.74), zenith=(10, 14, 38), horizon=(62, 48, 66), glow=(54, 60, 84), spread=90.0,
              disc=(244, 242, 228), disc_size=0.036, cloud=(58, 56, 82), cover=0.7, hills=(26, 26, 46), stars=1.0,
              sun_wall=(0.82, 0.34), dark_wall=0.70, shade=0.72, lamps=True)
# the last hour before the sun: no shadows, a pale rim in the east
GLOAM = Light("gloam", tone=(0.55, 0.60, 0.80), zenith=(26, 36, 78), horizon=(122, 112, 138), glow=(110, 64, 40), spread=5.0,
              disc=(255, 214, 170), disc_size=0.0, cloud=(104, 96, 124), cover=0.7, hills=(54, 56, 84), stars=0.45,
              azimuth=math.radians(20.0), elevation=math.radians(-2.0), cast=False,
              sun_wall=(0.82, 0.22), dark_wall=0.78, shade=0.8, lamps=True)
SUNRISE = Light("sunrise", tone=(1.02, 0.88, 0.80), zenith=(78, 104, 168), horizon=(240, 186, 148), glow=(120, 74, 16),
                spread=9.0, disc=(255, 240, 200), disc_size=0.045, cloud=(255, 206, 180), cover=0.85, hills=(120, 98, 122),
                azimuth=math.radians(20.0), elevation=math.radians(7.0), cast=False,
                sun_wall=(0.74, 0.36), dark_wall=0.66, shade=0.74)
LIGHTS = {light.name: light for light in (DAY, NIGHT, GLOAM, SUNRISE)}
