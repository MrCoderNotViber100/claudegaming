"""Quest titles, objectives per stage and where the compass should point."""

from __future__ import annotations

QUESTS = {
    "main": dict(title="The Ash-Wing", final=9, stages={
        1: "Speak with Lord Aldric at the keep",
        2: "Complete Master Wren's Rooftop Run",
        3: "Report back to Lord Aldric",
        4: "Find dragon scales on high places ({scales}/3)",
        5: "Bring the dragon scales to Bram the smith",
        6: "Show Dragonbane to Lord Aldric",
        7: "Climb the Dragonspire and slay Vyrmathax",
        8: "Return to Lord Aldric",
        9: "Eldmoor is free!",
    }),
    "pages": dict(title="The Scholar's Pages", final=3, stages={
        1: "Find Old Tomas's lost pages on the rooftops ({pages}/5)",
        2: "Return the pages to Old Tomas",
        3: "Completed",
    }),
    "kite": dict(title="Pip's Kite", final=3, stages={
        1: "Fetch Pip's kite from the tavern roof",
        2: "Return the kite to Pip",
        3: "Completed",
    }),
    "walls": dict(title="Haunted Towers", final=3, stages={
        1: "Touch the tops of the four corner towers ({towers}/4)",
        2: "Report to Captain Hilde",
        3: "Completed",
    }),
    "bell": dict(title="The Silent Bell", final=3, stages={
        1: "Climb the bell tower and ring the bell",
        2: "Return to Sister Maeve",
        3: "Completed",
    }),
    "flock": dict(title="Edda's Strays", final=3, stages={
        1: "Walk Edda's strays home to her pasture ({strays}/3)",
        2: "Tell Edda that they are home",
        3: "Completed",
    }),
    "vengeance": dict(title="Dragon's Vengeance", final=7, stages={
        1: "Bring six people down from the burning roofs ({saved}/6)",
        2: "Find Pip: climb to the top of the keep",
        3: "Hear them out, then see Captain Hilde at the north gate",
        4: "Carry the egg up the Ashen Pass, unseen",
        5: "Bring Cindrath to the ground: lure her into the towers",
        "egg": "Take the egg to Cindrath",
        "refused": "She does not trust you. Lay the egg down in the last shelter",
        6: "Cindrath cannot rise. The egg is down the road; the sword is in your hand",
        7: "Three days later",
    }),
}
QUEST_ORDER = ["vengeance", "main", "walls", "bell", "pages", "kite", "flock"]
# who has work to give, and which
GIVERS = {"hilde": "walls", "maeve": "bell", "tomas": "pages", "pip": "kite", "edda": "flock"}


def calls(state, who: str) -> bool:
    """Has somebody work to give, or is there something to tell them?"""
    return who in GIVERS and state.quest_stage(GIVERS[who]) in (0, 2)


def objective(state, qid: str, stage: int | None = None) -> str:
    """What to do in a stage of a quest, with how much of it is done.  A stage gone by is all done."""
    now = state.quest_stage(qid)
    stage = now if stage is None else stage
    if stage < now:
        count = dict(scales=3, pages=5, towers=4, saved=6, strays=3)
    else:
        count = dict(scales=state.count("dragon_scale"), pages=state.count("page"),
                     towers=sum(1 for i in range(4) if state.flag(f"tower_{i}")), saved=int(state.stat("saved")),
                     strays=sum(1 for i in range(3) if state.flag(f"stray_{i}")))
    if qid == "vengeance" and stage == now == 5 and state.count("dragon_egg"):
        stage = "refused" if state.flag("refused") else "egg"
    return QUESTS[qid]["stages"].get(stage, "").format(**count)


def active_quests(state) -> list[str]:
    return [q for q in QUEST_ORDER if 0 < state.quest_stage(q) < QUESTS[q]["final"]]


def done_quests(state) -> list[str]:
    return [q for q in QUEST_ORDER if state.quest_stage(q) >= QUESTS[q]["final"]]


# ------------------------------------------------------------------ pickups
import math  # noqa: E402
from dataclasses import dataclass  # noqa: E402

COIN_VALUE = 5


@dataclass
class Pickup:
    id: str
    kind: str          # dragon_scale | page | kite | coin
    x: float
    y: float
    z: float
    taken: bool = False


SCALE_SPOTS = [(39.5, 60.5), (64.0, 49.0), (153.5, 66.5)]        # bell tower, donjon, watchtower
PAGE_SPOTS = [(51.5, 68.0), (69.0, 61.0), (57.5, 81.5), (68.5, 81.5), (51.0, 75.0)]
KITE_SPOT = (76.5, 71.5)
EXTRA_COIN_SPOTS = [
    (41.0, 72.0), (60.0, 97.6), (68.0, 97.6), (89.5, 64.5), (83.5, 72.5), (70.0, 53.5), (57.5, 53.5),
    (35.0, 40.5), (92.0, 41.5), (35.5, 97.5), (92.0, 97.5), (55.5, 43.5), (75.5, 43.5), (152.0, 71.5),
    (92.5, 76.0), (36.5, 70.0),
]


def place_pickups(town) -> list:
    """Scales, pages, the kite and silver coins, all on reachable high places."""
    from .reach import reachable
    w = town.world
    reach = reachable(w, (town.spawn[0], town.spawn[1]))
    out = []

    def add(kind, idx, x, y):
        out.append(Pickup(f"{kind}_{idx}", kind, x, y, float(w.height_at(x, y))))

    for i, (x, y) in enumerate(SCALE_SPOTS):
        add("dragon_scale", i, x, y)
    for i, (x, y) in enumerate(PAGE_SPOTS):
        add("page", i, x, y)
    add("kite", 0, *KITE_SPOT)
    used = set(PAGE_SPOTS) | {KITE_SPOT}
    spots = []
    for (x0, y0, x1, y1, h) in town.houses:
        cx, cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
        if any(x0 <= ux < x1 and y0 <= uy < y1 for ux, uy in used):
            continue
        spots.append((cx, cy))
    spots += EXTRA_COIN_SPOTS
    n = 0
    for (x, y) in spots:
        if 0 <= int(x) < w.w and 0 <= int(y) < w.h and reach[int(x), int(y)] and w.liquid_at(x, y) is None:
            add("coin", n, x, y)
            n += 1
    # a coin or two left lying about in every house
    for r in town.rooms:
        for k, (x, y) in enumerate(r["treasure"]):
            rx, ry = r["rect"][:2]
            z = w.surface_at(x, y, r["floor"] + 0.05)
            out.append(Pickup(f"house_{rx}_{ry}_{k}", "coin", x, y, z))
    return out


class QuestTracker:
    """Pickups, trigger zones and automatic quest progress."""

    def __init__(self, town, state):
        self.town = town
        self.state = state
        self.pickups = place_pickups(town)
        for p in self.pickups:
            p.taken = state.flag("got:" + p.id)
        bx, by = town.poi["bell_tower_top"]
        self.bell = (bx, by, float(town.world.height_at(bx, by)))
        self.events: list = []

    def collect(self, p: Pickup) -> None:
        st = self.state
        p.taken = True
        st.set_flag("got:" + p.id)
        if p.kind == "coin":
            st.add_gold(COIN_VALUE)
        else:
            st.give(p.kind)
        self.events.append(("collect", p))

    def update(self, player, dt: float) -> None:
        st = self.state
        if not getattr(player, "alive", True):
            return
        for p in self.pickups:
            if p.taken:
                continue
            dx, dy = player.x - p.x, player.y - p.y
            if dx * dx + dy * dy < 0.85 * 0.85 and p.z - 0.7 <= player.z <= p.z + 1.9:
                self.collect(p)
        if st.quest_stage("walls") == 1:
            for i, (x, y, z) in enumerate(self.town.corner_towers):
                if st.flag(f"tower_{i}"):
                    continue
                if math.hypot(player.x - x, player.y - y) < 2.4 and player.z >= z - 0.6:
                    st.set_flag(f"tower_{i}")
                    done = sum(1 for k in range(4) if st.flag(f"tower_{k}"))
                    st.notices.append(("text", f"Tower {done}/4 - nothing here but pigeons."))
                    self.events.append(("tower", i))
        self.advance()

    def advance(self) -> None:
        st = self.state
        if st.quest_stage("main") == 4 and st.count("dragon_scale") >= 3:
            st.set_stage("main", 5)
        if st.quest_stage("pages") == 1 and st.count("page") >= 5:
            st.set_stage("pages", 2)
        if st.quest_stage("kite") == 1 and st.count("kite") >= 1:
            st.set_stage("kite", 2)
        if st.quest_stage("walls") == 1 and all(st.flag(f"tower_{i}") for i in range(4)):
            st.set_stage("walls", 2)

    def bell_in_reach(self, player) -> bool:
        bx, by, bz = self.bell
        return math.hypot(player.x - bx, player.y - by) < 1.9 and player.z >= bz - 0.9

    def ring_bell(self) -> None:
        st = self.state
        st.set_flag("bell_rung")
        if st.quest_stage("bell") == 1:
            st.set_stage("bell", 2)
        self.events.append(("bell", None))

    def nearest(self, kind: str, x: float, y: float):
        best, bd = None, 1e18
        for p in self.pickups:
            if p.taken or p.kind != kind:
                continue
            d = (p.x - x) ** 2 + (p.y - y) ** 2
            if d < bd:
                best, bd = p, d
        return best

    def next_tower(self, x: float, y: float):
        best, bd = None, 1e18
        for i, (tx, ty, tz) in enumerate(self.town.corner_towers):
            if self.state.flag(f"tower_{i}"):
                continue
            d = (tx - x) ** 2 + (ty - y) ** 2
            if d < bd:
                best, bd = (tx, ty), d
        return best
