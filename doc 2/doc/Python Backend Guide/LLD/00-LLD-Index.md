# Low-Level Design (LLD) in Python — Method and Index

LLD rounds (also called *object-oriented design* or *machine coding*) give you 45–90 minutes to turn a vague
problem ("design a parking lot") into clean, working, extensible code. Unlike HLD, **the language matters**, so
every problem here is solved in complete, runnable Python.

Prerequisites: Chapters [04 (Classes)](../04-Classes-OOP.md), [06 (Functions)](../06-Functions-Decorators-Typing.md),
[08 (Concurrency)](../08-Concurrency.md), and [17 (Design Patterns)](../17-Design-Patterns.md).

---

## The method (use it every time)

### 1. Clarify requirements (3–5 min)
Ask, then write down a short list:
- **Functional**: what must it do? ("park/unpark, multiple floors, vehicle types, fee by hour")
- **Out of scope**: what won't you build? ("no payments UI, no persistence")
- **Constraints**: concurrency? scale? extensibility points the interviewer cares about?

### 2. Identify entities (nouns) and behaviors (verbs) (5 min)
Nouns become classes or dataclasses; verbs become methods. Find the **enums** (types, statuses).

### 3. Define relationships and responsibilities (5 min)
Who **has** whom (composition)? Who **is** a kind of whom (inheritance — use sparingly)? Which class
owns which decision? Draw a quick class diagram.

### 4. Pick patterns where they remove real complexity
| Smell | Pattern |
|---|---|
| Different algorithms for the same job (pricing, matching, assignment) | **Strategy** |
| Object behaves differently by status (vending machine, ATM, order) | **State** |
| Many components must react to an event | **Observer** |
| Need to create one of several types | **Factory** |
| One shared coordinator (lot, exchange) | inject a single instance (Singleton only if asked) |
| Operations that can be queued/undone | **Command** |
| Request passes through checks | **Chain of Responsibility** |

### 5. Write code: interfaces first, then the happy path, then edge cases (25–40 min)
- Enums and dataclasses for data, Protocols/ABCs for extension points.
- A thin **service/manager** class as the entry point.
- Validate inputs and raise **domain exceptions**.
- Make shared state **thread-safe** if the problem involves concurrent users (booking, inventory, parking).

### 6. Demo and discuss (5 min)
A `main()` that walks through a scenario. Then talk about: extensibility, concurrency, persistence, testing.

---

## Python conventions used in these solutions

- `@dataclass` for entities, `Enum` / `StrEnum` for fixed sets, `Protocol`/`ABC` for extension points.
- Type hints everywhere; Python 3.12+.
- `threading.Lock` where concurrent access matters (booking seats, allocating spots).
- Domain exceptions (`class SpotUnavailable(Exception)`) instead of returning `None` for errors.
- Every file ends with a runnable demo: copy the code block into `main.py` and run `python main.py`.

---

## Problems

### From the HLD guide's Part 3 (each file names the matching PDF)

| # | Problem | Matching PDF in `Part 3/` | Key patterns / ideas |
|---|---|---|---|
| 03 | [Elevator System](03-Elevator-System.md) | 14. Elevator System | State, Strategy (scheduling: SCAN/LOOK), Observer |
| 04 | [ATM](04-ATM.md) | 10. Design ATM | State, Chain of Responsibility (cash dispenser) |
| 05 | [Splitwise](05-Splitwise.md) | 35. Splitwise | Strategy (equal/exact/percent splits), debt simplification (heap) |
| 06 | [Snake and Ladder](06-Snake-and-Ladder.md) | 32. Snake and Ladder Game | game loop, dice Strategy, board entities |
| 08 | [Chess](08-Chess.md) | 7. Chess Game | polymorphic pieces, move validation, check detection |
| 09 | [Meeting Scheduler](09-Meeting-Scheduler.md) | 21. Meeting Scheduler | interval overlap, room allocation (heap), Observer for invites |
| 10 | [Hotel Reservation](10-Hotel-Reservation.md) | 4. Build Hotel Reservation System | per-night availability, hold → confirm, pricing rules, cancellation policy |
| 11 | [Car Rental](11-Car-Rental.md) | 5. Car Rental System | reservation windows, one-way returns, itemised invoice |
| 12 | [Airline Management](12-Airline-Management.md) | 2. Airline Management System | seat maps, all-or-nothing group booking, Observer for delays |
| 15 | [Inventory Management](15-Inventory-Management.md) | 17. Inventory Management System | on-hand vs reserved, allocation Strategy, ledger replay |
| 16 | [Online Stock Brokerage](16-Online-Stock-Brokerage.md) | 26. Online stock brokerage System, 37. Stock Exchange System | matching engine (price-time priority heaps), blocked funds |
| 18 | [Logger](18-Logger.md) | 20. Logging System | Chain of Responsibility (logger tree), Strategy (formatters), async sink |
| 20 | [Stack Overflow](20-Stack-Overflow.md) | 36. Stack OverFlow, 40. Typeahead | votes, reputation, badges (Observer), Trie autocomplete |
| 21 | [BlackJack](21-BlackJack.md) | 3. BlackJack | shoe, soft-ace scoring, player Strategy, simulation |
| 22 | [Cab Booking (Uber LLD)](22-Cab-Booking.md) | 41. UBER | grid spatial index, offer/decline matching, surge, trip State |
| 24 | [Rate Limiter](24-Rate-Limiter.md) | 28. Rate Limiter | 5 algorithms behind one interface, rules, decorator |
| 25 | [Task Scheduler](25-Task-Scheduler.md) | 18. Job Scheduling System | heap + dispatcher + worker pool, retries/backoff, lazy cancel |

The PDFs above cover the **high-level** (scale) side; the Python files cover the **object-level** design and code.
Other Part 3 PDFs (Twitter, YouTube, WhatsApp, URL shortener, payment system, and so on) are pure HLD and are listed in
the main [README](../README.md#language-neutral-material-not-converted-to-python).

### Other frequently asked LLD problems (no dedicated PDF)

| # | Problem | Key patterns / ideas |
|---|---|---|
| 01 | [Parking Lot](01-Parking-Lot.md) | Strategy (spot allocation, pricing), Factory, thread safety |
| 02 | [Vending Machine](02-Vending-Machine.md) | State pattern, change-making |
| 07 | [Tic-Tac-Toe](07-Tic-Tac-Toe.md) | O(1) win detection, N×N board |
| 13 | [Movie Ticket Booking (BookMyShow)](13-Movie-Ticket-Booking.md) | seat locks with expiry, per-show locking, payments |
| 14 | [Library Management](14-Library-Management.md) | books vs copies, loans, fines, reservation queue |
| 17 | [LRU Cache](17-LRU-Cache.md) | hash map + doubly linked list, TTL, LFU variant, thread safety |
| 19 | [Pub-Sub / Message Queue](19-Pub-Sub.md) | partitions, consumer groups, offsets, DLQ, retention |
| 23 | [Food Delivery (Swiggy/Zomato LLD)](23-Food-Delivery.md) | order State with actor checks, assignment Strategy, event bus |

A **Typeahead / Trie** LLD is covered inside [Stack Overflow](20-Stack-Overflow.md) (tag autocomplete).

---

## Suggested order

1. Warm-up: Tic-Tac-Toe, LRU Cache, Rate Limiter, Logger
2. Classic OOP: Parking Lot, Vending Machine, Library, Snake and Ladder
3. Booking/concurrency: Movie Tickets, Hotel, Airline, Car Rental, Meeting Scheduler
4. Algorithms + design: Elevator, Splitwise, Stock Brokerage, Chess, BlackJack
5. Systems flavor: Pub-Sub, Task Scheduler, Cab Booking, Food Delivery, Inventory, Stack Overflow, ATM

For each one: read the requirements, **try it yourself for 45 minutes**, then compare with the solution.

---

## LLD interview checklist

- [ ] Asked clarifying questions and wrote down scope.
- [ ] Listed entities, enums, relationships before coding.
- [ ] Used composition over inheritance; inheritance only for true "is-a".
- [ ] Extension points behind Strategy/Protocol (new vehicle type, new pricing, new split type).
- [ ] Shared mutable state protected (locks) where users act concurrently.
- [ ] Domain exceptions with clear messages.
- [ ] Demo runs end to end.
- [ ] Can explain how to add persistence (repository), an API layer (FastAPI), and tests.
