# Uber’s Push Platform (RAMEN) on gRPC — Explained
> **Source:** [Uber’s Real-Time Push Platform](https://www.uber.com/us/en/blog/real-time-push-platform/) · Uber · December 18, 2020 · [Uber’s Next Gen Push Platform on gRPC](https://www.uber.com/en-IN/blog/ubers-next-gen-push-platform-on-grpc/) · Uber · August 16, 2022
> **Concept:** 13-notifications
> **Related sources used:** none
> **Access notes:** none
> **Reading time:** ~55 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

### 📰 Part 1 (2020): replacing polling with RAMEN

📄 From the source: Uber’s apps need real-time updates during a trip (pickup ETA, route line, nearby drivers). Historically, they achieved “real-time” by **polling**: the apps repeatedly call backend APIs every few seconds to check whether something changed.

📄 From the source: Polling became a major problem:
- At one point, **80% of requests** to Uber’s backend API gateway were polling calls.
- It drove server load and made the system fragile (a bug in polling frequency could overload the backend).
- It drained battery and worsened user experience, especially on unreliable or slow networks (2G/3G, spotty coverage).
- It made the API surface messy: many features overloaded the same endpoints; cold start was painful because many APIs raced in parallel before the UI could render.

📄 From the source: Uber decided they needed a platform that lets the **server push** updates to the app “on demand,” and they built a push messaging system named **RAMEN** (Real-time Asynchronous Messaging Network).

📄 From the source: RAMEN’s push platform is described as a pipeline with three big responsibilities:
- **When to push?** Decide when something changed enough to warrant a push.
- **What to push?** Build the correct payload for the user/device/context.
- **How to deliver?** Reliably deliver payloads to millions of devices over mobile networks.

📄 From the source: The “when to push” decision is handled by a microservice called **Fireball**. Fireball listens to many event types (user actions, timers, backend events, geo events). For a triggering event, it decides which users need updates and then calls the API gateway to generate payloads.

📄 From the source: The “what to push” work happens in Uber’s **API gateway**. Importantly, Uber wanted migration to be easy: the same business logic used for “pull” responses (mobile app calls an API) should also be usable for “push” payloads (Fireball calls the gateway). They split endpoints conceptually into:
- **Pull APIs**: called from mobile devices for standard HTTP operations.
- **Push APIs**: called by Fireball; they reuse pull API logic but add a “push middleware” that forwards a response to RAMEN for delivery.

📄 From the source: Each push payload has metadata/controls that help efficiency and reliability:
- **Priority buckets** (High/Medium/Low) to decide what is sent first and what gets stronger retries.
- **TTL** (time-to-live) from “a few seconds” up to “30 minutes,” after which undelivered messages expire.
- **Deduplication**: for many use cases, sending only the most recent message of a type is enough, reducing transfer volume.

📄 From the source: The “delivery” part is RAMEN’s most distinctive piece: it maintains **persistent connections** to mobile apps globally and provides **at-least-once** delivery (messages are retried; duplicates are possible).

📄 From the source: In 2015, Uber chose **Server-Sent Events (SSE)** over HTTP/1.1 because it was simple, workable with their HTTP + JSON stack, and reasonable for mobile SDK support at the time.

📄 From the source: SSE is **unidirectional** (server → client only). To make it reliable, Uber layered an application protocol on top:
- The client opens a persistent SSE connection: `/ramen/receive?seq=0` at the start of a session.
- The server streams pending messages in **descending priority**, tagging each with an increasing **sequence number**.
- If delivery breaks, the client reconnects with the largest seq it observed (e.g., `seq=2`), which implies message `seq=3` was not delivered; the server resends from that point.
- The server sends a tiny **heartbeat every 4 seconds**; if the client sees nothing for **7 seconds**, it reconnects.
- Separately, the app also calls `/ramen/ack?seq=N` every **30 seconds** to let the server flush older stored messages (helping memory/storage).

📄 From the source: RAMEN also stores **device context** (locale, OS, app version, etc.) and exposes it so Fireball can build device-appropriate pushes. Messages are stored in memory and backed by persistent storage so they can be retried until TTL expires.

📄 From the source: Implementation evolved:
- **First generation**: Node.js + Uber’s “Ringpop” (consistent hashing / decentralized sharding) + Redis persistence.
- As it scaled, Ringpop’s gossip membership convergence got worse with larger rings; Node.js single-threaded event-loop lag could delay membership convergence, causing topology inconsistency and message loss/timeouts.
- **2017 reboot**: moved to Netty, ZooKeeper, Helix, Redis, Cassandra; the main delivery service became **Streamgate** (Netty-based, holds connections, messages, storage) and the routing front-end became **StreamgateFE** (Helix spectator + reverse proxy). A **five-node Helix Controller** cluster manages sharding partitions and rebalances when nodes change.

📄 From the source: Scale numbers reported:
- At peak in the early phase: **70,000 QPS** push messages/sec, **600,000 concurrent** streaming connections.
- Later operation: **99.99% server-side reliability**, **>1.5M concurrent connections**, **>250,000 messages/sec**, supporting “more than ten” app types across iOS/Android/Web.

📄 From the source: By late 2019, Uber started work on a “next generation” protocol to improve reliability, especially:
- **Loss/delay of acknowledgements** (acks only every 30 seconds or reconnect).
- **Connection stability variability** across polyglot clients.
- **Transport limitations**: SSE can’t do easy bidirectional transfers; it’s text-based (binary requires encoding like base64, inflating payloads).

📄 From the source: They chose **gRPC** for the next protocol iteration because it’s standardized across languages, supports many RPC styles including streaming, and can interoperate with **QUIC/HTTP3**.

### 📰 Part 2 (2022): migrating from SSE to gRPC streaming

📄 From the source: This post zooms into how Uber migrated RAMEN from **SSE over HTTP/1.1** to **gRPC bidirectional streaming**, and (on mobile) to **QUIC/HTTP3** via transports like Cronet. It discusses the architecture changes, client changes, challenges, results, and lessons.

📄 From the source: They start by recapping the SSE setup:
- Client opens `/ramen/receive` SSE stream and keeps it persistent.
- Server streams messages “as generated.”
- Client module notifies feature-team consumers.
- Server heartbeat every **4 seconds**, client reconnect if nothing for **7 seconds**.
- Acks batched via `/ramen/ack` every **30 seconds**.
- Server side: Streamgate (Netty, message logic + storage using Redis and Cassandra), StreamgateFE (Helix spectator reverse proxy using ZooKeeper topology), Helix Controller (5-node), plus ack endpoint.

📄 From the source: They list specific SSE limitations they wanted to fix:
- **Reliability/ack delay**: message delivery state is unknown for up to 30 seconds. Some critical messages (e.g., driver offers) are valid for ~30 seconds, so delayed visibility prevents fast resends.
- **Bidirectional streaming over HTTP/1.1** is awkward: you’d need two separate uni-directional connections, doubling infra connections and creating race conditions (different DCs, one connected and the other not). Per-message ack HTTP calls waste uplink due to headers.
- **Heartbeats share the same stream** as messages → can suffer head-of-line blocking: a large message on a slow network can delay heartbeats, causing false disconnects.
- **Text-based protocol**: they send escaped JSON, making binary payloads inefficient.
- **QUIC/HTTP3 benefits** weren’t leveraged by gateway services because QUIC terminated at the edge; gateways weren’t “state-aware” enough to take advantage.
- **Polyglot client complexity**: custom SSE parsing across languages/platforms; hard to evolve features like flow control, payload optimizations, better visibility.

📄 From the source: Why gRPC helped:
- **Bidirectional streaming** lets the client send acks on the same stream instantly (no extra connections or per-message HTTP calls).
- **Real-time acks** enable measuring per-message RTT and better reasoning about network conditions; and the backend can reduce message-queue memory footprint by evicting acknowledged messages earlier.
- **QUIC/HTTP3** reduces head-of-line blocking compared to HTTP/2; Uber previously saw **10–30% improvement** in tail latencies for HTTPS traffic using QUIC experiments and wanted those benefits for RAMEN.
- **Cronet transport** can reuse the QUIC session from other real-time traffic, reducing “first message” latency.
- **Tooling and standardized clients** simplify long-term evolution and performance monitoring.

📄 From the source: They defined a proto3 Protobuf schema with a single bidirectional endpoint:
- **Request** (client → server) includes: `SeqID` bookkeeping; message acks; feature acks (from feature-team plugins); and control messages (terminate connection, and future flow control/prioritization).
- **Response** (server → client) is generic: it can be a RAMEN message, control message, or heartbeat.
- Heartbeats move to **every 5 seconds** in the gRPC protocol described here.

📄 From the source: Backend changes (key theme: “facade change”):
- They kept **Streamgate** as the backend runtime for gRPC connections because it already has in-memory caches of messages/mailboxes for performance and “fail-open.” A separate runtime would double per-user load and risk inconsistencies.
- Internal logic stayed the same (message storage, orchestration, connection lifecycle, flow control). gRPC server uses Netty too, so they could keep byte buffers.

📄 From the source: StreamgateFE changes:
- StreamgateFE routes requests to the correct Streamgate shard (by userID) based on Helix topology.
- To proxy gRPC seamlessly, they **separated frontend runtimes** and introduced a new gRPC runtime: `StreamgateFE-gRPC`.
- They used an implementation they call **GRPCproxy** to proxy streaming and unary gRPC to the right Streamgate instance with **sticky routing** via Helix.
- They manage **one gRPC channel per Streamgate host**, and both streaming and unary RPCs share it; they assumed mixing streaming and unary on one channel would work and reported it worked well for them.

📄 From the source: Mobile client changes:
- They preserved public interfaces for RAMEN consumers (feature teams) to reduce migration burden.
- They built a compatibility layer that talks to the new RAMEN gRPC client, parses messages, and delivers them to existing consumers.
- Connection management required robust reconnect handling with heartbeats, disconnect control messages, and exponential backoff.

📄 From the source: Mobile networking stack changes:
- SSE used OkHttp (Android) and iOS networking libs with interceptors for failover/redirect, headers + OAuth token enrichment, and network monitoring.
- They redesigned the stack for gRPC while keeping the same capabilities:
  - **Failover/redirect** handling.
  - **Headers + OAuth** interceptors.
  - **Network monitoring**: end-to-end latency, connection creation time, TLS time, DNS lookup time, status code, network errors, request path.

📄 From the source: Key learnings from rollout:
- **Concurrency**: `streamObserver.onNext` isn’t thread-safe; they had to synchronize writes.
- **Flow control**: they wrapped `streamObserver` with `ServerCallStreamObserver` to block client→server messages until initial bootstrap completes (don’t accept acks before connection init is complete).
- **Graceful shutdown**: had to cancel active stream observers on shutdown; built a wrapper and tracked handlers in a map.
- **Missing callbacks**: sometimes they didn’t receive client termination callbacks; timer tasks (heartbeats) could run forever → high CPU/memory. Mitigation: check “stream writable” before writing; cancel tasks that keep trying to write.
- **Payload compression**: they saw high heartbeat-timeout rates. Root cause: some RAMEN payloads were **>1MB**; on Edge/3G it took **20–50 seconds** to download a full message, blocking heartbeats. Backend hadn’t enabled compression; after enabling **gzip**, it took **~5 seconds** to download those huge payloads in their experiment.
- **Fallback**: they invested in fast fallback from gRPC back to SSE; during rollouts it helped mitigate major outages. The fallback layer detects connectivity failures in the gRPC stack and switches quickly to SSE.

📄 From the source: Results after full rollout:
- Rolled out worldwide across Rider, Driver, and Eats on iOS and Android.
- **gRPC connect latency (p95)** improved by **at least 45%**.
- Push success rates increased by **at least 1–2%** across apps; average messages sent per session improved.
- Real-time acks improved RTT visibility and enabled opportunities to use bandwidth more judiciously.
- Consistent cross-client implementation reduces “misses and outages” risk going forward.

📄 From the source: Alternatives they considered:
- Implement HTTP/2 bidirectional streaming directly (custom implementation): would be too costly and hard to keep consistent across languages—“reinventing gRPC.”
- Reactive streams/sockets: less mature / less active; gRPC had stronger performance focus and tooling; Uber was moving to gRPC elsewhere.

📄 From the source: Future vision:
- Today: Thrift contracts + JSON payloads on the wire (even though transport is gRPC). They plan an intermediate step of **binary encoding** while keeping Thrift contracts, then eventually reaching protobuf encoding and proto contracts.
- gRPC still has head-of-line blocking *within a single stream* when large messages clog the pipe; they plan to experiment with **multiple streams**, **flow control**, and **application-level prioritization**, since HTTP/2 priority isn’t widely implemented (including gRPC-Java).

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Polling | Mobile apps repeatedly calling APIs to learn “did anything change,” often every few seconds. |
| Push messaging | Server sends updates to the app as soon as state changes, rather than waiting for polling. |
| Real-time (app UX) | “Fast enough that the UI looks live,” e.g., driver offers, ETAs, route progress. |
| RAMEN | Uber’s Real-time Asynchronous Messaging Network for delivering app updates. |
| Fireball | Service that decides **when** to push and for **which users**, based on event triggers and config. |
| Trigger | An event (user action, timer, backend bus event, geo event) that can cause a push. |
| API gateway | Uber’s front door for backend APIs; here, also used to generate push payloads. |
| Pull API | Endpoint called directly from mobile clients to fetch state (classic HTTP request/response). |
| Push API | Gateway endpoint called by Fireball that reuses pull logic and forwards the response to RAMEN. |
| Push middleware | Gateway layer that intercepts a response and emits it into the push delivery system. |
| Payload | The data the app needs to render or update UI (offer, ETA, route, nearby drivers, etc.). |
| Priority buckets | High/Medium/Low message classes used to order delivery and tune reliability behavior. |
| TTL (time-to-live) | How long RAMEN will keep retrying delivery before expiring a message. |
| Deduplication | Replacing multiple messages of the same type with the newest one to reduce bandwidth. |
| At-least-once delivery | Delivery guarantee where a message may be retried, so duplicates can occur. |
| SSE (Server-Sent Events) | HTTP/1.1 text/event-stream from server to client; streaming but unidirectional. |
| Unidirectional streaming | Data flows only one way per stream, e.g., SSE server→client. |
| Bidirectional streaming | Both sides stream messages on the same logical connection (gRPC streaming RPC). |
| `/ramen/receive` | RAMEN SSE endpoint used by the client to open the event stream. |
| `/ramen/ack` | Separate endpoint for batched acknowledgements in the SSE protocol. |
| Sequence number / SeqID | Monotonic per-connection sequence used to resume, detect gaps, and ack delivery. |
| Heartbeat | Small periodic message proving the connection is alive (4s in SSE, 5s in gRPC here). |
| Head-of-line blocking | A large/slow message delaying later messages (e.g., heartbeats) on the same stream. |
| QUIC | UDP-based transport underpinning HTTP/3; designed to reduce HOL and improve mobility behavior. |
| HTTP/3 | HTTP mapped onto QUIC; supports multiplexed streams without TCP HOL at transport layer. |
| HTTP/2 | Multiplexed streams over TCP; improves over HTTP/1.1 but still suffers TCP HOL. |
| Cronet | Chromium network stack used as a client transport that can support QUIC/HTTP/3. |
| Netty | High-performance Java networking framework used by Streamgate and gRPC server implementation. |
| Streamgate | RAMEN backend service that holds client connections and delivers messages; sharded by userID. |
| Mailbox | Per-user/per-connection in-memory queue/cache of pending messages in Streamgate. |
| Redis | Used as a cache layer (in front of Cassandra) to reduce thundering herd / hot reads. |
| Apache Cassandra | Durable, replicated storage backing message persistence and multi-region needs. |
| Ringpop | Uber’s earlier decentralized sharding framework using gossip membership. |
| Gossip membership | Nodes exchange membership state to converge; convergence time grows with cluster size. |
| ZooKeeper | Coordination service used for topology state, failure detection, and Helix backing store. |
| Apache Helix | Cluster management on top of ZooKeeper; manages partitions, rebalancing, roles. |
| Helix Controller | Process that computes topology changes and re-allocates partitions (5-node cluster here). |
| Spectator (Helix) | Component that watches topology changes (StreamgateFE) and routes accordingly. |
| Reverse proxy | Frontend routing service that forwards requests to the right backend shard. |
| gRPC channel | Long-lived client-side connection construct; here, one per Streamgate host. |
| Unary RPC | Single request/response call (non-streaming) over gRPC. |
| `StreamObserver` | gRPC Java callback-style API for streaming messages; `onNext` is not thread-safe. |
| `ServerCallStreamObserver` | gRPC API with richer control (flow control, readiness/writability signals). |
| Exponential backoff | Reconnect strategy that increases delay after failures to avoid overload. |
| Gzip compression | Payload compression that reduced >1MB payload download time (20–50s to ~5s in experiment). |
| Fallback mechanism | Client-side ability to switch from gRPC back to SSE quickly during failures/outages. |
| Push success rate | Fraction of intended pushes that successfully reach clients (improved 1–2% minimum). |
| p95 connect latency | 95th-percentile time to establish the RAMEN connection (improved ≥45% minimum). |

## TL;DR (5 bullets max)

- **RAMEN replaced polling** (which hit **80%** of gateway traffic) with a persistent streaming connection plus sequence numbers, heartbeats, and retries for **at-least-once** delivery.
- **SSE worked** and scaled to **>1.5M concurrent connections** and **>250k messages/sec**, but its **uni-directional, text-based** nature and **30s ack delay** limited reliability and evolution.
- **gRPC bidirectional streaming** moved acks onto the same stream in real time, improved visibility (RTT), and enabled more consistent polyglot clients and better tooling.
- **Mobile networking reality dominated rollout**: huge payloads (>1MB) blocked heartbeats until gzip compression was enabled; robust fallback to SSE reduced outage risk.
- **Measured wins**: worldwide rollout across apps with **≥45% p95 connect-latency improvement** and **≥1–2% push success-rate improvement**.

## 1. Prerequisites — concepts you need first

### Polling vs push (why streaming exists at all)
**What it is:** Polling is “ask every N seconds.” Push is “server tells you when it changes.”
**Why it matters here:** RAMEN exists mainly because polling dominated traffic and hurt UX on cold start and weak networks.
**How it works (tiny example):** 💭 If a driver app polls `/offers` every 3s for 1 hour, that’s \(3600/3 = 1200\) requests from one device. With push, it can hold 1 connection and only receive offers when they exist.

### SSE (Server-Sent Events) and why it’s unidirectional
**What it is:** SSE is an HTTP/1.1 response (`text/event-stream`) that stays open and streams server→client events.
**Why it matters here:** RAMEN’s first protocol layered reliability on SSE but had to bolt on a separate ack channel.
**How it works (tiny example):** The app requests `/ramen/receive?seq=0` once, then reads newline-delimited events forever until disconnect.

### Sequence numbers + resumable streams (how RAMEN makes SSE “reliable”)
**What it is:** Tag each message with an increasing seq; reconnect with “last seen seq” to resume.
**Why it matters here:** It’s the core trick enabling at-least-once delivery without per-message HTTP calls.
**How it works (tiny example):** Server sends seq 1,2,3. Client saw up to 2, then disconnects. Client reconnects with `seq=2`. Server resends from 3.

### gRPC bidirectional streaming (what changes vs SSE)
**What it is:** A streaming RPC where both client and server can send a stream of messages on one logical call.
**Why it matters here:** It allows real-time acks and control messages on the reverse stream without extra connections.
**How it works (tiny example):** Server streams `PushMessage` responses; client streams `Ack` requests back immediately after processing.

### QUIC/HTTP3 and head-of-line blocking (what it does and doesn’t solve)
**What it is:** QUIC (HTTP/3) runs over UDP and multiplexes streams without TCP’s transport-level HOL.
**Why it matters here:** Uber wanted better tail latency and fewer false disconnects, but large app messages can still block within an app-level stream.
**How it works (tiny example):** With TCP, a lost packet can stall all streams. With QUIC, loss on one stream doesn’t necessarily stall others—*but* a single gRPC stream that carries both heartbeats and huge messages can still be blocked by large message transfer.

### Sharding + routing for long-lived connections (why StreamgateFE exists)
**What it is:** For persistent connections, you need stable mapping from userID → backend host, and a way to change it on failures/rebalances.
**Why it matters here:** RAMEN routes each user’s connection to the right Streamgate shard and must react to topology changes quickly.
**How it works (tiny example):** A Helix-managed partition assignment maps `userUUID` to `Streamgate-42`; StreamgateFE proxies the incoming connection to that host and updates routing when Helix rebalances.

## 2. The problem

📄 From the source: The system had to satisfy both product and platform constraints:
- **Functional requirements**
  - Keep many app surfaces updated in real time (offers, ETAs, route, nearby drivers).
  - Support many “lines of business” and many app types across iOS/Android/Web.
  - Preserve a developer-friendly programming model so feature teams can adopt it quickly.
- **Non-functional requirements**
  - Reliability under variable mobile networks; at-least-once delivery.
  - Wire efficiency (global markets, driver data costs).
  - Low tail latency for “time-sensitive” experiences (e.g., driver offers).
  - Operability at huge scale (millions of connections, hundreds of thousands of messages/sec).

📄 From the source: The previous architecture relied heavily on polling, which became unsustainable (traffic, UX, battery, cold start, API complexity).

📄 From the source: After building RAMEN on SSE and scaling it successfully, Uber still faced protocol-level limitations:
- **Ack latency** up to 30s (plus ack loss) made delivery state uncertain.
- **Uni-directional streaming** forced awkward ack patterns and made “bi-di” evolution expensive.
- **Heartbeats** could be blocked by large messages on the same stream.
- **Text-based payloads** prevented efficient binary transfer.
- **Client complexity** grew across polyglot implementations, slowing iteration and risking inconsistency.

📄 From the source: Uber needed a protocol/runtime shift that improved ack reliability, enabled richer control, standardized clients, and better leveraged modern transport (QUIC/HTTP3).

## 3. The solution at a glance

```mermaid
flowchart LR
  subgraph Triggering["When to push"]
    FB["Fireball\n(config-driven trigger engine)"]
  end

  subgraph Payload["What to push"]
    GW["API gateway\n(pull logic + push middleware)"]
  end

  subgraph Delivery["How to deliver (RAMEN)"]
    FE["StreamgateFE\n(Helix spectator + proxy)\nHTTP runtime + gRPC runtime"]
    SG["Streamgate\n(Netty, connection + mailbox)\nSSE facade + gRPC facade"]
    R["Redis cache"]
    C["Cassandra durable store"]
    ZK["ZooKeeper"]
    HX["Helix controllers\n(5 nodes)"]
  end

  subgraph Clients["Clients"]
    APP["Mobile app\n(Rider/Driver/Eats)\nRAMEN module"]
    CONS["Feature modules\n(consumers of RAMEN messages)"]
  end

  FB -->|"calls Push APIs"| GW
  GW -->|"emit payloads"| FE
  FE -->|"sticky route by userID"| SG
  SG <--> R
  SG <--> C
  HX --> ZK
  FE -->|"watch topology"| ZK

  APP <-->|"gRPC bi-di stream\n(QUIC/HTTP3 via Cronet where available)"| FE
  APP --> CONS
```

📄 From the source: Uber kept the same “backend brain” (Streamgate + Helix topology + Redis/Cassandra) and changed the **protocol facade** from SSE to gRPC, adding a dedicated StreamgateFE gRPC runtime to proxy streaming/unary calls while preserving sticky routing.

## 4. How it works — step by step

We’ll trace one running example end-to-end.

### Running example: a time-sensitive driver offer

💭 Assumption / hypothetical: A driver offer message has TTL = 30 seconds and is “High priority.” If delivery fails, Uber wants to detect it quickly enough to retry or select a different driver before TTL expires.

#### Step-by-step flow (from event to UI)

1. 📄 From the source: A backend event occurs (e.g., “trip offer created”).
2. 📄 From the source: **Fireball** receives the trigger and, using configuration, decides which users need a push (driver + possibly rider).
3. 📄 From the source: Fireball calls the **API gateway** Push API, including device context (locale, OS, app version) so the response is properly shaped/localized.
4. 📄 From the source: The gateway produces the response payload and the push middleware forwards it to RAMEN.
5. 📄 From the source: **StreamgateFE** uses Helix/ZooKeeper topology to route this user’s traffic to the right **Streamgate** shard (sticky by userID).
6. 📄 From the source: Streamgate enqueues the message in the in-memory mailbox and persists/caches via Redis/Cassandra (so it can retry until TTL).
7. 📄 From the source: The mobile app maintains a **RAMEN connection**:
   - Old: SSE `/ramen/receive`, plus separate `/ramen/ack`.
   - New: one **gRPC bidirectional stream**.
8. 📄 From the source: Streamgate streams the offer payload to the client over gRPC.
9. 📄 From the source: The client hands the message to feature consumers, and **sends an acknowledgement immediately** on the reverse stream (plus optional “feature acks”).
10. 🧠 Engineering knowledge: Streamgate can now evict the message from memory sooner, measure RTT, and make better decisions if the device is slow or unstable.

#### Sequence diagram (gRPC path)

```mermaid
sequenceDiagram
  participant App as Mobile app (RAMEN client)
  participant FE as StreamgateFE-gRPC proxy
  participant SG as Streamgate (shard for userID)
  participant DB as Redis/Cassandra

  App->>FE: Open bi-di stream (Connect, seq info)
  FE->>SG: Proxy stream (sticky route by userID)
  SG->>DB: Load pending messages (if reconnect)
  SG-->>App: Heartbeat (every ~5s)
  SG-->>App: PushMessage(seq=101, offer payload)
  App->>App: Deliver to feature consumers
  App->>SG: Ack(seq=101)
  SG->>DB: Mark delivered / evict from mailbox
  SG-->>App: PushMessage(seq=102, next update)
```

## 5. Deep dive — internals

### RAMEN’s “reliable streaming” protocol (SSE generation)
In simple terms: RAMEN turned a fragile mobile network into a resumable stream by using **sequence numbers** + **heartbeats** + **reconnect semantics**.

📄 From the source: SSE protocol sketch (recreated):

```
Client                          Streamgate (RAMEN)
  |   GET /ramen/receive?seq=0      |
  |-------------------------------->|
  |   text/event-stream open        |
  |<--------------------------------|
  |<--- msg(seq=1, prio=High) ------|
  |<--- msg(seq=2, prio=High) ------|
  |<--- hb (every 4s) --------------|
  |   ... disconnect ...            |
  |   GET /ramen/receive?seq=2      |
  |-------------------------------->|
  |<--- resend from seq=3 ----------|
  |
  |   POST /ramen/ack?seq=2 (30s)   |
  |-------------------------------->|
```

🧠 Engineering knowledge: This design is “server-heavy” (server stores/retries; client remains simpler), which is often the right tradeoff for a platform that supports many apps and languages.

### Why ack timing matters (30 seconds can be “too slow”)
In simple terms: If you don’t know whether a message arrived, you can’t safely **retry** time-sensitive messages before they expire.

📄 From the source: In SSE RAMEN, delivery state can be unknown for up to 30 seconds (batched ack) and some offers are valid for ~30 seconds.

💭 Assumption / hypothetical worked example:
- Offer TTL: 30s.
- Ack batch interval: 30s.
- If the offer is lost at \(t=0\), the server may not learn that until \(t \approx 30s\) (too late to retry meaningfully).

### What gRPC changed for RAMEN (protocol-level)
In simple terms: gRPC moved RAMEN from “server streaming + separate ack endpoint” to “one bi-di stream for messages, acks, and control.”

📄 From the source: Uber used proto3 Protobuf to define a request/response contract where:
- Client request stream carries: seq bookkeeping, message acks, feature acks, control messages.
- Server response stream carries: RAMEN messages, control messages, heartbeats (every 5 seconds).

Concrete before/after (recreated):

| Capability | SSE RAMEN | gRPC RAMEN |
|---|---|---|
| Server → client messages | SSE stream (`/ramen/receive`) | gRPC server stream (responses) |
| Client → server acks | Separate HTTP endpoint (`/ramen/ack` every ~30s) | Reverse stream, real-time acks |
| Control messages | Implicit via disconnect/reconnect heuristics | Explicit control messages in protocol |
| Schema/typing | Escaped JSON (text) | Protobuf contract (proto3), structured messages |
| Client parsing | Custom text parsing, polyglot complexity | Standard gRPC libraries, polyglot consistency |

🧠 Engineering knowledge: This also changes failure semantics:
- You get immediate per-message delivery signals (acks).
- You get a place for structured control messages (disconnect, future flow control).
- You can standardize clients across platforms because gRPC libraries do most of the framing, parsing, retries/backoff hooks, and instrumentation integration.

### QUIC/HTTP3: why Uber cared, and where it doesn’t magically help
In simple terms: QUIC can reduce some types of head-of-line blocking and improve tail latency on mobile networks, but you still must design around **large payloads** and stream-level blocking.

📄 From the source: Uber previously observed **10–30% tail latency improvement** for HTTPS traffic using QUIC experiments, and wanted to bring those wins to RAMEN. They also mention Cronet can reuse a QUIC session, reducing the latency for the first RAMEN message.

Concrete comparison (recreated):

| Layer | HTTP/2 over TCP | HTTP/3 over QUIC |
|---|---|---|
| Transport HOL | TCP loss can stall *all* streams (shared packet loss recovery) | Loss recovery is per-stream-ish, reducing cross-stream stalls |
| Connection mobility | IP/port changes often mean reconnect | QUIC supports connection migration semantics |
| Multiplexing | Yes (HTTP/2 streams) | Yes (QUIC streams) |
| What it *doesn’t* fix | A single app stream that carries “big message then heartbeat” can still delay heartbeats | Same—app-level stream design still matters |

🧠 Engineering knowledge:
- QUIC removes TCP’s “one lost packet stalls everything” effect across streams.
- But if your application sends heartbeats and huge messages on one logical stream, the heartbeat can still be delayed behind large message transfer or application backpressure. Uber saw precisely this during rollout (huge payloads blocked heartbeats).

### Streamgate: keep the brain, swap the facade
In simple terms: Uber didn’t build a “new RAMEN server.” They kept Streamgate and replaced the network-facing protocol layer.

📄 From the source: Streamgate already maintains in-memory caches/mailboxes “for performance and fail-open reasons,” and uses Redis + Cassandra for storage. Creating a separate runtime for gRPC would replicate memory/state in two places per user and double resource usage and risk.

Facade swap sketch (recreated):

```
                 +------------------------------+
Client transport |  SSE facade   |  gRPC facade |
---------------->  (HTTP/1.1)    | (Netty gRPC) |  <--- changed layer
                 +------------------------------+
                          |
                          v
                 +------------------------------+
                 |   Streamgate core logic      |  <--- kept the same
                 | mailbox, storage, lifecycle  |
                 +------------------------------+
                   |                      |
                   v                      v
               Redis cache          Cassandra store
```

🧠 Engineering knowledge: This is a classic migration tactic: keep your state machine and business logic stable; change the “transport adapter” (HTTP/SSE → gRPC) so rollback is feasible.

### StreamgateFE: proxying gRPC while keeping sticky routing
In simple terms: gRPC adds requirements to the proxy layer, so Uber split StreamgateFE into separate runtimes and used a gRPC proxy integrated with Helix routing.

📄 From the source: StreamgateFE watches Helix/ZooKeeper topology (“spectator”) and routes traffic to the correct Streamgate shard (by userID). For gRPC, they created `StreamgateFE-gRPC` using a “GRPCproxy” layer that:
- Extracts metadata (method, userID) from the call.
- Finds/creates a gRPC channel to the right Streamgate host.
- Proxies streaming and unary RPCs over that channel.

Worked routing example (recreated):

| Step | Input | Output |
|---|---|---|
| 1 | Incoming call metadata: method=`/Ramen/Stream`, userID=`u123` | Routing key `u123` |
| 2 | Helix topology view | Target host `streamgate-42` |
| 3 | Channel cache lookup by host | Reuse or create channel to `streamgate-42` |
| 4 | Proxy gRPC frames | Client stream ↔ Streamgate stream |

📄 From the source: Channel management detail: they keep **one gRPC channel per Streamgate host** and route both streaming and unary requests through it; they report the mixed usage worked well.

🧠 Engineering knowledge: This design is efficient because channels can multiplex many RPCs and reuse connections/TLS state, reducing connection churn and handshake overhead.

### Mobile RAMEN module: compatibility first
In simple terms: Feature teams shouldn’t rewrite their code just because the transport changed.

📄 From the source: Uber designed the mobile RAMEN module to keep the public interfaces intact; they added a layer that talks to the gRPC client, parses messages, and forwards them to existing consumers.

Compatibility mapping (recreated):

| Layer | Before (SSE) | After (gRPC) |
|---|---|---|
| Feature code | `Ramen.subscribe(topic, handler)` | same public API |
| RAMEN module internal | SSE reader + JSON parsing | gRPC stub + protobuf frames (or JSON payload) |
| Delivery to consumers | Callback/event bus | same callback/event bus |

🧠 Engineering knowledge: This is how you make “platform migrations” succeed: isolate change in one shared library and keep feature surfaces stable.

### Connection management on mobile: heartbeats, disconnects, backoff
In simple terms: The app must continuously decide “is the connection alive,” “should I reconnect,” and “how aggressively.”

📄 From the source: The connection can break due to network errors, backend disconnects, or heartbeat timeouts. The client monitors heartbeats; if it receives a disconnect control message or times out, it reconnects using exponential backoff.

💭 Assumption / hypothetical mini state machine:

| State | Condition | Action |
|---|---|---|
| Connected | Heartbeats OK | Keep stream open |
| Suspect | No heartbeat for T | Start timer, prepare reconnect |
| Reconnecting | Backoff delay elapsed | Open a new stream |
| Fallback | Repeated gRPC failures | Switch to SSE stack (if enabled) |

### Mobile networking stack parity (interceptors)
In simple terms: Migrating to gRPC doesn’t remove the need for “boring” network features—redirect, auth, monitoring.

📄 From the source: Uber rebuilt these capabilities in the gRPC stack:
- **Failover/redirect**: handle host changes after errors/redirects.
- **Headers + OAuth**: add auth headers/tokens.
- **Network monitoring**: measure DNS, TLS, connect time, status, error codes, request paths, etc.

Interceptor parity checklist (recreated):

| Concern | SSE/HTTP stack | gRPC stack (conceptually) |
|---|---|---|
| Host failover / redirect | OkHttp / iOS interceptors | Name resolver / interceptors + reconnect policy |
| Auth headers + OAuth | Request interceptor adds headers | gRPC client interceptor adds metadata |
| Metrics | HTTP timing hooks | gRPC stats/tracing hooks + transport metrics |

🧠 Engineering knowledge: This is often the hidden cost in protocol migrations—feature parity in the networking layer can dominate the work more than the RPC call itself.

### Key learning: `StreamObserver` concurrency (thread safety)
In simple terms: Writing to a stream from multiple threads without synchronization can corrupt the stream or crash your server.

📄 From the source: Uber had a single `streamObserver` per connection and needed to synchronize `onNext` (it is not thread-safe per gRPC specs). They ran into issues when they didn’t.

Tiny pseudocode example:

```java
// BAD: multiple threads call onNext concurrently
observer.onNext(msgFromTimer);
observer.onNext(msgFromStorageCallback);

// GOOD: serialize writes (lock or single-thread executor)
synchronized (observer) {
  observer.onNext(msg);
}
```

🧠 Engineering knowledge: In high-throughput servers, it’s common to have message-production happening across different threads (timers, storage callbacks, business logic). You need a single-threaded executor per connection or explicit locking around stream writes.

### Key learning: flow control using `ServerCallStreamObserver`
In simple terms: Don’t accept client messages (like acks) until the server is ready for them.

📄 From the source: Uber wrapped `streamObserver` using `ServerCallStreamObserver` and blocked client→server messages until the first bootstrap message completes.

Bootstrap gating timeline (recreated):

| Time | Server state | Client→server messages allowed? |
|---|---|---|
| \(t0\) | Stream opened | No (drop/buffer) |
| \(t1\) | Bootstrap complete | Yes (accept acks/control) |

💭 Assumption / hypothetical: Without this guard, the server might accept acks for messages it hasn’t yet registered/bootstrapped, causing inconsistencies or mis-accounting.

### Key learning: graceful shutdown requires explicit cancellation
In simple terms: Streaming connections can outlive your process, so you must actively tear them down.

📄 From the source: On shutdown, they had to cancel all active stream observers, so they wrapped shutdown handling and kept a map of handlers to cancel on signal.

Tiny shutdown sketch (recreated):

```text
onShutdown():
  for each connection in activeConnections:
    connection.cancelStream()
```

🧠 Engineering knowledge: Without explicit cancellation, a server may hang shutdown (waiting for streams), leak resources during rolling deploys, and increase tail latency due to overloaded nodes.

### Key learning: missing callbacks can create “run forever” timers
In simple terms: If you assume the runtime will always tell you “the client is gone,” you’ll eventually leak timers.

📄 From the source: Uber sometimes didn’t receive termination callbacks; heartbeat timer tasks got canceled only when callbacks happened. When callbacks didn’t arrive, tasks ran forever → high CPU/memory. Fix: check stream writability before writing and cancel tasks that keep trying.

Worked “run forever” failure mode (recreated):

```
Start stream
  -> start heartbeat timer (every 5s)
Client disappears (no callback delivered)
  -> timer keeps firing
  -> each tick tries write, allocates work
  -> CPU + memory climb
Mitigation: if stream not writable, stop timer
```

🧠 Engineering knowledge: In practice, it helps to design timers as “self-terminating”:
- If write fails or `isReady`/writable is false for too long, stop.
- Couple timers to connection lifecycle objects that are always GC’d/canceled on disconnect paths.

### Key learning: payload compression (why it affected heartbeats)
In simple terms: A big payload on a slow network can delay everything behind it, including heartbeats, causing false disconnects.

📄 From the source: Some RAMEN payloads were **>1MB**; on Edge/3G they took **20–50s** to download, blocking heartbeats and causing timeouts. After enabling **gzip**, it took **~5s** to download those payloads in experiments.

Concrete “heartbeat miss” picture (recreated):

| Item | Value (from source) | Why it matters |
|---|---:|---|
| Payload size | > 1MB | Large transfer occupies the stream path |
| Download time (slow network) | 20–50 s | Much longer than 5 s heartbeat interval |
| Heartbeat interval | 5 s | Client expects proof-of-life frequently |
| After gzip | ~5 s | Transfer time now comparable to heartbeat cadence |

💭 Assumption / hypothetical back-of-envelope:
- 1MB payload over 50 kbps effective throughput ⇒ \(1{,}000{,}000 \times 8 / 50{,}000 \approx 160s\). Real mobile throughput varies wildly; the blog reports 20–50s in their observed conditions, which is plausible for higher throughput but still slow enough to disrupt 5s heartbeats.

### Key learning: fallback reduces rollout risk
In simple terms: You can’t “big bang” a protocol change across millions of devices; you need a safe escape hatch.

📄 From the source: Uber built tooling to quickly fall back from gRPC to SSE on mobile when the gRPC stack detects connectivity failures; this mitigated major outages during rollout.

Fallback decision flow (recreated):

```text
Try gRPC
  if connect/heartbeat failures exceed threshold:
    switch to SSE
  else:
    stay on gRPC
```
## 6. Scaling & performance math

### Connection scale: why protocol overhead matters

📄 From the source: RAMEN supports **>1.5M** concurrent connections and **>250k messages/sec**.

💭 Assumption / hypothetical: Heartbeat payload on the wire is 20 bytes (tiny frame + metadata), and server sends one heartbeat every 5 seconds.
- Heartbeat rate: \(1.5M / 5s = 300{,}000\) heartbeats/sec.
- Downlink heartbeat bandwidth: \(300{,}000 \times 20B \approx 6MB/s\) (\(\approx 48Mbps\)) aggregated.

🧠 Engineering knowledge: This illustrates why:
- You must keep heartbeats tiny.
- You must avoid false disconnects (reconnect storms amplify load far more than heartbeat overhead).

### Ack latency vs offer TTL: why real-time acks help

📄 From the source: SSE had 30s ack batches; some offers are valid for ~30s.

💭 Assumption / hypothetical:
- If real-time acks reduce median “delivery confirmation time” from ~15s to ~0.2s, the backend can retry quickly (or pick another driver) while TTL remains.

🧠 Engineering knowledge: Faster acks also reduce memory:
- With 30s batched acks, you might keep messages in memory for up to 30s even if delivered.
- With immediate acks, you can evict quickly, reducing mailbox pressure.

### The real bottleneck Uber surfaced: large payloads on slow networks

📄 From the source: >1MB messages on Edge/3G took 20–50 seconds, blocking heartbeats until gzip reduced it to ~5 seconds.

🧠 Engineering knowledge: This bottleneck is a combination of:
- Payload size (application layer).
- Effective bandwidth (network).
- Stream design (heartbeats sharing the same stream).

### What changes at 10x / 100x scale

🧠 Engineering knowledge:
- **10x more connections** makes reconnect storms the dominant risk; you need careful backoff, jitter, and server-side admission control.
- **10x message rate** makes per-message overhead and locking contention (e.g., stream writes) show up; you need batching, efficient serialization, and minimal cross-thread contention.
- **100x payload size variance** makes flow control and prioritization unavoidable; otherwise one large message can starve critical messages (even on modern transports).

## 7. Design decisions & alternatives

### Why gRPC (and not “just HTTP/2”)

📄 From the source: Uber considered implementing bidirectional streaming directly on HTTP/2 but rejected it because building and maintaining consistent client/server implementations across languages would be painful and would effectively reinvent gRPC.

📄 From the source: Reactive streams/sockets were considered but seen as less mature/active, while gRPC had stronger performance focus and tooling; and Uber was moving to gRPC broadly.

### Comparison table (contextual)

| Option | Pros | Cons | When you’d choose it |
|---|---|---|---|
| SSE + separate ack endpoint | Very simple; easy to deploy on HTTP/1.1 infrastructure | Uni-directional; ack delay; text-based; harder to evolve controls | Small scale, low ack urgency, minimal client variety |
| WebSockets | True bi-di over one connection; common in browsers | Custom protocol framing/semantics; client libs vary; proxies/load balancers sometimes tricky | Real-time interactive web apps, custom protocol needs |
| Custom HTTP/2 bi-di protocol | Fine control; can use HTTP/2 primitives | High engineering cost; hard polyglot consistency; tooling burden | Rarely—when you have strong reasons to avoid gRPC |
| gRPC bi-di streaming | Standardized; polyglot; tooling; structured schemas | Requires gRPC-compatible proxies; stream-write concurrency pitfalls | Platform-level streaming to many client types at scale |
| Reactive streams frameworks | Potentially richer backpressure semantics | Maturity/support risks (per source) | Ecosystems where it’s dominant and well supported |

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Ack delayed/lost (SSE) | No ack for 30s window | Uncertain delivery, missed retries for TTL-bound messages | Retry after timeout or on reconnect | Real-time acks (gRPC), better client instrumentation |
| Heartbeat blocked by large payload | Heartbeat timeout; high reconnect rate | False disconnects; reconnect storms; message delays | Compress payloads; increase robustness; fallback | Enable compression, chunking/multiplexing, payload size budgets |
| `StreamObserver.onNext` called concurrently | Server errors, corrupted stream behavior | Message drops, crashes, client disconnects | Synchronize writes; single-thread executor | Enforce per-connection serialization, tests/linters |
| Missing termination callbacks | Timers run forever; CPU/memory climb | Resource leak, degraded server | Check writability; cancel timers | Defensive lifecycle management, leak detection, alarms |
| Bad rollout / gRPC stack regression | Elevated errors/timeouts | Outage risk across apps | Fallback to SSE | Gradual rollout, feature flags, fast rollback |
| Topology change / shard reassignment | Helix/ZK topology update | Misrouted traffic; reconnects | StreamgateFE uses new mapping | Controlled rebalancing, health checks, draining |

🧠 Engineering knowledge: Operationally, a system like this needs strong monitoring on:
- Connection counts, reconnect rates, and backoff distributions.
- Heartbeat timeout rates by client version/network type.
- Message queue/mailbox size and eviction delays.
- Ack RTT distributions (for network health inference).

## 9. Critical evaluation

### Strengths
- 📄 From the source: Clear separation of concerns (triggering vs payload building vs delivery).
- 📄 From the source: Migration strategy preserved Streamgate logic; reduced risk and enabled rollback.
- 📄 From the source: Standardized gRPC clients reduce polyglot inconsistency; tooling improves.
- 📄 From the source: Measurable improvements (≥45% p95 connect latency, ≥1–2% success).

### Weaknesses / hidden assumptions
- 🧠 Engineering knowledge: gRPC + proxies + QUIC introduces operational complexity (proxy compatibility, transport differences across platforms).
- 📄 From the source: gRPC still has stream-level HOL when large messages clog a single stream; prioritization isn’t built-in.
- 🧠 Engineering knowledge: “Real-time acks” can increase uplink usage; on very constrained networks, ack storms can be a concern without batching/backpressure (tradeoff depends on message rate and ack design).

### Improvements you could explore (aligned with their “next steps”)
- 📄 From the source: Move from JSON payloads to binary encoding, then protobuf end-to-end.
- 📄 From the source: Experiment with multi-stream multiplexing and application-level prioritization/flow control.
- 🧠 Engineering knowledge: Enforce payload budgets and add adaptive compression strategies (compress only above size thresholds, choose codecs per platform).

## 10. Interview angle (Staff / Principal)

### How to present this design

Explain it as a platform migration story:
- Start with the “business pain” (polling dominated traffic and degraded UX).
- Describe RAMEN SSE protocol (seq numbers + heartbeat + ack endpoint) and why it scaled.
- Explain the limiting constraints (ack latency, uni-directional, text-based, client inconsistency).
- Walk through the migration strategy (keep Streamgate state machine; swap protocol facade; add gRPC proxy runtime).
- End with rollout learnings (compression, concurrency, missing callbacks, fallback) and measured results.

### Follow-up questions (with answers)

1) **Why not WebSockets?**  
🧠 Engineering knowledge: WebSockets can work, but you still need to define your own framing/ack/control semantics and maintain polyglot clients. gRPC gave Uber standardized client/server tooling and schema-first contracts at scale.

2) **How does seq-based resume give at-least-once semantics?**  
🧠 Engineering knowledge: If the client reconnects with last-seen seq \(k\), the server resends from \(k+1\). A message can be delivered twice if the client got it but the ack didn’t arrive, hence “at-least-once.”

3) **What’s the biggest risk in streaming systems at this scale?**  
🧠 Engineering knowledge: Reconnect storms. A small bug or network event can cause mass disconnects, which amplify load (TLS handshakes, routing, state rebuild) and can cascade.

4) **Why did large payloads break heartbeats in gRPC but not SSE (per source observation)?**  
📄 From the source: They observed SSE could read chunks while gRPC waited for whole message arrival; large messages blocked heartbeats.  
🧠 Engineering knowledge: Message framing and buffering behavior differs across implementations. The key is: if heartbeats share a constrained stream path, they can be delayed behind large transfers.

5) **How do you make streaming writes thread-safe?**  
🧠 Engineering knowledge: Ensure a single serialized execution context per stream (single-thread executor) or synchronize `onNext` and avoid calling it from multiple threads without ordering guarantees.

### Common mistakes
- Treating “protocol migration” as a transport-only change, ignoring auth headers, redirects, and monitoring parity.
- Rolling out without a fallback/kill switch.
- Ignoring payload size variance and assuming modern transports eliminate HOL.

## 11. Key insights & reusable patterns

- **Separate concerns**: decide when to push, build payload, and deliver reliably as independent layers.
- **Resumable streams**: seq numbers + reconnect-with-last-seen is a powerful primitive for mobile networks.
- **Transport upgrades work best as facade swaps**: keep state machines stable; change adapters.
- **Rollout engineering beats protocol purity**: compression, concurrency safety, lifecycle robustness, and fallback determine success.

## 12. Common misconceptions

- “QUIC removes head-of-line blocking entirely.”  
🧠 Engineering knowledge: It removes *TCP* transport HOL, but app-level streams can still be blocked by big messages or poor flow control.

- “Switching to gRPC automatically gives you flow control and prioritization.”  
📄 From the source: They still plan application-level prioritization; gRPC/HTTP2 priority support is limited.

- “Acks are always cheap.”  
🧠 Engineering knowledge: They trade bandwidth for reliability/visibility; at scale you must engineer ack rates and batching carefully.

## 13. Revision cheat sheet

| Topic | Remember |
|---|---|
| Why RAMEN exists | Polling dominated gateway traffic (80%) and hurt UX/battery/cold start. |
| SSE RAMEN protocol | `/ramen/receive?seq=…` + seq resume; heartbeat 4s; reconnect after 7s silence; `/ramen/ack` every 30s. |
| Scale | >1.5M concurrent connections; >250k messages/sec; 99.99% server-side reliability (reported). |
| Why migrate | Uni-directional + 30s acks + text-based + client inconsistency + harder evolution. |
| gRPC wins | Bi-di streaming acks; RTT visibility; better tooling; QUIC/HTTP3 path. |
| Rollout lessons | Synchronize stream writes; use `ServerCallStreamObserver`; cancel streams on shutdown; handle missing callbacks; enable compression; build fallback. |

## 14. Self-test questions

1) Why did polling become problematic at Uber scale?  
<details><summary>Answer</summary>Because it consumed a huge fraction of gateway traffic (80% at one point), increased backend load sensitivity, drained battery, worsened UX on poor networks, complicated APIs, and made cold start slow due to many concurrent pulls.</details>

2) How does RAMEN’s seq-based reconnect produce at-least-once delivery?  
<details><summary>Answer</summary>The server resends from the client’s last-seen seq+1 after reconnect, so if the client received a message but the server didn’t learn it (ack delayed/lost), the message can be delivered again.</details>

3) What specific limitation does moving acks onto the gRPC reverse stream fix?  
<details><summary>Answer</summary>It reduces ack latency from tens of seconds to near-real-time, improving reliability for TTL-bound messages and enabling RTT measurement and faster mailbox eviction.</details>

4) Why can heartbeats time out when large messages exist?  
<details><summary>Answer</summary>Large messages can monopolize the stream path (bandwidth, buffering), delaying heartbeats behind them. If the client expects heartbeats every ~5s, delays can trigger false disconnects.</details>

5) What is the purpose of StreamgateFE in the architecture?  
<details><summary>Answer</summary>It proxies/routs incoming client and internal requests to the correct Streamgate shard based on userID, using Helix/ZooKeeper topology state to maintain sticky routing as the cluster rebalances.</details>

6) What engineering measures reduce rollout risk for a protocol migration?  
<details><summary>Answer</summary>Gradual rollout, strong monitoring, thread-safety fixes, lifecycle robustness (shutdown/termination), payload compression, and a fast fallback mechanism to the previous protocol.</details>

7) Why didn’t Uber implement bidirectional streaming directly on HTTP/2?  
<details><summary>Answer</summary>Per the source, implementing and maintaining consistent polyglot client/server behavior and tooling would be difficult and would effectively reinvent gRPC.</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Part 1: Polling for updates | Polling keeps apps updated but causes heavy traffic and inefficiency | 📰 Part 1; §2 |
| Part 1: Problems with polling | 80% of gateway traffic was polling; battery/UX/cold start issues | 📰 Part 1; TL;DR; §2 |
| Part 1: Eliminating polling, introducing RAMEN | New push platform with principles (migration, dev ease, reliability, wire efficiency) | 📰 Part 1; §2 |
| Part 1: Deciding to generate a message | Fireball decides when/who to push using triggers and config | 📰 Part 1; §4; §5 (Fireball) |
| Part 1: Generating the message payload | API gateway builds payloads; pull vs push APIs; push middleware | 📰 Part 1; §4; §5 |
| Part 1: Metadata for push message payloads | Priority buckets, TTL (seconds to 30 min), deduplication | 📰 Part 1; §4; Keywords |
| Part 1: Message Delivery | Persistent connections; at-least-once delivery | 📰 Part 1; §5; Keywords |
| Part 1: RAMEN delivery protocol | SSE `/ramen/receive`, seq resume, heartbeat 4s/7s, `/ramen/ack` 30s | 📰 Part 1; §1 prerequisites; §5 SSE diagram; cheat sheet |
| Part 1: Device context storage | Stores device context for payload generation | 📰 Part 1; §4 step 3; Keywords |
| Part 1: Implementation details | Gen1 Node.js + Ringpop + Redis | 📰 Part 1; §5; Keywords |
| Part 1: Scaling RAMEN globally | 70k QPS, 600k connections; Ringpop gossip issues | 📰 Part 1; §5; §6 |
| Part 1: 2017 reboot architecture | Netty + ZK + Helix + Redis + Cassandra; Streamgate/FE/Controllers | 📰 Part 1; §3 diagram; Keywords |
| Part 1: Operating scale | 99.99% reliability; >1.5M connections; >250k msgs/sec | 📰 Part 1; §6; TL;DR |
| Part 1: Future with gRPC | Acks loss/delay; stability variability; SSE limitations; beta promising | 📰 Part 1; §2; §7 |
| Part 1: Final thoughts | Separation of concerns; industry standards; simplicity | §9 strengths; §11 patterns |
| Part 2: Motivation to move | Move RAMEN from SSE to gRPC bi-di streaming (QUIC/HTTP3) | 📰 Part 2; §2; §3 |
| Part 2: Existing SSE-based architecture (client) | `/ramen/receive`, heartbeat 4s, reconnect 7s, ack 30s | 📰 Part 2; §5; cheat sheet |
| Part 2: Existing SSE-based architecture (server) | Streamgate, StreamgateFE, Helix Controller (5 nodes), Redis/Cassandra | 📰 Part 2; §3 diagram; Keywords |
| Part 2: Reliability concerns | Delivery state unknown up to 30s; offer validity ~30s; resends blocked | 📰 Part 2; §5 ack timing; §6 |
| Part 2: Heartbeat/connection management | Heartbeats share stream and face HOL; HTTP2 separates control streams | 📰 Part 2; §5 QUIC/HOL; misconceptions |
| Part 2: Binary data limitation | SSE text-based, escaped JSON, hard to do binary efficiently | 📰 Part 2; §2; Keywords |
| Part 2: Leveraging QUIC/HTTP3 | QUIC benefits; prior QUIC experiments 10–30% tail improvement | 📰 Part 2; §5 QUIC; TL;DR |
| Part 2: Polyglot client concerns | Custom SSE parsing; hard to evolve features | 📰 Part 2; §2; §5 mobile module |
| Part 2: Moving towards gRPC (reasons) | Bi-di streaming, QUIC/HTTP3, tooling, advanced use cases | 📰 Part 2; §2; §7 |
| Part 2: Data modeling | proto3, request/response models incl seq, acks, control, heartbeat 5s | 📰 Part 2; §5 gRPC contract; Keywords |
| Part 2: Backend changes | Keep Streamgate; facade change; logic unchanged; Netty stays | 📰 Part 2; §5 Streamgate |
| Part 2: Separate FE runtime + GRPCproxy | StreamgateFE-gRPC proxies to right shard using Helix sticky routing | 📰 Part 2; §5 StreamgateFE |
| Part 2: Channel management | One channel per Streamgate host; unary+streaming on same channel | 📰 Part 2; §5 StreamgateFE |
| Part 2: Mobile contract implementation | Keep public interfaces intact; add gRPC layer under RAMEN module | 📰 Part 2; §5 mobile module |
| Part 2: Connection management | Heartbeats, disconnect control messages, exponential backoff | 📰 Part 2; §5 connection mgmt |
| Part 2: Network stack changes | Rebuild failover/redirect, auth headers, monitoring for gRPC | 📰 Part 2; §5 networking parity |
| Part 2: Key learnings | Concurrency, flow control, shutdown, missing callbacks, compression, fallback | 📰 Part 2; §5 key learnings; §8 table |
| Part 2: Results | Full rollout; ≥45% p95 connect latency improvement; ≥1–2% success improvement | 📰 Part 2; TL;DR; §6 |
| Part 2: Alternatives | HTTP2 direct, Reactive streams | 📰 Part 2; §7 |
| Part 2: Next steps | Binary serialization; multiple streams; app-level prioritization/flow control | 📰 Part 2; §9 improvements |

## References

- [Uber’s Real-Time Push Platform](https://www.uber.com/us/en/blog/real-time-push-platform/)
- [Uber’s Next Gen Push Platform on gRPC](https://www.uber.com/en-IN/blog/ubers-next-gen-push-platform-on-grpc/)
