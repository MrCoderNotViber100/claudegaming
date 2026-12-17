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
}
QUEST_ORDER = ["main", "walls", "bell", "pages", "kite"]


def objective(state, qid: str) -> str:
    q = QUESTS[qid]
    stage = state.quest_stage(qid)
    text = q["stages"].get(stage, "")
    return text.format(scales=state.count("dragon_scale"), pages=state.count("page"),
                       towers=sum(1 for i in range(4) if state.flag(f"tower_{i}")))


def active_quests(state) -> list[str]:
    return [q for q in QUEST_ORDER if 0 < state.quest_stage(q) < QUESTS[q]["final"]]


def done_quests(state) -> list[str]:
    return [q for q in QUEST_ORDER if state.quest_stage(q) >= QUESTS[q]["final"]]
