# Chapter 11 — Databases

## What you'll learn
- SQL essentials for backend engineers
- The DB-API: `sqlite3` and `psycopg` (PostgreSQL)
- Parameterized queries (and SQL injection)
- Transactions, isolation levels, row locking, optimistic locking
- Connection pooling (sync and async)
- **SQLAlchemy 2.0**: Core, ORM, sessions, relationships, the N+1 problem
- Async databases: `asyncpg` and async SQLAlchemy
- Migrations with Alembic
- Indexes and `EXPLAIN`
- Redis as a cache and more; when to use NoSQL

---

## 1. SQL essentials

```sql
CREATE TABLE users (
    id          BIGSERIAL PRIMARY KEY,
    email       TEXT NOT NULL UNIQUE,
    name        TEXT NOT NULL,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE orders (
    id          BIGSERIAL PRIMARY KEY,
    user_id     BIGINT NOT NULL REFERENCES users(id),
    total_cents BIGINT NOT NULL CHECK (total_cents >= 0),
    status      TEXT NOT NULL DEFAULT 'pending',
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_orders_user_created ON orders (user_id, created_at DESC);

-- Each user's total spending, biggest first
SELECT u.name, COUNT(o.id) AS orders, COALESCE(SUM(o.total_cents), 0) AS spent
FROM users u
LEFT JOIN orders o ON o.user_id = u.id AND o.status = 'paid'
GROUP BY u.id, u.name
HAVING COUNT(o.id) > 0
ORDER BY spent DESC
LIMIT 10;
```

Know: `JOIN` types (inner, left), `GROUP BY` / `HAVING`, subqueries, window functions (`ROW_NUMBER() OVER (...)`),
`UPSERT` (`INSERT ... ON CONFLICT DO UPDATE`), constraints (`UNIQUE`, `FOREIGN KEY`, `CHECK`).

---

## 2. DB-API with `sqlite3` (built in)

Every Python SQL driver follows the same interface (PEP 249): `connect → cursor → execute → fetch → commit`.

```python
import sqlite3

conn = sqlite3.connect("shop.db")
conn.row_factory = sqlite3.Row                    # rows behave like dicts
conn.execute("PRAGMA foreign_keys = ON")

conn.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY,
        email TEXT NOT NULL UNIQUE,
        name TEXT NOT NULL
    )
""")

with conn:                                         # a transaction: commit on success, rollback on error
    conn.execute("INSERT INTO users (email, name) VALUES (?, ?)", ("asha@x.com", "Asha"))
    conn.executemany(
        "INSERT INTO users (email, name) VALUES (?, ?)",
        [("ravi@x.com", "Ravi"), ("li@x.com", "Li")],
    )

for row in conn.execute("SELECT id, email, name FROM users WHERE name LIKE ?", ("%a%",)):
    print(row["id"], row["email"], row["name"])

user = conn.execute("SELECT * FROM users WHERE id = ?", (1,)).fetchone()
print(dict(user) if user else None)
conn.close()
```

SQLite is perfect for tests, prototypes, and small apps. For multi-user services use **PostgreSQL**.

### PostgreSQL with psycopg 3

```bash
pip install "psycopg[binary,pool]"
```

```python
import psycopg
from psycopg.rows import dict_row

with psycopg.connect("postgresql://app:secret@localhost:5432/shop", row_factory=dict_row) as conn:
    with conn.cursor() as cur:
        cur.execute("SELECT id, email FROM users WHERE id = %s", (1,))
        print(cur.fetchone())
    conn.commit()
```

Placeholders differ by driver: `?` (sqlite3), `%s` or `%(name)s` (psycopg), `$1` (asyncpg), `:name` (SQLAlchemy `text()`).

---

## 3. SQL injection: always parameterize

```python
email = "x' OR '1'='1"

# ❌ NEVER: user input becomes part of the SQL code
conn.execute(f"SELECT * FROM users WHERE email = '{email}'")     # returns ALL users

# ✅ ALWAYS: the driver sends data separately from the SQL
conn.execute("SELECT * FROM users WHERE email = ?", (email,))     # returns nothing
```

Parameters can't be used for identifiers (table/column names). For dynamic `ORDER BY`, map user input to a
fixed allowlist:

```python
SORTS = {"newest": "created_at DESC", "price": "total_cents ASC"}
order_by = SORTS.get(user_sort, "created_at DESC")
```

---

## 4. Transactions

A **transaction** groups statements so they all succeed or all fail. ACID:

- **Atomicity**: all or nothing.
- **Consistency**: constraints always hold.
- **Isolation**: concurrent transactions don't see each other's half-done work.
- **Durability**: once committed, it survives crashes.

Money transfer:

```python
def transfer(conn: psycopg.Connection, from_id: int, to_id: int, cents: int) -> None:
    with conn.transaction():                                     # BEGIN ... COMMIT (or ROLLBACK on exception)
        with conn.cursor() as cur:
            # lock both rows in a consistent order to avoid deadlocks
            first, second = sorted([from_id, to_id])
            cur.execute("SELECT id, balance FROM accounts WHERE id IN (%s, %s) ORDER BY id FOR UPDATE",
                        (first, second))
            balances = {r[0]: r[1] for r in cur.fetchall()}
            if balances.get(from_id, 0) < cents:
                raise ValueError("insufficient funds")            # → rollback
            cur.execute("UPDATE accounts SET balance = balance - %s WHERE id = %s", (cents, from_id))
            cur.execute("UPDATE accounts SET balance = balance + %s WHERE id = %s", (cents, to_id))
```

`SELECT ... FOR UPDATE` locks the rows until the transaction ends, so two concurrent transfers can't both read the
old balance (the "lost update" problem). `FOR UPDATE SKIP LOCKED` is how you build a job queue in Postgres:
each worker grabs rows nobody else has locked.

### Isolation levels

| Level | Prevents | Notes |
|---|---|---|
| Read Uncommitted | — | Postgres treats as Read Committed |
| **Read Committed** | dirty reads | Postgres default |
| Repeatable Read | + non-repeatable reads | snapshot for the whole transaction |
| Serializable | + phantoms, write skew | safest; may fail with serialization errors → retry |

- **Dirty read**: seeing another transaction's uncommitted data.
- **Non-repeatable read**: reading the same row twice gives different values.
- **Phantom**: re-running a query returns new rows.

### Optimistic locking

Instead of locking, detect conflicts with a version column. Good when conflicts are rare:

```python
cur.execute(
    "UPDATE products SET stock = %s, version = version + 1 WHERE id = %s AND version = %s",
    (new_stock, product_id, read_version),
)
if cur.rowcount == 0:
    raise ConflictError("product changed, retry")   # someone else updated it first
```

Keep transactions **short**. Never call external APIs (payments, email) inside a DB transaction.

---

## 5. Connection pooling

Opening a DB connection costs a TCP handshake, TLS, and authentication: often 5–50 ms. Postgres also
starts a **process per connection**, so 5,000 connections can take down the database. A **pool** keeps a few
connections open and lends them out.

```python
from psycopg_pool import ConnectionPool

pool = ConnectionPool("postgresql://app:secret@localhost/shop", min_size=2, max_size=10, timeout=5)

def get_user(user_id: int):
    with pool.connection() as conn:              # borrow; returned to the pool automatically
        return conn.execute("SELECT * FROM users WHERE id = %s", (user_id,)).fetchone()
```

Sizing: total connections = pool size × processes × instances. 4 instances × 4 workers × 10 = 160 connections;
make sure Postgres `max_connections` allows it, or put **PgBouncer** in front.

---

## 6. SQLAlchemy 2.0

The most used Python database toolkit. Two layers:
- **Core**: build SQL with Python expressions, dialect-independent.
- **ORM**: map classes to tables, track changes, load relationships.

```bash
pip install "sqlalchemy>=2.0" psycopg[binary]
```

### Models

```python
from datetime import datetime
from sqlalchemy import ForeignKey, String, func, create_engine, select
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship, Session

class Base(DeclarativeBase):
    pass

class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True)
    name: Mapped[str]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    orders: Mapped[list["Order"]] = relationship(back_populates="user")

class Order(Base):
    __tablename__ = "orders"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    total_cents: Mapped[int]
    status: Mapped[str] = mapped_column(default="pending")
    user: Mapped[User] = relationship(back_populates="orders")

engine = create_engine("sqlite:///shop.db", echo=False, pool_pre_ping=True)
# Postgres: create_engine("postgresql+psycopg://app:secret@localhost/shop", pool_size=10, max_overflow=5)
Base.metadata.create_all(engine)        # dev only; use Alembic migrations in real projects
```

### CRUD with a Session

```python
with Session(engine) as session, session.begin():      # transaction; commits at the end of the block
    asha = User(email="asha@x.com", name="Asha")
    asha.orders = [Order(total_cents=1500), Order(total_cents=700, status="paid")]
    session.add(asha)

with Session(engine) as session:
    user = session.scalars(select(User).where(User.email == "asha@x.com")).one()
    print(user.name, [o.total_cents for o in user.orders])

    stmt = (
        select(User.name, func.sum(Order.total_cents).label("spent"))
        .join(Order)
        .where(Order.status == "paid")
        .group_by(User.id)
        .order_by(func.sum(Order.total_cents).desc())
    )
    for name, spent in session.execute(stmt):
        print(name, spent)

    user.name = "Asha K"        # the session tracks changes (unit of work)
    session.commit()            # UPDATE sent here
```

The **Session** is a "unit of work": it remembers objects you loaded or added, and flushes all changes in one
transaction at `commit()`. One session per request, never shared between threads/tasks.

### The N+1 query problem ⭐

```python
users = session.scalars(select(User)).all()       # 1 query
for u in users:
    print(len(u.orders))                           # +1 query PER user (lazy loading) → N+1
```

With 1,000 users that's 1,001 queries. Fix by loading eagerly:

```python
from sqlalchemy.orm import selectinload, joinedload

users = session.scalars(select(User).options(selectinload(User.orders))).all()   # 2 queries total
```

`selectinload` (separate `IN (...)` query) is best for collections; `joinedload` (SQL JOIN) for single related
objects. Set `echo=True` in development to see every query. Django ORM has the same problem (fix with `select_related` / `prefetch_related`).

### Bulk operations

Inserting 100,000 rows one by one through the ORM is slow. Use bulk statements:

```python
from sqlalchemy import insert
session.execute(insert(Order), [{"user_id": 1, "total_cents": i} for i in range(10_000)])
```

For maximum speed in Postgres, use `COPY` (psycopg: `cur.copy("COPY orders (...) FROM STDIN")`).

---

## 7. Async databases

For async web apps (FastAPI with `async def`), use an async driver so queries don't block the event loop.

### asyncpg (fastest Postgres driver)

```python
import asyncio
import asyncpg

async def main():
    pool = await asyncpg.create_pool("postgresql://app:secret@localhost/shop", min_size=2, max_size=10)
    async with pool.acquire() as conn:
        async with conn.transaction():
            row = await conn.fetchrow("SELECT id, email FROM users WHERE id = $1", 1)
            print(dict(row) if row else None)
    await pool.close()

asyncio.run(main())
```

### Async SQLAlchemy with FastAPI

```python
from collections.abc import AsyncIterator
from typing import Annotated
from fastapi import Depends, FastAPI, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

engine = create_async_engine("postgresql+asyncpg://app:secret@localhost/shop", pool_size=10)
SessionLocal = async_sessionmaker(engine, expire_on_commit=False)

async def get_session() -> AsyncIterator[AsyncSession]:
    async with SessionLocal() as session:
        yield session

app = FastAPI()

@app.get("/users/{user_id}")
async def get_user(user_id: int, session: Annotated[AsyncSession, Depends(get_session)]):
    user = await session.get(User, user_id)
    if not user:
        raise HTTPException(404)
    return {"id": user.id, "email": user.email}
```

⚠️ In async SQLAlchemy, lazy loading raises errors (it would need hidden I/O). Always use `selectinload` for relationships.

---

## 8. Migrations with Alembic

Schema changes must be versioned and applied the same way in every environment.

```bash
pip install alembic
alembic init migrations
# set sqlalchemy.url and target_metadata = Base.metadata in migrations/env.py
alembic revision --autogenerate -m "add orders.status"
alembic upgrade head      # apply
alembic downgrade -1      # undo one
```

Safe migration rules for zero-downtime deploys:
- Add columns as **nullable** (or with a default), backfill, then add `NOT NULL` later.
- Never rename/drop a column the running app still uses. Expand → migrate code → contract.
- Create indexes `CONCURRENTLY` in Postgres on big tables.

Django has migrations built in (`makemigrations`, `migrate`).

---

## 9. Indexes and EXPLAIN

An **index** is like a book's index: a sorted structure (usually a **B-tree**) that finds rows without reading
the whole table. O(log n) instead of O(n).

```sql
EXPLAIN ANALYZE SELECT * FROM orders WHERE user_id = 42 ORDER BY created_at DESC LIMIT 20;
-- Index Scan using idx_orders_user_created ... (good)
-- Seq Scan on orders ... (bad on a big table: reads every row)
```

Rules:
- Index columns used in `WHERE`, `JOIN`, and `ORDER BY` of frequent queries.
- **Composite index** column order matters: `(user_id, created_at)` serves `WHERE user_id = ?` and `WHERE user_id = ? ORDER BY created_at`, but not `WHERE created_at > ?` alone.
- Indexes speed reads and slow writes (every insert updates them). Don't index everything.
- `LIKE 'abc%'` can use an index; `LIKE '%abc'` cannot (use full-text search / trigram indexes).
- Functions on columns disable plain indexes: `WHERE lower(email) = ?` needs an index on `lower(email)`.

---

## 10. Redis

An in-memory data store: microsecond reads. Used for caching, sessions, rate limiting, locks, queues, leaderboards, pub/sub.

```python
import json
import redis   # pip install redis

r = redis.Redis(host="localhost", port=6379, decode_responses=True)

# Cache-aside pattern
def get_product(pid: int) -> dict:
    key = f"product:{pid}"
    if cached := r.get(key):
        return json.loads(cached)
    product = load_product_from_db(pid)            # slow path
    r.set(key, json.dumps(product), ex=300)        # expire after 5 minutes
    return product

def update_product(pid: int, data: dict) -> None:
    save_product_to_db(pid, data)
    r.delete(f"product:{pid}")                     # invalidate after writing

r.incr("page_views")                               # atomic counter
r.zadd("leaderboard", {"asha": 120, "ravi": 95})   # sorted set
print(r.zrevrange("leaderboard", 0, 9, withscores=True))
r.set("lock:order:42", "worker-1", nx=True, ex=30) # simple distributed lock (set if not exists)
```

Async: `import redis.asyncio as redis`. Chapter 21 builds rate limiters and caches on Redis.

---

## 11. SQL or NoSQL?

| Type | Examples | Good for |
|---|---|---|
| Relational (SQL) | PostgreSQL, MySQL | most business data: users, orders, payments; transactions, joins, constraints |
| Document | MongoDB, DynamoDB (also key-value) | flexible JSON documents, simple access patterns at huge scale |
| Key-value | Redis, DynamoDB | caching, sessions, counters |
| Wide-column | Cassandra, ScyllaDB | massive write throughput, time series |
| Search | Elasticsearch, OpenSearch | full-text search, log analytics |
| Time-series | TimescaleDB, InfluxDB, Prometheus | metrics |

Default to **PostgreSQL** unless you have a specific reason. (Data modeling and sharding trade-offs are covered
in the HLD material: *Databases and Storage.pdf* in the system design guide.)

Python drivers: `pymongo` / `motor` (async MongoDB), `boto3` (DynamoDB), `cassandra-driver`, `elasticsearch`.

---

## Common mistakes

- String-formatting SQL → injection.
- Forgetting to commit (or committing in a loop for each row).
- A new connection per query; or a pool far bigger than the database can handle.
- N+1 queries from lazy loading.
- Long transactions that hold locks while calling external services.
- Sharing one Session across threads or concurrent async tasks.
- Missing indexes on foreign keys and frequent filters.
- Using `float` columns for money (use `NUMERIC` or integer cents).

---

## Practice

1. With `sqlite3`, build `users` and `orders` tables, insert sample data, and write a query for each user's total paid amount.
2. Write `transfer()` with SQLite and verify it rolls back on insufficient funds.
3. Rewrite the models with SQLAlchemy ORM; demonstrate N+1 with `echo=True`, then fix it with `selectinload`.
4. Build a FastAPI endpoint `GET /users/{id}/orders?after=&limit=` with async SQLAlchemy and cursor pagination.
5. Build a Postgres job queue table and a worker that claims jobs with `FOR UPDATE SKIP LOCKED`.

<details>
<summary>Solution (2, SQLite)</summary>

```python
import sqlite3

conn = sqlite3.connect(":memory:")
conn.execute("CREATE TABLE accounts (id INTEGER PRIMARY KEY, balance INTEGER NOT NULL CHECK (balance >= 0))")
conn.executemany("INSERT INTO accounts VALUES (?, ?)", [(1, 100), (2, 50)])
conn.commit()

def transfer(src: int, dst: int, amount: int) -> None:
    with conn:      # BEGIN; COMMIT on success, ROLLBACK on any exception
        conn.execute("UPDATE accounts SET balance = balance - ? WHERE id = ?", (amount, src))
        conn.execute("UPDATE accounts SET balance = balance + ? WHERE id = ?", (amount, dst))

transfer(1, 2, 30)
try:
    transfer(1, 2, 500)          # violates CHECK (balance >= 0)
except sqlite3.IntegrityError as e:
    print("rolled back:", e)
print(conn.execute("SELECT * FROM accounts").fetchall())   # [(1, 70), (2, 80)]
```
</details>

---

## Interview check
- What is SQL injection and how do you prevent it?
- Explain ACID. What are isolation levels and which anomalies do they prevent?
- Pessimistic (`FOR UPDATE`) vs optimistic locking?
- Why use a connection pool? How do you size it?
- What is the N+1 problem? How do you fix it in SQLAlchemy / Django?
- How does a B-tree index work? Why does composite index column order matter?
- How do you run schema migrations without downtime?
- What is the cache-aside pattern? How do you invalidate?

<details>
<summary>Answers</summary>

**What is SQL injection and how do you prevent it?**
Attacker input gets concatenated into SQL and changes the query (`' OR 1=1 --`). Prevent it with parameterised queries (`cur.execute("... WHERE id = %s", (uid,))`) or an ORM — never f-strings. Whitelist identifiers like column names for ORDER BY, and use least-privilege DB users.

**Explain ACID. What are isolation levels and which anomalies do they prevent?**
Atomicity (all or nothing), Consistency (constraints hold), Isolation (concurrent transactions don't interfere), Durability (committed data survives crashes). Isolation levels: Read Uncommitted (dirty reads possible), Read Committed (prevents dirty reads; Postgres default), Repeatable Read (prevents non-repeatable reads; in Postgres also phantoms), Serializable (prevents all anomalies, including write skew; may abort transactions that must be retried).

**Pessimistic (`FOR UPDATE`) vs optimistic locking?**
Pessimistic: lock the row while you work (`SELECT ... FOR UPDATE`) — others wait; good for high contention and short transactions. Optimistic: no lock; keep a `version` column and `UPDATE ... WHERE id=? AND version=?`, retrying if 0 rows changed; good when conflicts are rare.

**Why use a connection pool? How do you size it?**
Opening a DB connection costs a TCP + TLS handshake and authentication (milliseconds) and server memory. A pool reuses connections and caps how many exist. Size it to what the DB can handle (total across all app instances under `max_connections`), often small — about 2× DB CPU cores in total — and measure wait times.

**What is the N+1 problem? How do you fix it in SQLAlchemy / Django?**
Loading N parent rows, then running one query per row for their children: N+1 queries. Fix it with eager loading — SQLAlchemy `selectinload()` / `joinedload()`, Django `select_related()` / `prefetch_related()` — or one explicit JOIN.

**How does a B-tree index work? Why does composite index column order matter?**
A balanced tree of sorted keys: lookups, range scans and ORDER BY take O(log n) page reads. A composite index `(a, b)` is sorted by `a` then `b`, so it serves `WHERE a=?` and `WHERE a=? AND b>?`, but not `WHERE b=?` alone (the leftmost-prefix rule). Put equality columns first, then range/sort columns.

**How do you run schema migrations without downtime?**
Expand–contract: add new nullable columns or tables (backward compatible), deploy code that writes both, backfill in batches, switch reads, then drop the old column in a later release. Avoid long table-locking operations — create indexes `CONCURRENTLY`, and add constraints `NOT VALID` then validate.

**What is the cache-aside pattern? How do you invalidate?**
On read, check the cache; on a miss, read the DB and populate the cache with a TTL. On write, update the DB and then **delete** the cache key (don't update it, to avoid races). A TTL bounds staleness; versioned keys or events (CDC) handle stricter needs.

</details>
