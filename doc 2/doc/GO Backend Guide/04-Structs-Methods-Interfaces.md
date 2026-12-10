# Chapter 04 — Structs, Methods and Interfaces (Go's Take on "Objects")

## What you'll learn
- **Structs**: group related data (a User, an Order)
- **Methods**: functions that belong to a type
- **Constructors** and **encapsulation**: protecting data from invalid changes
- **Interfaces**: write code that works with many types ("polymorphism")
- **Embedding**: reuse code by composition
- Enums, and the famous "nil interface" trap

Many languages organize code with *classes* and *inheritance* ("object-oriented programming", OOP).
Go deliberately has neither. It gets the same benefits with simpler tools, and this chapter shows how.

---

## 1. Structs: grouping data

```go
package main

import "fmt"

type User struct { // define a new type called User
	ID    int
	Name  string
	Email string
	Admin bool
}

func main() {
	u := User{ID: 1, Name: "Asha", Email: "asha@x.com"} // Admin gets its zero value: false
	u.Name = "Asha K"                                   // fields are accessed with a dot
	fmt.Println(u.Name, u.Admin)                        // Asha K false
	fmt.Printf("%+v\n", u)                              // {ID:1 Name:Asha K Email:asha@x.com Admin:false}

	p := &u               // pointer to u
	p.Email = "new@x.com" // Go automatically follows the pointer (no need for (*p).Email)
	fmt.Println(u.Email)  // new@x.com
}
```

**Structs are copied when assigned or passed to functions.** To share one struct, pass a pointer (`*User`).

---

## 2. Methods: functions attached to a type

```go
type Rectangle struct {
	Width, Height float64
}

// (r Rectangle) is the "receiver": the value the method is called on
func (r Rectangle) Area() float64 {
	return r.Width * r.Height
}

// Pointer receiver (*Rectangle): the method can MODIFY the original
func (r *Rectangle) Scale(f float64) {
	r.Width *= f
	r.Height *= f
}

func main() {
	rect := Rectangle{Width: 3, Height: 4}
	fmt.Println(rect.Area()) // 12
	rect.Scale(2)
	fmt.Println(rect.Area()) // 48
}
```

### Value receiver or pointer receiver?

| Use a **pointer receiver** `(r *T)` when… | Use a **value receiver** `(r T)` when… |
|---|---|
| the method changes the struct | the struct is small and the method only reads |
| the struct is large (avoid copying) | the type is a simple value (like a `Money` amount) |
| the struct contains a lock (`sync.Mutex`) | |

Rule of thumb: if any method needs a pointer receiver, give all methods of that type pointer receivers.

---

## 3. Constructors and encapsulation

**Encapsulation** means hiding a type's internal data so it can only be changed through methods that keep it valid.
In Go, lowercase fields are invisible outside the package.

```go
package wallet

import "errors"

type Wallet struct {
	owner   string
	balance int64 // in paise; lowercase = other packages can't touch it directly
}

// New is a "constructor": a normal function that builds a valid Wallet.
func New(owner string) *Wallet {
	return &Wallet{owner: owner}
}

func (w *Wallet) Deposit(amount int64) error {
	if amount <= 0 {
		return errors.New("deposit must be positive")
	}
	w.balance += amount
	return nil
}

func (w *Wallet) Withdraw(amount int64) error {
	if amount > w.balance {
		return errors.New("insufficient funds")
	}
	w.balance -= amount
	return nil
}

func (w *Wallet) Balance() int64 { return w.balance } // read-only access ("getter", no "Get" prefix in Go)
```

Other packages must use `wallet.New(...)`, `Deposit` and `Withdraw`, so the balance can never go negative
through a bug elsewhere.

---

## 4. Interfaces: "anything that can do X"

An **interface** lists methods. Any type that has those methods automatically satisfies the interface.
There's no `implements` keyword.

Analogy: a power socket doesn't care whether you plug in a lamp or a phone charger, only that the plug fits.

```go
package main

import "fmt"

// Notifier is anything that can send a notification.
type Notifier interface {
	Notify(to, message string) error
}

type EmailNotifier struct{ From string }

func (e EmailNotifier) Notify(to, msg string) error {
	fmt.Printf("[email from %s] to %s: %s\n", e.From, to, msg)
	return nil
}

type SMSNotifier struct{}

func (SMSNotifier) Notify(to, msg string) error {
	fmt.Printf("[sms] to %s: %s\n", to, msg)
	return nil
}

// This function works with ANY Notifier, including ones written in the future.
func NotifyAll(notifiers []Notifier, to, msg string) {
	for _, n := range notifiers {
		n.Notify(to, msg)
	}
}

func main() {
	NotifyAll([]Notifier{EmailNotifier{From: "shop@x.com"}, SMSNotifier{}}, "asha", "Order shipped")
}
```

Output:

```
[email from shop@x.com] to asha: Order shipped
[sms] to asha: Order shipped
```

Using one piece of code with many types like this is called **polymorphism**.

### Why interfaces matter so much in backends

- **Swap implementations**: Postgres in production, an in-memory fake in tests.
- **Testing**: your order service depends on a `PaymentGateway` interface, so tests can pass a fake that
  never charges a real card (Chapter 12).
- **Small is beautiful**: the most-used interfaces in Go have one method: `io.Reader`, `io.Writer`,
  `fmt.Stringer`, `error`.

Go proverb: *"Accept interfaces, return structs."* Functions take interfaces as parameters (flexible)
and return concrete types (clear).

### The built-in interfaces you'll meet everywhere

```go
type Stringer interface { String() string } // how a value prints with fmt
type error interface { Error() string }      // every error in Go
```

```go
type Status int

func (s Status) String() string { return [...]string{"PENDING", "PAID", "SHIPPED"}[s] }
// fmt.Println(Status(1)) prints PAID
```

### Checking the concrete type: type assertion and type switch

```go
var n Notifier = EmailNotifier{From: "a@x.com"}

if e, ok := n.(EmailNotifier); ok { // "is n an EmailNotifier?"
	fmt.Println("email from", e.From)
}

switch v := n.(type) {
case EmailNotifier:
	fmt.Println("email", v.From)
case SMSNotifier:
	fmt.Println("sms")
}
```

### `any`: the empty interface

`any` (also written `interface{}`) has no methods, so **every** type satisfies it. It's used for "I don't know the
type in advance" (JSON decoding, printing). Avoid it in your own APIs; you lose type checking.

---

## 5. Embedding: reuse by composition

Instead of inheritance ("a Manager **is an** Employee"), Go uses composition ("an OrderService **has a** Logger").
**Embedding** puts one struct inside another and makes its methods directly callable:

```go
type Logger struct{ Prefix string }

func (l Logger) Log(msg string) { fmt.Println(l.Prefix, msg) }

type OrderService struct {
	Logger // embedded: no field name
	orders []string
}

func (s *OrderService) Create(id string) {
	s.orders = append(s.orders, id)
	s.Log("created order " + id) // Log is "promoted" from Logger
}

func main() {
	s := &OrderService{Logger: Logger{Prefix: "[orders]"}}
	s.Create("A1") // [orders] created order A1
}
```

Common use: share audit fields across many types.

```go
type Audit struct {
	CreatedAt time.Time
	UpdatedAt time.Time
}

type Product struct {
	Audit // every Product has CreatedAt / UpdatedAt
	ID    int
	Name  string
}
```

---

## 6. Enums with `iota`

Go has no `enum` keyword. You make a named type plus constants; `iota` counts 0, 1, 2…

```go
type OrderStatus int

const (
	Pending OrderStatus = iota // 0
	Paid                       // 1
	Shipped                    // 2
	Cancelled                  // 3
)

func (s OrderStatus) String() string {
	switch s {
	case Pending:
		return "PENDING"
	case Paid:
		return "PAID"
	case Shipped:
		return "SHIPPED"
	case Cancelled:
		return "CANCELLED"
	}
	return "UNKNOWN"
}
```

---

## 7. The "nil interface" trap ⭐ (a classic interview question)

An interface value holds two things: a **type** and a **value**. It equals `nil` only when *both* are empty.

```go
type MyError struct{}

func (*MyError) Error() string { return "something failed" }

func check(fail bool) error {
	var e *MyError // a nil pointer of type *MyError
	if fail {
		e = &MyError{}
	}
	return e // returns (type=*MyError, value=nil) → NOT a nil interface!
}

func main() {
	err := check(false)
	fmt.Println(err == nil) // false  ← surprise!
}
```

Fix: on success, `return nil` directly.

---

## Common mistakes

| Mistake | Fix |
|---|---|
| Method changes don't "stick" | use a pointer receiver `(s *T)` |
| Making every field public | lowercase fields + constructor + methods |
| Big interfaces with 10+ methods | small interfaces defined where they're used |
| Returning a typed nil pointer as `error` | return literal `nil` |
| Copying a struct that contains a `sync.Mutex` | pass pointers; `go vet` warns about this |

---

## Practice

1. Create a `BankAccount` with private balance, `Deposit`, `Withdraw` (error if insufficient), and `Balance`.
2. Define a `Shape` interface with `Area() float64`, implement `Circle` and `Rectangle`, and print the total area of a `[]Shape`.
3. Define a `PaymentMethod` interface `Pay(amount int64) string` with `Card`, `UPI` and `Wallet` implementations,
   each charging a different fee.
4. Add a `String()` method to a `Money` type so `fmt.Println(Money(12345))` prints `₹123.45`.

<details>
<summary>Solutions (2 and 4)</summary>

```go
package main

import (
	"fmt"
	"math"
)

type Shape interface{ Area() float64 }

type Circle struct{ R float64 }
type Rectangle struct{ W, H float64 }

func (c Circle) Area() float64    { return math.Pi * c.R * c.R }
func (r Rectangle) Area() float64 { return r.W * r.H }

type Money int64 // paise

func (m Money) String() string { return fmt.Sprintf("₹%d.%02d", m/100, m%100) }

func main() {
	shapes := []Shape{Circle{1}, Rectangle{2, 3}}
	total := 0.0
	for _, s := range shapes {
		total += s.Area()
	}
	fmt.Printf("%.2f\n", total) // 9.14
	fmt.Println(Money(12345))   // ₹123.45
}
```
</details>

---

## Interview check
- How does Go do OOP without classes and inheritance?
- When do you use a pointer receiver?
- How does a type "implement" an interface in Go?
- What's the difference between embedding and inheritance?
- Explain why a function can return an `error` that is `!= nil` even though it returned a nil pointer.
