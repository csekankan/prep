# Chapter 06 — Functions, Decorators, Generators, Type Hints

## What you'll learn
- Functions are objects: pass them around, return them
- `*args`, `**kwargs`, keyword-only and positional-only parameters
- Lambdas, `map`/`filter`, `functools` (`partial`, `reduce`, `lru_cache`, `cache`)
- Closures and `nonlocal`
- **Decorators**: what they are and how to write them (with and without arguments)
- Iterators and **generators** (`yield`), lazy pipelines, `itertools`
- **Type hints**: generics, `TypeVar`, `Callable`, `Optional`, `TypedDict`, and `mypy`

This chapter is Python's answer to Java 8's lambdas/streams and Go's closures/generics. Decorators and
generators appear in every real Python backend (FastAPI routes, retries, caching, streaming).

---

## 1. Functions are objects

```python
def shout(text: str) -> str:
    return text.upper() + "!"

yell = shout                 # no parentheses: the function itself, not a call
print(yell("hi"))            # HI!

def apply(fn, value):
    return fn(value)

print(apply(len, "hello"))   # 5
print(shout.__name__)        # shout
```

Passing functions as values is the foundation of callbacks, strategies (Chapter 17), and decorators.

---

## 2. Flexible parameters

```python
def log(level: str, *messages: str, sep: str = " ", **fields) -> None:
    text = sep.join(messages)
    extras = " ".join(f"{k}={v}" for k, v in fields.items())
    print(f"[{level}] {text} {extras}")

log("INFO", "user", "logged", "in", user_id=42, ip="10.0.0.1")
# [INFO] user logged in user_id=42 ip=10.0.0.1
```

| Syntax | Meaning |
|---|---|
| `*args` | extra positional arguments, collected as a **tuple** |
| `**kwargs` | extra keyword arguments, collected as a **dict** |
| params after `*` | **keyword-only**: must be passed by name |
| params before `/` | **positional-only**: can't be passed by name |

```python
def create_user(name, /, *, admin=False):   # name positional-only, admin keyword-only
    ...

create_user("asha", admin=True)   # OK
create_user("asha", True)         # TypeError: forces readable call sites
```

Unpacking when calling:

```python
nums = [1, 2, 3]
opts = {"sep": "-"}
print(*nums, **opts)   # 1-2-3
```

---

## 3. Lambdas and functional tools

A **lambda** is a tiny anonymous function, one expression only:

```python
square = lambda x: x * x
users = [{"name": "Ravi", "age": 31}, {"name": "Asha", "age": 25}]
users.sort(key=lambda u: u["age"])
```

`map`, `filter` and `functools.reduce` exist, but comprehensions are usually clearer:

```python
from functools import reduce

nums = [1, 2, 3, 4]
print(list(map(lambda n: n * 2, nums)))          # [2, 4, 6, 8]
print([n * 2 for n in nums])                     # same, more Pythonic
print(list(filter(lambda n: n % 2 == 0, nums)))  # [2, 4]
print(reduce(lambda acc, n: acc * n, nums, 1))   # 24
print(sum(nums), any(n > 3 for n in nums), all(n > 0 for n in nums))  # 10 True True
```

### `functools.partial`: pre-fill arguments

```python
from functools import partial

def send(channel: str, to: str, msg: str) -> str:
    return f"{channel}->{to}: {msg}"

send_sms = partial(send, "sms")
print(send_sms("+91999", "OTP 1234"))   # sms->+91999: OTP 1234
```

### `lru_cache` / `cache`: memoization

```python
from functools import lru_cache

@lru_cache(maxsize=1024)
def fib(n: int) -> int:
    return n if n < 2 else fib(n - 1) + fib(n - 2)

print(fib(100))          # instant; without the cache this would never finish
print(fib.cache_info())  # hits, misses, maxsize, currsize
```

Arguments must be hashable. Don't cache functions whose result depends on time or the database without a
plan for invalidation, and remember the cache lives **per process** (Chapter 21 covers shared caches).

---

## 4. Closures

A function defined inside another function **remembers** the outer variables, even after the outer function returns.

```python
def make_counter():
    count = 0
    def increment() -> int:
        nonlocal count          # modify the enclosing variable (not create a local one)
        count += 1
        return count
    return increment

c = make_counter()
print(c(), c(), c())  # 1 2 3
```

### ⚠️ Late binding in loops

```python
fns = [lambda: i for i in range(3)]
print([f() for f in fns])     # [2, 2, 2]  ← all see the final i

fns = [lambda i=i: i for i in range(3)]   # bind the current value as a default
print([f() for f in fns])     # [0, 1, 2]
```

Closures look up variables when called, not when created.

---

## 5. Decorators ⭐

A **decorator** is a function that takes a function and returns a new function that usually wraps it with extra
behavior (timing, logging, retries, auth, caching). The `@` syntax is shorthand:

```python
@timed
def handler(): ...
# is exactly the same as:
handler = timed(handler)
```

### Writing one

```python
import functools
import time

def timed(fn):
    @functools.wraps(fn)                 # copy name/docstring so logs and tools see "handler", not "wrapper"
    def wrapper(*args, **kwargs):
        start = time.perf_counter()
        try:
            return fn(*args, **kwargs)
        finally:
            ms = (time.perf_counter() - start) * 1000
            print(f"{fn.__name__} took {ms:.1f} ms")
    return wrapper

@timed
def slow_query(n: int) -> int:
    time.sleep(0.05)
    return n * 2

print(slow_query(21))
# slow_query took 50.1 ms
# 42
```

### Decorators with arguments: one more layer

```python
import random

def retry(times: int = 3, exceptions: tuple = (ConnectionError,), base_delay: float = 0.05):
    def decorator(fn):
        @functools.wraps(fn)
        def wrapper(*args, **kwargs):
            for attempt in range(1, times + 1):
                try:
                    return fn(*args, **kwargs)
                except exceptions as e:
                    if attempt == times:
                        raise
                    print(f"attempt {attempt} failed: {e}; retrying")
                    time.sleep(base_delay * 2 ** (attempt - 1))
        return wrapper
    return decorator

@retry(times=3)
def flaky_call() -> str:
    if random.random() < 0.6:
        raise ConnectionError("reset by peer")
    return "ok"
```

`@retry(times=3)` first **calls** `retry(times=3)`, which returns the real decorator.

### Stacking

```python
@timed
@retry(times=3)
def fetch(): ...
# fetch = timed(retry(times=3)(fetch))  ← bottom decorator is applied first
```

### Class-based decorator (keeps state)

```python
class CountCalls:
    def __init__(self, fn):
        functools.update_wrapper(self, fn)
        self.fn = fn
        self.calls = 0

    def __call__(self, *args, **kwargs):
        self.calls += 1
        return self.fn(*args, **kwargs)

@CountCalls
def ping(): return "pong"

ping(); ping()
print(ping.calls)  # 2
```

Decorators you already know: `@property`, `@classmethod`, `@staticmethod`, `@dataclass`, `@lru_cache`,
`@contextmanager`, and FastAPI's `@app.get("/users")` (which *registers* the function as a route).

---

## 6. Iterators and generators ⭐

### The iterator protocol

`for x in thing` calls `iter(thing)` to get an **iterator**, then `next()` repeatedly until `StopIteration`.

```python
it = iter([10, 20])
print(next(it), next(it))   # 10 20
next(it)                    # StopIteration
```

### Generators: functions that `yield`

A function with `yield` returns a **generator**. It produces values **one at a time, on demand**, pausing
between them. Memory stays constant no matter how many values there are.

```python
def countdown(n: int):
    print("starting")
    while n > 0:
        yield n          # pause here, hand n to the caller
        n -= 1
    print("done")

gen = countdown(3)       # nothing runs yet!
for x in gen:
    print(x)
# starting / 3 / 2 / 1 / done
```

### Generator expressions

```python
squares_list = [n * n for n in range(10_000_000)]   # builds 10M items in memory (~400 MB)
squares_gen  = (n * n for n in range(10_000_000))   # parentheses: lazy, a few hundred bytes
print(sum(squares_gen))
```

### Lazy pipelines (process huge data with little memory)

```python
def read_lines(path):
    with open(path, encoding="utf-8") as f:
        for line in f:                  # files are iterators: one line at a time
            yield line.rstrip("\n")

def parse(lines):
    for line in lines:
        method, path, status, ms = line.split()
        yield {"path": path, "status": int(status), "ms": int(ms.removesuffix("ms"))}

def errors_only(records):
    return (r for r in records if r["status"] >= 500)

# Nothing is read until sum() pulls values through the whole chain:
# slow = sum(1 for r in errors_only(parse(read_lines("access.log"))) if r["ms"] > 1000)
```

This is the Python equivalent of Java streams: each stage handles one item at a time.

### `yield from` and two-way generators

```python
def chain_all(*iterables):
    for it in iterables:
        yield from it          # delegate to another iterable

print(list(chain_all([1, 2], (3,), "ab")))   # [1, 2, 3, 'a', 'b']
```

Generators can also receive values with `gen.send(x)`; that was the basis of early coroutines before `async`/`await` (Chapter 08).

⚠️ A generator can be consumed **once**. A second loop over it yields nothing.

### `itertools`: the toolbox

```python
import itertools as it

print(list(it.islice(it.count(start=1), 5)))        # [1, 2, 3, 4, 5]  ← take 5 from an infinite counter
print(list(it.batched(range(7), 3)))                # [(0, 1, 2), (3, 4, 5), (6,)]  (3.12+) ← DB bulk inserts
print(list(it.chain([1, 2], [3])))                  # [1, 2, 3]
print(list(it.accumulate([1, 2, 3, 4])))            # [1, 3, 6, 10]  running total
print(list(it.pairwise([1, 4, 9])))                 # [(1, 4), (4, 9)]
for key, group in it.groupby(sorted(["ab", "ac", "b"]), key=lambda s: s[0]):
    print(key, list(group))                         # a ['ab', 'ac'] / b ['b']
print(list(it.product("ab", [1, 2])))               # [('a',1),('a',2),('b',1),('b',2)]
print(list(it.combinations([1, 2, 3], 2)))          # [(1,2),(1,3),(2,3)]
```

`groupby` only groups **consecutive** equal keys, so sort first.

---

## 7. Type hints ⭐

Python doesn't check types at runtime, but type hints let your editor and **mypy** (or pyright) catch bugs
before you run anything. Every serious backend codebase uses them, and FastAPI/Pydantic use them to validate requests.

```python
from typing import Callable, Iterator, Any
from collections.abc import Iterable, Mapping

def total(prices: list[float]) -> float: ...
def find_user(user_id: int) -> dict[str, Any] | None: ...       # "or None" (Optional)
def apply_all(fns: list[Callable[[int], int]], x: int) -> list[int]: ...
def first_word(lines: Iterable[str]) -> Iterator[str]: ...       # accept the most general input type
def render(ctx: Mapping[str, str]) -> str: ...                   # read-only dict-like
```

### Generics

```python
from typing import TypeVar, Generic

T = TypeVar("T")

def first(items: list[T]) -> T | None:
    return items[0] if items else None

x = first([1, 2])        # mypy knows x is int | None

# Python 3.12+ shorter syntax:
def last[T](items: list[T]) -> T | None:
    return items[-1] if items else None

class Page[T]:
    def __init__(self, items: list[T], total: int):
        self.items, self.total = items, total
```

### Useful typing tools

```python
from typing import TypedDict, Literal, Final, NewType, Protocol

class UserDict(TypedDict):        # describe the shape of a dict (e.g. parsed JSON)
    id: int
    name: str

Status = Literal["pending", "paid", "shipped"]   # only these strings allowed
MAX_RETRIES: Final = 3                            # mypy flags reassignment
UserId = NewType("UserId", int)                   # distinct type: can't mix up user and order IDs

def charge(user: UserId, status: Status) -> None: ...
```

### Running mypy

```bash
pip install mypy
mypy --strict src/
```

```python
def add(a: int, b: int) -> int:
    return a + b

add("1", 2)   # mypy: Argument 1 to "add" has incompatible type "str"; expected "int"
```

---

## Common mistakes

- Forgetting `@functools.wraps` in decorators (breaks logging, FastAPI, docs).
- Closures in loops capturing the loop variable late.
- Consuming a generator twice.
- Using `map`/`filter` with lambdas where a comprehension is clearer.
- `lru_cache` on methods: it holds a reference to `self`, so objects are never freed. Cache module-level functions instead.
- Thinking type hints are enforced at runtime (they are not; use Pydantic for runtime validation).

---

## Practice

1. Write a decorator `@log_calls` that prints the function name, arguments and return value.
2. Write a decorator `@rate_limit(calls=3, per_seconds=1)` that raises an exception if called too often.
3. Write a generator `chunked(iterable, n)` that yields lists of size `n` (without `itertools.batched`).
4. Write a generator that reads a big CSV file and yields only rows where `amount > 1000`.
5. Add full type hints to your `chunked` and check it with `mypy --strict`.

<details>
<summary>Solutions (2, 3)</summary>

```python
import functools
import time
from collections import deque
from collections.abc import Iterable, Iterator


def rate_limit(calls: int, per_seconds: float):
    def decorator(fn):
        history: deque[float] = deque()

        @functools.wraps(fn)
        def wrapper(*args, **kwargs):
            now = time.monotonic()
            while history and now - history[0] > per_seconds:
                history.popleft()
            if len(history) >= calls:
                raise RuntimeError(f"rate limit exceeded for {fn.__name__}")
            history.append(now)
            return fn(*args, **kwargs)
        return wrapper
    return decorator


def chunked[T](iterable: Iterable[T], n: int) -> Iterator[list[T]]:
    chunk: list[T] = []
    for item in iterable:
        chunk.append(item)
        if len(chunk) == n:
            yield chunk
            chunk = []
    if chunk:
        yield chunk


@rate_limit(calls=2, per_seconds=1)
def ping() -> str:
    return "pong"

print(ping(), ping())
try:
    ping()
except RuntimeError as e:
    print(e)                          # rate limit exceeded for ping
print(list(chunked(range(7), 3)))     # [[0, 1, 2], [3, 4, 5], [6]]
```
</details>

---

## Interview check
- What is a closure? What does `nonlocal` do?
- What is a decorator? Write one that times a function. Why use `functools.wraps`?
- How do you write a decorator that takes arguments?
- Generator vs list: memory and behavior differences?
- What is the iterator protocol?
- What does `yield from` do?
- Are type hints checked at runtime? What tools check them?
- What does `lru_cache` require of its arguments?

<details>
<summary>Answers</summary>

**What is a closure? What does `nonlocal` do?**
A closure is an inner function that remembers variables from the enclosing function's scope after that function has returned. `nonlocal x` lets the inner function rebind (not just read) such a variable.

**What is a decorator? Write one that times a function. Why use `functools.wraps`?**
A decorator is a callable that takes a function and returns a replacement, applied with `@name`. A timer wraps the call with `time.perf_counter()` before and after. `functools.wraps` copies `__name__`, `__doc__`, `__wrapped__` etc. onto the wrapper, so logs, debuggers, `help()` and frameworks (FastAPI, pytest) still see the original function.

**How do you write a decorator that takes arguments?**
Add one more level: an outer function takes the arguments and returns the actual decorator — `def retry(times): def deco(fn): @wraps(fn) def wrapper(*a, **kw): ...; return wrapper; return deco`.

**Generator vs list: memory and behavior differences?**
A list builds every element up front and holds them all in memory; it can be iterated many times and indexed. A generator produces items lazily, one at a time, with constant memory; it can be consumed only once and has no `len()`. Use generators for large or infinite streams and pipelines.

**What is the iterator protocol?**
An iterable has `__iter__()` returning an iterator; an iterator has `__next__()` returning the next value and raising `StopIteration` when done (and `__iter__` returning itself). `for` loops, unpacking, `list()`, `sum()` all use this protocol.

**What does `yield from` do?**
`yield from sub` delegates to another iterable or generator: yields each of its values, passes `send()`/`throw()` through, and evaluates to the sub-generator's return value.

**Are type hints checked at runtime? What tools check them?**
No — the interpreter ignores them at runtime (they're stored in `__annotations__`). Static checkers verify them: mypy, pyright, pyre. Some libraries *use* them at runtime deliberately: Pydantic, FastAPI, dataclasses.

**What does `lru_cache` require of its arguments?**
Arguments must be hashable (they become the cache key), and the function should be pure — same arguments, same result, no needed side effects. Set `maxsize` to bound memory; `cache_info()` shows hits and misses.

</details>
