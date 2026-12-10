# Chapter 22 — Go Backend Interview Questions (with answers)

How to use this chapter: cover the answer, say yours **out loud**, then compare. Interviewers care about *why*,
so aim to give the answer, a short example, and a trade-off. The chapter number in brackets tells you where to review.

---

## A. Language basics

**1. What makes Go a good backend language?**
It compiles to a single static binary (easy deployment), starts fast, has cheap goroutines for concurrency, a strong
standard library (HTTP, JSON, crypto, testing), a garbage collector with low pause times, and simple syntax that
keeps large codebases readable. [00]

**2. What are zero values?**
Every variable starts at a usable default: `0`, `""`, `false`, `nil` for pointers/slices/maps/channels/interfaces/functions,
and structs with all fields zeroed. A good API design makes the zero value useful (`var mu sync.Mutex` works immediately). [01]

**3. `var x int` vs `x := 0`?**
Same result. `:=` declares and assigns with type inference and only works inside functions; `var` works everywhere and is used when you want the zero value. [01]

**4. Is Go pass-by-value or pass-by-reference?**
Always **pass-by-value**: a copy is made. But slices, maps, channels, and pointers contain internal pointers, so the
copy still refers to the same underlying data. Pass a pointer when the function must modify the caller's struct or the struct is large. [01, 04]

**5. What does `defer` do and in what order do deferred calls run?**
It schedules a call to run when the function returns, even on panic. Multiple defers run **last-in, first-out**.
Arguments are evaluated when `defer` is executed, not when the call runs. [01]

**6. Difference between an array and a slice?**
An array has a fixed length that is part of its type (`[3]int`) and is copied on assignment. A slice is a small header
(pointer, length, capacity) that views an underlying array and can grow with `append`. [02]

**7. What happens when `append` exceeds capacity?**
Go allocates a bigger array (roughly doubling for small slices), copies the elements, and returns a slice pointing to
the new array. That's why you must always write `s = append(s, x)`. Two slices that shared an array may stop sharing after an append. [02]

**8. Are maps safe for concurrent use? Is their iteration ordered?**
No and no. Concurrent writes crash the program ("concurrent map writes"); protect maps with a mutex or use `sync.Map`
for specific cases. Iteration order is deliberately random; sort the keys if you need order. [02, 08]

**9. What is a rune? Why does `len("héllo")` return 6?**
A rune is a Unicode code point (`int32`). Strings are UTF-8 bytes, and `len` counts **bytes**; `é` takes 2 bytes.
Use `utf8.RuneCountInString` or `for _, r := range s` to work with characters. [03]

**10. Why use `strings.Builder` for building strings in a loop?**
Strings are immutable, so `s += x` copies everything every time (quadratic). Builder appends into a growing buffer. [03]

---

## B. Types, methods, interfaces

**11. Value receiver vs pointer receiver?**
A pointer receiver can modify the struct and avoids copying; a value receiver works on a copy. Use pointer receivers if the
method modifies state, the struct is large, or it contains a mutex. Be consistent within a type. [04]

**12. How do interfaces work in Go?**
Implicitly: a type satisfies an interface by having its methods; there's no `implements` keyword. This lets consumers
define small interfaces for exactly what they need. [04]

**13. "Accept interfaces, return structs": what does it mean?**
Functions take interface parameters (flexible, easy to fake in tests) and return concrete types (callers get the full API). [04, 18]

**14. Explain the nil interface trap.**
An interface value holds (type, value). Returning a nil `*MyError` as an `error` gives (type=`*MyError`, value=nil),
which is **not** equal to `nil`. Return a literal `nil` when there's no error. [04, 05]

**15. Embedding vs inheritance?**
Go has no inheritance. Embedding a type promotes its fields and methods to the outer type (composition). There's no
polymorphism through embedding; polymorphism comes from interfaces. [04]

**16. What does `any` mean? When do you use a type switch?**
`any` = `interface{}`, which can hold any value. Use a type switch to handle different concrete types (e.g. decoding
unknown JSON). Prefer generics or specific interfaces when possible. [04, 06]

**17. When should you use generics?**
For code that's identical across types: containers (stack, cache), and helpers like `Map`/`Filter`/`Max`. Don't use
generics when an interface describes the behavior better. [06]

---

## C. Errors

**18. Why does Go return errors instead of throwing exceptions?**
Errors are ordinary values, so the failure path is visible at every call site and handled explicitly. `panic` is reserved
for programmer bugs and impossible states. [05]

**19. `errors.Is` vs `errors.As`?**
`Is` checks whether any error in the chain **equals** a target (sentinel like `sql.ErrNoRows`). `As` finds an error of a
specific **type** in the chain and extracts it (`*ValidationError`). Both work through `%w` wrapping. [05]

**20. `%w` vs `%v` in `fmt.Errorf`?**
`%w` wraps the error, so it stays inspectable with `Is`/`As`. `%v` only copies the text. [05]

**21. When is `recover` appropriate?**
At boundaries: HTTP middleware or goroutine entry points, to stop one bad request from crashing the whole server, then log and return 500.
`recover` only works inside a deferred function in the **same goroutine** that panicked. [05]

**22. What's wrong with `defer f.Close()` on a file you write?**
`Close` can report a failed write (data not flushed), and that error is ignored. For writes, check the `Close` error (named return + deferred closure). [05, 07]

---

## D. Concurrency ⭐ (asked in almost every Go interview)

**23. Goroutine vs OS thread?**
Goroutines are managed by the Go runtime: they start with a ~2 KB stack that grows as needed, and they're cheap to
create (you can run hundreds of thousands). The scheduler multiplexes them onto a few OS threads. [08, 15]

**24. Explain the GMP scheduler.**
**G** = goroutine, **M** = OS thread, **P** = processor (a scheduling context with a run queue; there are `GOMAXPROCS` of them).
An M must hold a P to run Gs. Idle Ps steal work from others. Blocking syscalls hand the P to another M; network I/O
parks the goroutine on the netpoller instead of blocking a thread. Goroutines are preempted asynchronously, so a tight loop can't starve others. [15]

**25. Unbuffered vs buffered channels?**
Unbuffered: send blocks until a receiver takes it (a handoff and synchronization point). Buffered: send blocks only when the buffer is full. Buffers smooth bursts; they don't fix a slow consumer. [08]

**26. What happens when you send to, receive from, or close a nil or closed channel?**

| Operation | nil channel | closed channel |
|---|---|---|
| send | blocks forever | **panic** |
| receive | blocks forever | returns zero value immediately (`v, ok` gives `ok=false`) |
| close | **panic** | **panic** |

Rule: only the **sender** closes, and only once. [08]

**27. What is `select` used for?**
Waiting on several channel operations at once: timeouts (`time.After`), cancellation (`ctx.Done()`), non-blocking
send/receive (`default`), merging inputs. If several cases are ready, one is chosen at random. [08]

**28. What is `context.Context` for?**
Carrying cancellation, deadlines, and request-scoped values across API boundaries and goroutines. Pass it as the first
parameter; always `defer cancel()`; check `ctx.Done()` in long work. Don't store it in structs or use values for optional parameters. [08]

**29. Mutex vs channel: when do you use each?**
Mutex: protect shared state (a cache or counter). Channel: pass ownership of data, signal events, or build pipelines.
"Share memory by communicating" is a guideline, not a rule; a mutex is often simpler. [08]

**30. `sync.RWMutex`: when does it help?**
Many readers, few writers, with non-trivial read work. It allows parallel reads. For tiny critical sections a plain Mutex is often faster. [08]

**31. What is a data race and how do you find one?**
Two goroutines access the same memory at the same time and at least one writes, without synchronization. The result is
undefined behavior. Find races with `go test -race` / `go run -race`. [08, 12]

**32. What is a goroutine leak? Give causes and fixes.**
A goroutine that never exits: blocked forever on a channel nobody reads or writes, or waiting without cancellation.
Fixes: pass a context and select on `ctx.Done()`, use buffered channels for single results, close channels so `range`
ends. Detect leaks with `runtime.NumGoroutine`, pprof goroutine profiles, and `goleak` in tests. [08, 15]

**33. How do you limit concurrency?**
A worker pool with N goroutines reading a jobs channel, a buffered-channel semaphore (`sem <- struct{}{}` … `<-sem`),
`semaphore.Weighted`, or `errgroup.SetLimit(n)`. [08]

**34. What does `errgroup` give you over `WaitGroup`?**
It returns the first error, cancels a shared context so the other goroutines stop early, and supports a concurrency limit. [08]

**35. How do you prevent a deadlock when locking two accounts?**
Always acquire locks in a consistent global order (e.g. by account ID), keep critical sections short, and never call
unknown code while holding a lock. Or let the database handle it with row locks in a transaction. [08, 11]

**36. What does `sync.Once` do? `singleflight`?**
`Once` runs initialization exactly once, safely across goroutines. `singleflight` collapses concurrent calls for the same
key into one execution (prevents a cache stampede). [08]

**37. How would you implement a rate limiter? A pipeline? Fan-in?**
Rate limiter: `rate.Limiter` (token bucket) or a ticker. Pipeline: stages connected by channels, each closing its output
when done. Fan-in: multiple channels merged into one with a goroutine each and a WaitGroup that closes the output. [08, 21]

---

## E. Networking, streams, real-time

**38. Explain `io.Reader` and why it matters.**
`Read(p []byte) (n int, err error)` is one tiny interface implemented by files, network connections, HTTP bodies,
gzip, and buffers. Composing readers lets you stream any size of data with constant memory (e.g. HTTP body → gzip → hash → file). [07]

**39. TCP is a stream. What does that mean for your protocol?**
TCP has no message boundaries: one write can arrive as two reads or two writes as one. You need **framing**: delimiters
(newline) or a length prefix (4-byte size + payload) with a maximum size limit. [09]

**40. How does one Go server handle 10,000 connections?**
One goroutine per connection is fine: the netpoller (epoll/kqueue) parks goroutines waiting on I/O without using OS
threads. Add deadlines, a connection limit, and backpressure for slow clients. [09, 15]

**41. Why set deadlines on connections?**
Without them, a dead or malicious peer can hold a goroutine and file descriptor forever (slowloris). Use `SetReadDeadline`
for connections and `ReadHeaderTimeout`/`ReadTimeout`/`WriteTimeout`/`IdleTimeout` on `http.Server`. [09, 10]

**42. Why is the default `http.Client` dangerous?**
It has **no timeout**. Create one client with `Timeout`, tune the `Transport` (connection pool limits), reuse it, and always
close (and drain) response bodies so connections are reused. [09]

**43. WebSocket vs SSE vs long polling vs gRPC streaming?**
SSE: server → client only, over plain HTTP, auto-reconnect; great for notifications and prices. WebSocket: two-way, low
latency; chat and games. Long polling: fallback when neither is possible. gRPC streaming: service-to-service with typed messages. [13]

**44. How do you handle a slow WebSocket client in a chat hub?**
Give each client a buffered send channel and a dedicated writer goroutine. If the buffer is full, drop the message or
disconnect the client; never let one slow client block broadcasts to everyone. [13]

**45. How do you scale WebSocket servers horizontally?**
Clients connect to any instance through a load balancer; instances share messages via Redis pub/sub, NATS, or Kafka;
a registry maps user → instance; clients reconnect with backoff and resume from the last message ID. [13, 21]

---

## F. HTTP APIs and databases

**46. How do you implement graceful shutdown?**
Catch `SIGTERM`/`SIGINT` (`signal.NotifyContext`), stop accepting new requests with `srv.Shutdown(ctx)` using a timeout,
let in-flight requests finish, then close DB pools and flush logs. [10]

**47. How does middleware work in Go?**
A function `func(http.Handler) http.Handler` that wraps a handler to run code before/after it: logging, auth, recovery,
CORS, rate limiting, metrics. [10]

**48. What status codes do you use for common situations?**
200 OK, 201 Created, 204 No Content, 400 bad input, 401 not authenticated, 403 not allowed, 404 not found, 409 conflict,
422 validation failed, 429 rate limited, 500 server bug, 503 temporarily unavailable. [10]

**49. How does `database/sql` connection pooling work and what do you tune?**
`*sql.DB` is a pool, safe for concurrent use; create it once. Tune `SetMaxOpenConns` (protect the DB),
`SetMaxIdleConns`, and `SetConnMaxLifetime`. Always close `rows` and check `rows.Err()`. [11]

**50. How do you prevent SQL injection?**
Always use placeholders (`$1`) with arguments; never build SQL with string concatenation from user input. For dynamic
column names, use an allowlist. [11, 14]

**51. How do you do a money transfer safely?**
One transaction: lock both rows in a consistent order (`SELECT ... FOR UPDATE`), check the balance, update both, insert a
ledger entry, commit. Use `defer tx.Rollback()`, store amounts as integers (paise/cents), and use an idempotency key. [11, 21]

**52. Optimistic vs pessimistic locking?**
Pessimistic: lock rows up front (`FOR UPDATE`); good under heavy contention. Optimistic: a `version` column, with
`UPDATE ... WHERE id=$1 AND version=$2`; if 0 rows were affected, someone else changed it, so retry. Good when conflicts are rare. [11]

**53. What is the N+1 query problem?**
Fetching a list (1 query) and then related data for each item (N queries). Fix with a JOIN or a batched `WHERE id = ANY($1)`. [11]

**54. Offset vs cursor (keyset) pagination?**
`OFFSET 100000` scans and discards rows, so it gets slow and items shift between pages. Keyset (`WHERE id > $last ORDER BY id LIMIT 20`) uses an index and is stable. [11]

**55. How do you prevent double booking?**
A unique constraint (e.g. on `(seat_id, show_id)`) as the final guard, plus row locks or a temporary hold with an expiry. Map the unique-violation error to 409. [11, 21]

---

## G. Testing, performance, runtime

**56. What are table-driven tests?**
A slice of test cases (input, expected output) looped over with `t.Run(name, ...)`. This makes it easy to add cases and clear which one failed. [12]

**57. How do you test an HTTP handler? Code that uses a database?**
Handlers: `httptest.NewRecorder` + `httptest.NewRequest`, or `httptest.NewServer` for clients. Database: fake repositories
behind interfaces for unit tests; real Postgres via testcontainers for integration tests. [12]

**58. How do you find a performance problem?**
Measure first: benchmarks (`go test -bench -benchmem`), pprof CPU/heap/goroutine profiles (`net/http/pprof`), the
execution tracer for latency and scheduling problems. Then fix the biggest hotspot and compare with `benchstat`. [15]

**59. What is escape analysis?**
The compiler decides whether a value can live on the goroutine's stack (cheap, freed automatically) or must move to the
heap (needs GC), e.g. when a pointer to it outlives the function. See decisions with `go build -gcflags=-m`. [15]

**60. How does Go's GC work and how do you tune it?**
A concurrent, tri-color mark-and-sweep collector with very short stop-the-world pauses. `GOGC` (default 100) trades
memory for CPU; `GOMEMLIMIT` sets a soft memory cap (set it ~10% below the container limit). The best tuning is allocating less. [15]

**61. Ways to reduce allocations?**
Preallocate slices/maps (`make([]T, 0, n)`), reuse buffers with `sync.Pool`, avoid converting `[]byte`↔`string`
repeatedly, use `strings.Builder`, stream instead of loading everything, avoid unnecessary pointers. [15]

**62. Why might a Go service in Kubernetes be throttled?**
Before Go 1.25, `GOMAXPROCS` defaulted to the host's CPU count, not the container's CPU limit, so too many threads competed
for a small CPU quota. Go 1.25+ is container-aware; on older versions use `automaxprocs`. [15]

---

## H. Security, tooling, design

**63. How should passwords be stored?**
With a slow, salted hash: bcrypt or argon2id. Never plain text, never fast hashes like SHA-256 alone. Compare secrets with `subtle.ConstantTimeCompare`. [14]

**64. How do JWTs work and what are the pitfalls?**
A signed token (header.payload.signature) carrying claims like user ID and expiry. The server verifies the signature,
so no session lookup is needed. Pitfalls: allowing `alg: none` or the wrong algorithm, no expiry, putting secrets in the
payload (it's only encoded, not encrypted), hard revocation (use short expiry + refresh tokens). [14]

**65. `math/rand` vs `crypto/rand`?**
`math/rand` is predictable; use it for simulations and jitter. Use `crypto/rand` for tokens, keys, IDs that must be unguessable. [14]

**66. What are struct tags and how are they read?**
String metadata on fields (`json:"name,omitempty"`), read at runtime with `reflect` by libraries like `encoding/json` and validators. [16]

**67. What is `go:embed`? `go generate`?**
`//go:embed` bakes files (templates, migrations, static assets) into the binary. `go generate` runs code generators
(stringer, sqlc, mocks, protobuf) declared in comments. [16]

**68. How do you structure a Go service?**
`cmd/<app>/main.go` for wiring, `internal/` packages organized by domain, handler → service → repository layers,
interfaces defined by consumers, dependencies injected through constructors. [18]

**69. Why are Go Docker images so small?**
`CGO_ENABLED=0` produces a static binary; a multi-stage build copies only that binary into a distroless or scratch image (~10–20 MB). [20]

**70. Name three Go-specific design patterns.**
Functional options for configuration, middleware/decorators wrapping interfaces, and the worker pool / pipeline concurrency patterns. [17]

---

## I. Scenario questions (practice explaining these end-to-end)

1. **"Our API's memory grows until the pod is killed."** Check the goroutine count (leak?) and heap profiles over time; look for unbounded maps/caches, unclosed response bodies, timers; set `GOMEMLIMIT`; add limits and TTLs. [15]
2. **"Requests sometimes take 30 seconds."** Check missing timeouts on the HTTP client/DB, pool exhaustion (`db.Stats()`), lock contention (mutex profile), slow downstream (traces); add context deadlines and circuit breakers. [09, 15, 19]
3. **"Users were charged twice."** Retries without idempotency: add idempotency keys, unique constraints, and an outbox for events; make consumers idempotent. [21]
4. **"The service crashes with `concurrent map writes`."** Shared map without a lock: protect it with a mutex, use an actor goroutine, or use `sync.Map`; add `-race` to CI. [08]
5. **"WebSocket server drops messages under load."** Per-client buffered queue, drop or disconnect slow clients, measure queue depth, scale horizontally with pub/sub. [13]
6. **"Upload a 5 GB file without running out of memory."** Stream: `io.Copy` from the request body to storage (or multipart directly to S3), limit size with `http.MaxBytesReader`, hash while streaming with `TeeReader`. [07, 10]
7. **"Process 1 million rows from a CSV into the DB quickly."** Stream with `csv.Reader`, batch inserts or `pgx.CopyFrom`, a bounded worker pool, and report progress; make it restartable. [07, 08, 11]
8. **"A third-party API is flaky."** Timeouts, retries with exponential backoff + jitter for transient errors only, a circuit breaker, a fallback/cache, and a bulkhead so it can't exhaust all workers. [17, 21]
9. **"Design a rate limiter for our public API."** Token bucket per API key in Redis (Lua for atomicity), 429 + `Retry-After`, fail-open policy, metrics. [21]
10. **"Deploys cause a burst of 502 errors."** Missing graceful shutdown or readiness probes: handle SIGTERM, fail readiness first, drain with `Shutdown`. [10, 19, 20]

---

## Final checklist before an interview

- [ ] I can write a worker pool with context cancellation from memory.
- [ ] I can explain channels (including the nil/closed table) and `select`.
- [ ] I can write an HTTP handler with JSON, validation, and correct status codes.
- [ ] I can write a DB transaction with `defer tx.Rollback()` and row locking.
- [ ] I can explain goroutine leaks, data races, and how to detect them.
- [ ] I can design a rate limiter, URL shortener, and chat system on a whiteboard.
- [ ] I can talk through profiling a slow or memory-hungry service.
