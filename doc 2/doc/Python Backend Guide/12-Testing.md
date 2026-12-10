# Chapter 12 — Testing

## What you'll learn
- Why and what to test: the testing pyramid
- `pytest` basics: test functions, assertions, running tests
- Fixtures (setup/teardown), scopes, `conftest.py`, `tmp_path`, `monkeypatch`
- Parametrized (table-driven) tests
- Testing exceptions, logs, and output
- Mocking with `unittest.mock`: `Mock`, `patch`, `AsyncMock`, and when *not* to mock
- Testing FastAPI apps and overriding dependencies
- Async tests
- Database tests (SQLite in-memory, transactions, Testcontainers)
- Property-based testing with Hypothesis
- Coverage, benchmarks, and CI

---

## 1. Why test, and what

Tests let you change code without fear. In backend work they catch regressions before customers do.

```
        /\        E2E tests: whole system via HTTP (few, slow)
       /  \
      /----\      Integration tests: your code + real DB/Redis/HTTP (some)
     /      \
    /--------\    Unit tests: one function/class, no I/O (many, milliseconds)
```

Test **behavior** (inputs → outputs, side effects), not implementation details.

---

## 2. pytest basics

```bash
pip install pytest
```

```python
# pricing.py
def apply_discount(price_cents: int, percent: int) -> int:
    if not 0 <= percent <= 100:
        raise ValueError("percent must be between 0 and 100")
    return price_cents - price_cents * percent // 100
```

```python
# test_pricing.py
import pytest
from pricing import apply_discount

def test_ten_percent_off():
    assert apply_discount(1000, 10) == 900

def test_zero_percent_changes_nothing():
    assert apply_discount(1000, 0) == 1000

def test_invalid_percent_raises():
    with pytest.raises(ValueError, match="between 0 and 100"):
        apply_discount(1000, 150)
```

```bash
pytest                 # finds files named test_*.py and functions named test_*
pytest -v              # verbose
pytest -k discount     # only tests whose name contains "discount"
pytest -x              # stop at first failure
pytest --lf            # re-run only last failures
pytest -s              # show print output
```

pytest rewrites plain `assert` to show exactly what differed:

```
>       assert apply_discount(1000, 10) == 800
E       assert 900 == 800
```

Floats: `assert 0.1 + 0.2 == pytest.approx(0.3)`.

---

## 3. Fixtures

A **fixture** provides test setup. Tests request it by naming it as a parameter.

```python
import pytest

class Cart:
    def __init__(self):
        self.items: dict[str, int] = {}
    def add(self, sku: str, qty: int = 1):
        self.items[sku] = self.items.get(sku, 0) + qty
    def count(self) -> int:
        return sum(self.items.values())

@pytest.fixture
def cart() -> Cart:
    return Cart()

@pytest.fixture
def full_cart(cart: Cart) -> Cart:      # fixtures can use other fixtures
    cart.add("book", 2)
    cart.add("pen")
    return cart

def test_empty(cart):
    assert cart.count() == 0

def test_full(full_cart):
    assert full_cart.count() == 3
```

### Setup + teardown with `yield`

```python
@pytest.fixture
def db_conn():
    conn = sqlite3.connect(":memory:")
    conn.execute("CREATE TABLE users (id INTEGER PRIMARY KEY, email TEXT UNIQUE)")
    yield conn              # test runs here
    conn.close()            # teardown, even if the test failed
```

### Scope

`@pytest.fixture(scope="session")` creates it once for the whole run (e.g. starting a database container);
`"module"`, `"class"`, or the default `"function"` (fresh per test).

### `conftest.py`

Fixtures in `tests/conftest.py` are available to every test in that folder, with no import needed.

### Built-in fixtures

```python
def test_writes_report(tmp_path):              # a unique temporary directory (pathlib.Path)
    p = tmp_path / "report.csv"
    p.write_text("id,name\n")
    assert p.read_text().startswith("id")

def test_reads_env(monkeypatch):               # temporarily change env vars, attributes, dict items
    monkeypatch.setenv("APP_ENV", "test")
    import os
    assert os.environ["APP_ENV"] == "test"     # restored after the test

def test_prints(capsys):                       # capture stdout/stderr
    print("hello")
    assert capsys.readouterr().out == "hello\n"

def test_logs(caplog):                         # capture log records
    import logging
    logging.getLogger("app").warning("disk low")
    assert "disk low" in caplog.text
```

---

## 4. Parametrized tests

Run the same test with many inputs (like Go's table-driven tests):

```python
import pytest
from pricing import apply_discount

@pytest.mark.parametrize(
    ("price", "percent", "expected"),
    [
        (1000, 0, 1000),
        (1000, 10, 900),
        (1000, 100, 0),
        (999, 33, 670),
        pytest.param(0, 50, 0, id="free-item"),
    ],
)
def test_apply_discount(price, percent, expected):
    assert apply_discount(price, percent) == expected
```

Each row shows up as a separate test, so one failure doesn't hide others.

---

## 5. Mocking

A **mock** stands in for something slow, unreliable, or with side effects (payment gateway, email, clock).

```python
# orders.py
class OrderService:
    def __init__(self, payments, notifier):
        self.payments = payments
        self.notifier = notifier

    def checkout(self, user_id: int, cents: int) -> str:
        txn = self.payments.charge(user_id, cents)
        self.notifier.send(user_id, f"Paid {cents / 100:.2f}")
        return txn
```

```python
from unittest.mock import Mock
import pytest
from orders import OrderService

def test_checkout_charges_and_notifies():
    payments = Mock()
    payments.charge.return_value = "txn-1"
    notifier = Mock()

    svc = OrderService(payments, notifier)
    assert svc.checkout(42, 1999) == "txn-1"

    payments.charge.assert_called_once_with(42, 1999)
    notifier.send.assert_called_once_with(42, "Paid 19.99")

def test_checkout_does_not_notify_when_payment_fails():
    payments = Mock()
    payments.charge.side_effect = ConnectionError("gateway down")   # raise instead of return
    notifier = Mock()

    with pytest.raises(ConnectionError):
        OrderService(payments, notifier).checkout(42, 1999)
    notifier.send.assert_not_called()
```

Passing dependencies into the constructor (dependency injection, Chapter 18) makes this easy.

### `patch`: replace something where it's looked up

```python
# weather.py
import httpx

def temperature(city: str) -> float:
    r = httpx.get(f"https://api.weather.example/{city}", timeout=5)
    r.raise_for_status()
    return r.json()["temp"]
```

```python
from unittest.mock import patch, Mock
import weather

def test_temperature():
    fake = Mock()
    fake.json.return_value = {"temp": 21.5}
    with patch("weather.httpx.get", return_value=fake) as get:   # patch where it's USED
        assert weather.temperature("pune") == 21.5
        get.assert_called_once()
```

Rule: patch `"module_under_test.name"`, not where it's defined. If `orders.py` does `from email_lib import send`,
patch `"orders.send"`.

Use `Mock(spec=RealClass)` or `create_autospec` so the mock fails if you call methods that don't exist. Use
`AsyncMock` for `async def` functions.

### Don't over-mock

Mocking everything tests that your code calls things in a certain order, not that it works. Prefer:
- **Fakes**: small working in-memory implementations (`InMemoryUserRepo`) that satisfy the same Protocol.
- **Real dependencies** in integration tests (SQLite, a Postgres container, `respx` for HTTP).

Mock at the **boundaries** of your system (network, clock, randomness), not your own classes.

### Controlling time

```python
# pip install time-machine   (or freezegun)
import time_machine
from datetime import datetime

@time_machine.travel("2026-12-06 10:00:00")
def test_is_business_hours():
    assert datetime.now().hour == 10
```

---

## 6. Testing FastAPI

```python
# app.py
from fastapi import Depends, FastAPI, HTTPException

app = FastAPI()

def get_repo() -> dict[int, dict]:
    return {1: {"id": 1, "name": "Asha"}}

@app.get("/users/{user_id}")
def get_user(user_id: int, repo: dict = Depends(get_repo)):
    if user_id not in repo:
        raise HTTPException(404, "user not found")
    return repo[user_id]
```

```python
# test_app.py
import pytest
from fastapi.testclient import TestClient
from app import app, get_repo

@pytest.fixture
def client():
    app.dependency_overrides[get_repo] = lambda: {7: {"id": 7, "name": "Test"}}
    with TestClient(app) as c:           # runs lifespan startup/shutdown
        yield c
    app.dependency_overrides.clear()

def test_get_user(client):
    r = client.get("/users/7")
    assert r.status_code == 200
    assert r.json() == {"id": 7, "name": "Test"}

def test_missing_user(client):
    r = client.get("/users/1")
    assert r.status_code == 404

def test_validation(client):
    assert client.get("/users/abc").status_code == 422
```

---

## 7. Async tests

```bash
pip install pytest-asyncio     # or use anyio's plugin
```

```python
import asyncio
import pytest

async def fetch_twice(fetch):
    return await asyncio.gather(fetch(1), fetch(2))

@pytest.mark.asyncio
async def test_fetch_twice():
    async def fake_fetch(n):
        await asyncio.sleep(0)
        return n * 10
    assert await fetch_twice(fake_fetch) == [10, 20]
```

Async FastAPI client (for testing async dependencies end-to-end):

```python
import httpx

@pytest.mark.asyncio
async def test_async_client():
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as ac:
        r = await ac.get("/users/1")
    assert r.status_code in (200, 404)
```

Mock outgoing HTTP calls made with httpx using `respx`:

```python
import respx, httpx

@respx.mock
def test_weather():
    respx.get("https://api.weather.example/pune").mock(return_value=httpx.Response(200, json={"temp": 30}))
    assert weather.temperature("pune") == 30
```

---

## 8. Database tests

Options from fastest to most realistic:

1. **Fake repository** (in-memory dict) for unit tests of business logic.
2. **SQLite in-memory** with SQLAlchemy. Fast, but SQL dialect differences (JSONB, `FOR UPDATE`) can hide bugs.
3. **Real Postgres in Docker** via **Testcontainers**, wrapping each test in a transaction that's rolled back.

```python
# conftest.py
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from testcontainers.postgres import PostgresContainer   # pip install testcontainers[postgres]
from myapp.models import Base

@pytest.fixture(scope="session")
def engine():
    with PostgresContainer("postgres:16") as pg:          # starts a real database once per test run
        eng = create_engine(pg.get_connection_url())
        Base.metadata.create_all(eng)
        yield eng

@pytest.fixture
def session(engine):
    conn = engine.connect()
    trans = conn.begin()
    s = Session(bind=conn, join_transaction_mode="create_savepoint")
    yield s
    s.close()
    trans.rollback()                                     # every test starts with a clean database
    conn.close()
```

---

## 9. Property-based testing with Hypothesis

Instead of picking examples, describe **properties** that must always hold; Hypothesis generates hundreds of
inputs, including nasty edge cases, and shrinks failures to the smallest example.

```python
from hypothesis import given, strategies as st
from pricing import apply_discount

@given(price=st.integers(min_value=0, max_value=10**9), percent=st.integers(0, 100))
def test_discount_never_negative_or_increases(price, percent):
    result = apply_discount(price, percent)
    assert 0 <= result <= price

@given(st.lists(st.integers()))
def test_sort_is_idempotent(xs):
    assert sorted(sorted(xs)) == sorted(xs)

import json
@given(st.dictionaries(st.text(), st.integers()))
def test_json_roundtrip(d):
    assert json.loads(json.dumps(d)) == d
```

Great for parsers, serializers, money math, and anything with invariants.

---

## 10. Coverage, benchmarks, CI

```bash
pip install pytest-cov pytest-benchmark pytest-xdist
pytest --cov=myapp --cov-report=term-missing     # which lines never ran
pytest -n auto                                    # run tests in parallel on all cores
```

Coverage shows what's **not** tested; 100% coverage doesn't mean bug-free. Aim for high coverage of business logic.

```python
def test_json_speed(benchmark):
    data = {"items": list(range(1000))}
    benchmark(json.dumps, data)
```

Quick timing without plugins: `python -m timeit -s "import json; d=list(range(1000))" "json.dumps(d)"`.

A minimal GitHub Actions workflow:

```yaml
# .github/workflows/test.yml
name: test
on: [push, pull_request]
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: { python-version: "3.13" }
      - run: pip install -e ".[dev]"
      - run: ruff check . && mypy src
      - run: pytest --cov=src -n auto
```

---

## Common mistakes

- Tests that depend on each other or on execution order.
- Tests that hit real external services (flaky, slow, may charge money).
- Patching the wrong import path.
- Mocking your own code so heavily the test proves nothing.
- Sleeping in tests to "wait" for async work. Await it, or poll with a timeout.
- Not testing failure paths (timeouts, 500s, invalid input).
- Using the real clock or randomness without control → flaky tests.

---

## Practice

1. Write parametrized tests for your `is_prime`, `slugify`, and `parse_log` functions from earlier chapters.
2. Test the `OrderService` with a fake payment gateway class (no `Mock`), covering success and failure.
3. Test the Todo API from Chapter 10 with `TestClient`: create, list with pagination, patch, delete, 404, 422.
4. Write a Hypothesis test for `chunked()` from Chapter 06: flattening the chunks gives back the original list, and every chunk except the last has size `n`.
5. Test the LRU cache from Chapter 02: eviction order, update moves to most-recent, capacity 1.

<details>
<summary>Solution (4)</summary>

```python
from hypothesis import given, strategies as st

def chunked(items, n):
    for i in range(0, len(items), n):
        yield items[i:i + n]

@given(st.lists(st.integers()), st.integers(min_value=1, max_value=20))
def test_chunked(items, n):
    chunks = list(chunked(items, n))
    assert [x for c in chunks for x in c] == items
    assert all(len(c) == n for c in chunks[:-1])
    if chunks:
        assert 1 <= len(chunks[-1]) <= n
```
</details>

---

## Interview check
- Unit vs integration vs end-to-end tests?
- What is a pytest fixture? How do scopes work? What is `conftest.py`?
- Mock vs stub vs fake? When should you avoid mocking?
- Why patch where a name is *used* rather than where it's defined?
- How do you test a FastAPI endpoint that depends on a database?
- What is property-based testing?
- Does 100% coverage mean no bugs?

<details>
<summary>Answers</summary>

**Unit vs integration vs end-to-end tests?**
Unit tests check one function or class in isolation: fast, many. Integration tests check components together with real dependencies (DB, Redis, HTTP): slower, fewer. End-to-end tests drive the whole system like a user: slowest, a handful for critical flows. This is the test pyramid.

**What is a pytest fixture? How do scopes work? What is `conftest.py`?**
A fixture is a function that provides setup (and teardown after `yield`) to tests that name it as a parameter. Scopes — function (default), class, module, package, session — control how often it's created. `conftest.py` holds fixtures shared by all tests in its directory without imports.

**Mock vs stub vs fake? When should you avoid mocking?**
Stub: returns canned answers. Mock: also records calls so you can assert how it was used. Fake: a working lightweight implementation (an in-memory repository). Avoid mocking what you own and what's cheap to run for real (pure functions, the DB via testcontainers); over-mocking tests implementation details and breaks on refactors.

**Why patch where a name is *used* rather than where it's defined?**
`patch` replaces a name in a namespace. If `service.py` does `from client import fetch`, then `service.fetch` is its own reference, so patching `client.fetch` doesn't affect it — patch `service.fetch`.

**How do you test a FastAPI endpoint that depends on a database?**
Use `TestClient` / `httpx.AsyncClient(transport=ASGITransport(app))`. Override the DB dependency with `app.dependency_overrides` to point at a test database (testcontainers Postgres, or a transaction rolled back after each test) or a fake repository.

**What is property-based testing?**
Instead of hand-picked examples, you state properties that must hold for all inputs (e.g. `decode(encode(x)) == x`), and a library like Hypothesis generates hundreds of inputs and shrinks failures to a minimal example. It finds edge cases you didn't think of.

**Does 100% coverage mean no bugs?**
No. Coverage only shows which lines ran, not that the assertions were meaningful or that all input combinations, concurrency issues, and integration behaviours were checked. Use it to find untested code, not as a quality score.

</details>
