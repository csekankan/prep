# Chapter 07 — Files and Streams ⭐

## What you'll learn
- Opening, reading, writing files safely (text and binary)
- `pathlib` for paths and directories
- Streaming: processing files bigger than your RAM
- Buffering, `flush`, `fsync`, and atomic writes
- JSON, CSV, and other formats; streaming JSON Lines
- Serialization: `json` vs `pickle` (and why `pickle` is dangerous)
- In-memory streams (`io.StringIO`, `io.BytesIO`), compression, temp files
- Memory-mapped files and file locking

A **stream** is data you read or write piece by piece. Files, sockets (Chapter 09), HTTP bodies, and
process pipes are all streams. Learn the patterns here once and you'll reuse them everywhere.

---

## 1. Reading and writing text files

```python
from pathlib import Path

path = Path("notes.txt")

with open(path, "w", encoding="utf-8") as f:   # "w" truncates/creates
    f.write("first line\n")
    f.writelines(["second\n", "third\n"])

with open(path, "a", encoding="utf-8") as f:   # "a" appends
    print("fourth", file=f)                    # print can write to files

with open(path, encoding="utf-8") as f:        # "r" is the default
    for line in f:                             # streams one line at a time
        print(line.rstrip())
```

| Mode | Meaning |
|---|---|
| `"r"` | read (error if missing) |
| `"w"` | write, **erase** existing content |
| `"a"` | append to the end |
| `"x"` | create, error if it already exists (safe "create once") |
| `"b"` | binary: `"rb"`, `"wb"` (bytes instead of str) |
| `"+"` | read and write: `"r+"` |

Reading everything at once is fine for small files only:

```python
text = path.read_text(encoding="utf-8")     # whole file as str
lines = text.splitlines()
path.write_text("replaced\n", encoding="utf-8")
```

⚠️ `f.read()` and `f.readlines()` load the **entire** file into memory. On a 10 GB log, your server dies.

---

## 2. `pathlib`: paths done right

```python
from pathlib import Path

base = Path.home() / "py-practice" / "data"   # "/" joins paths, works on every OS
base.mkdir(parents=True, exist_ok=True)

f = base / "report.final.csv"
print(f.name, f.stem, f.suffix, f.parent)     # report.final.csv report.final .csv /Users/.../data
print(f.exists(), f.is_file(), f.is_dir())

for p in base.glob("*.csv"):                  # files in this folder
    print(p, p.stat().st_size, "bytes")
for p in base.rglob("*.log"):                 # recursive
    ...

f.with_suffix(".json")                        # report.final.json
f.rename(base / "archive.csv")
(base / "archive.csv").unlink(missing_ok=True)  # delete
```

For copying and deleting folders: `shutil.copy2`, `shutil.copytree`, `shutil.rmtree`, `shutil.move`.

### ⚠️ Path traversal

Never join user input directly to a path:

```python
UPLOADS = Path("/srv/uploads").resolve()

def safe_path(filename: str) -> Path:
    p = (UPLOADS / filename).resolve()
    if not p.is_relative_to(UPLOADS):          # blocks "../../etc/passwd"
        raise ValueError("invalid path")
    return p
```

---

## 3. Binary files and chunked streaming ⭐

Images, videos, uploads, and archives are binary. Process them in **chunks** so memory stays flat:

```python
import hashlib

def sha256_of(path: str, chunk_size: int = 1024 * 1024) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(chunk_size):    # walrus: assign and test; b"" at EOF ends the loop
            h.update(chunk)
    return h.hexdigest()

def copy_file(src: str, dst: str, chunk_size: int = 1024 * 1024) -> int:
    total = 0
    with open(src, "rb") as fin, open(dst, "wb") as fout:
        while chunk := fin.read(chunk_size):
            fout.write(chunk)
            total += len(chunk)
    return total
```

This uses ~1 MB of memory whether the file is 1 KB or 100 GB. `shutil.copyfileobj(fin, fout)` does the same
loop for you, and `shutil.copyfile` can use the OS's zero-copy fast path.

### Random access

```python
with open("data.bin", "rb") as f:
    f.seek(1024)          # jump to byte 1024
    header = f.read(16)
    print(f.tell())       # 1040: current position
    f.seek(-16, 2)        # 16 bytes before the end (whence=2)
```

### Reading the last N lines (like `tail`)

```python
from collections import deque

def tail(path: str, n: int = 10) -> list[str]:
    with open(path, encoding="utf-8") as f:
        return list(deque(f, maxlen=n))   # streams the file, keeps only the last n lines
```

---

## 4. Buffering, flush, fsync, and atomic writes

Writes go into a **buffer** in your process, then the OS **page cache**, and only later to the disk.

```
f.write() → [Python buffer] --flush()--> [OS page cache] --os.fsync()--> [disk]
```

- `f.flush()` pushes Python's buffer to the OS. Other processes can now see the data.
- `os.fsync(f.fileno())` asks the OS to put it on the physical disk. Survives a power loss.
- Closing a file flushes it (but doesn't fsync).

### Atomic writes: never leave a half-written file

If your process crashes mid-write, readers might see a corrupt config. Write to a temp file, then rename:
`os.replace` is atomic on the same filesystem.

```python
import json
import os
import tempfile
from pathlib import Path

def atomic_write_json(path: Path, data: dict) -> None:
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".tmp-")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)        # readers see the old file or the new one, never half
    except BaseException:
        os.unlink(tmp)
        raise
```

---

## 5. JSON

```python
import json
from datetime import datetime, date
from decimal import Decimal

order = {"id": 1, "items": ["book", "pen"], "paid": True, "note": None}

text = json.dumps(order)                 # Python → JSON string
print(text)                              # {"id": 1, "items": ["book", "pen"], "paid": true, "note": null}
back = json.loads(text)                  # JSON string → Python

with open("order.json", "w", encoding="utf-8") as f:
    json.dump(order, f, indent=2, ensure_ascii=False)   # to a file; keep non-ASCII readable
with open("order.json", encoding="utf-8") as f:
    loaded = json.load(f)
```

| JSON | Python |
|---|---|
| object | `dict` |
| array | `list` |
| string | `str` |
| number | `int` / `float` |
| true/false | `True`/`False` |
| null | `None` |

### Types JSON doesn't know (datetime, Decimal, dataclasses)

```python
from dataclasses import dataclass, asdict, is_dataclass

@dataclass
class Payment:
    amount: Decimal
    at: datetime

def default(o):
    if isinstance(o, (datetime, date)):
        return o.isoformat()
    if isinstance(o, Decimal):
        return str(o)              # keep money exact: send as string
    if is_dataclass(o):
        return asdict(o)
    raise TypeError(f"not JSON serializable: {type(o).__name__}")

print(json.dumps(Payment(Decimal("9.99"), datetime(2026, 12, 6)), default=default))
# {"amount": "9.99", "at": "2026-12-06T00:00:00"}
```

In web APIs, **Pydantic** (Chapter 10) does this conversion and validation for you. For speed, `orjson` is
3–10× faster than `json`.

### JSON Lines: streaming JSON

A single giant JSON array must be fully loaded to parse. **JSON Lines** (`.jsonl`) puts one JSON object per
line, so you can stream it, append to it, and process it in parallel:

```python
def write_events(path, events):
    with open(path, "a", encoding="utf-8") as f:
        for e in events:
            f.write(json.dumps(e) + "\n")

def read_events(path):
    with open(path, encoding="utf-8") as f:
        for line in f:
            if line.strip():
                yield json.loads(line)

write_events("events.jsonl", [{"type": "click", "user": 1}, {"type": "buy", "user": 2}])
print(sum(1 for e in read_events("events.jsonl") if e["type"] == "buy"))
```

Logs, data exports, and event streams commonly use this format. For huge single JSON documents, use a
streaming parser like `ijson`.

---

## 6. CSV

```python
import csv

rows = [
    {"id": 1, "name": "Asha", "city": "Bangalore"},
    {"id": 2, "name": "Ravi, Jr.", "city": "Pune"},     # comma inside a value: csv quotes it for you
]

with open("users.csv", "w", newline="", encoding="utf-8") as f:   # newline="" is required for csv
    w = csv.DictWriter(f, fieldnames=["id", "name", "city"])
    w.writeheader()
    w.writerows(rows)

with open("users.csv", newline="", encoding="utf-8") as f:
    for row in csv.DictReader(f):       # streams rows as dicts; all values are strings
        print(int(row["id"]), row["name"])
```

Never split CSV lines with `line.split(",")` — quoted commas and newlines inside values will break it.

### Streaming aggregation over a huge CSV

```python
from collections import defaultdict

def revenue_by_city(path: str) -> dict[str, float]:
    totals: defaultdict[str, float] = defaultdict(float)
    with open(path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            totals[row["city"]] += float(row["amount"])
    return dict(totals)
```

Memory depends on the number of cities, not the number of rows. For heavy analytics, use `pandas` or `polars`
(read in chunks with `pd.read_csv(path, chunksize=100_000)`).

---

## 7. Other formats

| Format | Module | Notes |
|---|---|---|
| TOML (config) | `tomllib` (read-only, 3.11+) | `pyproject.toml` uses it |
| YAML (config) | `pyyaml` | **always** `yaml.safe_load`, never `yaml.load` on untrusted input |
| INI | `configparser` | old-style config |
| XML | `xml.etree.ElementTree` | use `defusedxml` for untrusted XML (XXE attacks) |
| Binary structs | `struct` | pack numbers into exact byte layouts (network protocols, Chapter 09) |
| Protocol Buffers | `protobuf` | compact, typed, used by gRPC (Chapter 13) |
| Parquet | `pyarrow` | columnar, for analytics |

```python
import struct

packet = struct.pack("!IH", 42, 8080)   # ! = network byte order, I = uint32, H = uint16
print(packet, len(packet))              # b'\x00\x00\x00*\x1f\x90' 6
print(struct.unpack("!IH", packet))     # (42, 8080)
```

---

## 8. Serialization: `pickle` and why it's dangerous

`pickle` turns almost any Python object into bytes and back. It's convenient for caching between your own
processes (it's what `multiprocessing` uses), but:

⚠️ **Never unpickle data from an untrusted source.** A crafted pickle can run arbitrary code on your server
during `pickle.loads`. Use JSON, MessagePack, or Protobuf for anything crossing a trust boundary (APIs, queues
shared with other teams, user uploads, cache entries an attacker could write).

```python
import pickle

data = pickle.dumps({"user": 1, "roles": {"admin"}})   # sets aren't JSON, but pickle handles them
print(pickle.loads(data))
```

Other problems: pickles break when you rename classes, and only Python can read them.

---

## 9. In-memory streams, compression, temp files

Many APIs expect a "file-like object". `io.StringIO` (text) and `io.BytesIO` (binary) give you one in memory:

```python
import csv
import gzip
import io

buf = io.StringIO()
csv.writer(buf).writerows([["id", "name"], [1, "Asha"]])
csv_text = buf.getvalue()           # e.g. return as an HTTP download, no disk needed

raw = io.BytesIO()
with gzip.GzipFile(fileobj=raw, mode="wb") as gz:
    gz.write(csv_text.encode())
print(len(csv_text), "->", len(raw.getvalue()), "bytes gzipped")
```

Streaming compressed files works exactly like plain ones:

```python
with gzip.open("access.log.gz", "rt", encoding="utf-8") as f:   # "t" = text mode
    errors = sum(1 for line in f if " 500 " in line)
```

`zipfile`, `tarfile`, `bz2`, `lzma` follow the same pattern.

Temporary files that clean themselves up:

```python
import tempfile

with tempfile.TemporaryDirectory() as d:
    p = Path(d) / "work.txt"
    p.write_text("scratch")
# folder and contents deleted here
```

---

## 10. Memory-mapped files and locking

### `mmap`: treat a file like a big bytes object

The OS loads pages on demand, so you can search a multi-GB file without reading it all:

```python
import mmap

with open("big.log", "rb") as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as mm:
    idx = mm.find(b"FATAL")
    print("first FATAL at byte", idx)
```

### File locking between processes

Two worker processes appending to the same file can interleave writes. Use an OS lock (Unix):

```python
import fcntl

with open("counter.txt", "a+", encoding="utf-8") as f:
    fcntl.flock(f, fcntl.LOCK_EX)    # blocks until we own the lock
    f.seek(0)
    n = int(f.read() or 0) + 1
    f.seek(0); f.truncate()
    f.write(str(n))
    # lock released when the file closes
```

The `filelock` library works on all operating systems. In production, prefer a database or Redis for shared counters.

---

## 11. Watching a file grow (like `tail -f`)

```python
import time

def follow(path: str):
    with open(path, encoding="utf-8") as f:
        f.seek(0, 2)                 # start at the end
        while True:
            line = f.readline()
            if not line:
                time.sleep(0.2)      # nothing new yet
                continue
            yield line.rstrip("\n")

# for line in follow("app.log"):
#     if "ERROR" in line: alert(line)
```

Generators (Chapter 06) make streaming code read like simple loops.

---

## Common mistakes

- Forgetting `encoding="utf-8"` (default differs between macOS, Linux and Windows).
- Forgetting `newline=""` with `csv`.
- `read()` on huge files. Iterate lines or read chunks.
- Writing config files in place (non-atomic) → corrupt files after a crash.
- `pickle.loads` / `yaml.load` on untrusted input → remote code execution.
- Joining user input into paths → path traversal.
- Not closing files (use `with`). Leaking file descriptors eventually gives "Too many open files".

---

## Practice

1. Write `count_words(path)` that streams a large text file and returns the 10 most common words.
2. Convert a CSV file to JSON Lines, streaming (constant memory).
3. Write `split_file(path, part_size_mb)` that splits a binary file into numbered parts, and `join_files` to rebuild it. Verify with `sha256_of`.
4. Write `atomic_write_text(path, text)` and test it by killing the process mid-write (e.g. `os._exit(1)` before `os.replace`).
5. Find all lines with `status=500` across every `.log.gz` file in a folder, using `rglob` and `gzip.open`.

<details>
<summary>Solution (2)</summary>

```python
import csv
import json

def csv_to_jsonl(src: str, dst: str) -> int:
    n = 0
    with open(src, newline="", encoding="utf-8") as fin, open(dst, "w", encoding="utf-8") as fout:
        for row in csv.DictReader(fin):
            fout.write(json.dumps(row, ensure_ascii=False) + "\n")
            n += 1
    return n
```
</details>

---

## Interview check
- How do you process a 50 GB file on a machine with 4 GB RAM?
- What's the difference between `flush()` and `os.fsync()`?
- How do you write a file atomically?
- Why is `pickle` dangerous? What would you use instead?
- What is JSON Lines and why is it good for streaming?
- What is a memory-mapped file?
- How do you prevent path traversal attacks in file uploads/downloads?

<details>
<summary>Answers</summary>

**How do you process a 50 GB file on a machine with 4 GB RAM?**
Stream it: iterate the file line by line (or in fixed-size chunks with `read(1 << 20)`), process each piece, and keep only aggregates in memory. Use generators to build a pipeline; for parallelism, split by byte offsets across processes.

**What's the difference between `flush()` and `os.fsync()`?**
`flush()` moves Python's buffer into the OS (page cache) — other processes can now see it, but a power loss can still lose it. `os.fsync(fd)` asks the OS to write it to the physical disk. Durability needs both.

**How do you write a file atomically?**
Write to a temporary file in the same directory, `flush()` + `os.fsync()`, then `os.replace(tmp, target)`. The rename is atomic on POSIX, so readers see either the old file or the complete new one, never a half-written file.

**Why is `pickle` dangerous? What would you use instead?**
`pickle.loads` can execute arbitrary code embedded in the data, so unpickling untrusted input is remote code execution. Use JSON, MessagePack, or Protobuf for data exchange; sign the data (HMAC) if you must pickle internally.

**What is JSON Lines and why is it good for streaming?**
One JSON object per line (`.jsonl`). You can append records, read and process them one at a time with constant memory, recover from a corrupted line, and split files for parallel processing — unlike one giant JSON array.

**What is a memory-mapped file?**
The OS maps the file into the process's address space (`mmap`); you read and write it like a `bytes` buffer and the OS pages data in on demand. Great for random access to large files and sharing memory between processes without copying.

**How do you prevent path traversal attacks in file uploads/downloads?**
Never join user input straight into a path. Resolve the final path and verify it's inside the allowed base (`(base / name).resolve().is_relative_to(base.resolve())`), reject absolute paths and `..`, generate your own file names for uploads (UUIDs), and store user files outside the code/static tree.

</details>
