# Enabling real-time collaboration with RSocket — Explained

> **Source:** [Enabling real-time collaboration with RSocket](https://www.canva.dev/blog/engineering/enabling-real-time-collaboration-with-rsocket/) · Canva · May 27, 2021
> **Concept:** 10-api-design-and-gateways
> **Related sources used:** none
> **Access notes:** Source was provided as a local text capture at `sources/cache/canva-realtime-collaboration-rsocket.md` (no WebFetch/WebSearch). The original post’s images were not captured; diagrams below are recreated from the text.
> **Reading time:** ~45 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: Canva’s product experience depends on many people editing the same “thing” together: designs, presentations, etc. In these experiences, users expect to see other users’ actions almost immediately.

📄 From the source: A lot of web backends are built around **request/response** (client asks, server replies), which matches HTTP well. But collaboration needs **server push**: the backend must send updates to the client *before the client asks*.

📄 From the source: This shift creates new scaling and reliability problems. If you have millions of users, “real-time” implies millions of simultaneously open connections, and the system is always “in motion” (message flow never stops).

📄 From the source: Canva’s solution was to introduce services that support **bidirectional streaming** using **RSocket**. The main architectural shape is: clients maintain a single WebSocket connection to a **WebSocket Gateway**, and that gateway multiplexes many logical “channels” (streams) over that one connection to many backend services.

📄 From the source: The post first clarifies what “real-time” means. For collaborative editing (Alice and Bob editing the same design), they target **soft real-time**: delays are allowed but should be small because long delays reduce usefulness and increase conflicts.

📄 From the source: Next, they break the problem into “Application” and “Infrastructure” concerns, then go through key challenges.

### Transport protocol choice (long polling, SSE, WebSockets)

📄 From the source: They consider three ways to push updates from server to browser:

- 📄 From the source: **Long polling**: works, but latency is worse because you re-issue a request after every response. It also creates tricky state/concurrency questions and still needs another protocol on top for true bidirectional communication.
- 📄 From the source: **Server-Sent Events (SSE)**: can be efficient over HTTP/2, but it’s unidirectional. You’d still need another protocol for bidirectional interaction.
- 📄 From the source: **WebSockets**: bidirectional and widely supported. For a single service, it is straightforward: encode JSON as bytes, send frames.

📄 From the source: The catch is that in a large product, *many* services want real-time APIs. Creating a separate WebSocket connection per service multiplies server load. Canva wanted a design where users keep **one** connection, but can talk to multiple backends.

### Why a gateway + why an application protocol

📄 From the source: The “straightforward” approach is a **WebSocket Gateway**. Clients connect once, then the gateway forwards messages to the appropriate backend. As a gateway, it also centralizes cross-cutting concerns like authentication, authorization, tracing, etc.

📄 From the source: The gateway’s key job is **multiplexing/demultiplexing**: take messages for different backends that arrive over one socket, split them into backend-specific channels, and also merge backend responses back to the client.

📄 From the source: But WebSocket is only a *transport* (bytes in/out). You can’t multiplex “which backend is this for?” transparently with raw WebSocket frames alone. You need an **application protocol** that defines streams/channels, lifecycle, routing information, etc.

📄 From the source: Canva chose **RSocket** as that application protocol.

### What RSocket adds (streams, frames, backpressure)

📄 From the source: RSocket lets you create multiple channels within one connection and manages their lifecycle. Each channel can send messages both ways, and ends with COMPLETE or ERROR.

📄 From the source: Internally, the RSocket protocol defines a set of **frames** with a byte-level on-the-wire layout. Each frame includes:

- a **stream ID** (which logical channel it belongs to)
- a **frame type**
- a **payload** (data + metadata)

📄 From the source: RSocket’s biggest differentiator (for Canva’s needs) is **independent per-stream backpressure** using **Reactive Streams** semantics: a producer should only send when the consumer has requested/demanded more.

📄 From the source: Why that matters: if one backend (say “Editing”) goes down, without backpressure clients keep sending edits, building a backlog that can threaten shared resources and cascade into a broader outage. With per-stream backpressure, the failing backend simply stops requesting, so that one stream stalls, but other streams (say “Presentations”) keep flowing over the same connection. This “minimizes blast radius”.

📄 From the source: This is contrasted with techniques like circuit breakers that may require error thresholds/time before mitigation happens. Backpressure responds immediately: “If there is no demand, there is no supply.”

### Ecosystem: JVM backends and JS frontend

📄 From the source: All Canva backends are on the JVM. They use **RSocket-Java**.

📄 From the source: In RSocket-Java, you implement business logic in a **SocketAcceptor** (acceptor). To handle streams, the library integrates with **Project Reactor** (RSocket-Java doesn’t implement the reactive streams types itself). For networking, it provides transports built on **Netty**, including a WebSocket server transport.

📄 From the source: They show a minimal “echo server” example: accept a request channel and return the same stream; bind to a WebSocket server transport on port 8080.

📄 From the source: They note you don’t have to abandon an existing server stack: you can implement a custom transport by implementing “send bytes” and “receive bytes”.

📄 From the source: On the frontend, reactive programming is common and engineers use **RxJS**. But RxJS does **not** support backpressure (by design; user-driven event sources make it tricky). So the JS RSocket implementation (**RSocket-JS**) comes with its own backpressure-aware primitives like **Flowable**.

📄 From the source: At Canva, they integrate with the JS ecosystem by converting a backpressure-capable Flowable into a regular RxJS Observable. This conversion is where you choose your client-side backpressure strategy: buffer, drop, fail fast, etc — and crucially this can be done **per channel**.

### Reconnection behavior

📄 From the source: Backpressure helps when a backend is down, but a gateway instance can also disappear (restart, network issue, cloud instance termination).

📄 From the source: Clients should reconnect with **exponential backoff** (1s, 2s, 4s, …) to avoid exacerbating partial outages.

📄 From the source: To avoid a “thundering herd” when the system recovers (everyone reconnects at once), add **jitter** (randomness) so reconnect attempts spread out.

### Infrastructure challenges

📄 From the source: Observability comes first. Streaming is harder to observe than request/response because the “unit” is a long-lived channel with many states, not a single request.

📄 From the source: Even “error rate” is non-trivial. A stream can emit many NEXT frames before ending with COMPLETE or ERROR, and clients can unsubscribe. Also, there are two directions: incoming and outgoing streams.

📄 From the source: One approximation they propose: 

\(\text{rate(ERROR)} / \text{rate(ALL - KEEP\_ALIVE)}\)

That is: count ERROR frames divided by all frames except KEEP_ALIVE to reduce noise.

📄 From the source: You can instrument at the transport level using RSocket interceptors (connections and frames) and at the responder level (application handling) to get metrics like channel request latency and channel lifetime.

📄 From the source: RSocket-Java already offers Micrometer-based instrumentation, and you can implement interceptors for other libs too.

📄 From the source: Logging is tricky because a channel’s lifecycle does not match a thread’s lifecycle, so classic Java MDC (thread-local request id) doesn’t apply. They suggest manual propagation when streaming scope is well-defined, or using a Project Reactor pattern for MDC.

📄 From the source: Autoscaling also changes. Request/response services often scale on CPU. Streaming services may be constrained by CPU *and* memory because each open connection consumes memory even if idle. They recommend scaling primarily on number of open connections and secondarily on CPU.

📄 From the source: Load balancing has two “layers” in their gateway:

- type 1 connections: user ↔ gateway (many)
- type 2 connections: gateway ↔ backend services (few)

📄 From the source: Type 1 connections are easy: they use AWS Application Load Balancers (ALB) to spread new WebSocket connections across gateway instances.

📄 From the source: Type 2 is harder: typical load balancers don’t understand the application protocol, and since there are few long-lived gateway↔backend connections, hiding backends behind a LB means the gateway may never start sending traffic to new backend instances (no new TCP/WebSocket connect happens).

📄 From the source: Their fix is to make the gateway aware of backend instances and connect directly (so it can load balance **channels**, not connections). That requires a **service registry**: backends register themselves on startup; gateway instances listen for updates and connect.

📄 From the source: They also caution that round-robin is not ideal for long-lived channels. If existing backends already have tens of thousands of channels, a new backend instance won’t relieve load quickly unless the gateway uses a **least-loaded** strategy for new channels.

📄 From the source: Deployments/redeployments are also different. With request/response behind LBs, “deregistration delay” works: stop sending new requests to old instances while letting in-flight requests finish. For long-lived WebSockets, old connections can persist for a long time, so they won’t drain naturally.

📄 From the source: Instead, the application needs to close connections gradually when being deregistered. One solution: subscribe to a deregistration event (AWS EventBridge) that triggers a Lambda (or similar) to notify the gateway instance to begin a graceful close, forcing clients to reconnect to the new fleet gradually.

📄 From the source: They conclude that streaming systems differ drastically from request/response, with complexity driven by the streaming domain, but that good protocols/libraries help manage it.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Soft real-time | “Fast enough to feel immediate” rather than hard deadlines; latency still matters for UX and conflict probability. |
| Server push | The backend sends updates without a client polling first. |
| Bidirectional streaming | Both client→server and server→client message flows remain open over time. |
| Long polling | HTTP pattern where the client holds a request open until the server has data, then immediately issues another request. |
| SSE (Server-Sent Events) | HTTP-based server→client event stream (unidirectional). |
| WebSocket | Full-duplex connection between browser/app and server; “bytes in, bytes out” transport. |
| WebSocket Gateway | A dedicated service that terminates client WebSockets and forwards traffic to downstream backends; also enforces authn/authz and tracing. |
| Multiplexing / demultiplexing | Combining multiple logical channels over one physical connection (and splitting them back out). |
| Application protocol | Rules that define message types, routing, stream IDs, lifecycle, and semantics above the transport. |
| RSocket | Application protocol designed for reactive streams with multiple streams per connection and built-in flow control. |
| Stream / channel (RSocket) | A logical conversation identified by stream ID; can carry many messages and has a lifecycle (NEXT, COMPLETE, ERROR). |
| Frame | The on-the-wire unit in RSocket; includes stream ID, type, and payload. |
| Payload | The bytes carried by a frame, typically split into data + metadata. |
| Stream ID | Identifier that ties frames to a specific logical stream inside one connection. |
| Backpressure | Flow control where the consumer signals demand so the producer doesn’t overwhelm it. |
| Reactive Streams | Cross-language spec for asynchronous stream processing with backpressure (Publisher/Subscriber, demand). |
| Blast radius | How much of the system gets impacted when a component fails; reduced by isolating failures to one stream. |
| Circuit breaker | Resiliency pattern that stops calls after errors exceed thresholds; the blog contrasts it with “instant” backpressure. |
| RSocket-Java | JVM implementation of the RSocket protocol used by Canva backends. |
| SocketAcceptor | RSocket-Java handler that accepts streams and returns responders; where business logic plugs in. |
| Project Reactor | JVM reactive library providing Flux/Mono and operators; used by RSocket-Java for stream handling. |
| Netty | JVM networking toolkit; provides event-loop based I/O and WebSocket server primitives; used by RSocket-Java transports. |
| Transport (RSocket-Java) | The component that sends/receives RSocket frames over a specific network transport (e.g., WebSocket). |
| RSocket-JS | JavaScript implementation of RSocket used in browsers/clients. |
| RxJS | JavaScript reactive extensions library built around Observables; does not implement backpressure. |
| Flowable (RSocket-JS) | Backpressure-aware reactive type used by RSocket-JS; can express demand-based flow control. |
| Backpressure strategy (client) | Policy chosen when converting to non-backpressured streams: buffer, drop, or fail fast, potentially per channel. |
| Exponential backoff | Retry schedule where delay doubles each attempt (e.g., 1s, 2s, 4s) to avoid overload during outages. |
| Jitter | Randomness added to retry delays to avoid synchronized retries (thundering herd). |
| KEEP_ALIVE frame | RSocket frame used to keep a connection alive; excluded from error-rate denominator to reduce noise. |
| Transport instrumentation | Metrics/visibility derived from frames and connections at the protocol layer. |
| Responder instrumentation | Metrics derived from application-level handlers (e.g., channel lifetime, handler latency). |
| Micrometer | JVM metrics facade commonly used to export metrics to monitoring systems; RSocket-Java supports it. |
| Interceptor (RSocket) | Hook to observe/measure RSocket connections/frames/responders for metrics/tracing. |
| MDC | Java logging context usually stored in thread-local state; breaks under reactive / async execution. |
| Autoscaling policy | Rule to adjust instance count; for streaming, often based on open connections (memory) plus CPU. |
| AWS ALB | Layer-7 load balancer that can distribute new WebSocket connections to gateway instances. |
| Service registry | System that tracks live backend instances and notifies gateways so they can connect directly. |
| Least-loaded routing | Routing new channels to the backend instance with the most available capacity, better than round-robin for long-lived streams. |
| Deregistration delay | Load balancer feature to stop new traffic to old instances while letting old connections drain. |
| AWS EventBridge | Event bus that can publish instance lifecycle/deregistration events to trigger automation. |
| Graceful connection draining | Application-led gradual closure of long-lived connections so clients reconnect to new instances without spikes. |

## TL;DR (5 bullets max)

- **Canva used a WebSocket Gateway + RSocket** to multiplex many real-time backend APIs over a single client WebSocket connection.
- **RSocket’s per-stream backpressure** is the key reliability lever: one failing backend can stall only its stream, not take down the whole connection.
- **Frontend reality differs from backend**: RxJS lacks backpressure, so Canva converts RSocket-JS Flowables into Observables and chooses per-channel policies (buffer/drop/fail-fast).
- **Production streaming needs different ops**: error-rate isn’t “failed requests”, autoscaling must consider open connections (memory), and load balancing must be channel-aware.
- **Deployments must actively drain** long-lived connections; LB deregistration delay isn’t enough, so the app closes connections gradually and clients reconnect with backoff + jitter.

## 1. Prerequisites — concepts you need first

### Request/response vs streaming

**What it is:** Request/response is a discrete exchange (one request, one response). Streaming keeps a channel open and transmits multiple messages over time.

**Why it matters here:** Collaboration needs the server to push many updates over time without constant polling.

**How it works (tiny example):**

- Request/response: `GET /design/123` → response with latest design state.
- Streaming: open channel `design/123/edits`, then receive `edit` events like `{op:"insert", pos:42, text:"!"}` as they happen.

### Multiplexing logical streams over one connection

**What it is:** Multiple independent logical conversations share one physical connection (one TCP/WebSocket), but stay logically separate.

**Why it matters here:** Without multiplexing, each backend API might require its own WebSocket, exploding connection counts.

**How it works (tiny example):** One TCP/WebSocket connection contains frames tagged with a `streamId` (channel identifier). The receiver uses `streamId` to route frames to the right handler.

Example: Bob opens two channels over one socket:

```
WebSocket connection (one)
  ├─ streamId=3  editing: subscribe to edits for designId=42
  └─ streamId=5  presentations: live slide control

Frames on the wire (interleaved):
  [id=3] NEXT edit:  {pos: 42, text: "!"}
  [id=5] NEXT event: {slide: 7}
  [id=3] NEXT edit:  {pos: 13, text: "Hello"}
```

The gateway demultiplexes by `streamId` (and usually by route metadata too), so each backend sees only its own stream.

### Backpressure (demand-based flow control)

**What it is:** The consumer controls the rate by advertising demand; the producer should not send more than requested.

**Why it matters here:** It prevents unbounded buffering and cascading failures when a downstream can’t keep up.

**How it works (tiny example):** Bob’s client says “I can handle 10 more edit events” → server sends up to 10. If editing backend is overloaded, it stops requesting from the client, so the client stops producing.

### Reactive Streams mental model (Publisher/Subscriber)

**What it is:** A standard for async streams where a Publisher emits items and a Subscriber requests them (controls demand).

**Why it matters here:** RSocket builds its per-stream backpressure semantics around this model.

**How it works (tiny example):** Subscriber calls `request(5)` → Publisher may emit at most 5 `onNext` signals before needing more demand.

### Long-lived connections (why they change ops)

**What it is:** Connections that remain open for minutes/hours (WebSockets), often mostly idle.

**Why it matters here:** Memory per connection becomes a scaling limit, deployments must drain connections, and “request error rate” doesn’t describe health.

**How it works (tiny example):** 200k idle sockets can consume substantial memory via per-connection buffers + TLS state + user/session state, even at low CPU.

### Exponential backoff + jitter

**What it is:** Retry delays increase exponentially, with randomness.

**Why it matters here:** Prevents reconnection storms during partial outages or after recovery.

**How it works (tiny example):** If the gateway drops Bob’s connection, the client retries later and later so it doesn’t add load during an outage.

💭 Assumption / hypothetical: base delay is 1 second, cap at 30 seconds.

| Attempt | Base delay | With jitter (example) |
|---:|---:|---:|
| 1 | 1s | 0.8s |
| 2 | 2s | 2.6s |
| 3 | 4s | 3.1s |
| 4 | 8s | 9.7s |

One simple jitter rule is “±30%”: actualDelay \(=\) baseDelay × random(0.7…1.3). The key idea is that different clients pick different retry times, preventing synchronized waves.

## 2. The problem

📄 From the source: Canva needed a platform capability where backends push updates to clients in “soft real-time” for collaborative features.

- **Functional requirements**:
  - **Push updates** to clients without explicit polling.
  - Support many distinct backend APIs (editing, presentations, analytics, etc.) over time.
  - Allow bidirectional communication (client actions → backend; backend updates → clients).

- **Non-functional requirements**:
  - Scale to **millions of users** (many concurrent connections).
  - Failures must not cascade; one broken service should not bring down all real-time features.
  - Operability: metrics, logging, autoscaling, deployment strategy.

📄 From the source: A naive “one WebSocket per service” design adds heavy load and makes it hard to add new streaming APIs. So they needed a single-connection approach with multiplexing and strong flow control.

## 3. The solution at a glance

📄 From the source: Canva built a WebSocket Gateway and chose RSocket as the application protocol layered over WebSocket. Each client has one WebSocket connection to the gateway; within it, RSocket multiplexes many independent streams to different backends.

```mermaid
flowchart LR
  subgraph Client
    UI["Canva client (browser/app)"]
    RS["RSocket (app protocol)"]
  end

  subgraph Edge
    GW["WebSocket Gateway\n(authn/authz, tracing, multiplexing)"]
  end

  subgraph Backends["Downstream backends (JVM)"]
    Edit["Editing service"]
    Pres["Presentations service"]
    Anal["Analytics service"]
  end

  UI <--> |"WebSocket transport"| GW
  RS --- UI

  GW <--> |"RSocket streams/channels"| Edit
  GW <--> |"RSocket streams/channels"| Pres
  GW <--> |"RSocket streams/channels"| Anal
```

One connection per user (to the gateway) carries many logical channels. Per-channel backpressure prevents one backend from overwhelming shared resources.

## 4. How it works — step by step

### Running example

We’ll trace one session where **Alice** and **Bob** co-edit design `designId=42`.

- Alice types `!` at the end of a heading.
- Bob should see it quickly without polling.
- Meanwhile Bob is also watching a live presentation view.

### End-to-end flow (numbered)

1. **Client connects**: Bob’s app opens a WebSocket to the WebSocket Gateway. Auth cookies/headers are sent in the initial HTTP upgrade request.
2. **RSocket setup**: Over that WebSocket, Bob and the gateway establish an RSocket connection.
3. **Open editing stream**: Bob opens an RSocket stream `streamId=3` routed to Editing.
4. **Open presentations stream**: Bob opens stream `streamId=5` routed to Presentations.
5. **Demand signals**:
   - Editing stream requests demand `N` (e.g., 50 events) based on Bob’s UI capacity.
   - Presentation stream requests demand `M` based on frame/render pipeline.
6. **Alice sends an edit**: Alice’s client sends an edit event on her own editing stream.
7. **Editing backend broadcasts**: Editing service emits an “edit applied” event for `designId=42` to Bob’s stream.
8. **Gateway forwards**: Gateway forwards the payload frame for `streamId=3` back to Bob.
9. **Bob UI applies**: Bob’s client updates the heading.
10. **Failure isolation via backpressure**: if Editing becomes unhealthy, it stops requesting demand. Bob’s client stops producing (or the gateway stops forwarding) for that stream, but `streamId=5` (presentations) continues.

### Sequence diagram (client ↔ gateway ↔ backend)

```mermaid
sequenceDiagram
  participant C as Client (Bob)
  participant G as WebSocket Gateway
  participant E as Editing backend
  participant P as Presentations backend

  C->>G: WebSocket connect (HTTP upgrade, cookies)
  G-->>C: WebSocket accepted
  C->>G: RSocket SETUP
  G-->>C: RSocket SETUP ACK

  C->>G: Open streamId=3 (route: editing)
  G->>E: Open channel (streamId=3)
  E-->>G: READY

  C->>G: Open streamId=5 (route: presentations)
  G->>P: Open channel (streamId=5)
  P-->>G: READY

  C->>G: REQUEST_N(streamId=3, n=50)
  G->>E: REQUEST_N(streamId=3, n=50)

  E-->>G: PAYLOAD NEXT(streamId=3, edit event)
  G-->>C: PAYLOAD NEXT(streamId=3, edit event)

  Note over E,C: If Editing is overloaded, it stops requesting more
  E-->>G: (no more REQUESTs issued)
  Note over G,C: streamId=5 can still flow independently
```

## 5. Deep dive — internals

### Transport choice: why WebSockets beat long polling and SSE

In simple terms: WebSockets are a widely-supported *bidirectional* transport; long polling and SSE either add latency or are one-way, forcing extra protocol work.

📄 From the source: Long polling re-issues requests and has latency/state/concurrency downsides. SSE is unidirectional. WebSockets are bidirectional and widely supported.

**Worked comparison (practical):**

| Transport | Direction | Per-message overhead | “Many services” impact |
|---|---:|---:|---|
| Long polling | mostly server→client | high (new HTTP request each response) | Each service needs its own polling loop + state management. |
| SSE | server→client | moderate | Still need a client→server channel (often another HTTP API). |
| WebSocket | both ways | low after handshake | Still problematic if each backend gets its own socket. |

The key insight is: WebSocket alone solves transport, but not multi-service multiplexing.

### WebSocket Gateway: multiplexing and shared concerns

In simple terms: The gateway is a single “front door” for real-time traffic; it keeps one socket per user and routes streams to many internal services.

📄 From the source: The gateway also behaves like an API gateway: authn/authz, tracing, etc.

```mermaid
flowchart TD
  C["Client"] -->|"1 WebSocket"| GW["WebSocket Gateway"]
  GW -->|"authn/authz"| Auth["Auth system"]
  GW -->|"tracing"| Obs["Observability pipeline"]
  GW -->|"stream A"| S1["Editing"]
  GW -->|"stream B"| S2["Presentations"]
  GW -->|"stream C"| S3["Analytics"]
```

🧠 Engineering knowledge: Centralizing these concerns reduces duplicated implementation across backend teams, but it also creates a critical tier that must be highly available and carefully capacity-planned.

### Why RSocket (as the application protocol)

In simple terms: RSocket defines “streams” inside one connection, including lifecycle and flow control, so the gateway can route and isolate traffic cleanly.

📄 From the source: WebSocket can’t transparently pack/unpack messages for many services; RSocket can because each frame carries a stream ID and semantics.

**Recreated view from the text (multiplexing):**

```mermaid
flowchart LR
  C["Client"] -->|"WebSocket"| GW["Gateway"]

  subgraph WS["One physical connection"]
    direction TB
    F1["Frame (streamId=3, editing)"]
    F2["Frame (streamId=5, presentations)"]
    F3["Frame (streamId=3, editing)"]
  end

  C --- WS --- GW

  GW -->|"demux streamId=3"| Edit["Editing backend"]
  GW -->|"demux streamId=5"| Pres["Presentations backend"]
```

### RSocket frames + stream lifecycle

In simple terms: Everything on the wire is a frame tagged with a stream ID; a stream emits many NEXT payloads, then ends with COMPLETE or ERROR.

📄 From the source: Frames have stream ID, type, and payload (data + metadata). Streams end with COMPLETE/ERROR.

**A minimal mental model (not the byte layout):**

| Frame type (conceptual) | Meaning |
|---|---|
| SETUP | Start an RSocket connection (capabilities, metadata MIME types, etc.). |
| REQUEST_N | Subscriber demand (how many messages it can accept). |
| PAYLOAD (NEXT) | A message containing data + metadata for a stream. |
| COMPLETE | Normal stream termination. |
| ERROR | Stream termination due to failure. |
| KEEP_ALIVE | Health/keepalive frames to prevent idle timeouts. |

**Lifecycle sketch (based on the blog’s “NEXT … COMPLETE/ERROR” figure):**

```mermaid
flowchart LR
  S["Stream opened"] --> N1["NEXT"]
  N1 --> N2["NEXT"]
  N2 --> N3["NEXT (many)"]
  N3 -->|"success"| C["COMPLETE"]
  N3 -->|"failure"| E["ERROR"]
```

🧠 Engineering knowledge: A single stream can represent “subscribe to edits”, “upload edits”, or “bi-directional channel” depending on which RSocket interaction model is used. The blog focuses on the *channel* concept and its lifecycle, not the full set of RSocket interaction patterns.

### Per-stream backpressure: “If there is no demand, there is no supply”

In simple terms: Each stream has its own flow control, so one overloaded backend can stop only its own stream instead of collapsing the entire gateway.

📄 From the source: Without backpressure, if Editing is down, clients keep producing edits, building backlog and risking a system-wide outage. With backpressure, Editing stops requesting; clients stop producing for that stream; other services continue.

**Recreated failure isolation diagram (from the text):**

```mermaid
flowchart LR
  C["Client"] -->|"streamId=3 edits"| GW["Gateway"]
  GW -->|"streamId=3"| E["Editing"]
  C -->|"streamId=5 slides"| GW
  GW -->|"streamId=5"| P["Presentations"]

  E -. "overloaded, stops demand" .-> GW
  GW -. "no demand => stop forwarding" .-> C
```

**Tiny worked example (numbers):**

💭 Assumption / hypothetical: Bob’s UI can apply ~200 edits/sec without stuttering, so it requests 200 events at a time.

- When healthy: Editing requests `REQUEST_N(n=200)` repeatedly, so the client/gateway sends up to 200 edits/updates per window.
- When unhealthy: Editing stops issuing new demand. Bob’s client eventually reaches `n=0` remaining and stops sending for that stream.
- Presentations stream continues with its own independent demand window.

🧠 Engineering knowledge: This is fundamentally about bounding queues. Backpressure turns “unbounded buffer growth” into “bounded work-in-flight”, which is what prevents memory blowups.

### Backend implementation: RSocket-Java + Reactor + Netty

In simple terms: On the JVM, RSocket-Java handles protocol framing and uses Reactor types to represent streams; Netty handles the underlying network I/O.

📄 From the source: You implement business logic in the acceptor; Reactor provides reactive stream types/operators; Netty-based transports carry bytes over WebSockets/TCP.

The blog’s example (reformatted) shows how small the “hello world” can be:

```java
public static void main(String[] args) {
  var server = RSocketServer.create(
      SocketAcceptor.forRequestChannel(s -> Flux.from(s))
  )
  .bind(WebsocketServerTransport.create(8080))
  .block();

  System.out.println("started on " + server.address());
  server.onClose().block();
}
```

🧠 Engineering knowledge: This “echo” acceptor is effectively: whatever payloads arrive on a request-channel stream are re-emitted back to the requester. Reactor’s `Flux` represents an async stream; Netty’s event loop threads execute callbacks.

📄 From the source: If you already have a server stack, you can implement a custom RSocket transport by implementing send/receive of bytes.

### Frontend integration: RxJS vs backpressure

In simple terms: The browser side often uses RxJS Observables, but Observables don’t have demand-based backpressure, so you must choose a policy when integrating with RSocket’s backpressured streams.

📄 From the source: RxJS does not support backpressure; RSocket-JS has Flowable. Canva converts Flowable → Observable to fit their ecosystem, and that conversion defines the backpressure strategy per channel.

**A practical per-channel policy table:**

| Channel type | Overload policy | Why |
|---|---|---|
| Critical user actions (editing) | Fail fast or apply strict buffering limits | Dropping edits can lose user intent; unbounded buffers risk OOM. |
| Non-critical telemetry (analytics) | Buffer briefly then drop | Losing some telemetry is acceptable; protecting UX and stability is more important. |

💭 Assumption / hypothetical: For analytics, you might buffer 1–5 seconds then drop oldest; for edits you might cap at 1–2 seconds then error and force resync.

### Reconnection: exponential backoff + jitter

In simple terms: Clients reconnect, but they do it slowly and randomly to avoid making outages worse.

📄 From the source: Use exponential backoff; add jitter to avoid synchronized reconnect waves.

**Worked example schedule:**

- Attempt 1 after 1s ± 30%
- Attempt 2 after 2s ± 30%
- Attempt 3 after 4s ± 30%

🧠 Engineering knowledge: Jitter can be “full jitter” (random in `[0, base]`) or “equal jitter” (base/2 + random base/2). Either spreads load.

### Observability: defining health for streams

In simple terms: A “request” is not the unit anymore, so you often monitor protocol frames and stream lifecycles.

📄 From the source: “Error rate” is tricky because streams can have many states and many NEXT frames. Clients can unsubscribe, and there are inbound and outbound streams.

📄 From the source: One approximation: \(\text{rate(ERROR)} / \text{rate(ALL - KEEP\_ALIVE)}\).

**Why that metric can help:**

- KEEP_ALIVE frames can be frequent and would drown the signal if included.
- Counting frames is transport-level and does not require application-level interpretation.

📄 From the source: RSocket provides transport interceptors for visibility into connections/frames:

```java
.interceptors(registry -> {
  registry.forConnection(new RSocketConnectionInterceptor());
})
```

📄 From the source: Additional responder interceptors help collect app-level metrics:

```java
.interceptors(registry -> {
  registry.forConnection(new RSocketConnectionInterceptor());
  registry.forResponder(new RSocketResponderInterceptor());
})
```

📄 From the source: RSocket-Java provides Micrometer-based instrumentation.

🧠 Engineering knowledge: In practice, you also want cardinality-safe labels. For example, “route name” is okay; “user id” is not.

### Logging: why MDC breaks under reactive streams

In simple terms: With async/reactive code, work hops threads, so thread-local logging context (MDC) does not automatically follow a stream.

📄 From the source: Channel lifecycle doesn’t match a thread lifecycle; MDC is not applicable by default. Options: manual propagation or Reactor patterns.

**ASCII sketch:**

```
Time →
Thread A: onSubscribe ──┐
                         ├─ onNext (runs on Thread B)
Thread B:               ─┘

Thread-local MDC set on A is missing on B unless you propagate it.
```

### Autoscaling: open connections as a first-class capacity dimension

In simple terms: Even idle connections cost memory, so scaling purely on CPU can miss the real bottleneck.

📄 From the source: Suggest primary autoscaling on open connections and secondary on CPU.

💭 Assumption / hypothetical math:

- Suppose each open WebSocket connection costs ~50–200 KB of memory (buffers, TLS state, session metadata).
- At 100k concurrent connections, that’s ~5–20 GB of memory footprint per gateway fleet *before* counting application caches.

The exact numbers depend on implementation, but the point holds: memory can be the limiter.

**Concrete autoscaling policy sketch (example):**

| Signal | What it captures | Why it helps for streaming gateways |
|---|---|---|
| Open connections | Memory + kernel resources per socket | Idle sockets still consume memory and file descriptors. |
| CPU | Encryption, serialization, routing | Busy streams can saturate cores even with fewer connections. |
| Heap / RSS | Actual memory pressure | Catches buffer growth/leaks beyond “connection count”. |

**Worked example:**

💭 Assumption / hypothetical: keep each gateway under 20k open connections for headroom.

- If `open_connections_per_instance > 20,000` for 5 minutes → scale out.
- Else if `cpu_utilization > 70%` for 5 minutes → scale out.
- Scale in slowly to avoid forcing unnecessary reconnect churn.
```mermaid
flowchart TD
  A["Measure open connections"] --> B{"Over target?"}
  B -->|Yes| S1["Scale out (memory/socket pressure)"]
  B -->|No| C["Measure CPU"]
  C --> D{"Over target?"}
  D -->|Yes| S2["Scale out (compute pressure)"]
  D -->|No| E["Hold / scale in slowly"]
```

### Load balancing: connections vs channels

In simple terms: Distributing user connections is easy with ALB, but distributing channel load to backend instances requires the gateway to be backend-instance aware.

📄 From the source: Two connection types:

- type 1: user ↔ gateway (many)
- type 2: gateway ↔ backend (few)

**Recreated diagram:**

```mermaid
flowchart LR
  ALB["AWS ALB"] --> GW1["Gateway instance 1"]
  ALB --> GW2["Gateway instance 2"]

  U1["User sockets (type 1)"] --> ALB

  GW1 -->|"few connections (type 2)"| BE["Backend service"]
  GW2 -->|"few connections (type 2)"| BE
```

📄 From the source: Conventional LBs are unaware of the streaming protocol; with few long-lived type-2 connections, the gateway may not start using newly scaled backend instances hidden behind an LB.

📄 From the source: Fix: direct gateway↔backend connections + a service registry.

### Service registry + least-loaded routing for long-lived channels

In simple terms: Backends announce themselves; gateways maintain a live set of backend endpoints; new channels go to the least-loaded backend.

📄 From the source: Backends register at startup; gateway listens to updates; round-robin is not great when channels are long-lived; least-loaded is better.

```mermaid
flowchart TD
  SR["Service Registry"]
  BE1["Backend instance A"] -->|"register"| SR
  BE2["Backend instance B"] -->|"register"| SR
  BE3["Backend instance C (new)" ] -->|"register"| SR

  GW["Gateway instance"] -->|"watch updates"| SR
  GW -->|"connect direct"| BE1
  GW -->|"connect direct"| BE2
  GW -->|"connect direct"| BE3

  GW -->|"new channel -> least loaded"| BE3
```

🧠 Engineering knowledge: “Least loaded” needs a load signal. Common signals are active stream count, in-flight demand, CPU, queue depth, or a composite. The blog doesn’t specify the exact metric, so treat it as an implementation choice.

### Deployments: draining long-lived connections

In simple terms: You can’t wait for WebSockets to finish naturally during a deployment; you must actively ask clients to reconnect over time.

📄 From the source: Deregistration delay works for request/response but not long-lived connections. Instead, the application gradually closes connections when being deregistered.

**Recreated control flow:**

```mermaid
sequenceDiagram
  participant LB as Load balancer
  participant EB as EventBridge
  participant L as Lambda (or notifier)
  participant G as Gateway instance
  participant C as Client

  LB-->>EB: Instance scheduled for deregistration
  EB->>L: Emit deregistration event
  L->>G: Notify instance to drain connections
  loop Gradual drain
    G-->>C: Close / GOAWAY-like signal (per connection)
    C->>LB: Reconnect with backoff+jitter
  end
```

🧠 Engineering knowledge: A common trick is to close with a specific close code / reason so the client can distinguish “planned drain” from “random failure” and choose a gentler reconnect path.

## 6. Scaling & performance math

💭 Assumption / hypothetical: Let’s do rough math to make the constraints tangible.

### Connection footprint

Assume:

- 2 million daily active users
- 10% concurrently connected at peak → 200k concurrent WebSockets
- Average memory per connection (socket buffers + TLS + per-conn state): 100 KB

Then memory for connections alone:

\(200{,}000 \times 100\,\text{KB} \approx 20\,\text{GB}\)

That 20 GB is spread across the gateway fleet. If each gateway pod has 2 GB available for connection state, you’d need on the order of 10+ pods just for connection memory headroom (ignoring spikes and other allocations).

### CPU vs memory bottleneck

- If most sockets are idle: CPU may be low, but memory is high.
- If a subset is chatty: CPU can spike from serialization, routing, encryption, and context switching.

📄 From the source: This is why primary autoscaling on open connections, secondary on CPU, is recommended.

### Backpressure as a “queue bound”

Without backpressure, a single failing backend can create an unbounded queue at:

- client side
- gateway side
- backend side

With per-stream backpressure, the queue is bounded by the demand windows.

💭 Assumption / hypothetical: If each stream allows at most 200 in-flight messages of 1 KB each, that’s 200 KB bounded per stream, rather than “unbounded until OOM”.

### 10x / 100x considerations

- **10x connections:** memory becomes the first crisis; you need more efficient per-connection state and careful buffer sizing.
- **100x connections:** even file descriptors and kernel limits become central; connection admission control and regional sharding become mandatory.

🧠 Engineering knowledge: The blog mentions “open files” limits and server configuration; at very large scales you often must tune OS limits (ulimits), TCP settings, and keepalive behavior.

## 7. Design decisions & alternatives

### Why RSocket over “raw WebSocket + custom protocol”

| Option | Pros | Cons |
|---|---|---|
| Raw WebSocket + custom multiplexing | Max control, minimal dependencies | You must design framing, stream lifecycle, flow control, backpressure, compatibility, instrumentation. |
| SSE + separate request APIs | Simple server push | Not bidirectional; still need client→server transport and more state. |
| gRPC streaming (HTTP/2) | Strong tooling, streaming semantics | Browser support is harder (gRPC-web), and multiplexing semantics differ; backpressure model varies by implementation. |
| **RSocket** (chosen) | Built-in multi-stream framing, lifecycle, per-stream backpressure, existing JVM + JS libs | Requires adopting RSocket libraries and understanding reactive semantics end-to-end. |

📄 From the source: They valued multiplexing and independent per-stream backpressure to minimize blast radius.

### Gateway vs “each service owns its own socket”

| Design | When it works | When it breaks |
|---|---|---|
| Per-service WebSocket endpoints | Few services, small scale | Many services; too many sockets per user; duplicated auth/tracing logic. |
| **Central gateway** (chosen) | Many services, large scale | Gateway becomes a critical tier; must be resilient and well-instrumented. |

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Editing backend down | Spike in ERROR frames for that route, stalled demand | Editing stream stalls; other streams should continue | Backpressure stops sending; show UI degraded state; retry/reconnect stream | Per-stream backpressure, isolation, health checks |
| Gateway instance crash | Connection drops, reconnect attempts | Clients lose all streams on that connection | Client reconnect with backoff + jitter | HA gateway fleet, graceful shutdown hooks |
| Reconnect storm after outage | Rapid connection rate, ALB/gateway saturation | Prolonged outage, high latency | Enforce jitter, backoff; rate-limit accepts | Jittered backoff defaults, circuit breaking at edge |
| Memory pressure on gateways | OOM kills, rising RSS | Connection drops, cascading reconnects | Autoscale on connections, shed load | Right-size pods, tune buffers, connection caps |
| Observability blind spot | Missing per-stream metrics, noisy error-rate | Slow incident triage | Add interceptors/metrics | Transport + responder instrumentation |
| Logging correlation breaks | Logs missing request/channel ids | Hard debugging of long-lived channels | Use Reactor MDC propagation pattern | Standard logging context propagation |
| Backend scale-out not used | New backend instances idle | Hot backends stay hot | Service registry + direct connect | Avoid hiding long-lived type-2 behind LB |
| Bad routing algorithm | Old instances overloaded, new underused | Latency and errors | Switch to least-loaded for new channels | Channel-aware routing metrics |
| Deployment drains too slowly | Old connections persist | Mixed versions, slow rollout | App closes connections gradually | Drain protocol + event-driven deregistration |

## 9. Critical evaluation

- **Strengths**:
  - 📄 From the source: Per-stream backpressure is an elegant, immediate containment mechanism.
  - 📄 From the source: A single gateway connection per user limits connection explosion.
  - 🧠 Engineering knowledge: Protocol-level framing + stream IDs makes debugging and instrumentation more principled than ad-hoc multiplexing.

- **Weaknesses / risks**:
  - 🧠 Engineering knowledge: The gateway becomes a high-blast-radius component; its own overload behavior must be extremely robust.
  - 🧠 Engineering knowledge: Frontend backpressure mismatch (Flowable → Observable) can reintroduce buffering risk if policies aren’t strict.
  - 🧠 Engineering knowledge: Direct gateway→backend connections shift complexity into service discovery, endpoint health, and connection management.

- **Hidden assumptions**:
  - 📄 From the source: “Least loaded” requires a good load metric, but the blog doesn’t specify one.
  - 🧠 Engineering knowledge: Ordering guarantees matter for collaboration. RSocket assumes underlying transport ordering properties; you must ensure your infrastructure preserves them.

- **Potential improvements** (hypothetical):
  - 💭 Assumption / hypothetical: Add per-route admission control and per-user quotas at the gateway.
  - 💭 Assumption / hypothetical: Implement “fast resync” if an edit stream errors (fetch latest document state then resume streaming).

## 10. Interview angle (Staff / Principal)

### How to present this design

- Start with the product requirement: “millions of users, server push, low latency, multi-service real-time APIs”.
- Show why naive approaches fail (polling, SSE, per-service WebSocket explosion).
- Introduce the gateway + application protocol choice.
- Emphasize reliability: per-stream backpressure isolates failures.
- Close with operations: metrics/logging, autoscaling, deployment draining.

### Follow-up questions (with model answers)

**Q1: Why is per-stream backpressure better than a global connection-level throttle?**

A: Per-stream backpressure limits only the failing/slow service’s stream. A global throttle would stall unrelated features (e.g., presentations) and increase blast radius.

**Q2: If RxJS doesn’t support backpressure, how do you prevent client memory blowups?**

A: Define explicit policies at the Flowable→Observable boundary: bounded buffers with drop policies for non-critical streams, and fail-fast with resync for critical streams.

**Q3: Why can’t you just put backends behind a normal load balancer?**

A: With few long-lived gateway→backend connections, the gateway won’t establish new connections to new instances, so the LB can’t redistribute load. Channel-aware routing requires the gateway to connect directly to instances and decide per-channel placement.

**Q4: What’s the key metric to autoscale the gateway?**

A: Open connections (memory footprint) as the primary driver, CPU as a secondary driver. Streaming workloads can be memory-bound even when idle.

**Q5: How do you deploy gateways without reconnect storms?**

A: Don’t rely solely on LB deregistration delay. Have the app gradually close existing connections during drain, and have clients reconnect with exponential backoff and jitter.

**Q6: How would you define “error rate” for streaming?**

A: Use protocol-level counts: ERROR frames over total frames excluding KEEP_ALIVE, plus directional metrics (inbound/outbound) and unsubscribe rates.

### Common mistakes

- Treating streaming like request/response (wrong unit of work, wrong metrics).
- Ignoring memory-per-connection and scaling only on CPU.
- Assuming round-robin works for long-lived streams.
- Designing reconnection without jitter (thundering herd).

## 11. Key insights & reusable patterns

- **Gateway + multiplexed streams** is a scalable way to offer many real-time APIs without multiplying sockets per user.
- **Backpressure is queue management**: it’s primarily about bounding work-in-flight to prevent cascades.
- **Streaming observability needs protocol awareness**: frame-level metrics can be the “ground truth”.
- **Long-lived connections change everything**: autoscaling, load balancing, deployments, logging context.

## 12. Common misconceptions

- “WebSockets automatically solve real-time at scale.” They solve transport, not multi-service multiplexing, flow control, or operations.
- “Backpressure is only about performance.” It is also a reliability primitive that limits blast radius.
- “You can deploy streaming services like HTTP services.” Long-lived connections require application-level draining.

## 13. Revision cheat sheet

- **Goal**: server push + bidirectional messaging for collaboration.
- **Shape**: one client WebSocket → gateway → many backend streams.
- **Core mechanism**: RSocket frames + stream IDs + per-stream backpressure.
- **Client reconnection**: exponential backoff + jitter.
- **Metrics**: frame-based health, e.g. rate(ERROR)/rate(ALL-KEEP_ALIVE).
- **Scaling**: open connections (memory) first, CPU second.
- **LB**: ALB for user sockets; service registry + least-loaded for backend channel routing.
- **Deploy**: actively drain, don’t wait for sockets to die.

## 14. Self-test questions

1) Why does “one WebSocket per backend service” become a scaling problem?

<details><summary>Answer</summary>
It multiplies concurrent connections (and memory, file descriptors, TLS/session state) per user, and duplicates gateway-like responsibilities across services.
</details>

2) What’s the difference between transport protocol and application protocol in this context?

<details><summary>Answer</summary>
Transport (WebSocket) moves bytes. Application protocol (RSocket) defines streams, framing, routing/lifecycle semantics, and backpressure behavior within that connection.
</details>

3) How does per-stream backpressure reduce blast radius?

<details><summary>Answer</summary>
A slow backend stops requesting demand only for its stream, so only that stream stalls. Other streams continue because their demand windows are independent.
</details>

4) Why is RxJS’s lack of backpressure significant for RSocket clients?

<details><summary>Answer</summary>
Without demand-based flow control, Observables can buffer unboundedly under overload. You must impose explicit policies when bridging from backpressured Flowables.
</details>

5) Why might round-robin routing be bad for long-lived channels?

<details><summary>Answer</summary>
Existing instances may already have many channels. Round-robin keeps assigning new channels to old overloaded instances; least-loaded better directs new channels to newer/less loaded instances.
</details>

6) Why doesn’t LB deregistration delay solve streaming deployments?

<details><summary>Answer</summary>
Because WebSocket connections are long-lived and don’t naturally complete soon; they can persist well past the deregistration window unless the application actively drains them.
</details>

7) What’s a reasonable proxy metric for streaming “error rate” from the blog?

<details><summary>Answer</summary>
Count ERROR frames divided by all frames excluding KEEP_ALIVE: rate(ERROR)/rate(ALL-KEEP_ALIVE).
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Intro | Request/response hits limits; real-time needs server push; many active connections | 📰 intro; §2 |
| Real-time interactions | Define soft real-time; Alice/Bob collaborative edit example; faster updates reduce conflicts | 📰 “Real-time interactions”; §4 running example |
| Application → Transport Protocol | Long polling latency/state issues; SSE unidirectional; WebSockets bidirectional but per-service sockets don’t scale | 📰 Transport protocol choice; §5 “Transport choice” |
| Application → WebSocket Gateway | Need single connection; gateway does authn/authz/tracing; forwards to backends | 📰 gateway; §5 “WebSocket Gateway” |
| Application → Multiplexing | Gateway must multiplex/demux channels to multiple backends within one connection | 📰 multiplexing; §3 diagram; §5 multiplexing diagram |
| Application → RSocket choice | WebSocket isn’t application protocol; choose RSocket | 📰 “Why RSocket”; §5 “Why RSocket” |
| RSocket details | Frames with stream ID/type/payload; transport agnostic; ordering properties | 📰 “What RSocket adds”; §5 “RSocket frames” |
| Backpressure concept | Per-stream backpressure via Reactive Streams; server requests messages | 📰 backpressure; §1 prereq; §5 backpressure |
| Outage without backpressure | Failing Editing builds backlog and can bring down system | 📰 backpressure motivation; §5 failure isolation diagram |
| Blast radius mitigation | Backpressure isolates one backend; unlike circuit breaker thresholds | 📰 comparison; §5 backpressure discussion |
| Backend APIs | JVM; RSocket-Java; acceptor + Reactor; Netty transports; echo example; custom transport possible | 📰 Backend APIs; §5 backend implementation |
| Frontend APIs | RxJS common but no backpressure; RSocket-JS Flowable; conversion to Observable; define strategy per channel | 📰 Frontend APIs; §5 frontend integration |
| Reconnection | Gateway can disappear; exponential backoff and jitter to avoid storms | 📰 Reconnection; §1 prereq; §5 reconnection |
| Infrastructure intro | Shift from application to infrastructure concerns | 📰 Infrastructure challenges |
| Observability | Streaming observability harder; “error rate” not straightforward; two directions; unsubscribes | 📰 Observability; §5 observability |
| Proposed metric | rate(ERROR)/rate(ALL-KEEP_ALIVE) | 📰 Observability; §5 observability |
| Instrumentation | Transport interceptor and responder interceptor; Micrometer support | 📰 Observability; §5 observability |
| Logs | MDC not applicable; manual propagation or Reactor pattern | 📰 Logs; §5 logging |
| Autoscaling | CPU isn’t enough; open connections consume memory; scale on connections then CPU | 📰 Autoscaling; §5 autoscaling; §6 math |
| Load balancing | Type1 (user) vs type2 (backend) connections; ALB works for type1 | 📰 Load balancing; §5 connections vs channels |
| Channel LB problem | LBs unaware of app protocol; few type2 conns means new backends might not get traffic | 📰 Load balancing; §5 channel LB |
| Service registry | Needed for direct connect; gateways listen to registry | 📰 Service registry; §5 registry diagram |
| Round robin vs least loaded | Round robin poor for long-lived channels; least-loaded better | 📰 Load balancing; §5 least-loaded |
| Deployments | Redeployments can spike; LB deregistration delay doesn’t drain long-lived conns | 📰 Deployments; §5 deployments |
| Drain approach | Use deregistration events (EventBridge) to notify app to gradually close conns | 📰 Deployments; §5 drain sequence |
| Conclusion | Streaming differs from request/response; complexity but big UX benefits | 📰 Conclusion; §11 |

## References

- RSocket protocol: `https://rsocket.io/`
- Reactive Streams specification: `https://www.reactive-streams.org/`
- Project Reactor: `https://projectreactor.io/`
- Netty: `https://netty.io/`
- Micrometer: `https://micrometer.io/`
- RxJS: `https://rxjs.dev/`
- AWS ALB: `https://docs.aws.amazon.com/elasticloadbalancing/latest/application/introduction.html`
- AWS EventBridge: `https://docs.aws.amazon.com/eventbridge/latest/userguide/what-is-amazon-eventbridge.html`
