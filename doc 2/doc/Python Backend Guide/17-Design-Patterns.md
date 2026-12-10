# Chapter 17 — Design Patterns

## What you'll learn
- SOLID principles with Python examples
- Creational patterns: Singleton (and why modules usually replace it), Factory, Builder, Prototype
- Structural patterns: Adapter, Decorator, Facade, Proxy, Composite
- Behavioral patterns: Strategy, Observer, Command, State, Chain of Responsibility, Template Method, Iterator
- Backend patterns: Repository, Unit of Work, Service Layer, Dependency Injection, Retry, Circuit Breaker, Outbox
- Which patterns Python makes unnecessary

Design patterns are named solutions to recurring problems. Python has first-class functions, duck typing,
and decorators, so many Gang-of-Four patterns become a few lines, or vanish. Know the names (interviewers use them),
and implement them the Pythonic way.

These patterns are used heavily in the [LLD problems](LLD/00-LLD-Index.md).

---

## 1. SOLID

| Principle | Meaning | Python smell it prevents |
|---|---|---|
| **S**ingle Responsibility | one reason to change | a `UserService` that also sends emails and builds PDFs |
| **O**pen/Closed | extend without modifying | a growing `if payment_type == ...` chain |
| **L**iskov Substitution | subclasses usable wherever the parent is | a `ReadOnlyList(list)` that raises on `append` |
| **I**nterface Segregation | small, focused interfaces | a `Repository` Protocol with 30 methods |
| **D**ependency Inversion | depend on abstractions, inject concretes | `OrderService` creating `StripeClient()` inside itself |

Open/closed + dependency inversion in practice:

```python
from typing import Protocol

class PaymentMethod(Protocol):
    def pay(self, cents: int) -> str: ...

class Card:
    def pay(self, cents: int) -> str: return f"card charged {cents}"

class Upi:
    def pay(self, cents: int) -> str: return f"upi paid {cents}"

class Checkout:
    def __init__(self, method: PaymentMethod):      # injected; Checkout never changes for new methods
        self.method = method
    def complete(self, cents: int) -> str:
        return self.method.pay(cents)

print(Checkout(Upi()).complete(500))
```

Also: **DRY** (don't repeat yourself), **KISS**, **YAGNI** (you aren't gonna need it), **composition over inheritance**.

---

## 2. Creational patterns

### Singleton

One shared instance. In Python, **a module is already a singleton**: it's imported once and cached in `sys.modules`.

```python
# settings.py
class _Settings:
    def __init__(self):
        self.db_url = "postgresql://..."
settings = _Settings()          # everyone does: from settings import settings
```

Or cache a factory:

```python
from functools import cache

@cache
def get_settings() -> _Settings:
    return _Settings()
```

If you really need a class-enforced singleton (interviews ask), with thread safety:

```python
import threading

class Singleton:
    _instance = None
    _lock = threading.Lock()

    def __new__(cls, *args, **kwargs):
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:          # double-checked locking
                    cls._instance = super().__new__(cls)
        return cls._instance

print(Singleton() is Singleton())   # True
```

Downsides: hidden global state, hard to test. Prefer creating one instance at startup and injecting it.

### Factory

Create objects without the caller knowing the concrete class. In Python, a dict of classes or functions is enough:

```python
class EmailSender:
    def send(self, to, msg): return f"email to {to}: {msg}"

class SmsSender:
    def send(self, to, msg): return f"sms to {to}: {msg}"

class PushSender:
    def send(self, to, msg): return f"push to {to}: {msg}"

SENDERS = {"email": EmailSender, "sms": SmsSender, "push": PushSender}

def make_sender(channel: str):
    try:
        return SENDERS[channel]()
    except KeyError:
        raise ValueError(f"unknown channel {channel}") from None

print(make_sender("sms").send("+91999", "OTP 1234"))
```

Classmethod factories are the other common form: `datetime.fromisoformat(...)`, `User.from_row(row)`.

### Builder

Construct complex objects step by step. Keyword arguments and dataclasses remove most of the need,
but builders still help for query builders and fluent APIs:

```python
class QueryBuilder:
    def __init__(self, table: str):
        self._table, self._where, self._params, self._order, self._limit = table, [], [], None, None

    def where(self, clause: str, *params) -> "QueryBuilder":
        self._where.append(clause); self._params.extend(params); return self

    def order_by(self, col: str) -> "QueryBuilder":
        self._order = col; return self

    def limit(self, n: int) -> "QueryBuilder":
        self._limit = n; return self

    def build(self) -> tuple[str, list]:
        sql = f"SELECT * FROM {self._table}"
        if self._where: sql += " WHERE " + " AND ".join(self._where)
        if self._order: sql += f" ORDER BY {self._order}"
        if self._limit: sql += f" LIMIT {self._limit}"
        return sql, self._params

print(QueryBuilder("orders").where("user_id = ?", 42).where("status = ?", "paid")
      .order_by("created_at DESC").limit(20).build())
```

(SQLAlchemy's `select(...).where(...).order_by(...)` is a builder.)

### Prototype

Clone an existing object: `copy.copy` / `copy.deepcopy`, or `dataclasses.replace(obj, field=new)`.

---

## 3. Structural patterns

### Adapter: make an incompatible interface fit

```python
class LegacyPaymentGateway:                    # third-party, can't change it
    def make_payment(self, amount_rupees: float, card_no: str) -> dict:
        return {"ok": True, "ref": "LG-1"}

class LegacyGatewayAdapter:                    # satisfies our PaymentMethod protocol
    def __init__(self, gateway: LegacyPaymentGateway, card_no: str):
        self.gateway, self.card_no = gateway, card_no
    def pay(self, cents: int) -> str:
        result = self.gateway.make_payment(cents / 100, self.card_no)
        return result["ref"]

print(Checkout(LegacyGatewayAdapter(LegacyPaymentGateway(), "4111")).complete(1000))
```

### Decorator (the pattern)

Wrap an object to add behavior without changing it. Python's function decorators (Chapter 06) cover the
function case; for objects, wrap and delegate:

```python
class CachingRepo:
    def __init__(self, inner):
        self.inner, self.cache = inner, {}
    def get(self, id):
        if id not in self.cache:
            self.cache[id] = self.inner.get(id)
        return self.cache[id]
    def __getattr__(self, name):              # delegate everything else
        return getattr(self.inner, name)
```

### Facade: one simple interface over a complex subsystem

```python
class CheckoutFacade:
    def __init__(self, inventory, payments, shipping, notifier):
        self.inventory, self.payments, self.shipping, self.notifier = inventory, payments, shipping, notifier

    def place_order(self, user, cart) -> str:
        self.inventory.reserve(cart)
        txn = self.payments.charge(user, cart.total)
        tracking = self.shipping.schedule(user.address, cart)
        self.notifier.send(user, f"Order placed, tracking {tracking}")
        return txn
```

### Proxy: control access to an object (lazy loading, caching, access control, remote calls)

```python
class LazyReport:
    def __init__(self, loader):
        self._loader, self._data = loader, None
    @property
    def data(self):
        if self._data is None:
            self._data = self._loader()        # load only when first used
        return self._data
```

### Composite: treat a group like a single item

```python
from dataclasses import dataclass, field

@dataclass
class Item:
    name: str
    price: int
    def total(self) -> int: return self.price

@dataclass
class Bundle:
    name: str
    children: list = field(default_factory=list)
    discount: float = 0.0
    def total(self) -> int:
        return int(sum(c.total() for c in self.children) * (1 - self.discount))

combo = Bundle("combo", [Item("burger", 200), Item("fries", 100), Bundle("drinks", [Item("cola", 50)])], 0.1)
print(combo.total())    # 315
```

---

## 4. Behavioral patterns

### Strategy: swap algorithms at runtime

With first-class functions, a strategy can just be a function:

```python
from typing import Callable

Pricing = Callable[[int], int]

def regular(cents: int) -> int: return cents
def festive(cents: int) -> int: return int(cents * 0.8)
def member(cents: int) -> int: return max(cents - 5000, 0)

def checkout_total(cart_cents: int, strategy: Pricing = regular) -> int:
    return strategy(cart_cents)

print(checkout_total(10_000, festive), checkout_total(10_000, member))   # 8000 5000
```

Use classes when the strategy has state or several methods.

### Observer: notify subscribers when something happens

```python
from collections import defaultdict
from typing import Callable

class EventBus:
    def __init__(self):
        self._subs: dict[str, list[Callable[[dict], None]]] = defaultdict(list)

    def subscribe(self, event: str, handler: Callable[[dict], None]) -> None:
        self._subs[event].append(handler)

    def publish(self, event: str, payload: dict) -> None:
        for handler in self._subs[event]:
            try:
                handler(payload)
            except Exception as e:            # one bad subscriber must not break the others
                print(f"handler failed: {e}")

bus = EventBus()
bus.subscribe("order.paid", lambda p: print("send receipt for", p["id"]))
bus.subscribe("order.paid", lambda p: print("update analytics for", p["id"]))
bus.publish("order.paid", {"id": 7})
```

Across services this becomes a message broker (Kafka, RabbitMQ, Redis Streams) — the same idea, durable.

### Command: wrap a request as an object (queue it, log it, undo it)

```python
from dataclasses import dataclass

class TextEditor:
    def __init__(self): self.text, self.history = "", []
    def run(self, cmd): cmd.execute(self); self.history.append(cmd)
    def undo(self):
        if self.history: self.history.pop().undo(self)

@dataclass
class Append:
    s: str
    def execute(self, ed): ed.text += self.s
    def undo(self, ed): ed.text = ed.text[: -len(self.s)]

ed = TextEditor()
ed.run(Append("hello ")); ed.run(Append("world"))
ed.undo()
print(repr(ed.text))   # 'hello '
```

Job queues (Celery tasks) are commands serialized and sent to workers.

### State: behavior depends on the current state

```python
class InvalidTransition(Exception): pass

class Order:
    TRANSITIONS = {
        "created":   {"pay": "paid", "cancel": "cancelled"},
        "paid":      {"ship": "shipped", "refund": "refunded"},
        "shipped":   {"deliver": "delivered"},
        "delivered": {}, "cancelled": {}, "refunded": {},
    }

    def __init__(self): self.state = "created"

    def apply(self, action: str) -> None:
        nxt = self.TRANSITIONS[self.state].get(action)
        if nxt is None:
            raise InvalidTransition(f"cannot {action} when {self.state}")
        self.state = nxt

o = Order(); o.apply("pay"); o.apply("ship")
print(o.state)          # shipped
o.apply("cancel")       # InvalidTransition: cannot cancel when shipped
```

A transition table is often clearer than one class per state. The class-per-state version appears in the
Vending Machine and ATM LLD problems.

### Chain of Responsibility: pass a request along handlers (middleware!)

```python
from typing import Callable

Handler = Callable[[dict], dict]
Middleware = Callable[[dict, Handler], dict]

def auth(req: dict, nxt: Handler) -> dict:
    if not req.get("token"):
        return {"status": 401}
    return nxt(req)

def logging_mw(req: dict, nxt: Handler) -> dict:
    print("->", req["path"]); resp = nxt(req); print("<-", resp["status"]); return resp

def build_chain(middlewares: list[Middleware], endpoint: Handler) -> Handler:
    handler = endpoint
    for mw in reversed(middlewares):
        handler = (lambda m, n: lambda r: m(r, n))(mw, handler)
    return handler

app = build_chain([logging_mw, auth], lambda r: {"status": 200})
print(app({"path": "/orders", "token": "x"}))
```

### Template Method: fixed algorithm skeleton, customizable steps

```python
from abc import ABC, abstractmethod

class ReportExporter(ABC):
    def export(self, rows: list[dict]) -> str:       # the template
        return self.header() + "".join(self.row(r) for r in rows) + self.footer()
    @abstractmethod
    def row(self, r: dict) -> str: ...
    def header(self) -> str: return ""
    def footer(self) -> str: return ""

class CsvExporter(ReportExporter):
    def header(self): return "id,amount\n"
    def row(self, r): return f"{r['id']},{r['amount']}\n"
```

### Iterator

Built into the language: implement `__iter__` / `__next__`, or just write a generator (Chapter 06).

---

## 5. Backend architecture patterns

### Repository: hide storage behind a collection-like interface

```python
from dataclasses import dataclass
from typing import Protocol

@dataclass
class User:
    id: int
    email: str

class UserRepository(Protocol):
    def get(self, user_id: int) -> User | None: ...
    def add(self, user: User) -> None: ...

class InMemoryUserRepository:
    def __init__(self): self._users: dict[int, User] = {}
    def get(self, user_id): return self._users.get(user_id)
    def add(self, user): self._users[user.id] = user

class SqlUserRepository:
    def __init__(self, session): self.session = session
    def get(self, user_id): ...          # SQLAlchemy queries
    def add(self, user): ...
```

Business logic depends on `UserRepository`; tests use the in-memory one.

### Unit of Work: one transaction around a business operation

```python
class UnitOfWork:
    def __init__(self, session_factory):
        self.session_factory = session_factory
    def __enter__(self):
        self.session = self.session_factory()
        self.users = SqlUserRepository(self.session)
        return self
    def __exit__(self, exc_type, *_):
        if exc_type: self.session.rollback()
        else: self.session.commit()
        self.session.close()

# with UnitOfWork(SessionLocal) as uow:
#     uow.users.add(User(1, "a@x.com"))
```

SQLAlchemy's `Session` already is a unit of work; this wrapper just makes it explicit and testable.

### Service layer

HTTP handlers stay thin: parse input → call a service → format the output. Services hold business rules and
know nothing about HTTP. This is the "clean/hexagonal architecture" idea (Chapter 18).

### Dependency Injection

Pass dependencies in (constructor parameters, FastAPI `Depends`) instead of creating them inside. Chapter 18 covers it in depth.

### Resilience patterns

- **Retry with backoff + jitter** (Chapter 05).
- **Timeout** on every remote call.
- **Circuit breaker**: stop calling a failing dependency for a while (Chapter 21 implements it).
- **Bulkhead**: separate pools per dependency so one slow service can't use all workers (`asyncio.Semaphore` per dependency).
- **Fallback**: return cached/default data when a dependency fails.

### Transactional Outbox

Problem: you save an order and publish `OrderCreated` to Kafka. If the publish fails after the DB commit (or
vice versa), systems disagree. Solution: in the **same DB transaction**, insert the event into an `outbox`
table; a separate relay process reads the outbox and publishes, marking rows as sent. Consumers must be
idempotent (at-least-once delivery).

### Others to know by name

**CQRS** (separate read and write models), **Event Sourcing** (store events, derive state), **Saga**
(distributed transaction as a sequence of local transactions with compensations), **API Gateway**,
**Sidecar**, **Strangler Fig** (migrate a legacy system piece by piece). Architecture-level details are in
the HLD guide (*Design Patterns.pdf* in Part 1).

---

## 6. Patterns Python makes unnecessary or simpler

| Pattern | Pythonic replacement |
|---|---|
| Singleton | a module-level instance, or `@cache` factory |
| Strategy, Command (simple) | pass a function |
| Iterator | generators |
| Decorator (function) | `@decorator` syntax |
| Factory | dict of classes / `@classmethod` constructors |
| Builder (simple) | keyword arguments with defaults, dataclasses |
| Template Method (simple) | pass functions as hooks |
| Visitor | `match` statements or `functools.singledispatch` |

```python
from functools import singledispatch

@singledispatch
def to_json(obj): raise TypeError(type(obj))

@to_json.register
def _(obj: int): return str(obj)

@to_json.register
def _(obj: list): return "[" + ",".join(to_json(x) for x in obj) + "]"

print(to_json([1, [2, 3]]))   # [1,[2,3]]
```

---

## Common mistakes

- Forcing Java-style class hierarchies (`AbstractPaymentStrategyFactory`) where a function would do.
- Singletons everywhere → hidden global state and untestable code.
- Patterns for their own sake. Start simple; refactor to a pattern when a real need appears.
- Observers that swallow exceptions silently or run slow work synchronously.

---

## Practice

1. Implement a `NotificationService` using Factory (pick sender by channel) + Strategy (retry policy) + Observer (subscribers for `notification.sent`).
2. Model an order lifecycle with the State pattern (transition table) and write tests for every invalid transition.
3. Write a Repository Protocol for products with in-memory and SQLite implementations; run the same test suite against both with a parametrized fixture.
4. Build a middleware chain (Chain of Responsibility) supporting auth, rate limiting, and logging.
5. Implement Undo/Redo for a shopping cart with the Command pattern.

---

## Interview check
- Explain SOLID with examples.
- How do you implement a thread-safe singleton in Python? Why might you avoid singletons?
- Strategy vs State?
- Adapter vs Facade vs Proxy vs Decorator?
- What are the Repository and Unit of Work patterns? Why use them?
- What is the transactional outbox pattern and what problem does it solve?
- Which GoF patterns does Python make unnecessary?

<details>
<summary>Answers</summary>

**Explain SOLID with examples.**
**S**ingle responsibility: one reason to change (separate `ReportBuilder` and `EmailSender`). **O**pen/closed: add behaviour without editing (new `PaymentStrategy` classes). **L**iskov substitution: subclasses must work wherever the base is expected (a `Square` that breaks `Rectangle.set_width` violates it). **I**nterface segregation: small Protocols (`Readable`, not a 20-method `Storage`). **D**ependency inversion: depend on abstractions and inject them (a service takes a `Repository` protocol, not a Postgres class).

**How do you implement a thread-safe singleton in Python? Why might you avoid singletons?**
Simplest: a module-level instance (modules are singletons) or `functools.cache` on a getter function. For a lazily created class instance, use double-checked locking with a `threading.Lock`. Avoid singletons because they're hidden global state: hard to test, to configure differently per test, and to reason about. Prefer dependency injection.

**Strategy vs State?**
Both swap behaviour through composition. In Strategy, the **client** chooses the algorithm (pricing, sorting), and strategies don't know about each other. In State, the **object** changes behaviour as its internal state changes, and states often trigger transitions to other states (order, vending machine).

**Adapter vs Facade vs Proxy vs Decorator?**
Adapter: changes an interface to the one clients expect (wrap a vendor SDK). Facade: a simple interface over a complex subsystem. Proxy: same interface, controls access (lazy loading, caching, auth, remote calls). Decorator: same interface, adds behaviour (logging, retries), and can be stacked.

**What are the Repository and Unit of Work patterns? Why use them?**
Repository: a collection-like interface for loading and saving domain objects that hides SQL and the ORM, so domain logic is testable with an in-memory fake. Unit of Work: tracks changes across repositories in one business operation and commits or rolls them back together as one transaction.

**What is the transactional outbox pattern and what problem does it solve?**
Problem: "update the DB and publish an event" can't be atomic — a crash between the two loses the event or publishes a phantom. Outbox: write the event to an `outbox` table in the **same** transaction as the data, then a relay process publishes outbox rows to the broker and marks them sent (at-least-once, so consumers dedupe).

**Which GoF patterns does Python make unnecessary?**
First-class functions replace Strategy, Command, and Template Method classes. Modules replace Singleton. Generators replace hand-written Iterators. Decorators (`@`) and context managers cover many Decorator/Proxy uses. Keyword arguments and dataclasses often replace Builder. Duck typing reduces the need for Adapter hierarchies.

</details>
