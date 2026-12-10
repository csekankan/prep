# Chapter 09 — Networking and Sockets ⭐

## What you'll learn
- How the internet moves data: IP, ports, TCP, UDP, DNS
- TCP sockets: a client and an echo server from scratch
- **Message framing**: why `recv` doesn't return "a message", and how to fix it
- Serving many clients: threads, `selectors` (I/O multiplexing), and asyncio streams
- A tiny Redis-like key-value server with a text protocol
- UDP sockets
- TLS (HTTPS) with the `ssl` module
- Timeouts, keep-alive, and socket options
- HTTP clients done right: `httpx`, connection pools, timeouts, retries
- What happens when you type a URL

Every web framework, database driver and message queue is built on sockets. Understanding them makes you
the person who can debug "connection reset by peer" at 3 AM.

---

## 1. The basics in five minutes

- **IP address**: identifies a machine on a network (`192.168.1.10`, `2001:db8::1`). `127.0.0.1` / `localhost` is "this machine".
- **Port**: identifies a program on that machine (0–65535). HTTP 80, HTTPS 443, PostgreSQL 5432, Redis 6379. Ports below 1024 need admin rights.
- **Socket**: one endpoint of a connection = IP + port. A connection is identified by the 4-tuple (client IP, client port, server IP, server port).
- **DNS**: turns names (`api.example.com`) into IP addresses.

```python
import socket
print(socket.gethostbyname("example.com"))
print(socket.getaddrinfo("example.com", 443, type=socket.SOCK_STREAM)[0][4])
```

### TCP vs UDP

| | TCP | UDP |
|---|---|---|
| Connection | yes (3-way handshake: SYN, SYN-ACK, ACK) | no |
| Reliable, ordered | yes (retransmits lost packets) | no: may lose, duplicate, reorder |
| Data model | a **byte stream** (no message boundaries) | individual **datagrams** (messages) |
| Speed / overhead | more | less |
| Used by | HTTP/1.1, HTTP/2, databases, SSH | DNS, video/voice calls, games, metrics (StatsD), QUIC/HTTP3 |

### The layers (simplified)

```
Application   HTTP, WebSocket, gRPC, your protocol
Transport     TCP / UDP           ← sockets live here
Network       IP                  (routing between machines)
Link          Ethernet / Wi-Fi
```

---

## 2. A TCP client

```python
import socket

with socket.create_connection(("example.com", 80), timeout=5) as sock:
    request = (
        "GET / HTTP/1.1\r\n"
        "Host: example.com\r\n"
        "Connection: close\r\n"
        "\r\n"
    )
    sock.sendall(request.encode("ascii"))     # sendall loops until every byte is sent
    chunks = []
    while True:
        data = sock.recv(4096)                # up to 4096 bytes; b"" means the server closed
        if not data:
            break
        chunks.append(data)

response = b"".join(chunks).decode("utf-8", errors="replace")
print(response.split("\r\n")[0])              # HTTP/1.1 200 OK
```

That's literally all HTTP is: text over a TCP socket. `create_connection` handles DNS, IPv4/IPv6, and the connect timeout.

---

## 3. A TCP echo server

```python
import socket

HOST, PORT = "127.0.0.1", 9000

with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as server:   # IPv4, TCP
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)    # restart without "Address already in use"
    server.bind((HOST, PORT))     # claim the address
    server.listen(128)            # start accepting; 128 = backlog of pending connections
    print(f"listening on {HOST}:{PORT}")
    while True:
        conn, addr = server.accept()          # blocks until a client connects; returns a NEW socket
        with conn:
            print("client", addr)
            while data := conn.recv(4096):
                conn.sendall(data)            # echo back
```

Try it: run the server, then in another terminal `nc 127.0.0.1 9000` and type lines.

Lifecycle: **server** `socket → bind → listen → accept → recv/send → close`;
**client** `socket → connect → send/recv → close`.

Problem: this server handles **one client at a time**. A second client waits until the first disconnects.
Sections 5–7 fix that.

---

## 4. Message framing ⭐ (the #1 socket bug)

TCP is a **stream of bytes**, not messages. If the client calls `send(b"hello")` and `send(b"world")`, the
server might `recv` `b"helloworld"`, or `b"hel"` then `b"loworld"`. You must define where messages begin and end.

Two common solutions:

### a) Delimiter-based (e.g. newline): text protocols like Redis, SMTP, HTTP headers

```python
class LineReader:
    def __init__(self, sock: socket.socket):
        self.sock = sock
        self.buf = bytearray()

    def readline(self) -> bytes | None:
        while b"\n" not in self.buf:
            chunk = self.sock.recv(4096)
            if not chunk:
                return None                  # connection closed
            self.buf += chunk
            if len(self.buf) > 64 * 1024:
                raise ValueError("line too long")   # protect memory from abusive clients
        line, _, rest = self.buf.partition(b"\n")
        self.buf = bytearray(rest)
        return bytes(line)
```

Note we split on bytes, then decode complete lines. Decoding each chunk separately could cut a multi-byte UTF-8 character in half.

### b) Length-prefixed: binary protocols (Kafka, PostgreSQL, gRPC)

Send a fixed-size header with the body length, then the body:

```python
import json
import struct

def send_msg(sock: socket.socket, obj: dict) -> None:
    body = json.dumps(obj).encode()
    sock.sendall(struct.pack("!I", len(body)) + body)   # 4-byte big-endian length + body

def recv_exact(sock: socket.socket, n: int) -> bytes:
    buf = bytearray()
    while len(buf) < n:
        chunk = sock.recv(n - len(buf))
        if not chunk:
            raise ConnectionError("peer closed mid-message")
        buf += chunk
    return bytes(buf)

def recv_msg(sock: socket.socket, max_size: int = 10 * 1024 * 1024) -> dict:
    (length,) = struct.unpack("!I", recv_exact(sock, 4))
    if length > max_size:
        raise ValueError("message too large")
    return json.loads(recv_exact(sock, length))
```

Always cap the maximum message size, or a client can make you allocate gigabytes.

---

## 5. Many clients with threads

```python
import socket
import threading

def handle(conn: socket.socket, addr) -> None:
    with conn:
        conn.settimeout(60)                 # drop idle clients
        try:
            while data := conn.recv(4096):
                conn.sendall(data)
        except (ConnectionResetError, TimeoutError):
            pass

def serve(host="127.0.0.1", port=9000) -> None:
    with socket.create_server((host, port), reuse_port=False) as server:
        while True:
            conn, addr = server.accept()
            threading.Thread(target=handle, args=(conn, addr), daemon=True).start()

serve()
```

Simple and fine for hundreds of clients. With 10,000 connections, 10,000 threads use lots of memory and switching
overhead. The standard library's `socketserver.ThreadingTCPServer` packages this pattern.

---

## 6. I/O multiplexing with `selectors`

How does one thread watch thousands of sockets? The OS offers **readiness notification**: `epoll` (Linux),
`kqueue` (macOS/BSD). You register sockets and ask "which ones have data now?". This is the engine under
asyncio, Node.js, nginx, and Redis.

```python
import selectors
import socket

sel = selectors.DefaultSelector()       # picks epoll/kqueue automatically

def accept(server: socket.socket) -> None:
    conn, addr = server.accept()
    conn.setblocking(False)
    sel.register(conn, selectors.EVENT_READ, read)

def read(conn: socket.socket) -> None:
    try:
        data = conn.recv(4096)
    except ConnectionResetError:
        data = b""
    if data:
        conn.send(data)                 # simplified: a real server buffers unsent data and waits for EVENT_WRITE
    else:
        sel.unregister(conn)
        conn.close()

server = socket.create_server(("127.0.0.1", 9000))
server.setblocking(False)
sel.register(server, selectors.EVENT_READ, accept)

while True:
    for key, _ in sel.select():          # blocks until at least one socket is ready
        callback = key.data
        callback(key.fileobj)
```

One thread, thousands of connections. But the callback style gets messy fast, which is why asyncio exists.

---

## 7. asyncio streams: the modern way

asyncio wraps the selector loop so you write straight-line code with `await`:

```python
import asyncio

async def handle(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
    addr = writer.get_extra_info("peername")
    try:
        while True:
            line = await asyncio.wait_for(reader.readline(), timeout=60)   # framing by newline built in
            if not line:
                break
            writer.write(line.upper())
            await writer.drain()                 # wait if the client's receive buffer is full (backpressure)
    except (asyncio.TimeoutError, ConnectionResetError):
        pass
    finally:
        writer.close()
        await writer.wait_closed()
        print("closed", addr)

async def main() -> None:
    server = await asyncio.start_server(handle, "127.0.0.1", 9000)
    async with server:
        await server.serve_forever()

asyncio.run(main())
```

Client:

```python
async def client():
    reader, writer = await asyncio.open_connection("127.0.0.1", 9000)
    writer.write(b"hello\n")
    await writer.drain()
    print(await reader.readline())   # b'HELLO\n'
    writer.close()
    await writer.wait_closed()
```

`reader.readexactly(n)` handles length-prefixed framing; `reader.readuntil(b"\r\n")` handles custom delimiters.

---

## 8. Mini project: a Redis-like key-value server

A text protocol: one command per line. `SET key value`, `GET key`, `DEL key`, `INCR key`, `EXPIRE key seconds`.

```python
import asyncio
import time

store: dict[str, str] = {}
expires: dict[str, float] = {}

def expired(key: str) -> bool:
    exp = expires.get(key)
    if exp is not None and time.monotonic() >= exp:
        store.pop(key, None)
        expires.pop(key, None)
        return True
    return False

def execute(parts: list[str]) -> str:
    match [parts[0].upper(), *parts[1:]] if parts else []:
        case ["PING"]:
            return "+PONG"
        case ["SET", key, *value] if value:
            store[key] = " ".join(value)
            expires.pop(key, None)
            return "+OK"
        case ["GET", key]:
            if expired(key) or key not in store:
                return "$nil"
            return f"${store[key]}"
        case ["DEL", key]:
            existed = store.pop(key, None) is not None
            expires.pop(key, None)
            return f":{int(existed)}"
        case ["INCR", key]:
            expired(key)
            try:
                store[key] = str(int(store.get(key, "0")) + 1)
            except ValueError:
                return "-ERR value is not an integer"
            return f":{store[key]}"
        case ["EXPIRE", key, seconds] if seconds.isdigit():
            if key not in store:
                return ":0"
            expires[key] = time.monotonic() + int(seconds)
            return ":1"
        case _:
            return "-ERR unknown command"

async def handle(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
    try:
        while line := await reader.readline():
            reply = execute(line.decode("utf-8", errors="replace").split())
            writer.write((reply + "\r\n").encode())
            await writer.drain()
    finally:
        writer.close()

async def main() -> None:
    server = await asyncio.start_server(handle, "127.0.0.1", 6380)
    print("kv server on :6380  (try: nc localhost 6380)")
    async with server:
        await server.serve_forever()

if __name__ == "__main__":
    asyncio.run(main())
```

Because asyncio runs on one thread and `execute` contains no `await`, each command runs **atomically**
without locks. That is exactly why real Redis is single-threaded for command execution.

Extensions: a background task that deletes expired keys, persistence to an append-only file (Chapter 07),
`PUBLISH`/`SUBSCRIBE` (Chapter 13).

---

## 9. UDP

```python
import socket

# server
srv = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
srv.bind(("127.0.0.1", 9001))
# data, addr = srv.recvfrom(65535)     # one whole datagram per call
# srv.sendto(b"ack", addr)

# client
cli = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
cli.sendto(b"metric.requests:1|c", ("127.0.0.1", 9001))   # StatsD-style metric, fire and forget
```

- No connection, no guarantee of delivery or order.
- Each `recvfrom` returns exactly one datagram (message boundaries are kept, unlike TCP).
- Keep datagrams under ~1,200 bytes to avoid fragmentation.
- asyncio: `loop.create_datagram_endpoint(...)`.

---

## 10. TLS: encrypted connections

TLS encrypts the TCP stream and proves the server's identity with a certificate. HTTPS = HTTP over TLS.

```python
import socket
import ssl

ctx = ssl.create_default_context()          # verifies certificates and hostnames: keep it that way

with socket.create_connection(("example.com", 443), timeout=5) as raw:
    with ctx.wrap_socket(raw, server_hostname="example.com") as tls:
        print(tls.version())                # TLSv1.3
        print(tls.getpeercert()["subject"])
        tls.sendall(b"GET / HTTP/1.1\r\nHost: example.com\r\nConnection: close\r\n\r\n")
        print(tls.recv(100))
```

Server side:

```python
ctx = ssl.create_default_context(ssl.Purpose.CLIENT_AUTH)
ctx.load_cert_chain("server.crt", "server.key")
# asyncio: await asyncio.start_server(handle, "0.0.0.0", 8443, ssl=ctx)
```

- ⚠️ Never set `verify_mode = ssl.CERT_NONE` or `verify=False` in production. That disables protection against man-in-the-middle attacks.
- **mTLS** (mutual TLS): the client also presents a certificate. Common between internal microservices.
- In production, TLS usually terminates at a load balancer or reverse proxy (nginx, AWS ALB) in front of your Python app.

---

## 11. Timeouts and socket options

**Every network operation needs a timeout.** Without one, a stuck peer holds your thread/coroutine forever,
and eventually all workers are stuck.

```python
sock = socket.create_connection(("db.internal", 5432), timeout=3)  # connect timeout
sock.settimeout(10)                    # each recv/send timeout (raises TimeoutError)
socket.setdefaulttimeout(10)           # global default for new sockets (use sparingly)
```

| Option | Purpose |
|---|---|
| `SO_REUSEADDR` | rebind a port right after restart (skip TIME_WAIT wait) |
| `SO_REUSEPORT` | several processes accept on the same port (kernel load-balances) |
| `TCP_NODELAY` | disable Nagle's algorithm: send small packets immediately (low-latency protocols) |
| `SO_KEEPALIVE` | detect dead peers on idle connections |
| `SO_RCVBUF` / `SO_SNDBUF` | kernel buffer sizes |

```python
sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
sock.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)
```

Common errors and their meaning:

| Error | Usually means |
|---|---|
| `ConnectionRefusedError` | nothing listening on that port |
| `TimeoutError` | firewall dropping packets, or peer too slow |
| `ConnectionResetError` | peer crashed or closed abruptly (RST) |
| `BrokenPipeError` | you wrote to a connection the peer already closed |
| `OSError: [Errno 24] Too many open files` | leaking sockets, or `ulimit -n` too low |
| `socket.gaierror` | DNS lookup failed |

---

## 12. HTTP clients done right

Use `httpx` (sync + async) or `requests` (sync only). Rules for production:

```python
import httpx

# One client per application, reused: it keeps a CONNECTION POOL (no new TCP+TLS handshake per call)
client = httpx.Client(
    base_url="https://api.payments.example",
    timeout=httpx.Timeout(connect=2.0, read=5.0, write=5.0, pool=2.0),
    limits=httpx.Limits(max_connections=100, max_keepalive_connections=20),
    headers={"User-Agent": "orders-service/1.4"},
)

def get_payment(pid: str) -> dict:
    r = client.get(f"/payments/{pid}")
    r.raise_for_status()               # turn 4xx/5xx into exceptions
    return r.json()
```

- **Timeouts:** always. `requests` has **no default timeout** — a classic production outage cause.
- **Reuse clients:** creating a client per request wastes ~50–200 ms on handshakes and exhausts ports.
- **Retries:** only for idempotent requests (GET, PUT, DELETE) or with an idempotency key (Chapter 21); exponential backoff + jitter; respect `Retry-After`.
- **Close** clients at shutdown (`client.close()` or use `with`).
- Stream large downloads instead of loading them into memory:

```python
with client.stream("GET", "/exports/big.csv") as r:
    with open("big.csv", "wb") as f:
        for chunk in r.iter_bytes(chunk_size=1 << 20):
            f.write(chunk)
```

---

## 13. What happens when you type a URL? (classic interview question)

1. **Parse** the URL: scheme `https`, host `shop.com`, path `/cart`.
2. **DNS**: browser cache → OS cache → resolver → root → `.com` servers → `shop.com`'s name servers → IP.
3. **TCP handshake** with the IP on port 443 (SYN, SYN-ACK, ACK).
4. **TLS handshake**: agree on encryption, server sends certificate, client verifies it.
5. **HTTP request** sent: `GET /cart` with headers and cookies.
6. On the server side: load balancer → reverse proxy → app server (e.g. Uvicorn) → your Python handler → database/cache → response.
7. **Response**: status, headers, body (HTML/JSON). Connection kept alive for more requests.
8. Browser renders, fetches CSS/JS/images (often from a CDN).

---

## Common mistakes

- Assuming one `recv` = one message. Always frame.
- Using `send` instead of `sendall` (send may write only part).
- No timeouts anywhere.
- Decoding partial chunks as UTF-8.
- Unlimited buffer growth from untrusted clients.
- Disabling TLS verification "temporarily".
- A new HTTP client/session for every request.
- Forgetting to close sockets → file descriptor leaks.

---

## Practice

1. Build a TCP chat server with asyncio streams: every line a client sends is broadcast to all other clients, prefixed with their nickname.
2. Implement length-prefixed JSON messages over asyncio streams (`readexactly`), with a 1 MB size limit.
3. Write a port scanner that checks ports 1–1024 on localhost concurrently with asyncio and a semaphore of 100.
4. Add `KEYS pattern` (using `fnmatch`) and a background expiry task to the key-value server.
5. Write a tiny HTTP/1.1 server with asyncio streams that serves `GET /hello` → `200 Hello` and everything else → `404`. Test it with `curl`.

<details>
<summary>Solution (1)</summary>

```python
import asyncio

clients: dict[asyncio.StreamWriter, str] = {}

async def broadcast(message: str, sender: asyncio.StreamWriter | None = None) -> None:
    for w in list(clients):
        if w is sender:
            continue
        try:
            w.write(message.encode())
            await w.drain()
        except ConnectionError:
            clients.pop(w, None)

async def handle(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
    writer.write(b"nickname: ")
    await writer.drain()
    name = (await reader.readline()).decode().strip() or "anon"
    clients[writer] = name
    await broadcast(f"* {name} joined\n", writer)
    try:
        while line := await reader.readline():
            await broadcast(f"[{name}] {line.decode(errors='replace')}", writer)
    finally:
        clients.pop(writer, None)
        await broadcast(f"* {name} left\n")
        writer.close()

async def main() -> None:
    server = await asyncio.start_server(handle, "127.0.0.1", 9100)
    async with server:
        await server.serve_forever()

asyncio.run(main())
```

Connect with several `nc localhost 9100` terminals.
</details>

---

## Interview check
- TCP vs UDP? When would you choose UDP?
- Why can't you assume one `recv()` returns one message? How do you frame messages?
- How can one thread serve 10,000 connections? What are epoll/kqueue?
- What does `writer.drain()` do?
- What does TLS give you? What is mTLS?
- Why reuse HTTP clients? Why are timeouts mandatory?
- What happens when you type a URL into a browser?
- What does "connection reset by peer" mean?

<details>
<summary>Answers</summary>

**TCP vs UDP? When would you choose UDP?**
TCP: connection-oriented, reliable, ordered byte stream with flow and congestion control — HTTP, databases, most APIs. UDP: connectionless datagrams, no delivery or order guarantees, lower latency and overhead — DNS, video/voice, games, metrics (StatsD), QUIC/HTTP3 (which adds reliability on top).

**Why can't you assume one `recv()` returns one message? How do you frame messages?**
TCP is a byte stream with no message boundaries: one `send` may arrive in several `recv` calls, and several sends may arrive in one. Frame messages with a length prefix (e.g. 4-byte big-endian length + payload), a delimiter (newline), or a self-delimiting format, and loop until the full frame has arrived.

**How can one thread serve 10,000 connections? What are epoll/kqueue?**
With I/O multiplexing: register all sockets with the OS readiness API — `epoll` (Linux), `kqueue` (macOS/BSD) — and only touch the sockets that are ready. This is what `selectors` and the asyncio event loop do, instead of using one blocked thread per connection.

**What does `writer.drain()` do?**
It waits until the transport's write buffer drops below the high-water mark. Calling it after `write()` applies backpressure, so a fast producer can't fill memory when the peer reads slowly.

**What does TLS give you? What is mTLS?**
Confidentiality (encryption), integrity (tampering is detected), and server authentication (the certificate proves who you're talking to). With mTLS, the client also presents a certificate, so both sides are authenticated — common for service-to-service traffic.

**Why reuse HTTP clients? Why are timeouts mandatory?**
Reusing a client (`httpx.Client`) keeps a pool of open connections, avoiding a TCP + TLS handshake per request. Without timeouts, a stuck server can hang your request — and its worker — forever, and those hung requests pile up into an outage.

**What happens when you type a URL into a browser?**
DNS resolves the name to an IP. The browser opens a TCP connection and does a TLS handshake (certificate check, key exchange), then sends an HTTP request. Load balancers or CDNs route it to a server, which runs the app (maybe calling DBs and caches) and returns a response. The browser parses the HTML and fetches CSS, JS and images, often over the same connection with HTTP/2.

**What does "connection reset by peer" mean?**
The other side sent a TCP RST: it closed the connection abruptly — it crashed, timed out an idle connection, a proxy or load balancer dropped it, or you wrote to a socket the peer had already closed. Retry idempotent requests on a fresh connection.

</details>
