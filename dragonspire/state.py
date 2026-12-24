"""Persistent game state shared by dialogue, quests, shops and save games.

``GameState`` is the *context* a dialogue runs against: it answers conditions
(``check``) and performs actions (``do``) written as short strings in the story
data, e.g. ``"gold>=5"``, ``"!flag:met_wren"``, ``"give:ale:2"``,
``"quest:main:stage=3"``.  Anything it does not understand itself is looked up
in ``hooks`` (actions) and ``checks`` (conditions), which the game fills in
(opening gates, starting time trials, opening the shop...).
"""

from __future__ import annotations

import re

_CMP = re.compile(r"^(?P<kind>[a-z_]+)(?::(?P<name>[A-Za-z0-9_]+))?\s*"
                  r"(?P<op>>=|<=|==|!=|=|>|<)\s*(?P<num>-?\d+)$")
_OPS = {
    ">=": lambda a, b: a >= b, "<=": lambda a, b: a <= b, ">": lambda a, b: a > b,
    "<": lambda a, b: a < b, "=": lambda a, b: a == b, "==": lambda a, b: a == b,
    "!=": lambda a, b: a != b,
}


def finite(numbers) -> None:
    """Raise ValueError if one of the numbers in a dict is not a number one can count with."""
    for v in dict(numbers).values():
        if isinstance(v, (int, float)) and not -1e12 < v < 1e12:
            raise ValueError("not a number")


class GameState:
    def __init__(self):
        self.gold = 0
        self.items: dict[str, int] = {}
        self.flags: set[str] = set()
        self.quests: dict[str, int] = {}
        self.stats: dict[str, float] = {}
        self.hooks: dict = {}          # action name -> fn(arg | None)
        self.checks: dict = {}         # condition name -> fn(arg | None) -> bool
        self.notices: list = []        # (kind, payload) for HUD toasts; drained by the game
        self.unhandled: list[str] = []

    # ----------------------------------------------------------------- flags
    def flag(self, name: str) -> bool:
        return name in self.flags

    def set_flag(self, name: str) -> None:
        self.flags.add(name)

    def clear_flag(self, name: str) -> None:
        self.flags.discard(name)

    # ----------------------------------------------------------------- items
    def count(self, item: str) -> int:
        return self.items.get(item, 0)

    def give(self, item: str, n: int = 1) -> None:
        if n <= 0:
            return
        self.items[item] = self.items.get(item, 0) + n
        self.notices.append(("item", (item, n)))

    def take(self, item: str, n: int = 1) -> bool:
        have = self.items.get(item, 0)
        if have < n:
            return False
        if have == n:
            del self.items[item]
        else:
            self.items[item] = have - n
        self.notices.append(("item_lost", (item, n)))
        return True

    def add_gold(self, n: int) -> None:
        self.gold = max(0, self.gold + int(n))
        if n:
            self.notices.append(("gold", int(n)))

    # ---------------------------------------------------------------- quests
    def quest_stage(self, qid: str) -> int:
        return self.quests.get(qid, 0)

    def set_stage(self, qid: str, stage: int) -> None:
        if self.quests.get(qid, 0) != stage:
            self.quests[qid] = stage
            self.notices.append(("quest", (qid, stage)))

    def stat(self, name: str) -> float:
        return self.stats.get(name, 0)

    def add_stat(self, name: str, n: float = 1) -> None:
        self.stats[name] = self.stats.get(name, 0) + n

    # ------------------------------------------------------------ conditions
    def check(self, cond) -> bool:
        if cond is None or cond == "":
            return True
        if isinstance(cond, (list, tuple)):
            return all(self.check(c) for c in cond)
        cond = cond.strip()
        if cond.startswith("!"):
            return not self.check(cond[1:])
        m = _CMP.match(cond)
        if m:
            value = self._value(m.group("kind"), m.group("name"))
            if value is None:
                return False
            return _OPS[m.group("op")](value, int(m.group("num")))
        kind, _, arg = cond.partition(":")
        if kind == "flag":
            return self.flag(arg)
        if kind == "item":
            return self.count(arg) >= 1
        if kind == "quest":
            return self.quest_stage(arg) >= 1
        fn = self.checks.get(kind)
        if fn is not None:
            return bool(fn(arg or None))
        return False

    def _value(self, kind: str, name):
        if kind == "gold":
            return self.gold
        if kind == "item" and name:
            return self.count(name)
        if kind == "quest" and name:
            return self.quest_stage(name)
        if kind == "stat" and name:
            return self.stat(name)
        fn = self.checks.get(kind)
        if fn is not None:
            return fn(name)
        return None

    # --------------------------------------------------------------- actions
    def do(self, action) -> None:
        if not action:
            return
        if isinstance(action, (list, tuple)):
            for a in action:
                self.do(a)
            return
        kind, _, rest = action.strip().partition(":")
        if kind == "set":
            self.set_flag(rest)
        elif kind == "clear":
            self.clear_flag(rest)
        elif kind == "gold":
            self.add_gold(int(rest))
        elif kind in ("give", "take"):
            item, _, n = rest.partition(":")
            n = int(n) if n else 1
            if kind == "give":
                self.give(item, n)
            else:
                self.take(item, n)
        elif kind == "quest":
            m = re.match(r"^([A-Za-z0-9_]+)(?::stage)?=(\d+)$", rest)
            if m:
                self.set_stage(m.group(1), int(m.group(2)))
            else:
                self.unhandled.append(action)
        elif kind == "stat":
            name, _, n = rest.partition(":")
            self.add_stat(name, float(n) if n else 1)
        elif kind == "notice":
            self.notices.append(("text", rest))
        else:
            fn = self.hooks.get(kind)
            if fn is not None:
                fn(rest or None)
            else:
                self.unhandled.append(action)

    # ------------------------------------------------------------- save/load
    def to_dict(self) -> dict:
        return {"gold": self.gold, "items": dict(self.items), "flags": sorted(self.flags),
                "quests": dict(self.quests), "stats": dict(self.stats)}

    @classmethod
    def from_dict(cls, d: dict) -> "GameState":
        st = cls()
        for part in (d, d.get("items", {}), d.get("quests", {}), d.get("stats", {})):
            finite(part)
        st.gold = int(d.get("gold", 0))
        st.items = {str(k): int(v) for k, v in dict(d.get("items", {})).items() if int(v) > 0}
        st.flags = set(str(f) for f in d.get("flags", []))
        st.quests = {str(k): int(v) for k, v in dict(d.get("quests", {})).items()}
        st.stats = {str(k): float(v) for k, v in dict(d.get("stats", {})).items()}
        return st
