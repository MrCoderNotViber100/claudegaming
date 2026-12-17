# Dragonspire Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A medieval first-person parkour simulator in pygame with a numpy heightmap raycaster, talkable NPCs, a full UI and a dragon boss fight.

**Architecture:** `dragonspire/` package. Pure-logic modules (world, player physics, dialogue, quests, dragon AI) are pygame-free and unit-tested; the renderer is numpy-vectorized and tested on synthetic worlds; UI/game modules are smoke-tested headless (`SDL_VIDEODRIVER=dummy`).

**Tech Stack:** Python 3.10+, pygame 2.x, numpy, pytest.

**Spec:** `docs/superpowers/specs/2026-12-17-dragonspire-design.md`

## Global Constraints

- Entry point: `python main.py` (also `python -m dragonspire`).
- Dependencies: `pygame`, `numpy` only (pytest for tests). No asset files.
- World arrays are indexed `[x, y]`; world x = east, y = south; 1 cell = 1 m.
- Default window 1280×720; default quality "medium" = 400×225 internal.
- Ship phases in the user's order; commit and push to `main` after each phase.
- Must not crash without an audio device, display (tests), or save file.

## Review Focus

- Player pressed against a wall corner at high speed (tunnelling / getting stuck) → must slide along, never enter a cell taller than feet + step. Test: `test_no_tunnelling_at_high_speed`.
- Looking straight up/down at the pitch limits and standing flush against a tall wall → renderer must not produce NaN/inf or crash. Test: `test_render_extreme_pitch_and_flush_wall`.
- Window/quality change mid-game → renderer buffers resize. Test: `test_set_resolution_changes_output`.
- Save file missing or corrupt → game starts fresh, no crash. Test: `test_load_corrupt_save_returns_none`.
- Boss fight must be winnable: ballista hits always ground the dragon and sword damage can finish it. Test: `test_dragon_can_be_killed_by_ballista_and_sword`.

---

## Phase 1 — World graphics + parkour

### Task 1: Materials and procedural textures
**Files:** Create `dragonspire/__init__.py`, `dragonspire/config.py`, `dragonspire/materials.py`, `dragonspire/textures.py`; Test `tests/test_textures.py`
**Interfaces — Produces:** `class M(IntEnum)` material ids; `build_textures(size=64) -> np.ndarray` shape `(len(M), size, size, 3)` uint8, indexed `[mat, u, v]`; `build_sky(width=1024, height=512) -> np.ndarray (width, height, 3)`.
- [ ] Test `test_texture_atlas_shape_and_variety`: shape `(len(M), 64, 64, 3)`, dtype uint8, each material has std > 3 (not flat).
- [ ] Implement noise (value noise/fBm), bricks, planks, tiles, timber frame, cobbles, grass, water, lava, rock, cloth stripes, etc.
- [ ] Run tests, commit.

### Task 2: World model + queries + shadows
**Files:** Create `dragonspire/world.py`; Test `tests/test_world.py`
**Interfaces — Produces:** `World(w, h)` with `heights/face/top` arrays, `cell_height(cx, cy) -> float` (OOB 40.0), `height_at(x, y)`, `max_height_in_circle(x, y, r) -> float`, `top_at(x, y) -> int`, `line_of_sight(x0,y0,z0,x1,y1,z1) -> bool`, `set_rect(x0,y0,x1,y1,h,face,top)`, `compute_shadows(sun=(dx,dy,elev))`, `shadow_height(x, y) -> float`, `colliders: list[Collider(x,y,r,h)]`.
- [ ] Tests: `test_oob_is_cliff`, `test_max_height_in_circle_touches_neighbour`, `test_line_of_sight_blocked_by_wall`, `test_shadow_behind_tall_block`.
- [ ] Implement, run, commit.

### Task 3: Renderer
**Files:** Create `dragonspire/renderer.py`; Test `tests/test_renderer.py`
**Interfaces — Consumes:** World, textures, sky. **Produces:** `Camera(x,y,z,yaw,pitch,plane=0.8,roll=0.0)`; `SpriteImage.from_surface(surface)`; `SpriteInstance(x,y,z,height,image,...)`; `Renderer(world, textures, sky, w, h)` with `render(cam, sprites, t) -> np.ndarray (w,h,3) uint8`, `depth (w,h) float32`, `set_resolution(w,h)`, `project(x,y,z,cam) -> (sx, sy, depth)|None`.
- [ ] Tests: `test_render_shape_dtype`, `test_wall_ahead_fills_center_column`, `test_sky_above_horizon_in_open_world`, `test_sprite_hidden_behind_wall`, `test_render_extreme_pitch_and_flush_wall`, `test_set_resolution_changes_output`.
- [ ] Algorithm: lockstep DDA for all columns; per step record clip after the current cell's top span and the next cell's face span; `np.repeat` segment ids by span length; per-pixel texture/shadow/fog with numpy.
- [ ] Run, commit.

### Task 4: Player physics + parkour
**Files:** Create `dragonspire/player.py`; Test `tests/test_player.py`
**Interfaces — Produces:** `InputState` dataclass (`forward, strafe, jump, jump_held, sprint, crouch, crouch_held, look_dx, look_dy`); `Player(x, y, z)` with `update(dt, inp, world) -> list[str]` events, fields `health, stamina, state, on_ground, yaw, pitch`, `camera() -> Camera`.
- [ ] Tests: `test_falls_and_lands`, `test_steps_up_small_ledge`, `test_blocked_by_tall_wall`, `test_jump_apex_height`, `test_mantle_ledge_within_reach`, `test_no_mantle_beyond_reach`, `test_wallrun_and_walljump`, `test_fall_damage_and_roll`, `test_stamina_drain_and_regen`, `test_slide`, `test_no_tunnelling_at_high_speed`.
- [ ] Implement, run, commit.

### Task 5: Medieval town worldgen + playable loop
**Files:** Create `dragonspire/worldgen.py`, `dragonspire/props.py` (sprite art for trees/props), `dragonspire/game.py`, `dragonspire/__main__.py`, `main.py`, `requirements.txt`, `tools/screenshot.py`; Test `tests/test_worldgen.py`, `tests/test_smoke.py`
**Interfaces — Produces:** `build_eldmoor() -> Town(world, spawn, poi: dict[str,(x,y)], props: list)`; `Game().run()`; `Game.step(dt, events)` for headless tests.
- [ ] Tests: spawn on open floor, POIs inside map, smoke run of 120 frames with scripted input.
- [ ] Screenshots verified visually. Commit + push to `main`.

## Phase 2 — NPCs you can talk to

### Task 6: Dialogue engine + NPC entities
**Files:** Create `dragonspire/dialogue.py`, `dragonspire/npc.py`, `dragonspire/npc_art.py`, `dragonspire/story.py` (dialogue data); Test `tests/test_dialogue.py`, `tests/test_npc.py`
**Interfaces — Produces:** `DialogueRunner(tree, ctx)` with `.node`, `.options() -> list[Option]`, `.choose(i)`, `.done`; ctx provides `check(cond:str)->bool`, `do(action:str)`. `NPC(id,name,x,y,style,dialogue)` with `update(dt, world, player)`, wandering, faces the player while talking.
- [ ] Tests: conditions hide options, actions fire, `end` closes, NPC wander stays in radius and never enters walls.
- [ ] Dialogue box UI with typewriter + portrait, `E` to talk. Commit + push.

## Phase 3 — UI you can use

### Task 7: UI toolkit + menus + HUD
**Files:** Create `dragonspire/ui/__init__.py`, `ui/widgets.py`, `ui/hud.py`, `ui/menus.py`, `ui/screens.py`, `dragonspire/settings.py`, `dragonspire/save.py`, `dragonspire/inventory.py`; Test `tests/test_ui.py`, `tests/test_save.py`
**Interfaces — Produces:** `Settings.load()/save()`; `save_game(state)/load_game() -> dict|None`; `Menu(items)` keyboard+mouse; screens: Title, Pause, Settings, Controls, QuestLog, Map, Inventory, Shop, Death.
- [ ] Tests: `test_load_corrupt_save_returns_none`, settings clamp/round-trip, menu navigation via synthetic events.
- [ ] Commit + push.

## Phase 4 — Medieval theme throughout

### Task 8: Quests, collectibles, time trials, audio, ambience
**Files:** Create `dragonspire/quests.py`, `dragonspire/challenges.py`, `dragonspire/audio.py`, `dragonspire/items.py`; Test `tests/test_quests.py`, `tests/test_challenges.py`
- [ ] Main + side quests from the spec, scales/pages/coins on rooftops, Rooftop Run with medals, procedural SFX and lute music. Commit + push.

## Phase 5 — Dragon boss

### Task 9: Dragon, ballistae, combat, victory
**Files:** Create `dragonspire/dragon.py`, `dragonspire/dragon_art.py`, `dragonspire/combat.py`; Test `tests/test_dragon.py`
**Interfaces — Produces:** `Dragon(x,y)` with `update(dt, world, player) -> list[events]`, `take_damage(amount, kind)`, states `intro, fly, dive, stunned, ground, takeoff, dying, dead`; `Ballista(x,y,z)`; `Projectile`.
- [ ] Tests: `test_dragon_can_be_killed_by_ballista_and_sword`, ballista hit grounds dragon, fireball damages player, fire breath blocked by line of sight.
- [ ] Victory screen + credits. Commit + push.

## Phase 6 — Polish until time runs out
Performance pass, README with screenshots, extra tests, balancing.
