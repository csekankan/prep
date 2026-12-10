# Chapter 23 — Capstone: A Real-Time Chat Backend

## What you'll build
A working multi-room chat server that uses almost every chapter of this guide:

| Feature | Chapter |
|---|---|
| REST API: register, log in, create and list rooms, message history | 10 |
| Passwords with bcrypt, JWT authentication, auth middleware | 14 |
| PostgreSQL with a connection pool, unique constraints, keyset pagination | 11 |
| WebSockets: one reader + one writer goroutine per connection, pings, write timeouts | 09, 13 |
| A hub that broadcasts to rooms and disconnects slow clients (backpressure) | 08, 13 |
| Redis Pub/Sub so **several server instances** share messages | 13 |
| Graceful shutdown: readiness off → finish HTTP requests → ask sockets to reconnect | 10, 19 |
| Structured logs, Prometheus metrics, health and readiness probes | 19 |
| Unit tests with `-race`, including a concurrency test for the hub | 12 |
| Multi-stage Docker build, Docker Compose with 2 instances + Postgres + Redis | 20 |
| A terminal client that reconnects with exponential backoff + jitter and catches up on missed messages | 09, 13 |

The **complete, compiling source code** is in the [`capstone-chat/`](capstone-chat/) folder next to this file.
This chapter walks through the important parts. The architecture follows the ideas in
`Part 3/48. Chat System.pdf` of the original system design docs (not repeated here).

> Requirements: Go **1.26+** (the current versions of the libraries need it; if you have an older Go, the `go`
> command downloads the right toolchain automatically) and Docker for Postgres/Redis.

---

## 1. Architecture

```
  chatcli / browser                chatcli / browser
        │  WebSocket + REST               │
        ▼                                 ▼
  ┌────────────┐                   ┌────────────┐
  │  chat1     │                   │  chat2     │      (same binary, 2 instances)
  │  httpapi   │                   │  httpapi   │
  │  hub       │                   │  hub       │
  └─────┬──┬───┘                   └───┬──┬─────┘
        │  │      PUBLISH / PSUBSCRIBE  │  │
        │  └──────────►  Redis  ◄───────┘  │
        │                                  │
        └──────────►  PostgreSQL  ◄────────┘
                 users, rooms, messages
```

The flow of one message:
1. Asha's client sends `{"body":"hi"}` over her WebSocket to **chat1**.
2. chat1 **saves** it in Postgres first (history is the source of truth), getting an ID and timestamp.
3. chat1 **publishes** the saved message to Redis channel `chat:room:<id>`.
4. Every instance (chat1 and chat2) receives it from Redis, and its hub **delivers** it to its local clients in that room.
5. Ravi, connected to **chat2**, sees it instantly.

If you run only one instance without `REDIS_ADDR`, the hub uses an in-process broker instead. Same code, no Redis.

---

## 2. Project layout

```
capstone-chat/
├── cmd/
│   ├── chat/main.go          ← wiring, signals, graceful shutdown
│   └── chatcli/main.go       ← terminal client with reconnect
├── internal/
│   ├── config/config.go      ← env vars → Config struct
│   ├── auth/                 ← bcrypt, JWT issue/parse, user in context (+ tests)
│   ├── store/                ← Postgres queries, embedded schema.sql
│   ├── hub/                  ← rooms, clients, brokers (local + Redis) (+ tests)
│   └── httpapi/              ← routes, handlers, WebSocket, middleware, metrics (+ tests)
├── Dockerfile
├── compose.yaml
└── Makefile
```

Dependencies flow one way: `cmd/chat` → `httpapi` → `hub`, `store`, `auth`. The hub knows nothing about HTTP or
SQL, so it's easy to test (Chapter 18).

---

## 3. The database (`internal/store`)

```sql
CREATE TABLE IF NOT EXISTS users (
  id            BIGSERIAL PRIMARY KEY,
  username      TEXT NOT NULL UNIQUE,
  password_hash TEXT NOT NULL,
  created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS rooms (
  id         BIGSERIAL PRIMARY KEY,
  name       TEXT NOT NULL UNIQUE,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS messages (
  id         BIGSERIAL PRIMARY KEY,
  room_id    BIGINT NOT NULL REFERENCES rooms(id),
  user_id    BIGINT NOT NULL REFERENCES users(id),
  body       TEXT NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS messages_room_id_id ON messages (room_id, id DESC);
```

The schema file is baked into the binary with `//go:embed schema.sql` (Chapter 16). Two highlights from `store.go`:

```go
// Migrate applies the embedded schema. Real projects use a migration tool (Chapter 18).
func (s *Store) Migrate(ctx context.Context) error {
	tx, err := s.pool.Begin(ctx)
	if err != nil {
		return err
	}
	defer tx.Rollback(ctx)
	// Several instances may start at once; the advisory lock makes them migrate one at a time.
	if _, err := tx.Exec(ctx, `SELECT pg_advisory_xact_lock(4242)`); err != nil {
		return err
	}
	if _, err := tx.Exec(ctx, schema); err != nil {
		return err
	}
	return tx.Commit(ctx)
}

// History returns up to limit messages older than beforeID, newest first (keyset pagination).
func (s *Store) History(ctx context.Context, roomID, beforeID int64, limit int) ([]Message, error) {
	if beforeID <= 0 {
		beforeID = math.MaxInt64
	}
	rows, err := s.pool.Query(ctx, `
		SELECT m.id, m.room_id, m.user_id, u.username, m.body, m.created_at
		FROM messages m JOIN users u ON u.id = m.user_id
		WHERE m.room_id = $1 AND m.id < $2
		ORDER BY m.id DESC
		LIMIT $3`, roomID, beforeID, limit)
	if err != nil {
		return nil, err
	}
	return pgx.CollectRows(rows, pgx.RowToStructByPos[Message])
}
```

- The **index on `(room_id, id DESC)`** makes "latest 50 messages in room X" a fast index scan.
- **Keyset pagination** (`id < $before`) stays fast on page 1,000, unlike `OFFSET` (Chapter 11).
- Duplicate usernames and room names are caught by `UNIQUE` constraints; the store turns Postgres error `23505`
  into `ErrConflict`, which the handler turns into HTTP 409.

---

## 4. Authentication (`internal/auth`)

Same techniques as Chapter 14:
- `HashPassword` / `CheckPassword` use **bcrypt**. Registration rejects passwords over 72 bytes, because bcrypt ignores anything after that.
- `Issue` creates an HS256 JWT with the user ID, username and a 24 h expiry.
- `Parse` only accepts HS256 (`jwt.WithValidMethods`) and requires an expiry, which blocks `alg: none` and algorithm-switching attacks.
- Login returns the **same error** for "unknown user" and "wrong password", so attackers can't discover which usernames exist.

REST requests send `Authorization: Bearer <token>`. Browsers can't add headers to WebSocket requests, so the
WebSocket URL carries `?token=<jwt>`. That's why the token has a short life, and why you'd never log full URLs in production.

---

## 5. The hub ⭐ (`internal/hub/hub.go`)

The hub keeps track of which clients are in which room and fans messages out to them.

```go
package hub

import (
	"context"
	"sync"
	"sync/atomic"
)

// Broker carries messages to every server instance, including this one.
type Broker interface {
	Publish(ctx context.Context, roomID int64, data []byte) error
	// Subscribe calls deliver for every published message until ctx is cancelled.
	Subscribe(ctx context.Context, deliver func(roomID int64, data []byte)) error
}

const sendBuffer = 64

// Client is one WebSocket connection in one room.
type Client struct {
	UserID   int64
	Username string
	RoomID   int64
	send     chan []byte
}

func NewClient(userID int64, username string, roomID int64) *Client {
	return &Client{UserID: userID, Username: username, RoomID: roomID, send: make(chan []byte, sendBuffer)}
}

// Outbox is closed when the hub removes the client (left, or too slow to keep up).
func (c *Client) Outbox() <-chan []byte { return c.send }

type Hub struct {
	broker  Broker
	mu      sync.RWMutex
	rooms   map[int64]map[*Client]struct{}
	dropped atomic.Int64
}

func New(b Broker) *Hub {
	return &Hub{broker: b, rooms: map[int64]map[*Client]struct{}{}}
}

func (h *Hub) Join(c *Client) {
	h.mu.Lock()
	defer h.mu.Unlock()
	if h.rooms[c.RoomID] == nil {
		h.rooms[c.RoomID] = map[*Client]struct{}{}
	}
	h.rooms[c.RoomID][c] = struct{}{}
}

func (h *Hub) Leave(c *Client) { h.remove(c) }

// remove is safe to call more than once; only the first call closes the outbox.
func (h *Hub) remove(c *Client) {
	h.mu.Lock()
	defer h.mu.Unlock()
	members := h.rooms[c.RoomID]
	if _, ok := members[c]; !ok {
		return
	}
	delete(members, c)
	if len(members) == 0 {
		delete(h.rooms, c.RoomID)
	}
	close(c.send)
}

func (h *Hub) Publish(ctx context.Context, roomID int64, data []byte) error {
	return h.broker.Publish(ctx, roomID, data)
}

// Run delivers broker messages to local clients until ctx is cancelled.
func (h *Hub) Run(ctx context.Context) error {
	return h.broker.Subscribe(ctx, h.deliver)
}

func (h *Hub) deliver(roomID int64, data []byte) {
	var slow []*Client
	h.mu.RLock()
	for c := range h.rooms[roomID] {
		select {
		case c.send <- data:
		default: // buffer full: never let one slow client block the whole room
			slow = append(slow, c)
		}
	}
	h.mu.RUnlock()

	for _, c := range slow {
		h.dropped.Add(1)
		h.remove(c)
	}
}

func (h *Hub) Online(roomID int64) int {
	h.mu.RLock()
	defer h.mu.RUnlock()
	return len(h.rooms[roomID])
}

func (h *Hub) DroppedClients() int64 { return h.dropped.Load() }
```

Why it's built this way:
- **`RWMutex`**: delivering (reading the map) happens far more often than joining or leaving (writing it).
- **Non-blocking send with `select … default`**: if a client's 64-message buffer is full, it's a slow or dead
  connection. Blocking would freeze the whole room, so the hub removes that client instead (**backpressure**, Chapter 13).
- **Closing a channel only under the write lock, only once**: `deliver` sends while holding the read lock, and
  `remove` closes while holding the write lock, so a send can never hit a closed channel (which would panic, Chapter 08).
  Checking membership first makes `remove` safe to call twice.
- **The `Broker` interface** lets the same hub run with an in-memory broker (tests, single instance) or Redis (many instances).

The Redis broker (`brokers.go`) uses `PUBLISH chat:room:<id>` and one `PSUBSCRIBE chat:room:*` per instance:

```go
func (b *RedisBroker) Subscribe(ctx context.Context, deliver func(int64, []byte)) error {
	sub := b.rdb.PSubscribe(ctx, channelPrefix+"*")
	defer sub.Close()
	if _, err := sub.Receive(ctx); err != nil { // wait for the subscription to be confirmed
		return err
	}
	ch := sub.Channel()
	for {
		select {
		case <-ctx.Done():
			return ctx.Err()
		case m, ok := <-ch:
			if !ok {
				return errors.New("redis subscription closed")
			}
			id, err := strconv.ParseInt(strings.TrimPrefix(m.Channel, channelPrefix), 10, 64)
			if err != nil {
				continue
			}
			deliver(id, []byte(m.Payload))
		}
	}
}
```

Redis Pub/Sub is "fire and forget": an instance that's briefly disconnected misses messages. That's acceptable here,
because every message is already in Postgres and clients **catch up from history** when they reconnect (section 8).

---

## 6. The WebSocket handler ⭐ (`internal/httpapi/socket.go`)

```go
// GET /ws/rooms/{id}?token=<jwt>
// Client sends:   {"body": "hello"}
// Server pushes:  the saved store.Message as JSON, to everyone in the room (on every instance).
func (s *Server) chatSocket(w http.ResponseWriter, r *http.Request) {
	s.sockets.Add(1)
	defer s.sockets.Done()

	claims, err := s.tokens.Parse(r.URL.Query().Get("token"))
	if err != nil {
		writeError(w, http.StatusUnauthorized, "invalid token")
		return
	}
	roomID, err := strconv.ParseInt(r.PathValue("id"), 10, 64)
	if err != nil {
		writeError(w, http.StatusBadRequest, "invalid room id")
		return
	}
	if ok, err := s.store.RoomExists(r.Context(), roomID); err != nil {
		s.internalError(w, err)
		return
	} else if !ok {
		writeError(w, http.StatusNotFound, "room not found")
		return
	}

	conn, err := websocket.Accept(w, r, &websocket.AcceptOptions{OriginPatterns: s.origins})
	if err != nil {
		return // Accept has already written an HTTP error response
	}
	defer conn.CloseNow()
	conn.SetReadLimit(8 << 10) // reject frames over 8 KB

	activeSockets.Inc()
	defer activeSockets.Dec()

	// On server shutdown, ask the client to reconnect (it will land on another instance).
	stop := context.AfterFunc(s.socketsCtx, func() {
		conn.Close(websocket.StatusGoingAway, "server restarting")
	})
	defer stop()

	client := hub.NewClient(claims.UserID, claims.Username, roomID)
	s.hub.Join(client)
	defer s.hub.Leave(client)

	ctx, cancel := context.WithCancel(r.Context())
	defer cancel()
	go s.writeLoop(ctx, cancel, conn, client)

	log := s.log.With("user", claims.Username, "room", roomID)
	log.Info("joined")
	defer log.Info("left")

	for {
		var in struct {
			Body string `json:"body"`
		}
		if err := wsjson.Read(ctx, conn, &in); err != nil {
			return // client left, connection broke, or invalid JSON
		}
		body := strings.TrimSpace(in.Body)
		if body == "" || utf8.RuneCountInString(body) > maxMessageRunes {
			continue
		}

		msg := store.Message{RoomID: roomID, UserID: claims.UserID, Username: claims.Username, Body: body}
		if err := s.store.SaveMessage(ctx, &msg); err != nil { // persist first: history is the source of truth
			log.Error("save message", "err", err)
			conn.Close(websocket.StatusInternalError, "storage error")
			return
		}
		messagesTotal.Inc()

		data, _ := json.Marshal(msg)
		if err := s.hub.Publish(ctx, roomID, data); err != nil {
			log.Error("publish", "err", err) // saved anyway; clients see it in history
		}
	}
}

// writeLoop is the only goroutine that writes to conn.
func (s *Server) writeLoop(ctx context.Context, cancel context.CancelFunc, conn *websocket.Conn, c *hub.Client) {
	defer cancel() // if writing fails, stop the read loop too

	ping := time.NewTicker(pingInterval)
	defer ping.Stop()

	for {
		select {
		case <-ctx.Done():
			return
		case data, ok := <-c.Outbox():
			if !ok { // the hub removed us because we fell too far behind
				conn.Close(websocket.StatusPolicyViolation, "too slow, please reconnect")
				return
			}
			wctx, wcancel := context.WithTimeout(ctx, writeTimeout)
			err := conn.Write(wctx, websocket.MessageText, data)
			wcancel()
			if err != nil {
				return
			}
		case <-ping.C: // detects dead connections that never said goodbye
			pctx, pcancel := context.WithTimeout(ctx, 2*writeTimeout)
			err := conn.Ping(pctx)
			pcancel()
			if err != nil {
				return
			}
		}
	}
}
```

Read it as two goroutines per connection:

| Goroutine | Job | Stops when |
|---|---|---|
| handler (reader) | read JSON → validate → save → publish | client disconnects, bad frame, or `cancel()` |
| `writeLoop` (writer) | drain the outbox → write with a 5 s timeout; ping every 30 s | write/ping fails, outbox closed, or `ctx` cancelled |

Each side cancels the other through the shared `ctx`, so neither goroutine leaks (Chapter 08). The `defer`s run in
reverse order: cancel the writer, leave the hub, close the connection, update metrics.

**Validation and limits** keep a single client from hurting everyone: 8 KB frame limit, 1,000-character messages,
empty messages ignored, origin check for browsers, token required.

---

## 7. Wiring and graceful shutdown (`cmd/chat/main.go`)

```go
func run(log *slog.Logger) error {
	cfg, err := config.Load()
	if err != nil {
		return err
	}

	ctx, stop := signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM)
	defer stop()

	st, err := store.Open(ctx, cfg.DatabaseURL)
	if err != nil {
		return fmt.Errorf("postgres: %w", err)
	}
	defer st.Close()
	if err := st.Migrate(ctx); err != nil {
		return fmt.Errorf("migrate: %w", err)
	}

	var broker hub.Broker = hub.NewLocalBroker()
	if cfg.RedisAddr != "" {
		rdb := redis.NewClient(&redis.Options{Addr: cfg.RedisAddr})
		defer rdb.Close()
		if err := rdb.Ping(ctx).Err(); err != nil {
			return fmt.Errorf("redis: %w", err)
		}
		broker = hub.NewRedisBroker(rdb)
	}
	chatHub := hub.New(broker)

	api := httpapi.New(st, auth.NewTokens(cfg.JWTSecret, cfg.TokenTTL), chatHub, log, cfg.AllowedOrigins)
	srv := &http.Server{
		Addr:              cfg.Addr,
		Handler:           api.Routes(),
		ReadHeaderTimeout: 5 * time.Second,
		IdleTimeout:       120 * time.Second,
		// No ReadTimeout/WriteTimeout: they would cut off long-lived WebSocket connections.
		// Each socket enforces its own write timeout and ping instead.
	}

	hubCtx, stopHub := context.WithCancel(context.Background())
	defer stopHub()

	g, gctx := errgroup.WithContext(ctx)

	g.Go(func() error {
		if err := chatHub.Run(hubCtx); !errors.Is(err, context.Canceled) {
			return fmt.Errorf("hub: %w", err)
		}
		return nil
	})

	g.Go(func() error {
		log.Info("listening", "addr", cfg.Addr, "version", version, "redis", cfg.RedisAddr != "")
		if err := srv.ListenAndServe(); !errors.Is(err, http.ErrServerClosed) {
			return err
		}
		return nil
	})

	g.Go(func() error {
		<-gctx.Done() // SIGTERM, Ctrl+C, or another goroutine failed
		log.Info("shutting down")
		api.SetReady(false)

		shutdownCtx, cancel := context.WithTimeout(context.Background(), 20*time.Second)
		defer cancel()
		defer stopHub() // keep delivering until the sockets are closed

		if err := srv.Shutdown(shutdownCtx); err != nil { // finish in-flight REST requests
			return err
		}
		return api.CloseSockets(shutdownCtx) // then move WebSocket clients elsewhere
	})

	return g.Wait()
}
```

Points worth explaining in an interview:
- **Manual dependency injection**: every dependency is created here and passed in through constructors (Chapter 18).
- **`errgroup`** runs the hub, the HTTP server and the shutdown watcher. If any of them fails, the shared context is
  cancelled and the others stop (Chapter 08).
- **Shutdown order matters:**
  1. `SetReady(false)` makes `/readyz` fail, so the load balancer stops sending new users.
  2. `srv.Shutdown` stops accepting connections and waits for in-flight REST requests.
     It does **not** wait for WebSockets: once upgraded ("hijacked"), they're no longer tracked by `http.Server`.
  3. `CloseSockets` cancels `socketsCtx`. Every socket's `context.AfterFunc` sends close code **1001 "going away"**,
     clients reconnect (to another instance), and the server waits for all socket handlers to finish.
  4. Only then does the hub stop.
- **No `ReadTimeout`/`WriteTimeout` on the server**, because they would kill long-lived sockets. Instead,
  `ReadHeaderTimeout` blocks slowloris attacks, and each socket has its own write timeout and pings.

The other `httpapi` files are short and follow Chapter 10: `server.go` (routes, `/healthz`, `/readyz`, `/metrics`),
`handlers.go` (JSON in/out, validation, error mapping), and `middleware.go` (panic recovery, request logs, a Prometheus
histogram labelled by **route pattern** rather than raw path, so label values stay bounded, plus the bearer-token check).
One subtle detail: the logging middleware wraps the `ResponseWriter`, so the wrapper implements `Hijack` and `Unwrap`.
Without them, WebSocket upgrades through the middleware would fail. `middleware_test.go` proves this works.

---

## 8. The terminal client (`cmd/chatcli/main.go`)

The client shows the client-side half of real-time systems (Chapters 09 and 13):

- **Reconnect with exponential backoff + jitter**: wait 0.5 s, 1 s, 2 s … up to 30 s, each randomized by up to 50%,
  so thousands of clients don't reconnect at the same instant after a server restart. The backoff resets after a
  connection stays healthy for a minute.
- **Catch-up after reconnect**: fetch the latest 50 messages over REST and print only those with an ID greater than
  the last one shown, so nothing is duplicated and short gaps are filled.
- **One goroutine reads stdin** and hands lines to whichever connection is currently active.

```go
// run keeps a session alive, reconnecting with exponential backoff and jitter.
func (c *client) run(ctx context.Context, lines <-chan string) {
	const minBackoff, maxBackoff = 500 * time.Millisecond, 30 * time.Second
	backoff := minBackoff
	for ctx.Err() == nil {
		started := time.Now()
		err := c.session(ctx, lines)
		if ctx.Err() != nil {
			return
		}
		if time.Since(started) > time.Minute { // the connection was healthy for a while
			backoff = minBackoff
		}
		wait := backoff/2 + rand.N(backoff/2) // jitter spreads out reconnecting clients
		fmt.Fprintf(os.Stderr, "disconnected (%v), reconnecting in %v\n", err, wait.Round(time.Millisecond))
		select {
		case <-time.After(wait):
		case <-ctx.Done():
			return
		}
		backoff = min(backoff*2, maxBackoff)
	}
}
```

---

## 9. Run it

### Option A: everything in Docker (two instances)

```bash
cd "GO Backend Guide/capstone-chat"
docker compose up --build        # chat1 on :8081, chat2 on :8082, plus Postgres and Redis
```

### Option B: run the Go server locally, databases in Docker

```bash
docker compose up -d db redis
make run                          # one instance on :8080 (no REDIS_ADDR = in-process broker)
```

### Try it (with Option A)

```bash
# 1. Register two users (the response contains a token)
curl -s -X POST localhost:8081/api/register -d '{"username":"asha","password":"secret123"}'
curl -s -X POST localhost:8081/api/register -d '{"username":"ravi","password":"secret123"}'

# 2. Create a room
TOKEN=$(curl -s -X POST localhost:8081/api/login -d '{"username":"asha","password":"secret123"}' | sed 's/.*"token":"\([^"]*\)".*/\1/')
curl -s -X POST localhost:8081/api/rooms -H "Authorization: Bearer $TOKEN" -d '{"name":"general"}'
# {"id":1,"name":"general","created_at":"..."}

# 3. Open two terminals, connected to DIFFERENT instances
go run ./cmd/chatcli -server http://localhost:8081 -user asha -pass secret123 -room 1
go run ./cmd/chatcli -server http://localhost:8082 -user ravi -pass secret123 -room 1
```

Type in one terminal and the message appears in the other, even though they're connected to different servers.
Redis carries it between them.

Now try the failure cases:

```bash
docker compose restart chat2      # Ravi's client: "disconnected … reconnecting in 512ms", then catches up
curl -s localhost:8081/metrics | grep chat_   # active sockets, message count, request latency
curl -s "localhost:8081/api/rooms/1/messages?limit=2" -H "Authorization: Bearer $TOKEN"
```

### Tests

```bash
make test        # go test -race -cover ./...
```

- `auth_test.go`: tokens round-trip; tampered, expired, wrong-key and garbage tokens are rejected; bcrypt check.
- `hub_test.go`: messages reach only their room; a client that doesn't read is disconnected after 65 messages;
  calling `Leave` twice doesn't panic.
- `middleware_test.go`: a real WebSocket upgrade works through the logging/recovery middleware.

---

## 10. Endpoints

| Method and path | Auth | Purpose |
|---|---|---|
| `POST /api/register` | — | create a user → `201 {"id","token"}`, 409 if the name is taken, 422 if invalid |
| `POST /api/login` | — | → `200 {"token"}` or 401 |
| `GET /api/rooms` | Bearer | rooms + number of users online on this instance |
| `POST /api/rooms` | Bearer | create a room → 201, or 409 if it exists |
| `GET /api/rooms/{id}/messages?before=&limit=` | Bearer | history, newest first, keyset-paginated |
| `GET /ws/rooms/{id}?token=` | token in query | WebSocket: send `{"body":"..."}`, receive saved messages |
| `GET /healthz` | — | liveness (process is up) |
| `GET /readyz` | — | readiness (DB reachable and not shutting down) |
| `GET /metrics` | — | Prometheus metrics |

---

## 11. Extend it (each one practises a chapter)

1. **Integration tests** with testcontainers: start Postgres and Redis, then test register → login → WebSocket → message received (Chapter 12).
2. **Rate limit** messages per user (e.g. 5 per second) with the token bucket from Chapter 21; close the socket on abuse.
3. **Direct messages and read receipts**: new tables and message types (`{"type":"read","id":123}`).
4. **Presence across instances**: store `user → instance` in Redis with a TTL refreshed by the ping loop; show who's online in every room.
5. **Subscribe per room** instead of `chat:room:*`, so each instance only receives rooms it has clients for.
6. **Use Redis Streams or Kafka** instead of Pub/Sub so an instance that blips can replay what it missed.
7. **Refresh tokens**: short-lived access tokens (15 min) and a refresh endpoint (Chapter 14).
8. **Tracing**: add OpenTelemetry spans for HTTP, SQL and publish, and view one message's path across both instances (Chapter 19).
9. **Profile it**: open 5,000 connections with a small Go load generator, then check `pprof` for goroutines and heap (Chapter 15).
10. **Kubernetes**: write a Deployment with liveness and readiness probes and `terminationGracePeriodSeconds: 30` (Chapters 19 and 20).

---

## 12. Explaining this project in an interview (2-minute version)

> "I built a horizontally scalable chat backend in Go. Clients authenticate with JWT and connect over WebSockets.
> Each connection has a reader goroutine and a single writer goroutine fed by a bounded channel. If a client can't
> keep up, the hub disconnects it instead of blocking the room. That's my backpressure strategy. Messages are
> persisted to Postgres first, then published on Redis Pub/Sub, so every instance can deliver to its local clients.
> Because Pub/Sub can drop messages during a blip, clients catch up from the keyset-paginated history API after
> reconnecting with exponential backoff and jitter. Shutdown is graceful: readiness goes false, HTTP drains, then
> sockets get a 1001 'going away' so clients move to a healthy instance. It exposes Prometheus metrics, structured
> logs and health probes, ships as a ~15 MB distroless image, and the concurrency-sensitive parts are tested with the race detector."

Be ready for follow-ups: *What if Redis goes down?* (Delivery between instances stops, but messages are still saved
and clients catch up. Use Redis Sentinel/Cluster or Kafka for durability.) *How many connections per instance?*
(Measure, but tens of thousands are typical. Memory per goroutine and per buffer is the limit; tune
`sendBuffer`.) *How do you guarantee ordering?* (Within a room, by message ID from the database. Clients sort by ID.)

---

Congratulations on finishing the guide. You've gone from your first `fmt.Println` to a production-style,
real-time, horizontally scalable backend. Next: rebuild this project from an empty folder without looking.
