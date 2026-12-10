# LLD 09 — Meeting Scheduler

*Matches HLD guide: `Part 3/21. Meeting Scheduler.pdf`*

## Requirements
- Meeting **rooms** with a capacity; **users** with calendars.
- **Book** a meeting: organizer, participants, time interval, optional room. Pick the smallest free room that fits if no room is given.
- Reject overlapping bookings for the same room; warn/reject if a participant is busy.
- **Cancel** a meeting; notify participants (invite/cancel notifications).
- Find **common free slots** for a set of users within a working-day window.
- Algorithmic follow-up: **minimum number of rooms** needed for a list of meetings.
- Thread-safe: two people booking the same room at the same moment can't both succeed.

## Entities
| Entity | Responsibility |
|---|---|
| `Interval` | start/end (half-open `[start, end)`), `overlaps()` |
| `Room` | id, capacity, sorted bookings (`bisect` for O(log n) overlap checks) |
| `User` | id, calendar of meeting IDs |
| `Meeting` | id, organizer, participants, interval, room, status |
| `Notifier` (Observer) | email/push/console implementations |
| `Scheduler` | facade: book, cancel, free slots; holds the lock |

Patterns: **Observer** (notifications), **Strategy** (room selection), **Facade**.

## Code

```python
from __future__ import annotations

import bisect
import heapq
import itertools
import threading
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Protocol


class SchedulingError(Exception): ...


@dataclass(frozen=True, order=True)
class Interval:
    start: datetime
    end: datetime

    def __post_init__(self):
        if self.end <= self.start:
            raise SchedulingError("end must be after start")

    def overlaps(self, other: "Interval") -> bool:
        return self.start < other.end and other.start < self.end     # half-open intervals


@dataclass
class Room:
    id: str
    capacity: int
    bookings: list[tuple[Interval, int]] = field(default_factory=list)    # sorted by interval

    def is_free(self, iv: Interval) -> bool:
        i = bisect.bisect_left(self.bookings, (iv, -1))
        # only neighbors can overlap in a sorted, non-overlapping list
        return not any(self.bookings[j][0].overlaps(iv)
                       for j in (i - 1, i) if 0 <= j < len(self.bookings))

    def add(self, iv: Interval, meeting_id: int) -> None:
        bisect.insort(self.bookings, (iv, meeting_id))

    def remove(self, meeting_id: int) -> None:
        self.bookings = [b for b in self.bookings if b[1] != meeting_id]


class Status(Enum):
    CONFIRMED = "confirmed"
    CANCELLED = "cancelled"


@dataclass
class Meeting:
    id: int
    title: str
    organizer: str
    participants: set[str]
    interval: Interval
    room: str
    status: Status = Status.CONFIRMED


class Notifier(Protocol):
    def notify(self, user: str, message: str) -> None: ...


class ConsoleNotifier:
    def __init__(self):
        self.sent: list[str] = []

    def notify(self, user, message):
        self.sent.append(f"to {user}: {message}")


class Scheduler:
    def __init__(self, rooms: list[Room], notifiers: list[Notifier] | None = None):
        self.rooms = {r.id: r for r in rooms}
        self.meetings: dict[int, Meeting] = {}
        self.calendars: dict[str, set[int]] = {}
        self.notifiers = notifiers or []
        self._ids = itertools.count(1)
        self._lock = threading.Lock()

    def _busy(self, user: str, iv: Interval) -> bool:
        return any(self.meetings[m].interval.overlaps(iv)
                   for m in self.calendars.get(user, ())
                   if self.meetings[m].status is Status.CONFIRMED)

    def _pick_room(self, size: int, iv: Interval) -> Room:
        fits = sorted((r for r in self.rooms.values() if r.capacity >= size and r.is_free(iv)),
                      key=lambda r: (r.capacity, r.id))                   # smallest room that fits
        if not fits:
            raise SchedulingError("no free room fits this meeting")
        return fits[0]

    def book(self, title: str, organizer: str, participants: set[str], iv: Interval,
             room_id: str | None = None, allow_conflicts: bool = False) -> Meeting:
        people = participants | {organizer}
        with self._lock:                                   # check-then-act must be atomic
            busy = sorted(u for u in people if self._busy(u, iv))
            if busy and not allow_conflicts:
                raise SchedulingError(f"busy participants: {', '.join(busy)}")
            if room_id:
                room = self.rooms[room_id]
                if room.capacity < len(people):
                    raise SchedulingError(f"room {room_id} too small")
                if not room.is_free(iv):
                    raise SchedulingError(f"room {room_id} is taken")
            else:
                room = self._pick_room(len(people), iv)
            m = Meeting(next(self._ids), title, organizer, people, iv, room.id)
            room.add(iv, m.id)
            self.meetings[m.id] = m
            for u in people:
                self.calendars.setdefault(u, set()).add(m.id)
        self._broadcast(m, f"invited to '{title}' {iv.start:%H:%M}-{iv.end:%H:%M} in {room.id}")
        return m

    def cancel(self, meeting_id: int, by: str) -> None:
        with self._lock:
            m = self.meetings[meeting_id]
            if m.organizer != by:
                raise SchedulingError("only the organizer can cancel")
            m.status = Status.CANCELLED
            self.rooms[m.room].remove(m.id)
        self._broadcast(m, f"'{m.title}' was cancelled")

    def _broadcast(self, m: Meeting, msg: str) -> None:
        for n in self.notifiers:
            for u in sorted(m.participants):
                n.notify(u, msg)

    def free_slots(self, users: list[str], day_start: datetime, day_end: datetime,
                   min_length: timedelta) -> list[Interval]:
        """Merge everyone's busy intervals, return the gaps of at least min_length."""
        busy = sorted(self.meetings[m].interval
                      for u in users for m in self.calendars.get(u, ())
                      if self.meetings[m].status is Status.CONFIRMED)
        free, cursor = [], day_start
        for iv in busy:
            if iv.start > cursor and iv.start - cursor >= min_length:
                free.append(Interval(cursor, min(iv.start, day_end)))
            cursor = max(cursor, iv.end)
        if day_end - cursor >= min_length:
            free.append(Interval(cursor, day_end))
        return free


def min_rooms(intervals: list[Interval]) -> int:
    """Classic: sort by start, keep a min-heap of end times of rooms in use."""
    ends: list[datetime] = []
    for iv in sorted(intervals):
        if ends and ends[0] <= iv.start:
            heapq.heapreplace(ends, iv.end)       # reuse the room that frees up earliest
        else:
            heapq.heappush(ends, iv.end)
    return len(ends)


def main() -> None:
    day = datetime(2026, 12, 7)
    at = lambda h, m=0: day.replace(hour=h, minute=m)

    notifier = ConsoleNotifier()
    s = Scheduler([Room("Huddle", 3), Room("Board", 12), Room("Focus", 2)], [notifier])

    m1 = s.book("Standup", "asha", {"ravi"}, Interval(at(9), at(9, 30)))
    print("standup ->", m1.room)                                    # Focus (smallest that fits 2)
    m2 = s.book("Design review", "ravi", {"li", "meera", "sam"}, Interval(at(10), at(11)))
    print("design ->", m2.room)                                     # Board (4 people)

    for args in [("Overlap", "asha", {"ravi"}, Interval(at(9, 15), at(9, 45))),
                 ("Taken room", "omar", set(), Interval(at(10, 30), at(11)), "Board")]:
        try:
            s.book(*args)
        except SchedulingError as e:
            print("rejected:", e)

    print("common free (asha, ravi, li):")
    for iv in s.free_slots(["asha", "ravi", "li"], at(9), at(13), timedelta(minutes=30)):
        print(f"  {iv.start:%H:%M}-{iv.end:%H:%M}")

    s.cancel(m2.id, by="ravi")
    print("after cancel, Board free 10-11?", s.rooms["Board"].is_free(Interval(at(10), at(11))))
    print("notifications sent:", len(notifier.sent), "| last:", notifier.sent[-1])

    meetings = [Interval(at(9), at(10)), Interval(at(9, 30), at(11)), Interval(at(10), at(10, 30)),
                Interval(at(10, 15), at(12)), Interval(at(11), at(11, 30))]
    print("min rooms needed:", min_rooms(meetings))


if __name__ == "__main__":
    main()
```

Output:

```
standup -> Focus
design -> Board
rejected: busy participants: asha, ravi
rejected: room Board is taken
common free (asha, ravi, li):
  09:30-10:00
  11:00-13:00
after cancel, Board free 10-11? True
notifications sent: 10 | last: to sam: 'Design review' was cancelled
min rooms needed: 3
```

## Design decisions
- **Half-open intervals** `[start, end)`: a 9:00–10:00 meeting doesn't conflict with 10:00–11:00.
- **Sorted bookings + `bisect`** per room: overlap check looks at only two neighbors, O(log n).
- **One lock around check-and-book**: prevents two concurrent requests from both seeing the room free. In a database, use an exclusion constraint (Postgres `EXCLUDE USING gist (room WITH =, during WITH &&)`) so the DB rejects overlaps atomically.
- **Notifications outside the lock**: slow email sending must not block other bookings.
- **Room choice as a policy** (`_pick_room`): smallest-fit by default; easily replaced by "closest to organizer's floor".

## Follow-up questions
- **Recurring meetings?** Store an RRULE (`dateutil.rrule`), expand occurrences in a window, check each for conflicts; allow exceptions per occurrence.
- **Time zones?** Store UTC (`datetime` with `tzinfo`), display in each user's zone.
- **Scale (Google Calendar)?** Partition calendars by user ID, cache free/busy, use the HLD guide's design.
- **RSVP?** Per-participant status (accepted/declined/tentative) on the meeting.
