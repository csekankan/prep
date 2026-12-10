# LLD 07 — Tic-Tac-Toe (N×N)

## Requirements
- N×N board (default 3), two players with symbols X and O, alternate turns.
- Reject invalid moves (out of range, occupied, wrong player's turn, game over).
- Detect a win (full row, column, or diagonal) or a draw.
- Win detection must be **O(1) per move**, not a full board scan (classic follow-up).
- Support a pluggable player type: human input or a simple bot.

## Entities
| Entity | Responsibility |
|---|---|
| `Symbol` | X / O |
| `Board` | grid, `place()`, O(1) win check with counters |
| `Player` (Protocol) | `choose_move(board)`; `ScriptedPlayer`, `BotPlayer` |
| `Game` | turn order, status, history |

### O(1) win detection
Keep a counter per row, per column, and for both diagonals. X adds +1, O adds −1. After a move at (r, c), if any
of `rows[r]`, `cols[c]`, `diag` (when r == c), `anti` (when r + c == n − 1) has absolute value `n`, that player won.

## Code

```python
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Protocol


class Symbol(Enum):
    X = 1
    O = -1


class Status(Enum):
    IN_PROGRESS = "in progress"
    X_WON = "X won"
    O_WON = "O won"
    DRAW = "draw"


class InvalidMove(Exception): ...


class Board:
    def __init__(self, n: int = 3):
        self.n = n
        self.grid: list[list[Symbol | None]] = [[None] * n for _ in range(n)]
        self.rows = [0] * n
        self.cols = [0] * n
        self.diag = 0
        self.anti = 0
        self.moves = 0

    def place(self, r: int, c: int, s: Symbol) -> bool:
        """Place a symbol; return True if this move wins."""
        if not (0 <= r < self.n and 0 <= c < self.n):
            raise InvalidMove(f"({r}, {c}) is off the board")
        if self.grid[r][c] is not None:
            raise InvalidMove(f"({r}, {c}) is taken")
        self.grid[r][c] = s
        self.moves += 1
        v, n = s.value, self.n
        self.rows[r] += v
        self.cols[c] += v
        if r == c:
            self.diag += v
        if r + c == n - 1:
            self.anti += v
        return n in (abs(self.rows[r]), abs(self.cols[c]), abs(self.diag), abs(self.anti))

    def empty_cells(self) -> list[tuple[int, int]]:
        return [(r, c) for r in range(self.n) for c in range(self.n) if self.grid[r][c] is None]

    def full(self) -> bool:
        return self.moves == self.n * self.n

    def render(self) -> str:
        return "\n".join(" ".join(cell.name if cell else "." for cell in row) for row in self.grid)


class Player(Protocol):
    name: str
    symbol: Symbol
    def choose_move(self, board: Board) -> tuple[int, int]: ...


@dataclass
class ScriptedPlayer:
    name: str
    symbol: Symbol
    moves: list[tuple[int, int]]

    def choose_move(self, board):
        return self.moves.pop(0)


@dataclass
class BotPlayer:
    """Win if possible, else block the opponent, else take center, else first free cell."""
    name: str
    symbol: Symbol

    def choose_move(self, board):
        n = board.n
        for target in (self.symbol.value * (n - 1), -self.symbol.value * (n - 1)):   # win, then block
            for r, c in board.empty_cells():
                if target in (board.rows[r], board.cols[c]) \
                        or (r == c and board.diag == target) \
                        or (r + c == n - 1 and board.anti == target):
                    return r, c
        center = (n // 2, n // 2)
        return center if center in board.empty_cells() else board.empty_cells()[0]


@dataclass
class Game:
    x: Player
    o: Player
    n: int = 3
    board: Board = field(init=False)
    status: Status = Status.IN_PROGRESS
    history: list[tuple[str, int, int]] = field(default_factory=list)

    def __post_init__(self):
        self.board = Board(self.n)
        self._current = self.x

    def move(self, player: Player, r: int, c: int) -> Status:
        if self.status is not Status.IN_PROGRESS:
            raise InvalidMove("game is over")
        if player is not self._current:
            raise InvalidMove(f"not {player.name}'s turn")
        won = self.board.place(r, c, player.symbol)
        self.history.append((player.name, r, c))
        if won:
            self.status = Status.X_WON if player.symbol is Symbol.X else Status.O_WON
        elif self.board.full():
            self.status = Status.DRAW
        else:
            self._current = self.o if player is self.x else self.x
        return self.status

    def play(self) -> Status:
        while self.status is Status.IN_PROGRESS:
            r, c = self._current.choose_move(self.board)
            self.move(self._current, r, c)
        return self.status


def main() -> None:
    asha = ScriptedPlayer("Asha", Symbol.X, [(0, 0), (1, 1), (2, 2)])
    ravi = ScriptedPlayer("Ravi", Symbol.O, [(0, 1), (0, 2)])
    g = Game(asha, ravi)
    print(g.play())
    print(g.board.render())

    g2 = Game(ScriptedPlayer("A", Symbol.X, []), ScriptedPlayer("B", Symbol.O, []))
    g2.move(g2.x, 1, 1)
    for bad in [(g2.x, 0, 0), (g2.o, 1, 1), (g2.o, 3, 0)]:
        try:
            g2.move(*bad)
        except InvalidMove as e:
            print("invalid:", e)

    bots = Game(BotPlayer("Bot1", Symbol.X), BotPlayer("Bot2", Symbol.O))
    print("bot vs bot:", bots.play().value)
    print(bots.board.render())

    big = Game(BotPlayer("X-bot", Symbol.X), BotPlayer("O-bot", Symbol.O), n=5)
    print("5x5 bot vs bot:", big.play().value)


if __name__ == "__main__":
    main()
```

Output:

```
Status.X_WON
X O O
. X .
. . X
invalid: not A's turn
invalid: (1, 1) is taken
invalid: (3, 0) is off the board
bot vs bot: O won
O X X
X X .
O O O
5x5 bot vs bot: draw
```

The 3×3 bot game shows the limit of a "win, else block" heuristic: O created a **fork** (two threats at once, column 0
and row 2); X blocked one and lost to the other. Minimax (below) never falls for this.

## Design decisions
- **Counters make win detection O(1)** per move and O(n) memory, instead of O(n²) scanning.
- **Player as a Protocol**: human (reads input), scripted (tests), bot, or remote player (WebSocket) all plug in.
- `Game` validates turn order and status; `Board` validates positions. Each class owns its own rules.

## Follow-up questions
- **K-in-a-row on a large board (Gomoku)?** Counters no longer work; check the 4 directions from the last move, counting consecutive symbols: O(k).
- **Perfect bot?** Minimax with alpha-beta pruning (fine for 3×3; too slow for big boards without heuristics).
- **Online multiplayer?** A `GameService` storing games by ID with a lock per game; moves arrive via WebSocket (Chapter 13).
- **Undo?** Store moves; to undo, reverse the counter updates and clear the cell.
