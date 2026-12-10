# Chapter 00 — Start Here

## What you'll learn
- What a backend is and what a backend engineer does
- Why Go is popular for backends
- How to install Go and run your first program
- How a Go project is organized

---

## 1. What is a "backend"?

When you order food in an app:

1. The **app on your phone** (the *frontend* / *client*) shows menus and buttons.
2. When you tap "Order", the app sends a **request** over the internet to a **server**.
3. A program on that server (the **backend**) checks you're logged in, checks the restaurant is open, saves
   the order in a **database**, charges your card by calling a payment company's **API**, and sends back a
   **response**: "Order #123 confirmed".

```
 [Phone app] --request--> [Backend service] ---> [Database]
             <--response--        |
                                  +--> [Payment API]
                                  +--> [Notification service]
```

A backend engineer builds and runs that middle box. The daily concerns are:
- **Correctness**: never charge a card twice, never lose an order.
- **Concurrency**: thousands of users at the same moment.
- **Networking**: talking to other services reliably, with timeouts and retries.
- **Data**: storing and querying it efficiently.
- **Security**: protecting passwords and personal data.
- **Operations**: logs, metrics, deployment, staying up at 3 AM.

This guide covers all of them.

---

## 2. Why Go?

Go (also called Golang) was created at Google in 2009 for building servers.

- **Simple.** Small language, about 25 keywords. You can learn the whole language in a few weeks.
- **Fast.** Compiled to native machine code, so programs start instantly and run quickly.
- **Built for concurrency.** Running 100,000 tasks at once is normal in Go.
- **One file to deploy.** `go build` produces a single program file containing everything it needs.
- **Batteries included.** The standard library has an HTTP server, JSON, cryptography, testing, and more.

Docker, Kubernetes, Prometheus, Terraform and many company backends (Uber, Cloudflare, Twitch, PayPal) are written in Go.

---

## 3. Install Go

1. Go to <https://go.dev/dl/> and download the installer for your system (macOS: the `.pkg` file).
2. Run it.
3. Open a **new** terminal and check:

```bash
go version
```

You should see something like `go version go1.24.4 darwin/arm64`.

**Editor:** install VS Code or Cursor, then the official **Go** extension. It gives you autocompletion,
formatting on save, and inline errors. When it asks to install tools (`gopls`, etc.), say yes.

---

## 4. Your first program

```bash
mkdir -p ~/go-practice/hello
cd ~/go-practice/hello
go mod init hello
```

`go mod init hello` creates a file named `go.mod`. It marks this folder as a Go **module** (a project) named `hello`.

Create `main.go`:

```go
package main

import "fmt"

func main() {
	fmt.Println("Hello, backend world!")
}
```

Run it:

```bash
go run .
```

Output:

```
Hello, backend world!
```

### Line by line

| Line | Meaning |
|---|---|
| `package main` | Every Go file belongs to a *package* (a group of related files). `main` is special: it means "this is a runnable program". |
| `import "fmt"` | Use the standard `fmt` package ("format"), which prints text. |
| `func main() { ... }` | Defines a function named `main`. The program starts here and ends when `main` finishes. |
| `fmt.Println(...)` | Calls the `Println` function from `fmt`: print a line. |

### Build a real program file

```bash
go build -o hello .
./hello
```

`go build` creates an executable file named `hello`. You can copy that single file to another machine with the
same operating system and run it. Nothing else needs to be installed there.

---

## 5. The essential commands

| Command | What it does |
|---|---|
| `go run .` | Compile and run the program in this folder |
| `go build -o app .` | Create an executable named `app` |
| `go fmt ./...` | Auto-format all code (Go has one official style; your editor does this on save) |
| `go vet ./...` | Find likely bugs |
| `go test ./...` | Run tests (Chapter 12) |
| `go get github.com/x/y` | Download a third-party library |
| `go mod tidy` | Clean up the dependency list |
| `go doc fmt.Println` | Show documentation for something |

`./...` means "this folder and all folders inside it".

---

## 6. How a Go project is organized

```
myservice/
├── go.mod             ← module name + Go version + dependencies
├── go.sum             ← checksums of dependencies (auto-generated, commit it)
├── main.go            ← package main: where the program starts
└── internal/
    └── orders/
        ├── orders.go  ← package orders
        └── orders_test.go
```

- **One folder = one package.** All `.go` files in a folder share the same `package` name.
- To use code from another package: `import "myservice/internal/orders"`, then call `orders.Something()`.
- **Capital letter = visible outside the package.** `orders.Create()` can be used by other packages;
  `orders.validate()` (lowercase) is private to the `orders` package. That's the whole visibility system.

---

## 7. Reading error messages

Change `Println` to `Printn` and run again:

```
./main.go:6:6: undefined: fmt.Printn
```

This means: file `main.go`, line 6, column 6, there's no function called `Printn` in `fmt`.
Go refuses to compile code with errors, unused variables, or unused imports. That strictness catches many bugs early.

---

## Practice

1. Print your name and your favorite food on two separate lines.
2. Use `fmt.Println("2 + 3 =", 2+3)`. What prints? (Hint: `Println` puts spaces between items.)
3. Add an import you don't use, like `"os"`, and run. Read the error.
4. Build an executable with `go build` and run it directly.

## Interview check
- What does `package main` mean?
- What does `go build` produce, and why is that useful for deploying a server?
- How do you make a function visible to other packages?
