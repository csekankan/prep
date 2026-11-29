# Running a multi-region Zookeeper — Explained
> **Source:** [Running a multi-region Zookeeper](https://blog.flipkart.tech/running-a-multi-region-zookeeper-58e52cec44ff) · Flipkart (Ankur Jain) · Aug 17, 2021
> **Concept:** 09-scalability-performance-and-reliability
> **Related sources used:** none
> **Access notes:** Medium-hosted; images not captured, diagrams recreated from text.
> **Reading time:** ~45 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)
📄 From the source: Flipkart uses Apache ZooKeeper as the backend store for a configuration-management platform. Each “configuration object” is stored as a ZooKeeper **znode** (a small record identified by a path) holding a small JSON payload. The platform also **propagates changes** to clients and affects runtime behavior in time-sensitive use cases.

📄 From the source: Many Flipkart apps are deployed **active-active** across multiple regions so the business remains available if one data center/region fails. That creates a new requirement for the configuration platform: **global configuration objects**, meaning clients in multiple regions need to **read and write** configuration consistently.

📄 From the source: The article first recaps ZooKeeper behaviors that matter for this problem, then lists a “compiled set of best practices” Flipkart found useful for **multi-region ZooKeeper** deployments where **voting members** of an ensemble are spread across regions.

📄 From the source: The multi-region goals are:
- **Strongly consistent writes across regions** (use ZooKeeper quorum to coordinate).
- **Survive a region failure or link failure** (other regions can still read/write if one region is down or temporarily disconnected).
- **Remain read-available in an isolated region** (if a region gets isolated from others, serve reads there even if stale).

📄 From the source: ZooKeeper can be viewed as a small KV store whose dataset must fit in memory on each instance. That constraint makes reads fast (served from memory) but limits dataset size.

📄 From the source: ZooKeeper is quorum-based for writes. In a **3-node** ensemble, a write must be acknowledged by a **majority**: the leader plus at least one follower. Because followers can lag, some instances may serve **stale reads** for a period depending on the client’s consistency mode (the blog references ZooKeeper’s “sequential read consistency” concept).

📄 From the source: ZooKeeper uses **ZAB** (ZooKeeper Atomic Broadcast) for ordering and agreement. The blog shows a simplified ZAB picture and explicitly notes it skips the **commit step** for brevity.

📄 From the source: Writes are globally ordered. Every znode has a **version** that increments on successful writes; concurrent writes can be detected and rejected to preserve consistency.

📄 From the source: ZooKeeper supports **watches** so clients can subscribe to changes without polling. A client can connect to any instance, set a watch using a znode path and a known version, and get notified when the znode changes (update/delete/create).

📄 From the source: For multi-region ZooKeeper, Flipkart recommends several production best practices:

📄 From the source: **Spread voting instances across at least 3 regions**. ZooKeeper stays available for reads and writes if at least \((n/2)+1\) voting members are available. With 5 nodes split across only two regions as 3+2, the region with 2 nodes becomes unavailable if the 3-node region fails (or if the link to that region fails), because it cannot reach a majority. With 5 nodes spread as **2,2,1** across three regions, the system can remain available despite a **single region failure (any)** or a **link failure between any two regions** (out of the three).

📄 From the source: “Rule of thumb: **no region should have a majority**.” For 7 nodes, placement strategies like **3,3,1** or **3,2,2** can work.

📄 From the source: **Avoid cross-region client connections.** Any instance can serve reads from memory; writes are forwarded to the leader. If clients connect to instances in other regions, every request pays cross-region latency. This can be avoided by ensuring clients discover only **local** ZooKeeper instances (for example, by using region-specific domains).

📄 From the source: Caveat: if local ZooKeeper instances become unreachable due to a partial disaster/partition, clients in that region will see unavailability unless they can discover remote instances.

📄 From the source: **Scale reads using observers.** In a 5-node / 3-region setup where clients connect only to local nodes, each region might have only 2 local voting nodes. If the workload is read-heavy (common for ZooKeeper), you may need more read capacity. **Observers** are non-voting ensemble members that can serve reads (and watches) with the same eventual-consistency guarantees as voting members, but they **do not participate in quorum** for proposals.

📄 From the source: **Enable ZooKeeper read mode** (read-only mode). Normally, a partitioned instance does not serve reads/writes and disconnects clients. But some applications can tolerate **stale reads** (not out-of-order) for a short time and prefer read availability. If read mode is enabled, a partitioned instance can continue serving stale reads; once connectivity resumes, it catches up and delivers missed watch updates to clients. The blog notes this is especially handy for 2-region ensembles, and that Curator (a popular ZooKeeper client library) exposes an event when a server goes read-only.

📄 From the source: **Tune `tickTime`** for multi-region. Tick time is ZooKeeper’s time unit governing heartbeats and session handling. If an instance misses heartbeats for enough ticks, it is considered unhealthy. Default is **2 seconds**, but for multi-region you may need to change it based on inter-region latency characteristics.

📄 From the source: **Avoid write-heavy workloads.** Writes go through the leader and require acknowledgements from a majority to maintain global ordering, so ZooKeeper is not tuned for predominantly write patterns. Flipkart suggests reads should exceed writes by at least **one order of magnitude**, and they strive for **2–3 orders of magnitude** more reads than writes in production. In multi-region, the risk of write volume degrading the cluster is amplified due to cross-region latency.

📄 From the source: ZooKeeper has no built-in rate limiting. If client behavior is not tightly controlled, Flipkart recommends placing an **API layer** in front so you can gate access and protect ZooKeeper from malicious or unintended abuse.

📄 From the source: If you run private DCs and have traffic prioritization constructs (QoS), onboard ZooKeeper’s inter-node traffic to higher priority so rogue apps cannot saturate WAN links and starve ZooKeeper chatter.

📄 From the source: Summary: an ensemble deployed across **≥3 regions** with no region holding a majority can preserve read/write availability across partitions and disasters; you can further improve read availability with **read-mode**, scale reads with **observers**, and keep latency low via **local instance discovery**.

## 📖 Keywords used in this note
| Term | Gist (what it means here) |
|---|---|
| ZooKeeper | A coordination and metadata service that stores small records (znodes) and provides ordering and a quorum-based write protocol. |
| znode | ZooKeeper’s data record, addressed by a path like `/configs/appA/featureX`, containing a small value plus metadata (version, timestamps). |
| ensemble | A ZooKeeper cluster. In this note: the set of ZooKeeper servers that replicate state and run quorum agreement. |
| voting member | A ZooKeeper server that participates in quorum (leader election + write acknowledgements). |
| quorum / majority | The minimum number of voting members required to make progress on writes: \((n/2)+1\) for \(n\) voting members. |
| leader | The server that sequences and coordinates writes for the ensemble. Clients can connect anywhere, but writes flow through the leader. |
| follower | A voting server that receives proposals from the leader and acknowledges them, then applies committed transactions. |
| observer | A non-voting server that replicates state and serves reads/watches, but is excluded from quorum counts. |
| ZAB | ZooKeeper Atomic Broadcast, the protocol ZooKeeper uses to totally order state updates and replicate them to servers. |
| atomic broadcast | A replication primitive where all correct nodes deliver the same sequence of messages in the same order. |
| proposal | A leader-created record describing a state change (e.g., “set `/x` to value V at version k+1”) sent to followers for ack. |
| commit step | The ZAB phase where, after enough acks, the leader finalizes a proposal and instructs followers to apply it (the blog notes it simplified this). |
| znode version | A monotonically increasing counter on each znode, used to detect and reject concurrent modification races. |
| compare-and-set (CAS) write | A write that succeeds only if the current version matches what the client expects, preventing lost updates. |
| sequential consistency (ZooKeeper reads) | A client-facing guarantee that reads observe updates in an order consistent with the client’s session history; a follower may still be behind in absolute time. |
| watch | A one-shot subscription on a znode that triggers a notification when the znode changes, enabling change propagation without polling. |
| watch event | The notification sent to clients when a watched znode is created/updated/deleted. |
| active-active | A deployment where multiple regions actively serve traffic at the same time (not just hot standby). |
| multi-region ensemble | A ZooKeeper ensemble where voting members are spread across multiple regions to survive a region/link failure. |
| network partition | A connectivity failure where some regions/servers cannot reach others, splitting the system into groups. |
| isolated region | A region that cannot reach the rest of the ensemble due to partition(s). |
| read-only mode (read mode) | A ZooKeeper server mode that allows serving stale reads when the server is partitioned from quorum. |
| stale read | A read that returns an older value than the most recent committed write (but still internally consistent with a prefix of history). |
| tickTime | ZooKeeper’s time unit used for heartbeats and session timeout calculations; default in the blog is 2s. |
| heartbeat | Periodic liveness messages between servers (and session keepalives) used to detect failures. |
| session | A client’s logical connection to ZooKeeper with a timeout; expiration invalidates ephemeral znodes and watches. |
| Curator | A commonly used ZooKeeper client library; the blog mentions it can surface a read-only mode event to clients. |
| local instance discovery | Ensuring clients connect to ZooKeeper servers in the same region to avoid cross-region latency on every request. |
| region-specific domain | A practical way to implement local discovery, e.g. `zk-r1.company` vs `zk-r2.company`. |
| API layer (gateway) | A fronting service that controls and rate-limits access to ZooKeeper, since ZooKeeper itself lacks rate limiting. |
| traffic prioritization / QoS | Network controls that guarantee bandwidth/priority for critical traffic (here: ZooKeeper inter-node replication chatter). |
| read-heavy workload | A workload where reads dominate writes (Flipkart aims for 2–3 orders of magnitude more reads than writes). |

## TL;DR (5 bullets max)
- **Multi-region ZooKeeper works only if quorum survives a region or link failure**, so place voting members across **≥3 regions** and ensure **no region holds a majority**.
- **Writes are quorum + leader-sequenced** (ZAB), so WAN latency directly inflates write latency and makes write-heavy workloads risky.
- **Keep clients local** (region-specific discovery) to avoid paying cross-region latency on every read.
- **Use observers to scale reads** without increasing quorum size or write latency.
- **Enable read-only mode** (when acceptable) to keep isolated regions read-available with stale-but-in-order reads.

## 1. Prerequisites — concepts you need first

### 1.1 ZooKeeper ensembles and roles (leader, follower, observer)
**What it is:** A ZooKeeper **ensemble** is a set of servers that replicate the same state. One server is the **leader**; voting replicas are **followers**; optional **observers** replicate but do not vote.

**Why it matters here:** Multi-region reliability depends on **how many voting members remain connected** (quorum), while read scaling depends on adding **non-voting observers** safely.

**How it works (tiny example):** In a 5-voter ensemble, quorum is 3. If you add 3 observers, you now have 8 total servers serving reads, but quorum is still computed over the 5 voters (still 3).

### 1.2 ZAB quorum writes (majority acknowledgements) with a worked quorum example
**What it is:** ZAB is ZooKeeper’s replication protocol. A write is accepted only after the leader receives acknowledgements from a **majority of voting members** (quorum).

**Why it matters here:** In multi-region, quorum acknowledgements traverse WAN links. That increases latency, and if a region holds a majority, a region/link failure can drop you below quorum and stall everything.

**How it works (worked quorum example you can do by hand):**

💭 Ensemble layout (5 voters across 3 regions, the “2,2,1” pattern from the blog):
| Region | Voting servers |
|---|---|
| R1 | \(S1, S2\) |
| R2 | \(S3, S4\) |
| R3 | \(S5\) |

Quorum is \((5/2)+1 = 3\) votes.

Now walk through one write:
1. Client connects to a local server in R1 (say \(S1\)) and issues: `set /configs/appA/featureX = "on" (expected ver=12)`.
2. 💭 Assume the current leader is \(S3\) (in R2). If \(S1\) isn’t leader, it forwards the request to \(S3\).
3. The leader \(S3\) broadcasts a proposal to the other voters \((S1,S2,S4,S5)\).
4. The write can commit as soon as the leader has **any 2 acks** (leader + 2 = 3 votes).

Worked timing intuition (why WAN matters):
- 💭 Suppose R2↔R1 RTT is 60 ms and R2↔R3 RTT is 90 ms.
- If the acks arrive from \(S4\) (same region, fast) and \(S1\) (cross-region, 60 ms), quorum is reached quickly.
- If the only reachable acks are cross-region (e.g., \(S1\) and \(S5\)), quorum is still possible but latency is higher.

What quorum does **not** count:
- If you add observers in R1 for read scaling, they may replicate state, but they do **not** add votes.
- So if a failure leaves only **2 voters connected**, the system cannot commit writes, even with many observers.

### 1.3 Leader election and why cross-region placement changes the outcome
**What it is:** ZooKeeper elects a leader among voting members. If the leader fails or becomes disconnected from quorum, the ensemble elects a new leader.

**Why it matters here:** In a region outage or link partition, you want the surviving connected set to still be able to elect a leader and reach quorum. Placement determines whether any region can “trap” the quorum.

**How it works (tiny example):**
- With 5 voters split 3 in R1 and 2 in R2, if R1 is lost, R2 has only 2 voters—no quorum—so it cannot elect a functioning leader for writes.
- With 5 voters split 2,2,1 across R1,R2,R3, losing any one region still leaves 3 voters across the other two regions, preserving quorum and leader election.

### 1.4 Watches: change propagation without polling
**What it is:** A watch is a subscription on a znode that triggers a notification when the znode changes (create/update/delete).

**Why it matters here:** The Flipkart use case is configuration management: clients need timely propagation of changes. Watches are the primitive that makes that efficient.

**How it works (tiny example):** A client reads `/configs/appA/featureX` at version 12 and sets a watch. When a write updates it to version 13, ZooKeeper sends a watch event; the client re-reads to fetch the new value.

### 1.5 Read-only mode and “stale but in order”
**What it is:** When a server can’t reach quorum, it usually stops serving. With **read-only mode** enabled, it can keep serving reads even while partitioned, returning stale data.

**Why it matters here:** One explicit goal is “remaining read-available in the isolated region.” Read-only mode is the mechanism.

**How it works (tiny example):** If R2 is isolated, its local server can keep answering reads from its last-known committed state. It cannot accept new writes. When the partition heals, it catches up and watch notifications resume.

## 2. The problem
📄 From the source: Flipkart’s configuration platform stores configuration objects in ZooKeeper znodes and pushes updates to clients for time-sensitive behavior changes.

📄 From the source: Flipkart runs many applications active-active across multiple regions for resilience. That implies:
- **Functional requirements:** clients in multiple regions must read and write shared configuration objects, and receive change notifications.
- **Non-functional requirements:** strong write consistency (no split-brain configs), availability under a region failure or a link failure, and preferably read availability even for an isolated region (with acceptable staleness).

📄 From the source: A naive multi-region setup (e.g., 5 voters split 3+2 across two regions) fails the availability goal because if the majority region fails or is disconnected, the minority region cannot reach quorum and becomes unavailable for both reads and writes.

🧠 Engineering knowledge: This is a classic “quorum placement” problem: you are not just choosing a replication factor; you are choosing how failures map to quorum loss. In multi-region, the failure domains are entire regions and WAN links, not individual machines.

## 3. The solution at a glance
📄 From the source: Deploy a ZooKeeper ensemble with voting members across **≥3 regions** such that **no single region holds a majority**, keep clients connected to **local instances** to avoid WAN latency, and use **observers** and **read-only mode** for read scaling and read availability under partitions.

```mermaid
flowchart TD
  subgraph R1["Region R1"]
    C1["Clients (R1)"]
    V1["ZooKeeper voter (R1-1)"]
    V2["ZooKeeper voter (R1-2)"]
    O1["ZooKeeper observer (optional)"]
  end
  subgraph R2["Region R2"]
    C2["Clients (R2)"]
    V3["ZooKeeper voter (R2-1)"]
    V4["ZooKeeper voter (R2-2)"]
    O2["ZooKeeper observer (optional)"]
  end
  subgraph R3["Region R3 (tie-breaker)"]
    C3["Clients (R3)"]
    V5["ZooKeeper voter (R3-1)"]
  end

  C1 -->|"local discovery"| V1
  C1 -->|"local discovery"| V2
  C2 -->|"local discovery"| V3
  C2 -->|"local discovery"| V4
  C3 -->|"local discovery"| V5

  C1 -->|"read scale (optional)"| O1
  C2 -->|"read scale (optional)"| O2

  V1 <-->|"ZAB replication, quorum acks"| V3
  V1 <-->|"ZAB replication, quorum acks"| V5
  V2 <-->|"ZAB replication, quorum acks"| V4
  V3 <-->|"ZAB replication, quorum acks"| V5

  O1 -->|"replicate from leader"| V1
  O2 -->|"replicate from leader"| V3
```

One-paragraph explanation: voting members (the quorum) are spread across three regions in a 2,2,1 pattern for a 5-voter ensemble. Clients talk to local servers for low latency. Writes still require quorum acks across regions, so this design trades **write latency** for **survivability**. Observers add read capacity without raising quorum size, and read-only mode can keep isolated regions serving reads during partitions.

## 4. How it works — step by step
Running example (concrete data): A config platform stores a feature flag in a znode.
- Path: `/configs/payments/featureX`
- Value: `{"enabled": false, "rollout": 0}`

### 4.1 Normal operation: a cross-region consistent write
1. A client in **R1** wants to enable the feature. It connects to a **local** ZooKeeper server (V1) found via region-specific discovery.
2. The client issues `set /configs/payments/featureX = {"enabled": true, "rollout": 100}` with an expected version (CAS) to avoid overwriting concurrent updates.
3. If V1 is not the leader, it forwards the write to the current leader (say V3 in R2).
4. The leader assigns the next zxid (ZooKeeper transaction id) and broadcasts a **proposal** to followers (and observers for replication, but observers do not ack for quorum).
5. Voting followers persist/validate the proposal and send **acks** back.
6. Once the leader has acks from a **majority** of voters (3 out of 5), it commits the write and responds success to the client.
7. Servers trigger **watch events** for clients watching `/configs/payments/featureX`, prompting them to re-read and update runtime behavior.

```mermaid
sequenceDiagram
  participant CR1 as Client (R1)
  participant V1 as Voter R1-1
  participant L as Leader (current)
  participant V2 as Voter R1-2
  participant V4 as Voter R2-2
  participant V5 as Voter R3-1

  CR1->>V1: set /configs/payments/featureX (expected ver=12)
  V1->>L: forward write (if not leader)
  L->>V2: propose zxid=101
  L->>V4: propose zxid=101
  L->>V5: propose zxid=101
  V2-->>L: ack zxid=101
  V4-->>L: ack zxid=101
  L->>V1: commit zxid=101
  L-->>CR1: ok (quorum reached)
  Note over V1,V5: watches fire, clients re-read updated znode
```

### 4.2 Link failure: one region isolated, rest continues
📄 From the source: With voters across three regions and no region holding a majority, the ensemble can continue to serve reads and writes if one region fails or a link fails between any two regions.

Concretely (5 voters as 2,2,1):
- If **R1 goes down**, R2+R3 still have 3 voters (2+1) → quorum holds → reads+writes continue.
- If **R1↔R2 link fails** but both can still talk to R3, then the connected component that includes R3 and any 2 voters can still form quorum; the disconnected side without R3 may lose quorum. Placement ensures the “tie-breaker” region prevents symmetric splits.

### 4.3 Region becomes isolated: keep reads via read-only mode
📄 From the source: If read-only mode is enabled, a partitioned server can keep serving stale reads to connected clients in the isolated region, then catch up and resume watch delivery when connectivity returns.

## 5. Deep dive — internals

### 5.1 ZooKeeper data model for configuration management (znodes, versions, CAS)
In simple terms: ZooKeeper stores small values under path-like keys, and each key has a version so clients can safely update without overwriting each other.

📄 From the source: Flipkart stores each configuration object as a znode with a small JSON payload. Writes increment a znode version; concurrent modifications are detected and rejected.

Worked example (concurrent update protection):
| Step | Client A | Client B | Result |
|---|---|---|---|
| 1 | read ver=12 | read ver=12 | both see same state |
| 2 | set with expected ver=12 |  | succeeds, new ver=13 |
| 3 |  | set with expected ver=12 | rejected (version mismatch) |

🧠 Engineering knowledge: This “expected version” pattern is a practical CAS primitive. It turns a fragile “last write wins” config update into a safe workflow where you must re-read and merge if someone else updated first.

### 5.2 ZAB write pipeline, ordering, and quorum latency across regions
In simple terms: The leader assigns every write a position in one global order and waits for a majority of voters to acknowledge it before committing.

📄 From the source: “Any write operation needs ack from a majority.” Writes are ordered; versions detect concurrency; ZAB details are simplified in the blog (commit step omitted).

🧠 Engineering knowledge: A realistic ZAB pipeline has (at least) these phases:
1. **Leader receives** a write request and assigns a monotonically increasing id (zxid).
2. Leader sends a **proposal** to followers.
3. Followers persist the proposal (often to disk) and **ack**.
4. When leader has quorum acks, it sends a **commit** message.
5. Followers apply the transaction to the in-memory data tree and trigger watches.

Visual: quorum ack requirement for 5 voters
```mermaid
flowchart LR
  L["Leader (vote)"] -->|"proposal"| F1["Follower (vote)"]
  L -->|"proposal"| F2["Follower (vote)"]
  L -->|"proposal"| F3["Follower (vote)"]
  L -->|"proposal"| F4["Follower (vote)"]
  F1 -->|"ack"| L
  F2 -->|"ack"| L
  F3 -->|"ack"| L
  F4 -->|"ack"| L
  Q["Quorum reached when leader + 2 acks = 3 votes"] --- L
```

Scaling/perf implication (why WAN hurts writes):
- 💭 Assume intra-region RTT ≈ 2 ms, cross-region RTT ≈ 60 ms.
- In a 5-voter / 3-region setup, the leader often needs acks from servers in other regions.
- The write latency is roughly bounded by “leader processing + persistence + **the slowest ack among the quorum members**.”
- So if the quorum includes two cross-region followers, your write’s p50 could jump from single-digit ms to tens of ms (or worse at p99 under congestion).

📄 From the source: This is why the post emphasizes avoiding write-heavy workloads and expecting amplification in multi-region due to added cross-region latencies.

### 5.3 “No region should have a majority”: failure-domain-aware placement
In simple terms: You place voters so that losing any one region still leaves enough voters elsewhere to form quorum.

📄 From the source: With 5 voters split 3 in R1 and 2 in R2, losing R1 (or the link to it) leaves R2 with 2 voters → no read/write availability. With 5 voters split 2,2,1 across 3 regions, the ensemble remains available despite any single region failure or a link failure between any two regions.

Worked placement math:
| Ensemble size (voters) | Quorum | Bad 2-region split | Good 3-region split (example) |
|---|---:|---|---|
| 3 | 2 | 2+1 (majority region traps quorum) | 1+1+1 |
| 5 | 3 | 3+2 (minority region loses quorum if majority fails) | 2+2+1 |
| 7 | 4 | 4+3 (same issue) | 3+2+2 or 3+3+1 |

🧠 Engineering knowledge: The “no majority per region” rule is about making “region down” not equivalent to “quorum down.” It does not eliminate every partition scenario, but it prevents the most common catastrophic one: losing the majority region or its WAN link.

### 5.4 Local instance discovery: keeping read latency low without breaking correctness
In simple terms: Clients should connect to ZooKeeper servers in the same region whenever possible, because reads are served by the connected server’s in-memory state.

📄 From the source: Clients can connect to any instance; writes get forwarded to the leader; reads are served from memory. Cross-region client connections add WAN latency to every request/response, so Flipkart recommends region-local discovery (e.g., region-specific domains).

Practical discovery sketch:
```mermaid
flowchart TD
  A["Client in R1"] -->|"DNS: zk-r1.company"| B["R1 ZooKeeper endpoints"]
  A -->|"tries local first"| B
  B -->|"if leader elsewhere, forward write"| C["Leader (may be in R2/R3)"]
  A -.->|"💭 optional failover policy"| D["Remote endpoints (R2/R3)"]
```

📄 From the source: Caveat: if local instances are unreachable due to partition/disaster, clients in that region are unavailable unless they can discover remote instances. That is an explicit tradeoff between “always local” latency optimization and “cross-region fallback” availability.

### 5.5 Observers: scaling reads without increasing quorum size
In simple terms: Observers are extra ZooKeeper servers that can serve reads and watches but don’t count for quorum, so you can scale reads without slowing writes.

📄 From the source: Observers are non-voting members that provide eventually consistent reads like voting members, but do not participate in quorum.

Why this matters in multi-region:
- If you avoid cross-region client connections, you may have only 2 local voters in a region (in a 2,2,1 placement).
- Read-heavy workloads can saturate those two nodes (especially watch fanout).
- Adding **more voters** would raise quorum size, making writes slower and less available.
- Adding **observers** increases read capacity while keeping quorum the same.

Worked example (capacity intuition):
- 💭 Suppose each server can handle 20k “get+watch” ops/s.
- With 2 local voters, R1 can handle ~40k ops/s.
- If peak reads are 120k ops/s in R1, add 4 observers and you get ~120k ops/s without changing quorum.

### 5.6 Read-only mode: improving read availability during partitions
In simple terms: Read-only mode lets a server keep answering reads when it cannot form quorum, using its last-known state.

📄 From the source: Normally partitioned instances disconnect clients and serve neither reads nor writes. With read mode enabled, stale reads are served; when connectivity returns, missed updates are delivered through watches. Curator can notify clients when the server goes read-only.

Key subtlety (what “stale but not out of order” means):
- 🧠 Engineering knowledge: Read-only servers should only expose a **prefix** of the committed history they have locally. They must not invent future states. So clients might see older values, but the sequence they observe should remain consistent with some past prefix, avoiding time-travel or reordering.

Operational pattern:
- Application listens for “read-only” mode events (e.g., via Curator).
- In read-only mode, app may choose to:
  - continue serving reads with degraded freshness, or
  - switch to “safe defaults” until the server rejoins quorum, or
  - display a partial outage banner (depending on product expectations).

Visual: server state transitions during a partition
```mermaid
flowchart TD
  A["Connected to quorum"] -->|"partition, loses quorum"| B["Partitioned"]
  B -->|"default behavior"| C["Disconnect clients, serve nothing"]
  B -->|"read-only enabled"| D["Serve stale reads (read-only mode)"]
  D -->|"connectivity restored"| A
  C -->|"connectivity restored"| A
```

Worked timeline example (stale-but-in-order):
| Time | Quorum side commits? | Isolated region can read? | Value returned in isolated region |
|---:|---|---|---|
| t0 | yes | yes | `enabled=false` (ver=12) |
| t1 (partition) | yes | yes (read-only) | still `enabled=false` (ver=12) |
| t2 | yes, commits `enabled=true` (ver=13) | yes (read-only) | still `enabled=false` (ver=12) |
| t3 (heal) | yes | yes | catches up to `enabled=true` (ver=13), watches resume |

### 5.7 `tickTime`: balancing false failure detection vs slow recovery
In simple terms: `tickTime` controls how quickly ZooKeeper declares peers dead and how session timeouts work. In multi-region, WAN latency can cause missed heartbeats if tuned too aggressively.

📄 From the source: Tick time is the unit for time measurement for session handling and heartbeats. Default is 2 seconds; for multi-region you may need to tweak based on inter-region latency.

🧠 Engineering knowledge: Tuning tradeoff:
- Smaller `tickTime` → faster failure detection, but higher risk of false positives under WAN jitter.
- Larger `tickTime` → fewer false positives, but slower detection and longer client failover.

💭 Rule-of-thumb exercise:
- If WAN p99 RTT is ~250 ms and you expect occasional 1–2 second hiccups, a 2s tick might be tight depending on how many missed ticks trigger suspicion. Raising tick time (or the tick-based thresholds) can reduce flapping.

Worked example (numbers are illustrative):
- 💭 Suppose `tickTime=2000ms`.
- 💭 Suppose a server is considered unhealthy after missing heartbeats for ~3 ticks (≈6s).
- If your WAN sometimes experiences 5–7s pauses (congestion, reroute), you can get false positives: followers get dropped, elections trigger, and the cluster thrashes.

Quick tuning table (conceptual):
| Change | Effect on false positives | Effect on recovery time |
|---|---|---|
| Decrease `tickTime` | worse under jitter | faster |
| Increase `tickTime` | better under jitter | slower |
| Increase “missed ticks” threshold | better | slower |

🧠 Engineering knowledge: The right setting is empirical. Measure WAN p95/p99 latency and packet loss, then tune so “normal bad days” don’t trigger elections, while still meeting your desired failover SLO.

### 5.8 Protecting ZooKeeper: write discipline, rate limiting, and network QoS
In simple terms: ZooKeeper is optimized for read-heavy metadata. To keep it healthy, restrict writes, gate access, and ensure its replication traffic isn’t starved.

📄 From the source: Flipkart recommends avoiding write-heavy workloads; reads should exceed writes by at least 10x, and they aim for 100–1000x. ZooKeeper has no built-in rate limiting; an API layer can gate access. If you have traffic prioritization constructs, ensure ZooKeeper chatter has high priority QoS.

🧠 Engineering knowledge: “Write discipline” examples for a config platform:
- Batch config changes to reduce write QPS.
- Avoid per-request ephemeral writes for things that belong in a separate system (metrics, counters, logs).
- Put a queue + worker in front of ZooKeeper for burst smoothing (but keep ordering semantics).

Visual: API layer gating ZooKeeper (since ZooKeeper has no built-in rate limits)
```mermaid
flowchart LR
  C["Clients"] -->|"read/write config API"| G["Config API layer (auth, quotas, rate limits)"]
  G -->|"validated operations"| Z["ZooKeeper ensemble"]
  G -->|"reject / shed load"| R["429 / backoff guidance"]
```

Worked example: common anti-patterns and safer alternatives
| Anti-pattern (write-heavy) | Why it hurts in multi-region | Safer alternative |
|---|---|---|
| Write on every request (per-request toggles) | WAN quorum makes latency and load explode | Cache locally, refresh via watches, write only on admin change |
| High-churn counters/heartbeats stored as znodes | Leader + quorum path becomes a bottleneck | Use metrics/TSDB, Redis, or a queue + consumer |
| Unbounded client fan-in | One bad deploy can overload the ensemble | Gate via API layer, enforce quotas per app/team |

## 6. Scaling & performance math
Goal: quantify why multi-region changes the bottleneck from CPU to WAN latency and watch fanout.

### 6.1 Write latency amplification (WAN quorum)
💭 Assumptions (illustrative):
- 5 voters across 3 regions (2,2,1), quorum=3.
- Leader in R2.
- Intra-region RTT: 2 ms.
- Cross-region RTT to R1/R3: 60 ms (p50), 150 ms (p99).

Approximate write RTT components:
- Client→local server (R1): ~2 ms.
- Local→leader forwarding (R1→R2): ~60 ms.
- Leader→followers propose + follower→leader ack: needs 2 acks; likely includes at least one cross-region ack.
- Commit notification back to client: piggybacks on leader response, but client is still cross-region away.

Back-of-envelope:
- p50 write ≈ \(60\) (forward) + \(60\) (cross-region quorum ack) + \(60\) (response) ≈ **180 ms**.
- p99 write could be several hundred ms if WAN p99 dominates.

📄 From the source: This is why the blog stresses “avoid write-heavy workloads” and expects multi-region to amplify write-induced degradation.

### 6.2 Read scaling (local reads + observers)
💭 Assumptions:
- 95% reads, 5% writes (already read-heavy).
- Each local voter can serve 20k reads/s (CPU + network), but watch fanout reduces effective throughput at high subscriber counts.

If R1 has only 2 voters, max local read throughput ≈ 40k reads/s.
If peak is 120k reads/s, add 4 observers in R1:
- total read servers in R1 = 2 voters + 4 observers = 6
- max ≈ 120k reads/s (roughly linear if watch fanout is handled well)

### 6.3 What changes at 10x / 100x
- **10x reads:** you almost certainly need observers or sharding by workload (separate ensembles for separate namespaces) to avoid saturating local nodes.
- **10x writes:** WAN quorum makes this painful quickly; you may need to redesign the workload (batching, reduce churn) or move writes to a system built for cross-region writes.
- **100x traffic:** the API layer becomes mandatory for protection (rate limits, quotas), and you need strict SLO-driven capacity planning for watchers (number of watches, event rates, fanout).

## 7. Design decisions & alternatives
The Flipkart post’s recommendations imply these explicit choices:
- Choose **strong consistency** for config writes (quorum + ordering).
- Accept **higher write latency** in exchange for region-level resilience.
- Optimize the common path (reads) via locality + observers.

Comparison table (practical alternatives):
| Approach | Pros | Cons | When to choose |
|---|---|---|---|
| Multi-region ZooKeeper (this post) | Strongly consistent writes, familiar coordination semantics, survives a region/link failure if placed well | WAN-inflated write latency, operational complexity, limited dataset size | You already depend on ZooKeeper semantics (watches, znodes) and need consistent global config |
| Per-region ZooKeeper + async replication | Low write latency within region, simpler failure domains | Global configs become eventually consistent, conflict resolution needed | Config can tolerate eventual consistency or is “mostly reads, rare writes” with mergeable updates |
| Central single-region ZooKeeper | Simple, strong consistency, low write latency locally | Region failure can take down config, cross-region reads pay WAN | Single region acceptable; other regions can tolerate latency and availability risk |
| Strongly consistent multi-region DB (e.g., globally replicated SQL) | High-level API, larger datasets | May not offer ZooKeeper-like watches/ephemerals, higher cost/complexity | You need global config but not ZooKeeper-specific primitives |

🧠 Engineering knowledge: The key design lever is “do you need ZooKeeper’s primitives (watches, ephemeral/session semantics) or just a consistent key-value store?” If the latter, many systems can do it with a better multi-region write story.

## 8. Failure scenarios & operations
| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Whole region down (one region lost) | ZooKeeper server metrics show peer disconnects, leader election, client connection churn | If placement is 2,2,1, remaining regions keep quorum and continue reads+writes | Clients reconnect to local servers in surviving regions; ensemble continues | 📄 From the source: spread across ≥3 regions and avoid any region majority |
| WAN link failure between two regions | Elevated RTT, lost TCP, follower disconnects | One side may lose quorum; clients in that side may see outage unless they can reach the quorum side | Leader election on quorum side; reconnect | Place tie-breaker region; monitor WAN; implement controlled cross-region client failover (carefully) |
| Region isolated (cannot reach quorum) | Curator “read-only mode” event (if enabled), server state shows partitioned | Writes unavailable in isolated region; reads may still be served stale in read-only mode | Heal link, catch up logs, watches resume | 📄 From the source: enable read-only mode when stale reads are acceptable |
| Leader crashes | Leader election triggers, zxid continues | Brief write unavailability during election | Automatic election, clients retry | Run odd number of voters, monitor JVM/GC, keep disks healthy |
| Write storm from buggy client | Rising proposal queue, increased commit latency, disconnects | Cluster can become unavailable; watch/event lag | Throttle, shed load at API layer, block offending client | 📄 From the source: API layer + rate limits, keep workload read-heavy |
| Watch storm (many clients re-register watches frequently) | High notification rate, CPU/network spikes | Increased latency, potential disconnects | Tune client behavior, batch updates, observers | Capacity planning: limit watches per client, use observers for fanout |
| False failure detection due to WAN jitter | Frequent elections, flapping followers | Reduced availability, inconsistent client experience | Increase tick-based thresholds, stabilize WAN | 📄 From the source: tune `tickTime` for multi-region latency |
| WAN saturation by unrelated traffic | Replication delays, missed heartbeats | Elections, reduced write throughput | Network QoS, reroute traffic | 📄 From the source: traffic prioritization constructs (QoS) |

Operational checklist (what to watch):
- Quorum health: connected voters count per region.
- Leader changes frequency.
- Proposal/commit latency (p50/p95/p99).
- Watch event backlog and delivery latency.
- Client session expiration rates.
- Cross-region RTT and packet loss.

## 9. Critical evaluation
Strengths:
- 📄 From the source: Clear, actionable placement rule (“no region majority”) tied directly to quorum math.
- Practical operational advice beyond placement: locality, observers, read-only mode, tickTime, and network QoS.

Weaknesses / hidden assumptions:
- 🧠 Engineering knowledge: Multi-region quorum writes inherently increase write latency; the post assumes your workload is read-heavy enough that this is acceptable (it explicitly recommends read ≫ write).
- Assumes you can meaningfully enforce “local discovery” (service discovery discipline) and optionally build safe cross-region fallback without creating thundering herds.
- Observers improve read throughput but don’t help if your real bottleneck is watch fanout or client behavior (you still need client-side discipline).

Improvements you might add in a production design:
- Explicit SLOs: max tolerated staleness in read-only mode, max leader election time, max write latency under partitions.
- Strict separation of concerns: keep config (rare writes) in ZooKeeper; move high-churn metadata elsewhere.
- A safe “failover policy” library so apps react consistently to read-only mode events.

## 10. Interview angle (Staff / Principal)
How to present this design:
- Start from the requirement: “global config for active-active apps with strong consistency.”
- Explain quorum math and why naive 2-region placement fails.
- Present the 3-region placement strategy and the locality/observer/read-only optimizations.
- Close with tradeoffs: write latency vs availability, and operational guardrails.

Follow-up questions (with model answers):
1. **Q: Why can a 3+2 split across two regions be worse than 2,2,1 across three?**  
   **A:** In 3+2, the 2-node region loses quorum if the 3-node region or its link fails. In 2,2,1, losing any single region still leaves 3 voters, preserving quorum.
2. **Q: What does an observer buy you, and what does it not buy you?**  
   **A:** It increases read/watch capacity without raising quorum size. It does not help write availability (no voting) and does not reduce WAN latency for quorum writes.
3. **Q: Why avoid cross-region client connections if writes already go cross-region?**  
   **A:** Reads are served by the connected server’s in-memory state; cross-region reads would pay WAN latency on every request. Writes are rarer by design, so you optimize the common path.
4. **Q: What’s the risk of enabling read-only mode?**  
   **A:** Clients can observe stale data and may make decisions based on old config. You need explicit application semantics for stale reads and clear signaling when in read-only mode.
5. **Q: How does `tickTime` interact with WAN jitter?**  
   **A:** If tuned too aggressively, transient WAN delays can look like failures, causing elections and instability. Tuning must reflect WAN p99 behavior and desired recovery time.
6. **Q: If writes become frequent, what would you change?**  
   **A:** Reduce churn (batching, caching, debouncing), enforce limits via an API layer, and consider moving frequent writes to a system designed for that load, keeping ZooKeeper for coordination/metadata.

Common mistakes:
- Putting a region majority (violates the core placement rule).
- Adding voters to scale reads (makes quorum larger and writes slower).
- Treating ZooKeeper as a general-purpose database (dataset size + write throughput assumptions break).
- Not planning for read-only mode semantics (apps behave unpredictably under partition).

## 11. Key insights & reusable patterns
- **Quorum placement must match failure domains.** Replication factor alone is not enough; where replicas live determines whether you survive region/link failures.
- **Optimize the common path.** Keep reads local; accept cross-region cost only for writes that must be globally consistent.
- **Scale reads without scaling quorum.** Observers (or read replicas) are a general pattern across consensus systems.
- **Degraded-mode availability needs explicit semantics.** Read-only mode is powerful only if applications handle “stale but consistent” correctly.

## 12. Common misconceptions
- “More nodes always improves availability.” (Not if they’re in the same failure domain, or if adding voters increases quorum size and slows writes.)
- “Observers make the system more write-available.” (They don’t vote; quorum is unchanged.)
- “Read-only mode keeps the whole system available.” (Writes still require quorum; read-only only helps reads in the isolated region.)
- “If clients connect cross-region, correctness improves.” (Correctness is determined by quorum and ordering; cross-region reads just add latency.)

## 13. Revision cheat sheet
- **Quorum:** \((n/2)+1\) voters must be connected.
- **Placement:** no region holds a majority (e.g., 5 voters as 2,2,1; 7 voters as 3,2,2 or 3,3,1).
- **Client locality:** prefer local servers; consider controlled cross-region fallback for disasters.
- **Read scaling:** add observers, not voters.
- **Partition reads:** enable read-only mode if stale reads are acceptable; apps must react explicitly.
- **Tuning:** adjust `tickTime` and heartbeat thresholds for WAN p99.
- **Protection:** keep writes rare (reads ≫ writes), gate ZooKeeper behind an API layer, prioritize replication traffic on the network.

## 14. Self-test questions
1. Why does a 5-node ensemble require 3 acknowledgements for a write?
<details><summary>Answer</summary>
Because quorum is \((n/2)+1\) voting members. For \(n=5\), quorum is 3, meaning the leader plus at least two other voting acks must confirm the proposal before it can commit.
</details>

2. In a 3+2 two-region split, what happens if the 3-node region fails?
<details><summary>Answer</summary>
The remaining region has only 2 voters, which is below quorum (3). It cannot commit writes, and depending on configuration may not safely serve reads either.
</details>

3. Why does “no region should have a majority” improve availability?
<details><summary>Answer</summary>
It prevents a single region failure (or link failure to that region) from removing quorum. Losing any one region still leaves enough voters across other regions to reach \((n/2)+1\).
</details>

4. What is the main tradeoff of multi-region quorum writes?
<details><summary>Answer</summary>
Higher write latency (and often lower write throughput) due to WAN round trips for quorum acknowledgements, in exchange for surviving region/link failures without losing strong consistency.
</details>

5. What problem do observers solve, and what problem do they not solve?
<details><summary>Answer</summary>
They solve read scalability by adding read-serving replicas that do not vote. They do not improve write availability or reduce quorum size because they are excluded from majority calculations.
</details>

6. What does read-only mode allow during a partition, and what can’t it do?
<details><summary>Answer</summary>
It allows serving stale reads from the local server’s last committed state, improving read availability in an isolated region. It cannot accept or commit new writes without quorum.
</details>

7. Why might `tickTime` need adjustment in multi-region ZooKeeper?
<details><summary>Answer</summary>
WAN latency and jitter can delay heartbeats. If timings are too aggressive, healthy servers may be falsely marked dead, triggering elections and instability. Tuning should reflect inter-region p99 behavior.
</details>

## ✅ Source coverage map
| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Intro: ZooKeeper definition and Flipkart use | ZooKeeper stores configs as znodes with small JSON; platform propagates changes | 📰 intro; §5.1; §4 running example |
| Active-active motivation | Apps run active-active across regions for resilience | 📰; §2 |
| Need for global configs | Configs must be readable/writable across regions | 📰; §2 |
| Goals list (3 items) | Strong writes, survive region/link failures, read-available isolation | 📰 goals; §2; §4.2–4.3; §8 |
| KV store in memory | Dataset must fit in memory; reads fast | 📰; Keywords (ZooKeeper, znode) |
| Majority acks | Writes require majority ack (example 3-node needs 2) | 📰; §1.2; §5.2 |
| Sequential read consistency mention | Followers can serve stale; sequential consistency referenced | 📰; Keywords (sequential consistency) |
| ZAB simplification note | Blog skips commit step for brevity | 📰; §5.2 |
| Writes ordered + znode version | Version increments; concurrent writes rejected | 📰; §5.1 |
| Watches | Watches allow change propagation without polling | 📰; §1.4; §4.1; Keywords (watch) |
| Define multi-region ZooKeeper | Voting members spread across >1 region | 📰; Keywords (multi-region ensemble) |
| Best practice: ≥3 regions | 2-region 3+2 fails under majority loss; 3-region 2,2,1 survives single region/link failure | 📰; §3; §4.2; §5.3 |
| Rule: no region majority | Rule of thumb; 7-node placements 3,3,1 or 3,2,2 | 📰; §5.3; cheat sheet |
| Avoid cross-region clients | Cross-region client connections add latency; local domains help | 📰; §5.4; §3 diagram |
| Caveat on locality | If local nodes unreachable, clients may be unavailable unless they discover others | 📰; §5.4 |
| Observers for read scaling | Non-voting members serve reads; do not join quorum | 📰; §1.1; §5.5; §6.2 |
| Enable read mode | Partitioned node normally disconnects; read mode serves stale reads; Curator event | 📰; §1.5; §4.3; §5.6; Keywords (Curator) |
| Tick time | Tick time governs sessions/heartbeats; default 2s; tune for WAN latency | 📰; §5.7; Keywords (tickTime) |
| Avoid write-heavy workloads | Writes leader+majority; reads should exceed writes by ≥10x, Flipkart aims 100–1000x | 📰; §5.8; §6.1; TL;DR |
| No built-in rate limits | Recommend API layer to gate/limit clients | 📰; §5.8; §8 table |
| Traffic prioritization constructs | QoS for ZooKeeper chatter to prevent WAN saturation | 📰; §5.8; §8 table |
| Summary bullets | 3-region quorum placement + read-mode + observers + local discovery | 📰 summary; TL;DR; cheat sheet |

## References
- Flipkart Tech Blog: [Running a multi-region Zookeeper](https://blog.flipkart.tech/running-a-multi-region-zookeeper-58e52cec44ff)
