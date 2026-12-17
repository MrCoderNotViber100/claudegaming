# Dragonspire — Rooftops of Eldmoor (Design)

## Intent

A first-person **medieval parkour simulator** written in Python with pygame, rendered
with **ray casting** to produce a 3D world. The player is a young freerunner in the
walled town of Eldmoor, which lives in the shadow of the dragon Vyrmathax. You run,
vault, climb and wall-run across rooftops, talk to townsfolk, take on quests and
time trials, and finally climb the Dragonspire crags to slay the dragon.

The user asked for features in this order, and the work ships in that order:

1. Graphics for a world (ray-cast 3D engine, medieval town, parkour movement)
2. NPCs you can talk to
3. UI you can use
4. Medieval walking-around theme throughout (story, quests, ambience, sound)
5. A boss fight where you kill a dragon

The user forbade clarifying questions: every call below is the builder's.

## Goals

- Runs with `python main.py` on any machine with Python 3.10+, `pygame` and `numpy`.
- Real 3D feel: walls, rooftops and towers of different heights, sky, fog, sun shadows.
- Parkour that feels good: sprint, jump, step-up, vault, ledge mantle, wall-run,
  wall-jump, wall kick-up, slide, roll, fall damage, stamina.
- Talkable NPCs with branching dialogue, quests, a shop.
- Mouse-and-keyboard UI: title menu, settings, controls, pause, quest log, map,
  inventory, shop, dialogue, HUD with compass/minimap/objective, death and victory screens.
- A dragon boss fight that uses parkour: climb towers to man ballistae, knock the
  dragon out of the sky, finish it with the sword.
- Everything (textures, sprites, sounds, music) is generated procedurally — no asset files.

## Non-goals

- No multiplayer, no networked features.
- No true 3D meshes / overhangs (the world is a heightmap; no arches or interiors).
- No external art or audio assets.

## Anti-goals (failure even if it "works")

- Unplayable frame rate on a normal laptop (must hold ~30+ fps at the default quality).
- Getting stuck in geometry, falling through floors, or an unwinnable boss.
- Crashing when no audio device or no save file exists.

## Approaches considered

1. **Classic Wolfenstein raycaster (flat floor, uniform wall height), pure Python
   per-column loop.** Simple, but parkour needs height: no rooftops, no climbing.
   Rejected.
2. **Heightmap raycaster, pure-Python per-column loop with pygame blits.** Supports
   heights, but per-cell Python work across ~400 columns × ~50 cells is too slow for
   textured floors/rooftops. Rejected.
3. **Heightmap raycaster vectorized with numpy (chosen).** All columns are marched in
   lockstep with DDA; each step yields a "rooftop" span and a "wall face" span per
   column. Span lengths are turned into a per-pixel segment index with one
   `np.repeat`, then texturing, sun shadows and fog are computed per pixel with numpy.
   Cost is a few milliseconds per frame at 400×225 and is independent of scene
   complexity. Sprites are composited per pixel against a depth buffer, so a low wall
   hides only the lower part of an NPC.

## Engine

- **World:** 128×128 grid, 1 cell = 1 m. Per cell: height (float), face material,
  top material. Out-of-map is a 40 m cliff. Circle colliders for trees/props.
- **Camera:** position, eye height, yaw, pitch (y-shearing), FOV (plane length), roll
  (applied as a final rotozoom for wall-run tilt).
- **Renderer:** internal resolution by quality preset (low 320×180, medium 400×225,
  high 480×270, ultra 640×360), scaled to a 1280×720 window. 64×64 procedural
  textures. Precomputed sun "shadow-height" map at 4 samples per cell: a point is in
  shadow if its height is below the map value there; applies to rooftops and walls.
  Exponential-ish fog to a sky panorama (gradient, sun, clouds, distant mountains).
  Water and lava are animated by UV scrolling.
- **Sprites:** billboards with per-pixel depth test; dragon has several views/frames;
  particles drawn with a center depth test.

## Parkour rules (units: m, s)

- Walk 3.6, sprint 6.8 (stamina), crouch 2.0; gravity 22; jump v 7.6 (apex ≈ 1.3).
- Auto step-up ≤ 0.45. Vault/mantle a ledge up to 2.0 above the feet while airborne
  or pressing jump into it. Wall kick-up: once per airtime, jumping into a wall in
  front adds an upward kick. Wall-run: airborne + sprint + wall at the side + moving
  along it fast enough → reduced gravity for ≤ 1.2 s, camera tilts; jump = wall-jump
  away from the wall. Slide: crouch while sprinting. Roll: crouch within 0.3 s before
  a hard landing negates fall damage. Fall damage above ≈ 4 m. Coyote time and
  jump buffering 0.12 s. Water slows you; lava hurts.

## Town of Eldmoor (world layout)

Mountains ring the map. Center: walled town with corner towers and a south gate.
Inside: market square with stalls and well, timber houses at varied heights (rooftop
routes), tavern, forge, chapel with a tall bell tower, the lord's keep in the north.
Outside: farms, forest, river with bridges, a windmill. North-east: the Dragonspire
crags with a stepped climbing path to the dragon's arena (ruined fortress, four
towers with ballistae, lava channels), behind a portcullis that opens when the lord
sends you.

## NPCs, quests, story

- Lord Aldric (keep) — main quest giver. Master Wren (freerunner guild) — tutorial
  and time trials. Bram (blacksmith) — forges Dragonbane from 3 dragon scales found on
  high places. Sister Maeve (chapel) — healing tonics. Greta (tavern) — rumours, ale.
  Mirela (market) — shop. Old Tomas (scholar) — "Lost Pages" collectible quest.
  Captain Hilde (gate) — wall-walk challenge and hints. Finn the bard — lore songs.
  Pip (child) — lost kite on a roof.
- Main quest: talk to Aldric → finish Wren's Rooftop Run → collect 3 dragon scales →
  Bram forges Dragonbane → Aldric opens the north gate → slay Vyrmathax.
- Dialogue: data-driven node graphs with conditions and actions (quest steps, items,
  gold). Typewriter text, numbered options, portrait.

## UI

Title (live 3D orbit background), New/Continue/Settings/Controls/Quit; pause menu;
settings (sensitivity, invert Y, FOV, quality, volumes, head bob, FPS counter);
HUD (health, stamina, gold, compass with markers, objective, crosshair, interaction
prompt, toasts, timer, boss bar); full map; quest log; inventory; shop; dialogue;
death and victory/credits screens. Settings and saves in `~/.dragonspire/`.

## Dragon boss: Vyrmathax, the Ash-Wing

HP 1000. Phases: intro roar → flying circles with fireball volleys and strafing
fire-breath dives → ballista bolt hit (80 dmg) knocks it down, stunned on the ground
for a few seconds → sword hits (25, Dragonbane 50, ×2 on the head while stunned) →
takes off. Grounded behaviour: bite, tail swipe, fire-breath cone (blocked by line of
sight — towers are cover). Under 35% HP it enrages (faster, more fireballs, the lava
rises in places). Death: crash, embers, victory screen, the town celebrates.

## Sound

Procedural numpy synthesis: footsteps, jump, land, wall-run, mantle, coin, UI clicks,
sword swing/hit, roar, fireball, explosion, ballista, fanfare; Karplus–Strong lute
music loop for the town and a drum-driven boss track. Silent fallback without audio.

## Left to the builder

Exact map coordinates, texture recipes, sprite art, tuning constants beyond those
above, and dialogue copy.
