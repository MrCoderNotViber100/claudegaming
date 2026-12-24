"""Time trials: Master Wren's Rooftop Run."""

from __future__ import annotations

import math

import pygame

MEDALS = {"gold": 45.0, "silver": 65.0, "bronze": 90.0}
REWARD = {"gold": 50, "silver": 30, "bronze": 15}
RANK = {None: 0, "bronze": 1, "silver": 2, "gold": 3}
CP_RADIUS = 1.7

ROUTE = [
    (89.5, 62.0),    # top of the guild's crate stair
    (92.5, 68.5),    # up onto the east wall-walk
    (92.5, 84.0),    # along the wall
    (90.5, 89.0),    # drop to the cooper's roof
    (84.5, 89.0),    # west across the roofs
    (76.0, 89.0),    # leap up to the tall house
    (77.0, 81.5),    # north over the lane
    (77.0, 77.0),
    (76.0, 69.0),    # the tavern roof
    (84.5, 72.0),    # down through the wall-run lane
    (85.5, 64.5),    # finish in the guild yard
]


class RooftopRun:
    name = "Rooftop Run"
    countdown = 3.0
    time_limit = 150.0
    gold_time = MEDALS["gold"]

    def __init__(self, town, state):
        self.town = town
        self.state = state
        w = town.world
        self.checkpoints = [(x, y, float(w.height_at(x, y))) for x, y in ROUTE]
        fx, fy = self.checkpoints[0][0] - 85.5, self.checkpoints[0][1] - 66.5
        self.start_pos = (85.5, 66.5, 0.0, math.atan2(fy, fx))
        self.active = False
        self.t = 0.0
        self.next_index = 0
        self.result = None
        self.events: list = []

    @property
    def counting_down(self) -> bool:
        return self.active and self.t < 0.0

    def start(self, player=None) -> None:
        self.active = True
        self.t = -self.countdown
        self.next_index = 0
        self.result = None
        self.events.append(("start", None))
        self._last_beep = 4

    def cancel(self) -> None:
        if self.active:
            self.active = False
            self.result = {"time": None, "medal": None, "failed": True}
            self.events.append(("fail", None))

    def update(self, player, dt: float) -> None:
        if not self.active:
            return
        self.t += dt
        if self.t < 0.0:
            beep = int(math.ceil(-self.t))
            if beep != self._last_beep:
                self._last_beep = beep
                self.events.append(("beep", beep))
            return
        if self._last_beep != 0:
            self._last_beep = 0
            self.events.append(("go", None))
        if not getattr(player, "alive", True):
            self.cancel()
            return
        if self.t > self.time_limit:
            self.cancel()
            self.state.notices.append(("text", "Out of time! Talk to Master Wren to try again."))
            return
        x, y, z = self.checkpoints[self.next_index]
        if math.hypot(player.x - x, player.y - y) < CP_RADIUS and z - 1.2 <= player.z <= z + 4.0:
            self.next_index += 1
            if self.next_index >= len(self.checkpoints):
                self._finish()
            else:
                self.events.append(("checkpoint", self.next_index))

    def _finish(self) -> None:
        st = self.state
        t = self.t
        medal = next((m for m in ("gold", "silver", "bronze") if t <= MEDALS[m]), None)
        self.active = False
        self.result = {"time": t, "medal": medal}
        prev = st.stat("best_rooftop")
        if prev == 0 or t < prev:
            st.stats["best_rooftop"] = round(t, 2)
        old_rank = max((RANK[m] for m in ("gold", "silver", "bronze") if st.flag(f"trial_rooftop_{m}")),
                       default=0)
        st.set_flag("trial_rooftop_done")
        if medal:
            st.set_flag(f"trial_rooftop_{medal}")
            if RANK[medal] > old_rank:
                prev_reward = max((REWARD[m] for m in ("gold", "silver", "bronze")
                                   if RANK[m] <= old_rank and RANK[m] > 0), default=0)
                st.add_gold(REWARD[medal] - prev_reward)
        label = medal.upper() if medal else "Finished"
        st.notices.append(("text", f"Rooftop Run: {t:0.1f} s  -  {label}!"))
        if st.quest_stage("main") == 2:
            st.set_stage("main", 3)
        self.events.append(("finish", medal))

    def next_checkpoint(self):
        if not self.active:
            return None
        return self.checkpoints[self.next_index]

    # ------------------------------------------------------------------ HUD
    def draw_hud(self, surf) -> None:
        from .ui.theme import CREAM, GOLD, font, text
        W, H = surf.get_size()
        if self.t < 0:
            n = int(math.ceil(-self.t))
            text(surf, str(n), font(110, bold=True), GOLD, (W // 2, H // 2 - 60), anchor="center",
                 shadow=(0, 0, 0))
            text(surf, "Get ready...", font(26, bold=True), CREAM, (W // 2, H // 2 + 10), anchor="center",
                 shadow=(0, 0, 0))
            return
        if self.t < 0.8:
            text(surf, "GO!", font(110, bold=True), GOLD, (W // 2, H // 2 - 60), anchor="center", shadow=(0, 0, 0))
        m, s = divmod(self.t, 60.0)
        col = GOLD if self.t <= MEDALS["gold"] else ((210, 210, 220) if self.t <= MEDALS["silver"]
                                                     else ((205, 140, 80) if self.t <= MEDALS["bronze"]
                                                           else (220, 120, 110)))
        bg = pygame.Surface((300, 82), pygame.SRCALPHA)
        bg.fill((16, 12, 10, 160))
        surf.blit(bg, (W // 2 - 150, 78))
        text(surf, f"{int(m)}:{s:04.1f}", font(34, bold=True), col, (W // 2, 81), anchor="midtop", shadow=(0, 0, 0))
        text(surf, f"Checkpoint {self.next_index + 1}/{len(self.checkpoints)}   -   gold {MEDALS['gold']:.0f}s",
             font(15, bold=True), CREAM, (W // 2, 116), anchor="midtop", shadow=(0, 0, 0))
        text(surf, "[R] start again    [X] give up", font(15), (220, 206, 180), (W // 2, 137), anchor="midtop", shadow=(0, 0, 0))
