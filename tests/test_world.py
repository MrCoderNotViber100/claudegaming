import math

from dragonspire.config import BORDER_HEIGHT
from dragonspire.materials import M
from dragonspire.world import World


def test_oob_is_cliff():
    w = World(8, 8)
    assert w.cell_height(-1, 3) == BORDER_HEIGHT
    assert w.cell_height(3, 8) == BORDER_HEIGHT
    assert w.height_at(3.5, 3.5) == 0.0


def test_set_rect_and_height_at():
    w = World(8, 8)
    w.set_rect(2, 2, 4, 4, 3.0, M.STONE_BRICK, M.ROOF_RED)
    assert w.height_at(2.1, 3.9) == 3.0
    assert w.height_at(4.0, 3.0) == 0.0
    assert w.top[3, 3] == M.ROOF_RED
    assert w.face[3, 3] == M.STONE_BRICK


def test_max_height_in_circle_touches_neighbour():
    w = World(8, 8)
    w.set_rect(4, 0, 5, 8, 5.0)
    assert w.max_height_in_circle(3.8, 4.0, 0.3) == 5.0
    assert w.max_height_in_circle(3.5, 4.0, 0.3) == 0.0


def test_circle_does_not_touch_diagonal_corner_cell():
    w = World(8, 8)
    w.set_rect(4, 4, 5, 5, 5.0)
    # distance from (3.75, 3.75) to the corner (4, 4) is 0.354 > 0.3
    assert w.max_height_in_circle(3.75, 3.75, 0.3) == 0.0
    assert w.max_height_in_circle(3.85, 3.85, 0.3) == 5.0


def test_colliders_count_as_obstacles():
    w = World(8, 8)
    w.add_collider(4.0, 4.0, 0.5, 3.0)
    assert w.max_height_in_circle(4.6, 4.0, 0.3) == 3.0
    assert w.max_height_in_circle(5.0, 4.0, 0.3) == 0.0


def test_line_of_sight_blocked_by_wall():
    w = World(16, 16)
    w.set_rect(8, 0, 9, 16, 4.0)
    assert not w.line_of_sight(2, 8, 1.5, 14, 8, 1.5)
    assert w.line_of_sight(2, 8, 6.0, 14, 8, 6.0)
    assert w.line_of_sight(2, 2, 1.5, 6, 6, 1.5)


def test_shadow_behind_tall_block():
    w = World(32, 32)
    w.set_rect(16, 16, 18, 18, 10.0)
    w.compute_shadows(sun_azimuth=0.0, sun_elevation=math.radians(45))  # sun due east
    assert w.shadow_height(14.0, 17.0) > 0.5      # west of the block: in its shadow
    assert w.shadow_height(20.0, 17.0) <= 0.01    # east of the block: sunlit
    assert w.shadow_height(3.0, 17.0) <= 0.01     # beyond the 10 m shadow: sunlit


def test_liquid_lookup():
    w = World(8, 8)
    w.set_rect(1, 1, 3, 3, -0.4, M.DIRT, M.WATER)
    assert w.liquid_at(1.5, 1.5) == M.WATER
    assert w.liquid_at(5.5, 5.5) is None


def test_move_and_remove_collider():
    w = World(16, 16)
    c = w.add_collider(3.5, 3.5, 0.4, 2.0)
    assert w.max_height_in_circle(3.5, 3.5, 0.2) == 2.0
    w.move_collider(c, 9.5, 9.5, top=3.0)
    assert w.max_height_in_circle(3.5, 3.5, 0.2) == 0.0
    assert w.max_height_in_circle(9.5, 9.5, 0.2) == 3.0
    w.remove_collider(c)
    assert w.max_height_in_circle(9.5, 9.5, 0.2) == 0.0
    assert c not in w.colliders
