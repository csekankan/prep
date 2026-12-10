# Chapter 13 ⭐ — Real-Time Streaming: SSE, WebSockets, gRPC Streams, Pub/Sub

## What you'll learn
- How servers push live data to clients: polling, long polling, SSE, WebSockets, gRPC streaming
- **Server-Sent Events (SSE)**: live stock prices with only the standard library
- **WebSockets**: a two-way chat room with a "hub"
- Handling **slow clients**, heartbeats and reconnection
- **Streaming HTTP responses** (NDJSON)
- **gRPC streaming**: server, client and bidirectional
- Scaling real-time systems across many servers with **pub/sub** (Redis, NATS, Kafka)

Examples: live cricket scores, stock tickers, chat (WhatsApp/Slack), ride tracking (Uber), notifications,
collaborative editing, multiplayer games.

---

## 1. How can a server "push" data?

Plain HTTP is request → response: the server can only answer when asked. Options for live updates:

| Technique | How it works | Direction | Use for |
|---|---|---|---|
| **Polling** | client asks every N seconds: "anything new?" | client → server | simple dashboards; wasteful |
| **Long polling** | client asks; the server holds the request open until there's news (or a timeout), then the client asks again | server → client | legacy fallback |
| **SSE** (Server-Sent Events) | one long HTTP response; the server keeps writing events | **server → client** | live scores, prices, notifications, progress bars, AI token streaming |
| **WebSocket** | the HTTP connection is "upgraded" to a full two-way channel | **both ways** | chat, games, collaborative editing |
| **gRPC streaming** | streams of Protobuf messages over HTTP/2 | both ways | service-to-service real-time |

**Rule of thumb:** if only the server sends, use **SSE** (simpler, works through proxies, auto-reconnects).
If both sides send frequently, use **WebSockets**.

---

## 2. Server-Sent Events (SSE)

SSE is just an HTTP response that never ends, in a simple text format:

```
data: {"symbol":"AAPL","price":191.2}

data: {"symbol":"AAPL","price":191.4}

event: alert
data: market closing in 5 minutes

```

Each event is one or more `field: value` lines followed by a **blank line**. Browsers have a built-in
`EventSource` API that automatically **reconnects** if the connection drops.

### Live stock price server (standard library only)

```go
package main

import (
	"encoding/json"
	"fmt"
	"log"
	"math/rand/v2"
	"net/http"
	"time"
)

type Tick struct {
	Symbol string  `json:"symbol"`
	Price  float64 `json:"price"`
	Time   string  `json:"time"`
}

func prices(w http.ResponseWriter, r *http.Request) {
	w.Header().Set("Content-Type", "text/event-stream")
	w.Header().Set("Cache-Control", "no-cache")
	w.Header().Set("Connection", "keep-alive")

	rc := http.NewResponseController(w)
	rc.SetWriteDeadline(time.Time{}) // disable the server's WriteTimeout for this long-lived response

	price := 190.0
	ticker := time.NewTicker(time.Second)
	defer ticker.Stop()
	keepAlive := time.NewTicker(15 * time.Second)
	defer keepAlive.Stop()

	for id := 1; ; id++ {
		select {
		case <-r.Context().Done(): // client disconnected → stop working for them
			log.Println("client left")
			return
		case <-keepAlive.C:
			fmt.Fprint(w, ": ping\n\n") // a comment line: keeps proxies from closing an idle connection
			rc.Flush()
		case <-ticker.C:
			price += rand.Float64() - 0.5
			b, _ := json.Marshal(Tick{"AAPL", price, time.Now().Format(time.TimeOnly)})
			fmt.Fprintf(w, "id: %d\ndata: %s\n\n", id, b)
			if err := rc.Flush(); err != nil { // push the bytes to the client NOW (not buffered)
				return
			}
		}
	}
}

func main() {
	http.HandleFunc("GET /prices", prices)
	http.Handle("GET /", http.FileServer(http.Dir("."))) // serve index.html below
	log.Println("open http://localhost:8080")
	log.Fatal(http.ListenAndServe(":8080", nil))
}
```

Browser side (`index.html` in the same folder):

```html
<pre id="out"></pre>
<script>
  const es = new EventSource("/prices");      // auto-reconnects if the connection drops
  es.onmessage = (e) => {
    const t = JSON.parse(e.data);
    document.getElementById("out").textContent = `${t.time}  ${t.symbol}  ${t.price.toFixed(2)}`;
  };
</script>
```

Or test in a terminal: `curl -N localhost:8080/prices` (`-N` disables curl's buffering).

Key points:
- **`Flush()`** is essential. Otherwise Go buffers the output and the client sees nothing.
- **`r.Context().Done()`** tells you the client left, so stop the loop or you leak a goroutine per visitor.
- The `id:` field lets a reconnecting browser send `Last-Event-ID`, so you can resend missed events.

### Broadcasting one stream to many SSE clients

Usually one data source (the price feed) goes to thousands of clients. Use a **broker** that keeps a channel per
client and copies each event to all of them:

```go
type Broker struct {
	mu      sync.Mutex
	clients map[chan []byte]struct{}
}

func NewBroker() *Broker { return &Broker{clients: map[chan []byte]struct{}{}} }

func (b *Broker) Subscribe() chan []byte {
	ch := make(chan []byte, 16) // small buffer per client
	b.mu.Lock()
	b.clients[ch] = struct{}{}
	b.mu.Unlock()
	return ch
}

func (b *Broker) Unsubscribe(ch chan []byte) {
	b.mu.Lock()
	delete(b.clients, ch)
	b.mu.Unlock()
}

func (b *Broker) Publish(msg []byte) {
	b.mu.Lock()
	defer b.mu.Unlock()
	for ch := range b.clients {
		select {
		case ch <- msg:
		default: // this client is too slow: skip the message rather than block everyone
		}
	}
}

func (b *Broker) ServeHTTP(w http.ResponseWriter, r *http.Request) {
	w.Header().Set("Content-Type", "text/event-stream")
	rc := http.NewResponseController(w)
	ch := b.Subscribe()
	defer b.Unsubscribe(ch)
	for {
		select {
		case <-r.Context().Done():
			return
		case msg := <-ch:
			fmt.Fprintf(w, "data: %s\n\n", msg)
			if rc.Flush() != nil {
				return
			}
		}
	}
}
```

---

## 3. WebSockets: two-way real-time

A WebSocket starts as an HTTP request with an `Upgrade: websocket` header. If the server agrees, the same TCP
connection becomes a two-way channel carrying **messages** (text or binary). WebSocket keeps message boundaries for
you, so you don't need your own framing.

Go's standard library has no WebSocket server, so use a library. We'll use `github.com/coder/websocket`
(small, context-aware). `github.com/gorilla/websocket` is the other popular choice.

```bash
go get github.com/coder/websocket
```

### Echo server

```go
package main

import (
	"log"
	"net/http"

	"github.com/coder/websocket"
)

func echo(w http.ResponseWriter, r *http.Request) {
	c, err := websocket.Accept(w, r, nil) // perform the upgrade handshake
	if err != nil {
		return
	}
	defer c.CloseNow()

	for {
		typ, data, err := c.Read(r.Context()) // one complete message
		if err != nil {
			return // client closed or the connection broke
		}
		if err := c.Write(r.Context(), typ, data); err != nil {
			return
		}
	}
}

func main() {
	http.HandleFunc("/ws", echo)
	log.Fatal(http.ListenAndServe(":8080", nil))
}
```

Browser: `const ws = new WebSocket("ws://localhost:8080/ws"); ws.onmessage = e => console.log(e.data); ws.send("hi")`.

### Chat room with a hub ⭐

The classic design:
- Each connected client has **two goroutines**: a *reader* (messages from the client) and a *writer*
  (messages to the client).
- A central **hub** goroutine owns the set of clients and broadcasts messages. Because only the hub touches the client
  set, it needs no locks; it communicates through channels.
- Each client has a **bounded outgoing queue**. If a client is too slow and its queue fills up, we disconnect it so it
  can't slow down everyone else.

```go
package main

import (
	"context"
	"log"
	"net/http"
	"time"

	"github.com/coder/websocket"
)

type Client struct {
	name string
	send chan []byte // bounded outgoing queue
}

type Hub struct {
	register   chan *Client
	unregister chan *Client
	broadcast  chan []byte
	clients    map[*Client]bool // touched ONLY by the hub goroutine
}

func NewHub() *Hub {
	return &Hub{
		register:   make(chan *Client),
		unregister: make(chan *Client),
		broadcast:  make(chan []byte, 256),
		clients:    map[*Client]bool{},
	}
}

func (h *Hub) Run(ctx context.Context) {
	for {
		select {
		case <-ctx.Done():
			return
		case c := <-h.register:
			h.clients[c] = true
		case c := <-h.unregister:
			if h.clients[c] {
				delete(h.clients, c)
				close(c.send) // tells the writer goroutine to stop
			}
		case msg := <-h.broadcast:
			for c := range h.clients {
				select {
				case c.send <- msg:
				default: // slow client: drop it
					delete(h.clients, c)
					close(c.send)
				}
			}
		}
	}
}

func (h *Hub) ServeWS(w http.ResponseWriter, r *http.Request) {
	conn, err := websocket.Accept(w, r, &websocket.AcceptOptions{
		OriginPatterns: []string{"localhost:*"}, // only allow pages from trusted origins
	})
	if err != nil {
		return
	}
	defer conn.CloseNow()
	conn.SetReadLimit(4096) // max message size: protects against huge messages

	client := &Client{name: r.URL.Query().Get("name"), send: make(chan []byte, 32)}
	h.register <- client

	ctx, cancel := context.WithCancel(r.Context())
	defer cancel()

	// Writer goroutine: the only one that writes to conn
	go func() {
		defer cancel()
		ping := time.NewTicker(20 * time.Second)
		defer ping.Stop()
		for {
			select {
			case msg, ok := <-client.send:
				if !ok {
					conn.Close(websocket.StatusPolicyViolation, "too slow or removed")
					return
				}
				wctx, wcancel := context.WithTimeout(ctx, 5*time.Second)
				err := conn.Write(wctx, websocket.MessageText, msg)
				wcancel()
				if err != nil {
					return
				}
			case <-ping.C: // heartbeat: detects dead connections
				pctx, pcancel := context.WithTimeout(ctx, 5*time.Second)
				err := conn.Ping(pctx)
				pcancel()
				if err != nil {
					return
				}
			case <-ctx.Done():
				return
			}
		}
	}()

	// Reader loop (this goroutine)
	for {
		_, data, err := conn.Read(ctx)
		if err != nil {
			break
		}
		h.broadcast <- []byte(client.name + ": " + string(data))
	}
	h.unregister <- client
}

func main() {
	hub := NewHub()
	go hub.Run(context.Background())
	http.HandleFunc("/chat", hub.ServeWS)
	log.Println("ws://localhost:8080/chat?name=asha")
	log.Fatal(http.ListenAndServe(":8080", nil))
}
```

Rooms: change `clients` into `map[string]map[*Client]bool` (room → clients) and include the room in each broadcast.

### WebSocket client with auto-reconnect (scoreboard)

```go
func followScores(ctx context.Context, url string) {
	backoff := time.Second
	for ctx.Err() == nil {
		c, _, err := websocket.Dial(ctx, url, nil)
		if err == nil {
			backoff = time.Second // connected: reset the backoff
			for {
				_, msg, err := c.Read(ctx)
				if err != nil {
					break
				}
				log.Printf("score update: %s", msg)
			}
			c.CloseNow()
		}
		log.Printf("disconnected, reconnecting in %v", backoff)
		select {
		case <-time.After(backoff):
		case <-ctx.Done():
			return
		}
		backoff = min(backoff*2, 30*time.Second)
	}
}
```

After reconnecting, a real client asks for what it missed: "send me everything after message ID 1042".

### WebSocket security checklist
- **Check the Origin** (prevents other websites from connecting with your user's cookies).
- **Authenticate** during the HTTP upgrade (cookie or a short-lived token in the query string).
- **Limit message size** (`SetReadLimit`) and **message rate** per client.
- Use `wss://` (TLS) in production.

---

## 4. Streaming HTTP responses (NDJSON)

For exports, AI responses or long reports, send results as they're produced instead of building one giant response.
**NDJSON** is one JSON object per line:

```go
func exportOrders(w http.ResponseWriter, r *http.Request) {
	w.Header().Set("Content-Type", "application/x-ndjson")
	rc := http.NewResponseController(w)
	enc := json.NewEncoder(w)

	for i := 1; i <= 1_000_000; i++ { // in real code: iterate over database rows
		if r.Context().Err() != nil {
			return // client gave up
		}
		enc.Encode(map[string]any{"id": i, "status": "PAID"})
		if i%1000 == 0 {
			rc.Flush() // send in batches
		}
	}
}
```

Memory stays flat even for millions of rows. The client reads line by line with `bufio.Scanner`.

---

## 5. gRPC streaming

gRPC (Chapter 10) supports four call types:

| Type | Proto syntax | Example |
|---|---|---|
| Unary | `rpc Get(Req) returns (Resp)` | normal request/response |
| **Server streaming** | `rpc Watch(Req) returns (stream Event)` | subscribe to price updates |
| **Client streaming** | `rpc Upload(stream Chunk) returns (Summary)` | upload a file in chunks, sensor data |
| **Bidirectional** | `rpc Chat(stream Msg) returns (stream Msg)` | chat, live collaboration |

```protobuf
service Market {
  rpc WatchPrices(WatchRequest) returns (stream PriceUpdate);
  rpc UploadTrades(stream Trade) returns (UploadSummary);
  rpc Chat(stream ChatMessage) returns (stream ChatMessage);
}
```

Server streaming implementation:

```go
func (s *marketServer) WatchPrices(req *pb.WatchRequest, stream pb.Market_WatchPricesServer) error {
	ticker := time.NewTicker(time.Second)
	defer ticker.Stop()
	for {
		select {
		case <-stream.Context().Done(): // client cancelled or disconnected
			return stream.Context().Err()
		case <-ticker.C:
			if err := stream.Send(&pb.PriceUpdate{Symbol: req.Symbol, Price: currentPrice(req.Symbol)}); err != nil {
				return err
			}
		}
	}
}
```

Client:

```go
stream, err := client.WatchPrices(ctx, &pb.WatchRequest{Symbol: "AAPL"})
if err != nil {
	return err
}
for {
	update, err := stream.Recv()
	if err == io.EOF {
		break // server finished
	}
	if err != nil {
		return err
	}
	fmt.Println(update.Symbol, update.Price)
}
```

Client streaming (upload):

```go
func (s *marketServer) UploadTrades(stream pb.Market_UploadTradesServer) error {
	count := 0
	for {
		trade, err := stream.Recv()
		if err == io.EOF { // client finished sending
			return stream.SendAndClose(&pb.UploadSummary{Count: int32(count)})
		}
		if err != nil {
			return err
		}
		count++
		_ = trade
	}
}
```

Bidirectional: the handler typically runs a receive loop in one goroutine and sends from another, just like the
WebSocket reader/writer pair.

gRPC streams have **built-in flow control** (HTTP/2): if the receiver is slow, `Send` eventually blocks.
That's backpressure for free.

---

## 6. Backpressure and slow consumers ⭐

The central problem of every streaming system: **what happens when the producer is faster than the consumer?**

| Strategy | How | When |
|---|---|---|
| **Block** (backpressure) | the producer waits (full channel, TCP window, gRPC flow control) | every message matters, and slowing the producer is acceptable |
| **Drop newest / oldest** | `select { case ch <- m: default: }` or a ring buffer | live prices, positions: only the latest value matters |
| **Coalesce** | keep only the latest value per key (e.g. per stock symbol) and send it when the client is ready | dashboards, tickers |
| **Disconnect** | kick the slow client; it reconnects and resyncs | chat hubs, protecting the server |
| **Buffer to disk / broker** | Kafka keeps messages until consumers catch up | event pipelines, analytics |

There is no free lunch: you choose between memory, latency and completeness.

---

## 7. Scaling across many servers: pub/sub ⭐

One server can hold maybe 50k–500k WebSocket connections. With 10 servers, Asha might be connected to server 1 and
Ravi to server 7. How does Asha's message reach Ravi?

```
  Asha ──ws── [Server 1] ──publish──►  ┌────────────┐  ──deliver──► [Server 7] ──ws── Ravi
                                       │  Pub/Sub   │
  Meera ─ws── [Server 3] ◄──deliver──  │  (Redis /  │
                                       │   NATS)    │
                                       └────────────┘
```

Every server **subscribes** to the channels (rooms) its clients care about and **publishes** messages from its
clients. The broker delivers each message to all subscribed servers, which forward it to their local clients.

### Redis Pub/Sub

```go
rdb := redis.NewClient(&redis.Options{Addr: "localhost:6379"})

// publish (when a local client sends a message)
rdb.Publish(ctx, "room:general", "asha: hello")

// subscribe (each server, once per room)
sub := rdb.Subscribe(ctx, "room:general")
for msg := range sub.Channel() {
	hub.broadcast <- []byte(msg.Payload) // forward to local WebSocket clients
}
```

Redis Pub/Sub is fire-and-forget: servers that are offline miss messages. For durable history, store messages in a
database (or use Redis Streams) and let reconnecting clients fetch what they missed.

### Choosing a broker

| Broker | Model | Strengths |
|---|---|---|
| **Redis Pub/Sub** | fire-and-forget broadcast | simple, very fast, probably already deployed |
| **Redis Streams** | append-only log with consumer groups | durable, replayable, lightweight |
| **NATS** (written in Go) | pub/sub, request/reply; JetStream for persistence | very fast, simple operations |
| **Kafka** | partitioned, durable, replayable log | huge throughput, event sourcing, analytics; heavier to run |
| **RabbitMQ** | queues with routing | task queues, complex routing |

### Kafka concepts in one minute
- A **topic** is split into **partitions**; each partition is an ordered, append-only log.
- Messages with the same **key** (e.g. `user_id`) go to the same partition, so they stay in order.
- A **consumer group** shares partitions among its members: add consumers to scale out processing.
- Consumers track an **offset** (their position in the log). Commit the offset **after** processing for
  **at-least-once** delivery, which means your processing must tolerate duplicates (be **idempotent**).

Go clients: `github.com/twmb/franz-go` (modern, fast) or `github.com/segmentio/kafka-go`.

---

## 8. Real-time system design checklist

- **Connection limits** per server, and OS file-descriptor limits (`ulimit -n`).
- **Heartbeats** (ping/pong) to detect dead connections.
- **Per-client bounded queues**, with a clear slow-consumer policy.
- **Reconnect with backoff + jitter** on clients, with resume from the last event ID.
- **Load balancer** support for long-lived connections (idle timeouts longer than your heartbeat interval).
- **Graceful shutdown**: tell clients to reconnect elsewhere (send a close frame) before exiting.
- **Fan-out cost**: one message to a 1M-member room is 1M sends, so shard large rooms and batch the work.
- **Ordering**: per-room sequence numbers so clients can detect gaps.
- **Security**: auth at connect time, origin checks, message size and rate limits, TLS.

---

## Common mistakes

| Mistake | Fix |
|---|---|
| Forgetting `Flush()` in SSE | call `rc.Flush()` after each event |
| Not watching `r.Context().Done()` | one leaked goroutine per disconnected client |
| Multiple goroutines writing to one WebSocket | one writer goroutine per connection |
| Unbounded per-client buffers | bounded channels + drop/disconnect policy |
| No heartbeats | dead connections linger for hours |
| The server's `WriteTimeout` killing SSE streams | `ResponseController.SetWriteDeadline(time.Time{})` for streaming routes |
| Assuming all clients are on one server | pub/sub between servers |

---

## Practice

1. Build the SSE price server and open it in two browser tabs. Then make it broadcast one shared feed using the `Broker`.
2. Build the WebSocket chat hub and add rooms (`/chat?room=go&name=asha`).
3. Add message history: keep the last 50 messages per room in a ring buffer and send them to newly joined clients.
4. Simulate a slow client (one that never reads) and verify that the hub disconnects it without affecting others.
5. Run two instances of the chat server on different ports and connect them with Redis Pub/Sub so users on different servers can talk.
6. Write an NDJSON export endpoint that streams 1 million rows; check that memory stays flat (Chapter 15 shows how to measure).

---

## Interview check
- Polling vs long polling vs SSE vs WebSocket: when do you use each?
- How does a WebSocket connection start?
- How would you design a chat system for 10 million users across many servers?
- What do you do with slow consumers?
- What is backpressure? How do channels, TCP and gRPC provide it?
- What are the four types of gRPC calls?
- Kafka partitions, consumer groups and offsets: explain them. What does at-least-once delivery imply?
