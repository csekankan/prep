# Chapter 15 ⭐ — The Go Runtime and Performance

## What you'll learn
- What the Go **runtime** is and what it does for you
- The **scheduler** (G, M, P): how goroutines run on CPU cores
- **Stack vs heap**, escape analysis
- The **garbage collector** and its two settings: `GOGC`, `GOMEMLIMIT`
- Memory leaks in a garbage-collected language
- **Profiling** with pprof and the execution tracer
- Practical optimizations: fewer allocations, `sync.Pool`, struct layout
- Go in containers: CPU and memory limits

---

## 1. What is the runtime?

When you `go build`, your program is compiled to machine code **plus** a built-in support system, the **runtime**,
which provides:
- the **scheduler** that runs goroutines,
- the **memory allocator**,
- the **garbage collector (GC)** that frees memory you no longer use,
- the **netpoller** for efficient networking (Chapter 09),
- timers, stack management and profiling hooks.

There's no separate virtual machine to install, and programs start in milliseconds.

---

## 2. The scheduler: G, M, P ⭐

Three kinds of things:
- **G** — a goroutine (its stack and where it is in its code).
- **M** — "machine": a real operating-system thread.
- **P** — "processor": a slot that allows an M to run Go code. There are `GOMAXPROCS` Ps (default = number of CPU cores).
  Each P has a **local queue** of runnable goroutines.

```
           global queue  [G G]
                │
 P0 [G G G]   P1 [G G]   P2 [G]   P3 [ ]     ← local queues (one per core)
  │            │          │        │
  M0           M1         M2       M3        ← OS threads actually running on CPU cores
```

How it behaves:
1. `go f()` puts the new goroutine on the current P's local queue.
2. Each M takes goroutines from its P's queue and runs them.
3. If a P's queue is empty, it checks the global queue and the netpoller, then **steals** half of another P's queue
   ("work stealing"), so all cores stay busy.
4. **Network wait**: the goroutine is parked on the netpoller and the thread runs other goroutines (no thread is blocked).
5. **Blocking system call** (e.g. some file operations): the thread really blocks, so the runtime hands its P to
   another thread so the other goroutines keep running. That's why a Go program can have more threads than `GOMAXPROCS`.
6. **Preemption**: a goroutine running a long loop gets interrupted after about 10 ms so others get a turn.

Analogy: P = a cash counter, M = a cashier, G = a customer. Customers waiting for a card machine step aside
(parked) so the cashier can serve the next one. Idle counters take customers from busy queues.

Peek at it: `GODEBUG=schedtrace=1000 ./app` prints scheduler stats every second.

---

## 3. Stack vs heap, and escape analysis ⭐

Programs keep data in two places:
- **Stack**: each goroutine's private scratch space. Allocating is nearly free and memory is reclaimed automatically when the function returns.
- **Heap**: shared memory that lives until the garbage collector frees it. Allocating costs more, and every heap object is extra work for the GC.

You don't choose; the compiler decides with **escape analysis**: "does this value outlive the function or get shared?"

```go
func sum(nums []int) int {
	total := 0 // stays on the stack: only used here
	for _, n := range nums {
		total += n
	}
	return total
}

func newUser(name string) *User {
	u := User{Name: name} // "escapes" to the heap: we return its address, so it outlives the function
	return &u
}
```

See the compiler's decisions:

```bash
go build -gcflags='-m' .
# ./main.go:12:2: moved to heap: u
```

Common reasons values escape: returning pointers, storing them in global variables, maps, slices or channels, passing
them as `any`/interfaces (`fmt.Println(x)` often causes an allocation), and closures capturing variables.

Goroutine stacks start at a few KB and **grow automatically** (copied into a bigger space) when needed. That's why
goroutines are cheap.

**Fewer heap allocations = less GC work = faster programs.** This is the #1 Go performance lever.

---

## 4. The garbage collector ⭐

The GC finds heap objects your program can no longer reach and frees them.

Go's GC is **concurrent**: it runs *alongside* your goroutines, with stop-the-world pauses typically under
1 millisecond. It uses a **tri-color mark-and-sweep** algorithm:
1. Briefly pause, and turn on a "write barrier" (tracks pointer changes while marking runs).
2. **Mark**, concurrently: start from the "roots" (global variables, goroutine stacks) and follow every pointer.
   Objects are white (not yet seen), grey (seen, children not yet checked) or black (done).
3. Briefly pause to finish marking.
4. **Sweep**, concurrently: free everything still white.

If your code allocates very fast while the GC is marking, the runtime makes those goroutines help with marking
("mark assist"). That shows up as slower requests.

### The two settings

**`GOGC`** (default 100): start the next GC when the heap has grown 100% since the last collection.
If 200 MB was live after the last GC, the next one starts around 400 MB.
- `GOGC=200`: fewer GCs, less CPU, more memory.
- `GOGC=50`: more GCs, less memory, more CPU.

**`GOMEMLIMIT`** (soft memory limit): the GC works harder as memory approaches this value.
In containers, set it to about 90% of the memory limit so the GC tries hard before the operating system kills your
process for using too much memory (OOM kill):

```yaml
# Kubernetes container with a 1 GiB limit
env:
  - name: GOMEMLIMIT
    value: "900MiB"
```

Watch GC activity: `GODEBUG=gctrace=1 ./app` prints one line per collection (heap sizes, pause times, CPU used).

---

## 5. Memory leaks in a garbage-collected language

The GC only frees memory that's **unreachable**. If something still references it, it stays. Common leaks:

| Leak | Example | Fix |
|---|---|---|
| Goroutine leak | a goroutine blocked forever on a channel | always give goroutines an exit (Chapter 08) |
| Unbounded map/cache | caching every user forever | LRU/TTL eviction |
| Sub-slice of a huge slice | keeping `big[:10]` keeps all of `big` alive | `slices.Clone` |
| `time.Ticker` never stopped | `defer t.Stop()` forgotten | stop tickers |
| Unclosed response bodies/files/rows | `resp.Body` never closed | `defer Close()` |
| Global slices that only grow | listeners never removed | unsubscribe / cap size |

Symptoms: memory grows steadily over hours or days, and the goroutine count keeps rising. Track
`runtime.NumGoroutine()` and memory in your metrics (Chapter 19).

---

## 6. Profiling with pprof ⭐

**Never guess what's slow; measure.** `pprof` shows exactly where CPU time and memory go.

Add the profiling endpoints to a service:

```go
import _ "net/http/pprof" // registers /debug/pprof/ handlers

func main() {
	go func() {
		// separate port, bound to localhost: never expose this publicly
		log.Println(http.ListenAndServe("127.0.0.1:6060", nil))
	}()
	// ... the rest of your app
}
```

Then, while the app is under load:

```bash
# CPU: where is time spent? (records 30 seconds, then opens a web UI with a flame graph)
go tool pprof -http=:8081 "http://localhost:6060/debug/pprof/profile?seconds=30"

# Memory: what is using memory right now?
go tool pprof -http=:8081 http://localhost:6060/debug/pprof/heap

# Who allocates the most (causes GC pressure)?
go tool pprof -sample_index=alloc_space -http=:8081 http://localhost:6060/debug/pprof/heap

# All goroutines and where they're stuck (find leaks and deadlocks)
curl "http://localhost:6060/debug/pprof/goroutine?debug=2"
```

**Reading a flame graph:** each box is a function; wider = more time. Look for wide boxes that belong to *your*
code. In the text view, `flat` = time in the function itself, `cum` = including the functions it calls.

Profiling from a benchmark:

```bash
go test -bench=BenchmarkParse -cpuprofile=cpu.out -memprofile=mem.out
go tool pprof -http=:8081 cpu.out
```

### The execution tracer

pprof says *where* time goes; the tracer says *when* and *why waiting* happens: scheduling delays, GC pauses,
blocking on network or locks. Use it when latency is high but CPU usage is low.

```bash
curl -o trace.out "http://localhost:6060/debug/pprof/trace?seconds=5"
go tool trace trace.out
```

---

## 7. Practical optimizations

Always: measure → change one thing → measure again (`benchstat` compares benchmark runs statistically).

### Preallocate

```go
out := make([]Result, 0, len(input)) // one allocation instead of many re-growths
m := make(map[string]int, expectedSize)
```

### Reuse buffers with `sync.Pool`

```go
var bufPool = sync.Pool{New: func() any { return new(bytes.Buffer) }}

func render(v any) []byte {
	buf := bufPool.Get().(*bytes.Buffer)
	buf.Reset()
	defer bufPool.Put(buf)
	json.NewEncoder(buf).Encode(v)
	return bytes.Clone(buf.Bytes()) // copy out: the buffer will be reused by someone else
}
```

The pool may drop objects at any GC; it's a cache, not storage.

### Avoid needless conversions and formatting in hot paths

```go
// slower: allocates a string
s := fmt.Sprintf("%d", n)
// faster:
s = strconv.Itoa(n)
// fastest when building a []byte: append directly
buf = strconv.AppendInt(buf, int64(n), 10)
```

Use `strings.Builder` (Chapter 03) and the `bytes` package to avoid `[]byte` ↔ `string` copies.

### Struct field order (padding)

The CPU wants fields aligned in memory, so the compiler inserts padding:

```go
type Bad struct { // 24 bytes
	a bool  // 1 byte + 7 padding
	b int64 // 8
	c bool  // 1 + 7 padding
}
type Good struct { // 16 bytes
	b int64
	a bool
	c bool
}
```

This matters when you hold millions of them.

### Other tips
- Pass small structs by value; a pointer may force a heap allocation.
- Batch work: one database query for 100 items beats 100 queries; buffered I/O beats many small writes.
- Concurrency isn't free. For small inputs, a plain loop beats spawning goroutines.
- **Profile-guided optimization (PGO)**: save a production CPU profile as `default.pgo` in your main package, and `go build` uses it automatically for about 2–14% faster code.

---

## 8. Go in containers ⭐

- **CPU**: before Go 1.25, Go saw the machine's total cores, not the container's CPU limit. A pod limited to 2 CPUs
  on a 64-core node ran 64 Ps, causing throttling and latency spikes. Fixes: Go 1.25+ (container-aware by default), or
  `import _ "go.uber.org/automaxprocs"`.
- **Memory**: set `GOMEMLIMIT` to about 90% of the container limit.
- Build small static binaries: `CGO_ENABLED=0 go build -ldflags="-s -w"` (Chapter 20).

---

## 9. Benchmarks recap

```go
func BenchmarkRender(b *testing.B) {
	v := sampleData()
	b.ReportAllocs()
	for b.Loop() {
		render(v)
	}
}
```

```bash
go test -bench=Render -benchmem -count=10 > old.txt
# ... make your change ...
go test -bench=Render -benchmem -count=10 > new.txt
benchstat old.txt new.txt   # go install golang.org/x/perf/cmd/benchstat@latest
```

---

## 10. Other runtime knowledge interviewers ask about

- **`runtime.GOMAXPROCS(0)`** returns the current number of Ps.
- **`runtime.NumGoroutine()`**: put it in your metrics.
- **`runtime.LockOSThread()`** pins a goroutine to its thread (needed by some C libraries).
- **cgo** (calling C code) costs about tens of nanoseconds per call and complicates builds and cross-compiling. Avoid it unless necessary.
- **`unsafe`** bypasses type safety; libraries use it for extreme performance. Avoid it in application code.
- **Build info**: inject the version at build time with `-ldflags "-X main.version=1.2.3"`; read module info with `runtime/debug.ReadBuildInfo()`.

---

## Common mistakes

| Mistake | Fix |
|---|---|
| Optimizing without profiling | pprof first |
| Exposing `/debug/pprof` publicly | bind to localhost or an internal port |
| Huge allocation rate in hot paths | preallocate, pool, avoid `fmt` in loops |
| No `GOMEMLIMIT` in containers | set it to ~90% of the limit |
| Wrong `GOMAXPROCS` in containers | Go 1.25+ or automaxprocs |
| Treating `sync.Pool` as storage | it's a cache that the GC may clear |

---

## Practice

1. Write a function that builds a big JSON response. Benchmark it, profile its allocations, cut them in half, and prove it with `benchstat`.
2. Create a goroutine leak on purpose in an HTTP handler, load-test it (e.g. with the `hey` tool), and find the leak with `/debug/pprof/goroutine`.
3. Run a program with `GODEBUG=gctrace=1` under `GOGC=50`, `100` and `400`, and compare GC frequency and memory.
4. Use `go build -gcflags=-m` on your Chapter 10 API and find three values that escape to the heap. Explain why.
5. Reorder the fields of a struct to make it smaller, and verify with `unsafe.Sizeof`.

---

## Interview check
- Explain G, M and P. What is work stealing?
- What happens when a goroutine makes a blocking system call? A network call?
- Stack vs heap? What is escape analysis?
- How does Go's GC work? What do `GOGC` and `GOMEMLIMIT` do?
- How can a Go program leak memory?
- How would you investigate high CPU? High memory? High latency with low CPU?
- What's special about running Go in containers?
