# Dragonspire: Rooftops of Eldmoor

A medieval first-person **parkour simulator** written in Python with **pygame**. A custom
**ray-casting engine** (a numpy-vectorized heightmap raycaster) renders it in 3D.
Run across the rooftops of a walled medieval town and talk to its people. Climb towers,
chase collectibles and race Master Wren's time trial. In the end you climb the Dragonspire
and slay **Vyrmathax, the Ash-Wing**.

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
| J / M / I (Tab) | quest log / map / inventory |
| Esc | pause menu (settings, controls, save, quit) |
| F3 / F11 | FPS counter / fullscreen |

## What's in it

**A 3D world from a heightmap.** Every cell of the 176 × 128 m map has a height, a wall
material and a roof material, and cells can be hollow, with a floor and a ceiling. From that
the raycaster draws streets, houses you can walk into, tall towers, city walls and the
mountains behind them, in true perspective however far you look up or down. It adds sun shadows, fog, a sky with clouds,
billboard sprites with depth testing, decals and particles. Pick Low, Medium, High or Ultra
quality in Settings.

![Rooftops](docs/screenshots/02_rooftops.png)

**Parkour.** Sprint, jump, climb ledges, vault low walls, wall-run, wall-jump and
wall-kick, slide and roll. Stamina limits sprinting, and long falls hurt unless you roll.

**Open doors.** Every building in town can be entered: about forty houses with hearths, beds
and tables, the keep's great hall, the chapel, the tavern, the forge, the library, the inn and
the bakery. There are coins to find indoors too.

![Inside the tavern](docs/screenshots/08_tavern.png)

**People to talk to.** More than twenty townsfolk walk their routes and stop to talk. They have
branching dialogue with portraits and they remember what you did. Mirela the travelling
merchant runs a shop. Lord Aldric, Bram the smith, Sister Maeve, Captain Hilde, Greta at
the tavern, Finn the bard, Pip and the rest all have something to say.

![Dialogue](docs/screenshots/03_dialogue.png)

**A full UI.** It has a title screen, a pause menu, settings (volume, mouse sensitivity,
field of view, quality), a controls page, a quest log, a parchment town map, an inventory
and a shop. The HUD shows health, stamina, coins, a compass with objective markers, a
minimap, toasts and parkour call-outs.

![Map](docs/screenshots/04_map.png)
![The new quarter](docs/screenshots/09_new_quarter.png)

**Eldmoor, a medieval town.** Two walled quarters are joined by arches through the old east
wall. The town has a keep, a fountain court, a library, a market, a chapel with a bell tower,
a forge, a tavern, a guild yard, a river, a windmill, farms, a stone circle and
watchtowers. It has five quest lines:

- **The Ash-Wing** (main quest): prove yourself on the rooftops and find three dragon
  scales on the town's high places. Bram forges *Dragonbane* from them, and then you
  face the dragon.
- **Haunted Towers**: touch the tops of the four corner towers of the old town's wall.
- **The Silent Bell**: climb the bell tower and ring the bell.
- **The Scholar's Pages**: recover Old Tomas's five pages from the rooftops.
- **Pip's Kite**: fetch the kite from the tavern roof.

Coins are scattered over the roofs. **Master Wren's Rooftop Run** is an 11-banner time
trial with gold, silver and bronze medals. A procedural soundtrack plays throughout, with
footsteps, wind that rises with your height, birdsong and bells.

![Rooftop Run](docs/screenshots/05_rooftop_run.png)

**The dragon.** Vyrmathax is a small 3D model, posed and drawn afresh for every frame: it
breathes in its sleep, beats its wings, banks into turns, rears back before it bites and
collapses when it is shot down. It sleeps on its spire above a ruined arena until you walk in.
Then it takes to the air and circles the arena, hurling fireballs and diving to breathe
fire. Man the **ballistae** on the four towers to shoot it down. While it lies stunned,
run in and strike its **head** with your sword (double damage). Hit it hard enough and it
throws you off and fights on the ground, with bites, tail sweeps and fire breath. Below
35% health it becomes enraged and the lava rises. Kill it to free Eldmoor. Then the town
celebrates and the credits roll.

![Dragon in flight](docs/screenshots/06_dragon_ballista.png)
![Fire breath](docs/screenshots/07_dragon_breath.png)

Tips: a fire salve cuts fire damage by 40%. Old Tomas gives you one and Mirela sells them. Lava burns and fireballs leave
burning ground. If you fall, you rise again at the arena gate, and the dragon keeps its
wounds.

## Project layout

| Module | What it does |
|--------|--------------|
| `dragonspire/renderer.py` | the numpy heightmap raycaster: terrain, sprites, decals, particles |
| `dragonspire/world.py`, `worldgen.py` | the height/material map and the town of Eldmoor |
| `dragonspire/player.py` | first-person physics and every parkour move |
| `dragonspire/npc.py`, `dialogue.py`, `story.py` | townsfolk, the dialogue engine and all the dialogue |
| `dragonspire/state.py`, `quests.py`, `challenges.py` | game state, quests, collectibles, the Rooftop Run |
| `dragonspire/dragon.py`, `combat.py` | the dragon's behaviour, projectiles, ballistae, sword |
| `dragonspire/dragon_anim.py` | how the dragon moves: key poses and procedural motion |
| `dragonspire/textures.py`, `npc_art.py`, `dragon_art.py`, `fx_art.py` | procedural art |
| `dragonspire/audio.py` | procedural sound effects and music |
| `dragonspire/ui/` | scenes, HUD, dialogue box, menus, weapon view |
| `dragonspire/game.py` | the game loop that ties it all together |

## Development

```bash
python -m pytest              # the whole test suite runs headless
python tools/readme_shots.py  # re-render the screenshots above
```
