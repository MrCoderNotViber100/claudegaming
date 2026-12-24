import math

import pytest

from dragonspire.cindrath import (CHARGE_DAMAGE, MAX_HP, RUN_DAMAGE, Cindrath, Duel, Raid, Stone, Watch, beside, way_out)
from dragonspire.dragon import Dragon
from dragonspire.materials import M
from dragonspire.world import World

DT = 1 / 30


class Dummy:
    """Somebody who can be hurt."""

    def __init__(self, x, y, z=0.0):
        self.x, self.y, self.z = x, y, z
        self.vx = self.vy = self.vz = 0.0
        self.alive, self.hurt = True, 0.0

    def damage(self, n):
        self.hurt += n
        return ["hurt"]


def run(d, world, p, seconds, each=None):
    out = []
    for i in range(int(seconds / DT)):
        if each is not None:
            each(i * DT)
        ev = d.update(DT, world, p)
        out += [(i * DT, *e) for e in ev]
    return out


def kinds(events):
    return [e[1] for e in events]


# ---------------------------------------------------------------- the animal
def test_she_is_smaller_than_her_father():
    a, b = Dragon(20, 20, 0.0), Cindrath(20, 20, 0.0)
    a.yaw = b.yaw = 0.0
    assert b.size < 0.85
    ha, hb = a.head_pos(), b.head_pos()
    assert hb[2] == pytest.approx(ha[2] * b.size) and hb[0] - 20 == pytest.approx((ha[0] - 20) * b.size)
    assert b.hit_spheres()[0][3] == pytest.approx(a.hit_spheres()[0][3] * b.size)
    assert b.hp == MAX_HP


# ------------------------------------------------------------------- raids
def town():
    w = World(120, 120)
    w.set_rect(70, 50, 80, 60, 5.0, M.TIMBER, M.ROOF_RED)
    w.carve(71, 51, 79, 59, 0.0, 3.0)
    return w


def raider(**kw):
    d = Cindrath(60, 30, 26.0)
    d.mind = Raid(centre=(60, 60), **kw)
    d.begin()
    return d


def test_a_raid_is_announced_before_the_fire_falls():
    w, d, p = town(), raider(), Dummy(60, 60)
    ev = run(d, w, p, 20.0)
    ks = kinds(ev)
    assert "warn" in ks and "breath_start" in ks
    warned = next(e[0] for e in ev if e[1] == "warn")
    burnt = next(e[0] for e in ev if e[1] == "scorch")
    assert burnt - warned > 1.6


def test_the_fire_falls_on_the_stripe_and_nowhere_else():
    w, d, p = town(), raider(), Dummy(60, 60)
    stripe, spots = None, []
    for _ in range(int(20 / DT)):
        ev = d.update(DT, w, p)
        if d.mind.stripe is not None and stripe is None:
            stripe = d.mind.stripe
        spots += [e[1:3] for e in ev if e[0] == "scorch"]
        if spots and d.mind.stripe is None:
            break
    x0, y0, x1, y1, half = stripe
    n = math.hypot(x1 - x0, y1 - y0)
    assert len(spots) > 6
    for x, y in spots:
        off = abs((y - y0) * (x1 - x0) - (x - x0) * (y1 - y0)) / n
        along = ((x - x0) * (x1 - x0) + (y - y0) * (y1 - y0)) / n
        assert off < 0.1 and -0.5 < along < n + 0.5


def test_who_stays_on_the_stripe_is_burnt_once_and_who_steps_aside_is_not():
    w = town()
    d, p = raider(), Dummy(60, 60)
    ev = run(d, w, p, 9.0)
    assert kinds(ev).count("warn") == 1
    assert p.hurt == pytest.approx(RUN_DAMAGE)
    d, p = raider(), Dummy(60, 60)

    def dodge(_t):
        s = d.mind.stripe
        if s is not None:
            x0, y0, x1, y1, half = s
            n = math.hypot(x1 - x0, y1 - y0)
            off = ((p.y - y0) * (x1 - x0) - (p.x - x0) * (y1 - y0)) / n
            if abs(off) < half + 0.6:
                p.x -= (y1 - y0) / n * 5.0 * DT                  # a brisk walk sideways
                p.y += (x1 - x0) / n * 5.0 * DT
    run(d, w, p, 9.0, dodge)
    assert p.hurt == 0


def test_a_roof_keeps_the_fire_off():
    w, d, p = town(), raider(), Dummy(75, 55)
    ev = run(d, w, p, 9.0)
    assert "scorch" in kinds(ev) and p.hurt == 0


def test_she_never_flies_into_the_roofs():
    w, d, p = town(), raider(), Dummy(66, 55)
    for _ in range(int(40 / DT)):
        d.update(DT, w, p)
        assert d.z > w.height_at(d.x, d.y) + 2.0


def test_something_else_can_draw_her():
    w, d, p = town(), raider(), Dummy(60, 60)
    d.mind.lure(30.0, 90.0)
    for _ in range(int(15 / DT)):
        d.update(DT, w, p)
        if d.mind.stripe is not None:
            break
    x0, y0, x1, y1, _ = d.mind.stripe
    assert math.hypot((x0 + x1) / 2 - 30, (y0 + y1) / 2 - 90) < 1.0


# ------------------------------------------------------------------ the watch
def canyon():
    w = World(120, 60)
    w.set_rect(0, 0, 120, 27, 20.0, M.ROCK, M.ROCK)
    w.set_rect(0, 33, 120, 60, 20.0, M.ROCK, M.ROCK)
    w.set_rect(50, 27, 53, 33, 3.6, M.STONE_BRICK, M.STONE_BRICK)
    w.carve(50, 27, 53, 33, 0.0, 2.8)
    return w


def watcher():
    d = Cindrath(30, 30, 13.0)
    d.mind = Watch(path=[(10.0, 30.0), (60.0, 30.0), (110.0, 30.0)])
    d.begin()
    return d


def test_she_sweeps_the_road_from_end_to_end():
    w, d, p = canyon(), watcher(), Dummy(50, 5, 20.0)
    seen = []
    run(d, w, p, 45.0, lambda t: seen.append(d.mind.gaze[0]))
    assert min(seen) < 14 and max(seen) > 106


def test_now_and_then_she_looks_back():
    """Otherwise it would be enough to let the light go by once."""
    w, d, p = canyon(), watcher(), Dummy(50, 5, 20.0)
    back, last, way = [], d.mind.gaze[0], None
    for _ in range(int(120 / DT)):
        d.update(DT, w, p)
        step, last = d.mind.gaze[0] - last, d.mind.gaze[0]
        if abs(step) > 1e-6:
            if way is not None and (step > 0) != way:
                back.append(last)
            way = step > 0
    inside = [x for x in back if 15 < x < 105]
    assert 4 <= len(inside) <= 16


def test_the_gaze_moves_no_faster_than_a_runner():
    w, d, p = canyon(), watcher(), Dummy(50, 5, 20.0)
    last, top = d.mind.gaze[0], 0.0
    for _ in range(int(40 / DT)):
        d.update(DT, w, p)
        top = max(top, abs(d.mind.gaze[0] - last) / DT)
        last = d.mind.gaze[0]
    assert top < 14.0


def until(d, w, p, plan, seconds=30.0):
    ev = []
    for _ in range(int(seconds / DT)):
        ev += [(0.0, *e) for e in d.update(DT, w, p)]
        if d.mind.plan == plan:
            return ev
    raise AssertionError(f"never {plan}, but {d.mind.plan}")


def test_whoever_she_sees_finds_her_on_the_road():
    """She comes down further up, between them and where they are going, and says where she will burn."""
    w, d, p = canyon(), watcher(), Dummy(70, 30)
    ev = until(d, w, p, "block")
    assert "spotted" in kinds(ev) and p.hurt == 0
    assert d.state == "ground" and abs(d.z) < 0.2 and 7.0 < d.x - p.x < 15.0 and abs(d.y - 30) < 1.0
    ev = run(d, w, p, 0.7)
    assert d.mind.stripe is not None and p.hurt == 0             # a warning first
    x0, _, x1, _, half = d.mind.stripe
    assert x1 < p.x < x0 and half > 2.0
    ev = run(d, w, p, 1.6)
    assert "player_hit" in kinds(ev) and p.hurt == pytest.approx(Watch.DAMAGE)


def test_back_under_a_roof_one_is_safe_and_she_goes():
    w, d, p = canyon(), watcher(), Dummy(60, 30)
    until(d, w, p, "block")
    p.x = 51.5
    ev = run(d, w, p, 7.0)
    assert p.hurt == 0 and "gone" in kinds(ev)
    assert d.state == "fly" and d.z > 8.0 and d.mind.plan == "sweep" and d.mind.exposure == 0.0


def test_she_lets_nobody_past():
    w, d, p = canyon(), watcher(), Dummy(70, 30)
    until(d, w, p, "block")
    x = d.x
    p.x = x - 2.0
    ev = run(d, w, p, 0.2)
    assert "shoved" in kinds(ev) and p.vx < -5.0 and p.hurt > 0
    hurt = p.hurt
    ev = run(d, w, p, 0.3)
    assert "shoved" not in kinds(ev) and p.hurt == hurt          # not every frame


def test_pushing_on_does_not_help():
    w, d, p = canyon(), watcher(), Dummy(70, 30)
    until(d, w, p, "block")
    top = 0.0
    for _ in range(int(6 / DT)):
        d.update(DT, w, p)
        p.vx = max(p.vx, -9.0) + 2.8 * (p.vx >= 0)              # they walk whenever they are not being thrown
        p.x += p.vx * DT
        p.vx = 0.0
        top = max(top, p.x)
    assert top < d.x - 1.5


def test_when_she_hears_something_she_comes_near_enough_to_see():
    w, d, p = canyon(), watcher(), Dummy(20, 30)
    run(d, w, p, 1.0)
    assert d.x > 60
    d.mind.call(20.0, 30.0)
    near = []
    run(d, w, p, 9.0, lambda t: near.append(abs(d.x - 20)) if d.mind.plan == "listen" else None)
    assert min(near) < 14.0


def test_near_the_end_of_the_road_she_throws_fire():
    """No room to land there."""
    w, d, p = canyon(), watcher(), Dummy(106, 30)
    ev = run(d, w, p, 12.0)
    assert "spotted" in kinds(ev) and "fireball" in kinds(ev)


def test_with_a_reset_she_is_in_the_air_again():
    w, d, p = canyon(), watcher(), Dummy(70, 30)
    until(d, w, p, "block")
    d.mind.reset()
    d.begin()
    ev = run(d, w, p, 0.5)
    assert d.state == "fly" and d.mind.plan == "sweep" and d.mind.stripe is None and "player_hit" not in kinds(ev)


def test_a_shelter_hides_you():
    w, d, p = canyon(), watcher(), Dummy(51.5, 30)
    ev = run(d, w, p, 40.0)
    assert "spotted" not in kinds(ev) and d.mind.exposure == 0.0


def test_a_glimpse_is_forgiven():
    w, d, p = canyon(), watcher(), Dummy(60, 5, 20.0)
    while d.mind.gaze[0] > 60 + 3:                               # she comes from the far end
        d.update(DT, w, p)
    p.y, p.z = 30.0, 0.0
    ev = run(d, w, p, 0.35)
    assert 0 < d.mind.exposure < 1
    p.x = 51.5
    ev += run(d, w, p, 3.0)
    assert "spotted" not in kinds(ev) and d.mind.exposure == 0.0


def test_she_lingers_where_she_saw_somebody():
    w, d, p = canyon(), watcher(), Dummy(104, 30)
    ev = []
    while "spotted" not in kinds(ev):
        ev += run(d, w, p, 0.5)
    p.x = 51.5                                                   # under the roof
    near = []
    run(d, w, p, 4.0, lambda t: near.append(math.dist(d.mind.gaze, (104, 30))))
    assert max(near[60:]) < 9.0                                  # still about


def test_a_sound_makes_her_look():
    w, d, p = canyon(), watcher(), Dummy(51.5, 30)
    run(d, w, p, 2.0)
    d.mind.call(51.5, 30.0)
    near = []
    ev = run(d, w, p, 12.0, lambda t: near.append(math.dist(d.mind.gaze, (51.5, 30.0))))
    assert min(near) < 1.0 and "spotted" not in kinds(ev)        # under the roof
    assert near[-1] > 5.0                                        # and on she goes
    d, p = watcher(), Dummy(60, 30)
    run(d, w, p, 1.0)
    d.mind.call(60.0, 30.0)
    assert "spotted" in kinds(run(d, w, p, 8.0))


# ------------------------------------------------------------------- the duel
def ring():
    """A crater with two towers in it."""
    w = World(80, 80)
    w.set_rect(0, 0, 80, 80, 21.0, M.ROCK, M.ROCK)
    for x in range(80):
        for y in range(80):
            if math.hypot(x + 0.5 - 40, y + 0.5 - 40) < 19:
                w.set_cell(x, y, 8.0, M.DARK_STONE, M.DARK_STONE)
    stones = []
    for x, y in ((40, 28), (40, 52)):
        w.set_rect(x - 1, y - 1, x + 2, y + 2, 14.0, M.STONE_BRICK, M.STONE_BRICK)
        stones.append(Stone(x + 0.5, y + 0.5, 1.5))
    return w, stones


def duellist(stones, x=40.0, y=20.0):
    d = Cindrath(x, y, 8.0, arena=(40.0, 40.0, 8.0, 19.0), seed=5)
    d.mind = Duel(stones)
    d.wake()
    return d


def test_she_aims_then_locks_then_charges():
    w, stones = ring()
    d, p = duellist(stones), Dummy(46, 40, 8.0)
    ev = run(d, w, p, 25.0)
    at = {}
    for e in ev:
        at.setdefault(e[1], e[0])
    assert at["aim"] < at["lock"] < at["charge"]
    assert at["charge"] - at["lock"] >= 0.35


def test_once_hurt_she_burns_the_crater_before_she_lands():
    for falls, burns in ((0, 0), (1, 1), (2, 1), (3, 2)):
        w, stones = ring()
        d, p = duellist(stones), Dummy(46, 40, 8.0)
        d.mind.falls, d.mind.spit = falls, 0
        seen = []
        ev = run(d, w, p, 40.0, lambda t: seen.append((d.mind.plan, d.mind.stripe)))
        ks = kinds(ev)
        first = ks[:ks.index("aim")]
        assert first.count("warn") == burns, falls
        assert ("scorch" in first) == (falls > 0)
        assert ("player_hit" in first) == (falls > 0)             # who stands still is burnt
        if falls:
            assert any(plan == "burn" and stripe is not None for plan, stripe in seen)


def test_her_fire_misses_who_leaves_the_stripe():
    w, stones = ring()
    d, p = duellist(stones), Dummy(46, 40, 8.0)
    d.mind.falls, d.mind.spit = 1, 0
    ev = []

    def aside(_t):
        if d.mind.plan == "burn" and d.mind.stripe is not None:
            x0, y0, x1, y1, half = d.mind.stripe
            n = math.hypot(x1 - x0, y1 - y0)
            along, side = beside(d.mind.stripe, p.x, p.y)
            if abs(side) < half + 0.6:
                k = 0.12 if side >= 0 else -0.12
                p.x, p.y = p.x - (y1 - y0) / n * k, p.y + (x1 - x0) / n * k
    while "aim" not in kinds(ev) and len(ev) < 400:
        ev += run(d, w, p, 0.5, aside)
    assert "scorch" in kinds(ev) and "player_hit" not in kinds(ev)


def test_the_charge_hits_who_stands_still_and_misses_who_steps_aside():
    w, stones = ring()
    d, p = duellist(stones), Dummy(46, 40, 8.0)
    d.mind.spit = 0                                              # only the charge
    ev = run(d, w, p, 25.0)
    assert "rammed" in kinds(ev) and p.hurt >= CHARGE_DAMAGE

    d, p = duellist(stones), Dummy(46, 40, 8.0)
    d.mind.spit = 0

    def dodge(_t):
        if d.mind.plan in ("lock", "charge") and d.mind.stripe is not None:
            x0, y0, x1, y1, half = d.mind.stripe
            n = math.hypot(x1 - x0, y1 - y0)
            off = ((p.y - y0) * (x1 - x0) - (p.x - x0) * (y1 - y0)) / n
            if abs(off) < half + 0.8:
                p.x -= (y1 - y0) / n * 6.0 * DT
                p.y += (x1 - x0) / n * 6.0 * DT
        elif math.hypot(p.x - 46, p.y - 40) > 0.3:
            p.x += (46 - p.x) * DT * 3
            p.y += (40 - p.y) * DT * 3
    ev = run(d, w, p, 25.0, dodge)
    assert "charge" in kinds(ev) and p.hurt == 0


def bait(d, p, stones):
    """Stand with a tower at one's back, step aside when she has locked."""
    def act(_t):
        plan = d.mind.plan
        if plan in ("lock", "charge") and d.mind.stripe is not None:
            x0, y0, x1, y1, half = d.mind.stripe
            n = math.hypot(x1 - x0, y1 - y0)
            off = ((p.y - y0) * (x1 - x0) - (p.x - x0) * (y1 - y0)) / n
            if abs(off) < half + 0.8:
                p.x -= (y1 - y0) / n * 6.0 * DT
                p.y += (x1 - x0) / n * 6.0 * DT
        elif plan in ("circle", "settle", "aim"):
            s = min(stones, key=lambda s: -math.hypot(s.x - d.x, s.y - d.y))
            n = math.hypot(d.x - s.x, d.y - s.y) or 1.0
            tx, ty = s.x + (d.x - s.x) / n * 3.6, s.y + (d.y - s.y) / n * 3.6
            k = math.hypot(tx - p.x, ty - p.y)
            if k > 0.2:
                p.x += (tx - p.x) / k * min(k, 6.5 * DT)
                p.y += (ty - p.y) / k * min(k, 6.5 * DT)
    return act


def test_a_tower_behind_you_brings_her_down():
    w, stones = ring()
    d, p = duellist(stones), Dummy(46, 40, 8.0)
    seen = []

    def act(t):
        bait(d, p, stones)(t)
        if d.mind.plan == "lock":
            seen.append(d.mind.baited)
    ev = run(d, w, p, 40.0, act)
    crash = [e for e in ev if e[1] == "crash_stone"]
    assert crash and crash[0][2] in stones
    assert any(seen)                                             # and the stripe says so beforehand
    assert "stunned" in kinds(ev)


def test_four_falls_and_she_cannot_rise():
    w, stones = ring()
    d, p = duellist(stones), Dummy(46, 40, 8.0)
    falls = [0]

    def act(t):
        bait(d, p, stones)(t)
        if d.state == "stunned":
            d.take_damage(100, "sword", "body")
        p.hurt = 0
    for i in range(int(240 / DT)):
        act(i * DT)
        for e in d.update(DT, w, p):
            falls[0] += e[0] == "stunned"
        if d.beaten:
            break
    assert d.beaten and falls[0] == 4
    assert d.hp == 0 and not d.hittable and not d.show_bar
    ev = run(d, w, p, 5.0)
    assert d.state == "stunned" and "takeoff" not in kinds(ev)   # she waits for the hero to decide


def test_steel_does_nothing_while_she_is_up():
    w, stones = ring()
    d, p = duellist(stones), Dummy(46, 40, 8.0)
    while d.mind.plan != "circle":
        d.update(DT, w, p)
    assert d.take_damage(50, "sword", "body") == 0.0
    d.force_stun(40, 40, w)
    assert d.take_damage(50, "sword", "head") == 100.0


def test_a_tower_top_is_no_refuge():
    w, stones = ring()
    d, p = duellist(stones), Dummy(40.5, 52.5, 14.0)
    ev = run(d, w, p, 30.0)
    assert "charge" not in kinds(ev)
    assert p.hurt > 20 or "fireball" in kinds(ev) and "dive" in kinds(ev)


def test_she_gets_faster_and_charges_twice():
    w, stones = ring()
    slow = Duel(stones)
    fast = Duel(stones)
    fast.falls = 2
    assert fast.timing("aim") < slow.timing("aim") and fast.timing("charge") > slow.timing("charge")
    d, p = duellist(stones), Dummy(46, 40, 8.0)
    d.mind.falls = 2
    ks = [k for k in kinds(run(d, w, p, 25.0)) if k in ("charge", "takeoff")]
    assert any(a == b == "charge" for a, b in zip(ks, ks[1:]))


@pytest.mark.parametrize("falls", [0, 1, 2])
def test_she_stays_in_the_crater(falls):
    w, stones = ring()
    d, p = duellist(stones, y=24.0), Dummy(46, 40, 8.0)
    for i in range(int(90 / DT)):
        a = i * DT * 0.5
        p.x, p.y = 40 + 9 * math.cos(a), 40 + 9 * math.sin(a)
        d.update(DT, w, p)
        d.mind.falls = falls
        if d.mind.plan not in ("burn", "back"):                  # for those she needs a run-up
            assert math.hypot(d.x - 40, d.y - 40) < 20.0
        assert d.z > 7.5


def test_death_sends_her_back_to_the_start_with_her_wounds():
    w, stones = ring()
    d, p = duellist(stones), Dummy(46, 40, 8.0)
    run(d, w, p, 10.0)
    d.hp = 350.0
    d.reset_to_perch()
    assert d.state == "dormant" and d.hp == 350.0
    d.wake()
    ev = run(d, w, p, 25.0)
    assert "charge" in kinds(ev)


def test_a_sharper_sword_makes_do_with_three_falls():
    w, stones = ring()
    d = duellist(stones)
    d.window = 270.0
    for n in range(1, 4):
        d.force_stun(40, 40, w)
        d.stun_damage = 0.0
        while d.take_damage(70, "sword", "head"):
            pass
        assert d.beaten == (n == 3)


def test_she_shakes_one_off_when_the_window_is_used_up():
    w, stones = ring()
    d, p = duellist(stones), Dummy(46, 40, 8.0)
    d.window = 270.0
    d.force_stun(40, 40, w)
    d.take_damage(200, "sword", "body")
    assert "shake_off" not in kinds(run(d, w, p, 0.5))
    d.take_damage(200, "sword", "body")
    assert "shake_off" in kinds(run(d, w, p, 0.5))


@pytest.mark.parametrize("falls", [0, 1, 2, 3])
def test_she_comes_down_through_the_air(falls):
    """After a burning run she is outside the crater: the way back leads over the rim, not through it."""
    w, stones = ring()
    d, p = duellist(stones, y=24.0), Dummy(46, 40, 8.0)
    d.mind.falls = falls
    inside, landings, plan = 0, 0, None
    for i in range(int(120 / DT)):
        a = i * DT * 0.4
        p.x, p.y = 40 + 8 * math.cos(a), 40 + 8 * math.sin(a)
        d.update(DT, w, p)
        d.mind.falls = falls
        if d.state == "stunned":
            d.stun_time = 0.1
        inside += 0 < d.x < w.w and 0 < d.y < w.h and d.z < w.height_at(d.x, d.y) - 0.5
        landings += d.mind.plan == "settle" and plan != "settle"
        plan = d.mind.plan
    assert landings >= 4
    assert inside * DT < 0.05 * landings


def test_one_new_thing_after_every_fall():
    """First she burns, then she charges twice, in the end both."""
    seen = []
    for falls in range(4):
        w, stones = ring()
        d, p = duellist(stones, y=24.0), Dummy(46, 40, 8.0)
        d.mind.falls, d.mind.spit = falls, 0
        ks = [k for k in kinds(run(d, w, p, 40.0)) if k in ("warn", "charge", "takeoff")][1:]
        ks = ks[:ks.index("takeoff")]
        seen.append((ks.count("warn"), ks.count("charge")))
    assert seen == [(0, 1), (1, 1), (1, 2), (2, 2)]


def test_way_out_of_a_stripe():
    from dragonspire.cindrath import way_out
    s = (10.0, 0.0, 10.0, 30.0, 2.0)
    assert way_out(s, 11.0, 5.0) == pytest.approx((1.0, 0.0))
    assert way_out(s, 9.5, 5.0) == pytest.approx((-1.0, 0.0))
    assert way_out(s, 14.0, 5.0) is None and way_out(s, 10.0, 40.0) is None
    w = World(40, 40)
    w.set_rect(12, 0, 15, 40, 6.0, M.TIMBER, M.ROOF_RED)         # a house on that side
    assert way_out(s, 11.0, 5.0, w, 0.0) == pytest.approx((-1.0, 0.0))


def test_before_the_last_fall_she_listens():
    w, stones = ring()
    for strike in (False, True):
        d, p = duellist(stones, y=24.0), Dummy(46, 40, 8.0)
        d.hp, d.mind.falls, d.mind.spit = 200.0, 3, 0
        d.mind.sound = (0.0, 40.0)
        ev = []
        while "listen" not in kinds(ev):
            ev += run(d, w, p, 0.2)
            assert len(ev) < 400
        assert "warn" not in kinds(ev) and "aim" not in kinds(ev)
        run(d, w, p, 1.5)
        assert d.hittable and abs(math.cos(d.yaw) + 1) < 0.1     # she looks towards the sound
        if strike:
            assert 0 < d.take_damage(70, "sword", "head") <= 60
        ks = kinds(run(d, w, p, 8.0))
        assert ("struck" in ks) == strike and ("heard" in ks) == (not strike)
        assert not d.beaten
        ks = kinds(run(d, w, p, 60.0))
        assert "listen" not in ks and "charge" in ks             # once is enough


def test_her_strength_is_marked_in_falls():
    w, stones = ring()
    d = duellist(stones)
    assert d.notches == pytest.approx((0.25, 0.5, 0.75))
    d.window = 270.0
    assert len(d.notches) == 2


def on_the_ground(falls=0):
    w, stones = ring()
    d, p = duellist(stones, y=24.0), Dummy(46, 40, 8.0)
    d.mind.falls = falls
    for _ in range(int(40 / DT)):
        d.update(DT, w, p)
        if d.mind.plan == "aim":
            return w, d, p
    raise AssertionError("she never landed")


def test_she_does_not_give_up_at_once_when_somebody_ducks():
    w, d, p = on_the_ground()
    z, p.z = p.z, 11.0                                           # a hop, a pillar, a moment
    run(d, w, p, 0.5)
    p.z = z
    assert d.mind.plan == "aim"
    assert "charge" in kinds(run(d, w, p, 4.0))


def test_who_hides_from_her_is_soon_looked_for_from_elsewhere():
    """Not another round of circling, spitting and burning: she lands somewhere else."""
    w, d, p = on_the_ground(falls=1)
    s = min(d.mind.stones, key=lambda s: abs(math.hypot(s.x - d.x, s.y - d.y) - 14.0))
    n = math.hypot(s.x - d.x, s.y - d.y)
    p.x, p.y = s.x + (s.x - d.x) / n * (s.r + 1.2), s.y + (s.y - d.y) / n * (s.r + 1.2)
    ks = kinds(run(d, w, p, 1.7))
    assert "takeoff" in ks
    ks = kinds(run(d, w, p, 6.0))
    assert "aim" in ks and "warn" not in ks and "fireball" not in ks


def test_the_way_out_does_not_lead_over_a_cliff():
    """On a roof one is sent the longer way round rather than over the edge."""
    w = World(60, 60)
    w.set_rect(10, 10, 31, 40, 7.0)
    stripe = (30.0, 5.0, 30.0, 45.0, 2.2)                      # along the eastern edge
    dx, _ = way_out(stripe, 30.3, 25.0, w, 7.0)
    assert dx < 0
    dx, _ = way_out(stripe, 30.3, 25.0, None, 7.0)
    assert dx > 0
