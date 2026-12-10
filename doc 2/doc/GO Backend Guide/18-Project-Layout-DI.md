# Chapter 18 — Project Layout, Frameworks and Dependency Injection

## What you'll learn
- How to organize a real Go service into packages
- **Layered architecture**: handler → service → repository
- **Dependency injection** (DI) done by hand, and with tools
- Configuration, transactions across layers
- Choosing frameworks and libraries

---

## 1. A real service layout

```
shop/
├── go.mod
├── cmd/
│   └── api/
│       └── main.go            ← entry point: load config, connect DB, wire everything, start server
├── internal/                  ← private to this module (other modules can't import it)
│   ├── config/config.go       ← reads env vars into a Config struct
│   ├── order/                 ← one package per business area ("domain")
│   │   ├── order.go           ← types + business rules (Order, Status, errors)
│   │   ├── service.go         ← use cases: PlaceOrder, Cancel...
│   │   ├── repository.go      ← the interface the service needs
│   │   └── service_test.go
│   ├── postgres/              ← database implementations of repositories
│   │   └── order_repo.go
│   ├── httpapi/               ← HTTP handlers, routing, middleware
│   │   ├── server.go
│   │   └── order_handlers.go
│   └── payment/               ← client for the external payment API
├── migrations/                ← SQL schema migrations
├── Dockerfile
└── Makefile
```

Principles:
- **Organize by business area** (`order`, `payment`, `user`), not by technical layer (`models`, `controllers`, `utils`).
- Avoid packages named `utils`, `common` or `helpers`; they become junk drawers.
- `internal/` keeps implementation details private.
- `cmd/<name>/main.go` for each executable (API server, worker, CLI tool).
- Start simple. A small service can be a single package; split it as it grows.

---

## 2. Layers and their responsibilities

```
HTTP request
    │
    ▼
[ handler ]      parse JSON, validate format, call the service, map errors → status codes
    │
    ▼
[ service ]      business rules: "can't cancel a shipped order", orchestrate repos and clients
    │
    ▼
[ repository ]   SQL / cache / storage details
    │
    ▼
 database
```

- Handlers know HTTP; services **don't** (so the same service could be used by gRPC or a background job).
- Services depend on **interfaces** for repositories and external clients, which makes them easy to test (Chapter 12).
- Repositories know SQL; nothing above them does.

```go
// internal/order/repository.go — the service declares what it needs
type Repository interface {
	Create(ctx context.Context, o *Order) error
	Get(ctx context.Context, id int64) (*Order, error)
	UpdateStatus(ctx context.Context, id int64, s Status) error
}

type PaymentClient interface {
	Charge(ctx context.Context, userID string, amount int64) error
}

// internal/order/service.go
type Service struct {
	repo Repository
	pay  PaymentClient
	now  func() time.Time
}

func NewService(repo Repository, pay PaymentClient) *Service {
	return &Service{repo: repo, pay: pay, now: time.Now}
}

func (s *Service) Place(ctx context.Context, userID string, amount int64) (*Order, error) {
	if amount <= 0 {
		return nil, ErrInvalidAmount
	}
	o := &Order{UserID: userID, Amount: amount, Status: StatusPending, CreatedAt: s.now()}
	if err := s.repo.Create(ctx, o); err != nil {
		return nil, fmt.Errorf("create order: %w", err)
	}
	if err := s.pay.Charge(ctx, userID, amount); err != nil {
		s.repo.UpdateStatus(ctx, o.ID, StatusFailed)
		return nil, fmt.Errorf("charge: %w", err)
	}
	o.Status = StatusPaid
	return o, s.repo.UpdateStatus(ctx, o.ID, StatusPaid)
}
```

---

## 3. Dependency injection ⭐

**Dependency injection** = a component receives the things it needs (database, clients, logger) from outside,
instead of creating them itself or grabbing globals.

```go
// ❌ hidden dependency: impossible to test without a real database
func (s *Service) Place(...) { db := sql.Open(...) }

// ✅ injected: tests pass a fake, production passes Postgres
func NewService(repo Repository, pay PaymentClient) *Service
```

### Wiring by hand in `main` (the idiomatic Go way)

```go
// cmd/api/main.go
func main() {
	cfg := config.MustLoad()
	logger := slog.New(slog.NewJSONHandler(os.Stdout, nil))

	db, err := postgres.Open(cfg.DatabaseURL)
	if err != nil {
		logger.Error("db", "err", err)
		os.Exit(1)
	}
	defer db.Close()

	orderRepo := postgres.NewOrderRepo(db)
	payClient := payment.NewClient(cfg.PaymentURL, cfg.PaymentKey)
	orderSvc := order.NewService(orderRepo, payClient)

	srv := httpapi.NewServer(cfg.Addr, logger, orderSvc)
	if err := srv.Run(context.Background()); err != nil { // includes graceful shutdown
		logger.Error("server", "err", err)
		os.Exit(1)
	}
}
```

Everything is visible in one place: no magic, no runtime surprises. This scales well to fairly large services.

### DI tools (when manual wiring gets long)

| Tool | How it works |
|---|---|
| `google/wire` | **compile-time**: you declare providers; it generates the wiring code |
| `uber-go/fx` | **runtime** container with lifecycle hooks (start/stop); popular at large companies |

Most Go teams start with manual wiring.

---

## 4. Configuration

Read config from **environment variables** (12-factor style, Chapter 19) into a typed struct at startup, and fail
fast if something required is missing:

```go
package config

type Config struct {
	Addr        string
	DatabaseURL string
	PaymentURL  string
	PaymentKey  string
	Debug       bool
}

func MustLoad() Config {
	c := Config{
		Addr:        getenv("ADDR", ":8080"),
		DatabaseURL: os.Getenv("DATABASE_URL"),
		PaymentURL:  getenv("PAYMENT_URL", "https://api.payments.example"),
		PaymentKey:  os.Getenv("PAYMENT_KEY"),
		Debug:       os.Getenv("DEBUG") == "true",
	}
	if c.DatabaseURL == "" || c.PaymentKey == "" {
		log.Fatal("DATABASE_URL and PAYMENT_KEY are required")
	}
	return c
}

func getenv(k, def string) string {
	if v := os.Getenv(k); v != "" {
		return v
	}
	return def
}
```

Libraries such as `caarlos0/env` (struct tags) or `spf13/viper` (files + env + flags) do the same with less code.

---

## 5. Transactions across layers

A use case that changes several tables must use **one** transaction, but the service shouldn't know about SQL.
A common solution is a "transactor" that runs a function inside a transaction:

```go
// service sees only this interface
type TxRunner interface {
	WithinTx(ctx context.Context, fn func(ctx context.Context) error) error
}

// postgres implementation stores the *sql.Tx in the context;
// repository methods use the tx from ctx if present, otherwise the pool.
func (s *Service) Transfer(ctx context.Context, from, to int64, amt int64) error {
	return s.tx.WithinTx(ctx, func(ctx context.Context) error {
		if err := s.wallets.Debit(ctx, from, amt); err != nil {
			return err
		}
		return s.wallets.Credit(ctx, to, amt)
	})
}
```

---

## 6. Frameworks and libraries

Go culture favors **small libraries** over big all-in-one frameworks.

| Need | Common choices |
|---|---|
| HTTP routing | standard `net/http` (Go 1.22+), `chi`, `gin`, `echo` |
| Validation | `go-playground/validator` |
| Database | `pgx`, `sqlc`, `sqlx`, `GORM`, `ent` |
| Migrations | `golang-migrate`, `goose`, `atlas` |
| Config | `caarlos0/env`, `viper` |
| Logging | standard `log/slog` |
| Metrics / tracing | Prometheus client, OpenTelemetry |
| gRPC | `google.golang.org/grpc`, `connectrpc` |
| CLI tools | `spf13/cobra` |
| Testing | standard `testing`, `testify` (assertions), `testcontainers-go` |
| Background jobs | `riverqueue/river` (Postgres-backed), `hibiken/asynq` (Redis) |

### ORM vs SQL-first

- **ORM (GORM)**: work with structs; fast to start; hides SQL, so performance problems (N+1, unexpected queries) can be hard to see.
- **SQL-first (sqlc)**: write real SQL; get type-safe generated Go; predictable performance. Very popular in Go.

---

## 7. Useful project tooling

```makefile
# Makefile
run:      ; go run ./cmd/api
test:     ; go test -race -cover ./...
lint:     ; golangci-lint run
build:    ; CGO_ENABLED=0 go build -ldflags="-s -w" -o bin/api ./cmd/api
migrate:  ; migrate -path migrations -database "$$DATABASE_URL" up
generate: ; go generate ./...
```

- `golangci-lint` runs many linters at once (vet, staticcheck, errcheck, gosec…).
- Pre-commit or CI should run `gofmt`, lint, tests with `-race`, and `govulncheck`.

---

## Practice

1. Restructure the books API (Chapters 10–11) into `cmd/api`, `internal/book` (types, service, repo interface),
   `internal/postgres`, `internal/httpapi`.
2. Write service tests using a fake repository; no database needed.
3. Add a config package that fails at startup when `DATABASE_URL` is missing.
4. Implement `WithinTx` and use it in a transfer use case.
5. Add a second entry point `cmd/worker` that reuses the same service package for a background job.

---

## Interview check
- How do you structure a Go service? Why organize by domain instead of by layer?
- What is dependency injection and why does it help testing?
- Where do interfaces belong: next to the implementation or the consumer?
- How do you handle a transaction spanning multiple repositories?
- ORM vs writing SQL: trade-offs?
