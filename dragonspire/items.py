"""Item definitions: names, descriptions, prices and what using them does."""

from __future__ import annotations

ITEMS = {
    "tonic": dict(name="Healing Tonic", desc="A bitter chapel brew. Restores 60 health.", price=25,
                  use="heal:60", icon=((200, 40, 60), "potion")),
    "bread": dict(name="Bread Loaf", desc="Fresh from the oven. Restores 20 health.", price=4,
                  use="heal:20", icon=((200, 150, 80), "bread")),
    "ale": dict(name="Mug of Ale", desc="Greta's finest. Refills stamina and heals 10.", price=3,
                use="ale", icon=((210, 160, 60), "mug")),
    "fire_salve": dict(name="Fire Salve", desc="Smear it on: dragon fire burns 40% less for good.",
                       price=40, use="salve", icon=((230, 120, 40), "jar")),
    "dragon_scale": dict(name="Dragon Scale", desc="A shed scale of the Ash-Wing, hot to the touch.",
                         price=0, icon=((120, 40, 40), "scale")),
    "dragonbane": dict(name="Dragonbane", desc="Forged by Bram, quenched with dragon scales. "
                                               "Deals double damage to the dragon.", price=0,
                       icon=((200, 210, 230), "sword")),
    "page": dict(name="Bestiary Page", desc="A page from Old Tomas's bestiary.", price=0,
                 icon=((236, 226, 190), "page")),
    "kite": dict(name="Pip's Kite", desc="A red and yellow kite, a little torn.", price=0,
                 icon=((220, 60, 40), "kite")),
    "dragon_egg": dict(name="The Egg", desc="Warm, heavy, and older than four winters. It knocks, now and then.",
                       price=0, icon=((186, 74, 50), "egg")),
    "lucky_marble": dict(name="Lucky Marble", desc="Pip's most precious possession. Probably lucky.",
                         price=0, icon=((80, 140, 220), "marble")),
}

SHOPS = {
    "mirela": ["tonic", "bread", "ale", "fire_salve"],
}


def item_name(item_id: str) -> str:
    d = ITEMS.get(item_id)
    return d["name"] if d else item_id.replace("_", " ").title()


def usable(item_id: str) -> bool:
    d = ITEMS.get(item_id)
    return bool(d and d.get("use"))
