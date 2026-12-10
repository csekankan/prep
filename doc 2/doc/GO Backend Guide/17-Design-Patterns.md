# Chapter 17 — Design Patterns the Go Way

## What you'll learn
- What design patterns are and why interviewers ask about them
- **Creational** patterns: constructor, functional options, builder, factory, singleton
- **Structural** patterns: adapter, decorator/middleware, facade, proxy
- **Behavioral** patterns: strategy, observer, command, state, chain of responsibility, template method
- **Concurrency** patterns: worker pool, pipeline, pub/sub, actor
- **Resilience** patterns: retry, circuit breaker, bulkhead, timeout

A **design pattern** is a proven, named solution to a recurring design problem. Knowing the names lets you discuss
designs quickly ("put a decorator around the repository"). Many classic patterns become *simpler* in Go because of
interfaces, closures and goroutines.

---

## Creational patterns: building objects

### Constructor function

```go
func NewOrderService(repo OrderRepo, pay PaymentGateway) *OrderService {
	return &OrderService{repo: repo, pay: pay}
}
```

Go's standard "constructor" is just a function named `NewX` that returns a ready-to-use value.

### Functional options (Go's favorite for optional settings)

```go
type Client struct {
	baseURL string
	timeout time.Duration
	retries int
}

type Option func(*Client)

func WithTimeout(d time.Duration) Option { return func(c *Client) { c.timeout = d } }
func WithRetries(n int) Option          { return func(c *Client) { c.retries = n } }

func NewClient(baseURL string, opts ...Option) *Client {
	c := &Client{baseURL: baseURL, timeout: 10 * time.Second, retries: 3} // sensible defaults
	for _, o := range opts {
		o(c)
	}
	return c
}

// c := NewClient("https://api.x.com", WithTimeout(2*time.Second))
```

### Builder (step-by-step construction)

```go
type QueryBuilder struct {
	table string
	where []string
	args  []any
	limit int
}

func Select(table string) *QueryBuilder { return &QueryBuilder{table: table} }

func (q *QueryBuilder) Where(cond string, arg any) *QueryBuilder {
	q.where = append(q.where, cond)
	q.args = append(q.args, arg)
	return q // returning q allows chaining
}

func (q *QueryBuilder) Limit(n int) *QueryBuilder { q.limit = n; return q }

func (q *QueryBuilder) Build() (string, []any) {
	sql := "SELECT * FROM " + q.table
	for i, w := range q.where {
		if i == 0 {
			sql += " WHERE "
		} else {
			sql += " AND "
		}
		sql += fmt.Sprintf(w, i+1) // w like "price < $%d"
	}
	if q.limit > 0 {
		sql += fmt.Sprintf(" LIMIT %d", q.limit)
	}
	return sql, q.args
}

// sql, args := Select("books").Where("price < $%d", 500).Where("author = $%d", "Herbert").Limit(10).Build()
// SELECT * FROM books WHERE price < $1 AND author = $2 LIMIT 10
```

### Factory (choose an implementation at runtime)

```go
type Storage interface {
	Put(ctx context.Context, key string, data io.Reader) error
}

func NewStorage(kind string) (Storage, error) {
	switch kind {
	case "s3":
		return &S3Storage{}, nil
	case "local":
		return &DiskStorage{dir: "./data"}, nil
	default:
		return nil, fmt.Errorf("unknown storage %q", kind)
	}
}
```

The caller only knows the `Storage` interface; configuration decides the implementation.

### Singleton (exactly one instance)

```go
var (
	instance *Registry
	once     sync.Once
)

func GetRegistry() *Registry {
	once.Do(func() { instance = &Registry{items: map[string]string{}} }) // thread-safe, runs once
	return instance
}
```

⚠️ Singletons are global state: they make testing harder and hide dependencies. Prefer creating one instance in
`main` and passing it to whoever needs it (Chapter 18).

---

## Structural patterns: composing objects

### Adapter (make an incompatible thing fit an interface)

```go
// Our code expects:
type Notifier interface{ Notify(to, msg string) error }

// A third-party SDK has a different shape:
type TwilioSDK struct{}

func (TwilioSDK) SendSMS(phone, body string, priority int) error { return nil }

// Adapter:
type TwilioAdapter struct{ sdk TwilioSDK }

func (a TwilioAdapter) Notify(to, msg string) error { return a.sdk.SendSMS(to, msg, 1) }
```

### Decorator / middleware ⭐ (add behavior without changing the original)

Wrap an interface with another implementation of the same interface:

```go
type PaymentGateway interface {
	Charge(ctx context.Context, userID string, amount int64) error
}

type loggingGateway struct{ next PaymentGateway }

func (l loggingGateway) Charge(ctx context.Context, user string, amt int64) error {
	start := time.Now()
	err := l.next.Charge(ctx, user, amt)
	slog.Info("charge", "user", user, "amount", amt, "err", err, "took", time.Since(start))
	return err
}

type retryingGateway struct {
	next     PaymentGateway
	attempts int
}

func (r retryingGateway) Charge(ctx context.Context, user string, amt int64) error {
	var err error
	for range r.attempts {
		if err = r.next.Charge(ctx, user, amt); err == nil {
			return nil
		}
	}
	return err
}

// Stack them like layers:
// gw := loggingGateway{next: retryingGateway{next: stripeGateway, attempts: 3}}
```

HTTP middleware (Chapter 10) is the same pattern applied to `http.Handler`.

### Facade (one simple entry point for a complicated subsystem)

```go
type CheckoutFacade struct {
	inventory Inventory
	payments  PaymentGateway
	shipping  Shipping
	emails    Notifier
}

func (c *CheckoutFacade) PlaceOrder(ctx context.Context, o Order) error {
	if err := c.inventory.Reserve(ctx, o.Items); err != nil {
		return err
	}
	if err := c.payments.Charge(ctx, o.UserID, o.Total); err != nil {
		c.inventory.Release(ctx, o.Items) // compensate
		return err
	}
	c.shipping.Schedule(ctx, o)
	return c.emails.Notify(o.UserID, "Order confirmed")
}
```

### Proxy (control access to an object): a caching proxy

```go
type ProductRepo interface {
	Get(ctx context.Context, id string) (Product, error)
}

type cachedRepo struct {
	next  ProductRepo
	mu    sync.RWMutex
	cache map[string]Product
}

func (c *cachedRepo) Get(ctx context.Context, id string) (Product, error) {
	c.mu.RLock()
	p, ok := c.cache[id]
	c.mu.RUnlock()
	if ok {
		return p, nil
	}
	p, err := c.next.Get(ctx, id)
	if err == nil {
		c.mu.Lock()
		c.cache[id] = p
		c.mu.Unlock()
	}
	return p, err
}
```

---

## Behavioral patterns: how objects interact

### Strategy (swap algorithms)

```go
type PricingStrategy interface{ Price(base int64) int64 }

type Regular struct{}
type BlackFriday struct{}
type Member struct{ discountPct int64 }

func (Regular) Price(b int64) int64     { return b }
func (BlackFriday) Price(b int64) int64 { return b / 2 }
func (m Member) Price(b int64) int64    { return b - b*m.discountPct/100 }

func checkout(base int64, s PricingStrategy) int64 { return s.Price(base) }
```

With closures, a strategy can simply be a function: `type PricingFunc func(int64) int64`.

### Observer / pub-sub (notify many listeners about an event)

```go
type Event struct {
	Name string
	Data any
}

type Bus struct {
	mu   sync.RWMutex
	subs map[string][]func(Event)
}

func NewBus() *Bus { return &Bus{subs: map[string][]func(Event){}} }

func (b *Bus) Subscribe(name string, fn func(Event)) {
	b.mu.Lock()
	defer b.mu.Unlock()
	b.subs[name] = append(b.subs[name], fn)
}

func (b *Bus) Publish(e Event) {
	b.mu.RLock()
	handlers := slices.Clone(b.subs[e.Name])
	b.mu.RUnlock()
	for _, h := range handlers {
		go h(e) // asynchronous: a slow listener doesn't block the publisher
	}
}

// bus.Subscribe("order.paid", sendReceipt)
// bus.Subscribe("order.paid", updateAnalytics)
// bus.Publish(Event{Name: "order.paid", Data: order})
```

Across services, the "bus" becomes Kafka, NATS or Redis (Chapter 13).

### Command (wrap a request as an object: queue it, log it, undo it)

```go
type Command interface {
	Execute() error
	Undo() error
}

type AddItem struct {
	cart *Cart
	sku  string
}

func (c AddItem) Execute() error { return c.cart.Add(c.sku) }
func (c AddItem) Undo() error    { return c.cart.Remove(c.sku) }

// history := []Command{}; run, append, and pop for undo
```

### State (behavior depends on the current state)

```go
type OrderState string

const (
	Created   OrderState = "CREATED"
	Paid      OrderState = "PAID"
	Shipped   OrderState = "SHIPPED"
	Cancelled OrderState = "CANCELLED"
)

var allowed = map[OrderState][]OrderState{
	Created: {Paid, Cancelled},
	Paid:    {Shipped, Cancelled},
	Shipped: {},
}

func (o *Order) Transition(to OrderState) error {
	if !slices.Contains(allowed[o.State], to) {
		return fmt.Errorf("cannot go from %s to %s", o.State, to)
	}
	o.State = to
	return nil
}
```

A transition table like this is the simplest robust "state machine". Use it for orders, payments and bookings.

### Chain of responsibility (pass a request along handlers until one handles it)

HTTP middleware chains are exactly this. Another example is a sequence of validators:

```go
type Check func(Order) error

func runChecks(o Order, checks ...Check) error {
	for _, c := range checks {
		if err := c(o); err != nil {
			return err // stop at the first failure
		}
	}
	return nil
}
```

### Template method (fixed algorithm, customizable steps)

```go
type Report interface {
	Fetch(ctx context.Context) ([]Row, error)
	Format(rows []Row) []byte
}

func Generate(ctx context.Context, r Report, w io.Writer) error { // the fixed "template"
	rows, err := r.Fetch(ctx)
	if err != nil {
		return err
	}
	_, err = w.Write(r.Format(rows))
	return err
}
```

---

## Concurrency patterns (recap from Chapter 08)

| Pattern | Problem it solves |
|---|---|
| Worker pool | limit concurrency, reuse workers |
| Pipeline | stages connected by channels |
| Fan-out / fan-in | spread work, then merge results |
| Pub/sub | many listeners for events |
| **Actor** | one goroutine owns state; others send it messages, so no locks are needed |
| errgroup | parallel calls, first error cancels the rest |
| Semaphore | cap simultaneous operations |

Actor example (a leaderboard without locks):

```go
type scoreUpdate struct {
	player string
	points int
}

func leaderboard(updates <-chan scoreUpdate, queries <-chan chan map[string]int) {
	scores := map[string]int{} // owned ONLY by this goroutine
	for {
		select {
		case u := <-updates:
			scores[u.player] += u.points
		case reply := <-queries:
			reply <- maps.Clone(scores) // send a copy
		}
	}
}
```

---

## Resilience patterns (keeping systems alive when dependencies fail)

| Pattern | Idea |
|---|---|
| **Timeout** | never wait forever (`context.WithTimeout`) |
| **Retry with backoff + jitter** | retry transient failures, slowly and randomly spaced |
| **Circuit breaker** | after many failures, stop calling the broken service for a while and fail fast |
| **Bulkhead** | separate resource pools per dependency, so one slow dependency can't use up all goroutines/connections |
| **Fallback** | serve cached or default data when a dependency fails |
| **Idempotency key** | make retries of "create" operations safe |

Circuit breaker and rate limiter implementations are in Chapter 21.

---

## SOLID principles in Go (short version)

- **S**ingle responsibility: small packages and types with one job (`orders`, `payments`).
- **O**pen/closed: extend behavior by adding new interface implementations or decorators, not by editing existing code.
- **L**iskov substitution: any implementation of an interface must honor its contract (no surprise panics).
- **I**nterface segregation: small interfaces (`io.Reader`), defined by the consumer.
- **D**ependency inversion: business logic depends on interfaces; `main` wires in the concrete types.

---

## Practice

1. Implement a `Notifier` with Email/SMS/Push strategies plus a factory that picks one from config.
2. Wrap a `UserRepo` interface with a logging decorator and a caching proxy, and stack them.
3. Build an order state machine (`CREATED → PAID → SHIPPED`, cancellation allowed before shipping) with tests for invalid transitions.
4. Rewrite the observer bus so each subscriber has its own buffered channel and goroutine, and a slow subscriber can't spawn unbounded goroutines.
5. Implement an undo/redo stack for a text editor using the command pattern.

---

## Interview check
- Name a creational, a structural and a behavioral pattern, with a backend example of each.
- Why is the functional options pattern popular in Go?
- Decorator vs proxy?
- What problems do singletons cause? What's the alternative?
- How do you implement observer/pub-sub in Go within one process, and across services?
- What is a circuit breaker and when does it help?
