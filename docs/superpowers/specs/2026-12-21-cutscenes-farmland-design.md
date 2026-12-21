# Bigger nest, cutscenes, farmland and living villagers

The player asked for: a bigger dragon's nest for the boss fight; a cutscene at the start (the dragon attacks
the village) and at the end (the hero pulls the sword out of the dragon, then looks upon a grateful village);
a larger village with large swaths of farmland around it; animated villagers; and any bugs met on the way fixed.
All design decisions below are the builder's.

## World (232 x 180 cells, was 176 x 128)

Every coordinate of the old town keeps its meaning, so old saves, quests and routes stay valid. The map grows
east and south only.

- **Lair** (`lair.py`): the arena moves to the north-east corner, centre (170.5, 31.5), radius 19 (was 11: three times
  the floor). Six ballista towers stand in a ring at 12.5 m, so towers stay as close together as before while the
  middle opens up. Broken pillars and boulders give cover. The nest itself is a raised mound at the north edge with a
  woven rim, eggs, bones and a hoard; the dragon sleeps in it. The Ashen Pass climbs from the north gate along the
  mountains to the arena's west side. Cliffs around it cannot be climbed.
- **Lower Eldmoor** (`farmland.py`): an open village south of the river: a street, a green with pond and maypole,
  about 20 cottages, a tithe barn, an alehouse. Two cottages are burnt out from the dragon's attack.
- **Farmland** (`farmland.py`): fields south, east and west of the town behind hedges and dry-stone walls, farmsteads
  with barns, an orchard, pastures with animals. A west gate leads to the western fields; lanes join everything in a loop.
- **Standing crops**: `World.crop` holds the height of a crop that people can wade through. `heights` includes it
  (so it is drawn and casts shadows), physics subtracts it.
- View distance 46 -> 64 m.

## People

- `npc_anim.py`: actions as pure pose functions (idle, walk, run, talk, wave, cheer, hoe, scythe, sow, hammer, sweep,
  strum, carry, drink, pray, sit, cower, pull_sword, raise_sword ...). `npc_art.py` draws any pose from front, back
  and side; frames are made on demand and cached.
- Townsfolk get a job they do when they are not walking or talking; farmhands and villagers are added; a few animals.
- After the dragon's fall the town cheers.

## Cutscenes (`cutscene.py`, scripts in `cutscenes.py`)

A cutscene is a scene with its own camera, actors, dragon puppet, particles and captions. It never touches the
simulation, so skipping (Space, Enter, Esc or click) at any moment is safe. Letterboxed, fades between shots.

- **Opening** (New Game only): harvest in the fields -> the village at work -> the dragon comes over the roofs -> cottages burn
  and people run -> it flies home -> the hero walks up the south road, and the camera becomes their eyes.
- **Ending** (after the dragon dies): the dragon lies in its arena with the sword in it -> the hero grips it, pulls it free and
  raises it -> the hero stands on the keep steps over a cheering square -> credits. Play resumes in the square.

## Bugs to fix on the way

Dragon wounds and the fight are lost on save/load; the victory screen can stack; anything else found.
