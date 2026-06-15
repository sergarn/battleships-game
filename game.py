"""
game.py — Core game-state machine.

This module is intentionally free of any Tkinter imports.  All rules live
here; the UI layer (ui.py) calls into this module and reacts to the results.

Classes
-------
GameState   A snapshot of the current game (whose turn, winner, etc.).
Game        The main controller: accepts player actions, validates them,
            updates both boards, and signals results.

Events returned by ``Game.fire()``
-----------------------------------
"miss"      – the shot hit water on the targeted board.
"hit"       – the shot hit a ship cell; the shooter fires again.
"sunk"      – the shot sank an entire ship.
"sunk_all"  – the shot sank the last ship; game is over.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from config import GameMode, Difficulty
from ships import Board, Ship, place_ships
from ai import BotAI


# ─── Game event constants ─────────────────────────────────────────────────────

EVT_MISS    = "miss"
EVT_HIT     = "hit"
EVT_SUNK    = "sunk"
EVT_SUNK_ALL= "sunk_all"


@dataclass
class GameState:
    """
    Immutable-ish snapshot passed to the UI after each action.

    Attributes
    ----------
    event           One of EVT_* constants.
    shooter         "p1" | "p2" — who fired the shot.
    target_row      Row that was shot.
    target_col      Col that was shot.
    sunk_ship       The Ship object if the event is EVT_SUNK / EVT_SUNK_ALL.
    current_turn    Who shoots next.
    winner          "p1" | "p2" | None.
    """

    event: str
    shooter: str
    target_row: int
    target_col: int
    sunk_ship: Optional[Ship] = None
    current_turn: str = "p1"
    winner: Optional[str] = None


class Game:
    """
    Manages two boards, tracks whose turn it is, delegates to ``BotAI`` when
    playing against the computer, and exposes a single ``fire()`` method for
    the UI to call.
    """

    def __init__(
        self,
        mode: str = GameMode.PLAYERS,
        difficulty: str = Difficulty.MEDIUM,
    ) -> None:
        self.mode = mode
        self.difficulty = difficulty

        # Board for player 1 (left side) and player 2 / bot (right side)
        self.board_p1: Board = Board()
        self.board_p2: Board = Board()

        # Which player shoots next.  "p1" always goes first.
        self.current_turn: str = "p1"

        self.winner: Optional[str] = None
        self.game_over: bool = False

        # Bot AI instance (only used when mode == GameMode.BOT)
        self.bot: Optional[BotAI] = BotAI(difficulty) if mode == GameMode.BOT else None

        self._init_boards()

    # ── Setup ─────────────────────────────────────────────────────────────────

    def _init_boards(self) -> None:
        place_ships(self.board_p1)
        place_ships(self.board_p2)

    def restart(self) -> None:
        """Reset everything for a new game without recreating the object."""
        self.current_turn = "p1"
        self.winner = None
        self.game_over = False
        if self.bot:
            self.bot.reset()
        self._init_boards()

    # ── Player actions ────────────────────────────────────────────────────────

    def fire(self, row: int, col: int) -> GameState:
        """
        Fire a shot at (row, col) on behalf of the *current* player.

        The target board is always the *opponent's* board:
        - if current_turn == "p1" → shoot board_p2
        - if current_turn == "p2" → shoot board_p1

        Returns a ``GameState`` describing the outcome.
        Raises ``ValueError`` if the cell was already shot or the game is over.
        """
        if self.game_over:
            raise ValueError("Cannot fire: the game is already over.")

        shooter = self.current_turn
        target_board = self.board_p2 if shooter == "p1" else self.board_p1

        if target_board.was_shot(row, col):
            raise ValueError(f"Cell ({row},{col}) has already been targeted.")

        hit = target_board.shoot(row, col)

        # Notify bot AI of the result (only relevant when bot fires, but safe
        # to call always — the bot ignores calls when difficulty is EASY)
        if shooter == "p2" and self.bot:
            if hit:
                self.bot.on_hit(row, col)
            else:
                self.bot.on_miss(row, col)

        # Check if a ship was sunk.
        sunk: Optional[Ship] = None
        if hit:
            sunk = target_board.ship_sunk(row, col)
            if sunk:
                target_board.mark_sunk_surroundings(sunk)
                if shooter == "p2" and self.bot:
                    self.bot.on_sunk(sunk)

        # Check win condition.
        if target_board.all_ships_sunk():
            self.game_over = True
            self.winner = shooter
            return GameState(
                event=EVT_SUNK_ALL,
                shooter=shooter,
                target_row=row,
                target_col=col,
                sunk_ship=sunk,
                current_turn=shooter,
                winner=shooter,
            )

        # Determine who shoots next.
        # Classic Battleship rule: a hit earns another shot.
        if hit:
            # Shooter keeps their turn.
            event = EVT_SUNK if sunk else EVT_HIT
        else:
            event = EVT_MISS
            # Switch turns.
            self.current_turn = "p2" if shooter == "p1" else "p1"

        return GameState(
            event=event,
            shooter=shooter,
            target_row=row,
            target_col=col,
            sunk_ship=sunk,
            current_turn=self.current_turn,
            winner=None,
        )

    def bot_fire(self) -> GameState:
        """
        Let the bot choose and fire a shot (only valid in BOT mode).
        Raises ``RuntimeError`` if called in PLAYERS mode or out of turn.
        """
        if self.mode != GameMode.BOT:
            raise RuntimeError("bot_fire() is only valid in BOT mode.")
        if self.current_turn != "p2":
            raise RuntimeError("It is not the bot's turn.")
        if self.bot is None:
            raise RuntimeError("BotAI was not initialised.")

        row, col = self.bot.choose_shot(self.board_p1)
        return self.fire(row, col)
