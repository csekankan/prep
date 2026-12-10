# LLD 10 — Hotel Reservation System

*Matches HLD guide: `Part 3/4. Build Hotel Reservation System.pdf`*

## Requirements
- A hotel has **rooms** of types (single, double, suite) with a base nightly price.
- Guests **search** availability by date range and room type.
- **Book** a room for a date range (check-in inclusive, check-out exclusive). No double booking, even under concurrent requests.
- **Pricing** is pluggable: weekend surcharge, seasonal multiplier, long-stay discount.
- **Cancel** with a policy: full refund ≥ 48 h before check-in, 50% after, none after check-in.
- Check-in / check-out flow updates booking status.
- Allow a short **hold** (e.g. 10 minutes) while the guest pays; expired holds release the room.

## Entities
| Entity | Responsibility |
|---|---|
| `RoomType`, `BookingStatus` | enums |
| `Room` | number, type, base price, booked nights (set of dates) |
| `Guest` | id, name |
| `Booking` | id, guest, room, dates, amount, status, hold expiry |
| `PricingStrategy` | nightly price rules (composable) |
| `CancellationPolicy` | refund amount |
| `HotelService` | search, hold, confirm, cancel, check-in/out; owns the lock |

Patterns: **Strategy** (pricing, cancellation policy), **Composite/Chain** for stacking pricing rules,
**State** (booking lifecycle: HELD → CONFIRMED → CHECKED_IN → CHECKED_OUT, or CANCELLED/EXPIRED).

## Code

```python
from __future__ import annotations

import itertools
import threading
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from enum import Enum
from typing import Protocol


class BookingError(Exception): ...


class RoomType(Enum):
    SINGLE = "single"
    DOUBLE = "double"
    SUITE = "suite"


class BookingStatus(Enum):
    HELD = "held"
    CONFIRMED = "confirmed"
    CHECKED_IN = "checked_in"
    CHECKED_OUT = "checked_out"
    CANCELLED = "cancelled"
    EXPIRED = "expired"


ALLOWED = {
    BookingStatus.HELD: {BookingStatus.CONFIRMED, BookingStatus.EXPIRED, BookingStatus.CANCELLED},
    BookingStatus.CONFIRMED: {BookingStatus.CHECKED_IN, BookingStatus.CANCELLED},
    BookingStatus.CHECKED_IN: {BookingStatus.CHECKED_OUT},
}


def nights(check_in: date, check_out: date) -> list[date]:
    if check_out <= check_in:
        raise BookingError("check-out must be after check-in")
    return [check_in + timedelta(days=i) for i in range((check_out - check_in).days)]


@dataclass
class Room:
    number: str
    type: RoomType
    base_price: int
    booked: dict[date, int] = field(default_factory=dict)       # night -> booking id

    def free_for(self, ns: list[date]) -> bool:
        return all(n not in self.booked for n in ns)


@dataclass(frozen=True)
class Guest:
    id: str
    name: str


@dataclass
class Booking:
    id: int
    guest: Guest
    room: Room
    check_in: date
    check_out: date
    amount: int
    status: BookingStatus
    hold_expires: datetime | None = None

    def move_to(self, new: BookingStatus) -> None:
        if new not in ALLOWED.get(self.status, set()):
            raise BookingError(f"cannot go from {self.status.value} to {new.value}")
        self.status = new


# ---------- pricing ----------

class PriceRule(Protocol):
    def apply(self, night: date, price: float, stay_nights: int) -> float: ...


class WeekendSurcharge:
    def __init__(self, pct: float): self.pct = pct
    def apply(self, night, price, stay_nights):
        return price * (1 + self.pct) if night.weekday() >= 4 else price      # Fri, Sat, Sun nights


class Season:
    def __init__(self, start: date, end: date, multiplier: float):
        self.start, self.end, self.multiplier = start, end, multiplier
    def apply(self, night, price, stay_nights):
        return price * self.multiplier if self.start <= night <= self.end else price


class LongStayDiscount:
    def __init__(self, min_nights: int, pct: float): self.min_nights, self.pct = min_nights, pct
    def apply(self, night, price, stay_nights):
        return price * (1 - self.pct) if stay_nights >= self.min_nights else price


class Pricing:
    """Composite: applies every rule in order to each night."""
    def __init__(self, rules: list[PriceRule]):
        self.rules = rules

    def total(self, room: Room, ns: list[date]) -> int:
        total = 0.0
        for n in ns:
            price = float(room.base_price)
            for rule in self.rules:
                price = rule.apply(n, price, len(ns))
            total += price
        return round(total)


class CancellationPolicy(Protocol):
    def refund(self, booking: Booking, now: datetime) -> int: ...


class StandardCancellation:
    def refund(self, booking, now):
        check_in_at = datetime.combine(booking.check_in, datetime.min.time()).replace(hour=14)
        hours_left = (check_in_at - now).total_seconds() / 3600
        if hours_left >= 48:
            return booking.amount
        if hours_left > 0:
            return booking.amount // 2
        return 0


# ---------- service ----------

class HotelService:
    HOLD_MINUTES = 10

    def __init__(self, rooms: list[Room], pricing: Pricing, cancellation: CancellationPolicy):
        self.rooms = rooms
        self.pricing = pricing
        self.cancellation = cancellation
        self.bookings: dict[int, Booking] = {}
        self._ids = itertools.count(1)
        self._lock = threading.Lock()

    def _expire_holds(self, now: datetime) -> None:
        for b in self.bookings.values():
            if b.status is BookingStatus.HELD and b.hold_expires and b.hold_expires <= now:
                b.move_to(BookingStatus.EXPIRED)
                self._release(b)

    def _release(self, b: Booking) -> None:
        for n in nights(b.check_in, b.check_out):
            if b.room.booked.get(n) == b.id:
                del b.room.booked[n]

    def search(self, check_in: date, check_out: date, room_type: RoomType | None = None,
               now: datetime | None = None) -> list[tuple[str, int]]:
        ns = nights(check_in, check_out)
        with self._lock:
            self._expire_holds(now or datetime.now())
            return [(r.number, self.pricing.total(r, ns)) for r in self.rooms
                    if (room_type is None or r.type is room_type) and r.free_for(ns)]

    def hold(self, guest: Guest, room_number: str, check_in: date, check_out: date,
             now: datetime | None = None) -> Booking:
        now = now or datetime.now()
        ns = nights(check_in, check_out)
        with self._lock:                                  # availability check + reserve is atomic
            self._expire_holds(now)
            room = next((r for r in self.rooms if r.number == room_number), None)
            if room is None:
                raise BookingError(f"no room {room_number}")
            if not room.free_for(ns):
                raise BookingError(f"room {room_number} not available")
            b = Booking(next(self._ids), guest, room, check_in, check_out,
                        self.pricing.total(room, ns), BookingStatus.HELD,
                        hold_expires=now + timedelta(minutes=self.HOLD_MINUTES))
            for n in ns:
                room.booked[n] = b.id
            self.bookings[b.id] = b
            return b

    def confirm(self, booking_id: int, now: datetime | None = None) -> Booking:
        with self._lock:
            self._expire_holds(now or datetime.now())
            b = self.bookings[booking_id]
            b.move_to(BookingStatus.CONFIRMED)            # raises if the hold already expired
            b.hold_expires = None
            return b

    def cancel(self, booking_id: int, now: datetime | None = None) -> int:
        now = now or datetime.now()
        with self._lock:
            b = self.bookings[booking_id]
            refund = self.cancellation.refund(b, now) if b.status is BookingStatus.CONFIRMED else 0
            b.move_to(BookingStatus.CANCELLED)
            self._release(b)
            return refund

    def check_in(self, booking_id: int) -> None:
        with self._lock:
            self.bookings[booking_id].move_to(BookingStatus.CHECKED_IN)

    def check_out(self, booking_id: int) -> None:
        with self._lock:
            self.bookings[booking_id].move_to(BookingStatus.CHECKED_OUT)


def main() -> None:
    rooms = [Room("101", RoomType.SINGLE, 3000), Room("102", RoomType.SINGLE, 3000),
             Room("201", RoomType.DOUBLE, 5000), Room("301", RoomType.SUITE, 12000)]
    pricing = Pricing([
        Season(date(2026, 12, 20), date(2027, 1, 2), 1.5),
        WeekendSurcharge(0.2),
        LongStayDiscount(min_nights=5, pct=0.1),
    ])
    hotel = HotelService(rooms, pricing, StandardCancellation())
    asha, ravi = Guest("g1", "Asha"), Guest("g2", "Ravi")
    now = datetime(2026, 12, 1, 12, 0)

    ci, co = date(2026, 12, 10), date(2026, 12, 13)          # Thu, Fri, Sat nights
    print("search singles:", hotel.search(ci, co, RoomType.SINGLE, now=now))

    b1 = hotel.hold(asha, "101", ci, co, now=now)
    hotel.confirm(b1.id, now=now + timedelta(minutes=3))
    print(f"booking {b1.id}: room {b1.room.number}, ₹{b1.amount}, {b1.status.value}")

    try:
        hotel.hold(ravi, "101", date(2026, 12, 12), date(2026, 12, 14), now=now)
    except BookingError as e:
        print("rejected:", e)

    b2 = hotel.hold(ravi, "102", ci, co, now=now)
    later = now + timedelta(minutes=11)
    print("102 free again after hold expiry?", ("102", b2.amount) in hotel.search(ci, co, RoomType.SINGLE, now=later))
    try:
        hotel.confirm(b2.id, now=later)
    except BookingError as e:
        print("confirm failed:", e)

    xmas = hotel.hold(ravi, "201", date(2026, 12, 22), date(2026, 12, 28), now=now)
    print(f"christmas 6 nights in a double: ₹{xmas.amount}")

    print("refund 9 days ahead:", hotel.cancel(b1.id, now=now))
    b3 = hotel.hold(asha, "301", ci, co, now=now)
    hotel.confirm(b3.id, now=now)
    print("refund 1 day ahead:", hotel.cancel(b3.id, now=datetime(2026, 12, 9, 12)))

    # concurrency: 50 threads race for the same room/dates
    winners: list[int] = []
    def attempt(i: int) -> None:
        try:
            winners.append(hotel.hold(Guest(f"t{i}", "T"), "201", ci, co, now=now).id)
        except BookingError:
            pass
    ts = [threading.Thread(target=attempt, args=(i,)) for i in range(50)]
    for t in ts: t.start()
    for t in ts: t.join()
    print("concurrent holds that succeeded:", len(winners))


if __name__ == "__main__":
    main()
```

Output:

```
search singles: [('101', 10200), ('102', 10200)]
booking 1: room 101, ₹10200, confirmed
rejected: room 101 not available
102 free again after hold expiry? True
confirm failed: cannot go from expired to confirmed
christmas 6 nights in a double: ₹44550
refund 9 days ahead: 10200
refund 1 day ahead: 20400
concurrent holds that succeeded: 1
```

How the numbers come out: 10–13 Dec is Thu, Fri, Sat nights → 3000 + 3600 + 3600 = 10200 (20% on Fri/Sat).
Christmas: 22–27 Dec nights at 5000 × 1.5 = 7500, the Fri/Sat/Sun ones × 1.2 = 9000, then 10% off for ≥ 5 nights → 44550.
The suite (12000 + 14400 + 14400 = 40800) cancelled 26 hours before check-in refunds half: 20400.

## Design decisions
- **Per-night occupancy map** (`booked[date] = booking_id`) makes overlap checks trivial and maps cleanly to a DB table `room_nights(room_id, night, booking_id)` with a **unique constraint on (room_id, night)** — the database then prevents double booking even across many servers.
- **Hold → confirm** with expiry: the room is reserved while the guest pays; expired holds release automatically (lazily here; a background job in production).
- **Pricing as a composite of rules**: product managers add rules without touching booking logic.
- **Explicit state transitions** (`ALLOWED`) prevent nonsense like checking in a cancelled booking.

## Follow-up questions
- **Overbooking** (hotels intentionally sell 105% of rooms)? Book by room *type* with counts per night, allow a configurable overbooking limit, assign specific rooms at check-in.
- **Multiple hotels / search at scale?** Precompute availability per (hotel, type, night) in a cache; see the HLD PDF.
- **Payments?** Idempotency key per booking attempt (Chapter 21); confirm only on payment success webhook.
- **Concurrency without a global lock?** Lock per room, or rely on the DB unique constraint and retry on conflict.
