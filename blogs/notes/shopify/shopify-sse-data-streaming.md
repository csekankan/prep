# Using Server Sent Events to Simplify Real-time Streaming at Scale — Explained

> **Source:** [Using Server Sent Events to Simplify Real-time Streaming at Scale](https://shopify.engineering/server-sent-events-data-streaming) · Shopify · Nov 30, 2022
> **Concept:** 10-api-design-and-gateways
> **Related sources used:** none
> **Access notes:** The explainer is based on the locally cached source text at `sources/cache/shopify-sse-data-streaming.md` (first line includes the URL). The original post references screenshots/diagrams and multiple code snippets, but those assets were not captured in the cached text; diagrams below are recreated from the written description, and any code shown here is explicitly marked as either 📄 quoted text (when present) or 🧠/💭 pseudocode.
> **Reading time:** ~55 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: Shopify ships a real-time data visualization product each year for Black Friday Cyber Monday (BFCM) called the **BFCM Live Map**. It is a web UI that shows “what’s happening now” (sales, orders, carbon offset, shipping distance, unique shoppers, latest shipping orders, trending products) across millions of merchants.

📄 From the source: The hard part is not “drawing the map.” The hard part is **getting fresh data to the browser quickly and reliably** during Shopify’s biggest traffic weekend, with **thousands of concurrent viewers**.

📄 From the source: Shopify’s 2021 Live Map system had **100% uptime**, but it had bottlenecks and too much end-to-end latency in some views. Their pipeline ingested **323 billion rows of data** during BFCM 2021.

📄 From the source: A crucial choice in any real-time system is the **server-to-client communication model**. The post outlines three:

- 📄 **Push**: the client opens a connection that stays open; the server pushes messages to connected clients. The server tracks connected clients in a registry, and scalability depends on that registry.
- 📄 **Polling**: the client repeatedly requests updates; it gets an immediate response, even if there’s no new data. Simple to build but can waste resources and doesn’t scale well.
- 📄 **Long polling**: the client requests updates but the server holds the request open until there is data; once data is sent, the connection closes and the client repeats.

📄 From the source: For BFCM Live Map, Shopify’s 2021 architecture used **WebSocket** to deliver data to a “presentation layer,” which then deposited data into a **mailbox system** that the browser periodically **polled**. This meant the browser saw data with a minimum of **10 seconds** delay, and in practice the pipeline could be slower. For “trending products,” changes could take **minutes** to show up.

📄 From the source: The backend feeding Live Map data was also complex. Shopify had:

- A multi-region, multi-job **Apache Flink** data pipeline that processed raw sales data from **Kafka topics**, and processed periodically updated product classification enrichment data stored in **Google Cloud Storage (GCS)** as compressed **Apache Parquet** files.
- A Golang app called **Cricket** that consumed the pipeline outputs, using **Redis** and **MySQL**.

📄 From the source: Shopify’s goal for 2022 was simplification to reduce latency. They wanted to **deprecate Cricket** and “replace it with a Flink-based data pipeline.” They also mention their internal streaming platform built on top of Flink called **Trickle**, which they planned to leverage.

📄 From the source: With the pipeline direction decided, they reconsidered WebSockets. WebSockets are bidirectional; great for chat apps, but Live Map only needs server → client. Shopify wanted a simpler fit and identified **Server-Sent Events (SSE)** as a better match.

📄 From the source: They list three practical SSE advantages for their case:

- A secure **uni-directional push** (server → browser; read-only stream from the client’s perspective).
- Uses familiar **HTTP requests** (no “special esoteric protocol”).
- Automatic reconnection (the browser retries on disconnect after a server-specified delay).

📄 From the source: The biggest architectural win was removing the “presentation layer mailbox” pattern used for client polling. With SSE, Shopify could **push updates as soon as they were available**, removing the polling delay and eliminating staging.

📄 From the source: For 2022, Shopify implemented an **SSE server in Golang** that **subscribes to Kafka topics** and pushes data to all registered client SSE connections as soon as it’s available. They ran this server as a horizontally scalable cluster behind Shopify’s **NGINX load balancers** (and state they can elastically add/remove pods).

📄 From the source: On the client, subscribing to SSE is simple with the browser’s `EventSource` interface. Shopify’s UI needed to subscribe to an **authenticated** SSE endpoint. They used **pre-generated JWT tokens** and used an open-source **EventSourcePolyfill** to pass an `Authorization` header (since native `EventSource` doesn’t let you set arbitrary headers).

📄 From the source: Under load, one challenge is that SSE requires the server to maintain **many concurrent long-lived connections**, and it’s not practical to open tens of thousands of real browser connections in a test. Shopify built a **Java load-test client** that could initiate a configurable number of SSE connections. They packaged it as a runnable JAR to distribute across VMs in different regions, using the open-source **okhttp-eventsource** library.

📄 From the source: Results after BFCM 2022:

- **100% uptime** for the Live Map.
- SSE-delivered data reached clients **within milliseconds** of availability.
- End-to-end, including the Flink processing, data was visualized in the UI within **21 seconds** of the “creation time.”
- This improved over the 2021 design that had a minimum **10 second polling** delay and worse “trending products” latency.

📄 From the source: The concluding advice is straightforward: pick the communication model that fits your use case, and keep the system simple.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Server-Sent Events (SSE) | A server → browser streaming mechanism over a single long-lived HTTP response, formatted as `text/event-stream`, where the server emits lines like `event:` and `data:` and the browser dispatches events. |
| WebSocket | A bidirectional, message-oriented protocol over a TCP connection, often used for real-time apps when both client and server need to send arbitrary messages. |
| Push model | A communication style where the server keeps a connection open and “pushes” messages to the client as soon as they exist, instead of the client repeatedly asking. |
| Polling | A communication style where the client repeatedly sends requests at a fixed interval to check for updates, which creates inherent staleness and extra load. |
| Long polling | A hybrid approach where the client makes a request and the server holds it until data arrives, then the client reconnects to wait again. |
| `EventSource` | The browser API that opens an SSE connection and dispatches events to JavaScript handlers, including automatic reconnect behavior. |
| EventSourcePolyfill | An open-source replacement for native `EventSource` that can add headers (like `Authorization`) for authenticated SSE subscriptions. |
| JWT (JSON Web Token) | A signed token Shopify pre-generated for Live Map viewers so the browser could authenticate when opening the SSE connection. |
| Registry of clients | The server-side in-memory structure that tracks active SSE connections so an incoming update can be fanned out to every connected client. |
| Fan-out | Sending the same update to many clients, usually by iterating active connections and writing the message to each stream. |
| Backpressure | A situation where slow clients can cause buffers to grow and can stall producers; SSE servers must decide how to handle slow consumers (drop, disconnect, or buffer). |
| NGINX load balancer | The HTTP reverse proxy Shopify places in front of the SSE server pods to distribute incoming connections across a cluster. |
| Horizontal scaling | Adding more identical SSE server instances (pods/VMs) to handle more concurrent connections and more total outgoing bandwidth. |
| Pod | A Kubernetes scheduling unit; the post uses “pod” language when describing elastic scale-out/scale-in of the SSE servers. |
| VM | A virtual machine; Shopify used VMs in different regions to run the Java load generator. |
| Apache Kafka | A distributed log used here as the transport for streaming pipeline outputs; the SSE server “subscribes” to topics and turns records into browser events. |
| Kafka topic | A named stream of ordered records in Kafka; the Flink pipeline publishes computed results to topics that the SSE server reads. |
| Apache Flink | A stream processing engine; Shopify’s pipeline processes raw sales data and enrichment data into computed results for Live Map. |
| Trickle | Shopify’s internal streaming platform built on top of Flink (company-internal name, not a public product). |
| Cricket | Shopify’s 2021 Golang application that sat between Flink outputs and the Live Map delivery stack (company-internal name). |
| Mailbox system | A “staging” layer in the 2021 architecture where data was deposited so the web client could fetch it via periodic polling. |
| Google Cloud Storage (GCS) | Object storage used for periodically updated product classification enrichment data (stored as Parquet files) consumed by Flink. |
| Apache Parquet | A columnar file format used for enrichment data stored in GCS; Flink reads it to enrich/compute outputs like trending products. |
| OkHttp | A popular Java HTTP client used as the base for the `okhttp-eventsource` SSE implementation in Shopify’s load testing. |
| okhttp-eventsource | An open-source Java library Shopify used to create many SSE connections for load testing their server. |
| BFCM Live Map | Shopify’s public-facing, real-time visualization product during Black Friday Cyber Monday, which motivated the SSE architecture change. |

## TL;DR (5 bullets max)

- **SSE matched Shopify’s one-way Live Map needs** (server → browser) better than WebSockets, and eliminated the mailbox + polling delay.
- **A Go SSE server subscribed to Kafka** and immediately streamed updates to connected browsers, reducing delivery latency to **milliseconds**.
- **The SSE tier scaled horizontally behind NGINX**, enabling elastic capacity for thousands of concurrent long-lived connections.
- **Auth was handled via pre-generated JWTs** and an **EventSource polyfill** to attach `Authorization` headers.
- **End-to-end UI freshness improved**: from a minimum **10s polling** delay (and minutes for some views) to **~21s** from event creation to visualization (including Flink).

## 1. Prerequisites — concepts you need first

### Server-Sent Events (SSE): what it is and what actually goes over the wire

**What it is:** SSE is an HTTP response that never “finishes” for a long time. The server writes lines of text to the response, and the browser parses them into events.

**Why it matters here:** Shopify used SSE so the browser could stay connected and receive updates instantly, without polling and without needing full-duplex WebSockets.

**How it works (tiny example):** an SSE message is a few newline-delimited fields. A minimal event looks like:

```text
event: sales_per_minute
id: 1732659001
retry: 2000
data: {"minute":"2022-11-26T12:30:00Z","sales":18342.12}

```

The blank line ends one event. The browser emits a JavaScript event named `sales_per_minute`, remembers `id` for reconnect, and waits for the next one.

### Polling vs long polling vs push: the latency math that bit Shopify

**What it is:** These are three ways to get updates. Polling asks repeatedly, long polling “waits” inside each request, and push keeps a connection open and streams.

**Why it matters here:** Shopify’s 2021 system had a polling step with a minimum 10-second interval, which imposed an unavoidable freshness penalty.

**How it works (worked example):** if the browser polls every 10 seconds:

- Worst-case staleness is **10s** (event happens right after a poll).
- Average staleness is **~5s** (uniformly random event time inside a 10s window).

That is *before* any stream processing or buffering. SSE turns that interval penalty into “as fast as the server can write the event.”

### Long-lived connections behind a load balancer

**What it is:** SSE uses one TCP connection per viewer for a long time (minutes/hours). A load balancer assigns that connection to one backend instance for its lifetime.

**Why it matters here:** Shopify needed the SSE tier to be horizontally scalable behind NGINX, without breaking streams, buffering, or timing out idle-but-open connections.

**How it works (worked example):** imagine **12,000** viewers and **6** SSE pods.

- Steady state: ~**2,000** open connections per pod.
- A pod restart drops ~2,000 streams at once.
- The browser auto-reconnects, so you see a reconnect burst.

Mini-checklist for “is this safe?” (🧠 engineering knowledge):

| Question | Why it matters |
|---|---|
| Can NGINX keep ~12,000 idle-open connections? | File descriptors and keepalive limits can cap concurrency. |
| Is proxy buffering off? | Buffering turns streaming into batches (extra latency). |
| Are timeouts long enough? | Short timeouts kill “healthy” idle streams. |

### Kafka subscription → fan-out: “one stream in, many streams out”

**What it is:** Kafka delivers a stream of records per topic. The SSE server consumes those records and fans them out to many browser connections.

**Why it matters here:** Shopify’s SSE server is basically a “topic consumer + broadcaster.” Its correctness and scaling depend on how it consumes topics and how it writes to many sockets.

**How it works (worked example):** Suppose Kafka topic `live_map_sales` emits one record per second. The SSE server reads that record once and writes it to \(N\) open connections:

- Input: 1 message/s from Kafka
- Output: \(N\) writes/s to clients

So the outgoing bandwidth and CPU scale with connected viewers, even if Kafka input rate is constant.

### Latency budgets: separating “delivery latency” from “pipeline latency”

**What it is:** End-to-end freshness is the sum of *processing latency* (Flink pipeline) plus *delivery latency* (SSE to browser) plus *rendering latency* (UI update).

**Why it matters here:** Shopify reported two different numbers: “milliseconds” for SSE delivery and “21 seconds” for end-to-end visualization. Those are not contradictory; they describe different slices.

**How it works (worked example):** Shopify’s reported end-to-end time was **21s** (creation → visualization). If SSE delivery is “milliseconds,” most of those 21 seconds must be upstream processing / aggregation / windowing in the Flink jobs (🧠 common in stream processing).

💭 Assumption / hypothetical: One plausible breakdown that matches the reported numbers:

| Slice | Example time | Notes |
|---|---:|---|
| Flink processing + window close + publish | 20.5s | Dominant term (aggregations often wait for windows). |
| SSE delivery | 0.01s | “Milliseconds of availability.” |
| Browser parse + render | 0.49s | UI and JS work. |
| **Total** | **21.0s** | Matches the blog’s end-to-end number. |

## 2. The problem

📄 From the source: Shopify’s Live Map must show real-time commerce signals during BFCM across millions of merchants. Key non-functional requirements:

- **Scale**: millions of orders, thousands of concurrent viewers.
- **Reliability**: tolerate peak load; Shopify reported **100% uptime** in 2021 and aimed to repeat it.
- **Freshness**: “in seconds,” and ideally as soon as computed.

📄 From the source: The 2021 design “worked” but was complex and had latency bottlenecks:

- The browser only saw updates after a polling cycle (minimum **10s**), because data was staged into a mailbox system and periodically retrieved.
- Some computations, like **trending products**, could take **minutes** to become visible.
- The backend pipeline included several components (Flink jobs, Kafka topics, Cricket, Redis, MySQL, presentation layer, mailbox) which increased operational complexity and lengthened the data path.

📄 From the source: Shopify wanted to simplify in 2022 by:

- Deprecating **Cricket** and leaning into a Flink-based pipeline (leveraging **Trickle**).
- Switching from WebSocket + mailbox + polling to a delivery mechanism that better fit server → client streaming.

## 3. The solution at a glance

📄 From the source: Shopify built a Golang SSE server that consumes from Kafka and streams updates to browsers. It runs behind NGINX and scales horizontally.

```mermaid
flowchart LR
  A["Shopify commerce events<br/>(orders, sales, etc.)"] --> B["Kafka topics<br/>(raw streams)"]
  B --> C["Flink jobs (Trickle)<br/>compute aggregates + trending"]
  D["GCS Parquet files<br/>(product classification enrichment)"] --> C
  C --> E["Kafka topics<br/>(computed Live Map feeds)"]

  E --> F["SSE server (Go)<br/>consume + broadcast"]
  G["NGINX load balancer"] --> F
  H["Web browser UI<br/>(BFCM Live Map)"] --> G

  I["Token issuer<br/>(server hosting the UI)"] --> H
  I -->|"JWT for SSE subscribe"| H
```

One sentence summary: **Flink computes the Live Map feeds and writes them to Kafka; the SSE server reads those topics and immediately streams updates to connected browsers through NGINX, eliminating client polling.**

## 4. How it works — step by step

We’ll trace one concrete running example end-to-end: **“total sales per minute”** updates.

### Running example payload (what a browser receives)

💭 Assumption / hypothetical: Shopify’s SSE server emits one SSE event per minute bucket update with a payload like:

```text
event: total_sales_per_minute
id: 1732659060
data: {"minute":"2022-11-26T12:31:00Z","currency":"USD","value":18342.12}

```

This matches the blog’s description that the payload is “JSON parsable by the client,” formatted per SSE rules.

### Numbered flow (server-side and client-side)

1. 📄 **Stream processing:** Flink consumes raw commerce events from Kafka, joins/enriches with classification data from GCS Parquet, and produces computed Live Map outputs into Kafka topics.
2. 📄 **Kafka publish:** The computed “sales per minute” aggregate is published into a Kafka topic dedicated to the UI feed(s).
3. 📄 **SSE server consumes:** A Go SSE server subscribes to those Kafka topics.
4. 📄 **Client subscribes:** The Live Map UI opens an authenticated SSE connection (Shopify uses JWTs and an EventSource polyfill to send `Authorization`).
5. 🧠 **Connection registration:** The SSE server stores the response writer / stream handle in a registry keyed by connection ID.
6. 📄 **Broadcast:** When the Kafka consumer receives the new aggregate, the SSE server writes an SSE-formatted event to each registered connection and flushes it.
7. 📄 **UI updates:** The browser’s handler parses the JSON payload and updates the visualization immediately (milliseconds after availability).

### Sequence diagram (including auth + reconnection)

```mermaid
sequenceDiagram
  participant UI as Live Map UI
  participant Auth as UI host, token issuer
  participant LB as NGINX load balancer
  participant SSE as SSE server pod
  participant K as Kafka topic

  UI->>Auth: Load UI page
  Auth-->>UI: Return page + pre-generated JWT
  UI->>LB: Open SSE stream with Authorization: Bearer &lt,jwt&gt,
  LB->>SSE: Proxy long-lived HTTP request
  SSE-->>UI: 200 OK, Content-Type text/event-stream
  SSE->>SSE: Register connection in registry

  K-->>SSE: New record, total_sales_per_minute
  SSE-->>UI: SSE event, data: {minute, value}

  UI->>UI: Parse JSON and re-render widgets
  UI->>LB: Reconnect on disconnect after retry delay
```

## 5. Deep dive — internals

### The 2021 architecture (WebSocket + mailbox + polling)

In simple terms: **Shopify had real-time-ish data, but the last hop into the browser was “store it in a mailbox and poll for it,” which guarantees delay and adds components.**

📄 From the source: 2021 delivery path was: WebSocket → presentation layer → mailbox system → web client polling (minimum 10 seconds).

Recreated from the text:

```mermaid
flowchart LR
  K1["Kafka topics<br/>(raw sales events)"] --> F1["Flink pipeline<br/>(multi-region, multi-job)"]
  G1["GCS Parquet files<br/>(enrichment)"] --> F1
  F1 --> K2["Kafka topics<br/>(computed outputs)"]
  K2 --> C["Cricket (Go)<br/>uses Redis + MySQL"]

  C --> WS["WebSocket<br/>(server to presentation layer)"]
  WS --> P["Presentation layer"]
  P --> M["Mailbox system<br/>(staging for polling)"]
  W["Web client"] -->|"poll every ~10s"| M
```

📄 From the source: Even though uptime was 100%, the “long path of components” and polling model caused latency and bottlenecks, including “minutes” for trending products updates.

### Why SSE simplified Shopify’s last mile

In simple terms: **SSE replaces “write to mailbox + client pulls later” with “server writes directly to the client as soon as it knows.”**

📄 From the source: The key SSE benefits for them were uni-directional push, HTTP familiarity, and auto reconnection. Most importantly, SSE removed the need to retrieve/process/store data on the presentation layer for client polling.

Recreated “last mile” before/after from the text:

```mermaid
flowchart LR
  subgraph Old["2021 last mile (polling mailbox)"]
    P1["Presentation layer"] --> M1["Mailbox system"]
    C1["Web client"] -->|"poll every ~10s"| M1
  end

  subgraph New["2022 last mile (SSE push)"]
    S2["SSE server"] -->|"stream events immediately"| C2["Web client"]
  end
```

Worked timeline (why polling hurts even when everything else is fast):

- 💭 Event becomes available at `12:00:01`.
- 📄 In 2021, if the client polls every 10s, it might not fetch until `12:00:10` (up to ~9s extra).
- 📄 In 2022 with SSE, the server can write the update right away (milliseconds extra), so the dominant delay shifts back to the upstream pipeline.

Practical implications (🧠 engineering knowledge):

- You delete a whole class of “staging” failure modes (stale mailboxes, missed polls, mailbox hot keys).
- You shift load to the SSE server’s fan-out path (many sockets + flushing), which is easier to reason about than periodic spikes from synchronized polling intervals.

### The SSE server (Go): connection registry + broadcaster

In simple terms: **The SSE server is a Kafka consumer that keeps a list of open HTTP responses and writes each update to all of them.**

📄 From the source: Shopify’s SSE server “subscribes to Kafka topics and pushes the data to all registered clients’ SSE connections as soon as it’s available.”

What “registered clients” usually means in practice (🧠 engineering knowledge):

- When a request arrives at `/stream`, you set response headers:
  - `Content-Type: text/event-stream`
  - `Cache-Control: no-cache`
  - `Connection: keep-alive`
- You keep the response open.
- You store a handle representing the stream in a concurrency-safe registry.

💭 Assumption / hypothetical: One reasonable Go structure is:

```go
// Not from the source; illustrative only.
type Conn struct {
  id    string
  ch    chan []byte // per-connection outbound queue
}

var conns = map[string]*Conn{} // guarded by a mutex or sync.Map

func handleSSE(w http.ResponseWriter, r *http.Request) {
  // 1) auth check (JWT)
  // 2) set SSE headers
  // 3) create per-conn channel
  // 4) register conn
  // 5) loop: write from channel -> w, flush
}
```

Why per-connection queues matter (🧠 engineering knowledge): clients are not equally fast. If you “broadcast by writing directly to every socket” on one goroutine, one slow socket can stall everyone. Per-connection buffering + independent writers avoids global head-of-line blocking.

### Kafka → SSE: consumption semantics when you have many pods

In simple terms: **Every SSE pod that serves clients needs access to the same update stream so it can broadcast to *its* connected clients.**

📄 From the source: The SSE server “subscribes to Kafka topics.” It also says the server tier is horizontally scalable behind load balancers.

The subtlety (🧠 engineering knowledge): Kafka consumer groups split partitions among members. That is perfect for “work sharing,” but SSE broadcasting is not work sharing; every pod with clients may need the same updates.

Two common patterns:

1. **Each pod has an independent consumer group** (unique group id per pod), so each pod receives the full topic stream and can broadcast to its own connected clients.
2. **Central fan-out service** consumes once and republishes to a lower-latency pub/sub optimized for fan-out (e.g., Redis Pub/Sub or NATS), and SSE pods subscribe to that.

Shopify’s post doesn’t specify which they used; if you implement the first approach, make sure the additional Kafka read load is acceptable at BFCM scale.

### NGINX load balancing for SSE

In simple terms: **NGINX accepts the browser’s long-lived HTTP connection and proxies it to one SSE pod, without buffering the stream.**

📄 From the source: Shopify’s SSE servers run behind Shopify’s NGINX load balancers.

Operational requirements (🧠 engineering knowledge):

- **Disable proxy buffering** so events flow immediately.
- **Increase timeouts** so “idle-but-open” streams aren’t killed prematurely.
- Ensure the LB handles **many open connections** (file descriptors, keepalive settings).

💭 Assumption / hypothetical: A minimal NGINX location block often looks like:

```nginx
# Illustrative only, not from the source.
location /stream {
  proxy_pass http://sse_upstream;
  proxy_http_version 1.1;
  proxy_set_header Connection "";
  proxy_buffering off;
  proxy_read_timeout 3600s;
  chunked_transfer_encoding off;
}
```

### Frontend subscription: EventSource + auth header workaround

In simple terms: **Browsers can open SSE with `EventSource`, but authenticated SSE often needs a polyfill to attach headers.**

📄 From the source: Shopify used pre-generated JWTs and the open-source EventSourcePolyfill to pass an authorization header to the SSE request.

💭 Assumption / hypothetical: What that often looks like in client code:

```js
// Illustrative only, not from the source.
import { EventSourcePolyfill } from "event-source-polyfill";

const es = new EventSourcePolyfill("/stream", {
  headers: { Authorization: `Bearer ${jwt}` },
  heartbeatTimeout: 60_000,
});

es.addEventListener("total_sales_per_minute", (evt) => {
  const payload = JSON.parse(evt.data);
  renderSales(payload.value);
});
```

### Load testing: simulating many SSE connections

In simple terms: **You can’t easily open 50,000 real browser tabs, so Shopify wrote a Java program to open many SSE connections and measure server behavior.**

📄 From the source: Shopify built a Java client, bundled as a runnable JAR, distributed to VMs in different regions, using `okhttp-eventsource`.

What to measure in such a test (🧠 engineering knowledge):

- Successful connection rate and steady-state open connections.
- Reconnect behavior when pods restart (connection churn).
- Server resource usage per connection (memory, CPU, file descriptors).
- End-to-end delivery lag (server time when message becomes available vs time client receives it).

💭 Assumption / hypothetical: Pseudocode for the load generator loop:

```java
// Illustrative only, not from the source.
for (int i = 0; i < connections; i++) {
  openEventSource("/stream", jwt, (event) -> {
    // record receive timestamp, maybe parse event.data
  });
}
sleepForever();
```

## 6. Scaling & performance math

📄 From the source: Shopify scaled the SSE tier horizontally behind NGINX and wanted to find “the limit of each pod” to plan cluster size.

We’ll do back-of-envelope math to show what typically sets that limit.

### Connection count limit (file descriptors + memory)

💭 Assumption / hypothetical:

- Each SSE connection consumes:
  - 1 file descriptor (socket)
  - ~64 KiB of memory across buffers + bookkeeping (varies widely)
- Each pod has 2 GiB memory allocatable to the process, and you want to keep overhead ≤ 1 GiB for connections.

Then max connections per pod (memory bound) is:

\[
\frac{1\ \text{GiB}}{64\ \text{KiB}} \approx \frac{1{,}048{,}576\ \text{KiB}}{64\ \text{KiB}} \approx 16{,}384\ \text{connections}
\]

If the OS `ulimit -n` is 65,536, file descriptors aren’t the bottleneck here; memory is.

### Broadcast CPU and bandwidth (fan-out cost)

💭 Assumption / hypothetical:

- You emit 10 event types
- Each type updates once per second on average
- Each event payload is 300 bytes (after framing)
- You have 10,000 connected viewers

Outgoing bandwidth:

\[
10\ \text{events/s} \times 300\ \text{B/event} \times 10{,}000 \approx 30{,}000{,}000\ \text{B/s} \approx 30\ \text{MB/s}
\]

That’s per pod if each pod serves 10,000 viewers. With 5 pods and evenly distributed connections (~2,000 viewers/pod), it’s ~6 MB/s per pod. This is why load balancing + knowing per-pod limits matters.

### The real bottleneck: slow clients and backpressure

🧠 Engineering knowledge: In fan-out servers, the limiting factor is often not “Kafka input.” It’s slow client sockets, which can:

- Force buffering (memory growth)
- Increase CPU (more wakeups/flushes)
- Increase tail latency (messages stuck behind slow writes)

Mitigations you’d consider (tradeoffs apply):

- Bounded per-connection queues, disconnect slow consumers.
- Batch/coalesce frequent updates (e.g., send 5Hz not 50Hz).
- Separate “high-volume feed” and “low-volume feed” endpoints so clients subscribe only to what they need.

### What changes at 10× / 100× scale

- **10× viewers**: you mostly need more SSE pods and NGINX capacity; Kafka input rate may be unchanged if aggregates are fixed-rate.
- **100× viewers**: fan-out bandwidth becomes huge; you may need multi-tier fan-out (regional SSE clusters), aggressive coalescing, or a CDN-like edge push strategy.

## 7. Design decisions & alternatives

📄 From the source: Shopify chose SSE over WebSocket primarily because they didn’t need bidirectional communication and wanted to remove polling/mailbox staging.

Comparison (🧠 engineering knowledge):

| Option | Strengths | Weaknesses | When to choose |
|---|---|---|---|
| SSE | Simple server → client streaming over HTTP, browser auto-reconnect, easy infra integration | One-way only, text framing, proxy buffering pitfalls, per-connection scaling | Dashboards, live metrics, tickers, feeds where client doesn’t need to send messages |
| WebSocket | True bidirectional, flexible message formats | More protocol complexity, more statefulness, not needed for one-way feeds | Chat, collaborative apps, multiplayer, client → server control streams |
| Polling | Extremely simple | Built-in staleness, thundering herd, wasted requests | Low-frequency updates, small scale, prototyping |
| Long polling | More real-time than polling, works with HTTP | Still reconnection overhead, can load servers at scale | Medium-scale feeds when SSE isn’t viable |
| gRPC streaming (browser via proxy) | Strong typing, good server libraries | Browser support requires proxies (supporting infrastructure) | Internal services, not browser-first public UIs |

## 8. Failure scenarios & operations

📄 From the source: Shopify emphasized reliability and load handling (BFCM peak). Below are the typical operational failure modes for an SSE tier like this.

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Client disconnects (mobile, wifi) | Drop in open connections, reconnect logs | Temporary data gaps on client | Browser auto-reconnect (SSE retry) | Set `retry:`; ensure server resumes or sends latest snapshot on reconnect |
| SSE pod restart / deploy | Connection churn, spike in new connections | All clients on that pod reconnect, potential thundering herd | NGINX redistributes reconnects | Stagger restarts, rate limit reconnects, autoscale |
| NGINX buffering enabled | Clients see “bursty” updates | Increased delivery latency (defeats SSE goal) | Fix NGINX config | Disable buffering for `text/event-stream` |
| Kafka lag / slow consumption | Consumer lag metrics, stale timestamps | UI shows delayed data | Scale consumers, optimize Flink jobs, backpressure handling | Capacity planning, alert on lag, optimize partitions |
| Slow clients (backpressure) | Rising per-conn queue sizes, memory growth | Increased memory, possible OOM | Drop/disconnect slow clients | Bounded queues, per-conn writer goroutines, coalesce updates |
| JWT expires / invalid | 401 responses, auth errors | Clients fail to subscribe | Refresh token, reissue | Token rotation strategy; clear error UI |
| Hot topic / large payload spikes | Higher outbound bandwidth, CPU | Higher latency, dropped connections | Autoscale pods | Payload size budgets; compress; split endpoints |

## 9. Critical evaluation

Strengths (📄 + 🧠):

- 📄 The choice is principled: one-way UI feed → SSE is simpler than WebSocket.
- 📄 Removing mailbox + polling removes an “architectural tax” and should reduce latency.
- 🧠 SSE aligns well with existing HTTP observability (L7 metrics, logs, tracing at request start).

Weaknesses / hidden costs (🧠 engineering knowledge):

- **Broadcast fan-out is expensive** at very high viewer counts; bandwidth scales with viewers.
- **Kafka consumption semantics** matter: if each pod needs the same data, you may multiply Kafka read load.
- **SSE reliability on reconnect** is non-trivial if you want gap-free streams (needs event IDs + replay buffer or snapshot-on-reconnect).
- **Proxy defaults** can silently break SSE (buffering and timeouts).

Improvements you might consider (💭 hypothetical):

- Send periodic “state snapshots” so reconnecting clients immediately become consistent, then continue with deltas.
- Split endpoints so clients subscribe only to the widgets they display.
- Add “last event id” replay support (bounded) if your UI requires continuity.

## 10. Interview angle (Staff / Principal)

How to present this design:

- Start with the requirement: *thousands of concurrent viewers during peak traffic need fresh, computed metrics quickly*.
- Describe why the previous last-mile was wrong for the job: polling guarantees staleness and adds staging complexity.
- Explain why SSE is the “right tool”: one-way stream, HTTP-native, reconnect behavior.
- Then move to scaling: registry size, fan-out, NGINX behavior, and load testing to find per-pod limits.

Follow-up questions (with model answers):

1. **Q:** Why not WebSockets everywhere?  
   **A:** 📄 Shopify didn’t need client → server messaging. SSE is simpler and HTTP-native, which reduces protocol complexity and removes mailbox + polling.

2. **Q:** What is the hardest scaling bottleneck in an SSE server?  
   **A:** 🧠 Fan-out writes to many slow sockets (backpressure) and the resource cost per open connection (memory + file descriptors), not usually the upstream stream processing.

3. **Q:** How do you load balance SSE safely?  
   **A:** 🧠 You must avoid proxy buffering, set long read timeouts, and plan for reconnection storms during restarts. Each connection is pinned to one backend for its lifetime.

4. **Q:** How would you validate per-pod limits?  
   **A:** 📄 Shopify wrote a load generator that opens many SSE connections (Java + `okhttp-eventsource`) from multiple regions, then measures connection stability and delivery latency under load.

5. **Q:** What does “milliseconds SSE latency but 21 seconds end-to-end” imply?  
   **A:** 📄/🧠 The delivery layer is fast; most of the 21 seconds is upstream processing (windowing, aggregation, enrichment) or UI rendering.

Common mistakes:

- Treating SSE like “free realtime” and forgetting fan-out costs.
- Leaving NGINX buffering on, which turns a stream into batches.
- Ignoring slow clients and letting per-connection buffers grow unbounded.

## 11. Key insights & reusable patterns

- **Pick the simplest communication model that fits your directionality** (one-way feed → SSE).
- **Delete staging layers when you can**; polling mailboxes are often accidental complexity.
- **Separate pipeline latency from delivery latency**; optimize the real bottleneck, not the visible last hop.
- **Capacity plan long-lived connections** with explicit per-pod connection limits and load tests.

## 12. Common misconceptions

- “SSE is always better than WebSockets.”  
  🧠 No. SSE is better for one-way feeds; WebSockets win when you need bidirectional messaging or custom framing.

- “If SSE is milliseconds, the UI will be milliseconds end-to-end.”  
  📄/🧠 Shopify still reported ~21 seconds end-to-end because upstream processing dominates.

- “A load balancer makes scaling automatic.”  
  🧠 Only if you configure it for streaming semantics (timeouts, buffering) and plan for reconnection behavior.

## 13. Revision cheat sheet

- SSE = one long-lived HTTP response, `text/event-stream`, newline-delimited fields.
- Polling interval sets a hard lower bound on staleness (10s poll → avg 5s stale).
- SSE scaling bottlenecks: open connections, bandwidth, backpressure.
- Load balancers must not buffer SSE, and must allow long read timeouts.
- “ms delivery latency” and “21s end-to-end latency” measure different parts of the path.

## 14. Self-test questions

1. What freshness penalty does 10-second polling impose, even if processing is instantaneous?
2. Why did Shopify consider WebSockets a poor fit for Live Map?
3. What does an SSE event look like on the wire (fields + delimiter)?
4. What is the key resource risk of maintaining thousands of SSE connections per pod?
5. Why can Kafka consumer groups be tricky for horizontally scaled broadcast servers?
6. What NGINX behaviors can accidentally defeat SSE’s low-latency benefits?

<details><summary>Answer</summary>
1) Worst-case 10s, average ~5s. 2) It’s bidirectional and more complex than needed for server → client. 3) Lines like `event:`, `id:`, `retry:`, `data:` ending with a blank line. 4) Memory/file descriptors and slow-client backpressure. 5) Consumer groups shard partitions among members, but broadcast often needs each pod to see all updates. 6) Buffering and timeouts that batch or cut off the stream.</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Title + thesis | Implemented a scalable/load-balanced SSE server to simplify real-time visualization | 📰, TL;DR, §3 |
| Intro motivation | Real-time apps need server-to-client communication models | 📰 intro, §2 |
| SSE definition | Unidirectional server push over HTTP; no polling/staging | 📰, Keywords, §1 (SSE mini-lesson) |
| Live Map context | BFCM Live Map visualizes sales/orders/etc across millions of merchants | 📰, Keywords, §2 |
| Metric list | Total sales/orders/carbon offset/shipping distance/unique shoppers/latest orders/trending | 📰 (context), §4 (running example) |
| Scale number | 323 billion rows ingested in BFCM 2021 | 📰, §2 |
| Requirement statement | Needs scalable, reliable pipeline; data in seconds; thousands concurrent users | 📰, §2 |
| 2021 delivery path | WebSocket → presentation layer → mailbox → client polls (min 10s) | 📰, §5 (2021 diagram), §1 (polling math) |
| 2021 backend components | Cricket (Go) + Redis + MySQL; Flink pipeline; Kafka + GCS Parquet enrichment | 📰, Keywords, §5 (2021 diagram) |
| 2021 bottleneck | Trending products could take minutes to reach client | 📰, §2 |
| Simplification direction | Deprecate Cricket; replace with Flink-based pipeline; leverage Trickle | 📰, Keywords (Trickle/Cricket), §2 |
| Choosing comm models | Push vs polling vs long polling; no model universally best | 📰, §1 (mini-lesson) |
| WebSocket vs SSE | WebSocket is bidirectional; Live Map doesn’t need that | 📰, §7 table |
| SSE benefits list | Read-only stream, HTTP familiarity, auto reconnection | 📰, §5 (SSE simplification) |
| “Most important” benefit | Remove presentation layer storage for polling; push immediately | 📰, TL;DR, §5 |
| Implementation | Go SSE server subscribes to Kafka and pushes to registered clients | 📰, Keywords, §4 flow, §5 (SSE server deep dive) |
| 2022 pipeline description | Flink processes Kafka raw + GCS Parquet enrichment → Kafka computed topics | 📰, §3 diagram |
| Client subscribe method | `EventSource` interface + event listeners | 📰, Keywords, §5 (frontend section) |
| Auth detail | Authenticated SSE endpoint; pre-generated JWT; polyfill for auth header | 📰, Keywords, §4 sequence, §5 (frontend section) |
| SSE payload format | SSE format with JSON payload parsable by client | 📰, §4 (example payload), §1 (wire format) |
| Load challenge | Need to simulate high volume; not practical with real browsers | 📰, §5 (load testing) |
| Load test approach | Java client, configurable connections; runnable jar; distributed VMs; okhttp-eventsource | 📰, Keywords, §5 (load testing) |
| Scaling approach | Horizontal scale behind NGINX load balancers; elastic pods | 📰, Keywords, §3 diagram, §6 |
| Results numbers | 100% uptime; SSE milliseconds; 10s poll in 2021; end-to-end 21s | 📰, TL;DR, §1 (polling math), §6 |
| Closing advice | Keep it simple, pick the best tool for the use case | 📰 conclusion, §11 |
| Author note | Bao Nguyen, Senior Staff Data Engineer; interests | 📰 closing context |

## References

- Shopify Engineering blog: [Using Server Sent Events to Simplify Real-time Streaming at Scale](https://shopify.engineering/server-sent-events-data-streaming)
