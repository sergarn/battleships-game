"""
ai.py — Computer-controlled opponent.

Three difficulty tiers are provided:

Easy   – purely random shots on cells not yet targeted.
Medium – random until a hit is scored, then "hunts" the remaining cells of
         the wounded ship in cardinal directions (the classic strategy).
Hard   – same as Medium but also locks onto the axis of the first two
         confirmed hits on the same ship, eliminating wasted shots.

The ``BotAI`` class exposes a single public method: ``choose_shot(board)``
which returns an (row, col) tuple.  It does NOT modify the board; the caller
is responsible for calling ``board.shoot()`` and updating ``BotAI`` via the
``on_hit`` / ``on_miss`` / ``on_sunk`` callbacks.
"""

from __future__ import annotations

import random
from collections import deque
from typing import Optional

from config import GRID_COLS, GRID_ROWS, Difficulty
from ships import Board, Ship


class BotAI:
    """
    Encapsulates the bot's targeting memory and decision logic.

    Parameters
    ----------
    difficulty : str
        One of the ``Difficulty`` class constants defined in config.py.
    cols, rows : int
        Grid dimensions (defaults to values from config).
    """

    def __init__(
        self,
        difficulty: str = Difficulty.MEDIUM,
        cols: int = GRID_COLS,
        rows: int = GRID_ROWS,
    ) -> None:
        self.difficulty = difficulty
        self.cols = cols
        self.rows = rows

        # Cells not yet targeted — start with the full grid.
        self._untargeted: list[tuple[int, int]] = [
            (r, c) for r in range(rows) for c in range(cols)
        ]
        random.shuffle(self._untargeted)

        # Hunt-mode state (Medium / Hard)
        self._hunt_queue: deque[tuple[int, int]] = deque()
        self._first_hit: Optional[tuple[int, int]] = None
        self._last_hit: Optional[tuple[int, int]] = None
        self._hit_axis: Optional[str] = None    # "row" or "col"

    # ── Public interface ──────────────────────────────────────────────────────

    def choose_shot(self, board: Board) -> tuple[int, int]:
        """
        Return the next (row, col) to shoot.

        The cell is guaranteed to be within bounds and not yet shot on *board*.
        """
        if self.difficulty == Difficulty.EASY:
            return self._random_shot(board)
        if self.difficulty in (Difficulty.MEDIUM, Difficulty.HARD):
            return self._hunt_target_shot(board)
        return self._random_shot(board)

    def on_hit(self, row: int, col: int) -> None:
        """Inform the AI that the last shot was a hit (ship NOT yet sunk)."""
        if self.difficulty == Difficulty.EASY:
            return

        if self._first_hit is None:
            self._first_hit = (row, col)
            # Queue the four cardinal neighbours.
            self._enqueue_neighbours(row, col)
        else:
            self._last_hit = (row, col)
            if self.difficulty == Difficulty.HARD:
                self._lock_axis(row, col)

    def on_miss(self, _row: int, _col: int) -> None:
        """Inform the AI that the last shot was a miss."""
        # For Hard mode: if we're axis-locked and the queue in that direction
        # is exhausted, try the opposite direction from the first hit.
        if self.difficulty == Difficulty.HARD and self._hit_axis:
            if not self._hunt_queue:
                self._extend_axis_opposite()

    def on_sunk(self, ship: Ship) -> None:
        """Inform the AI that a ship has just been sunk."""
        # Reset hunt state so the AI goes back to searching.
        self._hunt_queue.clear()
        self._first_hit = None
        self._last_hit = None
        self._hit_axis = None

    def reset(self) -> None:
        """Start fresh (used when the game restarts)."""
        self.__init__(self.difficulty, self.cols, self.rows)

    # ── Internal helpers ──────────────────────────────────────────────────────

    def _random_shot(self, board: Board) -> tuple[int, int]:
        """Pick any untargeted cell at random."""
        return self._pop_valid(board)

    def _hunt_target_shot(self, board: Board) -> tuple[int, int]:
        """
        If we are in hunt mode (queue is non-empty) fire from the queue,
        skipping cells already shot.  Otherwise fall back to a random shot.
        """
        while self._hunt_queue:
            candidate = self._hunt_queue.popleft()
            r, c = candidate
            if self._is_valid(r, c, board):
                # Remove from untargeted pool to keep it consistent.
                try:
                    self._untargeted.remove(candidate)
                except ValueError:
                    pass   # already removed by a previous pop
                return candidate
        # No queued targets — fire randomly.
        return self._pop_valid(board)

    def _pop_valid(self, board: Board) -> tuple[int, int]:
        """
        Pop and return the first valid cell from the shuffled untargeted list.
        Cells may have been pre-marked by ``on_sunk`` surroundings, so we skip
        those.
        """
        while self._untargeted:
            cell = self._untargeted.pop()
            r, c = cell
            if not board.was_shot(r, c):
                return cell
        # Safety fallback — scan the whole board (should never be reached in
        # a normal game because the game ends before the board is exhausted).
        for r in range(self.rows):
            for c in range(self.cols):
                if not board.was_shot(r, c):
                    return r, c
        raise RuntimeError("No valid cells left to shoot — the board is full.")

    def _enqueue_neighbours(self, row: int, col: int) -> None:
        """Add the four cardinal neighbours of (row, col) to the hunt queue."""
        for dr, dc in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
            nr, nc = row + dr, col + dc
            if 0 <= nr < self.rows and 0 <= nc < self.cols:
                self._hunt_queue.append((nr, nc))

    def _lock_axis(self, row: int, col: int) -> None:
        """
        After two consecutive hits on the same ship, determine the axis and
        rebuild the queue in that direction only.
        """
        if self._first_hit is None:
            return
        fr, fc = self._first_hit
        if row == fr:
            self._hit_axis = "row"
            # Extend queue along the row in both directions.
            self._hunt_queue.clear()
            left = min(fc, col) - 1
            right = max(fc, col) + 1
            if 0 <= left < self.cols:
                self._hunt_queue.append((row, left))
            if 0 <= right < self.cols:
                self._hunt_queue.append((row, right))
        elif col == fc:
            self._hit_axis = "col"
            self._hunt_queue.clear()
            up   = min(fr, row) - 1
            down = max(fr, row) + 1
            if 0 <= up < self.rows:
                self._hunt_queue.append((up, col))
            if 0 <= down < self.rows:
                self._hunt_queue.append((down, col))

    def _extend_axis_opposite(self) -> None:
        """
        When the axis-locked direction is exhausted without sinking the ship,
        queue the opposite end from the first hit.
        """
        if self._first_hit is None or self._hit_axis is None:
            return
        fr, fc = self._first_hit
        if self._hit_axis == "row" and self._last_hit:
            # Try both extremes
            c_min = min(fc, self._last_hit[1]) - 1
            c_max = max(fc, self._last_hit[1]) + 1
            if 0 <= c_min < self.cols:
                self._hunt_queue.appendleft((fr, c_min))
            if 0 <= c_max < self.cols:
                self._hunt_queue.appendleft((fr, c_max))
        elif self._hit_axis == "col" and self._last_hit:
            r_min = min(fr, self._last_hit[0]) - 1
            r_max = max(fr, self._last_hit[0]) + 1
            if 0 <= r_min < self.rows:
                self._hunt_queue.appendleft((r_min, fc))
            if 0 <= r_max < self.rows:
                self._hunt_queue.appendleft((r_max, fc))

    @staticmethod
    def _is_valid(row: int, col: int, board: Board) -> bool:
        return (
            0 <= row < board.rows
            and 0 <= col < board.cols
            and not board.was_shot(row, col)
        )
