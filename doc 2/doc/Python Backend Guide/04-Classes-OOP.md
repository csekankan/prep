# Chapter 04 — Classes, Dataclasses, Protocols

## What you'll learn
- Classes, objects, `__init__`, and `self`
- Instance vs class attributes, `@property`, `@classmethod`, `@staticmethod`
- Dunder ("magic") methods: `__repr__`, `__eq__`, `__hash__`, `__lt__`, `__len__`...
- Inheritance, `super()`, and the MRO
- Composition over inheritance
- `@dataclass`, `Enum`, abstract base classes, and `Protocol` (duck typing with types)
- `__slots__` for memory

---

## 1. A class is a blueprint

```python
class BankAccount:
    def __init__(self, owner: str, balance: int = 0):  # runs when you create an object
        self.owner = owner           # instance attributes: each object has its own
        self.balance = balance

    def deposit(self, amount: int) -> None:
        if amount <= 0:
            raise ValueError("amount must be positive")
        self.balance += amount

    def __repr__(self) -> str:       # how the object prints in logs and the REPL
        return f"BankAccount(owner={self.owner!r}, balance={self.balance})"


acct = BankAccount("Asha", 100)   # create an object (an "instance")
acct.deposit(50)
print(acct)            # BankAccount(owner='Asha', balance=150)
print(acct.balance)    # 150
```

- `self` is the object the method was called on. `acct.deposit(50)` is really `BankAccount.deposit(acct, 50)`.
- You must write `self` explicitly as the first parameter.
- `!r` in an f-string uses `repr()`, which adds quotes around strings.

---

## 2. Class attributes, properties, class and static methods

```python
class User:
    count = 0                         # class attribute: shared by all instances

    def __init__(self, email: str):
        self._email = email.lower()   # leading _ = "internal, please don't touch"
        User.count += 1

    @property
    def email(self) -> str:           # read like an attribute: user.email
        return self._email

    @email.setter
    def email(self, value: str) -> None:
        if "@" not in value:
            raise ValueError("invalid email")
        self._email = value.lower()

    @classmethod
    def from_dict(cls, data: dict) -> "User":   # alternative constructor
        return cls(data["email"])

    @staticmethod
    def is_valid_email(value: str) -> bool:     # utility; needs neither self nor cls
        return "@" in value


u = User.from_dict({"email": "Asha@Example.com"})
print(u.email, User.count)   # asha@example.com 1
u.email = "new@x.com"        # calls the setter
```

| Kind | First parameter | Use for |
|---|---|---|
| instance method | `self` | behavior that uses the object's data |
| `@classmethod` | `cls` | alternative constructors (`from_dict`, `from_row`) |
| `@staticmethod` | none | helpers that logically belong to the class |
| `@property` | `self` | computed or validated attributes |

⚠️ Mutable class attributes are shared: `class Cart: items = []` gives **every** cart the same list. Create it in `__init__`.

**Private names:** Python has no `private`. `_name` is a convention. `__name` triggers *name mangling*
(becomes `_ClassName__name`), mostly to avoid clashes in subclasses, not for security.

---

## 3. Dunder methods make your objects feel built-in

```python
from functools import total_ordering

@total_ordering                      # fills in <=, >, >= from __eq__ and __lt__
class Money:
    def __init__(self, cents: int, currency: str = "INR"):
        self.cents = cents
        self.currency = currency

    def __repr__(self):  return f"Money({self.cents}, {self.currency!r})"
    def __str__(self):   return f"{self.cents / 100:.2f} {self.currency}"   # print() uses this

    def __eq__(self, other):
        if not isinstance(other, Money):
            return NotImplemented
        return (self.cents, self.currency) == (other.cents, other.currency)

    def __hash__(self):  return hash((self.cents, self.currency))  # needed to use in sets/dict keys

    def __lt__(self, other):
        self._check(other)
        return self.cents < other.cents

    def __add__(self, other):
        self._check(other)
        return Money(self.cents + other.cents, self.currency)

    def __bool__(self):  return self.cents != 0

    def _check(self, other):
        if self.currency != other.currency:
            raise ValueError("currency mismatch")


a, b = Money(1050), Money(250)
print(a + b)              # 13.00 INR
print(a > b, a == Money(1050))  # True True
print(sorted([a, b]))     # [Money(250, 'INR'), Money(1050, 'INR')]
print({a, Money(1050)})   # one element: equal and same hash
```

| Dunder | Triggered by |
|---|---|
| `__init__` | `Cls(...)` |
| `__repr__` / `__str__` | `repr(x)` / `str(x)`, `print(x)` |
| `__eq__`, `__lt__`... | `==`, `<` ... |
| `__hash__` | `hash(x)`, dict keys, sets |
| `__len__`, `__getitem__`, `__contains__`, `__iter__` | `len(x)`, `x[i]`, `in`, `for` |
| `__add__`, `__mul__`... | `+`, `*` ... |
| `__call__` | `x()` |
| `__enter__` / `__exit__` | `with x:` (Chapter 05) |

**Rule:** if you define `__eq__`, define `__hash__` too (or the object becomes unhashable). Objects that are
equal **must** have the same hash.

---

## 4. Inheritance and `super()`

```python
class Notifier:
    def __init__(self, sender: str):
        self.sender = sender

    def send(self, to: str, msg: str) -> str:
        return f"[{self.sender}] to {to}: {msg}"


class SmsNotifier(Notifier):
    def __init__(self, sender: str, max_len: int = 160):
        super().__init__(sender)       # run the parent's __init__
        self.max_len = max_len

    def send(self, to: str, msg: str) -> str:   # override
        return super().send(to, msg[: self.max_len])


n = SmsNotifier("shop", max_len=5)
print(n.send("+91999", "Your order shipped"))  # [shop] to +91999: Your 
print(isinstance(n, Notifier))                 # True
```

### Multiple inheritance and the MRO

Python allows several parents. The **Method Resolution Order** (MRO) decides which method wins; it uses the
C3 algorithm (left to right, children before parents, each class once).

```python
class A:
    def hi(self): return "A"

class B(A):
    def hi(self): return "B" + super().hi()

class C(A):
    def hi(self): return "C" + super().hi()

class D(B, C):
    pass

print(D().hi())                          # BCA
print([k.__name__ for k in D.__mro__])   # ['D', 'B', 'C', 'A', 'object']
```

`super()` means "next class in the MRO", not "my parent". This is how **mixins** (small classes adding one behavior) work.

### Prefer composition

Inheritance couples classes tightly. Most of the time, **have** a thing instead of **being** a thing:

```python
class OrderService:
    def __init__(self, repo, notifier):   # composed from parts; easy to swap in tests
        self.repo = repo
        self.notifier = notifier
```

---

## 5. Dataclasses: classes for data, without boilerplate

```python
from dataclasses import dataclass, field, asdict
from datetime import datetime

@dataclass
class Order:
    id: int
    user_id: int
    items: list[str] = field(default_factory=list)   # safe mutable default
    created_at: datetime = field(default_factory=datetime.now)
    status: str = "pending"

    def total_items(self) -> int:
        return len(self.items)


o = Order(1, 42, ["book"])
print(o)            # Order(id=1, user_id=42, items=['book'], created_at=..., status='pending')
print(o == Order(1, 42, ["book"], o.created_at))  # True: __eq__ generated
print(asdict(o))    # convert to dict (e.g. for JSON)
```

`@dataclass` writes `__init__`, `__repr__`, and `__eq__` for you. Options:

```python
from dataclasses import dataclass

@dataclass(frozen=True, slots=True)   # immutable + hashable + memory-efficient
class Point:
    x: float
    y: float

    def __post_init__(self):          # validation after __init__
        if self.x < 0:
            raise ValueError("x must be >= 0")
```

Use `frozen=True` for value objects (money, coordinates, IDs). In web APIs you'll often use **Pydantic**
models instead (Chapter 10), which also validate and convert input.

---

## 6. Enums

```python
from enum import Enum, StrEnum, auto

class OrderStatus(StrEnum):      # StrEnum (3.11+): members are also strings, great for JSON/DB
    PENDING = auto()             # value "pending"
    PAID = auto()
    SHIPPED = auto()

s = OrderStatus.PAID
print(s, s == "paid", OrderStatus("shipped"))  # paid True shipped
for st in OrderStatus:
    print(st.name, st.value)
```

Use enums instead of loose strings so typos fail loudly.

---

## 7. Abstract base classes and Protocols

### ABC: "subclasses must implement these"

```python
from abc import ABC, abstractmethod

class PaymentGateway(ABC):
    @abstractmethod
    def charge(self, user_id: int, cents: int) -> str: ...

class StripeGateway(PaymentGateway):
    def charge(self, user_id: int, cents: int) -> str:
        return f"stripe-txn-{user_id}-{cents}"

PaymentGateway()   # TypeError: Can't instantiate abstract class
```

### Protocol: duck typing, checked by the type checker

"If it walks like a duck and quacks like a duck, it's a duck." Python doesn't care about class
hierarchy, only that the object has the right methods. `Protocol` lets the type checker verify that without inheritance
(like Go interfaces):

```python
from typing import Protocol

class Cache(Protocol):
    def get(self, key: str) -> str | None: ...
    def set(self, key: str, value: str) -> None: ...

class MemoryCache:                       # does NOT inherit from Cache
    def __init__(self): self._d: dict[str, str] = {}
    def get(self, key): return self._d.get(key)
    def set(self, key, value): self._d[key] = value

def warm_up(cache: Cache) -> None:       # accepts anything with get/set
    cache.set("greeting", "hello")

warm_up(MemoryCache())   # OK for mypy
```

Use **Protocol** for dependencies you want to swap (DB, cache, payment client) — it keeps code testable.
Use **ABC** when you also want to share implementation or force subclasses at runtime.

---

## 8. `__slots__`: smaller objects

By default each object stores its attributes in a `__dict__` (a dict per object). With millions of objects
that adds up.

```python
class Point:
    __slots__ = ("x", "y")      # fixed attributes, no per-object __dict__
    def __init__(self, x, y):
        self.x, self.y = x, y

p = Point(1, 2)
p.z = 3   # AttributeError: 'Point' object has no attribute 'z'
```

Roughly 40–50% less memory per object. `@dataclass(slots=True)` does it for you.

---

## Common mistakes

- Forgetting `self` in method definitions or when accessing attributes.
- Mutable class attributes shared across instances.
- Defining `__eq__` without `__hash__`.
- Deep inheritance trees. Prefer composition and Protocols.
- Writing getters/setters for everything (Java style). Use plain attributes; switch to `@property` only when needed.

---

## Practice

1. Create a frozen dataclass `Money(cents: int, currency: str)` with `__add__` that rejects different currencies.
2. Create a `Shape` ABC with `area()`; implement `Circle` and `Rectangle`; sort a list of shapes by area.
3. Write a `Notifier` Protocol and two classes (`EmailNotifier`, `SlackNotifier`), plus a function that notifies with any of them.
4. Implement a `Stack` class supporting `push`, `pop`, `len(stack)`, `if stack:` and `for x in stack`.

<details>
<summary>Solution (4)</summary>

```python
class Stack:
    def __init__(self):
        self._items: list = []

    def push(self, x) -> None:
        self._items.append(x)

    def pop(self):
        if not self._items:
            raise IndexError("pop from empty stack")
        return self._items.pop()

    def __len__(self) -> int:
        return len(self._items)          # also makes `if stack:` work (len 0 is falsy)

    def __iter__(self):
        return reversed(self._items)     # iterate top to bottom


s = Stack()
for i in range(3):
    s.push(i)
print(len(s), list(s), bool(s))  # 3 [2, 1, 0] True
```
</details>

---

## Interview check
- What is `self`? Why is it explicit?
- `@classmethod` vs `@staticmethod`?
- What is the MRO and how does `super()` use it?
- Why must equal objects have equal hashes?
- `__str__` vs `__repr__`?
- ABC vs Protocol? What is duck typing?
- What does `@dataclass` generate? What does `frozen=True` add?
- What are `__slots__` and when would you use them?

<details>
<summary>Answers</summary>

**What is `self`? Why is it explicit?**
`self` is the instance a method is called on. `obj.method(x)` is really `Class.method(obj, x)`; Python passes the instance explicitly ("explicit is better than implicit"), which also makes it obvious which names are attributes.

**`@classmethod` vs `@staticmethod`?**
`@classmethod` receives the class (`cls`) — used for alternative constructors (`User.from_dict`) that respect subclasses. `@staticmethod` receives nothing — just a function namespaced in the class.

**What is the MRO and how does `super()` use it?**
Method Resolution Order: the linearised order (C3 algorithm) in which Python searches classes for an attribute (`Class.__mro__`). `super()` means "the next class in the MRO of the instance", not "my parent", which is what makes cooperative multiple inheritance work.

**Why must equal objects have equal hashes?**
Dicts and sets find items by hash first, then compare with `==`. If two equal objects had different hashes, they'd land in different buckets and a lookup for one would miss the other. Python sets `__hash__ = None` when you define `__eq__` without `__hash__` for this reason.

**`__str__` vs `__repr__`?**
`__str__` is the human-friendly form (`print`, f-strings); `__repr__` is the unambiguous developer form (REPL, logs, debugger), ideally looking like code that recreates the object. If only `__repr__` exists, `str()` uses it.

**ABC vs Protocol? What is duck typing?**
An ABC is nominal: subclasses must inherit and implement abstract methods, enforced at instantiation. A Protocol is structural: any class with matching methods fits, checked by the type checker, no inheritance needed. Duck typing means caring only about what an object can do, not its type.

**What does `@dataclass` generate? What does `frozen=True` add?**
`__init__`, `__repr__`, `__eq__` (plus optional ordering, `__hash__`, `__slots__`, `match_args`). `frozen=True` makes instances immutable (assignment raises) and, together with `eq`, generates `__hash__`, so they can be dict keys and set members.

**What are `__slots__` and when would you use them?**
`__slots__` declares a fixed set of attributes and removes the per-instance `__dict__`: less memory (roughly half for small objects), slightly faster attribute access, and typos in attribute names raise errors. Use it for classes with millions of instances.

</details>
