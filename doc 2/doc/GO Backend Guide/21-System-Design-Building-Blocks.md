# Chapter 21 — System Design Building Blocks in Go

## What you'll learn
- Where to study system design theory (the original, language-independent docs)
- **Building blocks you'll implement in Go**: rate limiters, circuit breaker, consistent hashing,
  unique ID generator, URL shortener encoding, LRU cache with TTL, distributed lock, idempotency keys,
  transactional outbox, job scheduler
- Which case studies in the original docs use which building blocks

---

## 1. System design theory: read the original docs (not rewritten here)

High-level design (HLD) doesn't depend on a programming language. Load balancers, CAP, sharding and the
"design Twitter" case studies are the same whether you write Go, Java or Python. So this guide **does not rewrite**
them. Read them directly from the folder next to this guide:

`../JAVA Backend Guide/My Approach to System Designs - A Comprehensive Guide/`

| Read this (in order) | What it covers | Go chapter that implements the ideas |
|---|---|---|
| `Introduction.pdf` | what system design is, how the guide is organized | — |
| `Part 1/How to approach a system design interview question.pdf` | the step-by-step interview method | — |
| `Part 1/CoreSystemDesignPrinciples.pdf` | availability, failover, redundancy, consistency models, CAP, consistent hashing | this chapter (sections 4, 8) |
| `Part 1/Scalability and Performance.pdf` | vertical/horizontal scaling, latency, throughput | 15 Runtime and Performance |
| `Part 1/Networking and Communication.pdf` | protocols, REST/RPC, WebSockets, polling | 09 Networking, 10 REST, 13 Real-time |
| `Part 1/Databases and Storage.pdf` | SQL vs NoSQL, indexing, replication, sharding | 11 Databases |
| `Part 1/Asynchronous Systems.pdf` | queues, pub/sub, event-driven design | 13 Real-time (Kafka/Redis), this chapter (sections 10, 11) |
| `Part 1/Design Patterns.pdf` | architecture-level patterns (circuit breaker, CQRS, saga, etc.) | 17 Design Patterns, this chapter (section 3) |
| `Part 1/Scaling Systems and Security in System Design.pdf` | service discovery, SLA/SLO/SLI, disaster recovery, OAuth/OIDC/SSO | 14 Security, 19 Cloud and Observability |
| `Part 1/Real world architectures, Companies engineering blogs....pdf` | links to real company architectures | — |
| `Part 2/System Design Cheatsheet 1.pdf`, `Cheatsheet 2.pdf` | quick revision sheets, estimation numbers | — |
| `Part 3/0. Index.pdf` … `48. Chat System.pdf` | 48 complete case studies | section 12 below maps each to Go building blocks |

How to combine them: read a theory PDF, then come back here and **build** the matching block in Go. Interviewers
often ask you to code one piece of a design (a rate limiter, an ID generator, an LRU cache) after you draw it.

---

## 2. Building block: rate limiters ⭐

A **rate limiter** caps how many requests a client can make (for example 100/minute), protecting your service from
abuse and overload. It answers "allow or reject?" for each request; rejected requests get HTTP **429 Too Many Requests**.

### Token bucket (allows short bursts)

A bucket holds up to `capacity` tokens and refills at `rate` tokens per second. Each request takes one token; an empty bucket means reject.

```go
package main

import (
	"fmt"
	"sync"
	"time"
)

type TokenBucket struct {
	mu       sync.Mutex
	capacity float64
	tokens   float64
	rate     float64 // tokens added per second
	last     time.Time
}

func NewTokenBucket(capacity, ratePerSec float64) *TokenBucket {
	return &TokenBucket{capacity: capacity, tokens: capacity, rate: ratePerSec, last: time.Now()}
}

func (b *TokenBucket) Allow() bool {
	b.mu.Lock()
	defer b.mu.Unlock()

	now := time.Now()
	b.tokens += now.Sub(b.last).Seconds() * b.rate // refill lazily based on elapsed time
	if b.tokens > b.capacity {
		b.tokens = b.capacity
	}
	b.last = now

	if b.tokens >= 1 {
		b.tokens--
		return true
	}
	return false
}

func main() {
	b := NewTokenBucket(3, 1) // burst of 3, then 1 per second
	for i := range 5 {
		fmt.Println("request", i, "allowed:", b.Allow())
	}
	time.Sleep(1100 * time.Millisecond)
	fmt.Println("after 1s, allowed:", b.Allow())
}
```

Output:

```
request 0 allowed: true
request 1 allowed: true
request 2 allowed: true
request 3 allowed: false
request 4 allowed: false
after 1s, allowed: true
```

In real code, `golang.org/x/time/rate` already implements a token bucket (Chapter 08).

### Sliding window log (precise, uses more memory)

```go
type SlidingWindow struct {
	mu     sync.Mutex
	limit  int
	window time.Duration
	hits   map[string][]time.Time // per client
}

func NewSlidingWindow(limit int, window time.Duration) *SlidingWindow {
	return &SlidingWindow{limit: limit, window: window, hits: map[string][]time.Time{}}
}

func (s *SlidingWindow) Allow(client string) bool {
	s.mu.Lock()
	defer s.mu.Unlock()

	now := time.Now()
	cutoff := now.Add(-s.window)
	h := s.hits[client]
	i := 0
	for i < len(h) && h[i].Before(cutoff) { // drop timestamps outside the window
		i++
	}
	h = h[i:]
	if len(h) >= s.limit {
		s.hits[client] = h
		return false
	}
	s.hits[client] = append(h, now)
	return true
}
```

| Algorithm | Pros | Cons |
|---|---|---|
| Token bucket | allows bursts, tiny memory | slightly less intuitive |
| Leaky bucket | perfectly smooth output | no bursts |
| Fixed window counter | simplest (`INCR key:minute`) | double traffic possible at window edges |
| Sliding window log | exact | stores every timestamp |
| Sliding window counter | good approximation, small memory | approximate |

### Distributed rate limiting with Redis

With many API servers, the counters must be shared. A fixed-window counter in Redis:

```go
func allowRedis(ctx context.Context, rdb *redis.Client, client string, limit int64, window time.Duration) (bool, error) {
	key := fmt.Sprintf("rl:%s:%d", client, time.Now().Unix()/int64(window.Seconds()))
	pipe := rdb.TxPipeline()
	incr := pipe.Incr(ctx, key)
	pipe.Expire(ctx, key, window)
	if _, err := pipe.Exec(ctx); err != nil {
		return true, err // fail open: if Redis is down, don't block all traffic (a business decision)
	}
	return incr.Val() <= limit, nil
}
```

For a token bucket or sliding window in Redis, use a **Lua script** so the read-modify-write is atomic. Return the
headers `X-RateLimit-Limit`, `X-RateLimit-Remaining` and `Retry-After`.

---

## 3. Building block: circuit breaker ⭐

If a downstream service is failing, hammering it with retries makes things worse and ties up your goroutines.
A **circuit breaker** watches failures and "opens" to fail fast.

```
CLOSED  --(too many failures)-->  OPEN  --(after cooldown)-->  HALF-OPEN
   ^                                                             |
   +-------------(trial request succeeds)------------------------+
                  (trial fails → back to OPEN)
```

```go
package main

import (
	"errors"
	"fmt"
	"sync"
	"time"
)

var ErrOpen = errors.New("circuit open")

type state int

const (
	closed state = iota
	open
	halfOpen
)

type Breaker struct {
	mu          sync.Mutex
	state       state
	failures    int
	maxFailures int
	cooldown    time.Duration
	openedAt    time.Time
}

func NewBreaker(maxFailures int, cooldown time.Duration) *Breaker {
	return &Breaker{maxFailures: maxFailures, cooldown: cooldown}
}

func (b *Breaker) Call(fn func() error) error {
	b.mu.Lock()
	if b.state == open {
		if time.Since(b.openedAt) < b.cooldown {
			b.mu.Unlock()
			return ErrOpen // fail fast, don't even try
		}
		b.state = halfOpen // cooldown over: allow one trial
	}
	b.mu.Unlock()

	err := fn()

	b.mu.Lock()
	defer b.mu.Unlock()
	if err != nil {
		b.failures++
		if b.state == halfOpen || b.failures >= b.maxFailures {
			b.state = open
			b.openedAt = time.Now()
		}
		return err
	}
	b.state = closed
	b.failures = 0
	return nil
}

func main() {
	br := NewBreaker(2, 500*time.Millisecond)
	failing := func() error { return errors.New("service down") }
	ok := func() error { return nil }

	for i := range 4 {
		fmt.Println("call", i, "→", br.Call(failing))
	}
	time.Sleep(600 * time.Millisecond)
	fmt.Println("after cooldown →", br.Call(ok))
}
```

Output:

```
call 0 → service down
call 1 → service down
call 2 → circuit open
call 3 → circuit open
after cooldown → <nil>
```

This simplified half-open state may let several trial calls through at once; production libraries
(`sony/gobreaker`) allow exactly N trials and use failure *ratios* over a rolling window.

---

## 4. Building block: consistent hashing ⭐

Problem: with `server = hash(key) % N`, adding one server changes `N` and remaps almost **every** key, which empties
every cache at once. **Consistent hashing** places servers and keys on a ring; a key belongs to the next server
clockwise. Adding or removing a server only moves about `1/N` of the keys. **Virtual nodes** (many points per server)
spread load evenly.

```go
package main

import (
	"fmt"
	"hash/crc32"
	"slices"
	"strconv"
)

type Ring struct {
	replicas int
	hashes   []uint32          // sorted positions on the ring
	owner    map[uint32]string // position → server
}

func NewRing(replicas int) *Ring {
	return &Ring{replicas: replicas, owner: map[uint32]string{}}
}

func (r *Ring) Add(server string) {
	for i := range r.replicas {
		h := crc32.ChecksumIEEE([]byte(server + "#" + strconv.Itoa(i)))
		r.hashes = append(r.hashes, h)
		r.owner[h] = server
	}
	slices.Sort(r.hashes)
}

func (r *Ring) Get(key string) string {
	if len(r.hashes) == 0 {
		return ""
	}
	h := crc32.ChecksumIEEE([]byte(key))
	i, _ := slices.BinarySearch(r.hashes, h) // first position >= h
	if i == len(r.hashes) {
		i = 0 // wrap around the ring
	}
	return r.owner[r.hashes[i]]
}

func main() {
	ring := NewRing(100)
	ring.Add("cache-a")
	ring.Add("cache-b")
	ring.Add("cache-c")

	keys := []string{"user:1", "user:2", "user:3", "user:4", "user:5", "user:6"}
	before := map[string]string{}
	for _, k := range keys {
		before[k] = ring.Get(k)
	}

	ring.Add("cache-d")
	moved := 0
	for _, k := range keys {
		if ring.Get(k) != before[k] {
			moved++
		}
	}
	fmt.Printf("moved %d of %d keys after adding a server\n", moved, len(keys))
}
```

Used in: distributed caches, Cassandra/DynamoDB partitioning, load balancers with sticky routing, chat server assignment.

---

## 5. Building block: unique ID generator (Snowflake) ⭐

Auto-increment IDs don't work across many database shards. Random UUIDs are unique but 128 bits and not time-ordered
(bad for index locality). **Snowflake IDs** are 64-bit, unique without coordination, and roughly sortable by time:

```
| 1 bit unused | 41 bits: milliseconds since epoch | 10 bits: machine ID | 12 bits: sequence |
```

That gives about 69 years of timestamps, 1,024 machines, and 4,096 IDs per millisecond per machine.

```go
package main

import (
	"errors"
	"fmt"
	"sync"
	"time"
)

const (
	machineBits  = 10
	sequenceBits = 12
	maxSequence  = 1<<sequenceBits - 1
	maxMachine   = 1<<machineBits - 1
)

var epoch = time.Date(2024, 1, 1, 0, 0, 0, 0, time.UTC).UnixMilli()

type Snowflake struct {
	mu       sync.Mutex
	machine  int64
	lastMs   int64
	sequence int64
}

func NewSnowflake(machine int64) (*Snowflake, error) {
	if machine < 0 || machine > maxMachine {
		return nil, errors.New("machine id out of range")
	}
	return &Snowflake{machine: machine}, nil
}

func (s *Snowflake) Next() (int64, error) {
	s.mu.Lock()
	defer s.mu.Unlock()

	now := time.Now().UnixMilli() - epoch
	if now < s.lastMs {
		return 0, errors.New("clock moved backwards") // never issue duplicate IDs
	}
	if now == s.lastMs {
		s.sequence = (s.sequence + 1) & maxSequence
		if s.sequence == 0 { // 4096 IDs used this millisecond: wait for the next one
			for now <= s.lastMs {
				now = time.Now().UnixMilli() - epoch
			}
		}
	} else {
		s.sequence = 0
	}
	s.lastMs = now
	return now<<(machineBits+sequenceBits) | s.machine<<sequenceBits | s.sequence, nil
}

func main() {
	gen, _ := NewSnowflake(7)
	for range 3 {
		id, _ := gen.Next()
		fmt.Println(id)
	}
}
```

Other options: UUIDv7 (time-ordered UUIDs, `github.com/google/uuid` `uuid.NewV7()`), ULID, or a database ticket server
that hands out ID ranges.

---

## 6. Building block: URL shortener encoding

Turn a numeric ID into a short code with **base62** (`0-9a-zA-Z`). 7 characters give 62⁷ ≈ 3.5 trillion codes.

```go
package main

import (
	"fmt"
	"strings"
)

const alphabet = "0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"

func Encode(n uint64) string {
	if n == 0 {
		return "0"
	}
	var b []byte
	for n > 0 {
		b = append(b, alphabet[n%62])
		n /= 62
	}
	for i, j := 0, len(b)-1; i < j; i, j = i+1, j-1 { // reverse
		b[i], b[j] = b[j], b[i]
	}
	return string(b)
}

func Decode(s string) (uint64, error) {
	var n uint64
	for _, c := range s {
		i := strings.IndexRune(alphabet, c)
		if i < 0 {
			return 0, fmt.Errorf("invalid character %q", c)
		}
		n = n*62 + uint64(i)
	}
	return n, nil
}

func main() {
	code := Encode(125_000_000_123)
	back, _ := Decode(code)
	fmt.Println(code, back)
}
```

Design: `POST /shorten` → get a unique ID (Snowflake or DB sequence) → base62 → store `code → long URL`.
`GET /{code}` → look up the code (Redis cache in front of the DB) → **301** (cacheable, permanent) or **302** (lets you count every click).
Sequential IDs make codes guessable; shuffle the ID bits or add random characters if that matters.

---

## 7. Building block: LRU cache with TTL

An in-process cache that evicts the least-recently-used entry when full **and** expires entries after a time limit.

```go
package main

import (
	"container/list"
	"fmt"
	"sync"
	"time"
)

type entry[K comparable, V any] struct {
	key       K
	value     V
	expiresAt time.Time
}

type Cache[K comparable, V any] struct {
	mu       sync.Mutex
	capacity int
	ttl      time.Duration
	ll       *list.List          // front = most recently used
	items    map[K]*list.Element // key → node in the list
}

func NewCache[K comparable, V any](capacity int, ttl time.Duration) *Cache[K, V] {
	return &Cache[K, V]{capacity: capacity, ttl: ttl, ll: list.New(), items: map[K]*list.Element{}}
}

func (c *Cache[K, V]) Get(key K) (V, bool) {
	c.mu.Lock()
	defer c.mu.Unlock()
	var zero V
	el, ok := c.items[key]
	if !ok {
		return zero, false
	}
	e := el.Value.(*entry[K, V])
	if time.Now().After(e.expiresAt) {
		c.ll.Remove(el)
		delete(c.items, key)
		return zero, false
	}
	c.ll.MoveToFront(el)
	return e.value, true
}

func (c *Cache[K, V]) Set(key K, value V) {
	c.mu.Lock()
	defer c.mu.Unlock()
	if el, ok := c.items[key]; ok {
		e := el.Value.(*entry[K, V])
		e.value, e.expiresAt = value, time.Now().Add(c.ttl)
		c.ll.MoveToFront(el)
		return
	}
	el := c.ll.PushFront(&entry[K, V]{key: key, value: value, expiresAt: time.Now().Add(c.ttl)})
	c.items[key] = el
	if c.ll.Len() > c.capacity {
		oldest := c.ll.Back()
		c.ll.Remove(oldest)
		delete(c.items, oldest.Value.(*entry[K, V]).key)
	}
}

func main() {
	c := NewCache[string, int](2, time.Minute)
	c.Set("a", 1)
	c.Set("b", 2)
	c.Get("a")    // "a" becomes most recent
	c.Set("c", 3) // evicts "b"
	_, okB := c.Get("b")
	vA, okA := c.Get("a")
	fmt.Println(okB, vA, okA) // false 1 true
}
```

---

## 8. Building block: distributed lock

When several servers must not do the same thing at the same time (for example, run the nightly billing job once),
use a lock stored somewhere they all share.

```go
var ErrNotAcquired = errors.New("lock not acquired")

// Acquire with SET key value NX PX ttl: succeeds only if the key doesn't exist
func Acquire(ctx context.Context, rdb *redis.Client, key string, ttl time.Duration) (token string, err error) {
	token = rand.Text() // unique per holder (crypto/rand, Go 1.24)
	ok, err := rdb.SetNX(ctx, key, token, ttl).Result()
	if err != nil {
		return "", err
	}
	if !ok {
		return "", ErrNotAcquired
	}
	return token, nil
}

// Release only if we still own it; the check and delete must be atomic, so use Lua
var releaseScript = redis.NewScript(`
if redis.call("GET", KEYS[1]) == ARGV[1] then
  return redis.call("DEL", KEYS[1])
end
return 0`)

func Release(ctx context.Context, rdb *redis.Client, key, token string) error {
	return releaseScript.Run(ctx, rdb, []string{key}, token).Err()
}
```

Important caveats:
- The **TTL** prevents a crashed holder from keeping the lock forever, but if your work takes longer than the TTL,
  someone else gets the lock while you're still working. For correctness-critical work, use a **fencing token**
  (an increasing number checked by the database) or simply a database row lock (`SELECT ... FOR UPDATE`) or Postgres advisory locks.
- etcd and ZooKeeper offer stronger lock guarantees than a single Redis instance.

---

## 9. Building block: idempotency keys ⭐

Networks fail, so clients retry. Without protection, a retried "pay ₹500" request charges twice.
The client sends a unique `Idempotency-Key` header; the server stores the result and returns the **same result** for repeats.

```go
func (h *Handler) CreatePayment(w http.ResponseWriter, r *http.Request) {
	key := r.Header.Get("Idempotency-Key")
	if key == "" {
		http.Error(w, "Idempotency-Key required", http.StatusBadRequest)
		return
	}

	// Try to claim the key; the UNIQUE constraint on idempotency_keys.key does the hard work
	claimed, stored, err := h.store.Claim(r.Context(), key)
	if err != nil {
		http.Error(w, "internal error", http.StatusInternalServerError)
		return
	}
	if !claimed {
		if stored == nil { // another request with this key is still running
			http.Error(w, "request in progress", http.StatusConflict)
			return
		}
		w.WriteHeader(stored.Status) // replay the original response
		w.Write(stored.Body)
		return
	}

	status, body := h.processPayment(r)
	h.store.SaveResult(r.Context(), key, status, body) // keep for e.g. 24h
	w.WriteHeader(status)
	w.Write(body)
}
```

Also make message **consumers** idempotent: record processed message IDs, or use upserts (`INSERT ... ON CONFLICT DO NOTHING`).

---

## 10. Building block: transactional outbox ⭐

Problem: you save an order to the database **and** publish an `OrderCreated` event to Kafka. If the app crashes between
the two, they disagree (order saved, no event, or event sent, no order). You can't have one transaction across Postgres and Kafka.

Solution: write the event into an `outbox` table **in the same database transaction**; a separate relay publishes it later.

```go
func (s *Service) PlaceOrder(ctx context.Context, o Order) error {
	tx, err := s.db.BeginTx(ctx, nil)
	if err != nil {
		return err
	}
	defer tx.Rollback()

	if err := tx.QueryRowContext(ctx,
		`INSERT INTO orders (user_id, total) VALUES ($1, $2) RETURNING id`, o.UserID, o.Total).Scan(&o.ID); err != nil {
		return err
	}
	payload, _ := json.Marshal(o)
	if _, err := tx.ExecContext(ctx,
		`INSERT INTO outbox (topic, payload) VALUES ('order.created', $1)`, payload); err != nil {
		return err
	}
	return tx.Commit() // both rows or neither
}

// Relay: runs in a loop (one instance, or several using SKIP LOCKED)
func (r *Relay) publishBatch(ctx context.Context) error {
	tx, err := r.db.BeginTx(ctx, nil)
	if err != nil {
		return err
	}
	defer tx.Rollback()

	rows, err := tx.QueryContext(ctx, `
		SELECT id, topic, payload FROM outbox
		WHERE published_at IS NULL
		ORDER BY id LIMIT 100
		FOR UPDATE SKIP LOCKED`)
	if err != nil {
		return err
	}
	var ids []int64
	for rows.Next() {
		var id int64
		var topic string
		var payload []byte
		if err := rows.Scan(&id, &topic, &payload); err != nil {
			rows.Close()
			return err
		}
		if err := r.producer.Publish(ctx, topic, payload); err != nil {
			rows.Close()
			return err // retry later; consumers must be idempotent (at-least-once)
		}
		ids = append(ids, id)
	}
	rows.Close()
	if err := rows.Err(); err != nil {
		return err
	}
	if _, err := tx.ExecContext(ctx, `UPDATE outbox SET published_at = now() WHERE id = ANY($1)`, ids); err != nil {
		return err
	}
	return tx.Commit()
}
```

Related: the **saga** pattern for multi-service workflows, where each step has a *compensating action* (reserve stock →
charge card → if charging fails, release stock).

---

## 11. Building block: job queue and scheduler

A Postgres-backed job queue (simple and reliable for many apps):

```sql
CREATE TABLE jobs (
  id          BIGSERIAL PRIMARY KEY,
  kind        TEXT NOT NULL,
  payload     JSONB NOT NULL,
  run_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
  attempts    INT NOT NULL DEFAULT 0,
  status      TEXT NOT NULL DEFAULT 'queued',   -- queued | running | done | dead
  last_error  TEXT
);
CREATE INDEX ON jobs (run_at) WHERE status = 'queued';
```

```go
func (w *Worker) runOnce(ctx context.Context) (bool, error) {
	var (
		id      int64
		kind    string
		payload []byte
		tries   int
	)
	err := w.db.QueryRowContext(ctx, `
		UPDATE jobs SET status = 'running', attempts = attempts + 1
		WHERE id = (
			SELECT id FROM jobs
			WHERE status = 'queued' AND run_at <= now()
			ORDER BY run_at
			FOR UPDATE SKIP LOCKED   -- many workers, no double-processing
			LIMIT 1)
		RETURNING id, kind, payload, attempts`).Scan(&id, &kind, &payload, &tries)
	if errors.Is(err, sql.ErrNoRows) {
		return false, nil // nothing to do
	}
	if err != nil {
		return false, err
	}

	if jobErr := w.handlers[kind](ctx, payload); jobErr != nil {
		status, delay := "queued", time.Duration(1<<min(tries, 10))*time.Second // exponential backoff
		if tries >= 5 {
			status = "dead" // dead-letter: needs a human
		}
		_, err = w.db.ExecContext(ctx,
			`UPDATE jobs SET status = $2, run_at = now() + $3::interval, last_error = $4 WHERE id = $1`,
			id, status, fmt.Sprintf("%d seconds", int(delay.Seconds())), jobErr.Error())
		return true, err
	}
	_, err = w.db.ExecContext(ctx, `UPDATE jobs SET status = 'done' WHERE id = $1`, id)
	return true, err
}
```

What a production queue also needs: a "visibility timeout" (re-queue `running` jobs whose worker crashed), cron-style
recurring jobs, priorities, and metrics on queue depth. Libraries: `riverqueue/river` (Postgres), `asynq` (Redis);
at large scale, Kafka or SQS.

---

## 12. The case studies in Part 3: where the Go building blocks fit

The 48 case studies live in `../JAVA Backend Guide/My Approach to System Designs - A Comprehensive Guide/Part 3/`.
They are not rewritten here. Read the PDF for the design, then use this table to find the Go code that implements
its key pieces.

### High-level design (HLD) case studies: read the PDF, build the pieces in Go

| PDF in Part 3 | Go building blocks in this guide |
|---|---|
| `44. URL Shortening System` | ID generator (section 5), base62 (section 6), Redis cache-aside (Chapter 11) |
| `28. Rate Limiter` | token bucket / sliding window / Redis limiter (section 2) |
| `42. Unique ID Generator` | Snowflake (section 5) |
| `47. Whats APP`, `48. Chat System`, `34. ZOOM` | WebSocket hub + Redis pub/sub (Chapter 13), full working version in Chapter 23 |
| `25. Notification System` | job queue (section 11), idempotency (section 9), rate limiter (section 2) |
| `27. Payment System`, `43. UPI` | idempotency keys (section 9), outbox (section 10), transactions and locking (Chapter 11), state machine (Chapter 17) |
| `39. Twitter`, `33. SOCIAL MEDIA SYSTEM`, `12. Design Pinterest` | caching (section 7, Chapter 11), keyset pagination (Chapter 11), fan-out workers (Chapter 08) |
| `41. UBER`, `9. Design a Location System` | WebSocket location streams (Chapter 13), consistent hashing (section 4) |
| `38. Youtube`, `24. NETFLIX`, `45. Video Distribution System`, `6. CDN` | streaming uploads to object storage (Chapters 07, 19), job queue for transcoding (section 11) |
| `46. Web Crawler` | worker pools, rate limiting per domain (Chapter 08, section 2) |
| `40. Typeahead`, `31. Search System` | tries and maps (Chapter 02), LRU cache (section 7) |
| `4. Build Hotel Reservation System` | double-booking prevention with unique constraints and `FOR UPDATE` (Chapter 11), idempotency (section 9) |
| `18. Job Scheduling System` | Postgres job queue with `SKIP LOCKED` (section 11), distributed lock (section 8) |
| `20. Logging System`, `22. Metrics Monitoring and Alerting System` | structured logs, metrics, tracing (Chapter 19), streaming I/O (Chapter 07) |
| `1. Ad Click Event Aggregation System` | Kafka consumers (Chapter 13), idempotent upserts (section 9) |
| `16. File Storage System`, `13. Design Facebook Photo Storage` | chunked streaming with hashing (Chapter 07), object storage (Chapter 19) |
| `37. Stock Exchange System` | single-goroutine "actor" per symbol (Chapter 17), heaps for order books (Chapter 02) |
| `11. Design Authentication System` | bcrypt, JWT, middleware (Chapter 14) |
| `30. Scale From Zero To Millions Of Users`, `23. MongoDb`, `29. resources` | theory and reading lists only |

### Low-level design (LLD) case studies: skipped

These are object-oriented design exercises: classes, relationships and rules for one program. They are skipped in
this guide; read the PDFs directly if you need them.

`2. Airline Management System`, `3. BlackJack`, `5. Car Rental System`, `7. Chess Game`, `8. CRICKINFO`,
`10. Design ATM`, `14. Elevator System`, `15. Facebook`, `17. Inventory Management System`, `19. LinkedIn`,
`21. Meeting Scheduler`, `26. Online stock brokerage System`, `32. SNAKE AND LADDER GAME`, `35. Splitwise`,
`36. Stack OverFlow`

If you want to try one in Go anyway, model the entities with structs (Chapter 04), behavior with small interfaces,
and state changes with a transition table (Chapter 17).

---

## Practice

1. Add the token bucket as HTTP middleware keyed by client IP; return 429 with a `Retry-After` header.
2. Extend the circuit breaker to use a failure **ratio** over the last 20 calls and allow exactly one half-open trial.
3. Measure with consistent hashing: how many of 10,000 keys move when you add a 5th server? Compare with `hash % N`.
4. Build a complete URL shortener (read `44. URL Shortening System.pdf` first): Postgres table, Redis cache,
   Snowflake IDs, base62 codes, click counter via a queue.
5. Implement the Postgres job queue with 3 concurrent workers and prove no job runs twice.

---

## Interview check
- Token bucket vs sliding window? How do you rate-limit across many servers?
- When does a circuit breaker open, and what happens in the half-open state?
- Why consistent hashing instead of `hash % N`?
- How do you generate unique IDs across many machines? What happens if the clock moves backwards?
- How do you guarantee a payment isn't processed twice?
- What is the outbox pattern and what problem does it solve?
- How do several workers take jobs from one Postgres table without processing the same job twice?
- Why does a distributed lock need a TTL, and what problem does the TTL itself create?
