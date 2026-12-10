# Chapter 22 — Interview Questions

Short, interview-ready answers. The number in brackets points to the chapter with the full explanation.
Practice saying each answer out loud in under a minute.

---

## Python language

**1. What are mutable and immutable types? Why does it matter?**
Immutable: `int`, `float`, `str`, `tuple`, `frozenset`, `bytes`. Mutable: `list`, `dict`, `set`, most objects.
Only immutable (hashable) objects can be dict keys/set members; mutable objects shared between variables change
for everyone holding a reference. [01, 02]

**2. `==` vs `is`?**
`==` compares values (`__eq__`); `is` compares identity (same object). Use `is` only for `None`/`True`/`False`.
Small ints (−5..256) and interned strings are cached, so `is` can *seem* to work for values and then fail. [01, 15]

**3. Explain the mutable default argument bug.**
Defaults are evaluated once at function definition, so `def f(x=[])` shares one list across calls. Use `None` and create inside. [01]

**4. List vs tuple vs set vs dict — complexity of lookups?**
List: index O(1), `in` O(n). Set/dict: `in`, get, set O(1) average (hash tables). Tuple: immutable list. [02]

**5. How does a dict work internally?**
A hash table with open addressing: `hash(key)` picks a slot, collisions probe other slots; a compact entries array keeps insertion order. Resizes when ~2/3 full. [02]

**6. Shallow vs deep copy?**
Shallow copies the container, sharing inner objects (`list.copy()`, `dict(d)`, slicing). Deep copies recursively (`copy.deepcopy`). [02]

**7. What are `*args` and `**kwargs`?**
Extra positional arguments as a tuple and extra keyword arguments as a dict; also used to unpack when calling. [06]

**8. What is a decorator? Write one.**
A callable that takes a function and returns a wrapped function; `@d` means `f = d(f)`. Use `functools.wraps`.
Decorators with arguments add one more level of nesting. [06]

**9. Generators vs lists? What does `yield` do?**
Generators produce values lazily, one at a time, keeping their state between `yield`s; constant memory, single pass.
Ideal for streaming big files and pipelines. [06, 07]

**10. What is a closure? What does `nonlocal` do?**
An inner function that remembers variables from its enclosing scope. `nonlocal` lets it reassign them. Watch for late binding in loops. [06]

**11. What is a context manager?**
An object with `__enter__`/`__exit__` used by `with` to guarantee setup/cleanup (files, locks, transactions). `@contextmanager` builds one from a generator. [05]

**12. `@staticmethod` vs `@classmethod` vs instance method?**
Instance gets `self`; classmethod gets `cls` (alternative constructors, works with subclasses); staticmethod gets neither (namespaced helper). [04]

**13. What is the MRO? How does `super()` work?**
Method Resolution Order, computed by C3 linearization; `super()` calls the *next* class in the MRO, enabling cooperative multiple inheritance and mixins. [04]

**14. `__str__` vs `__repr__`?**
`__repr__`: unambiguous, for developers/logs (ideally valid Python). `__str__`: readable, for users; falls back to `__repr__`. [04]

**15. Why must equal objects have equal hashes?**
Dicts/sets find candidates by hash first, then check `==`. Equal objects with different hashes would be treated as different keys. [04]

**16. What are dataclasses? `frozen=True`? `slots=True`?**
Auto-generated `__init__`/`__repr__`/`__eq__`. Frozen: immutable and hashable. Slots: no per-instance `__dict__`, less memory. [04]

**17. ABC vs Protocol? What is duck typing?**
ABCs require explicit inheritance and are enforced at instantiation; Protocols are structural (any object with the right methods fits), checked by type checkers. Duck typing: behavior matters, not type. [04]

**18. How do you handle exceptions properly?**
Catch specific exceptions, keep `try` blocks small, chain with `raise ... from e`, clean up with `with`/`finally`, log once at the top, never bare `except:`. [05]

**19. EAFP vs LBYL?**
"Easier to ask forgiveness" (try/except) vs "look before you leap" (check first). EAFP is Pythonic and avoids race conditions. [05]

**20. Are type hints enforced?**
No. They're used by mypy/pyright, IDEs, and libraries like Pydantic/FastAPI that read them at runtime to validate. [06, 16]

**21. What is a descriptor?**
An object with `__get__`/`__set__` stored on a class that controls attribute access. Properties, methods (binding `self`), and ORM fields are descriptors. [16]

**22. What is a metaclass?**
The class of a class (`type` by default); customizes class creation. Real uses: ORMs, registries. Usually `__init_subclass__` or decorators are better. [16]

---

## Runtime and performance

**23. What is the GIL? Why does it exist?**
A lock letting one thread execute Python bytecode at a time in CPython. It protects reference counts and keeps the
interpreter and C extensions simple. I/O releases it; CPU-bound threads don't run in parallel. Free-threaded builds
(3.13+) remove it optionally. [08, 15]

**24. How does Python manage memory?**
Reference counting frees objects immediately at count zero; a generational cyclic GC collects reference cycles;
pymalloc allocates small objects from arenas/pools. [15]

**25. Threads vs processes vs asyncio?**
asyncio for many concurrent I/O tasks (one thread, cooperative); threads for blocking I/O libraries; processes for CPU-bound work (separate GILs). [08]

**26. What happens if you call `time.sleep()` or `requests.get()` inside `async def`?**
It blocks the event loop: every other coroutine (every other request) freezes. Use `await asyncio.sleep`, async clients, or `asyncio.to_thread`. [08]

**27. `gather` vs `TaskGroup`?**
Both run coroutines concurrently. `TaskGroup` (3.11+) gives structured concurrency: if one fails, the others are cancelled and errors are raised as an `ExceptionGroup`. [08]

**28. Is `x += 1` thread-safe?**
No. It's several bytecodes (load, add, store); a thread switch in between loses updates. Use a lock. [08]

**29. How do you find a performance problem?**
Measure first: metrics/tracing to find the slow endpoint, `py-spy`/cProfile for CPU, `EXPLAIN` for queries, tracemalloc/memray for memory. Usually it's I/O: N+1 queries, missing indexes, no caching, sequential calls. [15]

**30. How do you speed up CPU-bound Python?**
Better algorithm → built-ins/comprehensions → caching → NumPy/vectorization → Numba/Cython/Rust extensions → multiprocessing. [15]

**31. Memory keeps growing in production. What do you do?**
Confirm with metrics, compare tracemalloc snapshots over time, check unbounded caches/global lists/`lru_cache` on methods/leaked tasks; mitigate with worker recycling (`--max-requests`). [15]

---

## Web, APIs, networking

**32. WSGI vs ASGI?**
WSGI: synchronous, one request per worker thread (Flask/Django). ASGI: async, supports WebSockets and long-lived connections (FastAPI, Starlette). [10]

**33. `def` vs `async def` endpoints in FastAPI?**
`async def` runs on the event loop: only await non-blocking code inside. `def` runs in a thread pool: fine for blocking libraries. [10]

**34. How does FastAPI dependency injection work?**
`Depends(fn)` makes FastAPI call `fn` (resolving its own dependencies) per request and inject the result; `yield` dependencies give setup/teardown; overrides make testing easy. [10, 18]

**35. Idempotency: which methods are idempotent? How do you make POST safe to retry?**
GET, PUT, DELETE (and HEAD/OPTIONS) are idempotent. For POST, use an `Idempotency-Key` header stored with the result. [10, 21]

**36. 401 vs 403? 400 vs 422? When 409?**
401: not authenticated. 403: authenticated, not allowed. 400: malformed. 422: valid syntax, invalid content. 409: state conflict (duplicate, version mismatch). [10]

**37. Offset vs cursor pagination?**
Offset is simple but slow for deep pages and unstable when data changes. Cursor (keyset) uses `WHERE id > last_id` — fast and stable. [10]

**38. TCP vs UDP?**
TCP: connection, reliable, ordered byte stream. UDP: connectionless datagrams, may be lost/reordered, lower latency. [09]

**39. Why doesn't one `recv()` equal one message?**
TCP is a byte stream. You need framing: delimiters or length prefixes, and loop until the full message arrives. [09]

**40. What happens when you type a URL?**
DNS → TCP handshake → TLS handshake → HTTP request → load balancer → app server → DB/cache → response → render. [09]

**41. Polling vs SSE vs WebSockets?**
Polling: simple, wasteful. SSE: server → client stream over HTTP, auto-reconnect. WebSocket: full-duplex, low latency. [13]

**42. How do you scale WebSockets horizontally?**
Each server holds its own connections; broadcast through a pub/sub broker (Redis, Kafka, NATS); store messages for replay on reconnect. [13]

**43. Why reuse HTTP clients and set timeouts?**
Reuse keeps a connection pool (no repeated TCP/TLS handshakes). Without timeouts, a stuck dependency holds every worker forever. [09]

---

## Databases

**44. How do you prevent SQL injection?**
Parameterized queries always; allowlists for identifiers like sort columns. [11]

**45. Explain ACID and isolation levels.**
Atomic, Consistent, Isolated, Durable. Read Committed (Postgres default) prevents dirty reads; Repeatable Read adds stable snapshots; Serializable prevents all anomalies, with retries on conflict. [11]

**46. Optimistic vs pessimistic locking?**
Pessimistic: `SELECT ... FOR UPDATE` locks rows. Optimistic: a version column checked on update; retry on conflict. Choose optimistic when conflicts are rare. [11]

**47. What is the N+1 problem?**
Loading N parents then lazily querying each one's children: N+1 queries. Fix with `selectinload`/`joinedload` (SQLAlchemy) or `select_related`/`prefetch_related` (Django). [11]

**48. Why connection pooling? How do you size it?**
Connections are expensive to open and limited on the DB. Total = pool size × workers × replicas must stay below `max_connections` (or use PgBouncer). [11]

**49. How do indexes work? When don't they help?**
B-trees give O(log n) lookups. They don't help with leading wildcards, functions on columns (without expression indexes), low-selectivity columns, or wrong composite column order. They slow writes. [11]

**50. How do you run migrations without downtime?**
Expand/contract: add nullable columns, backfill, deploy code, then add constraints/drop old columns later; create indexes concurrently. [11]

---

## Testing, security, operations

**51. Mock vs fake vs stub? When avoid mocks?**
Stub returns canned data; mock also verifies calls; fake is a working lightweight implementation. Avoid mocking your own code; mock at system boundaries. [12]

**52. Where do you patch with `unittest.mock.patch`?**
Where the name is *looked up* (the module under test), not where it's defined. [12]

**53. How should passwords be stored?**
Argon2id/bcrypt/scrypt with a per-user salt; never fast hashes. [14]

**54. Sessions vs JWT? How do you revoke a JWT?**
Sessions are server-side and easy to revoke. JWTs are stateless; use short expiry + rotating refresh tokens stored server-side, or a denylist of `jti`. [14]

**55. What is IDOR?**
Accessing another user's object by changing an ID. Always scope queries by owner/permissions. [14]

**56. XSS, CSRF, SSRF?**
XSS: injected script in pages → escape output, CSP. CSRF: forged cross-site requests with cookies → SameSite, CSRF tokens. SSRF: server fetches attacker-chosen URLs → validate/deny private IPs, egress proxy. [14]

**57. Why is `pickle` dangerous?**
Unpickling can execute arbitrary code. Never unpickle untrusted data; use JSON + validation. [07, 14]

**58. Liveness vs readiness probes?**
Liveness failure restarts the container (keep it dependency-free). Readiness failure removes it from load balancing (check dependencies, fail during shutdown). [19]

**59. How do you make background jobs reliable?**
Durable queue, ack after completion, idempotent tasks, retries with backoff, dead-letter queue, enqueue after commit (outbox). [19]

**60. Walk through a production Python Dockerfile.**
Slim base, multi-stage build, copy dependency files first for caching, venv, non-root user, `PYTHONUNBUFFERED`, exec-form CMD with Uvicorn/Gunicorn and graceful shutdown. [20]

**61. How many Gunicorn/Uvicorn workers?**
Async: ~1 per core (or 1–2 per container and scale pods). Sync: 2×cores+1 or threads. Check DB connection limits. [20]

---

## Coding questions frequently asked in Python backend interviews

Solve these by hand; most use Chapter 02/06/08/21 techniques.

1. Implement an **LRU cache** (`OrderedDict` or dict + doubly linked list). → [LLD: LRU Cache](LLD/17-LRU-Cache.md)
2. Implement a **rate limiter** (token bucket / sliding window). → [21] and [LLD](LLD/24-Rate-Limiter.md)
3. Write a **retry decorator** with exponential backoff. → [06]
4. **Async crawler** with a concurrency limit and timeouts. → [08]
5. **Producer–consumer** with `queue.Queue` / `asyncio.Queue`. → [08]
6. **Top-K frequent** elements (`Counter` + `heapq`). → [02]
7. **Merge intervals** / meeting rooms (sort + heap). → [LLD: Meeting Scheduler](LLD/09-Meeting-Scheduler.md)
8. **Parse a log file** streaming and compute p95 latency per endpoint. → [07]
9. **Thread-safe bank transfer** without deadlocks (lock ordering). → [08]
10. **Design a key-value store** with TTL over TCP. → [09]
11. **Trie** for autocomplete. → [LLD: Stack Overflow + Trie](LLD/20-Stack-Overflow.md)
12. **Consistent hashing** ring. → [21]

---

## Scenario questions

1. **"The API got slow after a release."** Compare metrics before/after (p99 per route), check traces for the slow span, look for new N+1 queries or missing indexes (`EXPLAIN ANALYZE`), check for blocking calls in async handlers, roll back if user impact is high. [15, 19]
2. **"Memory grows until the pod is OOM-killed."** tracemalloc snapshot diff, check caches and globals, unbounded queues, leaked tasks; recycle workers as mitigation. [15]
3. **"Users get charged twice."** Missing idempotency on payment creation plus client/gateway retries; add idempotency keys, unique constraints, and make webhooks idempotent. [21]
4. **"Event loop is blocked."** `asyncio` debug mode / `py-spy dump` to find the blocking call (sync DB driver, `requests`, CPU loop); move it to `to_thread` / a process pool / async library. [08]
5. **"A downstream service is flaky."** Timeouts, retries with backoff + jitter for transient errors only, circuit breaker, bulkhead, fallback/cache. [21]
6. **"Design a rate limiter for our public API."** Token bucket per API key in Redis (Lua for atomicity), 429 + `Retry-After`, fail-open policy, metrics. [21] (HLD: `28. Rate Limiter.pdf`)
7. **"Deploys cause 502 errors."** Missing graceful shutdown/readiness: exec-form CMD, handle SIGTERM, preStop sleep, fail readiness first. [20]
8. **"The DB has too many connections."** Pool size × workers × replicas too large; reduce pools, add PgBouncer, fix leaked sessions. [11]
9. **"WebSocket users on different servers can't see each other's messages."** Add Redis pub/sub fan-out; store messages for replay. [13]
10. **"We need to process a 50 GB CSV nightly."** Stream it (csv reader + generators), batch inserts with COPY, parallelize by file chunks with a process pool, make it restartable with checkpoints. [07, 08, 11]

---

## System design (HLD) questions

High-level design answers are language-neutral, so they aren't repeated here. Use the HLD guide:

| Question | Read |
|---|---|
| How to approach any HLD interview | Part 1 → `How to approach a system design interview question.pdf` |
| URL shortener | Part 3 → `44. URL Shortening System.pdf` |
| Rate limiter | Part 3 → `28. Rate Limiter.pdf` |
| Chat / WhatsApp | Part 3 → `48. Chat System.pdf`, `47. Whats APP.pdf` |
| Notification system | Part 3 → `25. Notification System.pdf` |
| Payment system / UPI | Part 3 → `27. Payment System.pdf`, `43. UPI.pdf` |
| News feed / Twitter / Facebook | Part 3 → `39. Twitter.pdf`, `15. Facebook.pdf`, `33. SOCIAL MEDIA SYSTEM.pdf` |
| Video streaming | Part 3 → `24. NETFLIX.pdf`, `38. Youtube.pdf`, `45. Video Distribution System.pdf` |
| Ride hailing | Part 3 → `41. UBER.pdf`, `9. Design a Location System.pdf` |
| Web crawler, typeahead, search | Part 3 → `46. Web Crawler.pdf`, `40. Typeahead.pdf`, `31. Search System.pdf` |
| Scaling basics | Part 3 → `30. Scale From Zero To Millions Of Users.pdf` |
| Quick revision | Part 2 → both cheat sheets |

Folder: [`JAVA Backend Guide/My Approach to System Designs - A Comprehensive Guide`](<../JAVA Backend Guide/My Approach to System Designs - A Comprehensive Guide>)

For **LLD / machine-coding** rounds, use the Python solutions in the [LLD folder](LLD/00-LLD-Index.md).

---

## Final checklist before an interview

- [ ] I can explain the GIL and choose between threads, processes and asyncio.
- [ ] I can write a decorator (with arguments) and a generator pipeline from memory.
- [ ] I can write an async worker pool with a semaphore, timeouts and cancellation.
- [ ] I can build a FastAPI endpoint with Pydantic validation, `Depends`, and correct status codes.
- [ ] I can write a DB transaction with row locking and explain isolation levels and N+1.
- [ ] I can explain reference counting, the cyclic GC, and how I'd debug a memory leak.
- [ ] I can implement an LRU cache, a token bucket, and a circuit breaker.
- [ ] I can solve a 45-minute LLD problem (parking lot, elevator, Splitwise) with clean classes and patterns.
- [ ] I can walk through an HLD (URL shortener, chat, rate limiter) using the HLD guide.
