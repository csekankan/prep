# Chapter 11 — Databases

## What you'll learn
- What a relational database is, and enough SQL to be productive
- Connecting from Go with `database/sql` and connection **pooling**
- Running queries safely (**SQL injection** prevention)
- **Transactions**: all-or-nothing changes (the money-transfer problem)
- Preventing double bookings, optimistic locking
- Bulk inserts, pagination, the N+1 problem
- Tools: pgx, sqlc, GORM, migrations; and a glance at Redis

---

## 1. Databases in plain words

A **relational database** (PostgreSQL, MySQL) stores data in **tables**, like spreadsheets with strict columns:

```
users                               orders
+----+--------+-----------------+   +----+---------+--------------+---------+
| id | name   | email           |   | id | user_id | amount_paise | status  |
+----+--------+-----------------+   +----+---------+--------------+---------+
| 1  | Asha   | asha@x.com      |   | 10 | 1       | 49900        | PAID    |
| 2  | Ravi   | ravi@x.com      |   | 11 | 1       | 12000        | PENDING |
+----+--------+-----------------+   +----+---------+--------------+---------+
```

- **Primary key** (`id`): uniquely identifies a row.
- **Foreign key** (`orders.user_id` → `users.id`): links tables.
- **Index**: like a book's index, it makes lookups by a column fast.
- **Constraints**: rules the database enforces (`NOT NULL`, `UNIQUE`, `CHECK (amount > 0)`).

### SQL crash course

```sql
CREATE TABLE books (
    id         BIGSERIAL PRIMARY KEY,
    title      TEXT NOT NULL,
    price      BIGINT NOT NULL CHECK (price >= 0),
    available  BOOLEAN NOT NULL DEFAULT true,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

INSERT INTO books (title, price) VALUES ('Dune', 49900);
SELECT id, title, price FROM books WHERE price < 50000 ORDER BY price DESC LIMIT 10;
UPDATE books SET available = false WHERE id = 1;
DELETE FROM books WHERE id = 1;

-- Join: orders with user names
SELECT o.id, u.name, o.amount_paise
FROM orders o JOIN users u ON u.id = o.user_id
WHERE o.status = 'PAID';

-- Aggregate: total spent per user
SELECT user_id, SUM(amount_paise) AS total FROM orders GROUP BY user_id;

CREATE INDEX idx_orders_user ON orders(user_id);
```

### Run Postgres locally (with Docker)

```bash
docker run -d --name pg -e POSTGRES_PASSWORD=secret -p 5432:5432 postgres:17
# connection string: postgres://postgres:secret@localhost:5432/postgres?sslmode=disable
```

---

## 2. Connecting: `database/sql` and the pool

```bash
go get github.com/jackc/pgx/v5
```

```go
package main

import (
	"context"
	"database/sql"
	"log"
	"time"

	_ "github.com/jackc/pgx/v5/stdlib" // registers the "pgx" driver (the _ means: import only for side effects)
)

func openDB(dsn string) (*sql.DB, error) {
	db, err := sql.Open("pgx", dsn) // doesn't connect yet
	if err != nil {
		return nil, err
	}
	db.SetMaxOpenConns(25)                  // at most 25 connections to the DB
	db.SetMaxIdleConns(25)                  // keep them ready for reuse
	db.SetConnMaxLifetime(30 * time.Minute) // recycle old connections

	ctx, cancel := context.WithTimeout(context.Background(), 5*time.Second)
	defer cancel()
	if err := db.PingContext(ctx); err != nil { // actually connect and check
		return nil, err
	}
	return db, nil
}

func main() {
	db, err := openDB("postgres://postgres:secret@localhost:5432/postgres?sslmode=disable")
	if err != nil {
		log.Fatal(err)
	}
	defer db.Close()
	log.Println("connected")
}
```

### What is a connection pool? ⭐

Opening a database connection is slow (network handshake, authentication). A **pool** keeps a set of open connections
and lends them out: a query borrows one, uses it, and returns it.

`*sql.DB` **is** a pool. Create **one** at startup and share it everywhere; it's safe for concurrent use.

Pool size matters:
- Too small: requests wait for a free connection (latency spikes).
- Too large: the database is overwhelmed. 10 app servers × 25 connections = 250 connections. Postgres's default limit is 100!
- Check `db.Stats()` (`WaitCount`, `InUse`) to see whether requests are waiting.

---

## 3. Queries

```go
type Book struct {
	ID    int64
	Title string
	Price int64
}

// Many rows
func listCheapBooks(ctx context.Context, db *sql.DB, maxPrice int64) ([]Book, error) {
	rows, err := db.QueryContext(ctx,
		"SELECT id, title, price FROM books WHERE price <= $1 AND available ORDER BY price", maxPrice)
	if err != nil {
		return nil, err
	}
	defer rows.Close() // returns the connection to the pool — forgetting this leaks connections!

	var books []Book
	for rows.Next() {
		var b Book
		if err := rows.Scan(&b.ID, &b.Title, &b.Price); err != nil { // copy columns into variables
			return nil, err
		}
		books = append(books, b)
	}
	return books, rows.Err() // errors that happened during iteration
}

// One row
var ErrNotFound = errors.New("not found")

func getBook(ctx context.Context, db *sql.DB, id int64) (Book, error) {
	var b Book
	err := db.QueryRowContext(ctx, "SELECT id, title, price FROM books WHERE id = $1", id).
		Scan(&b.ID, &b.Title, &b.Price)
	if errors.Is(err, sql.ErrNoRows) {
		return b, ErrNotFound
	}
	return b, err
}

// Insert and get the new ID
func createBook(ctx context.Context, db *sql.DB, title string, price int64) (int64, error) {
	var id int64
	err := db.QueryRowContext(ctx,
		"INSERT INTO books (title, price) VALUES ($1, $2) RETURNING id", title, price).Scan(&id)
	return id, err
}

// Update/delete: how many rows changed?
res, err := db.ExecContext(ctx, "UPDATE books SET price = $1 WHERE id = $2", 39900, 7)
n, _ := res.RowsAffected()
```

`$1, $2` are **placeholders** (Postgres syntax; MySQL uses `?`). Values are sent separately from the SQL text.

### SQL injection ⭐ (one of the most common security holes)

```go
// ❌ NEVER build SQL by gluing in user input
query := "SELECT * FROM users WHERE email = '" + email + "'"
// If email is:  ' OR '1'='1   → the query returns EVERY user
// If email is:  '; DROP TABLE users; --   → disaster

// ✅ Placeholders: the input is always treated as data, never as SQL
db.QueryRowContext(ctx, "SELECT id FROM users WHERE email = $1", email)
```

Column names can't be placeholders. For dynamic sorting, use an **allow-list**:

```go
sortColumns := map[string]string{"price": "price", "newest": "created_at"}
col, ok := sortColumns[r.URL.Query().Get("sort")]
if !ok {
	col = "id"
}
query := "SELECT id, title FROM books ORDER BY " + col // safe: col comes from our own map
```

### NULL values

A column that can be `NULL` can't be scanned into a plain `string`. Use `sql.NullString`, `sql.Null[T]`, or a pointer:

```go
var nickname *string // nil if NULL
rows.Scan(&nickname)
```

---

## 4. Transactions: all or nothing ⭐

Transferring ₹500 from Asha to Ravi takes two updates. If the server crashes between them, money disappears.
A **transaction** groups statements so that **either all succeed or none do**.

The four guarantees, **ACID**:
- **Atomicity**: all or nothing.
- **Consistency**: rules (constraints) always hold.
- **Isolation**: concurrent transactions don't see each other's half-done work.
- **Durability**: once committed, the change survives crashes.

```go
var ErrInsufficientFunds = errors.New("insufficient funds")

func transfer(ctx context.Context, db *sql.DB, fromID, toID, amount int64) (err error) {
	tx, err := db.BeginTx(ctx, nil) // start
	if err != nil {
		return err
	}
	defer func() {
		if err != nil {
			tx.Rollback() // undo everything on any error
		}
	}()

	// Take money only if there's enough (checked atomically by the database)
	res, err := tx.ExecContext(ctx,
		"UPDATE wallets SET balance = balance - $1 WHERE id = $2 AND balance >= $1", amount, fromID)
	if err != nil {
		return err
	}
	if n, _ := res.RowsAffected(); n == 0 {
		return ErrInsufficientFunds
	}

	if _, err = tx.ExecContext(ctx,
		"UPDATE wallets SET balance = balance + $1 WHERE id = $2", amount, toID); err != nil {
		return err
	}
	return tx.Commit() // make it permanent
}
```

Transaction rules:
- Inside a transaction, use `tx` for **every** statement, not `db`.
- Keep transactions **short**. Never call slow external APIs inside one; they hold locks.
- Concurrent transfers in opposite directions can **deadlock** in the database too. Postgres detects it and fails one
  transaction (error code `40P01`). Lock rows in a consistent order (e.g. `SELECT ... FOR UPDATE` on the lower ID first),
  and retry on deadlock or serialization errors.

---

## 5. Concurrency problems in databases

### Preventing double booking

Two users click "book seat 12A" at the same moment. "Check if free, then insert" has a race: both checks pass.

**Best fix: let the database enforce it** with a unique constraint:

```sql
CREATE UNIQUE INDEX one_booking_per_seat ON bookings (show_id, seat);
```

```go
_, err := db.ExecContext(ctx, "INSERT INTO bookings (show_id, seat, user_id) VALUES ($1, $2, $3)", show, seat, user)
var pgErr *pgconn.PgError
if errors.As(err, &pgErr) && pgErr.Code == "23505" { // unique violation
	return ErrSeatTaken // → HTTP 409 Conflict
}
```

### Pessimistic locking: `SELECT ... FOR UPDATE`

Lock the row so others wait until you commit:

```sql
SELECT stock FROM products WHERE id = $1 FOR UPDATE;
-- check stock, then UPDATE, then COMMIT
```

### Optimistic locking: version numbers

Don't lock; detect conflicts instead. Good when conflicts are rare:

```sql
UPDATE documents SET body = $1, version = version + 1
WHERE id = $2 AND version = $3;   -- $3 = the version you read earlier
```

If `RowsAffected() == 0`, someone else changed it first: reload and retry, or tell the user.

---

## 6. Performance essentials

### Indexes

Without an index, `WHERE email = $1` scans every row. With one, it's nearly instant.
Use `EXPLAIN ANALYZE SELECT ...` to see whether a query uses an index.

### The N+1 query problem

```go
// ❌ 1 query for orders + 1 query PER order for its items = 101 queries for 100 orders
for _, o := range orders {
	items, _ := getItems(ctx, o.ID)
	_ = items
}

// ✅ 2 queries total: fetch all items at once, then group them in Go
// SELECT order_id, sku, qty FROM order_items WHERE order_id = ANY($1)
```

### Bulk inserts

Inserting 100,000 rows one by one is slow (100,000 round trips). Use multi-row inserts, or Postgres `COPY` via
pgx's native API:

```go
pool, _ := pgxpool.New(ctx, dsn)
rows := [][]any{{"Asha", "eng"}, {"Ravi", "ops"}}
pool.CopyFrom(ctx, pgx.Identifier{"staff"}, []string{"name", "dept"}, pgx.CopyFromRows(rows))
```

### Pagination

```sql
-- offset: simple, slow for deep pages
SELECT * FROM posts ORDER BY id DESC LIMIT 20 OFFSET 10000;
-- cursor (keyset): fast at any depth
SELECT * FROM posts WHERE id < $1 ORDER BY id DESC LIMIT 20;
```

### Always use a timeout

```go
ctx, cancel := context.WithTimeout(r.Context(), 2*time.Second)
defer cancel()
rows, err := db.QueryContext(ctx, query) // the query is cancelled after 2s
```

---

## 7. Tools you'll meet

| Tool | What it is |
|---|---|
| **pgx** | the best Postgres driver; also has a faster native API (`pgxpool`) |
| **sqlc** | you write SQL; it **generates** type-safe Go functions. Very popular. |
| **sqlx** | small helpers on `database/sql` (scan rows straight into structs) |
| **GORM** | full ORM: work with structs instead of SQL. Convenient, but hides queries (watch out for N+1) |
| **golang-migrate / goose** | **migrations**: versioned SQL files that evolve your schema (`001_create_users.up.sql`) |

sqlc example: write SQL with a name annotation…

```sql
-- name: GetBook :one
SELECT id, title, price FROM books WHERE id = $1;
```

…run `sqlc generate`, and call the generated Go: `book, err := queries.GetBook(ctx, 7)`.

---

## 8. Redis in one minute (cache and more)

**Redis** is an in-memory key-value store: extremely fast, used for caching, sessions, rate limits, queues and leaderboards.

```go
import "github.com/redis/go-redis/v9"

rdb := redis.NewClient(&redis.Options{Addr: "localhost:6379"})

// Cache-aside pattern: check the cache, fall back to the DB, store the result
func getProduct(ctx context.Context, id string) (string, error) {
	val, err := rdb.Get(ctx, "product:"+id).Result()
	if err == nil {
		return val, nil // cache hit
	}
	if !errors.Is(err, redis.Nil) {
		return "", err // a real Redis error
	}
	val, err = loadFromDB(ctx, id) // cache miss
	if err != nil {
		return "", err
	}
	rdb.Set(ctx, "product:"+id, val, 10*time.Minute) // expire after 10 minutes
	return val, nil
}
```

---

## Common mistakes

| Mistake | Fix |
|---|---|
| Building SQL with string concatenation | placeholders (`$1`) always |
| Forgetting `rows.Close()` | `defer rows.Close()` right after the error check |
| Not checking `rows.Err()` | return it after the loop |
| Opening a new `sql.DB` per request | one pool for the whole app |
| No query timeout | context with a deadline |
| Check-then-insert for uniqueness | unique constraint + handle the duplicate error |
| Slow external calls inside a transaction | do them before or after the transaction |
| N+1 queries | JOIN or `WHERE id = ANY($1)` |

---

## Practice

1. Create `books` and `reviews` tables. Write Go functions: add a book, add a review, list books with their average rating (one SQL query with `JOIN` + `AVG` + `GROUP BY`).
2. Implement `transfer` and run 100 concurrent transfers between 5 wallets. Verify the total balance never changes.
3. Implement seat booking with a unique constraint and test 50 goroutines trying to book the same seat; exactly one should succeed.
4. Replace the in-memory store from Chapter 10's books API with Postgres.
5. Add Redis caching to `GET /books/{id}` and invalidate the cache on update/delete.

---

## Interview check
- What is a connection pool and how do you size it?
- What is SQL injection and how do placeholders prevent it?
- Explain ACID. What does a transaction guarantee?
- How do you prevent two users from booking the same seat?
- Optimistic vs pessimistic locking?
- What is the N+1 problem?
- Offset vs cursor pagination?
- What is the cache-aside pattern? What's hard about caching (invalidation, stale data)?
