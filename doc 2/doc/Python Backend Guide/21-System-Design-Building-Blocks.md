# Chapter 21 — System Design Building Blocks ⭐

## What you'll learn
Runnable Python implementations of the components that appear in almost every system design:

1. Rate limiters: token bucket, sliding window (in memory and on Redis)
2. Circuit breaker
3. Caches: TTL + LRU, cache stampede protection (single-flight)
4. Consistent hashing
5. Unique ID generation: Snowflake, UUIDv7
6. URL shortener encoding (Base62)
7. Bloom filter
8. Idempotency keys
9. Distributed lock with Redis
10. Retry with backoff, bulkhead, timeouts
11. Request batching (micro-batching)
12. A durable job queue on Postgres
13. Leaderboard / top-K

> **Where the architecture lives:** this chapter is about **code**. The design reasoning (capacity estimates,
> data models, scaling, trade-offs) is language-neutral and lives in the HLD guide:
> [Part 1 fundamentals](<../JAVA Backend Guide/My Approach to System Designs - A Comprehensive Guide/Part 1>),
> [Part 2 cheat sheets](<../JAVA Backend Guide/My Approach to System Designs - A Comprehensive Guide/Part 2>), and
> [Part 3 case studies](<../JAVA Backend Guide/My Approach to System Designs - A Comprehensive Guide/Part 3>).
> Each section below names the matching PDF.

---

## 1. Rate limiters

*HLD: `28. Rate Limiter.pdf`*

Protect services from abuse and overload by limiting requests per client (API key, user, IP).

### Token bucket (allows short bursts)

A bucket holds up to `capacity` tokens and refills at `rate` tokens/second. Each request takes one token; empty bucket → reject (HTTP 429).

```python
import threading
import time

class TokenBucket:
    def __init__(self, capacity: float, rate: float):
        self.capacity = capacity
        self.rate = rate
        self.tokens = capacity
        self.updated = time.monotonic()
        self.lock = threading.Lock()

    def allow(self, cost: float = 1.0) -> bool:
        with self.lock:
            now = time.monotonic()
            self.tokens = min(self.capacity, self.tokens + (now - self.updated) * self.rate)  # lazy refill
            self.updated = now
            if self.tokens >= cost:
                self.tokens -= cost
                return True
            return False

class RateLimiter:
    """One bucket per client key."""
    def __init__(self, capacity: float, rate: float):
        self.capacity, self.rate = capacity, rate
        self.buckets: dict[str, TokenBucket] = {}
        self.lock = threading.Lock()

    def allow(self, key: str) -> bool:
        with self.lock:
            bucket = self.buckets.get(key)
            if bucket is None:
                bucket = self.buckets[key] = TokenBucket(self.capacity, self.rate)
        return bucket.allow()

limiter = RateLimiter(capacity=5, rate=1)          # burst of 5, then 1 request/second
print([limiter.allow("user-1") for _ in range(7)])  # [True, True, True, True, True, False, False]
```

(In production, evict idle buckets, e.g. with a TTL cache, or memory grows with every client ever seen.)

### Sliding window log (precise)

```python
from collections import deque

class SlidingWindowLimiter:
    def __init__(self, limit: int, window_s: float):
        self.limit, self.window = limit, window_s
        self.hits: dict[str, deque[float]] = {}

    def allow(self, key: str) -> bool:
        now = time.monotonic()
        q = self.hits.setdefault(key, deque())
        while q and now - q[0] >= self.window:
            q.popleft()
        if len(q) < self.limit:
            q.append(now)
            return True
        return False
```

Exact, but stores one timestamp per request. The **sliding window counter** approximation keeps just two
counters (current and previous window) and weights the previous one.

| Algorithm | Bursts | Memory | Accuracy |
|---|---|---|---|
| Fixed window counter | 2× burst at window edges | tiny | low |
| Sliding window log | no | one entry per request | exact |
| Sliding window counter | smoothed | 2 counters | good |
| Token bucket | allowed up to capacity | 2 numbers | good |
| Leaky bucket | smoothed output rate | queue | good |

### Distributed: token bucket on Redis with Lua

With many API servers, the limit must be shared. A Lua script runs **atomically** inside Redis:

```python
import time
import redis

TOKEN_BUCKET_LUA = """
local key      = KEYS[1]
local capacity = tonumber(ARGV[1])
local rate     = tonumber(ARGV[2])
local now      = tonumber(ARGV[3])
local cost     = tonumber(ARGV[4])

local data   = redis.call('HMGET', key, 'tokens', 'ts')
local tokens = tonumber(data[1]) or capacity
local ts     = tonumber(data[2]) or now

tokens = math.min(capacity, tokens + (now - ts) * rate)
local allowed = 0
if tokens >= cost then
  tokens = tokens - cost
  allowed = 1
end
redis.call('HSET', key, 'tokens', tokens, 'ts', now)
redis.call('EXPIRE', key, math.ceil(capacity / rate) * 2)
return allowed
"""

r = redis.Redis()
bucket = r.register_script(TOKEN_BUCKET_LUA)

def allow(client_id: str, capacity: int = 10, rate: float = 5.0) -> bool:
    return bucket(keys=[f"rl:{client_id}"], args=[capacity, rate, time.time(), 1]) == 1
```

FastAPI dependency:

```python
from fastapi import Depends, HTTPException, Request

def rate_limited(request: Request) -> None:
    key = request.headers.get("X-API-Key") or request.client.host
    if not allow(key):
        raise HTTPException(429, "too many requests", headers={"Retry-After": "1"})

# @app.get("/search", dependencies=[Depends(rate_limited)])
```

Decide the **failure policy**: if Redis is down, fail open (allow) for normal APIs, fail closed for login/OTP endpoints.

---

## 2. Circuit breaker

*HLD: `CoreSystemDesignPrinciples.pdf`, `Scaling Systems and Security in System Design.pdf`*

When a dependency is failing, retrying makes it worse and ties up your workers. A breaker **fails fast**:

```
CLOSED ──(N failures)──> OPEN ──(cooldown passes)──> HALF_OPEN ──(trial succeeds)──> CLOSED
                           ▲                              │
                           └────────(trial fails)─────────┘
```

```python
import time
import threading
from enum import Enum

class State(Enum):
    CLOSED = "closed"
    OPEN = "open"
    HALF_OPEN = "half_open"

class CircuitOpenError(Exception):
    pass

class CircuitBreaker:
    def __init__(self, failure_threshold: int = 5, reset_timeout: float = 30.0):
        self.failure_threshold = failure_threshold
        self.reset_timeout = reset_timeout
        self.state = State.CLOSED
        self.failures = 0
        self.opened_at = 0.0
        self.lock = threading.Lock()

    def call(self, fn, *args, **kwargs):
        with self.lock:
            if self.state is State.OPEN:
                if time.monotonic() - self.opened_at < self.reset_timeout:
                    raise CircuitOpenError("circuit open: failing fast")
                self.state = State.HALF_OPEN          # let one trial request through
        try:
            result = fn(*args, **kwargs)
        except Exception:
            with self.lock:
                self.failures += 1
                if self.state is State.HALF_OPEN or self.failures >= self.failure_threshold:
                    self.state = State.OPEN
                    self.opened_at = time.monotonic()
            raise
        with self.lock:
            self.failures = 0
            self.state = State.CLOSED
        return result


breaker = CircuitBreaker(failure_threshold=3, reset_timeout=2)

def flaky():
    raise ConnectionError("payments down")

for i in range(5):
    try:
        breaker.call(flaky)
    except Exception as e:
        print(i, type(e).__name__, breaker.state.value)
# 0 ConnectionError closed / 1 ConnectionError closed / 2 ConnectionError open
# 3 CircuitOpenError open / 4 CircuitOpenError open
```

Production refinements: count failures in a rolling time window, only count certain errors (timeouts, 5xx, not
404s), limit concurrent half-open trials, and expose state as a metric. Libraries: `pybreaker`, `aiobreaker`.

---

## 3. Caches

*HLD: `Scalability and Performance.pdf`, `System Design Cheatsheet 1.pdf`*

### TTL + LRU cache

```python
import time
from collections import OrderedDict

class TTLCache:
    def __init__(self, maxsize: int = 1024, ttl: float = 60.0):
        self.maxsize, self.ttl = maxsize, ttl
        self.data: OrderedDict[str, tuple[float, object]] = OrderedDict()

    def get(self, key: str, default=None):
        item = self.data.get(key)
        if item is None:
            return default
        expires, value = item
        if time.monotonic() >= expires:
            del self.data[key]
            return default
        self.data.move_to_end(key)
        return value

    def set(self, key: str, value) -> None:
        self.data[key] = (time.monotonic() + self.ttl, value)
        self.data.move_to_end(key)
        while len(self.data) > self.maxsize:
            self.data.popitem(last=False)
```

(`cachetools.TTLCache` is the production-ready version.)

### Caching strategies

| Strategy | How | Trade-off |
|---|---|---|
| **Cache-aside** | app reads cache → on miss reads DB and fills cache | most common; stale until TTL/invalidation |
| Read-through | cache library loads from DB on miss | simpler app code |
| Write-through | write to cache and DB together | consistent, slower writes |
| Write-behind | write to cache, flush to DB later | fast, risk of loss |

**Invalidation:** delete the key after writing to the DB (not before), and always set a TTL as a safety net.

### Cache stampede protection (single-flight)

When a hot key expires, 1,000 concurrent requests all miss and hit the database at once. **Single-flight**
makes concurrent callers for the same key share one load:

```python
import asyncio

class SingleFlight:
    def __init__(self):
        self.inflight: dict[str, asyncio.Future] = {}

    async def do(self, key: str, loader):
        if key in self.inflight:
            return await self.inflight[key]          # join the existing load
        fut = asyncio.get_running_loop().create_future()
        self.inflight[key] = fut
        try:
            result = await loader()
            fut.set_result(result)
            return result
        except Exception as e:
            fut.set_exception(e)
            raise
        finally:
            del self.inflight[key]

calls = 0
async def load_product():
    global calls
    calls += 1
    await asyncio.sleep(0.1)       # slow DB query
    return {"id": 1, "name": "book"}

async def main():
    sf = SingleFlight()
    results = await asyncio.gather(*(sf.do("product:1", load_product) for _ in range(100)))
    print(len(results), "results,", calls, "DB call")      # 100 results, 1 DB call

asyncio.run(main())
```

Across servers, use a short Redis lock (`SET key NX EX`) around the reload, or **probabilistic early expiration**
(refresh slightly before expiry with increasing probability). Add **TTL jitter** so many keys don't expire together.

---

## 4. Consistent hashing

*HLD: `Databases and Storage.pdf`, `6. CDN`, `23. MongoDb.pdf`*

With `hash(key) % N` servers, adding one server remaps almost every key (cache wipe-out). Consistent hashing
places servers and keys on a ring; a key belongs to the next server clockwise. Adding/removing a server moves
only ~1/N of keys. **Virtual nodes** spread load evenly.

```python
import bisect
import hashlib
from collections import Counter

class ConsistentHashRing:
    def __init__(self, nodes: list[str] | None = None, vnodes: int = 100):
        self.vnodes = vnodes
        self.ring: list[int] = []
        self.owner: dict[int, str] = {}
        for n in nodes or []:
            self.add(n)

    @staticmethod
    def _hash(key: str) -> int:
        return int.from_bytes(hashlib.md5(key.encode()).digest()[:8], "big")   # fast, well-distributed; not for security

    def add(self, node: str) -> None:
        for i in range(self.vnodes):
            h = self._hash(f"{node}#{i}")
            bisect.insort(self.ring, h)
            self.owner[h] = node

    def remove(self, node: str) -> None:
        for i in range(self.vnodes):
            h = self._hash(f"{node}#{i}")
            self.ring.remove(h)
            del self.owner[h]

    def get(self, key: str) -> str:
        h = self._hash(key)
        idx = bisect.bisect(self.ring, h) % len(self.ring)    # wrap around the ring
        return self.owner[self.ring[idx]]


ring = ConsistentHashRing(["cache-a", "cache-b", "cache-c"])
keys = [f"user:{i}" for i in range(10_000)]
before = {k: ring.get(k) for k in keys}
print(Counter(before.values()))                 # roughly even split
ring.add("cache-d")
moved = sum(before[k] != ring.get(k) for k in keys)
print(f"moved {moved / len(keys):.0%} of keys") # ~25%, not ~75%
```

Used by Cassandra, DynamoDB, Redis Cluster (hash slots variant), CDNs, and load balancers.

---

## 5. Unique ID generation

*HLD: `42. Unique ID Generator.pdf`*

Requirements: unique across machines, roughly time-sortable (good for DB indexes), 64-bit, no coordination per ID.

### Snowflake (Twitter)

```
| 1 bit unused | 41 bits ms timestamp | 10 bits machine id | 12 bits sequence |
  ~69 years from a custom epoch          1024 machines        4096 IDs/ms/machine
```

```python
import threading
import time

class Snowflake:
    EPOCH_MS = 1_704_067_200_000          # 2024-01-01 UTC
    MACHINE_BITS, SEQ_BITS = 10, 12
    MAX_SEQ = (1 << SEQ_BITS) - 1

    def __init__(self, machine_id: int):
        if not 0 <= machine_id < (1 << self.MACHINE_BITS):
            raise ValueError("machine_id out of range")
        self.machine_id = machine_id
        self.last_ms = -1
        self.seq = 0
        self.lock = threading.Lock()

    def _now(self) -> int:
        return int(time.time() * 1000)

    def next_id(self) -> int:
        with self.lock:
            ms = self._now()
            if ms < self.last_ms:
                raise RuntimeError("clock moved backwards")   # or wait until it catches up
            if ms == self.last_ms:
                self.seq = (self.seq + 1) & self.MAX_SEQ
                if self.seq == 0:                             # 4096 IDs used this ms: wait for the next ms
                    while ms <= self.last_ms:
                        ms = self._now()
            else:
                self.seq = 0
            self.last_ms = ms
            return ((ms - self.EPOCH_MS) << (self.MACHINE_BITS + self.SEQ_BITS)) \
                   | (self.machine_id << self.SEQ_BITS) | self.seq

    @classmethod
    def parse(cls, id_: int) -> dict:
        return {
            "timestamp_ms": (id_ >> (cls.MACHINE_BITS + cls.SEQ_BITS)) + cls.EPOCH_MS,
            "machine_id": (id_ >> cls.SEQ_BITS) & ((1 << cls.MACHINE_BITS) - 1),
            "sequence": id_ & cls.MAX_SEQ,
        }

gen = Snowflake(machine_id=7)
ids = [gen.next_id() for _ in range(5)]
print(ids == sorted(ids), len(set(ids)) == 5, Snowflake.parse(ids[0])["machine_id"])  # True True 7
```

Machine IDs come from config, a Kubernetes StatefulSet ordinal, or a lease in ZooKeeper/etcd/Redis.

### Alternatives

| Option | Size | Sortable | Notes |
|---|---|---|---|
| DB auto-increment | 64-bit | yes | simple; single point of contention; leaks volume |
| UUIDv4 (`uuid.uuid4()`) | 128-bit | no | random → poor B-tree locality |
| **UUIDv7** (`uuid.uuid7()` in Python 3.14, or `uuid6` package) | 128-bit | yes | time-ordered UUID, great default for new systems |
| ULID | 128-bit | yes | base32 string form |
| Snowflake | 64-bit | yes | fits `BIGINT`, needs machine IDs |
| Ticket server / ranges | 64-bit | mostly | DB hands out ranges of 1,000 IDs to each server |

---

## 6. URL shortener encoding (Base62)

*HLD: `44. URL Shortening System.pdf`*

Turn a numeric ID (from Snowflake or a counter) into a short code using `[0-9a-zA-Z]`:

```python
import string

ALPHABET = string.digits + string.ascii_lowercase + string.ascii_uppercase   # 62 chars
BASE = len(ALPHABET)
INDEX = {c: i for i, c in enumerate(ALPHABET)}

def encode(n: int) -> str:
    if n == 0:
        return ALPHABET[0]
    out = []
    while n:
        n, rem = divmod(n, BASE)
        out.append(ALPHABET[rem])
    return "".join(reversed(out))

def decode(s: str) -> int:
    n = 0
    for c in s:
        n = n * BASE + INDEX[c]
    return n

code = encode(125_000_000_000)
print(code, decode(code))      # 2crtgcg 125000000000
```

7 characters of Base62 = 62⁷ ≈ 3.5 trillion codes. Sequential IDs make codes guessable; if that matters, shuffle
the ID first (e.g. multiply by a large odd number modulo 2⁶⁴, or use a block cipher like Feistel / `hashids`/`sqids`).

Minimal service:

```python
from fastapi import FastAPI, HTTPException
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, HttpUrl

app = FastAPI()
ids = Snowflake(machine_id=1)
store: dict[str, str] = {}                      # in production: DB + Redis cache for hot codes

class ShortenIn(BaseModel):
    url: HttpUrl

@app.post("/shorten", status_code=201)
def shorten(body: ShortenIn):
    code = encode(ids.next_id())
    store[code] = str(body.url)
    return {"code": code, "short_url": f"https://sho.rt/{code}"}

@app.get("/{code}")
def follow(code: str):
    if (url := store.get(code)) is None:
        raise HTTPException(404)
    return RedirectResponse(url, status_code=302)   # 301 is cached by browsers (fewer hits, no analytics)
```

---

## 7. Bloom filter

*HLD: `46. Web Crawler.pdf`, `40. Typeahead.pdf`, `31. Search System.pdf`*

A compact structure answering "**definitely not** in the set" or "**probably** in the set". No false negatives,
tunable false positives. Uses: "has this URL been crawled?", "is this username taken?" before hitting the DB,
avoiding cache lookups for keys that don't exist.

```python
import hashlib
import math

class BloomFilter:
    def __init__(self, expected_items: int, fp_rate: float = 0.01):
        self.size = math.ceil(-expected_items * math.log(fp_rate) / (math.log(2) ** 2))  # bits
        self.k = max(1, round(self.size / expected_items * math.log(2)))                 # hash functions
        self.bits = bytearray((self.size + 7) // 8)

    def _positions(self, item: str):
        digest = hashlib.sha256(item.encode()).digest()
        h1 = int.from_bytes(digest[:8], "big")
        h2 = int.from_bytes(digest[8:16], "big")
        for i in range(self.k):                       # double hashing: h1 + i*h2
            yield (h1 + i * h2) % self.size

    def add(self, item: str) -> None:
        for p in self._positions(item):
            self.bits[p // 8] |= 1 << (p % 8)

    def __contains__(self, item: str) -> bool:
        return all(self.bits[p // 8] & (1 << (p % 8)) for p in self._positions(item))


bf = BloomFilter(expected_items=100_000, fp_rate=0.01)
for i in range(100_000):
    bf.add(f"https://site.com/page/{i}")
print("https://site.com/page/42" in bf)        # True
fps = sum(f"https://other.com/{i}" in bf for i in range(10_000))
print(f"false positive rate ≈ {fps / 10_000:.2%}, memory = {len(bf.bits) / 1024:.0f} KB")  # ~1%, ~117 KB
```

Redis offers Bloom filters via the RedisBloom module (`BF.ADD`, `BF.EXISTS`).

---

## 8. Idempotency keys

*HLD: `27. Payment System.pdf`, `43. UPI.pdf`*

A client retries `POST /payments` after a timeout. Did the first one go through? With an **idempotency key**,
the server guarantees the operation happens once and returns the same response for retries.

```python
import hashlib
import json
from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import JSONResponse

app = FastAPI()
# key -> {"status": "processing"|"done", "request_hash": str, "response": dict, "code": int}
idem_store: dict[str, dict] = {}       # production: a DB table with a UNIQUE key, or Redis SET NX + TTL

@app.post("/payments")
def create_payment(body: dict, idempotency_key: str = Header(...)):
    req_hash = hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()
    existing = idem_store.get(idempotency_key)
    if existing:
        if existing["request_hash"] != req_hash:
            raise HTTPException(422, "idempotency key reused with a different request")
        if existing["status"] == "processing":
            raise HTTPException(409, "request with this key is still processing")
        return JSONResponse(existing["response"], status_code=existing["code"])

    idem_store[idempotency_key] = {"status": "processing", "request_hash": req_hash}   # atomic insert in real DB
    try:
        response = {"payment_id": "pay_123", "amount": body["amount"], "status": "succeeded"}  # do the real work
        idem_store[idempotency_key].update(status="done", response=response, code=201)
        return JSONResponse(response, status_code=201)
    except Exception:
        del idem_store[idempotency_key]        # allow a clean retry
        raise
```

The claim step must be atomic: `INSERT ... ON CONFLICT DO NOTHING` in Postgres, or `SET key value NX EX 86400` in Redis.

---

## 9. Distributed lock with Redis

*HLD: `18. Job Scheduling System.pdf`*

Ensure only one worker runs a job at a time across machines:

```python
import uuid
import redis

r = redis.Redis()

RELEASE_LUA = """
if redis.call('GET', KEYS[1]) == ARGV[1] then
  return redis.call('DEL', KEYS[1])
end
return 0
"""
release_script = r.register_script(RELEASE_LUA)

class RedisLock:
    def __init__(self, name: str, ttl_s: int = 30):
        self.key, self.ttl = f"lock:{name}", ttl_s
        self.token = str(uuid.uuid4())

    def __enter__(self):
        if not r.set(self.key, self.token, nx=True, ex=self.ttl):   # atomic "set if not exists" + expiry
            raise RuntimeError(f"{self.key} is held by someone else")
        return self

    def __exit__(self, *exc):
        release_script(keys=[self.key], args=[self.token])        # delete only if we still own it

# with RedisLock("daily-report"):
#     generate_report()
```

- The **TTL** prevents a crashed holder from blocking forever; the **token** check stops you deleting someone else's lock after yours expired.
- A lock can still expire while you're working (GC pause, slow network). For correctness-critical work, use **fencing tokens**: an increasing number stored with the lock, which the storage layer checks and rejects writes with older tokens.
- Often a database constraint or `SELECT ... FOR UPDATE SKIP LOCKED` is simpler and safer than a distributed lock.

---

## 10. Retries, bulkheads, timeouts (async)

```python
import asyncio
import random

async def with_retry(fn, *, attempts=4, base=0.1, cap=2.0, retry_on=(ConnectionError, TimeoutError)):
    for attempt in range(attempts):
        try:
            return await fn()
        except retry_on:
            if attempt == attempts - 1:
                raise
            await asyncio.sleep(random.uniform(0, min(cap, base * 2 ** attempt)))   # full jitter

class Bulkhead:
    """Separate concurrency limit per dependency: a slow service can't consume every worker."""
    def __init__(self, limit: int, queue_timeout: float = 0.5):
        self.sem = asyncio.Semaphore(limit)
        self.queue_timeout = queue_timeout

    async def run(self, coro_fn):
        try:
            async with asyncio.timeout(self.queue_timeout):
                await self.sem.acquire()
        except TimeoutError:
            raise RuntimeError("bulkhead full: rejecting") from None
        try:
            return await coro_fn()
        finally:
            self.sem.release()

payments_bulkhead = Bulkhead(limit=20)
recommendations_bulkhead = Bulkhead(limit=5)

async def call_payments():
    async with asyncio.timeout(2.0):                # per-call deadline
        await asyncio.sleep(0.05)                   # await client.post(...)
        return "ok"

async def main():
    print(await payments_bulkhead.run(lambda: with_retry(call_payments)))

asyncio.run(main())
```

Retry only **idempotent** operations; put the **timeout inside** the retry loop and an overall deadline outside it;
retry at **one layer** (not client + gateway + service, which multiplies load); use a retry budget during outages.

---

## 11. Request batching

*HLD: `1. Ad Click Event Aggregation System.pdf`, `22. Metrics Monitoring and Alerting System.pdf`*

Writing events one at a time is slow. Buffer them and flush by **size or time**, whichever comes first:

```python
import asyncio

class MicroBatcher:
    def __init__(self, flush_fn, max_size: int = 500, max_wait: float = 0.2):
        self.flush_fn, self.max_size, self.max_wait = flush_fn, max_size, max_wait
        self.queue: asyncio.Queue = asyncio.Queue(maxsize=10_000)    # bounded → backpressure

    async def add(self, item) -> None:
        await self.queue.put(item)

    async def run(self) -> None:
        loop = asyncio.get_running_loop()
        while True:
            batch = [await self.queue.get()]
            deadline = loop.time() + self.max_wait
            while len(batch) < self.max_size:
                remaining = deadline - loop.time()
                if remaining <= 0:
                    break
                try:
                    batch.append(await asyncio.wait_for(self.queue.get(), remaining))
                except TimeoutError:
                    break
            await self.flush_fn(batch)            # e.g. one INSERT ... VALUES (...), (...), ... or Kafka send_batch

async def write_to_db(batch):
    print(f"flushed {len(batch)} events")

async def main():
    b = MicroBatcher(write_to_db, max_size=100, max_wait=0.1)
    runner = asyncio.create_task(b.run())
    for i in range(250):
        await b.add({"click": i})
    await asyncio.sleep(0.3)
    runner.cancel()

asyncio.run(main())    # flushed 100 events / flushed 100 events / flushed 50 events
```

On shutdown, flush what's left before exiting.

---

## 12. Durable job queue on Postgres

*HLD: `18. Job Scheduling System.pdf`, `Asynchronous Systems.pdf`*

Before adding Kafka or RabbitMQ, Postgres can be a reliable queue for moderate volume:

```sql
CREATE TABLE jobs (
    id          BIGSERIAL PRIMARY KEY,
    kind        TEXT NOT NULL,
    payload     JSONB NOT NULL,
    status      TEXT NOT NULL DEFAULT 'queued',     -- queued | running | done | failed
    attempts    INT  NOT NULL DEFAULT 0,
    run_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    locked_at   TIMESTAMPTZ
);
CREATE INDEX jobs_ready ON jobs (run_at) WHERE status = 'queued';
```

```python
import json
import time
import psycopg

CLAIM = """
UPDATE jobs SET status = 'running', locked_at = now(), attempts = attempts + 1
WHERE id = (
    SELECT id FROM jobs
    WHERE status = 'queued' AND run_at <= now()
    ORDER BY run_at
    FOR UPDATE SKIP LOCKED          -- each worker skips rows another worker is claiming
    LIMIT 1
)
RETURNING id, kind, payload, attempts
"""

def worker(dsn: str, handlers: dict) -> None:
    with psycopg.connect(dsn, autocommit=True) as conn:
        while True:
            row = conn.execute(CLAIM).fetchone()
            if row is None:
                time.sleep(1)                 # or LISTEN/NOTIFY to wake up instantly
                continue
            job_id, kind, payload, attempts = row
            try:
                handlers[kind](payload)
                conn.execute("UPDATE jobs SET status = 'done' WHERE id = %s", (job_id,))
            except Exception:
                if attempts >= 5:
                    conn.execute("UPDATE jobs SET status = 'failed' WHERE id = %s", (job_id,))
                else:
                    conn.execute(
                        "UPDATE jobs SET status = 'queued', run_at = now() + make_interval(secs => %s) WHERE id = %s",
                        (2 ** attempts, job_id),          # exponential backoff
                    )
```

A reaper resets jobs stuck in `running` with an old `locked_at` (crashed workers). Bonus: enqueueing a job in the
**same transaction** as your business write gives you the outbox pattern for free.

---

## 13. Leaderboard / top-K

*HLD: `22. Metrics Monitoring...`, `40. Typeahead.pdf`, `38. Youtube.pdf` (trending)*

Real-time leaderboard with a Redis sorted set (O(log n) updates):

```python
import redis
r = redis.Redis(decode_responses=True)

r.zincrby("game:leaderboard", 50, "asha")
r.zincrby("game:leaderboard", 30, "ravi")
top10 = r.zrevrange("game:leaderboard", 0, 9, withscores=True)
rank = r.zrevrank("game:leaderboard", "ravi")          # 0-based position
```

Top-K heavy hitters in a stream with bounded memory, in pure Python:

```python
import heapq
from collections import Counter

def top_k(stream, k: int) -> list[tuple[str, int]]:
    counts = Counter(stream)                              # exact; for huge streams use Count-Min Sketch
    return heapq.nlargest(k, counts.items(), key=lambda kv: kv[1])

print(top_k(["py", "go", "py", "java", "py", "go"], 2))   # [('py', 3), ('go', 2)]
```

---

## Which building block for which HLD problem?

| HLD case study (PDF in Part 3) | Building blocks from this chapter |
|---|---|
| 28. Rate Limiter | token bucket, sliding window, Redis Lua |
| 44. URL Shortening | Snowflake / counter + Base62, cache-aside, Bloom filter |
| 42. Unique ID Generator | Snowflake, UUIDv7, ranges |
| 27. Payment System, 43. UPI | idempotency keys, outbox, retries, circuit breaker |
| 48. Chat System, 47. WhatsApp | IDs per message, Redis pub/sub (Ch. 13), batching |
| 25. Notification System | job queue, retries + backoff, rate limiter per user, idempotency |
| 18. Job Scheduling | Postgres queue with SKIP LOCKED, distributed lock |
| 46. Web Crawler | Bloom filter, rate limit per domain, consistent hashing of URLs |
| 6. CDN, 23. MongoDB | consistent hashing, TTL caches |
| 1. Ad Click Aggregation, 22. Metrics | micro-batching, top-K, time-window counters |
| 40. Typeahead | trie ([LLD 20](LLD/20-Stack-Overflow.md)), top-K, caching |

---

## Practice

1. Add the Redis token-bucket limiter to your API as a FastAPI dependency; load-test with `hey` or `locust` and watch 429s.
2. Wrap an `httpx` call to a flaky endpoint with retry + circuit breaker + bulkhead; graph breaker state changes in logs.
3. Measure key movement when removing a node from the consistent hash ring with 10 vs 200 virtual nodes.
4. Build the URL shortener with SQLite + Redis cache-aside + click counting via micro-batching.
5. Implement a sliding-window-counter rate limiter (two windows, weighted) and compare its accuracy with the log version.

---

## Interview check
- Compare token bucket, leaky bucket, fixed window, sliding window. How do you rate limit across many servers?
- Explain the circuit breaker states. Why is it needed if you already have retries?
- What is a cache stampede and how do you prevent it?
- Why consistent hashing? What are virtual nodes?
- Design a 64-bit unique ID generator. What happens if the clock goes backwards?
- How does a Bloom filter work? Can it have false negatives?
- How do idempotency keys make payment APIs safe to retry?
- What can go wrong with a Redis distributed lock? What is a fencing token?

<details>
<summary>Answers</summary>

**Compare token bucket, leaky bucket, fixed window, sliding window. How do you rate limit across many servers?**
Fixed window: one counter per window — simple, but allows 2× bursts at window edges. Sliding log: exact, but stores every timestamp. Sliding window counter: weighted current + previous counters — accurate enough, cheap. Token bucket: allows bursts up to capacity, then a steady refill rate. Leaky bucket: smooths output to a constant rate. Across servers, keep counters in Redis and update them atomically (`INCR`+`EXPIRE`, or Lua scripts for sliding and token bucket), or enforce at the API gateway. See [LLD 24](LLD/24-Rate-Limiter.md).

**Explain the circuit breaker states. Why is it needed if you already have retries?**
Closed: calls pass, failures are counted. Open: calls fail immediately for a cool-down period. Half-open: a few trial calls; success closes it, failure reopens it. Retries help with brief blips, but against a dependency that's down they multiply load and tie up threads and connections. The breaker fails fast, protects your resources, and gives the dependency room to recover.

**What is a cache stampede and how do you prevent it?**
A hot key expires and many concurrent requests miss at once, all hitting the DB with the same expensive query. Prevent it with single-flight (a per-key lock or future so one request recomputes and others wait), early probabilistic refresh before expiry, TTL jitter, serving stale data while refreshing, or pre-warming hot keys.

**Why consistent hashing? What are virtual nodes?**
With `hash % N`, changing N remaps almost every key (mass cache misses or data movement). Consistent hashing places nodes and keys on a ring, so adding or removing a node moves only about 1/N of the keys. Virtual nodes give each physical node many ring positions, evening out the distribution and spreading a failed node's load across all others.

**Design a 64-bit unique ID generator. What happens if the clock goes backwards?**
Snowflake layout: 1 sign bit, 41 bits of milliseconds since a custom epoch (~69 years), 10 bits of machine id, 12-bit per-millisecond sequence (4096 ids/ms/machine). The ids are roughly time-sorted and need no coordination. If the clock goes backwards, refuse to issue ids (or wait) until it catches up, or keep issuing from the last timestamp, so ids never repeat. Use NTP slewing and alert on it.

**How does a Bloom filter work? Can it have false negatives?**
A bit array plus k hash functions. Add: set k bits. Check: if any of the k bits is 0, the item is definitely absent; if all are 1, it's probably present. False positives happen (other items set those bits); false negatives can't, unless you delete items — use a counting Bloom filter for deletion.

**How do idempotency keys make payment APIs safe to retry?**
The client sends a unique key with each payment request. The server atomically records key → (request hash, status/response) before processing. A retry with the same key returns the stored result instead of charging again; the same key with a different body is rejected. Keys expire after a window.

**What can go wrong with a Redis distributed lock? What is a fencing token?**
The lock can expire while the holder is still working (GC pause, slow I/O), letting a second client acquire it — two holders. Failover can also lose the lock if the replica didn't have it. A fencing token is a monotonically increasing number issued with each lock acquisition; the protected resource rejects writes carrying an older token, so a stale holder can't corrupt data.

</details>
