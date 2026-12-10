# Chapter 10 — Web Servers and REST APIs

## What you'll learn
- How HTTP works: methods, paths, status codes, headers, bodies
- What a REST API is
- Building an HTTP server with Go's standard library: routing, JSON, path and query parameters
- **Middleware**: logging, recovery, authentication, timeouts
- Validation, error responses, pagination
- File uploads, sessions and cookies
- **Graceful shutdown**
- gRPC: a faster alternative to REST for service-to-service calls

---

## 1. HTTP in plain words

A client sends a **request**, the server returns a **response**. Both are text-like messages:

```
POST /orders HTTP/1.1                    ← method, path, version
Host: api.shop.com                       ← headers (metadata)
Content-Type: application/json
Authorization: Bearer eyJhbGc...

{"product_id": 42, "qty": 2}             ← body (optional)
```

```
HTTP/1.1 201 Created                     ← status code
Content-Type: application/json

{"id": 1001, "status": "PENDING"}
```

### Methods (what you want to do)

| Method | Meaning | Safe to repeat? |
|---|---|---|
| `GET` | read | yes |
| `POST` | create / perform an action | **no** (may create duplicates) |
| `PUT` | replace entirely | yes (idempotent) |
| `PATCH` | modify partially | depends |
| `DELETE` | delete | yes |

"Idempotent" means doing it twice has the same effect as doing it once.

### Status codes (what happened)

| Range | Meaning | Common ones |
|---|---|---|
| 2xx | success | 200 OK, 201 Created, 204 No Content |
| 3xx | go elsewhere | 301 Moved Permanently, 304 Not Modified |
| 4xx | **client** made a mistake | 400 Bad Request, 401 Unauthorized (not logged in), 403 Forbidden (not allowed), 404 Not Found, 409 Conflict, 422 Unprocessable, 429 Too Many Requests |
| 5xx | **server** failed | 500 Internal Server Error, 502 Bad Gateway, 503 Unavailable, 504 Gateway Timeout |

### REST

**REST** is a style for designing APIs around **resources** (nouns) and HTTP methods (verbs):

| Request | Meaning |
|---|---|
| `GET /books` | list books |
| `GET /books/42` | get book 42 |
| `POST /books` | create a book |
| `PUT /books/42` | replace book 42 |
| `DELETE /books/42` | delete book 42 |
| `GET /books?author=tolkien&page=2` | filter and paginate with query parameters |

REST servers are **stateless**: each request carries everything needed (for example an auth token). The server
doesn't remember previous requests in memory, so you can run 10 copies behind a load balancer.

---

## 2. Hello, HTTP server

```go
package main

import (
	"fmt"
	"log"
	"net/http"
)

func main() {
	http.HandleFunc("GET /hello", func(w http.ResponseWriter, r *http.Request) {
		name := r.URL.Query().Get("name") // ?name=Asha
		if name == "" {
			name = "world"
		}
		fmt.Fprintf(w, "Hello, %s!\n", name)
	})

	log.Println("listening on :8080")
	log.Fatal(http.ListenAndServe(":8080", nil))
}
```

```bash
curl "localhost:8080/hello?name=Asha"
Hello, Asha!
```

- A **handler** is a function `func(w http.ResponseWriter, r *http.Request)`.
  `r` is the incoming request; you write the response into `w`.
- Go's HTTP server runs **each request in its own goroutine**, so your handlers must be safe for concurrent use (Chapter 08).

---

## 3. A complete JSON REST API (books)

```go
package main

import (
	"encoding/json"
	"errors"
	"log"
	"net/http"
	"strconv"
	"sync"
)

type Book struct {
	ID     int    `json:"id"`
	Title  string `json:"title"`
	Author string `json:"author"`
}

// In-memory store; Chapter 11 replaces this with a real database.
type Store struct {
	mu     sync.RWMutex
	books  map[int]Book
	nextID int
}

var ErrNotFound = errors.New("not found")

func (s *Store) List() []Book {
	s.mu.RLock()
	defer s.mu.RUnlock()
	out := make([]Book, 0, len(s.books))
	for _, b := range s.books {
		out = append(out, b)
	}
	return out
}

func (s *Store) Get(id int) (Book, error) {
	s.mu.RLock()
	defer s.mu.RUnlock()
	b, ok := s.books[id]
	if !ok {
		return Book{}, ErrNotFound
	}
	return b, nil
}

func (s *Store) Create(b Book) Book {
	s.mu.Lock()
	defer s.mu.Unlock()
	s.nextID++
	b.ID = s.nextID
	s.books[b.ID] = b
	return b
}

func (s *Store) Delete(id int) error {
	s.mu.Lock()
	defer s.mu.Unlock()
	if _, ok := s.books[id]; !ok {
		return ErrNotFound
	}
	delete(s.books, id)
	return nil
}

// ---- HTTP layer ----

type API struct{ store *Store }

func (a *API) routes() *http.ServeMux {
	mux := http.NewServeMux()
	mux.HandleFunc("GET /books", a.listBooks)
	mux.HandleFunc("GET /books/{id}", a.getBook) // {id} is a path parameter (Go 1.22+)
	mux.HandleFunc("POST /books", a.createBook)
	mux.HandleFunc("DELETE /books/{id}", a.deleteBook)
	return mux
}

func (a *API) listBooks(w http.ResponseWriter, r *http.Request) {
	writeJSON(w, http.StatusOK, a.store.List())
}

func (a *API) getBook(w http.ResponseWriter, r *http.Request) {
	id, err := strconv.Atoi(r.PathValue("id"))
	if err != nil {
		writeError(w, http.StatusBadRequest, "id must be a number")
		return
	}
	b, err := a.store.Get(id)
	if errors.Is(err, ErrNotFound) {
		writeError(w, http.StatusNotFound, "book not found")
		return
	}
	writeJSON(w, http.StatusOK, b)
}

func (a *API) createBook(w http.ResponseWriter, r *http.Request) {
	var in Book
	r.Body = http.MaxBytesReader(w, r.Body, 1<<20) // refuse bodies over 1 MB
	dec := json.NewDecoder(r.Body)
	dec.DisallowUnknownFields() // reject typos like "titel"
	if err := dec.Decode(&in); err != nil {
		writeError(w, http.StatusBadRequest, "invalid JSON: "+err.Error())
		return
	}
	if in.Title == "" || in.Author == "" {
		writeError(w, http.StatusUnprocessableEntity, "title and author are required")
		return
	}
	writeJSON(w, http.StatusCreated, a.store.Create(in))
}

func (a *API) deleteBook(w http.ResponseWriter, r *http.Request) {
	id, err := strconv.Atoi(r.PathValue("id"))
	if err != nil {
		writeError(w, http.StatusBadRequest, "id must be a number")
		return
	}
	if err := a.store.Delete(id); err != nil {
		writeError(w, http.StatusNotFound, "book not found")
		return
	}
	w.WriteHeader(http.StatusNoContent)
}

// ---- helpers ----

func writeJSON(w http.ResponseWriter, status int, v any) {
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(status) // headers must be set BEFORE WriteHeader
	json.NewEncoder(w).Encode(v)
}

func writeError(w http.ResponseWriter, status int, msg string) {
	writeJSON(w, status, map[string]string{"error": msg})
}

func main() {
	api := &API{store: &Store{books: map[int]Book{}}}
	log.Println("listening on :8080")
	log.Fatal(http.ListenAndServe(":8080", api.routes()))
}
```

Try it:

```bash
curl -X POST localhost:8080/books -d '{"title":"Dune","author":"Herbert"}'
# {"id":1,"title":"Dune","author":"Herbert"}
curl localhost:8080/books/1
curl -X DELETE -i localhost:8080/books/1     # HTTP/1.1 204 No Content
curl -i localhost:8080/books/1               # HTTP/1.1 404 Not Found
```

Notice the structure: the **store** knows nothing about HTTP, and the **handlers** translate between HTTP and the store.
Keeping these layers separate makes code testable (Chapter 12) and easy to change.

---

## 4. Middleware: code that runs around every request

A **middleware** wraps a handler to add behavior before and/or after it: logging, authentication, timing,
panic recovery. It's a function that takes a handler and returns a new handler (the closures from Chapter 06).

```go
// Logging: method, path, status and duration
type statusRecorder struct {
	http.ResponseWriter
	status int
}

func (r *statusRecorder) WriteHeader(code int) {
	r.status = code
	r.ResponseWriter.WriteHeader(code)
}

func logging(next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		start := time.Now()
		rec := &statusRecorder{ResponseWriter: w, status: 200}
		next.ServeHTTP(rec, r) // call the real handler
		log.Printf("%s %s %d %v", r.Method, r.URL.Path, rec.status, time.Since(start))
	})
}

// Recovery: turn a panic into a 500 instead of a dropped connection
func recoverer(next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		defer func() {
			if err := recover(); err != nil {
				log.Printf("panic: %v", err)
				http.Error(w, "internal error", http.StatusInternalServerError)
			}
		}()
		next.ServeHTTP(w, r)
	})
}

// Authentication: require an API key header
func requireAPIKey(key string, next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.Header.Get("X-API-Key") != key {
			http.Error(w, "unauthorized", http.StatusUnauthorized)
			return // stop: don't call next
		}
		next.ServeHTTP(w, r)
	})
}

// Chain them: request → recoverer → logging → auth → your routes
handler := recoverer(logging(requireAPIKey(os.Getenv("API_KEY"), api.routes())))
```

### Passing data from middleware to handlers (request ID, logged-in user)

Use the request's **context** (Chapter 08):

```go
type ctxKey string

func withRequestID(next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		id := r.Header.Get("X-Request-ID")
		if id == "" {
			id = strconv.FormatInt(time.Now().UnixNano(), 36)
		}
		ctx := context.WithValue(r.Context(), ctxKey("requestID"), id)
		w.Header().Set("X-Request-ID", id)
		next.ServeHTTP(w, r.WithContext(ctx))
	})
}

// in a handler:
// id, _ := r.Context().Value(ctxKey("requestID")).(string)
```

---

## 5. A properly configured server (timeouts!)

`http.ListenAndServe` has **no timeouts**. Slow or malicious clients can hold connections open forever
(the "Slowloris" attack). Configure an `http.Server`:

```go
srv := &http.Server{
	Addr:              ":8080",
	Handler:           handler,
	ReadHeaderTimeout: 5 * time.Second,  // time to send the headers
	ReadTimeout:       15 * time.Second, // time to send the whole request
	WriteTimeout:      30 * time.Second, // time to write the response
	IdleTimeout:       120 * time.Second, // keep-alive connections waiting for the next request
	MaxHeaderBytes:    1 << 20,
}
```

Per-request time limits for slow handlers:

```go
handler = http.TimeoutHandler(handler, 10*time.Second, "request timed out")
```

Inside handlers, pass `r.Context()` to every database and HTTP call. It's cancelled if the client disconnects.

---

## 6. Graceful shutdown ⭐

When you deploy a new version, the platform stops the old one (sends `SIGTERM`). Without care, in-flight requests
get cut off. **Graceful shutdown** = stop accepting new requests, finish the current ones, then exit.

```go
func main() {
	srv := &http.Server{Addr: ":8080", Handler: routes(), ReadHeaderTimeout: 5 * time.Second}

	go func() {
		log.Println("listening on :8080")
		if err := srv.ListenAndServe(); err != nil && !errors.Is(err, http.ErrServerClosed) {
			log.Fatal(err)
		}
	}()

	// Wait for Ctrl+C or SIGTERM
	ctx, stop := signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM)
	defer stop()
	<-ctx.Done()
	log.Println("shutting down...")

	shutdownCtx, cancel := context.WithTimeout(context.Background(), 20*time.Second)
	defer cancel()
	if err := srv.Shutdown(shutdownCtx); err != nil { // waits for active requests (up to 20s)
		log.Println("forced shutdown:", err)
	}
	// then close the DB pool, flush logs, etc.
	log.Println("bye")
}
```

---

## 7. Validation, errors, pagination

### Validation

Validate everything that comes from outside: required fields, lengths, ranges, formats.
For bigger structs, the popular library `github.com/go-playground/validator/v10` uses tags:

```go
type CreateUser struct {
	Email string `json:"email" validate:"required,email"`
	Age   int    `json:"age"   validate:"gte=18,lte=130"`
}
```

### Consistent error responses

Return the same JSON shape for every error so clients can handle them uniformly:

```json
{ "error": { "code": "VALIDATION_FAILED", "message": "age must be at least 18", "field": "age" } }
```

Never return internal details (SQL errors, stack traces) to clients; log them instead.

### Pagination

Never return 10 million rows at once.

```go
// GET /posts?limit=20&cursor=eyJpZCI6MTAwfQ
limit := 20
if v, err := strconv.Atoi(r.URL.Query().Get("limit")); err == nil && v > 0 && v <= 100 {
	limit = v
}
```

| Style | How | Pros/cons |
|---|---|---|
| Offset | `?page=3&size=20` → `LIMIT 20 OFFSET 40` | simple; slow for deep pages; items shift when new ones are added |
| Cursor | `?after=<last id>` → `WHERE id < $1 ORDER BY id DESC LIMIT 20` | fast and stable; can't jump to page 50 |

---

## 8. File uploads

```go
func upload(w http.ResponseWriter, r *http.Request) {
	r.Body = http.MaxBytesReader(w, r.Body, 50<<20) // 50 MB max
	file, header, err := r.FormFile("file")          // the form field named "file"
	if err != nil {
		http.Error(w, "missing file", http.StatusBadRequest)
		return
	}
	defer file.Close()

	// Check the real type from the first bytes, not the client-supplied name
	head := make([]byte, 512)
	n, _ := io.ReadFull(file, head)
	if ct := http.DetectContentType(head[:n]); ct != "image/png" && ct != "image/jpeg" {
		http.Error(w, "only PNG/JPEG allowed", http.StatusUnsupportedMediaType)
		return
	}

	dst, err := os.CreateTemp("uploads", "img-*") // never use header.Filename as a path!
	if err != nil {
		http.Error(w, "server error", http.StatusInternalServerError)
		return
	}
	defer dst.Close()
	io.Copy(dst, io.MultiReader(bytes.NewReader(head[:n]), file)) // stream to disk
	writeJSON(w, http.StatusCreated, map[string]string{"name": header.Filename})
}
```

For huge uploads to cloud storage, let clients upload **directly** to S3 using a pre-signed URL generated by your API.
Your server never touches the bytes.

---

## 9. Cookies and sessions

```go
http.SetCookie(w, &http.Cookie{
	Name:     "session",
	Value:    sessionID,     // a random ID; the data lives server-side (e.g. in Redis)
	Path:     "/",
	HttpOnly: true,          // JavaScript can't read it (limits XSS damage)
	Secure:   true,          // only sent over HTTPS
	SameSite: http.SameSiteLaxMode, // CSRF protection
	MaxAge:   3600,
})

c, err := r.Cookie("session")
```

APIs for mobile apps usually use **tokens** (JWT) in the `Authorization` header instead; see Chapter 14.

---

## 10. Serving static files and HTML

```go
mux.Handle("GET /static/", http.StripPrefix("/static/", http.FileServer(http.Dir("./public"))))

// HTML templates escape user data automatically (XSS-safe)
tmpl := template.Must(template.ParseFiles("page.html")) // html/template
tmpl.Execute(w, data)
```

---

## 11. Frameworks (optional)

The standard library is enough for most services, especially since Go 1.22 added method and path-parameter routing.
Popular libraries add conveniences:

| Library | Style |
|---|---|
| **chi** | lightweight router, 100% compatible with `net/http` handlers and middleware |
| **gin** | most popular; its own context type, fast, many built-ins |
| **echo** | similar to gin |
| **fiber** | Express.js-like; built on fasthttp (not `net/http` compatible) |

Learn `net/http` first; every framework builds on the same ideas.

---

## 12. gRPC: fast service-to-service APIs

REST + JSON is great for public APIs. Between your own services, many companies use **gRPC**:
- You define the API in a `.proto` file (a contract).
- Tools generate Go code for the client and server.
- Messages use **Protobuf**, a compact binary format that is much smaller and faster than JSON.
- It runs over HTTP/2 and supports **streaming** (Chapter 13).

```protobuf
// orders.proto
syntax = "proto3";
package orders;
option go_package = "example.com/shop/gen/orders";

service OrderService {
  rpc GetOrder(GetOrderRequest) returns (Order);
}

message GetOrderRequest { int64 id = 1; }
message Order {
  int64 id = 1;
  string status = 2;
  int64 amount_paise = 3;
}
```

Generate the code: `protoc --go_out=. --go-grpc_out=. orders.proto` (or use the `buf` tool).

```go
// server
type orderServer struct {
	orders.UnimplementedOrderServiceServer
}

func (s *orderServer) GetOrder(ctx context.Context, req *orders.GetOrderRequest) (*orders.Order, error) {
	if req.Id <= 0 {
		return nil, status.Error(codes.InvalidArgument, "id must be positive")
	}
	return &orders.Order{Id: req.Id, Status: "PAID", AmountPaise: 49900}, nil
}

func main() {
	lis, _ := net.Listen("tcp", ":50051")
	s := grpc.NewServer()
	orders.RegisterOrderServiceServer(s, &orderServer{})
	s.Serve(lis)
}

// client
conn, _ := grpc.NewClient("localhost:50051", grpc.WithTransportCredentials(insecure.NewCredentials()))
client := orders.NewOrderServiceClient(conn)
ctx, cancel := context.WithTimeout(context.Background(), time.Second)
defer cancel()
o, err := client.GetOrder(ctx, &orders.GetOrderRequest{Id: 7})
```

| | REST + JSON | gRPC + Protobuf |
|---|---|---|
| Readability | human-readable, easy with curl | binary; needs tools |
| Speed / size | slower, bigger | faster, smaller |
| Contract | optional (OpenAPI) | required (.proto), generated code |
| Streaming | limited (SSE/WebSocket) | built in |
| Browsers | native | needs a proxy (gRPC-Web) |
| Typical use | public APIs | internal microservices |

---

## Common mistakes

| Mistake | Fix |
|---|---|
| `http.ListenAndServe` in production (no timeouts) | configure `http.Server` timeouts |
| Calling `w.Header().Set` after `WriteHeader` / writing the body | set headers first |
| Shared map in handlers without a lock | handlers run concurrently, so use a mutex or a database |
| No body size limit | `http.MaxBytesReader` |
| Returning 200 with `{"error": ...}` | use proper status codes |
| Leaking internal errors to clients | log internally, return generic messages |
| Ignoring `r.Context()` | pass it to DB/HTTP calls so work stops when the client leaves |
| No graceful shutdown | `srv.Shutdown(ctx)` on SIGTERM |

---

## Practice

1. Extend the books API with `PUT /books/{id}` and `GET /books?author=...`.
2. Add middleware that rejects requests without a valid `X-API-Key` (except `GET /health`).
3. Add a rate limit middleware: at most 10 requests per second per client IP (use `golang.org/x/time/rate` and a map of limiters).
4. Add offset pagination (`?page=&size=`) with a maximum size of 100.
5. Add graceful shutdown and verify it: start a slow request (`time.Sleep(5*time.Second)` in a handler), press Ctrl+C, and confirm the request still completes.

---

## Interview check
- Explain GET vs POST vs PUT vs PATCH. What does idempotent mean?
- 401 vs 403? 400 vs 422? 502 vs 504?
- What does "stateless" mean for a REST service, and why does it matter for scaling?
- What is middleware? Give three examples.
- Why must you configure server timeouts?
- How does graceful shutdown work?
- When would you choose gRPC over REST?
