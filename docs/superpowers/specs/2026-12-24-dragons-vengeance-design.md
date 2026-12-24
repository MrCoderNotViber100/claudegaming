# Dragon's Vengeance

The player asked for a second game mode, "Dragon's Vengeance", after the original game is completed: a storyline in
which another, younger dragon takes revenge on Eldmoor, with 3 cutscenes, engaging gameplay and a meaningful
narrative. No questions; every decision below is the builder's.

## What it is about

The first game never says why Vyrmathax came. This one does: four winters ago Eldmoor's wardens took an egg from his
nest. He was not hunting, he was looking for his child. The hero killed a father.

**Cindrath, Daughter of Ash** watched it happen. A year later, on the night the town celebrates the killing, she comes
to do to Eldmoor what Eldmoor did to her. She takes Pip. The hero carries the stolen egg up the mountain to meet her,
beats her, and then has to decide what the sword is for. Revenge is how both sides got here; the last choice is
whether it goes on.

The two endings mirror each other. **Mercy**: the egg is set down, it hatches, Cindrath gives Pip back and goes north
with the little one; Eldmoor stops burning straw dragons. **Vengeance**: the sword falls, the hero brings Pip home and
nobody cheers; that winter, in the dark of the keep, something taps from inside an egg.

## Shape

| | Time | What you do | What is new about it |
|---|---|---|---|
| Cutscene 1 | dusk | the feast, the song, one star that does not go out | |
| I. The Night of Fire | night | get six people off burning roofs, put fires out, dodge her runs | routes over the roofs against a spreading fire |
| Cutscene 2 | | she takes Pip; Aldric confesses; the empty nest, four winters ago | |
| II. The Quiet Hour | before dawn | hear what people want of you; leave when ready | the town argues about the ending |
| III. The Ashen Pass | before dawn | carry the egg from shelter to shelter while she searches the road | staying unseen |
| IV. Father's Bones | first light | make her charge into the towers | no ballistae: footwork, not marksmanship |
| Cutscene 3 | sunrise | the choice, one of two endings | |

About 15 to 25 minutes. Every chapter plays differently from the others and from the first game's fight.

### I. The Night of Fire

- **The blaze**: a number from 0 to 100, shown as a bar. It grows with every burning site. At 100 the town is lost and
  the chapter restarts from the last rescue with the blaze at 50. Saving somebody or dousing a site lowers it.
- **Sites**: about ten fires on roofs and at doors. They hurt to touch. *E* at a well, fountain or water butt fills
  the bucket, *E* at a fire empties it on the flames. A hard landing or a hit spills it, so roll. Wet thatch does not
  catch again for a minute, or carrying water would be pointless.
- **People**: six on roofs, marked on the compass. *E* brings them down.
- **Her runs**: every ten seconds or so she roars and a glowing stripe across the roofs shows where the fire will
  fall. Leave the stripe or get under a roof.
- With all six safe the town forms bucket chains. Pip is missing: he is on top of the keep with his kite. Climb.

### II. The Quiet Hour

Smoke, embers, everybody awake. Ten people have something to say: Bram and Hilde want her dead, Sister Maeve and
Granny Moll do not, Mirela knows what an egg is worth, Tomas knows that a charging dragon cannot turn. Hilde opens the
north gate when the player is ready.

### III. The Ashen Pass

Cindrath flies up and down over the road; a ring of light on the ground shows where she is looking. Wardens' shelters
(stone roofs over the road) hide the player. In the ring without a roof an eye fills; when it is full she throws
fire. Each shelter is a checkpoint. The egg slows the player to four fifths of walking speed, she recognises them in
about half a second, fires four shots and lingers where she saw them. (Played by bots: running through costs a third
to half of one's health, going from roof to roof costs none and takes three to four times as long.)

### IV. Father's Bones

The crater, with Vyrmathax' skeleton in it. The ballistae are burnt.

- She circles, throws fire, then lands at the edge and **aims**: a stripe on the ground follows the player, then
  locks, then she charges along it. The stripe turns gold when it runs into a tower.
- Step aside with a tower behind you and she hits it: the tower breaks down to a stump and she lies dazed. Strike.
- Stumps still stop her, so there is always a way to win. Small pillars do not, they shatter.
- On a tower's top she breathes at you instead. Nobody wins by standing still.
- She throws the hero off after 200 damage, so it takes four falls. Each makes her faster; after the second she
  charges twice in a row. Once hurt she also burns a stripe or two across the crater before she lands, as she did in
  the town.
- At 0 she cannot rise. A question, two answers, no way to pick one by accident.

## Rules of the mode

- **Unlock**: finishing the first game writes `profile.json`; a save in which the dragon is dead counts too, so people
  who finished before this version need not do it again. A new game does not lock it.
- **Start**: from the title screen, or straight from the first game's credits.
- **Carried over** from the main save: gold, food and tonics, the blessing, the salve. Otherwise a fair default.
- **Saves**: its own slot. The first game's save is never written by this mode.
- **After the end**: the title screen remembers which endings have been seen.

## How it is built

- `light.py`: the light of day, night, before dawn, sunrise. The renderer tints outdoor textures and sprites once, not
  per frame, so night costs nothing; rooms stay warm. `build_sky` gets a night version with stars and moon.
- Two new decals: `Stripe` (a warning on the ground) and `Glow` (firelight that warms walls and ground).
- `cindrath.py`: the young dragon. It is a `Dragon` with its own size and hide and one of three minds: `Raid`, `Watch`
  and `Duel`. Pure logic, no pygame.
- `blaze.py`: sites, bucket, people, the number. Pure logic.
- `vengeance.py`: the tale itself: chapters, world changes, markers, HUD, saving. `Game.tale` is `None` in the first
  game; where the two differ the game asks the tale.
- `vengeance_story.py`: people and words. `vengeance_scenes.py`: the three cutscenes, on the existing stage.

## Not in it

No new map, no new weapons, no difficulty setting, no third ending.
