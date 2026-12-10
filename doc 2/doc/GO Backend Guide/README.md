# Go Backend Engineer Guide — From Zero to Advanced

This guide teaches **backend engineering using the Go programming language**, starting from zero.

- You do **not** need to know Java, Go, or any other language.
- It covers the same topics as the *JAVA Backend Guide* next to this folder (basics, objects, multithreading,
  errors, networking, collections, strings, advanced runtime, files, reflection, databases, testing, web,
  functional programming, design patterns, security, cloud, frameworks, Docker), all taught in Go, plus Go code
  for the system design building blocks. Language-independent docs (HLD theory and case studies, LLD exercises)
  are not rewritten; see [the list below](#docs-that-are-not-rewritten-here-language-independent).
- The deepest chapters are the ones backend interviews care about most: **concurrency, sockets, streams,
  real-time communication, and runtime internals** (marked ⭐).

---

## How each chapter is written

Every chapter follows the same pattern, so you always know where you are:

1. **The idea in plain words.** What the thing is and why a backend engineer cares, often with an everyday analogy.
2. **Small code you can run.** Each example is complete and shows the output you should see.
3. **Line-by-line notes** on anything new.
4. **Common mistakes.** The traps beginners (and many professionals) fall into.
5. **Practice.** Exercises with hints and hidden solutions (click to expand).
6. **Interview check.** Short questions to test yourself.

---

## Reading order

Go in order. Each chapter only uses things explained in earlier chapters.

### Part 1 — The language (weeks 1–2)

| # | Chapter | You will be able to… |
|---|---|---|
| 00 | [Start Here](00-Start-Here.md) | install Go, run a program, understand what a "backend" is |
| 01 | [Go Basics](01-Go-Basics.md) | use variables, types, if/for/switch, functions |
| 02 | [Slices and Maps](02-Slices-Maps.md) | store lists and lookup tables of data |
| 03 | [Strings and Text](03-Strings-Text.md) | process text, format output, use regular expressions |
| 04 | [Structs, Methods, Interfaces](04-Structs-Methods-Interfaces.md) | model real things (users, orders) in code |
| 05 | [Error Handling](05-Error-Handling.md) | handle failures properly |
| 06 | [Functions, Closures, Generics](06-Functions-Generics.md) | write flexible, reusable code |
| 07 | ⭐ [Files and Streams](07-Files-Streams.md) | read and write files, JSON, CSV; process huge data with little memory |

### Part 2 — Backend core (weeks 3–5)

| # | Chapter | You will be able to… |
|---|---|---|
| 08 | ⭐ [Concurrency](08-Concurrency.md) | run many tasks at once safely (goroutines, channels, locks, context) |
| 09 | ⭐ [Networking and Sockets](09-Networking-Sockets.md) | build TCP/UDP servers and clients, use TLS, call APIs correctly |
| 10 | [Web Servers and REST APIs](10-Web-REST-APIs.md) | build an HTTP API with routing, middleware and JSON |
| 11 | [Databases](11-Databases.md) | use SQL databases with pooling and transactions |
| 12 | [Testing](12-Testing.md) | write unit, table, HTTP, benchmark and fuzz tests |
| 13 | ⭐ [Real-Time Streaming](13-Realtime-Streaming.md) | push live data with WebSockets, Server-Sent Events and gRPC streams |
| 14 | [Security](14-Security.md) | hash passwords, use JWT, encrypt data, block common attacks |

### Part 3 — Advanced and production (weeks 6–8)

| # | Chapter | You will be able to… |
|---|---|---|
| 15 | ⭐ [Go Runtime and Performance](15-Runtime-Performance.md) | explain the scheduler, memory and garbage collector; profile and speed up code |
| 16 | [Reflection, Tags, Code Generation](16-Reflection-Codegen.md) | understand how libraries read struct tags; generate code |
| 17 | [Design Patterns](17-Design-Patterns.md) | apply proven solutions the Go way |
| 18 | [Project Layout, Frameworks, Dependency Injection](18-Project-Layout-DI.md) | structure a real service |
| 19 | [Cloud and Observability](19-Cloud-Observability.md) | add config, logs, metrics, tracing and health checks |
| 20 | [Docker and Deployment](20-Docker-Deployment.md) | containerize and deploy a Go service |
| 21 | ⭐ [System Design Building Blocks](21-System-Design-Building-Blocks.md) | build rate limiters, circuit breakers, caches, ID generators, queues |
| 22 | [Interview Questions](22-Interview-Questions.md) | answer the most common Go backend interview questions |
| 23 | [Capstone Project](23-Capstone-Project.md) | build a complete real-time chat backend using everything above |

---

## Docs that are NOT rewritten here (language-independent)

Some of the original material doesn't depend on any programming language, so it isn't repeated in this guide.
Read those PDFs directly from `../JAVA Backend Guide/My Approach to System Designs - A Comprehensive Guide/`:

| Original docs | Why skipped | Where this guide connects |
|---|---|---|
| `Introduction.pdf`, `Part 1/*.pdf` (system design principles, scaling, databases, networking, async systems, security) | high-level design (HLD) theory, identical in every language | [Chapter 21](21-System-Design-Building-Blocks.md) maps each PDF to the Go chapter that implements it |
| `Part 2/System Design Cheatsheet 1.pdf`, `Cheatsheet 2.pdf` | revision sheets, no code | — |
| `Part 3` HLD case studies (URL shortener, rate limiter, chat, payments, Twitter, Uber, YouTube…) | architecture designs, no language involved | [Chapter 21](21-System-Design-Building-Blocks.md) lists which Go building block each one uses; [Chapter 23](23-Capstone-Project.md) builds the chat system for real |
| `Part 3` LLD case studies (ATM, Elevator, Chess, BlackJack, Snake and Ladder, Car Rental, Airline, Splitwise, Meeting Scheduler, Cricinfo, Inventory, Stack Overflow, LinkedIn, Facebook, Online Stock Brokerage) | object-oriented class-design exercises | skipped; the list is in [Chapter 21](21-System-Design-Building-Blocks.md) |

Everything that *is* language-specific (syntax, collections, concurrency, I/O, networking, databases, testing,
web, security, runtime, patterns, frameworks, Docker) is fully covered in Go in the chapters above.

---

## How to run the examples

After finishing [Chapter 00](00-Start-Here.md) you'll have Go installed. Then, for any example:

```bash
mkdir -p ~/go-practice/hello && cd ~/go-practice/hello
go mod init hello          # one time per folder
# paste the example into a file called main.go
go run .                   # compile and run
go run -race .             # same, but also detects concurrency bugs (use this from Chapter 08 on)
```

Tips:
- Type the code yourself instead of copy-pasting. You'll remember it far better.
- Change things and break them on purpose. Read the error messages; Go's errors are usually very clear.
- The official interactive tour is a great companion: <https://go.dev/tour>.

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
| **Goroutine** | Go's lightweight way to run a function concurrently. |
| **Database** | A program that stores data safely and lets you query it (e.g. PostgreSQL). |
| **Compile** | Translate your source code into a program the computer can run. |
| **Library / package** | Reusable code written by someone else (or you) that you import. |
| **Latency** | How long one request takes. **Throughput**: how many requests per second you can handle. |
