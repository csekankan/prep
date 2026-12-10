# Chapter 13 — Real-Time Streaming ⭐

## What you'll learn
- Ways to push data to clients: polling, long polling, SSE, WebSockets, gRPC streaming
- **Server-Sent Events** with FastAPI
- **WebSockets** with FastAPI: a chat room, a connection manager, heartbeats
- Scaling real-time servers across many processes with **Redis Pub/Sub**
- Streaming HTTP responses (large downloads, LLM token streaming)
- **gRPC** with streaming in Python
- Backpressure, slow consumers, reconnection, and delivery guarantees

Live chat, notifications, stock tickers, ride tracking, collaborative editing, and AI chat responses all need
the server to send data **without the client asking each time**.

---

## 1. The options

| Technique | How | Direction | Good for |
|---|---|---|---|
| **Short polling** | client asks every N seconds | client → server | simple, low-frequency updates |
| **Long polling** | server holds the request open until data arrives (or timeout), client re-asks | server → client | fallback when nothing else works |
| **SSE** (Server-Sent Events) | one long HTTP response, server writes events as text | server → client | notifications, feeds, progress, LLM output |
| **WebSocket** | HTTP upgrades to a persistent two-way TCP channel | both ways | chat, games, collaboration, trading |
| **gRPC streaming** | HTTP/2 streams with Protobuf messages | either / both | service-to-service streaming |
| **Webhooks** | server calls *your* URL when something happens | server → server | payment events, GitHub events |

Rule of thumb: need only server → client? Use **SSE** (simpler, works through proxies, auto-reconnects).
Need two-way, low latency? Use **WebSockets**. Between backend services? **gRPC** or a message broker.

---

## 2. Long polling (to understand the idea)

```python
import asyncio
from fastapi import FastAPI

app = FastAPI()
new_message = asyncio.Event()
messages: list[str] = []

@app.get("/poll")
async def poll(since: int = 0):
    if since >= len(messages):
        try:
            async with asyncio.timeout(25):          # hold the request up to 25 s
                await new_message.wait()
        except TimeoutError:
            return {"messages": [], "next": since}   # client immediately asks again
    return {"messages": messages[since:], "next": len(messages)}

@app.post("/send")
async def send(text: str):
    messages.append(text)
    new_message.set()          # wake all waiting requests
    new_message.clear()
    return {"ok": True}
```

With asyncio, thousands of waiting requests cost almost nothing: each is just a suspended coroutine.

---

## 3. Server-Sent Events (SSE)

The response stays open with `Content-Type: text/event-stream`. Each event is text lines ending with a blank line:

```
id: 42
event: price
data: {"symbol": "AAPL", "price": 231.5}

```

```python
import asyncio
import json
import random
from fastapi import FastAPI, Request
from fastapi.responses import StreamingResponse

app = FastAPI()

async def price_events(request: Request, symbol: str):
    event_id = 0
    while True:
        if await request.is_disconnected():          # stop work when the client leaves
            break
        event_id += 1
        payload = {"symbol": symbol, "price": round(random.uniform(100, 200), 2)}
        yield f"id: {event_id}\nevent: price\ndata: {json.dumps(payload)}\n\n"
        await asyncio.sleep(1)

@app.get("/prices/{symbol}/stream")
async def stream_prices(symbol: str, request: Request):
    return StreamingResponse(
        price_events(request, symbol),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},  # tell nginx not to buffer
    )
```

Browser client:

```javascript
const es = new EventSource("/prices/AAPL/stream");
es.addEventListener("price", (e) => console.log(JSON.parse(e.data)));
// on disconnect, the browser reconnects automatically and sends Last-Event-ID
```

Test with `curl -N localhost:8000/prices/AAPL/stream`.

- The browser sends `Last-Event-ID` when reconnecting, so the server can resume from where it left off.
- Send a comment line (`: ping\n\n`) every ~15 s so proxies don't close idle connections.
- The `sse-starlette` library adds pings and helpers.

### Streaming LLM tokens

AI chat apps stream each token as it's generated using the same mechanism:

```python
async def tokens(prompt: str):
    for word in f"You asked: {prompt}. Here is a streamed answer.".split():
        yield f"data: {json.dumps({'token': word})}\n\n"
        await asyncio.sleep(0.05)
    yield "data: [DONE]\n\n"
```

---

## 4. WebSockets

A WebSocket starts as an HTTP request with `Upgrade: websocket`. After the handshake, both sides send
**frames** (text or binary) at any time over the same TCP connection.

### Echo

```python
from fastapi import FastAPI, WebSocket, WebSocketDisconnect

app = FastAPI()

@app.websocket("/ws/echo")
async def echo(ws: WebSocket):
    await ws.accept()
    try:
        while True:
            text = await ws.receive_text()
            await ws.send_text(f"echo: {text}")
    except WebSocketDisconnect:
        pass
```

Client (Python, `pip install websockets`):

```python
import asyncio
import websockets

async def main():
    async with websockets.connect("ws://localhost:8000/ws/echo") as ws:
        await ws.send("hello")
        print(await ws.recv())      # echo: hello

asyncio.run(main())
```

### A chat room with a connection manager

```python
import asyncio
import json
from collections import defaultdict
from fastapi import FastAPI, WebSocket, WebSocketDisconnect

app = FastAPI()

class RoomManager:
    def __init__(self):
        self.rooms: dict[str, set[WebSocket]] = defaultdict(set)

    async def join(self, room: str, ws: WebSocket) -> None:
        await ws.accept()
        self.rooms[room].add(ws)

    def leave(self, room: str, ws: WebSocket) -> None:
        self.rooms[room].discard(ws)
        if not self.rooms[room]:
            del self.rooms[room]

    async def broadcast(self, room: str, message: dict) -> None:
        data = json.dumps(message)
        targets = list(self.rooms.get(room, ()))
        results = await asyncio.gather(
            *(self._send(ws, data) for ws in targets), return_exceptions=True
        )
        for ws, result in zip(targets, results):
            if isinstance(result, Exception):          # dead or too-slow connection
                self.leave(room, ws)

    async def _send(self, ws: WebSocket, data: str) -> None:
        async with asyncio.timeout(2):                 # never let one slow client block everyone
            await ws.send_text(data)

manager = RoomManager()

@app.websocket("/ws/rooms/{room}")
async def chat(ws: WebSocket, room: str, user: str = "anon"):
    await manager.join(room, ws)
    await manager.broadcast(room, {"type": "join", "user": user})
    try:
        while True:
            msg = await ws.receive_json()
            text = str(msg.get("text", ""))[:1000]       # validate and limit input
            await manager.broadcast(room, {"type": "message", "user": user, "text": text})
    except WebSocketDisconnect:
        manager.leave(room, ws)
        await manager.broadcast(room, {"type": "leave", "user": user})
```

Browser:

```javascript
const ws = new WebSocket("ws://localhost:8000/ws/rooms/general?user=asha");
ws.onmessage = (e) => console.log(JSON.parse(e.data));
ws.onopen = () => ws.send(JSON.stringify({ text: "hi all" }));
```

### Authentication

Browsers can't set custom headers on WebSocket connections. Options:
- Send a short-lived token as a query parameter (`?token=...`) and validate it before `accept()`; make sure it isn't logged.
- Use a cookie (then also check the `Origin` header to prevent cross-site WebSocket hijacking).
- Accept, then require an `auth` message first and close if it doesn't arrive in a few seconds.

```python
@app.websocket("/ws")
async def secure_ws(ws: WebSocket, token: str):
    user = verify_token(token)        # Chapter 14
    if user is None:
        await ws.close(code=1008)     # policy violation
        return
    await ws.accept()
```

### Heartbeats

Idle connections get silently dropped by NATs and load balancers (often after 60 s). Detect dead peers with
ping/pong: the `websockets` library and Uvicorn send WebSocket pings automatically (`--ws-ping-interval`,
`--ws-ping-timeout`). For app-level presence ("is the user online?"), have clients send a heartbeat message
every 20–30 s.

---

## 5. Scaling across processes and machines

The `RoomManager` above only knows sockets **in its own process**. With 4 Uvicorn workers × 3 servers, two
users in the same room may be connected to different processes. Solution: a **pub/sub broker** that every
process subscribes to.

```
user A ─ws─> worker 1 ──publish "room:general"──> [ Redis Pub/Sub ] ──> worker 1, 2, 3 ... ─ws─> everyone in room
```

```python
import asyncio
import json
import redis.asyncio as redis
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from contextlib import asynccontextmanager

r = redis.Redis(host="localhost", decode_responses=True)
local_rooms: dict[str, set[WebSocket]] = {}

async def redis_listener():
    pubsub = r.pubsub()
    await pubsub.psubscribe("room:*")
    async for msg in pubsub.listen():
        if msg["type"] != "pmessage":
            continue
        room = msg["channel"].removeprefix("room:")
        for ws in list(local_rooms.get(room, ())):
            try:
                await ws.send_text(msg["data"])
            except Exception:
                local_rooms[room].discard(ws)

@asynccontextmanager
async def lifespan(app: FastAPI):
    task = asyncio.create_task(redis_listener())
    yield
    task.cancel()

app = FastAPI(lifespan=lifespan)

@app.websocket("/ws/rooms/{room}")
async def chat(ws: WebSocket, room: str, user: str = "anon"):
    await ws.accept()
    local_rooms.setdefault(room, set()).add(ws)
    try:
        while True:
            text = (await ws.receive_json()).get("text", "")
            await r.publish(f"room:{room}", json.dumps({"user": user, "text": text}))
    except WebSocketDisconnect:
        local_rooms[room].discard(ws)
```

- **Redis Pub/Sub** is fire-and-forget: if a process is down, it misses messages.
- For history and guaranteed delivery, store messages (Postgres/Cassandra) and/or use **Redis Streams** or **Kafka**, and let clients fetch what they missed on reconnect using the last message ID.
- Load balancers must support WebSocket upgrades and long timeouts. Sticky sessions are only needed if you keep per-connection state on the server.

(The full architecture of a chat system at scale is in the HLD guide: *48. Chat System.pdf* and *47. Whats APP.pdf*.
Chapter 23 builds a working version.)

---

## 6. Streaming large HTTP responses

Don't build a 2 GB CSV in memory. Generate it as you go:

```python
import csv
import io
from fastapi.responses import StreamingResponse

async def csv_rows():
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["id", "amount"])
    for i in range(1_000_000):                  # in reality: iterate a DB cursor in batches
        writer.writerow([i, i * 10])
        if i % 1000 == 0:
            yield buf.getvalue()
            buf.seek(0); buf.truncate()
    yield buf.getvalue()

@app.get("/export.csv")
async def export():
    return StreamingResponse(csv_rows(), media_type="text/csv",
                             headers={"Content-Disposition": "attachment; filename=export.csv"})
```

Uploads: read `UploadFile` in chunks (`await file.read(1 << 20)`) and write to disk/S3 as you go.

---

## 7. gRPC streaming

**gRPC** uses HTTP/2 and Protocol Buffers: compact binary messages, generated clients, and four call types:
unary, server streaming, client streaming, and bidirectional streaming.

```protobuf
// prices.proto
syntax = "proto3";
package prices;

service PriceService {
  rpc GetPrice (PriceRequest) returns (Price);                // unary
  rpc Watch (PriceRequest) returns (stream Price);            // server streaming
  rpc Trade (stream Order) returns (stream Fill);             // bidirectional
}

message PriceRequest { string symbol = 1; }
message Price { string symbol = 1; double value = 2; int64 ts = 3; }
message Order { string symbol = 1; int32 qty = 2; }
message Fill  { string symbol = 1; int32 qty = 2; double price = 3; }
```

```bash
pip install grpcio grpcio-tools
python -m grpc_tools.protoc -I. --python_out=. --grpc_python_out=. prices.proto
# generates prices_pb2.py (messages) and prices_pb2_grpc.py (client/server stubs)
```

Async server:

```python
import asyncio
import random
import time
import grpc
import prices_pb2
import prices_pb2_grpc

class PriceService(prices_pb2_grpc.PriceServiceServicer):
    async def GetPrice(self, request, context):
        return prices_pb2.Price(symbol=request.symbol, value=150.0, ts=int(time.time()))

    async def Watch(self, request, context):
        while True:                                     # ends when the client cancels
            yield prices_pb2.Price(symbol=request.symbol,
                                   value=round(random.uniform(100, 200), 2),
                                   ts=int(time.time()))
            await asyncio.sleep(1)

    async def Trade(self, request_iterator, context):
        async for order in request_iterator:            # read and write independently
            yield prices_pb2.Fill(symbol=order.symbol, qty=order.qty, price=150.0)

async def serve():
    server = grpc.aio.server()
    prices_pb2_grpc.add_PriceServiceServicer_to_server(PriceService(), server)
    server.add_insecure_port("[::]:50051")             # use TLS credentials in production
    await server.start()
    await server.wait_for_termination()

asyncio.run(serve())
```

Async client:

```python
async def watch():
    async with grpc.aio.insecure_channel("localhost:50051") as channel:
        stub = prices_pb2_grpc.PriceServiceStub(channel)
        print(await stub.GetPrice(prices_pb2.PriceRequest(symbol="AAPL"), timeout=2))
        async for price in stub.Watch(prices_pb2.PriceRequest(symbol="AAPL")):
            print(price.symbol, price.value)
```

gRPC vs REST: gRPC is faster and strongly typed, with built-in streaming and deadlines, but browsers can't call it
directly (needs gRPC-Web) and it's harder to debug with curl. Common pattern: REST/JSON at the edge, gRPC between services.

---

## 8. Hard problems in real-time systems

### Slow consumers and backpressure

If one client's network is slow, `await ws.send_text()` waits. Never let that block everyone else:
- Send with a timeout (as in `RoomManager._send`) and disconnect clients that can't keep up.
- Or give each connection its own **bounded** `asyncio.Queue` and a sender task; if the queue is full, drop
  old messages (OK for prices) or disconnect (required for chat).

```python
class Client:
    def __init__(self, ws: WebSocket):
        self.ws = ws
        self.queue: asyncio.Queue[str] = asyncio.Queue(maxsize=100)

    def offer(self, msg: str) -> bool:
        try:
            self.queue.put_nowait(msg)
            return True
        except asyncio.QueueFull:
            return False                       # caller decides: drop or disconnect

    async def sender(self) -> None:
        while True:
            await self.ws.send_text(await self.queue.get())
```

### Delivery guarantees

| Guarantee | Meaning | How |
|---|---|---|
| At-most-once | may lose, never duplicates | fire and forget (Redis Pub/Sub) |
| At-least-once | never loses, may duplicate | store + ack + retry; client dedupes by message ID |
| Exactly-once (effectively) | at-least-once + idempotent processing | dedupe table / idempotency keys |

### Ordering

Give each message a per-room sequence number (e.g. Redis `INCR room:general:seq`) so clients can order and
detect gaps, then fetch missing messages over REST.

### Reconnection

Clients must reconnect with **exponential backoff + jitter**, otherwise a server restart triggers a
thundering herd of reconnects. On reconnect, send the last seen message ID and replay what was missed.

### Capacity

Each WebSocket is an open socket: budget memory (~10–50 KB per connection in Python, more with buffers), raise
the file descriptor limit (`ulimit -n`), and drain connections gracefully during deploys (send a "reconnect" message, then close).

---

## Common mistakes

- Using WebSockets when SSE would do.
- Keeping connection state only in process memory with multiple workers.
- One slow client blocking a broadcast loop.
- No heartbeats → "zombie" connections that never close.
- Trusting client messages without validation and size limits.
- Tokens in URLs that end up in access logs.
- Proxies buffering SSE (set `X-Accel-Buffering: no` for nginx).

---

## Practice

1. Build an SSE endpoint `/jobs/{id}/progress` that streams 0→100% progress for a fake background job.
2. Extend the chat room with nicknames, a "user is typing" event, and a `/rooms/{room}/history` REST endpoint returning the last 50 messages.
3. Run the Redis-backed chat with `uvicorn --workers 4` and confirm users on different workers see each other's messages.
4. Add per-client bounded queues to the chat and disconnect clients whose queue overflows.
5. Implement the `PriceService` gRPC server and a client that watches two symbols concurrently with `asyncio.gather`.

<details>
<summary>Solution (1)</summary>

```python
import asyncio
import json
from fastapi import FastAPI, Request
from fastapi.responses import StreamingResponse

app = FastAPI()
progress: dict[str, int] = {}

async def run_job(job_id: str) -> None:
    for p in range(0, 101, 10):
        progress[job_id] = p
        await asyncio.sleep(0.5)

@app.post("/jobs/{job_id}")
async def start(job_id: str):
    app.state.tasks = getattr(app.state, "tasks", set())
    task = asyncio.create_task(run_job(job_id))
    app.state.tasks.add(task)                       # keep a reference
    task.add_done_callback(app.state.tasks.discard)
    return {"started": job_id}

@app.get("/jobs/{job_id}/progress")
async def job_progress(job_id: str, request: Request):
    async def events():
        last = -1
        while not await request.is_disconnected():
            p = progress.get(job_id, 0)
            if p != last:
                last = p
                yield f"data: {json.dumps({'progress': p})}\n\n"
            if p >= 100:
                yield "event: done\ndata: {}\n\n"
                return
            await asyncio.sleep(0.2)
    return StreamingResponse(events(), media_type="text/event-stream")
```
</details>

---

## Interview check
- Polling vs long polling vs SSE vs WebSockets: when do you use each?
- How does the WebSocket handshake work?
- How do you scale WebSockets across many servers?
- How do you handle a slow consumer?
- At-least-once vs at-most-once delivery? How do you get "exactly once"?
- How should clients reconnect? Why add jitter?
- gRPC vs REST? What are the four gRPC call types?
- How do you authenticate a WebSocket connection from a browser?

<details>
<summary>Answers</summary>

**Polling vs long polling vs SSE vs WebSockets: when do you use each?**
Polling: simple, for infrequent updates. Long polling: near-real-time where streaming isn't possible. SSE: one-way server → client stream over plain HTTP (notifications, live feeds, LLM token streaming) with automatic reconnect. WebSockets: full-duplex, low latency, both sides send (chat, games, collaborative editing).

**How does the WebSocket handshake work?**
The client sends an HTTP/1.1 GET with `Upgrade: websocket`, `Connection: Upgrade` and a random `Sec-WebSocket-Key`. The server replies `101 Switching Protocols` with `Sec-WebSocket-Accept` (SHA-1 of the key plus a fixed GUID, base64-encoded). The same TCP connection then carries WebSocket frames.

**How do you scale WebSockets across many servers?**
Each server holds only its own connections, so a message for user B may arrive at the server holding user A. Use a shared pub/sub backplane (Redis Pub/Sub or Streams, Kafka, NATS): every server publishes events and subscribes to channels for the users or rooms it holds. Add a load balancer that supports long-lived connections, and track presence in Redis.

**How do you handle a slow consumer?**
Give each connection a bounded send queue. When it's full, drop messages (for lossy data like cursor positions), coalesce to the latest state, or disconnect the client so it reconnects and resyncs. Never let one slow client block broadcasts to others or grow memory unboundedly.

**At-least-once vs at-most-once delivery? How do you get "exactly once"?**
At-most-once: send and forget, so messages may be lost. At-least-once: retry until acknowledged, so messages may be duplicated. "Exactly once" in practice is at-least-once delivery plus idempotent processing (dedupe by message id) or transactional processing.

**How should clients reconnect? Why add jitter?**
Reconnect automatically with exponential backoff plus random jitter, resume from the last received event id or sequence number (SSE `Last-Event-ID`), and resync state if the gap is too large. Jitter prevents a thundering herd where every client reconnects at the same instant after a server restart.

**gRPC vs REST? What are the four gRPC call types?**
gRPC uses HTTP/2 + Protobuf: compact binary, strict contracts, code generation, streaming, deadlines — best for internal service-to-service calls. REST/JSON is human-readable, works with browsers and caches — best for public APIs. Call types: unary, server streaming, client streaming, bidirectional streaming.

**How do you authenticate a WebSocket connection from a browser?**
Browsers can't set custom headers on WebSockets. Options: cookie-based sessions (check the `Origin` header to prevent cross-site hijacking), a short-lived single-use token in the query string obtained from an authenticated REST call, or an auth message as the first frame. Validate before accepting, and re-check on token expiry.

</details>
