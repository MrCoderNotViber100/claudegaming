"""Global constants for Dragonspire.

Units: 1 world unit = 1 grid cell = 1 metre. Angles are radians.
World axes: +x is east, +y is south (so yaw 0 faces east, yaw pi/2 faces south).
"""

import math

TITLE = "Dragonspire - Rooftops of Eldmoor"
WINDOW_SIZE = (1280, 720)
FRAME_LIMITS = {"60": 60, "120": 120, "144": 144, "240": 240, "unlimited": 0}
DEFAULT_LIMIT = "120"

# Internal 3D render resolutions (scaled up to the window).
QUALITY_PRESETS = {
    "low": (320, 180),
    "medium": (400, 225),
    "high": (480, 270),
    "ultra": (640, 360),
}
DEFAULT_QUALITY = "medium"

# Renderer
TEX_SIZE = 64
MAX_DIST = 64.0          # rays stop here; fog is total at this distance
FOG_START = 22.0         # fog begins
HAZE_COLOR = (172, 190, 214)
BORDER_HEIGHT = 40.0     # height of the world outside the map (cliffs)
PLANE_LEN = 0.80         # camera plane half-width at distance 1 (~77 deg hfov)

# Sun (matches the sun disc drawn in the sky panorama).
SUN_AZIMUTH = math.radians(118.0)   # direction *towards* the sun (south-west-ish)
SUN_ELEVATION = math.radians(38.0)
SHADOW_RES = 4                      # shadow-map samples per cell
SHADOW_DARKEN = 0.58

# Player physics (m, s)
GRAVITY = 22.0
WALK_SPEED = 3.6
SPRINT_SPEED = 6.8
CROUCH_SPEED = 2.0
SWIM_SPEED = 2.2
JUMP_VELOCITY = 7.8
WALL_JUMP_VELOCITY = 7.6
PLAYER_RADIUS = 0.28
EYE_HEIGHT = 1.62
BODY_HEIGHT = 1.78       # headroom needed to stand under a ceiling
CROUCH_EYE = 0.95
STEP_HEIGHT = 0.45
MANTLE_REACH = 2.05      # highest ledge (above feet) you can grab
MANTLE_TIME = 0.42
VAULT_TIME = 0.24
WALLRUN_TIME = 1.25
WALLRUN_MIN_SPEED = 3.4
COYOTE_TIME = 0.12
JUMP_BUFFER = 0.12
ROLL_WINDOW = 0.30
SAFE_FALL_SPEED = 13.5   # landing faster than this hurts
FALL_DAMAGE_PER_MS = 9.0
STAMINA_MAX = 100.0
SPRINT_DRAIN = 9.0       # stamina per second while sprinting, on the ground or mid-leap
SPRINT_JUMP_COST = 2.5   # extra stamina for a running jump
