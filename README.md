# Dragonspire — Rooftops of Eldmoor

A medieval first-person **parkour simulator** written in Python with **pygame**, rendered
by a custom **ray-casting engine** (a numpy-vectorized heightmap raycaster) — rooftops,
towers, walls and mountains all have real heights you can climb.

## Run it

```bash
pip install -r requirements.txt
python main.py
```

## Controls

| Key | Action |
|-----|--------|
| W A S D / mouse | move / look |
| Space | jump (into a wall in mid-air: wall kick) |
| Shift | sprint (along a wall in mid-air: wall run) |
| Ctrl / C | crouch; while sprinting: slide; just before a hard landing: roll |
| F3 | FPS counter |
| F11 | fullscreen |
| Esc | release mouse / quit |

Run the tests with `python -m pytest`.
