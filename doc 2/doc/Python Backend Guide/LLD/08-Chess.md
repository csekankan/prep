# LLD 08 — Chess

*Matches HLD guide: `Part 3/7. Chess Game.pdf`*

## Requirements
- Standard 8×8 board, two players (white moves first).
- Pieces: King, Queen, Rook, Bishop, Knight, Pawn, each with its own movement rules.
- Validate moves: piece rules, path not blocked, can't capture own piece, **can't leave your own king in check**.
- Detect **check**, **checkmate**, and **stalemate**.
- Pawn promotion (to queen by default). Move history.
- Out of scope for the core design (discuss as extensions): castling, en passant, draw by repetition / 50-move rule, clocks.

## Entities
| Entity | Responsibility |
|---|---|
| `Color`, `Position` | basics; positions parsed from algebraic notation (`"e2"`) |
| `Piece` (abstract) → `King`, `Queen`, `Rook`, `Bishop`, `Knight`, `Pawn` | generate **pseudo-legal** moves |
| `Board` | 8×8 grid, `piece_at`, `move`, `is_attacked`, copy for look-ahead |
| `Move` | from, to, piece, captured, promotion |
| `Game` | turn, legal-move filtering (no self-check), status, history |

Patterns: **polymorphism** (each piece knows its moves), sliding pieces share one helper (template-like reuse),
**Command** (`Move` objects for history/undo).

## Code

```python
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import Enum


class Color(Enum):
    WHITE = "white"
    BLACK = "black"

    @property
    def other(self) -> "Color":
        return Color.BLACK if self is Color.WHITE else Color.WHITE


class IllegalMove(Exception): ...


@dataclass(frozen=True)
class Pos:
    r: int      # 0..7 (rank 1..8)
    c: int      # 0..7 (file a..h)

    @classmethod
    def parse(cls, s: str) -> "Pos":
        if len(s) != 2 or s[0] not in "abcdefgh" or s[1] not in "12345678":
            raise IllegalMove(f"bad square {s!r}")
        return cls(int(s[1]) - 1, ord(s[0]) - ord("a"))

    def __str__(self) -> str:
        return f"{'abcdefgh'[self.c]}{self.r + 1}"

    def valid(self) -> bool:
        return 0 <= self.r < 8 and 0 <= self.c < 8

    def shift(self, dr: int, dc: int) -> "Pos":
        return Pos(self.r + dr, self.c + dc)


class Piece(ABC):
    symbol = "?"

    def __init__(self, color: Color):
        self.color = color

    def __str__(self) -> str:
        return self.symbol.upper() if self.color is Color.WHITE else self.symbol.lower()

    @abstractmethod
    def targets(self, board: "Board", at: Pos) -> list[Pos]:
        """Squares this piece attacks/moves to, ignoring whether its own king ends up in check."""

    def _slide(self, board, at, directions):
        out = []
        for dr, dc in directions:
            p = at.shift(dr, dc)
            while p.valid():
                other = board.piece_at(p)
                if other is None:
                    out.append(p)
                else:
                    if other.color is not self.color:
                        out.append(p)
                    break
                p = p.shift(dr, dc)
        return out

    def _steps(self, board, at, deltas):
        out = []
        for dr, dc in deltas:
            p = at.shift(dr, dc)
            if p.valid() and (board.piece_at(p) is None or board.piece_at(p).color is not self.color):
                out.append(p)
        return out


ORTHO = [(1, 0), (-1, 0), (0, 1), (0, -1)]
DIAG = [(1, 1), (1, -1), (-1, 1), (-1, -1)]


class Rook(Piece):
    symbol = "r"
    def targets(self, board, at): return self._slide(board, at, ORTHO)


class Bishop(Piece):
    symbol = "b"
    def targets(self, board, at): return self._slide(board, at, DIAG)


class Queen(Piece):
    symbol = "q"
    def targets(self, board, at): return self._slide(board, at, ORTHO + DIAG)


class Knight(Piece):
    symbol = "n"
    def targets(self, board, at):
        return self._steps(board, at, [(2, 1), (2, -1), (-2, 1), (-2, -1), (1, 2), (1, -2), (-1, 2), (-1, -2)])


class King(Piece):
    symbol = "k"
    def targets(self, board, at): return self._steps(board, at, ORTHO + DIAG)


class Pawn(Piece):
    symbol = "p"

    def targets(self, board, at):
        d = 1 if self.color is Color.WHITE else -1
        start_rank = 1 if self.color is Color.WHITE else 6
        out = []
        one = at.shift(d, 0)
        if one.valid() and board.piece_at(one) is None:
            out.append(one)
            two = at.shift(2 * d, 0)
            if at.r == start_rank and board.piece_at(two) is None:
                out.append(two)
        for dc in (-1, 1):
            diag = at.shift(d, dc)
            if diag.valid() and (p := board.piece_at(diag)) and p.color is not self.color:
                out.append(diag)
        return out

    def attacks(self, at: Pos) -> list[Pos]:
        d = 1 if self.color is Color.WHITE else -1
        return [p for p in (at.shift(d, -1), at.shift(d, 1)) if p.valid()]


@dataclass
class Move:
    frm: Pos
    to: Pos
    piece: Piece
    captured: Piece | None
    promotion: Piece | None = None

    def __str__(self) -> str:
        x = "x" if self.captured else "-"
        promo = f"={self.promotion}" if self.promotion else ""
        return f"{self.piece}{self.frm}{x}{self.to}{promo}"


class Board:
    def __init__(self, empty: bool = False):
        self.grid: list[list[Piece | None]] = [[None] * 8 for _ in range(8)]
        if not empty:
            self._setup()

    def _setup(self) -> None:
        back = [Rook, Knight, Bishop, Queen, King, Bishop, Knight, Rook]
        for c, cls in enumerate(back):
            self.grid[0][c] = cls(Color.WHITE)
            self.grid[7][c] = cls(Color.BLACK)
            self.grid[1][c] = Pawn(Color.WHITE)
            self.grid[6][c] = Pawn(Color.BLACK)

    def piece_at(self, p: Pos) -> Piece | None:
        return self.grid[p.r][p.c]

    def put(self, p: Pos, piece: Piece | None) -> None:
        self.grid[p.r][p.c] = piece

    def pieces(self, color: Color):
        for r in range(8):
            for c in range(8):
                if (pc := self.grid[r][c]) and pc.color is color:
                    yield Pos(r, c), pc

    def king_pos(self, color: Color) -> Pos:
        return next(p for p, pc in self.pieces(color) if isinstance(pc, King))

    def is_attacked(self, target: Pos, by: Color) -> bool:
        for p, pc in self.pieces(by):
            squares = pc.attacks(p) if isinstance(pc, Pawn) else pc.targets(self, p)
            if target in squares:
                return True
        return False

    def apply(self, frm: Pos, to: Pos) -> Move:
        piece = self.piece_at(frm)
        move = Move(frm, to, piece, self.piece_at(to))
        self.put(to, piece)
        self.put(frm, None)
        if isinstance(piece, Pawn) and to.r in (0, 7):
            move.promotion = Queen(piece.color)
            self.put(to, move.promotion)
        return move

    def undo(self, move: Move) -> None:
        self.put(move.frm, move.piece)
        self.put(move.to, move.captured)

    def render(self) -> str:
        rows = []
        for r in range(7, -1, -1):
            rows.append(f"{r + 1} " + " ".join(str(self.grid[r][c] or ".") for c in range(8)))
        rows.append("  a b c d e f g h")
        return "\n".join(rows)


class Status(Enum):
    ACTIVE = "active"
    CHECK = "check"
    CHECKMATE = "checkmate"
    STALEMATE = "stalemate"


class Game:
    def __init__(self, board: Board | None = None, turn: Color = Color.WHITE):
        self.board = board or Board()
        self.turn = turn
        self.history: list[Move] = []
        self.status = Status.ACTIVE

    def legal_moves(self, color: Color) -> list[tuple[Pos, Pos]]:
        moves = []
        for frm, pc in list(self.board.pieces(color)):
            for to in pc.targets(self.board, frm):
                m = self.board.apply(frm, to)             # try it
                safe = not self.board.is_attacked(self.board.king_pos(color), color.other)
                self.board.undo(m)                        # take it back
                if safe:
                    moves.append((frm, to))
        return moves

    def move(self, frm_s: str, to_s: str) -> Status:
        if self.status in (Status.CHECKMATE, Status.STALEMATE):
            raise IllegalMove("game is over")
        frm, to = Pos.parse(frm_s), Pos.parse(to_s)
        piece = self.board.piece_at(frm)
        if piece is None or piece.color is not self.turn:
            raise IllegalMove(f"no {self.turn.value} piece on {frm}")
        if (frm, to) not in self.legal_moves(self.turn):
            raise IllegalMove(f"{piece}{frm}-{to} is not legal")
        self.history.append(self.board.apply(frm, to))
        self.turn = self.turn.other
        self.status = self._evaluate()
        return self.status

    def _evaluate(self) -> Status:
        in_check = self.board.is_attacked(self.board.king_pos(self.turn), self.turn.other)
        has_moves = bool(self.legal_moves(self.turn))
        if not has_moves:
            return Status.CHECKMATE if in_check else Status.STALEMATE
        return Status.CHECK if in_check else Status.ACTIVE


def main() -> None:
    g = Game()
    for frm, to in [("f2", "f3"), ("e7", "e5"), ("g2", "g4"), ("d8", "h4")]:   # fool's mate
        status = g.move(frm, to)
    print(g.board.render())
    print("moves:", " ".join(map(str, g.history)), "|", status.value, "| winner:", g.turn.other.value)

    g2 = Game()
    for bad in [("e2", "e5"), ("e7", "e5"), ("b1", "b3")]:
        try:
            g2.move(*bad)
        except IllegalMove as e:
            print("illegal:", e)

    # pinned piece cannot move: white bishop on e2 pinned by a black rook on e8
    b = Board(empty=True)
    b.put(Pos.parse("e1"), King(Color.WHITE))
    b.put(Pos.parse("e2"), Bishop(Color.WHITE))
    b.put(Pos.parse("e8"), Rook(Color.BLACK))
    b.put(Pos.parse("a8"), King(Color.BLACK))
    try:
        Game(b).move("e2", "d3")
    except IllegalMove as e:
        print("illegal:", e, "(pinned)")

    # stalemate: after Qc6-b6 the black king on a8 is not in check but has no legal move
    s = Board(empty=True)
    s.put(Pos.parse("a8"), King(Color.BLACK))
    s.put(Pos.parse("c6"), Queen(Color.WHITE))
    s.put(Pos.parse("c1"), King(Color.WHITE))
    sg = Game(s, turn=Color.WHITE)
    print("after Qc6-b6:", sg.move("c6", "b6").value)

    # promotion
    pboard = Board(empty=True)
    pboard.put(Pos.parse("a7"), Pawn(Color.WHITE))
    pboard.put(Pos.parse("e1"), King(Color.WHITE))
    pboard.put(Pos.parse("h5"), King(Color.BLACK))
    pg = Game(pboard)
    pg.move("a7", "a8")
    print("promotion:", pg.history[-1])


if __name__ == "__main__":
    main()
```

Output:

```
8 r n b . k b n r
7 p p p p . p p p
6 . . . . . . . .
5 . . . . p . . .
4 . . . . . . P q
3 . . . . . P . .
2 P P P P P . . P
1 R N B Q K B N R
  a b c d e f g h
moves: Pf2-f3 pe7-e5 Pg2-g4 qd8-h4 | checkmate | winner: black
illegal: Pe2-e5 is not legal
illegal: no white piece on e7
illegal: Nb1-b3 is not legal
illegal: Be2-d3 is not legal (pinned)
after Qc6-b6: stalemate
promotion: Pa7-a8=Q
```

## Design decisions
- **Pseudo-legal generation + self-check filter**: each piece only knows its geometry; `Game.legal_moves` tries each move and rejects those leaving the king attacked. This one rule handles pins, moving into check, and escaping check.
- **Sliding pieces share `_slide`**, steppers share `_steps`: Queen is literally rook + bishop directions.
- **Pawns attack differently than they move**, so `is_attacked` uses `Pawn.attacks`.
- **Move objects** (Command) enable history, undo, PGN export, and replays.

## Follow-up questions
- **Castling / en passant?** Track `has_moved` per king/rook and the last double pawn push; add special move generation and checks that the king doesn't pass through attacked squares.
- **Performance?** Bitboards (64-bit integers per piece type) are how engines do it; this object design favors clarity.
- **Draw rules?** Store position hashes (Zobrist hashing) for threefold repetition; a half-move counter for the 50-move rule.
- **Online play?** A `GameService` with game IDs, a lock per game, clocks per player, and WebSocket move events.
- **AI?** Minimax with alpha-beta pruning and an evaluation function (material + position tables).
