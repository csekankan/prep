# Chapter 05 — Exceptions and Error Handling

## What you'll learn
- How Python represents failures: **exceptions**
- `try` / `except` / `else` / `finally`
- The exception hierarchy and catching the right thing
- Custom exceptions and exception chaining (`raise ... from ...`)
- Context managers (`with`) for guaranteed cleanup
- `ExceptionGroup` and `except*`
- Where to log, and how to turn errors into HTTP responses
- Retrying safely

Things go wrong all the time in backends: files are missing, networks time out, users send bad data,
databases go down. Handling failure well is what separates hobby code from production code.

---

## 1. Exceptions

When something fails, Python **raises** an exception. It travels up the call stack until some code
**catches** it. If nobody does, the program crashes with a traceback.

```python
def read_config(path: str) -> str:
    with open(path, encoding="utf-8") as f:
        return f.read()

try:
    data = read_config("config.json")
except FileNotFoundError as e:
    print("could not read config:", e)
else:
    print(len(data), "chars read")      # runs only if no exception
finally:
    print("done")                       # always runs
```

Output (if the file doesn't exist):

```
could not read config: [Errno 2] No such file or directory: 'config.json'
done
```

Python's style is **EAFP**: "Easier to Ask Forgiveness than Permission". Try the operation and handle failure,
instead of checking first (LBYL, "Look Before You Leap"):

```python
# LBYL: race condition, the file could be deleted between the check and open
import os
if os.path.exists(path):
    open(path)

# EAFP: Pythonic and race-free
try:
    f = open(path)
except FileNotFoundError:
    ...
```

---

## 2. The exception hierarchy

```
BaseException
 ├── SystemExit, KeyboardInterrupt, GeneratorExit   ← don't catch these normally
 └── Exception                                       ← catch from here down
      ├── ValueError        (right type, bad value: int("abc"))
      ├── TypeError         (wrong type: "a" + 1)
      ├── KeyError, IndexError  (both are LookupError)
      ├── AttributeError
      ├── ArithmeticError → ZeroDivisionError
      ├── OSError → FileNotFoundError, PermissionError, ConnectionError, TimeoutError ...
      └── RuntimeError, NotImplementedError ...
```

Catching a parent catches all its children. Catch the **most specific** exception you can handle:

```python
try:
    value = int(user_input)
except ValueError:
    value = 0
```

⚠️ Never write a bare `except:` or `except BaseException:` — it also catches Ctrl-C and `sys.exit()`.
`except Exception:` is acceptable only at the very top level (request handler, worker loop), where you log and move on.

Multiple exceptions:

```python
try:
    ...
except (ConnectionError, TimeoutError) as e:
    print("network problem:", e)
except KeyError as e:
    print("missing key:", e)
```

---

## 3. Raising your own

```python
def withdraw(balance: int, amount: int) -> int:
    if amount <= 0:
        raise ValueError(f"amount must be positive, got {amount}")
    if amount > balance:
        raise InsufficientFunds(balance, amount)
    return balance - amount
```

### Custom exception classes

Build a small hierarchy for your domain. Callers can catch the base class or a specific one.

```python
class AppError(Exception):
    """Base class for all errors in this service."""

class NotFoundError(AppError):
    def __init__(self, resource: str, id: object):
        super().__init__(f"{resource} {id} not found")
        self.resource = resource
        self.id = id

class ValidationError(AppError):
    def __init__(self, field: str, problem: str):
        super().__init__(f"{field}: {problem}")
        self.field = field

class InsufficientFunds(AppError):
    def __init__(self, balance: int, requested: int):
        super().__init__(f"balance {balance} < requested {requested}")
        self.balance, self.requested = balance, requested


try:
    withdraw(100, 500)
except InsufficientFunds as e:
    print("friendly message: not enough money; short by", e.requested - e.balance)
```

---

## 4. Chaining: keep the original cause

When you translate a low-level error into a domain error, keep the cause with `from`:

```python
import json

def load_settings(text: str) -> dict:
    try:
        return json.loads(text)
    except json.JSONDecodeError as e:
        raise ValidationError("settings", "not valid JSON") from e

load_settings("{bad")
```

The traceback shows **both** errors joined by *"The above exception was the direct cause of the following exception"*.
That's the Python equivalent of wrapping errors with context. Use `from None` to deliberately hide the cause
(e.g. to avoid leaking secrets).

Re-raise the same exception after logging with a bare `raise` (keeps the original traceback):

```python
try:
    process()
except Exception:
    log.exception("process failed")   # logs message + full traceback
    raise
```

Add extra context without changing the type (3.11+):

```python
try:
    charge(order)
except PaymentError as e:
    e.add_note(f"order_id={order.id}")
    raise
```

---

## 5. Cleanup with `with` (context managers)

Files, sockets, locks, DB connections and transactions must be released even when errors happen.
`with` guarantees it:

```python
with open("out.txt", "w", encoding="utf-8") as f:
    f.write("hello")
# f is closed here, even if write() raised
```

### Writing your own context manager

```python
import time
from contextlib import contextmanager

@contextmanager
def timer(label: str):
    start = time.perf_counter()
    try:
        yield                      # the body of the `with` block runs here
    finally:
        print(f"{label} took {(time.perf_counter() - start) * 1000:.1f} ms")

with timer("query"):
    time.sleep(0.1)
# query took 100.2 ms
```

The class version (useful when the manager holds state):

```python
class Transaction:
    def __init__(self, conn): self.conn = conn
    def __enter__(self):
        self.conn.execute("BEGIN")
        return self.conn
    def __exit__(self, exc_type, exc, tb):
        if exc_type is None:
            self.conn.execute("COMMIT")
        else:
            self.conn.execute("ROLLBACK")
        return False               # False = don't swallow the exception
```

`contextlib` also has `suppress(FileNotFoundError)` (ignore one exception type on purpose) and `ExitStack`
(manage a dynamic number of resources).

---

## 6. Many errors at once: `ExceptionGroup` (3.11+)

When several concurrent tasks fail (Chapter 08), you get all their errors together:

```python
def validate(signup: dict) -> None:
    errors = []
    if not signup.get("name"):
        errors.append(ValidationError("name", "required"))
    if "@" not in signup.get("email", ""):
        errors.append(ValidationError("email", "invalid"))
    if errors:
        raise ExceptionGroup("invalid signup", errors)

try:
    validate({"email": "bad"})
except* ValidationError as eg:          # except* handles matching errors inside the group
    for e in eg.exceptions:
        print("bad field:", e.field)
```

Output:

```
bad field: name
bad field: email
```

---

## 7. Handle each error once

A common mistake is logging the same error at every layer, so one failure produces five log lines.

**Rule:** lower layers **raise (with context)**. The top layer (HTTP handler, background job) **logs once**
and decides what to tell the user. In FastAPI (Chapter 10) you register one handler per exception type:

```python
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
import logging

log = logging.getLogger(__name__)
app = FastAPI()

@app.exception_handler(NotFoundError)
async def not_found(request: Request, exc: NotFoundError):
    return JSONResponse(status_code=404, content={"error": str(exc)})

@app.exception_handler(ValidationError)
async def invalid(request: Request, exc: ValidationError):
    return JSONResponse(status_code=400, content={"error": str(exc), "field": exc.field})

@app.exception_handler(Exception)
async def unexpected(request: Request, exc: Exception):
    log.exception("unhandled error on %s", request.url.path)   # details go to logs
    return JSONResponse(status_code=500, content={"error": "internal error"})  # never leak internals
```

---

## 8. Retrying transient failures

Retry only errors that can succeed later (timeouts, connection resets, HTTP 503), never validation errors.
Wait longer each time (**exponential backoff**) plus randomness (**jitter**) so thousands of clients don't
retry at the same instant.

```python
import random
import time

def retry(fn, attempts: int = 4, base: float = 0.1, retry_on=(ConnectionError, TimeoutError)):
    for attempt in range(attempts):
        try:
            return fn()
        except retry_on:
            if attempt == attempts - 1:
                raise
            delay = base * 2 ** attempt
            time.sleep(random.uniform(0, delay))   # "full jitter"
```

In real projects, the `tenacity` library does this with decorators.

---

## Best-practice checklist

- Catch specific exceptions. No bare `except:`.
- Don't silently swallow: `except Exception: pass` hides bugs forever.
- Keep `try` blocks small, around just the line that can fail.
- Use `raise NewError(...) from e` to keep the cause.
- Use `with` for every resource.
- Log once, at the top, with `log.exception` (includes the traceback).
- Never show internal error text (SQL, file paths, stack traces) to API users.
- Don't use exceptions for normal control flow in hot loops when a simple `if` works (`dict.get`).

---

## Practice

1. Write `safe_divide(a, b)` that returns `None` on `ZeroDivisionError` and re-raises `TypeError` with a better message using `from`.
2. Create `OutOfStockError(product, requested, available)` and catch it to print a friendly message.
3. Write a context manager `chdir(path)` that changes directory and always changes back.
4. Validate a signup form (name required, email contains `@`, age ≥ 18) and report **all** problems with an `ExceptionGroup`.

<details>
<summary>Solutions (1, 3)</summary>

```python
import os
from contextlib import contextmanager

def safe_divide(a, b):
    try:
        return a / b
    except ZeroDivisionError:
        return None
    except TypeError as e:
        raise TypeError(f"safe_divide needs numbers, got {type(a).__name__} and {type(b).__name__}") from e

@contextmanager
def chdir(path: str):
    old = os.getcwd()
    os.chdir(path)
    try:
        yield
    finally:
        os.chdir(old)

print(safe_divide(6, 3), safe_divide(1, 0))  # 2.0 None
with chdir("/tmp"):
    print(os.getcwd())
print(os.getcwd())
```

(Python 3.11+ already ships `contextlib.chdir`.)
</details>

---

## Interview check
- EAFP vs LBYL? Which is Pythonic and why?
- Why shouldn't you use a bare `except:`?
- What do `else` and `finally` do in a `try` statement?
- What does `raise X from e` do? What about `from None`?
- How does a context manager work? What does `__exit__` returning `True` mean?
- What is `except*` for?
- Which errors should be retried? What are backoff and jitter?

<details>
<summary>Answers</summary>

**EAFP vs LBYL? Which is Pythonic and why?**
EAFP — "easier to ask forgiveness than permission": just try it and catch the exception. LBYL — "look before you leap": check first. EAFP is Pythonic because exceptions are cheap and it avoids race conditions (a file can disappear between `exists()` and `open()`).

**Why shouldn't you use a bare `except:`?**
It catches *everything*, including `KeyboardInterrupt` and `SystemExit` and your own bugs (`NameError`), hiding problems and making programs impossible to stop. Catch the specific exceptions you can handle; at the top level, catch `Exception` and log it.

**What do `else` and `finally` do in a `try` statement?**
`else` runs only if the `try` block raised nothing (keep code there that shouldn't be protected by the `except`). `finally` always runs — success, exception, or `return` — for cleanup like releasing locks or closing files.

**What does `raise X from e` do? What about `from None`?**
`raise X from e` chains exceptions: the new error's `__cause__` is `e`, and the traceback shows both ("The above exception was the direct cause..."). `from None` suppresses the context — useful when the original error is an irrelevant implementation detail.

**How does a context manager work? What does `__exit__` returning `True` mean?**
`with obj as x:` calls `obj.__enter__()` (its return value becomes `x`), runs the block, then always calls `__exit__(exc_type, exc, tb)`. If `__exit__` returns `True`, the exception is swallowed; otherwise it propagates. `contextlib.contextmanager` builds one from a generator.

**What is `except*` for?**
It handles `ExceptionGroup`s — several exceptions raised together, e.g. by `asyncio.TaskGroup` when multiple tasks fail. Each `except*` clause handles the matching subset; the rest keep propagating.

**Which errors should be retried? What are backoff and jitter?**
Retry transient errors: timeouts, connection resets, 429, 502/503/504, deadlocks/serialisation failures. Don't retry 4xx validation/auth errors or non-idempotent operations without an idempotency key. Backoff waits longer after each failure (e.g. 0.1, 0.2, 0.4 s); jitter randomises the wait so thousands of clients don't retry in sync.

</details>
