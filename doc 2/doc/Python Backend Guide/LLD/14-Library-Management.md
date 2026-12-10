# LLD 14 — Library Management System

*Common interview question; no dedicated PDF in the HLD guide.*

## Requirements
- Catalogue of **books** (ISBN, title, author, subject) with multiple physical **copies** (barcode).
- **Search** by title, author, subject.
- **Members** borrow copies: max 5 at a time, 14-day loan, renew once if nobody reserved it.
- **Return** computes a fine (₹10/day late, capped at ₹500); members with unpaid fines over ₹100 can't borrow.
- **Reserve** a book when all copies are out; when a copy is returned, the first person in the queue gets it held for them and is **notified**.
- Librarians add/remove copies; a lost copy is charged at book price.

## Entities
| Entity | Responsibility |
|---|---|
| `Book` | ISBN, metadata, price |
| `BookCopy` | barcode, book, status (AVAILABLE, LOANED, ON_HOLD, LOST) |
| `Member` | id, name, active loans, fines |
| `Loan` | copy, member, issued, due, returned, renewals |
| `Catalog` | indexes for search |
| `ReservationQueue` | FIFO per ISBN |
| `FinePolicy` | Strategy for fines |
| `Library` | facade: checkout, renew, return, reserve, report lost |

Patterns: **Facade**, **Strategy** (fine policy, loan rules per member type), **Observer** (hold notifications),
inverted-index **Catalog**.

## Code

```python
from __future__ import annotations

import itertools
from collections import defaultdict, deque
from dataclasses import dataclass, field
from datetime import date, timedelta
from enum import Enum
from typing import Callable


class LibraryError(Exception): ...


class CopyStatus(Enum):
    AVAILABLE = "available"
    LOANED = "loaned"
    ON_HOLD = "on_hold"
    LOST = "lost"


@dataclass(frozen=True)
class Book:
    isbn: str
    title: str
    author: str
    subject: str
    price: int


@dataclass
class BookCopy:
    barcode: str
    book: Book
    status: CopyStatus = CopyStatus.AVAILABLE
    held_for: str | None = None


@dataclass
class Member:
    id: str
    name: str
    max_loans: int = 5
    fines_due: int = 0
    loans: dict[str, Loan] = field(default_factory=dict)        # barcode -> loan


@dataclass
class Loan:
    id: int
    copy: BookCopy
    member: Member
    issued: date
    due: date
    renewals: int = 0
    returned: date | None = None


class FinePolicy:
    def __init__(self, per_day: int = 10, cap: int = 500):
        self.per_day, self.cap = per_day, cap

    def fine(self, due: date, returned: date) -> int:
        return min(max(0, (returned - due).days) * self.per_day, self.cap)


class Catalog:
    """Inverted index: lowercase word -> set of ISBNs."""
    def __init__(self) -> None:
        self.books: dict[str, Book] = {}
        self._index: dict[str, set[str]] = defaultdict(set)

    def add(self, book: Book) -> None:
        self.books[book.isbn] = book
        for text in (book.title, book.author, book.subject):
            for word in text.lower().split():
                self._index[word].add(book.isbn)

    def search(self, query: str) -> list[str]:
        words = query.lower().split()
        if not words:
            return []
        hits = set.intersection(*(self._index.get(w, set()) for w in words))
        return sorted(self.books[i].title for i in hits)


class Library:
    LOAN_DAYS = 14
    MAX_RENEWALS = 1
    FINE_BLOCK = 100

    def __init__(self, notify: Callable[[Member, str], None], fines: FinePolicy | None = None):
        self.catalog = Catalog()
        self.copies: dict[str, BookCopy] = {}
        self.members: dict[str, Member] = {}
        self.queues: dict[str, deque[str]] = defaultdict(deque)        # isbn -> member ids
        self.fines = fines or FinePolicy()
        self.notify = notify
        self._ids = itertools.count(1)

    # ---- admin ----
    def add_book(self, book: Book, barcodes: list[str]) -> None:
        self.catalog.add(book)
        for bc in barcodes:
            self.copies[bc] = BookCopy(bc, book)

    def add_member(self, m: Member) -> None:
        self.members[m.id] = m

    def available(self, isbn: str) -> int:
        return sum(1 for c in self.copies.values() if c.book.isbn == isbn and c.status is CopyStatus.AVAILABLE)

    # ---- member actions ----
    def checkout(self, member_id: str, barcode: str, today: date) -> Loan:
        m, c = self.members[member_id], self.copies[barcode]
        if m.fines_due > self.FINE_BLOCK:
            raise LibraryError(f"{m.name} owes ₹{m.fines_due}; pay fines first")
        if len(m.loans) >= m.max_loans:
            raise LibraryError(f"{m.name} already has {m.max_loans} books")
        if c.status is CopyStatus.ON_HOLD and c.held_for != member_id:
            raise LibraryError(f"{barcode} is on hold for someone else")
        if c.status not in (CopyStatus.AVAILABLE, CopyStatus.ON_HOLD):
            raise LibraryError(f"{barcode} is {c.status.value}")
        c.status, c.held_for = CopyStatus.LOANED, None
        q = self.queues[c.book.isbn]
        if member_id in q:
            q.remove(member_id)
        loan = Loan(next(self._ids), c, m, today, today + timedelta(days=self.LOAN_DAYS))
        m.loans[barcode] = loan
        return loan

    def renew(self, member_id: str, barcode: str, today: date) -> date:
        loan = self.members[member_id].loans[barcode]
        if loan.renewals >= self.MAX_RENEWALS:
            raise LibraryError("renewal limit reached")
        if self.queues[loan.copy.book.isbn]:
            raise LibraryError("someone has reserved this book")
        if today > loan.due:
            raise LibraryError("overdue books can't be renewed; return it")
        loan.renewals += 1
        loan.due += timedelta(days=self.LOAN_DAYS)
        return loan.due

    def return_copy(self, barcode: str, today: date) -> int:
        c = self.copies[barcode]
        loan = next((l for m in self.members.values() for bc, l in m.loans.items() if bc == barcode), None)
        if loan is None:
            raise LibraryError(f"{barcode} is not on loan")
        fine = self.fines.fine(loan.due, today)
        loan.returned = today
        loan.member.fines_due += fine
        del loan.member.loans[barcode]
        self._hand_to_next(c)
        return fine

    def reserve(self, member_id: str, isbn: str) -> int:
        if self.available(isbn):
            raise LibraryError("a copy is available — just borrow it")
        q = self.queues[isbn]
        if member_id not in q:
            q.append(member_id)
        return list(q).index(member_id) + 1

    def report_lost(self, member_id: str, barcode: str) -> int:
        m = self.members[member_id]
        loan = m.loans.pop(barcode)
        loan.copy.status = CopyStatus.LOST
        m.fines_due += loan.copy.book.price
        return loan.copy.book.price

    def pay(self, member_id: str, amount: int) -> int:
        m = self.members[member_id]
        m.fines_due = max(0, m.fines_due - amount)
        return m.fines_due

    def _hand_to_next(self, c: BookCopy) -> None:
        q = self.queues[c.book.isbn]
        if q:
            nxt = q[0]
            c.status, c.held_for = CopyStatus.ON_HOLD, nxt
            self.notify(self.members[nxt], f"'{c.book.title}' ({c.barcode}) is ready for pickup")
        else:
            c.status = CopyStatus.AVAILABLE


def main() -> None:
    inbox: list[str] = []
    lib = Library(notify=lambda m, msg: inbox.append(f"to {m.name}: {msg}"))
    lib.add_book(Book("111", "Designing Data Intensive Applications", "Martin Kleppmann", "databases", 3200), ["D1", "D2"])
    lib.add_book(Book("222", "Fluent Python", "Luciano Ramalho", "python", 2800), ["F1"])
    lib.add_book(Book("333", "Python Cookbook", "David Beazley", "python", 2500), ["C1"])
    for mid, name in [("m1", "Asha"), ("m2", "Ravi"), ("m3", "Meera")]:
        lib.add_member(Member(mid, name))

    print("search 'python':", lib.catalog.search("python"))
    print("search 'fluent python':", lib.catalog.search("fluent python"))

    d0 = date(2026, 12, 1)
    l1 = lib.checkout("m1", "F1", d0)
    print("asha borrowed Fluent Python, due", l1.due)
    print("ravi reserves it, queue position", lib.reserve("m2", "222"))
    try:
        lib.renew("m1", "F1", d0 + timedelta(days=10))
    except LibraryError as e:
        print("asha renew:", e)
    try:
        lib.checkout("m3", "F1", d0)
    except LibraryError as e:
        print("meera:", e)

    fine = lib.return_copy("F1", d0 + timedelta(days=20))
    print(f"asha returned 6 days late, fine ₹{fine}")
    print("inbox:", inbox[-1])
    try:
        lib.checkout("m3", "F1", d0 + timedelta(days=20))
    except LibraryError as e:
        print("meera:", e)
    lib.checkout("m2", "F1", d0 + timedelta(days=21))
    print("ravi picked up his hold")

    l2 = lib.checkout("m3", "D1", d0)
    print("meera renews DDIA, new due:", lib.renew("m3", "D1", d0 + timedelta(days=13)))
    try:
        lib.renew("m3", "D1", d0 + timedelta(days=20))
    except LibraryError as e:
        print("meera second renew:", e)

    print("meera loses DDIA, charged ₹", lib.report_lost("m3", "D1"))
    try:
        lib.checkout("m3", "C1", d0 + timedelta(days=30))
    except LibraryError as e:
        print("meera:", e)
    print("meera pays 3200, still owes ₹", lib.pay("m3", 3200))
    lib.checkout("m3", "C1", d0 + timedelta(days=30))
    print("DDIA copies available:", lib.available("111"))


if __name__ == "__main__":
    main()
```

Output:

```
search 'python': ['Fluent Python', 'Python Cookbook']
search 'fluent python': ['Fluent Python']
asha borrowed Fluent Python, due 2026-12-15
ravi reserves it, queue position 1
asha renew: someone has reserved this book
meera: F1 is loaned
asha returned 6 days late, fine ₹60
inbox: to Ravi: 'Fluent Python' (F1) is ready for pickup
meera: F1 is on hold for someone else
ravi picked up his hold
meera renews DDIA, new due: 2026-12-29
meera second renew: renewal limit reached
meera loses DDIA, charged ₹ 3200
meera: Meera owes ₹3200; pay fines first
meera pays 3200, still owes ₹ 0
DDIA copies available: 1
```

## Design decisions
- **Book vs BookCopy**: metadata once, physical items many — the classic catalogue split.
- **Reservation queue per ISBN** (not per copy): whichever copy comes back first goes to the head of the queue and becomes ON_HOLD for that member only.
- **Inverted index** gives AND-search over title/author/subject words in O(result) time; a real system uses Postgres full-text or Elasticsearch.
- **Rules as constants/strategies** (`LOAN_DAYS`, `FinePolicy`) so student vs faculty members can get different limits.

## Follow-up questions
- **Hold expiry** (member never picks up)? Store `hold_until`; a daily job passes the copy to the next in queue.
- **Due-date reminders**? Daily job scans loans due tomorrow → notification (Observer).
- **Multiple branches** and inter-library transfer? Copy gets a `branch` field; a hold may trigger a transfer request.
- **Concurrency**: two librarians checking out the same copy — guard `checkout` with a lock or a DB `UPDATE copies SET status='loaned' WHERE barcode=? AND status='available'` and check affected rows.
