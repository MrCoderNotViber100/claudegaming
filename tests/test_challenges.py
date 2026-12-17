import pytest

from dragonspire.challenges import MEDALS, RooftopRun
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


def run_through(trial, town, seconds_per_cp):
    p = FakePlayer(*trial.start_pos[:3])
    trial.start(p)
    for _ in range(int(trial.countdown / 0.1) + 2):
        trial.update(p, 0.1)
    for cp in trial.checkpoints:
        trial.update(p, seconds_per_cp)
        p.x, p.y, p.z = cp
        trial.update(p, 0.0)
    return p


def test_checkpoints_must_be_passed_in_order(town):
    st = GameState()
    tr = RooftopRun(town, st)
    p = FakePlayer(*tr.start_pos[:3])
    tr.start(p)
    for _ in range(40):
        tr.update(p, 0.1)
    last = tr.checkpoints[-1]
    p.x, p.y, p.z = last
    tr.update(p, 0.1)
    assert tr.next_index == 0                 # skipping ahead does nothing
    p.x, p.y, p.z = tr.checkpoints[0]
    tr.update(p, 0.1)
    assert tr.next_index == 1


def test_finishing_awards_medal_and_advances_main_quest(town):
    st = GameState()
    st.set_stage("main", 2)
    tr = RooftopRun(town, st)
    run_through(tr, town, 2.0)
    assert not tr.active
    assert tr.result["medal"] == "gold"
    assert st.flag("trial_rooftop_done") and st.flag("trial_rooftop_gold")
    assert st.quest_stage("main") == 3
    assert st.gold > 0


def test_slow_run_gets_lower_medal(town):
    st = GameState()
    tr = RooftopRun(town, st)
    run_through(tr, town, MEDALS["silver"] / len(tr.checkpoints) + 0.5)
    assert tr.result["medal"] == "bronze"


def test_trial_fails_after_time_limit(town):
    st = GameState()
    st.set_stage("main", 2)
    tr = RooftopRun(town, st)
    p = FakePlayer(*tr.start_pos[:3])
    tr.start(p)
    for _ in range(int((tr.countdown + tr.time_limit) / 0.5) + 4):
        tr.update(p, 0.5)
    assert not tr.active and tr.result["medal"] is None
    assert st.quest_stage("main") == 2


def test_course_is_reachable_leg_by_leg(town):
    tr = RooftopRun(town, GameState())
    pts = [tr.start_pos[:3]] + list(tr.checkpoints)
    for a, b in zip(pts, pts[1:]):
        reach = reachable(town.world, (a[0], a[1]))
        assert reach[int(b[0]), int(b[1])], f"cannot get from {a} to {b}"
