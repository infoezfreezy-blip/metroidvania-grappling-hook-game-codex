# Metroidvania Grappling Hook Prototype

A compact 2D metroidvania-style platformer featuring a swingy grappling hook, fast movement, enemy patrols, and a multi-phase boss encounter. The project is built with [Pygame](https://www.pygame.org/).

## Features

- Momentum-driven grappling hook that allows swinging, retracting, and slingshot launches.
- Responsive ground and air movement including dash bursts and variable jump arcs.
- Patrol enemies and a projectile-based boss, each with unique health pools and knockback.
- Minimalist animations rendered with vector art for smooth movement feedback.
- Health bars for both the player and the boss plus a short intro and victory/defeat screens.

## Controls

- **Move:** `A` / `D` or arrow keys
- **Jump:** `Space`, `W`, or Up Arrow
- **Dash:** `Left Shift`
- **Grapple:** Hold `E` or Left Mouse Button (release to detach)
- **Retract/Extend Rope:** `W`/`S` or Up/Down while grappling
- **Swing Pump:** `A` / `D` (while grappling)
- **Slash Attack:** `J`
- **Quit:** `Esc`

Reach the glowing exit after defeating the boss to clear the level.

## Running the Game

1. Install dependencies (Python 3.10+ recommended):

   ```bash
   pip install -r requirements.txt
   ```

2. Launch the prototype:

   ```bash
   python -m src.game
   ```

## Development Notes

The code is organised into a handful of modules under `src/`:

- `settings.py` – global tuning parameters and colour palette.
- `animations.py` – minimal animation helper.
- `level.py` – ASCII level description and tile parsing.
- `entities.py` – player, enemies, boss, and combat/grappling logic.
- `game.py` – main loop, rendering, and state transitions.

Feel free to tweak `src/settings.py` to adjust speeds, health values, or grapple tuning.
