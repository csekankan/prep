# LLD 06 — Snake and Ladder

*Matches HLD guide: `Part 3/32. SNAKE AND LADDER GAME.pdf`*

## Requirements
- Board of size N (default 100) with **snakes** (head → tail, goes down) and **ladders** (bottom → top, goes up).
- 2+ players take turns rolling a die (1–6, or multiple dice).
- A player must land **exactly** on the last square to win (overshoot = stay).
- Rolling a 6 gives another turn; three 6s in a row forfeits the turn (configurable rule).
- The game reports each move and the winner. Support multiple games at once.
- Board validation: no snake and ladder starting on the same square, no snake head on the last square, no cycles.

## Entities
| Entity | Responsibility |
|---|---|
| `Board` | size, jumps (snakes + ladders as a `dict[start, end]`), validation |
| `Dice` (Strategy) | `roll()`: random, fixed sequence (for tests), multiple dice |
| `Player` | name, position |
| `Game` | turn order (`deque`), rules, move log, winner |

Pattern: **Strategy** for dice (inject a deterministic dice in tests). Snakes and ladders are the same thing
(a jump), so one dict replaces two class hierarchies.

## Code

```python
from __future__ import annotations

import random
from collections import deque
from dataclasses import dataclass, field
from typing import Iterator, Protocol


class GameError(Exception): ...


class Board:
    def __init__(self, size: int = 100, snakes: dict[int, int] | None = None,
                 ladders: dict[int, int] | None = None):
        snakes, ladders = snakes or {}, ladders or {}
        for head, tail in snakes.items():
            if not 1 <= tail < head < size:
                raise GameError(f"invalid snake {head}->{tail}")
        for bottom, top in ladders.items():
            if not 1 <= bottom < top <= size:
                raise GameError(f"invalid ladder {bottom}->{top}")
        if overlap := set(snakes) & set(ladders):
            raise GameError(f"snake and ladder both start at {overlap}")
        self.size = size
        self.jumps: dict[int, int] = {**snakes, **ladders}
        self.snakes, self.ladders = snakes, ladders
        self._check_no_cycles()

    def _check_no_cycles(self) -> None:
        for start in self.jumps:
            seen, pos = set(), start
            while pos in self.jumps:
                if pos in seen:
                    raise GameError(f"jump cycle from {start}")
                seen.add(pos)
                pos = self.jumps[pos]

    def destination(self, pos: int) -> int:
        while pos in self.jumps:                 # chained jumps (ladder top on a snake head) are allowed
            pos = self.jumps[pos]
        return pos


class Dice(Protocol):
    def roll(self) -> int: ...


class RandomDice:
    def __init__(self, count: int = 1, seed: int | None = None):
        self.count, self.rng = count, random.Random(seed)

    def roll(self) -> int:
        return sum(self.rng.randint(1, 6) for _ in range(self.count))


class FixedDice:
    """Deterministic dice for tests and demos."""
    def __init__(self, rolls: list[int]):
        self._it: Iterator[int] = iter(rolls)

    def roll(self) -> int:
        return next(self._it)


@dataclass
class Player:
    name: str
    position: int = 0


@dataclass
class Game:
    board: Board
    players: list[Player]
    dice: Dice
    extra_turn_on_six: bool = True
    max_sixes: int = 3
    log: list[str] = field(default_factory=list)
    winner: Player | None = None

    def __post_init__(self) -> None:
        if len(self.players) < 2:
            raise GameError("need at least 2 players")
        self._turns = deque(self.players)

    def play_turn(self) -> None:
        if self.winner:
            raise GameError("game over")
        player = self._turns[0]
        start, sixes = player.position, 0
        while True:
            roll = self.dice.roll()
            sixes += roll == 6
            if sixes == self.max_sixes:
                player.position = start                  # three sixes: turn cancelled
                self.log.append(f"{player.name} rolled three 6s, back to {start}")
                break
            self._move(player, roll)
            if self.winner or not (self.extra_turn_on_six and roll == 6):
                break
        self._turns.rotate(-1)

    def _move(self, player: Player, roll: int) -> None:
        target = player.position + roll
        if target > self.board.size:
            self.log.append(f"{player.name} rolled {roll}: needs exact roll, stays at {player.position}")
            return
        final = self.board.destination(target)
        note = ""
        if final < target:
            note = f" (snake {target}->{final})"
        elif final > target:
            note = f" (ladder {target}->{final})"
        self.log.append(f"{player.name} rolled {roll}: {player.position} -> {final}{note}")
        player.position = final
        if final == self.board.size:
            self.winner = player
            self.log.append(f"{player.name} wins!")

    def play(self, max_turns: int = 10_000) -> Player:
        for _ in range(max_turns):
            if self.winner:
                break
            self.play_turn()
        if not self.winner:
            raise GameError("no winner within max_turns")
        return self.winner


def main() -> None:
    board = Board(
        size=30,
        snakes={27: 1, 21: 9, 17: 4, 19: 7},
        ladders={3: 22, 5: 8, 11: 26, 20: 29},
    )
    game = Game(board, [Player("Asha"), Player("Ravi")],
                dice=FixedDice([3, 6, 5, 2, 4, 6, 6, 6, 1, 4, 3, 2]))
    try:
        game.play(max_turns=12)
    except (GameError, StopIteration):
        pass
    print("\n".join(game.log))

    # a full random game
    big = Board(100, snakes={99: 54, 70: 55, 52: 42, 25: 2, 95: 72},
                ladders={6: 25, 11: 40, 60: 85, 46: 90, 17: 69})
    winner = Game(big, [Player("A"), Player("B"), Player("C")], RandomDice(seed=7)).play()
    print("random game winner:", winner.name)

    try:
        Board(10, snakes={5: 2}, ladders={5: 9})
    except GameError as e:
        print("error:", e)


if __name__ == "__main__":
    main()
```

Output (the random game uses `seed=7`, so it's reproducible too):

```
Asha rolled 3: 0 -> 22 (ladder 3->22)
Ravi rolled 6: 0 -> 6
Ravi rolled 5: 6 -> 26 (ladder 11->26)
Asha rolled 2: 22 -> 24
Ravi rolled 4: 26 -> 30
Ravi wins!
random game winner: A
error: snake and ladder both start at {5}
```

## Design decisions
- **Snakes and ladders are both "jumps"** in one dict: O(1) lookup, no class hierarchy needed. Keep separate dicts only for display.
- **Dice as a Strategy** makes the game deterministic in tests (`FixedDice`), and supports two dice or a loaded die for game modes.
- **`deque.rotate`** for turn order.
- **Validation at construction**: invalid boards fail fast.

## Follow-up questions
- **Multiple concurrent games?** Each `Game` is independent; a `GameManager` maps game IDs to games. For an online version, one asyncio task per game or a lock per game.
- **Undo / replay?** Store moves as commands (Command pattern) and replay them.
- **Random board generation?** Generate jumps, then validate (no overlaps, no cycles, last square free).
- **Expected number of turns?** Model as a Markov chain; a nice discussion point.
