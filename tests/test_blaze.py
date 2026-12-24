import pytest

from dragonspire.blaze import LOST, RESCUE, START, Blaze, Fire, Soul

DT = 1 / 30


class Hero:
    def __init__(self, x=0.0, y=0.0, z=0.0):
        self.x, self.y, self.z = x, y, z
        self.alive, self.hurt = True, 0.0

    def damage(self, n):
        self.hurt += n
        return ["hurt"]


def blaze(n=10):
    fires = [Fire(20.0 * i + 10, 50.0, 4.0) for i in range(n)]
    souls = [Soul("greta", 5, 5, 5.0), Soul("finn", 90, 5, 4.0)]
    return Blaze(fires, souls, [(0.0, 0.0, 0.0)])


def run(b, seconds, p=None):
    out = []
    for _ in range(int(seconds / DT)):
        out += b.update(DT, p or Hero(-50, -50))
    return out


def test_left_alone_the_town_is_lost_in_some_minutes():
    b = blaze()
    assert run(b, 240) == [] and b.level < LOST
    assert [e[0] for e in run(b, 240)] == ["lost"]              # said once
    assert b.level == LOST


def test_every_fire_put_out_slows_it():
    a, b = blaze(), blaze()
    for f in b.fires[:5]:
        b.fill()
        assert b.douse(f)
    before = b.level
    run(a, 60)
    run(b, 60)
    assert before < START
    assert (a.level - START) == pytest.approx(2 * (b.level - before), rel=0.05)


def test_the_bucket():
    b = blaze()
    f = b.fires[0]
    assert not b.douse(f) and f.burning                          # empty
    b.fill()
    assert b.bucket
    assert b.douse(f) and not f.burning and not b.bucket
    b.fill()
    assert b.spill() and not b.bucket
    assert not b.spill()                                         # nothing left to spill


def test_what_is_within_reach():
    b = blaze()
    assert b.water_near(Hero(1.5, 0, 0)) and not b.water_near(Hero(4, 0, 0)) and not b.water_near(Hero(1.5, 0, 5))
    f = b.fires[0]
    assert b.fire_near(Hero(f.x + 2, f.y, f.z)) is f
    assert b.fire_near(Hero(f.x + 6, f.y, f.z)) is None
    f.burning = False
    assert b.fire_near(Hero(f.x + 2, f.y, f.z)) is None
    s = b.souls[0]
    assert b.soul_near(Hero(5, 6, 5.0)) is s
    assert b.soul_near(Hero(5, 6, 0.0)) is None                 # one has to climb up to them
    b.save(s)
    assert b.soul_near(Hero(5, 6, 5.0)) is None


def test_saving_people():
    b = blaze()
    b.save(b.souls[0])
    assert b.level == START - RESCUE and b.saved == 1 and not b.all_safe
    b.save(b.souls[0])
    assert b.level == START - RESCUE                             # not twice
    b.save(b.souls[1])
    assert b.all_safe


def test_flames_burn_who_stands_in_them():
    b = blaze()
    f = b.fires[0]
    p = Hero(f.x, f.y, f.z)
    run(b, 1.0, p)
    assert 8 < p.hurt < 25
    p = Hero(f.x, f.y, 0.0)                                       # in the street below
    run(b, 1.0, p)
    assert p.hurt == 0


def test_her_fire_lights_what_was_out():
    b = blaze()
    f = b.fires[0]
    b.fill()
    b.douse(f)
    run(b, 61)                                                   # dry again
    b.scorch(f.x + 1.0, f.y)
    assert f.burning
    level = b.level
    b.scorch(500, 500)
    assert level < b.level < level + 1                           # and does some harm anywhere


def test_bucket_chains_put_everything_out():
    b = blaze()
    b.level = 80.0
    b.chains = True
    ev = run(b, 60)
    assert not any(f.burning for f in b.fires) and b.level == 0.0
    assert [e[0] for e in ev].count("out") == len(b.fires)


def test_a_second_try_after_losing_the_town():
    b = blaze()
    b.save(b.souls[0])
    run(b, 600)
    b.again()
    assert b.level == 50.0 and b.saved == 1
    assert [e[0] for e in run(b, 600)] == ["lost"]


def test_it_can_be_saved_and_loaded():
    b = blaze()
    b.save(b.souls[1])
    b.fill()
    b.douse(b.fires[3])
    b.level = 44.5
    c = blaze()
    c.load(b.to_dict())
    assert c.level == 44.5 and c.souls[1].safe and not c.souls[0].safe
    assert [f.burning for f in c.fires] == [f.burning for f in b.fires]
    c.load({"level": "what", "safe": 7, "out": None})             # a damaged save changes nothing
    assert c.level == 44.5


def test_what_was_just_put_out_is_too_wet_to_burn():
    b = blaze()
    f = b.fires[0]
    b.fill()
    assert b.douse(f)
    b.scorch(f.x, f.y)
    assert not f.burning
    run(b, 61)
    b.scorch(f.x, f.y)
    assert f.burning


def spreading():
    """Three roofs on fire, and three that are not yet."""
    fires = [Fire(20.0 * i + 10, 50.0, 4.0) for i in range(3)] + [Fire(20.0 * i + 80, 50.0, 4.0, burning=False, fresh=True) for i in range(3)]
    return Blaze(fires, [Soul("greta", 5, 5, 5.0)], [(0.0, 0.0, 0.0)])


def test_the_worse_it_gets_the_more_roofs_catch():
    b = spreading()
    assert run(b, 5) == [] and len(b.burning) == 3
    b.level = 50.0
    ev = run(b, 10)
    assert ev[0][0] == "caught" and ev[0][1] is b.fires[3]                 # the one next to the flames comes first
    assert 4 <= len(b.burning) < 6 or len(ev) == 3
    b.level = 80.0
    run(b, 20)
    assert len(b.burning) == 6
    b.fill()
    assert b.douse(b.fires[3])
    run(b, 5)
    assert not b.fires[3].burning                                          # what was put out does not simply catch again


def test_nothing_catches_while_people_talk_or_when_all_pass_buckets():
    b = spreading()
    b.level = 80.0
    for _ in range(300):
        assert not [e for e in b.update(DT, Hero(-50, -50), calm=True) if e[0] == "caught"]
    b.chains = True
    assert not [e for e in run(b, 10) if e[0] == "caught"]


def test_which_roofs_have_caught_is_remembered():
    b = spreading()
    b.level = 50.0
    run(b, 10)
    b.fill()
    b.douse(b.fires[0])
    c = spreading()
    c.load(b.to_dict())
    assert [f.burning for f in c.fires] == [f.burning for f in b.fires]
    assert [f.fresh for f in c.fires] == [f.fresh for f in b.fires]
    old = spreading()
    old.load({"level": 30.0, "safe": [], "out": [1]})                       # from before fire could spread
    assert [f.burning for f in old.fires] == [True, False, True, False, False, False]


def test_all_the_town_fetching_water_still_takes_its_time():
    b = blaze(12)
    b.chains = True
    run(b, 25)
    assert len(b.burning) >= 5                                             # something burns below, whoever climbs the keep now
