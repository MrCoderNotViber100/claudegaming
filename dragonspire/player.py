"""First-person parkour controller.

The player is a vertical cylinder (radius ``PLAYER_RADIUS``) whose feet are at
``z``.  Horizontal movement is resolved per axis against the heightmap (cells taller
than the feet plus an allowance block movement); vertical movement lands on the
highest cell under the cylinder.  On top of that sit the parkour moves:

* sprint / crouch / slide (crouch while sprinting) / slide-jump
* auto step-up, speed vault and ledge mantle (up to ``MANTLE_REACH`` above the feet)
* wall kick-up (jump into a wall while airborne, once per airtime)
* wall-run along side walls and wall-jump away from them
* roll (crouch just before a hard landing) to avoid fall damage
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from .config import (BODY_HEIGHT, COYOTE_TIME, CROUCH_EYE, CROUCH_SPEED, EYE_HEIGHT, FALL_DAMAGE_PER_MS,
                     GRAVITY, JUMP_BUFFER, JUMP_VELOCITY, MANTLE_REACH, MANTLE_TIME, WALL_JUMP_VELOCITY,
                     PLANE_LEN, PLAYER_RADIUS, ROLL_WINDOW, SAFE_FALL_SPEED, SPRINT_DRAIN,
                     SPRINT_JUMP_COST, SPRINT_SPEED,
                     STAMINA_MAX, STEP_HEIGHT, SWIM_SPEED, VAULT_TIME, WALK_SPEED,
                     WALLRUN_MIN_SPEED, WALLRUN_TIME)
from .materials import M
from .renderer import Camera


@dataclass
class InputState:
    forward: float = 0.0      # -1 .. 1
    strafe: float = 0.0       # -1 (left) .. 1 (right)
    jump: bool = False        # pressed this frame
    jump_held: bool = False
    sprint: bool = False
    crouch: bool = False      # pressed this frame
    crouch_held: bool = False
    use: bool = False         # E, or the button that swings the sword, is down
    look_dx: float = 0.0      # yaw change (radians)
    look_dy: float = 0.0      # pitch change (radians, positive = look up)


def _clamp(v, a, b):
    return a if v < a else b if v > b else v


class Player:
    def __init__(self, x: float, y: float, z: float = 0.0, yaw: float = 0.0):
        self.radius = PLAYER_RADIUS
        self.max_health = 100.0
        self.base_plane = PLANE_LEN       # field of view (settings)
        self.bob_scale = 1.0              # head bob amount (settings)
        self.respawn(x, y, z, yaw)
        self.pace = 1.0                      # below 1 with something heavy in one's arms
        self.stats = {"jumps": 0, "wallruns": 0, "mantles": 0, "vaults": 0,
                      "rolls": 0, "distance": 0.0, "deaths": 0, "walljumps": 0}
        self.god = False
        self.spared = False              # in a conversation, say: nothing can happen

    # ---------------------------------------------------------------- state
    def respawn(self, x, y, z, yaw=None) -> None:
        self.x, self.y, self.z = float(x), float(y), float(z)
        self.vx = self.vy = self.vz = 0.0
        if yaw is not None:
            self.yaw = float(yaw)
        self.pitch = 0.0
        self.health = self.max_health
        self.stamina = STAMINA_MAX
        self.exhausted = False
        self.on_ground = False
        self.state = "air"
        self.coyote = 0.0
        self.jump_buffer = 0.0
        self.roll_buffer = 0.0
        self.stamina_delay = 0.0
        self.kick_used = False
        self.wall_cooldown = 0.0
        self.last_wall = None
        self.wallrun_time = 0.0
        self.wall_normal = (0.0, 0.0)
        self.wall_side = 0
        self.slide_time = 0.0
        self.mantle = None
        self.contact = None
        self.eye = EYE_HEIGHT
        self.eye_offset = 0.0
        self.bob_phase = 0.0
        self.bob_amount = 0.0
        self.cam_roll = 0.0
        self.roll_anim = 0.0
        self.fov_kick = 0.0
        self.step_dist = 0.0
        self.burn_timer = 0.0
        self.invuln = 0.0
        self.hurt_flash = 0.0
        self.swimming = False

    @property
    def speed(self) -> float:
        return math.hypot(self.vx, self.vy)

    @property
    def alive(self) -> bool:
        return self.state != "dead"

    def damage(self, amount: float) -> list:
        if self.god or self.spared or self.invuln > 0 or self.state == "dead" or amount <= 0:
            return []
        self.health -= amount
        self.hurt_flash = min(1.0, self.hurt_flash + 0.35 + amount / 60)
        if self.health <= 0:
            self.health = 0.0
            self.state = "dead"
            self.stats["deaths"] += 1
            return ["hurt", "death"]
        return ["hurt"]

    def heal(self, amount: float) -> None:
        self.health = min(self.max_health, self.health + amount)

    def camera(self) -> Camera:
        bob = math.sin(self.bob_phase) * 0.045 * self.bob_amount * self.bob_scale
        z = self.z + self.eye + self.eye_offset + bob
        return Camera(self.x, self.y, z, self.yaw, self.pitch,
                      self.base_plane * (1.0 + self.fov_kick), self.cam_roll)

    # --------------------------------------------------------------- update
    def update(self, dt: float, inp: InputState, world) -> list:
        ev: list = []
        if self.state == "dead":
            return ev
        dt = min(dt, 0.05)
        self.yaw = (self.yaw + inp.look_dx) % (2 * math.pi)
        self.pitch = _clamp(self.pitch + inp.look_dy, -1.35, 1.35)
        if inp.jump:
            self.jump_buffer = JUMP_BUFFER
        if inp.crouch:
            self.roll_buffer = ROLL_WINDOW
        spd = math.sqrt(self.vx ** 2 + self.vy ** 2 + self.vz ** 2)
        n = max(1, int(math.ceil(spd * dt / 0.1)))
        sdt = dt / n
        for i in range(n):
            self._step(sdt, inp, world, ev, i == 0)
            if self.state == "dead":
                break
        self._camera_fx(dt, inp)
        return ev

    def _step(self, dt, inp, world, ev, first):
        self.jump_buffer = max(0.0, self.jump_buffer - dt)
        self.roll_buffer = max(0.0, self.roll_buffer - dt)
        self.coyote = max(0.0, self.coyote - dt)
        self.wall_cooldown = max(0.0, self.wall_cooldown - dt)
        self.invuln = max(0.0, self.invuln - dt)
        if self.state == "mantle":
            self._mantle_step(dt, ev)
            return

        fx, fy = math.cos(self.yaw), math.sin(self.yaw)
        rx, ry = -fy, fx
        wx = fx * inp.forward + rx * inp.strafe
        wy = fy * inp.forward + ry * inp.strafe
        wl = math.hypot(wx, wy)
        if wl > 1.0:
            wx, wy = wx / wl, wy / wl

        liquid = world.liquid_at(self.x, self.y)
        floor_here = world.max_height_in_circle(self.x, self.y, self.radius, self.z)
        in_liquid = liquid is not None and self.z <= world.height_at(self.x, self.y) + 0.05 \
            and self.z <= floor_here + 0.05
        self.swimming = in_liquid and liquid == M.WATER
        crouched = inp.crouch_held and self.on_ground
        can_sprint = (inp.sprint and inp.forward > 0.3 and self.stamina > 0.5
                      and not self.exhausted and not self.swimming)
        if self.swimming:
            target = SWIM_SPEED
        elif crouched and self.state != "slide":
            target = CROUCH_SPEED
        elif can_sprint:
            target = SPRINT_SPEED
        else:
            target = WALK_SPEED * self.pace
        hs = math.hypot(self.vx, self.vy)

        # ---- stamina
        draining = False
        if self.state == "wallrun":
            self.stamina -= 15.0 * dt
            draining = True
        elif can_sprint and hs > WALK_SPEED * 0.8:
            # leaping along costs as much as running: no free ride between footfalls
            self.stamina -= SPRINT_DRAIN * dt
            draining = True
        if draining:
            self.stamina_delay = 0.5
        elif self.on_ground:             # you only catch your breath with your feet down
            self.stamina_delay -= dt
            if self.stamina_delay <= 0:
                self.stamina += 28.0 * dt
        self.stamina = _clamp(self.stamina, 0.0, STAMINA_MAX)
        if self.stamina <= 0.5:              # the same threshold that stops the sprint
            self.exhausted = True
        elif self.exhausted and self.stamina >= 25.0:
            self.exhausted = False

        if self.on_ground:
            if self.state == "slide":
                self.slide_time -= dt
                k = max(0.0, 1.0 - 1.1 * dt)
                self.vx *= k
                self.vy *= k
                if self.slide_time <= 0 or hs < 2.6 or not inp.crouch_held:
                    self.state = "ground"
            else:
                accel = (14.0 if self.swimming else 48.0) * dt
                dvx, dvy = wx * target - self.vx, wy * target - self.vy
                dl = math.hypot(dvx, dvy)
                if dl > accel:
                    dvx, dvy = dvx * accel / dl, dvy * accel / dl
                self.vx += dvx
                self.vy += dvy
                self.state = "swim" if self.swimming else "ground"
                if inp.crouch and first and hs > 5.0 and not self.swimming:
                    self.state = "slide"
                    self.slide_time = 0.95
                    boost = min(hs * 1.18, 9.6) / hs
                    self.vx *= boost
                    self.vy *= boost
                    ev.append("slide")
            if self.jump_buffer > 0:
                self._jump(ev)
            # footsteps / lava
            if self.on_ground and hs > 0.6:
                self.step_dist += hs * dt
                self.stats["distance"] += hs * dt
                if self.step_dist > (2.0 if hs > WALK_SPEED + 0.5 else 1.55):
                    self.step_dist = 0.0
                    ev.append("swim" if self.swimming else "step")
            if in_liquid and liquid == M.LAVA and self.on_ground:
                ev += self.damage(32.0 * dt)
                self.burn_timer -= dt
                if self.burn_timer <= 0:
                    self.burn_timer = 0.45
                    ev.append("burn")
        else:
            if self.state != "wallrun":
                ac = 10.0 * dt
                dvx, dvy = wx * target - self.vx, wy * target - self.vy
                dl = math.hypot(dvx, dvy)
                if dl > ac:
                    dvx, dvy = dvx * ac / dl, dvy * ac / dl
                nvx, nvy = self.vx + dvx, self.vy + dvy
                ns = math.hypot(nvx, nvy)
                cap = max(hs, target)
                if ns > cap > 0:
                    nvx, nvy = nvx * cap / ns, nvy * cap / ns
                self.vx, self.vy = nvx, nvy
                if self.jump_buffer > 0 and self.coyote > 0:
                    self._jump(ev)

        self.contact = None
        self._move_horizontal(dt, world)
        if self.on_ground and self.contact is not None and self.state == "ground":
            self._ground_vault(inp, world, ev, can_sprint)
            if self.state == "mantle":
                return
        if not self.on_ground:
            self._wall_interactions(dt, inp, world, ev)
            if self.state == "mantle":
                return
        self._move_vertical(dt, inp, world, ev)

    # ---------------------------------------------------------- movement
    def _blocked(self, world, x, y, limit) -> bool:
        return world.max_height_in_circle(x, y, self.radius, self.z) > limit

    def _move_horizontal(self, dt, world) -> None:
        allowance = STEP_HEIGHT if self.on_ground else 0.12
        limit = self.z + allowance
        if self._blocked(world, self.x, self.y, limit):
            # stuck inside geometry (e.g. a gate closed on us): move freely to escape
            self.x += self.vx * dt
            self.y += self.vy * dt
            return
        for axis in (0, 1):
            v = self.vx if axis == 0 else self.vy
            if v == 0.0:
                continue
            nx = self.x + v * dt if axis == 0 else self.x
            ny = self.y + v * dt if axis == 1 else self.y
            if not self._blocked(world, nx, ny, limit):
                self.x, self.y = nx, ny
                continue
            lo, hi = 0.0, 1.0
            for _ in range(7):
                mid = (lo + hi) / 2
                tx = self.x + v * dt * mid if axis == 0 else self.x
                ty = self.y + v * dt * mid if axis == 1 else self.y
                if self._blocked(world, tx, ty, limit):
                    hi = mid
                else:
                    lo = mid
            if axis == 0:
                self.x += v * dt * lo
                self.vx = 0.0
                self.contact = (-1.0 if v > 0 else 1.0, 0.0)
            else:
                self.y += v * dt * lo
                self.vy = 0.0
                self.contact = (0.0, -1.0 if v > 0 else 1.0)

    def _move_vertical(self, dt, inp, world, ev) -> None:
        floor = world.max_height_in_circle(self.x, self.y, self.radius, self.z, headroom=0.05)
        if self.on_ground:
            if floor > self.z:
                self.eye_offset -= floor - self.z
                self.z = floor
            elif floor < self.z:
                if self.z - floor <= STEP_HEIGHT and self.vz <= 0:
                    self.eye_offset += self.z - floor
                    self.z = floor
                else:
                    self.on_ground = False
                    if self.state not in ("slide",):
                        self.state = "air"
                    else:
                        self.state = "air"
                    self.coyote = COYOTE_TIME
                    self.vz = 0.0
            return
        # gravity, with the exact parabola for this stretch of time: jumps must not depend on the frame rate
        before = self.vz
        if self.state == "wallrun":
            self.vz = max(before - GRAVITY * 0.28 * dt, min(before, -2.2))
        else:
            self.vz = max(before - GRAVITY * dt, -42.0)
        rise = (before + self.vz) / 2 * dt
        if rise > 0:
            # bump your head on ceilings and lintels
            limit = world.ceiling_in_circle(self.x, self.y, self.radius, self.z) - BODY_HEIGHT
            if self.z + rise > limit:
                self.z = max(self.z, limit)
                self.vz = rise = 0.0
        self.z += rise
        if self.z <= floor:
            self._land(floor, world, ev)

    def _jump(self, ev) -> None:
        self.vz = 4.95 if self.swimming else JUMP_VELOCITY
        if self.speed > WALK_SPEED + 0.5:
            self.stamina = max(0.0, self.stamina - SPRINT_JUMP_COST)
            self.stamina_delay = 0.5
        if self.state == "slide":
            hs = self.speed
            if hs > 0:
                k = min(hs * 1.08, 10.5) / hs
                self.vx *= k
                self.vy *= k
        self.on_ground = False
        self.state = "air"
        self.coyote = 0.0
        self.jump_buffer = 0.0
        self.kick_used = False
        self.stats["jumps"] += 1
        ev.append("jump")

    def _land(self, floor, world, ev) -> None:
        impact = -self.vz
        self.z = floor
        self.vz = 0.0
        self.on_ground = True
        self.kick_used = False
        self.state = "ground"
        if impact > SAFE_FALL_SPEED:
            if self.roll_buffer > 0:
                self.roll_anim = 0.55
                self.roll_buffer = 0.0
                self.stats["rolls"] += 1
                ev.append("roll")
                if impact > 26.0:
                    ev += self.damage((impact - 26.0) * FALL_DAMAGE_PER_MS)
            else:
                ev.append("land_hard")
                self.vx *= 0.3
                self.vy *= 0.3
                self.eye_offset -= 0.5
                ev += self.damage((impact - SAFE_FALL_SPEED) * FALL_DAMAGE_PER_MS)
        elif impact > 2.5:
            ev.append("land")
            self.eye_offset -= min(0.28, impact * 0.022)
        if world.liquid_at(self.x, self.y) == M.WATER and impact > 2.0:
            ev.append("splash")

    # ---------------------------------------------------------- parkour
    def _ledge_target(self, world, nx, ny):
        """Where a mantle onto the wall with outward normal (nx, ny) would end."""
        r = self.radius
        hl = world.surface_at(self.x - nx * (r + 0.1), self.y - ny * (r + 0.1), self.z + 0.5)
        if hl <= self.z + 0.05:
            return None
        tx = self.x - nx * (2 * r + 0.15)
        ty = self.y - ny * (2 * r + 0.15)
        tz = world.max_height_in_circle(tx, ty, r, hl)
        if tz > hl + STEP_HEIGHT:            # a wall on top; rough stone is no matter
            return None
        if tz + BODY_HEIGHT > world.ceiling_in_circle(self.x, self.y, r, self.z) + 0.02:
            return None                  # there is a ceiling in the way
        return tx, ty, tz

    def _start_mantle(self, tx, ty, tz, ev, kind) -> None:
        dur = VAULT_TIME if kind == "vault" else MANTLE_TIME
        self.mantle = {"t": 0.0, "dur": dur, "x0": self.x, "y0": self.y, "z0": self.z,
                       "x1": tx, "y1": ty, "z1": tz, "speed": self.speed, "kind": kind}
        self.state = "mantle"
        self.vx = self.vy = self.vz = 0.0
        self.on_ground = False
        self.stamina = max(0.0, self.stamina - (3.0 if kind == "vault" else 7.0))
        self.stamina_delay = 0.4
        self.stats["vaults" if kind == "vault" else "mantles"] += 1
        ev.append(kind)

    def _mantle_step(self, dt, ev) -> None:
        m = self.mantle
        m["t"] += dt
        k = min(1.0, m["t"] / m["dur"])
        kz = min(1.0, k / 0.7)
        kz = 1.0 - (1.0 - kz) ** 2
        kh = max(0.0, (k - 0.45) / 0.55)
        self.z = m["z0"] + (m["z1"] - m["z0"]) * kz
        self.x = m["x0"] + (m["x1"] - m["x0"]) * kh
        self.y = m["y0"] + (m["y1"] - m["y0"]) * kh
        if k >= 1.0:
            self.z = m["z1"]
            self.state = "ground"
            self.on_ground = True
            self.kick_used = False
            fx, fy = math.cos(self.yaw), math.sin(self.yaw)
            keep = m["speed"] * (0.9 if m["kind"] == "vault" else 0.5)
            sp = max(2.0, keep)
            self.vx, self.vy = fx * sp, fy * sp
            self.mantle = None

    def _ground_vault(self, inp, world, ev, can_sprint) -> None:
        nx, ny = self.contact
        fx, fy = math.cos(self.yaw), math.sin(self.yaw)
        if inp.forward <= 0.3 or -(fx * nx + fy * ny) < 0.5:
            return
        target = self._ledge_target(world, nx, ny)
        if not target:
            return
        rise = target[2] - self.z
        if STEP_HEIGHT < rise <= 1.2 and (can_sprint or self.jump_buffer > 0):
            self.jump_buffer = 0.0
            self._start_mantle(*target, ev, "vault")

    def _wall_interactions(self, dt, inp, world, ev) -> None:
        if self.state == "wallrun":
            self._wallrun_step(dt, inp, world, ev)
            return
        fx, fy = math.cos(self.yaw), math.sin(self.yaw)
        if self.contact is not None and inp.forward > 0.3:
            nx, ny = self.contact
            if -(fx * nx + fy * ny) > 0.45:
                target = self._ledge_target(world, nx, ny)
                if target:
                    rise = target[2] - self.z
                    if 0.0 < rise <= MANTLE_REACH:
                        self._start_mantle(*target, ev, "vault" if rise < 1.0 else "mantle")
                        return
                if self.jump_buffer > 0 and not self.kick_used and self.stamina >= 8:
                    self.vz = max(self.vz, WALL_JUMP_VELOCITY)
                    self.kick_used = True
                    self.jump_buffer = 0.0
                    self.stamina -= 12.0
                    self.stamina_delay = 0.5
                    ev.append("wallkick")
                    return
        hs = self.speed
        if (inp.sprint and inp.forward > 0.3 and self.stamina > 5 and not self.exhausted
                and hs >= WALLRUN_MIN_SPEED and self.vz < 5.5):
            r = self.radius
            for side in (-1, 1):
                dx, dy = -fy * side, fx * side           # side=+1 -> right, -1 -> left
                hwall = world.max_height_in_circle(self.x + dx * (r + 0.25),
                                                   self.y + dy * (r + 0.25), 0.05, self.z)
                if hwall <= self.z + 1.0:
                    continue
                n = (-dx, -dy)
                if self.wall_cooldown > 0 and self.last_wall == n:
                    continue
                tx, ty = -n[1], n[0]
                vt = self.vx * tx + self.vy * ty
                if abs(vt) < WALLRUN_MIN_SPEED * 0.8:
                    continue
                self.state = "wallrun"
                self.wallrun_time = WALLRUN_TIME
                self.wall_normal = n
                self.wall_side = side
                self.vz = max(self.vz, 1.6)
                self.stats["wallruns"] += 1
                ev.append("wallrun")
                return

    def _wallrun_step(self, dt, inp, world, ev) -> None:
        nx, ny = self.wall_normal
        self.wallrun_time -= dt
        tx, ty = -ny, nx
        vt = self.vx * tx + self.vy * ty
        fx, fy = math.cos(self.yaw), math.sin(self.yaw)
        if abs(vt) < 0.1:
            vt = (fx * tx + fy * ty) * WALLRUN_MIN_SPEED
        sgn = 1.0 if vt >= 0 else -1.0
        sp = max(abs(vt), WALLRUN_MIN_SPEED)
        if self.jump_buffer > 0:
            self.vx = tx * sp * sgn * 0.85 + nx * 5.5
            self.vy = ty * sp * sgn * 0.85 + ny * 5.5
            self.vz = WALL_JUMP_VELOCITY
            self.state = "air"
            self.jump_buffer = 0.0
            self.wall_cooldown = 0.45
            self.last_wall = (nx, ny)
            self.kick_used = False
            self.stats["walljumps"] += 1
            ev.append("walljump")
            return
        self.vx = tx * sp * sgn - nx * 0.4
        self.vy = ty * sp * sgn - ny * 0.4
        self.step_dist += sp * dt
        if self.step_dist > 1.1:
            self.step_dist = 0.0
            ev.append("wallstep")
        r = self.radius
        hwall = world.max_height_in_circle(self.x - nx * (r + 0.25), self.y - ny * (r + 0.25), 0.05, self.z)
        if (self.wallrun_time <= 0 or hwall < self.z + 0.6 or inp.forward <= 0.3
                or not inp.sprint or self.stamina <= 0):
            self.state = "air"
            self.wall_cooldown = 0.3
            self.last_wall = (nx, ny)

    # ---------------------------------------------------------- camera fx
    def _camera_fx(self, dt, inp) -> None:
        if self.state == "slide" or (inp.crouch_held and self.on_ground):
            target_eye = CROUCH_EYE
        elif self.swimming:
            target_eye = 0.85
        else:
            target_eye = EYE_HEIGHT
        roll_target = 0.0
        if self.roll_anim > 0:
            self.roll_anim = max(0.0, self.roll_anim - dt)
            target_eye = 0.55
            roll_target = 0.25 * math.sin(self.roll_anim / 0.55 * math.pi)
        self.eye += (target_eye - self.eye) * min(1.0, dt * 12.0)
        self.eye_offset *= max(0.0, 1.0 - dt * 10.0)
        hs = self.speed
        if self.on_ground and self.state == "ground" and hs > 0.5:
            self.bob_phase += hs * dt * 2.3
            self.bob_amount += (min(1.0, hs / SPRINT_SPEED) - self.bob_amount) * min(1.0, dt * 6)
        else:
            self.bob_amount *= max(0.0, 1.0 - dt * 6)
        if self.state == "wallrun":
            roll_target = -self.wall_side * 0.17
        self.cam_roll += (roll_target - self.cam_roll) * min(1.0, dt * 9.0)
        kick = _clamp((hs - WALK_SPEED) / (SPRINT_SPEED + 2.5 - WALK_SPEED), 0.0, 1.0) * 0.14
        self.fov_kick += (kick - self.fov_kick) * min(1.0, dt * 5.0)
        self.hurt_flash = max(0.0, self.hurt_flash - dt * 1.6)
