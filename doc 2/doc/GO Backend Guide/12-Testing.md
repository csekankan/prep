# Chapter 12 — Testing

## What you'll learn
- Why tests matter and the kinds of tests
- Writing tests with Go's built-in `testing` package
- **Table-driven tests** (the Go standard)
- Testing with fakes and mocks via interfaces
- Testing HTTP handlers and clients with `httptest`
- Testing concurrent code, benchmarks, fuzzing, coverage
- Integration tests with real databases

---

## 1. Why test?

- **Confidence to change code.** Without tests, every change might break something silently.
- **Documentation.** Tests show how code is meant to be used.
- **Fewer production incidents.** Bugs found by a test cost minutes; bugs found by customers cost much more.

| Kind | Tests | Speed | How many |
|---|---|---|---|
| **Unit** | one function or type, in isolation | milliseconds | many |
| **Integration** | several parts together (your code + a real DB) | seconds | some |
| **End-to-end** | the whole system, like a user would | slow | few |

---

## 2. Your first test

Go's testing is built in. Tests live in files ending in `_test.go`, next to the code.

```go
// file: price.go
package shop

func ApplyDiscount(price int64, percent int) int64 {
	if percent < 0 || percent > 100 {
		return price
	}
	return price - price*int64(percent)/100
}
```

```go
// file: price_test.go
package shop

import "testing"

func TestApplyDiscount(t *testing.T) { // name must start with Test
	got := ApplyDiscount(1000, 10)
	want := int64(900)
	if got != want {
		t.Errorf("ApplyDiscount(1000, 10) = %d, want %d", got, want)
	}
}
```

```bash
go test ./...          # run all tests
go test -v ./...       # verbose: show each test
go test -run Discount  # only tests whose name matches
go test -race ./...    # also detect data races (always do this in CI)
```

- `t.Errorf` reports a failure and **continues** the test.
- `t.Fatalf` reports a failure and **stops** the test immediately (use it when continuing makes no sense).

---

## 3. Table-driven tests ⭐ (the Go way)

Instead of copy-pasting tests, list the cases in a table and loop:

```go
func TestApplyDiscount(t *testing.T) {
	tests := []struct {
		name    string
		price   int64
		percent int
		want    int64
	}{
		{"normal discount", 1000, 10, 900},
		{"zero percent", 1000, 0, 1000},
		{"full discount", 1000, 100, 0},
		{"negative percent ignored", 1000, -5, 1000},
		{"over 100 ignored", 1000, 150, 1000},
	}

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) { // a "subtest" per case, named in the output
			got := ApplyDiscount(tt.price, tt.percent)
			if got != tt.want {
				t.Errorf("got %d, want %d", got, tt.want)
			}
		})
	}
}
```

Adding a case is one line. Run a single case: `go test -run 'TestApplyDiscount/full_discount'`.

**Think about edge cases**: zero, negative, empty, nil, very large, boundaries (exactly 100), invalid input.

### Testing errors

```go
func TestWithdraw_InsufficientFunds(t *testing.T) {
	w := &Wallet{balance: 100}
	err := w.Withdraw(500)
	if !errors.Is(err, ErrInsufficientFunds) {
		t.Fatalf("expected ErrInsufficientFunds, got %v", err)
	}
	if w.balance != 100 {
		t.Errorf("balance changed to %d after a failed withdrawal", w.balance)
	}
}
```

Good test names describe behavior: `TestWithdraw_InsufficientFunds_ReturnsError`, not `Test1`.

---

## 4. Fakes and mocks: testing in isolation

Your `SignupService` sends a welcome email. In tests you don't want to send real emails.
The solution comes from Chapter 04: **depend on an interface**, and give tests a fake implementation.

```go
// production code
type Mailer interface {
	Send(to, subject string) error
}

type SignupService struct {
	mailer Mailer
	users  map[string]bool
}

func (s *SignupService) Register(email string) error {
	if s.users[email] {
		return errors.New("already registered")
	}
	s.users[email] = true
	return s.mailer.Send(email, "Welcome!")
}
```

```go
// test code: a fake that records calls
type fakeMailer struct {
	sent []string
	err  error // set this to simulate failures
}

func (f *fakeMailer) Send(to, subject string) error {
	f.sent = append(f.sent, to)
	return f.err
}

func TestRegister_SendsOneWelcomeEmail(t *testing.T) {
	mailer := &fakeMailer{}
	svc := &SignupService{mailer: mailer, users: map[string]bool{}}

	if err := svc.Register("asha@x.com"); err != nil {
		t.Fatal(err)
	}
	if len(mailer.sent) != 1 || mailer.sent[0] != "asha@x.com" {
		t.Errorf("expected one email to asha@x.com, got %v", mailer.sent)
	}
}

func TestRegister_MailerFails(t *testing.T) {
	svc := &SignupService{mailer: &fakeMailer{err: errors.New("smtp down")}, users: map[string]bool{}}
	if err := svc.Register("ravi@x.com"); err == nil {
		t.Error("expected an error when the mailer fails")
	}
}
```

Hand-written fakes are usually simplest. For big interfaces, tools like `mockery` or `go.uber.org/mock` generate mocks.

**Rule:** mock things you don't control (email, payment APIs, the clock). Don't mock your own simple logic.

### Controlling time

Code that uses `time.Now()` directly is hard to test. Inject the clock:

```go
type Service struct {
	now func() time.Time // production: time.Now; tests: a fixed time
}
```

---

## 5. Testing HTTP handlers with `httptest`

`httptest.NewRecorder` captures a handler's response without starting a real server:

```go
func TestGetBook_NotFound(t *testing.T) {
	api := &API{store: &Store{books: map[int]Book{}}}

	req := httptest.NewRequest(http.MethodGet, "/books/999", nil)
	rec := httptest.NewRecorder()
	api.routes().ServeHTTP(rec, req)

	if rec.Code != http.StatusNotFound {
		t.Errorf("status = %d, want 404", rec.Code)
	}
}

func TestCreateBook(t *testing.T) {
	api := &API{store: &Store{books: map[int]Book{}}}
	body := strings.NewReader(`{"title":"Dune","author":"Herbert"}`)
	req := httptest.NewRequest(http.MethodPost, "/books", body)
	rec := httptest.NewRecorder()
	api.routes().ServeHTTP(rec, req)

	if rec.Code != http.StatusCreated {
		t.Fatalf("status = %d, body = %s", rec.Code, rec.Body)
	}
	var got Book
	json.NewDecoder(rec.Body).Decode(&got)
	if got.ID == 0 || got.Title != "Dune" {
		t.Errorf("unexpected book: %+v", got)
	}
}
```

### Testing code that *calls* an HTTP API

`httptest.NewServer` starts a real local server you control, so you can simulate any behavior of the external API:

```go
func TestClient_RetriesOn503(t *testing.T) {
	calls := 0
	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		calls++
		if calls < 3 {
			w.WriteHeader(http.StatusServiceUnavailable) // fail twice
			return
		}
		w.Write([]byte(`{"temp": 31}`))
	}))
	defer srv.Close()

	temp, err := FetchWeather(context.Background(), srv.URL) // point your client at the fake
	if err != nil || temp != 31 {
		t.Fatalf("got %v, %v", temp, err)
	}
	if calls != 3 {
		t.Errorf("expected 3 calls, got %d", calls)
	}
}
```

Simulate timeouts by sleeping in the fake handler longer than your client's timeout.

---

## 6. Testing concurrent code

```go
func TestCounter_ConcurrentIncrements(t *testing.T) {
	var c SafeCounter
	var wg sync.WaitGroup
	for range 1000 {
		wg.Add(1)
		go func() {
			defer wg.Done()
			c.Inc()
		}()
	}
	wg.Wait()
	if c.Value() != 1000 {
		t.Errorf("got %d, want 1000", c.Value())
	}
}
```

Run with `go test -race`. The race detector catches unsafe access even when the final number happens to be right.

Detect goroutine leaks in tests with `go.uber.org/goleak`:

```go
func TestMain(m *testing.M) { goleak.VerifyTestMain(m) }
```

Go 1.25 added `testing/synctest`, which runs concurrent code with a fake clock so tests involving timeouts run instantly.

---

## 7. Helpers, setup and cleanup

```go
func newTestStore(t *testing.T) *Store {
	t.Helper() // failures point at the caller's line, not this one
	s := &Store{books: map[int]Book{}}
	t.Cleanup(func() { /* runs when the test ends */ })
	return s
}

dir := t.TempDir() // a temporary folder, deleted automatically
t.Parallel()       // let this test run in parallel with other parallel tests
t.Setenv("API_KEY", "test") // set an env var just for this test
```

---

## 8. Benchmarks: measuring speed

```go
func BenchmarkApplyDiscount(b *testing.B) {
	for b.Loop() { // Go 1.24+; older versions: for i := 0; i < b.N; i++
		ApplyDiscount(1000, 10)
	}
}
```

```bash
go test -bench=. -benchmem
# BenchmarkApplyDiscount-8   1000000000   0.3 ns/op   0 B/op   0 allocs/op
```

`ns/op` = time per call, `B/op` = memory allocated per call, `allocs/op` = number of allocations. Chapter 15 uses
benchmarks to optimize code.

---

## 9. Fuzzing: let the computer invent inputs

Fuzzing generates random inputs to find crashes you'd never think of:

```go
func FuzzParseAmount(f *testing.F) {
	f.Add("100.50") // seed examples
	f.Add("0")
	f.Fuzz(func(t *testing.T, s string) {
		amount, err := ParseAmount(s)
		if err == nil && amount < 0 {
			t.Errorf("ParseAmount(%q) returned a negative amount %d", s, amount)
		}
		// also: the function must never panic, whatever s is
	})
}
```

```bash
go test -fuzz=FuzzParseAmount -fuzztime=30s
```

Failing inputs are saved under `testdata/fuzz/` and become permanent regression tests.

---

## 10. Coverage

```bash
go test -cover ./...
go test -coverprofile=cover.out ./... && go tool cover -html=cover.out   # see uncovered lines in a browser
```

Coverage shows which lines ran, not whether they're tested *well*. Aim to cover business rules and error paths,
not to hit an arbitrary percentage.

---

## 11. Integration tests with a real database

Mocks can't catch wrong SQL. Run a real Postgres in Docker for integration tests using **testcontainers-go**:

```go
func TestRepo_Integration(t *testing.T) {
	if testing.Short() {
		t.Skip("skipping integration test in -short mode")
	}
	ctx := context.Background()
	pg, err := postgres.Run(ctx, "postgres:17",
		postgres.WithDatabase("test"), postgres.WithUsername("u"), postgres.WithPassword("p"),
		testcontainers.WithWaitStrategy(wait.ForListeningPort("5432/tcp")))
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() { pg.Terminate(ctx) })

	dsn, _ := pg.ConnectionString(ctx, "sslmode=disable")
	db, _ := sql.Open("pgx", dsn)
	// run migrations, then test the real repository...
	_ = db
}
```

Run fast unit tests with `go test -short ./...`, and everything in CI.

### Golden files

For big outputs (rendered reports, JSON responses), compare against a saved "golden" file in `testdata/`, and add
an `-update` flag to regenerate it when the output intentionally changes.

---

## Common mistakes

| Mistake | Fix |
|---|---|
| Tests depending on each other's order or shared state | each test sets up its own data |
| Testing private implementation details | test behavior through the public API |
| Real network/email/payments in unit tests | interfaces + fakes |
| `time.Sleep` to wait for goroutines in tests | channels, WaitGroups, or `synctest` |
| Ignoring flaky tests | flaky usually means a real race or timing bug: fix it |
| Not running with `-race` | add it to CI |

---

## Practice

1. Write table-driven tests for the FizzBuzz function from Chapter 01, including 0 and negative numbers.
2. Test the books API handlers: create, get, get-missing, delete, invalid JSON, missing fields.
3. Write a fake `PaymentGateway` and test that an order is marked `FAILED` when payment fails.
4. Test an HTTP client's timeout: the fake server sleeps 2 s and the client timeout is 500 ms.
5. Fuzz the length-prefixed `readMessage` function from Chapter 09: it must never panic or allocate more than the max size.
6. Benchmark `strings.Builder` vs `+=` for building a 10,000-part string.

---

## Interview check
- Unit vs integration vs end-to-end tests?
- What are table-driven tests and why does Go use them?
- How do interfaces make code testable? Fake vs mock?
- How do you test an HTTP handler? An HTTP client?
- How do you test concurrent code?
- What do benchmarks report? What is fuzzing good for?
- Is 100% coverage a good goal?
