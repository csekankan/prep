# Unlocking the Power of JunoDB (PayPal’s key-value store) — Explained
> **Source:** [Unlocking the Power of JunoDB: PayPal’s Key-Value Store Goes Open-Source](https://medium.com/paypal-tech/unlocking-the-power-of-junodb-paypals-key-value-store-goes-open-source-ee85f935bdc1) · PayPal Tech (Yaping Shi) · 2023-05-17
> **Concept:** 05-databases-storage-and-caching
> **Related sources used:** [paypal/junodb](https://github.com/paypal/junodb) · [Juno Performance Benchmark](https://github.com/paypal/junodb/blob/main/docs/juno_performance_bench.md)
> **Access notes:** This note was written from cached copies of the Medium post and the official benchmark report. The blog’s performance charts are images (exact values aren’t readable from the cached text); **all performance numbers below** come from the repo benchmark report.
> **Reading time:** ~45 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: PayPal open-sourced **JunoDB**, a distributed **key-value store** (a database where you read/write values by key) used by “virtually every core back-end service at PayPal”, from login, to risk, to transaction processing.

📄 From the source: JunoDB is positioned as more than “just another NoSQL solution” because it was built to meet PayPal’s requirements simultaneously:
- **Extremely large scale**: it handles **350 billion daily requests**.
- **High availability**: the system achieves **six 9’s of availability**.
- **Low latency**: “single-digit millisecond response times” at scale.
- **Security**: TLS by default (in transit) and encryption at rest.
- **Consistency**: quorum-based protocol and **two-phase commit**.
- **Cost effectiveness**: designed “from the ground up” to be manageable cost-wise.

📄 From the source: JunoDB evolved through “multiple generations”. It started as a **single-threaded C++ program**, was rewritten in **Go** to be “highly concurrent and multi-core friendly”, and evolved from an **in-memory short TTL** store into a **persistent** store that supports **long TTLs**.

📄 From the source: JunoDB also added:
- **On-disk encryption** and **TLS in transit by default**.
- “Quick scaling out” via **data redistribution** as volume grew.

📄 From the source: The blog lists common internal PayPal patterns that use JunoDB (often in combination within one user call):
1) **Caching**: store data that changes infrequently for seconds → days (preferences, account details, API responses, access tokens). Goal: reduce load on “expensive databases and downstream services.”
2) **Idempotency**: store a short-lived marker so retries don’t duplicate work (payments, notifications). A “distributed locking variation” uses JunoDB to ensure only one worker runs a critical operation.
3) **Counters**: a smaller newer use, e.g., a “limits type counter” to keep the system available/compliant when some resources are unavailable.
4) **SoR use (limited)**: JunoDB is “not considered a Permanent SoR”, but is used for a limited set of **multi-year** system-of-record-like needs.
5) **Latency bridging**: inter-cluster replication is used to hide replication delays elsewhere (Oracle), giving “near-instant, consistent reads everywhere” for multi–data-center active-active processing in things like account creation and payments.

📄 From the source: Architecturally, JunoDB is “proxy-based”. The blog’s key idea is to keep the **client library thin** (simple), and put the complexity into infrastructure components (proxies + config store), so PayPal can scale client connections linearly by adding proxies.

📄 From the source: Data placement uses **consistent hashing** to partition the keyspace into a fixed number of **shards**, with a shard mapping stored in **etcd**. When a cluster expands/shrinks, only a minimal set of shards move. To make rebalancing finer-grained, JunoDB also uses **micro-shards** as the building blocks for redistribution.

📄 From the source: In production, PayPal “typically employ[s] **1,024 shards**” and keeps the total shard count fixed for the cluster lifetime. A large JunoDB cluster can have “over **200 storage nodes**” and process “over **100 billion requests daily**” (this statement is about a large cluster; the earlier **350B/day** number is system-wide).

📄 From the source: For availability, JunoDB uses:
- **Within-data-center replication**: synchronous replication across “zones” using a quorum protocol.
- **Cross–data-center replication**: asynchronous replication between clusters “by asynchronously replicating data between proxies” across data centers.

📄 From the source: Inside a cluster, storage nodes are organized into a logical **grid**: columns are **zones**, rows are **storage groups**. Shards are assigned to storage groups, and replicas of each shard are placed across zones.

📄 From the source: Consistency uses quorum rules:
- Rule 1: **W + R > N** (write quorum + read quorum > number of zones) so reads intersect a latest write.
- Rule 2: **W > N/2** to prevent two concurrent writes from both committing.
- Typical PayPal configuration: **N=5 zones**, **R=3**, **W=3**.

📄 From the source: Failover is “automatic and instantaneous” without leader re-election or data redistribution. Proxies detect failures via lost connections or timed-out reads, with a read timeout “**100 ms or less**”. The system tolerates multiple node failures as long as “no more than two breakdowns occur within the same row/group.” The same design allows taking an entire zone offline for maintenance (OS/software upgrades) without downtime.

📄 From the source: On performance, the blog claims JunoDB maintains single-digit millisecond response times while scaling linearly, and shows benchmark charts (two images) for a **4-node cluster** under a **2/3 read, 1/3 write** workload. The charts themselves are images, so the exact values aren’t readable from the cached blog text.

📄 From the source (repo benchmark report): The official benchmark report summarizes the proxy limits as: **one Juno proxy can support 200K TLS connections** and **80K requests/sec**.

📄 From the source (repo benchmark report): Connection-scaling test: the load generator held a **fixed 15K requests/sec** with a **5 KB payload**, while **10 clients** increased TLS connections from **1K → 200K**. The report notes that **connection establishment consumes more CPU** and response time can be long or error-prone during that phase, but is “fast and stable” once connections are established. After a **1 hour** run, **RocksDB size was ~28 GB**.

📄 From the source (repo benchmark report): Throughput test: with **3K connections** held fixed, **2 clients** increased load from **10K → 80K requests/sec** (using **2 KB or 4.5 KB payloads** so RocksDB size is similar). At **80K/sec** the proxy used up “almost all CPUs”. After **1 hour**, **RocksDB size was ~27 GB**.

📄 From the source (repo benchmark report): Machine setup: **1 proxy + 3 storage servers** with **W=2** for reads/writes. Boxes were **n1-highmem-32** (32 vCPU, **214 GB RAM**, **450 GB balanced SSD**).

📄 From the source: On security, TLS is enabled:
- between **client ↔ proxy**
- between **proxy ↔ proxy (cross-DC replication)**

📄 From the source: Payload encryption (application payload, not transport) is performed “either at the client or proxy level (outside the storage server)” to avoid double encryption. Ideally the client encrypts; otherwise, the proxy detects via a **metadata flag** and encrypts. Storage servers store only encrypted data (encryption at rest). A key management module manages certificates, TLS sessions, encryption key distribution, and key rotation.

📄 From the source: The post closes with:
- Open source under **Apache 2.0** license.
- Invitation to explore server setup demos (manual build, Docker build) and client-building tutorial.
- Roadmap items: a **Golang client** and a **Kubernetes operator**.

🧠 Engineering knowledge: The through-line is classic distributed KV-store design, but optimized for PayPal’s constraints: massive connection fan-in from microservices, strict availability, low-latency reads, and security-by-default.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| JunoDB | PayPal’s distributed key-value store, open-sourced in 2023. |
| Key-value store | Database model where the primary operation is get/put by key. |
| NoSQL | Non-relational storage systems, often optimized for scale/latency. |
| Microservices | Architecture where many small services each hold their own connections and call each other. |
| Persistent connection | Long-lived TCP connection that stays open, increasing connection counts at scale. |
| Proxy-based architecture | Clients talk to proxies, proxies talk to storage servers, so clients don’t connect to every storage node. |
| Thin client library | Client SDK that avoids complex routing/replication logic, delegating it to proxies. |
| Load balancer (LB) | Distributes client traffic across many proxy instances. |
| Proxy | Middle-tier component that routes requests to the correct storage group and handles replication traffic. |
| Storage server | Node that stores shards, serving reads/writes from proxy. |
| Storage engine | Embedded database component used by storage server; here, RocksDB is mentioned. |
| RocksDB | Persistent key-value storage engine used underneath for on-disk data. |
| Pluggable storage engine | Ability to swap the storage engine implementation as technology evolves. |
| Shard | Fixed partition of the keyspace; JunoDB uses many shards to distribute data. |
| Micro-shard | Finer-grained unit within a shard used as building blocks for rebalancing/redistribution. |
| Shard map | Mapping from shard → responsible storage group/nodes, used for routing. |
| etcd | Configuration store used to persist shard map and cluster configuration. |
| Consistent hashing | Hash-based partitioning that minimizes data movement when nodes are added/removed. |
| Data redistribution | Process of moving micro-shards/shards to rebalance after membership changes. |
| Zone | Fault domain within a data center (rack or availability zone) used for replica placement. |
| Storage group | A row in the logical grid; a group of nodes across zones that together replicate shards. |
| Quorum protocol | Replication approach where reads/writes talk to a subset of replicas (R and W) with intersection guarantees. |
| N / R / W | N zones (replicas), R read quorum size, W write quorum size; must satisfy W+R>N and W>N/2. |
| Two-phase commit (2PC) | Protocol to atomically coordinate a write across multiple replicas. |
| Synchronous replication | Replication where a write waits for acknowledgements from replicas before success. |
| Asynchronous replication | Replication where changes are shipped later, typically cross-region/cluster. |
| Cross-data center (cross-DC) replication | Replication across geographically separate sites to survive site failure. |
| Active-active | Multi-site setup where more than one site actively serves traffic. |
| Latency bridging | Using fast inter-cluster replication to mask replication lag in other systems (e.g., Oracle). |
| TTL (time to live) | Expiration time on a record; used for caches and idempotency markers. |
| Cache | Temporary storage to avoid expensive backend reads. |
| Idempotency | Property where repeating the same request does not duplicate effects, even with retries. |
| Distributed locking | Using a shared store to ensure only one worker proceeds with a critical section. |
| Counter | Increment/decrement use case; in KV stores often needs special semantics to avoid lost updates. |
| System of Record (SoR) | Authoritative source of truth for data; JunoDB is not “permanent” SoR but used for limited long-term cases. |
| Oracle | Relational database referenced as having replication delays that JunoDB helps bridge. |
| Read timeout | Proxy-side threshold (≤100 ms per the blog) after which a node is treated as failed/unresponsive. |
| Failover | Switching away from failed components automatically to maintain service. |
| Six 9s availability | Availability target of 99.9999% (meaning very little downtime). |
| TLS | Transport Layer Security for encryption and authentication over the network. |
| Payload encryption | Encrypting the application value itself, separate from TLS transport. |
| Encryption at rest | Data stored on disk is encrypted. |
| Metadata flag | Marker indicating whether payload is already encrypted by the client. |
| Key management module | Component managing certificates, sessions, encryption keys, and rotation. |
| Key rotation | Periodically changing encryption keys without downtime. |
| Apache 2.0 license | Permissive open-source license used for JunoDB. |
| Kubernetes operator | Control-plane component to manage JunoDB deployments on Kubernetes (future work per blog). |
| junoload | Load generator tool used in the benchmark report to create traffic and TLS connections against a proxy. |
| config.toml | TOML config file passed to `junoload` in the benchmark command example. |
| n1-highmem-32 | Machine type used in the benchmark report (32 vCPU, 214 GB RAM). |
| Balanced SSD | Disk type used for RocksDB in the benchmark report (450 GB balanced SSD). |

## TL;DR (5 bullets max)

- **JunoDB is a proxy-based distributed KV store** built at PayPal to scale to massive connection counts and traffic (📄 **350B requests/day**, **six 9s availability**).
- **Routing uses consistent hashing over a fixed shard count** (📄 typically **1,024 shards**) with **micro-shards** for fast redistribution as clusters grow (📄 clusters can exceed **200 nodes**).
- **Within a data center, data is synchronously replicated across zones** using a **quorum protocol** (📄 typical **N=5, R=3, W=3**) and (per the blog) **2PC** for consistency.
- **Cross–data-center replication is asynchronous between proxies**, enabling resilience to data center loss and supporting “latency bridging” for active-active workflows.
- **Security is default-on**: TLS in transit, encryption at rest, and payload encryption performed at client/proxy with managed keys/rotation.

## 1. Prerequisites — concepts you need first

### Consistent hashing (and why it reduces rebalancing pain)
**What it is:** A hashing scheme where both keys and nodes map onto a ring, and a key belongs to the next node clockwise.
**Why it matters here:** 📄 JunoDB uses consistent hashing to keep data movement low when adding/removing storage nodes.
**How it works (tiny example):** Imagine a hash ring 0–99. Nodes land at 10, 40, 70. Key `k` hashes to 42 → owned by node 70. Add a node at 50: only keys in (40,50] move (a small slice), not the whole keyspace.

### Shards vs micro-shards (fixed partitions vs moving pieces)
**What it is:** A **shard** is a fixed partition. A **micro-shard** is a smaller unit inside a shard.
**Why it matters here:** 📄 JunoDB keeps shard count fixed (e.g., 1,024) and uses micro-shards to redistribute data quickly and incrementally.
**How it works (tiny example):** If shard 17 is 10 GB, you can split it into 100 micro-shards of 100 MB. Rebalancing can move 5 micro-shards (500 MB) instead of the full 10 GB.

### Quorums (R/W/N) and the intersection guarantee
**What it is:** In quorum replication, reads contact **R** replicas, writes contact **W** replicas, out of **N** total.
**Why it matters here:** 📄 JunoDB’s consistency rules are expressed as **W+R>N** and **W>N/2**.
**How it works (tiny example):** With N=5, R=3, W=3: any set of 3 nodes intersects any other set of 3 nodes in at least one node. That overlapping node must have seen the latest successful write.

### Two-phase commit (2PC) for multi-replica writes
**What it is:** A coordinator asks participants to “prepare” (promise) and then “commit” if enough prepare ACKs are received.
**Why it matters here:** 📄 The blog says JunoDB ensures consistency with a quorum protocol and 2PC.
**How it works (tiny example):**
- Phase 1 (prepare): proxy asks replicas to write the value to a pending state.
- Phase 2 (commit): once quorum prepared, proxy asks replicas to finalize.
If the proxy crashes mid-way, participants can resolve using timeouts and logs.

### TLS vs payload encryption (two layers of protection)
**What it is:** TLS encrypts the network connection. Payload encryption encrypts the value itself (so it stays encrypted in storage).
**Why it matters here:** 📄 JunoDB uses TLS in transit and encrypts payloads before the storage server sees them.
**How it works (tiny example):** Even if TLS terminates at a proxy, payload encryption means the stored `value` in RocksDB is still ciphertext like `0x93af...`.

### Why proxies help at “many connections” scale
**What it is:** Without proxies, each client would need connections to many storage nodes; proxies collapse this fan-out.
**Why it matters here:** 📄 JunoDB’s proxy layer is specifically chosen to scale connections linearly.
**How it works (tiny example):** 5,000 app instances × 200 storage nodes = 1,000,000 potential connections if fully meshed. With proxies: apps connect to (say) 20 proxies → 100,000 connections, and proxies handle the storage fan-out.

## 2. The problem

📄 From the source: PayPal moved to microservices years ago to scale the application layer. The side effect was a **huge growth in persistent inbound connections** to key-value stores.

📄 From the source: PayPal needed a key-value store that could scale along two axes:
- **Connection scaling**: handle a growing number of client connections.
- **Data/throughput scaling**: grow storage capacity and read/write throughput with traffic.

📄 From the source: Off-the-shelf commercial/open-source solutions did not satisfy the required scale “out-of-the-box”, so PayPal built JunoDB.

🧠 Engineering knowledge: These requirements tend to fight each other. Stronger consistency (quorum + 2PC) increases write coordination overhead, while extreme availability pushes you toward multi-zone replication and fast failover.

## 3. The solution at a glance

```mermaid
flowchart LR
  subgraph Apps[Application tier]
    A1["Service A (login)"]
    A2["Service B (risk)"]
    A3["Service C (payments)"]
  end

  LB["Load balancer"]

  subgraph ProxyTier[Proxy tier]
    P1["JunoDB proxy"]
    P2["JunoDB proxy"]
    P3["JunoDB proxy"]
  end

  subgraph Config[Config store]
    E["etcd (shard map, cluster config)"]
  end

  subgraph Storage[Storage tier]
    subgraph G1["Storage group (row)"]
      Z1["Zone 1 storage node"]
      Z2["Zone 2 storage node"]
      Z3["Zone 3 storage node"]
      Z4["Zone 4 storage node"]
      Z5["Zone 5 storage node"]
    end
  end

  subgraph Remote["Remote data center (another cluster)"]
    RP["Remote proxies"]
  end

  A1 -->|"TLS"| LB
  A2 -->|"TLS"| LB
  A3 -->|"TLS"| LB

  LB --> P1
  LB --> P2
  LB --> P3

  P1 -->|"reads shard map"| E
  P2 -->|"reads shard map"| E
  P3 -->|"reads shard map"| E

  P1 -->|"quorum + 2PC"| Z1
  P1 -->|"quorum + 2PC"| Z2
  P1 -->|"quorum + 2PC"| Z3
  P1 -->|"quorum + 2PC"| Z4
  P1 -->|"quorum + 2PC"| Z5

  P1 <-->|"async replication (TLS)"| RP
```

📄 From the source: The client library stays thin, proxies do routing + replication coordination using etcd-held shard mapping, and storage servers persist data (RocksDB is mentioned). Replication inside a cluster is synchronous quorum-based; replication across data centers is asynchronous between proxies.

## 4. How it works — step by step

We’ll trace one running example end-to-end: **idempotent payment processing**.

💭 Assumption / hypothetical: A payment request has a stable idempotency key `idem:pay:2026-11-29:alice:order123`. We store it with TTL 24 hours to prevent duplicate processing during retries.

### Step-by-step flow (write path)

1. **Client call**: a payments service calls `Put(key, value, ttl)` on the JunoDB client library.
2. **TLS to proxy**: the client connects to a proxy via TLS (📄 client ↔ proxy uses TLS).
3. **Optional payload encryption**:
   - If the client already encrypted the payload, it sets a metadata flag.
   - Otherwise, the proxy encrypts (📄 proxy detects via metadata flag and encrypts).
4. **Partitioning**: the proxy hashes the key and finds the shard / micro-shard (📄 consistent hashing, shards, micro-shards).
5. **Shard routing**: the proxy reads the shard map from etcd (📄 shard map stored in etcd) and selects the storage group.
6. **Synchronous replication inside the data center**:
   - Proxy coordinates a write to N zone replicas in that storage group.
   - It requires **W acknowledgements** (📄 typical N=5, W=3).
   - The blog states 2PC is used to ensure consistency.
7. **Persist**: each storage server stores the encrypted payload, using memory and/or RocksDB (📄 RocksDB mentioned).
8. **Return**: the proxy returns success to the client.
9. **Async cross-DC replication**: the proxy ships the update to proxies in another data center asynchronously (📄 replication is async between proxies).

### Read path (later retry)

When the same payment is retried:
1. Client sends `Get(idemKey)` to proxy (TLS).
2. Proxy routes to the same shard.
3. Proxy reads from **R replicas** (📄 typical R=3) and returns the value if present.
4. Application sees the idempotency marker and **skips duplicate processing**.

```mermaid
sequenceDiagram
  participant C as Client service
  participant LB as Load balancer
  participant P as JunoDB proxy
  participant E as etcd
  participant S1 as Storage zone1
  participant S2 as Storage zone2
  participant S3 as Storage zone3
  participant S4 as Storage zone4
  participant S5 as Storage zone5
  participant RP as Remote proxy

  C->>LB: Put(idemKey, value, ttl)
  LB->>P: Forward request
  P->>E: Read shard map
  P->>P: Encrypt payload if needed
  P->>S1: Prepare write
  P->>S2: Prepare write
  P->>S3: Prepare write
  P->>S4: Prepare write
  P->>S5: Prepare write
  S1-->>P: ACK
  S2-->>P: ACK
  S3-->>P: ACK
  P->>S1: Commit
  P->>S2: Commit
  P->>S3: Commit
  P-->>C: Success
  P-->>RP: Async replicate update
```

🧠 Engineering knowledge: The exact “prepare/commit” messages are an illustrative mapping of 2PC to replication. The blog states 2PC is used but does not provide protocol-level details.

## 5. Deep dive — internals

### Client library (thin by design)

In simple terms: the client library gives apps a simple get/put API and pushes routing/replication complexity to proxies.

📄 From the source: The JunoDB client library is “thin” and implemented in multiple languages (Java, Go, C++, Node, Python).

**Why this matters:** thin clients are easier to upgrade and keep consistent across languages. Proxies can evolve behavior without forcing application redeploys.

**What the client likely does (high-level):**
- Maintain a small pool of TLS connections to proxies.
- Serialize requests (key, value, TTL, metadata flags).
- Handle retries with timeouts.

💭 Assumption / hypothetical (example API):

```text
Put(key="idem:...", value={"status":"seen"}, ttlSeconds=86400, encrypted=false)
Get(key="idem:...")
```

### Proxies (routing, quorum coordination, replication fan-out)

In simple terms: proxies are the brain of the cluster, turning a simple client request into coordinated work across many storage replicas.

📄 From the source: Proxies:
- sit behind a load balancer
- accept client traffic and cross-DC replication traffic
- connect to all storage servers
- forward each request to a group of storage servers based on shard mapping in etcd

**Connection scaling:**
- 📄 If proxy connections reach limits, add proxies.
- 📄 This adds a small latency cost (an extra hop), but scales out connection handling.

**A proxy’s key responsibilities (expanded):**
- Determine shard/micro-shard from key (consistent hashing).
- Look up shard ownership in etcd.
- Choose replica set for the storage group.
- Enforce quorum parameters (N/R/W).
- Enforce timeouts (📄 read timeout ≤100ms used for failure detection).
- Coordinate 2PC-like flow for writes (blog claim).
- Encrypt payload if client didn’t.
- Replicate asynchronously to other data centers (proxy-to-proxy).

```mermaid
flowchart TD
  P["Proxy: handle client request"] --> H["Hash key → shard/micro-shard"]
  H --> M["Read shard map from etcd"]
  M --> R["Pick storage group replicas"]
  R --> Q["Run quorum write or quorum read"]
  Q --> T["Apply timeout, mark node unhealthy"]
  Q --> X["Return response"]
  Q --> CR["Async replicate to remote proxies"]
```

### Shards, micro-shards, and shard maps (data placement and rebalancing)

In simple terms: you pre-split the keyspace into many fixed buckets (shards), then you move small pieces (micro-shards) to rebalance when adding/removing nodes.

📄 From the source:
- Shard count is fixed for the cluster lifetime.
- Production typically uses **1,024 shards**.
- Shard map is pre-generated and stored in etcd.
- Changes to shard map trigger data redistribution.
- Micro-shards are “building blocks” for redistribution.

**Worked example (toy numbers):**

💭 Assumption / hypothetical:
- 1,024 shards
- each shard has 100 micro-shards
- total micro-shards = 102,400

If you add 10 new storage nodes, you can move (say) 5% of micro-shards to them. That’s 5,120 micro-shards, rather than rebalancing everything.

**Operational implication:** moving micro-shards means background data copy + ownership flips. That process must be safe and observable to avoid serving stale reads.

### Storage layout: zones (columns) and storage groups (rows)

In simple terms: each piece of data lives in a “row” (storage group) and has replicas across “columns” (zones), so a whole zone can fail without downtime.

📄 From the source: Nodes form a grid: columns are zones, rows are storage groups.

```text
           Zone1   Zone2   Zone3   Zone4   Zone5
Group1       N       N       N       N       N
Group2       N       N       N       N       N
Group3       N       N       N       N       N
```

📄 From the source: In bare metal, zones correspond to racks without shared power/switch; in cloud, zones correspond to availability zones.

**What this buys you:** you can lose nodes or even a whole zone and still satisfy quorums.

### Quorum protocol (why the rules guarantee consistent reads)

In simple terms: if every successful write is acknowledged by W replicas, and every read consults R replicas, then as long as those sets overlap you’ll read something that saw the last write.

📄 From the source: JunoDB uses:
- Rule 1: **W + R > N**
- Rule 2: **W > N/2**
- Typical config: **N=5**, **R=3**, **W=3**

**Worked intersection example:**
- Any read contacts 3 replicas.
- Any successful write reached 3 replicas.
- With 5 total, two sets of size 3 must overlap in at least 1 replica.

🧠 Engineering knowledge: To make this real, you also need a **versioning scheme** (e.g., per-key version numbers or timestamps) so a reader can pick the newest among R responses. The blog does not specify the exact versioning technique.

### “No leader election” failover (fast path to availability)

In simple terms: if there’s no single leader, then a node can fail and the proxy can just talk to other replicas immediately.

📄 From the source:
- Failover is “automatic and instantaneous.”
- No leader re-election.
- Proxies detect failure via lost connection or timed-out read.
- Read timeout is typically **100 ms or less**.

```mermaid
sequenceDiagram
  participant P as Proxy
  participant S1 as Zone1 replica
  participant S2 as Zone2 replica
  participant S3 as Zone3 replica
  participant S4 as Zone4 replica
  participant S5 as Zone5 replica

  P->>S1: Read(key)
  P->>S2: Read(key)
  P->>S3: Read(key)
  P->>S4: Read(key)
  P->>S5: Read(key)
  S1-->>P: Value(v=17)
  S2-->>P: Value(v=17)
  S4-->>P: Value(v=17)
  note over P,S3: Timeout (<=100ms), mark S3 unhealthy
  P-->>P: Pick newest among R responses
  P-->>P: Route future requests away from S3
```

- Tolerates multiple node failures as long as not more than two failures are in the same storage group/row.

**Why this is powerful:** leader-based systems often pay a recovery cost (elect new leader, catch up logs). Quorum systems can keep serving if enough replicas respond.

**Tradeoff:** you may need more coordination per write (quorum + 2PC), and you need careful handling of partial failures.

### Cross–data-center replication (resilience and latency bridging)

In simple terms: within a site, you replicate synchronously for consistency. Between sites, you stream changes asynchronously so another site can take over if one goes down.

📄 From the source: JunoDB does cross-DC replication asynchronously “between proxies of each cluster”.

```mermaid
flowchart LR
  subgraph DC1["Data center A"]
    P1["Proxy A"]
  end
  subgraph DC2["Data center B"]
    P2["Proxy B"]
  end
  P1 <-->|"TLS + async replication"| P2
```

📄 From the source: This supports resilience to “catastrophic failure at one data center” without downtime.

🧠 Engineering knowledge: Async replication implies there can be a lag window. “Latency bridging” suggests JunoDB’s replication is fast enough (and reads are configured) so applications can treat remote reads as effectively current, but the blog does not specify the lag, conflict resolution, or cutover policy.

### Storage engine and persistence (RocksDB + pluggability)

In simple terms: storage servers keep hot data in memory and persist durable data to an embedded KV engine on disk.

📄 From the source: Storage servers store data “in memory or persistent storage using RocksDB.” JunoDB also has a “pluggable storage engine design.”

🧠 Engineering knowledge: RocksDB is typically used via a log-structured merge-tree (LSM) design:
- Writes append to a WAL and a memtable.
- Memtables flush to immutable SST files.
- Compaction merges SSTs in the background.

```mermaid
flowchart TD
  W["Write(key,value)"] --> WAL["WAL append"]
  WAL --> MEM["Memtable (in memory)"]
  MEM -->|"flush"| SST1["SST files (Level 0)"]
  SST1 -->|"compaction"| SST2["SST files (Lower levels)"]
  R["Read(key)"] --> MEM
  R --> SST1
  R --> SST2

  note1["Compaction trades
  write amplification for
  faster point lookups"]
  SST2 --- note1
```

💭 Assumption / hypothetical (tiny numbers): If the memtable holds 64 MB and you ingest 640 MB, you’ll flush ~10 memtables into SSTs, and compaction work becomes visible as background disk IO.


**Why this pairs well with a KV store:** high write throughput + predictable point lookups, but compaction can create latency spikes unless tuned.

### Security model (TLS + payload encryption + key management)

In simple terms: encrypt the pipe (TLS) and encrypt the data itself (payload), and manage keys so you can rotate them safely.

📄 From the source:
- TLS is enabled client ↔ proxy, and proxy ↔ proxy (cross-DC).
- Payload encryption happens at client or proxy, outside storage servers.
- Proxy encrypts only if metadata flag indicates not already encrypted.
- Storage engine stores encrypted data (encryption at rest).
- Key management handles certificates, sessions, key distribution, rotation.

**Worked example (encryption flow):**

| Stage | What travels/stores | Where encrypted? |
|---|---|---|
| Client → proxy | request bytes | TLS always; payload maybe plaintext or ciphertext |
| Proxy decision | checks metadata flag | if plaintext, encrypt payload |
| Proxy → storage | encrypted payload | TLS is not stated for proxy→storage in the blog; payload is encrypted regardless |
| Storage → disk | ciphertext in RocksDB | encrypted at rest |

🧠 Engineering knowledge: Separating payload encryption from TLS means data stays protected if it is copied, backed up, or inspected on disk. Key rotation needs re-encryption or envelope encryption (not described in the blog).

## 6. Scaling & performance math

### Connection scaling (why proxies matter)

📄 From the source: proxies were chosen to scale “the growing number of client connections.”

📄 From the source (repo benchmark report): In their benchmark setup (**1 proxy + 3 storage servers**, quorum **W=2**, `n1-highmem-32` machines), one proxy reached:
- **200K TLS connections** while holding **15K requests/sec** (5 KB payload, 10 clients)
- **80K requests/sec** at **3K connections** (CPU-bound at 80K/sec)

**Benchmark numbers (from the repo report):**

| Scenario | Load shape | Result | What limited it |
|---|---|---|---|
| Max TLS connections | Fixed **15K req/s**, **5 KB** payload, **10 clients** ramp **1K → 200K** TLS conns | **200K TLS conns** on one proxy, **RocksDB ~28 GB** after **1h** | Connection establishment is CPU-heavy (TLS handshakes) |
| Max throughput | Fixed **3K conns**, **2 clients** ramp **10K → 80K req/s**, **2 KB or 4.5 KB** payload | **80K req/s** on one proxy, **RocksDB ~27 GB** after **1h** | Proxy became CPU-saturated at ~80K/sec |

**How they generated load (`junoload`):**

```bash
./junoload -s <ip:port> -f 1000 -n 300 -l 4500 -ssl -ttl 259200 -p C:10,G:30,D:1 -t 3600 -c config.toml &> jload1_1 &
sleep 3
(repeated 5 times, jload1_1..jload1_5)
```

📄 From the source (repo benchmark report): `junoload` flags used above:
- `-s`: proxy address (`ip:port`)
- `-f`: requests/sec per executor
- `-n`: number of parallel executors
- `-l`: payload length in bytes
- `-ssl`: enable TLS
- `-ttl`: record TTL in seconds (259200 = 3 days)
- `-p`: request pattern mix (C=CREATE, G=GET, S=SET, U=UPDATE, D=DESTROY)
- `-t`: run duration in seconds
- `-c`: TOML config file

🧠 Engineering knowledge: The key lesson is that **proxies have two different ceilings**: one dominated by **connection establishment cost** (TLS handshakes), and one dominated by **steady-state CPU** for request processing.

💭 Assumption / hypothetical (back-of-envelope, using benchmark numbers):
- **Upper bound per-connection memory**: the benchmark machine had **214 GB RAM**. If a proxy could use all of it (it can’t), then \(214\,	ext{GB} / 200{,}000 pprox 1.1\,	ext{MB/conn}\). In practice, the real per-conn overhead must be well below that, but it’s a useful sanity bound.
- **How many proxies for X connections**: if your fleet needs 1,000,000 concurrent TLS connections to JunoDB, at **200K conn/proxy** you need about \(1{,}000{,}000 / 200{,}000 = 5\) proxies (plus headroom).
- **Throughput scaling**: if one proxy tops out around **80K req/s** before CPU saturates, then 800K req/s would need ~10 proxies (again plus headroom), assuming the storage tier can keep up.


💭 Assumption / hypothetical:
- 50,000 application instances (microservices + autoscaling)
- 200 storage nodes in a large cluster (📄 “over 200 storage nodes”)

**Without proxies** (client talks to every storage node):
- Connections ≈ 50,000 × 200 = **10,000,000** connections

**With proxies**:
- If there are 500 proxies and each app keeps 2 connections to a proxy pool:
- App→proxy connections ≈ 50,000 × 2 = **100,000** connections
- Proxy→storage connections ≈ 500 × 200 = **100,000** connections
- Total ≈ **200,000** connections

Even if these numbers are off, the shape of the math shows why proxy fan-in helps.

### Data/throughput scaling (shards, nodes, and parallelism)

📄 From the source: production often uses **1,024 shards**.

💭 Assumption / hypothetical:
- 200 storage nodes
- each shard is replicated across 5 zones (📄 typical N=5)

Ignoring replication, shard ownership per node on average is:
- 1,024 / 200 ≈ **5.12 shards per node**

With replication, the cluster stores 5 replicas of each shard’s data, so total stored bytes is ~5× logical dataset size.

### Availability target (what “six 9s” implies)

📄 From the source: JunoDB achieves “six 9’s” availability.

🧠 Engineering knowledge: 99.9999% availability corresponds to ~31.5 seconds downtime per year:

\[
(1 - 0.999999) \times 365 \times 24 \times 3600 \approx 31.5\,\text{seconds/year}
\]

That target forces:
- fast failure detection (📄 ≤100ms timeouts)
- no long control-plane pauses (📄 no leader election)
- strong fault domain isolation (zones/racks/AZs)

### What changes at 10× and 100× scale

- **10× more app instances**: scale proxies horizontally; client libraries stay unchanged (📄 “thin client”).
- **10× more data**: shard count stays fixed (📄), so each shard gets larger; micro-shards help redistribute but compactions and disk IO become bottlenecks.
- **100× more traffic**: the “hot key” problem dominates. Even with 1,024 shards, one key can overload a replica set; mitigation requires application-level key design or proxy-level throttling (not discussed in the blog).

## 7. Design decisions & alternatives

| Decision in JunoDB (per blog) | Why it helps | Tradeoffs | Common alternatives |
|---|---|---|---|
| Proxy-based routing | 📄 Linear connection scaling by adding proxies | Extra hop adds latency, proxy tier must be scaled and highly available | “Smart clients” that route directly (e.g., Cassandra-style drivers) |
| Consistent hashing + fixed shard count | 📄 Minimal movement on cluster resize, simpler operational model | Harder to change shard count later, need careful redistribution | Range partitioning; dynamic partition splits |
| Micro-shards for redistribution | 📄 Faster incremental scale-out | More metadata and background copy complexity | Move whole shards; live re-sharding |
| Quorum replication across zones | 📄 High availability and consistency | More coordination per write | Leader/follower replication; single leader per shard |
| 2PC for consistency | 📄 Atomicity across replicas (blog claim) | Higher write latency, failure complexity | Paxos/Raft per shard; last-write-wins with repair |
| Async cross-DC replication | 📄 Survive site failure, support active-active | Lag window and conflict handling complexity | Synchronous geo-replication (higher latency); primary/secondary |
| TLS + payload encryption | 📄 Protect in transit and at rest | Key management operational burden | TLS-only; disk encryption only |

🧠 Engineering knowledge: A proxy-based design is especially compelling when you need many client languages (📄 Java/Go/C++/Node/Python) and want to centralize “smart” behavior.

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Storage node crash | 📄 proxy sees lost connection or read timeout (≤100ms) | Reduced replica count, higher latency | Proxy stops routing to node, uses remaining replicas | Health checks, redundancy, safe rollouts |
| Two nodes fail in same storage group row | 📄 design limit is “no more than two breakdowns” in same row | Quorum might not be satisfiable for that shard | Shift traffic, replace nodes, restore replicas | Spread risk, capacity buffers, proactive replacement |
| Whole zone outage (rack/AZ) | Missing nodes in one column | Still serves if quorums satisfied (e.g., N=5, W=3) | Keep operating, then backfill when zone returns | Fault domain isolation, zone-aware placement |
| Proxy overload | High CPU/latency, dropped connections | Elevated tail latency, failed requests | Add proxies (📄), scale LB, shed load | Autoscaling, connection limits, backpressure |
| etcd unavailable | Proxy can’t refresh shard map | Risk of stale routing, inability to react to reconfig | Run etcd as HA cluster, cache shard map | Multi-node etcd, careful upgrades |
| Cross-DC link failure | Replication lag stops | Remote DC becomes stale | Continue serving within DC, resume replication later | Multi-path links, monitoring lag |
| Encryption key rotation failure | Errors decrypting values | Read/write failures for encrypted payloads | Roll back rotation, re-issue keys | Staged rotation, canary, dual-read keys |
| Disk full on storage server | Storage write failures | Partial unavailability, potential data loss risk | Stop routing writes, add capacity, rebalance | Disk monitoring, compaction tuning, quotas |

🧠 Engineering knowledge: Achieving “six 9s” typically requires relentless operational discipline: safe deploys, fast rollback, SLOs, and continuous failure testing.

## 9. Critical evaluation

**Strengths (supported by the blog):**
- 📄 Strong availability story: zones + quorums + fast failure detection, no leader election.
- 📄 Connection scaling decoupled from storage scaling via proxies.
- 📄 Security-by-default posture (TLS and encryption).
- 📄 Operational scalability: fixed shard count, micro-shards for redistribution.

**Open questions / hidden complexity (not answered in the blog):**
- **Write conflict resolution**: With multi-replica writes and async cross-DC replication, what is the conflict policy?
- **Versioning and read repair**: How does the system pick the “latest” response among R reads?
- **Redistribution safety**: How does micro-shard movement avoid serving stale data during ownership changes?
- **Performance details**: the blog’s charts are images, so the blog post alone is light on numeric values, but the repo benchmark report fills in key numbers (connections, req/s, CPU saturation, setup).

**Potential improvements (hypothetical):**
- Explicitly document consistency model (linearizable vs sequential vs eventual) per operation.
- Publish latency histograms and tail latency under failures (timeouts, disk contention, compactions).
- Add a formal cross-DC replication conflict story if active-active writes are supported.

## 10. Interview angle (Staff / Principal)

### How to present this design

- Start with the business constraint: **massive connection fan-in** from microservices plus strict availability/security.
- Explain the architectural pivot: **thin clients + proxy tier** to scale connections and centralize complexity.
- Describe data placement: **consistent hashing over many fixed shards**, plus micro-shards for rebalancing.
- Describe availability: **multi-zone synchronous quorum replication** and **async cross-DC replication**.
- Call out security: TLS everywhere relevant and payload encryption before storage.
- Close with tradeoffs: extra hop latency, operational complexity of quorum/2PC and redistribution.

### Follow-up questions (with model answers)

**Q1: Why would you choose proxies instead of smart clients?**
<details><summary>Answer</summary>
Proxies reduce the number of client-to-storage connections and centralize routing/replication logic. This is especially valuable when you have many languages and want consistent behavior without redeploying every service. The cost is an extra hop and the need to scale/operate the proxy tier.
</details>

**Q2: With N=5, R=3, W=3, what guarantees do you get?**
<details><summary>Answer</summary>
You get quorum intersection: every read quorum intersects every write quorum, so reads can observe the latest successful write if replicas carry versions and the reader picks the newest. You also prevent split-brain writes because W>N/2.
</details>

**Q3: What’s the risk of async cross-DC replication?**
<details><summary>Answer</summary>
There is a lag window where a remote site may not have the latest write. If both sites accept writes, you need conflict resolution. The blog says replication is async but doesn’t specify the conflict model.
</details>

**Q4: What are common bottlenecks in RocksDB-backed KV stores?**
<details><summary>Answer</summary>
Compaction and disk IO are common sources of tail latency. Write amplification and read amplification increase with poorly tuned compactions. You need careful tuning and monitoring of SST levels, write stalls, and disk throughput.
</details>

**Q5: How do you design keys to avoid hotspots?**
<details><summary>Answer</summary>
Avoid keys where many requests concentrate on one shard/replica set (e.g., a global counter). Introduce sharding within the key (like counter buckets) or use per-entity keys. Hot key mitigation is often more effective at the application level than the storage level.
</details>

**Common mistakes to avoid in interviews:**
- Claiming quorum automatically implies “strong consistency” without explaining versions.
- Ignoring tail latencies and the operational cost of 2PC/quorum.
- Forgetting that proxy tiers must be as highly available as storage tiers.

## 11. Key insights & reusable patterns

- **Proxy tiers are a scalability primitive** when client fan-out is the bottleneck.
- **Fixed partitions + consistent hashing** simplify scaling while limiting data movement.
- **Micro-sharding is an operational optimization**: small movable units for fast rebalancing.
- **Quorum rules are simple but powerful**: W+R>N and W>N/2 explain a lot.
- **Security-by-default** requires key management as a first-class system component.

## 12. Common misconceptions

- “Quorum means linearizable.” Not necessarily. You also need well-defined ordering/versioning and careful handling of retries and timeouts.
- “Async replication gives consistent reads everywhere.” Async replication typically implies a lag window; “latency bridging” suggests a technique but doesn’t remove physics.
- “Proxies are always slower.” Proxies add a hop, but can reduce overall latency by simplifying clients, improving connection reuse, and enabling centralized optimizations.

## 13. Revision cheat sheet

- **Proxy-based scaling**: add proxies to scale client connections.
- **Partitioning**: consistent hashing over fixed shards (📄 1,024 typical) + micro-shards.
- **Within-DC availability**: zones + quorum replication; typical (📄) N=5, R=3, W=3.
- **Failover**: no leader election, proxies use ≤100ms timeouts to route around failures.
- **Cross-DC**: async proxy-to-proxy replication.
- **Security**: TLS in transit, payload encryption at client/proxy, encrypted at rest, key rotation.

## 14. Self-test questions

**1) Why does a proxy tier help with microservices?**
<details><summary>Answer</summary>
It reduces connection fan-out from apps to storage and centralizes routing/replication logic. Apps maintain fewer connections and don’t need to know the storage topology.
</details>

**2) What do the quorum rules W+R>N and W>N/2 achieve?**
<details><summary>Answer</summary>
W+R>N ensures read/write quorums intersect, so reads can see the latest write if versions are compared. W>N/2 prevents two concurrent writes from both committing in disjoint majorities.
</details>

**3) Why keep shard count fixed for a cluster’s lifetime?**
<details><summary>Answer</summary>
It simplifies routing and operations because you only reassign shard ownership, not redefine partitions. Changing shard count is effectively a re-sharding migration.
</details>

**4) What’s the point of micro-shards?**
<details><summary>Answer</summary>
They let you rebalance in smaller chunks, moving only the amount of data you need to relieve hotspots or utilize new nodes, instead of moving entire large shards.
</details>

**5) Why encrypt payloads in addition to TLS?**
<details><summary>Answer</summary>
TLS protects data in transit. Payload encryption ensures data remains protected at rest and across internal hops or storage access, even if transport encryption terminates earlier.
</details>

**6) What does “no leader election” imply during failures?**
<details><summary>Answer</summary>
The system can keep serving by routing to remaining replicas without waiting for a leader to be elected and caught up, which reduces downtime and recovery latency.
</details>

**7) What information is missing from the blog to fully assess consistency?**
<details><summary>Answer</summary>
The exact consistency model (linearizable vs eventual), versioning scheme, conflict resolution across data centers, and how reads choose among replica responses.
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Intro: open-source announcement | JunoDB open-sourced on GitHub; scalable, secure, highly available | 📰 intro, TL;DR |
| PayPal dependence | Virtually every core backend uses JunoDB | 📰 intro |
| Purpose | Store/cache data for fast access and DB load reduction | 📰 intro, §2 |
| “Not just another NoSQL” | Built for PayPal: security, consistency, availability, low latency, scale | 📰 intro, TL;DR |
| Cost-effective | Designed to keep costs manageable | 📰 intro, §9 |
| Evolution | C++ single-threaded → Go concurrent; in-memory short TTL → persistent long TTL | 📰 evolution paragraph |
| Security evolution | On-disk encryption; TLS in transit by default | 📰 intro, §5 Security |
| Data redistribution | Quick scaling out via redistribution | 📰 intro, §5 Shards/micro-shards |
| Availability + traffic | Six 9s availability; 350B daily requests | 📰 intro, §6 availability math |
| Quote | CIO quote about open-sourcing | 📰 intro (context) |
| Use case 1: caching | Cache seconds to days, reduce calls to expensive systems | 📰 use cases, running example framing |
| Use case 2: idempotency | Short TTL store to avoid duplicate processing; distributed locking variant | 📰 use cases, §4 running example |
| Use case 3: counters | Limits counters for availability/compliance | 📰 use cases |
| Use case 4: limited SoR | Not permanent SoR, but used for some multi-year SoR needs | 📰 use cases, Keywords |
| Use case 5: latency bridging | Fast inter-cluster replication masks Oracle replication delays | 📰 use cases, §5 cross-DC |
| Architecture overview | Proxy-based design, thin clients, consistent hashing, quorum + 2PC | 📰 architecture, §3 diagram, §5 internals |
| Security overview | TLS + payload encryption + pluggable storage engine | 📰 architecture, §5 security |
| Components list | Client library, proxy, storage server | 📰 architecture components, §5 subsections |
| Scaling needs | Scale connections and scale data/throughput | §2 problem, §6 scaling math |
| Connection scaling | Add proxies; slight latency cost | §2, §6 connection math |
| Data scaling | Consistent hashing partitions shards, minimal movement | §5 shards, prerequisites |
| Micro-shards | Used as building blocks for redistribution | §1 micro-shards, §5 shards |
| Shard count | Typically 1,024 shards | 📰, TL;DR, §5 shards, §6 |
| Large cluster size | Over 200 storage nodes, 100B+ requests/day for large cluster | 📰, §6 |
| Replication within cluster | Grid: zones (columns) + storage groups (rows), synchronous replication | 📰 availability, §5 grid |
| Quorum rules | W+R>N and W>N/2; typical N=5 R=3 W=3 | 📰 availability, §1 quorums, §5 quorums |
| Failover | Automatic, instantaneous, no leader election, timeout ≤100ms | 📰 availability, §5 failover |
| Zone maintenance | Take a zone offline without downtime | 📰 availability, §8 failures |
| Cross-DC replication | Async replication between proxies across data centers | 📰 availability, §5 cross-DC |
| Performance charts (2 images) | Benchmark results for a 4-node cluster under 2/3 read and 1/3 write workload | 📰 performance, §6 repo benchmark table |
| Repo benchmark report: headline | One proxy supports 200K TLS connections and 80K req/s | 📰 performance, §6 Connection scaling |
| Repo benchmark: 200K TLS connections | Fixed 15K req/s, 5 KB payload, 10 clients ramp 1K→200K; RocksDB ~28 GB after 1h | 📰 performance, §6 table + math |
| Repo benchmark: 80K req/s throughput | Fixed 3K conns, 2 clients ramp 10K→80K; CPU saturated at 80K; RocksDB ~27 GB after 1h | 📰 performance, §6 table + math |
| Repo benchmark: junoload command and flags | Sample command and flag meanings (-s, -f, -n, -l, -ssl, -ttl, -p, -t, -c) | §6 junoload flags |
| Repo benchmark: machine setup | 1 proxy + 3 storage, W=2; n1-highmem-32 (32 vCPU, 214 GB RAM), 450 GB balanced SSD | 📰 performance, §6 Connection scaling |
| Security details | TLS paths, payload encryption at client/proxy, metadata flag, encrypted at rest | 📰 security, §5 security |
| Key management | Certificates, sessions, key distribution, rotation | 📰 security, §5 security |
| Closing summary | Recap motivations and key features | 📰 closing |
| Future articles | More deep dives promised | 📰 closing, §9 |
| How to use | Demos/videos for server setup and client tutorial | 📰 closing |
| Open-source license | Apache 2.0 | 📰 closing, Keywords |
| Roadmap | Golang client + Kubernetes operator upcoming | 📰 closing |
| Acknowledgements | List of contributors thanked | 📰 closing (not technical) |

## References

- PayPal Tech blog post (cached text): [Unlocking the Power of JunoDB: PayPal’s Key-Value Store Goes Open-Source](https://medium.com/paypal-tech/unlocking-the-power-of-junodb-paypals-key-value-store-goes-open-source-ee85f935bdc1)
- Background reading (not fetched for this note): RocksDB, etcd, quorum replication, consistent hashing
