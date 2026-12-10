# LLD 11 — Car Rental System

*Matches HLD guide: `Part 3/5. Car Rental System.pdf`*

## Requirements
- Multiple **branches**, each with a fleet of **vehicles** (car, SUV, bike) identified by plate.
- Customers **search** by branch, type, and time window; **reserve** a specific vehicle.
- **Pick up** (records odometer), **return** possibly at a *different* branch (one-way fee).
- Bill = daily rate × days (rounded up) + extras (insurance, GPS) + late fee + one-way fee.
- No double booking of a vehicle for overlapping windows.
- Vehicles can be put in **maintenance** (unavailable).

## Entities
| Entity | Responsibility |
|---|---|
| `VehicleType`, `VehicleStatus`, `ReservationStatus` | enums |
| `Vehicle` | plate, type, branch, status, odometer |
| `Branch` | id, city, vehicles |
| `Reservation` | customer, vehicle, window, extras, status, actual times |
| `Extra` | name + daily price (insurance, GPS, child seat) |
| `BillingCalculator` | builds an itemised **Invoice** |
| `RentalService` | search, reserve, pickup, return, cancel |

Patterns: **Strategy** (rate per vehicle type), **Decorator-like extras** as line items, **State** for reservations,
**Facade** (`RentalService`).

## Code

```python
from __future__ import annotations

import itertools
import math
import threading
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum


class RentalError(Exception): ...


class VehicleType(Enum):
    BIKE = "bike"
    CAR = "car"
    SUV = "suv"


DAILY_RATE = {VehicleType.BIKE: 800, VehicleType.CAR: 2500, VehicleType.SUV: 4000}
ONE_WAY_FEE = 1500
LATE_FEE_PER_HOUR = 300
GRACE = timedelta(minutes=59)


class VehicleStatus(Enum):
    AVAILABLE = "available"
    RENTED = "rented"
    MAINTENANCE = "maintenance"


class ResStatus(Enum):
    RESERVED = "reserved"
    ACTIVE = "active"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


@dataclass(frozen=True)
class Extra:
    name: str
    per_day: int


INSURANCE = Extra("insurance", 400)
GPS = Extra("gps", 150)


@dataclass
class Vehicle:
    plate: str
    type: VehicleType
    branch: str
    status: VehicleStatus = VehicleStatus.AVAILABLE
    odometer: int = 0


@dataclass
class Reservation:
    id: int
    customer: str
    vehicle: Vehicle
    start: datetime
    end: datetime
    pickup_branch: str
    return_branch: str
    extras: list[Extra]
    status: ResStatus = ResStatus.RESERVED
    picked_at: datetime | None = None
    start_km: int = 0

    def overlaps(self, start: datetime, end: datetime) -> bool:
        return self.status in (ResStatus.RESERVED, ResStatus.ACTIVE) and start < self.end and self.start < end


@dataclass
class Invoice:
    lines: list[tuple[str, int]] = field(default_factory=list)

    def add(self, label: str, amount: int) -> None:
        if amount:
            self.lines.append((label, amount))

    @property
    def total(self) -> int:
        return sum(a for _, a in self.lines)

    def __str__(self) -> str:
        rows = [f"  {label:<28}₹{amount:>7,}" for label, amount in self.lines]
        return "\n".join(rows + [f"  {'TOTAL':<28}₹{self.total:>7,}"])


class BillingCalculator:
    def bill(self, r: Reservation, returned_at: datetime, km: int) -> Invoice:
        inv = Invoice()
        planned_days = max(1, math.ceil((r.end - r.start) / timedelta(days=1)))
        inv.add(f"{r.vehicle.type.value} × {planned_days} day(s)", DAILY_RATE[r.vehicle.type] * planned_days)
        for e in r.extras:
            inv.add(f"{e.name} × {planned_days} day(s)", e.per_day * planned_days)
        late = returned_at - r.end
        if late > GRACE:
            hours = math.ceil(late / timedelta(hours=1))
            inv.add(f"late return ({hours} h)", hours * LATE_FEE_PER_HOUR)
        if r.return_branch != r.pickup_branch:
            inv.add(f"one-way {r.pickup_branch}→{r.return_branch}", ONE_WAY_FEE)
        inv.add(f"distance {km} km (info)", 0)
        return inv


class RentalService:
    def __init__(self, vehicles: list[Vehicle]):
        self.vehicles = {v.plate: v for v in vehicles}
        self.reservations: dict[int, Reservation] = {}
        self.billing = BillingCalculator()
        self._ids = itertools.count(1)
        self._lock = threading.Lock()

    def _free(self, v: Vehicle, start: datetime, end: datetime) -> bool:
        return v.status is not VehicleStatus.MAINTENANCE and not any(
            r.vehicle is v and r.overlaps(start, end) for r in self.reservations.values())

    def search(self, branch: str, vtype: VehicleType, start: datetime, end: datetime) -> list[str]:
        with self._lock:
            return sorted(v.plate for v in self.vehicles.values()
                          if v.branch == branch and v.type is vtype and self._free(v, start, end))

    def reserve(self, customer: str, plate: str, start: datetime, end: datetime,
                return_branch: str | None = None, extras: list[Extra] | None = None) -> Reservation:
        if end <= start:
            raise RentalError("end must be after start")
        with self._lock:
            v = self.vehicles.get(plate) or self._raise(f"unknown vehicle {plate}")
            if not self._free(v, start, end):
                raise RentalError(f"{plate} is not available in that window")
            r = Reservation(next(self._ids), customer, v, start, end, v.branch,
                            return_branch or v.branch, extras or [])
            self.reservations[r.id] = r
            return r

    def pickup(self, res_id: int, at: datetime) -> None:
        with self._lock:
            r = self.reservations[res_id]
            if r.status is not ResStatus.RESERVED:
                raise RentalError(f"reservation is {r.status.value}")
            if r.vehicle.status is not VehicleStatus.AVAILABLE or r.vehicle.branch != r.pickup_branch:
                raise RentalError("vehicle not ready at branch")
            r.status, r.picked_at, r.start_km = ResStatus.ACTIVE, at, r.vehicle.odometer
            r.vehicle.status = VehicleStatus.RENTED

    def return_vehicle(self, res_id: int, at: datetime, branch: str, odometer: int) -> Invoice:
        with self._lock:
            r = self.reservations[res_id]
            if r.status is not ResStatus.ACTIVE:
                raise RentalError("vehicle was not picked up")
            if odometer < r.start_km:
                raise RentalError("odometer went backwards")
            r.return_branch = branch
            inv = self.billing.bill(r, at, odometer - r.start_km)
            r.status = ResStatus.COMPLETED
            v = r.vehicle
            v.status, v.branch, v.odometer = VehicleStatus.AVAILABLE, branch, odometer
            return inv

    def cancel(self, res_id: int) -> None:
        with self._lock:
            r = self.reservations[res_id]
            if r.status is not ResStatus.RESERVED:
                raise RentalError("only un-picked reservations can be cancelled")
            r.status = ResStatus.CANCELLED

    def set_maintenance(self, plate: str, on: bool) -> None:
        with self._lock:
            v = self.vehicles[plate]
            if v.status is VehicleStatus.RENTED:
                raise RentalError("vehicle is out on rent")
            v.status = VehicleStatus.MAINTENANCE if on else VehicleStatus.AVAILABLE

    @staticmethod
    def _raise(msg: str):
        raise RentalError(msg)


def main() -> None:
    svc = RentalService([
        Vehicle("KA01-1111", VehicleType.CAR, "BLR", odometer=12_000),
        Vehicle("KA01-2222", VehicleType.CAR, "BLR", odometer=30_500),
        Vehicle("KA01-3333", VehicleType.SUV, "BLR", odometer=8_000),
        Vehicle("TN09-4444", VehicleType.CAR, "MAA", odometer=5_000),
    ])
    d = datetime(2026, 12, 10, 9, 0)
    print("cars in BLR:", svc.search("BLR", VehicleType.CAR, d, d + timedelta(days=2)))

    r1 = svc.reserve("asha", "KA01-1111", d, d + timedelta(days=2), return_branch="MAA",
                     extras=[INSURANCE, GPS])
    print("after reserving 1111:", svc.search("BLR", VehicleType.CAR, d + timedelta(days=1), d + timedelta(days=3)))

    try:
        svc.reserve("ravi", "KA01-1111", d + timedelta(days=1), d + timedelta(days=4))
    except RentalError as e:
        print("rejected:", e)

    svc.set_maintenance("KA01-2222", True)
    print("with 2222 in maintenance:", svc.search("BLR", VehicleType.CAR, d, d + timedelta(days=1)))

    svc.pickup(r1.id, d + timedelta(minutes=15))
    inv = svc.return_vehicle(r1.id, d + timedelta(days=2, hours=3, minutes=20), "MAA", odometer=12_350)
    print("invoice for asha:")
    print(inv)
    print("1111 now at:", svc.vehicles["KA01-1111"].branch, "| cars in MAA:",
          svc.search("MAA", VehicleType.CAR, d + timedelta(days=3), d + timedelta(days=4)))

    r2 = svc.reserve("li", "KA01-3333", d, d + timedelta(hours=5))
    svc.cancel(r2.id)
    try:
        svc.pickup(r2.id, d)
    except RentalError as e:
        print("pickup failed:", e)


if __name__ == "__main__":
    main()
```

Output:

```
cars in BLR: ['KA01-1111', 'KA01-2222']
after reserving 1111: ['KA01-2222']
rejected: KA01-1111 is not available in that window
with 2222 in maintenance: []
invoice for asha:
  car × 2 day(s)              ₹  5,000
  insurance × 2 day(s)        ₹    800
  gps × 2 day(s)              ₹    300
  late return (4 h)           ₹  1,200
  one-way BLR→MAA             ₹  1,500
  TOTAL                       ₹  8,800
1111 now at: MAA | cars in MAA: ['KA01-1111', 'TN09-4444']
pickup failed: reservation is cancelled
```

Notice `distance 350 km (info)` has amount 0, so `Invoice.add` skips it. That shows the "skip zero lines" rule. Switch to a per-km rate and it would appear.

## Design decisions
- **Reservation owns the time window**; availability = "no active/reserved reservation overlaps" (`start < other.end and other.start < end`, the standard half-open overlap test).
- **Vehicle status** is separate from reservations: maintenance blocks all windows; RENTED reflects physical state.
- **Invoice as line items** keeps billing explainable and testable; new charges (fuel, damage, tolls) are new lines.
- One-way returns **move the vehicle's branch**, so later searches see it where it actually is.

## Follow-up questions
- **Reserve by type, not plate** (how real rental companies work)? Count reservations per (branch, type, window) against fleet size; assign a plate at pickup.
- **Dynamic pricing** by demand/season? Replace `DAILY_RATE` with a `RateStrategy` (see Hotel LLD).
- **Fleet rebalancing** when one-way trips pile cars up in one city? Nightly job + incentive pricing.
- **Scale**: availability queries become a DB range query with an index on `(vehicle_id, start, end)` or an exclusion constraint (`EXCLUDE USING gist` in Postgres).
