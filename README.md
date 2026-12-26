# Dragonspire: Rooftops of Eldmoor

A medieval first-person **parkour simulator** written in Python with **pygame**. A custom
**ray-casting engine** (a numpy-vectorized heightmap raycaster) renders it in 3D.
The dragon **Vyrmathax, the Ash-Wing**, burns the village below the walls of Eldmoor, and you
arrive the morning after. Run across the rooftops of the town and talk to its people. Climb
towers, chase collectibles and race Master Wren's time trial. In the end you climb the
Dragonspire and slay the dragon. Then its daughter comes for you, in a second story:
**Dragon's Vengeance**, which can also be played on its own from the start.

Everything you see and hear is generated in code: textures, sprites, the dragon, the
music and the sound effects. There are no asset files.

![Title screen](docs/screenshots/01_title.png)

## Run it

```bash
pip install -r requirements.txt
python main.py
```

`python -m dragonspire` works too. You need Python 3.10+, pygame 2 and numpy. The game
runs without a sound device. It saves automatically to `~/.dragonspire` (or the folder
named by `$DRAGONSPIRE_HOME`).

## Controls

| Key | Action |
|-----|--------|
| W A S D | move |
| Mouse | look (click the window to capture the mouse) |
| Space | jump; jump at a ledge to grab and climb it; jump again off a wall to wall-jump |
| Shift | sprint (uses stamina); sprint along a wall in mid-air to wall-run |
| Ctrl / C | crouch; slide while sprinting; roll just before a hard landing |
| E | talk, interact, ring the bell, fire a ballista |
| Left click / F | swing your sword |
| Q | drink a restorative |
| R / X | in a race: start again / give up |
| J / M / I (Tab) | quest log / map / inventory |
| Esc | pause menu (settings, controls, save, quit) |
| Space / Enter / Esc / click | skip a cutscene |
| F3 / F11 | FPS counter / fullscreen |

## What's in it

**A 3D world from a heightmap.** Every cell of the 232 × 180 m map has a height, a wall
material and a roof material, and cells can be hollow, with a floor and a ceiling. From that
the raycaster draws streets, houses you can walk into, tall towers, city walls and the
mountains behind them, in true perspective however far you look up or down. It adds sun
shadows, fog, a sky with clouds, billboard sprites with depth testing, decals and particles.

**Speed.** Whole matrices of rays are followed at once and colours are mixed as packed
integers, so plain Python and numpy draw a frame in about 11 ms
at Medium quality on a single 2020s server core. Settings has the quality (Low, Medium, High, Ultra) and the frame rate
limit (60 to unlimited); F3 shows the current rate.

![Rooftops](docs/screenshots/02_rooftops.png)

**Parkour.** Sprint, jump, climb ledges, vault low walls, wall-run, wall-jump and
wall-kick, slide and roll. Stamina limits sprinting, and long falls hurt unless you roll.
The game teaches each move when it would help (Settings has a switch for these hints).

**Open doors.** Every house can be entered, in the town and in the village: about seventy, with hearths,
beds and tables, and also the keep's great hall, the chapel, the tavern, the forge, the library, the inn and
the bakery. There are coins to find indoors too.

![Inside the tavern](docs/screenshots/08_tavern.png)

**Cutscenes.** A new game opens with the harvest, a maypole dance and then the dragon, which
sets the village alight and sends everyone running. When you have killed it, you draw
Dragonbane out of its skull and come home to a village that has turned out to thank you. Both are
played by the game's own engine, in the same world you walk in, and both can be skipped.

![The attack](docs/screenshots/12_opening.png)
![The road out of the village](docs/screenshots/13_flight.png)

**People to talk to.** Fifty townsfolk and villagers go about their day and stop to talk. They
reap with scythes, hoe, sow, hammer, sweep, fish, chop wood, carry sacks, feed hens, dance and
sleep on benches, each with their own movements. They have branching dialogue with portraits and
they remember what you did. Mirela the travelling
merchant runs a shop. Lord Aldric, Bram the smith, Sister Maeve, Captain Hilde, Greta at
the tavern, Finn the bard, Pip and the rest all have something to say.

![Dialogue](docs/screenshots/03_dialogue.png)

**A full UI.** It has a title screen, a pause menu, settings (volume, mouse sensitivity,
field of view, quality), a controls page, a quest log, a parchment town map, an inventory
and a shop. The HUD shows health, stamina, coins, a compass with objective markers, a
minimap, toasts and parkour call-outs.

![Map](docs/screenshots/04_map.png)
![The new quarter](docs/screenshots/09_new_quarter.png)

**Lower Eldmoor and its farmland.** South of the river lies a village around a green, with a
maypole, a well, a duck pond and an alehouse. Around it and around the town spread twenty-eight
fields: standing wheat and barley you can wade through, half-cut harvest, cabbages, turned
earth, pasture and an orchard, with farmsteads, a tithe barn and two turning windmills. Cows,
sheep, pigs, hens and ducks graze and wander.

![Farmland](docs/screenshots/10_farmland.png)
![The village green](docs/screenshots/11_village_green.png)

**Eldmoor, a medieval town.** Two walled quarters are joined by arches through the old east
wall. The town has a keep, a fountain court, a library, a market, a chapel with a bell tower,
a forge, a tavern and a guild yard, with a river, a stone circle and watchtowers outside the
walls. It has five quest lines:

- **The Ash-Wing** (main quest): prove yourself on the rooftops and find three dragon
  scales on the town's high places. Bram forges *Dragonbane* from them, and then you
  face the dragon.
- **Haunted Towers**: touch the tops of the four corner towers of the old town's wall.
- **The Silent Bell**: climb the bell tower and ring the bell.
- **The Scholar's Pages**: recover Old Tomas's five pages from the rooftops.
- **Pip's Kite**: fetch the kite from the tavern roof.
- **Edda's Strays**: walk three stray sheep home to their pasture. Run, and they scatter.

Coins are scattered over the roofs. **Master Wren's Rooftop Run** is an 11-banner time
trial with gold, silver and bronze medals. A procedural soundtrack plays throughout, with
footsteps, wind that rises with your height, birdsong and bells.

![Rooftop Run](docs/screenshots/05_rooftop_run.png)

**The dragon.** Vyrmathax is a small 3D model, posed and drawn afresh for every frame: it
breathes in its sleep, beats its wings, banks into turns, rears back before it bites and
collapses when it is shot down. It sleeps in its nest of bones and gold, in a crater 38 m
across at the end of the Ashen Pass, until you walk in. Then it takes to the air and circles, hurling fireballs and diving to breathe
fire. Man the **ballistae** on the five towers to shoot it down. While it lies stunned,
run in and strike its **head** with your sword (double damage). Hit it hard enough and it
throws you off and fights on the ground, with bites, tail sweeps and fire breath. On its feet
its scales turn the blade, so it has to be shot down again, and it remembers where the bolt came
from: that ballista burns, and you need another tower. Below
35% health it becomes enraged and the lava rises. Kill it to free Eldmoor.

![Drawing the sword](docs/screenshots/14_sword.png)
![A grateful village](docs/screenshots/15_grateful_village.png)

![Dragon in flight](docs/screenshots/06_dragon_ballista.png)
![Fire breath](docs/screenshots/07_dragon_breath.png)

Tips: a fire salve cuts fire damage by 40%. Old Tomas gives you one and Mirela sells them. Lava burns and fireballs leave
burning ground. If you fall, you rise again at the arena gate, and the dragon keeps its
wounds.

## Dragon's Vengeance

The second tale can be played from the outset: choose it on the title screen (or press V in the
credits of the first). It takes place after the first story and gives its ending away.

A year later the town is dancing round a straw dragon when one of the stars turns out not to be
a star. **Cindrath, Daughter of Ash**, saw what happened to her father, and what Eldmoor took
from his nest before that. She has come to do to the town what the town did to her.

- **The Night of Fire.** Six people are stuck on the roofs and the fire is spreading. Each of them
  needs something else: one will not walk through flames, one is too old to climb, one stands on
  a roof that is giving way, one will not stop ringing the bell. Carry water: the worse it gets, the
  more roofs catch. And get off the ground that glows, because that is where her fire falls next.
  Then somebody asks where the smallest of them is, and there is one more climb to make.
- **The Quiet Hour.** Smoke, embers, and a town that cannot agree on what you should do. Everyone
  has something to say about it, and some of them know how to fight her.
- **The Ashen Pass.** Carry something fragile up the mountain while she searches the road for
  you. Move from shelter to shelter, not all of which can be trusted, and keep out of the light of
  her eyes: if she sees you she comes down in your way, and nobody gets past her.
  The people who came this way before you left something to read.
- **Father's Bones.** The ballistae are ash. Stand in front of a tower, let her charge, and be
  somewhere else when she arrives. She may stop, once. What you do then is up to you.

It has three cutscenes, its own save, a night with stars and firelight, a town that shows where
it burned, and two endings. You choose with your hands, not from a menu, and the title screen
remembers which ending you have seen.

![The night of fire](docs/screenshots/16_night_of_fire.png)
![The Ashen Pass](docs/screenshots/17_ashen_pass.png)
![Father's bones](docs/screenshots/18_fathers_bones.png)

## Project layout

| Module | What it does |
|--------|--------------|
| `dragonspire/renderer.py` | the numpy raycaster: exact perspective, light, fog, decals, particles |
| `dragonspire/visibility.py` | what can be seen from where: all rays through the height map at once |
| `dragonspire/sprites.py` | billboards: people, trees, props, drawn together from one atlas |
| `dragonspire/world.py`, `worldgen.py` | the height/material map and the town of Eldmoor |
| `dragonspire/farmland.py`, `landscape.py`, `lair.py` | the village and fields, scenery shared by all, the dragon's nest |
| `dragonspire/player.py` | first-person physics and every parkour move |
| `dragonspire/flock.py` | the shepherdess's strays and how to drive them |
| `dragonspire/lessons.py` | hints on the moves, each when it would help and never to somebody who knows it |
| `dragonspire/npc.py`, `dialogue.py`, `story.py` | townsfolk, the dialogue engine and all the dialogue |
| `dragonspire/npc_anim.py`, `animals.py` | how people move at work and play; the livestock |
| `dragonspire/cutscene.py`, `cutscenes.py` | the stage, actors and camera; the opening and the ending |
| `dragonspire/state.py`, `quests.py`, `challenges.py` | game state, quests, collectibles, the Rooftop Run |
| `dragonspire/dragon.py`, `combat.py` | the dragon's behaviour, projectiles, ballistae, sword |
| `dragonspire/dragon_anim.py` | how the dragon moves: key poses and procedural motion |
| `dragonspire/vengeance.py`, `chapters.py` | Dragon's Vengeance: the tale and its four chapters |
| `dragonspire/cindrath.py`, `blaze.py`, `rescues.py` | the young dragon's three minds; the burning town; six people to bring down |
| `dragonspire/keepsakes.py` | something by the fire of the great hall |
| `dragonspire/vengeance_story.py`, `vengeance_scenes.py`, `vengeance_world.py` | its words, cutscenes and changes to the world |
| `dragonspire/light.py` | day, night, the hour before dawn and sunrise |
| `dragonspire/textures.py`, `npc_art.py`, `dragon_art.py`, `fx_art.py` | procedural art |
| `dragonspire/audio.py` | procedural sound effects and music |
| `dragonspire/ui/` | scenes, HUD, dialogue box, menus, weapon view |
| `dragonspire/game.py` | the game loop that ties it all together |

## Development

```bash
python -m pytest              # the whole test suite runs headless
python tools/readme_shots.py  # re-render the screenshots above
```
