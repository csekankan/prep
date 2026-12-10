# Chapter 03 — Strings and Text

## What you'll learn
- Creating, indexing, slicing strings
- The most useful string methods
- f-strings and formatting numbers, dates, tables
- Building strings efficiently
- `str` vs `bytes`, Unicode, and encodings (critical for networking)
- Regular expressions with `re`

Almost everything a backend receives is text: URLs, headers, JSON, logs, CSV files, user input.

---

## 1. String basics

```python
s = "Hello, World"
print(len(s))        # 12
print(s[0], s[-1])   # H d
print(s[7:])         # World
print(s.lower(), s.upper())
print("World" in s)  # True

multi = """Line one
Line two"""            # triple quotes span lines
raw = r"C:\new\table"  # raw string: backslashes are not escapes (great for regex and Windows paths)
```

**Strings are immutable.** `s[0] = "J"` raises `TypeError`. Methods return *new* strings:

```python
s = "hello"
s.upper()
print(s)          # hello  ← unchanged
s = s.upper()     # reassign to keep the result
```

---

## 2. Everyday string methods

```python
line = "  Asha, 30 , Bangalore \n"
print(line.strip())                 # "Asha, 30 , Bangalore"   (also lstrip/rstrip)
parts = [p.strip() for p in line.split(",")]
print(parts)                        # ['Asha', '30', 'Bangalore']
print(",".join(parts))              # Asha,30,Bangalore

path = "/api/v1/users/42"
print(path.startswith("/api"), path.endswith("42"))  # True True
print(path.split("/"))              # ['', 'api', 'v1', 'users', '42']
print(path.rsplit("/", 1)[-1])      # 42   ← split once from the right
print("users" in path, path.find("users"), path.find("zzz"))  # True 8 -1

print("hello world".replace("world", "there"))   # hello there
print("v1.2.3".removeprefix("v"))                # 1.2.3 (3.9+)
print("report.csv".removesuffix(".csv"))         # report
print("42".isdigit(), "abc".isalpha(), "   ".isspace())
print("ab".center(6, "*"), "7".zfill(3))         # **ab** 007

key, _, value = "Content-Type: application/json".partition(": ")
print(key, "|", value)   # Content-Type | application/json
```

`partition` is perfect for parsing headers and `key=value` lines: it always returns 3 parts, even if the separator is missing.

---

## 3. f-strings and formatting

```python
name, balance, ratio = "Asha", 1234567.891, 0.4567

print(f"Hi {name}, balance {balance:,.2f}")   # Hi Asha, balance 1,234,567.89
print(f"Success rate: {ratio:.1%}")           # Success rate: 45.7%
print(f"[{name:<10}] [{name:>10}] [{name:^10}]")  # left / right / center in 10 chars
print(f"{255:x} {255:b} {7:03d}")             # ff 11111111 007
print(f"{name=}")                             # name='Asha'  ← handy for debugging
print(f"{2 + 3 = }")                          # 2 + 3 = 5
```

Formatting a simple table:

```python
rows = [("GET /users", 120, 12.5), ("POST /orders", 45, 87.25)]
print(f"{'endpoint':<14}{'count':>6}{'p99 ms':>9}")
for ep, count, p99 in rows:
    print(f"{ep:<14}{count:>6}{p99:>9.1f}")
```

Output:

```
endpoint       count   p99 ms
GET /users       120     12.5
POST /orders      45     87.2
```

Dates:

```python
from datetime import datetime, timezone

now = datetime(2026, 12, 6, 14, 30, tzinfo=timezone.utc)
print(f"{now:%Y-%m-%d %H:%M}")   # 2026-12-06 14:30
print(now.isoformat())           # 2026-12-06T14:30:00+00:00  ← use this format in APIs
```

---

## 4. Building strings efficiently

```python
# Slow for big loops: each += may create a new string
out = ""
for i in range(5):
    out += str(i)

# Fast and idiomatic: collect pieces, join once
out = "".join(str(i) for i in range(5))
print(out)  # 01234
```

`join` computes the final size once and copies each piece once: O(n) total. Repeated `+=` can be O(n²)
in the worst case. (CPython sometimes optimizes `+=`, but don't rely on it.)

For writing lots of text, `io.StringIO` acts like an in-memory file:

```python
import io

buf = io.StringIO()
for i in range(3):
    buf.write(f"line {i}\n")
print(buf.getvalue())
```

---

## 5. `str` vs `bytes`: Unicode and encodings ⭐

This matters the moment you touch files and sockets.

- `str` is **text**: a sequence of Unicode characters (code points). `"नमस्ते"`, `"é"`, `"🙂"`.
- `bytes` is **raw data**: a sequence of numbers 0–255. Networks and disks only store bytes.
- **Encoding** turns text into bytes; **decoding** turns bytes back into text. UTF-8 is the standard.

```python
text = "café 🙂"
data = text.encode("utf-8")
print(data)            # b'caf\xc3\xa9 \xf0\x9f\x99\x82'
print(len(text), len(data))  # 6 10  ← characters vs bytes are different! (é = 2 bytes, 🙂 = 4)
print(data.decode("utf-8"))  # café 🙂

print(b"abc"[0])       # 97  ← indexing bytes gives an int
print("abc"[0])        # a

b"bad \xff".decode("utf-8")                    # UnicodeDecodeError
print(b"bad \xff".decode("utf-8", errors="replace"))  # bad �
```

Rules:
- **Decode at the edge** (when bytes come in), work with `str` inside, **encode at the edge** (when sending out).
- Always say the encoding explicitly: `open(path, encoding="utf-8")`, `data.decode("utf-8")`.
- Never cut UTF-8 bytes in the middle of a character. A socket read may split "🙂" across two reads (Chapter 09 shows how to handle it).

`bytearray` is a mutable version of `bytes`, useful for building network buffers.

### Normalization

`"é"` can be one code point (U+00E9) or two (`e` + U+0301 accent). They look identical but compare unequal:

```python
import unicodedata

a, b = "\u00e9", "e\u0301"
print(a == b)  # False
print(unicodedata.normalize("NFC", a) == unicodedata.normalize("NFC", b))  # True
```

Normalize usernames and emails before storing or comparing them. Use `s.casefold()` (stronger than `lower()`) for case-insensitive comparison.

---

## 6. Regular expressions

A **regex** is a mini-language for matching text patterns.

```python
import re

log = "2026-12-06 14:03:11 ERROR user=42 path=/orders latency=231ms"

m = re.search(r"user=(\d+)", log)
if m:
    print(m.group(1))   # 42

pattern = re.compile(
    r"(?P<date>\d{4}-\d{2}-\d{2}) \S+ (?P<level>\w+) .*latency=(?P<ms>\d+)ms"
)
m = pattern.search(log)
print(m.group("level"), int(m.group("ms")))  # ERROR 231
print(m.groupdict())

print(re.findall(r"(\w+)=(\S+)", log))
# [('user', '42'), ('path', '/orders'), ('latency', '231ms')]

print(re.sub(r"\d{4}-\d{4}-\d{4}-(\d{4})", r"****-\1", "card 1234-5678-9012-3456"))
# card ****-3456

print(re.split(r"[,;\s]+", "a, b;c  d"))  # ['a', 'b', 'c', 'd']
```

| Pattern | Meaning |
|---|---|
| `\d` `\w` `\s` | digit, word char (letter/digit/_), whitespace. Uppercase = NOT (`\S`) |
| `.` | any char except newline |
| `*` `+` `?` | 0+, 1+, 0 or 1 (add `?` for non-greedy: `.*?`) |
| `{3}` `{2,5}` | exact count, range |
| `[abc]` `[^abc]` | one of / none of |
| `^` `$` | start / end of string (or line with `re.MULTILINE`) |
| `( )` `(?P<name> )` | capture group, named group |
| `a|b` | either |

- `re.match` checks only at the **start**; `re.search` anywhere; `re.fullmatch` the whole string (use it for validation).
- `re.compile` once at module level if you use a pattern repeatedly.
- ⚠️ **ReDoS:** patterns like `(a+)+$` can take exponential time on crafted input. Never run user-supplied regexes, and keep patterns simple (Chapter 14).
- For emails, URLs, and dates, prefer real parsers (`email.utils`, `urllib.parse`, `datetime.fromisoformat`) over regex.

### Parsing URLs and query strings

```python
from urllib.parse import urlparse, parse_qs, urlencode, quote

u = urlparse("https://api.shop.com:8443/v1/search?q=red+shoes&page=2")
print(u.scheme, u.hostname, u.port, u.path)  # https api.shop.com 8443 /v1/search
print(parse_qs(u.query))                     # {'q': ['red shoes'], 'page': ['2']}
print(urlencode({"q": "a&b", "n": 1}))       # q=a%26b&n=1
print(quote("file name.pdf"))                # file%20name.pdf
```

---

## Common mistakes

- Forgetting strings are immutable (`s.strip()` without reassigning).
- Building big strings with `+=` in loops.
- Mixing `str` and `bytes`: `"a" + b"b"` is a `TypeError`.
- Opening files without `encoding="utf-8"` (the default depends on the OS).
- Using `re.match` when you meant `re.search`.
- Formatting SQL with f-strings using user input → SQL injection (Chapter 11, 14).

---

## Practice

1. Write `is_palindrome(s)` that ignores case, spaces and punctuation (`"A man, a plan, a canal: Panama"` → True).
2. Parse a log line `"GET /users/42 200 13ms"` into a dict `{"method","path","status","ms"}` using a named regex.
3. Write `slugify("Hello World! Python 3.13")` → `"hello-world-python-3-13"`.
4. Count words in a text case-insensitively and print the top 3 in a formatted table.

<details>
<summary>Solutions</summary>

```python
import re
from collections import Counter

def is_palindrome(s: str) -> bool:
    cleaned = [c.casefold() for c in s if c.isalnum()]
    return cleaned == cleaned[::-1]

LOG = re.compile(r"(?P<method>[A-Z]+) (?P<path>\S+) (?P<status>\d{3}) (?P<ms>\d+)ms")

def parse_log(line: str) -> dict | None:
    m = LOG.fullmatch(line.strip())
    if not m:
        return None
    d = m.groupdict()
    d["status"], d["ms"] = int(d["status"]), int(d["ms"])
    return d

def slugify(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")

def top_words(text: str, n: int = 3) -> None:
    counts = Counter(re.findall(r"[a-z']+", text.lower()))
    for word, c in counts.most_common(n):
        print(f"{word:<10}{c:>4}")

print(is_palindrome("A man, a plan, a canal: Panama"))  # True
print(parse_log("GET /users/42 200 13ms"))
print(slugify("Hello World! Python 3.13"))              # hello-world-python-3-13
top_words("the cat and the hat and the bat")
```
</details>

---

## Interview check
- Why are strings immutable in Python? What are the benefits?
- Why is `"".join(parts)` preferred over `+=` in a loop?
- What is the difference between `str` and `bytes`? What is UTF-8?
- Why can `len("🙂")` differ from `len("🙂".encode())`?
- `re.match` vs `re.search` vs `re.fullmatch`?
- What is ReDoS?

<details>
<summary>Answers</summary>

**Why are strings immutable in Python? What are the benefits?**
Immutability makes strings hashable (usable as dict keys), safe to share between threads and functions without copying, and lets CPython cache hashes and intern common strings. The cost: every "modification" creates a new string.

**Why is `"".join(parts)` preferred over `+=` in a loop?**
Because strings are immutable, `s += x` may copy the whole accumulated string each time → O(n²) in the worst case. `"".join(parts)` computes the total length once and copies each piece once → O(n).

**What is the difference between `str` and `bytes`? What is UTF-8?**
`str` is a sequence of Unicode characters (text); `bytes` is a sequence of numbers 0–255 (raw data). You `encode` text to bytes and `decode` bytes to text. UTF-8 is the standard variable-length encoding: ASCII uses 1 byte, other characters 2–4 bytes.

**Why can `len("🙂")` differ from `len("🙂".encode())`?**
`len(str)` counts code points (1 for 🙂); `len(bytes)` counts bytes after encoding (4 for 🙂 in UTF-8). Database column limits, network buffers and HTTP `Content-Length` usually care about bytes.

**`re.match` vs `re.search` vs `re.fullmatch`?**
`re.match` matches only at the start of the string; `re.search` finds the first match anywhere; `re.fullmatch` requires the whole string to match — use it for validation.

**What is ReDoS?**
Regular-expression Denial of Service: patterns with nested or overlapping quantifiers like `(a+)+$` take exponential time on crafted input, pinning a CPU. Avoid nested quantifiers, limit input length, use timeouts or a linear-time engine (e.g. `re2`).

</details>
