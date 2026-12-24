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
- **Sites**: a dozen burning roofs, and eight more that catch one by one as the number rises, so that the town itself
  shows how bad it is; so do the sky and the haze, which redden with it. They hurt to touch. *E* at a well, fountain or water butt fills
  the bucket, *E* at a fire empties it on the flames. A hard landing or a hit spills it, so roll. Wet thatch does not
  catch again for a minute, or carrying water would be pointless.
- **People**: six on roofs, marked on the compass with the way up, crates and all. Each is a problem of its own
  (`rescues.py`): Greta will not walk through fire, so the flames on her roof have to be out first; Finn wants his
  lute, which slid down to the next roof; Brother Anselm rings the bell until the farms have heard, and so has she;
  Old Tomas has to be carried all the way to the chapel, and talks; the bakery roof gives way half a minute after somebody has come for Nell (running past does not count), and if it
  falls she is inside, under the beams; Rosalind jumps once the hay cart has been pushed below her, and
  burning hay lies in its way.
- **Her runs**: every ten seconds or so she roars and a glowing stripe across the roofs shows where the fire will
  fall. Leave the stripe or get under a roof.
- With all six safe the town forms bucket chains. Pip is missing: he is on top of the keep with his kite. He has tied
  scraps of red cloth along his way up: the chapel's scaffolding, the town walls, the roof of the hall. She burns every
  place one stops at, always across the way, so that going on is the way out. Each scrap is a checkpoint.

### II. The Quiet Hour

Smoke, embers, everybody awake. Ten people have something to say: Bram and Hilde want her dead, Sister Maeve and
Granny Moll do not, Mirela knows what an egg is worth, Tomas knows that a charging dragon cannot turn. Hilde opens the
north gate when the player is ready.

### III. The Ashen Pass

Cindrath flies up and down over the road, low enough to be seen; a beam from her eyes and a ring of light on the ground
show where she is looking. Often she turns back half-way, so letting the light go by once is not always enough. Wardens'
shelters (stone roofs over the road) hide the player. In the ring without a roof an eye fills; when it is full she lands
six to fourteen metres ahead, before the next roof if there is room, and bars the road: whoever comes near is thrown back,
and a stripe glows for a second before she burns it. She goes when nobody has been in sight for four seconds, or at once
if someone under a roof hums. Where there is no room to land (the last few metres) she throws fire instead. Each shelter is a checkpoint, and no two are alike: the second has lost half its roof, the fourth comes down nine
seconds after one steps under it, and before it the road has a gap to jump. Under a roof one can hum to the egg, once,
and it will not knock for sixteen seconds: hum, wait for the light to pass, go. At every stop the wardens who stole
the egg scratched a line on a stone. They wrote them coming down, so the player reads the theft backwards and ends
with the small grey one who watched. Mirela's cloak makes the light a third narrower and gives half as much time again in
it, and shows on the arms. The egg slows the player to four fifths of walking speed and she recognises them in about half
a second. (Played by bots: of twenty that never stopped sixteen died on the way; those that hid and hummed all came
through, though one died once.)

### IV. Father's Bones

The crater, with Vyrmathax' skeleton in it. The ballistae are burnt.

- She will not fight somebody who holds the egg, and will not believe them either: she has seen one held up beside a
  sword before. It has to be laid down in the last shelter first.
- She circles, throws fire, then lands at the edge and **aims**: a stripe on the ground follows the player, then
  locks, then she charges along it. The stripe turns gold when it runs into a tower.
- Step aside with a tower behind you and she hits it: the tower breaks down to a stump and she lies dazed. Strike.
- Stumps still stop her, so there is always a way to win. Small pillars do not, they shatter.
- On a tower's top she breathes at you instead. Nobody wins by standing still.
- She throws the hero off after 200 damage, so it takes four falls. Each makes her faster; after the second she
  charges twice in a row. Once hurt she also burns a stripe or two across the crater before she lands, as she did in
  the town.
- Once, when she is hurt, the egg knocks down the road and she stops to listen. Wait and she fights with half a heart
  from then on; strike and she will not stop again. Both endings remember which it was. While she listens there is a
  pale light on her, everything but words leaves the screen, and the hero's eyes go to her as soon as the mouse rests.
- At 0 she cannot rise. There is no question on the screen: walk back for the egg and set it down before her, or raise
  the sword and let it fall. Both take two deliberate acts and can be broken off after the first.

### Afterwards

From the quiet hour on the town shows where it burned: charred roofs, fallen beams, soot, the bakery if it fell, and
the straw dragon she crushed. Three days later half of it is mended. After *Mercy* there is dancing, and two halves of
a shell beside Pip. After *Vengeance* the straw is still there, Finn does not play, and the egg is back by the fire of
the great hall, where one can knock on it and be answered. It will not open: that takes a dragon's breath.

The same place in the first game holds a covered basket. Lift the cloth and Aldric changes the subject.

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
- `flames.py`: how a fire is put together from pictures. Smoke is a picture one can see through (`blend="soft"`).
- `blaze.py`: sites, bucket, people, the number. Pure logic. `rescues.py`: what each of the six needs.
- `vengeance.py`: the tale itself: chapters, world changes, markers, HUD, saving. `Game.tale` is `None` in the first
  game; where the two differ the game asks the tale.
- `vengeance_story.py`: people and words. `vengeance_scenes.py`: the three cutscenes, on the existing stage.

## Not in it

No new map, no new weapons, no difficulty setting, no third ending.
