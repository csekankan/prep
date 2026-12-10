# Chapter 06 — Functions as Values, Closures, Generics and Iterators

## What you'll learn
- Passing functions around like any other value
- **Closures**: functions that remember variables
- **Generics**: one function that works for many types
- Map / filter / reduce style data processing
- **Iterators**: lazily producing values one at a time
- The **functional options** pattern used by many Go libraries

This is the "functional programming" toolkit: concise data processing, and building behavior out of small functions.

---

## 1. Functions are values

You can store a function in a variable, pass it to another function, and return it.

```go
package main

import "fmt"

func apply(nums []int, f func(int) int) []int {
	out := make([]int, 0, len(nums))
	for _, n := range nums {
		out = append(out, f(n))
	}
	return out
}

func main() {
	double := func(x int) int { return x * 2 } // an "anonymous function" stored in a variable
	fmt.Println(apply([]int{1, 2, 3}, double)) // [2 4 6]

	fmt.Println(apply([]int{1, 2, 3}, func(x int) int { return x * x })) // [1 4 9]
}
```

The type `func(int) int` means "a function taking an int and returning an int".

You can name function types to make code readable:

```go
type HandlerFunc func(request string) string
```

---

## 2. Closures: functions with memory

A **closure** is a function that uses variables from the place where it was created and keeps them alive:

```go
func makeCounter() func() int {
	count := 0
	return func() int {
		count++ // uses and changes the outer variable
		return count
	}
}

func main() {
	next := makeCounter()
	fmt.Println(next(), next(), next()) // 1 2 3

	other := makeCounter() // a separate count
	fmt.Println(other())   // 1
}
```

Closures are everywhere in backend Go: HTTP middleware, retry helpers, callbacks, deferred cleanup.

```go
// A reusable retry helper that takes the operation as a function
func retry(attempts int, op func() error) error {
	var err error
	for i := range attempts {
		if err = op(); err == nil {
			return nil
		}
		fmt.Println("attempt", i+1, "failed:", err)
	}
	return fmt.Errorf("after %d attempts: %w", attempts, err)
}
```

---

## 3. Generics: write once, use with many types

Without generics you'd need `SumInts`, `SumFloats`, and so on. With **type parameters** (in square brackets)
you write one:

```go
package main

import "fmt"

// Number is a "constraint": the set of types T may be.
type Number interface {
	~int | ~int64 | ~float64 // ~ also allows custom types based on these, e.g. type Paise int64
}

func Sum[T Number](nums []T) T {
	var total T
	for _, n := range nums {
		total += n
	}
	return total
}

// Map converts a []T into a []U using f
func Map[T, U any](items []T, f func(T) U) []U {
	out := make([]U, 0, len(items))
	for _, it := range items {
		out = append(out, f(it))
	}
	return out
}

func Filter[T any](items []T, keep func(T) bool) []T {
	var out []T
	for _, it := range items {
		if keep(it) {
			out = append(out, it)
		}
	}
	return out
}

func Reduce[T, A any](items []T, start A, f func(A, T) A) A {
	acc := start
	for _, it := range items {
		acc = f(acc, it)
	}
	return acc
}

func main() {
	fmt.Println(Sum([]int{1, 2, 3}))      // 6
	fmt.Println(Sum([]float64{1.5, 2.5})) // 4

	names := Map([]int{1, 2}, func(id int) string { return fmt.Sprintf("user-%d", id) })
	fmt.Println(names) // [user-1 user-2]
}
```

Common constraints:

| Constraint | Means |
|---|---|
| `any` | any type at all |
| `comparable` | types that work with `==` (can be map keys) |
| `cmp.Ordered` | types that work with `<` (numbers, strings) |
| your own interface | e.g. `Number` above |

Generic types (data structures):

```go
type Stack[T any] struct{ items []T }

func (s *Stack[T]) Push(v T) { s.items = append(s.items, v) }

func (s *Stack[T]) Pop() (T, bool) {
	var zero T
	if len(s.items) == 0 {
		return zero, false
	}
	v := s.items[len(s.items)-1]
	s.items = s.items[:len(s.items)-1]
	return v, true
}

// var s Stack[string]; s.Push("a")
```

**When to use generics:** data structures and algorithms that work on many types (stacks, caches, `Map`/`Filter`).
**When not to:** if a plain interface parameter works, use the interface. Don't make everything generic.

---

## 4. Real example: processing orders

```go
type Order struct {
	ID       int
	Customer string
	Amount   int64 // paise
	Paid     bool
}

orders := []Order{
	{1, "asha", 50000, true},
	{2, "ravi", 12000, false},
	{3, "asha", 30000, true},
}

paid := Filter(orders, func(o Order) bool { return o.Paid })
revenue := Reduce(paid, int64(0), func(acc int64, o Order) int64 { return acc + o.Amount })
fmt.Println(revenue) // 80000

// Group by customer: a plain loop is often clearest in Go
byCustomer := map[string][]Order{}
for _, o := range orders {
	byCustomer[o.Customer] = append(byCustomer[o.Customer], o)
}
```

Go style prefers **plain loops** when they're clearer than chains of helper calls.

---

## 5. Iterators: produce values lazily (Go 1.23+)

Sometimes you don't want to build a whole list in memory: there are a billion rows, or values are computed on demand.
An **iterator** produces values one at a time, and `for ... range` can loop over it.

```go
package main

import (
	"fmt"
	"iter"
)

// Evens yields even numbers up to max, one at a time.
func Evens(max int) iter.Seq[int] {
	return func(yield func(int) bool) {
		for i := 0; i <= max; i += 2 {
			if !yield(i) { // the loop body asked to stop (break)
				return
			}
		}
	}
}

func main() {
	for n := range Evens(10) {
		if n > 6 {
			break
		}
		fmt.Print(n, " ") // 0 2 4 6
	}
}
```

How it works: `yield(v)` hands one value to the loop body. It returns `false` if the loop did `break`,
so the iterator should stop. Nothing is computed until the loop asks for it ("lazy").

The standard library has iterators too: `maps.Keys(m)`, `maps.Values(m)`, `slices.All(s)`, and
`slices.Sorted(maps.Keys(m))` for sorted keys.

---

## 6. Functional options pattern

How do you build an object with many optional settings when Go has no default parameters?
Pass small functions that each set one option. Many popular libraries use this:

```go
package main

import (
	"fmt"
	"time"
)

type Server struct {
	addr    string
	timeout time.Duration
	maxConn int
}

type Option func(*Server)

func WithTimeout(d time.Duration) Option { return func(s *Server) { s.timeout = d } }
func WithMaxConn(n int) Option           { return func(s *Server) { s.maxConn = n } }

func NewServer(addr string, opts ...Option) *Server {
	s := &Server{addr: addr, timeout: 30 * time.Second, maxConn: 100} // defaults
	for _, opt := range opts {
		opt(s) // each option tweaks one field
	}
	return s
}

func main() {
	s := NewServer(":8080", WithTimeout(5*time.Second))
	fmt.Printf("%+v\n", *s) // {addr::8080 timeout:5s maxConn:100}
}
```

---

## 7. Middleware: wrapping functions in functions

This idea powers HTTP middleware (Chapter 10): take a function and return a new one that adds behavior.

```go
type Handler func(req string) string

func withLogging(next Handler) Handler {
	return func(req string) string {
		start := time.Now()
		resp := next(req)
		fmt.Printf("req=%q took %v\n", req, time.Since(start))
		return resp
	}
}

hello := func(req string) string { return "hello " + req }
h := withLogging(hello)
h("asha")
```

---

## Common mistakes

| Mistake | Fix |
|---|---|
| Making everything generic | use generics only for real reuse across types |
| Long chains of Map/Filter that hide simple logic | a plain loop is fine and idiomatic |
| Iterator ignores `yield`'s return value | stop when `yield` returns false |
| Closures in goroutines capturing a changing variable | Go 1.22+ fixed loop variables; otherwise pass values as arguments |

---

## Practice

1. Write generic `Contains[T comparable](xs []T, v T) bool`.
2. Write generic `GroupBy[T any, K comparable](xs []T, key func(T) K) map[K][]T`.
3. Write an iterator `Fibonacci() iter.Seq[int]` (infinite), and print the first 10 values using `break`.
4. Write a `rateLimited(next func(), every time.Duration) func()` closure that ignores calls made too soon after the previous one.

<details>
<summary>Solutions (2 and 3)</summary>

```go
package main

import (
	"fmt"
	"iter"
)

func GroupBy[T any, K comparable](xs []T, key func(T) K) map[K][]T {
	out := map[K][]T{}
	for _, x := range xs {
		k := key(x)
		out[k] = append(out[k], x)
	}
	return out
}

func Fibonacci() iter.Seq[int] {
	return func(yield func(int) bool) {
		a, b := 0, 1
		for {
			if !yield(a) {
				return
			}
			a, b = b, a+b
		}
	}
}

func main() {
	words := []string{"go", "java", "gin", "json"}
	fmt.Println(GroupBy(words, func(w string) byte { return w[0] }))

	i := 0
	for f := range Fibonacci() {
		if i == 10 {
			break
		}
		fmt.Print(f, " ")
		i++
	}
}
```
</details>

---

## Interview check
- What is a closure? Give a backend use case.
- What problem do generics solve? What's a constraint?
- What's the difference between building a slice and returning an iterator?
- Explain the functional options pattern and why Go code uses it.
