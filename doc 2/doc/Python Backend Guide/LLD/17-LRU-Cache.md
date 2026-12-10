# LLD 17 — LRU Cache (and LFU, TTL)

*Common machine-coding question; also asked as "implement `get`/`put` in O(1)".*

## Requirements
- `get(key)` returns the value or `None`, and marks the key as most recently used.
- `put(key, value)` inserts/updates; when over capacity, evict the **least recently used** key.
- Both operations **O(1)**.
- Extensions interviewers ask next: thread safety, TTL expiry, eviction callback, hit/miss stats, **LFU** variant.

## Entities
| Entity | Responsibility |
|---|---|
| `Node` | key, value, prev, next (doubly linked list) |
| `LRUCache` | dict key → node + DLL ordered by recency; sentinel head/tail |
| `TTLLRUCache` | adds expiry per entry; lazy expiration on access |
| `LFUCache` | evicts least frequently used; ties → least recent |
| `ThreadSafe` wrapper | lock around operations |

Why a dict *plus* a doubly linked list: the dict finds a node in O(1); the list lets us move a node to the front and
pop the tail in O(1). Neither alone does both.

## Code

```python
from __future__ import annotations

import threading
import time
from collections import OrderedDict, defaultdict
from dataclasses import dataclass
from typing import Callable, Generic, Hashable, TypeVar

K = TypeVar("K", bound=Hashable)
V = TypeVar("V")


class Node(Generic[K, V]):
    __slots__ = ("key", "value", "prev", "next", "expires")

    def __init__(self, key: K | None = None, value: V | None = None):
        self.key, self.value = key, value
        self.prev: Node | None = None
        self.next: Node | None = None
        self.expires: float = float("inf")


@dataclass
class Stats:
    hits: int = 0
    misses: int = 0
    evictions: int = 0

    @property
    def hit_rate(self) -> float:
        total = self.hits + self.misses
        return self.hits / total if total else 0.0


class LRUCache(Generic[K, V]):
    """Hand-written version: what interviewers want to see."""

    def __init__(self, capacity: int, on_evict: Callable[[K, V], None] | None = None):
        if capacity <= 0:
            raise ValueError("capacity must be positive")
        self.capacity = capacity
        self.on_evict = on_evict
        self.map: dict[K, Node[K, V]] = {}
        self.head, self.tail = Node(), Node()          # sentinels: no None checks at the ends
        self.head.next, self.tail.prev = self.tail, self.head
        self.stats = Stats()

    # --- linked-list helpers (all O(1)) ---
    def _unlink(self, n: Node) -> None:
        n.prev.next, n.next.prev = n.next, n.prev

    def _push_front(self, n: Node) -> None:
        n.prev, n.next = self.head, self.head.next
        self.head.next.prev = n
        self.head.next = n

    def _evict(self) -> None:
        lru = self.tail.prev
        self._unlink(lru)
        del self.map[lru.key]
        self.stats.evictions += 1
        if self.on_evict:
            self.on_evict(lru.key, lru.value)

    # --- public API ---
    def get(self, key: K) -> V | None:
        n = self.map.get(key)
        if n is None:
            self.stats.misses += 1
            return None
        self._unlink(n)
        self._push_front(n)
        self.stats.hits += 1
        return n.value

    def put(self, key: K, value: V) -> None:
        n = self.map.get(key)
        if n:
            n.value = value
            self._unlink(n)
            self._push_front(n)
            return
        if len(self.map) >= self.capacity:
            self._evict()
        n = Node(key, value)
        self.map[key] = n
        self._push_front(n)

    def delete(self, key: K) -> bool:
        n = self.map.pop(key, None)
        if n:
            self._unlink(n)
        return n is not None

    def keys(self) -> list[K]:
        out, n = [], self.head.next
        while n is not self.tail:
            out.append(n.key)
            n = n.next
        return out                                       # most recent first

    def __len__(self) -> int:
        return len(self.map)


class TTLLRUCache(LRUCache[K, V]):
    def __init__(self, capacity: int, ttl: float, clock: Callable[[], float] = time.monotonic):
        super().__init__(capacity)
        self.ttl, self.clock = ttl, clock

    def get(self, key):
        n = self.map.get(key)
        if n and n.expires <= self.clock():               # lazy expiration
            self.delete(key)
        return super().get(key)

    def put(self, key, value, ttl: float | None = None):
        super().put(key, value)
        self.map[key].expires = self.clock() + (ttl if ttl is not None else self.ttl)


class OrderedDictLRU(Generic[K, V]):
    """The 10-line Pythonic version — mention it, but expect to write the one above."""

    def __init__(self, capacity: int):
        self.capacity, self.data = capacity, OrderedDict()

    def get(self, key):
        if key not in self.data:
            return None
        self.data.move_to_end(key)
        return self.data[key]

    def put(self, key, value):
        self.data[key] = value
        self.data.move_to_end(key)
        if len(self.data) > self.capacity:
            self.data.popitem(last=False)


class LFUCache(Generic[K, V]):
    """O(1) LFU: freq -> OrderedDict of keys (insertion order = recency within a frequency)."""

    def __init__(self, capacity: int):
        self.capacity = capacity
        self.vals: dict[K, V] = {}
        self.freq: dict[K, int] = {}
        self.buckets: dict[int, OrderedDict[K, None]] = defaultdict(OrderedDict)
        self.min_freq = 0

    def _touch(self, key: K) -> None:
        f = self.freq[key]
        del self.buckets[f][key]
        if not self.buckets[f]:
            del self.buckets[f]
            if self.min_freq == f:
                self.min_freq = f + 1
        self.freq[key] = f + 1
        self.buckets[f + 1][key] = None

    def get(self, key):
        if key not in self.vals:
            return None
        self._touch(key)
        return self.vals[key]

    def put(self, key, value):
        if self.capacity <= 0:
            return
        if key in self.vals:
            self.vals[key] = value
            self._touch(key)
            return
        if len(self.vals) >= self.capacity:
            victim, _ = self.buckets[self.min_freq].popitem(last=False)
            if not self.buckets[self.min_freq]:
                del self.buckets[self.min_freq]
            del self.vals[victim], self.freq[victim]
        self.vals[key], self.freq[key] = value, 1
        self.buckets[1][key] = None
        self.min_freq = 1


class ThreadSafe:
    """Wraps any cache with get/put in a lock (DLL pointer updates are not atomic)."""

    def __init__(self, cache):
        self._c, self._lock = cache, threading.Lock()

    def get(self, key):
        with self._lock:
            return self._c.get(key)

    def put(self, key, value):
        with self._lock:
            self._c.put(key, value)


def main() -> None:
    evicted = []
    c: LRUCache[str, int] = LRUCache(3, on_evict=lambda k, v: evicted.append(k))
    for k, v in [("a", 1), ("b", 2), ("c", 3)]:
        c.put(k, v)
    c.get("a")                     # a becomes most recent
    c.put("d", 4)                  # evicts b (least recent)
    print("order (MRU first):", c.keys(), "| evicted:", evicted)
    print("get b:", c.get("b"), "| get c:", c.get("c"))
    c.put("a", 10)
    print("after updating a:", c.keys(), "a =", c.get("a"))
    print(f"stats: hits={c.stats.hits} misses={c.stats.misses} evictions={c.stats.evictions} "
          f"hit_rate={c.stats.hit_rate:.0%}")

    now = [0.0]
    t = TTLLRUCache(10, ttl=5, clock=lambda: now[0])
    t.put("session", "abc")
    t.put("otp", "9911", ttl=1)
    now[0] = 2
    print("t=2 otp:", t.get("otp"), "| session:", t.get("session"))
    now[0] = 6
    print("t=6 session:", t.get("session"))

    lfu = LFUCache(2)
    lfu.put("x", 1); lfu.put("y", 2)
    lfu.get("x"); lfu.get("x")     # x freq 3, y freq 1
    lfu.put("z", 3)                # evicts y
    print("LFU after z:", sorted(lfu.vals), "| y:", lfu.get("y"))

    od = OrderedDictLRU(2)
    od.put(1, "one"); od.put(2, "two"); od.get(1); od.put(3, "three")
    print("OrderedDict LRU keys:", list(od.data))

    safe = ThreadSafe(LRUCache(100))
    def worker(base: int) -> None:
        for i in range(1000):
            safe.put((base + i) % 150, i)
            safe.get(i % 150)
    ths = [threading.Thread(target=worker, args=(b,)) for b in range(8)]
    for th in ths: th.start()
    for th in ths: th.join()
    inner = safe._c
    print("thread-safe cache size:", len(inner), "| list length matches map:", len(inner.keys()) == len(inner))


if __name__ == "__main__":
    main()
```

Output:

```
order (MRU first): ['d', 'a', 'c'] | evicted: ['b']
get b: None | get c: 3
after updating a: ['a', 'c', 'd'] a = 10
stats: hits=3 misses=1 evictions=1 hit_rate=75%
t=2 otp: None | session: abc
t=6 session: None
LFU after z: ['x', 'z'] | y: None
OrderedDict LRU keys: [1, 3]
thread-safe cache size: 100 | list length matches map: True
```

Counting the stats: `get("a")` (hit), `get("b")` (miss), `get("c")` (hit), and the `get("a")` inside the
"after updating" print (hit) → 3 hits, 1 miss. `put("a", 10)` is an update, not a lookup, so it isn't counted.

## Design decisions
- **Sentinel head/tail nodes** remove every `if node is None` edge case.
- **Store the key in the node** so eviction from the tail can delete from the dict.
- **TTL via lazy expiration**: expired items are removed when touched; add a periodic sweep if memory matters (Redis does both).
- **LFU in O(1)** with frequency buckets and a `min_freq` pointer.
- **Thread safety by a single lock**: simple and correct; for high concurrency, shard into N caches by `hash(key) % N`.

## Follow-up questions
- **Distributed cache**? Consistent hashing across nodes (Chapter 21), replication, and cache-aside pattern.
- **Size by bytes, not count**? Track a running byte total; evict until under the limit.
- **`functools.lru_cache`**: same idea for function results; `cache_info()` gives stats.
- **Cache stampede** on a hot key expiring? Single-flight lock per key or early probabilistic refresh.
