# Морський Бій — Battleship Game
### Diploma Project — Python / Tkinter

---

## 🎮 Play it now

**No Python required.** Download the latest Windows executable from the
**[Releases page](../../releases/latest)**:

1. Open the latest release
2. Download `MorskyiBiy.exe`
3. Double-click to run

> Windows may show a "SmartScreen" warning for unsigned executables — this is
> normal for small/independent projects. Click **"More info" → "Run anyway"**.

---

## Overview

A fully-featured Battleship game built with Python's standard-library GUI
toolkit Tkinter.  It supports **Player vs Player** and **Player vs AI** modes,
with three AI difficulty levels (Easy / Medium / Hard).

---

## Project Structure

```
battleship/
│
├── main.py       – Application entry point
├── config.py     – All constants, colours, fonts, and settings
├── ships.py      – Board data model, ship placement algorithm
├── ai.py         – Computer opponent (Hunt-and-Target strategy)
├── game.py       – Game-state machine, turn management
├── ui.py         – Tkinter interface (menu, game screen, animations)
├── sound.py      – Synthesised hit/miss/sunk sound effects (pygame.mixer)
├── MorskyiBiy.spec – PyInstaller build configuration
├── requirements.txt – runtime (pygame) and build-time (PyInstaller) deps
├── .github/workflows/release.yml – CI build & release automation
└── README.md     – This file
```

### Why multiple files?

| File | Responsibility |
|------|---------------|
| `config.py` | Single source of truth for every tunable value. |
| `ships.py` | Pure data — no Tkinter, no game logic. |
| `ai.py` | Isolated AI strategy — easy to swap or extend. |
| `game.py` | Rules and turn machine — no UI knowledge. |
| `ui.py` | All rendering and event handling — no rule knowledge. |
| `main.py` | Wires everything together, starts the loop. |

This separation means you can unit-test `ships.py`, `ai.py`, and `game.py`
without a display.

---

## How to Run from Source

```bash
git clone https://github.com/<your-username>/<your-repo>.git
cd <your-repo>
pip install -r requirements.txt
python main.py
```

**Requirements:** Python 3.10+, plus [pygame](https://www.pygame.org/) for
sound effects (installed via `requirements.txt`). The game itself uses only
the standard library (Tkinter) — pygame is used solely to play the
synthesised hit/miss/sunk sounds.

---

## Building the Windows .exe Yourself

```bash
pip install -r requirements.txt
pyinstaller MorskyiBiy.spec
```

The finished executable will be at `dist/MorskyiBiy.exe`.

### Automated builds

Every time a version tag (e.g. `v1.0`) is pushed to this repository, GitHub
Actions automatically builds `MorskyiBiy.exe` and attaches it to a new
[Release](../../releases). To cut a new release:

```bash
git tag v1.0
git push origin v1.0
```

---

## Gameplay

| Action | Control |
|--------|---------|
| Fire a shot | Left-click on the opponent's board |
| Rules | Click "📖 Правила гри" in the main menu |
| Reveal ships | Click the 👁 buttons in the side panel |
| Restart game | Click "🔄 Почати заново" |
| Return to menu | Click "🏠 Головне меню" |

**Turn rules (classic Battleship):**
- A **hit** earns the shooter another turn.
- A **miss** passes the turn to the opponent.
- When a ship is **sunk**, its surrounding water is auto-marked.

---

## Ship Catalogue (10 × 10 grid)

| Ship | Size | Count |
|------|------|-------|
| Battleship | 4 | × 1 |
| Cruiser | 3 | × 2 |
| Destroyer | 2 | × 3 |
| Submarine | 1 | × 4 |

---

## AI Difficulty Levels

### Easy — Random
Fires at a random untargeted cell every turn.

### Medium — Hunt & Target
Fires randomly until a hit is scored.  After a hit the AI targets the four
cardinal neighbours of the wounded ship.  When the ship is sunk it returns to
random mode.

### Hard — Hunt, Target & Axis Lock
Same as Medium, but after *two* hits on the same ship the AI locks onto the
row or column axis, eliminating shots perpendicular to the ship's orientation.

---

## Architecture Decisions

### Separation of concerns
`ui.py` only calls into `game.py` via `game.fire()`.  The UI never directly
modifies a `Board` object.  This means the game rules can be tested without
opening a window.

### Board data model (ships.py)
`Board` stores a `ship_grid` (int matrix: 0 = water, N = ship id) and a
`hit_grid` (bool matrix).  Both grids have the same dimensions.  Helper
methods (`is_hit`, `all_ships_sunk`, `ship_sunk`) keep the logic clean.

### Ship placement (ships.py → `place_ships`)
The placement algorithm retries the entire layout if any individual ship
fails to fit in 200 attempts.  This avoids corner cases where later ships
have no room because earlier ships claimed key positions.

### Game event system (game.py)
`game.fire()` returns a `GameState` dataclass that describes exactly what
happened: `miss / hit / sunk / sunk_all`.  The UI switches on this event —
it never re-derives the outcome itself.

### Bot AI (ai.py)
`BotAI.choose_shot()` returns a coordinate *without* modifying any board.
The caller fires the shot via `game.bot_fire()` and then notifies the AI
via `on_hit()` / `on_miss()` / `on_sunk()`.  This keeps AI state separate
from board state.

---

## Configuration

Open `config.py` to change:
- Grid size (`GRID_COLS`, `GRID_ROWS`, `CELL_SIZE`)
- Window/board spacing (`BOARD_MARGIN`, `GUTTER_W`, `STATUS_H`)
- Ship catalogue (`SHIP_CATALOGUE`)
- All colours and fonts
- Default AI difficulty

---

## Possible Future Enhancements

- [x] Sound effects (synthesised WAV clips played via `pygame.mixer`,
  cross-platform on Windows/macOS/Linux — see `sound.py`)
- [ ] Animated hit/sink explosions (frame-by-frame canvas drawing)
- [ ] Save / load game state to JSON
- [ ] Network multiplayer (via `socket`)
- [ ] Manual ship placement phase before the game starts
- [ ] Statistics tracking (wins, losses, accuracy)
- [x] Coordinate labels (A-J / 1-10) on the grid edges
