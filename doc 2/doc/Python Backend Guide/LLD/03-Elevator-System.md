# LLD 03 — Elevator System

*Matches HLD guide: `Part 3/14. Elevator System.pdf`*

## Requirements
- A building with `N` floors and `M` elevators.
- **Hall calls**: a person on a floor presses Up or Down. **Car calls**: a person inside presses a destination floor.
- A **dispatcher** assigns each hall call to the best elevator (pluggable strategy).
- Each elevator serves stops in its current direction before reversing (**LOOK** algorithm), so it doesn't zig-zag.
- Elevator states: idle, moving, doors open, maintenance.
- Simulate in discrete time steps (`step()` = one floor of travel or one door cycle).

Out of scope: weight limits, real hardware control (mention them as extensions).

## Entities
| Entity | Responsibility |
|---|---|
| `Direction`, `ElevatorState` | enums |
| `HallCall` | floor + requested direction |
| `Elevator` | current floor, direction, up/down stop sets, `step()` |
| `DispatchStrategy` | chooses an elevator for a hall call (nearest car, least loaded) |
| `ElevatorSystem` | facade: receives calls, dispatches, steps all elevators |

Patterns: **Strategy** (dispatch), **State** (elevator state drives what `step()` does), **Observer** (optional floor displays).

## The LOOK algorithm
Keep two stop sets: `up_stops` (people who want to go up from there, or car calls above) and `down_stops`.
- Moving **up**: next target is the lowest up-stop at or above the current floor. If none, go to the highest
  down-stop (the turning point), then reverse.
- Moving **down**: the mirror image.
- Idle: go to the nearest stop.

This avoids zig-zagging and is the same idea disk schedulers use.

## Code

```python
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Protocol


class Direction(Enum):
    UP = 1
    DOWN = -1
    IDLE = 0


class ElevatorState(Enum):
    IDLE = "idle"
    MOVING = "moving"
    DOORS_OPEN = "doors_open"
    MAINTENANCE = "maintenance"


@dataclass(frozen=True)
class HallCall:
    floor: int
    direction: Direction


@dataclass
class Elevator:
    id: int
    floor: int = 0
    direction: Direction = Direction.IDLE
    state: ElevatorState = ElevatorState.IDLE
    up_stops: set[int] = field(default_factory=set)
    down_stops: set[int] = field(default_factory=set)
    log: list[str] = field(default_factory=list)

    @property
    def pending(self) -> int:
        return len(self.up_stops) + len(self.down_stops)

    def add_stop(self, floor: int, direction: Direction | None = None) -> None:
        """direction=None means a car call (pressed inside): infer it from the current floor."""
        if self.state is ElevatorState.MAINTENANCE:
            raise RuntimeError(f"elevator {self.id} is in maintenance")
        if floor == self.floor and self.state is not ElevatorState.MOVING:
            self.state = ElevatorState.DOORS_OPEN          # already here: just open the doors
            return
        if direction is None:
            direction = Direction.UP if floor > self.floor else Direction.DOWN
        (self.up_stops if direction is Direction.UP else self.down_stops).add(floor)

    def next_target(self) -> tuple[int, Direction] | None:
        """Return (floor, direction the passengers there want) following LOOK."""
        up, down, f = self.up_stops, self.down_stops, self.floor
        if self.direction is not Direction.DOWN:            # moving up or idle: prefer continuing up
            ahead = [s for s in up if s >= f]
            if ahead:
                return min(ahead), Direction.UP
            if down:
                return max(down), Direction.DOWN             # turning point
            if up:
                return min(up), Direction.UP                 # up-calls below us: go down to fetch them
        else:
            ahead = [s for s in down if s <= f]
            if ahead:
                return max(ahead), Direction.DOWN
            if up:
                return min(up), Direction.UP
            if down:
                return max(down), Direction.DOWN
        return None

    def step(self) -> None:
        if self.state is ElevatorState.MAINTENANCE:
            return
        if self.state is ElevatorState.DOORS_OPEN:           # one step to close the doors
            self.state = ElevatorState.MOVING if self.pending else ElevatorState.IDLE
            if not self.pending:
                self.direction = Direction.IDLE
            return

        target = self.next_target()
        if target is None:
            self.state, self.direction = ElevatorState.IDLE, Direction.IDLE
            return
        floor, wanted = target
        if floor != self.floor:
            self.direction = Direction.UP if floor > self.floor else Direction.DOWN
            self.state = ElevatorState.MOVING
            self.floor += self.direction.value
        if self.floor == floor:                              # arrived
            (self.up_stops if wanted is Direction.UP else self.down_stops).discard(floor)
            self.direction = wanted                          # continue the way the passengers want
            self.state = ElevatorState.DOORS_OPEN
            self.log.append(f"E{self.id} stops at {floor}")


# ---------- dispatch strategies ----------

class DispatchStrategy(Protocol):
    def choose(self, elevators: list[Elevator], call: HallCall) -> Elevator: ...


class NearestCar:
    """Best: moving toward the caller in the same direction. Then: idle (nearest). Then: everyone else,
    penalized by pending stops."""

    def choose(self, elevators, call):
        candidates = [e for e in elevators if e.state is not ElevatorState.MAINTENANCE]
        if not candidates:
            raise RuntimeError("no elevator available")

        def cost(e: Elevator) -> tuple[int, int]:
            distance = abs(e.floor - call.floor)
            on_the_way = e.direction is call.direction and (
                (call.direction is Direction.UP and e.floor <= call.floor)
                or (call.direction is Direction.DOWN and e.floor >= call.floor))
            if on_the_way:
                return 0, distance
            if e.direction is Direction.IDLE:
                return 1, distance
            return 2, distance + 2 * e.pending

        return min(candidates, key=lambda e: (cost(e), e.id))


class LeastLoaded:
    def choose(self, elevators, call):
        return min((e for e in elevators if e.state is not ElevatorState.MAINTENANCE),
                   key=lambda e: (e.pending, abs(e.floor - call.floor), e.id))


# ---------- system ----------

class ElevatorSystem:
    def __init__(self, floors: int, elevators: int, strategy: DispatchStrategy | None = None):
        self.floors = floors
        self.elevators = [Elevator(i) for i in range(elevators)]
        self.strategy = strategy or NearestCar()

    def _check(self, floor: int) -> None:
        if not 0 <= floor < self.floors:
            raise ValueError(f"floor {floor} out of range")

    def hall_call(self, floor: int, direction: Direction) -> Elevator:
        self._check(floor)
        e = self.strategy.choose(self.elevators, HallCall(floor, direction))
        e.add_stop(floor, direction)
        return e

    def car_call(self, elevator_id: int, floor: int) -> None:
        self._check(floor)
        self.elevators[elevator_id].add_stop(floor)

    def step(self) -> None:
        for e in self.elevators:
            e.step()

    def status(self) -> str:
        return " | ".join(f"E{e.id}@{e.floor} {e.state.value}" for e in self.elevators)


def main() -> None:
    system = ElevatorSystem(floors=10, elevators=2)

    a = system.hall_call(5, Direction.UP)
    print("hall call 5 UP   -> E", a.id)
    for _ in range(3):
        system.step()
    b = system.hall_call(2, Direction.DOWN)
    print("hall call 2 DOWN -> E", b.id, "(E0 is busy going up)")

    boarded = False
    for _ in range(30):
        system.step()
        e0 = system.elevators[0]
        if not boarded and e0.floor == 5 and e0.state is ElevatorState.DOORS_OPEN:
            system.car_call(0, 8)                   # passenger gets in at 5 and presses 8
            boarded = True
        if all(e.state is ElevatorState.IDLE for e in system.elevators):
            break

    for e in system.elevators:
        print(e.log)
    print(system.status())

    # LOOK order: an elevator at 4 going up with stops 6, 9 (up) and 2 (down) serves 6, 9, then 2
    e = Elevator(9, floor=4, direction=Direction.UP)
    for f, d in [(6, Direction.UP), (2, Direction.DOWN), (9, Direction.UP)]:
        e.add_stop(f, d)
    while e.pending or e.state is not ElevatorState.IDLE:
        e.step()
    print(e.log)


if __name__ == "__main__":
    main()
```

Output:

```
hall call 5 UP   -> E 0
hall call 2 DOWN -> E 1 (E0 is busy going up)
['E0 stops at 5', 'E0 stops at 8']
['E1 stops at 2']
E0@8 idle | E1@2 idle
['E9 stops at 6', 'E9 stops at 9', 'E9 stops at 2']
```

## Design decisions
- **Two stop sets per elevator** make LOOK simple: finish everything in the current direction, then reverse.
- **On arrival the elevator adopts the passengers' direction** (`wanted`), so a down-call at the top turns the elevator around naturally.
- **Dispatching is a Strategy**: nearest car, least loaded, zoning (elevators own floor ranges), or destination dispatch can be swapped in without touching `Elevator`.
- **Discrete simulation** (`step()`) is deterministic and testable; a real controller runs each car as a task reacting to hardware events.

## Follow-up questions
- **Concurrency?** Calls arrive from many floors at once: protect `hall_call`/`car_call` with a lock, or push all events into one `queue.Queue` consumed by a controller thread (single writer, no races).
- **Destination dispatch** (passengers enter destinations in the lobby): group passengers to nearby floors into the same car.
- **Capacity/weight**: skip hall calls when full; add load to the cost function.
- **Fire/emergency mode**: a state that recalls all cars to the ground floor and ignores calls.
- **Up-peak in the morning**: a parking strategy that returns idle cars to the lobby.
