# Chapter 08 ⭐ — Concurrency: Doing Many Things at Once

## What you'll learn
- Concurrency vs parallelism; processes, threads and goroutines
- Starting goroutines and waiting for them (`sync.WaitGroup`)
- **Race conditions**, and protecting shared data with **mutexes** and **atomics**
- **Channels**: safely passing data between goroutines
- `select`, timeouts, and **context** for cancellation
- Real patterns: producer–consumer, worker pools, fan-out/fan-in, pipelines, semaphores, errgroup
- Deadlock, livelock, starvation, goroutine leaks, and how to avoid them
- Scheduling, rate limiting, parallel computation

This is the most important chapter for backend interviews. A server is fundamentally concurrent:
10,000 users send requests *at the same time*, and the server must handle them all correctly.

---

## 1. Core ideas

### Concurrency vs parallelism

- **Concurrency**: *dealing with* many tasks at once. One chef switches between chopping, stirring, and plating.
- **Parallelism**: *doing* many tasks at the exact same instant. Several chefs each work on a dish simultaneously.

Concurrency is about structure; parallelism is about execution. With multiple CPU cores, Go runs concurrent
code in parallel automatically.

### Process, thread, goroutine

| | What it is | Cost |
|---|---|---|
| **Process** | a running program with its own memory | heavy |
| **OS thread** | a path of execution inside a process, scheduled by the operating system; threads share the process's memory | ~1 MB of memory each; thousands is a lot |
| **Goroutine** | Go's lightweight thread, scheduled by the Go runtime onto a few OS threads | starts at a few KB; **100,000+ is normal** |

When a goroutine waits (for the network, a timer, a channel), Go parks it and runs another goroutine on the same OS
thread. Chapter 15 explains this scheduler in depth.

---

## 2. Starting goroutines

Put `go` in front of a function call and it runs concurrently:

```go
package main

import (
	"fmt"
	"time"
)

func sendEmail(to string) {
	time.Sleep(100 * time.Millisecond) // pretend this is slow
	fmt.Println("email sent to", to)
}

func main() {
	go sendEmail("asha")
	go sendEmail("ravi")
	fmt.Println("main continues immediately")
	time.Sleep(200 * time.Millisecond) // BAD way to wait — see WaitGroup below
}
```

Possible output (order may vary each run; that's concurrency):

```
main continues immediately
email sent to ravi
email sent to asha
```

**When `main` returns, the program exits and all goroutines are killed**, finished or not.

### Waiting properly: `sync.WaitGroup`

A WaitGroup is a counter: `Add` increases it, `Done` decreases it, `Wait` blocks until it reaches zero.

```go
package main

import (
	"fmt"
	"sync"
	"time"
)

func main() {
	users := []string{"asha", "ravi", "meera"}
	var wg sync.WaitGroup

	for _, u := range users {
		wg.Add(1) // BEFORE starting the goroutine
		go func() {
			defer wg.Done() // when this goroutine finishes
			time.Sleep(50 * time.Millisecond)
			fmt.Println("email sent to", u)
		}()
	}

	wg.Wait() // block until all 3 are done
	fmt.Println("all emails sent")
}
```

`go func() { ... }()` starts an anonymous function as a goroutine; the final `()` calls it.

---

## 3. Race conditions: the #1 concurrency bug ⭐

A **race condition** happens when goroutines access the same data at the same time and at least one of them writes.
The result depends on timing, so it's random and hard to reproduce.

```go
package main

import (
	"fmt"
	"sync"
)

func main() {
	counter := 0
	var wg sync.WaitGroup
	for range 1000 {
		wg.Add(1)
		go func() {
			defer wg.Done()
			counter++ // NOT safe: read, add, write can interleave between goroutines
		}()
	}
	wg.Wait()
	fmt.Println(counter) // often less than 1000!
}
```

Why? `counter++` is really three steps: read the value, add one, write it back. Two goroutines can both read 41,
both write 42, and one increment is lost.

Imagine a bank balance instead of a counter, and you see why this matters.

### Find races automatically

```bash
go run -race .
```

The race detector prints `WARNING: DATA RACE` with the exact lines involved. **Always use `-race` while learning and in tests.**

### Fix 1: a mutex (a lock)

A **mutex** ("mutual exclusion") lets only one goroutine at a time into a section of code.
Analogy: a single bathroom key. Whoever holds the key goes in; everyone else waits.

```go
var mu sync.Mutex
counter := 0
// inside each goroutine:
mu.Lock()
counter++
mu.Unlock()
```

Typically the lock lives inside the struct it protects:

```go
type Wallet struct {
	mu      sync.Mutex
	balance int64
}

func (w *Wallet) Withdraw(amount int64) error {
	w.mu.Lock()
	defer w.mu.Unlock() // unlock even if we return early
	if w.balance < amount {
		return fmt.Errorf("insufficient funds")
	}
	w.balance -= amount
	return nil
}
```

**`sync.RWMutex`** allows many readers at once but only one writer, which is useful for caches read far more often than they're written:

```go
type Cache struct {
	mu   sync.RWMutex
	data map[string]string
}

func (c *Cache) Get(k string) (string, bool) {
	c.mu.RLock() // shared read lock
	defer c.mu.RUnlock()
	v, ok := c.data[k]
	return v, ok
}

func (c *Cache) Set(k, v string) {
	c.mu.Lock() // exclusive write lock
	defer c.mu.Unlock()
	c.data[k] = v
}
```

Mutex rules:
- Keep locked sections **short**. Never do slow work (network calls, file I/O) while holding a lock.
- A Go mutex is **not reentrant**: locking it twice in the same goroutine freezes forever.
- Never copy a struct containing a mutex; use pointers.
- **Maps are not safe for concurrent writes.** Two goroutines writing to the same map crash the program
  (`fatal error: concurrent map writes`). Protect maps with a mutex.

### Fix 2: atomic operations

For simple counters and flags, `sync/atomic` performs the read-modify-write as one indivisible CPU instruction:

```go
var requests atomic.Int64
requests.Add(1)          // safe from any goroutine
fmt.Println(requests.Load())

var ready atomic.Bool
ready.Store(true)
```

---

## 4. Channels: passing data between goroutines ⭐

> Go proverb: *"Don't communicate by sharing memory; share memory by communicating."*

A **channel** is a typed pipe that goroutines use to send values to each other.
Analogy: a conveyor belt between two workers.

```go
ch := make(chan string)    // unbuffered channel of strings
go func() { ch <- "hello" }() // send (arrow points INTO the channel)
msg := <-ch                    // receive (arrow points OUT of the channel)
fmt.Println(msg)
```

### Unbuffered vs buffered

- **Unbuffered** `make(chan T)`: the sender waits until a receiver takes the value. A direct hand-off,
  so the two goroutines synchronize.
- **Buffered** `make(chan T, 100)`: a queue with 100 slots. The sender only waits when the queue is full;
  the receiver waits when it's empty.

### Closing and ranging

The sender calls `close(ch)` to say "no more values". Receivers can loop until then:

```go
package main

import "fmt"

func main() {
	jobs := make(chan int, 5)

	go func() {
		for i := 1; i <= 5; i++ {
			jobs <- i
		}
		close(jobs) // done sending
	}()

	for j := range jobs { // stops automatically after close + empty
		fmt.Println("processing job", j)
	}
}
```

You can check whether a channel is closed: `v, ok := <-ch` (ok is false when closed and empty).

### Channel rules (memorize this table) ⭐

| Action | on a `nil` channel | on an open channel | on a closed channel |
|---|---|---|---|
| send `ch <- v` | blocks forever | waits for a receiver or buffer space | **panic** |
| receive `<-ch` | blocks forever | waits for a value | returns zero value immediately, `ok=false` |
| `close(ch)` | **panic** | works | **panic** |

Who closes? **Only the sender, and only once.** Receivers never close.

Direction-restricted channel types document intent, and the compiler enforces them:

```go
func producer(out chan<- int) { /* can only send */ }
func consumer(in <-chan int)  { /* can only receive */ }
```

---

## 5. `select`: waiting on several channels at once

`select` waits until one of several channel operations can proceed:

```go
select {
case msg := <-messages:
	fmt.Println("got", msg)
case <-time.After(2 * time.Second):
	fmt.Println("timeout: nothing arrived in 2s")
}
```

Non-blocking send (drop work instead of waiting when overloaded):

```go
select {
case queue <- job:
	// queued
default:
	fmt.Println("queue full, rejecting job") // runs immediately if the send can't happen
}
```

If several cases are ready at once, `select` picks one at random.

---

## 6. `context`: cancellation and timeouts ⭐

Real problem: a user requests a report, then closes the browser. Your server is still running three database
queries for nobody. Or a downstream service hangs and your request waits forever.

A **`context.Context`** carries a cancellation signal and optional deadline through your code.
Every function that does I/O takes `ctx` as its **first parameter**.

```go
package main

import (
	"context"
	"fmt"
	"time"
)

func slowQuery(ctx context.Context) (string, error) {
	select {
	case <-time.After(3 * time.Second): // pretend the DB takes 3s
		return "result", nil
	case <-ctx.Done(): // cancelled or deadline passed
		return "", ctx.Err()
	}
}

func main() {
	ctx, cancel := context.WithTimeout(context.Background(), 1*time.Second)
	defer cancel() // always release the context's resources

	res, err := slowQuery(ctx)
	fmt.Println(res, err) // "" context deadline exceeded
}
```

| Function | Creates a context that… |
|---|---|
| `context.Background()` | never cancels (the root, used in `main`) |
| `context.WithCancel(parent)` | cancels when you call `cancel()` |
| `context.WithTimeout(parent, d)` | cancels after duration `d` |
| `context.WithDeadline(parent, t)` | cancels at time `t` |
| `context.WithValue(parent, k, v)` | carries a request-scoped value (request ID, user ID) |

Cancellation flows **down**: cancelling a parent cancels all its children. In an HTTP server, `r.Context()` is
cancelled automatically when the client disconnects.

A background loop that stops cleanly:

```go
func worker(ctx context.Context) {
	ticker := time.NewTicker(time.Second)
	defer ticker.Stop()
	for {
		select {
		case <-ctx.Done():
			fmt.Println("worker stopping:", ctx.Err())
			return
		case <-ticker.C:
			fmt.Println("doing periodic work")
		}
	}
}
```

---

## 7. Pattern: producer–consumer with backpressure

Producers create work; consumers process it. A **buffered channel** sits between them.
When consumers fall behind, the buffer fills and producers automatically wait. That's **backpressure**:
the system slows down instead of running out of memory.

```go
package main

import (
	"fmt"
	"sync"
)

type Order struct{ ID int }

func main() {
	orders := make(chan Order, 10) // at most 10 waiting orders

	go func() { // producer
		defer close(orders)
		for i := 1; i <= 20; i++ {
			orders <- Order{ID: i} // blocks when 10 are waiting
		}
	}()

	var wg sync.WaitGroup
	for w := 1; w <= 3; w++ { // 3 consumers
		wg.Add(1)
		go func() {
			defer wg.Done()
			for o := range orders {
				fmt.Printf("worker %d handled order %d\n", w, o.ID)
			}
		}()
	}
	wg.Wait()
}
```

---

## 8. Pattern: worker pool ⭐

Starting one goroutine per task is fine for thousands of light tasks. But if each task hits a database that allows
only 20 connections, you want **exactly N workers** pulling from a job queue.

```go
package main

import (
	"context"
	"fmt"
	"sync"
	"time"
)

type Job struct{ ID int }
type Result struct {
	JobID int
	Value string
	Err   error
}

func runPool(ctx context.Context, workers int, jobs []Job) []Result {
	jobCh := make(chan Job)
	resCh := make(chan Result)

	var wg sync.WaitGroup
	for range workers {
		wg.Add(1)
		go func() {
			defer wg.Done()
			for j := range jobCh {
				select {
				case <-ctx.Done():
					resCh <- Result{JobID: j.ID, Err: ctx.Err()}
				case <-time.After(50 * time.Millisecond): // simulated work
					resCh <- Result{JobID: j.ID, Value: fmt.Sprintf("report-%d", j.ID)}
				}
			}
		}()
	}

	go func() { // feed jobs, then signal no more
		defer close(jobCh)
		for _, j := range jobs {
			jobCh <- j
		}
	}()

	go func() { // close results once every worker has finished
		wg.Wait()
		close(resCh)
	}()

	var results []Result
	for r := range resCh { // results arrive in completion order
		results = append(results, r)
	}
	return results
}

func main() {
	ctx, cancel := context.WithTimeout(context.Background(), 2*time.Second)
	defer cancel()
	jobs := make([]Job, 10)
	for i := range jobs {
		jobs[i] = Job{ID: i}
	}
	for _, r := range runPool(ctx, 3, jobs) {
		fmt.Println(r.JobID, r.Value, r.Err)
	}
}
```

**How many workers?**
- CPU-heavy work (image resizing, hashing): about the number of CPU cores (`runtime.NumCPU()`).
- Waiting-heavy work (network, DB): more workers, but limited by what the downstream system can handle.

---

## 9. Pattern: fan-out with errgroup (run calls in parallel, fail fast)

A dashboard needs the user, their orders and their balance from three services. Calling them one after another takes
the *sum* of the times; in parallel it takes the *slowest* one. The `errgroup` package (`golang.org/x/sync/errgroup`)
runs functions concurrently, returns the first error, and cancels the rest:

```go
import "golang.org/x/sync/errgroup"

func loadDashboard(ctx context.Context, userID string) (*Dashboard, error) {
	g, ctx := errgroup.WithContext(ctx) // ctx is cancelled if any call fails
	var d Dashboard

	g.Go(func() error {
		var err error
		d.User, err = fetchUser(ctx, userID)
		return err
	})
	g.Go(func() error {
		var err error
		d.Orders, err = fetchOrders(ctx, userID)
		return err
	})
	g.Go(func() error {
		var err error
		d.Balance, err = fetchBalance(ctx, userID)
		return err
	})

	if err := g.Wait(); err != nil {
		return nil, err
	}
	return &d, nil
}
```

Each goroutine writes a different field, so there's no race. Limit parallelism over many items with `g.SetLimit(10)`.

---

## 10. Pattern: semaphore (limit how many run at once)

A buffered channel makes a simple **semaphore**: a counter of available permits.

```go
sem := make(chan struct{}, 5) // 5 permits
var wg sync.WaitGroup
for _, url := range urls {
	wg.Add(1)
	go func() {
		defer wg.Done()
		sem <- struct{}{}        // take a permit (waits if 5 are busy)
		defer func() { <-sem }() // give it back
		download(url)
	}()
}
wg.Wait()
```

---

## 11. Pattern: pipeline (assembly line)

Each stage is a goroutine that reads from one channel and writes to the next:

```go
func generate(nums ...int) <-chan int {
	out := make(chan int)
	go func() {
		defer close(out)
		for _, n := range nums {
			out <- n
		}
	}()
	return out
}

func square(in <-chan int) <-chan int {
	out := make(chan int)
	go func() {
		defer close(out)
		for n := range in {
			out <- n * n
		}
	}()
	return out
}

// for v := range square(square(generate(1, 2, 3))) { fmt.Println(v) } // 1 16 81
```

**Fan-out** = several goroutines read from the same channel (share the work).
**Fan-in** = merge several channels into one (collect results). In production pipelines, every stage also watches
`ctx.Done()` so the whole pipeline can be cancelled.

---

## 12. Other `sync` tools

### `sync.Once`: run something exactly once (lazy initialization)

```go
var (
	once   sync.Once
	config *Config
)

func GetConfig() *Config {
	once.Do(func() { config = loadConfig() }) // safe even if 100 goroutines call at once
	return config
}

// Shorter (Go 1.21+):
var getConfig = sync.OnceValue(loadConfig)
```

### `sync.Map`

A concurrent map for special cases (keys written once, read many times). Usually a regular map plus a mutex is
simpler and just as fast.

### `sync.Cond`

Lets goroutines wait for a condition and be woken by `Signal`/`Broadcast`. Rarely needed; channels are usually clearer.

---

## 13. When things go wrong ⭐

### Deadlock: everyone waits forever

Classic example: transferring money between two accounts, each with its own lock.

- Goroutine 1: transfer A→B locks A, then tries to lock B.
- Goroutine 2: transfer B→A locks B, then tries to lock A.
- Each holds what the other needs, so both wait forever.

**Fix: always lock in the same global order** (for example by account ID):

```go
type Account struct {
	ID      int
	mu      sync.Mutex
	Balance int64
}

func Transfer(from, to *Account, amount int64) error {
	first, second := from, to
	if to.ID < from.ID { // lock the lower ID first, always
		first, second = to, from
	}
	first.mu.Lock()
	defer first.mu.Unlock()
	second.mu.Lock()
	defer second.mu.Unlock()

	if from.Balance < amount {
		return fmt.Errorf("insufficient funds")
	}
	from.Balance -= amount
	to.Balance += amount
	return nil
}
```

If *every* goroutine is stuck, Go detects it and crashes with `fatal error: all goroutines are asleep - deadlock!`.
If only some are stuck, it can't tell, so you diagnose with a goroutine dump (Chapter 15).

### Livelock

Goroutines keep reacting to each other but make no progress, like two people in a corridor who keep stepping
aside in the same direction. Fix: add **random delays (jitter)** before retrying.

### Starvation

One goroutine never gets its turn because others always grab the resource first (for example a lock held for a long time).
Fix: shorter locked sections, fair queues (channels serve waiters in order).

### Goroutine leaks: the most common real-world Go bug

A goroutine that blocks forever never finishes, and its memory is never freed. Thousands of leaked goroutines
eventually crash the server.

```go
// LEAK: if the caller gives up (timeout) and stops listening, the goroutine waits forever on send
func fetch() <-chan string {
	ch := make(chan string)
	go func() { ch <- slowCall() }()
	return ch
}

// FIX: give the channel room for the one result, so the send never blocks
func fetchFixed() <-chan string {
	ch := make(chan string, 1)
	go func() { ch <- slowCall() }()
	return ch
}
```

Rule: **every goroutine you start must have a clear way to finish**: its input channel closes, its context is
cancelled, or its send can't block.

---

## 14. Coordination recipes

### Wait for N things before starting ("countdown latch")

```go
var ready sync.WaitGroup
for _, svc := range []string{"db", "cache", "queue"} {
	ready.Add(1)
	go func() {
		defer ready.Done()
		connect(svc)
	}()
}
ready.Wait()
fmt.Println("all dependencies ready, starting server")
```

### Release many goroutines at the same moment

```go
start := make(chan struct{})
for range 10 {
	go func() {
		<-start // everyone waits here
		hitTheAPI()
	}()
}
close(start) // closing a channel wakes ALL receivers at once
```

### First response wins

Ask three replicas and use whichever answers first:

```go
func firstResponse(ctx context.Context, replicas []string) string {
	ctx, cancel := context.WithCancel(ctx)
	defer cancel() // tell the slower ones to stop
	ch := make(chan string, len(replicas)) // buffered so losers don't leak
	for _, r := range replicas {
		go func() { ch <- query(ctx, r) }()
	}
	return <-ch
}
```

### Avoid duplicate work: singleflight

When 1,000 requests ask for the same uncached item at once, only one should hit the database.
`golang.org/x/sync/singleflight` merges concurrent calls with the same key:

```go
var group singleflight.Group

func getProduct(id string) (any, error) {
	v, err, _ := group.Do(id, func() (any, error) {
		return loadFromDB(id) // runs once per key at a time; everyone shares the result
	})
	return v, err
}
```

---

## 15. Timers, tickers and rate limiting

```go
// Run every minute until cancelled
ticker := time.NewTicker(time.Minute)
defer ticker.Stop() // forgetting Stop leaks resources
for {
	select {
	case <-ticker.C:
		cleanupExpiredSessions()
	case <-ctx.Done():
		return
	}
}

// Run once after a delay
timer := time.AfterFunc(30*time.Second, sendReminder)
timer.Stop() // cancel if no longer needed
```

**Rate limiting** (at most N operations per second) with `golang.org/x/time/rate`:

```go
limiter := rate.NewLimiter(10, 5) // 10 per second, bursts of up to 5
for _, req := range requests {
	if err := limiter.Wait(ctx); err != nil { // waits for permission
		return err
	}
	callAPI(req)
}
```

---

## 16. Parallel computation (using all CPU cores)

Split the data into chunks; each goroutine handles one chunk and writes to **its own slot**, so no locking is needed:

```go
func parallelSum(nums []int) int {
	workers := runtime.NumCPU()
	chunk := (len(nums) + workers - 1) / workers
	partial := make([]int, workers) // one result slot per worker

	var wg sync.WaitGroup
	for w := range workers {
		lo := w * chunk
		hi := min(lo+chunk, len(nums))
		if lo >= hi {
			break
		}
		wg.Add(1)
		go func() {
			defer wg.Done()
			sum := 0
			for _, n := range nums[lo:hi] {
				sum += n
			}
			partial[w] = sum
		}()
	}
	wg.Wait()

	total := 0
	for _, p := range partial {
		total += p
	}
	return total
}
```

For small inputs, a plain loop is *faster*: starting goroutines has a cost. Measure before parallelizing (Chapter 15).

---

## 17. The memory model in one paragraph (advanced)

Without synchronization, there's **no guarantee** one goroutine ever sees another's writes. Go only guarantees
visibility through "happens-before" events: a channel send happens before the matching receive completes; an
`Unlock` happens before the next `Lock`; `wg.Done()` happens before `wg.Wait()` returns; atomic operations are
visible to later atomic reads; `once.Do(f)` completes `f` before any `Do` returns. If your code shares data without
one of these, it has a data race, even if it "seems to work".

---

## Which tool for which job?

| Situation | Tool |
|---|---|
| Wait for a group of goroutines | `sync.WaitGroup` |
| Protect shared data (maps, structs) | `sync.Mutex` / `sync.RWMutex` |
| Simple counters and flags | `sync/atomic` |
| Hand data from one goroutine to another | channel |
| Bounded work queue | buffered channel + worker pool |
| Several parallel calls, stop on first error | `errgroup` |
| Limit concurrency | semaphore (buffered channel) or `errgroup.SetLimit` |
| Timeouts, cancellation | `context` |
| Initialize once | `sync.Once` / `sync.OnceValue` |
| Periodic jobs | `time.Ticker` |
| Requests per second limit | `rate.Limiter` |
| Collapse duplicate concurrent calls | `singleflight` |

---

## Common mistakes

| Mistake | Fix |
|---|---|
| `time.Sleep` to "wait" for goroutines | `sync.WaitGroup` or channels |
| `wg.Add(1)` inside the goroutine | call `Add` before `go` |
| Unprotected shared map or counter | mutex or atomic; run with `-race` |
| Closing a channel from the receiver, or twice | only the sender closes, once |
| Goroutine stuck forever on a send | buffered result channel, or `select` with `ctx.Done()` |
| Network call while holding a lock | copy the data, unlock, then do the slow work |
| Ignoring `ctx` in long loops | check `ctx.Done()` regularly |
| Panic in a goroutine crashes the server | `recover` inside that goroutine (Chapter 05) |

---

## Practice

1. Run the race example in section 3 with `go run -race .`, then fix it with a mutex and again with `atomic.Int64`.
2. Fetch 20 URLs (simulate with `time.Sleep`) with at most 4 running at a time. Print the total time.
3. Build an async logger: callers send strings to a buffered channel; one goroutine writes them to a file; on
   shutdown, close the channel and wait for the writer to finish.
4. Implement `Transfer` between accounts and run 1,000 concurrent random transfers. Verify the total money is unchanged
   and there's no deadlock.
5. Write a function that calls three fake services in parallel with an overall 500 ms timeout using `errgroup` and `context.WithTimeout`.
6. Create a goroutine leak on purpose, observe `runtime.NumGoroutine()` growing, then fix it.

<details>
<summary>Solution (2)</summary>

```go
package main

import (
	"fmt"
	"sync"
	"time"
)

func main() {
	start := time.Now()
	sem := make(chan struct{}, 4)
	var wg sync.WaitGroup
	for i := range 20 {
		wg.Add(1)
		go func() {
			defer wg.Done()
			sem <- struct{}{}
			defer func() { <-sem }()
			time.Sleep(100 * time.Millisecond) // "download"
			fmt.Println("done", i)
		}()
	}
	wg.Wait()
	fmt.Println("total:", time.Since(start).Round(10*time.Millisecond)) // ~500ms (20 jobs / 4 at a time × 100ms)
}
```
</details>

---

## Interview check
- What's the difference between concurrency and parallelism?
- Why are goroutines cheaper than OS threads?
- What is a race condition? How do you detect and fix one?
- Unbuffered vs buffered channels? What happens when you send on a closed channel?
- How does `context` cancellation work? Why is `ctx` the first parameter?
- How do you avoid deadlock in a money transfer?
- What is a goroutine leak, and how do you prevent it?
- How would you limit a service to 10 concurrent calls to a downstream API?
