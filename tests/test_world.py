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


# ---------------------------------------------------------------- hollow cells (house interiors)
def hut():
    w = World(16, 16)
    w.set_rect(4, 4, 10, 10, 4.0)
    w.carve(5, 5, 9, 9, 0.0, 2.6)
    w.carve(6, 9, 7, 10, 0.0, 2.2)          # doorway in the south wall
    return w


def test_hollow_cells_keep_their_roof_height():
    w = hut()
    assert w.height_at(7.5, 7.5) == 4.0             # the rooftop is still there
    assert w.surface_at(7.5, 7.5, 0.0) == 0.0       # ... with a floor underneath
    assert w.surface_at(7.5, 7.5, 4.0) == 4.0


def test_obstacle_height_depends_on_where_the_body_is():
    w = hut()
    assert w.max_height_in_circle(7.5, 7.5, 0.28) == 4.0              # no z given: the roof
    assert w.max_height_in_circle(7.5, 7.5, 0.28, z=0.0) == 0.0       # indoors
    assert w.max_height_in_circle(7.5, 7.5, 0.28, z=4.0) == 4.0       # up on the roof
    assert w.max_height_in_circle(6.5, 9.5, 0.28, z=0.0) == 0.0       # standing in the doorway
    assert w.max_height_in_circle(6.5, 9.5, 0.28, z=0.8) == 4.0       # too high to fit under the lintel
    assert w.max_height_in_circle(5.1, 7.5, 0.28, z=0.0) == 4.0       # touching the wall


def test_ceiling_in_circle():
    w = hut()
    assert w.ceiling_in_circle(7.5, 7.5, 0.28, 0.0) == 2.6 or \
        abs(w.ceiling_in_circle(7.5, 7.5, 0.28, 0.0) - 2.6) < 1e-6
    assert w.ceiling_in_circle(7.5, 7.5, 0.28, 4.0) == math.inf
    assert w.ceiling_in_circle(2.0, 2.0, 0.28, 0.0) == math.inf
    assert abs(w.ceiling_in_circle(6.5, 8.9, 0.28, 0.0) - 2.2) < 1e-6


def test_line_of_sight_passes_through_doors_not_walls():
    w = hut()
    assert w.line_of_sight(6.5, 13.0, 1.5, 6.5, 7.0, 1.5)             # through the doorway
    assert not w.line_of_sight(8.5, 13.0, 1.5, 8.5, 7.0, 1.5)         # through the wall
    assert not w.line_of_sight(7.5, 7.5, 1.5, 7.5, 7.5, 6.0)          # through the roof


def test_building_over_a_hollow_cell_makes_it_solid():
    w = hut()
    w.set_cell(6, 6, 1.0)
    assert w.max_height_in_circle(6.5, 6.5, 0.2, z=0.0) == 1.0
    assert w.ceiling_in_circle(6.5, 6.5, 0.2, 0.0) == math.inf
