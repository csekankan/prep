# LLD 22 — Cab Booking (Uber / Ola LLD)

*Related HLD: `Part 3/41. UBER.pdf` (this file is the object-level design; the PDF covers scale: geo-sharding, location ingestion).*

## Requirements
- **Riders** request a ride from pickup to drop with a vehicle type (MINI, SEDAN, SUV).
- **Drivers** go online/offline and send location updates.
- **Matching**: offer the ride to the nearest available driver of that type within a radius; if they decline or time out, offer to the next.
- **Trip lifecycle**: REQUESTED → DRIVER_ASSIGNED → ARRIVED → IN_PROGRESS → COMPLETED, or CANCELLED.
- **Fare** = base + per km + per minute, × **surge** (demand/supply in the area), with a minimum fare; cancellation fee if the rider cancels after assignment.
- **Ratings** for driver and rider after the trip.
- A driver can't be assigned two trips at once (concurrency).

## Entities
| Entity | Responsibility |
|---|---|
| `VehicleType`, `DriverStatus`, `TripStatus` | enums |
| `Location` | lat/lon + haversine distance |
| `Driver`, `Rider` | profile, status, location, ratings |
| `Trip` | rider, driver, route, status, fare, timestamps |
| `GridIndex` | spatial index: cell → drivers (fast "nearby" queries) |
| `MatchingStrategy` | nearest-first, or best rating among the nearest |
| `FareStrategy` + `SurgeCalculator` | pricing |
| `RideService` | request, accept/decline, start, end, cancel, rate |

Patterns: **Strategy** (matching, fare), **State** (trip transitions table), **Observer** (notify rider/driver),
spatial **grid index**.

## Code

```python
from __future__ import annotations

import itertools
import math
import threading
from collections import defaultdict
from dataclasses import dataclass, field
from enum import Enum
from typing import Callable, Protocol


class RideError(Exception): ...


class VehicleType(Enum):
    MINI = "mini"
    SEDAN = "sedan"
    SUV = "suv"


class DriverStatus(Enum):
    OFFLINE = "offline"
    AVAILABLE = "available"
    ON_TRIP = "on_trip"


class TripStatus(Enum):
    REQUESTED = "requested"
    ASSIGNED = "assigned"
    ARRIVED = "arrived"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


NEXT = {
    TripStatus.REQUESTED: {TripStatus.ASSIGNED, TripStatus.CANCELLED},
    TripStatus.ASSIGNED: {TripStatus.ARRIVED, TripStatus.CANCELLED, TripStatus.REQUESTED},
    TripStatus.ARRIVED: {TripStatus.IN_PROGRESS, TripStatus.CANCELLED},
    TripStatus.IN_PROGRESS: {TripStatus.COMPLETED},
}


@dataclass(frozen=True)
class Location:
    lat: float
    lon: float

    def km_to(self, o: Location) -> float:
        r = 6371.0
        p1, p2 = math.radians(self.lat), math.radians(o.lat)
        dp, dl = p2 - p1, math.radians(o.lon - self.lon)
        a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
        return 2 * r * math.asin(math.sqrt(a))


@dataclass
class Driver:
    id: str
    name: str
    vehicle: VehicleType
    location: Location
    status: DriverStatus = DriverStatus.OFFLINE
    ratings: list[int] = field(default_factory=list)

    @property
    def rating(self) -> float:
        return sum(self.ratings) / len(self.ratings) if self.ratings else 5.0


@dataclass
class Rider:
    id: str
    name: str
    ratings: list[int] = field(default_factory=list)


@dataclass
class Trip:
    id: int
    rider: Rider
    pickup: Location
    drop: Location
    vehicle: VehicleType
    surge: float
    status: TripStatus = TripStatus.REQUESTED
    driver: Driver | None = None
    declined: set[str] = field(default_factory=set)
    started_min: float = 0
    fare: int = 0

    def move(self, new: TripStatus) -> None:
        if new not in NEXT.get(self.status, set()):
            raise RideError(f"trip {self.id}: {self.status.value} -> {new.value} not allowed")
        self.status = new


class GridIndex:
    """Buckets drivers into ~1 km cells; nearby search scans only surrounding cells."""
    CELL = 0.01                                    # degrees ≈ 1.1 km

    def __init__(self) -> None:
        self.cells: dict[tuple[int, int], set[str]] = defaultdict(set)
        self.where: dict[str, tuple[int, int]] = {}

    def _cell(self, loc: Location) -> tuple[int, int]:
        return int(loc.lat // self.CELL), int(loc.lon // self.CELL)

    def update(self, driver_id: str, loc: Location) -> None:
        new = self._cell(loc)
        old = self.where.get(driver_id)
        if old != new:
            if old:
                self.cells[old].discard(driver_id)
            self.cells[new].add(driver_id)
            self.where[driver_id] = new

    def remove(self, driver_id: str) -> None:
        if (c := self.where.pop(driver_id, None)) is not None:
            self.cells[c].discard(driver_id)

    def nearby(self, loc: Location, radius_cells: int) -> set[str]:
        ci, cj = self._cell(loc)
        out: set[str] = set()
        for di in range(-radius_cells, radius_cells + 1):
            for dj in range(-radius_cells, radius_cells + 1):
                out |= self.cells.get((ci + di, cj + dj), set())
        return out


class MatchingStrategy(Protocol):
    def rank(self, trip: Trip, candidates: list[Driver]) -> list[Driver]: ...


class NearestFirst:
    def rank(self, trip, candidates):
        return sorted(candidates, key=lambda d: d.location.km_to(trip.pickup))


class BestRatedNearby:
    """Among drivers within 1 km of the closest one, prefer higher rating."""
    def rank(self, trip, candidates):
        by_dist = sorted(candidates, key=lambda d: d.location.km_to(trip.pickup))
        if not by_dist:
            return []
        best = by_dist[0].location.km_to(trip.pickup)
        close = [d for d in by_dist if d.location.km_to(trip.pickup) <= best + 1]
        return sorted(close, key=lambda d: -d.rating) + [d for d in by_dist if d not in close]


@dataclass(frozen=True)
class FareCard:
    base: int
    per_km: int
    per_min: int
    minimum: int


FARES = {VehicleType.MINI: FareCard(40, 12, 1, 80), VehicleType.SEDAN: FareCard(60, 16, 2, 120),
         VehicleType.SUV: FareCard(90, 22, 2, 180)}
CANCEL_FEE = 50


class RideService:
    SEARCH_CELLS = 3

    def __init__(self, matcher: MatchingStrategy, notify: Callable[[str, str], None]):
        self.drivers: dict[str, Driver] = {}
        self.trips: dict[int, Trip] = {}
        self.grid = GridIndex()
        self.matcher = matcher
        self.notify = notify
        self.offers: dict[str, int] = {}             # driver id -> trip id currently offered
        self._ids = itertools.count(1)
        self._lock = threading.Lock()

    # ---- drivers ----
    def add_driver(self, d: Driver) -> None:
        self.drivers[d.id] = d

    def go_online(self, driver_id: str) -> None:
        with self._lock:
            d = self.drivers[driver_id]
            d.status = DriverStatus.AVAILABLE
            self.grid.update(d.id, d.location)

    def update_location(self, driver_id: str, loc: Location) -> None:
        with self._lock:
            d = self.drivers[driver_id]
            d.location = loc
            if d.status is not DriverStatus.OFFLINE:
                self.grid.update(d.id, loc)

    # ---- surge ----
    def surge_at(self, loc: Location, vehicle: VehicleType) -> float:
        supply = sum(1 for i in self.grid.nearby(loc, self.SEARCH_CELLS)
                     if self.drivers[i].status is DriverStatus.AVAILABLE and self.drivers[i].vehicle is vehicle)
        demand = 1 + sum(1 for t in self.trips.values() if t.status is TripStatus.REQUESTED
                         and t.vehicle is vehicle and t.pickup.km_to(loc) < 3)
        return round(min(3.0, max(1.0, demand / max(supply, 1))), 1)

    # ---- rider flow ----
    def request(self, rider: Rider, pickup: Location, drop: Location, vehicle: VehicleType) -> Trip:
        with self._lock:
            t = Trip(next(self._ids), rider, pickup, drop, vehicle, self.surge_at(pickup, vehicle))
            self.trips[t.id] = t
            self._offer_next(t)
            return t

    def _offer_next(self, t: Trip) -> None:
        busy = set(self.offers)
        cands = [self.drivers[i] for i in self.grid.nearby(t.pickup, self.SEARCH_CELLS)
                 if self.drivers[i].status is DriverStatus.AVAILABLE and self.drivers[i].vehicle is t.vehicle
                 and i not in t.declined and i not in busy]
        ranked = self.matcher.rank(t, cands)
        if not ranked:
            self.notify(t.rider.name, f"trip {t.id}: no drivers available")
            return
        d = ranked[0]
        self.offers[d.id] = t.id
        self.notify(d.name, f"new ride {t.id}: pickup {d.location.km_to(t.pickup):.1f} km away")

    def respond(self, driver_id: str, trip_id: int, accept: bool) -> None:
        with self._lock:
            if self.offers.get(driver_id) != trip_id:
                raise RideError("offer expired or not yours")
            del self.offers[driver_id]
            t, d = self.trips[trip_id], self.drivers[driver_id]
            if not accept:
                t.declined.add(driver_id)
                self._offer_next(t)
                return
            t.move(TripStatus.ASSIGNED)
            t.driver, d.status = d, DriverStatus.ON_TRIP
            self.notify(t.rider.name, f"{d.name} ({d.rating:.1f}★, {d.vehicle.value}) is on the way")

    def arrived(self, trip_id: int) -> None:
        with self._lock:
            self.trips[trip_id].move(TripStatus.ARRIVED)

    def start(self, trip_id: int, minute: float) -> None:
        with self._lock:
            t = self.trips[trip_id]
            t.move(TripStatus.IN_PROGRESS)
            t.started_min = minute

    def end(self, trip_id: int, minute: float) -> int:
        with self._lock:
            t = self.trips[trip_id]
            t.move(TripStatus.COMPLETED)
            card = FARES[t.vehicle]
            km = t.pickup.km_to(t.drop) * 1.3                 # road factor vs straight line
            raw = card.base + card.per_km * km + card.per_min * (minute - t.started_min)
            t.fare = round(max(card.minimum, raw * t.surge))
            d = t.driver
            d.status, d.location = DriverStatus.AVAILABLE, t.drop
            self.grid.update(d.id, t.drop)
            return t.fare

    def cancel(self, trip_id: int) -> int:
        with self._lock:
            t = self.trips[trip_id]
            fee = CANCEL_FEE if t.status in (TripStatus.ASSIGNED, TripStatus.ARRIVED) else 0
            t.move(TripStatus.CANCELLED)
            if t.driver:
                t.driver.status = DriverStatus.AVAILABLE
            for did, tid in list(self.offers.items()):
                if tid == t.id:
                    del self.offers[did]
            return fee

    def rate(self, trip_id: int, driver_stars: int, rider_stars: int) -> None:
        t = self.trips[trip_id]
        if t.status is not TripStatus.COMPLETED:
            raise RideError("rate after the trip completes")
        if not (1 <= driver_stars <= 5 and 1 <= rider_stars <= 5):
            raise RideError("stars must be 1-5")
        t.driver.ratings.append(driver_stars)
        t.rider.ratings.append(rider_stars)


def main() -> None:
    log: list[str] = []
    svc = RideService(NearestFirst(), notify=lambda who, msg: log.append(f"[{who}] {msg}"))
    koramangala = Location(12.9352, 77.6245)
    svc.add_driver(Driver("d1", "Raju", VehicleType.MINI, Location(12.9365, 77.6260)))     # ~0.2 km
    svc.add_driver(Driver("d2", "Imran", VehicleType.MINI, Location(12.9400, 77.6300)))    # ~0.8 km
    svc.add_driver(Driver("d3", "Kiran", VehicleType.SEDAN, Location(12.9340, 77.6230)))
    svc.add_driver(Driver("d4", "Far Away", VehicleType.MINI, Location(13.0500, 77.7000)))
    for d in ("d1", "d2", "d3", "d4"):
        svc.go_online(d)

    asha = Rider("r1", "Asha")
    indiranagar = Location(12.9784, 77.6408)
    t1 = svc.request(asha, koramangala, indiranagar, VehicleType.MINI)
    print("surge:", t1.surge, "|", log[-1])
    svc.respond("d1", t1.id, accept=False)                    # Raju declines
    print(log[-1])
    try:
        svc.respond("d1", t1.id, accept=True)
    except RideError as e:
        print("raju:", e)
    svc.respond("d2", t1.id, accept=True)
    print(log[-1])

    try:
        svc.start(t1.id, minute=0)
    except RideError as e:
        print("error:", e)
    svc.arrived(t1.id)
    svc.start(t1.id, minute=5)
    fare = svc.end(t1.id, minute=27)
    print(f"trip {t1.id} fare ₹{fare}, Imran now at drop, status {svc.drivers['d2'].status.value}")
    svc.rate(t1.id, driver_stars=5, rider_stars=4)

    # demand > supply -> surge
    riders = [Rider(f"r{i}", f"R{i}") for i in range(2, 6)]
    trips = [svc.request(r, koramangala, indiranagar, VehicleType.MINI) for r in riders]
    print("surge for each new MINI request:", [t.surge for t in trips])
    print("last rider:", log[-1])

    svc.respond("d1", trips[0].id, accept=True)                # Raju had the offer for R2
    print("R2 cancels after assignment, fee:", svc.cancel(trips[0].id), "| Raju:", svc.drivers["d1"].status.value)
    print("R3 cancels before assignment, fee:", svc.cancel(trips[1].id))


if __name__ == "__main__":
    main()
```

Output:

```
surge: 1.0 | [Raju] new ride 1: pickup 0.2 km away
[Imran] new ride 1: pickup 0.8 km away
raju: offer expired or not yours
[Asha] Imran (5.0★, mini) is on the way
error: trip 1: assigned -> in_progress not allowed
trip 1 fare ₹142, Imran now at drop, status available
surge for each new MINI request: [1.0, 2.0, 3.0, 3.0]
last rider: [R5] trip 5: no drivers available
R2 cancels after assignment, fee: 50 | Raju: available
R3 cancels before assignment, fee: 0
```

How to read it: Raju is nearest, so he gets the first offer. He declines and the offer moves to Imran. Raju can't
accept afterwards because his offer is gone. The surge list rises because each new request adds demand while
Raju is the only MINI within about 3 km. Imran is now at the Indiranagar drop point, outside the search radius.
R5 finds no driver at all. Cancelling after a driver is assigned costs ₹50; cancelling before is free.

## Design decisions
- **Grid index** turns "drivers near me" into a scan of a few cells instead of all drivers. Production systems use geohash / H3 / S2 cells in Redis (`GEOSEARCH`), sharded by city.
- **Offer one driver at a time** with a decline list. A driver who is already holding an offer is skipped, so no driver gets two simultaneous offers.
- **Transition table** (`NEXT`) makes illegal moves (start before arrival) impossible.
- **Surge = demand / supply** in the area, clamped to [1.0, 3.0] and locked into the trip at request time, so the rider sees the price they agreed to.
- **Fare as data** (`FareCard`) per vehicle type. Adding a new type touches config, not code.

## Follow-up questions
- **Offer timeouts**? Store `offered_at`; a ticker re-offers after 15 s (same path as decline).
- **Pooling (shared rides)**: match a new request to an in-progress trip whose route detour is under a threshold.
- **ETA instead of straight-line distance**: call a routing service; cache by cell pair.
- **Location update firehose** (millions/sec): drivers send to a stateless ingest → Kafka → location service (see the UBER PDF).
