# Chapter 02 — Collections: Lists, Tuples, Dicts, Sets and More

## What you'll learn
- `list`, `tuple`, `dict`, `set`: when to use each and how fast they are
- Slicing, sorting with keys, unpacking
- The `collections` module: `Counter`, `defaultdict`, `deque`, `OrderedDict`, `namedtuple`
- Priority queues with `heapq`, sorted lookups with `bisect`
- Building an LRU cache
- Big-O in plain words, and which collection to choose

---

## 1. Lists: ordered, changeable sequences

```python
cart = ["apple", "mango"]
cart.append("kiwi")            # add to end          O(1)
cart.insert(0, "banana")       # insert at position  O(n): shifts everything
cart.extend(["fig", "plum"])   # add many
print(cart, len(cart))

print(cart[0], cart[-1])       # first, last
cart.remove("fig")             # remove first matching value  O(n)
last = cart.pop()              # remove + return last         O(1)
first = cart.pop(0)            # remove + return first        O(n): use deque for queues
print(last, first, cart)
print("mango" in cart)         # membership test               O(n)
```

Output:

```
['banana', 'apple', 'mango', 'kiwi', 'fig', 'plum'] 6
banana plum
plum banana ['apple', 'mango', 'kiwi']
True
```

### Slicing: `list[start:stop:step]`

```python
nums = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9]
print(nums[2:5])     # [2, 3, 4]      stop is excluded
print(nums[:3])      # [0, 1, 2]      from the start
print(nums[-3:])     # [7, 8, 9]      last three
print(nums[::2])     # [0, 2, 4, 6, 8]
print(nums[::-1])    # reversed copy
page2 = nums[3:6]    # slices are COPIES (pagination of in-memory lists)
```

### Sorting

```python
orders = [
    {"id": 1, "total": 250, "user": "ravi"},
    {"id": 2, "total": 900, "user": "asha"},
    {"id": 3, "total": 250, "user": "asha"},
]

by_total = sorted(orders, key=lambda o: o["total"], reverse=True)     # new list
print([o["id"] for o in by_total])                                    # [2, 1, 3]

# sort by several keys: user ascending, then total descending
orders.sort(key=lambda o: (o["user"], -o["total"]))                   # in place
print([o["id"] for o in orders])                                      # [2, 3, 1]
```

Python's sort (Timsort) is **stable**: items with equal keys keep their original order. That's useful for multi-step sorting.

### Unpacking

```python
first, *middle, last = [1, 2, 3, 4, 5]
print(first, middle, last)    # 1 [2, 3, 4] 5

point = (3, 4)
x, y = point
```

---

## 2. Tuples: fixed, unchangeable sequences

```python
location = (12.97, 77.59)      # latitude, longitude
print(location[0])
# location[0] = 1  → TypeError: tuples are immutable

single = ("only",)             # a one-item tuple needs the comma
```

Use a tuple for a fixed group of related values (a database row, coordinates, a function returning several values).
Because they're immutable and **hashable**, tuples can be dict keys and set members: `{(0, 0): "origin"}`.

### Named tuples: tuples with field names

```python
from typing import NamedTuple

class Point(NamedTuple):
    x: float
    y: float

p = Point(3, 4)
print(p.x, p.y, p)          # 3 4 Point(x=3, y=4)
```

(For richer records you'll use `dataclass`es — Chapter 04.)

---

## 3. Dictionaries: key → value lookups ⭐

A `dict` is a **hash table**: finding a value by key is **O(1)** on average, no matter how many entries.

```python
stock = {"apple": 10, "mango": 0}
stock["kiwi"] = 7                       # add / update
print(stock["apple"])                   # 10
print(stock.get("grape"))               # None (no KeyError)
print(stock.get("grape", 0))            # 0   (default)
print("mango" in stock)                 # True (checks keys) O(1)
del stock["mango"]

for fruit, qty in stock.items():        # dicts keep insertion order (Python 3.7+)
    print(fruit, qty)

stock.setdefault("plum", 0)             # insert only if missing
stock.update({"apple": 12, "fig": 3})   # merge
merged = stock | {"lime": 5}            # new merged dict (3.9+)
print(merged)
print(list(stock.keys()), list(stock.values()))
```

Keys must be **hashable** (immutable): `str`, `int`, `tuple`… not `list` or `dict`.

### Grouping and counting

```python
from collections import Counter, defaultdict

words = "the cat and the hat and the bat".split()

counts = Counter(words)
print(counts.most_common(2))        # [('the', 3), ('and', 2)]

by_letter = defaultdict(list)       # missing keys start as []
for w in words:
    by_letter[w[0]].append(w)
print(dict(by_letter))
```

Output:

```
[('the', 3), ('and', 2)]
{'t': ['the', 'the', 'the'], 'c': ['cat'], 'a': ['and', 'and'], 'h': ['hat'], 'b': ['bat']}
```

---

## 4. Sets: unique items, fast membership

```python
seen = set()
for user_id in [5, 3, 5, 9, 3]:
    seen.add(user_id)
print(seen, 9 in seen)             # {9, 3, 5} True   O(1) membership

a = {"read", "write"}
b = {"write", "delete"}
print(a | b)    # union          {'read', 'write', 'delete'}  (order may vary)
print(a & b)    # intersection   {'write'}
print(a - b)    # difference     {'read'}
print(a ^ b)    # in one but not both: {'read', 'delete'}

unique_in_order = list(dict.fromkeys([3, 1, 3, 2, 1]))   # dedupe keeping order → [3, 1, 2]
print(unique_in_order)
```

Sets are unordered. `frozenset` is an immutable set (usable as a dict key).

---

## 5. `deque`: fast queues and stacks

Lists are slow at removing from the front (`pop(0)` shifts every element). `collections.deque` is O(1) at both ends.

```python
from collections import deque

queue = deque()
queue.append("job1")         # enqueue at right
queue.append("job2")
print(queue.popleft())       # dequeue from left → job1

recent = deque(maxlen=3)     # keeps only the last 3 items (sliding window)
for event in ["a", "b", "c", "d"]:
    recent.append(event)
print(list(recent))          # ['b', 'c', 'd']

stack = []                   # a plain list is a fine stack
stack.append(1); stack.append(2)
print(stack.pop())           # 2
```

Real-world uses: BFS queues, "last N requests" windows for rate limiting, undo history.

---

## 6. `heapq`: priority queues ⭐

A **heap** always gives you the smallest item in O(log n). Used for job schedulers, "top K" problems,
Dijkstra's algorithm, and timers.

```python
import heapq
import itertools

class TaskQueue:
    def __init__(self) -> None:
        self._heap: list[tuple[int, int, str]] = []
        self._counter = itertools.count()     # tie-breaker keeps FIFO order for equal priorities

    def push(self, task: str, priority: int) -> None:
        heapq.heappush(self._heap, (priority, next(self._counter), task))

    def pop(self) -> str:
        priority, _, task = heapq.heappop(self._heap)
        return task

    def __len__(self) -> int:
        return len(self._heap)

q = TaskQueue()
q.push("send newsletter", priority=5)
q.push("charge card", priority=1)      # lower number = more urgent
q.push("resize image", priority=3)
q.push("refund", priority=1)
while q:
    print(q.pop())

scores = [50, 90, 70, 100, 30]
print(heapq.nlargest(2, scores), heapq.nsmallest(2, scores))
```

Output:

```
charge card
refund
resize image
send newsletter
[100, 90] [30, 50]
```

`heapq` is a min-heap. For a max-heap, push negative priorities.

---

## 7. `bisect`: searching sorted lists

```python
import bisect

thresholds = [100, 500, 1000]          # sorted
discounts = ["0%", "5%", "10%", "15%"]

def discount_for(total: float) -> str:
    return discounts[bisect.bisect_right(thresholds, total)]   # binary search O(log n)

print(discount_for(50), discount_for(500), discount_for(5000))   # 0% 10% 15%

sorted_ids = [3, 8, 15]
bisect.insort(sorted_ids, 10)          # insert keeping order
print(sorted_ids)                      # [3, 8, 10, 15]
```

---

## 8. Building an LRU cache ⭐ (classic interview question)

An **LRU (least recently used) cache** holds a fixed number of items. When full, it evicts the item that hasn't
been used for the longest time. Both `get` and `put` must be O(1).

```python
from collections import OrderedDict

class LRUCache:
    def __init__(self, capacity: int) -> None:
        self.capacity = capacity
        self.data: OrderedDict[str, object] = OrderedDict()

    def get(self, key: str) -> object | None:
        if key not in self.data:
            return None
        self.data.move_to_end(key)         # mark as most recently used
        return self.data[key]

    def put(self, key: str, value: object) -> None:
        if key in self.data:
            self.data.move_to_end(key)
        self.data[key] = value
        if len(self.data) > self.capacity:
            self.data.popitem(last=False)  # remove the least recently used (front)

cache = LRUCache(2)
cache.put("a", 1)
cache.put("b", 2)
cache.get("a")         # a is now most recent
cache.put("c", 3)      # evicts b
print(cache.get("b"), cache.get("a"), cache.get("c"))   # None 1 3
```

`OrderedDict` is a hash map plus a doubly linked list, which is exactly the structure an LRU cache needs.

For caching **function results**, Python has it built in:

```python
from functools import lru_cache

@lru_cache(maxsize=1024)
def exchange_rate(currency: str) -> float:
    print("fetching", currency)        # imagine a slow API call
    return {"USD": 83.2, "EUR": 90.1}[currency]

exchange_rate("USD"); exchange_rate("USD")    # "fetching" printed once
print(exchange_rate.cache_info())
```

(`@lru_cache` is a *decorator*, explained in Chapter 06. It has no expiry; Chapter 21 builds an LRU with TTL.)

---

## 9. Big-O in plain words

Big-O describes how the work grows as the data grows.

| Big-O | Name | Example | 1,000 items → 1,000,000 items |
|---|---|---|---|
| O(1) | constant | dict lookup, list append | same speed |
| O(log n) | logarithmic | `bisect`, heap push/pop | barely slower |
| O(n) | linear | `x in list`, loop over items | 1000× slower |
| O(n log n) | — | `sorted()` | a bit more than 1000× |
| O(n²) | quadratic | nested loop comparing all pairs | 1,000,000× slower 💥 |

The most common real-world speedup: replace `if x in some_list` inside a loop with a `set` or `dict`.

```python
# O(n*m): slow for large inputs
banned = ["u3", "u9"]                       # imagine 100,000 items
active = [u for u in ["u1", "u3", "u5"] if u not in banned]

# O(n+m): convert once to a set
banned_set = set(banned)
active = [u for u in ["u1", "u3", "u5"] if u not in banned_set]
print(active)
```

---

## 10. Which collection should I use?

| Need | Use |
|---|---|
| Ordered items, append, index | `list` |
| Fixed record, dict key, return several values | `tuple` / `NamedTuple` |
| Lookup by key | `dict` |
| Uniqueness, fast "have I seen it?" | `set` |
| Counting | `Counter` |
| Grouping | `defaultdict(list)` |
| FIFO queue, sliding window | `deque` |
| "Next most urgent" / top-K | `heapq` |
| Sorted list with fast search | `bisect` (or the `sortedcontainers` package) |
| Queue shared between threads | `queue.Queue` (Chapter 08) |

⚠️ Thread safety: single operations like `list.append` or `dict[key] = v` are atomic in CPython, but
"check then act" sequences (`if key not in d: d[key] = ...`) are not. Use a lock (Chapter 08).

---

## Common mistakes

| Mistake | Fix |
|---|---|
| `list.pop(0)` in a loop (slow queue) | `deque.popleft()` |
| `x in big_list` inside a loop | convert to a `set` once |
| Modifying a list/dict while looping over it | loop over a copy (`for k in list(d):`) or build a new one |
| `[[0] * 3] * 3` (shared inner lists) | `[[0] * 3 for _ in range(3)]` |
| `d[key]` when the key may be missing | `d.get(key)` / `defaultdict` / `in` check |
| Using a list as a dict key | use a tuple |

---

## Practice

1. Given a list of log lines like `"GET /users 200"`, count requests per status code with `Counter`.
2. Group a list of `{"user": ..., "amount": ...}` payments by user and sum the amounts.
3. Return the 3 most frequent words in a text, ignoring case.
4. Implement `merge_intervals([(1,3),(2,6),(8,10)])` → `[(1,6),(8,10)]` (classic interview question).
5. Implement a `RecentRequests` class with `hit(timestamp)` and `count_last_minute(now)` using a `deque`.

<details><summary>Solutions</summary>

```python
from collections import Counter, defaultdict, deque

logs = ["GET /users 200", "POST /orders 201", "GET /users 500", "GET /x 200"]
print(Counter(line.split()[-1] for line in logs))     # Counter({'200': 2, '201': 1, '500': 1})

payments = [{"user": "a", "amount": 10}, {"user": "b", "amount": 5}, {"user": "a", "amount": 7}]
totals = defaultdict(int)
for p in payments:
    totals[p["user"]] += p["amount"]
print(dict(totals))                                    # {'a': 17, 'b': 5}

text = "Go go Python python python rust"
print(Counter(text.lower().split()).most_common(3))    # [('python', 3), ('go', 2), ('rust', 1)]

def merge_intervals(intervals: list[tuple[int, int]]) -> list[tuple[int, int]]:
    merged: list[tuple[int, int]] = []
    for start, end in sorted(intervals):
        if merged and start <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))
        else:
            merged.append((start, end))
    return merged

print(merge_intervals([(1, 3), (2, 6), (8, 10)]))      # [(1, 6), (8, 10)]

class RecentRequests:
    def __init__(self) -> None:
        self.hits: deque[float] = deque()

    def hit(self, ts: float) -> None:
        self.hits.append(ts)

    def count_last_minute(self, now: float) -> int:
        while self.hits and self.hits[0] <= now - 60:
            self.hits.popleft()
        return len(self.hits)

r = RecentRequests()
for t in [1, 30, 61, 90]:
    r.hit(t)
print(r.count_last_minute(100))                         # 2 (61 and 90)
```
</details>

---

## Interview check
- List vs tuple vs set vs dict: when do you use each?
- How does a dict achieve O(1) lookups? What makes an object usable as a key?
- Why is `list.pop(0)` slow and what do you use instead?
- How would you implement an LRU cache with O(1) operations?
- What is a heap and where is it used in backends?
- Is a Python list thread-safe?

<details>
<summary>Answers</summary>

**List vs tuple vs set vs dict: when do you use each?**
List: ordered, mutable sequence (most common). Tuple: fixed record / immutable sequence, hashable, can be a dict key. Set: unique items, fast membership, set algebra. Dict: key → value lookup, insertion-ordered.

**How does a dict achieve O(1) lookups? What makes an object usable as a key?**
A dict is a hash table: `hash(key)` picks a slot, then `==` confirms the match, so lookups are O(1) on average. A key must be hashable — `__hash__` must stay constant for its lifetime and equal objects must have equal hashes — which in practice means immutable (str, int, tuple of immutables, frozen dataclass).

**Why is `list.pop(0)` slow and what do you use instead?**
A list is a contiguous array; removing index 0 shifts every other element → O(n). Use `collections.deque`, whose `popleft()` / `appendleft()` are O(1).

**How would you implement an LRU cache with O(1) operations?**
A dict for key → node plus a doubly linked list ordered by recency: get moves the node to the front, put inserts at the front and evicts from the tail — all O(1). In Python, `OrderedDict` with `move_to_end` / `popitem(last=False)` gives the same. Full version: [LLD 17](LLD/17-LRU-Cache.md).

**What is a heap and where is it used in backends?**
A binary tree stored in a list where the smallest item is always at index 0; push/pop are O(log n) (`heapq`). Backend uses: priority queues, schedulers and timers (next job to run), top-K queries, merging sorted streams, Dijkstra.

**Is a Python list thread-safe?**
Single operations like `append` or `pop` are atomic in CPython because of the GIL, but compound operations (`if x not in lst: lst.append(x)`, read-modify-write) are not. Use a `Lock`, or `queue.Queue` for producer/consumer. Don't rely on GIL atomicity — the free-threaded build changes the details.

</details>
