"""Eldmoor's people: who stands where, what they look like and what they say.

Main quest ``main`` stages:
 1 speak with Lord Aldric          2 run Master Wren's Rooftop Run
 3 report back to Aldric            4 find three dragon scales on high places
 5 bring the scales to Bram         6 show Dragonbane to Aldric
 7 climb the Dragonspire, slay Vyrmathax                 8 return to Aldric
 9 done
Side quests: ``pages`` (Old Tomas), ``kite`` (Pip), ``walls`` (Captain Hilde),
``bell`` (Sister Maeve).  Stage 1 = accepted, last stage = complete.
"""

from __future__ import annotations


def O(text, next=None, if_=None, do=(), once=None):
    o = {"text": text, "next": next}
    if if_:
        o["if"] = if_
    if do:
        o["do"] = list(do)
    if once:
        o["once"] = once
    return o


def N(text, options=(), do=(), next=None, speaker=None, leave=None):
    n = {"text": text, "options": list(options)}
    if do:
        n["do"] = list(do)
    if next is not None:
        n["next"] = next
    if speaker:
        n["speaker"] = speaker
    if leave:
        n["leave"] = leave
    return n


BYE = O("Farewell.", None)

# --------------------------------------------------------------------- styles
STYLES = {
    "aldric": dict(skin="fair", hair=(170, 170, 175), hair_style="short", beard="full",
                   beard_color=(190, 190, 196), hat="crown", tunic=(40, 60, 140), trim=(220, 180, 70),
                   cloak=(150, 30, 40), legs=(40, 36, 50), build=1.1, height=1.84, mood="flat",
                   backdrop=(110, 60, 60)),
    "wren": dict(skin="tan", hat="hood", hat_color=(50, 80, 50), tunic=(70, 90, 60), cloak=(50, 80, 50),
                 legs=(60, 56, 46), build=0.9, height=1.76, backdrop=(70, 96, 70)),
    "bram": dict(skin="tan", hair=(60, 40, 25), hair_style="bald", beard="full", tunic=(80, 80, 86),
                 apron=(120, 80, 48), prop="hammer", build=1.3, height=1.86, mood="flat",
                 backdrop=(120, 70, 40)),
    "maeve": dict(skin="pale", hat="wimple", veil=(30, 32, 50), outfit="robe", tunic=(36, 38, 60),
                  prop="book", blush=True, height=1.66, backdrop=(80, 80, 120)),
    "greta": dict(skin="rosy", hair=(220, 190, 120), hair_style="bun", hat="kerchief",
                  hat_color=(180, 40, 40), outfit="dress", tunic=(60, 120, 70), apron=(236, 232, 220),
                  prop="mug", build=1.15, blush=True, height=1.68, backdrop=(130, 90, 50)),
    "mirela": dict(skin="brown", hair=(30, 20, 20), hair_style="long", outfit="dress", tunic=(130, 40, 110),
                   trim=(230, 190, 80), prop="basket", height=1.7, backdrop=(110, 60, 100)),
    "tomas": dict(skin="pale", hair=(220, 220, 220), hair_style="wild", beard="long",
                  beard_color=(235, 235, 235), outfit="robe", tunic=(110, 80, 50), prop="staff",
                  height=1.72, backdrop=(90, 80, 60)),
    "hilde": dict(skin="rosy", hair=(220, 190, 110), hair_style="braid", outfit="armor",
                  tabard=(160, 30, 36), hat="helmet", hat_color=(170, 172, 180), prop="spear",
                  height=1.8, mood="flat", backdrop=(90, 90, 100)),
    "finn": dict(skin="fair", hair=(120, 70, 30), hat="feathered", hat_color=(50, 110, 60),
                 feather=(210, 50, 40), tunic=(200, 160, 40), cloak=(110, 40, 110), beard="mustache",
                 prop="lute", height=1.76, backdrop=(60, 90, 110)),
    "pip": dict(skin="rosy", hair=(190, 80, 30), hair_style="messy", tunic=(60, 100, 180), head=17.0,
                blush=True, height=1.22, backdrop=(90, 120, 150)),
    # generic folk
    "guard": dict(skin="fair", hair=(80, 60, 40), outfit="armor", tabard=(40, 60, 140),
                  emblem=(230, 200, 80), hat="helmet", hat_color=(150, 152, 160), prop="spear",
                  beard="mustache", height=1.8, mood="flat", backdrop=(80, 80, 90)),
    "guard2": dict(skin="tan", hair=(40, 30, 20), outfit="armor", tabard=(40, 60, 140), hat="coif",
                   hat_color=(140, 142, 150), prop="spear", height=1.82, mood="flat", backdrop=(80, 80, 90)),
    "farmer": dict(skin="tan", hair=(140, 100, 50), hat="straw", hat_color=(214, 184, 100),
                   tunic=(150, 120, 80), legs=(90, 80, 60), beard="full", beard_color=(140, 100, 50),
                   height=1.76, backdrop=(110, 120, 70)),
    "woman": dict(skin="fair", hair=(110, 60, 30), hair_style="long", hat="kerchief",
                  hat_color=(60, 90, 150), outfit="dress", tunic=(150, 90, 60), apron=(220, 214, 196),
                  prop="basket", height=1.66, blush=True, backdrop=(120, 100, 80)),
    "monk": dict(skin="rosy", hat="hood", hat_color=(110, 80, 50), outfit="robe", tunic=(110, 80, 50),
                 belt=(200, 190, 160), height=1.74, backdrop=(90, 80, 60)),
    "townsman": dict(skin="brown", hair=(30, 24, 20), hair_style="short", hat="cap", hat_color=(150, 40, 40),
                     tunic=(90, 110, 140), legs=(70, 60, 50), beard="goatee", height=1.78,
                     backdrop=(80, 100, 120)),
    "odile": dict(skin="brown", hair=(60, 56, 60), hair_style="bun", outfit="robe", tunic=(54, 84, 88),
                  trim=(210, 180, 90), prop="book", height=1.68, backdrop=(90, 66, 44)),
    "bertram": dict(skin="rosy", hair=(150, 80, 40), hair_style="bald", beard="full", beard_color=(150, 80, 40),
                    tunic=(120, 50, 40), apron=(222, 214, 196), prop="mug", build=1.3, height=1.8,
                    backdrop=(120, 84, 50)),
    "nell": dict(skin="fair", hair=(200, 120, 60), hair_style="bun", hat="kerchief", hat_color=(236, 230, 214),
                 outfit="dress", tunic=(180, 140, 90), apron=(240, 236, 224), prop="basket", blush=True, height=1.62,
                 backdrop=(140, 100, 60)),
    "rosalind": dict(skin="tan", hair=(50, 30, 24), hair_style="braid", outfit="dress", tunic=(60, 90, 150),
                     trim=(220, 200, 150), height=1.69, backdrop=(70, 90, 120)),
    "tobin": dict(skin="fair", hair=(170, 120, 60), hair_style="messy", tunic=(130, 120, 100),
                  legs=(80, 70, 60), build=0.9, height=1.6, blush=True, backdrop=(110, 110, 100)),
    "miller": dict(skin="fair", hair=(230, 226, 214), hair_style="short", tunic=(226, 220, 200),
                   apron=(200, 196, 180), legs=(120, 110, 90), build=1.2, height=1.74,
                   backdrop=(130, 120, 90)),
    # Lower Eldmoor and the farms
    "reaper": dict(skin="tan", hair=(90, 56, 30), hair_style="short", hat="straw", hat_color=(226, 200, 120),
                   band=(150, 50, 40), tunic=(214, 204, 178), legs=(110, 92, 64), belt=(140, 50, 40), height=1.79,
                   backdrop=(150, 130, 70)),
    "reaper2": dict(skin="brown", hair=(24, 20, 18), beard="goatee", hat="straw", hat_color=(200, 172, 96),
                    tunic=(96, 120, 88), legs=(80, 70, 54), height=1.75, backdrop=(150, 130, 70)),
    "farmwife": dict(skin="rosy", hair=(180, 110, 50), hair_style="bun", hat="kerchief", hat_color=(214, 170, 70),
                     outfit="dress", tunic=(110, 130, 74), apron=(226, 216, 190), blush=True, height=1.65,
                     backdrop=(110, 130, 80)),
    "farmgirl": dict(skin="brown", hair=(40, 26, 20), hair_style="braid", hat="straw", hat_color=(222, 196, 116),
                     outfit="dress", tunic=(174, 90, 70), apron=(214, 202, 174), height=1.63, backdrop=(120, 130, 80)),
    "ploughman": dict(skin="fair", hair=(190, 150, 80), hair_style="messy", beard="mustache", tunic=(120, 84, 60),
                      legs=(74, 62, 50), build=1.15, height=1.82, backdrop=(120, 100, 70)),
    "shepherd": dict(skin="fair", hair=(200, 80, 40), hair_style="long", hat="hood", hat_color=(150, 140, 120),
                     tunic=(130, 120, 96), cloak=(150, 140, 120), legs=(90, 80, 64), prop="staff", height=1.7,
                     backdrop=(100, 130, 90)),
    "reeve": dict(skin="dark", hair=(150, 150, 150), hair_style="short", beard="full", beard_color=(160, 160, 160),
                  hat="cap", hat_color=(40, 70, 60), feather=(230, 220, 190), tunic=(40, 80, 70), trim=(214, 180, 80),
                  cloak=(60, 50, 44), legs=(60, 50, 44), prop="staff", build=1.1, height=1.8, backdrop=(70, 100, 80)),
    "alewife": dict(skin="dark", hair=(30, 22, 20), hair_style="bun", hat="kerchief", hat_color=(200, 90, 40),
                    outfit="dress", tunic=(130, 60, 50), apron=(236, 228, 206), build=1.1, prop="mug", height=1.69,
                    backdrop=(130, 80, 50)),
    "carpenter": dict(skin="tan", hair=(120, 80, 40), hair_style="short", beard="full", beard_color=(120, 80, 40),
                      tunic=(170, 130, 70), apron=(110, 78, 50), legs=(70, 60, 50), build=1.1, height=1.78,
                      backdrop=(130, 100, 60)),
    "carpenter2": dict(skin="pale", hair=(214, 184, 110), hair_style="braid", tunic=(76, 100, 130),
                       apron=(120, 86, 54), legs=(76, 66, 56), height=1.71, backdrop=(110, 100, 80)),
    "granny": dict(skin="pale", hair=(226, 226, 226), hair_style="bun", hat="kerchief", hat_color=(110, 80, 130),
                   outfit="dress", tunic=(84, 70, 100), trim=(200, 190, 210), height=1.55, backdrop=(100, 90, 110)),
    "angler": dict(skin="fair", hair=(230, 230, 226), hair_style="wild", beard="long", beard_color=(236, 236, 230),
                   hat="straw", hat_color=(180, 160, 100), tunic=(70, 100, 110), legs=(80, 76, 66), height=1.7,
                   backdrop=(80, 110, 130)),
    "kid_red": dict(skin="fair", hair=(170, 100, 50), hair_style="messy", tunic=(190, 60, 50), head=17.0, blush=True,
                    height=1.15, backdrop=(130, 110, 80)),
    "kid_blue": dict(skin="brown", hair=(30, 22, 18), hair_style="braid", outfit="dress", tunic=(80, 120, 190), head=17.0,
                     height=1.1, backdrop=(100, 120, 140)),
    "kid_gold": dict(skin="rosy", hair=(236, 206, 120), hair_style="bun", outfit="dress", tunic=(226, 180, 70), head=17.0,
                     blush=True, height=1.08, backdrop=(140, 130, 80)),
    "kid_green": dict(skin="dark", hair=(20, 16, 14), hair_style="short", tunic=(80, 140, 80), head=17.0, height=1.18,
                      backdrop=(100, 130, 90)),
    # you
    "hero": dict(skin="tan", hair=(70, 44, 28), hat="hood", hat_color=(46, 74, 92), tunic=(66, 92, 104),
                 trim=(214, 178, 86), cloak=(150, 40, 38), legs=(58, 52, 48), boots=(84, 56, 36), belt=(110, 70, 40),
                 height=1.78, backdrop=(60, 80, 100)),
}

# -------------------------------------------------------------------- the cast
# (id, name, title, (x, y) wish, wander radius, style, dialogue, barks)
CAST = [
    ("hilde", "Captain Hilde", "Captain of the Gate", (67.5, 94.2), 1.2, "hilde", "hilde",
     ("Eyes open, runner.", "The walls won't walk themselves.", "Lord Aldric awaits you at the keep.")),
    ("aldric", "Lord Aldric", "Lord of Eldmoor", (64.0, 49.9), 0.9, "aldric", "aldric",
     ("Eldmoor endures.", "That wyrm grows bolder by the day.")),
    ("wren", "Master Wren", "Guildmaster of Freerunners", (85.5, 66.0), 1.8, "wren", "wren",
     ("Light feet, quick mind.", "Sprint, jump, then trust the wall.", "Never look down. Look *forward*.")),
    ("bram", "Bram", "Blacksmith", (56.2, 67.6), 1.0, "bram", "bram",
     ("*clang* *clang*", "Good steel takes patience.", "Mind the sparks!")),
    ("maeve", "Sister Maeve", "Keeper of the Chapel", (40.5, 82.2), 1.4, "maeve", "maeve",
     ("Blessings upon you, child.", "The old bell has been silent too long.")),
    ("greta", "Greta", "Tavern Keeper", (76.7, 66.1), 0.35, "greta", "greta",
     ("Ale's fresh today!", "Wipe your boots, love.", "Heard the dragon took another sheep...")),
    ("mirela", "Mirela", "Travelling Merchant", (60.6, 66.7), 1.0, "mirela", "mirela",
     ("Wares from three kingdoms!", "Tonics! Bread! Salves!", "Everything has a price, friend.")),
    ("tomas", "Old Tomas", "Scholar", (61.4, 72.4), 0.8, "tomas", "tomas",
     ("Where did I put those pages...", "Hmm? Oh, hello.", "The wind is no friend to a scholar.")),
    ("finn", "Finn", "Wandering Bard", (67.6, 74.0), 2.0, "finn", "finn",
     ("♪ Hey nonny nonny... ♪", "Care for a song, friend?", "Every hero needs a ballad!")),
    ("pip", "Pip", "Urchin", (72.6, 76.6), 0.8, "pip", "pip",
     ("My kite! It's stuck up there!", "Can you climb really high?")),
    # extras
    ("guard_s", "Town Guard", "Guard", (60.5, 94.6), 0.0, "guard", "guard",
     ("Move along.", "Quiet day. Too quiet.")),
    ("guard_n", "Gate Guard", "Guard", (85.5, 43.6), 0.6, "guard2", "guard_north",
     ("The north gate stays shut.", "Nobody goes to the Dragonspire. Nobody.")),
    ("farmer", "Farmer Hobb", "Farmer", (26.5, 63.5), 3.0, "farmer", "farmer",
     ("Blasted dragon...", "The wheat's coming in nice.")),
    ("woman", "Elsbeth", "Townswoman", (58.5, 73.0), 2.6, "woman", "villager",
     ("Fresh eggs! Who wants eggs?", "Lovely morning, isn't it?")),
    ("monk", "Brother Anselm", "Monk", (41.0, 68.4), 0.6, "monk", "monk",
     ("Pax vobiscum.", "...and on the third day...")),
    ("townsman", "Osric", "Cooper", (53.0, 85.5), 3.0, "townsman", "villager",
     ("Barrels! Best in the shire!", "Mind your step on those roofs.")),
    ("miller", "Miller Ada", "Miller", (20.5, 102.5), 0.0, "miller", "miller",
     ("The sails turn, the grain flows.", "Dust everywhere, always dust.")),
    # the new quarter
    ("odile", "Odile", "Librarian", (100.6, 71.2), 0.6, "odile", "odile",
     ("Shh.", "Mind the candles near the scrolls.")),
    ("bertram", "Bertram", "Innkeeper", (133.5, 78.0), 0.3, "bertram", "bertram",
     ("Beds aired, stew's hot!", "The Weary Runner welcomes you!")),
    ("nell", "Nell", "Baker", (129.4, 68.3), 0.4, "nell", "nell",
     ("Fresh loaves!", "Second batch is in the oven.")),
    ("guard_e", "Town Guard", "Guard", (134.4, 73.8), 0.0, "guard", "guard",
     ("East road's clear.", "Mind the meadow after dark.")),
    ("rosalind", "Rosalind", "Weaver", (110.5, 75.5), 2.4, "rosalind", "newfolk",
     ("The fountain's lovely today.", "Red cloth, blue cloth...")),
    ("tobin", "Tobin", "Mason's Apprentice", (119.0, 70.5), 2.4, "tobin", "newfolk",
     ("New roofs everywhere!", "My uncle built that arch.")),
    ("porter", "Lambert", "Porter", (97.5, 84.5), 0.0, "ploughman", "newfolk",
     ("Mind your backs!", "Flour for the bakery. Always flour.")),
    ("washer", "Aveline", "Washerwoman", (69.5, 57.5), 0.0, "farmgirl", "villager",
     ("Third trip to the well today...", "Mind the puddles!")),
    # Lower Eldmoor
    ("reeve", "Reeve Oswin", "Reeve of Lower Eldmoor", (68.2, 133.0), 1.2, "reeve", "reeve",
     ("Lower Eldmoor stands. Mostly.", "Two roofs lost. We were lucky.")),
    ("granny", "Granny Moll", "Oldest in the Village", (75.0, 146.4), 0.0, "granny", "granny",
     ("In my day dragons had manners.", "Look at them dance!")),
    ("angler", "Aldo", "Angler", (83.4, 140.5), 0.0, "angler", "angler",
     ("Shh. They're biting.", "It was *this* big.")),
    ("tib", "Tib", "Child", (80.3, 141.5), 0.0, "kid_red", "child", ("Wheee!", "Faster! Faster!")),
    ("nan", "Nan", "Child", (77.5, 144.3), 0.0, "kid_blue", "child", ("Round and round!", "Don't let go!")),
    ("col", "Col", "Child", (74.7, 141.5), 0.0, "kid_green", "child", ("I'm not dizzy!", "Again, again!")),
    ("wyn", "Wynny", "Child", (77.5, 138.7), 0.0, "kid_gold", "child", ("La la la!", "My ribbon!")),
    ("hawise", "Hawise", "Alewife", (94.4, 121.2), 0.3, "alewife", "alewife",
     ("The Plough's open!", "First one's a penny, so's the second.")),
    ("gil", "Gil", "Regular", (96.4, 122.6), 0.0, "reaper2", "lowfolk",
     ("*hic*", "To your health!")),
    ("carp1", "Edric", "Carpenter", (45.0, 119.4), 0.0, "carpenter", "carpenter",
     ("Mind that beam!", "Good oak, this. Shame about the last lot.")),
    ("carp2", "Sunniva", "Carpenter", (55.0, 119.4), 0.0, "carpenter2", "carpenter",
     ("Measure twice!", "She'll have a roof by winter.")),
    ("isolde", "Isolde", "Goodwife", (71.0, 129.0), 1.4, "farmwife", "lowfolk",
     ("Ash. Still ash. Everywhere.", "Good day to you!")),
    ("gwen", "Gwen", "Goodwife", (68.5, 137.5), 0.0, "woman", "lowfolk",
     ("Fresh water!", "Mind the step.")),
    ("dunstan", "Dunstan", "Carter", (104.5, 130.0), 0.0, "carpenter", "lowfolk",
     ("Heavier than it looks!", "Barn to mill, mill to barn.")),
    ("bartle", "Bartle", "Thresher", (114.0, 128.2), 0.8, "ploughman", "farmhand",
     ("Hay won't stack itself.", "Achoo!")),
    # in the fields
    ("wat", "Wat", "Reaper", (24.0, 137.5), 2.6, "reaper", "farmhand",
     ("Swish... swish...", "Best harvest in ten years.")),
    ("hamo", "Hamo", "Reaper", (117.0, 137.0), 2.6, "reaper2", "farmhand",
     ("Keep to the row!", "Sun's high, scythe's sharp.")),
    ("joan", "Joan", "Farmhand", (169.0, 155.5), 2.4, "farmgirl", "farmhand",
     ("Stones. Nothing but stones.", "Straight rows, tidy harvest.")),
    ("perrin", "Perrin", "Sower", (173.0, 163.0), 3.2, "farmer", "farmhand",
     ("One for the mouse, one for the crow...", "Scatter it wide!")),
    ("cate", "Cate", "Farmhand", (25.0, 80.5), 2.2, "farmwife", "farmhand",
     ("Slugs! Again!", "Plump ones this year.")),
    ("ralf", "Ralf", "Farmhand", (138.5, 157.0), 2.4, "reaper", "farmhand",
     ("Rake, turn, rake.", "Smell that hay!")),
    ("edda", "Edda", "Shepherdess", (138.0, 146.0), 3.0, "shepherd", "shepherd",
     ("Come by, come by!", "Forty-one, forty-two...")),
    ("marjory", "Marjory", "Milkmaid", (166.0, 66.0), 2.0, "farmwife", "farmhand",
     ("Stand still, Buttercup!", "Fresh milk before noon.")),
    ("piers", "Piers", "Orchardman", (204.5, 64.4), 1.4, "carpenter", "farmhand",
     ("Sweet as honey, these.", "Leave some for the wasps.")),
    ("ada2", "Hild", "Miller", (205.5, 101.0), 0.0, "miller", "farmhand",
     ("Listen to her creak!", "A fair wind today.")),
]

# People who live indoors: id -> (floor height, facing).
INDOORS = {
    "aldric": (0.3, 1.57), "greta": (0.0, 1.57), "monk": (0.0, 1.57), "odile": (0.0, 0.8),
    "bertram": (0.0, 3.14), "nell": (0.0, 1.57), "hawise": (0.0, 1.57), "gil": (0.0, 0.0),
}

# How people spend their day: ``job`` between walks, ``gait``, ``face``, and errands:
# ``path`` (there and back along waypoints) or ``orbit`` (x, y, radius, speed).
LIFE = {
    "bram": dict(job="hammer"), "maeve": dict(job="pray"), "monk": dict(job="pray"), "greta": dict(job="stir"),
    "tomas": dict(job="read"), "odile": dict(job="read"), "finn": dict(job="strum"), "hilde": dict(job="guard"),
    "guard_s": dict(job="guard", face=-1.57), "guard_n": dict(job="guard"), "guard_e": dict(job="guard", face=3.14),
    "farmer": dict(job="scythe"), "miller": dict(job="carry", gait="carry", path=[(20.5, 102.5), (14.0, 103.0),
                                                                                (14.0, 92.0), (14.0, 103.0)]),
    "townsman": dict(job="hammer"), "bertram": dict(job="drink"), "nell": dict(job="knead"),
    "rosalind": dict(job="sweep"), "tobin": dict(job="gaze"), "mirela": dict(job="point"),
    "porter": dict(gait="carry", path=[(97.5, 84.5), (135.0, 84.5), (97.5, 84.5), (97.5, 57.5)]),
    "washer": dict(gait="fetch", path=[(69.5, 57.5), (92.0, 57.5), (69.5, 57.5), (47.5, 57.5)]),
    "granny": dict(job="sit", face=-1.57), "angler": dict(job="fish", face=0.0),
    "tib": dict(gait="dance", orbit=(77.5, 141.5, 2.8, 1.7)), "nan": dict(gait="dance", orbit=(77.5, 141.5, 2.8, 1.7)),
    "col": dict(gait="dance", orbit=(77.5, 141.5, 2.8, 1.7)), "wyn": dict(gait="dance", orbit=(77.5, 141.5, 2.8, 1.7)),
    "hawise": dict(job="stir"), "gil": dict(job="drink", face=1.57), "carp1": dict(job="hammer", face=-1.57),
    "carp2": dict(job="saw", face=-1.57), "isolde": dict(job="sweep"),
    "gwen": dict(gait="fetch", path=[(68.5, 137.5), (68.5, 129.5), (88.0, 129.5), (68.5, 129.5)]),
    "dunstan": dict(gait="carry", path=[(104.5, 130.0), (64.5, 130.0), (18.0, 130.0), (64.5, 130.0)]),
    "bartle": dict(job="fork"), "wat": dict(job="scythe"), "hamo": dict(job="scythe"), "joan": dict(job="hoe"),
    "perrin": dict(job="sow"), "cate": dict(job="pick"), "ralf": dict(job="rake"), "edda": dict(job="guard"),
    "marjory": dict(job="sow"), "piers": dict(job="reach"), "ada2": dict(job="gaze", face=-1.57),
}

# ------------------------------------------------------------------ dialogues
DIALOGUES: dict[str, dict] = {}

DIALOGUES["hilde"] = {
    "entry": [("quest:walls=2", "walls_done"), ("flag:met_hilde", "hub"), (None, "intro")],
    "nodes": {
        "intro": N("Halt! Ah - you're the freerunner the guild keeps boasting about. Welcome to Eldmoor. "
                   "Lord Aldric has been asking for someone with quick feet. Find him in the keep's great hall, "
                   "at the north end of the main street.",
                   [O("What does Lord Aldric want?", "why"), O("I'll head there now.", None)],
                   do=["set:met_hilde"]),
        "why": N("The dragon, Vyrmathax. The Ash-Wing roosts on the Dragonspire crags to the north-east. "
                 "Burns our fields, takes our sheep. His Lordship has a plan, and I suspect you're part of it.",
                 [O("Tell me about the town.", "town"), O("I'm on my way.", None)]),
        "hub": N([("quest:main>=7", "The north gate is open. Gods keep you, runner."),
                  (None, "Back again? Ask, then. The gate doesn't guard itself.")],
                 [O("Any advice for a runner?", "advice"),
                  O("Tell me about the town.", "town"),
                  O("Do you have work for me?", "walls_offer", if_="quest:walls=0"),
                  O("About the wall walk...", "walls_wait", if_="quest:walls=1"),
                  BYE]),
        "advice": N("Hold Shift to sprint. Jump at a ledge and you'll pull yourself up. Sprint and jump past a "
                    "wall and you can run along it - jump off before you lose your footing. Crouch as you "
                    "land from high up and you'll roll instead of breaking your legs.",
                    [O("And the town walls?", "walls_info"), O("Thanks.", "hub")]),
        "walls_info": N("Stairs beside this gate lead up to the wall-walk. From up there you can reach half the "
                        "rooftops in town. Just don't fall off the outside - it's a long way down.",
                        [O("Thanks.", "hub")]),
        "town": N("The keep's to the north, the chapel and its bell tower to the west, the market square in "
                  "the middle - Greta's tavern and Bram's forge sit right by it. The freerunners' guild "
                  "trains in the yard to the east. Beyond the arches in the old wall lies the new quarter, with the "
                  "library and the inn. Doors are open all over town. Press M if you ever lose your bearings.",
                  [O("Thanks.", "hub")]),
        "walls_offer": N("As it happens, yes. My guards swear the corner towers are haunted and won't patrol "
                         "them. Walk the old town's walls and touch all four corner tower tops. Prove there's nothing "
                         "up there but pigeons.",
                         [O("Consider it done.", None, do=["quest:walls:stage=1"]),
                          O("Maybe later.", "hub")]),
        "walls_wait": N("Four corner towers, top of each. Climb the tower stairs from the wall-walk, or jump "
                        "for it if you're brave.", [O("On it.", None)]),
        "walls_done": N("All four towers? And no ghosts? Ha! I knew it. Here - a captain's purse, well "
                        "earned. And I'll be telling the guards you went up there alone.",
                        [O("Glad to help.", "hub", do=["quest:walls:stage=3", "gold:40"])]),
    },
}

IN_THE_BASKET = O("What do you keep in the basket by the fire?", "basket", if_="flag:basket", once="basket_asked")

DIALOGUES["aldric"] = {
    "entry": [("quest:main=9", "after"), ("quest:main=8", "victory"), ("quest:main=7", "go"),
              ("quest:main=6", "sword"), ("quest:main=5", "scales_found"), ("quest:main=4", "scales_wait"),
              ("quest:main=3", "trial_done"), ("quest:main=2", "trial_wait"), (None, "intro")],
    "nodes": {
        "intro": N("So you are the runner. I am Aldric, Lord of Eldmoor. Forgive me if I skip the "
                   "courtesies - my people are frightened. Vyrmathax the Ash-Wing has woken in the crags, "
                   "and every week he grows bolder.",
                   [O("How can I help?", "plan"), O("Why not send your soldiers?", "soldiers"), IN_THE_BASKET]),
        "basket": N("Firewood. ... Old firewood. I must ask you to leave it where it is warm.",
                    [O("As you say, my lord.", None)]),
        "soldiers": N("I did. Twelve good men marched up the Dragonspire stair. Two came back. Steel and "
                      "courage are not enough against a beast that rules the air. I need someone who can "
                      "climb where soldiers cannot.",
                      [O("Then tell me your plan.", "plan")]),
        "plan": N("The old fortress on the crags has four towers, and on each tower an ancient ballista. "
                  "Bolts from those can bring a dragon down, but only someone fast enough to scale the towers "
                  "under its fire can man them. First - show me you can run. Master Wren at the guild yard "
                  "east of the market will test you.",
                  [O("I'll see Master Wren.", None, do=["quest:main:stage=2"])]),
        "trial_wait": N("Master Wren runs the guild yard, east of the market. Finish the Rooftop Run, then "
                        "come back to me.", [O("Yes, my lord.", None), IN_THE_BASKET]),
        "trial_done": N("Wren tells me you flew across those rooftops like a swallow. Good. Now, the second "
                        "part. A dragon's hide turns common steel. But Bram the smith swears that a blade "
                        "quenched with dragon scales will bite through it.",
                        [O("Where do I find dragon scales?", "scales")]),
        "scales": N("The Ash-Wing perches on high places when he hunts over the town, and he sheds as he goes. "
                    "My watchmen have seen scales glinting in three spots: the top of the chapel bell tower, "
                    "the donjon atop my own keep, and the ruined watchtower east of the walls. Bring three "
                    "to Bram.",
                    [O("I'll find them.", None, do=["quest:main:stage=4"])]),
        "scales_wait": N("The chapel bell tower, the keep's donjon, the old watchtower east of town. Look for "
                         "the glint of dragon scale. Mind your footing up there.",
                         [O("Yes, my lord.", None), IN_THE_BASKET]),
        "scales_found": N("Three scales! Take them to Bram at the forge, by the market square.",
                          [O("At once.", None)]),
        "sword": N("Dragonbane... I had begun to think it a children's tale. Then it is time. I will order "
                   "the north gate opened. Follow the road north-east, up the Dragonspire stair, to the "
                   "ruined fortress. Climb the towers, use the ballistae to bring the beast down, and when "
                   "it falls - strike with that blade.",
                   [O("Open the gate.", "gate_open", do=["quest:main:stage=7", "open_gate"])]),
        "gate_open": N("Captain! Raise the north portcullis! ... It is done. Go with the gods, runner. "
                       "All of Eldmoor will be watching the sky.", [O("I won't fail.", None)]),
        "go": N("The north gate stands open. Vyrmathax waits on the Dragonspire. Remember: towers, "
                "ballistae, then the blade.", [O("I'm going.", None), IN_THE_BASKET]),
        "victory": N("You live! The whole town saw it - the Ash-Wing falling from the sky like a burning "
                     "star. Eldmoor is free. Kneel... Rise, Dragonslayer of Eldmoor. Take this purse, and know "
                     "that you will never pay for ale in this town again.",
                     [O("It was an honour.", "after", do=["quest:main:stage=9", "gold:250",
                                                           "set:dragonslayer"])]),
        "after": N("Dragonslayer! The bards are already arguing over the rhymes. Enjoy the peace - you "
                   "earned it.", [IN_THE_BASKET, BYE]),
    },
}

DIALOGUES["wren"] = {
    "entry": [("flag:met_wren", "hub"), (None, "intro")],
    "nodes": {
        "intro": N("Hah! Another one who thinks they can run. I'm Wren, guildmaster of the freerunners. "
                   "This yard is where we turn stumblers into swallows.",
                   [O("Teach me.", "basics"), O("I'm here for the Rooftop Run.", "hub")],
                   do=["set:met_wren"]),
        "hub": N([("quest:main=2", "So Aldric sent you. The Rooftop Run, then - follow the banners across "
                                   "the rooftops and back, as fast as you can."),
                  (None, "Back to train? The yard is yours.")],
                 [O("Start the Rooftop Run.", None, if_="quest:main>=2", do=["start_trial:rooftop"]),
                  O("Teach me the basics.", "basics"),
                  O("How do I wall-run?", "wallrun"),
                  O("What are my best times?", "times"),
                  BYE]),
        "basics": N("Shift to sprint. Space to jump. Jump into a ledge and you'll grab it and pull up - even "
                    "one taller than you. Small walls you'll vault without breaking stride. Crouch while "
                    "sprinting to slide. And crouch just before a hard landing to roll it off.",
                    [O("And wall-running?", "wallrun"), O("Got it.", "hub")]),
        "wallrun": N("Sprint alongside a wall, jump, and keep holding forward - your feet will find it. You "
                     "can run a few strides. Press jump again to kick off to the other side. Chain wall to "
                     "wall and you'll never touch the ground. Try the lane of walls behind me.",
                     [O("And a wall in front of me?", "kick"), O("Thanks.", "hub")]),
        "kick": N("Jump at a wall face-first and press jump again as you hit it: you'll kick off it and gain "
                  "height. Once per jump, mind you. Use it to reach ledges just out of grasp.",
                  [O("Thanks.", "hub")]),
        "times": N([("flag:trial_rooftop_gold", "Gold on the Rooftop Run. Even I'm impressed."),
                    ("flag:trial_rooftop_done", "You've finished the Rooftop Run. Beat your time for a better "
                                                "medal - gold is under 45 seconds."),
                    (None, "You haven't set a time yet.")],
                   [O("Back.", "hub")]),
    },
}

DIALOGUES["bram"] = {
    "entry": [("quest:main=5", "forge"), ("flag:met_bram", "hub"), (None, "intro")],
    "nodes": {
        "intro": N("*CLANG* ...eh? Oh. Bram, smith of Eldmoor. If it's horseshoes you want, you'll wait. "
                   "If it's a blade, you'll wait longer.",
                   [O("Can you make a sword that kills dragons?", "dragon"),
                    O("Just looking.", None)], do=["set:met_bram"]),
        "hub": N([("quest:main>=6", "How's Dragonbane sitting in your hand? Keep the edge clean."),
                  (None, "Back again? Mind the sparks.")],
                 [O("Tell me about dragon steel.", "dragon"),
                  O("Can you sharpen my blade?", "sharpen", if_="item:dragonbane"),
                  BYE]),
        "dragon": N("Aye, there's an old smithing secret. Quench a blade in fire with three dragon scales and "
                    "the steel drinks the wyrm's own strength. It'll cut dragon-hide like cheese. Bring me "
                    "three scales and I'll forge you one.",
                    [O("I'll find some.", "hub")]),
        "forge": N("Are those...? Three dragon scales! Give them here. Stand back...\n*CLANG* *CLANG* "
                   "*HISSSS*\nThere. Dragonbane. Twice as deadly against the wyrm as any blade I've made. "
                   "Show it to Lord Aldric.",
                   [O("It's magnificent.", None, do=["take:dragon_scale:3", "give:dragonbane",
                                                    "quest:main:stage=6"])]),
        "sharpen": N("*shhhk* *shhhk* ...there. Sharp enough to shave a gnat.", [O("Thanks, Bram.", "hub")]),
    },
}

DIALOGUES["maeve"] = {
    "entry": [("quest:bell=2", "bell_done"), ("flag:met_maeve", "hub"), (None, "intro")],
    "nodes": {
        "intro": N("Peace be with you, traveller. I am Sister Maeve. If you are hurt, the chapel offers what "
                   "comfort it can.", [O("Thank you, Sister.", "hub")], do=["set:met_maeve"]),
        "hub": N("How may I help you, child?",
                 [O("Heal me, please.", "heal"),
                  O("Bless me with a tonic? (10 gold)", "tonic", if_="gold>=10",
                    do=["gold:-10", "give:tonic"]),
                  O("Is something troubling you?", "bell_offer", if_="quest:bell=0"),
                  O("About the bell...", "bell_wait", if_="quest:bell=1"),
                  BYE]),
        "heal": N("Be still... There. The Lord's grace mends what it can.", [O("Thank you.", "hub")],
                  do=["heal:100"]),
        "tonic": N("Take this tonic - drink it when your wounds are grave. (Press Q to drink.)",
                   [O("Bless you, Sister.", "hub")]),
        "bell_offer": N("The bell. It has not rung since the dragon came - the rope rotted and no one dares "
                        "climb the tower. If someone could reach the top and ring it, the people would take "
                        "heart. The scaffolding beside the chapel may help you up.",
                        [O("I'll ring it.", None, do=["quest:bell:stage=1"]), O("Perhaps later.", "hub")]),
        "bell_wait": N("Climb the bell tower and ring the bell. The scaffold on the chapel wall, then the "
                       "ledges of the tower itself.", [O("Yes, Sister.", None)]),
        "bell_done": N("I heard it! The whole town heard it! Bless you, child. Take these tonics, and my "
                       "blessing - may it keep you on your feet.",
                       [O("Thank you, Sister.", "hub", do=["quest:bell:stage=3", "give:tonic:2", "bless"])]),
    },
}

DIALOGUES["greta"] = {
    "entry": [("flag:met_greta", "hub"), (None, "intro")],
    "nodes": {
        "intro": N("Well now, a new face! Greta's the name, and the Swan & Lantern's my tavern. Best ale in "
                   "Eldmoor - well, only ale in Eldmoor.", [O("Nice to meet you.", "hub")],
                   do=["set:met_greta"]),
        "hub": N("What'll it be, love?",
                 [O("An ale, please. (3 gold)", "ale", if_="gold>=3", do=["gold:-3", "give:ale"]),
                  O("Heard any rumours?", "rumour"),
                  O("Tell me about the dragon.", "dragon"),
                  BYE]),
        "ale": N("There you go - drink it when you're winded, it'll put the spring back in your step. "
                 "(Press Q to use items from your pack.)", [O("Cheers!", "hub")]),
        "rumour": N([("quest:main=4", "Dragon scales? My Hal swears he saw something shiny on the old "
                                      "watchtower, east of the walls. And on the keep - the very top!"),
                     ("quest:pages=1", "Tomas's pages? The wind carried them over the rooftops. Try "
                                       "the roofs around the market."),
                     ("quest:kite=1", "Little Pip's kite? It's sat on my roof, poor lamb. Climb up from "
                                      "the crates out back."),
                     (None, "They say there are silver coins up on the rooftops - folk toss them up for luck "
                            "and nobody's brave enough to fetch them back.")],
                 [O("Anything else?", "rumour2"), O("Thanks, Greta.", "hub")]),
        "rumour2": N("Old Tomas has been fretting about his lost pages for days. And the bard, Finn, swears "
                     "he'll write a ballad about whoever kills that dragon. Fancy being famous?",
                     [O("Thanks, Greta.", "hub")]),
        "dragon": N("Vyrmathax. Ash-Wing, they call him. Came down from the north three winters back. He "
                    "burned the Miller's barn, took half of Hobb's flock... and the night he flew over the "
                    "town, nobody slept. If someone killed that beast, I'd pour them free ale till the end of "
                    "their days.", [O("I'll hold you to that.", "hub")]),
    },
}

DIALOGUES["mirela"] = {
    "entry": [("flag:met_mirela", "hub"), (None, "intro")],
    "nodes": {
        "intro": N("Welcome, welcome! Mirela, trader of the far roads. Tonics from the south, bread fresh this "
                   "morning, and a salve that'll keep dragon fire off your skin. Interested?",
                   [O("Show me your wares.", None, do=["open_shop:mirela"]), O("Maybe later.", None)],
                   do=["set:met_mirela"]),
        "hub": N("Back for more? Mirela's prices are fair, I swear it on my mother's camel.",
                 [O("Show me your wares.", None, do=["open_shop:mirela"]),
                  O("Where are you from?", "story"),
                  BYE]),
        "story": N("Everywhere and nowhere. I came for the dragon trade - scales, teeth, you'd be amazed what "
                   "they fetch. Then I saw the beast. Now I mostly sell salves to people foolish enough to "
                   "go near it.", [O("Show me your wares.", None, do=["open_shop:mirela"]), BYE]),
    },
}

DIALOGUES["tomas"] = {
    "entry": [("quest:pages=2", "pages_done"), ("quest:pages=1", "pages_wait"), ("flag:met_tomas", "hub"),
              (None, "intro")],
    "nodes": {
        "intro": N("Eh? Oh! A visitor. Tomas, scholar. I am - was - writing the greatest bestiary of the "
                   "northern realms. Then a gust of wind took five pages from my hands and scattered them "
                   "across the rooftops! My chapter on dragons!",
                   [O("I could fetch them for you.", "accept"), O("That's unfortunate.", "hub")],
                   do=["set:met_tomas"]),
        "hub": N("Hmm? Ah, the young runner.",
                 [O("About your lost pages...", "intro2", if_="quest:pages=0"),
                  O("Tell me about dragons.", "lore"),
                  BYE]),
        "intro2": N("Five pages, blown over the roofs around the market and beyond. I'd climb for them "
                    "myself, but my knees are older than the chapel.",
                    [O("I'll find them.", "accept"), O("Not now.", "hub")]),
        "accept": N("Splendid! Five pages - they'll be weighed down with bits of slate up there, I imagine. "
                    "Look for the parchment on the rooftops.", [O("I'll be back.", None)],
                    do=["quest:pages:stage=1"]),
        "pages_wait": N("Any luck with my pages? Five of them, on the rooftops.", [O("Still looking.", None)]),
        "pages_done": N("My pages! All five! Let me see... yes, yes! The dragon chapter! Listen to this: "
                        "'When the wyrm is felled to earth and dazed, its head lies bare - strike there, and "
                        "the blow counts double.' Take this salve too, an old recipe - it dulls dragon fire.",
                        [O("Thank you, Tomas.", "hub", do=["quest:pages:stage=3", "gold:60",
                                                           "give:fire_salve", "set:lore_head"])]),
        "lore": N([("flag:lore_head", "Remember: when the wyrm is grounded and dazed, strike the head. Double "
                                      "damage!"),
                   (None, "Dragons? A fascinating subject. They are creatures of the air - while one flies, "
                          "no sword can reach it. Bring it to earth first. My notes had more... but they "
                          "are on the rooftops.")],
                  [O("Thanks.", "hub")]),
    },
}

DIALOGUES["finn"] = {
    "entry": [("flag:met_finn", "hub"), (None, "intro")],
    "nodes": {
        "intro": N("♪ Oh the Ash-Wing came from the northern snow... ♪ Ah! An audience! Finn, bard, "
                   "lutist, teller of tales. Would you hear a song?",
                   [O("Sing me a song.", "song1"), O("Not right now.", None)], do=["set:met_finn"]),
        "hub": N([("flag:dragonslayer", "The Dragonslayer! I've written you a ballad - forty-two verses, "
                                        "you'll love it."),
                  (None, "Back for another tune?")],
                 [O("Sing about the dragon.", "song1"),
                  O("Sing about Eldmoor.", "song2"),
                  O("Sing the Dragonslayer's ballad.", "song3", if_="flag:dragonslayer"),
                  BYE]),
        "song1": N("♪ The Ash-Wing came from the northern snow,\n  with eyes like coals and a heart of woe.\n"
                   "  He took the sheep, he burned the hay,\n  and none could drive the beast away... ♪",
                   [O("Applaud.", "hub", do=["play_song:dragon"])]),
        "song2": N("♪ Oh Eldmoor town on the river bend,\n  where the rooftops rise and the alleys wend,\n"
                   "  the runners leap from tile to tile,\n  and Greta's ale will make you smile! ♪",
                   [O("Applaud.", "hub", do=["play_song:town"])]),
        "song3": N("♪ Up the stair where the brave men fell,\n  climbed a runner none could tell,\n"
                   "  four great towers, bolts of steel,\n  and the Ash-Wing fell to Eldmoor's heel! ♪",
                   [O("Bow.", "hub", do=["play_song:victory"])]),
    },
}

DIALOGUES["pip"] = {
    "entry": [("quest:kite=2", "kite_done"), ("quest:kite=1", "kite_wait"), ("quest:kite=3", "after"),
              (None, "intro")],
    "nodes": {
        "intro": N("*sniff* My kite... the wind took it and now it's stuck on the tavern roof. Mum says I'm "
                   "not allowed to climb. Can you get it? Please?",
                   [O("I'll get your kite.", None, do=["quest:kite:stage=1"]),
                    O("Sorry, I'm busy.", None)]),
        "kite_wait": N("It's on Greta's tavern roof! The red one, by the market. Hurry, before a bird takes "
                       "it!", [O("On my way.", None)]),
        "kite_done": N("MY KITE! You got it! You're the best! Here - my lucky marble, and all my savings! "
                       "Fifteen whole pennies!",
                       [O("Thanks, Pip.", "after", do=["take:kite", "quest:kite:stage=3", "gold:15",
                                                     "give:lucky_marble"])]),
        "after": N("When I grow up I'm gonna run on the rooftops just like you!", [BYE]),
    },
}

DIALOGUES["guard"] = {
    "entry": "start",
    "nodes": {
        "start": N([("quest:main>=8", "You... you killed the dragon? Gods. I'll never complain about night "
                                      "watch again."),
                    (None, "Move along, citizen. Captain Hilde handles the questions round here.")], [BYE]),
    },
}

DIALOGUES["guard_north"] = {
    "entry": "start",
    "nodes": {
        "start": N([("quest:main>=7", "Lord's orders - the gate's open for you. Rather you than me."),
                    (None, "The north gate stays shut by order of Lord Aldric. Beyond it lies the Dragonspire. "
                           "Nobody goes up there.")],
                   [O("What's up there?", "what", if_="quest:main<7"), BYE]),
        "what": N("The old fortress on the crags. The beast nests there. You can see the smoke some nights.",
                  [BYE]),
    },
}

DIALOGUES["farmer"] = {
    "entry": "start",
    "nodes": {
        "start": N([("quest:main>=8", "The dragon's dead! My sheep can graze in peace! Bless you!"),
                    (None, "That dragon took six of my sheep last month. Six! If you're going after the beast, "
                           "give it a kick from Hobb.")],
                   [O("How's the harvest?", "harvest"), BYE]),
        "harvest": N("Wheat's good this year. If the dragon doesn't burn it first. The windmill's west of "
                     "here, if you need flour.", [BYE]),
    },
}

DIALOGUES["villager"] = {
    "entry": "start",
    "nodes": {
        "start": N([("quest:main>=8", "Our hero! Everyone's talking about you!"),
                    ("quest:main>=7", "They say you're going up the Dragonspire. Are you mad?"),
                    (None, "Good day to you! Have you seen the freerunners leaping over the rooftops? "
                           "Madness, I say.")],
                   [O("Any news?", "news"), BYE]),
        "news": N("Greta at the tavern knows all the gossip. And Mirela in the market has wares from far "
                  "away, if you've coin.", [BYE]),
    },
}

DIALOGUES["monk"] = {
    "entry": "start",
    "nodes": {
        "start": N("Pax vobiscum, child. Sister Maeve tends the chapel. If you are wounded, she will help you.",
                   [O("Thank you, Brother.", None)]),
    },
}

DIALOGUES["miller"] = {
    "entry": "start",
    "nodes": {
        "start": N([("quest:main>=8", "No more dragon! I'll rebuild my barn bigger than ever!"),
                    (None, "The dragon burned my barn to cinders. Still, the mill turns. Climb the sails if "
                           "you like - everyone else's children do.")],
                   [BYE]),
    },
}


DIALOGUES["reeve"] = {
    "entry": "start",
    "nodes": {
        "start": N([("quest:main>=8", "You did it! The whole village danced till dawn, and I am told I danced too. "
                                      "Lower Eldmoor will not forget you."),
                    (None, "Welcome to Lower Eldmoor - what the wyrm has left of it. I am Oswin, the reeve. I count "
                           "the sheaves, settle the quarrels and, lately, put out the fires.")],
                   [O("What happened here?", "attack", if_="quest:main<8"), O("Tell me about the village.", "village"),
                    O("Tell me about the farms.", "farms"), BYE]),
        "attack": N("It came at harvest, out of a clear sky. Two cottages by the bridge went up like straw - they "
                    "were straw. We passed buckets from the river all night. Nobody died. Next time, who knows?",
                    [O("There won't be a next time.", "start")]),
        "village": N("Older than the town, whatever Lord Aldric says. The green, the maypole, The Plough - best ale "
                     "south of the river - and a barn big enough to play hide and seek in for a week.",
                     [O("I'll have a look around.", "start")]),
        "farms": N("Wheat and barley west and south, flax and corn out east, sheep wherever they please. Walk through "
                   "the crops if you must, but mind the hedges: hop them, don't flatten them.",
                   [O("Understood.", "start")]),
    },
}

DIALOGUES["granny"] = {
    "entry": "start",
    "nodes": {
        "start": N([("quest:main>=8", "So that's what a dragonslayer looks like. I thought you'd be taller. Come here "
                                      "and let me pinch your cheek."),
                    (None, "Sit down, child, you make me tired just standing there. Ninety-one harvests I've seen "
                           "from this green, and never a bird that size.")],
                   [O("Any advice, Granny?", "advice"), BYE]),
        "advice": N("Hedges are for hopping, ponds are for falling in, and dragons sleep on what they love best. "
                    "And eat something. You're all elbows.", [O("Yes, Granny.", None)], do=["heal:25"]),
    },
}

DIALOGUES["angler"] = {
    "entry": "start",
    "nodes": {
        "start": N([("quest:main>=8", "The fish are back. They always know. Well done, friend."),
                    (None, "Not so loud! There's an old carp in here. Forty years we've been at it, him and me.")],
                   [O("Who's winning?", "carp"), BYE]),
        "carp": N("He is. But I've got a good feeling about today.", [O("Good luck.", None)]),
    },
}

DIALOGUES["child"] = {
    "entry": "start",
    "nodes": {
        "start": N([("quest:main>=8", "You're the DRAGONSLAYER! Can I hold the sword? Please? Just for a bit?"),
                    (None, "We're practising for the harvest dance! Granny Moll says we go too fast. There's no such "
                           "thing as too fast!")],
                   [O("Carry on!", None)]),
    },
}

DIALOGUES["alewife"] = {
    "entry": "start",
    "nodes": {
        "start": N([("quest:main>=8", "Your money's no good here, Dragonslayer. Not today, not ever."),
                    (None, "Welcome to The Plough! Low beams, strong ale. Mind both.")],
                   [O("A small one, please.", "ale"), O("Heard anything?", "gossip"), BYE]),
        "ale": N("There you go, love. Puts the spring back in your knees.", [O("Cheers!", None)], do=["heal:60"]),
        "gossip": N("Children hide all sorts in the tithe barn. Bartle found a gold coin up on the hay and I've "
                    "not heard the end of it since.", [O("Interesting...", "start")]),
    },
}

DIALOGUES["carpenter"] = {
    "entry": "start",
    "nodes": {
        "start": N([("quest:main>=8", "No more burnt roofs! I may have to learn to build something else. Boats, perhaps."),
                    (None, "Two cottages to raise before the frost, and me with one good saw. If you see that dragon, "
                           "tell it from me: oak doesn't grow on trees. Well. You know what I mean.")],
                   [O("I'll pass it on.", None)]),
    },
}

DIALOGUES["shepherd"] = {
    "entry": [("quest:flock=2", "home"), ("quest:flock=1", "wait"), (None, "start")],
    "nodes": {
        "start": N([(("quest:flock=0", "quest:main>=8"), "They sleep through the night now, and so do I. Nearly. Forty-one, "
                                                         "forty-two... no. No."),
                    ("quest:main>=8", "All my sheep, all night, all accounted for. You can't know what that means. "
                                      "Thank you."),
                    ("quest:flock=3", "Forty-five, every morning. I count them twice, just because I can."),
                    (None, "Don't run at them, they scatter. Then I have to start counting again.")],
                   [O("Are some missing?", "missing", if_="quest:flock=0"),
                    O("How many has the dragon taken?", "taken", if_="quest:main<8"), BYE]),
        "missing": N("Three. They bolted when it came over the village, clean through the gap in the wall. They'll be standing "
                     "about in the lanes, my red mark on their backs, too stupid to come home. And I can't leave the rest.",
                     [O("I'll bring them home.", "how", do=["quest:flock:stage=1"]), O("I'm sorry, not now.", None)]),
        "how": N("Then listen, runner, for this is one thing you can't do running. A sheep walks away from you. So get behind it, "
                 "and *walk*. Close to the wall it will see the gap and think it was its own idea.",
                 [O("Behind it, and slowly.", None)]),
        "wait": N("Behind them, and slowly. If they scatter, stand still until they've forgotten you. That takes no time at all.",
                  [O("I'll find them.", None)]),
        "home": N("Forty-three, forty-four, forty-five. All of them. I thought I'd never say that number again. Take this, and "
                  "don't argue. And look: they're not afraid of you any more.",
                  [O("Glad to help.", "start", do=["quest:flock:stage=3", "gold:35", "give:bread"])]),
        "taken": N("Nineteen since spring. It carries them up north, over the pass. There's a gate at the foot of it "
                   "now, as if a gate ever stopped a thing with wings.", [O("I'm sorry.", "start")]),
    },
}

DIALOGUES["farmhand"] = {
    "entry": "start",
    "nodes": {
        "start": N([("quest:main>=8", "We can work without watching the sky. First harvest in years I've not had a stiff "
                                      "neck. Bless you!"),
                    ("quest:main>=4", "They say you're after the dragon. Then you're after our harvest supper too, "
                                      "for there'll be a place laid for you."),
                    (None, "Can't stop long, the light won't wait. If you hear wings, get under a roof - and not a "
                           "thatched one.")],
                   [O("Which way to the town?", "way"), O("Good harvest!", None)]),
        "way": N("Follow any lane to the river and look for the walls. Four bridges, three gates. The fourth gate "
                 "goes north, and nobody goes north.", [O("Thanks.", None)]),
    },
}

DIALOGUES["lowfolk"] = {
    "entry": "start",
    "nodes": {
        "start": N([("quest:main>=8", "It's really gone? I keep looking up. I suppose I'll stop, one day."),
                    (None, "You're from up in the town? Then you'll have seen the smoke. It's quieter down here, "
                           "as a rule.")],
                   [O("Were you here when it came?", "came", if_="quest:main<8"), BYE]),
        "came": N("Everybody was. I hid in the tithe barn with eleven children and a goat. The goat was the calm one.",
                  [O("Stay safe.", None)]),
    },
}

DIALOGUES["odile"] = {
    "entry": "start",
    "nodes": {
        "start": N([("quest:main>=8", "The Dragonslayer, in my library! I'm already binding a volume about you."),
                    (None, "Welcome to the library of Eldmoor. Quiet feet, please - even yours, runner.")],
                   [O("What do you have on dragons?", "dragons"), O("Tell me about the new quarter.", "quarter"), BYE]),
        "dragons": N("One line, underlined twice: 'A bolt to a flying wyrm brings it down; a bolt to a grounded wyrm "
                     "merely annoys it.' Shoot while it flies.", [O("Useful. Thank you.", "start")]),
        "quarter": N("It grew up outside the old east wall when the wool trade came. The arches were cut so nobody "
                     "had to walk around. Every door is open here - Eldmoor folk have nothing to hide.",
                     [O("Good to know.", "start")]),
    },
}

DIALOGUES["bertram"] = {
    "entry": "start",
    "nodes": {
        "start": N("The Weary Runner, finest inn east of the old wall! Greta will tell you otherwise. Greta is wrong.",
                   [O("Could I rest by the fire?", "rest"), O("Any gossip?", "gossip"), BYE]),
        "rest": N("Sit, sit. Nobody chases dragons on tired legs.", [O("Much better.", None)], do=["heal:100"]),
        "gossip": N("Folk drop coins all over their houses, then blame the cat. Nobody would mind if a runner tidied "
                    "up a little.", [O("Interesting...", "start")]),
    },
}

DIALOGUES["nell"] = {
    "entry": "start",
    "nodes": {
        "start": N([("quest:main>=8", "For you? Bread's free for life!"),
                    (None, "Careful, that hearth is hot! Loaves go to Mirela's stall in the old market, if you're "
                           "hungry.")],
                   [O("It smells wonderful.", None)]),
    },
}

DIALOGUES["newfolk"] = {
    "entry": "start",
    "nodes": {
        "start": N([("quest:main>=8", "It's you! The one who felled the Ash-Wing!"),
                    (None, "Morning! New to this side of the wall? The library's across the court, the inn and the "
                           "bakery are by the east gate.")],
                   [O("Can I look inside the houses?", "houses"), BYE]),
        "houses": N("Of course. Doors stand open all over town. Wipe your boots.", [O("I will.", None)]),
    },
}


def validate(state_cls) -> list[str]:
    """Return a list of problems in the dialogue data (unknown nodes, bad syntax)."""
    problems = []
    for tid, tree in DIALOGUES.items():
        nodes = tree["nodes"]
        entry = tree.get("entry", "start")
        targets = [entry] if isinstance(entry, str) else [nid for _, nid in entry]
        for nid, node in nodes.items():
            for o in node.get("options", ()):
                nxt = o.get("next")
                if isinstance(nxt, list):
                    targets += [n for _, n in nxt]
                elif nxt is not None:
                    targets.append(nxt)
            if node.get("next") is not None:
                targets.append(node["next"])
        for t in targets:
            if t not in nodes:
                problems.append(f"{tid}: unknown node {t!r}")
    for npc in CAST:
        if npc[6] not in DIALOGUES:
            problems.append(f"{npc[0]}: no dialogue {npc[6]!r}")
        if npc[5] not in STYLES:
            problems.append(f"{npc[0]}: no style {npc[5]!r}")
    return problems
