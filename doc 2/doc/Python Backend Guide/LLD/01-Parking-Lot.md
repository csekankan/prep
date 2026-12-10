# LLD 01 — Parking Lot

## Requirements
- A lot has multiple **floors**; each floor has **spots** of sizes: motorcycle, compact, large, (EV optional).
- Vehicles: motorcycle, car, truck. A vehicle fits a spot of its size or larger (motorcycle → any; car → compact/large; truck → large).
- **Entry**: assign a spot, issue a **ticket**. **Exit**: compute the fee, free the spot.
- Fees depend on vehicle type and duration (first hour flat, then hourly), pluggable.
- Show availability per floor and type.
- Multiple entry gates work **concurrently**: two cars must never get the same spot.

Out of scope: payment processing, persistence, sensors.

## Entities
| Entity | Responsibility |
|---|---|
| `VehicleType`, `SpotSize` | enums |
| `Vehicle` | plate + type |
| `ParkingSpot` | id, size, floor, current vehicle |
| `ParkingFloor` | owns spots, finds a free spot per size |
| `Ticket` | id, vehicle, spot, entry time |
| `SpotAllocationStrategy` | picks a spot (nearest floor first, or spread load) |
| `PricingStrategy` | computes fee |
| `ParkingLot` | facade: `park`, `unpark`, `availability`; holds the lock |

```
ParkingLot ──has──> [ParkingFloor] ──has──> [ParkingSpot]
     │ uses ──> SpotAllocationStrategy, PricingStrategy
     └ issues ─> Ticket(vehicle, spot, entry_time)
```

Patterns: **Strategy** (allocation, pricing), **Facade** (`ParkingLot`), simple **Factory** for spot sizes.

## Code

```python
from __future__ import annotations

import itertools
import math
import threading
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Protocol


class VehicleType(Enum):
    MOTORCYCLE = 1
    CAR = 2
    TRUCK = 3


class SpotSize(Enum):
    SMALL = 1
    COMPACT = 2
    LARGE = 3


# which spot sizes each vehicle may use, in order of preference (smallest that fits first)
ALLOWED: dict[VehicleType, list[SpotSize]] = {
    VehicleType.MOTORCYCLE: [SpotSize.SMALL, SpotSize.COMPACT, SpotSize.LARGE],
    VehicleType.CAR: [SpotSize.COMPACT, SpotSize.LARGE],
    VehicleType.TRUCK: [SpotSize.LARGE],
}


class ParkingError(Exception): ...
class LotFull(ParkingError): ...
class InvalidTicket(ParkingError): ...
class AlreadyParked(ParkingError): ...


@dataclass(frozen=True)
class Vehicle:
    plate: str
    type: VehicleType


@dataclass
class ParkingSpot:
    id: str
    size: SpotSize
    floor: int
    vehicle: Vehicle | None = None

    @property
    def free(self) -> bool:
        return self.vehicle is None


@dataclass
class ParkingFloor:
    number: int
    spots: dict[SpotSize, list[ParkingSpot]] = field(default_factory=dict)

    @classmethod
    def build(cls, number: int, small: int, compact: int, large: int) -> "ParkingFloor":
        floor = cls(number)
        for size, count in ((SpotSize.SMALL, small), (SpotSize.COMPACT, compact), (SpotSize.LARGE, large)):
            floor.spots[size] = [ParkingSpot(f"F{number}-{size.name[0]}{i}", size, number) for i in range(1, count + 1)]
        return floor

    def find_free(self, size: SpotSize) -> ParkingSpot | None:
        return next((s for s in self.spots.get(size, []) if s.free), None)

    def free_count(self, size: SpotSize) -> int:
        return sum(s.free for s in self.spots.get(size, []))


@dataclass
class Ticket:
    id: int
    vehicle: Vehicle
    spot: ParkingSpot
    entry: datetime
    exit: datetime | None = None
    fee: int | None = None


# ---------- strategies ----------

class SpotAllocationStrategy(Protocol):
    def find(self, floors: list[ParkingFloor], vehicle: Vehicle) -> ParkingSpot | None: ...


class NearestFirst:
    """Lowest floor first, smallest fitting size first."""
    def find(self, floors, vehicle):
        for floor in floors:
            for size in ALLOWED[vehicle.type]:
                if spot := floor.find_free(size):
                    return spot
        return None


class SpreadLoad:
    """Floor with the most free spots of a fitting size (spreads traffic across ramps)."""
    def find(self, floors, vehicle):
        best: ParkingSpot | None = None
        best_free = -1
        for floor in floors:
            for size in ALLOWED[vehicle.type]:
                n = floor.free_count(size)
                if n > best_free and (spot := floor.find_free(size)):
                    best, best_free = spot, n
        return best


class PricingStrategy(Protocol):
    def fee(self, ticket: Ticket, exit_time: datetime) -> int: ...


class HourlyPricing:
    """First hour flat, then per started hour. Amounts in rupees."""
    FIRST_HOUR = {VehicleType.MOTORCYCLE: 20, VehicleType.CAR: 50, VehicleType.TRUCK: 100}
    PER_HOUR = {VehicleType.MOTORCYCLE: 10, VehicleType.CAR: 30, VehicleType.TRUCK: 60}

    def fee(self, ticket, exit_time):
        hours = max(1, math.ceil((exit_time - ticket.entry).total_seconds() / 3600))
        t = ticket.vehicle.type
        return self.FIRST_HOUR[t] + (hours - 1) * self.PER_HOUR[t]


# ---------- facade ----------

class ParkingLot:
    def __init__(self, floors: list[ParkingFloor],
                 allocation: SpotAllocationStrategy | None = None,
                 pricing: PricingStrategy | None = None):
        self.floors = floors
        self.allocation = allocation or NearestFirst()
        self.pricing = pricing or HourlyPricing()
        self._tickets: dict[int, Ticket] = {}
        self._parked: dict[str, int] = {}            # plate -> ticket id
        self._ids = itertools.count(1)
        self._lock = threading.Lock()                # gates call park/unpark concurrently

    def park(self, vehicle: Vehicle, now: datetime | None = None) -> Ticket:
        with self._lock:
            if vehicle.plate in self._parked:
                raise AlreadyParked(vehicle.plate)
            spot = self.allocation.find(self.floors, vehicle)
            if spot is None:
                raise LotFull(f"no spot for {vehicle.type.name}")
            spot.vehicle = vehicle
            ticket = Ticket(next(self._ids), vehicle, spot, now or datetime.now())
            self._tickets[ticket.id] = ticket
            self._parked[vehicle.plate] = ticket.id
            return ticket

    def unpark(self, ticket_id: int, now: datetime | None = None) -> Ticket:
        with self._lock:
            ticket = self._tickets.get(ticket_id)
            if ticket is None or ticket.exit is not None:
                raise InvalidTicket(ticket_id)
            ticket.exit = now or datetime.now()
            ticket.fee = self.pricing.fee(ticket, ticket.exit)
            ticket.spot.vehicle = None
            del self._parked[ticket.vehicle.plate]
            return ticket

    def availability(self) -> dict[int, dict[str, int]]:
        with self._lock:
            return {f.number: {s.name: f.free_count(s) for s in SpotSize} for f in self.floors}


# ---------- demo ----------

def main() -> None:
    lot = ParkingLot([ParkingFloor.build(0, small=2, compact=2, large=1),
                      ParkingFloor.build(1, small=0, compact=3, large=2)])
    t0 = datetime(2026, 12, 6, 9, 0)

    car = lot.park(Vehicle("KA01AB1234", VehicleType.CAR), now=t0)
    bike = lot.park(Vehicle("KA02X9", VehicleType.MOTORCYCLE), now=t0)
    truck = lot.park(Vehicle("MH12TR1", VehicleType.TRUCK), now=t0)
    print("car ->", car.spot.id, "| bike ->", bike.spot.id, "| truck ->", truck.spot.id)
    print("availability:", lot.availability())

    done = lot.unpark(car.id, now=t0 + timedelta(hours=2, minutes=10))
    print(f"car fee for 2h10m: ₹{done.fee}")           # 50 + 2*30 = 110

    try:
        lot.unpark(car.id)
    except InvalidTicket:
        print("second exit with same ticket rejected")

    # concurrency check: 20 cars race for 5 car-capable spots on floor 0 + 5 on floor 1
    lot2 = ParkingLot([ParkingFloor.build(0, 0, 5, 0), ParkingFloor.build(1, 0, 5, 0)])
    results: list[str] = []
    def gate(i: int) -> None:
        try:
            results.append(lot2.park(Vehicle(f"CAR{i}", VehicleType.CAR)).spot.id)
        except LotFull:
            results.append("FULL")
    threads = [threading.Thread(target=gate, args=(i,)) for i in range(20)]
    for t in threads: t.start()
    for t in threads: t.join()
    spots = [r for r in results if r != "FULL"]
    print(f"parked {len(spots)}, unique spots {len(set(spots))}, rejected {results.count('FULL')}")


if __name__ == "__main__":
    main()
```

Output:

```
car -> F0-C1 | bike -> F0-S1 | truck -> F0-L1
availability: {0: {'SMALL': 1, 'COMPACT': 1, 'LARGE': 0}, 1: {'SMALL': 0, 'COMPACT': 3, 'LARGE': 2}}
car fee for 2h10m: ₹110
second exit with same ticket rejected
parked 10, unique spots 10, rejected 10
```

## Design decisions
- **Strategy** for allocation and pricing: adding "EV spots with chargers" or "weekend pricing" means a new class, not editing `ParkingLot` (open/closed).
- **One lock around allocation**: the "find free spot + mark occupied" step must be atomic, or two gates could pick the same spot. A finer-grained design locks per floor or per size, or uses a queue of free spots per size (`deque`) for O(1) allocation.
- `ALLOWED` table instead of `if/elif` chains: adding a vehicle type is data, not code.

## Follow-up questions
- **O(1) allocation?** Keep a `deque`/min-heap of free spot IDs per (floor, size); pop on park, push on unpark.
- **Multiple entrances, nearest spot to the entrance?** Precompute distance per (entrance, spot) and keep one heap per entrance.
- **Persistence?** A `TicketRepository`; in a DB, allocation becomes `UPDATE spots SET vehicle=? WHERE id=(SELECT id ... WHERE vehicle IS NULL ... FOR UPDATE SKIP LOCKED LIMIT 1)`.
- **Display boards?** Observer: floors publish `spot_changed` events, boards subscribe.
- **Lost ticket?** Look up by plate (`_parked`), charge a max daily fee.
