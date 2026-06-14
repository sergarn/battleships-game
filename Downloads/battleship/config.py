"""
config.py — Global constants and game settings.

All tunable parameters live here. Changing a value in this file
propagates automatically throughout the rest of the codebase, so
a diploma reviewer can adjust the grid, colours, or ship sizes
in one place rather than hunting through multiple modules.
"""

# ─── Grid dimensions ──────────────────────────────────────────────────────────

GRID_COLS: int = 10          # number of columns
GRID_ROWS: int = 10          # number of rows
CELL_SIZE: int = 56          # pixel size of one cell (was 48 — enlarged for readability)

# ─── Canvas layout ────────────────────────────────────────────────────────────

BOARD_W: int = CELL_SIZE * GRID_COLS   # width of one playing field
BOARD_H: int = CELL_SIZE * GRID_ROWS   # height of one playing field

GUTTER_W: int = 240          # horizontal gap between the two boards (menu area)
STATUS_H: int = 64           # height of the bottom status bar
BOARD_MARGIN: int = 36       # space above/left of each board for A-J / 1-10 labels

CANVAS_W: int = BOARD_W * 2 + GUTTER_W + BOARD_MARGIN
CANVAS_H: int = BOARD_H + STATUS_H + BOARD_MARGIN

# ─── Ship catalogue ───────────────────────────────────────────────────────────
# Each tuple is (length, quantity).  Classic Battleship (10×10) layout.

SHIP_CATALOGUE: list[tuple[int, int]] = [
    (4, 1),   # Battleship   ×1
    (3, 2),   # Cruiser      ×2
    (2, 3),   # Destroyer    ×3
    (1, 4),   # Submarine    ×4
]

# ─── Colours ──────────────────────────────────────────────────────────────────

# Backgrounds — deep-space theme
C_BG          = "#070b18"   # window / canvas background (deep space)
C_BG_NEBULA   = "#141033"   # subtle nebula glow patches
C_MENU_BG     = "#0b1230"   # main-menu overlay
C_BOARD_P1    = "#0e2a4a"   # player-1 board fill (radar blue)
C_BOARD_P2    = "#2a1640"   # player-2 board fill (radar purple)
C_GUTTER_BG   = "#070b18"   # gap between boards
C_BOARD_GLOW  = "#13335c"   # outer glow / frame around each board

# Stars
C_STAR_DIM    = "#3a4a6b"
C_STAR_BRIGHT = "#e8f4ff"

# Grid lines
C_GRID        = "#2f6fb0"

# Ships (visible after "Show ships" is pressed) — sprite palette
C_SHIP_INTACT   = "#7a8a99"   # hull base colour, not yet hit
C_SHIP_HIT      = "#3a7d44"   # hull colour once a cell is hit
C_SHIP_DECK     = "#aab4bd"   # lighter deck stripe on the hull
C_SHIP_OUTLINE  = "#2b333a"   # hull outline
C_SHIP_WINDOW   = "#ffe082"   # little "window/light" dots on the hull

# Shot markers
C_MISS_OUTER  = "#ef5350"   # red ring — missed shot
C_MISS_INNER  = "#ffffff"   # white dot inside miss ring
C_HIT_CROSS   = "#ff7043"   # orange-red cross — hit shot (explosion colour)
C_HIT_GLOW    = "#ffd54f"   # soft glow drawn behind a hit cross
C_CELL_COORD  = "#7fa8d9"   # coordinate labels along board edges (A-J / 1-10)

# Text / UI
C_TITLE       = "#4fc3f7"
C_TITLE_SHAD  = "#00111f"
C_LABEL_FG    = "#ffffff"
C_STATUS_FG   = "#90caf9"

# Buttons
C_BTN_DEFAULT   = "#1565c0"
C_BTN_HOVER     = "#1976d2"
C_BTN_DANGER    = "#c62828"
C_BTN_DANGER_H  = "#d32f2f"
C_BTN_SUCCESS   = "#00695c"
C_BTN_SUCCESS_H = "#00897b"
C_BTN_PURPLE    = "#4527a0"
C_BTN_PURPLE_H  = "#5e35b1"

# Turn indicator highlights
C_TURN_ACTIVE   = "#4fc3f7"
C_TURN_INACTIVE = "#546e7a"

# ─── Typography ───────────────────────────────────────────────────────────────
# Sizes scaled up slightly to match the larger board / window.

FONT_TITLE    = ("Helvetica", 40, "bold")
FONT_SUBTITLE = ("Helvetica", 15)
FONT_MENU_BTN = ("Helvetica", 15, "bold")
FONT_LABEL    = ("Helvetica", 17, "bold")
FONT_STATUS   = ("Helvetica", 13)
FONT_BTN      = ("Helvetica", 12, "bold")
FONT_COORD    = ("Helvetica", 11, "bold")   # board edge coordinate labels

# ─── AI difficulty ────────────────────────────────────────────────────────────

class Difficulty:
    EASY   = "easy"     # purely random shots
    MEDIUM = "medium"   # random, then hunts after a hit
    HARD   = "hard"     # hunt + direction locking

DEFAULT_DIFFICULTY = Difficulty.MEDIUM

# ─── Background starfield ─────────────────────────────────────────────────────

STAR_COUNT       = 140   # number of background stars drawn behind the boards
STAR_SEED        = 2024  # fixed seed so the starfield looks the same every run
NEBULA_BLOB_COUNT = 5     # soft glow patches scattered behind the boards

# ─── Game modes ───────────────────────────────────────────────────────────────

class GameMode:
    PLAYERS = "players"   # human vs human
    BOT     = "bot"       # human vs AI

# ─── Misc ─────────────────────────────────────────────────────────────────────

TITLE_TEXT    = "МОРСЬКИЙ БІЙ"
SUBTITLE_TEXT = "Легендарна гра на морських просторах"
APP_TITLE     = "Морський Бій"
VERSION       = "2.0"
