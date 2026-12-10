# Chapter 10 — Web Servers and REST APIs

## What you'll learn
- How HTTP works: methods, status codes, headers, bodies
- WSGI vs ASGI, and the servers that run Python web apps (Gunicorn, Uvicorn)
- Building a REST API with **FastAPI**: routes, path/query params, request bodies
- Validation and serialization with **Pydantic**
- Dependency injection with `Depends`
- Middleware: logging, request IDs, CORS, timing
- Error handling, pagination, filtering, versioning
- Background tasks, lifespan (startup/shutdown), graceful shutdown
- REST design best practices, idempotency
- A quick look at Django and Flask

---

## 1. HTTP in one page

A request:

```
POST /api/v1/orders HTTP/1.1
Host: shop.example.com
Content-Type: application/json
Authorization: Bearer eyJhbGc...

{"product_id": 7, "quantity": 2}
```

A response:

```
HTTP/1.1 201 Created
Content-Type: application/json
Location: /api/v1/orders/1001

{"id": 1001, "status": "pending"}
```

| Method | Meaning | Safe? | Idempotent? |
|---|---|---|---|
| `GET` | read | yes | yes |
| `POST` | create / action | no | **no** |
| `PUT` | replace whole resource | no | yes |
| `PATCH` | partial update | no | not necessarily |
| `DELETE` | delete | no | yes |

**Idempotent** = doing it twice has the same effect as once. Matters for retries.

| Status | Meaning |
|---|---|
| 200 OK, 201 Created, 204 No Content | success |
| 301/302/307/308 | redirects |
| 400 Bad Request | malformed input |
| 401 Unauthorized | not logged in (missing/invalid credentials) |
| 403 Forbidden | logged in, but not allowed |
| 404 Not Found | no such resource |
| 409 Conflict | state conflict (duplicate, version mismatch) |
| 422 Unprocessable Entity | well-formed but invalid (FastAPI's validation errors) |
| 429 Too Many Requests | rate limited |
| 500 Internal Server Error | bug on the server |
| 502 / 503 / 504 | bad gateway / unavailable / gateway timeout |

---

## 2. WSGI, ASGI, and app servers

Your Python code doesn't talk to sockets directly. An **app server** accepts connections, parses HTTP, and calls
your application through a standard interface:

| Interface | Style | Frameworks | Servers |
|---|---|---|---|
| **WSGI** (2003) | sync, one request per thread/process | Flask, Django (classic) | Gunicorn, uWSGI |
| **ASGI** (2018) | async, supports WebSockets, long-lived connections | FastAPI, Starlette, Django (async), Quart | Uvicorn, Hypercorn, Granian |

A complete WSGI app is just a function:

```python
def app(environ, start_response):
    start_response("200 OK", [("Content-Type", "text/plain")])
    return [b"Hello from WSGI"]
# run: pip install gunicorn && gunicorn main:app
```

An ASGI app is an async function:

```python
async def app(scope, receive, send):
    await send({"type": "http.response.start", "status": 200,
                "headers": [(b"content-type", b"text/plain")]})
    await send({"type": "http.response.body", "body": b"Hello from ASGI"})
# run: pip install uvicorn && uvicorn main:app
```

Frameworks are layers of convenience on top of these.

Production layout:

```
client → load balancer / nginx (TLS, static files, buffering)
       → Gunicorn master managing N Uvicorn worker processes (one per CPU core)
       → your FastAPI app (asyncio inside each worker)
```

---

## 3. First FastAPI app

```bash
pip install "fastapi[standard]"     # includes uvicorn, httpx, pydantic
```

```python
# main.py
from fastapi import FastAPI

app = FastAPI(title="Shop API", version="1.0")

@app.get("/health")
async def health() -> dict:
    return {"status": "ok"}

@app.get("/hello/{name}")
async def hello(name: str, excited: bool = False) -> dict:
    msg = f"Hello, {name}" + ("!" if excited else ".")
    return {"message": msg}
```

```bash
fastapi dev main.py          # or: uvicorn main:app --reload
curl "localhost:8000/hello/Asha?excited=true"
# {"message":"Hello, Asha!"}
```

Open <http://localhost:8000/docs>: FastAPI generates interactive **OpenAPI (Swagger)** docs from your type hints.

- `{name}` in the path → **path parameter** (`name: str`).
- Other function parameters with simple types → **query parameters** (`?excited=true`, converted to `bool`).
- Returned dicts/models are converted to JSON.

### `async def` or `def`?

- Use `async def` if everything inside is async (`await` httpx, asyncpg...).
- Use plain `def` if you call **blocking** libraries (requests, sync SQLAlchemy). FastAPI runs `def` handlers in a thread pool, so they don't block the event loop.
- ⚠️ Never call blocking code inside `async def` (Chapter 08).

---

## 4. Request bodies and validation with Pydantic

```python
from datetime import datetime
from enum import StrEnum
from pydantic import BaseModel, Field, EmailStr, field_validator

class OrderStatus(StrEnum):
    PENDING = "pending"
    PAID = "paid"

class OrderItemIn(BaseModel):
    product_id: int = Field(gt=0)
    quantity: int = Field(ge=1, le=100)

class OrderIn(BaseModel):                      # what clients send
    customer_email: EmailStr                   # pip install "pydantic[email]"
    items: list[OrderItemIn] = Field(min_length=1)
    note: str | None = Field(default=None, max_length=500)

    @field_validator("note")
    @classmethod
    def no_html(cls, v: str | None) -> str | None:
        if v and "<" in v:
            raise ValueError("HTML not allowed")
        return v

class OrderOut(BaseModel):                     # what we return (never expose internal fields)
    id: int
    status: OrderStatus
    items: list[OrderItemIn]
    created_at: datetime
```

```python
from fastapi import FastAPI, HTTPException, status

app = FastAPI()
ORDERS: dict[int, OrderOut] = {}

@app.post("/orders", response_model=OrderOut, status_code=status.HTTP_201_CREATED)
async def create_order(order: OrderIn) -> OrderOut:
    new = OrderOut(id=len(ORDERS) + 1, status=OrderStatus.PENDING,
                   items=order.items, created_at=datetime.now())
    ORDERS[new.id] = new
    return new

@app.get("/orders/{order_id}", response_model=OrderOut)
async def get_order(order_id: int) -> OrderOut:
    if order_id not in ORDERS:
        raise HTTPException(status_code=404, detail="order not found")
    return ORDERS[order_id]
```

Send invalid data and FastAPI answers **422** with exact details, before your code runs:

```json
{"detail": [{"type": "greater_than_equal", "loc": ["body", "items", 0, "quantity"],
             "msg": "Input should be greater than or equal to 1", "input": 0}]}
```

**Separate input and output models** (`OrderIn`, `OrderOut`, `OrderDB`). It stops clients from setting fields like
`id` or `is_admin` (mass assignment) and stops you leaking `password_hash`.

Useful Pydantic tools: `model.model_dump()` (to dict), `Model.model_validate(data)` (from dict),
`model_config = ConfigDict(from_attributes=True)` (build from ORM objects), `pydantic-settings` for config (Chapter 19).

---

## 5. Query parameters: pagination, filtering, sorting

```python
from typing import Annotated, Literal
from fastapi import Query

@app.get("/products")
async def list_products(
    q: Annotated[str | None, Query(max_length=50)] = None,
    category: str | None = None,
    min_price: Annotated[int, Query(ge=0)] = 0,
    sort: Literal["price", "-price", "name"] = "name",
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    cursor: str | None = None,
) -> dict:
    ...
```

**Offset pagination** (`?page=3&size=20`) is simple but slow on big tables and skips/duplicates rows when data
changes. **Cursor (keyset) pagination** (`?after=<last_id>`) is stable and fast:

```sql
SELECT * FROM products WHERE id > :last_seen_id ORDER BY id LIMIT 20;
```

Return `{"items": [...], "next_cursor": "..."}`.

---

## 6. Dependency injection with `Depends`

A **dependency** is a function FastAPI calls before your handler; its result is injected as a parameter.
Use it for DB sessions, current user, settings, pagination, rate limiting.

```python
from typing import Annotated
from fastapi import Depends, Header, HTTPException

class Settings:
    api_key = "secret-key"

def get_settings() -> Settings:
    return Settings()

async def get_db():
    db = {"connected": True}        # e.g. a session from a pool
    try:
        yield db                    # handler runs here
    finally:
        db["connected"] = False     # cleanup after the response (like a context manager)

async def current_user(
    x_api_key: Annotated[str, Header()],
    settings: Annotated[Settings, Depends(get_settings)],
) -> dict:
    if x_api_key != settings.api_key:
        raise HTTPException(status_code=401, detail="invalid API key")
    return {"id": 1, "name": "Asha"}

DB = Annotated[dict, Depends(get_db)]
User = Annotated[dict, Depends(current_user)]

@app.get("/me")
async def me(user: User, db: DB) -> dict:
    return {"user": user, "db": db["connected"]}
```

Dependencies can depend on others; FastAPI resolves the graph and caches each one per request.
In tests you swap them: `app.dependency_overrides[get_db] = fake_db` (Chapter 12).

---

## 7. Routers: organizing a bigger app

```python
# app/routers/orders.py
from fastapi import APIRouter

router = APIRouter(prefix="/orders", tags=["orders"])

@router.get("/{order_id}")
async def get_order(order_id: int): ...

# app/main.py
from fastapi import FastAPI
from app.routers import orders, users

app = FastAPI()
app.include_router(orders.router, prefix="/api/v1")
app.include_router(users.router, prefix="/api/v1")
```

---

## 8. Middleware

Middleware wraps **every** request: logging, timing, request IDs, auth, compression, CORS.

```python
import logging
import time
import uuid
from fastapi import Request
from fastapi.middleware.cors import CORSMiddleware

log = logging.getLogger("access")

@app.middleware("http")
async def access_log(request: Request, call_next):
    request_id = request.headers.get("X-Request-ID", str(uuid.uuid4()))
    start = time.perf_counter()
    response = await call_next(request)          # run the rest of the app
    ms = (time.perf_counter() - start) * 1000
    response.headers["X-Request-ID"] = request_id
    log.info("%s %s %d %.1fms id=%s", request.method, request.url.path,
             response.status_code, ms, request_id)
    return response

app.add_middleware(
    CORSMiddleware,
    allow_origins=["https://shop.example.com"],  # never "*" together with credentials
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
    allow_credentials=True,
)
```

**CORS**: browsers block a page on `site-a.com` from reading responses from `api.site-b.com` unless the API
says it's allowed via `Access-Control-Allow-*` headers. It protects users, not your server; curl ignores it.

Other built-ins: `GZipMiddleware`, `TrustedHostMiddleware`, `HTTPSRedirectMiddleware`.

---

## 9. Consistent errors

Pick one error format and use it everywhere:

```python
from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

class AppError(Exception):
    status = 500
    code = "internal_error"
    def __init__(self, message: str):
        self.message = message

class NotFound(AppError):
    status, code = 404, "not_found"

class Conflict(AppError):
    status, code = 409, "conflict"

@app.exception_handler(AppError)
async def app_error(request: Request, exc: AppError):
    return JSONResponse(status_code=exc.status,
                        content={"error": {"code": exc.code, "message": exc.message}})

@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError):
    return JSONResponse(status_code=422,
                        content={"error": {"code": "validation_error", "details": exc.errors()}})
```

Your services raise `NotFound("order 7 not found")`; handlers stay clean. Many APIs follow
**RFC 9457 Problem Details** (`application/problem+json`) for the error body.

---

## 10. Lifespan, background tasks, graceful shutdown

### Lifespan: create shared resources once

```python
from contextlib import asynccontextmanager
import httpx

@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.http = httpx.AsyncClient(timeout=5)   # startup: connection pools, DB engine, caches
    yield
    await app.state.http.aclose()                   # shutdown: close them cleanly

app = FastAPI(lifespan=lifespan)

@app.get("/rates")
async def rates(request: Request):
    r = await request.app.state.http.get("https://api.exchangerate.host/latest")
    return r.json()
```

### Background tasks: run after the response is sent

```python
from fastapi import BackgroundTasks

def send_welcome_email(email: str) -> None:
    ...

@app.post("/signup", status_code=201)
async def signup(email: str, background: BackgroundTasks):
    background.add_task(send_welcome_email, email)
    return {"ok": True}
```

These run in the same process and are lost if it crashes. For anything that must happen (payments, emails you
can't lose), use a durable queue: Celery, RQ, Arq, or Kafka (Chapter 19).

### Graceful shutdown

On deploy, the orchestrator sends **SIGTERM**. Uvicorn stops accepting new connections, finishes in-flight
requests (up to `--timeout-graceful-shutdown`), runs the lifespan shutdown, then exits. Pair it with readiness
probes (Chapter 19) so the load balancer stops sending traffic first.

---

## 11. REST design best practices

- **Nouns, plural, hierarchical:** `GET /users/42/orders`, not `/getOrdersForUser?id=42`.
- **HTTP methods carry the verb.** For actions that aren't CRUD: `POST /orders/42/cancel`.
- **Correct status codes.** 201 + `Location` for creation, 204 for delete, 404/409/422 for errors.
- **Version** the API: `/api/v1/...` (or a header). Never break existing clients.
- **Pagination** on every list endpoint, with a max page size.
- **Consistent naming** (`snake_case` or `camelCase` everywhere), ISO-8601 UTC timestamps, IDs as strings if they might exceed 2^53 (JavaScript limit).
- **Idempotency keys** for POSTs that create money movements: client sends `Idempotency-Key: <uuid>`; the server stores the result and returns the same response for retries (Chapter 21).
- **Optimistic concurrency** with `ETag` / `If-Match` or a `version` field → `409/412` on conflicts.
- **Rate limiting** with 429 and `Retry-After`.
- **Don't leak internals** in errors.

---

## 12. Django and Flask in brief

| | FastAPI | Django (+ DRF) | Flask |
|---|---|---|---|
| Style | async-first, type hints, minimal | "batteries included": ORM, admin, auth, migrations | micro-framework, pick your own pieces |
| Validation | Pydantic | DRF serializers / forms | extensions (marshmallow) |
| Best for | APIs, microservices, high concurrency | large apps with admin/CRUD, fast delivery | small services, learning |
| Docs | auto OpenAPI | DRF browsable API | extensions |

Flask:

```python
from flask import Flask, jsonify, request

app = Flask(__name__)

@app.post("/orders")
def create_order():
    data = request.get_json()
    return jsonify({"id": 1, **data}), 201
```

Django REST Framework:

```python
# views.py
from rest_framework import viewsets
from .models import Order
from .serializers import OrderSerializer

class OrderViewSet(viewsets.ModelViewSet):      # list/create/retrieve/update/delete in 3 lines
    queryset = Order.objects.all()
    serializer_class = OrderSerializer
```

Chapter 18 compares them in more depth.

---

## Common mistakes

- Blocking calls inside `async def` handlers.
- One model for input, DB and output → mass assignment and data leaks.
- No pagination on list endpoints.
- Returning 200 with `{"error": ...}` instead of a proper status code.
- `allow_origins=["*"]` with credentials.
- Creating HTTP clients / DB engines per request instead of in lifespan.
- Doing critical work in `BackgroundTasks` that must not be lost.

---

## Practice

1. Build a **Todo API**: `POST /todos`, `GET /todos` (filter by `done`, cursor pagination), `GET/PATCH/DELETE /todos/{id}`. Separate `TodoIn`, `TodoPatch` (all optional fields), `TodoOut` models.
2. Add a middleware that logs method, path, status and duration, and adds an `X-Request-ID` header.
3. Add an API-key dependency that protects all write endpoints.
4. Add a consistent error format with `NotFound` and `Conflict` exceptions.
5. Implement `Idempotency-Key` support on `POST /todos`: same key → same response, no duplicate.

<details>
<summary>Solution (1 + 5, in-memory)</summary>

```python
from datetime import datetime, timezone
from typing import Annotated
from fastapi import FastAPI, Header, HTTPException, Query, Response
from pydantic import BaseModel, Field

app = FastAPI()

class TodoIn(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    done: bool = False

class TodoPatch(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    done: bool | None = None

class TodoOut(TodoIn):
    id: int
    created_at: datetime

TODOS: dict[int, TodoOut] = {}
IDEMPOTENCY: dict[str, TodoOut] = {}
next_id = 1

@app.post("/todos", status_code=201, response_model=TodoOut)
def create(todo: TodoIn, idempotency_key: Annotated[str | None, Header()] = None) -> TodoOut:
    global next_id
    if idempotency_key and idempotency_key in IDEMPOTENCY:
        return IDEMPOTENCY[idempotency_key]
    out = TodoOut(id=next_id, created_at=datetime.now(timezone.utc), **todo.model_dump())
    TODOS[out.id] = out
    next_id += 1
    if idempotency_key:
        IDEMPOTENCY[idempotency_key] = out
    return out

@app.get("/todos")
def list_todos(done: bool | None = None, after: int = 0,
               limit: Annotated[int, Query(ge=1, le=100)] = 20) -> dict:
    items = [t for t in sorted(TODOS.values(), key=lambda t: t.id)
             if t.id > after and (done is None or t.done == done)][:limit]
    return {"items": items, "next_cursor": items[-1].id if len(items) == limit else None}

def _get(todo_id: int) -> TodoOut:
    if todo_id not in TODOS:
        raise HTTPException(404, "todo not found")
    return TODOS[todo_id]

@app.get("/todos/{todo_id}", response_model=TodoOut)
def get(todo_id: int) -> TodoOut:
    return _get(todo_id)

@app.patch("/todos/{todo_id}", response_model=TodoOut)
def patch(todo_id: int, changes: TodoPatch) -> TodoOut:
    updated = _get(todo_id).model_copy(update=changes.model_dump(exclude_unset=True))
    TODOS[todo_id] = updated
    return updated

@app.delete("/todos/{todo_id}", status_code=204)
def delete(todo_id: int) -> Response:
    _get(todo_id)
    del TODOS[todo_id]
    return Response(status_code=204)
```

(These handlers are plain `def` and mutate a global, so with real concurrency you'd use a database. In-memory state is per process and is lost on restart.)
</details>

---

## Interview check
- WSGI vs ASGI? Why does FastAPI need ASGI?
- When should a FastAPI handler be `def` vs `async def`?
- What is idempotency? Which HTTP methods are idempotent? How do idempotency keys work?
- 401 vs 403? 400 vs 422? When 409?
- How does FastAPI's `Depends` work? How do you override it in tests?
- Offset vs cursor pagination?
- What is CORS and who enforces it?
- How does graceful shutdown work for a Python web service?

<details>
<summary>Answers</summary>

**WSGI vs ASGI? Why does FastAPI need ASGI?**
WSGI is the synchronous interface (one request per call, blocking) used by Flask and classic Django. ASGI is its async successor: it supports `async def` handlers, many concurrent connections per worker, WebSockets, and lifespan events. FastAPI is built on Starlette, an ASGI framework, so it needs an ASGI server like Uvicorn.

**When should a FastAPI handler be `def` vs `async def`?**
Use `async def` when the handler only awaits async libraries (httpx, asyncpg, async SQLAlchemy). Use plain `def` when it calls blocking code (requests, sync DB drivers, heavy CPU): FastAPI runs those in a thread pool so they don't block the event loop. Never block inside `async def`.

**What is idempotency? Which HTTP methods are idempotent? How do idempotency keys work?**
An operation is idempotent if repeating it has the same effect as doing it once. GET, HEAD, PUT, DELETE and OPTIONS are idempotent; POST is not, and PATCH isn't necessarily. With an idempotency key, the client sends a unique key with a POST, the server stores key → response, and retries with the same key return the stored response instead of charging twice.

**401 vs 403? 400 vs 422? When 409?**
401: not authenticated (no or invalid credentials). 403: authenticated but not allowed. 400: malformed request. 422: well-formed but fails validation (FastAPI's default). 409: conflicts with the current state — duplicate, version mismatch, or invalid state transition.

**How does FastAPI's `Depends` work? How do you override it in tests?**
`Depends(fn)` tells FastAPI to call `fn` (resolving its own dependencies recursively, caching per request) and inject the result; yield-dependencies run cleanup after the response. In tests: `app.dependency_overrides[get_db] = fake_get_db`.

**Offset vs cursor pagination?**
Offset (`?page=5&size=20`) is simple and allows jumping to pages, but gets slower with deep offsets and skips or duplicates rows when data changes. Cursor (`?after=<last id>`) uses an index seek (`WHERE id > ? LIMIT 20`): fast at any depth and stable under inserts, but no random page jumps.

**What is CORS and who enforces it?**
Cross-Origin Resource Sharing: browsers block JavaScript from reading responses from a different origin unless the server allows it with `Access-Control-Allow-*` headers (with preflight `OPTIONS` requests for non-simple requests). The **browser** enforces it; it doesn't protect your API from curl or other servers.

**How does graceful shutdown work for a Python web service?**
On SIGTERM, the server stops accepting new connections, finishes in-flight requests within a timeout, runs lifespan shutdown (close DB pools, flush logs), then exits. Kubernetes marks the pod not-ready first so no new traffic arrives; make `terminationGracePeriodSeconds` longer than your drain timeout.

</details>
