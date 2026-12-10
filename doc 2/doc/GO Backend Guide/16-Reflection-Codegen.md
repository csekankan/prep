# Chapter 16 — Reflection, Struct Tags and Code Generation

## What you'll learn
- **Struct tags**: the small labels like `json:"name"` and how libraries read them
- **Reflection**: inspecting types and values while the program runs
- Building your own mini validator
- **Code generation** with `go generate`
- Why Go prefers explicit code over "magic"

---

## 1. Struct tags

You've seen these already:

```go
type User struct {
	Email string `json:"email" validate:"required,email" db:"email_address"`
	Age   int    `json:"age,omitempty" validate:"gte=18"`
}
```

A **tag** is just a string attached to a field. By convention it holds `key:"value"` pairs separated by spaces.
Go itself ignores tags; **libraries** read them:
- `encoding/json` reads `json:"..."` (field name, `omitempty`, `-`)
- validators read `validate:"..."`
- database libraries read `db:"..."`

Tags must be written exactly right: `json:"email"`, with no space after the colon. `go vet` warns about malformed tags.

---

## 2. Reflection basics

**Reflection** lets a program look at its own types and values at runtime: "What fields does this struct have?
What are their tags? Set this field to 42." That's how `json.Marshal` can encode *any* struct you give it.

```go
package main

import (
	"fmt"
	"reflect"
)

type Product struct {
	Name  string  `json:"name"`
	Price float64 `json:"price"`
	stock int     // unexported
}

func main() {
	p := Product{Name: "Pen", Price: 10.5, stock: 3}

	t := reflect.TypeOf(p)  // information about the TYPE
	v := reflect.ValueOf(p) // the actual VALUE

	fmt.Println(t.Name(), t.Kind()) // Product struct
	for i := range t.NumField() {
		f := t.Field(i)
		fmt.Printf("%-6s type=%-8s tag=%q exported=%v\n", f.Name, f.Type, f.Tag.Get("json"), f.IsExported())
		if f.IsExported() {
			fmt.Println("   value:", v.Field(i).Interface())
		}
	}
}
```

Output:

```
Product struct
Name   type=string   tag="name" exported=true
   value: Pen
Price  type=float64  tag="price" exported=true
   value: 10.5
stock  type=int      tag="" exported=false
```

### Changing values through reflection

You need a **pointer**, otherwise you'd be changing a copy:

```go
cfg := struct{ Port int }{}
v := reflect.ValueOf(&cfg).Elem()   // Elem() follows the pointer
v.FieldByName("Port").SetInt(8080)
fmt.Println(cfg.Port)               // 8080
```

### Type vs Kind

```go
type UserID int64
reflect.TypeOf(UserID(5)).Name() // "UserID"  ← the named type
reflect.TypeOf(UserID(5)).Kind() // int64     ← the underlying category
```

---

## 3. Project: a tiny validator

This is how validation libraries work inside:

```go
package main

import (
	"errors"
	"fmt"
	"reflect"
	"strconv"
	"strings"
)

type Signup struct {
	Name  string `validate:"required"`
	Email string `validate:"required,contains=@"`
	Age   int    `validate:"min=18"`
}

func Validate(s any) error {
	v := reflect.ValueOf(s)
	if v.Kind() == reflect.Pointer {
		v = v.Elem()
	}
	if v.Kind() != reflect.Struct {
		return errors.New("Validate expects a struct")
	}
	t := v.Type()

	var problems []error
	for i := range t.NumField() {
		field := t.Field(i)
		value := v.Field(i)
		for _, rule := range strings.Split(field.Tag.Get("validate"), ",") {
			name, arg, _ := strings.Cut(rule, "=")
			switch name {
			case "required":
				if value.IsZero() {
					problems = append(problems, fmt.Errorf("%s is required", field.Name))
				}
			case "contains":
				if !strings.Contains(value.String(), arg) {
					problems = append(problems, fmt.Errorf("%s must contain %q", field.Name, arg))
				}
			case "min":
				limit, _ := strconv.Atoi(arg)
				if value.CanInt() && value.Int() < int64(limit) {
					problems = append(problems, fmt.Errorf("%s must be at least %d", field.Name, limit))
				}
			}
		}
	}
	return errors.Join(problems...)
}

func main() {
	fmt.Println(Validate(Signup{Name: "", Email: "asha.example.com", Age: 16}))
}
```

Output:

```
Name is required
Email must contain "@"
Age must be at least 18
```

In real projects use `github.com/go-playground/validator/v10`, which works exactly this way with many more rules.

---

## 4. The cost of reflection

| Pro | Con |
|---|---|
| one function handles any type | 10–100× slower than normal code |
| enables JSON, ORMs, validators, config loaders | mistakes become **runtime panics** instead of compile errors |
| | harder to read and debug |

**Rule:** use reflection in libraries and frameworks, rarely in application code. If an interface or generics can do the job, use those.

---

## 5. Code generation: let a program write the boring code

Instead of runtime reflection, Go projects often **generate** normal Go code ahead of time. The generated code is
fast, type-checked by the compiler, and easy to step through in a debugger.

You put a special comment in a source file:

```go
//go:generate stringer -type=OrderStatus
type OrderStatus int

const (
	Pending OrderStatus = iota
	Paid
	Shipped
)
```

and run:

```bash
go install golang.org/x/tools/cmd/stringer@latest
go generate ./...
```

This creates `orderstatus_string.go` with a `String()` method that prints `Pending`, `Paid`, `Shipped`.
Generated files are committed to the repository like normal code.

Popular generators:

| Tool | Generates |
|---|---|
| `stringer` | `String()` methods for enum constants |
| `mockery` / `mockgen` | mock implementations of interfaces for tests |
| `sqlc` | type-safe database functions from SQL queries |
| `protoc-gen-go`, `buf` | Protobuf and gRPC code from `.proto` files |
| `oapi-codegen` | HTTP server/client code from an OpenAPI spec |
| `wire` | dependency-injection wiring (Chapter 18) |

Writing your own generator: Go ships packages to parse Go source (`go/parser`, `go/ast`) and format output
(`go/format`); combine them with `text/template`.

---

## 6. Other compiler directives

```go
//go:embed templates/*.html
var templates embed.FS // files baked into the binary at build time

//go:build linux
// (at the top of a file) — compile this file only on Linux
```

`//go:embed` is great for shipping HTML templates, SQL migrations or static files inside a single binary.

---

## 7. Wrapping instead of "magic proxies"

Some frameworks in other languages inject behavior invisibly (for example, automatically timing or retrying every
method). Go does it explicitly by wrapping an interface:

```go
type Repo interface {
	Save(ctx context.Context, o Order) error
}

type timedRepo struct{ next Repo }

func (r timedRepo) Save(ctx context.Context, o Order) error {
	start := time.Now()
	err := r.next.Save(ctx, o)
	log.Printf("Save took %v (err=%v)", time.Since(start), err)
	return err
}

// repo := timedRepo{next: postgresRepo}  ← callers don't know or care
```

Explicit, type-safe, and you can see exactly what happens.

---

## Practice

1. Write `PrintFields(v any)` that prints every exported field's name, type and value, recursing into nested structs.
2. Write a config loader: fill a struct from environment variables using tags like `env:"PORT" default:"8080"`
   (support string, int and bool fields).
3. Write a function that masks every string field tagged `sensitive:"true"` before logging the struct.
4. Use `stringer` to generate `String()` for an enum and print a value.
5. Embed an `index.html` with `//go:embed` and serve it from an HTTP handler.

---

## Interview check
- What is a struct tag? Who reads it?
- What is reflection and when is it appropriate?
- Why do you need a pointer to modify a value via reflection?
- What is `go generate`? Why do Go projects prefer code generation over runtime magic?
- What does `//go:embed` do?
