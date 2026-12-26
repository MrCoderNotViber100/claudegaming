"""Full-screen and overlay screens: title, pause, settings, controls, quest log, map,
inventory, shop, death and victory."""

from __future__ import annotations

import math

import pygame

from ..config import FRAME_LIMITS
from ..items import ITEMS, SHOPS, item_name, usable
from .. import save as savefile
from ..quests import QUEST_ORDER, QUESTS, objective
from . import Scene
from .icons import coin_icon, item_icon
from .hud import callers
from .theme import ALARM, CREAM, GOLD, GOLD_DARK, INK, INK_SOFT, draw_panel, font, text, wrap
from .widgets import Menu, MenuItem


def _dim(surf, alpha=150):
    ov = pygame.Surface(surf.get_size(), pygame.SRCALPHA)
    ov.fill((10, 8, 6, alpha))
    surf.blit(ov, (0, 0))


def _title(surf, s, y, size=64, color=GOLD):
    W = surf.get_width()
    f = font(size, bold=True)
    for dx, dy in ((3, 3), (-1, -1)):
        img = f.render(s, True, (20, 12, 6))
        surf.blit(img, img.get_rect(center=(W // 2 + dx, y + dy)))
    img = f.render(s, True, color)
    surf.blit(img, img.get_rect(center=(W // 2, y)))


class MenuScene(Scene):
    """A dimmed overlay with a heading and a vertical menu."""
    heading = ""
    pause_world = True
    dim = 160

    def __init__(self, game, items, width=380, y=None):
        super().__init__(game)
        W, H = game.screen.get_size()
        self.menu = Menu(items, (W // 2, y or H // 2 + 30), width=width)
        self.menu.sound = game.sfx

    def back(self) -> None:
        self.close()

    def on_event(self, e) -> None:
        if e.type == pygame.KEYDOWN and e.key == pygame.K_ESCAPE:
            self.game.sfx("click")
            self.back()
            return
        self.menu.handle(e)

    def draw(self, surf) -> None:
        if self.game.top_scene() is not self:
            return                                               # what lies on top dims the world itself
        _dim(surf, self.dim)
        self.menu.layout()
        if self.heading:
            top = self.menu.rects[0].y if self.menu.rects else 200
            _title(surf, self.heading, top - 70, 50)
        self.menu.draw(surf)


class StartOverScene(MenuScene):
    """Is one sure?  What was saved is written over by the next save."""
    heading = "Start over?"
    pause_world = False
    freeze_player = True
    show_hud = False
    dim = 190

    def __init__(self, game, begin):
        super().__init__(game, [MenuItem("Keep it", self.back), MenuItem("Start over", begin)], width=320)

    def draw(self, surf) -> None:
        super().draw(surf)
        text(surf, "The journey you have saved will be lost.", font(22), CREAM, (surf.get_width() // 2, self.menu.rects[0].y - 26),
             anchor="center", shadow=(0, 0, 0))


def begin_anew(game, saved: bool, begin) -> None:
    """Begin from the beginning; ask first if that costs somebody their journey."""
    if saved:
        game.push_scene(StartOverScene(game, begin))
    else:
        begin()


# ---------------------------------------------------------------- title screen
class TitleScene(Scene):
    pause_world = False
    freeze_player = True
    show_hud = False

    def __init__(self, game, has_save: bool):
        super().__init__(game)
        W, H = game.screen.get_size()
        self.t = 0.0
        self.menu = Menu([
            MenuItem("New Game", self.new_game),
            MenuItem("Continue", self.continue_game, enabled=has_save),
            MenuItem("Dragon's Vengeance", lambda: game.push_scene(VengeanceScene(game))),
            MenuItem("Settings", lambda: game.push_scene(SettingsScene(game))),
            MenuItem("Controls", lambda: game.push_scene(ControlsScene(game))),
            MenuItem("Quit", game.quit),
        ], (W // 2, int(H * 0.64)), width=320, item_h=44)
        self.menu.sound = game.sfx
        if has_save:
            self.menu.index = 1

    def new_game(self) -> None:
        begin_anew(self.game, savefile.has_save(), self.game.begin_play)

    def continue_game(self) -> None:
        self.game.begin_play(load=True)

    def on_event(self, e) -> None:
        if e.type == pygame.KEYDOWN and e.key == pygame.K_ESCAPE:
            return
        self.menu.handle(e)

    def update(self, dt: float) -> None:
        self.t += dt

    def camera(self):
        from ..renderer import Camera
        a = self.t * 0.05 + 2.2
        cx, cy = 64.0, 72.0
        r = 24.0
        x, y = cx + math.cos(a) * r, cy + math.sin(a) * r
        yaw = math.atan2(cy - y, cx - x)
        return Camera(x, y, 15.5, yaw, -0.36)

    def draw(self, surf) -> None:
        W, H = surf.get_size()
        grad = pygame.Surface((W, H), pygame.SRCALPHA)
        for y in range(0, H, 4):
            a = int(150 * max(0.0, (y / H - 0.35) / 0.65) ** 1.2)
            pygame.draw.rect(grad, (12, 8, 6, a), (0, y, W, 4))
        surf.blit(grad, (0, 0))
        if self.game.top_scene() is not self:
            return
        _title(surf, "DRAGONSPIRE", int(H * 0.2), 96)
        _title(surf, "Rooftops of Eldmoor", int(H * 0.2) + 70, 34, CREAM)
        self.menu.draw(surf)
        text(surf, "A medieval parkour tale  -  WASD move, Space jump, Shift sprint, E talk", font(16),
             (220, 206, 180), (W // 2, H - 18), anchor="midbottom", shadow=(0, 0, 0))


# ------------------------------------------------------------ the second tale
ENDING_NAMES = {"mercy": "Mercy", "vengeance": "Vengeance"}


class VengeanceScene(MenuScene):
    """Dragon's Vengeance: what it is about, and the way in."""
    heading = "Dragon's Vengeance"
    pause_world = False
    freeze_player = True
    show_hud = False
    dim = 190

    TEASER = ("A year after the fall of the Ash-Wing, Eldmoor lights its fires and dances.",
              "On the mountain somebody has been counting the days.")

    def __init__(self, game):
        super().__init__(game, [
            MenuItem("Continue", lambda: game.begin_vengeance(load=True), enabled=savefile.has_save(savefile.VENGEANCE)),
            MenuItem("Begin the Tale", lambda: begin_anew(game, savefile.has_save(savefile.VENGEANCE), game.begin_vengeance)),
            MenuItem("Back", self.back),
        ], width=320, y=int(game.screen.get_height() * 0.66))
        self.seen = savefile.endings_seen()
        self.told = savefile.first_story_told()

    def draw(self, surf) -> None:
        if self.game.top_scene() is not self:
            return
        W, H = surf.get_size()
        _dim(surf, self.dim)
        _title(surf, self.heading, int(H * 0.2), 72)
        for i, line in enumerate(self.TEASER):
            text(surf, line, font(23), CREAM, (W // 2, int(H * 0.33) + 32 * i), anchor="center", shadow=(0, 0, 0))
        if not self.told:
            text(surf, "It takes place after the first story, and gives its ending away.", font(18), (220, 206, 180),
                 (W // 2, int(H * 0.33) + 70), anchor="center", shadow=(0, 0, 0))
        self.menu.layout()
        self.menu.draw(surf)
        ends = "     ".join(ENDING_NAMES[e] if e in self.seen else "- - -" for e in savefile.ENDINGS)
        text(surf, f"Endings:  {ends}", font(19), (220, 206, 180), (W // 2, H - 60), anchor="center", shadow=(0, 0, 0))


class TaleOverScene(Scene):
    """What became of everybody, line by line."""
    pause_world = False
    freeze_player = True
    show_hud = False

    def __init__(self, game, ending: str):
        super().__init__(game)
        from ..vengeance_story import EPILOGUE
        self.t = 0.0
        self.ending = ending
        self.lines = EPILOGUE[ending]
        self.seen = savefile.endings_seen()
        self.stats = dict(game.player.stats)

    def done(self) -> None:
        self.close()
        self.game.add_toast("Three days later", GOLD, 5.0)

    def on_event(self, e) -> None:
        if self.t > 2.0 and e.type in (pygame.KEYDOWN, pygame.MOUSEBUTTONDOWN):
            if self.t < 1.5 * len(self.lines) + 1.0:
                self.t = 1.5 * len(self.lines) + 1.0              # show the rest first
            else:
                self.done()

    def update(self, dt: float) -> None:
        self.t += dt

    def draw(self, surf) -> None:
        W, H = surf.get_size()
        ov = pygame.Surface((W, H), pygame.SRCALPHA)
        ov.fill((8, 6, 8, int(min(1.0, self.t / 1.5) * 216)))
        surf.blit(ov, (0, 0))
        _title(surf, "DRAGON'S VENGEANCE", 104, 64)
        text(surf, ENDING_NAMES[self.ending], font(32, bold=True), CREAM, (W // 2, 160), anchor="center", shadow=(0, 0, 0))
        y = 226
        for i, line in enumerate(self.lines):
            a = min(1.0, max(0.0, (self.t - 0.8 - 1.5 * i) / 0.9))
            if a > 0 and line:
                img = font(25).render(line, True, CREAM)
                img.set_alpha(int(255 * a))
                surf.blit(img, img.get_rect(midtop=(W // 2, y)))
            y += 38 if line else 16
        if self.t > 1.5 * len(self.lines) + 1.0:
            y = max(y + 14, H - 170)
            for line in record_lines(self.stats):
                text(surf, line, font(18), (200, 188, 164), (W // 2, y), anchor="midtop", shadow=(0, 0, 0))
                y += 23
            left = [ENDING_NAMES[e] for e in savefile.ENDINGS if e not in self.seen]
            text(surf, "There is another way this could have ended." if left else "You have seen both ways this can end.",
                 font(20), GOLD, (W // 2, y + 10), anchor="midtop", shadow=(0, 0, 0))
            text(surf, "Press any key to walk through Eldmoor", font(18), (200, 190, 170), (W // 2, H - 24), anchor="midbottom",
                 shadow=(0, 0, 0))


# ---------------------------------------------------------------- pause
class PauseScene(MenuScene):
    heading = "Paused"

    def __init__(self, game):
        g = game
        super().__init__(game, [
            MenuItem("Resume", self.back),
            MenuItem("Quest Log", lambda: g.push_scene(QuestLogScene(g))),
            MenuItem("Map", lambda: g.push_scene(MapScene(g))),
            MenuItem("Inventory", lambda: g.push_scene(InventoryScene(g))),
            MenuItem("Settings", lambda: g.push_scene(SettingsScene(g))),
            MenuItem("Controls", lambda: g.push_scene(ControlsScene(g))),
            MenuItem("Save Game", self.save),
            MenuItem("Quit to Title", self.quit_to_title),
        ], width=340, y=game.screen.get_height() // 2 + 40)
        self.saved_msg = 0.0

    def save(self) -> None:
        ok = self.game.save()
        self.game.add_toast("Game saved." if ok else "Could not save the game!", GOLD if ok else ALARM)
        self.saved_msg = 2.0

    def quit_to_title(self) -> None:
        self.game.save()
        self.game.boot()

    def update(self, dt):
        self.saved_msg = max(0.0, self.saved_msg - dt)

    def draw(self, surf) -> None:
        super().draw(surf)
        if self.saved_msg > 0:
            text(surf, "Game saved", font(22, bold=True), GOLD, (surf.get_width() // 2, surf.get_height() - 40),
                 anchor="center", shadow=(0, 0, 0))


# ---------------------------------------------------------------- settings
class SettingsScene(MenuScene):
    heading = "Settings"

    def __init__(self, game):
        s = game.settings

        def setter(name):
            def f(v):
                setattr(s, name, v)
                s.clamp()
                game.apply_settings()
            return f

        def getter(name):
            return lambda: getattr(s, name)

        items = [
            MenuItem("Mouse sensitivity", kind="slider", get=getter("sensitivity"), set=setter("sensitivity"),
                     lo=0.2, hi=3.0, step=0.1, fmt=lambda v: f"{v:.1f}x"),
            MenuItem("Invert mouse Y", kind="toggle", get=getter("invert_y"), set=setter("invert_y")),
            MenuItem("Field of view", kind="slider", get=getter("fov"), set=setter("fov"), lo=60, hi=100,
                     step=1, fmt=lambda v: f"{int(v)} deg"),
            MenuItem("Graphics quality", kind="choice", get=getter("quality"), set=setter("quality"),
                     choices=["low", "medium", "high", "ultra"]),
            MenuItem("Frame rate limit", kind="choice", get=getter("frame_limit"), set=setter("frame_limit"),
                     choices=list(FRAME_LIMITS)),
            MenuItem("Master volume", kind="slider", get=getter("master_volume"), set=setter("master_volume"),
                     lo=0, hi=1, step=0.05, fmt=lambda v: f"{int(round(v * 100))}%"),
            MenuItem("Music volume", kind="slider", get=getter("music_volume"), set=setter("music_volume"),
                     lo=0, hi=1, step=0.05, fmt=lambda v: f"{int(round(v * 100))}%"),
            MenuItem("Effects volume", kind="slider", get=getter("sfx_volume"), set=setter("sfx_volume"),
                     lo=0, hi=1, step=0.05, fmt=lambda v: f"{int(round(v * 100))}%"),
            MenuItem("Head bob", kind="toggle", get=getter("head_bob"), set=setter("head_bob")),
            MenuItem("Minimap", kind="toggle", get=getter("show_minimap"), set=setter("show_minimap")),
            MenuItem("Hints", kind="toggle", get=getter("hints"), set=setter("hints")),
            MenuItem("Show FPS", kind="toggle", get=getter("show_fps"), set=setter("show_fps")),
            MenuItem("Back", self.back),
        ]
        super().__init__(game, items, width=560, y=game.screen.get_height() // 2 + 30)
        self.menu.item_h = 38
        self.menu.gap = 5

    def back(self) -> None:
        self.game.settings.save()
        self.close()


# ---------------------------------------------------------------- controls
CONTROLS = [
    ("W A S D", "Move"), ("Mouse", "Look"), ("Space", "Jump / wall-jump / climb"),
    ("Shift", "Sprint (uses stamina)"), ("Ctrl / C", "Crouch, slide while sprinting, roll on landing"),
    ("E", "Talk, use, fire a ballista, fill and empty a bucket"), ("Left click / F", "Swing sword"),
    ("Q", "Drink a restorative"), ("R / X", "In a race: start again / give up"),
    ("J", "Quest log"), ("M", "Map"), ("I / Tab", "Inventory"), ("Esc", "Pause menu"),
    ("F3", "Show FPS"), ("F11", "Fullscreen"),
]
TIPS = [
    "Jump at a ledge to grab it and pull yourself up.",
    "Sprint alongside a wall and jump to wall-run; jump again to leap off.",
    "Jump at a wall and press jump again to kick off it for extra height.",
    "Crouch just before a hard landing to roll and take no damage.",
    "Low walls and crates are vaulted automatically while sprinting.",
]


class ControlsScene(Scene):
    def on_event(self, e) -> None:
        if e.type in (pygame.KEYDOWN, pygame.MOUSEBUTTONDOWN):
            if getattr(e, "key", None) in (pygame.K_ESCAPE, pygame.K_RETURN, pygame.K_SPACE) \
                    or e.type == pygame.MOUSEBUTTONDOWN:
                self.game.sfx("click")
                self.close()

    def draw(self, surf) -> None:
        W, H = surf.get_size()
        _dim(surf, 170)
        self.box = box = pygame.Rect(W // 2 - 590, H // 2 - 270, 1180, 540)
        draw_panel(surf, box)
        text(surf, "Controls", font(40, bold=True), (110, 30, 24), (box.centerx, box.y + 18), anchor="midtop")
        top, mid = box.y + 86, box.x + 690
        y = top
        for k, v in CONTROLS:
            text(surf, k, font(20, bold=True), INK, (box.x + 176, y), anchor="topright")
            text(surf, v, font(20), INK, (box.x + 196, y))
            y += 28
        pygame.draw.line(surf, GOLD_DARK, (mid, top), (mid, box.bottom - 56), 2)
        text(surf, "Freerunning", font(24, bold=True), (110, 30, 24), (mid + 30, top - 4))
        y = top + 34
        for t in TIPS:
            for line in wrap(t, font(19), box.right - mid - 66):
                text(surf, line, font(19), INK_SOFT, (mid + 30, y))
                y += 25
            y += 12
        text(surf, "Press Esc to return", font(18), INK_SOFT, (box.centerx, box.bottom - 16), anchor="midbottom")


# ---------------------------------------------------------------- quest log
class QuestLogScene(Scene):
    def __init__(self, game):
        super().__init__(game)
        st = game.state
        self.quests = [q for q in QUEST_ORDER if st.quest_stage(q) > 0]
        self.sel = 0
        self.rows = []

    def on_event(self, e) -> None:
        if e.type == pygame.KEYDOWN:
            if e.key in (pygame.K_ESCAPE, pygame.K_j, pygame.K_TAB):
                self.game.sfx("click")
                self.close()
            elif e.key in (pygame.K_UP, pygame.K_w) and self.quests:
                self.sel = (self.sel - 1) % len(self.quests)
                self.game.sfx("tick")
            elif e.key in (pygame.K_DOWN, pygame.K_s) and self.quests:
                self.sel = (self.sel + 1) % len(self.quests)
                self.game.sfx("tick")
        elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            for i, r in enumerate(self.rows):
                if r.collidepoint(e.pos):
                    self.sel = i
                    self.game.sfx("tick")

    def draw(self, surf) -> None:
        W, H = surf.get_size()
        _dim(surf, 150)
        box = pygame.Rect(W // 2 - 480, 60, 960, H - 120)
        draw_panel(surf, box)
        text(surf, "Quest Log", font(40, bold=True), (110, 30, 24), (box.centerx, box.y + 18), anchor="midtop")
        st = self.game.state
        left = pygame.Rect(box.x + 30, box.y + 80, 330, box.h - 120)
        self.rows = []
        y = left.y
        if not self.quests:
            text(surf, "No quests yet. Talk to the townsfolk!", font(20), INK_SOFT, (left.x, y))
        for i, qid in enumerate(self.quests):
            q = QUESTS[qid]
            done = st.quest_stage(qid) >= q["final"]
            r = pygame.Rect(left.x, y, left.w, 40)
            if i == self.sel:
                hl = pygame.Surface(r.size, pygame.SRCALPHA)
                hl.fill((140, 90, 40, 70))
                surf.blit(hl, r.topleft)
            mark = "v " if done else ("* " if qid in ("main", "vengeance") else "- ")
            text(surf, mark + q["title"], font(22, bold=True), INK_SOFT if done else INK, (r.x + 10, r.y + 8))
            self.rows.append(r)
            y += 44
        pygame.draw.line(surf, GOLD_DARK, (left.right + 15, left.y), (left.right + 15, left.bottom), 2)
        if self.quests:
            qid = self.quests[self.sel]
            q = QUESTS[qid]
            stage = st.quest_stage(qid)
            rx = left.right + 40
            tw = box.right - rx - 30
            text(surf, q["title"], font(30, bold=True), (110, 30, 24), (rx, left.y))
            y = left.y + 50
            status = "Completed" if stage >= q["final"] else "Current objective:"
            text(surf, status, font(20, bold=True), INK_SOFT, (rx, y))
            y += 30
            if stage < q["final"]:
                for line in wrap(objective(st, qid), font(24), tw):
                    text(surf, line, font(24), INK, (rx, y))
                    y += 30
            y += 20
            text(surf, "Progress", font(20, bold=True), INK_SOFT, (rx, y))
            y += 30
            for s in range(1, min(stage, q["final"]) + 1):
                line = objective(st, qid, s)
                done_s = s < stage or stage >= q["final"]
                text(surf, ("v  " if done_s else ">  ") + line, font(19), INK_SOFT if done_s else INK, (rx, y))
                y += 26
        text(surf, "J / Esc to close   -   Up/Down to select", font(17), INK_SOFT,
             (box.centerx, box.bottom - 14), anchor="midbottom")


# ---------------------------------------------------------------- map
MAP_LABELS = [
    ("Keep", "keep_door", -5.5), ("Chapel", "chapel_door", -9), ("Market", "market_square", 0),
    ("Tavern", "tavern", 0), ("Forge", "forge", 0), ("Guild Yard", "guild_yard", 0),
    ("South Gate", "south_gate", 2.5), ("North Gate", "north_gate", -2.5), ("Windmill", "windmill", 4),
    ("Watchtower", "watchtower", 5), ("Dragonspire", "arena_center", 0), ("Stone Circle", "stone_circle", 4),
    ("Pond", "pond", 4), ("Fountain Court", "fountain_court", 4), ("Library", "library", -4), ("Inn", "inn", 7),
    ("East Gate", "east_gate", -5.5), ("West Gate", "west_gate", -5.5), ("Lower Eldmoor", "village_green", -5),
    ("The Plough", "alehouse", 5), ("Tithe Barn", "tithe_barn", -8), ("Ashen Pass", "pass_gate", -11),
    ("Westfield Farm", "west_farm", -11), ("Eastfield Farm", "east_farm", 5), ("Orchard", "orchard", 0),
]


def _slip(size) -> pygame.Surface:
    """A strip of parchment to write a name on."""
    out = pygame.Surface(size, pygame.SRCALPHA)
    pygame.draw.rect(out, (238, 224, 190, 205), out.get_rect(), border_radius=4)
    return out


class MapScene(Scene):
    def on_event(self, e) -> None:
        if e.type == pygame.KEYDOWN and e.key in (pygame.K_ESCAPE, pygame.K_m):
            self.game.sfx("click")
            self.close()
        elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 3:
            self.close()

    def map_box(self, surf) -> pygame.Rect:
        """Where the map goes: as large as fits beside the legend, in the world's proportions."""
        W, H = surf.get_size()
        world = self.game.world
        k = min((W - 370) / world.w, min(H - 90, 620) / world.h)
        w, h = round(world.w * k), round(world.h * k)
        return pygame.Rect(38, (H - h) // 2, w, h)

    def label_spots(self, surf) -> list:
        """[(label, rect)]: each beside its place, moved just far enough not to cover another, or lie under a mark."""
        g, box, fnt = self.game, self.map_box(surf), font(16, bold=True)
        k = box.w / g.world.w
        steps = sorted(((dx, dy) for dx in range(-60, 61, 6) for dy in range(-36, 37, 3)),
                       key=lambda s: math.hypot(*s))
        marks = [pygame.Rect(box.x + int(x * k) - 9, box.y + int(y * k) - 10, 19, 21)
                 for x, y in [m[:2] for m in g.compass_markers()] + [(g.player.x, g.player.y)]]
        spots: list = []
        for label, poi, dy in MAP_LABELS:
            if poi not in g.town.poi:
                continue
            x, y = g.town.poi[poi][:2]
            home = pygame.Rect((0, 0), fnt.size(label))
            home.center = int(box.x + x * k), int(box.y + (y + dy) * k)
            home.clamp_ip(box)
            taken = marks + [r for _, r in spots]
            free = (r for r in (home.move(s) for s in steps) if box.contains(r) and r.collidelist(taken) < 0)
            spots.append((label, next(free, home)))
        return spots

    def draw(self, surf) -> None:
        W, H = surf.get_size()
        g = self.game
        _dim(surf, 170)
        box = self.map_box(surf)
        draw_panel(surf, box.inflate(36, 36))
        img = pygame.transform.scale(g.map_surface(), box.size)
        surf.blit(img, box.topleft)
        pygame.draw.rect(surf, (60, 40, 20), box, 3)
        k = box.w / g.world.w

        def P(x, y):
            return int(box.x + x * k), int(box.y + y * k)

        hover = None
        waiting = callers(g)
        mpos = pygame.mouse.get_pos()
        for npc in g.npcs:
            if npc.title in ("Guard",):
                continue
            c = P(npc.x, npc.y)
            pygame.draw.circle(surf, (30, 20, 10), c, 5)
            pygame.draw.circle(surf, GOLD if npc in waiting else (110, 180, 240), c, 4)
            if math.hypot(c[0] - mpos[0], c[1] - mpos[1]) < 8:
                hover = npc
        for label, r in self.label_spots(surf):
            surf.blit(_slip(r.inflate(6, -2).size), r.inflate(6, -2))
            text(surf, label, font(16, bold=True), (52, 26, 12), r.topleft)
        for mx, my, color, label in g.compass_markers():
            c = P(mx, my)
            pts = [(c[0], c[1] - 10), (c[0] + 8, c[1]), (c[0], c[1] + 10), (c[0] - 8, c[1])]
            pygame.draw.polygon(surf, color, pts)
            pygame.draw.polygon(surf, (30, 20, 10), pts, 2)
        p = g.player
        c = P(p.x, p.y)
        fx, fy = math.cos(p.yaw), math.sin(p.yaw)
        rx, ry = -fy, fx
        pts = [(c[0] + fx * 13, c[1] + fy * 13), (c[0] - fx * 8 + rx * 8, c[1] - fy * 8 + ry * 8),
               (c[0] - fx * 4, c[1] - fy * 4), (c[0] - fx * 8 - rx * 8, c[1] - fy * 8 - ry * 8)]
        pygame.draw.polygon(surf, (200, 30, 30), pts)
        pygame.draw.polygon(surf, (255, 240, 220), pts, 2)
        if hover is not None:
            text(surf, f"{hover.name} - {hover.title}", font(18, bold=True), CREAM,
                 (mpos[0] + 12, mpos[1] - 10), shadow=(0, 0, 0))
        # legend
        lx = box.right + 50
        lb = pygame.Rect(lx, box.y, W - lx - 40, box.h)
        draw_panel(surf, lb)
        text(surf, "Eldmoor", font(32, bold=True), (110, 30, 24), (lb.centerx, lb.y + 16), anchor="midtop")
        y = lb.y + 70
        for sym, desc, col in (("arrow", "You", (200, 30, 30)), ("dot", "Townsfolk", (110, 180, 240)),
                               ("dot", "They have work for you", GOLD),
                               ("diamond", "Objective", GOLD)):
            if sym == "arrow":
                pygame.draw.polygon(surf, col, [(lb.x + 30, y + 2), (lb.x + 40, y + 18), (lb.x + 20, y + 18)])
            elif sym == "dot":
                pygame.draw.circle(surf, col, (lb.x + 30, y + 10), 6)
            else:
                pygame.draw.polygon(surf, col, [(lb.x + 30, y), (lb.x + 38, y + 10), (lb.x + 30, y + 20),
                                                (lb.x + 22, y + 10)])
            text(surf, desc, font(20), INK, (lb.x + 56, y))
            y += 32
        y += 14
        st = g.state
        from ..quests import active_quests
        for qid in active_quests(st)[:4]:
            text(surf, QUESTS[qid]["title"], font(19, bold=True), (110, 30, 24), (lb.x + 20, y))
            y += 24
            for line in wrap(objective(st, qid), font(17), lb.w - 40):
                text(surf, line, font(17), INK, (lb.x + 28, y))
                y += 21
            y += 8
        text(surf, "M / Esc to close", font(16), INK_SOFT, (lb.centerx, lb.bottom - 12), anchor="midbottom")


# ---------------------------------------------------------------- inventory
class InventoryScene(Scene):
    COLS = 5

    def __init__(self, game):
        super().__init__(game)
        self.sel = 0
        self.cells = []
        self.use_rect = None
        self.msg = ""

    def items(self):
        st = self.game.state
        order = list(ITEMS.keys())
        return [i for i in order if st.count(i) > 0] + [i for i in st.items if i not in ITEMS]

    def use(self) -> None:
        items = self.items()
        if not items:
            return
        from ..inventory import use_item
        item = items[min(self.sel, len(items) - 1)]
        msg = use_item(self.game, item)
        self.msg = msg or "You can't use that."
        self.sel = min(self.sel, max(0, len(self.items()) - 1))

    def on_event(self, e) -> None:
        n = len(self.items())
        if e.type == pygame.KEYDOWN:
            if e.key in (pygame.K_ESCAPE, pygame.K_i, pygame.K_TAB):
                self.game.sfx("click")
                self.close()
            elif e.key in (pygame.K_RIGHT, pygame.K_d) and n:
                self.sel = (self.sel + 1) % n
            elif e.key in (pygame.K_LEFT, pygame.K_a) and n:
                self.sel = (self.sel - 1) % n
            elif e.key in (pygame.K_DOWN, pygame.K_s) and n:
                self.sel = min(n - 1, self.sel + self.COLS)
            elif e.key in (pygame.K_UP, pygame.K_w) and n:
                self.sel = max(0, self.sel - self.COLS)
            elif e.key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_e):
                self.use()
        elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            for i, r in enumerate(self.cells):
                if r.collidepoint(e.pos):
                    self.sel = i
                    self.game.sfx("tick")
            if self.use_rect and self.use_rect.collidepoint(e.pos):
                self.use()

    def draw(self, surf) -> None:
        W, H = surf.get_size()
        _dim(surf, 150)
        box = pygame.Rect(W // 2 - 470, 70, 940, H - 140)
        draw_panel(surf, box)
        g = self.game
        st = g.state
        text(surf, "Pack", font(40, bold=True), (110, 30, 24), (box.centerx, box.y + 16), anchor="midtop")
        surf.blit(coin_icon(26), (box.x + 34, box.y + 30))
        text(surf, f"{st.gold} gold", font(24, bold=True), (120, 80, 20), (box.x + 68, box.y + 43),
             anchor="midleft")
        items = self.items()
        self.cells = []
        gx, gy = box.x + 34, box.y + 90
        cell = 92
        for i, item in enumerate(items):
            r = pygame.Rect(gx + (i % self.COLS) * (cell + 10), gy + (i // self.COLS) * (cell + 10), cell, cell)
            pygame.draw.rect(surf, (90, 62, 36) if i == self.sel else (180, 156, 116), r, border_radius=6)
            pygame.draw.rect(surf, GOLD if i == self.sel else (110, 80, 50), r, 3, border_radius=6)
            ic = item_icon(item, 56)
            surf.blit(ic, ic.get_rect(center=(r.centerx, r.centery - 6)))
            n = st.count(item)
            if n > 1:
                text(surf, f"x{n}", font(18, bold=True), CREAM, (r.right - 8, r.bottom - 6), anchor="bottomright",
                     shadow=(0, 0, 0))
            self.cells.append(r)
        if not items:
            text(surf, "Your pack is empty.", font(22), INK_SOFT, (gx, gy))
        # details
        dx = gx + self.COLS * (cell + 10) + 20
        dw = box.right - dx - 30
        self.use_rect = None
        if items:
            item = items[min(self.sel, len(items) - 1)]
            d = ITEMS.get(item, {})
            text(surf, item_name(item), font(30, bold=True), (110, 30, 24), (dx, gy))
            y = gy + 44
            for line in wrap(d.get("desc", ""), font(21), dw):
                text(surf, line, font(21), INK, (dx, y))
                y += 27
            if usable(item):
                self.use_rect = pygame.Rect(dx, y + 16, 160, 44)
                pygame.draw.rect(surf, (70, 46, 26), self.use_rect, border_radius=6)
                pygame.draw.rect(surf, GOLD, self.use_rect, 2, border_radius=6)
                text(surf, "Use  [Enter]", font(20, bold=True), CREAM, self.use_rect.center, anchor="center")
        if self.msg:
            text(surf, self.msg, font(20, bold=True), (120, 60, 20), (dx, box.bottom - 150))
        # stats
        ps = g.player.stats
        y = box.bottom - 110
        text(surf, "Freerunner's record", font(20, bold=True), (110, 30, 24), (box.x + 34, y))
        stats = (f"Distance run: {ps['distance'] / 1000:.2f} km     Jumps: {ps['jumps']}     "
                 f"Wall-runs: {ps['wallruns']}     Climbs: {ps['mantles']}     Vaults: {ps['vaults']}     "
                 f"Rolls: {ps['rolls']}     Falls: {ps['deaths']}")
        y += 30
        for line in wrap(stats, font(18), box.w - 70):
            text(surf, line, font(18), INK, (box.x + 34, y))
            y += 22
        text(surf, "I / Esc to close", font(16), INK_SOFT, (box.centerx, box.bottom - 12), anchor="midbottom")


# ---------------------------------------------------------------- shop
class ShopScene(Scene):
    def __init__(self, game, shop_id: str):
        super().__init__(game)
        self.shop_id = shop_id
        self.goods = SHOPS.get(shop_id, [])
        self.sel = 0
        self.rows = []
        self.msg = "Take your time, friend."

    def buy(self, item: str) -> bool:
        st = self.game.state
        price = ITEMS[item]["price"]
        if st.gold < price:
            self.msg = "You can't afford that, friend."
            self.game.sfx("deny")
            return False
        st.add_gold(-price)
        st.give(item)
        self.msg = f"A fine choice! One {item_name(item)}."
        self.game.sfx("coin")
        return True

    def on_event(self, e) -> None:
        n = len(self.goods)
        if e.type == pygame.KEYDOWN:
            if e.key == pygame.K_ESCAPE:
                self.game.sfx("click")
                self.close()
            elif e.key in (pygame.K_UP, pygame.K_w) and n:
                self.sel = (self.sel - 1) % n
                self.game.sfx("tick")
            elif e.key in (pygame.K_DOWN, pygame.K_s) and n:
                self.sel = (self.sel + 1) % n
                self.game.sfx("tick")
            elif e.key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_e) and n:
                self.buy(self.goods[self.sel])
        elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            for i, r in enumerate(self.rows):
                if r.collidepoint(e.pos):
                    if self.sel == i:
                        self.buy(self.goods[i])
                    self.sel = i

    def draw(self, surf) -> None:
        W, H = surf.get_size()
        _dim(surf, 140)
        box = pygame.Rect(W // 2 - 400, 90, 800, H - 180)
        draw_panel(surf, box)
        st = self.game.state
        text(surf, "Mirela's Wares", font(38, bold=True), (110, 30, 24), (box.centerx, box.y + 16), anchor="midtop")
        surf.blit(coin_icon(24), (box.right - 170, box.y + 28))
        text(surf, f"{st.gold} gold", font(22, bold=True), (120, 80, 20), (box.right - 140, box.y + 40),
             anchor="midleft")
        self.rows = []
        y = box.y + 84
        for i, item in enumerate(self.goods):
            d = ITEMS[item]
            r = pygame.Rect(box.x + 30, y, box.w - 60, 76)
            if i == self.sel:
                hl = pygame.Surface(r.size, pygame.SRCALPHA)
                hl.fill((140, 90, 40, 70))
                surf.blit(hl, r.topleft)
                pygame.draw.rect(surf, GOLD_DARK, r, 2, border_radius=5)
            surf.blit(item_icon(item, 56), (r.x + 10, r.y + 10))
            text(surf, d["name"], font(24, bold=True), INK, (r.x + 84, r.y + 8))
            text(surf, d["desc"], font(18), INK_SOFT, (r.x + 84, r.y + 40))
            afford = st.gold >= d["price"]
            text(surf, f"{d['price']} gold", font(22, bold=True), (120, 80, 20) if afford else (150, 60, 50),
                 (r.right - 20, r.y + 12), anchor="topright")
            have = st.count(item)
            if have:
                text(surf, f"owned: {have}", font(16), INK_SOFT, (r.right - 20, r.y + 44), anchor="topright")
            self.rows.append(r)
            y += 84
        text(surf, self.msg, font(22, bold=True), (110, 30, 24), (box.centerx, box.bottom - 60), anchor="center")
        text(surf, "Enter / click to buy   -   Esc to leave", font(17), INK_SOFT, (box.centerx, box.bottom - 14),
             anchor="midbottom")


# ---------------------------------------------------------------- death
class DeathScene(Scene):
    pause_world = False
    freeze_player = True

    def __init__(self, game, heading: str = "You have fallen", why: str = ""):
        super().__init__(game)
        W, H = game.screen.get_size()
        self.t = 0.0
        self.heading = heading
        self.why = why or game.death_tip()
        self.menu = Menu([MenuItem("Rise Again", self.rise), MenuItem("Quit to Title", self.title)],
                         (W // 2, H // 2 + 80), width=300)
        self.menu.sound = game.sfx

    def rise(self) -> None:
        self.close()
        self.game.respawn()

    def title(self) -> None:
        self.game.boot()

    def on_event(self, e) -> None:
        if self.t > 0.6:
            self.menu.handle(e)

    def update(self, dt):
        self.t += dt

    def draw(self, surf) -> None:
        W, H = surf.get_size()
        a = int(min(1.0, self.t / 0.8) * 170)
        ov = pygame.Surface((W, H), pygame.SRCALPHA)
        ov.fill((50, 0, 0, a))
        surf.blit(ov, (0, 0))
        _title(surf, self.heading, H // 2 - 60, 64, (230, 200, 180))
        text(surf, self.why, font(20), CREAM, (W // 2, H // 2 - 8), anchor="center", shadow=(0, 0, 0))
        if self.t > 0.6:
            self.menu.draw(surf)


# ---------------------------------------------------------------- victory
def record_lines(stats: dict) -> list[str]:
    """The freerunner's record as two short lines (victory screen)."""
    g = stats.get
    return [f"Distance {g('distance', 0) / 1000:.2f} km   Jumps {g('jumps', 0)}   "
            f"Wall-runs {g('wallruns', 0)}   Wall-jumps {g('walljumps', 0)}",
            f"Climbs {g('mantles', 0)}   Vaults {g('vaults', 0)}   Rolls {g('rolls', 0)}   Falls {g('deaths', 0)}"]


class VictoryScene(Scene):
    pause_world = False
    freeze_player = True

    LINES = [
        "Vyrmathax the Ash-Wing is slain.",
        "",
        "The bells of Eldmoor ring out across the valley.",
        "Greta pours free ale. Finn starts on verse one of forty-two.",
        "Pip tells everyone he knew you first.",
        "",
        "DRAGONSPIRE  -  Rooftops of Eldmoor",
        "",
        "Design, code, art and sound: generated procedurally",
        "Engine: a numpy heightmap raycaster in pygame",
        "",
        "Thank you for playing!",
    ]

    def __init__(self, game, stats: dict):
        super().__init__(game)
        self.t = 0.0
        self.stats = stats

    def on_event(self, e) -> None:
        if self.t > 2.0 and e.type == pygame.KEYDOWN and e.key == pygame.K_v:
            self.close()
            self.game.save()
            self.game.begin_vengeance()
        elif self.t > 2.0 and e.type in (pygame.KEYDOWN, pygame.MOUSEBUTTONDOWN):
            self.close()
            self.game.add_toast("Return to Lord Aldric", GOLD, 5.0)
            hook = getattr(self.game, "after_victory", None)
            if hook is not None:
                hook()

    def update(self, dt):
        self.t += dt

    def draw(self, surf) -> None:
        W, H = surf.get_size()
        a = int(min(1.0, self.t / 1.5) * 200)
        ov = pygame.Surface((W, H), pygame.SRCALPHA)
        ov.fill((10, 6, 2, a))
        surf.blit(ov, (0, 0))
        _title(surf, "VICTORY", 110, 90)
        y = 186
        for i, line in enumerate(self.LINES):
            if self.t * 3.0 < i:
                break
            text(surf, line, font(24, bold=(i in (0, 6))), GOLD if i in (0, 6) else CREAM, (W // 2, y),
                 anchor="midtop", shadow=(0, 0, 0))
            y += 30
        if self.t > 4.0:
            y += 8
            for line in record_lines(self.stats):
                text(surf, line, font(19), (220, 206, 180), (W // 2, y), anchor="midtop", shadow=(0, 0, 0))
                y += 24
        if self.t > 2.0:
            text(surf, "[V]  A year later:  Dragon's Vengeance", font(22, bold=True), GOLD, (W // 2, H - 54),
                 anchor="midbottom", shadow=(0, 0, 0))
            text(surf, "Any other key: go on exploring", font(18), (200, 190, 170), (W // 2, H - 26),
                 anchor="midbottom", shadow=(0, 0, 0))
