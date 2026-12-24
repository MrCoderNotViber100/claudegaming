import math

import pytest

from dragonspire.combat import BOLT_DAMAGE, Ballista, Projectile, sword_strike, update_projectiles
from dragonspire.dragon import GROUND_MAX, Dragon
from dragonspire.player import Player
from dragonspire.world import World

ARENA = (40.0, 40.0, 0.0, 14.0)          # centre x, centre y, floor height, radius
DT = 1 / 30


def flat_world():
    return World(80, 80)


def god_player(x=40.0, y=54.0):
    p = Player(x, y, 0.0)
    p.god = True
    return p


def flying_dragon(world, player):
    d = Dragon(40.0, 22.0, 0.0, arena=ARENA, seed=3)
    d.wake()
    for _ in range(400):
        d.update(DT, world, player)
        if d.state == "fly":
            break
    assert d.state == "fly"
    return d


def aim(b, d):
    cx, cy, cz = d.center()
    dist = math.hypot(cx - b.x, cy - b.y)
    return math.atan2(cy - b.y, cx - b.x), math.atan2(cz - b.z, dist)


def shoot_down(w, p, d, b):
    """Fire the ballista at the flying dragon until a bolt connects."""
    shots = []
    for _ in range(600):
        b.update(DT)
        if b.ready and not shots:
            shots.append(b.fire(*aim(b, d), target=d))
        events = update_projectiles(shots, DT, w, p, d)
        d.update(DT, w, p)
        if any(e[0] == "bolt_hit" for e in events):
            return
    raise AssertionError("the ballista never hit")


def test_ballista_hit_grounds_the_flying_dragon():
    w = flat_world()
    p = god_player()
    d = flying_dragon(w, p)
    b = Ballista(40.0, 54.0, 0.0)
    hp0 = d.hp
    shoot_down(w, p, d, b)
    assert d.hp == hp0 - 80
    for _ in range(200):
        d.update(DT, w, p)
        if d.state == "stunned":
            break
    assert d.state == "stunned"
    assert d.z == pytest.approx(w.height_at(d.x, d.y), abs=0.05)
    assert math.hypot(d.x - ARENA[0], d.y - ARENA[1]) < ARENA[3]


def test_fireball_hits_the_player():
    w = flat_world()
    p = Player(40.0, 40.0, 0.0)
    shots = [Projectile("fireball", 30.0, 40.0, 1.0, 17.0, 0.0, 0.0, damage=20.0, radius=0.4)]
    for _ in range(60):
        update_projectiles(shots, DT, w, p, None)
    assert p.health < p.max_health
    assert not shots


def test_fireball_explodes_on_walls():
    w = flat_world()
    w.set_rect(35, 30, 36, 50, 5.0)
    p = Player(40.0, 40.0, 0.0)
    shots = [Projectile("fireball", 30.0, 40.0, 1.0, 17.0, 0.0, 0.0, damage=20.0, radius=0.4)]
    events = []
    for _ in range(60):
        events += update_projectiles(shots, DT, w, p, None)
    assert p.health == p.max_health
    assert any(e[0] == "explode" and e[1] < 35.5 for e in events)


def test_fire_breath_is_blocked_by_walls():
    w = flat_world()
    p = Player(40.0, 40.0, 0.0)
    d = Dragon(40.0, 32.0, 0.0, arena=ARENA)
    d.yaw = math.pi / 2                      # facing south, toward the player
    assert d.breath_hits(w, p)
    w.set_rect(37, 36, 44, 37, 6.0)          # a wall between them
    assert not d.breath_hits(w, p)


def test_fire_breath_needs_the_player_in_front():
    w = flat_world()
    p = Player(40.0, 40.0, 0.0)
    d = Dragon(40.0, 32.0, 0.0, arena=ARENA)
    d.yaw = -math.pi / 2                     # facing away
    assert not d.breath_hits(w, p)


def test_sword_damage_doubles_on_the_head_while_stunned():
    d = Dragon(40.0, 32.0, 0.0, arena=ARENA)
    d.state = "stunned"
    assert d.take_damage(50, "sword", "head") == 100
    assert d.take_damage(50, "sword", "body") == 50
    d.state = "dormant"
    assert d.take_damage(50, "sword", "head") == 0


def test_dragon_enrages_below_35_percent():
    w = flat_world()
    p = god_player()
    d = flying_dragon(w, p)
    d.take_damage(660, "bolt")
    events = d.update(DT, w, p)
    assert d.enraged
    assert ("enrage",) in events


def test_dragon_can_be_killed_by_ballista_and_sword():
    w = flat_world()
    p = god_player()
    d = flying_dragon(w, p)
    b = Ballista(40.0, 54.0, 0.0)
    for _ in range(20):
        if d.state in ("dying", "dead"):
            break
        if d.airborne:
            p.respawn(40.0, 54.0, 0.0, 0.0)
            shoot_down(w, p, d, b)
        for _ in range(300):
            if d.state == "stunned":
                break
            d.update(DT, w, p)
        # run to the head and hack at it while it is down
        t = 0.0
        while d.state == "stunned":
            hx, hy, _ = d.head_pos()
            fx, fy = math.cos(d.yaw), math.sin(d.yaw)
            p.respawn(hx + fx * 1.4, hy + fy * 1.4, 0.0, d.yaw + math.pi)
            if t <= 0:
                before = d.hp
                hit, part, dealt = sword_strike(p, d, 50.0)
                assert hit and part == "head" and dealt == min(100.0, before)
                t = 0.45
            t -= DT
            d.update(DT, w, p)
        for _ in range(600):                 # let it recover and take off again
            if d.airborne or d.state in ("dying", "dead"):
                break
            d.update(DT, w, p)
    assert d.state in ("dying", "dead")
    for _ in range(400):
        d.update(DT, w, p)
    assert d.state == "dead" and d.hp == 0


def test_dead_dragon_takes_no_more_damage_and_reports_death_once():
    w = flat_world()
    p = god_player()
    d = flying_dragon(w, p)
    d.take_damage(5000, "bolt")
    deaths = 0
    for _ in range(600):
        deaths += sum(1 for e in d.update(DT, w, p) if e[0] == "dead")
    assert deaths == 1 and d.state == "dead"
    assert d.take_damage(80, "bolt") == 0


def test_grounded_dragon_cannot_bite_a_player_high_on_a_tower():
    w = flat_world()
    w.set_rect(36, 24, 39, 27, 6.0)                  # a 6 m tower right in front of the dragon
    p = Player(37.5, 25.5, 6.0)
    d = Dragon(37.5, 31.0, 0.0, arena=ARENA)
    d.force_stun(37.5, 31.0, w)
    d.yaw = -math.pi / 2                              # facing north, at the tower
    d.stun_time = 0.0
    hp = p.health
    for _ in range(300):
        d.update(DT, w, p)
    assert p.health == hp


def test_heavy_blows_shake_off_the_stun():
    """A stun window is worth a limited amount of damage, then the dragon throws the player off."""
    w = flat_world()
    p = god_player(40.0, 36.0)
    d = Dragon(40.0, 32.0, 0.0, arena=ARENA)
    d.force_stun(40.0, 32.0, w)
    assert d.take_damage(50, "sword", "head") == 100
    assert d.take_damage(50, "sword", "head") == 100
    events = d.update(DT, w, p)
    assert d.state == "ground"
    assert any(e[0] == "shake_off" for e in events)
    assert math.hypot(p.vx, p.vy) > 3.0               # flung away from the dragon
    assert d.take_damage(50, "sword", "head") < 50    # no longer doubled


def test_on_its_feet_its_scales_turn_the_blade():
    """Hacking away at it wins nothing: each time it has to be shot down again."""
    w = flat_world()
    p = god_player(40.0, 36.0)
    d = Dragon(40.0, 32.0, 0.0, arena=ARENA)
    d.force_stun(40.0, 32.0, w)
    d.stun_time = 0.0
    d.update(DT, w, p)
    assert d.state == "ground"
    body, head = d.take_damage(50, "sword", "body"), d.take_damage(50, "sword", "head")
    assert body == 12.5 and head == 25.0
    before, t = d.hp, 0.0
    while d.state == "ground" and t < 8.0:
        d.take_damage(50, "sword", "body")
        d.update(DT, w, p)
        t += DT
    assert before - d.hp <= GROUND_MAX and t < 4.0               # it has had enough, and takes to the air
    assert d.state == "takeoff"
    d.force_stun(40.0, 32.0, w)
    d.stun_time = 0.0
    d.update(DT, w, p)
    assert d.take_damage(50, "sword", "body") == 12.5            # and the next time it is as before


def test_it_takes_four_falls():
    w, p = flat_world(), god_player()
    d = flying_dragon(w, p)
    falls = 0
    while d.state not in ("dying", "dead"):
        falls += 1
        d.state = "fly"
        d.take_damage(BOLT_DAMAGE, "bolt")
        if d.state == "dying":
            break
        d.force_stun(40.0, 32.0, w)
        while d.state == "stunned":
            d.take_damage(50, "sword", "head")
            d.update(DT, w, p)
        while d.state in ("ground", "takeoff"):
            d.take_damage(50, "sword", "body")
            d.update(DT, w, p)
        assert falls < 8
    assert falls == 4


def test_bolts_glance_off_a_dragon_on_the_ground():
    d = Dragon(40.0, 32.0, 0.0, arena=ARENA)
    d.state = "ground"
    assert d.take_damage(80, "bolt") == 20
    assert d.state == "ground"                        # only a dragon in the air is knocked down
    d.state = "stunned"
    assert d.take_damage(80, "bolt") == 20


def test_grounded_dragon_spits_fire_at_a_player_out_of_reach_on_a_tower():
    w = flat_world()
    w.set_rect(36, 24, 39, 27, 6.0)
    p = god_player(37.5, 25.5)
    p.z = 6.0
    d = Dragon(37.5, 31.0, 0.0, arena=ARENA)
    d.force_stun(37.5, 31.0, w)
    d.stun_time = 0.0
    shots = []
    for _ in range(30 * 8):
        shots += [e[1] for e in d.update(DT, w, p) if e[0] == "fireball"]
        if shots:
            break
    assert shots and shots[0].kind == "fireball"


def test_grounded_dragon_bites_a_player_standing_before_its_jaws():
    w = flat_world()
    d = Dragon(40.0, 40.0, 0.0, arena=ARENA)
    d.force_stun(40.0, 40.0, w)
    d.stun_time = 0.0
    p = god_player(40.0, 45.0)
    d.yaw = math.pi / 2
    d.breath_cd = 99.0
    hits = [e for _ in range(120) for e in d.update(DT, w, p) if e[0] == "bite"]
    assert hits and hits[0][1]


def test_a_wounded_sleeping_dragon_does_not_fly_into_a_rage():
    """Loading a save with a badly hurt dragon must not announce the rage across the whole valley."""
    w = World(80, 80)
    d = Dragon(40.0, 32.0, 0.0, arena=ARENA)
    d.hp = 200.0
    p = Player(5.0, 5.0, 0.0)
    assert not any(e[0] == "enrage" for _ in range(10) for e in d.update(1 / 30, w, p)) and not d.enraged
    d.wake()
    assert any(e[0] == "enrage" for e in d.update(1 / 30, w, p))
