# Chapter 18 — Project Layout, Frameworks, Dependency Injection

## What you'll learn
- Packaging a modern Python project with `pyproject.toml`
- Dependency management: pip + venv, uv, Poetry, lock files
- A production-grade folder layout for a FastAPI service
- Layered / hexagonal (clean) architecture in Python
- Dependency Injection: manual wiring, FastAPI `Depends`, containers
- Tooling: ruff, mypy, pre-commit, Makefile
- Choosing a framework: FastAPI vs Django vs Flask vs Litestar
- Monolith vs microservices, monorepos

---

## 1. `pyproject.toml`

One file describes your project, its dependencies, and tool settings:

```toml
[project]
name = "orders-service"
version = "1.4.0"
requires-python = ">=3.12"
dependencies = [
    "fastapi>=0.115",
    "uvicorn[standard]>=0.30",
    "pydantic-settings>=2.4",
    "sqlalchemy[asyncio]>=2.0",
    "asyncpg>=0.29",
    "redis>=5.0",
    "httpx>=0.27",
    "structlog>=24.1",
]

[project.optional-dependencies]
dev = ["pytest", "pytest-asyncio", "pytest-cov", "ruff", "mypy", "testcontainers[postgres]"]

[project.scripts]
orders-worker = "orders.worker:main"     # installs a command-line entry point

[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[tool.ruff]
line-length = 100
[tool.ruff.lint]
select = ["E", "F", "I", "B", "UP", "S", "ASYNC"]   # errors, imports, bugbear, pyupgrade, security, async

[tool.mypy]
strict = true

[tool.pytest.ini_options]
testpaths = ["tests"]
asyncio_mode = "auto"
```

```bash
pip install -e ".[dev]"      # editable install: code changes apply without reinstalling
```

### Dependency managers

| Tool | Lock file | Notes |
|---|---|---|
| pip + `requirements.txt` | `pip freeze` / `pip-tools` (`pip-compile`) | universal, manual |
| **uv** | `uv.lock` | very fast (Rust), manages Python versions too: `uv init`, `uv add fastapi`, `uv sync`, `uv run pytest` |
| Poetry | `poetry.lock` | mature, popular |
| PDM, Hatch | yes | alternatives |

Always commit a **lock file** so every environment installs exactly the same versions. Ranges in
`pyproject.toml` describe what's compatible; the lock file pins what's installed.

---

## 2. A production folder layout

```
orders-service/
├── pyproject.toml
├── uv.lock
├── Dockerfile
├── Makefile
├── .env.example                 ← documented settings, no real secrets
├── alembic.ini
├── migrations/                  ← Alembic migration scripts
├── src/
│   └── orders/
│       ├── __init__.py
│       ├── main.py              ← create_app(): wiring, routers, middleware, lifespan
│       ├── config.py            ← Settings (pydantic-settings)
│       ├── api/                 ← HTTP layer: routers, request/response schemas, dependencies
│       │   ├── __init__.py
│       │   ├── deps.py
│       │   ├── schemas.py
│       │   └── routes/
│       │       ├── orders.py
│       │       └── health.py
│       ├── domain/              ← pure business logic: entities, rules, errors (no FastAPI, no SQL)
│       │   ├── models.py
│       │   ├── errors.py
│       │   └── services.py
│       ├── adapters/            ← infrastructure: DB repos, payment client, cache, queue
│       │   ├── db.py
│       │   ├── repositories.py
│       │   ├── payments.py
│       │   └── cache.py
│       └── worker.py            ← background consumer entry point
└── tests/
    ├── conftest.py
    ├── unit/                    ← domain tests with fakes (fast)
    └── integration/             ← API + real DB tests
```

Why the **`src/` layout**? Tests run against the *installed* package, not files that happen to be in the
current directory, which catches packaging mistakes early.

---

## 3. Layered / hexagonal architecture

```
          ┌──────────── api (FastAPI routes) ────────────┐
          │                                               │
          ▼                                               │
     domain services  ──uses──>  ports (Protocols)        │
     (business rules)               ▲                     │
                                    │ implemented by       │
                         adapters (Postgres, Redis, Stripe, Kafka)
```

**The dependency rule:** inner layers never import outer ones. `domain/` doesn't import FastAPI, SQLAlchemy,
or httpx. That keeps business logic testable in milliseconds and lets you swap infrastructure.

```python
# domain/models.py
from dataclasses import dataclass, field
from enum import StrEnum

class Status(StrEnum):
    PENDING = "pending"
    PAID = "paid"

@dataclass
class Order:
    id: int | None
    user_id: int
    total_cents: int
    status: Status = Status.PENDING

# domain/errors.py
class DomainError(Exception): ...
class OrderNotFound(DomainError): ...
class PaymentDeclined(DomainError): ...

# domain/services.py
from typing import Protocol

class OrderRepository(Protocol):
    async def get(self, order_id: int) -> Order | None: ...
    async def save(self, order: Order) -> Order: ...

class PaymentGateway(Protocol):
    async def charge(self, user_id: int, cents: int, idempotency_key: str) -> bool: ...

class OrderService:
    def __init__(self, repo: OrderRepository, payments: PaymentGateway):
        self.repo = repo
        self.payments = payments

    async def pay(self, order_id: int) -> Order:
        order = await self.repo.get(order_id)
        if order is None:
            raise OrderNotFound(order_id)
        if order.status == Status.PAID:
            return order                                   # idempotent
        ok = await self.payments.charge(order.user_id, order.total_cents, f"order-{order.id}")
        if not ok:
            raise PaymentDeclined(order_id)
        order.status = Status.PAID
        return await self.repo.save(order)
```

Unit test with fakes, no database or network:

```python
class FakeRepo:
    def __init__(self, *orders): self.data = {o.id: o for o in orders}
    async def get(self, oid): return self.data.get(oid)
    async def save(self, o): self.data[o.id] = o; return o

class FakePayments:
    def __init__(self, ok=True): self.ok, self.calls = ok, 0
    async def charge(self, user_id, cents, idempotency_key): self.calls += 1; return self.ok

async def test_pay_marks_order_paid():
    svc = OrderService(FakeRepo(Order(1, 42, 999)), FakePayments())
    assert (await svc.pay(1)).status == Status.PAID
```

Don't over-engineer small services: for a 5-endpoint CRUD app, `routes + models + db` in three files is fine.
Introduce layers when business logic grows.

---

## 4. Dependency Injection

**DI** = an object receives its dependencies instead of creating them. Benefits: testability, swapping
implementations, one place to configure everything.

### Manual wiring (the "composition root")

```python
# main.py
from contextlib import asynccontextmanager
from fastapi import FastAPI
import httpx
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker

from orders.config import Settings
from orders.adapters.repositories import SqlOrderRepository
from orders.adapters.payments import HttpPaymentGateway
from orders.api.routes import orders, health

def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        engine = create_async_engine(settings.database_url, pool_size=settings.db_pool_size)
        http = httpx.AsyncClient(base_url=settings.payments_url, timeout=5)
        app.state.sessionmaker = async_sessionmaker(engine, expire_on_commit=False)
        app.state.payments = HttpPaymentGateway(http)
        yield
        await http.aclose()
        await engine.dispose()

    app = FastAPI(lifespan=lifespan)
    app.include_router(health.router)
    app.include_router(orders.router, prefix="/api/v1")
    return app

app = create_app()
```

### FastAPI `Depends` builds per-request objects

```python
# api/deps.py
from typing import Annotated, AsyncIterator
from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

async def get_session(request: Request) -> AsyncIterator[AsyncSession]:
    async with request.app.state.sessionmaker() as session:
        async with session.begin():
            yield session

def get_order_service(request: Request,
                      session: Annotated[AsyncSession, Depends(get_session)]) -> OrderService:
    return OrderService(SqlOrderRepository(session), request.app.state.payments)

OrderServiceDep = Annotated[OrderService, Depends(get_order_service)]

# api/routes/orders.py
@router.post("/orders/{order_id}/pay")
async def pay(order_id: int, svc: OrderServiceDep):
    return await svc.pay(order_id)
```

In tests: `app.dependency_overrides[get_order_service] = lambda: OrderService(FakeRepo(...), FakePayments())`.

### DI containers

Libraries like `dependency-injector`, `punq`, `lagom`, or `svcs` manage object graphs and lifetimes (singleton,
per-request). Most Python teams find manual wiring + FastAPI `Depends` enough; containers help in large
apps with many entry points (API, workers, CLI) sharing the same wiring.

---

## 5. Tooling every project should have

```makefile
# Makefile
.PHONY: install lint test run migrate

install:
	uv sync --all-extras

lint:
	uv run ruff check . && uv run ruff format --check . && uv run mypy src

test:
	uv run pytest --cov=src -n auto

run:
	uv run uvicorn orders.main:app --reload

migrate:
	uv run alembic upgrade head
```

**pre-commit** runs checks before every commit:

```yaml
# .pre-commit-config.yaml
repos:
  - repo: https://github.com/astral-sh/ruff-pre-commit
    rev: v0.6.9
    hooks:
      - id: ruff
        args: [--fix]
      - id: ruff-format
  - repo: https://github.com/pre-commit/mirrors-mypy
    rev: v1.11.2
    hooks:
      - id: mypy
```

```bash
pip install pre-commit && pre-commit install
```

- **ruff**: linter + formatter (replaces flake8, isort, black, pyupgrade), extremely fast.
- **mypy** / **pyright**: static type checking.
- **pytest** + coverage.
- **bandit** / **pip-audit**: security (Chapter 14).

---

## 6. Choosing a framework

| | **FastAPI** | **Django** (+ DRF / Ninja) | **Flask** | **Litestar** |
|---|---|---|---|---|
| Core idea | type-hinted async APIs | full-stack, batteries included | minimal core + extensions | FastAPI-like, more built-ins |
| Async | native | supported (views, ORM partially) | limited | native |
| ORM | bring your own (SQLAlchemy, SQLModel) | Django ORM built in | bring your own | bring your own |
| Admin UI | no | **yes, excellent** | extensions | no |
| Auth, migrations, forms | DIY / libraries | built in | extensions | some built in |
| Validation | Pydantic | serializers / Ninja uses Pydantic | marshmallow etc. | msgspec / Pydantic |
| Best for | microservices, high-concurrency APIs, ML serving | product backends with lots of CRUD and admin, quick delivery | small apps, simple services | modern APIs wanting more structure |

Django quick map (since many companies use it):

| Concept | Django |
|---|---|
| Project / apps | `django-admin startproject`, `manage.py startapp orders` |
| Models + ORM | `class Order(models.Model)`, `Order.objects.filter(user=u).select_related("user")` |
| Migrations | `makemigrations`, `migrate` |
| URLs → views | `urls.py`, function or class-based views |
| API | Django REST Framework serializers + viewsets, or Django Ninja |
| Background jobs | Celery |
| Settings | `settings.py` (+ `django-environ`) |
| Admin | `admin.site.register(Order)` |

(The Java guide's Spring/Hibernate chapter maps to: FastAPI/Django ≈ Spring Boot, SQLAlchemy/Django ORM ≈ Hibernate,
`Depends` ≈ Spring DI, Pydantic ≈ Bean Validation + Jackson.)

---

## 7. Monolith, modular monolith, microservices

- **Monolith**: one deployable. Simple to develop, test, and deploy. Start here.
- **Modular monolith**: one deployable with strict internal module boundaries (each module owns its tables and exposes a Python interface). The best default for most teams.
- **Microservices**: many independently deployable services. Independent scaling and team autonomy, at the cost of network calls, distributed transactions, observability needs, and operational overhead.

Split a service out when there's a real reason: a different scaling profile (CPU-heavy ML), a separate team, or a
different release cadence. (Trade-offs in depth: HLD guide, Part 1.)

**Monorepo** (many services in one repo, with shared libraries) vs **polyrepo**: Python monorepos commonly use
uv workspaces or Pants to manage multiple packages.

---

## Common mistakes

- No lock file → "works on my machine".
- Business logic inside route handlers (untestable without HTTP and a database).
- Domain code importing FastAPI or SQLAlchemy.
- Global singletons for DB sessions instead of per-request sessions.
- Circular imports between modules (usually a sign the layers are mixed; move shared types to a lower layer).
- Microservices on day one.

---

## Practice

1. Create a project with `uv init`, add FastAPI, ruff, mypy, pytest, and a Makefile with `lint`, `test`, `run`.
2. Restructure the Todo API (Chapter 10) into `api/`, `domain/`, `adapters/` with a `TodoRepository` Protocol and both in-memory and SQLite implementations.
3. Write unit tests for the domain service using fakes, and integration tests for the API using `dependency_overrides`.
4. Add pre-commit with ruff and mypy; make a commit that fails the check, then fix it.
5. Build the same 3-endpoint API in Django REST Framework and compare the amount of code and what you got for free.

---

## Interview check
- What goes in `pyproject.toml`? Why commit a lock file?
- How would you structure a medium-sized FastAPI service?
- What is hexagonal/clean architecture? What's the dependency rule?
- What is dependency injection and how does FastAPI support it?
- FastAPI vs Django vs Flask: when would you choose each?
- Monolith vs microservices? What is a modular monolith?

<details>
<summary>Answers</summary>

**What goes in `pyproject.toml`? Why commit a lock file?**
Project metadata (name, version, Python requirement), dependencies and optional groups, the build backend, entry-point scripts, and tool configuration (ruff, mypy, pytest, coverage). Commit a lock file (`uv.lock`, `poetry.lock`) so every machine, CI run, and deploy installs exactly the same versions — reproducible builds and no surprise upgrades.

**How would you structure a medium-sized FastAPI service?**
A `src/app/` package split by feature or layer: `api/` (routers, schemas), `services/` (business logic), `domain/` (entities), `repositories/` or `db/` (models, queries), `core/` (config, logging, security), `main.py` (app factory), plus `tests/` mirroring the structure, `migrations/` (Alembic), `pyproject.toml`, and a Dockerfile.

**What is hexagonal/clean architecture? What's the dependency rule?**
Business logic sits at the centre, with no imports of frameworks, databases, or HTTP. The outside world connects through ports (interfaces) and adapters (Postgres repository, FastAPI routes, Kafka publisher). The dependency rule: source-code dependencies point **inward** only, so the core can be tested and frameworks swapped.

**What is dependency injection and how does FastAPI support it?**
Objects receive their dependencies from outside (constructor or function parameters) instead of creating them, which makes them testable and configurable. FastAPI's `Depends` builds dependencies per request (DB session, current user, settings), chains them, handles cleanup via `yield`, and lets tests swap them with `dependency_overrides`.

**FastAPI vs Django vs Flask: when would you choose each?**
FastAPI: async APIs and microservices, typed validation, automatic OpenAPI. Django: full-stack apps that need an ORM, admin, auth, and migrations out of the box ("batteries included"), CRUD-heavy products. Flask: small or simple apps, or when you want to pick every component yourself.

**Monolith vs microservices? What is a modular monolith?**
Monolith: one deployable — simple to develop, test, and transact, but it scales and deploys as one unit. Microservices: independently deployable services owned by teams — independent scaling and releases, at the cost of network calls, distributed data, and operational complexity. A modular monolith is one deployable with strict internal module boundaries (own data, explicit interfaces): most of the structure, little of the ops cost, and modules can be extracted later.

</details>
