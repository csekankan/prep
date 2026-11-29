# HTTP/2 in infrastructure: Ambry network stack refactoring — Explained
> **Source:** [HTTP/2 in infrastructure: Ambry network stack refactoring](https://www.linkedin.com/blog/engineering/optimization/http-2-in-infrastructure-ambry-network-stack-refactoring) · LinkedIn Engineering · August 24, 2021
> **Concept:** 09-scalability-performance-and-reliability
> **Related sources used:** none
> **Access notes:** fetched directly from local cache; images not captured, diagrams recreated from text
> **Reading time:** ~55 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: **Ambry** is LinkedIn’s geo-distributed object store (blob store) that stores **tens of petabytes** of data (photos, videos, resume uploads, and internal binary data). Ambry has been stable and easy to operate in production, but the team hit a **network bottleneck between Ambry frontends and storage nodes** as the system scaled and as **SSL/TLS** became required for communication.

📄 From the source: Ambry has three main pieces:
- **Frontends**: stateless HTTP servers for clients, route requests to storage nodes.
- **Storage nodes**: persist data, compact it, replicate it.
- **Cluster manager**: manages membership.

📄 From the source: Ambry uses a “handle store” model:
- On **PUT**, the frontend generates a **Blob ID** and writes the blob to multiple storage replicas in parallel. Once a **quorum** succeeds, it returns the Blob ID to the client.
- On **GET**, the frontend uses the Blob ID to pick the partition and fetches from replicas. It can send to one replica first and delay the second request using an **AdaptiveOperationTracker** that waits until the first request exceeds the **95th percentile** (P95) of observed latency, then issues another.

📄 From the source: Before this refactor, frontends spoke to storage nodes using a **custom TCP socket protocol**:
- The frontend “router library” contained a **Java NIO selector** based non-blocking client. It handled all requests/responses on **one async thread**, and the number of clients could scale by creating multiple router instances (usually based on CPU cores).
- Storage nodes ran a classic threaded TCP server:
  - **1 acceptor** thread for new connections
  - **N processor** threads, each with a selector reading sockets
  - **M handler** threads doing request work and handing responses back to processors for writes
- Each frontend kept a **pool of live connections to all storage nodes**.

📄 From the source: This worked when Ambry had “hundreds” of storage nodes and total storage was **< 5 PB**, but broke down as clusters grew and TLS was required:
- **File descriptor exhaustion**: too many sockets per frontend. They raised OS ulimit from **200K → 500K** as a mitigation.
- **Connection pool exhaustion**: the old protocol did **not** support multiplexing. A connection was occupied until its response was fully read. With plaintext this was manageable, but with SSL/TLS, connections stayed occupied longer (handshake + encryption/decryption overhead), so the pool would exhaust and latency would spike. They added **30 pre-warmed connections per (frontend, storage node)** pair to mitigate handshake latency, but fundamental occupancy remained.
- **Bad SSL performance in JDK**:
  - Java `SSLEngine` was not CPU efficient.
  - They observed it used smaller TLS packets (**16 KB**) than OpenSSL (**64 KB**) in a comparison from Netty’s author (Norman Maurer), likely impacting throughput.
- **More tuning burden after enabling SSL**:
  - High SSL handshake latency at first, mitigated with connection warmup.
  - Extra memory copy for encryption/decryption caused memory pressure; they increased JVM memory.
  - Their SSL transmission path issued small I/Os; they added batching.
  - To compensate for SSL-induced latency, they added a thread pool for encryption/decryption so the selector polling thread wasn’t blocked.

📄 From the source: They could mitigate file descriptors and some tuning, but the remaining issues were **fundamental bottlenecks** that blocked (a) cluster expansion, (b) very large blobs, and (c) optimal performance. So they redesigned the network stack between frontend and storage.

📄 From the source: The design goals for the next-generation network stack were:
1) **Improved SSL performance**
2) **Connection multiplexing** (to improve scalability and performance as the cluster grows)
3) A high-performance **single-client → multiple-servers** implementation on the frontend
4) A good network framework to reduce tuning time

📄 From the source: Their technology choice was **Netty-based HTTP/2**:
- **Netty** was already widely used at LinkedIn (Venice, Espresso, Rest.li).
- Netty is event-driven and offers a **JNI-based SSLEngine** (often backed by OpenSSL), which addresses SSL CPU cost.
- **HTTP/2** provides **connection multiplexing** and other performance-focused features (latency, resource usage).
- HTTP/2’s **binary framing layer** let them encapsulate their existing custom binary protocol messages inside HTTP/2 DATA frames, avoiding an invasive rewrite.
- They used Netty’s HTTP/2 implementation (`netty 4.1.54-Final` in the post).

📄 From the source: Implementation summary:
- **Storage nodes**: adopt a classic Netty pipeline. Handlers decode inbound messages and pass them to existing I/O threads for persistence/fetch. Responses go back through outbound pipeline.
- **Frontends**: build `Http2NetworkClient`, the core: a multi-connection, multiplexing, async client built on Netty HTTP/2.
  - **Multi-connection**: each frontend creates a fixed number of HTTP/2 connections per storage node, managed by `Http2MultiplexedChannelPool`, chosen round-robin.
    - They note one H2 connection is often enough for web apps, but Ambry needs multiple connections for:
      - **Availability** (avoid a single-connection failure domain; reconnecting is costly)
      - **Throughput** (a single TCP connection has throughput limits due to flow control/buffers and TCP head-of-line effects)
  - They ran a throughput experiment: 1 frontend connected to **300 storage nodes**, 10 Gbps NICs, moderate load.
    - 1 connection: **732 MB/s**
    - 2 connections: **891 MB/s**
    - 4 connections: **963 MB/s**
    - 8 connections: **971 MB/s**
  - **Multiplexing**: each request gets a new HTTP/2 **stream channel** from the pool (many concurrent streams on one connection).
  - **Asynchronous**: `Http2NetworkClient` uses a single async thread; thanks to Netty’s event loop and Promises, operations like acquire connection/stream and `writeAndFlush` are async and avoid blocking that thread.
  - **Protocol encapsulation**:
    - Keep existing binary message formats.
    - Replace `ByteBuffer` with Netty `ByteBuf` to integrate with Netty memory management and pipelines.
    - Use an adaptor (`AmbrySendToHttp2Adaptor`) to slice protocol bytes into HTTP/2 DATA frames.
  - Leverage open-source code as a starting point for multi-connection multiplexing clients (linked in the post).

📄 From the source: Rollout strategy:
- Run **dual-protocol mode** on storage nodes to prevent cluster-level failures and data inconsistency.
- Storage nodes serve old socket protocol and new HTTP/2 on **different ports**.
- Frontends roll out with canaries and can **roll back** by switching back to sockets.
- They gradually validated changes and enabled HTTP/2 in all production clusters.

📄 From the source: Performance results:
- **Production under regular load** improved:
  - Socket SSL: **Memory 6.6 GB**, **CPU 7–10%**, **router→server latency P95 100 ms**
  - HTTP/2 SSL: **Memory 4.9 GB**, **CPU 4%**, **router→server latency P95 38 ms**
- **Load tests** comparing socket SSL vs HTTP/2 SSL showed significantly lower latency for HTTP/2 (Figure 1). The improvement came from both Netty’s SSLEngine and HTTP/2 multiplexing.
- **Stability / multiplexing**:
  - Socket SSL often hit **connection exhaustion**; requests waited for pool slots. Increasing pools increased heap and GC work.
  - Connection exhaustion correlated strongly with **latency spikes** (Figures 2–3).
  - With HTTP/2 multiplexing, connections were no longer a problem and latency spikes improved (red curve in Figure 3).
  - Socket: **30 connections per (frontend, storage node)**.
  - HTTP/2: **4 HTTP/2 connections** per (frontend, storage node).
- **TCP buffer tuning**:
  - Default OS TCP buffer sizes are typically **128–512 KB**.
  - Ambry blobs can be **4 MB** in some use cases, and HTTP/2 multiplexing shares TCP connections, so they set **4 MB TCP buffers** in production.
- **HTTP/2 tuning**:
  - Tuned **initial stream flow-control window** and **max frame size**.
  - Defaults: **64 KB window**, **16 KB frame**.
  - For MB-size blobs, small windows/frames force many frames and round trips, so they increased both to **4 MB**.
  - They initially still saw small frames; root cause was Netty’s `WriteBufferHighWaterMark`: Netty uses `min(window, WriteBufferHighWaterMark)` as the effective frame size. After raising `WriteBufferHighWaterMark`, they finally saw large frames.
  - Figure 4 compares 64 KB vs 4 MB initial window (both with 4 MB `WriteBufferHighWaterMark` and 4 MB TCP buffers).

📄 From the source: Summary:
- HTTP/2 solved the network bottlenecks between Ambry frontends and storage nodes.
- Netty (event loop efficiency, OpenSSL integration, memory management) + HTTP/2 multiplexing delivered lower latency, lower CPU/memory usage, and better stability.
- This enabled larger cluster scale and throughput-oriented workloads, and has been stable in production for months.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Ambry | LinkedIn’s geo-distributed object store (blob store) with stateless frontends and storage nodes that persist/replicate blobs. |
| Blob / object | A binary payload (e.g., photo/video) stored and retrieved by ID. |
| Blob ID | A handle returned to clients on PUT, later used to locate the blob’s partition for GET. |
| Frontend (Ambry) | Stateless HTTP tier that generates Blob IDs, selects partitions, and fan-outs requests to storage replicas. |
| Storage node | Server that stores blob data on disk, compacts, and replicates partitions. |
| Cluster manager | Ambry component responsible for tracking cluster membership and partition placement. |
| Partition | A shard of the blob namespace, typically replicated across multiple storage nodes. |
| Replica | A copy of a partition on a storage node, used for durability/availability. |
| Quorum | “Enough replica acks” to consider a write successful, so the system can tolerate some failures. |
| Router library | Frontend-side code that communicates with storage nodes (old custom protocol and new Http2NetworkClient). |
| AdaptiveOperationTracker | A frontend mechanism for GET that can delay sending additional replica requests until the first request exceeds an observed P95 latency threshold. |
| Custom TCP protocol | Ambry’s original binary protocol carried over a pool of TCP connections between frontends and storage nodes. |
| Java NIO selector | Event-driven I/O primitive used by the old frontend client to handle many sockets from one thread. |
| Connection pool | Set of pre-established TCP connections between frontend and storage nodes to avoid connection setup costs and reuse TLS sessions. |
| Multiplexing | Running multiple concurrent request/response exchanges over a smaller number of connections (key goal of HTTP/2). |
| HTTP/1.1 connection pools | Typical approach for concurrency without multiplexing: many TCP connections, one in-flight request at a time per connection (in the blog’s old stack, effectively). |
| HTTP/2 | HTTP revision with binary framing and stream multiplexing over a single TCP connection, plus flow control and header compression (HPACK). |
| HTTP/2 stream | Independent bidirectional logical channel within an HTTP/2 connection; many streams can be in-flight concurrently. |
| Binary framing layer | HTTP/2 encoding that splits data into frames (e.g., DATA frames) for transmission, enabling multiplexing and flow control. |
| Flow control window | Per-stream/per-connection credit limiting how much data can be in-flight; too small increases round trips for large transfers. |
| Frame size | Maximum payload per HTTP/2 frame; too small increases framing overhead and round trips. |
| Netty | Java networking framework built around event loops, channel pipelines, and efficient buffers; used here for HTTP/2 and TLS. |
| Event loop (Netty) | Single-threaded loop that drives reads/writes and runs callbacks for a set of channels, reducing thread/lock overhead. |
| Channel pipeline (Netty) | Ordered chain of handlers that decode/encode inbound/outbound messages. |
| `ByteBuf` | Netty’s byte buffer type (often pooled), replacing `ByteBuffer` to integrate with Netty’s I/O and memory management. |
| Promise / Future (Netty) | Async primitive used to compose non-blocking operations like acquiring connections/streams and writing. |
| `Http2NetworkClient` | Frontend-side Netty HTTP/2 client introduced by the refactor: multi-connection, multiplexing, async. |
| `Http2MultiplexedChannelPool` | Component that manages a fixed number of HTTP/2 connections per storage node and hands out stream channels round-robin. |
| `AmbrySendToHttp2Adaptor` | Adapter that slices Ambry protocol bytes into HTTP/2 DATA frames for sending. |
| TLS / SSL | Transport security layer providing encryption and integrity, but adds handshake + per-record crypto cost. |
| TLS handshake | Connection setup phase where peers negotiate cipher suites, authenticate, and derive keys; adds latency especially with many connections. |
| `SSLEngine` | Java TLS implementation; the blog notes JDK’s version is CPU-inefficient vs Netty’s JNI-based engine. |
| OpenSSL | Widely used native TLS library; in Netty setups, often provides faster crypto and larger record sizes. |
| File descriptor (FD) | OS handle for sockets/files; running out prevents opening more connections. |
| Head-of-line blocking (TCP) | If a TCP segment is lost, later bytes in the same connection can’t be delivered until retransmitted; affects multiplexed protocols too. |
| TCP buffer | OS/kernel memory that holds send/receive data; too small can throttle throughput for large payloads. |
| `WriteBufferHighWaterMark` | Netty threshold used for backpressure; in Netty HTTP/2 it can cap effective frame sizes. |
| Canary rollout | Deploying to a small set of hosts first to validate performance/correctness before full rollout. |
| Dual-protocol mode | Serving both old and new protocols simultaneously (different ports) to reduce rollout risk and allow quick rollback. |

## TL;DR (5 bullets max)

- **Ambry’s old socket + TLS design scaled poorly**: too many connections/file descriptors, connection pool exhaustion, and expensive TLS crypto in the JDK.
- **Netty + HTTP/2 fixed the fundamentals**: fewer connections via multiplexed streams, faster TLS via JNI/OpenSSL, and better async I/O.
- **Results in production**: router→server P95 dropped **100 ms → 38 ms**, CPU dropped to **~4%**, memory dropped **6.6 GB → 4.9 GB**.
- **Tuning mattered**: TCP buffers and HTTP/2 window/frame sizes had to be raised to **4 MB**, plus Netty’s `WriteBufferHighWaterMark`.
- **Rollout safety** came from dual-protocol storage nodes + frontend canaries with fast rollback.

## 1. Prerequisites — concepts you need first

### Ambry as a “stateless frontend + replicated storage” blob store
**What it is:** A blob store splits responsibility: frontends handle HTTP, IDs, routing, and features; storage nodes handle durable bytes on disk.
**Why it matters here:** The network bottleneck is specifically the **frontend→storage** hop, because every client PUT/GET fans out to storage replicas.
**How it works (tiny example):** Suppose a blob is stored with replication factor 3 (3 replicas) and write quorum 2.
- Client PUTs `4 MB` to a frontend.
- Frontend picks partition `P42`, generates Blob ID `B=P42:offset...`.
- Frontend sends 3 parallel writes to replicas `S1,S2,S3`.
- Once any 2 respond “OK”, frontend returns `B` to the client.

### Quorum writes and “fan-out” reads
**What it is:** Quorum means “accept success when enough replicas succeed,” not necessarily all.
**Why it matters here:** It drives the concurrency pattern: one client request becomes multiple in-flight storage requests, so connection scalability is critical.
**How it works (tiny example):** With quorum=2 out of 3, the frontend can tolerate one replica failing or being slow without failing the whole PUT.

### HTTP/2 multiplexing: streams over one TCP connection
**What it is:** HTTP/2 sends many independent request/response pairs as **streams** inside one TCP connection, interleaving frames.
**Why it matters here:** Ambry’s old design effectively required “more concurrency = more connections.” HTTP/2 decouples concurrency from connection count.
**How it works (tiny example):**
- One TCP connection `C` carries stream 1 for request A and stream 3 for request B at the same time.
- Frames interleave like: `A1, B1, A2, B2...` and each side reconstructs per-stream byte sequences.

### TLS handshake cost vs steady-state crypto cost
**What it is:** TLS has (1) a handshake (latency and CPU) and (2) per-record encryption/decryption (CPU and memory movement).
**Why it matters here:** Many pooled connections magnify handshake pain, and per-record crypto magnifies “connection occupied” time.
**How it works (tiny example):** If you have 300 storage nodes and keep 30 warm connections each (as the blog did in the old stack), you might do up to \(300 \times 30 = 9{,}000\) TLS handshakes per frontend over time (restarts, rotations), plus 9,000 concurrent crypto contexts.

### Netty’s event loop + pipeline model (why it helps)
**What it is:** Netty runs I/O on event loop threads and transforms bytes ↔ messages via a handler pipeline.
**Why it matters here:** It reduces thread/context-switch overhead and offers optimized native TLS and pooled buffers.
**How it works (tiny example):** Inbound bytes pass through handlers: TLS decrypt → HTTP/2 decode → app message decode → business logic dispatch.

### Flow control, frame sizes, and why 64 KB defaults hurt MB blobs
**What it is:** HTTP/2 limits how much data can be in-flight per stream/connection (window) and how large each frame is.
**Why it matters here:** Ambry frequently transfers blobs in MBs (e.g., 4 MB). Defaults (64 KB window, 16 KB frame) force lots of frames and ACK-driven round trips.
**How it works (tiny example):** A 4 MB blob with a 64 KB window needs at least \(4\text{ MB} / 64\text{ KB} = 64\) window “refills” per stream, which adds latency and overhead. Increasing the window to 4 MB can allow the transfer to proceed in one window’s worth of credit (subject to other limits like `WriteBufferHighWaterMark`).

## 2. The problem

📄 From the source: Ambry’s old socket protocol and connection strategy became a bottleneck as the cluster grew and TLS became mandatory.

- **Functional requirements**
  - Support PUT/GET for large blobs (MBs).
  - Maintain durability via replication and quorums.
  - Keep production stability while migrating protocols.

- **Non-functional requirements**
  - Scale to many storage nodes without per-frontend explosion in connections/FDS.
  - Reduce latency and tail latency (P95 and spikes).
  - Reduce CPU and memory overhead from TLS.
  - Reduce tuning/operational burden.

📄 From the source: The specific failure patterns included:
- **Too many connections** (and too many file descriptors).
- **Connection exhaustion** (requests queued waiting for a free connection).
- **TLS overhead** making connection occupancy worse.
- **JDK `SSLEngine` inefficiency** amplifying CPU cost.

## 3. The solution at a glance

```mermaid
flowchart LR
  C["Clients (photos, videos, uploads)"] --> LB["Load balancer"]
  LB --> FE["Ambry frontends (stateless)"]
  FE -->|"HTTP/1.1 to clients"| C

  FE -->|"HTTP/2 over TLS (few connections, many streams)"| SN["Storage nodes (replicas)"]
  FE --> CM["Cluster manager (membership, partition map)"]

  subgraph AmbryCluster["Ambry cluster"]
    FE
    SN
    CM
  end
```

In simple terms: **keep Ambry’s read/write semantics the same**, but replace the frontend↔storage transport with **Netty-based HTTP/2** so the frontend uses **far fewer TLS connections** while still running **many concurrent replica requests** as multiplexed streams.

## 4. How it works — step by step

Running example: a client uploads a **4 MB** profile video blob, then reads it back.

### PUT path (write)

1. Client sends `PUT /blobs` with 4 MB payload to a frontend via a load balancer.
2. Frontend consults the cluster manager’s partition map and chooses partition `P42`.
3. Frontend generates Blob ID `B = P42:...`.
4. Frontend picks replica storage nodes `S1,S2,S3` for `P42`.
5. For each replica request, the frontend:
   - Chooses one of the **4 HTTP/2 connections** it maintains to that storage node (round robin).
   - Opens/acquires a new **HTTP/2 stream** on that connection.
   - Sends Ambry’s existing binary request bytes encapsulated inside HTTP/2 DATA frames.
6. Storage node decodes HTTP/2 frames, extracts the Ambry message, and hands off to existing I/O threads to persist bytes.
7. Storage nodes respond; frontend waits for **quorum** (e.g., 2 of 3) success.
8. Frontend returns `200 OK` + Blob ID `B` to the client.

```mermaid
sequenceDiagram
  participant Client as Client
  participant FE as AmbryFrontend
  participant CM as ClusterManager
  participant S1 as StorageNode1
  participant S2 as StorageNode2
  participant S3 as StorageNode3

  Client->>FE: PUT blob (4 MB)
  FE->>CM: Lookup partition for new blob
  CM-->>FE: Partition P42, replicas S1,S2,S3

  par Replica writes (HTTP/2 streams)
    FE->>S1: Stream: PutRequest(B, bytes)
    FE->>S2: Stream: PutRequest(B, bytes)
    FE->>S3: Stream: PutRequest(B, bytes)
  end

  S1-->>FE: PutResponse OK
  S2-->>FE: PutResponse OK
  FE-->>Client: 200 OK + Blob ID B
```

### GET path (read)

1. Client sends `GET /blobs/{B}` to the frontend.
2. Frontend derives partition `P42` from Blob ID `B`.
3. Frontend sends GET to one replica first (stream on an HTTP/2 connection).
4. If it’s slow beyond the observed **P95** threshold, AdaptiveOperationTracker sends another GET to a second replica (another stream).
5. As soon as one replica responds successfully, frontend returns blob bytes to client.

🧠 Engineering knowledge: With HTTP/2, step (3) and step (4) don’t need new TCP connections; they become additional streams over existing connections, which reduces “waiting for a free socket” behavior.

## 5. Deep dive — internals

### Old stack: why “more concurrency” meant “more sockets”
In simple terms: Ambry’s old protocol had no multiplexing, so each in-flight request effectively occupied a connection until its response finished, pushing the system toward huge connection pools.

📄 From the source: Each frontend maintained pools of live connections to every storage node. Under TLS, these connections were often exhausted, causing queued requests and tail-latency spikes.

🧠 Engineering knowledge: This is a common failure mode for “pool-per-destination” designs:
- If each connection can only support one active request, throughput increases require more connections.
- With TLS, per-request CPU increases (crypto) and per-connection memory increases (crypto state, buffers), so scaling by adding connections gets expensive quickly.

Worked example (connection pool queueing):

```
Storage node S1, pool size = 2 connections

time →
Req A: [conn1 busy ==================]
Req B: [conn2 busy ==================]
Req C: [queued...............][conn1 busy ====]

Result: Req C latency includes the queue wait, so tail latency spikes when pools saturate.
```

### Why TLS hurt this design (handshakes + per-request CPU)
In simple terms: TLS makes each connection expensive to create (handshake) and each byte expensive to move (crypto), so “just open more sockets” becomes a bad scaling plan.

📄 From the source: They warmed up TLS connections to reduce handshake latency and had to add batching and thread pools to prevent the selector thread from being blocked by crypto.

🧠 Engineering knowledge: Two ways TLS amplifies connection-pool pain:
- **Handshake amplification**: more connections → more handshakes during deploys/restarts and more time to reach steady state.
- **Occupancy amplification**: encryption/decryption CPU lengthens request processing time, which lengthens “connection busy” time, which increases queueing.

Concrete breakdown (what costs show up where):

| TLS cost | When it happens | Why it hurts connection pools |
|---|---|---|
| Handshake (RTTs + CPU) | On new connection, reconnects, deploys | More connections → more warmup time and more time spent “not yet serving requests” |
| Per-record crypto (CPU) | For every request/response byte | Slower processing → each request holds a connection longer |
| Extra copies / buffering | During encrypt/decrypt paths | More memory bandwidth + more heap/off-heap pressure |

### HTTP/2 as “multiplexing without rewriting everything”
In simple terms: HTTP/2 gives a standard multiplexing layer, and Ambry reused its binary protocol by wrapping it in HTTP/2 DATA frames.

📄 From the source: The binary framing layer meant they could encapsulate the existing custom protocol into HTTP/2 frames “without extensive refactoring.”

🧠 Engineering knowledge: This strategy reduces risk because you keep:
- application-level message formats (serialization),
- storage node request parsing logic,
while changing only the transport/multiplexing layer.

Mini sketch (one TCP connection, many Ambry messages):

```
TCP connection
  HTTP/2 frames interleaved:
    [stream=11 DATA: AmbryRequest bytes...]
    [stream=15 DATA: AmbryRequest bytes...]
    [stream=11 DATA: ...more bytes]
    [stream=15 DATA: ...more bytes]

Each stream is reassembled independently, so “concurrency” no longer requires more TCP connections.
```

### Netty architecture used on storage nodes (pipeline + handoff)
In simple terms: Netty handles I/O and protocol decoding, then Ambry hands the “business request” to existing storage I/O threads and later writes the response back.

```mermaid
flowchart TD
  Sock["TCP socket"] --> TLS["TLS handler (decrypt/encrypt)"]
  TLS --> H2["HTTP/2 codec (frames, streams)"]
  H2 --> AmbryDecode["Ambry message decode (custom binary)"]
  AmbryDecode --> IO["Existing Ambry I/O threads (fetch/persist)"]
  IO --> AmbryEncode["Ambry message encode"]
  AmbryEncode --> H2
  H2 --> TLS
  TLS --> Sock
```

📄 From the source: “At the end of the inbound pipeline, we pass requests to our existing IO threads… Responses are eventually passed back via Netty outbound pipelines.”

### Frontend `Http2NetworkClient`: components and concurrency model
In simple terms: the frontend keeps a small, fixed number of HTTP/2 connections per storage node and serves many in-flight replica requests by creating one stream per request.

📄 From the source: `Http2NetworkClient` is “multi-connection, multiplexing, asynchronous.”

Key pieces (as described in the blog):
- **`Http2MultiplexedChannelPool`**: owns a small set of HTTP/2 connections per storage node; selects one connection round-robin.
- **Stream acquisition**: for each request, the client acquires a stream channel from the pool; Netty manages multiplexing under the hood.
- **Single async thread**: the client thread “sends all requests to the Netty pipeline” and returns completed responses to dispatchers.
- **Promises**: acquire connection, acquire stream, and write are async.

🧠 Engineering knowledge: This design typically reduces lock contention because most state changes occur as callbacks on event loop threads rather than under shared locks.

Component picture (one frontend talking to one storage node):

```mermaid
flowchart LR
  D["Request dispatcher(s)"] --> H2C["Http2NetworkClient (single async thread)"]
  H2C --> Pool["Http2MultiplexedChannelPool (per storage node)"]
  Pool --> C1["H2 conn 1 (TLS)"]
  Pool --> C2["H2 conn 2 (TLS)"]
  Pool --> C3["H2 conn 3 (TLS)"]
  Pool --> C4["H2 conn 4 (TLS)"]

  H2C -->|"acquire stream"| SCh["Stream channel (per request)"]
  SCh -->|"writeAndFlush DATA frames"| C1
```

### Why Ambry still used multiple connections per storage node
In simple terms: HTTP/2 multiplexing is great, but a single TCP connection can become a throughput or availability bottleneck, so Ambry uses a small number of connections (4) instead of 1.

📄 From the source: Reasons:
- **Availability**: a single connection failure and reconnection cost is impactful.
- **Throughput**: one TCP connection is limited by buffers/flow control and has TCP head-of-line effects.

📄 From the source: Their throughput experiment with 300 storage nodes showed diminishing returns after 4 connections:
- 1 → 2 connections: 732 → 891 MB/s
- 2 → 4 connections: 891 → 963 MB/s
- 4 → 8 connections: 963 → 971 MB/s

🧠 Engineering knowledge: “4 connections” is a pragmatic balance:
- enough parallel TCP congestion windows and buffers to fill the NIC,
- few enough sockets to avoid FD/memory explosion.

Quick numeric view (diminishing returns):

| Connections per storage node | Throughput (MB/s) | Marginal gain |
|---:|---:|---:|
| 1 | 732 | — |
| 2 | 891 | +159 |
| 4 | 963 | +72 |
| 8 | 971 | +8 |

### Protocol encapsulation details: `ByteBuffer` → `ByteBuf` and DATA frames
In simple terms: Ambry kept its binary protocol, but moved its bytes into Netty-friendly buffers and then sliced them into HTTP/2 frames.

📄 From the source: Changes included:
1) switch data holder from `ByteBuffer` to Netty `ByteBuf` for Netty memory management,
2) introduce `AmbrySendToHttp2Adaptor` to slice data to HTTP/2 DATA frames.

🧠 Engineering knowledge: This matters for performance because:
- `ByteBuf` is often pooled, reducing GC pressure.
- Netty can do “gather writes” and manage backpressure more effectively when it owns the buffers.

Worked example (slicing a 100 KB Ambry message into frames):

💭 Assumption / hypothetical:
- Ambry request payload = 100 KB
- Chosen HTTP/2 max frame payload = 16 KB (default-like)

Then the adaptor must emit \(\lceil 100/16 \rceil = 7\) DATA frames on the same stream:

```
Stream 21:
  DATA[16 KB] + DATA[16 KB] + DATA[16 KB] + DATA[16 KB] + DATA[16 KB] + DATA[16 KB] + DATA[4 KB]
```

Raising frame size (and ensuring Netty watermarks don’t cap it) reduces this fragmentation overhead.

### Connection exhaustion: why HTTP/2 helped stability and tail latency
In simple terms: the old pool ran out of sockets and queued requests; HTTP/2 replaces “wait for a socket” with “open a stream,” so queueing collapses.

📄 From the source: Socket SSL had connection exhaustion that correlated with latency spikes (Figures 2–3). HTTP/2 multiplexing eliminated the connection-count problem and improved spikes.

🧠 Engineering knowledge: Queueing theory intuition:
- When a shared pool saturates, latency grows superlinearly because arrivals wait behind existing work.
- Multiplexing increases the effective concurrency per connection, lowering the probability that “all slots are busy.”

Tiny comparison (same concurrency demand, different capacity model):

| Model | Capacity unit | When you queue |
|---|---|---|
| Old sockets (no multiplexing) | 1 connection ≈ 1 in-flight request | When all pool connections are busy |
| HTTP/2 multiplexing | 1 connection ≈ many streams | Only when you hit CPU/IO/flow-control limits, not “no socket available” |

### Tuning for MB blobs: TCP buffers, HTTP/2 windows/frames, Netty watermarks
In simple terms: defaults are chosen for typical web payloads, not multi-MB blob transfers. Ambry raised multiple limits to let big transfers progress without excessive fragmentation and round trips.

📄 From the source: Tunings and values:
- TCP buffer size: set to **4 MB** (vs typical defaults 128–512 KB).
- HTTP/2 initial window: raise from **64 KB → 4 MB**.
- HTTP/2 max frame size: raise from **16 KB → 4 MB**.
- Netty `WriteBufferHighWaterMark`: must be raised because effective frame size is `min(window, WriteBufferHighWaterMark)`.

Worked example (why multiple knobs matter):
- 💭 Assumption / hypothetical: you set window=4 MB but leave `WriteBufferHighWaterMark=64 KB`.
- Netty picks effective chunk size \( \min(4\text{ MB}, 64\text{ KB}) = 64\text{ KB} \).
- You still get many small frames and round trips, so performance doesn’t improve.

### Rollout: dual-protocol storage nodes and frontend canaries
In simple terms: they avoided “big bang” risk by letting storage nodes speak both protocols simultaneously and letting frontends switch per host.

📄 From the source:
- Storage nodes served old socket protocol and new HTTP/2 on different ports.
- Frontends were canaried and could roll back by switching back to sockets.
- This reduced risk of cluster-level failures and data inconsistency during migration.

Operational timeline (what changes where):

| Phase | Storage node behavior | Frontend behavior | Risk control |
|---|---|---|---|
| 0 | Serve socket protocol only | Use socket protocol only | Baseline |
| 1 | Serve socket + HTTP/2 on different ports | Still socket | Server-side safe deploy |
| 2 | Dual-protocol continues | Canary some frontends to HTTP/2 port | Small blast radius |
| 3 | Dual-protocol continues | Rollout more frontends | Gradual validation |
| 4 | (Optional later) remove old port | All HTTP/2 | Post-migration cleanup |

### Results: where the wins likely came from
In simple terms: two changes compounded—fewer connections and more efficient TLS—and both reduce tail latency and resource use.

📄 From the source (production regular load):
- Memory: **6.6 GB → 4.9 GB**
- CPU: **7–10% → 4%**
- Router→server latency P95: **100 ms → 38 ms**

🧠 Engineering knowledge: Typical causes consistent with those observations:
- fewer sockets reduces kernel buffer memory and user-space buffers,
- pooled `ByteBuf` reduces GC pressure,
- native/OpenSSL-backed TLS reduces crypto CPU and allows larger records (fewer syscalls and less per-record overhead),
- multiplexing reduces queueing caused by pool exhaustion.

Before/after table (same data, easier to scan):

| Metric (regular load) | Socket SSL | HTTP/2 SSL |
|---|---:|---:|
| Memory (heap + off-heap) | 6.6 GB | 4.9 GB |
| CPU | 7–10% | 4% |
| Router→server latency P95 | 100 ms | 38 ms |

## 6. Scaling & performance math

### Connection count and file descriptor pressure
📄 From the source: Socket SSL used **30 connections per (frontend, storage node)**. HTTP/2 used **4 connections**.

💭 Assumption / hypothetical: a single frontend talks to 300 storage nodes (same as the throughput experiment).
- Old sockets: \(300 \times 30 = 9{,}000\) TCP connections per frontend
- HTTP/2: \(300 \times 4 = 1{,}200\) TCP connections per frontend
- Reduction: \(9{,}000 / 1{,}200 = 7.5\times\)

Why that matters:
- Each connection consumes at least one file descriptor.
- Each connection also consumes kernel memory (TCP buffers) and user-space memory (TLS state, application buffers).

### Throughput scaling with connections (diminishing returns)
📄 From the source throughput table:
- 1 conn: 732 MB/s
- 2 conns: 891 MB/s (+21.7%)
- 4 conns: 963 MB/s (+8.1%)
- 8 conns: 971 MB/s (+0.8%)

Interpretation:
- The first few connections help saturate NIC and mitigate single-connection limits.
- After ~4, other bottlenecks dominate (NIC, storage, CPU, congestion control).

### Latency improvement magnitude (production P95)
📄 From the source:
- P95 router→server: 100 ms (socket SSL) → 38 ms (HTTP/2 SSL)
- Improvement: 62 ms absolute, ~62% reduction.

🧠 Engineering knowledge: Tail latency is often dominated by queueing; eliminating connection-pool queueing can produce outsized P95 improvements even if median changes less.

### 10x / 100x cluster growth thought experiment
💭 Assumption / hypothetical: storage nodes grow from 300 → 3,000 (10x).
- Old sockets at 30 per node: 90,000 connections per frontend (impractical).
- HTTP/2 at 4 per node: 12,000 connections per frontend (still heavy, but much more plausible).

🧠 Engineering knowledge: Even with HTTP/2, “connections per destination” scales linearly with node count. At extreme scale, you may need additional layers (proxying, hierarchy, or routing changes) to avoid O(N) socket growth.

## 7. Design decisions & alternatives

| Option | What it would look like | Pros | Cons / why Ambry didn’t choose it (as implied by the post) |
|---|---|---|---|
| Extend custom protocol with multiplexing | Add stream IDs and frame interleaving to Ambry’s TCP protocol | No HTTP semantics, potentially less overhead | High engineering risk and long tuning cycle; HTTP/2 already solves multiplexing + framing |
| Keep sockets, just increase pools | More connections + more warmup | Simple change | Amplifies FD/memory/TLS costs; connection exhaustion still possible |
| HTTP/1.1 with many keep-alive conns | Classic “connection pool” approach | Familiar tooling | Still no true multiplexing; concurrency still pushes connection count |
| gRPC | RPC on top of HTTP/2 | Strong tooling, built-in flow control, streaming | Would require API/schema migration; Ambry already had a binary protocol to reuse |
| QUIC / HTTP/3 | Multiplexing over UDP with less HOL at transport level | Avoids TCP HOL for independent streams | Not discussed in 2021 post; large operational complexity and maturity risk for infra storage |

📄 From the source: Netty-based HTTP/2 was “natural” due to adoption at LinkedIn and because it enabled multiplexing while letting them reuse the existing protocol inside DATA frames.

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Connection exhaustion (old stack) | Pool metrics show 0 available conns; latency spikes | Requests queue, P95/P99 blow up | Increase pool size (limited), restart/warmup | Multiplexing (HTTP/2), reduce per-request occupancy |
| TLS handshake spikes (deploy/restart) | Increased handshake time, elevated error rates | Slow warmup, timeouts | Warmup connections; gradual rollout | Keep fewer connections; reuse sessions; canary deployments |
| Netty event loop overload | Event loop lag metrics; increased RTT | Increased end-to-end latency | Scale out frontends; tune thread counts | Keep work off event loop; use async handlers |
| Mis-tuned window/frame sizes | Observed small frames; throughput below expectation | More round trips, lower throughput | Adjust window/frame and `WriteBufferHighWaterMark` | Load tests with realistic blob sizes |
| Stream resets / HTTP/2 errors | HTTP/2 RST_STREAM / GOAWAY counters | Partial request failures | Retry idempotent ops; open new stream/conn | Robust retry policy; limit per-stream work |
| Single TCP connection failure (H2) | Connection drop events | Many streams interrupted | Reconnect; retry streams | Use multiple connections per node (Ambry uses 4) |
| TCP buffer too small | NIC underutilization; stalled sends | Lower throughput for large blobs | Increase OS TCP buffers | Set buffers (Ambry uses 4 MB) |
| Rollout regression | Canary metrics regress | Cluster instability | Flip back to old port/protocol | Dual-protocol mode + canary + fast rollback (used by Ambry) |

## 9. Critical evaluation

Strengths:
- **Addresses fundamental scaling law**: multiplexing changes the relationship between concurrency and socket count.
- **Pragmatic migration**: reuse existing binary protocol, reducing blast radius.
- **Operational safety**: dual-protocol rollout is a strong pattern for infra migrations.

Weaknesses / hidden assumptions:
- 💭 Assumption / hypothetical: “4 connections per storage node” still scales linearly with node count. At extreme scale, this may still pressure FDs and memory.
- HTTP/2 over TCP still has **transport-level HOL**: packet loss can stall streams sharing a connection. Multiple connections mitigate but don’t eliminate it.
- Tuning complexity moves: you trade “socket pool tuning” for “HTTP/2 + Netty tuning.” The post shows they still had to learn about `WriteBufferHighWaterMark`.

Possible improvements (not claimed by LinkedIn):
- Consider topology changes to reduce per-frontend per-node connectivity (e.g., intermediates or request aggregation).
- Evaluate whether some workloads benefit from request coalescing or smarter replica selection to reduce fan-out.

## 10. Interview angle (Staff / Principal)

How to present this in an interview:
- Start with the scaling symptom (FD exhaustion, pool exhaustion, tail latency spikes).
- Show the underlying cause: “one request occupies one connection.”
- Propose multiplexing and faster TLS as the lever, and then discuss rollout safety.
- Close with measured results and tuning learnings.

Follow-up questions (with model answers):

1) **Why didn’t they just increase connection pools?**
<details><summary>Answer</summary>
Because it’s a linear scaling plan with steep costs under TLS: more connections → more FDs, more kernel/user buffers, more crypto contexts, more GC pressure, and still potential pool exhaustion under load spikes.
</details>

2) **HTTP/2 multiplexes, so why use multiple connections per storage node?**
<details><summary>Answer</summary>
Ambry needed both availability and throughput. A single TCP connection can be a failure domain and can cap throughput due to TCP flow control/buffers and TCP-level HOL. Multiple connections provide parallel congestion windows and reduce risk of one connection stall affecting all traffic.
</details>

3) **What’s the difference between HTTP/2 stream flow control and TCP flow control?**
<details><summary>Answer</summary>
TCP flow control is transport-level and limits bytes in flight per connection. HTTP/2 adds an application-layer flow control per stream (and per connection) to prevent one stream from consuming all buffers. You need both tuned for multi-MB blob transfers.
</details>

4) **Why did changing HTTP/2 window/frame size not work at first?**
<details><summary>Answer</summary>
Because Netty’s effective write chunk is bounded by `min(window, WriteBufferHighWaterMark)`. If `WriteBufferHighWaterMark` stays small, you still see small frames even if you raise windows/frames.
</details>

5) **How would you safely roll out a transport migration like this?**
<details><summary>Answer</summary>
Use dual-protocol mode on servers (old+new side-by-side), canary on clients/frontends, fast rollback by flipping a config/port, and gradually expand. That is exactly what Ambry did.
</details>

Common mistakes candidates make:
- Saying “HTTP/2 solves head-of-line blocking completely” (it doesn’t at TCP level).
- Ignoring rollout strategy and focusing only on protocol choice.
- Forgetting that MB payloads require different tuning than typical web payloads.

## 11. Key insights & reusable patterns

- **Multiplexing changes scaling laws**: fewer connections for same concurrency reduces FD/memory pressure and tail latency.
- **Keep semantics stable during migrations**: reuse existing message formats; change transport underneath.
- **Dual-protocol + canary** is a powerful rollout pattern for infrastructure refactors.
- **Defaults aren’t for your workload**: large blobs require tuning flow-control windows, frame sizes, buffer sizes, and backpressure thresholds.

## 12. Common misconceptions

- **“HTTP/2 means one connection forever.”** Not always. Throughput and availability may require multiple connections.
- **“TLS cost is only handshake latency.”** Steady-state encryption/decryption and memory copies can dominate under high throughput.
- **“If I raise HTTP/2 window size, throughput must improve.”** Not if some other bound (like `WriteBufferHighWaterMark`) caps effective writes.
- **“Multiplexing guarantees no tail spikes.”** It reduces one cause (pool queueing), but other causes (overload, GC, loss) remain.

## 13. Revision cheat sheet

- **Old problem**: no multiplexing + TLS overhead → many connections → FD/memory/CPU pressure → pool exhaustion → tail spikes.
- **New lever**: HTTP/2 streams multiplex over few TLS connections; Netty provides efficient event loops + native/OpenSSL TLS + pooled buffers.
- **Key numbers**:
  - 30 → 4 connections per (frontend, storage node)
  - P95 router→server 100 ms → 38 ms
  - Memory 6.6 GB → 4.9 GB; CPU 7–10% → 4%
  - TCP buffer 4 MB; H2 window/frame 4 MB; defaults 64 KB/16 KB
- **Gotcha**: Netty `WriteBufferHighWaterMark` can cap effective frame sizes.

## 14. Self-test questions

1) What exactly caused “connection exhaustion” in the old stack under TLS?
<details><summary>Answer</summary>
No multiplexing meant each request occupied a connection until response was fully received. TLS added CPU and overhead, increasing occupancy time so pools ran out under load, causing queueing and latency spikes.
</details>

2) How does HTTP/2 multiplexing reduce the number of connections needed?
<details><summary>Answer</summary>
Many concurrent requests become many streams on a smaller set of TCP connections, so concurrency scales with streams rather than sockets.
</details>

3) Why can one HTTP/2 connection be insufficient for Ambry?
<details><summary>Answer</summary>
A single connection is a single failure domain and has throughput limits due to TCP flow control/buffers and TCP-level HOL. Ambry used multiple connections (4) to balance.
</details>

4) Why do small flow-control windows hurt large blob transfers?
<details><summary>Answer</summary>
They require repeated window updates and can force many round trips and small frame transmissions for a single large blob, increasing overhead and latency.
</details>

5) What role does `WriteBufferHighWaterMark` play in Netty HTTP/2 performance?
<details><summary>Answer</summary>
It can cap effective frame/write sizes because Netty uses `min(window, WriteBufferHighWaterMark)` to determine how much it writes, so leaving it low prevents large frames even if windows are raised.
</details>

6) What’s the key rollout pattern used here and why?
<details><summary>Answer</summary>
Dual-protocol servers + canary clients/frontends. It reduces blast radius and enables quick rollback without a full cluster restart.
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Title | HTTP/2 in infrastructure: Ambry network stack refactoring | Title, TL;DR |
| Date | August 24, 2021 | Source header |
| Co-authors | Ze Mao, Matt Wise, Casey Getz, Justin Lin, Ashish Singhai, Rob Block | Source header (LinkedIn Engineering byline) + plain-English intro |
| Introduction: Ambry definition | Ambry is LinkedIn’s geo-distributed object store | 📰 intro; Keywords |
| Ambry scale | Stores tens of PB | 📰 intro; TL;DR context |
| Use cases | Photos, videos, resume uploads, internal binary data | 📰 intro |
| Problem statement | Network bottleneck between frontend and storage | 📰 intro; §2 |
| Architecture review: components | Frontends, storage nodes, cluster manager | 📰 “Ambry architecture review”; Keywords; §1 |
| Handle store API | PUT returns Blob ID, GET uses Blob ID | 📰; §4 running example |
| Benefit: stateless frontend | Can scale easily, cheaper hosts | 📰 architecture benefits |
| Benefit: features in frontend | encryption, compression, signed URL, ACL | 📰 architecture benefits (inline) |
| Benefit: storage simplified | storage handles persistence only | 📰 architecture benefits |
| PUT flow diagram | Steps 1–6 and quorum | 📰 PUT retelling; §4 PUT steps; sequence diagram |
| GET flow diagram | Steps 1–5; AdaptiveOperationTracker P95 deferral | 📰 GET retelling; §4 GET steps; Keywords; §5 old vs new behavior notes |
| Prior protocol | Custom TCP protocol between frontend and storage | 📰; §5 Old stack |
| Frontend client design | Java NIO selector, single async thread, multiple router instances | 📰; Keywords; §5 Old stack |
| Storage server threading model | 1 acceptor, N processors (selectors), M handlers | 📰; §5 Old stack |
| Connection pool fact | Each frontend holds pool of live connections to all storage nodes | 📰; §5 Old stack; §6 math |
| Bottleneck context | Old design worked <5 PB and hundreds of nodes | 📰; §2 |
| Issue: ran out of FDs | Needed more connections; raised 200K→500K | 📰; §2; §6 math |
| Issue: ran out of connections | No multiplexing; SSL increased occupancy; 30 pre-warmed conns | 📰; §2; §6 math |
| Issue: JDK SSL poor | `SSLEngine` not CPU efficient; 16 KB vs 64 KB packets | 📰; Keywords; §5 TLS section |
| Issue: tuning after SSL | Handshake latency, warmup, extra copy memory, small IO batching, crypto thread pool | 📰 issues list; §5 TLS section |
| Refactor goals: summary | Too many live conns per storage; SSL cost | 📰 goals; §2 |
| Goals list | Better SSL, multiplexing, single-client multi-servers, framework | 📰 goals; §2 |
| Tech choice: Netty | Used at LinkedIn; event-driven; JNI SSL | 📰 tech choice; Keywords; §5 Netty sections |
| Tech choice: HTTP/2 | Multiplexing; binary framing; performance focus | 📰 tech choice; §1 HTTP/2 prerequisite; §5 HTTP/2 section |
| Netty HTTP/2 version | netty 4.1.54-Final | 📰 tech choice (mentioned) |
| Storage node implementation | Netty pipeline, handlers; pass to existing IO threads | 📰 Design and implementation; §5 Netty storage pipeline |
| Frontend implementation | `Http2NetworkClient` core of refactor | 📰 Design and implementation; §5 Http2NetworkClient |
| Multi-connection design | Fixed # conns per storage; pool manages RR | 📰 multi-connection; §5 multi-connection; §6 math |
| Why >1 conn | Availability and throughput limits of 1 TCP conn | 📰; §5 multiple conns rationale |
| Throughput experiment table | 1/2/4/8 connections and MB/s | 📰; §5 multiple conns; §6 throughput |
| Multiplexing mechanism | Acquire HTTP/2 stream channel from pool | 📰; §5 Http2NetworkClient |
| Async model | Single async thread; Netty eventloop + Promises; async writeAndFlush | 📰; Keywords; §5 Http2NetworkClient |
| Protocol encapsulation | Wrap old binary protocol into HTTP/2 DATA frames | 📰; §5 HTTP/2 encapsulation |
| ByteBuffer→ByteBuf | Migrate to Netty memory management | 📰; §5 protocol encapsulation |
| Adaptor | `AmbrySendToHttp2Adaptor` slices to frames | 📰; §5 protocol encapsulation |
| Leveraging open source | Used existing open-source client code as starting point | 📰 design section (noted); §5 Http2NetworkClient (mentioned) |
| Rollout: dual-protocol | Storage nodes serve both protocols on different ports | 📰 rollout; §5 rollout; §8 failure/ops |
| Rollout: canary + rollback | Frontends canary, rollback by switching back | 📰 rollout; §5 rollout; §8 |
| Performance: regular load table | Memory/CPU/P95 numbers (6.6GB→4.9GB, 7–10%→4%, 100ms→38ms) | 📰 performance; TL;DR; §5 results; §6 |
| Performance: load tests | Figure 1 shows HTTP/2 lower latency | 📰 performance; §5 results (text) |
| Stability: exhaustion & spikes | Exhaustion correlated with spikes; improved in HTTP/2 (red curve) | 📰 stability; §5 connection exhaustion; §8 |
| Connection counts old vs new | 30 old vs 4 new | 📰 stability; TL;DR; §6 math |
| TCP buffer tuning | Defaults 128–512KB; Ambry uses 4MB buffers | 📰 tuning; §5 tuning; §6 key numbers |
| HTTP/2 tuning defaults | 64KB window, 16KB frame | 📰 tuning; §5 tuning; §6 key numbers |
| HTTP/2 tuning target | Increase window/frame to 4MB | 📰 tuning; §5 tuning; cheat sheet |
| Why tuning didn’t apply | Need adjust `WriteBufferHighWaterMark` | 📰 tuning; §5 tuning worked example |
| Figure 4 comparison | 64KB vs 4MB initial window (with 4MB buffers/watermark) | 📰 tuning; §5 tuning (text) |
| Netty best practices | Norman Maurer’s best practices deck is useful | Mentioned in 📰 summary; Keywords includes Netty |
| Summary section | HTTP/2 solved bottlenecks; saves CPU/mem; reduces latency; stable | 📰 summary; TL;DR; §11 |
| Acknowledgements | Thanks to team members across Ambry | Not technically relevant; acknowledged implicitly in 📰 (no extra detail) |

## References

- 📄 From the source: LinkedIn Engineering, “HTTP/2 in infrastructure: Ambry network stack refactoring,” August 24, 2021. (URL in header)
