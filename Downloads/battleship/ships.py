"""
ships.py — Ship generation and board management.

Responsibilities
----------------
* ``Board``         – a 2-D grid that knows where ships sit and which cells
                      have been shot at.  Both the player's board (ships
                      visible) and the enemy board (ships hidden) are the same
                      object; visibility is a UI concern.
* ``place_ships``   – generate a random, valid ship layout for any Board.
* ``Ship``          – lightweight data class describing one ship.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import Optional

from config import GRID_COLS, GRID_ROWS, SHIP_CATALOGUE


# ─── Data types ───────────────────────────────────────────────────────────────

@dataclass
class Ship:
    """A single ship placed on the board."""

    length: int
    row: int
    col: int
    horizontal: bool = True
    ship_id: int = 0       # unique index (1-based) used in the grid matrix

    def cells(self) -> list[tuple[int, int]]:
        """Return all (row, col) pairs occupied by this ship."""
        if self.horizontal:
            return [(self.row, self.col + j) for j in range(self.length)]
        return [(self.row + j, self.col) for j in range(self.length)]

    def is_alive(self, hit_grid: list[list[bool]]) -> bool:
        """Return True when at least one cell has not been hit yet."""
        return any(not hit_grid[r][c] for r, c in self.cells())


@dataclass
class Board:
    """
    Represents one player's sea.

    Attributes
    ----------
    cols, rows      grid dimensions
    ship_grid       integer matrix; 0 = water, N = ship_id
    hit_grid        bool matrix; True = this cell has been shot at
    ships           list of Ship objects on this board
    """

    cols: int = GRID_COLS
    rows: int = GRID_ROWS
    ship_grid: list[list[int]] = field(default_factory=list)
    hit_grid: list[list[bool]] = field(default_factory=list)
    ships: list[Ship] = field(default_factory=list)

    def __post_init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        """Clear all grids and ship data."""
        self.ship_grid = [[0] * self.cols for _ in range(self.rows)]
        self.hit_grid  = [[False] * self.cols for _ in range(self.rows)]
        self.ships     = []

    # ── Querying ──────────────────────────────────────────────────────────────

    def has_ship(self, row: int, col: int) -> bool:
        return self.ship_grid[row][col] > 0

    def was_shot(self, row: int, col: int) -> bool:
        return self.hit_grid[row][col]

    def is_hit(self, row: int, col: int) -> bool:
        """Cell was shot AND contained a ship."""
        return self.hit_grid[row][col] and self.has_ship(row, col)

    def is_miss(self, row: int, col: int) -> bool:
        """Cell was shot AND was water."""
        return self.hit_grid[row][col] and not self.has_ship(row, col)

    def all_ships_sunk(self) -> bool:
        """True when every ship cell has been hit."""
        return all(
            self.hit_grid[r][c]
            for ship in self.ships
            for r, c in ship.cells()
        )

    def ship_sunk(self, row: int, col: int) -> Optional[Ship]:
        """
        If the ship that occupies (row, col) has just been sunk, return it;
        otherwise return None.  Call *after* recording the hit.
        """
        sid = self.ship_grid[row][col]
        if sid == 0:
            return None
        ship = next((s for s in self.ships if s.ship_id == sid), None)
        if ship is None:
            return None
        if not ship.is_alive(self.hit_grid):
            return ship
        return None

    # ── Mutation ──────────────────────────────────────────────────────────────

    def shoot(self, row: int, col: int) -> bool:
        """
        Record a shot at (row, col).  Returns True if a ship was hit,
        False for a miss.  Raises ValueError if the cell was already shot.
        """
        if self.hit_grid[row][col]:
            raise ValueError(f"Cell ({row},{col}) was already shot.")
        self.hit_grid[row][col] = True
        return self.ship_grid[row][col] > 0

    def mark_sunk_surroundings(self, ship: Ship) -> None:
        """
        After a ship is confirmed sunk, mark all surrounding water cells as
        'shot' so the shooter does not waste turns on them.
        """
        for r, c in ship.cells():
            for dr in (-1, 0, 1):
                for dc in (-1, 0, 1):
                    nr, nc = r + dr, c + dc
                    if (
                        0 <= nr < self.rows
                        and 0 <= nc < self.cols
                        and not self.hit_grid[nr][nc]
                        and self.ship_grid[nr][nc] == 0
                    ):
                        self.hit_grid[nr][nc] = True   # auto-mark water


# ─── Ship placement ───────────────────────────────────────────────────────────

def _neighbours(row: int, col: int,
                rows: int, cols: int) -> list[tuple[int, int]]:
    """Return all valid adjacent cells (including diagonals)."""
    cells = []
    for dr in (-1, 0, 1):
        for dc in (-1, 0, 1):
            nr, nc = row + dr, col + dc
            if 0 <= nr < rows and 0 <= nc < cols:
                cells.append((nr, nc))
    return cells


def _can_place(ship_grid: list[list[int]],
               rows: int, cols: int,
               ship_row: int, ship_col: int,
               length: int, horizontal: bool) -> bool:
    """
    Return True when a ship of *length* can be placed at (ship_row, ship_col)
    in the given orientation without colliding with or touching existing ships.
    """
    if horizontal:
        if ship_col + length > cols:
            return False
        cells = [(ship_row, ship_col + j) for j in range(length)]
    else:
        if ship_row + length > rows:
            return False
        cells = [(ship_row + j, ship_col) for j in range(length)]

    checked: set[tuple[int, int]] = set()
    for r, c in cells:
        for nr, nc in _neighbours(r, c, rows, cols):
            if (nr, nc) not in checked:
                checked.add((nr, nc))
                if ship_grid[nr][nc] != 0:
                    return False
    return True


def place_ships(board: Board,
                catalogue: list[tuple[int, int]] = SHIP_CATALOGUE,
                max_attempts: int = 1_000) -> None:
    """
    Randomly place all ships defined in *catalogue* onto *board*.

    The catalogue is a list of (length, count) tuples.
    This function resets the board first, then retries the full layout up to
    *max_attempts* times until every ship fits without touching its neighbours.

    Raises
    ------
    RuntimeError  if a valid layout cannot be found within the attempt budget.
    """
    for attempt in range(max_attempts):
        board.reset()
        ship_id = 1
        success = True

        for length, count in catalogue:
            for _ in range(count):
                placed = False
                # Try up to 200 random positions per individual ship.
                for _ in range(200):
                    horizontal = random.choice([True, False])
                    r = random.randrange(board.rows)
                    c = random.randrange(board.cols)
                    if _can_place(board.ship_grid, board.rows, board.cols,
                                  r, c, length, horizontal):
                        ship = Ship(
                            length=length,
                            row=r,
                            col=c,
                            horizontal=horizontal,
                            ship_id=ship_id,
                        )
                        for sr, sc in ship.cells():
                            board.ship_grid[sr][sc] = ship_id
                        board.ships.append(ship)
                        ship_id += 1
                        placed = True
                        break

                if not placed:
                    success = False
                    break
            if not success:
                break

        if success:
            return   # layout is complete

    raise RuntimeError(
        f"Could not place ships after {max_attempts} attempts. "
        "Check SHIP_CATALOGUE vs grid dimensions."
    )
