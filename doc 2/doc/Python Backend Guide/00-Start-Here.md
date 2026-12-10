# Chapter 00 — Start Here

## What you'll learn
- What a backend is and what backend engineers actually do
- Why Python is popular for backends (and where it's weaker)
- Installing Python, running your first program, using virtual environments and `pip`
- How a Python project is laid out
- How to read error messages (tracebacks)

---

## 1. What is a backend?

When you open a food delivery app and tap "Order":

```
 Your phone (frontend)                         Company servers (backend)
 ┌──────────────┐   "POST /orders {...}"    ┌────────────────────────────┐
 │  Order now!  │ ────────────────────────► │ check you're logged in     │
 │              │                           │ check the restaurant is open│
 │              │ ◄──────────────────────── │ charge your card           │
 └──────────────┘   "201 Created {id: 77}"  │ save the order in database │
                                            │ notify the restaurant      │
                                            └────────────────────────────┘
```

The **frontend** is what you see. The **backend** is the code on servers that:
- receives **requests** (usually over HTTP),
- applies **business rules** ("you can't order from a closed restaurant"),
- reads and writes **databases**,
- talks to **other services** (payments, maps, email),
- sends back **responses**.

A backend engineer makes this **correct** (no double charges), **fast** (answers in milliseconds), **reliable**
(keeps working when things fail), **secure**, and **scalable** (works for 10 users or 10 million).

---

## 2. Why Python for backends?

| Strength | What it means |
|---|---|
| **Easy to read and write** | code looks almost like plain English; you build features quickly |
| **Huge ecosystem** | a library exists for almost everything: web (FastAPI, Django), data, AI/ML, cloud SDKs |
| **Great for APIs and data** | the most common language for data pipelines and machine-learning services |
| **`asyncio`** | one process can handle thousands of network connections at once |
| **Used everywhere** | Instagram, Dropbox, Spotify, Reddit, Netflix tooling, most AI companies |

| Weakness | How people deal with it |
|---|---|
| Slower than compiled languages (Go, Java, Rust) for heavy computation | use libraries written in C (NumPy), multiprocessing, or move hot paths to faster languages |
| The **GIL** limits CPU-heavy threads (Chapter 08) | use processes or asyncio; Python 3.13+ has an optional "free-threaded" build |
| Errors from wrong types appear at runtime | use **type hints** + a type checker (`mypy`, `pyright`) — Chapter 06 |

For typical backend work (waiting on databases and networks), Python is fast enough, and you'll ship quickly.

---

## 3. Install Python

Use **Python 3.12 or newer** (this guide uses features up to 3.12; newer versions work too).

- **macOS**: `brew install python` (or download from <https://www.python.org/downloads/>)
- **Windows**: install from python.org and tick **"Add python.exe to PATH"**
- **Linux**: usually pre-installed; otherwise `sudo apt install python3 python3-venv`

Check it:

```bash
python3 --version
# Python 3.13.4
```

> On macOS/Linux the command is usually `python3`; inside an activated virtual environment, plain `python` works.

A modern alternative tool is **uv** (<https://docs.astral.sh/uv/>): one fast tool that installs Python versions,
creates environments and manages packages. Everything in this guide works with the standard tools below, too.

---

## 4. Your first program

Create a file `hello.py`:

```python
print("Hello, backend!")

name = "Asha"
orders = 3
print(f"{name} has {orders} orders")  # f-string: values inside {} are filled in
```

Run it:

```bash
python3 hello.py
```

Output:

```
Hello, backend!
Asha has 3 orders
```

Python runs the file **top to bottom**. There's no compile step: the interpreter reads and executes it directly.

### The interactive shell (REPL)

```bash
python3
>>> 2 + 3
5
>>> "go" * 3
'gogogo'
>>> exit()
```

Use it constantly to try things out.

---

## 5. Virtual environments and pip ⭐

Different projects need different library versions. A **virtual environment** ("venv") is a private folder of
packages for one project.

```bash
mkdir shop-api && cd shop-api
python3 -m venv .venv              # create (once per project)
source .venv/bin/activate          # activate (every new terminal); Windows: .venv\Scripts\activate
python -m pip install requests     # install a package into THIS project only
python -m pip freeze > requirements.txt   # record exact versions
deactivate                          # leave the environment
```

Someone else (or your server) recreates the same environment with:

```bash
python -m pip install -r requirements.txt
```

Modern projects describe dependencies in **`pyproject.toml`** (Chapter 18):

```toml
[project]
name = "shop-api"
version = "0.1.0"
requires-python = ">=3.12"
dependencies = ["fastapi>=0.115", "uvicorn[standard]>=0.30"]
```

⚠️ Never install packages into the system Python with `sudo pip`. Always use a venv.

---

## 6. Using a library: your first HTTP call

```python
import requests  # pip install requests

resp = requests.get("https://api.github.com/repos/python/cpython", timeout=10)
resp.raise_for_status()           # raise an error for 4xx/5xx responses
data = resp.json()                # parse the JSON body into a dict
print(data["full_name"], "has", data["stargazers_count"], "stars")
```

Output (numbers will differ):

```
python/cpython has 68000 stars
```

`import` loads a module. Standard-library modules (`json`, `os`, `datetime`, `socket`…) come with Python;
others (`requests`, `fastapi`) are installed with pip.

---

## 7. Modules, packages and `__main__`

- A **module** is one `.py` file. A **package** is a folder of modules (usually with an `__init__.py`).
- `import shop.orders` imports `shop/orders.py`.

```
shop-api/
├── pyproject.toml
├── src/
│   └── shop/
│       ├── __init__.py
│       ├── main.py
│       └── orders.py
└── tests/
    └── test_orders.py
```

```python
# orders.py
def total(prices: list[float]) -> float:
    return sum(prices)

if __name__ == "__main__":       # True only when this file is run directly
    print(total([10.0, 20.5]))   # not executed when another module imports it
```

---

## 8. Reading error messages (tracebacks)

```python
def average(nums):
    return sum(nums) / len(nums)

print(average([]))
```

```
Traceback (most recent call last):
  File "/home/asha/avg.py", line 4, in <module>
    print(average([]))
          ^^^^^^^^^^^
  File "/home/asha/avg.py", line 2, in average
    return sum(nums) / len(nums)
           ~~~~~~~~~~^~~~~~~~~~~
ZeroDivisionError: division by zero
```

How to read it:
1. Start at the **last line**: the error type and message (`ZeroDivisionError: division by zero`).
2. Read **upward**: the call chain. The bottom-most frame (`line 2, in average`) is where it actually failed.
3. The `^^^` markers point at the exact expression.

Common beginner errors:

| Error | Usually means |
|---|---|
| `NameError: name 'x' is not defined` | typo, or using a variable before assigning it |
| `TypeError: can only concatenate str (not "int") to str` | mixing types: use `f"{n}"` or `str(n)` |
| `IndentationError` | inconsistent spaces; use 4 spaces per level |
| `KeyError: 'email'` | dict doesn't have that key; use `.get("email")` |
| `AttributeError: 'NoneType' object has no attribute ...` | a function returned `None` where you expected an object |
| `ModuleNotFoundError` | package not installed in the *active* venv |

---

## 9. Tools you'll use

| Tool | Purpose |
|---|---|
| `python -m venv`, `pip` (or `uv`) | environments and packages |
| `ruff` | super-fast linter + formatter (`ruff check .`, `ruff format .`) |
| `mypy` / `pyright` | static type checking |
| `pytest` | testing (Chapter 12) |
| VS Code / Cursor + Python extension, or PyCharm | editor with autocomplete and debugger |

---

## Practice

1. Write `greet.py` that asks for your name with `input("Name? ")` and prints `Hello, <name>!`.
2. Create a venv, install `requests`, and print the title of <https://httpbin.org/json> (`data["slideshow"]["title"]`).
3. Break your program on purpose (remove a quote, divide by zero) and read the traceback.

<details><summary>Solution 1</summary>

```python
name = input("Name? ")
print(f"Hello, {name}!")
```
</details>

---

## Interview check
- What does a backend do?
- Strengths and weaknesses of Python for backend work?
- What is a virtual environment and why use one?
- What does `if __name__ == "__main__":` do?
- How do you read a traceback?

<details>
<summary>Answers</summary>

**What does a backend do?**
It runs on servers: receives requests from apps and websites, applies business rules, stores and reads data (databases, caches, files), talks to other services, and sends back responses — reliably, securely, and for many users at once.

**Strengths and weaknesses of Python for backend work?**
Strengths: fast to write and read, huge ecosystem (FastAPI, Django, SQLAlchemy, Celery), great for APIs, data and ML integration, excellent testing tools. Weaknesses: slower CPU-bound execution than Go/Java, the GIL limits CPU parallelism in threads (use processes or the free-threaded build), dynamic typing needs type hints + mypy to stay safe in big codebases, higher memory per process.

**What is a virtual environment and why use one?**
A private folder (`.venv`) with its own Python and installed packages for one project. Projects can need different versions of the same library; a venv keeps them isolated and makes the project reproducible (`pip install -r requirements.txt` / `uv sync`).

**What does `if __name__ == "__main__":` do?**
Every module has `__name__`; it is `"__main__"` only when the file is run directly (`python file.py`), and the module's name when imported. The guard lets a file be both a runnable script and an importable module without running its demo code on import.

**How do you read a traceback?**
Read it bottom-up: the last line is the exception type and message; the lines above are the call stack, most recent call last. Find the deepest frame that's in *your* code — that's usually where to look — and read the `^^^` markers that point at the failing expression.

</details>
