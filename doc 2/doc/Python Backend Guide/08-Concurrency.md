# Chapter 08 — Concurrency ⭐

## What you'll learn
- Concurrency vs parallelism, I/O-bound vs CPU-bound work
- **The GIL**: what it is, what it blocks, what it doesn't (and free-threaded Python 3.13+)
- Threads: `threading`, race conditions, locks, conditions, events, semaphores
- Thread-safe queues and the producer–consumer pattern
- Thread pools and process pools (`concurrent.futures`)
- `multiprocessing`: real parallelism, sharing data between processes
- **asyncio**: event loop, coroutines, tasks, `gather`, `TaskGroup`, timeouts, cancellation, semaphores, queues
- Mixing sync and async code safely
- Deadlocks, starvation, and how to avoid them
- Choosing the right tool

A backend serves many users at once. Concurrency is how one server handles 10,000 requests without
making each wait for the others. It's also the topic interviewers dig into most.

---

## 1. Concurrency vs parallelism

- **Concurrency**: *dealing with* many things at once. One cook switching between three pans.
- **Parallelism**: *doing* many things at the same instant. Three cooks, three pans.

Two kinds of work:

| Kind | Waiting on | Example | Python tool |
|---|---|---|---|
| **I/O-bound** | network, disk, database | calling APIs, DB queries, reading files | `asyncio` or threads |
| **CPU-bound** | the processor | image resizing, hashing, ML inference, big loops | processes (`multiprocessing`) |

Most backend work is **I/O-bound**: a typical request spends 95% of its time waiting for the database or another service.

---

## 2. The GIL ⭐

In standard CPython, the **Global Interpreter Lock** lets only **one thread execute Python bytecode at a time**,
even on a 16-core machine.

Why it exists: CPython manages memory with **reference counting** (Chapter 15). Every object has a counter that
changes constantly. The GIL makes those updates safe without a lock on every object, which keeps single-threaded
code fast and C extensions simple.

What it means in practice:
- **Threads do not speed up CPU-bound Python code.** Two threads computing primes take as long as one (or longer).
- **Threads DO help I/O-bound code.** A thread **releases the GIL while waiting** on a socket, file, `time.sleep`,
  or a database driver. Other threads run meanwhile.
- C libraries like NumPy, hashlib, zlib, and many DB drivers release the GIL during heavy work, so they can run in parallel.
- **The GIL does not make your code thread-safe.** A thread can be switched out between any two bytecodes, so `count += 1` is still a race (section 4).

**Free-threaded Python:** Python 3.13 ships an optional build without the GIL (`python3.13t`, PEP 703), and 3.14
makes it officially supported. It's still maturing and many C extensions need updates. In interviews, say:
"Standard CPython has a GIL; free-threaded builds are arriving; for CPU parallelism today we use processes."

---

## 3. Threads

```python
import threading
import time

def download(name: str, seconds: float) -> None:
    print(f"start {name}")
    time.sleep(seconds)            # simulates network wait (releases the GIL)
    print(f"done  {name}")

start = time.perf_counter()
threads = [threading.Thread(target=download, args=(f"file{i}", 1)) for i in range(3)]
for t in threads:
    t.start()
for t in threads:
    t.join()                       # wait for each to finish
print(f"total {time.perf_counter() - start:.1f}s")   # ~1.0s, not 3.0s
```

- `start()` begins running the thread; `join()` waits for it.
- `daemon=True` threads are killed when the main program exits (use for background helpers you don't need to finish).
- Threads share all memory in the process: convenient and dangerous.

### CPU-bound with threads: no speedup

```python
def count_down(n: int) -> None:
    while n:
        n -= 1

start = time.perf_counter()
count_down(50_000_000)
print("1 thread :", round(time.perf_counter() - start, 2))

start = time.perf_counter()
t1 = threading.Thread(target=count_down, args=(25_000_000,))
t2 = threading.Thread(target=count_down, args=(25_000_000,))
t1.start(); t2.start(); t1.join(); t2.join()
print("2 threads:", round(time.perf_counter() - start, 2))   # about the same (with the GIL)
```

---

## 4. Race conditions and locks

```python
import threading

balance = 0

def deposit_many(n: int) -> None:
    global balance
    for _ in range(n):
        balance += 1          # read, add, write: three steps; a thread switch in between loses updates

threads = [threading.Thread(target=deposit_many, args=(100_000,)) for _ in range(8)]
for t in threads: t.start()
for t in threads: t.join()
print(balance)   # may print less than 800000 (depends on Python version and timing)
```

`balance += 1` compiles to several bytecodes (load, add, store). If thread A loads 5, gets paused, thread B
loads 5 and stores 6, then A stores 6, one deposit vanished. That's a **race condition**.

Fix it with a **lock** (mutex): only one thread at a time may run the protected block.

```python
lock = threading.Lock()

def deposit_many(n: int) -> None:
    global balance
    for _ in range(n):
        with lock:            # acquire; released automatically, even on exceptions
            balance += 1
```

Rules:
- Protect **every** read and write of shared mutable state with the same lock.
- Keep critical sections small. Never do network I/O while holding a lock.
- `threading.RLock` (re-entrant) can be acquired again by the thread that holds it (useful when locked methods call each other).

### A thread-safe class

```python
class Counter:
    def __init__(self):
        self._value = 0
        self._lock = threading.Lock()

    def increment(self) -> None:
        with self._lock:
            self._value += 1

    @property
    def value(self) -> int:
        with self._lock:
            return self._value
```

### Other synchronization tools

```python
# Event: one thread signals, others wait
ready = threading.Event()
def worker():
    ready.wait()               # blocks until set()
    print("go!")
threading.Thread(target=worker).start()
ready.set()

# Semaphore: at most N threads inside at once (e.g. max 5 concurrent DB connections)
db_slots = threading.BoundedSemaphore(5)
def query():
    with db_slots:
        ...

# Condition: wait until some state becomes true
cond = threading.Condition()
items: list[int] = []
def consumer():
    with cond:
        cond.wait_for(lambda: len(items) > 0)
        print("got", items.pop())
def producer():
    with cond:
        items.append(1)
        cond.notify()

# Barrier: N threads wait until all arrive
barrier = threading.Barrier(3)

# Thread-local storage: each thread sees its own value (e.g. per-request DB connection)
local = threading.local()
```

---

## 5. Producer–consumer with `queue.Queue`

`queue.Queue` is thread-safe and does the locking for you. It's the cleanest way to pass work between threads.

```python
import queue
import threading
import time

jobs: queue.Queue[int | None] = queue.Queue(maxsize=10)   # bounded: producers block when full (backpressure)

def producer(n: int) -> None:
    for i in range(n):
        jobs.put(i)
    for _ in range(3):
        jobs.put(None)           # one "poison pill" per worker = stop signal

def worker(wid: int) -> None:
    while True:
        job = jobs.get()
        if job is None:
            jobs.task_done()
            break
        time.sleep(0.01)         # do the work
        print(f"worker {wid} processed job {job}")
        jobs.task_done()

workers = [threading.Thread(target=worker, args=(i,)) for i in range(3)]
for w in workers: w.start()
producer(9)
jobs.join()                      # waits until every put() has a matching task_done()
```

**Backpressure:** a bounded queue stops a fast producer from filling memory when consumers are slow. Unbounded
queues are a common cause of out-of-memory crashes.

---

## 6. `concurrent.futures`: pools made easy

Creating a thread per task is wasteful. A **pool** keeps a fixed number of workers and feeds them tasks.

```python
from concurrent.futures import ThreadPoolExecutor, as_completed
import urllib.request

URLS = ["https://example.com", "https://httpbin.org/get", "https://python.org"]

def fetch(url: str) -> tuple[str, int]:
    with urllib.request.urlopen(url, timeout=5) as resp:
        return url, len(resp.read())

with ThreadPoolExecutor(max_workers=10) as pool:
    futures = [pool.submit(fetch, u) for u in URLS]   # returns Future objects immediately
    for fut in as_completed(futures):                  # in completion order
        try:
            url, size = fut.result()                   # re-raises the worker's exception here
            print(url, size)
        except Exception as e:
            print("failed:", e)

with ThreadPoolExecutor() as pool:
    results = list(pool.map(fetch, URLS))              # in input order
```

A **Future** is a placeholder for a result that isn't ready yet. `result(timeout=...)` waits for it.

### Process pools for CPU-bound work

Same API, but each worker is a **separate process with its own GIL**, so they run truly in parallel:

```python
from concurrent.futures import ProcessPoolExecutor
import math

def is_prime(n: int) -> bool:
    if n < 2:
        return False
    for i in range(2, math.isqrt(n) + 1):
        if n % i == 0:
            return False
    return True

if __name__ == "__main__":                   # REQUIRED on macOS/Windows: children re-import this file
    nums = range(10_000_000, 10_000_200)
    with ProcessPoolExecutor() as pool:      # defaults to one worker per CPU core
        primes = [n for n, p in zip(nums, pool.map(is_prime, nums, chunksize=20)) if p]
    print(len(primes))
```

Costs of processes: arguments and results are **pickled** and sent between processes, each process uses its own
memory, and startup is slower than threads. Send big chunks of work, not tiny tasks (use `chunksize`).

---

## 7. `multiprocessing` in more depth

```python
from multiprocessing import Process, Queue, Value, Lock, cpu_count

def work(q: Queue, counter, lock) -> None:
    total = sum(i * i for i in range(1_000_000))
    with lock:
        counter.value += 1
    q.put(total)

if __name__ == "__main__":
    q: Queue = Queue()
    counter = Value("i", 0)      # shared int in shared memory
    lock = Lock()
    procs = [Process(target=work, args=(q, counter, lock)) for _ in range(cpu_count())]
    for p in procs: p.start()
    results = [q.get() for _ in procs]
    for p in procs: p.join()
    print(counter.value, "processes finished")
```

- **Start methods:** `fork` (Linux default until 3.14: fast, copies the parent; unsafe with threads), `spawn` (macOS/Windows default: fresh interpreter, safer), `forkserver`.
- Share data with `Queue`, `Pipe`, `Value`/`Array`, `multiprocessing.shared_memory`, or a `Manager` (slower, proxy objects).
- Web servers use processes too: **Gunicorn/Uvicorn workers** are separate processes, so each CPU core serves requests (Chapter 20).

---

## 8. asyncio ⭐

Threads cost memory (~8 MB stack reserved each) and OS context switches. For **10,000 open connections**,
use **asyncio**: one thread, one **event loop**, thousands of lightweight **coroutines**.

### The idea

A coroutine runs until it hits `await` on something slow (network, sleep). Instead of blocking, it **gives
control back to the event loop**, which runs another coroutine that's ready. When the network data arrives,
the loop resumes the first one. It's **cooperative multitasking**: tasks switch only at `await`.

```
event loop:  [task A runs] → A awaits DB → [task B runs] → B awaits API → [A's DB reply ready: A resumes] ...
```

### First async program

```python
import asyncio
import time

async def fetch(name: str, seconds: float) -> str:   # "async def" defines a coroutine function
    print(f"start {name}")
    await asyncio.sleep(seconds)                     # non-blocking wait
    print(f"done  {name}")
    return f"{name} result"

async def main() -> None:
    start = time.perf_counter()
    results = await asyncio.gather(                  # run concurrently, wait for all
        fetch("users", 1),
        fetch("orders", 1),
        fetch("prices", 1),
    )
    print(results, f"{time.perf_counter() - start:.1f}s")   # ~1.0s

asyncio.run(main())                                   # start the event loop
```

Key rules:
- Calling `fetch("x", 1)` does **not** run it; it creates a coroutine object. You must `await` it or schedule it as a task.
- `await` only works inside `async def`.
- **Never call blocking functions inside async code** (`time.sleep`, `requests.get`, a sync DB driver, heavy CPU loops). They freeze the **entire** event loop and every other request. Use async libraries: `httpx`/`aiohttp`, `asyncpg`, `redis.asyncio`.

### Tasks: start now, await later

```python
async def main():
    task = asyncio.create_task(fetch("report", 2))   # starts running in the background immediately
    await asyncio.sleep(0.5)
    print("doing other work while report runs")
    result = await task
```

⚠️ Keep a reference to tasks you create. The event loop only holds weak references, so an unreferenced task
can be garbage-collected mid-run.

### `TaskGroup` (3.11+): structured concurrency

`TaskGroup` waits for all child tasks, and if one fails, it **cancels the others** and raises an
`ExceptionGroup`. Prefer it over bare `gather` for new code.

```python
async def main():
    async with asyncio.TaskGroup() as tg:
        t1 = tg.create_task(fetch("users", 1))
        t2 = tg.create_task(fetch("orders", 2))
    print(t1.result(), t2.result())    # both done here
```

With `gather`, pass `return_exceptions=True` to collect errors instead of failing on the first one.

### Timeouts and cancellation

Every network call needs a timeout.

```python
async def main():
    try:
        async with asyncio.timeout(1.5):          # 3.11+; older: asyncio.wait_for(coro, 1.5)
            await fetch("slow-service", 5)
    except TimeoutError:
        print("gave up after 1.5s")
```

Cancellation raises `asyncio.CancelledError` **inside** the coroutine at its current `await`. Use `try/finally`
to clean up, and don't swallow `CancelledError`:

```python
async def worker():
    try:
        while True:
            await asyncio.sleep(1)
    except asyncio.CancelledError:
        print("cleaning up")
        raise                       # re-raise so cancellation completes

async def main():
    t = asyncio.create_task(worker())
    await asyncio.sleep(0.1)
    t.cancel()
    try:
        await t
    except asyncio.CancelledError:
        print("worker cancelled")
```

### Limiting concurrency with a semaphore

Launching 10,000 requests at once will overwhelm the target (or get you rate limited). Cap it:

```python
async def fetch_all(urls: list[str], limit: int = 20) -> list[str]:
    sem = asyncio.Semaphore(limit)

    async def one(url: str) -> str:
        async with sem:                 # at most `limit` inside at the same time
            await asyncio.sleep(0.1)    # replace with: await client.get(url)
            return url

    return await asyncio.gather(*(one(u) for u in urls))
```

### Real HTTP calls with httpx

```python
import asyncio
import httpx   # pip install httpx

async def main():
    async with httpx.AsyncClient(timeout=5.0) as client:      # reuse one client: connection pooling
        responses = await asyncio.gather(
            client.get("https://httpbin.org/delay/1"),
            client.get("https://httpbin.org/delay/1"),
        )
        print([r.status_code for r in responses])

asyncio.run(main())
```

### asyncio.Queue: async producer–consumer (worker pool)

```python
import asyncio
import random

async def worker(name: str, q: asyncio.Queue) -> None:
    while True:
        job = await q.get()
        try:
            await asyncio.sleep(random.uniform(0.05, 0.2))   # process the job
            print(f"{name} finished job {job}")
        finally:
            q.task_done()

async def main():
    q: asyncio.Queue[int] = asyncio.Queue(maxsize=100)
    workers = [asyncio.create_task(worker(f"w{i}", q)) for i in range(5)]
    for job in range(20):
        await q.put(job)          # waits if the queue is full (backpressure)
    await q.join()                # all jobs processed
    for w in workers:
        w.cancel()                # stop the workers
    await asyncio.gather(*workers, return_exceptions=True)

asyncio.run(main())
```

### asyncio synchronization

`asyncio.Lock`, `Event`, `Condition`, `Semaphore` mirror the threading versions but are awaited.
They are **not** thread-safe; they coordinate coroutines on one loop. You need a lock in async code when
a critical section contains an `await` (another task can run at that point):

```python
lock = asyncio.Lock()
cache: dict[str, str] = {}

async def get_token() -> str:
    async with lock:                         # without the lock, 100 concurrent callers would all refresh
        if "token" not in cache:
            await asyncio.sleep(0.1)         # call the auth server
            cache["token"] = "abc"
        return cache["token"]
```

### Async generators and iteration

```python
async def ticker(n: int):
    for i in range(n):
        await asyncio.sleep(0.1)
        yield i                          # async generator

async def main():
    async for tick in ticker(3):
        print(tick)
```

Used for streaming responses and WebSockets (Chapter 13).

---

## 9. Mixing sync and async

| Situation | Solution |
|---|---|
| Call blocking code (sync DB driver, file I/O, `requests`) from async code | `await asyncio.to_thread(func, *args)` runs it in a thread pool |
| Run CPU-heavy work from async code | `loop.run_in_executor(process_pool, func, *args)` |
| Call async code from sync code (scripts, tests) | `asyncio.run(coro())` (only when no loop is running) |
| Schedule async work from another thread | `asyncio.run_coroutine_threadsafe(coro, loop)` |

```python
import asyncio
import hashlib
from concurrent.futures import ProcessPoolExecutor

def blocking_read(path: str) -> str:
    with open(path, encoding="utf-8") as f:
        return f.read()

def cpu_heavy(data: bytes) -> str:
    for _ in range(200_000):
        data = hashlib.sha256(data).digest()
    return data.hex()

async def main():
    text = await asyncio.to_thread(blocking_read, __file__)
    loop = asyncio.get_running_loop()
    with ProcessPoolExecutor() as pool:
        digest = await loop.run_in_executor(pool, cpu_heavy, text.encode())
    print(digest[:16])

if __name__ == "__main__":
    asyncio.run(main())
```

Finding blocking calls: run with `PYTHONASYNCIODEBUG=1` or `asyncio.run(main(), debug=True)`; it logs callbacks that took longer than 100 ms.

---

## 10. Deadlocks and friends

A **deadlock**: thread A holds lock 1 and waits for lock 2; thread B holds lock 2 and waits for lock 1. Both wait forever.

```python
import threading
a, b = threading.Lock(), threading.Lock()

def t1():
    with a:
        with b: ...      # A then B

def t2():
    with b:
        with a: ...      # B then A  ← opposite order → possible deadlock
```

Prevention:
1. **Always acquire locks in the same global order** (e.g. sort accounts by ID before locking both in a transfer).
2. Use timeouts: `lock.acquire(timeout=1)`, and back off if it fails.
3. Hold fewer locks; prefer queues and message passing to shared state.

Related problems:
- **Livelock**: threads keep reacting to each other and make no progress (two people stepping aside in a corridor).
- **Starvation**: a task never gets a turn (e.g. a long CPU loop in asyncio starves all other coroutines).
- **Async deadlock**: awaiting a task that's waiting for you, or `await`ing `q.join()` with no workers running.

Safe money transfer between two accounts (lock ordering):

```python
class Account:
    def __init__(self, id: int, balance: int):
        self.id, self.balance = id, balance
        self.lock = threading.Lock()

def transfer(src: Account, dst: Account, amount: int) -> None:
    first, second = sorted([src, dst], key=lambda acc: acc.id)
    with first.lock, second.lock:
        if src.balance < amount:
            raise ValueError("insufficient funds")
        src.balance -= amount
        dst.balance += amount
```

---

## 11. Choosing the right tool

| Workload | Best choice | Why |
|---|---|---|
| Many network calls / connections (APIs, chat, proxies) | **asyncio** | thousands of tasks, tiny memory, one thread |
| Some blocking I/O with sync libraries | **ThreadPoolExecutor** | GIL released during I/O |
| CPU-heavy computation | **ProcessPoolExecutor** / multiprocessing | separate GILs, real parallelism |
| CPU-heavy inside an async web app | process pool via `run_in_executor`, or a job queue (Celery/RQ/Arq) | keep the event loop responsive |
| Background jobs across machines | Celery, RQ, Dramatiq, Arq, Kafka consumers | durable, retryable, scalable (Chapter 19) |
| Numeric heavy lifting | NumPy / vectorized libraries | runs in C, releases the GIL |

A production FastAPI service typically runs **several worker processes** (one per core) and each process runs
an **asyncio event loop** with thousands of concurrent requests. That's processes for CPU parallelism plus async for I/O concurrency.

---

## Common mistakes

- Using threads to speed up CPU-bound Python.
- Blocking calls inside `async def` (`time.sleep`, `requests`, sync DB drivers).
- Forgetting to `await` a coroutine ("coroutine was never awaited" warning).
- Unbounded queues or unlimited `gather` over 100,000 items.
- Swallowing `CancelledError`.
- Creating a new `httpx.AsyncClient` / DB connection per request instead of reusing a pool.
- Missing `if __name__ == "__main__":` with multiprocessing on macOS/Windows.
- Thinking the GIL makes `x += 1` thread-safe.

---

## Practice

1. Download 20 URLs three ways: sequentially, with `ThreadPoolExecutor`, and with `asyncio` + `httpx`. Compare times.
2. Compute primes below 2,000,000 with 1 process vs a `ProcessPoolExecutor` split into chunks. Compare.
3. Build an async worker pool with an `asyncio.Queue`, 5 workers, a per-job timeout of 1 s, and retries for failed jobs.
4. Write a thread-safe `BankAccount` and a `transfer` function; run 1,000 random transfers across 10 accounts in 20 threads and check the total money is unchanged.
5. Write an async rate-limited crawler: at most 10 concurrent requests, stop after 100 pages.

<details>
<summary>Solution (3)</summary>

```python
import asyncio
import random

async def process(job: int) -> str:
    await asyncio.sleep(random.uniform(0.1, 1.5))      # sometimes slower than the timeout
    if random.random() < 0.2:
        raise ConnectionError("transient failure")
    return f"job {job} ok"

async def worker(name: str, q: asyncio.Queue, results: list, max_retries: int = 2) -> None:
    while True:
        job, attempt = await q.get()
        try:
            async with asyncio.timeout(1.0):
                results.append(await process(job))
        except (TimeoutError, ConnectionError) as e:
            if attempt < max_retries:
                await q.put((job, attempt + 1))          # retry later
            else:
                results.append(f"job {job} failed: {type(e).__name__}")
        finally:
            q.task_done()

async def main():
    q: asyncio.Queue = asyncio.Queue()
    results: list[str] = []
    for j in range(15):
        q.put_nowait((j, 0))
    workers = [asyncio.create_task(worker(f"w{i}", q, results)) for i in range(5)]
    await q.join()
    for w in workers:
        w.cancel()
    await asyncio.gather(*workers, return_exceptions=True)
    print("\n".join(sorted(results)))

asyncio.run(main())
```
</details>

---

## Interview check
- What is the GIL? Why does CPython have it? Does it make code thread-safe?
- When would you use threads vs processes vs asyncio?
- Why does `count += 1` need a lock?
- What happens if you call `time.sleep(5)` inside an async request handler?
- `asyncio.gather` vs `TaskGroup`? How do you add a timeout?
- How do you limit concurrency in asyncio?
- What is a deadlock and how do you prevent it?
- How does a web server like Uvicorn/Gunicorn use multiple CPU cores?
- What is backpressure? How do bounded queues provide it?
- What is free-threaded Python?

<details>
<summary>Answers</summary>

**What is the GIL? Why does CPython have it? Does it make code thread-safe?**
The Global Interpreter Lock lets only one thread run Python bytecode at a time in a process. It exists because CPython's reference counting isn't thread-safe and a single lock was simple and fast for single-threaded code. It doesn't make *your* code thread-safe: threads can switch between bytecodes, so compound operations still race.

**When would you use threads vs processes vs asyncio?**
Threads: I/O-bound work with blocking libraries (requests, DB drivers), moderate concurrency. Processes: CPU-bound work (image processing, parsing, ML) — each has its own GIL. asyncio: high-concurrency I/O (thousands of sockets) with async libraries, all in one thread.

**Why does `count += 1` need a lock?**
`count += 1` is several bytecodes — load, add, store. Another thread can run between the load and the store, so two increments can produce +1 (a lost update). A lock makes the read-modify-write atomic.

**What happens if you call `time.sleep(5)` inside an async request handler?**
It blocks the whole event loop: every other request on that worker freezes for 5 seconds. Use `await asyncio.sleep(5)`, or move blocking calls into a thread with `await asyncio.to_thread(fn)`.

**`asyncio.gather` vs `TaskGroup`? How do you add a timeout?**
`gather` runs awaitables concurrently and returns results in order, but on failure the other tasks keep running unless you cancel them. `TaskGroup` (3.11+) gives structured concurrency: if one task fails, the rest are cancelled and errors come back as an `ExceptionGroup`. Timeouts: `async with asyncio.timeout(5):` or `asyncio.wait_for(coro, 5)`.

**How do you limit concurrency in asyncio?**
`asyncio.Semaphore(n)` around the work (`async with sem:`), a fixed pool of worker tasks reading from an `asyncio.Queue`, or a connection-pool limit in the client library.

**What is a deadlock and how do you prevent it?**
Two or more threads each hold a lock and wait for a lock another holds, so none can proceed. Prevent it by always acquiring locks in the same global order, holding locks briefly, never calling unknown code while holding a lock, and using timeouts (`lock.acquire(timeout=...)`).

**How does a web server like Uvicorn/Gunicorn use multiple CPU cores?**
They run several worker **processes** (e.g. `gunicorn -k uvicorn.workers.UvicornWorker -w 4`, or `uvicorn --workers 4`), each with its own interpreter and GIL, sharing the listening socket. Inside each process, async handles many connections concurrently.

**What is backpressure? How do bounded queues provide it?**
Backpressure means slowing producers when consumers can't keep up, instead of buffering unboundedly until memory runs out. A bounded queue (`Queue(maxsize=100)`) blocks or rejects `put()` when full, which naturally slows the producer.

**What is free-threaded Python?**
A CPython build (3.13+, `python3.13t`) with the GIL disabled, so threads can run Python code on multiple cores in parallel. It's still maturing: some C extensions aren't ready, and single-threaded code runs somewhat slower.

</details>
