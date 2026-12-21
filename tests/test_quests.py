import pytest

from dragonspire.quests import QuestTracker, place_pickups
from dragonspire.reach import reachable
from dragonspire.state import GameState
from dragonspire.worldgen import build_eldmoor


@pytest.fixture(scope="module")
def town():
    return build_eldmoor()


class FakePlayer:
    def __init__(self, x, y, z):
        self.x, self.y, self.z = x, y, z
        self.alive = True


def test_quest_pickups_are_reachable_from_spawn(town):
    sx, sy = town.spawn[0], town.spawn[1]
    reach = reachable(town.world, (sx, sy))
    pickups = place_pickups(town)
    kinds = [p.kind for p in pickups]
    assert kinds.count("dragon_scale") == 3
    assert kinds.count("page") == 5
    assert kinds.count("kite") == 1
    assert kinds.count("coin") >= 15
    for p in pickups:
        if p.id.startswith("house_"):
            continue                       # indoors: see test_house_coins_can_be_picked_up_indoors
        assert reach[int(p.x), int(p.y)], f"{p.id} at ({p.x}, {p.y}, {p.z}) unreachable"
        assert p.z >= 2.5 or p.kind == "coin", f"{p.id} should be up high"


def test_corner_towers_and_bell_reachable(town):
    reach = reachable(town.world, (town.spawn[0], town.spawn[1]))
    for (x, y, z) in town.corner_towers:
        assert reach[int(x), int(y)], (x, y)
    bx, by = town.poi["bell_tower_top"]
    assert reach[int(bx), int(by)]


def test_collecting_scales_advances_main_quest(town):
    st = GameState()
    st.set_stage("main", 4)
    tr = QuestTracker(town, st)
    scales = [p for p in tr.pickups if p.kind == "dragon_scale"]
    for i, p in enumerate(scales):
        tr.update(FakePlayer(p.x, p.y, p.z), 0.1)
        assert p.taken and st.flag("got:" + p.id)
    assert st.count("dragon_scale") == 3
    assert st.quest_stage("main") == 5


def test_pages_kite_and_coins(town):
    st = GameState()
    st.set_stage("pages", 1)
    st.set_stage("kite", 1)
    tr = QuestTracker(town, st)
    for p in tr.pickups:
        if p.kind in ("page", "kite"):
            tr.update(FakePlayer(p.x, p.y, p.z), 0.1)
    assert st.quest_stage("pages") == 2 and st.quest_stage("kite") == 2
    coin = next(p for p in tr.pickups if p.kind == "coin")
    tr.update(FakePlayer(coin.x, coin.y, coin.z), 0.1)
    assert st.gold == 5
    tr.update(FakePlayer(coin.x, coin.y, coin.z), 0.1)     # cannot be taken twice
    assert st.gold == 5


def test_pickup_out_of_reach_vertically_is_not_collected(town):
    st = GameState()
    tr = QuestTracker(town, st)
    p = next(p for p in tr.pickups if p.kind == "dragon_scale")
    tr.update(FakePlayer(p.x, p.y, p.z - 6.0), 0.1)
    assert not p.taken


def test_corner_towers_count_only_while_quest_active(town):
    st = GameState()
    tr = QuestTracker(town, st)
    for (x, y, z) in town.corner_towers:
        tr.update(FakePlayer(x, y, z), 0.1)
    assert not any(st.flag(f"tower_{i}") for i in range(4))
    st.set_stage("walls", 1)
    for (x, y, z) in town.corner_towers:
        tr.update(FakePlayer(x, y, z), 0.1)
    assert st.quest_stage("walls") == 2


def test_ring_bell_advances_bell_quest(town):
    st = GameState()
    st.set_stage("bell", 1)
    tr = QuestTracker(town, st)
    bx, by = town.poi["bell_tower_top"]
    p = FakePlayer(bx, by, town.world.height_at(bx, by))
    assert tr.bell_in_reach(p)
    tr.ring_bell()
    assert st.quest_stage("bell") == 2 and st.flag("bell_rung")


def test_taken_pickups_restored_from_state(town):
    st = GameState()
    tr = QuestTracker(town, st)
    p = tr.pickups[0]
    tr.update(FakePlayer(p.x, p.y, p.z), 0.1)
    st2 = GameState.from_dict(st.to_dict())
    tr2 = QuestTracker(town, st2)
    assert tr2.pickups[0].taken


def test_every_ballista_tower_can_be_climbed_from_the_arena(town):
    """The fight is only winnable if the player can get up to the ballistae."""
    ex, ey = town.poi["arena_entrance"]
    reach = reachable(town.world, (ex, ey))
    for (x, y, z) in town.tower_tops:
        assert reach[int(x), int(y)], f"ballista tower at ({x}, {y}, {z}) cannot be reached"


def test_house_coins_can_be_picked_up_indoors(town):
    """Every coin in a house lies within arm's reach of floor you can walk on."""
    from test_worldgen import walkable
    seen = walkable(town.world, town.spawn)
    coins = [p for p in place_pickups(town) if p.id.startswith("house_")]
    assert len(coins) >= 35
    assert len({p.id for p in coins}) == len(coins)
    for p in coins:
        assert town.world.indoors(p.x, p.y, p.z), p.id
        near = [(x, y) for (x, y) in seen if abs(x + 0.5 - p.x) < 1.6 and abs(y + 0.5 - p.y) < 1.6]
        assert near, p.id
