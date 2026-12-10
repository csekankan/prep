# Chapter 03 — Strings and Text

## What you'll learn
- What a string really is (bytes, characters, UTF-8)
- Building strings efficiently
- Comparing, searching, splitting, converting
- Formatting output
- Regular expressions (pattern matching)

Backends process text all day: request paths, headers, JSON, log lines, user input.

---

## 1. What a string is

A Go string is a **read-only sequence of bytes**, usually holding text in **UTF-8** encoding.

- English letters take 1 byte each. Characters like `é` take 2 bytes; `₹` takes 3; many emoji take 4.
- **Strings can't be changed** after creation ("immutable"). Every "modification" creates a new string.

```go
package main

import (
	"fmt"
	"unicode/utf8"
)

func main() {
	s := "Price: ₹500"
	fmt.Println(len(s))                    // 13 bytes
	fmt.Println(utf8.RuneCountInString(s)) // 11 characters
	fmt.Println(s[0])                      // 80 (the byte for 'P')
	fmt.Println(s[0:5])                    // "Price"

	for i, ch := range s { // range decodes characters ("runes")
		fmt.Printf("%d:%c ", i, ch)
	}
}
```

A **rune** is one Unicode character (a code point), stored as a number (`int32`).
Use `[]rune(s)` when you need to work character by character:

```go
func reverse(s string) string {
	r := []rune(s)
	for i, j := 0, len(r)-1; i < j; i, j = i+1, j-1 {
		r[i], r[j] = r[j], r[i]
	}
	return string(r)
}
// reverse("héllo") → "olléh"   (reversing bytes would garble é)
```

---

## 2. Building strings efficiently

Because strings are immutable, `s += "x"` in a loop creates a new string each time. With 100,000 iterations
that's very slow. Use `strings.Builder`:

```go
var sb strings.Builder
for i := range 3 {
	fmt.Fprintf(&sb, "row-%d;", i)
}
fmt.Println(sb.String()) // row-0;row-1;row-2;

// Joining a list
fmt.Println(strings.Join([]string{"a", "b", "c"}, ", ")) // a, b, c
```

---

## 3. The `strings` toolbox

```go
s := "  Hello, Go World  "

strings.TrimSpace(s)                    // "Hello, Go World"
strings.ToLower("GoLang")               // "golang"
strings.Contains("backend", "end")      // true
strings.HasPrefix("/api/users", "/api") // true
strings.HasSuffix("photo.png", ".png")  // true
strings.Index("golang", "lang")         // 2  (-1 if not found)
strings.Split("a,b,c", ",")             // ["a" "b" "c"]
strings.Fields("  go   is fun ")        // ["go" "is" "fun"]  (split on any spaces)
strings.ReplaceAll("a-b-c", "-", "_")   // "a_b_c"
strings.Repeat("=", 10)                 // "=========="
strings.TrimPrefix("Bearer abc123", "Bearer ") // "abc123"
strings.EqualFold("Go", "GO")           // true (case-insensitive compare)

// Cut: split once around a separator (great for "key=value")
key, value, found := strings.Cut("user=asha", "=")
// key="user", value="asha", found=true
```

Comparing strings: just use `==`, `<`, `>`.

---

## 4. Converting between strings and numbers

```go
import "strconv"

n, err := strconv.Atoi("42")         // string → int
if err != nil {
	// "abc" or "" would give an error: always check!
}
s := strconv.Itoa(42)                 // int → string "42"
f, _ := strconv.ParseFloat("9.99", 64)
b, _ := strconv.ParseBool("true")
big, _ := strconv.ParseInt("9000000000", 10, 64) // base 10, 64-bit
```

**Trap:** `string(65)` gives `"A"` (the character with code 65), **not** `"65"`. Use `strconv.Itoa`.

---

## 5. Formatting output with `fmt`

```go
name, items, total := "Asha", 3, 1499.5

fmt.Printf("%s bought %d items for ₹%.2f\n", name, items, total)
// Asha bought 3 items for ₹1499.50

msg := fmt.Sprintf("order-%05d", 42) // returns a string: "order-00042"
```

| Verb | Prints | Example |
|---|---|---|
| `%v` | any value, default format | `{Asha 30}` |
| `%+v` | struct with field names | `{Name:Asha Age:30}` |
| `%T` | the type | `main.User` |
| `%d` | integer | `42` |
| `%f`, `%.2f` | decimal | `3.14` |
| `%s` | string | `hello` |
| `%q` | quoted string | `"hello"` |
| `%x` | hexadecimal | `ff` |
| `%t` | bool | `true` |
| `%-10s` / `%10s` | left / right aligned in 10 columns | |
| `\n` | new line | |

**Templates** generate longer text such as emails:

```go
import "text/template"

t := template.Must(template.New("mail").Parse("Hi {{.Name}}, your order #{{.ID}} has shipped.\n"))
t.Execute(os.Stdout, map[string]any{"Name": "Asha", "ID": 42})
// Hi Asha, your order #42 has shipped.
```

For HTML pages use `html/template`. It automatically escapes user input, which protects against
cross-site scripting (XSS) attacks (Chapter 14).

---

## 6. Regular expressions

A **regular expression** (regex) is a mini-language for describing text patterns, such as
"4 digits, a dash, 4 digits".

| Pattern | Means |
|---|---|
| `\d` | a digit 0–9 |
| `\w` | a letter, digit or underscore |
| `\s` | whitespace |
| `.` | any character |
| `+` / `*` / `?` | one or more / zero or more / optional |
| `{4}` | exactly 4 times |
| `^` / `$` | start / end of text |
| `[a-z]` | any character in the range |
| `( )` | capture group (extract this part) |

```go
package main

import (
	"fmt"
	"regexp"
)

// Compile ONCE (package level), reuse many times. Compiling is slow.
var (
	phoneRe = regexp.MustCompile(`^\d{10}$`)
	cardRe  = regexp.MustCompile(`\d{4}-\d{4}-\d{4}-(\d{4})`)
	logRe   = regexp.MustCompile(`^(\S+) (INFO|WARN|ERROR) (.*)$`)
)

func main() {
	fmt.Println(phoneRe.MatchString("9876543210")) // true
	fmt.Println(phoneRe.MatchString("98765"))      // false

	// Mask a card number, keep the last 4 digits ($1 = first capture group)
	fmt.Println(cardRe.ReplaceAllString("card 1234-5678-9012-3456", "****-****-****-$1"))
	// card ****-****-****-3456

	// Extract parts of a log line
	m := logRe.FindStringSubmatch("2026-12-06T10:00:00Z ERROR db timeout")
	fmt.Println("level:", m[2], "| message:", m[3]) // level: ERROR | message: db timeout

	fmt.Println(regexp.MustCompile(`#\w+`).FindAllString("learning #golang for #backend", -1))
	// [#golang #backend]
}
```

Go's regex engine (RE2) **always runs in linear time**, so a malicious input can't freeze your server
(some other languages' regex engines can be attacked this way, which is called "ReDoS"). The trade-off is that a
few advanced features (backreferences, lookahead) aren't supported.

**Don't overuse regex.** `strings.HasPrefix`, `Contains` and `Cut` are simpler and much faster for simple checks.
For emails and URLs use `net/mail.ParseAddress` and `net/url.Parse`.

---

## Common mistakes

| Mistake | Fix |
|---|---|
| `len(s)` to count characters | `utf8.RuneCountInString(s)` |
| Reversing or slicing bytes of non-English text | convert to `[]rune` first |
| `s += x` in a big loop | `strings.Builder` |
| `string(n)` to convert a number | `strconv.Itoa(n)` |
| Compiling a regex inside a function called on every request | compile once at package level |
| Ignoring the `strconv` error | invalid input is common; always check |

---

## Practice

1. Check whether a sentence is a palindrome, ignoring case, spaces and punctuation
   ("A man, a plan, a canal: Panama" → true).
2. Count how many times each word appears in a paragraph (case-insensitive).
3. Parse `"name=Asha;age=30;city=Pune"` into a `map[string]string`.
4. Mask an email: `asha.k@gmail.com` → `a****@gmail.com`.

<details>
<summary>Solutions</summary>

```go
package main

import (
	"fmt"
	"strings"
	"unicode"
)

func isPalindrome(s string) bool {
	var r []rune
	for _, ch := range strings.ToLower(s) {
		if unicode.IsLetter(ch) || unicode.IsDigit(ch) {
			r = append(r, ch)
		}
	}
	for i, j := 0, len(r)-1; i < j; i, j = i+1, j-1 {
		if r[i] != r[j] {
			return false
		}
	}
	return true
}

func parseKV(s string) map[string]string {
	out := map[string]string{}
	for _, part := range strings.Split(s, ";") {
		if k, v, ok := strings.Cut(part, "="); ok {
			out[k] = v
		}
	}
	return out
}

func maskEmail(e string) string {
	user, domain, ok := strings.Cut(e, "@")
	if !ok || user == "" {
		return e
	}
	return user[:1] + "****@" + domain
}

func main() {
	fmt.Println(isPalindrome("A man, a plan, a canal: Panama")) // true

	counts := map[string]int{}
	for _, w := range strings.Fields(strings.ToLower("Go is fun. go is fast")) {
		counts[strings.Trim(w, ".,!?")]++
	}
	fmt.Println(counts)

	fmt.Println(parseKV("name=Asha;age=30;city=Pune"))
	fmt.Println(maskEmail("asha.k@gmail.com"))
}
```
</details>

---

## Interview check
- What's the difference between a byte and a rune? Why does `len("₹")` return 3?
- Why is `+=` in a loop slow, and what do you use instead?
- Why should regexes be compiled once?
- What makes Go's regex engine safe against ReDoS attacks?
