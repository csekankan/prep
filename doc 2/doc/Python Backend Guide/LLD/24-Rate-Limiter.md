# LLD 24 — Rate Limiter

*Matches HLD guide: `Part 3/28. Rate Limiter.pdf` (that PDF covers the distributed design; this file is the in-process LLD).
The building blocks are also introduced in [Chapter 21](../21-System-Design-Building-Blocks.md).*

## Requirements
- Limit requests **per key** (user id, API key, IP), e.g. 5 requests per 10 seconds.
- Support several **algorithms** behind one interface: fixed window, sliding window log, sliding window counter, token bucket, leaky bucket.
- **Rules** per endpoint/tier: free users 5/10 s, paid 100/10 s; the most specific rule wins.
- Return **allowed / denied** with `retry_after` and `remaining` so the API can set `429` + `Retry-After` / `X-RateLimit-*` headers.
- Thread-safe; memory doesn't grow forever with old keys.
- Easy to apply as a **decorator** on functions.

## Entities
| Entity | Responsibility |
|---|---|
| `Decision` | allowed, remaining, retry_after |
| `Limiter` (Protocol) | `allow(key) -> Decision` |
| `FixedWindow`, `SlidingLog`, `SlidingCounter`, `TokenBucket`, `LeakyBucket` | algorithms (Strategy) |
| `Rule` | match (endpoint, tier) → limiter factory |
| `RateLimiterService` | picks a rule, keeps one limiter per rule, checks the request |
| `rate_limited` | decorator |

## Algorithms in one table
| Algorithm | Memory per key | Bursts | Accuracy | Notes |
|---|---|---|---|---|
| Fixed window | 1 counter | up to 2× at window edges | low | simplest; `INCR` + `EXPIRE` in Redis |
| Sliding log | 1 timestamp per request | none | exact | memory-heavy at high limits |
| Sliding counter | 2 counters | smoothed | approximate (~0.003% error in Cloudflare's measurements) | best default for APIs |
| Token bucket | tokens + last time | allows bursts up to capacity | exact average rate | AWS / Stripe style |
| Leaky bucket | queue level + last time | smooths output to a constant rate | exact | traffic shaping |

## Code

```python
from __future__ import annotations

import functools
import math
import threading
import time
from collections import deque
from dataclasses import dataclass
from typing import Callable, Protocol


@dataclass(frozen=True)
class Decision:
    allowed: bool
    remaining: int
    retry_after: float = 0.0

    def headers(self, limit: int) -> dict[str, str]:
        h = {"X-RateLimit-Limit": str(limit), "X-RateLimit-Remaining": str(self.remaining)}
        if not self.allowed:
            h["Retry-After"] = str(math.ceil(self.retry_after))
        return h


class Limiter(Protocol):
    limit: int
    def allow(self, key: str) -> Decision: ...


Clock = Callable[[], float]


class _Base:
    def __init__(self, limit: int, window: float, clock: Clock = time.monotonic):
        self.limit, self.window, self.clock = limit, window, clock
        self._lock = threading.Lock()


class FixedWindow(_Base):
    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self.counts: dict[str, tuple[int, int]] = {}        # key -> (window id, count)

    def allow(self, key):
        now = self.clock()
        wid = int(now // self.window)
        with self._lock:
            w, c = self.counts.get(key, (wid, 0))
            if w != wid:
                w, c = wid, 0
            if c < self.limit:
                self.counts[key] = (w, c + 1)
                return Decision(True, self.limit - c - 1)
            return Decision(False, 0, (wid + 1) * self.window - now)


class SlidingLog(_Base):
    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self.logs: dict[str, deque[float]] = {}

    def allow(self, key):
        now = self.clock()
        with self._lock:
            q = self.logs.setdefault(key, deque())
            while q and q[0] <= now - self.window:
                q.popleft()
            if len(q) < self.limit:
                q.append(now)
                return Decision(True, self.limit - len(q))
            return Decision(False, 0, q[0] + self.window - now)


class SlidingCounter(_Base):
    """Weighted: count = current + previous × (overlap fraction of the previous window)."""
    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self.state: dict[str, tuple[int, int, int]] = {}     # key -> (window id, current, previous)

    def allow(self, key):
        now = self.clock()
        wid = int(now // self.window)
        with self._lock:
            w, cur, prev = self.state.get(key, (wid, 0, 0))
            if w != wid:
                prev, cur = (cur if w == wid - 1 else 0), 0
                w = wid
            elapsed = (now % self.window) / self.window
            estimated = cur + prev * (1 - elapsed)
            if estimated + 1 <= self.limit:
                self.state[key] = (w, cur + 1, prev)
                return Decision(True, int(self.limit - estimated - 1))
            self.state[key] = (w, cur, prev)
            # time until the previous window's weight drops enough for one more request
            need = estimated + 1 - self.limit
            wait = (need / prev) * self.window if prev else (wid + 1) * self.window - now
            return Decision(False, 0, min(wait, (wid + 1) * self.window - now))


class TokenBucket:
    def __init__(self, capacity: int, refill_per_sec: float, clock: Clock = time.monotonic):
        self.limit, self.rate, self.clock = capacity, refill_per_sec, clock
        self.buckets: dict[str, tuple[float, float]] = {}     # key -> (tokens, last time)
        self._lock = threading.Lock()

    def allow(self, key, cost: float = 1.0):
        now = self.clock()
        with self._lock:
            tokens, last = self.buckets.get(key, (float(self.limit), now))
            tokens = min(self.limit, tokens + (now - last) * self.rate)
            if tokens >= cost:
                self.buckets[key] = (tokens - cost, now)
                return Decision(True, int(tokens - cost))
            self.buckets[key] = (tokens, now)
            return Decision(False, 0, (cost - tokens) / self.rate)


class LeakyBucket:
    """Bucket of size `capacity` leaks at `leak_per_sec`; a request adds 1 unit of water."""
    def __init__(self, capacity: int, leak_per_sec: float, clock: Clock = time.monotonic):
        self.limit, self.rate, self.clock = capacity, leak_per_sec, clock
        self.levels: dict[str, tuple[float, float]] = {}
        self._lock = threading.Lock()

    def allow(self, key):
        now = self.clock()
        with self._lock:
            level, last = self.levels.get(key, (0.0, now))
            level = max(0.0, level - (now - last) * self.rate)
            if level + 1 <= self.limit:
                self.levels[key] = (level + 1, now)
                return Decision(True, int(self.limit - level - 1))
            self.levels[key] = (level, now)
            return Decision(False, 0, (level + 1 - self.limit) / self.rate)


@dataclass(frozen=True)
class Rule:
    endpoint: str              # "*" matches all
    tier: str                  # "*" matches all
    make: Callable[[], Limiter]

    def specificity(self) -> int:
        return (self.endpoint != "*") * 2 + (self.tier != "*")


class RateLimiterService:
    def __init__(self, rules: list[Rule]):
        self.rules = sorted(rules, key=lambda r: -r.specificity())
        self._limiters: dict[Rule, Limiter] = {}

    def check(self, user: str, tier: str, endpoint: str) -> tuple[Decision, int]:
        rule = next(r for r in self.rules
                    if r.endpoint in ("*", endpoint) and r.tier in ("*", tier))
        lim = self._limiters.setdefault(rule, rule.make())
        return lim.allow(f"{user}:{endpoint}"), lim.limit


class TooManyRequests(Exception):
    def __init__(self, retry_after: float):
        super().__init__(f"429 Too Many Requests, retry after {retry_after:.1f}s")
        self.retry_after = retry_after


def rate_limited(limiter: Limiter, key_fn: Callable[..., str]):
    def deco(fn):
        @functools.wraps(fn)
        def wrapper(*args, **kwargs):
            d = limiter.allow(key_fn(*args, **kwargs))
            if not d.allowed:
                raise TooManyRequests(d.retry_after)
            return fn(*args, **kwargs)
        return wrapper
    return deco


def main() -> None:
    now = [0.0]
    clock = lambda: now[0]

    def run(name: str, lim: Limiter, times: list[float]) -> None:
        out = []
        for t in times:
            now[0] = t
            d = lim.allow("u1")
            out.append("✓" if d.allowed else f"✗({d.retry_after:.1f})")
        print(f"{name:<15} {' '.join(out)}")

    # 3 requests per 10 s; burst at the end of window 0 and start of window 1
    times = [8, 9, 9.5, 10.1, 10.2, 10.3, 15, 21]
    print("times:         ", times)
    run("fixed window", FixedWindow(3, 10, clock), times)
    run("sliding log", SlidingLog(3, 10, clock), times)
    run("sliding counter", SlidingCounter(3, 10, clock), times)
    run("token bucket", TokenBucket(3, 0.3, clock), times)
    run("leaky bucket", LeakyBucket(3, 0.3, clock), times)

    svc = RateLimiterService([
        Rule("*", "*", lambda: FixedWindow(100, 60, clock)),
        Rule("*", "free", lambda: SlidingLog(2, 60, clock)),
        Rule("/login", "*", lambda: SlidingLog(1, 60, clock)),
    ])
    now[0] = 100
    for user, tier, ep in [("asha", "free", "/search"), ("asha", "free", "/search"), ("asha", "free", "/search"),
                           ("ravi", "paid", "/search"), ("ravi", "paid", "/login"), ("ravi", "paid", "/login")]:
        d, limit = svc.check(user, tier, ep)
        print(f"{user} {tier} {ep:<8} -> {'200' if d.allowed else '429'} {d.headers(limit)}")

    send_otp_limiter = TokenBucket(capacity=2, refill_per_sec=1 / 30, clock=clock)

    @rate_limited(send_otp_limiter, key_fn=lambda phone: phone)
    def send_otp(phone: str) -> str:
        return f"OTP sent to {phone}"

    now[0] = 500
    for t in (500, 501, 502, 532):
        now[0] = t
        try:
            print(f"t={t}:", send_otp("+91-98xxxx"))
        except TooManyRequests as e:
            print(f"t={t}:", e)

    real = SlidingLog(1000, 1.0)
    allowed = []
    def hammer() -> None:
        allowed.append(sum(real.allow("hot").allowed for _ in range(500)))
    ths = [threading.Thread(target=hammer) for _ in range(8)]
    for th in ths: th.start()
    for th in ths: th.join()
    print("8 threads × 500 requests, limit 1000/s → allowed:", sum(allowed))


if __name__ == "__main__":
    main()
```

Output:

```
times:          [8, 9, 9.5, 10.1, 10.2, 10.3, 15, 21]
fixed window    ✓ ✓ ✓ ✓ ✓ ✓ ✗(5.0) ✓
sliding log     ✓ ✓ ✓ ✗(7.9) ✗(7.8) ✗(7.7) ✗(3.0) ✓
sliding counter ✓ ✓ ✓ ✗(3.2) ✗(3.1) ✗(3.0) ✓ ✓
token bucket    ✓ ✓ ✓ ✗(1.2) ✗(1.1) ✗(1.0) ✓ ✓
leaky bucket    ✓ ✓ ✓ ✗(1.2) ✗(1.1) ✗(1.0) ✓ ✓
asha free /search  -> 200 {'X-RateLimit-Limit': '2', 'X-RateLimit-Remaining': '1'}
asha free /search  -> 200 {'X-RateLimit-Limit': '2', 'X-RateLimit-Remaining': '0'}
asha free /search  -> 429 {'X-RateLimit-Limit': '2', 'X-RateLimit-Remaining': '0', 'Retry-After': '60'}
ravi paid /search  -> 200 {'X-RateLimit-Limit': '100', 'X-RateLimit-Remaining': '99'}
ravi paid /login   -> 200 {'X-RateLimit-Limit': '1', 'X-RateLimit-Remaining': '0'}
ravi paid /login   -> 429 {'X-RateLimit-Limit': '1', 'X-RateLimit-Remaining': '0', 'Retry-After': '60'}
t=500: OTP sent to +91-98xxxx
t=501: OTP sent to +91-98xxxx
t=502: 429 Too Many Requests, retry after 28.0s
t=532: OTP sent to +91-98xxxx
8 threads × 500 requests, limit 1000/s → allowed: 1000
```

Compare the rows. The **fixed window** allows 6 requests in 2.3 seconds (3 at the end of window 0 and 3 at the
start of window 1). That is the classic boundary burst. The **sliding log** is exact: nothing more is allowed
until 18 s, when the request at 8 s leaves the window. The **sliding counter** approximates the log with only two
counters. The **token and leaky buckets** refill gradually (0.3 per second), so requests trickle back sooner.

## Design decisions
- **One interface, many algorithms**: rules choose an algorithm per endpoint or tier, and the request path doesn't care which.
- **Most-specific rule wins** (endpoint beats tier beats default). `/login` gets a strict per-user limit no matter the tier.
- **Injectable clock** makes every algorithm unit-testable without `sleep`.
- **Return metadata** (`remaining`, `retry_after`) so clients can back off politely.
- **Key = user + endpoint** so one hot endpoint doesn't block a user everywhere.

## Follow-up questions
- **Distributed** (many API servers)? Keep counters in Redis. Fixed window is `INCR` + `EXPIRE`. Sliding log is a sorted set (`ZADD`, `ZREMRANGEBYSCORE`, `ZCARD`) inside a Lua script for atomicity. Token bucket is a Lua script storing tokens and a timestamp (see Chapter 21 and the PDF).
- **Memory cleanup**: give in-process keys a TTL (e.g. evict from an LRU, [LLD 17](17-LRU-Cache.md)), or rely on Redis `EXPIRE`.
- **Fail open or closed** when Redis is down? Usually fail open for APIs and closed for login/OTP.
- **Where to enforce**: API gateway (Nginx, Envoy, Kong) for coarse limits, the application for business limits (OTP per phone).
