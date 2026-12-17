"""Using items from the pack."""

from __future__ import annotations

from .items import ITEMS, item_name


def use_item(game, item_id: str) -> str | None:
    """Apply an item's effect and consume it.  Returns a message, or None if unusable."""
    st, p = game.state, game.player
    if st.count(item_id) <= 0:
        return None
    use = ITEMS.get(item_id, {}).get("use")
    if not use:
        return None
    if use.startswith("heal:"):
        if p.health >= p.max_health:
            return "You are already at full health."
        p.heal(float(use.split(":", 1)[1]))
    elif use == "ale":
        p.stamina = 100.0
        p.exhausted = False
        p.heal(10)
    elif use == "salve":
        if st.flag("salved"):
            return "The salve is already protecting you."
        st.set_flag("salved")
    st.take(item_id)
    game.sfx("drink")
    return f"Used {item_name(item_id)}"


def quick_use(game) -> str | None:
    """Q key: drink the most sensible restorative."""
    st, p = game.state, game.player
    missing = p.max_health - p.health
    order = []
    if missing >= 45:
        order = ["tonic", "bread", "ale"]
    elif missing > 0:
        order = ["bread", "tonic", "ale"]
    elif p.stamina < 60:
        order = ["ale"]
    for item in order:
        if st.count(item) > 0:
            return use_item(game, item)
    return "Nothing to use." if missing > 0 else None
