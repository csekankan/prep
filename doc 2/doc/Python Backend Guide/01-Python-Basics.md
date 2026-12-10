# Chapter 01 — Python Basics

## What you'll learn
- Variables, the core types, `None`, and "truthiness"
- Numbers done right (including money with `Decimal`)
- Decisions: `if`, `match`
- Loops: `for`, `while`, `range`, `enumerate`, `zip`
- Functions: parameters, defaults, `*args`, `**kwargs`, return values
- How Python variables really work (names pointing to objects), mutability, `is` vs `==`
- Scope rules

---

## 1. Variables and types

A **variable** is a name that points to a value. You don't declare a type; Python figures it out at runtime.

```python
name = "Asha"          # str   (text)
age = 30               # int   (whole number, unlimited size)
price = 499.99         # float (decimal number, approximate)
is_admin = False       # bool  (True / False)
nickname = None        # None  ("no value")

print(type(name), type(age), type(price), type(is_admin), type(nickname))
age = age + 1          # reassign
x, y = 10, 20          # assign several at once
x, y = y, x            # swap
print(age, x, y)
```

Output:

```
<class 'str'> <class 'int'> <class 'float'> <class 'bool'> <class 'NoneType'>
31 20 10
```

Naming conventions: `snake_case` for variables and functions, `PascalCase` for classes, `UPPER_CASE` for constants.

### Type hints (optional labels)

```python
name: str = "Asha"
retries: int = 3
```

Hints don't change how the code runs, but editors and type checkers (`mypy`) use them to catch mistakes early.
We'll use them more from Chapter 06 onward.

---

## 2. Numbers

```python
print(7 / 2)     # 3.5   true division always gives a float
print(7 // 2)    # 3     floor division
print(7 % 2)     # 1     remainder
print(2 ** 10)   # 1024  power
print(10 ** 30)  # ints never overflow: 1000000000000000000000000000000
print(round(2.675, 2))   # 2.67 (!) floats are binary approximations
print(0.1 + 0.2)         # 0.30000000000000004
print(int("42") + 1, float("3.5"), str(99))  # conversions
```

### Money: never use float ⭐

```python
from decimal import Decimal

print(0.1 + 0.2 == 0.3)                                   # False
print(Decimal("0.1") + Decimal("0.2") == Decimal("0.3"))  # True

price = Decimal("19.99")
total = price * 3
print(total)                                   # 59.97
print(total.quantize(Decimal("0.01")))         # round to 2 decimal places
```

Backend rule: store money as **integer minor units** (paise/cents: `1999`) or `Decimal`, never `float`.
Create `Decimal` from **strings**, not floats (`Decimal(0.1)` copies the float's error).

---

## 3. Booleans, comparisons and truthiness

```python
age = 20
print(age >= 18 and age < 65)   # True   (and, or, not are words)
print(18 <= age < 65)           # True   chained comparison
print(not True)                 # False
```

**Truthiness:** in an `if`, these count as false: `False`, `None`, `0`, `0.0`, `""`, `[]`, `{}`, `set()`.
Everything else is true.

```python
items = []
if not items:
    print("cart is empty")

name = ""
display = name or "Guest"    # `or` returns the first truthy value
print(display)               # Guest
```

⚠️ `0` is falsy: `if count:` is wrong when `0` is a valid value. Use `if count is not None:`.

---

## 4. Decisions: `if` and `match`

```python
def shipping_cost(total: float, country: str) -> float:
    if total >= 1000:
        return 0
    elif country == "IN":
        return 49
    else:
        return 199

print(shipping_cost(1200, "IN"), shipping_cost(500, "IN"), shipping_cost(500, "US"))

status = "paid"
label = "✅" if status == "paid" else "⏳"     # one-line conditional expression
print(label)
```

Output:

```
0 49 199
✅
```

### `match` (pattern matching, Python 3.10+)

```python
def describe(command: str) -> str:
    match command.split():
        case ["get", key]:
            return f"read {key}"
        case ["set", key, value]:
            return f"write {key}={value}"
        case ["quit" | "exit"]:
            return "bye"
        case _:
            return "unknown command"

print(describe("get user:1"))
print(describe("set color blue"))
print(describe("exit"))
print(describe("dance"))
```

Output:

```
read user:1
write color=blue
bye
unknown command
```

`match` can destructure lists, dicts and objects. It's handy for parsing commands and protocol messages (Chapter 09).

---

## 5. Loops

```python
for i in range(3):              # 0, 1, 2
    print("attempt", i)

for i in range(10, 0, -3):      # start, stop (excluded), step → 10, 7, 4, 1
    print(i, end=" ")
print()

fruits = ["apple", "mango", "kiwi"]
for index, fruit in enumerate(fruits, start=1):   # get position and value
    print(index, fruit)

names = ["Asha", "Ravi"]
scores = [91, 78]
for name, score in zip(names, scores):           # walk two lists together
    print(f"{name}: {score}")

n = 0
while n < 3:
    n += 1
print("n =", n)
```

`break` exits a loop, `continue` skips to the next round. A loop's `else` block runs only if the loop **didn't** `break`:

```python
def find_user(users: list[str], target: str) -> None:
    for u in users:
        if u == target:
            print("found", u)
            break
    else:
        print(target, "not found")

find_user(["a", "b"], "b")
find_user(["a", "b"], "z")
```

### Comprehensions: build collections in one line

```python
squares = [n * n for n in range(6)]                 # [0, 1, 4, 9, 16, 25]
evens = [n for n in range(10) if n % 2 == 0]        # [0, 2, 4, 6, 8]
lengths = {word: len(word) for word in ["go", "python"]}  # {'go': 2, 'python': 6}
print(squares, evens, lengths)
```

---

## 6. Functions

```python
def divide(a: float, b: float) -> float:
    """Return a / b. Raises ValueError if b is zero."""   # docstring: documentation
    if b == 0:
        raise ValueError("cannot divide by zero")
    return a / b

print(divide(10, 4))

try:
    divide(1, 0)
except ValueError as e:
    print("error:", e)
```

Output:

```
2.5
error: cannot divide by zero
```

Python reports failures by **raising exceptions** (Chapter 05). A function without `return` returns `None`.

### Parameters: defaults, keywords, `*args`, `**kwargs`

```python
def connect(host: str, port: int = 5432, *, timeout: float = 5.0, ssl: bool = True) -> str:
    # parameters after * must be passed by name (keyword-only)
    return f"{host}:{port} timeout={timeout} ssl={ssl}"

print(connect("db.local"))
print(connect("db.local", 6543, timeout=2))
# connect("db.local", 6543, 2)  → TypeError: timeout must be given by name

def log(level: str, *messages: str, **fields: object) -> None:
    # *messages collects extra positional args into a tuple
    # **fields collects extra keyword args into a dict
    print(level, " ".join(messages), fields)

log("INFO", "user", "logged in", user_id=42, ip="10.0.0.1")

def add(a: int, b: int) -> int:
    return a + b

pair = (2, 3)
opts = {"a": 1, "b": 9}
print(add(*pair), add(**opts))   # unpack a tuple / dict into arguments
```

Output:

```
db.local:5432 timeout=5.0 ssl=True
db.local:6543 timeout=2 ssl=True
INFO user logged in {'user_id': 42, 'ip': '10.0.0.1'}
5 10
```

Functions can return several values (really a tuple):

```python
def min_max(nums: list[int]) -> tuple[int, int]:
    return min(nums), max(nums)

lo, hi = min_max([4, 9, 1])
print(lo, hi)  # 1 9
```

### ⚠️ The mutable default argument trap

```python
def add_item_bad(item, cart=[]):     # the [] is created ONCE, when the function is defined
    cart.append(item)
    return cart

print(add_item_bad("a"))  # ['a']
print(add_item_bad("b"))  # ['a', 'b']  ← surprise! same list reused

def add_item(item, cart=None):
    if cart is None:
        cart = []                    # new list on every call
    cart.append(item)
    return cart

print(add_item("a"), add_item("b"))  # ['a'] ['b']
```

---

## 7. How variables really work: names and objects ⭐

In Python, a variable is a **label attached to an object**. Assignment never copies; it attaches another label.

```python
a = [1, 2, 3]
b = a            # b points to the SAME list
b.append(4)
print(a)         # [1, 2, 3, 4]

c = a.copy()     # a new list (shallow copy)
c.append(5)
print(a, c)      # [1, 2, 3, 4] [1, 2, 3, 4, 5]
```

- **Mutable** objects can change in place: `list`, `dict`, `set`, most class instances.
- **Immutable** objects can't: `int`, `float`, `str`, `tuple`, `bool`, `None`, `frozenset`.

Passing to a function works the same way: the function receives a reference to the same object.

```python
def add_bonus(scores: list[int]) -> None:
    scores.append(100)        # modifies the caller's list

def rename(name: str) -> None:
    name = name.upper()       # rebinds the local label only; strings are immutable

s = [1]
add_bonus(s)
n = "asha"
rename(n)
print(s, n)                   # [1, 100] asha
```

### `is` vs `==`

```python
x = [1, 2]
y = [1, 2]
print(x == y)   # True   same value
print(x is y)   # False  different objects
print(x is x)   # True

value = None
if value is None:   # always compare with None using `is`
    print("no value")
```

### Deep vs shallow copy

```python
import copy

orig = {"user": "asha", "tags": ["admin"]}
shallow = dict(orig)
deep = copy.deepcopy(orig)
orig["tags"].append("ops")
print(shallow["tags"], deep["tags"])   # ['admin', 'ops'] ['admin']
```

A shallow copy duplicates the outer container but shares the inner objects.

---

## 8. Scope

Python looks names up in this order (**LEGB**): **L**ocal → **E**nclosing function → **G**lobal (module) → **B**uilt-in.

```python
counter = 0                  # global

def increment() -> None:
    global counter           # needed to ASSIGN to a global (avoid this in real code)
    counter += 1

def make_counter():
    count = 0
    def inc() -> int:
        nonlocal count       # assign to the enclosing function's variable
        count += 1
        return count
    return inc

increment()
c = make_counter()
c(); c()
print(counter, c())          # 1 3
```

`make_counter` is a **closure** (Chapter 06): `inc` remembers `count` even after `make_counter` has returned.

---

## Common mistakes

| Mistake | Fix |
|---|---|
| `float` for money | `Decimal("19.99")` or integer paise/cents |
| `def f(x=[])` | default to `None`, create inside |
| `if x == None` | `if x is None` |
| `if count:` when 0 is valid | `if count is not None:` |
| `b = a` expecting a copy of a list | `a.copy()`, `list(a)`, or `copy.deepcopy(a)` |
| Mixing tabs and spaces | 4 spaces; let the formatter (`ruff format`) handle it |
| Shadowing built-ins: `list = [...]`, `id = 5` | choose other names (`items`, `user_id`) |

---

## Practice

1. Write `fizzbuzz(n)` that prints 1..n, but `Fizz` for multiples of 3, `Buzz` for 5, `FizzBuzz` for both.
2. Write `apply_discount(price: Decimal, percent: int) -> Decimal` rounded to 2 decimals; raise `ValueError` if percent is not 0–100.
3. Write `parse_command(line)` with `match` that handles `"add <a> <b>"`, `"neg <a>"`, and returns `"error"` otherwise.
4. Predict the output, then run it:
   ```python
   a = [[0] * 2] * 2
   a[0][0] = 9
   print(a)
   ```

<details><summary>Solutions</summary>

```python
from decimal import Decimal

def fizzbuzz(n: int) -> None:
    for i in range(1, n + 1):
        if i % 15 == 0:
            print("FizzBuzz")
        elif i % 3 == 0:
            print("Fizz")
        elif i % 5 == 0:
            print("Buzz")
        else:
            print(i)

def apply_discount(price: Decimal, percent: int) -> Decimal:
    if not 0 <= percent <= 100:
        raise ValueError("percent must be 0-100")
    return (price * (100 - percent) / 100).quantize(Decimal("0.01"))

def parse_command(line: str) -> int | str:
    match line.split():
        case ["add", a, b]:
            return int(a) + int(b)
        case ["neg", a]:
            return -int(a)
        case _:
            return "error"

fizzbuzz(15)
print(apply_discount(Decimal("999.00"), 15))   # 849.15
print(parse_command("add 2 3"), parse_command("neg 4"), parse_command("x"))
```

Exercise 4 prints `[[9, 0], [9, 0]]`: `* 2` repeats a **reference** to the same inner list. Use
`[[0] * 2 for _ in range(2)]` instead.
</details>

---

## Interview check
- Mutable vs immutable types? Give examples.
- Is Python pass-by-value or pass-by-reference? (Answer: "pass by object reference": the function gets a reference to the same object; rebinding the parameter doesn't affect the caller.)
- `is` vs `==`?
- Why is a mutable default argument dangerous?
- Why not use `float` for money?
- What do `*args` and `**kwargs` do? What is a keyword-only parameter?
- What is LEGB?

<details>
<summary>Answers</summary>

**Mutable vs immutable types? Give examples.**
Mutable objects can change in place: `list`, `dict`, `set`, most user classes. Immutable ones can't: `int`, `float`, `str`, `tuple`, `frozenset`, `bytes`. "Changing" an immutable value creates a new object. Only immutable (hashable) values can be dict keys or set members.

**Is Python pass-by-value or pass-by-reference?**
Pass by object reference ("pass by assignment"): the parameter name is bound to the same object the caller passed. Mutating it (`lst.append`) is visible to the caller; rebinding it (`lst = []`) is not.

**`is` vs `==`?**
`==` compares values (calls `__eq__`); `is` checks identity (same object in memory). Use `is` only for singletons: `x is None`, `x is True`, sentinels.

**Why is a mutable default argument dangerous?**
The default value is created **once**, when the function is defined, and shared by every call — so `def f(items=[])` accumulates items across calls. Use `items=None` and create the list inside.

**Why not use `float` for money?**
Binary floats can't represent most decimals exactly (`0.1 + 0.2 != 0.3`), so totals drift by fractions of a cent. Use `Decimal` (with explicit rounding) or store integer minor units (paise/cents).

**What do `*args` and `**kwargs` do? What is a keyword-only parameter?**
`*args` collects extra positional arguments into a tuple; `**kwargs` collects extra keyword arguments into a dict. Parameters after a bare `*` are keyword-only — callers must write `admin=True`, which keeps call sites readable.

**What is LEGB?**
The name lookup order: **L**ocal (current function), **E**nclosing functions, **G**lobal (module), **B**uilt-ins. Assigning to a name makes it local unless declared `global` or `nonlocal`.

</details>
