# Python Backend Engineer Guide — From Zero to Advanced

This guide teaches **backend engineering using the Python programming language**, starting from zero.

- You do **not** need to know Python, Java, Go, or any other language.
- It covers the same language-specific topics as the *JAVA Backend Guide* next to this folder (basics, objects,
  concurrency, errors, networking, collections, strings, runtime internals, files, reflection, databases, testing,
  web, functional programming, design patterns, security, cloud, frameworks, Docker), all taught in Python, plus
  Python code for the system design building blocks.
- The deepest chapters are the ones backend interviews care about most: **concurrency (threads, the GIL,
  multiprocessing, asyncio), sockets, streams, real-time communication, and runtime internals** (marked ⭐).
- Language-independent docs (HLD theory and architecture case studies) are **not rewritten**; see
  [the list below](#docs-that-are-not-rewritten-here-language-independent).
- Low-level design (LLD / machine coding) *does* depend on the language, so **25 LLD problems are fully solved in
  runnable Python** in [`LLD/`](LLD/00-LLD-Index.md). That covers every LLD case study in the PDFs plus other common
  interview problems.

A sister guide teaches the same material in Go: `../GO Backend Guide/`.

---

## How each chapter is written

1. **The idea in plain words.** What the thing is and why a backend engineer cares, often with an everyday analogy.
2. **Small code you can run.** Each example is complete and shows the output you should see.
3. **Common mistakes.** The traps beginners (and many professionals) fall into.
4. **Practice.** Exercises with hidden solutions (click to expand).
5. **Interview check.** Short questions to test yourself, with model answers hidden below them (click to expand).

---

## Reading order

### Part 1 — The language (weeks 1–2)

| # | Chapter | You will be able to… |
|---|---|---|
| 00 | [Start Here](00-Start-Here.md) | install Python, run a program, use virtual environments, understand what a "backend" is |
| 01 | [Python Basics](01-Python-Basics.md) | use variables, types, if/for/while, functions |
| 02 | [Collections](02-Collections.md) | store data in lists, tuples, dicts and sets; use `collections`, `heapq`, `bisect` |
| 03 | [Strings and Text](03-Strings-Text.md) | process text, format output, handle bytes and encodings, use regular expressions |
| 04 | [Classes and OOP](04-Classes-OOP.md) | model real things with classes, dataclasses, inheritance, protocols |
| 05 | [Exceptions](05-Error-Handling.md) | handle failures properly |
| 06 | [Functions, Decorators, Generators, Type Hints](06-Functions-Decorators-Typing.md) | write flexible, reusable, typed code |
| 07 | ⭐ [Files and Streams](07-Files-Streams.md) | read and write files, JSON, CSV; process huge data with little memory |

### Part 2 — Backend core (weeks 3–5)

| # | Chapter | You will be able to… |
|---|---|---|
| 08 | ⭐ [Concurrency](08-Concurrency.md) | use threads, processes and asyncio correctly; understand the GIL |
| 09 | ⭐ [Networking and Sockets](09-Networking-Sockets.md) | build TCP/UDP servers and clients, use TLS, call APIs correctly |
| 10 | [Web Servers and REST APIs](10-Web-REST-APIs.md) | build an HTTP API with FastAPI: routing, validation, middleware |
| 11 | [Databases](11-Databases.md) | use PostgreSQL with pooling, transactions and SQLAlchemy; cache with Redis |
| 12 | [Testing](12-Testing.md) | write unit, parametrized, async, HTTP and property-based tests with pytest |
| 13 | ⭐ [Real-Time Streaming](13-Realtime-Streaming.md) | push live data with WebSockets, Server-Sent Events, gRPC streams |
| 14 | [Security](14-Security.md) | hash passwords, use JWT, encrypt data, block common attacks |

### Part 3 — Advanced and production (weeks 6–8)

| # | Chapter | You will be able to… |
|---|---|---|
| 15 | ⭐ [Python Runtime and Performance](15-Runtime-Performance.md) | explain CPython, memory, garbage collection, the GIL; profile and speed up code |
| 16 | [Reflection and Metaprogramming](16-Metaprogramming.md) | inspect objects, use descriptors and metaclasses, understand how frameworks work |
| 17 | [Design Patterns](17-Design-Patterns.md) | apply proven solutions the Python way |
| 18 | [Project Layout, Frameworks, Dependency Injection](18-Project-Layout-DI.md) | structure a real service |
| 19 | [Cloud and Observability](19-Cloud-Observability.md) | add config, logs, metrics, tracing and health checks |
| 20 | [Docker and Deployment](20-Docker-Deployment.md) | containerize and deploy a Python service |
| 21 | ⭐ [System Design Building Blocks](21-System-Design-Building-Blocks.md) | build rate limiters, circuit breakers, caches, ID generators, queues |
| 22 | [Interview Questions](22-Interview-Questions.md) | answer the most common Python backend interview questions |
| 23 | [Capstone Project](23-Capstone-Project.md) | build a complete real-time chat backend using everything above |

### Part 4 — Low-level design / machine coding (weeks 9–10)

| # | Chapter | You will be able to… |
|---|---|---|
| 24 | [LLD method and index](LLD/00-LLD-Index.md) | turn a vague problem into clean, extensible, thread-safe Python in 45–90 minutes |

The 25 solved problems are Parking Lot, Vending Machine, Elevator, ATM, Splitwise, Snake and Ladder, Tic-Tac-Toe,
Chess, Meeting Scheduler, Hotel Reservation, Car Rental, Airline, Movie Tickets, Library, Inventory, Stock
Brokerage, LRU/LFU Cache, Logger, Pub-Sub, Stack Overflow (+ Trie autocomplete), BlackJack, Cab Booking, Food
Delivery, Rate Limiter, and Task Scheduler. Each has requirements, entities, patterns, one runnable program, its real
output, design decisions, and follow-up questions.

---

## Docs that are NOT rewritten here (language-independent)

Some of the original material doesn't depend on any programming language, so it isn't repeated in this guide.
Read those PDFs directly from `../JAVA Backend Guide/My Approach to System Designs - A Comprehensive Guide/`:

| Original docs | Why skipped | Where this guide connects |
|---|---|---|
| `Introduction.pdf`, `Part 1/*.pdf` (system design principles, scaling, databases, networking, async systems, security) | high-level design (HLD) theory, identical in every language | [Chapter 21](21-System-Design-Building-Blocks.md) maps each PDF to the Python chapter that implements it |
| `Part 2/System Design Cheatsheet 1.pdf`, `Cheatsheet 2.pdf` | revision sheets, no code | — |
| `Part 3` HLD case studies (URL shortener, rate limiter, chat, payments, Twitter, Uber, YouTube…) | architecture designs, no language involved | [Chapter 21](21-System-Design-Building-Blocks.md) lists which Python building block each one uses; [Chapter 23](23-Capstone-Project.md) builds the chat system for real |
| `Part 3` LLD case studies (ATM, Elevator, Chess, BlackJack, Snake and Ladder, Car Rental, Airline, Hotel, Splitwise, Meeting Scheduler, Inventory, Logging, Stack Overflow, Online Stock Brokerage, Rate Limiter, Job Scheduling, Uber) | **not skipped**: class design depends on the language | solved in Python in [`LLD/`](LLD/00-LLD-Index.md); each file names its PDF. The PDFs still help for the scale/HLD side. |
| `Part 3` Cricinfo, LinkedIn, Facebook, Pinterest, Netflix, Zoom, and similar | product-scale HLD, no class-level exercise | read the PDFs; patterns from [Chapter 21](21-System-Design-Building-Blocks.md) apply |

---

## How to run the examples

After [Chapter 00](00-Start-Here.md) you'll have Python installed. Then, for any example:

```bash
mkdir -p ~/py-practice && cd ~/py-practice
python3 -m venv .venv            # one time: create an isolated environment
source .venv/bin/activate        # every new terminal (Windows: .venv\Scripts\activate)
# paste the example into a file, e.g. main.py
python main.py
```

Tips:
- Type the code yourself instead of copy-pasting. You'll remember it far better.
- Experiment in the interactive shell: run `python` and type expressions to see results immediately.
- The official tutorial is a great companion: <https://docs.python.org/3/tutorial/>.

---

## Glossary of words used everywhere

| Word | Meaning |
|---|---|
| **Backend** | The part of an application running on servers: it stores data, applies business rules, and answers requests from apps and websites. |
| **Server** | A program that waits for requests and sends responses. Also the machine it runs on. |
| **Client** | A program that sends requests to a server (browser, mobile app, another service). |
| **API** | "Application Programming Interface": the agreed way two programs talk to each other, e.g. "send GET /users/42 and get JSON back". |
| **HTTP** | The protocol (set of rules) browsers and APIs use to send requests and responses. |
| **JSON** | A text format for data: `{"name": "Asha", "age": 30}`. |
| **Socket** | One end of a network connection. Programs read and write bytes through sockets. |
| **TCP / UDP** | Two ways to send data over a network. TCP is reliable and ordered; UDP is fast but may lose messages. |
| **Stream** | Data that arrives piece by piece over time (a file being read, a network connection), rather than all at once. |
| **Concurrency** | Dealing with many tasks at the same time (e.g. serving 10,000 users at once). |
| **Interpreter** | The program (`python`) that reads your code and runs it. The standard one is called **CPython**. |
| **Package / library** | Reusable code you install (with `pip`) and `import`. |
| **Virtual environment** | A private folder of installed packages for one project, so projects don't conflict. |
| **Database** | A program that stores data safely and lets you query it (e.g. PostgreSQL). |
| **Latency** | How long one request takes. **Throughput**: how many requests per second you can handle. |
