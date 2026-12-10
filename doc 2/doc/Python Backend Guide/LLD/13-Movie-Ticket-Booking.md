# LLD 13 — Movie Ticket Booking (BookMyShow)

*Common interview question (BookMyShow); no dedicated PDF in the HLD guide.*

## Requirements
- **Cities → cinemas → screens**; each screen has a seat layout with categories (silver, gold, recliner).
- **Movies** and **shows** (movie + screen + start time); price depends on seat category.
- Users browse shows for a movie in a city, see the **seat map**, and **lock** seats for a few minutes while paying.
- Two users must never get the same seat. Locks expire; payment confirms; failure releases.
- Apply an optional **coupon**; send a ticket on success.

## Entities
| Entity | Responsibility |
|---|---|
| `SeatCategory`, `SeatState` | enums |
| `Movie`, `Cinema`, `Screen`, `Seat` | catalogue |
| `Show` | movie + screen + time; per-seat state map |
| `SeatLock` | which user holds which seats until when |
| `Booking` | user, show, seats, amount, status |
| `Coupon` | Strategy: flat / percent off |
| `PaymentGateway` | interface (fake implementation in demo) |
| `BookingService` | lock → pay → confirm/release |

Patterns: **Strategy** (coupon, payment), **State** per seat (AVAILABLE → LOCKED → BOOKED),
**Facade** (`BookingService`), per-show **lock** for fine-grained concurrency.

## Code

```python
from __future__ import annotations

import itertools
import threading
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Protocol


class BookingError(Exception): ...


class SeatCategory(Enum):
    SILVER = 200
    GOLD = 300
    RECLINER = 550


class SeatState(Enum):
    AVAILABLE = "."
    LOCKED = "L"
    BOOKED = "X"


@dataclass(frozen=True)
class Movie:
    title: str
    minutes: int


@dataclass(frozen=True)
class Seat:
    id: str
    category: SeatCategory


@dataclass
class Screen:
    name: str
    seats: list[Seat]

    @classmethod
    def build(cls, name: str, layout: dict[str, tuple[SeatCategory, int]]) -> Screen:
        return cls(name, [Seat(f"{row}{n}", cat) for row, (cat, count) in layout.items()
                          for n in range(1, count + 1)])


@dataclass
class Cinema:
    name: str
    city: str
    screens: list[Screen]


@dataclass
class SeatLock:
    user: str
    expires: datetime


@dataclass
class Show:
    id: int
    movie: Movie
    cinema: Cinema
    screen: Screen
    start: datetime
    booked: set[str] = field(default_factory=set)
    locks: dict[str, SeatLock] = field(default_factory=dict)
    lock: threading.Lock = field(default_factory=threading.Lock, repr=False)

    def state(self, seat_id: str, now: datetime) -> SeatState:
        if seat_id in self.booked:
            return SeatState.BOOKED
        l = self.locks.get(seat_id)
        if l and l.expires > now:
            return SeatState.LOCKED
        return SeatState.AVAILABLE

    def render(self, now: datetime) -> str:
        rows: dict[str, list[str]] = {}
        for s in self.screen.seats:
            rows.setdefault(s.id[0], []).append(self.state(s.id, now).value)
        return "\n".join(f"  {r} {' '.join(v)}" for r, v in rows.items())


class Coupon(Protocol):
    code: str
    def apply(self, amount: int) -> int: ...


@dataclass
class FlatOff:
    code: str
    off: int
    min_amount: int = 0
    def apply(self, amount):
        return max(0, amount - self.off) if amount >= self.min_amount else amount


@dataclass
class PercentOff:
    code: str
    pct: int
    cap: int
    def apply(self, amount):
        return amount - min(amount * self.pct // 100, self.cap)


class PaymentGateway(Protocol):
    def charge(self, user: str, amount: int) -> bool: ...


class FakeGateway:
    def __init__(self, failing_users: set[str] = frozenset()):
        self.failing = failing_users
    def charge(self, user, amount):
        return user not in self.failing


@dataclass
class Booking:
    id: int
    user: str
    show: Show
    seats: list[str]
    amount: int
    status: str = "PENDING"


class BookingService:
    LOCK_TTL = timedelta(minutes=5)
    CONVENIENCE_FEE = 30            # per ticket

    def __init__(self, gateway: PaymentGateway, coupons: list[Coupon]):
        self.shows: dict[int, Show] = {}
        self.gateway = gateway
        self.coupons = {c.code: c for c in coupons}
        self._ids = itertools.count(1)
        self._show_ids = itertools.count(1)
        self.tickets: list[str] = []

    def add_show(self, movie: Movie, cinema: Cinema, screen: Screen, start: datetime) -> Show:
        s = Show(next(self._show_ids), movie, cinema, screen, start)
        self.shows[s.id] = s
        return s

    def shows_for(self, title: str, city: str) -> list[str]:
        return [f"{s.cinema.name}/{s.screen.name} {s.start:%H:%M}"
                for s in sorted(self.shows.values(), key=lambda s: s.start)
                if s.movie.title == title and s.cinema.city == city]

    def lock_seats(self, show_id: int, user: str, seat_ids: list[str], now: datetime) -> Booking:
        show = self.shows[show_id]
        valid = {s.id: s for s in show.screen.seats}
        with show.lock:                                     # per-show lock: other shows don't wait
            for sid in seat_ids:
                if sid not in valid:
                    raise BookingError(f"no seat {sid}")
                st = show.state(sid, now)
                if st is not SeatState.AVAILABLE and not (st is SeatState.LOCKED and show.locks[sid].user == user):
                    raise BookingError(f"seat {sid} is {st.name.lower()}")
            for sid in seat_ids:
                show.locks[sid] = SeatLock(user, now + self.LOCK_TTL)
        amount = sum(valid[sid].category.value + self.CONVENIENCE_FEE for sid in seat_ids)
        return Booking(next(self._ids), user, show, list(seat_ids), amount)

    def pay(self, booking: Booking, now: datetime, coupon: str | None = None) -> Booking:
        show = booking.show
        with show.lock:
            for sid in booking.seats:                       # lock must still be ours
                l = show.locks.get(sid)
                if not l or l.user != booking.user or l.expires <= now:
                    booking.status = "EXPIRED"
                    raise BookingError("seat lock expired, please select seats again")
        if coupon:
            if coupon not in self.coupons:
                raise BookingError(f"invalid coupon {coupon}")
            booking.amount = self.coupons[coupon].apply(booking.amount)
        ok = self.gateway.charge(booking.user, booking.amount)    # never hold a lock during I/O
        with show.lock:
            for sid in booking.seats:
                show.locks.pop(sid, None)
            if ok:
                show.booked.update(booking.seats)
                booking.status = "CONFIRMED"
        if not ok:
            booking.status = "FAILED"
            raise BookingError("payment failed, seats released")
        self.tickets.append(f"{booking.user}: {show.movie.title} {show.start:%d %b %H:%M} "
                            f"{show.cinema.name}/{show.screen.name} seats {','.join(booking.seats)} ₹{booking.amount}")
        return booking


def main() -> None:
    audi1 = Screen.build("Audi 1", {"A": (SeatCategory.SILVER, 6), "B": (SeatCategory.GOLD, 6),
                                    "C": (SeatCategory.RECLINER, 4)})
    pvr = Cinema("PVR Forum", "Bengaluru", [audi1])
    inox = Cinema("INOX Mantri", "Bengaluru", [Screen.build("S2", {"A": (SeatCategory.GOLD, 8)})])
    dune = Movie("Dune 3", 165)

    svc = BookingService(FakeGateway(failing_users={"meera"}),
                         [FlatOff("FLAT100", 100, min_amount=500), PercentOff("PCT20", 20, cap=150)])
    t = datetime(2026, 12, 20, 18, 0)
    show = svc.add_show(dune, pvr, audi1, t + timedelta(hours=1))
    svc.add_show(dune, inox, inox.screens[0], t + timedelta(hours=3))
    print("Dune 3 in Bengaluru:", svc.shows_for("Dune 3", "Bengaluru"))

    now = t
    b1 = svc.lock_seats(show.id, "asha", ["B3", "B4"], now)
    print(f"asha locked B3,B4: ₹{b1.amount}")
    try:
        svc.lock_seats(show.id, "ravi", ["B4", "B5"], now + timedelta(minutes=1))
    except BookingError as e:
        print("ravi:", e)

    svc.pay(b1, now + timedelta(minutes=2), coupon="FLAT100")
    print("asha paid:", b1.status, f"₹{b1.amount}")

    b2 = svc.lock_seats(show.id, "ravi", ["C1", "C2"], now + timedelta(minutes=2))
    try:
        svc.pay(b2, now + timedelta(minutes=8))
    except BookingError as e:
        print("ravi:", e)
    b3 = svc.lock_seats(show.id, "li", ["C1", "C2"], now + timedelta(minutes=9))
    svc.pay(b3, now + timedelta(minutes=10), coupon="PCT20")
    print("li got the recliners ravi lost:", b3.status, f"₹{b3.amount}")

    b4 = svc.lock_seats(show.id, "meera", ["A1"], now + timedelta(minutes=10))
    try:
        svc.pay(b4, now + timedelta(minutes=11))
    except BookingError as e:
        print("meera:", e, "| A1 now", show.state("A1", now + timedelta(minutes=11)).name)

    # 20 threads fight for seat A6
    winners = []
    def grab(u: str) -> None:
        try:
            svc.lock_seats(show.id, u, ["A6"], now + timedelta(minutes=12))
            winners.append(u)
        except BookingError:
            pass
    ths = [threading.Thread(target=grab, args=(f"u{i}",)) for i in range(20)]
    for th in ths: th.start()
    for th in ths: th.join()
    print("users who locked A6:", len(winners))

    print("seat map (. free, L locked, X booked):")
    print(show.render(now + timedelta(minutes=12)))
    print("tickets:")
    for tk in svc.tickets:
        print(" ", tk)


if __name__ == "__main__":
    main()
```

Output:

```
Dune 3 in Bengaluru: ['PVR Forum/Audi 1 19:00', 'INOX Mantri/S2 21:00']
asha locked B3,B4: ₹660
ravi: seat B4 is locked
asha paid: CONFIRMED ₹560
ravi: seat lock expired, please select seats again
li got the recliners ravi lost: CONFIRMED ₹1010
meera: payment failed, seats released | A1 now AVAILABLE
users who locked A6: 1
seat map (. free, L locked, X booked):
  A . . . . . L
  B . . X X . .
  C X X . .
tickets:
  asha: Dune 3 20 Dec 19:00 PVR Forum/Audi 1 seats B3,B4 ₹560
  li: Dune 3 20 Dec 19:00 PVR Forum/Audi 1 seats C1,C2 ₹1010
```

## Design decisions
- **Three seat states** with *time-based* locks: no background job is needed to release seats — an expired lock simply reads as AVAILABLE. (In Redis: `SET seat:{show}:{seat} user NX EX 300`.)
- **Per-show lock** instead of one global lock: bookings for different shows never contend.
- **Never hold a lock during payment**: we verify the lock, release the mutex, call the gateway, then re-acquire to commit.
- **Coupons as strategies** keep pricing rules out of the booking flow.

## Follow-up questions
- **Payment succeeds but the lock expired meanwhile**? Extend the lock when payment starts, or refund automatically if commit finds a conflict.
- **Distributed**: seat locks in Redis (`SET NX EX`), final booking in Postgres with a unique `(show_id, seat_id)` constraint as the source of truth.
- **Hot shows (first-day-first-show)**: virtual waiting room / queue in front of seat selection (see HLD PDF).
- **No single gaps rule** (don't leave one isolated seat)? Validate the selection against neighbours in the row.
