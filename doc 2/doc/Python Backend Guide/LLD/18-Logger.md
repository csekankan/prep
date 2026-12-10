# LLD 18 — Logging Framework

*Matches HLD guide: `Part 3/20. Logging System.pdf` (machine-coding version: "design a logger like log4j / Python `logging`").*

## Requirements
- Log levels: DEBUG < INFO < WARNING < ERROR < FATAL; a logger drops messages below its level.
- Multiple **sinks/appenders** (console, file, in-memory), each with its own minimum level and **formatter** (plain text, JSON).
- **Hierarchical loggers** (`app`, `app.db`, `app.db.pool`): a child inherits the nearest ancestor's level and propagates records to ancestor sinks.
- **Context** fields (request id, user) attached automatically.
- **Asynchronous** option: callers never block on slow sinks; flush on shutdown.
- Thread-safe; one logger instance per name (registry/singleton).

## Entities
| Entity | Responsibility |
|---|---|
| `Level` | ordered enum |
| `LogRecord` | time, level, logger name, message, fields |
| `Formatter` | Strategy: `TextFormatter`, `JsonFormatter` |
| `Sink` | Strategy/Observer: `ConsoleSink`, `FileSink`, `MemorySink`, `AsyncSink` (decorator) |
| `Logger` | name, level, sinks, parent, `propagate` |
| `LogManager` | registry: `get_logger(name)` returns the same instance; builds the tree |

Patterns: **Chain of Responsibility** (record goes up the logger hierarchy), **Strategy** (formatters),
**Observer** (sinks), **Decorator** (`AsyncSink` wraps any sink), **Singleton/Registry** (`LogManager`).

## Code

```python
from __future__ import annotations

import contextvars
import json
import queue
import sys
import threading
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import IntEnum
from typing import Any, Protocol, TextIO

request_ctx: contextvars.ContextVar[dict[str, Any]] = contextvars.ContextVar("request_ctx", default={})


class Level(IntEnum):
    DEBUG = 10
    INFO = 20
    WARNING = 30
    ERROR = 40
    FATAL = 50


@dataclass(frozen=True)
class LogRecord:
    time: datetime
    level: Level
    logger: str
    message: str
    fields: dict[str, Any] = field(default_factory=dict)


class Formatter(Protocol):
    def format(self, r: LogRecord) -> str: ...


class TextFormatter:
    def format(self, r):
        extra = " ".join(f"{k}={v}" for k, v in r.fields.items())
        return f"{r.time:%H:%M:%S} {r.level.name:<7} [{r.logger}] {r.message}" + (f" {extra}" if extra else "")


class JsonFormatter:
    def format(self, r):
        return json.dumps({"ts": r.time.isoformat(timespec="seconds"), "level": r.level.name,
                           "logger": r.logger, "msg": r.message, **r.fields}, default=str)


class Sink:
    def __init__(self, level: Level = Level.DEBUG, formatter: Formatter | None = None):
        self.level = level
        self.formatter = formatter or TextFormatter()
        self._lock = threading.Lock()

    def handle(self, r: LogRecord) -> None:
        if r.level >= self.level:
            line = self.formatter.format(r)
            with self._lock:                       # whole lines, never interleaved
                self.write(line)

    def write(self, line: str) -> None:
        raise NotImplementedError

    def flush(self) -> None: ...


class StreamSink(Sink):
    def __init__(self, stream: TextIO = sys.stdout, **kw):
        super().__init__(**kw)
        self.stream = stream

    def write(self, line):
        print(line, file=self.stream)


class FileSink(Sink):
    def __init__(self, path: str, **kw):
        super().__init__(**kw)
        self.f = open(path, "a", encoding="utf-8")

    def write(self, line):
        self.f.write(line + "\n")

    def flush(self):
        self.f.flush()


class MemorySink(Sink):
    def __init__(self, **kw):
        super().__init__(**kw)
        self.lines: list[str] = []

    def write(self, line):
        self.lines.append(line)


class AsyncSink(Sink):
    """Decorator: caller enqueues; one background thread writes to the wrapped sink."""
    _STOP = object()

    def __init__(self, inner: Sink, maxsize: int = 10_000):
        super().__init__(level=inner.level)
        self.inner = inner
        self.q: queue.Queue = queue.Queue(maxsize)
        self.dropped = 0
        self.t = threading.Thread(target=self._run, daemon=True)
        self.t.start()

    def handle(self, r):
        try:
            self.q.put_nowait(r)                   # never block the request thread
        except queue.Full:
            self.dropped += 1

    def _run(self):
        while (r := self.q.get()) is not self._STOP:
            self.inner.handle(r)

    def flush(self):
        self.q.put(self._STOP)
        self.t.join()
        self.inner.flush()


class Logger:
    def __init__(self, name: str, parent: Logger | None):
        self.name, self.parent = name, parent
        self.level: Level | None = None            # None = inherit
        self.sinks: list[Sink] = []
        self.propagate = True

    def effective_level(self) -> Level:
        lg: Logger | None = self
        while lg:
            if lg.level is not None:
                return lg.level
            lg = lg.parent
        return Level.WARNING

    def log(self, level: Level, msg: str, **fields: Any) -> None:
        if level < self.effective_level():
            return                                  # cheap early exit
        r = LogRecord(datetime.now(timezone.utc), level, self.name, msg, {**request_ctx.get(), **fields})
        lg: Logger | None = self
        while lg:                                   # chain of responsibility up the tree
            for s in lg.sinks:
                s.handle(r)
            if not lg.propagate:
                break
            lg = lg.parent

    def debug(self, m, **f): self.log(Level.DEBUG, m, **f)
    def info(self, m, **f): self.log(Level.INFO, m, **f)
    def warning(self, m, **f): self.log(Level.WARNING, m, **f)
    def error(self, m, **f): self.log(Level.ERROR, m, **f)
    def fatal(self, m, **f): self.log(Level.FATAL, m, **f)


class LogManager:
    _lock = threading.Lock()
    _loggers: dict[str, Logger] = {}
    root = Logger("root", None)

    @classmethod
    def get_logger(cls, name: str) -> Logger:
        with cls._lock:
            if name in cls._loggers:
                return cls._loggers[name]
            parent_name = name.rpartition(".")[0]
            parent = cls.get_logger.__func__(cls, parent_name) if parent_name else cls.root
            lg = Logger(name, parent)
            cls._loggers[name] = lg
            return lg

    @classmethod
    def shutdown(cls) -> None:
        for lg in [cls.root, *cls._loggers.values()]:
            for s in lg.sinks:
                s.flush()


LogManager._lock = threading.RLock()                # get_logger recurses for parents


def main() -> None:
    mem_all = MemorySink(level=Level.DEBUG)
    json_errors = MemorySink(level=Level.ERROR, formatter=JsonFormatter())
    LogManager.root.level = Level.INFO
    LogManager.root.sinks += [mem_all, json_errors]

    app = LogManager.get_logger("app")
    db = LogManager.get_logger("app.db")
    pool = LogManager.get_logger("app.db.pool")
    print("same instance:", LogManager.get_logger("app.db") is db, "| pool parent:", pool.parent.name)

    app.debug("hidden: root level is INFO")
    app.info("server started", port=8000)
    db.level = Level.DEBUG
    pool.debug("acquired connection", in_use=3)              # inherits DEBUG from app.db

    token = request_ctx.set({"request_id": "r-42", "user": "asha"})
    try:
        db.error("query failed", table="orders")
    finally:
        request_ctx.reset(token)

    audit = LogManager.get_logger("audit")
    audit_sink = MemorySink(level=Level.INFO)
    audit.sinks.append(audit_sink)
    audit.propagate = False
    audit.info("user deleted", target="u7")

    slow = MemorySink()
    async_sink = AsyncSink(slow)
    worker = LogManager.get_logger("app.worker")
    worker.sinks.append(async_sink)
    ths = [threading.Thread(target=lambda i=i: [worker.info(f"job {i}-{j}") for j in range(250)]) for i in range(4)]
    for t in ths: t.start()
    for t in ths: t.join()
    LogManager.shutdown()

    strip = lambda s: s[9:]                                  # drop the clock for stable output
    print("root sink lines:")
    for line in mem_all.lines[:3]:
        print("  ", strip(line))
    print("json error sink:", json.loads(json_errors.lines[0]) | {"ts": "..."})
    print("audit sink:", [strip(l) for l in audit_sink.lines], "| reached root?",
          any("user deleted" in l for l in mem_all.lines))
    print("async sink wrote", len(slow.lines), "lines, dropped", async_sink.dropped)


if __name__ == "__main__":
    main()
```

Output:

```
same instance: True | pool parent: app.db
root sink lines:
   INFO    [app] server started port=8000
   DEBUG   [app.db.pool] acquired connection in_use=3
   ERROR   [app.db] query failed request_id=r-42 user=asha table=orders
json error sink: {'ts': '...', 'level': 'ERROR', 'logger': 'app.db', 'msg': 'query failed', 'request_id': 'r-42', 'user': 'asha', 'table': 'orders'}
audit sink: ['INFO    [audit] user deleted target=u7'] | reached root? False
async sink wrote 1000 lines, dropped 0
```

## Design decisions
- **Level check first**: `log()` returns before building the record, so disabled DEBUG calls are nearly free.
- **Logger level vs sink level**: logger decides *whether* to log, each sink decides *what it shows* (errors-only JSON sink vs everything in console).
- **Propagation up the tree** gives one place (root) to attach sinks, while subsystems like `audit` can opt out.
- **`contextvars`** carry request ids correctly across threads *and* asyncio tasks.
- **AsyncSink as a decorator** with a bounded queue: request threads never block on disk; under overload we drop (and count) rather than run out of memory.

## Follow-up questions
- **Log rotation**? A `RotatingFileSink` that checks size/time on write and renames files.
- **Sampling** noisy DEBUG logs? A filter that keeps 1 in N records per message key.
- **Centralised logging** (ELK/Loki): JSON to stdout, let the platform ship it (Chapter 19).
- In real Python code: use the standard `logging` module (same design: loggers, handlers, formatters, propagation) or `structlog`.
