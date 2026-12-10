# Chapter 05 — Error Handling

## What you'll learn
- How Go represents failures: errors are **values**
- Adding context and **wrapping** errors
- Checking error kinds with `errors.Is` and `errors.As`
- Custom error types
- `panic` and `recover`: for real emergencies only
- Where to log and how to turn errors into HTTP responses

Things go wrong all the time in backends: files are missing, networks time out, users send bad data,
databases go down. Handling failure well is what separates hobby code from production code.

---

## 1. Errors are values

In Go, a function that can fail returns an `error` as its **last** return value:

```go
package main

import (
	"fmt"
	"os"
)

func main() {
	data, err := os.ReadFile("config.json")
	if err != nil { // nil means "no error"
		fmt.Println("could not read config:", err)
		return
	}
	fmt.Println(len(data), "bytes read")
}
```

Output (if the file doesn't exist):

```
could not read config: open config.json: no such file or directory
```

`error` is just a tiny interface:

```go
type error interface {
	Error() string
}
```

Why this design? You **see** every place that can fail, right where it happens. Nothing jumps invisibly up the
call stack. It's more typing, but much easier to reason about.

Creating simple errors:

```go
import "errors"

err := errors.New("quantity must be positive")
err = fmt.Errorf("user %d not found", 42) // with formatting
```

---

## 2. Add context by wrapping

A bare error like `connection refused` doesn't tell you *what* you were doing. Wrap it with context using `%w`:

```go
func loadUser(id int) error {
	if err := queryDB(id); err != nil {
		return fmt.Errorf("load user %d: %w", id, err) // %w keeps the original error inside
	}
	return nil
}
```

The final message reads like a story from the top down:

```
handle request: load user 42: query db: connection refused
```

---

## 3. Checking *which* error happened

### Sentinel errors: compare with `errors.Is`

A **sentinel** is a predefined error value you can compare against:

```go
var ErrNotFound = errors.New("not found")
var ErrInsufficientFunds = errors.New("insufficient funds")

func findOrder(id int) error {
	return fmt.Errorf("find order %d: %w", id, ErrNotFound)
}

func main() {
	err := findOrder(7)
	if errors.Is(err, ErrNotFound) { // looks through all wrapping layers
		fmt.Println("respond with 404")
	}
}
```

### Custom error types: carry extra data, check with `errors.As`

```go
type ValidationError struct {
	Field   string
	Problem string
}

func (e *ValidationError) Error() string { return e.Field + ": " + e.Problem }

func validateAge(age int) error {
	if age < 18 {
		return &ValidationError{Field: "age", Problem: "must be at least 18"}
	}
	return nil
}

func main() {
	err := fmt.Errorf("signup: %w", validateAge(15))

	var ve *ValidationError
	if errors.As(err, &ve) { // "is there a *ValidationError inside? put it in ve"
		fmt.Println("bad field:", ve.Field) // bad field: age
	}
}
```

| Tool | Question it answers |
|---|---|
| `errors.Is(err, ErrX)` | "Is this (or anything it wraps) exactly ErrX?" |
| `errors.As(err, &target)` | "Is there an error of this *type* inside? Give it to me." |
| `errors.Join(e1, e2)` | "Combine several errors into one" (for example, all validation problems) |

---

## 4. Cleanup with `defer`, even when errors happen

```go
func countLines(path string) (int, error) {
	f, err := os.Open(path)
	if err != nil {
		return 0, fmt.Errorf("open %s: %w", path, err)
	}
	defer f.Close() // always runs, whichever return below is taken

	sc := bufio.NewScanner(f)
	n := 0
	for sc.Scan() {
		n++
	}
	if err := sc.Err(); err != nil {
		return 0, fmt.Errorf("read %s: %w", path, err)
	}
	return n, nil
}
```

The pattern is always: **open → check error → `defer Close()`**.

---

## 5. `panic` and `recover`

A **panic** stops normal execution and crashes the program (printing a stack trace) unless recovered.
Go panics automatically on programmer bugs: nil pointer use, index out of range, writing to a nil map.

```go
func mustParsePort(s string) int {
	p, err := strconv.Atoi(s)
	if err != nil {
		panic("invalid PORT: " + s) // acceptable at startup: the program can't run anyway
	}
	return p
}
```

**Rules:**
- Use `error` for anything that can reasonably happen (bad input, network failure).
- Use `panic` only for "this should be impossible" bugs, or fatal startup misconfiguration.

`recover` catches a panic, but only inside a deferred function in the **same goroutine**:

```go
func safeRun(task func()) {
	defer func() {
		if r := recover(); r != nil {
			fmt.Println("recovered from panic:", r)
		}
	}()
	task()
}

func main() {
	safeRun(func() {
		var m map[string]int
		m["x"] = 1 // panic: assignment to entry in nil map
	})
	fmt.Println("program continues")
}
```

⚠️ A panic in a goroutine you started (Chapter 08) **crashes the whole server** if not recovered *inside that goroutine*.
Go's HTTP server recovers panics per request for you, but your own background goroutines are not protected.

---

## 6. Handle each error once

A common mistake is logging the same error at every layer, so one failure produces five log lines.

**Rule:** lower layers **add context and return**. The top layer (HTTP handler, background job) **logs once**
and decides what to tell the user.

```go
func (h *Handler) GetOrder(w http.ResponseWriter, r *http.Request) {
	order, err := h.service.Get(r.Context(), r.PathValue("id"))
	switch {
	case errors.Is(err, ErrNotFound):
		http.Error(w, "order not found", http.StatusNotFound) // 404
	case errors.As(err, new(*ValidationError)):
		http.Error(w, err.Error(), http.StatusBadRequest) // 400
	case err != nil:
		slog.Error("get order failed", "err", err)                         // log the details internally
		http.Error(w, "internal error", http.StatusInternalServerError) // never leak internals to users
	default:
		json.NewEncoder(w).Encode(order)
	}
}
```

(Don't worry about the HTTP parts yet; Chapter 10 explains them. Notice the shape: one place decides.)

---

## 7. Errors from `Close` can matter

When **writing** a file, data may only reach the disk when you close it, so a failing `Close` can mean lost data:

```go
func save(path string, data []byte) (err error) { // named return value "err"
	f, err := os.Create(path)
	if err != nil {
		return err
	}
	defer func() {
		if closeErr := f.Close(); closeErr != nil && err == nil {
			err = closeErr // report the Close failure if nothing else failed
		}
	}()
	_, err = f.Write(data)
	return err
}
```

---

## Best-practice checklist

- Check every error. If you deliberately ignore one, write `_ = x.Close()` so readers know it was on purpose.
- Error messages: lowercase, no trailing period, describe what you were doing: `"open config: permission denied"`.
- Wrap with `%w` to keep the cause; use `errors.Is/As` to inspect it.
- Return early on errors so the "happy path" isn't deeply indented.
- Never show internal error text (SQL, file paths) to API users.
- Retry only errors that can succeed later (timeouts, connection resets), never validation errors.

---

## Practice

1. Write `Withdraw(balance, amount int64) (int64, error)` returning a sentinel `ErrInsufficientFunds`; in `main`,
   use `errors.Is` to print a friendly message.
2. Create `type OutOfStockError struct{ Product string; Requested, Available int }` and detect it with `errors.As`.
3. Validate a signup form (name required, email contains `@`, age ≥ 18) and return **all** problems at once with `errors.Join`.

<details>
<summary>Solution (3)</summary>

```go
package main

import (
	"errors"
	"fmt"
	"strings"
)

type Signup struct {
	Name, Email string
	Age         int
}

func (s Signup) Validate() error {
	var errs []error
	if s.Name == "" {
		errs = append(errs, errors.New("name is required"))
	}
	if !strings.Contains(s.Email, "@") {
		errs = append(errs, errors.New("email is invalid"))
	}
	if s.Age < 18 {
		errs = append(errs, errors.New("age must be at least 18"))
	}
	return errors.Join(errs...) // nil if errs is empty
}

func main() {
	fmt.Println(Signup{Email: "bad", Age: 15}.Validate())
}
```

Output:

```
name is required
email is invalid
age must be at least 18
```
</details>

---

## Interview check
- Why does Go return errors instead of throwing exceptions?
- What is the difference between `%w` and `%v` in `fmt.Errorf`?
- When do you use `errors.Is` vs `errors.As`?
- When is `panic` appropriate? Can you recover a panic from another goroutine?
- Why should an error be logged only once?
