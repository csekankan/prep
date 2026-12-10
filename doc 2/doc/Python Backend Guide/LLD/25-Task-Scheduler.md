# LLD 25 — Task / Job Scheduler

*Matches HLD guide: `Part 3/18. Job Scheduling System.pdf` (the PDF covers the distributed version; this file is the in-process LLD).*

## Requirements
- Schedule a task to run **once at a time**, **after a delay**, or **repeatedly** (fixed interval, or a simple cron-like spec "every day at HH:MM").
- A **pool of worker threads** executes due tasks; long tasks don't delay others.
- **Priorities**: when several tasks are due, higher priority goes first.
- **Retries** with exponential backoff on failure, up to N attempts; then mark FAILED.
- **Cancel** a scheduled task; **pause/resume** recurring ones.
- **Timeouts**: report tasks that run too long.
- Query status and execution history.

## Entities
| Entity | Responsibility |
|---|---|
| `Schedule` (Protocol) | `next_run(after) -> datetime / None`: `Once`, `Every`, `DailyAt` |
| `Task` | id, name, fn, schedule, priority, retries, status, history |
| `TaskStatus` | SCHEDULED, RUNNING, SUCCEEDED, FAILED, CANCELLED, PAUSED |
| `Scheduler` | min-heap of (run_at, −priority, seq, task), dispatcher thread, worker pool |

Patterns: **Strategy** (schedule types), **Command** (task wraps a callable), **Producer/consumer** (dispatcher →
worker pool), **Observer** hooks for completion.

## Code

```python
from __future__ import annotations

import heapq
import itertools
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Callable, Protocol


class TaskStatus(Enum):
    SCHEDULED = "scheduled"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    CANCELLED = "cancelled"
    PAUSED = "paused"


class Schedule(Protocol):
    def next_run(self, after: float) -> float | None: ...


@dataclass(frozen=True)
class Once:
    at: float
    def next_run(self, after):
        return self.at if after < self.at else None


@dataclass(frozen=True)
class Every:
    seconds: float
    start: float
    def next_run(self, after):
        if after < self.start:
            return self.start
        n = int((after - self.start) // self.seconds) + 1
        return self.start + n * self.seconds         # fixed rate: no drift from slow runs


@dataclass(frozen=True)
class DailyAt:
    """Cron-like 'every day at HH:MM'; time is seconds since midnight on day 0 for the demo."""
    hour: int
    minute: int
    def next_run(self, after):
        day = 86_400
        offset = self.hour * 3600 + self.minute * 60
        base = (after // day) * day + offset
        return base if base > after else base + day


@dataclass
class Task:
    id: int
    name: str
    fn: Callable[[], Any]
    schedule: Schedule
    priority: int = 0
    max_attempts: int = 1
    backoff: float = 1.0
    timeout: float | None = None
    status: TaskStatus = TaskStatus.SCHEDULED
    attempt: int = 0
    next_at: float | None = None
    history: list[str] = field(default_factory=list)
    version: int = 0                                  # bumps on reschedule/cancel; stale heap entries are skipped


class Scheduler:
    def __init__(self, workers: int = 4, clock: Callable[[], float] = time.monotonic,
                 on_done: Callable[[Task, str], None] | None = None):
        self.clock = clock
        self.pool = ThreadPoolExecutor(max_workers=workers, thread_name_prefix="worker")
        self.heap: list[tuple[float, int, int, int, Task]] = []
        self.tasks: dict[int, Task] = {}
        self.on_done = on_done
        self._ids, self._seq = itertools.count(1), itertools.count()
        self._cv = threading.Condition()
        self._stop = False
        self._running: dict[int, float] = {}
        self.dispatched: list[str] = []
        self.dispatcher = threading.Thread(target=self._loop, daemon=True, name="dispatcher")
        self.dispatcher.start()

    # ---- public API ----
    def schedule(self, name: str, fn: Callable[[], Any], schedule: Schedule, *, priority: int = 0,
                 max_attempts: int = 1, backoff: float = 1.0, timeout: float | None = None) -> Task:
        t = Task(next(self._ids), name, fn, schedule, priority, max_attempts, backoff, timeout)
        with self._cv:
            self.tasks[t.id] = t
            first = schedule.next_run(self.clock() - 1e-9)
            self._push(t, first)
        return t

    def cancel(self, task_id: int) -> bool:
        with self._cv:
            t = self.tasks[task_id]
            if t.status in (TaskStatus.SUCCEEDED, TaskStatus.FAILED, TaskStatus.CANCELLED):
                return False
            t.status = TaskStatus.CANCELLED
            t.version += 1
            t.next_at = None
            return True

    def pause(self, task_id: int) -> None:
        with self._cv:
            t = self.tasks[task_id]
            t.status, t.version = TaskStatus.PAUSED, t.version + 1

    def resume(self, task_id: int) -> None:
        with self._cv:
            t = self.tasks[task_id]
            if t.status is TaskStatus.PAUSED:
                t.status = TaskStatus.SCHEDULED
                self._push(t, t.schedule.next_run(self.clock()))

    def shutdown(self) -> None:
        with self._cv:
            self._stop = True
            self._cv.notify_all()
        self.dispatcher.join()
        self.pool.shutdown(wait=True)

    def overdue(self) -> list[str]:
        now = self.clock()
        return [self.tasks[i].name for i, started in list(self._running.items())
                if self.tasks[i].timeout and now - started > self.tasks[i].timeout]

    # ---- internals ----
    def _push(self, t: Task, at: float | None) -> None:
        t.next_at = at
        if at is None:
            return
        t.version += 1
        heapq.heappush(self.heap, (at, -t.priority, next(self._seq), t.version, t))
        self._cv.notify()

    def _loop(self) -> None:
        with self._cv:
            while not self._stop:
                now = self.clock()
                while self.heap and self.heap[0][4].version != self.heap[0][3]:
                    heapq.heappop(self.heap)                  # stale (cancelled / rescheduled)
                if not self.heap:
                    self._cv.wait()
                    continue
                at, _, _, _, t = self.heap[0]
                if at > now:
                    self._cv.wait(timeout=min(at - now, 0.05))
                    continue
                heapq.heappop(self.heap)
                if t.status is not TaskStatus.SCHEDULED:
                    continue
                t.status = TaskStatus.RUNNING
                t.attempt += 1
                self._running[t.id] = now
                self.dispatched.append(t.name)
                self.pool.submit(self._run, t, t.version)

    def _run(self, t: Task, version: int) -> None:
        try:
            t.fn()
            outcome, err = "ok", None
        except Exception as e:
            outcome, err = "error", e
        with self._cv:
            self._running.pop(t.id, None)
            now = self.clock()
            if t.status is TaskStatus.CANCELLED:
                t.history.append(f"attempt {t.attempt}: {outcome} (cancelled meanwhile)")
                return
            if outcome == "ok":
                t.history.append(f"attempt {t.attempt}: ok")
                t.attempt = 0
                nxt = t.schedule.next_run(now)
                if nxt is None:
                    t.status = TaskStatus.SUCCEEDED
                else:
                    t.status = TaskStatus.SCHEDULED
                    self._push(t, nxt)
            else:
                t.history.append(f"attempt {t.attempt}: {err}")
                if t.attempt < t.max_attempts:
                    delay = t.backoff * 2 ** (t.attempt - 1)
                    t.status = TaskStatus.SCHEDULED
                    self._push(t, now + delay)
                else:
                    t.status = TaskStatus.FAILED
            final = t.status.value
        if self.on_done:
            self.on_done(t, final)


def main() -> None:
    start = time.monotonic()
    rel = lambda: round(time.monotonic() - start, 1)
    order: list[str] = []
    lock = threading.Lock()

    def note(label: str) -> Callable[[], None]:
        def fn() -> None:
            with lock:
                order.append(label)
        return fn

    s = Scheduler(workers=2)
    t0 = time.monotonic()
    s.schedule("low", note("low"), Once(t0 + 0.2), priority=1)
    s.schedule("high", note("high"), Once(t0 + 0.2), priority=9)
    s.schedule("first", note("first"), Once(t0 + 0.1))

    ticks: list[float] = []
    heartbeat = s.schedule("heartbeat", lambda: ticks.append(rel()), Every(0.25, t0 + 0.25))

    attempts = {"n": 0}
    def flaky() -> None:
        attempts["n"] += 1
        if attempts["n"] < 3:
            raise ConnectionError(f"timeout #{attempts['n']}")
    retry = s.schedule("flaky-sync", flaky, Once(t0 + 0.05), max_attempts=4, backoff=0.1)

    def always_fails() -> None:
        raise ValueError("bad config")
    doomed = s.schedule("doomed", always_fails, Once(t0 + 0.05), max_attempts=2, backoff=0.05)

    ghost = s.schedule("ghost", note("ghost"), Once(t0 + 0.4))
    s.cancel(ghost.id)

    slow = s.schedule("slow-report", lambda: time.sleep(0.8), Once(t0 + 0.3), timeout=0.3)

    time.sleep(0.85)
    print("overdue at 0.85s:", s.overdue())
    s.pause(heartbeat.id)
    paused_count = len(ticks)
    time.sleep(0.6)
    print("heartbeat ticks while running:", paused_count, "| after pause, still:", len(ticks))
    s.shutdown()

    print("dispatch order of one-shots:", [n for n in s.dispatched if n in ("first", "high", "low")],
          "| all ran:", sorted(order))
    print("flaky-sync:", retry.status.value, retry.history)
    print("doomed:", doomed.status.value, doomed.history)
    print("ghost:", ghost.status.value, "| slow-report:", slow.status.value)
    print("DailyAt(2, 30) after 03:00 day 0 ->", DailyAt(2, 30).next_run(3 * 3600) / 3600, "hours (02:30 next day)")


if __name__ == "__main__":
    main()
```

Output:

```
overdue at 0.85s: ['slow-report']
heartbeat ticks while running: 3 | after pause, still: 3
dispatch order of one-shots: ['first', 'high', 'low'] | all ran: ['first', 'high', 'low']
flaky-sync: succeeded ['attempt 1: timeout #1', 'attempt 2: timeout #2', 'attempt 3: ok']
doomed: failed ['attempt 1: bad config', 'attempt 2: bad config']
ghost: cancelled | slow-report: succeeded
DailyAt(2, 30) after 03:00 day 0 -> 26.5 hours (02:30 next day)
```

"high" and "low" are both due at the same instant, and the heap hands out "high" first. They then run on two
workers in parallel, so the order they *finish* in can vary. That's why the demo prints the dispatch order.
`flaky-sync` fails twice, then succeeds on attempt 3 after backoffs of 0.1 s and 0.2 s. `doomed` runs out of
attempts. `slow-report` is flagged as overdue but still completes, because Python threads can't be killed.

## Design decisions
- **Min-heap keyed by (run time, −priority, sequence)** gives earliest-first. Ties go to the higher priority, then FIFO.
- **One dispatcher + worker pool**: the dispatcher only decides *when*. Workers run the code, so a slow task never blocks scheduling.
- **Condition variable with timed wait**: the dispatcher sleeps until the next due time and wakes early when a sooner task is added.
- **Lazy cancellation via version numbers**: cancel/pause just bump the version, and stale heap entries are discarded when they surface (O(1) cancel).
- **Fixed-rate recurring schedule**: the next run is computed from the start time, not from when the last run finished, so it doesn't drift.
- **Exponential backoff** (`backoff × 2^(attempt−1)`) for transient failures.

## Follow-up questions
- **Persistence / crash recovery**: store tasks in a DB with `next_run_at`. Workers claim due rows with `SELECT … FOR UPDATE SKIP LOCKED` (Chapter 21), which also makes it distributed.
- **Exactly-once execution** across nodes? You can't fully guarantee it. Use leases plus idempotent tasks.
- **Real cron syntax**: parse with `croniter`. Production choices: APScheduler, Celery beat, Kubernetes CronJobs, Temporal.
- **Killing timed-out tasks**: threads can't be killed in Python. Run risky tasks in subprocesses (`ProcessPoolExecutor`) or make them check a cancellation flag.
