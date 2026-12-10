# Chapter 15 — Python Runtime and Performance ⭐

## What you'll learn
- What happens when you run `python main.py`: source → bytecode → interpreter
- CPython vs PyPy and other implementations
- How objects live in memory: everything is an object, `PyObject`, reference counting
- The **garbage collector** for reference cycles; `weakref`
- Memory allocation (pymalloc), interning, small-int cache
- The GIL in depth, and free-threaded Python (3.13+)
- The specializing adaptive interpreter (3.11+) and the JIT (3.13+)
- **Profiling**: `cProfile`, `py-spy`, `line_profiler`, `tracemalloc`, `memray`
- Performance techniques: algorithms, built-ins, caching, `__slots__`, vectorization, C extensions, Cython, Rust
- Finding memory leaks in long-running services

Java has the JVM, Go has its runtime; Python has **CPython**. Interviewers ask about it to see whether you
understand *why* Python behaves the way it does.

---

## 1. From source to execution

```
main.py ──compile──> bytecode (code objects) ──> CPython virtual machine (a big C loop) ──> results
                            │
                            └── cached as __pycache__/main.cpython-313.pyc for imported modules
```

1. **Tokenize and parse** your source into an AST (abstract syntax tree).
2. **Compile** the AST to **bytecode**: simple instructions for a stack-based virtual machine.
3. The **interpreter loop** (`ceval.c`) executes bytecode instructions one by one.

See the bytecode yourself:

```python
import dis

def add_tax(price):
    return price * 1.18

dis.dis(add_tax)
```

Output (3.13, simplified):

```
  RESUME            0
  LOAD_FAST         0 (price)
  LOAD_CONST        1 (1.18)
  BINARY_OP         5 (*)
  RETURN_VALUE
```

This explains a lot:
- `x += 1` is several instructions (load, add, store), so threads can interleave between them (race conditions, Chapter 08).
- Local variable access (`LOAD_FAST`, an array index) is faster than globals (`LOAD_GLOBAL`, a dict lookup). Hot loops benefit from local variables.

### Implementations

| | What | Notes |
|---|---|---|
| **CPython** | the reference implementation, written in C | what everyone means by "Python" |
| **PyPy** | Python with a tracing JIT compiler | 2–10× faster on pure-Python loops; C-extension compatibility varies |
| **MicroPython** | tiny Python for microcontrollers | |
| GraalPy, Jython, IronPython | Python on the JVM / .NET | niche |

---

## 2. Everything is an object

Every value (int, function, class, module) is a C struct called `PyObject` on the heap with at least:
- a **reference count** (`ob_refcnt`),
- a pointer to its **type** (`ob_type`).

```python
import sys

x = 42
print(type(x), id(x))           # id is the memory address in CPython
print(sys.getsizeof(0))         # 28 bytes for a small int (!)
print(sys.getsizeof("a"))       # ~42 bytes for a 1-char string
print(sys.getsizeof([]))        # 56 bytes for an empty list (plus 8 bytes per element pointer)
```

That overhead is why a Python list of 10 million ints uses ~400 MB, while a NumPy array of the same ints uses
~80 MB (raw 8-byte numbers, no per-item objects).

---

## 3. Reference counting

CPython frees an object **the moment** its reference count drops to zero.

```python
import sys

a = []
print(sys.getrefcount(a))   # 2 (a + the temporary argument to getrefcount)
b = a
print(sys.getrefcount(a))   # 3
del b
print(sys.getrefcount(a))   # 2
```

Benefits: memory is released immediately and predictably (files closed by `__del__` promptly, low pauses).
Costs: every assignment touches a counter (that's why the GIL exists), and it can't free **cycles**.

---

## 4. The cyclic garbage collector

```python
class Node:
    def __init__(self):
        self.other = None

a, b = Node(), Node()
a.other, b.other = b, a     # a ↔ b
del a, b                    # refcounts are still 1 each: never reach 0
```

The **generational GC** (`gc` module) periodically finds groups of objects that only reference each other and frees them.

- Objects start in **generation 0**; survivors move to 1, then 2. Young objects die young, so gen 0 is scanned often and cheaply.
- Collections run when allocations minus deallocations exceed thresholds (`gc.get_threshold()`, e.g. `(2000, 10, 10)` in 3.13).
- Only container objects (lists, dicts, class instances) are tracked; ints and strings can't form cycles.

```python
import gc
print(gc.get_count(), gc.get_threshold())
gc.collect()            # force a full collection (returns number of unreachable objects found)
gc.disable()            # some services disable GC and call gc.collect() at quiet moments
gc.freeze()             # move all current objects to a permanent generation (before forking workers)
```

Instagram famously got ~10% more memory efficiency by disabling the cyclic GC in their Django workers,
because GC scans touched memory pages and broke **copy-on-write** sharing between forked processes.
That's why `gc.freeze()` exists.

### Weak references

A **weak reference** doesn't increase the refcount. Use it for caches and observer lists that shouldn't keep objects alive.

```python
import weakref

class Session: pass

cache: weakref.WeakValueDictionary[str, Session] = weakref.WeakValueDictionary()
s = Session()
cache["abc"] = s
print("abc" in cache)   # True
del s
print("abc" in cache)   # False: freed, entry disappeared
```

---

## 5. Memory allocation details

- **pymalloc**: CPython's allocator for small objects (≤ 512 bytes) uses **arenas** (1 MiB in 3.10+) → **pools** (16 KiB) → **blocks**. It avoids calling the OS `malloc` for every tiny object.
- Freed memory often goes back to pymalloc, not to the OS, so a process's memory (RSS) may not shrink after a big spike. That's normal, not always a leak. Restarting workers periodically (`--max-requests` in Gunicorn) is a common mitigation.
- **Small-int cache**: integers from −5 to 256 are pre-created singletons.
- **String interning**: identifier-like strings (names, keys) are stored once and compared by pointer.

```python
a, b = 256, 256
print(a is b)       # True: cached
a, b = int("257"), int("257")
print(a is b)       # False: two objects  ← why you must use == for values, never `is`
```

---

## 6. The GIL in depth

- A thread must hold the GIL to run bytecode.
- The running thread is asked to release it every **5 ms** (`sys.getswitchinterval()`) so others get a turn.
- Blocking I/O and many C functions release it explicitly (`Py_BEGIN_ALLOW_THREADS`).
- Result: I/O-bound threads scale fine; CPU-bound pure-Python threads don't.

### Free-threaded CPython (PEP 703)

- Python 3.13: experimental build `python3.13t` without the GIL. 3.14: officially supported (still optional).
- Uses **biased reference counting**, per-object locks, and **immortal objects** (`None`, small ints never change refcount) to stay safe without a global lock.
- Single-threaded code is a bit slower; C extensions must declare they're thread-safe.
- Check: `sys._is_gil_enabled()`.

Other ways around the GIL: multiprocessing, subinterpreters (`concurrent.interpreters` in 3.14, each with its own GIL), and C/Rust extensions that release it.

---

## 7. Faster CPython (3.11+)

- **Specializing adaptive interpreter** (3.11): after an instruction runs a few times, it's replaced by a specialized version (`BINARY_OP` → `BINARY_OP_ADD_INT` when both sides are always ints). 3.11 was ~25% faster than 3.10 on average.
- **Zero-cost exceptions**: `try` blocks cost nothing unless an exception is raised.
- **Cheaper frames and function calls**.
- **Experimental JIT** (3.13, `--enable-experimental-jit`): copy-and-patch compiler for hot code.

Upgrading Python is often the cheapest performance win you'll ever get.

---

## 8. Profiling: measure before optimizing

### Timing

```python
import time
start = time.perf_counter()          # monotonic, high resolution: use for durations
...
print(f"{(time.perf_counter() - start) * 1000:.2f} ms")
```

```bash
python -m timeit -s "data = list(range(1000))" "sum(data)"
python -m timeit -s "data = list(range(1000))" "total = 0" "for x in data: total += x"
```

### cProfile: which functions take time

```bash
python -m cProfile -s cumtime main.py | head -30
python -m cProfile -o out.prof main.py && pip install snakeviz && snakeviz out.prof
```

```python
import cProfile, pstats

with cProfile.Profile() as pr:
    run_report()
pstats.Stats(pr).sort_stats("cumulative").print_stats(10)
```

Columns: `ncalls`, `tottime` (time in the function itself), `cumtime` (including callees).

### py-spy: profile a running production process, no code changes

```bash
pip install py-spy
py-spy top --pid 12345                     # live "top" view of hot functions
py-spy record -o flame.svg --pid 12345     # flame graph
py-spy dump --pid 12345                    # current stack of every thread: find where it's stuck
```

A **flame graph** shows call stacks: width = time spent. Look for wide plateaus.

### line_profiler: line-by-line

```bash
pip install line_profiler
# decorate the function with @profile, then:
kernprof -l -v script.py
```

### Memory: tracemalloc and memray

```python
import tracemalloc

tracemalloc.start()
data = [str(i) * 10 for i in range(100_000)]
snapshot = tracemalloc.take_snapshot()
for stat in snapshot.statistics("lineno")[:3]:
    print(stat)          # file:line  size=...  count=...
```

```bash
pip install memray
memray run -o out.bin main.py && memray flamegraph out.bin
```

### Async-specific

`asyncio.run(main(), debug=True)` warns about coroutines that block the loop longer than 100 ms. Tracing
(OpenTelemetry, Chapter 19) shows where request time goes across services.

---

## 9. Performance techniques (in order of impact)

### 1) Better algorithms and data structures

```python
# O(n·m): list membership inside a loop
slow = [u for u in users if u.id in banned_ids_list]
# O(n): set membership
banned = set(banned_ids_list)
fast = [u for u in users if u.id in banned]
```

No micro-optimization beats going from O(n²) to O(n).

### 2) Do less I/O

In backends, time goes to the network and database, not Python: batch queries, fix N+1, add indexes, cache, use
connection pools, run independent calls concurrently (`asyncio.gather`). Profile first, and you'll usually find I/O.

### 3) Use built-ins (they run in C)

```python
total = sum(prices)                         # faster than a for-loop
names = ",".join(n for n in names_list)     # faster than += in a loop
counts = Counter(words)                     # faster than manual dict counting
biggest = heapq.nlargest(10, items, key=score)
present = any(x > 100 for x in xs)          # short-circuits
```

Comprehensions are faster than equivalent `for` + `append` loops.

### 4) Cache

`functools.lru_cache` / `cache` for pure functions, `cached_property` for expensive attributes, Redis for shared caches.

### 5) Reduce memory: `__slots__`, generators, arrays

```python
from dataclasses import dataclass

@dataclass(slots=True)
class Point:
    x: float
    y: float
```

Generators instead of lists for pipelines; the `array` module or NumPy for big numeric lists.

### 6) Vectorize with NumPy / Polars

```python
import numpy as np

prices = np.random.rand(10_000_000)
with_tax = prices * 1.18                # one C loop: ~50–100× faster than a Python loop
expensive = prices[prices > 0.9]
```

### 7) Move the hot loop out of Python

| Tool | How |
|---|---|
| **Cython** | Python-like code with C types, compiled to a C extension |
| **Numba** | `@njit` decorator JIT-compiles numeric functions |
| **Rust + PyO3 / maturin** | write the hot path in Rust (how `pydantic-core`, `orjson`, `polars`, `ruff` are built) |
| **C extensions / cffi / ctypes** | call existing C libraries |
| **mypyc** | compile type-annotated Python to C extensions (used by mypy and black) |

```python
from numba import njit

@njit
def count_primes(n: int) -> int:
    count = 0
    for i in range(2, n):
        is_p = True
        j = 2
        while j * j <= i:
            if i % j == 0:
                is_p = False
                break
            j += 1
        count += is_p
    return count
```

### 8) Parallelize CPU work

Process pools (Chapter 08), or offload to a job queue with many workers.

### 9) Faster libraries

`orjson` (JSON), `uvloop` (drop-in faster asyncio event loop: `uvicorn --loop uvloop`), `asyncpg`,
`httptools` (HTTP parsing), `msgspec` (fast validation/serialization).

---

## 10. Memory leaks in long-running services

Python has a GC, but services still leak memory when references are kept forever:

| Cause | Example |
|---|---|
| Unbounded caches | a module-level dict that grows with every user ID |
| `lru_cache` on methods | holds `self` forever |
| Global lists of listeners/callbacks | never removed |
| Unfinished asyncio tasks | tasks waiting on something that never happens |
| Large objects kept in exceptions/tracebacks | storing `sys.exc_info()` |
| C extension leaks | rare, but happen |

How to find them:
1. Watch RSS over time in metrics (Chapter 19). Steady growth under steady load = leak.
2. Compare `tracemalloc` snapshots taken minutes apart:

```python
import tracemalloc
tracemalloc.start(25)
snap1 = tracemalloc.take_snapshot()
# ... handle traffic ...
snap2 = tracemalloc.take_snapshot()
for stat in snap2.compare_to(snap1, "lineno")[:10]:
    print(stat)
```

3. `objgraph.show_growth()` shows which object types are increasing; `gc.get_referrers(obj)` shows who holds an object.
4. Fix with bounded caches (`lru_cache(maxsize=...)`, `cachetools.TTLCache`), weak references, or explicit cleanup.

---

## Common mistakes

- Optimizing without profiling.
- Using `is` to compare numbers or strings.
- Assuming memory returns to the OS immediately.
- Spawning threads for CPU work.
- Micro-optimizing Python while the real cost is 50 DB queries per request.
- Forgetting that each process has its own memory (4 workers × 500 MB cache = 2 GB).

---

## Practice

1. Use `dis` on a function with a loop and a list comprehension; compare the bytecode.
2. Profile a script that computes word frequencies for a large file with `cProfile`; then speed it up with `Counter` and measure again.
3. Measure the memory of 1 million instances of a class with and without `__slots__` using `tracemalloc`.
4. Create a reference cycle with a `__del__` method and observe when it's collected with `gc.collect()`.
5. Write a small FastAPI app with a deliberate leak (module-level list appended on every request) and find it with `tracemalloc` snapshot comparison.

<details>
<summary>Solution (3)</summary>

```python
import tracemalloc

class Plain:
    def __init__(self, x, y):
        self.x, self.y = x, y

class Slotted:
    __slots__ = ("x", "y")
    def __init__(self, x, y):
        self.x, self.y = x, y

def measure(cls) -> int:
    tracemalloc.start()
    objs = [cls(i, i) for i in range(1_000_000)]
    current, _ = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    del objs
    return current

print(f"plain:   {measure(Plain) / 1e6:.0f} MB")
print(f"slotted: {measure(Slotted) / 1e6:.0f} MB")
```
</details>

---

## Interview check
- How does CPython execute code? What is bytecode? What's in `__pycache__`?
- How does Python manage memory? Reference counting vs the cyclic GC?
- What are GC generations? Why might you call `gc.freeze()` before forking?
- What is the GIL, why does it exist, and what is free-threaded Python?
- Why does `a is b` give different results for 256 and 257?
- How would you find why a production service is slow? Why it's using more and more memory?
- How do you speed up CPU-heavy Python code?
- CPython vs PyPy?

<details>
<summary>Answers</summary>

**How does CPython execute code? What is bytecode? What's in `__pycache__`?**
CPython parses source into an AST, compiles it to bytecode (instructions for a stack-based virtual machine), and its interpreter loop executes the bytecode. `__pycache__` stores compiled `.pyc` files so imports skip recompilation when the source is unchanged.

**How does Python manage memory? Reference counting vs the cyclic GC?**
Primarily reference counting: each object counts its references and is freed immediately when the count hits zero. A cyclic garbage collector periodically finds groups of objects that only reference each other (cycles), which refcounting can't free. Small objects come from the `pymalloc` allocator's pools.

**What are GC generations? Why might you call `gc.freeze()` before forking?**
New objects start in generation 0; survivors of a collection move up to gen 1, then gen 2. Young generations are scanned often, old ones rarely (most objects die young). `gc.freeze()` before `fork()` moves existing objects into a permanent generation the GC ignores, so the GC doesn't touch them in child processes and break copy-on-write memory sharing (as with Gunicorn preload).

**What is the GIL, why does it exist, and what is free-threaded Python?**
The GIL is a lock that lets one thread execute bytecode at a time. It exists to make reference counting and C extensions simple and fast without fine-grained locks. Free-threaded Python (3.13t+) removes it, using biased and atomic reference counting and per-object locks so threads run in parallel.

**Why does `a is b` give different results for 256 and 257?**
CPython caches small integers from −5 to 256 as singletons, so every `256` is the same object. `257` is created fresh, so two separately created 257s are different objects (although constants in the same code block may be merged). That's why `is` is wrong for comparing numbers — use `==`.

**How would you find why a production service is slow? Why it's using more and more memory?**
Slow: start from metrics and traces to find the slow endpoint or dependency (often the DB or a downstream call), then profile — `py-spy top/record` on the live process, `cProfile` locally — and check queries with `EXPLAIN ANALYZE`. Growing memory: compare `tracemalloc` snapshots over time, look for unbounded caches, global lists, reference cycles with `__del__`, and leaking C extensions; `memray` for detail.

**How do you speed up CPU-heavy Python code?**
First a better algorithm or data structure, then built-ins and vectorised libraries (NumPy, pandas/polars), then caching. After that: multiprocessing for parallelism, compiled code (Cython, mypyc, Rust via PyO3, Numba), or PyPy. Always profile first.

**CPython vs PyPy?**
CPython is the reference interpreter with full C-extension compatibility. PyPy has a tracing JIT that's often several times faster for long-running pure-Python code, but has weaker compatibility and overhead with C extensions, uses more memory, and lags on new versions.

</details>
