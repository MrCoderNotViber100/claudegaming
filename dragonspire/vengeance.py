"""Dragon's Vengeance: the tale that opens when the first game is over.

``Game.tale`` is a :class:`Vengeance` while it is played and None in the first game.  The tale
owns the changed map, the chapters and its own save slot; where the two games differ, the game
asks the tale.  What happens in each chapter is in :mod:`dragonspire.chapters`.
"""

from __future__ import annotations

from . import save as savefile
from . import vengeance_story as words
from .chapters import CHAPTERS
from .dragon_art import CINDRATH
from .npc import NPC
from .light import LIGHTS
from .state import GameState, finite
from .story import STYLES
from .vengeance_scenes import ash_and_feathers, mercy, one_star, sword_falls
from .vengeance_world import Grounds, prepare, ruin
from .worldgen import MAP_VERSION

QUEST = "vengeance"
OVER = 7                                      # the last stage: three days later
KEPT_ITEMS = ("tonic", "bread", "ale", "fire_salve", "dragonbane", "lucky_marble")
KEPT_FLAGS = ("blessed", "salved")


class Vengeance:
    def __init__(self, game):
        self.game = game
        self.ground: Grounds | None = None
        self.chapter = None
        self.stage = 0
        self.blink = 0.0                      # seconds of darkness left, while somebody is brought down

    # ------------------------------------------------------------- beginning
    def prepare(self, town) -> None:
        self.ground = prepare(town)
        for light in LIGHTS.values():         # each sky takes an eighth of a second: better now than in the middle of a fight
            self.game._sky(light)

    def begin(self) -> None:
        """A new tale: what was earned in the first game, the feast, and then the fire."""
        self._pack()
        self.game.push_scene(one_star(self.game, lambda: self.go(1)))

    def _pack(self) -> None:
        """Take along what is useful from the first game's save, or something fair."""
        g, st = self.game, self.game.state
        try:
            data = savefile.load_game() or {}
            old = GameState.from_dict(data["state"])
            if not old.flag("dragon_slain"):
                raise ValueError("somebody else's save")
            finite(data.get("player", {}))
            health = float(dict(data.get("player", {})).get("max_health", 100.0))
        except (KeyError, TypeError, ValueError, AttributeError, OverflowError):
            old, health = GameState(), 125.0
            old.gold, old.items, old.flags = 60, {"tonic": 2, "bread": 2}, {"blessed"}
        st.gold = old.gold
        st.items = {i: n for i, n in old.items.items() if i in KEPT_ITEMS}
        st.items.setdefault("dragonbane", 1)
        st.flags = {f for f in old.flags if f in KEPT_FLAGS}
        if not savefile.first_story_told():
            st.set_flag("newcomer")                           # nobody has taught them the moves yet
        g.player.max_health = min(200.0, max(100.0, health))
        g.player.health = g.player.max_health
        st.notices.clear()

    # ------------------------------------------------------------- chapters
    def go(self, stage: int, data: dict | None = None) -> None:
        """Turn to the chapter that a stage of the quest belongs to."""
        g = self.game
        self.stage = stage
        if g.state.quest_stage(QUEST) != stage:
            g.state.set_stage(QUEST, stage)
        make = CHAPTERS[stage]
        if type(self.chapter) is not make or data is not None:
            self.chapter = make(self)
            g.projectiles, g.fire_patches = [], []
            g.toasts.clear()
            g.shake = 0.0
            if stage >= 3:
                self.ground.recall(g.state)
                ruin(g.town, self.ground, days=3 if stage == OVER else 0, bakery=g.state.flag("bakery_fell"))
            g.set_light(self.chapter.light)
            g.audio.play_music(self.chapter.music)
            self.chapter.enter(data or {})
        self.chapter.reach(stage)
        if data is None:
            g.pending_autosave = g.autosave
        g.entered = True
        g._mouse_mode()

    def finish(self, ending: str) -> None:
        """The hero has decided."""
        g = self.game
        g.projectiles, g.fire_patches = [], []
        scene = mercy if ending == "mercy" else sword_falls

        def over():
            from .ui.screens import TaleOverScene
            for e in savefile.ENDINGS:
                g.state.clear_flag(e)
            g.state.set_flag(ending)
            savefile.remember_ending(ending)
            self.go(OVER)
            g.push_scene(TaleOverScene(g, ending))
        g.push_scene(scene(g, over))

    def she_takes_pip(self) -> None:
        self.game.push_scene(ash_and_feathers(self.game, lambda: self.go(3)))

    # --------------------------------------------------------------- people
    def cast(self, folk: dict) -> None:
        """Send everybody away but these, and put them where the chapter wants them."""
        g = self.game
        for old in g.npcs:
            if old.collider is not None:
                g.world.remove_collider(old.collider)
        g.npcs = []
        for nid, spec in folk.items():
            self.add(nid, **spec)

    def add(self, nid: str, at, z=None, face=None, job=None, gait="walk", path=None, talk=None, barks=()) -> NPC:
        g = self.game
        _, name, title, _, _, style, _, _ = words.CAST_BY_ID[nid]
        x, y = at if z is not None or path else g.find_spot(*at)
        npc = NPC(nid, name, x, y, STYLES[style], talk or "", wander=0.0, title=title, barks=barks, z=z,
                  facing=g.rng.uniform(-3, 3) if face is None else face, job=job, gait=gait, path=path,
                  speed=3.4 if gait == "flee" else 1.5)
        npc.phase = g.rng.random()
        npc.style_key = style
        npc.solemn = self.chapter is None or self.chapter.solemn
        npc.update(0.0, g.world, g.player, g.rng)
        g.npcs.append(npc)
        g.npc_art.prepare([npc])
        return npc

    def dismiss(self, npc) -> None:
        """Take somebody out of the picture."""
        g = self.game
        if npc is not None:
            if npc.collider is not None:
                g.world.remove_collider(npc.collider)
            g.npcs.remove(npc)

    def move(self, npc: NPC, x: float, y: float, z: float | None = None, face: float = 0.0, job: str = "idle") -> None:
        """Put somebody somewhere else, now."""
        x, y = self.game.find_spot(x, y) if z is None else (x, y)
        npc.path = npc.orbit = npc.target = None
        npc.home, npc.x, npc.y, npc.z = (x, y), x, y, z
        npc.job, npc.facing, npc.rest_facing = job, face, face
        npc.z = npc._ground(self.game.world, x, y) if z is None else z
        self.game.world.move_collider(npc.collider, x, y, npc.z + npc.height * 0.92)

    def dialogue(self, npc: NPC) -> dict:
        """What somebody has to say; from now on they have been heard."""
        self.game.state.set_flag("heard:" + npc.dialogue)
        return words.TALK[npc.dialogue]

    # ------------------------------------------------------- what the game asks
    def act(self, what: str) -> None:
        """An action in a conversation: ``tale:...``."""
        if what == "depart":
            self.game.pending.append(self._depart)

    def _depart(self) -> None:
        self.game.open_gate()
        self.go(4)

    def update(self, dt: float) -> None:
        self.blink = max(0.0, self.blink - dt)
        self.chapter.update(dt)

    def player_events(self, events) -> None:
        self.chapter.player_events(events)

    def dragon_event(self, e) -> bool:
        """Something Cindrath did; returns False to leave it to the game."""
        return self.chapter.dragon_event(e)

    def dress(self, dragon):
        """Her own colours."""
        dragon.hide = CINDRATH
        return dragon

    # --------------------------------------------------------------- saving
    def payload(self) -> dict:
        return {"stage": self.stage, "chapter": self.chapter.to_dict() if self.chapter is not None else {}}

    def resume(self, data: dict) -> bool:
        """Go on from a save; returns False if there is nothing in it to go on from."""
        g = self.game
        try:
            tale = dict(data["tale"])
            stage = int(tale["stage"])
            state = GameState.from_dict(data["state"])
            pd = dict(data["player"])
            finite(pd)
            finite(tale["chapter"])
            health, most = float(pd["health"]), float(pd["max_health"])
            spot = float(pd["x"]), float(pd["y"]), float(pd["z"]), float(pd["yaw"])
            stats = {str(k): v for k, v in dict(pd.get("stats", {})).items() if isinstance(v, (int, float))}
            if stage not in CHAPTERS or data.get("map") != MAP_VERSION or not isinstance(tale.get("chapter", {}), dict):
                raise ValueError("not a tale of this map")
            g.world.height_at(spot[0], spot[1])
        except (KeyError, TypeError, ValueError, AttributeError, OverflowError):
            return False
        g.state = state
        g._install_hooks()
        p = g.player
        p.max_health = min(200.0, max(100.0, most))
        p.stats.update({k: v for k, v in stats.items() if k in p.stats})
        if stage >= 4:
            g.town.open_north_gate()
        self.go(stage, tale.get("chapter", {}))
        if self.chapter.keeps_place and 1 < spot[0] < g.world.w - 1 and 1 < spot[1] < g.world.h - 1:
            x, y, z, yaw = spot
            p.respawn(x, y, max(z, g.world.max_height_in_circle(x, y, p.radius, z)), yaw)
        p.health = max(1.0, min(p.max_health, health))
        g.state.notices.clear()
        return True
