# Pushy to the Limit: Evolving Netflix’s WebSocket proxy for the future — Explained
> **Source:** [Pushy to the Limit: Evolving Netflix’s WebSocket proxy for the future](https://netflixtechblog.com/pushy-to-the-limit-evolving-netflixs-websocket-proxy-for-the-future-b468bc0ff658) · Netflix · Sep 10, 2024
> **Concept:** 13-notifications
> **Related sources used:** none
> **Access notes:** Full text accessible. The original post includes multiple images/graphs; this note recreates them as Mermaid/ASCII and explains them.
> **Reading time:** ~55 min · **Level:** Beginner → Advanced
## 📰 The blog in plain English (read this instead of the original)
📄 From the source: Netflix runs a WebSocket server called **Pushy**. Devices running the Netflix app keep a **persistent WebSocket connection** open to Pushy. This lets Netflix backend services “push” data to devices on demand, instead of devices polling every few seconds.
📄 From the source: Pushy started with two main use cases:
- **Voice control** (example: “Show me Stranger Things on Netflix” through a voice assistant). A partner (example given: Alexa) sends an authenticated call through Netflix’s **apiproxy** (an edge proxy) to an internal voice service. The voice service constructs a message for the device and places it on a message queue, which is then processed and sent to Pushy. Pushy delivers the message to the device, and the device performs the action.
- **RENO (Rapid Event Notification System)** for TV UI updates. Before Pushy, the TV UI polled a backend service every few seconds to see if rows needed updating. That created lots of extra backend traffic and cost, and it was also expensive on resource-constrained devices. WebSockets + Pushy allowed the origin service to send row updates when ready, reducing request rate and device cost.
📄 From the source: Over time, Pushy expanded from an initial rollout on Fire TVs, PS4s, Samsung TVs, and LG TVs (about **30M candidate devices**) to nearly **a billion candidate devices**, including mobile and web. Netflix even supports older devices without modern security capabilities like TLS/HTTPS by adding an **encryption/decryption layer** on both client and Pushy so messages remain confidential.
📄 From the source: As reach expanded, Pushy’s workload grew substantially:
- It went from **tens of millions** of concurrent connections to **hundreds of millions** over ~5 years.
- It regularly reaches **300,000 messages/second** sent.
- It maintained **99.999% message delivery reliability** over the “last few months” (5 nines), with a recent graph showing a steady high delivery success rate over a two-week period.
📄 From the source: To support that growth and keep a stable foundation for future features, Netflix revisited earlier design assumptions and evolved Pushy and nearby services. Key changes:
### 1) Message processing: from a fixed-size stream job to an autoscaled service
📄 From the source: Pushy had an asynchronous message processor that read from a message queue and delivered messages to Pushy. The previous processor was a **Mantis** stream-processing job. It was efficient, but it had:
- A **fixed job size** that required manual intervention to scale horizontally.
- Manual intervention to roll out new versions.
📄 From the source: Netflix rewrote this processor as a standalone **Spring Boot** service using Netflix “paved-path” components to get the operational features they wanted: **autoscaling**, **canaries**, automated **red/black** rollouts, and better **observability**.
📄 From the source: The rewrite finished in **mid-2023**, and since then the message processor has been “zero touch” (fully automated and reliable).
### 2) Push Registry storage: from Dynomite (Redis wrapper) to KeyValue (“HashMap as a service”)
📄 From the source: Pushy needs a **Push Registry** that maps devices to connection metadata (which Pushy instance they’re connected to, plus other fields). For most of Pushy’s life this registry used **Dynomite**, Netflix’s open-source wrapper around Redis that provides features like auto-sharding and cross-region replication.
📄 From the source: Dynomite worked well for low latency and expiry, but as Pushy grew Netflix hit pain points: scaling required manual work and was involved.
📄 From the source: Netflix’s Cloud Data Engineering team introduced **KeyValue (KV)**, described as roughly **“HashMap as a service”**: an abstraction over the underlying storage engine where teams can pick an engine that matches SLO needs.
📄 From the source: Pushy migrated the registry to KV. After tuning the store for Pushy, it has been “on autopilot”: scaling appropriately and serving low-latency reads.
### 3) Scaling Pushy itself: scaling on connections (not CPU) and pushing node density up
📄 From the source: Many Netflix edge services (like apiproxy) are CPU-bound and scale on CPU usage. Pushy is different: each node maintains many mostly-idle connections waiting for occasional messages, so CPU stays low.
📄 From the source: Pushy scales primarily on the **number of connections**. Netflix load-balances the initial HTTP request that establishes the WebSocket and then relies on a **reconnect protocol** where devices reconnect every **~30 minutes** with some staggering. This gives a steady stream of reconnections that helps rebalance connection distribution across instances.
📄 From the source: Historically, Pushy added instances when it reached an average of **60,000 connections/instance**. With hundreds of millions of devices, this meant thousands of instances (costly) and would eventually require additional sharding to work around **NLB connection limits**.
📄 From the source: Netflix evaluated instance types and tuning options and chose a higher-density point:
- **~200,000 connections/node** average.
- With breathing room up to **~400,000 connections/node** if needed.
📄 From the source: Tradeoff: higher density increases the **thundering herd** when a node goes down because more devices reconnect at once. Netflix adjusted autoscaling to scale **exponentially** the farther they are past target average connection count.
📄 From the source: The result is “almost entirely hands-off” operation, with flexibility for new device patterns.
### 4) Reliability improvements: reduce stale connections and improve delivery
📄 From the source: During recent feature development Netflix found edge cases where Pushy tried to send on a connection that had failed “silently” (failed without notifying Pushy), especially with older devices.
📄 From the source: They improved reliability on both ends:
- **Client-side**: better connection handling and reconnect flow.
- **Pushy-side**: more **heartbeats**, better **idle connection cleanup**, and better **connection tracking** to reduce stale connections.
📄 From the source: Besides addressing edge cases, these improved message delivery, enabling Pushy to regularly average **5 nines** message delivery reliability.
## Recent developments: new capabilities built on top of the stable foundation
### 5) Shift toward “direct push” (bypass the async queue)
📄 From the source: Traditionally, backend services sent messages through an **indirect path**: put message on an asynchronous message queue → message processor → Pushy.
📄 From the source: Netflix increasingly uses **direct push**:
- A backend service uses a **Push library**.
- The library looks up the target device’s connected Pushy instance in the Push Registry.
- The library sends the message directly to that Pushy instance (skipping the queue).
- Pushy replies with a **status code** indicating success/failure; the library returns that status to the calling service so it can retry when needed.
📄 From the source: For a recent 24-hour period, direct messages averaged around **160,000 messages/sec**, while indirect averaged around **50,000 messages/sec**. Direct push is now the majority of traffic.
### 6) Device-to-device messaging: using bidirectional WebSockets for cross-device features
📄 From the source: Netflix evolved from “server-to-device only” delivery to also enabling **device-to-device messaging** over existing WebSocket connections. This supports:
- Phone-to-TV communication for games (examples: Triviaverse / Triviaquest imagery in the post).
- **Companion Mode**, where TVs and phones communicate back and forth.
📄 From the source: This requires discoverability: the system must know the set of devices connected for an account and when they come online. Netflix built a **Device List Service**:
- Pushy emits device connection events.
- Events go over a **Kafka topic**.
- Device List Service maintains a device list per account.
- Devices can **subscribe** to device events and get notified when another device comes online and is available to pair or message.
📄 From the source: Once a source device knows the other devices for the same account, it can select a target and send a device-to-device message:
1. Source device sends message over its WebSocket connection to its connected Pushy.
2. That Pushy looks up target device metadata in the Push Registry.
3. It forwards the message to the Pushy instance the target device is connected to.
4. Target Pushy delivers the message to the target device.
5. Target Pushy returns a status code; source Pushy sends it back to the source device.
📄 From the source: With early features in experimentation, Pushy sees an average of **~1,000 device-to-device messages/sec**, expected to grow.
### 7) A generalized JSON protocol and “transport vs app protocol”
📄 From the source: Netflix defined a **basic JSON-based protocol** for device-to-device messaging. Pushy acts as a **transport layer**, forwarding messages. Device teams can define their own **application-specific protocols** on top, without requiring Pushy team changes.
📄 From the source: Most of the functionality was built in **October 2022** with only small tweaks since.
### 8) “Netty-gritty” internals: handler pipeline, async work, and metrics
📄 From the source: Pushy handles incoming WebSocket messages in a `PushClientProtocolHandler` which extends Netty’s `ChannelInboundHandlerAdapter` and is added to the Netty pipeline per client connection. It reads messages in `channelRead`, parses them, and for device-to-device messages passes data (message, Netty `ChannelHandlerContext`, and `PushUserAuth` identity info) to a `DeviceToDeviceManager`.
📄 From the source: `DeviceToDeviceManager`:
- Validates messages and performs bookkeeping.
- Kicks off an **asynchronous** call that validates authorization, looks up the target Pushy from a **local cache** (or falls back to a data-store call if missing), and forwards the message.
- Runs this asynchronously to avoid blocking Netty’s **event loop** (avoiding degraded performance across many connections).
- Owns observability: cache-hit metrics, datastore-call metrics, delivery rates, and latency percentiles.
📄 From the source: Security controls include authenticated WebSocket connections (over HTTPS), rate limiting, and authorization checks so devices can’t target arbitrary devices.
📄 From the source: Latency mattered for interactive features. Netflix added caching to reduce KeyValue calls in the hot path (cache: allowed target list, target Pushy mapping). With caching removing KeyValue from the hot path, they reduced:
- Median latency to **< 1 ms**
- 99th percentile latency to **< 4 ms**
📄 From the source: Even when KV had brief periods of elevated read latency, device-to-device latency saw little increase because the hot path often avoided KV after caching warmed.
### 9) Cultural aspects and the future
📄 From the source: Netflix emphasizes iterative development: prototype to solve hardest part first, then generalize. Cross-device messaging leveraged early work for Triviaverse into a general device-to-device platform.
📄 From the source: Pushy doesn’t exist in a vacuum; projects involve many teams. Trust and strong partnerships matter. Showing a working prototype helps other teams adopt ideas.
📄 From the source: Future features mentioned include: WebSocket message proxying, WebSocket message tracing, a global broadcast mechanism, and subscription functionality supporting Games and Live. Netflix expects more future posts.
## 📖 Keywords used in this note
| Term | Gist (what it means here) |
|---|---|
| Pushy | Netflix’s WebSocket server that holds long-lived device connections and delivers messages to devices on demand. |
| WebSocket | A persistent, bidirectional connection over TCP where both sides can send messages at any time after an upgrade handshake. |
| Persistent connection | A connection kept open (instead of creating a new one per request), so the server can push messages without client polling. |
| Polling | A client repeatedly making requests (example: every few seconds) to ask if there’s new data, which increases backend load and device cost. |
| apiproxy | Netflix’s “streaming edge proxy” used for authenticated inbound calls at the edge (mentioned in the voice-control flow). |
| Voice control | A feature path where a voice assistant triggers a server-side action that results in a push message to a device. |
| Message queue | The asynchronous buffering layer used in the indirect push path, where services enqueue messages to be processed later. |
| RENO | Rapid Event Notification System, used for sending TV UI “row update” events without frequent polling. |
| Row update | A UI update event for a “row” in the TV UI, previously discovered by polling but now pushed as ready. |
| Candidate device | A device type/installation that is capable of using Pushy, counted as “reachable” by the system. |
| TLS | Transport Layer Security, the protocol behind HTTPS that encrypts traffic in transit. Older devices may lack full support. |
| HTTPS | HTTP over TLS, providing encryption and integrity for client-server communication. |
| Encryption/decryption layer | A compensating mechanism described for older devices so messages between client and Pushy remain confidential even without modern TLS. |
| Concurrent connections | The number of WebSocket sessions open at the same time; for Pushy this is the main scaling axis. |
| Message delivery reliability | The fraction of attempted messages that are successfully delivered, reported as 99.999% (5 nines). |
| SLO | Service Level Objective, a target for reliability/latency that guides operational choices (implied by reliability focus). |
| Message processor | The component that reads queued messages (indirect path) and delivers them to Pushy for delivery to devices. |
| Mantis | Netflix’s stream-processing system used for the prior version of the message processor (efficient but less operationally flexible). |
| Spring Boot | A Java framework for building standalone services; used in the rewrite for operational “paved path” benefits. |
| Paved path | Netflix’s standardized internal approach/tooling for service deployment and operations (autoscaling, canaries, observability). |
| Autoscaling | Automatically adding/removing service instances based on a metric (for Pushy, connections; for others, CPU). |
| Canary | A rollout strategy where a small subset runs the new version first to detect issues before full deployment. |
| Red/black rollout | A deployment strategy where a new version runs alongside the old and traffic is switched over in a controlled way. |
| Observability | The ability to understand system behavior via metrics, logs, traces, and dashboards; emphasized for Pushy evolution. |
| Push Registry | The datastore mapping device identifiers to connection metadata (including which Pushy instance a device is connected to). |
| Dynomite | Netflix open-source wrapper around Redis providing auto-sharding and cross-region replication; previously used for Push Registry. |
| Redis | An in-memory key-value store often used for low-latency lookups; underlying engine behind Dynomite here. |
| Cross-region replication | Keeping data copies in multiple regions to reduce read latency and handle failover scenarios (mentioned as a Dynomite feature). |
| KeyValue (KV) | Netflix’s internal “HashMap as a service”, abstracting the storage engine and providing low-latency key lookups for the registry. |
| Storage engine | The underlying database/kv-store implementation used by KV; abstracted away so teams choose based on SLOs. |
| NLB | Network Load Balancer, a layer-4 load balancer with connection limits that can force sharding at very large scale. |
| Reconnect protocol | A client strategy where devices periodically reconnect (about every 30 minutes) to rebalance connections across instances. |
| Staggering | Spreading reconnects over time to avoid a spike of reconnections at once. |
| Thundering herd | A surge of clients reconnecting simultaneously after a server node failure, risking overload. |
| Direct push | A path where a backend service uses a library to send directly to the right Pushy instance, bypassing the async queue. |
| Indirect push | The traditional path where services enqueue messages and a processor delivers them to Pushy asynchronously. |
| Push library | A library used by backend services to locate the right Pushy instance and send direct messages with status feedback. |
| Status code | A response from Pushy indicating success/failure of delivery so callers can retry or handle errors. |
| Device-to-device messaging | A flow where one device sends a message over WebSocket to Pushy, which routes it to another device’s Pushy for delivery. |
| Bidirectional connection | A communication channel where both client and server can send messages (enabling device-to-device via Pushy). |
| Device List Service | A service that tracks which devices are connected per account and enables discovery/subscriptions for cross-device features. |
| Kafka topic | An append-only log used for device connection events, consumed by Device List Service to build device lists. |
| Subscription | A model where a device requests to be notified about certain events (example: another device coming online). |
| JSON protocol | A message envelope defined as JSON for device-to-device transport, enabling app teams to build higher-level protocols on top. |
| Encapsulation | Hiding details behind a stable interface; Pushy acts as transport so app protocols can evolve without transport changes. |
| Netty | A high-performance Java networking framework that uses an event-driven pipeline model; Pushy uses it for WebSocket handling. |
| Netty pipeline | A per-connection chain of handlers that process inbound/outbound events and messages. |
| ChannelInboundHandlerAdapter | A Netty base class for handling inbound events; `PushClientProtocolHandler` extends it. |
| ChannelHandlerContext | Netty context object used by handlers to interact with the pipeline and channel. |
| Event loop | A single-threaded loop in Netty that handles network I/O; blocking it harms many connections. |
| Async work offloading | Running slow tasks (datastore calls, authorization checks) outside the event loop to keep I/O responsive. |
| Cache | A fast in-memory store to avoid repeated expensive lookups (used to avoid KeyValue in the hot path). |
| Latency percentile | A statistic like p50 (median) or p99 that describes tail latency, critical for interactive experiences. |
| Heartbeat | A periodic keepalive message to detect dead connections and clean up stale state. |
| Idle connection cleanup | Closing/removing connections that appear inactive or broken to reduce stale sends and improve delivery. |
| Rate limiting | Limiting how frequently a client can send messages to prevent abuse and protect system capacity. |
| Authorization | Checking whether a sender is allowed to target a device, preventing arbitrary cross-device messaging. |
| WebSocket message tracing | A future feature idea to trace message flows for debugging/observability across routing hops. |
## TL;DR (5 bullets max)
- **Pushy is Netflix’s always-on WebSocket “push plane”**: hundreds of millions of device connections, ~300k msgs/sec, and ~99.999% delivery reliability (5 nines).
- **Operational evolution mattered as much as raw efficiency**: Netflix rewrote the queue message processor into a Spring Boot service with autoscaling/canaries and moved the Push Registry from Dynomite to KeyValue for autopilot scaling.
- **Pushy scales on connections, not CPU**: devices reconnect ~every 30 minutes to rebalance, and instance density was raised from ~60k to ~200k connections/node (up to ~400k) while managing thundering-herd risk.
- **The big product shift is “direct push” and device-to-device**: direct push bypasses queues and returns status codes (recently ~160k msgs/sec direct vs ~50k indirect), and device-to-device enables cross-device features (~1k msgs/sec and growing).
- **Netty internals + caching are key for low latency**: Pushy offloads slow work off the event loop and caches routing/authorization, reaching <1ms median and <4ms p99 device-to-device routing latency.
## 1. Prerequisites — concepts you need first
### WebSockets and why they replace polling
**What it is:** A WebSocket starts as an HTTP request, “upgrades” to a persistent TCP connection, then stays open so either side can send messages at any time.
**Why it matters here:** Pushy exists because polling every few seconds is expensive at Netflix scale (backend QPS and device battery/CPU).
**How it works (tiny example):** A TV polls every 5 seconds for row updates: that’s \(12\) polls/minute. With \(10M\) TVs, that’s \(120M\) requests/minute even when nothing changes. With WebSockets, those \(10M\) TVs hold open sockets; the backend sends only the few updates that actually occur.
### Load balancers, connection stickiness, and NLB limits
**What it is:** A load balancer spreads incoming connections across instances. With long-lived connections, the *first* placement matters because the connection stays pinned to that instance.
**Why it matters here:** Pushy holds hundreds of millions of long-lived connections; per-load-balancer connection limits and cost become first-order constraints.
**How it works (tiny example):** If instances can hold 60k connections, and you need 300M connections, you need ~5,000 instances and the LB must track 300M flows. Raising to 200k connections/node reduces instance count and LB pressure (numbers shown later are 💭 hypothetical math, but the direction is the key).
### Event loops (Netty) and why “don’t block” is existential
**What it is:** Netty uses an event-driven architecture where a small number of threads handle I/O for many connections. Blocking an event loop thread stalls all connections assigned to it.
**Why it matters here:** Pushy’s hot path handles messages for a huge number of idle-but-ready sockets. A single slow KeyValue read or authorization call on the event loop could impact thousands of connections.
**How it works (tiny example):** If an event loop handles 10k connections and you block it for 20ms doing a datastore call, *every* queued I/O event across those connections waits ~20ms, creating tail latency spikes.
### Registry lookups: “where is device X connected?”
**What it is:** A push system needs a directory: device ID → (which server node holds its connection). That directory must be fast and fresh.
**Why it matters here:** Direct push and device-to-device both need to route to the correct Pushy instance quickly.
**How it works (tiny example):** When a device connects, Pushy writes `deviceId -> pushyInstanceId` into the registry with a TTL. When you want to push to that device, you read that key to find which instance to talk to.
### Heartbeats, stale connections, and “silent failures”
**What it is:** Connections can die without clean TCP close signals (Wi‑Fi drops, NAT timeouts, device sleep). Heartbeats detect liveness; cleanup removes dead sockets.
**Why it matters here:** The blog describes failures where Pushy tried to send on a silently failed connection, hurting reliability.
**How it works (tiny example):** If Pushy sends a ping every 30s and expects a pong within 5s, missing pongs lets it close the connection and purge registry entries before a message delivery fails.
### Direct vs queued delivery, and why “status codes” change behavior
**What it is:** In queued delivery, the caller enqueues a message and moves on; delivery happens later and may be best-effort. In direct delivery, the caller gets an immediate response about delivery success/failure.
**Why it matters here:** Netflix shifted toward direct push because callers want feedback so they can retry and build stronger product behavior.
**How it works (tiny example):** A backend service sends “pause” directly. If Pushy returns “device offline”, the service can retry later or fall back to another channel instead of assuming delivery happened.
### Kafka as a device-discovery event log
**What it is:** Kafka stores events in ordered partitions. Consumers process those events to build derived state (here: device list per account).
**Why it matters here:** Device-to-device messaging needs “who else is online for this account?”, which is naturally built from a stream of connection/disconnection events.
**How it works (tiny example):** Pushy emits `DeviceConnected(accountId, deviceId, time)`; Device List Service consumes events and updates an in-memory / persisted map `accountId -> [devices...]`.
## 2. The problem
📄 From the source: Netflix wanted a push system that:
- Eliminates expensive client polling (RENO row updates).
- Enables partner-driven and backend-driven device actions (voice control).
- Scales from tens of millions → hundreds of millions of always-on connections.
- Delivers messages reliably (reported **99.999%** message delivery).
- Supports a growing set of product features that demand low latency and feedback (direct push status codes, device-to-device interactive messaging).
- Stays operationally stable for years while usage and partners continue to grow.
📄 From the source: Earlier architecture assumptions became limiting at scale:
- A **fixed-size** stream-processing job (Mantis) required manual scaling and manual rollouts.
- The registry store (Dynomite) had pain points around scaling manually as usage grew.
- Pushy’s historical **60k connections/instance** scaling point led to thousands of instances (cost) and pressure on load balancer connection limits.
- Reliability edge cases appeared where connections failed silently and stale connection tracking reduced delivery reliability.
## 3. The solution at a glance
```mermaid
flowchart LR
  subgraph Clients["Clients (Netflix app)"]
    TV["TV device"]
    Phone["Mobile device"]
    Web["Web app"]
  end
  LB["NLB / edge load balancer"]
  subgraph PushyFleet["Pushy fleet (WebSocket servers)"]
    P1["Pushy instance A"]
    P2["Pushy instance B"]
  end
  subgraph Backend["Backend services"]
    Voice["Voice service"]
    Reno["RENO origin service"]
    AppSvc["Feature service (games, companion)"]
  end
  Queue["Async message queue"]
  Proc["Message processor (Spring Boot)"]
  KV["KeyValue (Push Registry)"]
  PushLib["Push library (direct push client)"]
  Kafka["Kafka: device_connection_events"]
  DLS["Device List Service"]
  TV -->|"WebSocket connect"| LB
  Phone -->|"WebSocket connect"| LB
  Web -->|"WebSocket connect"| LB
  LB -->|"upgrades to WebSocket"| P1
  LB -->|"upgrades to WebSocket"| P2
  P1 <-->|"registry reads/writes"| KV
  P2 <-->|"registry reads/writes"| KV
  Voice -->|"enqueue (indirect)"| Queue
  Reno -->|"enqueue (indirect)"| Queue
  Queue --> Proc -->|"deliver to Pushy"| P1
  Queue --> Proc -->|"deliver to Pushy"| P2
  AppSvc -->|"direct push"| PushLib
  PushLib -->|"lookup target Pushy"| KV
  PushLib -->|"send message + get status"| P1
  PushLib -->|"send message + get status"| P2
  P1 -->|"emit connect events"| Kafka
  P2 -->|"emit connect events"| Kafka
  Kafka --> DLS
  DLS -->|"device list + subscriptions"| Phone
  Phone -->|"device-to-device message"| P1
  P1 -->|"route to target Pushy"| P2
  P2 -->|"deliver to target device"| TV
```
In one sentence: **Pushy is the connection plane** (hundreds of millions of sockets) and **the routing plane** (find the right connection via a registry), and Netflix evolved the surrounding components (message processor, registry, scaling, caching, reliability) so higher-level product teams can build low-latency, reliable push and cross-device messaging on top.
## 4. How it works — step by step
Running example (concrete): **A phone is used as a controller to pause playback on a TV in Companion Mode**. Both devices are on the same Netflix account.
### Numbered flow
1. **TV connects to Pushy**: TV opens HTTPS, upgrades to WebSocket, gets assigned to `Pushy instance B`.
2. **Pushy registers TV**: `Pushy B` writes `deviceId=tv-123 -> instance=B` into `KeyValue` with an expiry/TTL (details not given in the post).
3. **Phone connects to Pushy**: Phone upgrades to WebSocket, lands on `Pushy instance A`.
4. **Connection events feed discovery**: Pushy emits “device connected” events to a Kafka topic. The Device List Service consumes those events and updates `accountId -> [deviceIds online]`.
5. **Phone discovers TV**: Phone asks Device List Service for online devices on this account and sees `tv-123` is online.
6. **Phone sends a device-to-device message**: Phone sends a JSON message over its WebSocket to `Pushy A`: `{"type":"d2d","target":"tv-123","payload":{"cmd":"pause"}}`.
7. **Pushy A validates and routes**:
   - Validates the message and the sender identity (`PushUserAuth`).
   - Checks authorization: is phone allowed to target that TV?
   - Looks up `tv-123` routing in local cache; if missing, reads KeyValue.
8. **Pushy A forwards to Pushy B**: Pushy A forwards the message to Pushy B (the instance hosting the TV connection).
9. **Pushy B delivers to TV**: TV receives the message and pauses playback.
10. **Status returns**: Pushy B returns a status code to Pushy A; Pushy A sends it back to the phone (so the phone UI can show success or retry).
### Sequence diagram
```mermaid
sequenceDiagram
  participant Ph as Phone
  participant PA as PushyA
  participant KV as KeyValue
  participant KF as Kafka
  participant DL as DeviceListService
  participant PB as PushyB
  participant TV as TV
  TV->>PB: WebSocket connect
  PB->>KV: Write registry tv-123 -> PB
  PB->>KF: Emit DeviceConnected(tv-123)
  KF->>DL: Deliver connection event
  Ph->>PA: WebSocket connect
  PA->>KF: Emit DeviceConnected(phone-9)
  KF->>DL: Deliver connection event
  Ph->>DL: Get online devices for account
  DL-->>Ph: [tv-123, phone-9]
  Ph->>PA: Send d2d message target tv-123
  PA->>PA: Validate + authorize
  PA->>PA: Cache lookup target route
  alt Cache miss
    PA->>KV: Read tv-123 -> PB
    KV-->>PA: PB
  end
  PA->>PB: Forward message to tv-123
  PB->>TV: Deliver payload cmd=pause
  TV-->>PB: Ack
  PB-->>PA: Status OK
  PA-->>Ph: Status OK
```
## 5. Deep dive — internals
### Connection lifecycle and scaling on “connections per node”
In simple terms: **Pushy’s main job is to keep sockets open cheaply**. CPU is often low, so Netflix scales on *connection count* and uses periodic reconnects to rebalance.
📄 From the source: Pushy scales horizontally based on connection count (not CPU). Devices reconnect roughly every **30 minutes** with staggering, providing natural opportunities to rebalance connections.
🧠 Engineering knowledge: With long-lived connections, you can’t “move” an existing TCP socket to another instance; you can only influence *new* connections and reconnections. That’s why reconnect protocols are powerful operational levers.
Worked example (thundering herd intuition):
- 💭 Assumption / hypothetical: A node holds 200k connections. If it dies, up to 200k clients may reconnect quickly.
- If each reconnection handshake costs even 10ms of LB + server work, that’s “2,000 seconds of work” spread across the fleet, and it can create bursts that must be smoothed by staggering and autoscaling headroom.
ASCII sketch of the rebalance mechanism:
```
Time ---->
Clients staggered reconnects:
  C1 reconnects at T+2m
  C2 reconnects at T+7m
  C3 reconnects at T+9m
  ...
Fleet can add instances; reconnects distribute across new capacity.
```
### Raising instance density: 60k -> 200k connections/node (up to 400k)
In simple terms: Netflix reduced cost and LB pressure by **packing more connections per instance**, while managing the risk that each instance failure disconnects more clients.
📄 From the source: Past scaling target was **60,000 connections/instance**. Netflix tuned and selected instance types to run at **~200,000 average connections/node**, with breathing room to **~400,000** if needed.
📄 From the source: Netflix also enhanced autoscaling to scale **exponentially** when far past target connection count.
🧠 Engineering knowledge: The practical limits per node are usually memory (per-connection state), file descriptor limits, kernel TCP settings, and GC/heap behavior for JVM servers, plus per-node network bandwidth for message bursts.
Worked example (why density changes both cost *and* blast radius):
💭 Assumption / hypothetical: Suppose Pushy must hold \(300M\) concurrent connections.
| Target connections per instance | Instances needed for 300M | If one instance dies, reconnect surge size |
|---:|---:|---:|
| 60,000 | \(300M / 60k \approx 5,000\) | ~60,000 clients reconnect |
| 200,000 | \(300M / 200k \approx 1,500\) | ~200,000 clients reconnect |
| 400,000 (headroom) | \(300M / 400k \approx 750\) | ~400,000 clients reconnect |
The blog’s tradeoff is visible in the last column: higher density reduces fleet size and LB pressure, but increases the thundering herd per failure, which is why reconnect staggering + exponential autoscaling matter.
### Indirect push path: async queue + message processor
In simple terms: The indirect path is **fire-and-forget enqueue**, where a separate component drains the queue and calls Pushy to deliver messages.
📄 From the source: The prior message processor was a **Mantis** stream job: efficient but operationally rigid (fixed size, manual scale/rollouts).
📄 From the source: Netflix rewrote it as a **Spring Boot** service using paved-path components, enabling:
- Automatic horizontal scaling
- Canaries and safer rollouts
- Automated red/black deployments
- More observability
Table: why “efficient but rigid” becomes a problem at scale
| Dimension | Stream job (fixed sizing) | Autoscaled service |
|---|---|---|
| Scale up during spikes | Manual resize | Policy-driven scaling |
| Rollouts | Manual intervention | Automated + canary |
| Observability | Often custom | Standard platform integration |
| Operational load | Grows with scale | Can decrease with platform automation |
### Push Registry evolution: Dynomite -> KeyValue
In simple terms: Pushy needs fast lookups of **device → which Pushy instance**. Netflix moved from a Redis-based system that needed manual scaling to an abstraction that can scale “on autopilot”.
📄 From the source: Dynomite provided low latency and record expiry and supported auto-sharding and cross-region replication, but scaling became manually involved as Pushy grew.
📄 From the source: Netflix migrated to **KeyValue**, an internal “HashMap as a service”, and tuned it for Pushy’s low-latency needs. It now scales appropriately and serves low-latency reads.
Mermaid: conceptual data model
```mermaid
flowchart TD
  Dev["deviceId, accountId"] -->|"lookup"| KV["KeyValue store"]
  KV --> Route["pushyInstanceId"]
  KV --> Meta["connection metadata (example: auth scope, device type)"]
```
🧠 Engineering knowledge: A registry like this is effectively a directory service with very high read QPS. Typical tricks are TTLs, write-on-connect, delete-on-disconnect, and caching hot entries in Pushy nodes and client libraries.
### Direct push: why “status codes” shift behavior
In simple terms: Direct push turns push delivery into something closer to a **synchronous RPC** with immediate success/failure feedback.
📄 From the source: Direct push uses a **Push library** to:
1. Look up the target device’s connected Pushy in the registry.
2. Send directly to that Pushy (skip queue).
3. Return a status code indicating delivery success/failure.
📄 From the source: Direct push has become the majority: over a recent 24 hours, **~160k messages/sec** direct vs **~50k messages/sec** indirect.
🧠 Engineering knowledge: With synchronous feedback, callers can implement explicit retries, fallbacks, and user-visible states (“TV offline”), improving product reliability even if underlying connectivity is imperfect.
### Device List Service: discovery and subscriptions
In simple terms: Device-to-device messaging needs a “who’s online” list for an account. Netflix builds that list by consuming connection events from Pushy.
📄 From the source: Pushy sends device connection information over a Kafka topic to a Device List Service, which keeps track of device lists per account. Devices can subscribe to events to learn when devices come online and become pairable.
```mermaid
flowchart LR
  P["Pushy instances"] -->|"DeviceConnected/Disconnected events"| K["Kafka topic"]
  K --> D["Device List Service"]
  D -->|"query: online devices"| C["Client (phone/TV)"]
  D -->|"push: subscription event"| C
```
🧠 Engineering knowledge: This is a common pattern: turn an event stream into a materialized “read model” (a device list) optimized for quick queries and notifications.
### Device-to-device routing: two-hop via Pushy instances
In simple terms: Source device talks to its Pushy; Pushy forwards to the target’s Pushy; target Pushy delivers to the target device.
📄 From the source: The routing steps are explicitly numbered in the blog (source device → Pushy → registry → target Pushy → target device → status return).
ASCII sketch (matching the blog’s numbered flow):
```
(1) Phone -> Pushy A  : d2d(target=TV)
(2) Pushy A -> KV     : lookup TV -> Pushy B
(3) Pushy A -> Pushy B: forward payload
(4) Pushy B -> TV     : deliver
(5) Pushy B -> Pushy A -> Phone : status
```
### Messaging protocol layering: transport vs app protocol
In simple terms: Pushy defines a **generic JSON envelope** so the transport stays stable while app teams evolve their own higher-level messages.
📄 From the source: Netflix describes a layered protocol: client app protocol built on top of device-to-device protocol built on top of Pushy.
```mermaid
flowchart TD
  L3["Client app protocol (feature-specific)"] --> L2["Device-to-device JSON envelope"]
  L2 --> L1["Pushy transport (WebSocket routing + delivery)"]
```
🧠 Engineering knowledge: This layering helps avoid tight coupling: the transport team maintains routing, security, observability, and reliability; feature teams iterate on message schemas and semantics.
### Netty pipeline and the “don’t block event loop” rule
In simple terms: Each WebSocket connection has a Netty handler pipeline. Pushy parses inbound messages and then offloads slow tasks to async workers so the event loop can keep servicing I/O for many connections.
📄 From the source: The blog names internal components:
- `PushClientProtocolHandler` extends Netty’s `ChannelInboundHandlerAdapter`
- It processes inbound WebSocket messages in `channelRead`
- For device-to-device messages it hands off to `DeviceToDeviceManager`
📄 From the source: `DeviceToDeviceManager` does validation, bookkeeping, and triggers async calls for authorization, registry lookup (cache first, datastore second), forwarding, and metrics.
```mermaid
flowchart LR
  subgraph Conn["One client connection (Netty)"]
    EL["Event loop thread"]
    H["PushClientProtocolHandler"]
  end
  M["DeviceToDeviceManager"]
  W["Async worker pool"]
  Cache["Local cache"]
  KV["KeyValue"]
  Peer["Peer Pushy instance"]
  EL --> H --> M
  M --> W
  W --> Cache
  W -->|"miss"| KV
  W --> Peer
```
🧠 Engineering knowledge: The event loop should do fast work only (decode/encode, enqueue tasks). Anything with variable latency (datastore, network, crypto, auth) is usually pushed to separate executors to prevent head-of-line blocking.
### Security controls: authenticated sockets, rate limiting, authorization
In simple terms: Device-to-device messaging is powerful and dangerous unless constrained. Netflix protects it by requiring authenticated connections and limiting who can message whom.
📄 From the source: Pushy:
- Requires authenticated WebSocket connections over HTTPS.
- Adds rate limiting.
- Adds authorization checks to ensure devices can only target allowed devices.
Table: what each control prevents
| Control | Prevents |
|---|---|
| Authenticated connections | Anonymous abuse and spoofing device identity |
| Rate limiting | Flooding Pushy with messages, degrading service for others |
| Authorization checks | Sending arbitrary data to devices not associated with the account/pairing policy |
### Latency improvements via caching (median <1ms, p99 <4ms)
In simple terms: Registry lookups are fast but not free. For interactive device-to-device messaging, Netflix caches routing and authorization data to avoid datastore calls in the hot path.
Worked example (cache miss vs cache hit in the device-to-device hot path):
| Case | Operations performed by `DeviceToDeviceManager` | Expected latency shape |
|---|---|---|
| Cold / cache miss | Validate + authorize → **KeyValue read** for `targetDevice -> targetPushy` → forward | Higher median and worse p99 (remote datastore call in the path) |
| Warm / cache hit | Validate + authorize → **local cache read** → forward | Much lower median and p99 (no remote call) |
📄 From the source: Pushy caches:
- Which Pushy instance the target device is connected to
- The device’s allowed list of targets
📄 From the source: With caching removing KV from the hot path, Netflix reduced device-to-device handling latency to:
- Median: **< 1 ms**
- p99: **< 4 ms**
📄 From the source: When KeyValue latency had brief spikes, device-to-device latency did not increase much because cached requests avoided KV.
## 6. Scaling & performance math
💭 Assumption / hypothetical: Use the blog’s reported “hundreds of millions” as \(300M\) concurrent connections to illustrate the magnitude.
### Instance count impact of raising connection density
- Old target: \(60{,}000\) connections/instance
  \(300{,}000{,}000 / 60{,}000 \approx 5{,}000\) Pushy instances
- New target: \(200{,}000\) connections/instance
  \(300{,}000{,}000 / 200{,}000 \approx 1{,}500\) Pushy instances
That’s ~3.3× fewer instances (and therefore fewer hosts, lower LB pressure, and usually lower cost), at the cost of larger reconnect bursts per node failure.
### Why CPU isn’t the scaling metric
📄 From the source: Pushy CPU remains low because most connections are idle “parked and waiting.”
🧠 Engineering knowledge: Connection-heavy servers are often memory- and kernel-limit bound, not CPU-bound. Using CPU for autoscaling would miss the real bottleneck (FDs, heap, per-connection buffers) until it’s too late.
### Message volume context
📄 From the source: Pushy regularly reaches **300k messages/sec**. Direct push alone averaged **~160k/sec** in a recent 24-hour window.
💭 Assumption / hypothetical: If a message averages 1 KB on the wire, then 300k/sec is ~300 MB/sec aggregate egress across the fleet. That’s plausible only because it’s distributed across many nodes and because most nodes are idle most of the time.
### Latency budgets for interactive features
📄 From the source: Device-to-device routing achieved **<1ms median** and **<4ms p99** (Pushy receive → Pushy respond).
🧠 Engineering knowledge: Achieving <4ms p99 strongly suggests the hot path avoids remote calls most of the time (hence caching), and that Netty event loop blocking is aggressively avoided.
## 7. Design decisions & alternatives
### Storage for the Push Registry: Dynomite vs KeyValue vs “roll your own”
| Option | Pros | Cons | When to choose |
|---|---|---|---|
| Dynomite (Redis-based) | Very low latency, TTL/expiry is natural, mature operational experience | Manual scaling became painful at Pushy’s growth | When you can staff/own scaling or the workload is stable |
| KeyValue abstraction | “Autopilot” scaling, storage engine flexibility, tuned for SLOs | Adds an abstraction layer, still needs careful caching for extreme tail latency | When you want platform-managed scaling and a consistent dev experience |
| Bespoke registry service | Can tailor exactly to Pushy’s semantics (leases, sessions, etc) | High engineering + ops burden, tricky correctness | When off-the-shelf KV doesn’t meet routing freshness/consistency needs |
📄 From the source: Netflix chose KeyValue and was “extremely satisfied” after tuning it for Pushy.
### Indirect vs direct push
| Dimension | Indirect (queue) | Direct (Push library) |
|---|---|---|
| Caller feedback | None / delayed | Immediate status code |
| Latency | Queue + processor adds delay | Lower (lookup + deliver) |
| Spike handling | Queue absorbs bursts | Needs caller-side throttling/backpressure |
| Simplicity for callers | Easy “enqueue and forget” | Requires handling delivery errors/retries |
📄 From the source: Netflix shifted toward direct push; it’s now the majority of traffic.
### WebSockets vs polling vs SSE
🧠 Engineering knowledge:
- **Polling** is simplest but explodes backend QPS and burns device resources at scale.
- **SSE (Server-Sent Events)** is unidirectional (server → client) and doesn’t fit device-to-device flows without extra channels.
- **WebSockets** provide bidirectional messaging, enabling both push-to-device and device-to-device via the same transport.
Netflix’s expanding feature set (device-to-device, subscriptions, interactive control) aligns naturally with WebSockets.
## 8. Failure scenarios & operations
| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Pushy node crash | Connection drops, reconnect spikes, health checks | Many devices reconnect at once (thundering herd) | Autoscale up, rely on staggered reconnect | Exponential scaling, headroom, good reconnect jitter |
| Silent connection failure (stale socket) | Heartbeat timeouts, send failures | Messages appear delivered but aren’t | Cleanup stale connections, force reconnect | More heartbeats, idle cleanup, better tracking (as in blog) |
| KeyValue latency spike | KV read latency metrics, error rates | Direct push and cache-miss routing slows | Serve from cache, degrade gracefully | Cache hot entries, isolate KV issues, timeouts/circuit breakers |
| Cache staleness (wrong target Pushy) | Delivery failures, retry metrics | Extra hops and retries | Re-read KV on failure, refresh cache | TTLs, invalidate on disconnect events |
| Kafka / Device List lag | Consumer lag metrics | Device discovery stale | Catch up, rebuild state | Sizing partitions/consumers, backpressure handling |
| Abuse (device spamming messages) | Rate-limit counters, auth failures | Latency degradation, possible outages | Throttle/ban, shed load | Auth + rate limiting + quotas |
| Message processor bad rollout | Canary alarms, error rates | Indirect push delays/drops | Roll back, red/black switch | Canary + automated deployments (reason for rewrite) |
## 9. Critical evaluation
Strengths (what Netflix did well):
- **Correct scaling metric choice**: scaling on connections (not CPU) matches the real resource constraints.
- **Operational maturity**: rewrite of message processor prioritized canaries, rollouts, and observability, reducing human toil.
- **Layered protocol approach**: transport stays stable while feature teams iterate quickly.
- **Performance discipline**: caching + async offloading protects tail latency and event loops.
Potential risks / hidden assumptions:
- **Higher density amplifies failure blast radius**: more connections per node increases reconnect surge and can create cascading overload if headroom is insufficient.
- **Registry correctness is foundational**: direct push and device-to-device both depend on fast, accurate routing. Cache staleness and split-brain scenarios must be managed carefully.
- **Authorization complexity grows with features**: as more device-to-device use cases appear (games, live, subscriptions), policy complexity can increase; mistakes become security incidents.
- **Observability at this scale is hard**: “metrics service that occasionally delivers a message” is funny but true; metric correctness and alert tuning become critical.
Improvements (reasonable next steps, consistent with the blog’s direction):
- 🧠 Engineering knowledge: End-to-end message tracing (the blog lists it as future work) is especially valuable for debugging multi-hop routing and tail latency outliers.
- 🧠 Engineering knowledge: Consider explicit backpressure signals to callers for direct push so spikes don’t overload routing layers.
## 10. Interview angle (Staff / Principal)
How to present this design in an interview:
- Start with the **problem statement**: “Polling at Netflix scale is expensive; we need low-latency server-to-device and device-to-device messaging with high reliability.”
- Highlight the **two key architectural pillars**:
  - A **connection plane** (Pushy fleet holding sockets) scaled by connection count.
  - A **routing plane** (Push Registry) enabling direct routing and cross-device forwarding.
- Then explain **evolution steps** and why: operational automation (Spring Boot message processor), storage evolution (Dynomite → KV), scaling density (60k → 200k), and reliability fixes (heartbeats/cleanup).
Follow-up questions (with model answers):
1) **Q: Why scale on “connections” rather than CPU?**
<details><summary>Answer</summary>
Pushy nodes hold mostly idle sockets; CPU stays low even when nearing kernel/memory/file-descriptor limits. Scaling on CPU would under-react and fail late. Connection count is a more direct proxy for memory and FD usage and reconnect blast radius.
</details>
2) **Q: What breaks first when you raise connections/node?**
<details><summary>Answer</summary>
Typically memory (per-connection state), file descriptors, kernel TCP buffers, GC pauses, and tail latency during message bursts. Operationally, the failure blast radius increases: a node crash forces more clients to reconnect simultaneously.
</details>
3) **Q: Why does direct push change product behavior?**
<details><summary>Answer</summary>
Direct push returns immediate delivery status, enabling retries and explicit user feedback (“device offline”). The indirect queue path is best-effort and decoupled, which hides failures and increases time-to-detect for the caller.
</details>
4) **Q: How do you avoid blocking Netty’s event loop in device-to-device routing?**
<details><summary>Answer</summary>
Keep parsing/validation minimal on the event loop, then offload variable-latency tasks (KV reads, authorization checks, peer forwarding) to async worker pools. That prevents head-of-line blocking for many connections handled by the same loop thread.
</details>
5) **Q: What are the key correctness properties for the Push Registry?**
<details><summary>Answer</summary>
Routing must be fresh (device moved to new instance after reconnect), reads must be low-latency, and stale entries must expire. You also need safe handling when routing is wrong: retry by re-reading registry, and avoid message loss or misdelivery.
</details>
Common mistakes candidates make:
- Treating WebSockets as “just HTTP but longer” and missing event-loop/tail-latency implications.
- Using CPU autoscaling for a connection-heavy service.
- Ignoring thundering herd and reconnect storms.
- Treating “device-to-device” as only transport, forgetting authorization/rate limiting.
## 11. Key insights & reusable patterns
- **Scale on the bottleneck metric**, not the default platform metric (connections vs CPU).
- **Use reconnects as a control surface** for rebalancing long-lived connections.
- **Separate transport from app protocol** so many teams can innovate on top of stable infrastructure.
- **Offload slow work from event loops** to protect tail latency at high concurrency.
- **Platformize operations** (canary/red-black/observability) early once the system becomes mission critical.
## 12. Common misconceptions
- “WebSockets automatically reduce cost.”
  WebSockets reduce polling QPS, but they add cost in always-on connection state, memory, and operational complexity.
- “If CPU is low, the service is underutilized.”
  Connection-heavy systems can be memory/FD/network constrained even at low CPU.
- “Device-to-device messaging is ‘free’ once sockets exist.”
  Routing, authorization, rate limiting, discovery, and observability are substantial additional systems.
## 13. Revision cheat sheet
- **Pushy**: persistent WebSocket server for Netflix devices.
- **Scale**: hundreds of millions of connections, ~300k msgs/sec, ~99.999% delivery.
- **Registry**: device → Pushy mapping, moved from Dynomite to KeyValue.
- **Paths**:
  - Indirect: service → queue → message processor → Pushy
  - Direct: service → Push library → Pushy (status code)
  - Device-to-device: device → Pushy → Pushy → device (status code)
- **Latency**: cache routing/auth to avoid KV in hot path (<1ms median, <4ms p99).
- **Reliability**: more heartbeats + idle cleanup to reduce stale connections.
## 14. Self-test questions
1) Why is polling costly at Netflix scale, and how do WebSockets change the request pattern?
<details><summary>Answer</summary>
Polling creates traffic even when nothing changes. WebSockets keep a connection open so the server sends only when an update exists, dramatically reducing unnecessary requests.
</details>
2) Why does Pushy scale on connections rather than CPU?
<details><summary>Answer</summary>
Most connections are idle, so CPU is low even near resource limits like memory and file descriptors. Connection count is a better predictor of saturation and failure blast radius.
</details>
3) What operational features did the Spring Boot rewrite of the message processor unlock?
<details><summary>Answer</summary>
Automatic horizontal scaling, safer canary releases, automated red/black rollouts, and improved observability.
</details>
4) What are the two biggest risks of increasing connections per instance?
<details><summary>Answer</summary>
Higher per-node resource pressure (memory/FD/kernel limits) and a larger thundering herd when a node fails, because more clients reconnect at once.
</details>
5) Walk through the device-to-device routing hops.
<details><summary>Answer</summary>
Source device sends to its Pushy, that Pushy looks up target routing in the registry (cache/KV), forwards to the target’s Pushy, which delivers to the target device, and status returns back along the path.
</details>
6) Why is “don’t block the event loop” crucial in Netty-based servers?
<details><summary>Answer</summary>
An event loop thread services many connections. If it blocks on a slow call, all pending I/O for those connections stalls, creating tail latency and potentially causing disconnects/timeouts.
</details>
7) What does caching remove from the hot path, and what latencies did Netflix report?
<details><summary>Answer</summary>
Caching removes KeyValue registry reads (and often authorization lookups) for repeated requests. Netflix reported <1ms median and <4ms p99 device-to-device routing latency.
</details>
## ✅ Source coverage map
| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Intro | Pushy maintains persistent WebSockets; avoids polling; huge scale and 99.999% reliability | 📰 intro; TL;DR; §2 |
| Reported scale | Hundreds of millions concurrent connections; hundreds of thousands msgs/sec; 99.999% | 📰 intro; TL;DR; §6 |
| History & motivation | Two initial use cases: voice control and RENO | 📰 History & motivation; §2 |
| Alexa diagram | Voice command → apiproxy → voice service → queue → processor → Pushy → device | 📰 voice control retelling; §3 architecture; §5 indirect path |
| RENO polling pain | TV UI polled every few seconds; WebSockets reduced requests and device cost | 📰 RENO retelling; §1 WebSockets prerequisite; §2 |
| Client Reach | Rolled out to initial devices; expanded to nearly a billion; supports older devices | 📰 Client Reach; Keywords (Candidate device, TLS/HTTPS, encryption layer) |
| Growth numbers | Over 5 years: tens of millions → hundreds of millions; 300k msgs/sec | 📰 Growth; §6 message volume context |
| Reliability number | Maintained 99.999% delivery over last few months; shows 2-week graph | 📰 Reliability; §8 failures table; §6 latency/reliability context |
| Ecosystem changes image | Diagram of related services and changes | §3 architecture diagram; §5 deep dive components |
| Message processor (Mantis) | Old processor was Mantis stream job, fixed size, manual scaling and rollouts | 📰 Message processor; §5 indirect path |
| Message processor rewrite | Rewrote as Spring Boot service with autoscaling, canaries, red/black, observability | 📰 Message processor; §5 indirect path; interview Q3 |
| Rewrite timeline | Rewrite completed mid-2023; component “zero touch” | 📰 Message processor; §5 indirect path |
| Push Registry (Dynomite) | Used Dynomite (Redis wrapper) for low latency + expiry; pain scaling manually | 📰 Push Registry; §5 Dynomite -> KV; design alternatives |
| KeyValue intro | KV is “HashMap as a service”, abstraction over storage engine | 📰 Push Registry; Keywords (KeyValue, storage engine) |
| KV migration result | Tuned KV; autopilot scaling; very low latency | 📰 Push Registry; §5 Dynomite -> KV |
| Scaling characteristics | Pushy CPU low; scales on connection count; uses reconnect every ~30 min | 📰 Scaling; §5 connection lifecycle; prerequisites |
| Old connection target | Added instances at 60k connections/instance | 📰 Scaling; §5 raising density; §6 math |
| Cost + NLB limits | Thousands of instances costly; NLB connection limits drive sharding | 📰 Scaling; prerequisites LB/NLB; §6 |
| New density target | 200k average connections/node, up to 400k | 📰 Scaling; §5 raising density; §6 math |
| Density tradeoff | More connections/node increases thundering herd on node down | 📰 Scaling; §5 lifecycle; §8 failures |
| Exponential autoscaling | Scale faster after higher thresholds | 📰 Scaling; §5 raising density |
| Reliability edge cases | Silent failures and stale connections; improvements with heartbeats/cleanup | 📰 Reliability; §1 heartbeats prerequisite; §5 reliability; failures table |
| Direct push | Push library bypasses queue; registry lookup; status code feedback | 📰 direct push; §5 direct push |
| Direct vs indirect numbers | 24h: 160k msgs/sec direct vs 50k indirect | 📰 direct push; TL;DR; §6 |
| Device-to-device messaging | Bidirectional connections enable cross-device messaging for games/companion | 📰 device-to-device; §4 running example; §5 routing |
| Device List Service diagram | Pushy emits events via Kafka to service tracking device list per account | 📰 Device List Service; §3 and §5 diagrams; prerequisites Kafka |
| Routing steps diagram | 1..5 steps for device-to-device message and status | 📰 routing steps; §4 flow + sequence; §5 ASCII sketch |
| JSON protocol | Basic JSON-based protocol; transport vs app protocol layering | 📰 protocol; §5 layering diagram |
| Timeline for d2d | Majority built Oct 2022; only small tweaks since | 📰 protocol; Keywords; §5 protocol section |
| d2d volume number | Average 1000 device-to-device msgs/sec and growing | 📰 device-to-device; TL;DR; §6 |
| Netty handler details | PushClientProtocolHandler, ChannelInboundHandlerAdapter, channelRead, DeviceToDeviceManager | 📰 Netty details; §5 Netty pipeline |
| Async + metrics | Async to avoid event loop blocking; metrics on cache hits, datastore calls, delivery, pcts | 📰 Netty details; §5 Netty pipeline; keywords |
| Security section | Authenticated HTTPS WebSockets, rate limiting, authorization checks | 📰 Security; §5 Security controls; failures table |
| Latency section | Caching reduces KV on hot path; median <1ms, p99 <4ms | 📰 Latency; §5 latency caching; §6 budgets |
| KV issue note | KV sometimes had elevated read latencies; caching reduced impact | 📰 Latency; §5 latency caching; §8 KV spike |
| Cultural aspects | Iterative development, prototypes, multi-team trust/relationships, show-and-tell | 📰 Cultural aspects; §11 patterns |
| Future section | Mentions proxying, tracing, global broadcast, subscriptions, future posts | 📰 future; §9 improvements; keywords |
| Closing + thanks | Credits colleagues and partners | 📰 cultural/future close |
## References
- Netflix TechBlog: [Pushy to the Limit: Evolving Netflix’s WebSocket proxy for the future](https://netflixtechblog.com/pushy-to-the-limit-evolving-netflixs-websocket-proxy-for-the-future-b468bc0ff658)
