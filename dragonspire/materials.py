"""Material ids shared by the world, the texture atlas and the renderer."""

from enum import IntEnum


class M(IntEnum):
    GRASS = 0
    DIRT = 1
    COBBLE = 2
    STONE_BRICK = 3
    TIMBER = 4           # plaster with dark timber beams
    TIMBER_WINDOW = 5    # timber wall with a lattice window
    TIMBER_DOOR = 6      # timber wall with an arched door at the bottom
    ROOF_RED = 7
    THATCH = 8
    PLANKS = 9
    ROCK = 10
    SNOW = 11
    WATER = 12
    LAVA = 13
    CLOTH_RED = 14
    CLOTH_BLUE = 15
    CRATE = 16
    HAY = 17
    MOSSY_STONE = 18
    DARK_STONE = 19
    SAND = 20
    WHEAT = 21
    CHAPEL_STONE = 22
    STAINED_GLASS = 23
    HEDGE = 24
    ROOF_SLATE = 25
    IRON_BARS = 26
    SCORCHED = 27
    GOLD = 28
    MARBLE = 29
    CLOTH_GREEN = 30
    CASTLE_WINDOW = 31   # stone wall with an arrow slit
    BARK = 32
    STONE_DOOR = 33      # big studded door in a stone arch


# How many world units one vertical repeat of a material's wall texture spans.
_VSCALE = {
    M.TIMBER: 2.5,
    M.TIMBER_WINDOW: 2.5,
    M.TIMBER_DOOR: 3.0,
    M.ROCK: 2.0,
    M.STAINED_GLASS: 4.0,
    M.IRON_BARS: 2.0,
    M.CASTLE_WINDOW: 2.0,
    M.STONE_DOOR: 3.0,
    M.BARK: 2.0,
}
VSCALE = [float(_VSCALE.get(m, 1.0)) for m in M]

LIQUIDS = frozenset({M.WATER, M.LAVA})

# Materials whose top surface is walkable "soft" ground (used for footstep sounds).
SOFT_GROUND = frozenset({M.GRASS, M.DIRT, M.HAY, M.WHEAT, M.SAND, M.HEDGE, M.SNOW, M.THATCH})
WOOD_GROUND = frozenset({M.PLANKS, M.CRATE, M.ROOF_RED, M.ROOF_SLATE, M.BARK})
