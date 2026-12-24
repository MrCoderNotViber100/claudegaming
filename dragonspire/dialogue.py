"""Data-driven branching dialogue.

A dialogue *tree* is a dict::

    {"entry": [(condition, node_id), ...] | node_id,
     "nodes": {node_id: {"text": str | [(condition, str), ...],
                         "speaker": optional name override,
                         "do": [actions run when the node is entered],
                         "options": [{"text", "if", "do", "next", "once"}],
                         "next": node_id for a plain "Continue." when there are no options}}}

``next`` may be ``None`` (ends the conversation), a node id, or a list of
``(condition, node_id)`` pairs (first match wins).  ``once`` names a flag: the
option disappears after it has been chosen.  The context object (normally a
``GameState``) supplies ``check(cond)`` and ``do(action)``.
"""

from __future__ import annotations

LEAVE = {"text": "Farewell.", "next": None}


class DialogueRunner:
    def __init__(self, tree: dict, ctx, start: str | None = None):
        self.tree = tree
        self.ctx = ctx
        self.done = False
        self.node_id: str | None = None
        self.text = ""                     # what is being said, chosen before the node's actions run
        self.visited: list[str] = []
        self._enter(start if start is not None else self._resolve(tree.get("entry", "start")))

    # ---------------------------------------------------------------- helpers
    def _resolve(self, nxt):
        if nxt is None or isinstance(nxt, str):
            return nxt
        for cond, nid in nxt:
            if self.ctx.check(cond):
                return nid
        return None

    def _enter(self, nid) -> None:
        if nid is None:
            self.done = True
            self.node_id = None
            self.text = ""
            return
        node = self.tree["nodes"][nid]
        self.node_id = nid
        self.visited.append(nid)
        self.text = self._line(node)
        for a in node.get("do", ()):
            self.ctx.do(a)

    def _line(self, node: dict) -> str:
        t = node.get("text", "")
        if isinstance(t, str):
            return t
        for cond, line in t:
            if self.ctx.check(cond):
                return line
        return ""

    # ----------------------------------------------------------------- public
    @property
    def node(self) -> dict | None:
        if self.done or self.node_id is None:
            return None
        return self.tree["nodes"][self.node_id]

    @property
    def speaker(self) -> str | None:
        node = self.node
        return node.get("speaker") if node else None

    def options(self) -> list[dict]:
        node = self.node
        if node is None:
            return []
        opts = []
        for o in node.get("options", ()):
            if o.get("once") and self.ctx.check("flag:" + o["once"]):
                continue
            if self.ctx.check(o.get("if")):
                opts.append(o)
        if not opts:
            if node.get("next") is not None:
                opts = [{"text": node.get("continue", "Continue."), "next": node["next"]}]
            else:
                opts = [dict(LEAVE, text=node.get("leave", LEAVE["text"]))]
        return opts

    def choose(self, i: int) -> None:
        opts = self.options()
        if self.done or not (0 <= i < len(opts)):
            return
        o = opts[i]
        if o.get("once"):
            self.ctx.do("set:" + o["once"])
        for a in o.get("do", ()):
            self.ctx.do(a)
        self._enter(self._resolve(o.get("next")))
