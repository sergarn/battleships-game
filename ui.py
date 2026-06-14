"""
ui.py — Tkinter user interface for Морський Бій.

Architecture
------------
All Tkinter code lives here; game rules are in game.py.

Three "screens" are drawn on the same Canvas widget using ``place`` /
``place_forget`` so we never recreate the window:

1. MenuScreen   – title, mode selector, rules popup, exit.
2. DifficultyScreen – difficulty picker (only in BOT mode).
3. GameScreen   – the two grids, status bar, side buttons.

Transitions between screens are handled by ``App._show_*`` methods.
"""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox
from typing import Optional

from config import (
    GRID_COLS, GRID_ROWS, CELL_SIZE,
    BOARD_W, BOARD_H, GUTTER_W, STATUS_H, BOARD_MARGIN, CANVAS_W, CANVAS_H,
    C_BG, C_MENU_BG, C_BOARD_P1, C_BOARD_P2, C_GUTTER_BG,
    C_GRID, C_SHIP_INTACT, C_SHIP_HIT,
    C_MISS_OUTER, C_MISS_INNER, C_HIT_CROSS, C_HIT_GLOW, C_CELL_COORD,
    C_TITLE, C_TITLE_SHAD, C_LABEL_FG, C_STATUS_FG,
    C_BTN_DEFAULT, C_BTN_HOVER,
    C_BTN_DANGER, C_BTN_DANGER_H,
    C_BTN_SUCCESS, C_BTN_SUCCESS_H,
    C_BTN_PURPLE, C_BTN_PURPLE_H,
    C_TURN_ACTIVE, C_TURN_INACTIVE,
    FONT_TITLE, FONT_SUBTITLE, FONT_MENU_BTN, FONT_LABEL, FONT_STATUS, FONT_BTN,
    FONT_COORD,
    APP_TITLE, TITLE_TEXT, SUBTITLE_TEXT,
    GameMode, Difficulty,
)
from game import Game, EVT_MISS, EVT_HIT, EVT_SUNK, EVT_SUNK_ALL


# ─── Helper: styled button factory ────────────────────────────────────────────

def make_button(
    parent,
    text: str,
    command,
    bg: str = C_BTN_DEFAULT,
    hover_bg: str = C_BTN_HOVER,
    fg: str = "white",
    font=FONT_MENU_BTN,
    width: int = 26,
    height: int = 2,
) -> tk.Button:
    btn = tk.Button(
        parent,
        text=text,
        command=command,
        bg=bg,
        fg=fg,
        activebackground=hover_bg,
        activeforeground=fg,
        relief=tk.FLAT,
        cursor="hand2",
        font=font,
        bd=0,
        width=width,
        height=height,
    )
    btn.bind("<Enter>", lambda _: btn.config(bg=hover_bg))
    btn.bind("<Leave>", lambda _: btn.config(bg=bg))
    return btn


# ─── Main application class ───────────────────────────────────────────────────

class App:
    """
    Root application class.  Owns the Tk window, the Canvas, and all
    on-screen widgets.  Coordinates between the UI screens and the Game logic.
    """

    def __init__(self) -> None:
        self.root = tk.Tk()
        self.root.title(APP_TITLE)
        self.root.resizable(False, False)
        self.root.wm_attributes("-topmost", 1)
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

        # ── Canvas (single drawing surface for everything) ──────────────────
        self.canvas = tk.Canvas(
            self.root,
            width=CANVAS_W,
            height=CANVAS_H,
            bd=0,
            highlightthickness=0,
            bg=C_BG,
        )
        self.canvas.pack()

        # ── Permanent board background rectangles ───────────────────────────
        self.canvas.create_rectangle(
            BOARD_MARGIN, BOARD_MARGIN,
            BOARD_MARGIN + BOARD_W, BOARD_MARGIN + BOARD_H,
            fill=C_BOARD_P1, outline=""
        )
        self.canvas.create_rectangle(
            BOARD_MARGIN + BOARD_W + GUTTER_W, BOARD_MARGIN,
            CANVAS_W, BOARD_MARGIN + BOARD_H,
            fill=C_BOARD_P2, outline=""
        )
        self._draw_grid(BOARD_MARGIN)
        self._draw_grid(BOARD_MARGIN + BOARD_W + GUTTER_W)

        # ── Status bar labels ────────────────────────────────────────────────
        self._status_label = tk.Label(
            self.root,
            text="",
            font=FONT_STATUS,
            bg=C_BG,
            fg=C_STATUS_FG,
        )
        self._status_label.place(
            x=BOARD_MARGIN + BOARD_W + GUTTER_W // 2,
            y=BOARD_MARGIN + BOARD_H + 10,
            anchor="n",
        )

        self._p1_label = tk.Label(
            self.root,
            text="Ігрок №1",
            font=FONT_LABEL,
            bg=C_BG,
            fg=C_TURN_ACTIVE,
        )
        self._p1_label.place(x=BOARD_MARGIN + BOARD_W // 2, y=BOARD_MARGIN + BOARD_H + 10, anchor="n")

        self._p2_label = tk.Label(
            self.root,
            text="Ігрок №2",
            font=FONT_LABEL,
            bg=C_BG,
            fg=C_TURN_INACTIVE,
        )
        self._p2_label.place(
            x=BOARD_MARGIN + BOARD_W + GUTTER_W + BOARD_W // 2,
            y=BOARD_MARGIN + BOARD_H + 10,
            anchor="n",
        )

        # ── Dynamic canvas items (cleared on each new game) ─────────────────
        self._game_items: list[int] = []   # canvas ids to delete on reset

        # ── Side-panel buttons (created once, shown/hidden per screen) ──────
        btn_x = BOARD_MARGIN + BOARD_W + 14

        self._btn_show_p1 = make_button(
            self.root,
            "👁  Показати Ігрок №1",
            self._show_ships_p1,
            font=FONT_BTN,
            width=22,
            height=1,
        )
        self._btn_show_p2 = make_button(
            self.root,
            "👁  Показати Ігрок №2",
            self._show_ships_p2,
            font=FONT_BTN,
            width=22,
            height=1,
        )
        self._btn_restart = make_button(
            self.root,
            "🔄  Почати заново",
            self._restart_game,
            font=FONT_BTN,
            width=22,
            height=1,
        )
        self._btn_menu = make_button(
            self.root,
            "🏠  Головне меню",
            self._show_menu,
            bg=C_BTN_PURPLE,
            hover_bg=C_BTN_PURPLE_H,
            font=FONT_BTN,
            width=22,
            height=1,
        )

        for i, btn in enumerate([
            self._btn_show_p1,
            self._btn_show_p2,
            self._btn_restart,
            self._btn_menu,
        ]):
            btn.place(x=btn_x, y=BOARD_MARGIN + 40 + i * 56)

        # ── Game state ──────────────────────────────────────────────────────
        self._game: Optional[Game] = None
        self._mode: str = GameMode.PLAYERS
        self._difficulty: str = Difficulty.MEDIUM
        self._ships_revealed_p1: bool = False
        self._ships_revealed_p2: bool = False

        # ── Screens (overlay Frames) ────────────────────────────────────────
        self._menu_frame = self._build_menu()
        self._diff_frame  = self._build_difficulty_screen()

        # Start with the menu.
        self._show_menu()

        # ── Canvas click binding ────────────────────────────────────────────
        self.canvas.bind("<Button-1>", self._on_canvas_click)

    # ── Public entry point ────────────────────────────────────────────────────

    def run(self) -> None:
        """Start the Tkinter event loop."""
        self.root.mainloop()

    # ── Grid drawing ──────────────────────────────────────────────────────────

    def _draw_grid(self, offset_x: int) -> None:
        """Draw a GRID_COLS × GRID_ROWS grid starting at *offset_x*, plus
        coordinate labels (A-J along the top, 1-10 down the left side)."""
        top = BOARD_MARGIN
        for i in range(GRID_COLS + 1):
            x = offset_x + i * CELL_SIZE
            self.canvas.create_line(x, top, x, top + BOARD_H, fill=C_GRID, width=2)
        for j in range(GRID_ROWS + 1):
            y = top + j * CELL_SIZE
            self.canvas.create_line(offset_x, y, offset_x + BOARD_W, y,
                                    fill=C_GRID, width=2)

        # Column letters (A, B, C, ...) centred above each column.
        for col in range(GRID_COLS):
            letter = chr(ord("A") + col)
            cx = offset_x + col * CELL_SIZE + CELL_SIZE // 2
            self.canvas.create_text(
                cx, top - BOARD_MARGIN // 2, text=letter, fill=C_CELL_COORD,
                font=FONT_COORD, anchor="center",
            )

        # Row numbers (1-10) centred to the left of each row.
        for row in range(GRID_ROWS):
            cy = top + row * CELL_SIZE + CELL_SIZE // 2
            self.canvas.create_text(
                offset_x - BOARD_MARGIN // 2, cy, text=str(row + 1), fill=C_CELL_COORD,
                font=FONT_COORD, anchor="center",
            )

    # ── Screen builders ───────────────────────────────────────────────────────

    def _build_menu(self) -> tk.Frame:
        frame = tk.Frame(
            self.root,
            width=CANVAS_W,
            height=CANVAS_H,
            bg=C_MENU_BG,
        )

        # Title
        tk.Label(
            frame, text=TITLE_TEXT,
            font=FONT_TITLE, bg=C_MENU_BG, fg=C_TITLE_SHAD,
        ).place(x=CANVAS_W // 2 + 3, y=55, anchor="n")
        tk.Label(
            frame, text=TITLE_TEXT,
            font=FONT_TITLE, bg=C_MENU_BG, fg=C_TITLE,
        ).place(x=CANVAS_W // 2, y=50, anchor="n")

        tk.Label(
            frame, text=SUBTITLE_TEXT,
            font=FONT_SUBTITLE, bg=C_MENU_BG, fg=C_LABEL_FG,
        ).place(x=CANVAS_W // 2, y=115, anchor="n")

        cx = CANVAS_W // 2

        make_button(
            frame, "👥  Ігрок проти Ігрока",
            lambda: self._start_players(),
        ).place(x=cx, y=200, anchor="n")

        make_button(
            frame, "🤖  Грати проти Бота",
            lambda: self._show_difficulty(),
            bg=C_BTN_SUCCESS, hover_bg=C_BTN_SUCCESS_H,
        ).place(x=cx, y=290, anchor="n")

        make_button(
            frame, "📖  Правила гри",
            self._show_rules,
            bg=C_BTN_PURPLE, hover_bg=C_BTN_PURPLE_H,
        ).place(x=cx, y=380, anchor="n")

        make_button(
            frame, "❌  Вийти",
            self._on_close,
            bg=C_BTN_DANGER, hover_bg=C_BTN_DANGER_H,
        ).place(x=cx, y=470, anchor="n")

        return frame

    def _build_difficulty_screen(self) -> tk.Frame:
        frame = tk.Frame(
            self.root,
            width=CANVAS_W,
            height=CANVAS_H,
            bg=C_MENU_BG,
        )

        tk.Label(
            frame, text="Оберіть складність",
            font=FONT_TITLE, bg=C_MENU_BG, fg=C_TITLE,
        ).place(x=CANVAS_W // 2, y=80, anchor="n")

        cx = CANVAS_W // 2
        difficulties = [
            ("🌊  Легко (Випадковий)",  Difficulty.EASY,   C_BTN_SUCCESS,  C_BTN_SUCCESS_H),
            ("⚓  Середньо (Мисливець)", Difficulty.MEDIUM, C_BTN_DEFAULT,  C_BTN_HOVER),
            ("💣  Важко (Снайпер)",      Difficulty.HARD,   C_BTN_DANGER,   C_BTN_DANGER_H),
        ]
        for i, (label, diff, bg, hbg) in enumerate(difficulties):
            make_button(
                frame, label,
                lambda d=diff: self._start_bot(d),
                bg=bg, hover_bg=hbg,
            ).place(x=cx, y=220 + i * 100, anchor="n")

        make_button(
            frame, "← Назад",
            self._show_menu,
            bg=C_BTN_PURPLE, hover_bg=C_BTN_PURPLE_H,
            width=12, height=1,
            font=FONT_BTN,
        ).place(x=cx, y=540, anchor="n")

        return frame

    # ── Screen transitions ────────────────────────────────────────────────────

    def _show_menu(self) -> None:
        self._diff_frame.place_forget()
        self._hide_game_buttons()
        self._status_label.config(text="")
        self._p1_label.config(fg=C_TURN_INACTIVE)
        self._p2_label.config(fg=C_TURN_INACTIVE)
        self._menu_frame.place(x=0, y=0)

    def _show_difficulty(self) -> None:
        self._menu_frame.place_forget()
        self._diff_frame.place(x=0, y=0)

    def _show_game_screen(self) -> None:
        self._menu_frame.place_forget()
        self._diff_frame.place_forget()
        self._show_game_buttons()
        self._update_turn_labels()

    def _show_game_buttons(self) -> None:
        btn_x = BOARD_MARGIN + BOARD_W + 14
        self._btn_show_p1.place(x=btn_x, y=BOARD_MARGIN + 40)
        self._btn_show_p2.place(x=btn_x, y=BOARD_MARGIN + 96)
        self._btn_restart.place(x=btn_x, y=BOARD_MARGIN + 152)
        self._btn_menu.place(x=btn_x, y=BOARD_MARGIN + 208)

    def _hide_game_buttons(self) -> None:
        for btn in [self._btn_show_p1, self._btn_show_p2,
                    self._btn_restart, self._btn_menu]:
            btn.place_forget()

    # ── Game start / restart ──────────────────────────────────────────────────

    def _start_players(self) -> None:
        self._mode = GameMode.PLAYERS
        self._p2_label.config(text="Ігрок №2")
        self._start_game()

    def _start_bot(self, difficulty: str) -> None:
        self._mode = GameMode.BOT
        self._difficulty = difficulty
        self._p2_label.config(text="🤖 Бот")
        self._start_game()

    def _start_game(self) -> None:
        self._clear_game_items()
        self._ships_revealed_p1 = False
        self._ships_revealed_p2 = False
        self._game = Game(self._mode, self._difficulty)
        self._show_game_screen()
        self._set_status("Хід: Ігрок №1 — натисніть на правому полі, щоб стріляти")

    def _restart_game(self) -> None:
        if self._game is None:
            return
        if not messagebox.askyesno("Почати заново?",
                                   "Розпочати гру знову?"):
            return
        self._clear_game_items()
        self._ships_revealed_p1 = False
        self._ships_revealed_p2 = False
        self._game.restart()
        self._update_turn_labels()
        self._set_status("Хід: Ігрок №1 — нова гра розпочата!")

    # ── Canvas click handling ─────────────────────────────────────────────────

    def _on_canvas_click(self, event: tk.Event) -> None:
        if self._game is None or self._game.game_over:
            return

        # Translate pixel → grid coordinates
        row, col, board_id = self._pixel_to_cell(event.x, event.y)
        if row is None:
            return

        # Determine whose click this is and what board they are targeting.
        turn = self._game.current_turn
        # P1 clicks on the RIGHT board (P2's ships).
        # P2 / bot clicks on the LEFT board (P1's ships).
        if turn == "p1" and board_id != "right":
            return
        if turn == "p2" and board_id != "left":
            return

        self._process_shot(row, col)

    def _pixel_to_cell(
        self, px: int, py: int
    ) -> tuple[Optional[int], Optional[int], Optional[str]]:
        """
        Convert canvas pixel coordinates to (row, col, board_id).
        board_id is "left" for P1's board, "right" for P2's board, or None.
        """
        py -= BOARD_MARGIN
        px_left = px - BOARD_MARGIN
        if py < 0 or py >= BOARD_H:
            return None, None, None
        row = py // CELL_SIZE
        if 0 <= px_left < BOARD_W:
            col = px_left // CELL_SIZE
            return row, col, "left"
        right_start = BOARD_W + GUTTER_W
        px_right = px_left - right_start
        if 0 <= px_right < BOARD_W:
            col = px_right // CELL_SIZE
            return row, col, "right"
        return None, None, None

    def _process_shot(self, row: int, col: int) -> None:
        """Fire the shot and update the UI based on the game event."""
        if self._game is None:
            return

        try:
            state = self._game.fire(row, col)
        except ValueError:
            return  # Already shot here — ignore silently.

        # Draw the result on the correct board.
        if state.shooter == "p1":
            self._draw_shot(row, col, board="right",
                            hit=state.event in (EVT_HIT, EVT_SUNK, EVT_SUNK_ALL))
        else:
            self._draw_shot(row, col, board="left",
                            hit=state.event in (EVT_HIT, EVT_SUNK, EVT_SUNK_ALL))

        # Win condition
        if state.event == EVT_SUNK_ALL:
            self._handle_win(state.shooter)
            return

        # Sunk — draw outline around the sunken ship
        if state.event == EVT_SUNK and state.sunk_ship:
            self._draw_sunk_ship(
                state.sunk_ship,
                board="right" if state.shooter == "p1" else "left",
            )

        # Status update
        if state.event == EVT_MISS:
            who = "Ігрок №1" if state.current_turn == "p1" else (
                "Бот" if self._mode == GameMode.BOT else "Ігрок №2"
            )
            self._set_status(f"Промах! Хід: {who}")
        elif state.event == EVT_HIT:
            who_shot = "Ігрок №1" if state.shooter == "p1" else (
                "Бот" if self._mode == GameMode.BOT else "Ігрок №2"
            )
            self._set_status(f"Влучання! {who_shot} ходить знову!")
        elif state.event == EVT_SUNK:
            who_shot = "Ігрок №1" if state.shooter == "p1" else (
                "Бот" if self._mode == GameMode.BOT else "Ігрок №2"
            )
            self._set_status(f"Потоплено корабель! {who_shot} ходить знову!")

        self._update_turn_labels()

        # Schedule bot turn if needed.
        if (
            not self._game.game_over
            and self._mode == GameMode.BOT
            and self._game.current_turn == "p2"
        ):
            self.root.after(500, self._bot_turn)

    def _bot_turn(self) -> None:
        """Execute one bot shot (called via ``after``)."""
        if self._game is None or self._game.game_over:
            return
        if self._game.current_turn != "p2":
            return

        try:
            state = self._game.bot_fire()
        except Exception:
            return

        self._draw_shot(
            state.target_row, state.target_col,
            board="left",
            hit=state.event in (EVT_HIT, EVT_SUNK, EVT_SUNK_ALL),
        )

        if state.event == EVT_SUNK_ALL:
            self._handle_win(state.shooter)
            return

        if state.event == EVT_SUNK and state.sunk_ship:
            self._draw_sunk_ship(state.sunk_ship, board="left")

        if state.event == EVT_MISS:
            self._set_status("Бот промахнувся! Ваш хід")
        elif state.event == EVT_HIT:
            self._set_status("Бот влучив! Бот ходить знову…")
        elif state.event == EVT_SUNK:
            self._set_status("Бот потопив ваш корабель! Бот ходить знову…")

        self._update_turn_labels()

        # If bot hit (gets another turn), schedule another bot shot.
        if (
            not self._game.game_over
            and self._game.current_turn == "p2"
        ):
            self.root.after(600, self._bot_turn)

    # ── Drawing helpers ───────────────────────────────────────────────────────

    def _offset_x(self, board: str) -> int:
        base = BOARD_MARGIN if board == "left" else BOARD_MARGIN + BOARD_W + GUTTER_W
        return base

    def _offset_y(self) -> int:
        return BOARD_MARGIN

    def _draw_shot(self, row: int, col: int, board: str, hit: bool) -> None:
        """Draw a hit marker or miss marker at (row, col) on *board*."""
        ox = self._offset_x(board)
        oy = self._offset_y()
        x0 = ox + col * CELL_SIZE
        y0 = oy + row * CELL_SIZE
        x1 = x0 + CELL_SIZE
        y1 = y0 + CELL_SIZE
        pad = max(4, CELL_SIZE // 8)

        if hit:
            # Soft glow circle behind the cross, then a rounded blue cross.
            glow_id = self.canvas.create_oval(
                x0 + pad - 2, y0 + pad - 2, x1 - pad + 2, y1 - pad + 2,
                fill=C_HIT_GLOW, outline="",
            )
            arm = max(3, CELL_SIZE // 9)
            cx_id = self.canvas.create_rectangle(
                x0 + pad, y0 + CELL_SIZE // 2 - arm,
                x1 - pad, y0 + CELL_SIZE // 2 + arm,
                fill=C_HIT_CROSS, outline="",
            )
            cy_id = self.canvas.create_rectangle(
                x0 + CELL_SIZE // 2 - arm, y0 + pad,
                x0 + CELL_SIZE // 2 + arm, y1 - pad,
                fill=C_HIT_CROSS, outline="",
            )
            # Rounded caps at the ends of each cross arm.
            r = arm
            caps = [
                (x0 + pad, y0 + CELL_SIZE // 2),
                (x1 - pad, y0 + CELL_SIZE // 2),
                (x0 + CELL_SIZE // 2, y0 + pad),
                (x0 + CELL_SIZE // 2, y1 - pad),
            ]
            cap_ids = []
            for cx, cy in caps:
                cap_ids.append(self.canvas.create_oval(
                    cx - r, cy - r, cx + r, cy + r,
                    fill=C_HIT_CROSS, outline="",
                ))
            self._game_items.extend([glow_id, cx_id, cy_id, *cap_ids])
        else:
            # Clean ring with a solid centre dot.
            ring_w = max(3, CELL_SIZE // 12)
            ring_id = self.canvas.create_oval(
                x0 + pad, y0 + pad, x1 - pad, y1 - pad,
                outline=C_MISS_OUTER, width=ring_w, fill=C_MISS_INNER,
            )
            dot = max(3, CELL_SIZE // 10)
            cx, cy = (x0 + x1) // 2, (y0 + y1) // 2
            dot_id = self.canvas.create_oval(
                cx - dot, cy - dot, cx + dot, cy + dot,
                fill=C_MISS_OUTER, outline="",
            )
            self._game_items.extend([ring_id, dot_id])

    def _draw_sunk_ship(self, ship, board: str) -> None:
        """Draw a dark rounded border around each cell of a sunk ship."""
        ox = self._offset_x(board)
        oy = self._offset_y()
        for r, c in ship.cells():
            x0 = ox + c * CELL_SIZE
            y0 = oy + r * CELL_SIZE
            border_id = self.canvas.create_rectangle(
                x0 + 2, y0 + 2,
                x0 + CELL_SIZE - 2, y0 + CELL_SIZE - 2,
                outline="#b71c1c", width=3, fill="",
            )
            self._game_items.append(border_id)

    def _draw_all_ships(self, board: str) -> None:
        """Reveal all ships on *board* (used by debug buttons)."""
        if self._game is None:
            return
        source = self._game.board_p1 if board == "left" else self._game.board_p2
        ox = self._offset_x(board)
        oy = self._offset_y()

        for ship in source.ships:
            for r, c in ship.cells():
                was_hit = source.is_hit(r, c)
                color = C_SHIP_HIT if was_hit else C_SHIP_INTACT
                item_id = self.canvas.create_rectangle(
                    ox + c * CELL_SIZE + 2,
                    oy + r * CELL_SIZE + 2,
                    ox + c * CELL_SIZE + CELL_SIZE - 2,
                    oy + r * CELL_SIZE + CELL_SIZE - 2,
                    fill=color, outline="",
                )
                self._game_items.append(item_id)

    # ── Button actions ────────────────────────────────────────────────────────

    def _show_ships_p1(self) -> None:
        if not self._ships_revealed_p1:
            self._draw_all_ships("left")
            self._ships_revealed_p1 = True

    def _show_ships_p2(self) -> None:
        if not self._ships_revealed_p2:
            self._draw_all_ships("right")
            self._ships_revealed_p2 = True

    # ── Win handling ──────────────────────────────────────────────────────────

    def _handle_win(self, winner: str) -> None:
        """Show a win dialog and offer to restart."""
        if winner == "p1":
            title = "🏆 Перемога!"
            msg = "Ігрок №1 переміг!"
        elif self._mode == GameMode.BOT:
            title = "💀 Поразка"
            msg = "Бот знищив усі ваші кораблі!"
        else:
            title = "🏆 Перемога!"
            msg = "Ігрок №2 переміг!"

        self._set_status(f"{msg}")
        self._p1_label.config(fg=C_TURN_INACTIVE)
        self._p2_label.config(fg=C_TURN_INACTIVE)

        # Reveal all ships at game end.
        self._draw_all_ships("left")
        self._draw_all_ships("right")

        play_again = messagebox.askyesno(title, f"{msg}\n\nЗіграти ще раз?")
        if play_again:
            self._restart_game()
        else:
            self._show_menu()

    # ── UI state helpers ──────────────────────────────────────────────────────

    def _set_status(self, text: str) -> None:
        self._status_label.config(text=text)

    def _update_turn_labels(self) -> None:
        if self._game is None:
            return
        turn = self._game.current_turn
        self._p1_label.config(
            fg=C_TURN_ACTIVE if turn == "p1" else C_TURN_INACTIVE
        )
        self._p2_label.config(
            fg=C_TURN_ACTIVE if turn == "p2" else C_TURN_INACTIVE
        )

    def _clear_game_items(self) -> None:
        """Remove all dynamically placed canvas items."""
        for item_id in self._game_items:
            self.canvas.delete(item_id)
        self._game_items.clear()

    # ── App lifecycle ─────────────────────────────────────────────────────────

    def _on_close(self) -> None:
        if messagebox.askokcancel("Вийти", "Хочете вийти з гри?"):
            self.root.destroy()

    @staticmethod
    def _show_rules() -> None:
        rules = (
            "ПРАВИЛА ГРИ\n\n"
            "🖱  Ліва кнопка миші — постріл\n\n"
            "⚓  Розташування кораблів:\n"
            "  • 1 × Лінкор (4 клітинки)\n"
            "  • 2 × Крейсер (3 клітинки)\n"
            "  • 3 × Есмінець (2 клітинки)\n"
            "  • 4 × Підводний човен (1 клітинка)\n\n"
            "🎯  Влучання дає ще один постріл.\n"
            "🏆  Мета: знищити всі кораблі противника."
        )
        messagebox.showinfo("Правила гри", rules)
