# Chapter 09 ⭐ — Networking and Sockets

## What you'll learn
- How computers talk: IP addresses, ports, TCP, UDP, DNS, TLS, explained simply
- **Sockets**: writing your own TCP server and client
- **Timeouts and deadlines** (the #1 cause of production outages)
- **Framing**: designing a message protocol on top of TCP
- A production-style TCP server: connection limits, slow clients, graceful shutdown
- Auto-reconnect with backoff, heartbeats
- UDP, broadcast, multicast, DNS lookups
- TLS and mutual TLS (encryption and identity)
- Calling HTTP APIs correctly: timeouts, keep-alive, retries, uploads, downloads

---

## 1. Networking in plain words

| Concept | Analogy | Details |
|---|---|---|
| **IP address** | a building's street address | `192.168.1.10` (IPv4) or `2001:db8::1` (IPv6). Identifies a machine. |
| **Port** | an apartment number in the building | 0–65535. Identifies a program on the machine. Web = 443 (HTTPS), 80 (HTTP), Postgres = 5432. |
| **DNS** | a phone book | Turns `api.example.com` into an IP address. |
| **TCP** | a phone call | Connect first, then talk. Data arrives **complete and in order**, or you get an error. |
| **UDP** | sending postcards | No connection. Each message is independent, and may be lost, duplicated or arrive out of order. Very fast. |
| **Socket** | the phone handset | One end of a connection. Your program reads and writes bytes through it. |
| **TLS** | a sealed, signed envelope | Encrypts the connection and proves the server's identity. HTTPS = HTTP over TLS. |
| **HTTP** | the language spoken on the call | Request/response rules on top of TCP. |

### TCP in a bit more depth (interview favorite)
- **3-way handshake** to connect: client sends SYN, server replies SYN-ACK, client sends ACK.
- TCP is a **byte stream**: it does **not** keep message boundaries. If you send "hello" then "world", the
  receiver might read "hellowor" then "ld". You must design your own message boundaries (section 5).
- **TIME_WAIT**: after closing, the closing side keeps the connection's identity reserved for a short time.
  Opening and closing thousands of connections per second can exhaust ports, which is why we **reuse connections**.

### Which to use?
- TCP: almost everything (APIs, databases, chat, file transfer).
- UDP: when speed matters more than reliability (heartbeats, metrics, video calls, games, DNS).

---

## 2. Your first TCP server and client

Go's `net` package gives you sockets:
- `net.Listen("tcp", ":9000")` opens a **listener** on port 9000.
- `listener.Accept()` waits for a client and returns a **connection** (`net.Conn`).
- A `net.Conn` is an `io.Reader` and an `io.Writer`, so everything from Chapter 07 works on it.

```go
package main

import (
	"bufio"
	"fmt"
	"log"
	"net"
	"strings"
)

func main() {
	ln, err := net.Listen("tcp", "127.0.0.1:9000")
	if err != nil {
		log.Fatal(err)
	}
	defer ln.Close()
	fmt.Println("listening on", ln.Addr())

	for {
		conn, err := ln.Accept() // wait for the next client
		if err != nil {
			log.Println("accept error:", err)
			continue
		}
		go handle(conn) // one goroutine per client: the server stays free to accept more
	}
}

func handle(conn net.Conn) {
	defer conn.Close()
	fmt.Println("client connected:", conn.RemoteAddr())

	scanner := bufio.NewScanner(conn) // read line by line
	for scanner.Scan() {
		line := scanner.Text()
		fmt.Fprintf(conn, "you said: %s\n", strings.ToUpper(line)) // write back
	}
	fmt.Println("client left:", conn.RemoteAddr())
}
```

Run it, then in another terminal connect with `nc` (netcat) and type:

```bash
nc 127.0.0.1 9000
hello
you said: HELLO
```

A Go client:

```go
conn, err := net.Dial("tcp", "127.0.0.1:9000")
if err != nil {
	log.Fatal(err)
}
defer conn.Close()
fmt.Fprintln(conn, "ping")
reply, _ := bufio.NewReader(conn).ReadString('\n')
fmt.Print(reply) // you said: PING
```

### Why "one goroutine per connection" scales ⭐

In many languages, one thread per connection is too expensive for 10,000+ clients, so they use complicated
callback-based "non-blocking I/O". Go gives you simple, blocking-style code **and** high performance:

1. When a goroutine calls `conn.Read` and no data has arrived, Go **parks** that goroutine (it uses no CPU).
2. Go's **netpoller** asks the operating system (epoll on Linux, kqueue on macOS) to report when data arrives on any of the sockets.
3. When data arrives, the goroutine is woken up and `Read` returns.

So 50,000 idle connections are 50,000 sleeping goroutines (a few KB each), not 50,000 OS threads.

---

## 3. Timeouts and deadlines ⭐

> A missing timeout can freeze your entire service. If a server you call never answers, your goroutine waits
> forever, then thousands of requests pile up, memory runs out, and the service crashes.

By default, `conn.Read` waits **forever**. Go uses **deadlines**: absolute points in time after which reads/writes fail.

```go
conn.SetReadDeadline(time.Now().Add(30 * time.Second))  // the next reads fail after 30s
conn.SetWriteDeadline(time.Now().Add(5 * time.Second))
conn.SetDeadline(time.Time{})                          // zero time = remove the deadline
```

A deadline is a moment in time, not a duration, so for an **idle timeout** you set it again **before each read**:

```go
for {
	conn.SetReadDeadline(time.Now().Add(60 * time.Second)) // client must send something every 60s
	if !scanner.Scan() {
		break // EOF, error, or timeout
	}
	// handle line...
}
```

Checking whether an error was a timeout:

```go
if errors.Is(err, os.ErrDeadlineExceeded) {
	fmt.Println("client was idle too long")
}
```

Connecting with a timeout:

```go
dialer := net.Dialer{Timeout: 3 * time.Second}
ctx, cancel := context.WithTimeout(context.Background(), 5*time.Second)
defer cancel()
conn, err := dialer.DialContext(ctx, "tcp", "payments.internal:7000")
```

Trick: setting a deadline in the past (`conn.SetDeadline(time.Now())`) instantly wakes up a goroutine blocked in
`Read`. Servers use this during shutdown.

---

## 4. Checking if a server or port is reachable

```go
func reachable(addr string) bool {
	conn, err := net.DialTimeout("tcp", addr, 2*time.Second)
	if err != nil {
		return false
	}
	conn.Close()
	return true
}

// reachable("google.com:443") → true
```

Is a local port free?

```go
ln, err := net.Listen("tcp", ":8080")
if err != nil {
	fmt.Println("port 8080 is in use")
} else {
	ln.Close()
}
```

Tip for tests: listen on `":0"` and the OS picks a free port; read it from `ln.Addr()`.

---

## 5. Framing: designing messages on top of TCP ⭐

Remember: TCP is a stream of bytes with no message boundaries. You need a rule for where one message ends.

| Method | How | Good for |
|---|---|---|
| **Delimiter** | end each message with `\n` | simple text protocols (Redis, SMTP) |
| **Length prefix** | send the length first (e.g. 4 bytes), then that many bytes | binary data, high performance |
| **Fixed size** | every message is exactly N bytes | very simple devices |

### Length-prefixed messages (the professional choice)

Each message = **4 bytes holding the length** + **the payload**.

```
| 00 00 00 0B | B U Y   A A P L   1 0 |
  length = 11   11 bytes of payload
```

```go
package main

import (
	"bufio"
	"encoding/binary"
	"errors"
	"fmt"
	"io"
	"net"
)

const maxMessage = 1 << 20 // 1 MB: refuse bigger messages (protects against malicious lengths)

func writeMessage(w io.Writer, payload []byte) error {
	if len(payload) > maxMessage {
		return errors.New("message too large")
	}
	header := make([]byte, 4)
	binary.BigEndian.PutUint32(header, uint32(len(payload))) // number → 4 bytes
	if _, err := w.Write(header); err != nil {
		return err
	}
	_, err := w.Write(payload)
	return err
}

func readMessage(r io.Reader) ([]byte, error) {
	header := make([]byte, 4)
	if _, err := io.ReadFull(r, header); err != nil { // ReadFull waits for exactly 4 bytes
		return nil, err
	}
	size := binary.BigEndian.Uint32(header)
	if size > maxMessage {
		return nil, errors.New("message too large")
	}
	payload := make([]byte, size)
	if _, err := io.ReadFull(r, payload); err != nil { // and exactly `size` bytes
		return nil, err
	}
	return payload, nil
}

func main() {
	client, server := net.Pipe() // an in-memory connection pair, handy for testing

	go func() {
		defer client.Close()
		w := bufio.NewWriter(client)
		writeMessage(w, []byte("BUY AAPL 10"))
		writeMessage(w, []byte("SELL TSLA 5"))
		w.Flush() // send buffered bytes
	}()

	r := bufio.NewReader(server)
	for {
		msg, err := readMessage(r)
		if err == io.EOF {
			break
		}
		if err != nil {
			fmt.Println("error:", err)
			break
		}
		fmt.Printf("received: %s\n", msg)
	}
}
```

Output:

```
received: BUY AAPL 10
received: SELL TSLA 5
```

Key lessons:
- Use `io.ReadFull`, never a single `Read`, when you need an exact number of bytes.
- Always enforce a **maximum size**. Otherwise an attacker sends length = 4 GB and your server tries to allocate it.
- `bufio.Writer` combines the header and payload into one network write; remember `Flush`.

### Making the protocol robust

Real protocols add a **version** (so you can evolve it), a **message type**, and a **checksum** (CRC32) to detect corruption:

```
| version (1) | type (1) | length (4) | payload (N) | crc32 (4) |
```

```go
func writeFrame(w io.Writer, msgType byte, payload []byte) error {
	buf := make([]byte, 6+len(payload)+4)
	buf[0] = 1 // protocol version
	buf[1] = msgType
	binary.BigEndian.PutUint32(buf[2:6], uint32(len(payload)))
	copy(buf[6:], payload)
	checksum := crc32.ChecksumIEEE(buf[:6+len(payload)])
	binary.BigEndian.PutUint32(buf[6+len(payload):], checksum)
	_, err := w.Write(buf)
	return err
}
```

The reader recomputes the CRC and rejects mismatches.

### File transfer over TCP

1. Send a header message (JSON): `{"name":"backup.tar","size":1048576,"sha256":"..."}`.
2. Stream the file: `io.CopyN(conn, file, size)`.
3. The receiver does `io.CopyN(outFile, conn, size)` while hashing, then compares the SHA-256.

---

## 6. A production-style TCP server ⭐

Real servers must handle problems the simple version ignores:

| Problem | Solution |
|---|---|
| 1,000,000 clients connect and exhaust memory | **cap** concurrent connections |
| A client connects and never sends anything | **idle timeout** (read deadline) |
| A client stops reading and our writes block | **write deadline** + bounded outgoing queue |
| Two goroutines write to one connection and mix up messages | one **writer goroutine** per connection |
| Deploying a new version kills active clients | **graceful shutdown**: stop accepting, let current work finish |

```go
package main

import (
	"bufio"
	"context"
	"fmt"
	"log"
	"net"
	"os"
	"os/signal"
	"sync"
	"syscall"
	"time"
)

const (
	maxConns    = 1000
	idleTimeout = 60 * time.Second
)

func main() {
	// ctx is cancelled when you press Ctrl+C or the platform sends SIGTERM (e.g. during deploys)
	ctx, stop := signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM)
	defer stop()

	ln, err := net.Listen("tcp", "127.0.0.1:9000")
	if err != nil {
		log.Fatal(err)
	}
	log.Println("listening on", ln.Addr())

	go func() {
		<-ctx.Done()
		ln.Close() // makes Accept return an error → the loop below ends
	}()

	var wg sync.WaitGroup
	slots := make(chan struct{}, maxConns) // semaphore: limits concurrent connections

	for {
		conn, err := ln.Accept()
		if err != nil {
			if ctx.Err() != nil {
				break // shutting down
			}
			log.Println("accept:", err)
			time.Sleep(50 * time.Millisecond) // avoid a hot loop on persistent errors
			continue
		}

		select {
		case slots <- struct{}{}: // got a slot
		default: // full: reject immediately instead of overloading
			fmt.Fprintln(conn, "ERR server busy, try later")
			conn.Close()
			continue
		}

		wg.Add(1)
		go func() {
			defer func() { <-slots; wg.Done() }()
			handleClient(ctx, conn)
		}()
	}

	log.Println("shutting down, waiting for clients to finish...")
	done := make(chan struct{})
	go func() { wg.Wait(); close(done) }()
	select {
	case <-done:
		log.Println("all clients finished")
	case <-time.After(10 * time.Second):
		log.Println("timeout: exiting with clients still connected")
	}
}

func handleClient(ctx context.Context, conn net.Conn) {
	defer conn.Close()

	// Wake up a blocked Read when the server shuts down
	stopWatch := context.AfterFunc(ctx, func() { conn.SetReadDeadline(time.Now()) })
	defer stopWatch()

	outgoing := make(chan string, 32) // bounded queue of replies
	writerDone := make(chan struct{})

	// The ONLY goroutine that writes to this connection
	go func() {
		defer close(writerDone)
		w := bufio.NewWriter(conn)
		for msg := range outgoing {
			conn.SetWriteDeadline(time.Now().Add(5 * time.Second)) // slow client protection
			if _, err := w.WriteString(msg); err != nil {
				return
			}
			if len(outgoing) == 0 { // flush when nothing else is waiting
				if err := w.Flush(); err != nil {
					return
				}
			}
		}
	}()

	scanner := bufio.NewScanner(conn)
	scanner.Buffer(make([]byte, 0, 4096), 64*1024) // max line length 64 KB
	for {
		conn.SetReadDeadline(time.Now().Add(idleTimeout))
		if !scanner.Scan() {
			break
		}
		reply := "ACK " + scanner.Text() + "\n"
		if scanner.Text() == "PING" {
			reply = "PONG\n"
		}
		select {
		case outgoing <- reply:
		default: // client isn't reading its replies: disconnect it
			log.Println("slow client disconnected:", conn.RemoteAddr())
			close(outgoing)
			<-writerDone
			return
		}
	}
	close(outgoing)
	<-writerDone
}
```

Read it slowly. Every part maps to a row in the problem table above.

---

## 7. A client that reconnects automatically

Networks fail. A good client reconnects, waiting a bit longer after each failure (**exponential backoff**) plus a
random extra delay (**jitter**), so that 10,000 clients don't all reconnect at the same instant after an outage.

```go
func runClient(ctx context.Context, addr string) {
	backoff := 500 * time.Millisecond
	for ctx.Err() == nil {
		err := session(ctx, addr) // returns when the connection breaks
		if ctx.Err() != nil {
			return
		}
		jitter := time.Duration(rand.Int64N(int64(backoff / 2)))
		log.Printf("disconnected (%v), retrying in %v", err, backoff+jitter)
		select {
		case <-time.After(backoff + jitter):
		case <-ctx.Done():
			return
		}
		backoff = min(backoff*2, 30*time.Second) // 0.5s, 1s, 2s, 4s ... max 30s
	}
}

func session(ctx context.Context, addr string) error {
	d := net.Dialer{Timeout: 5 * time.Second}
	conn, err := d.DialContext(ctx, "tcp", addr)
	if err != nil {
		return err
	}
	defer conn.Close()

	// Heartbeat: send PING every 10s so both sides notice dead connections
	go func() {
		t := time.NewTicker(10 * time.Second)
		defer t.Stop()
		for range t.C {
			conn.SetWriteDeadline(time.Now().Add(3 * time.Second))
			if _, err := fmt.Fprintln(conn, "PING"); err != nil {
				conn.Close() // makes the reader below fail → reconnect
				return
			}
		}
	}()

	sc := bufio.NewScanner(conn)
	for {
		conn.SetReadDeadline(time.Now().Add(30 * time.Second)) // expect traffic at least every 30s
		if !sc.Scan() {
			if sc.Err() != nil {
				return sc.Err()
			}
			return io.EOF
		}
		log.Println("server:", sc.Text())
	}
}
```

**Why heartbeats?** If a network cable is unplugged, TCP may not notice for a very long time. Regular small messages
plus read deadlines detect dead connections within seconds.

---

## 8. UDP: fast, connectionless messages

```go
// Server: receive heartbeats from many services
pc, err := net.ListenPacket("udp", ":9999")
if err != nil {
	log.Fatal(err)
}
defer pc.Close()
buf := make([]byte, 1500) // keep UDP messages small (under ~1400 bytes)
for {
	n, from, err := pc.ReadFrom(buf) // each read = exactly one message
	if err != nil {
		continue
	}
	log.Printf("heartbeat from %s: %s", from, buf[:n])
}
```

```go
// Client: send a heartbeat every 5 seconds
conn, _ := net.Dial("udp", "127.0.0.1:9999")
for {
	conn.Write([]byte(`{"service":"orders","status":"up"}`))
	time.Sleep(5 * time.Second)
}
```

Unlike TCP, UDP **keeps message boundaries**: one `Write` = one message = one `ReadFrom`.
A monitor marks a service as dead if no heartbeat arrives for 3 intervals.

**Broadcast** (send to every machine on the local network): write to `255.255.255.255:port`.

**Multicast** (send to a group of subscribers, e.g. live stock prices):

```go
group := &net.UDPAddr{IP: net.ParseIP("239.0.0.1"), Port: 5000}

// subscriber
sub, _ := net.ListenMulticastUDP("udp4", nil, group)
n, _, _ := sub.ReadFromUDP(buf)

// publisher
pub, _ := net.DialUDP("udp4", nil, group)
pub.Write([]byte("AAPL 191.20"))
```

Multicast usually only works inside one local network; in the cloud you'd use a message broker (Chapter 13).

---

## 9. DNS: names to addresses

```go
ctx, cancel := context.WithTimeout(context.Background(), 2*time.Second)
defer cancel()
r := net.DefaultResolver

ips, _ := r.LookupIPAddr(ctx, "example.com") // A and AAAA records (IPv4/IPv6)
mx, _ := r.LookupMX(ctx, "gmail.com")        // mail servers
txt, _ := r.LookupTXT(ctx, "example.com")    // text records (domain verification, SPF)
names, _ := r.LookupAddr(ctx, "8.8.8.8")     // reverse lookup: IP → name
fmt.Println(ips, mx, txt, names)

host, _ := os.Hostname() // this machine's name
```

Gotcha: a long-lived connection keeps using the IP it connected to. If a service's IP changes (failover),
old connections keep going to the old address. Connection pools should recycle connections periodically.

---

## 10. TLS: encryption and identity ⭐

Without TLS, anyone on the network path (public Wi-Fi, a compromised router) can read and modify your traffic.
TLS provides:
1. **Encryption**: nobody else can read the data.
2. **Authentication**: a **certificate** proves the server really is `api.bank.com`.
3. **Integrity**: tampering is detected.

A **certificate** is like an ID card for a server, signed by a trusted **Certificate Authority (CA)**.
Your system ships with a list of trusted CAs.

### TLS server

```go
cert, err := tls.LoadX509KeyPair("server.crt", "server.key")
if err != nil {
	log.Fatal(err)
}
config := &tls.Config{
	Certificates: []tls.Certificate{cert},
	MinVersion:   tls.VersionTLS12, // older versions are insecure
}
ln, err := tls.Listen("tcp", ":8443", config)
// use ln exactly like a normal listener; the connections are encrypted
```

### TLS client

```go
conn, err := tls.Dial("tcp", "example.com:443", &tls.Config{MinVersion: tls.VersionTLS12})
// the certificate is verified automatically against the system's trusted CAs
```

Trusting your company's private CA:

```go
caPEM, _ := os.ReadFile("company-ca.crt")
pool := x509.NewCertPool()
pool.AppendCertsFromPEM(caPEM)
config := &tls.Config{RootCAs: pool, ServerName: "api.internal"}
```

⚠️ **Never use `InsecureSkipVerify: true` in real code.** It turns off certificate checking, so anyone can
impersonate the server.

### Mutual TLS (mTLS): both sides prove who they are

Normal TLS: the client checks the server. **mTLS**: the server *also* checks the client's certificate.
Banks and service-to-service traffic inside companies use this.

```go
// Server: require client certificates signed by our CA
serverConfig := &tls.Config{
	Certificates: []tls.Certificate{serverCert},
	ClientCAs:    clientCAPool,
	ClientAuth:   tls.RequireAndVerifyClientCert,
	MinVersion:   tls.VersionTLS13,
}

// Client: present our certificate
clientConfig := &tls.Config{
	Certificates: []tls.Certificate{clientCert},
	RootCAs:      serverCAPool,
	MinVersion:   tls.VersionTLS13,
}
```

### Debugging TLS problems

```bash
openssl s_client -connect api.example.com:443 -servername api.example.com
curl -v https://api.example.com
```

Usual causes: expired certificate, hostname mismatch, a missing intermediate certificate, or a client that doesn't
trust the CA.

---

## 11. Calling HTTP APIs correctly ⭐

Most backend networking is calling other services' HTTP APIs. Go's `net/http` client is excellent,
but **its defaults are dangerous**.

### Always set timeouts

```go
// ❌ http.Get uses a client with NO timeout. A hung server = a goroutine stuck forever.
resp, err := http.Get(url)

// ✅ Create ONE shared client with timeouts and reuse it everywhere (it's safe for concurrent use)
var client = &http.Client{
	Timeout: 10 * time.Second, // the whole request, including reading the body
	Transport: &http.Transport{
		DialContext:           (&net.Dialer{Timeout: 3 * time.Second}).DialContext, // TCP connect
		TLSHandshakeTimeout:   3 * time.Second,
		ResponseHeaderTimeout: 5 * time.Second,
		MaxIdleConns:          100,
		MaxIdleConnsPerHost:   20, // the default is only 2 → poor connection reuse under load
		IdleConnTimeout:       90 * time.Second,
	},
}
```

### A complete GET request

```go
func getUser(ctx context.Context, id int) (*User, error) {
	req, err := http.NewRequestWithContext(ctx, http.MethodGet,
		fmt.Sprintf("https://api.example.com/users/%d", id), nil)
	if err != nil {
		return nil, err
	}
	req.Header.Set("Accept", "application/json")

	resp, err := client.Do(req)
	if err != nil {
		return nil, fmt.Errorf("call users api: %w", err) // network error, timeout...
	}
	defer resp.Body.Close() // ALWAYS close the body

	if resp.StatusCode != http.StatusOK { // a 404 or 500 is NOT returned as err!
		body, _ := io.ReadAll(io.LimitReader(resp.Body, 1024))
		return nil, fmt.Errorf("users api returned %d: %s", resp.StatusCode, body)
	}

	var u User
	if err := json.NewDecoder(resp.Body).Decode(&u); err != nil { // stream-decode the JSON
		return nil, fmt.Errorf("decode user: %w", err)
	}
	return &u, nil
}
```

### Keep-alive: reusing connections

Opening a new TCP + TLS connection costs several network round trips. HTTP **keep-alive** reuses connections
across requests. In Go it's automatic, **as long as you read the body to the end and close it**.
If you stop reading early, drain it: `io.Copy(io.Discard, resp.Body)`.

### Sending JSON (POST)

```go
body, _ := json.Marshal(map[string]any{"symbol": "AAPL", "qty": 10})
req, _ := http.NewRequestWithContext(ctx, http.MethodPost, "https://api.example.com/orders", bytes.NewReader(body))
req.Header.Set("Content-Type", "application/json")
req.Header.Set("Authorization", "Bearer "+token)     // auth header (never put secrets in the URL)
req.Header.Set("Idempotency-Key", "order-7f3a9")    // lets the server safely ignore duplicate retries
resp, err := client.Do(req)
```

### Retries: carefully

Retry only when it is **safe** and **likely to help**:
- ✅ Network errors, timeouts, HTTP 502/503/504, 429 (too many requests: wait for `Retry-After`).
- ❌ HTTP 400 (your request is wrong; retrying won't fix it).
- ⚠️ POST requests can create duplicates; only retry them with an idempotency key.

Wait longer between attempts (exponential backoff + jitter), and cap the number of attempts. Retrying too eagerly
turns a small outage into a huge one (a "retry storm"). Chapter 21 adds circuit breakers.

```go
for attempt := range 4 {
	resp, err := client.Do(buildRequest()) // rebuild: a request body can only be read once
	if err == nil && resp.StatusCode < 500 {
		return resp, nil
	}
	if err == nil {
		resp.Body.Close()
	}
	sleep := time.Duration(1<<attempt)*200*time.Millisecond + time.Duration(rand.IntN(100))*time.Millisecond
	time.Sleep(sleep) // 200ms, 400ms, 800ms, 1.6s (+ jitter)
}
```

### Downloading a big file (streaming to disk)

```go
resp, err := client.Do(req)
if err != nil {
	return err
}
defer resp.Body.Close()
out, _ := os.Create("video.mp4")
defer out.Close()
io.Copy(out, resp.Body) // constant memory, regardless of size
```

**Resume an interrupted download** with an HTTP **Range** header:

```go
info, _ := os.Stat("video.mp4")
req.Header.Set("Range", fmt.Sprintf("bytes=%d-", info.Size())) // "send me from byte N onward"
// 206 Partial Content = server supports it → append to the file
```

**Parallel download**: ask for several ranges at once in separate goroutines and write each at its offset with `file.WriteAt`.

### Uploading a big file without loading it into memory

```go
pr, pw := io.Pipe()
form := multipart.NewWriter(pw)
go func() {
	part, _ := form.CreateFormFile("file", "backup.tar")
	f, _ := os.Open("backup.tar")
	defer f.Close()
	io.Copy(part, f) // streams the file into the request as it's being sent
	form.Close()
	pw.Close()
}()
req, _ := http.NewRequestWithContext(ctx, http.MethodPost, uploadURL, pr)
req.Header.Set("Content-Type", form.FormDataContentType())
resp, err := client.Do(req)
```

Wrap `f` in a counting Reader (Chapter 07) to show upload progress.

### Other everyday features

```go
// Build URLs with safely encoded query parameters
u, _ := url.Parse("https://api.weather.com/forecast")
q := u.Query()
q.Set("city", "São Paulo")
u.RawQuery = q.Encode() // city=S%C3%A3o+Paulo

// Basic authentication
req.SetBasicAuth("user", "pass")

// Cookies kept across requests
jar, _ := cookiejar.New(nil)
client.Jar = jar

// Don't follow redirects automatically
client.CheckRedirect = func(req *http.Request, via []*http.Request) error { return http.ErrUseLastResponse }

// Caching with ETag: "only send it if it changed"
req.Header.Set("If-None-Match", savedETag) // server replies 304 Not Modified if unchanged
```

### Limit how fast you call an API

```go
limiter := rate.NewLimiter(20, 5) // 20 requests per second (golang.org/x/time/rate)
for _, id := range ids {
	limiter.Wait(ctx)
	go fetch(ctx, id)
}
```

---

## 12. A TCP proxy in 15 lines

A proxy forwards bytes between a client and a backend. `io.Copy` does the work. On Linux it even uses a kernel
feature (`splice`) so the data never passes through your program's memory:

```go
func proxy(client net.Conn, backendAddr string) {
	defer client.Close()
	backend, err := net.DialTimeout("tcp", backendAddr, 3*time.Second)
	if err != nil {
		return
	}
	defer backend.Close()

	done := make(chan struct{}, 2)
	go func() { io.Copy(backend, client); done <- struct{}{} }() // client → backend
	go func() { io.Copy(client, backend); done <- struct{}{} }() // backend → client
	<-done                                                         // when either side finishes, close both
}
```

---

## Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| No read deadline on connections | dead clients hold resources forever | `SetReadDeadline` before each read |
| Using `http.Get` / a client without a timeout | hung requests pile up | shared `http.Client` with timeouts |
| Assuming one `Read` = one message | corrupted, merged messages | framing + `io.ReadFull` |
| No max message size | memory exhaustion attack | check the length before allocating |
| Not closing `resp.Body` | leaked connections | `defer resp.Body.Close()` |
| Treating a 500 as success | silent failures | check `resp.StatusCode` |
| Retrying instantly in a loop | retry storm | backoff + jitter + cap |
| `InsecureSkipVerify: true` | man-in-the-middle attacks | proper CA configuration |
| Several goroutines writing to one connection | interleaved messages | one writer goroutine per connection |

---

## Practice

1. Build a TCP "time server": each client receives the current time and the connection closes.
2. Build a TCP chat server: every line a client sends is broadcast to all other clients (hint: a map of connections
   protected by a mutex, or a central goroutine with channels).
3. Implement the length-prefixed protocol over a real TCP connection (server + client), with a 1 MB limit.
4. Write a URL monitor: check 10 URLs every 30 seconds, concurrently, each with a 3-second timeout, and print status and latency.
5. Write a client that reconnects with exponential backoff; test it by stopping and restarting the server.
6. Send UDP heartbeats from three "services" and write a monitor that prints when one goes silent for 15 seconds.

<details>
<summary>Solution (1)</summary>

```go
package main

import (
	"fmt"
	"log"
	"net"
	"time"
)

func main() {
	ln, err := net.Listen("tcp", ":9001")
	if err != nil {
		log.Fatal(err)
	}
	for {
		conn, err := ln.Accept()
		if err != nil {
			continue
		}
		go func() {
			defer conn.Close()
			conn.SetWriteDeadline(time.Now().Add(2 * time.Second))
			fmt.Fprintln(conn, time.Now().Format(time.RFC3339))
		}()
	}
}
```
Test with `nc localhost 9001`.
</details>

---

## Interview check
- TCP vs UDP: differences and when to use each?
- What does "TCP is a byte stream" mean for your protocol design?
- How does Go handle 100,000 connections with simple blocking code?
- What happens if you don't set timeouts? Which timeouts exist on an HTTP client?
- What's the difference between TLS and mTLS?
- How do you make HTTP keep-alive work in Go?
- When is it safe to retry a request? What are backoff and jitter?
- How would you design a robust binary protocol?
