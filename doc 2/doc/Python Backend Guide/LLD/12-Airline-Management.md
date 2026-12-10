# LLD 12 — Airline Management System

*Matches HLD guide: `Part 3/2. Airline Management System.pdf`*

## Requirements
- **Airports**, **aircraft** with a seat map (economy / business), and **flights** (number, route, departure, aircraft).
- Search flights by origin, destination, date.
- **Book** one or more passengers on a flight with **seat selection**; seat class affects price.
- No two passengers on the same seat; booking is all-or-nothing for a group.
- **Cancel** a booking (frees seats); **flight status** changes (delayed, cancelled) **notify** passengers.
- **Check-in** issues a boarding pass; can't check in a cancelled booking.

## Entities
| Entity | Responsibility |
|---|---|
| `SeatClass`, `FlightStatus`, `BookingStatus` | enums |
| `Seat` | number, class |
| `Aircraft` | registration, seat list |
| `Flight` | number, origin, destination, departure, aircraft, status, seat → booking map, base fare |
| `Passenger` | name, passport, contact |
| `Booking` (PNR) | flight, passengers↔seats, amount, status |
| `FareCalculator` | class multiplier + demand surcharge |
| `Notifier` | Observer: email/SMS on status change |
| `AirlineSystem` | facade |

Patterns: **Observer** (flight status → passengers), **Strategy** (fare), **Facade**, all-or-nothing **unit of work**
inside a lock.

## Code

```python
from __future__ import annotations

import random
import string
import threading
from dataclasses import dataclass, field
from datetime import date, datetime
from enum import Enum
from typing import Protocol


class AirlineError(Exception): ...


class SeatClass(Enum):
    ECONOMY = 1.0
    BUSINESS = 2.5


class FlightStatus(Enum):
    SCHEDULED = "scheduled"
    DELAYED = "delayed"
    CANCELLED = "cancelled"
    DEPARTED = "departed"


class BookingStatus(Enum):
    CONFIRMED = "confirmed"
    CHECKED_IN = "checked_in"
    CANCELLED = "cancelled"


@dataclass(frozen=True)
class Seat:
    number: str
    cls: SeatClass


@dataclass(frozen=True)
class Aircraft:
    registration: str
    seats: tuple[Seat, ...]

    @classmethod
    def build(cls, reg: str, business_rows: int, economy_rows: int, letters: str = "ABCD") -> Aircraft:
        seats = []
        for row in range(1, business_rows + economy_rows + 1):
            sc = SeatClass.BUSINESS if row <= business_rows else SeatClass.ECONOMY
            seats += [Seat(f"{row}{ch}", sc) for ch in letters]
        return cls(reg, tuple(seats))


@dataclass(frozen=True)
class Passenger:
    name: str
    passport: str
    email: str


class Observer(Protocol):
    def notify(self, passenger: Passenger, message: str) -> None: ...


class EmailNotifier:
    def __init__(self) -> None:
        self.sent: list[str] = []

    def notify(self, passenger, message):
        self.sent.append(f"{passenger.email}: {message}")


@dataclass
class Flight:
    number: str
    origin: str
    destination: str
    departure: datetime
    aircraft: Aircraft
    base_fare: int
    status: FlightStatus = FlightStatus.SCHEDULED
    seat_map: dict[str, str] = field(default_factory=dict)     # seat number -> PNR

    def seat(self, number: str) -> Seat:
        for s in self.aircraft.seats:
            if s.number == number:
                return s
        raise AirlineError(f"{self.number} has no seat {number}")

    def free_seats(self, cls: SeatClass | None = None) -> list[str]:
        return [s.number for s in self.aircraft.seats
                if s.number not in self.seat_map and (cls is None or s.cls is cls)]


@dataclass
class Booking:
    pnr: str
    flight: Flight
    seats: dict[str, Passenger]          # seat -> passenger
    amount: int
    status: BookingStatus = BookingStatus.CONFIRMED


class FareCalculator:
    def price(self, flight: Flight, seat: Seat) -> int:
        load = len(flight.seat_map) / len(flight.aircraft.seats)
        demand = 1.0 + (0.3 if load >= 0.5 else 0.0)                 # simple surge after half full
        return round(flight.base_fare * seat.cls.value * demand)


class AirlineSystem:
    def __init__(self, notifier: Observer, seed: int = 0):
        self.flights: dict[str, Flight] = {}
        self.bookings: dict[str, Booking] = {}
        self.fares = FareCalculator()
        self.notifier = notifier
        self._rng = random.Random(seed)
        self._lock = threading.Lock()

    def add_flight(self, f: Flight) -> None:
        self.flights[f.number] = f

    def search(self, origin: str, dest: str, day: date) -> list[str]:
        return [f.number for f in sorted(self.flights.values(), key=lambda f: f.departure)
                if f.origin == origin and f.destination == dest and f.departure.date() == day
                and f.status is not FlightStatus.CANCELLED]

    def _new_pnr(self) -> str:
        while True:
            pnr = "".join(self._rng.choices(string.ascii_uppercase + string.digits, k=6))
            if pnr not in self.bookings:
                return pnr

    def book(self, flight_no: str, seat_for: dict[str, Passenger]) -> Booking:
        with self._lock:
            f = self.flights[flight_no]
            if f.status in (FlightStatus.CANCELLED, FlightStatus.DEPARTED):
                raise AirlineError(f"{flight_no} is {f.status.value}")
            seats = [f.seat(n) for n in seat_for]                      # validates all first
            taken = [s.number for s in seats if s.number in f.seat_map]
            if taken:
                raise AirlineError(f"seats already taken: {taken}")   # nothing is booked
            amount = 0
            pnr = self._new_pnr()
            for s in seats:
                amount += self.fares.price(f, s)
                f.seat_map[s.number] = pnr
            b = Booking(pnr, f, dict(seat_for), amount)
            self.bookings[pnr] = b
            return b

    def cancel(self, pnr: str) -> None:
        with self._lock:
            b = self.bookings[pnr]
            if b.status is BookingStatus.CANCELLED:
                return
            for seat in b.seats:
                b.flight.seat_map.pop(seat, None)
            b.status = BookingStatus.CANCELLED

    def check_in(self, pnr: str) -> list[str]:
        with self._lock:
            b = self.bookings[pnr]
            if b.status is not BookingStatus.CONFIRMED or b.flight.status is FlightStatus.CANCELLED:
                raise AirlineError(f"cannot check in: booking {b.status.value}, flight {b.flight.status.value}")
            b.status = BookingStatus.CHECKED_IN
            f = b.flight
            return [f"BOARDING PASS {pnr} | {p.name} | {f.number} {f.origin}->{f.destination} "
                    f"{f.departure:%d %b %H:%M} | seat {s}" for s, p in b.seats.items()]

    def update_status(self, flight_no: str, status: FlightStatus, note: str = "") -> None:
        with self._lock:
            f = self.flights[flight_no]
            f.status = status
            affected = [b for b in self.bookings.values()
                        if b.flight is f and b.status is not BookingStatus.CANCELLED]
        for b in affected:                                  # notify outside the lock
            for p in b.seats.values():
                self.notifier.notify(p, f"{flight_no} is {status.value}. {note}".strip())


def main() -> None:
    email = EmailNotifier()
    air = AirlineSystem(email, seed=42)
    plane = Aircraft.build("VT-ABC", business_rows=1, economy_rows=2)        # 12 seats
    air.add_flight(Flight("AI501", "BLR", "DEL", datetime(2026, 12, 20, 7, 30), plane, 5000))
    air.add_flight(Flight("AI503", "BLR", "DEL", datetime(2026, 12, 20, 18, 0), plane, 4500))

    print("BLR->DEL on 20 Dec:", air.search("BLR", "DEL", date(2026, 12, 20)))
    asha = Passenger("Asha", "P111", "asha@x.com")
    ravi = Passenger("Ravi", "P222", "ravi@x.com")
    meera = Passenger("Meera", "P333", "meera@x.com")

    b1 = air.book("AI501", {"1A": asha, "1B": ravi})
    print(f"PNR {b1.pnr}: 2 business seats ₹{b1.amount}")
    try:
        air.book("AI501", {"2A": meera, "1B": meera})
    except AirlineError as e:
        print("rejected:", e, "| 2A still free?", "2A" in air.flights["AI501"].free_seats())

    for seat in ["2A", "2B", "2C", "2D"]:
        air.book("AI501", {seat: Passenger(f"pax{seat}", seat, f"{seat}@x.com")})
    b2 = air.book("AI501", {"3A": meera})
    print(f"economy after flight half full (surge): ₹{b2.amount}")
    print("free economy seats:", air.flights["AI501"].free_seats(SeatClass.ECONOMY))

    for line in air.check_in(b1.pnr):
        print(line)

    air.update_status("AI501", FlightStatus.DELAYED, "New departure 09:00.")
    print("emails sent:", len(email.sent), "| first:", email.sent[0])

    air.cancel(b2.pnr)
    print("after cancel, 3A free?", "3A" in air.flights["AI501"].free_seats())
    air.update_status("AI503", FlightStatus.CANCELLED)
    print("search after AI503 cancelled:", air.search("BLR", "DEL", date(2026, 12, 20)))


if __name__ == "__main__":
    main()
```

Output:

```
BLR->DEL on 20 Dec: ['AI501', 'AI503']
PNR XAJI0Y: 2 business seats ₹25000
rejected: seats already taken: ['1B'] | 2A still free? True
economy after flight half full (surge): ₹6500
free economy seats: ['3B', '3C', '3D']
BOARDING PASS XAJI0Y | Asha | AI501 BLR->DEL 20 Dec 07:30 | seat 1A
BOARDING PASS XAJI0Y | Ravi | AI501 BLR->DEL 20 Dec 07:30 | seat 1B
emails sent: 7 | first: asha@x.com: AI501 is delayed. New departure 09:00.
after cancel, 3A free? True
search after AI503 cancelled: ['AI501']
```

## Design decisions
- **Validate everything, then write**: a group booking checks all seats before reserving any, so a conflict leaves no partial booking (atomicity).
- **Seat map on the flight** (`seat → PNR`): O(1) conflict check; in a DB, a `flight_seats(flight_id, seat_no)` table with a unique key does the same across servers.
- **Observer outside the lock**: notifications can be slow (email), so we collect recipients under the lock and send afterwards.
- **Fare is a strategy**: surge, loyalty discounts, and fare classes plug in without touching booking code.

## Follow-up questions
- **Seat holds during payment**? Same hold-with-expiry pattern as the Hotel LLD.
- **Overbooking and waitlists**? Allow N extra bookings without seats; assign at check-in; waitlist as a FIFO queue per flight.
- **Multi-leg itineraries**? A booking holds multiple flight segments; all-or-nothing across segments (saga if they live in different services).
- **Crew scheduling / aircraft swaps**? Swapping aircraft requires remapping seats — keep seat *class* and re-seat by priority.
