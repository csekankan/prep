# Chapter 01 — Go Basics

## What you'll learn
- Variables and types: how a program remembers things
- Decisions (`if`, `switch`) and repetition (`for`)
- Functions: named, reusable pieces of code
- Pointers: sharing instead of copying
- `defer`: guaranteed cleanup
- The traps interviewers love to ask about

---

## 1. Variables: named boxes for values

A **variable** is a name for a piece of memory that holds a value. A **type** says what kind of value fits
in the box (a number, some text, true/false…). Go checks types when compiling, so you can't accidentally put
text into a number box.

```go
package main

import "fmt"

func main() {
	var age int = 30  // full form: var name type = value
	var city = "Pune" // type inferred from the value (string)
	price := 99.5     // short form (only inside functions): most common
	var isAdmin bool  // no value given → gets the "zero value": false

	age = age + 1 // change the value
	fmt.Println(age, city, price, isAdmin)
}
```

Output:

```
31 Pune 99.5 false
```

### Zero values

In Go, a variable is **never** "uninitialized garbage". If you don't give a value, it gets the type's zero value:

| Type | Zero value |
|---|---|
| numbers (`int`, `float64`…) | `0` |
| `string` | `""` (empty text) |
| `bool` | `false` |
| pointers, slices, maps, channels, functions, interfaces | `nil` (means "nothing") |

### Constants

```go
const MaxUsers = 1000 // can never change
const Pi = 3.14159
```

---

## 2. Basic types

| Type | Holds | Example |
|---|---|---|
| `int` | whole numbers (64-bit on modern machines) | `42`, `-7` |
| `int64`, `int32`, `int8` | whole numbers of a specific size | |
| `uint`, `uint8` (= `byte`) | non-negative whole numbers | `255` |
| `float64` | decimal numbers | `3.14` |
| `string` | text | `"hello"` |
| `bool` | true or false | `true` |
| `rune` | one Unicode character (stored as a number) | `'₹'` |

**Go never converts types automatically.** You must say so:

```go
var a int32 = 10
var b int64 = int64(a) // explicit conversion
var f float64 = float64(b) / 3
```

### Operators

```go
x := 7
y := 2
fmt.Println(x+y, x-y, x*y, x/y, x%y) // 9 5 14 3 1   ← integer division drops the fraction
fmt.Println(float64(x) / float64(y)) // 3.5
fmt.Println(x > y && y > 0)          // true   (&& = AND, || = OR, ! = NOT)
x += 5                               // same as x = x + 5
x++                                  // add 1
```

### Traps you must know

```go
// 1. Overflow wraps around silently
var u uint8 = 255
u++
fmt.Println(u) // 0

// 2. Decimal numbers are approximate
a, b := 0.1, 0.2
fmt.Println(a+b == 0.3) // false!  → never store money as float64; store paise/cents as int64

// 3. len() of a string counts BYTES, not characters
fmt.Println(len("héllo")) // 6, because é takes 2 bytes
```

---

## 3. Making decisions: `if` and `switch`

```go
temperature := 38

if temperature > 40 {
	fmt.Println("too hot")
} else if temperature > 30 {
	fmt.Println("hot")
} else {
	fmt.Println("fine")
}
```

`if` can run a short statement first. The variable only exists inside the `if`/`else`:

```go
if n := len(name); n == 0 {
	fmt.Println("name is required")
} else {
	fmt.Println("name has", n, "bytes")
}
```

`switch` is a cleaner chain of `if`s. Go stops after the matching case (no `break` needed):

```go
statusCode := 404

switch {
case statusCode >= 500:
	fmt.Println("server error")
case statusCode >= 400:
	fmt.Println("client error") // ← prints this
case statusCode >= 200:
	fmt.Println("success")
default:
	fmt.Println("unknown")
}

day := "sat"
switch day {
case "sat", "sun":
	fmt.Println("weekend")
default:
	fmt.Println("weekday")
}
```

---

## 4. Repeating: `for` (Go's only loop)

```go
// classic: start; condition; step
for i := 0; i < 3; i++ {
	fmt.Println("attempt", i)
}

// like "while"
balance := 100
for balance > 0 {
	balance -= 30
}

// count from 0 to 4 (Go 1.22+)
for i := range 5 {
	fmt.Print(i, " ")
}

// forever (until break or return): used for servers and workers
for {
	// wait for work...
	break
}

// skip / stop
for i := range 10 {
	if i%2 == 0 {
		continue // skip even numbers
	}
	if i > 7 {
		break // leave the loop
	}
	fmt.Println(i) // 1 3 5 7
}
```

---

## 5. Functions

A function is a named block of code that takes inputs (**parameters**) and gives back outputs (**return values**).

```go
package main

import (
	"errors"
	"fmt"
)

// add takes two ints and returns one int
func add(a, b int) int {
	return a + b
}

// divide returns TWO values: the result and an error.
// This (value, error) pair is the most important pattern in Go.
func divide(a, b int) (int, error) {
	if b == 0 {
		return 0, errors.New("cannot divide by zero")
	}
	return a / b, nil // nil error = success
}

func main() {
	fmt.Println(add(2, 3)) // 5

	result, err := divide(10, 0)
	if err != nil {
		fmt.Println("error:", err) // error: cannot divide by zero
		return
	}
	fmt.Println(result)
}
```

More function features:

```go
// any number of arguments ("variadic")
func sum(nums ...int) int {
	total := 0
	for _, n := range nums {
		total += n
	}
	return total
}
// sum(1, 2, 3) → 6

// ignore a return value with _
q, _ := divide(9, 3)
```

Go has **no default parameter values** and **no two functions with the same name** in one package. Give them
different names (`NewServer`, `NewTLSServer`) or use the patterns in Chapter 17.

---

## 6. Pointers: sharing instead of copying

When you pass a variable to a function, Go **copies** it. The function works on its own copy.

A **pointer** is the *address* of a variable: "the box is over there". Passing a pointer lets the function change
the original.

```go
package main

import "fmt"

func doubleCopy(n int) { n = n * 2 }   // changes a copy only
func doublePtr(n *int) { *n = *n * 2 } // changes the original

func main() {
	x := 10
	doubleCopy(x)
	fmt.Println(x) // 10

	doublePtr(&x)  // &x = "address of x"
	fmt.Println(x) // 20
}
```

| Symbol | Meaning |
|---|---|
| `*int` | the type "pointer to an int" |
| `&x` | "give me the address of x" |
| `*p` | "the value at the address p" |

A pointer that points nowhere is `nil`. Using `*p` when `p` is `nil` crashes the program
(`panic: nil pointer dereference`). Make sure a pointer isn't nil before using it.

---

## 7. `defer`: run this when the function ends

```go
func process() {
	fmt.Println("open file")
	defer fmt.Println("close file") // scheduled, runs when process() returns
	fmt.Println("work with file")
}
```

Output:

```
open file
work with file
close file
```

Backend code uses `defer` constantly to **guarantee cleanup**: closing files, network connections, database
rows, unlocking locks. It runs even if the function returns early or crashes.
Several defers run in reverse order (last in, first out).

---

## 8. Packages and visibility

```go
package pricing

func Total(items []int) int { return applyTax(sum(items)) } // Capital T: usable from other packages
func applyTax(x int) int    { return x * 118 / 100 }        // lowercase: private to package pricing

func sum(xs []int) int {
	t := 0
	for _, x := range xs {
		t += x
	}
	return t
}
```

Naming conventions:
- `camelCase` for private names, `PascalCase` for exported ones: `userID`, `HTTPServer` (keep acronyms all-caps).
- Short names for short scopes (`i`, `err`, `ctx`), descriptive names for wider scopes.
- Package names: short, lowercase, one word (`orders`, `auth`).

---

## Common mistakes

| Mistake | Fix |
|---|---|
| Declared a variable and didn't use it → compile error | Use it, remove it, or assign it to `_` |
| `x := 1` inside an `if` block "doesn't update" the outer `x` | `:=` creates a NEW variable (shadowing). Use `=` to assign to the existing one. |
| Using `float64` for money | Use `int64` in the smallest unit (paise/cents) |
| Ignoring the error from a function | Always check `if err != nil` |
| Dereferencing a nil pointer | Check `if p != nil` first |

---

## Practice

1. Write `isEven(n int) bool`.
2. Write a loop that prints the numbers 1–20, but prints "Fizz" for multiples of 3, "Buzz" for multiples of 5,
   and "FizzBuzz" for both.
3. Write `safeDivide(a, b float64) (float64, error)` that returns an error when `b == 0`.
4. Write `swap(a, b *int)` that swaps two variables' values.
5. Simulate a retry loop: try up to 5 times, "succeed" on attempt 3, print each attempt, and stop on success.

<details>
<summary>Solutions</summary>

```go
package main

import (
	"errors"
	"fmt"
)

func isEven(n int) bool { return n%2 == 0 }

func safeDivide(a, b float64) (float64, error) {
	if b == 0 {
		return 0, errors.New("division by zero")
	}
	return a / b, nil
}

func swap(a, b *int) { *a, *b = *b, *a }

func main() {
	fmt.Println(isEven(4))

	for i := 1; i <= 20; i++ {
		switch {
		case i%15 == 0:
			fmt.Println("FizzBuzz")
		case i%3 == 0:
			fmt.Println("Fizz")
		case i%5 == 0:
			fmt.Println("Buzz")
		default:
			fmt.Println(i)
		}
	}

	if _, err := safeDivide(1, 0); err != nil {
		fmt.Println("error:", err)
	}

	x, y := 1, 2
	swap(&x, &y)
	fmt.Println(x, y) // 2 1

	for attempt := 1; attempt <= 5; attempt++ {
		fmt.Println("attempt", attempt)
		if attempt == 3 {
			fmt.Println("success")
			break
		}
	}
}
```
</details>

---

## Interview check
- What is a zero value? What is the zero value of a string, an int, a pointer?
- Why should you not use `float64` for money?
- Does Go pass arguments by value or by reference? How do you let a function modify a caller's variable?
- What does `defer` do and when does it run?
- How does Go decide whether a name is public or private?
