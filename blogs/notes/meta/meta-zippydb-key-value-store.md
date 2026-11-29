# ZippyDB (Meta) — Explained
> **Source:** [ZippyDB: Facebook's key value store](https://engineering.fb.com/2021/08/06/core-infra/zippydb/) · Meta Engineering · 2021-08-06
> **Concept:** 05-databases-storage-and-caching
> **Related sources used:** [RocksDB Compaction Filter](https://github.com/meta/rocksdb/wiki/Compaction-Filter), [Paxos Made Moderately Complex (paper)](https://www.cs.cornell.edu/home/rvr/Paxos/paxos.pdf)
> **Access notes:** Source fetched fully. Related sources were accessed as text (PDF/wiki) via web tooling.
> **Reading time:** ~55 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: Meta built **ZippyDB**, a general-purpose **key-value store** that is **strongly consistent** and **geographically distributed**. It has been in production since **2013**, serves workloads ranging from distributed filesystem metadata to event counting and product data, and is described as Meta’s largest strongly consistent geo-distributed key-value store.

📄 From the source: Before ZippyDB, many teams used **RocksDB** directly for local storage and repeatedly re-built the same distributed “outer layers” (replication, consistency, fault tolerance, recovery, and capacity management). ZippyDB’s early guiding decision was to **reuse existing infrastructure**: combine a replication library called **Data Shuttle** with **RocksDB** for local persistence, plus **ShardManager** (shard placement/movement and leader assignment) and a **ZooKeeper-backed configuration/service-discovery system**.

📄 From the source: ZippyDB is deployed in a small number of large **tiers** spread across multiple worldwide **regions**. The default multitenant **wildcard tier** is preferred for utilization and ops simplicity; dedicated tiers exist for stricter isolation (e.g., filesystem metadata).

📄 From the source: Each use case is split into **shards**, replicated across regions. Replication is configurable: in **Paxos (sync) mode**, a subset of replicas forms a **Paxos quorum group** (the **global scope**) and commits writes synchronously via **Multi-Paxos**; additional replicas can be **followers/learners** updated **asynchronously** to enable more in-region replicas for low-latency reads while keeping the quorum small for write latency. Applications can also provide **stickiness constraints** (replica placement hints) and optionally use a **cache layer** and **pub-sub mutation subscriptions**.

📄 From the source: The API is intentionally minimal and RocksDB-like: `get/put/delete` (and batch variants), prefix iteration, range delete, plus read-modify-write tools (`test-and-set`, **transactions**, **conditional writes**) and **TTL** (expiry provided at write). TTL cleanup is done by filtering dead keys on reads and then physically reclaiming space during **periodic compaction**; 🧠 Engineering knowledge: in an LSM engine, compaction is the natural “rewrite point” to drop expired entries.

📄 From the source: On the server side, ZippyDB introduces a two-level partitioning: clients see **μshards (micro-shards)** that map onto larger server-side **physical shards** (p-shards). A typical physical shard is **50–100 GB** and hosts **several tens of thousands** of μshards, enabling transparent resharding by remapping μshards. Mapping can be mostly static (**compact mapping**) or managed dynamically by **Akkio**, which places μshards in the regions where they are accessed to reduce full-region duplication.

📄 From the source: In Paxos mode, Data Shuttle uses **epochs** with a single **leader** (assigned by ShardManager) holding a **lease** maintained by heartbeats. Within an epoch, the leader assigns each write a monotonic **sequence number** (total order), appends operations to a replicated durable **log** via Multi-Paxos, and replicas drain/apply the log in order to RocksDB. ZippyDB initially used ShardManager for out-of-band leader assignment to simplify the replication layer; the blog notes a future move toward **in-band** failure detection and faster leader re-election within Data Shuttle.

📄 From the source: Applications choose durability/consistency per request. Default writes are acknowledged after persisting to a **majority** of Paxos logs and writing to RocksDB on the primary; **fast-ack** acknowledges once the write is enqueued on the primary (lower latency, weaker guarantees). Reads can be **eventual** (closer to bounded staleness via ordering + lag thresholds), **read-your-writes** (client caches the latest sequence number and issues at-or-later reads within the same process), or **strong/linearizable** (route to the primary under its lease, with rare quorum checks on lease uncertainty). ZippyDB also supports shard-local **serializable** transactions via **OCC** (read snapshots from secondaries, validate/commit on the primary within an epoch; reject spanning epochs; enforce a minimum tracked version as write history is purged) and “server-side transactions” as **conditional writes** with preconditions.

📄 From the source: The blog closes by noting major ongoing work: **storage-compute disaggregation**, changes to **membership management**, improvements to **failure detection and recovery**, and eventually **distributed transactions**.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| ZippyDB | Meta’s strongly consistent, geo-distributed key-value store built on RocksDB plus replication + shard management. |
| Key-value store | A storage system with simple `get(key) -> value` / `put(key, value)` style APIs; often used for metadata, counters, and small objects. |
| Strong consistency / linearizability | Every operation appears to happen atomically at a single point in time; reads see the latest completed write. |
| Geo-distributed | Replicas live in multiple geographic regions, so network latency and regional failures matter. |
| RocksDB | An embedded LSM-tree storage engine used as the local persistence layer on each replica. |
| LSM-tree | A write-optimized storage design: writes go to memory + log, later compacted into sorted files; reads merge across structures. |
| Tier | A ZippyDB deployment unit spanning multiple regions and hosting multiple use cases. |
| Region | A geographic area (datacenter region) where ZippyDB runs replicas for latency and fault tolerance. |
| Wildcard tier | The default multitenant tier where most use cases live for better utilization and lower ops overhead. |
| Use case | A logical dataset/app that uses ZippyDB (e.g., filesystem metadata, product data, counters). |
| Shard | A unit of data management in ZippyDB; a use case is split into shards. |
| Physical shard (p-shard) | The server-side shard unit (50–100 GB typical) that is not directly exposed to applications. |
| μshard (micro-shard) | A smaller keyspace partition exposed to apps; many μshards map to one physical shard. |
| Resharding | Changing how keyspace is partitioned/mapped to servers to handle hot spots or growth. |
| Data Shuttle | ZippyDB’s replication library responsible for replicating shard updates across replicas/regions. |
| Replica | A copy of a shard’s data on a server in some region. |
| Paxos | A consensus protocol family that agrees on an ordered log despite failures. |
| Multi-Paxos | A Paxos optimization: keep a stable leader so each new log entry is cheaper (skip repeated leader election/prepare). |
| Quorum | A subset (typically majority) of replicas whose agreement is required to commit log entries. |
| Global scope | ZippyDB term for the set of replicas that participate in the Paxos quorum group for a shard. |
| Follower (learner) | A replica that receives updates asynchronously, used to scale reads or place copies in-region. |
| Async replication | Updates are shipped without waiting; improves latency but can increase staleness or data loss on failure. |
| Leader / primary | The replica assigned to order writes (sequence numbers) and serve strong reads; holds a lease. |
| Lease | A time-bounded leadership guarantee used to ensure there is at most one primary serving requests. |
| Epoch | A time interval during which a particular leader is assigned for a shard; leadership changes bump the epoch. |
| Heartbeat | Periodic signal used to keep a lease active and detect lag/health. |
| Sequence number | Monotonically increasing number assigned by the leader to totally order writes within a shard/epoch. |
| Replicated log | Durable ordered log agreed by a quorum; replicas apply log entries to their local RocksDB. |
| ShardManager | Service that monitors load/failures, assigns leaders, and moves shards across servers. |
| ZooKeeper | Coordination/configuration service used by ZippyDB for distributed config and service discovery. |
| Stickiness constraints | Application hints about which regions should host replicas, to tune read/write latency. |
| Cache layer | Optional ZippyDB caching integration to reduce read latency/load (opt-in per use case). |
| Pub-sub mutations | Optional ability to subscribe to data changes (mutation stream) on shards (opt-in). |
| TTL (time-to-live) | Expiry time for a key/value; after TTL elapses, the key should be treated as deleted. |
| Compaction | Background RocksDB process that rewrites/merges SST files; can be used to delete expired keys. |
| Bounded staleness | A consistency model where reads may be stale but only up to a configured bound. |
| Read-your-writes | A guarantee that a client will see its own writes on subsequent reads (within that client). |
| Fast-ack mode | A write mode where the primary acknowledges before replication is durable, trading safety for latency. |
| Serializable transactions | The strongest common isolation level: transactions behave as if run one-at-a-time in some order. |
| Optimistic concurrency control (OCC) | Concurrency method: read first without locks, then validate at commit time for conflicts. |
| Read set / write set | The keys a transaction read (and versions) and intends to write; used for validation. |
| Snapshot version | A logical version (e.g., sequence number) describing which snapshot was read. |
| Minimum tracked version | Oldest version for which the primary still has enough write history to validate OCC. |
| Conditional write | API that applies writes only if preconditions about existing keys/values hold, atomically. |
| Storage-compute disaggregation | Separating compute nodes from storage nodes so they can scale independently (mentioned as future work). |
| Membership management | Managing which replicas are part of a shard’s replication group and their roles (mentioned as future work). |
| In-band failure detection | Detecting failures and triggering leader election within the replication layer itself (future direction). |

## TL;DR (5 bullets max)

- **ZippyDB = RocksDB + managed geo-replication**: Meta standardized on a single service so every team didn’t have to reinvent replication, failover, and shard operations.
- **Per-request tunable guarantees**: writes can be “durable majority + primary apply” or “fast-ack enqueue”, and reads can be bounded-stale, read-your-writes, or strong (primary + lease).
- **Two-level sharding**: apps partition into many **μshards**, which ZippyDB remaps onto larger **physical shards** (50–100 GB) for transparent resharding.
- **Multi-Paxos with epochs + leases**: the leader totally orders writes with sequence numbers, commits to a replicated log, then applies in-order across replicas.
- **Serializable OCC transactions**: clients read from secondaries, validate+commit on the primary; epoch changes cause transaction rejection to keep correctness simple.

## 1. Prerequisites — concepts you need first

### LSM-trees and RocksDB compaction
**What it is:** An LSM-tree stores recent writes in memory (memtable) and in a write-ahead log, then periodically flushes to sorted files (SSTs) and merges them with **compaction**.  
**Why it matters here:** ZippyDB uses RocksDB for local persistence, and uses compaction to implement TTL cleanup efficiently.  
**How it works (tiny example):** Suppose you `put(k1=v1)` then later `put(k1=v2)`. In an LSM, both versions can exist in different SSTs. A compaction merges sorted runs and keeps only the newest visible version, discarding the old one (or keeping tombstones). TTL filters can drop entries during this merge.

### Replication modes: sync vs async
**What it is:** Sync replication waits for acknowledgements from other replicas before committing; async ships updates later.  
**Why it matters here:** ZippyDB mixes both: a small Paxos quorum for durable commits, plus optional async followers for local reads.  
**How it works (tiny example):** With 3 quorum replicas, a write commits after 2/3 accept it; with async followers, they may lag and serve stale reads unless constrained.

### Multi-Paxos as “replicated log”
**What it is:** Multi-Paxos is typically used to agree on a sequence of log entries. A stable leader proposes values; followers accept; a quorum decides.  
**Why it matters here:** ZippyDB’s “primary assigns sequence numbers and writes to a Paxos log” is exactly the replicated-log pattern.  
**How it works (tiny example):** Leader proposes `log[17]=Put(k, v)`, majority accept, then everyone applies `log[17]` in order.

### Leases, epochs, and single-leader safety
**What it is:** A lease is a time-bounded promise that others won’t accept another leader; an epoch is a labeled leadership interval.  
**Why it matters here:** ZippyDB’s strong reads rely on “only the lease-holding primary serves strong reads”.  
**How it works (tiny example):** If leader L has a lease until time T, any other leader L2 cannot become leader before T (under timing assumptions), so L’s reads reflect a single authoritative order.

### Consistency levels you actually feel in an app
**What it is:** “Eventual”, “read-your-writes”, and “strong” differ in what a client can observe when reading right after writing.  
**Why it matters here:** ZippyDB exposes these as knobs, so teams can trade correctness vs latency request-by-request.  
**How it works (tiny example):** After `put(counter=5)`, an eventual read from a lagging follower might still return 4; a read-your-writes client includes a “must be at least seq=123” constraint; a strong read goes to the primary.

### Optimistic concurrency control (OCC) and serializability
**What it is:** OCC runs transactions by reading first, then validating at commit that nothing you read changed. Serializable isolation ensures “as-if sequential execution”.  
**Why it matters here:** ZippyDB’s transaction design is OCC + serializable, validated on the primary within an epoch.  
**How it works (tiny example):** Txn reads `balance=10`, plans to write `balance=7`. If someone else wrote `balance=0` after your snapshot, validation fails and your txn is rejected.

## 2. The problem

📄 From the source: Before ZippyDB, teams used RocksDB directly. That gave them local durability, but each team still had to build:

- Replication and failure recovery across machines and regions
- Consistency guarantees (what reads can see after writes)
- Capacity management and load balancing
- Operational tooling (failover, rebalancing, service discovery)

📄 From the source: This created duplicated work and inconsistent solutions. Meta wanted a single, reusable service that:

- Is **general-purpose** (fits many key/value workloads)
- Is **highly durable** and **consistent**
- Works across **geographic regions**
- Lets applications tune the **durability/consistency/availability/latency** trade-offs per workload and even per request

🧠 Engineering knowledge: At large scale, “teams use RocksDB directly” often leads to: inconsistent replication correctness, uneven ops maturity, and resource fragmentation (many small clusters instead of one well-utilized pool).

## 3. The solution at a glance

```mermaid
flowchart LR
  subgraph Tier["ZippyDB tier (multi-region)"]
    subgraph R1["Region A"]
      C1["Client app(s)"]
      S1["Shard replica server\n(primary for some shards)"]
      D1["RocksDB (local)"]
      S1 --> D1
    end

    subgraph R2["Region B"]
      S2["Shard replica server\n(quorum)"]
      D2["RocksDB (local)"]
      S2 --> D2
    end

    subgraph R3["Region C"]
      S3["Shard replica server\n(follower/learner)"]
      D3["RocksDB (local)"]
      S3 --> D3
    end

    SM["ShardManager\n(placement, leader assignment,\nfailures, shard movement)"]
    ZK["ZooKeeper-backed config\n(service discovery, config)"]
    DS["Data Shuttle\n(replication library)\nPaxos or async"]

    C1 -->|"get/put/delete/txn"| S1
    S1 -->|"Paxos log replication\n(global scope quorum)"| DS
    DS --> S2
    DS --> S3
    SM --> S1
    SM --> S2
    SM --> S3
    ZK --> S1
    ZK --> S2
    ZK --> S3
  end
```

In one sentence: 📄 From the source: ZippyDB standardizes a **RocksDB-backed shard replica** and adds **managed sharding + multi-region replication** (Paxos quorum + optional async followers) with **tunable consistency/durability** so many internal teams can share a single service.

## 4. How it works — step by step

We’ll trace one running example end-to-end.

### Running example: “reaction counters with TTL”

💭 Assumption / hypothetical: A product team needs to store per-story reaction state and counters:

- Key: `storyReaction/<storyId>/<userId>` → Value: `{reactionType, updatedAt}`
- Key: `storyReactionCount/<storyId>/<reactionType>` → Value: integer
- Requirement: low latency reads in the user’s region; correctness on updates so counts don’t go negative; reaction state is ephemeral (TTL 30 days).

📄 From the source: This maps well to ZippyDB’s strengths: small key/value objects, optional TTL, and atomic read-modify-write via conditional writes or transactions.

### Step-by-step flow (write + replicate + read)

1. 📄 From the source: The use case is created on a tier (often the multitenant wildcard tier).
2. 🧠 Engineering knowledge: The client library hashes/partitions keys into **μshards**; μshards map to physical shards (p-shards) via compact mapping or Akkio mapping.
3. 📄 From the source: The client sends a `put` / conditional write / transaction commit to the shard’s **primary**.
4. 📄 From the source: In Paxos mode, the primary assigns a **sequence number** and appends the operation to the replicated **Paxos log** (Multi-Paxos) across the quorum replicas (global scope).
5. 📄 From the source: Once the write reaches consensus (default mode), the primary applies it to local RocksDB and then acknowledges.
6. 📄 From the source: Replicas drain and apply log entries in order to their RocksDB instances.
7. 📄 From the source: Reads can be served from:
   - The primary (strong reads, read-your-writes can also target primary), or
   - A follower/quorum replica (bounded-stale/eventual reads) if it is not too far behind.
8. 📄 From the source: TTL is enforced by returning “not found” for expired keys and later cleaning them up during compaction.

### Sequence diagram: default write + eventual read

```mermaid
sequenceDiagram
  participant CL as Client
  participant PR as Primary (epoch leader)
  participant Q1 as Quorum replica 1
  participant Q2 as Quorum replica 2
  participant FO as Follower (async)
  participant DBP as RocksDB (primary)
  participant DBQ as RocksDB (quorum)
  participant DBF as RocksDB (follower)

  CL->>PR: Put(key, value, opts=default)
  PR->>PR: Assign sequence number
  PR->>Q1: Paxos accept log entry
  PR->>Q2: Paxos accept log entry
  Q1-->>PR: Ack
  Q2-->>PR: Ack
  PR->>DBP: Apply entry in-order
  PR-->>CL: Ack success (durable)
  PR->>FO: Async replicate entry
  Q1->>DBQ: Apply entry in-order
  FO->>DBF: Apply entry when received
  CL->>FO: Get(key, consistency=eventual)
  FO-->>CL: Value (if follower not too far behind)
```

### Where fast-ack fits

📄 From the source: With **fast-ack**, step 4 still enqueues replication, but step 5 (“durable on majority + primary apply”) does not happen before the client is acknowledged. The point is to shave cross-region latency when the use case can tolerate weaker guarantees.

## 5. Deep dive — internals

### Tiers, regions, and multitenancy
In simple terms: 📄 From the source: a **tier** is “a big deployment spanning multiple regions” that hosts multiple use cases, usually multitenant.  

What this buys you:

- 📄 From the source: **Resilience** to a region failure (replicas are in multiple regions).
- 📄 From the source: **Resource pooling**: fewer large tiers instead of many tiny per-team clusters.
- 📄 From the source: **Isolation knobs**: wildcard multitenant tier by default, but dedicated tiers exist when isolation requirements are stricter.

Visual mental model:

```text
Tier (one service deployment)
  ├─ Region A: shard replicas for many use cases
  ├─ Region B: shard replicas for many use cases
  └─ Region C: shard replicas for many use cases

Each "use case" is a logical dataset.
Each use case is split into shards.
Each shard is replicated across regions.
```

💭 Assumption / hypothetical: Multi-tenant tiers tend to require strict quotas and noisy-neighbor protection. The post doesn’t describe these details, so treat this as a typical operational necessity rather than a specific ZippyDB claim.

### Shards, replicas, and replica roles (global scope vs followers)
In simple terms: 📄 From the source: each shard is replicated; some replicas are in the **Paxos quorum** (global scope), and some are **followers** that lag.  

The key design idea:

- 📄 From the source: **Small quorum** → lower write latency (fewer synchronous acks).
- 📄 From the source: **Many followers** in-region → cheap low-latency reads, but weaker consistency.

Concrete sketch:

```text
Shard X replication group

  Global scope (Paxos quorum, synchronous):
    - Region A: replica A (leader/primary for epoch)
    - Region B: replica B
    - Region C: replica C

  Followers (asynchronous learners):
    - Region A: replica A2
    - Region A: replica A3
    - Region D: replica D1

Writes: must be accepted by a majority of {A, B, C} in default mode.
Reads: can come from A (strong), or from A2/A3/D1 (bounded stale) if not too far behind.
```

### Stickiness constraints (placement hints)
In simple terms: 📄 From the source: apps can hint which regions should host replicas, to tune latency.  

Why this matters:

- 🧠 Engineering knowledge: If most traffic originates from Region A, putting a follower in Region A reduces read latency dramatically.
- 🧠 Engineering knowledge: But putting *every* shard in *every* region is expensive (storage duplication). Placement is a cost/latency trade-off.

Tiny worked example (latency intuition):

| Read path | Where replica is | 💭 Assumption / hypothetical: RTT from Region A |
|---|---|---|
| Local follower read | Region A | 2 ms |
| Remote quorum read | Region B | 60 ms |
| Remote quorum read | Region C | 120 ms |

If your UI does many reads, getting “a local copy” (even if slightly stale) can dominate perceived performance.

### Two-level sharding: μshards and physical shards
In simple terms: 📄 From the source: apps partition into lots of μshards, and ZippyDB remaps μshards onto larger physical shards for transparent resharding.  

📄 From the source: Typical physical shard size is **50–100 GB**, containing **several tens of thousands** of μshards.

Worked example:

💭 Assumption / hypothetical: Suppose a use case has 200 million keys. We partition by `storyId` into 100,000 μshards.

- Each μshard holds ~2,000 keys on average.
- A physical shard could host 20,000 μshards, so the use case spreads over ~5 physical shards (and their replicas).

This gives ZippyDB room to:

- Split one “hot” physical shard (too big or too much QPS) into two.
- Move subsets of μshards around without changing client key schemes.

### Compact mapping vs Akkio mapping
In simple terms: 📄 From the source: compact mapping changes rarely; Akkio mapping continuously manages μshard placement to match access locality.  

Comparison:

| Mapping | Best when | What changes frequently | What you gain |
|---|---|---|---|
| Compact mapping | Access patterns are stable | Only splits when shards are too big/hot | Operational simplicity |
| Akkio mapping | Access locality varies by region | μshard placement by region | Lower latency without full replication |

📄 From the source: Akkio helps avoid placing data in every region by placing μshards where they’re accessed, which reduces duplication.

### Data Shuttle replication: epochs, leader lease, and ordering
In simple terms: 📄 From the source: the leader orders writes with sequence numbers, commits them to a Paxos log (Multi-Paxos), then replicas apply the log entries in order.  

Let’s translate the blog’s “epoch + lease” model into a replicated-log mental model:

1. 📄 From the source: **ShardManager selects a leader** for an epoch.
2. 📄 From the source: The leader holds a **lease** and sends periodic **heartbeats** to keep it active.
3. 📄 From the source: Every write is given a monotonic **sequence number** by the leader.
4. 📄 From the source: The leader replicates the write (as a log entry) using **Multi-Paxos** among the quorum replicas.
5. 📄 From the source: After consensus, replicas **drain** the log in order and apply to RocksDB.

Why the “sequence number” is central:

- 📄 From the source: It is the total-order index for writes inside a shard.
- 📄 From the source: It is reused for bounded staleness reads (“don’t serve if lagging too far behind”) and for read-your-writes (“at-or-later”).

🧠 Engineering knowledge: Many systems would call this a “log index” or “commit index”. ZippyDB exposes/uses it directly as a version.

### External leader assignment vs in-band failure detection
In simple terms: 📄 From the source: they used ShardManager externally for leader assignment to keep the initial system simpler, but want to move to in-band detection later.  

Trade-off intuition:

- External leader assignment can be simpler to implement and reason about early.
- In-band consensus-layer detection can reduce failover latency because you don’t wait for a separate system’s reaction loop.

Concrete comparison:

| Approach | Who notices a dead leader? | Who selects new leader? | Typical upside | Typical downside |
|---|---|---|---|---|
| External (ShardManager-driven) | ShardManager (out-of-band monitor) | ShardManager bumps epoch, assigns leader | Simpler replication code at first | Extra dependency and potential delay |
| In-band (replication-driven) | Replicas themselves (heartbeats/timeouts) | Replication protocol elects leader | Faster failover, fewer external hops | More complex replication layer |

💭 Assumption / hypothetical: External leader assignment can also create coupling: if ShardManager is slow/unavailable, write availability could be impacted. The blog doesn’t quantify this, so treat it as a general risk pattern.

### ZippyDB API surface: minimal but sufficient
In simple terms: 📄 From the source: ZippyDB sticks to a RocksDB-like API and adds only what’s needed for most workloads.  

The set, per the blog:

- 📄 From the source: `get`, `put`, `delete` (+ batch)
- 📄 From the source: iterate by key prefix
- 📄 From the source: delete range of keys
- 📄 From the source: test-and-set
- 📄 From the source: transactions
- 📄 From the source: conditional writes
- 📄 From the source: TTL per object

Concrete example calls (shard-local, simplified pseudocode):

```text
# Write an ephemeral object (TTL)
put(
  key = "storyReaction/123/u456",
  value = "{reactionType: 'like', updatedAt: 1732850000}",
  ttl_seconds = 30*24*60*60,
  write_mode = "default"   # or "fast-ack"
)

# Read with bounded staleness (eventual-ish)
get(
  key = "storyReaction/123/u456",
  read_consistency = "eventual",
  max_lag_seq = 50
)

# Atomic conditional write
conditional_write(
  preconditions = ["key_not_present(storyReaction/123/u456)"],
  writes = ["put(storyReaction/123/u456, ...)", "put(storyReactionCount/123/like, 11)"]
)
```

🧠 Engineering knowledge: This is intentionally “not SQL”. The bet is that many internal datasets are easier to model as “small values addressed by keys” than as relational joins.

### TTL internals: read filtering + compaction cleanup
In simple terms: 📄 From the source: the service treats expired keys as deleted, and uses periodic compaction to physically remove them.  

How this typically works in an LSM (conceptual):

1. A key is written with an expiry timestamp.
2. Reads check “is expiry < now?”:
   - If yes, return “not found”.
   - If no, return the value.
3. Background compaction drops expired keys so they stop consuming space.

🧠 Engineering knowledge (supported by related source): RocksDB supports TTL-like garbage collection through **compaction filters**, which can delete key/value pairs during compaction based on custom logic (e.g., “drop if expired”). See the RocksDB compaction filter documentation.

What TTL does *not* guarantee:

- 🧠 Engineering knowledge: Physical deletion is not instantaneous; it depends on when compaction touches that key range. Logically, the key can be treated as expired earlier (read filtering), but bytes on disk may linger.

### Consistency modes: eventual (bounded staleness), read-your-writes, strong
In simple terms: 📄 From the source: ZippyDB gives you multiple “read modes” that differ in how fresh the returned value must be.  

#### Eventual (bounded staleness style)
📄 From the source: ZippyDB’s eventual reads are stronger than “typical eventual” because:

- Writes are totally ordered within a shard.
- Reads aren’t served from replicas that are too far behind a threshold (lag tracked via heartbeats).

Interpretation:

- If a follower’s “last applied sequence number” is older than primary’s by more than the threshold, it is disqualified from serving eventual reads.

Worked example:

💭 Assumption / hypothetical: Primary at seq=1,000,000. Follower at seq=999,980. Threshold=50.  
Follower lag=20, so it can serve an eventual read. If follower were at seq=999,900, lag=100 and it cannot serve.

#### Read-your-writes
📄 From the source: Clients cache the latest sequence number returned by the server for writes, and issue at-or-later queries on reads. The cache is within the client process.

Worked example:

1. Client does `put(k=v)` and receives `seq=123`.
2. Client stores `minReadSeq=123`.
3. Client does `get(k, consistency=RYW, minSeq=123)`.
4. Server routes/waits until it can serve a version \(\ge 123\) (mechanism is an implementation detail; the blog describes it conceptually).

#### Strong (linearizable)
📄 From the source: Strong reads are implemented by routing reads to the **primary** to avoid a quorum read (for performance). Safety relies on the leader owning the lease.

Outlier handling:

📄 From the source: If the primary hasn’t heard about lease renewal, the strong read becomes a quorum check + read.

🧠 Engineering knowledge (related-source intuition): Lease-based reads are a common optimization: if the leader knows it cannot be preempted during the lease interval, it can safely serve reads locally without coordinating with others.

### Write durability modes: default vs fast-ack
In simple terms: 📄 From the source: the default mode waits for majority durability in Paxos log plus primary RocksDB write; fast-ack returns earlier.  

Trade-off table:

| Mode | Ack point | Latency | Data loss risk (on failure) |
|---|---|---|---|
| Default | After majority log + primary apply | Higher (cross-region) | Lower |
| Fast-ack | After primary enqueue | Lower | Higher |

💭 Assumption / hypothetical: “Higher risk” means a power loss or primary crash could lose enqueued-but-not-replicated writes. The blog doesn’t enumerate exact failure windows; this is the standard implication.

### Transactions: serializable OCC within an epoch
In simple terms: 📄 From the source: clients read a snapshot from a secondary, then submit read+write sets to the primary, which validates conflicts and admits the transaction.  

Let’s rewrite the blog’s described algorithm in explicit steps:

1. 📄 From the source: Client begins txn and reads from a secondary at snapshot version `S` (a sequence number).
2. 📄 From the source: Client computes a write set \(W\) and a read set \(R\) (keys + versions read).
3. 📄 From the source: Client sends `(R, W, S)` to the primary to commit.
4. 📄 From the source: Primary checks for conflicts against recently admitted transactions within the same epoch.
5. 📄 From the source: If no conflicts, the txn is **admitted**.
6. 📄 From the source: Once admitted, the txn is guaranteed to succeed assuming no server failures.

Why “within the same epoch”:

- 📄 From the source: Transactions spanning epochs are rejected. This avoids needing to replicate the primary’s “recent write history” metadata across leader changes.

Space/time bounding:

- 📄 From the source: Primary purges history periodically to keep space low.
- 📄 From the source: Primary maintains a minimum tracked version; any transaction reading older snapshots is rejected.

Worked example: incrementing a counter safely

Suppose `count=10` at snapshot `S=500`.

1. Client reads `count=10`.
2. Client proposes write `count=11`.
3. Primary checks that no admitted txn wrote `count` after `S=500`.
4. If clean, commit succeeds and yields new sequence number.

### Conditional writes: server-side transactions with preconditions
In simple terms: 📄 From the source: a conditional write is turned into a transaction on the server, reusing the same conflict-checking machinery.  

Why it’s useful:

- Client API is simpler (“apply if key not present”).
- It can be more efficient when the client can compute preconditions without a read.

Example preconditions (from blog):

- `key_present`
- `key_not_present`
- `value_matches_or_key_not_present`

Example in our running scenario:

💭 Assumption / hypothetical: First reaction should be recorded only if the user hasn’t reacted:

- Preconditions: `key_not_present(storyReaction/<storyId>/<userId>)`
- Writes: set reaction state, increment counter

Server evaluates the precondition and applies writes atomically if it holds.

### Caching and pub-sub mutation subscriptions
In simple terms: 📄 From the source: ZippyDB optionally provides a cache and a pub-sub integration to subscribe to shard mutations.  

What to infer (carefully):

- 📄 From the source: Both are opt-in “depending on requirements”.
- 🧠 Engineering knowledge: Mutation subscriptions are often used for derived data, cache invalidation, or reactive pipelines.

One possible (conceptual) wiring:

```text
Client reads
  ├─ cache hit -> return fast
  └─ cache miss -> read replica -> populate cache

Mutation stream
  shard primary -> publish (key, seq, op) -> subscribers update derived state / invalidate cache
```

Example mutation event shape (illustrative, not from the blog):

```text
{
  shard: "shard-42",
  seq: 123456789,
  op: "put",
  key: "storyReaction/123/u456",
  value_hash: "..."
}
```

The post does not define the exact semantics (ordering, at-least-once vs exactly-once), so treat those as out of scope for “facts”.

## 6. Scaling & performance math

💭 Assumption / hypothetical: Suppose you store 1 PB of data in a tier, and your physical shard size target is 75 GB (midpoint of 50–100 GB).

Number of physical shards (primary copies only):

\[
1\,\text{PB} \approx 1,000,000\,\text{GB}, \quad \text{shards} \approx 1,000,000 / 75 \approx 13,333
\]

With replication:

💭 Assumption / hypothetical: If you have 3 quorum replicas + 2 followers (5 total copies), then raw storage becomes:

\[
13,333 \times 75\,\text{GB} \times 5 \approx 5,000,000\,\text{GB} = 5\,\text{PB}
\]

What this shows:

- Replication factor dominates storage cost.
- Akkio-style placement can reduce “replicate everywhere” duplication for global workloads by placing only hot μshards in certain regions.

Latency intuition (what’s the bottleneck):

- 📄 From the source: Default writes wait for Paxos quorum durability across regions.
- 🧠 Engineering knowledge: Cross-region RTT is usually the main contributor; adding followers doesn’t speed up writes unless you reduce quorum size or change commit policy.

At 10x and 100x scale, what breaks first:

- **Metadata/management pressure**: more shards → more movement, more leader elections, more config churn.
- **Hot μshards**: a small key range can dominate QPS; microshards help you isolate and move it.
- **Follower lag**: more read traffic on followers can increase replication lag; bounded-staleness thresholds may force more reads to primary.

## 7. Design decisions & alternatives

### Why “RocksDB + replication layer” instead of building a new engine?
📄 From the source: Reuse existing infrastructure and a proven storage engine to accelerate delivery and reliability.  
🧠 Engineering knowledge: This reduces risk: storage engines are complex; by reusing RocksDB you focus on the distributed system.

### Paxos vs alternatives (e.g., Raft)
🧠 Engineering knowledge: Raft and Multi-Paxos are both replicated-log consensus approaches with similar fault tolerance properties when implemented correctly.

| Choice | Pros | Cons | When to choose |
|---|---|---|---|
| Multi-Paxos (as used) | Mature consensus family, flexible | Harder to explain/implement than Raft for many teams | When you already have Paxos expertise/infrastructure |
| Raft | Simpler mental model, many libraries | Still non-trivial, may not match existing infra | When simplicity and tooling dominate |

### Strong reads via primary vs quorum reads
📄 From the source: ZippyDB routes strong reads to primary to avoid quorum reads for performance.  

| Strong read strategy | Latency | Load | Safety mechanism |
|---|---|---|---|
| Primary-only strong read | Low (one hop) | Primary can be hot | Lease ensures single leader |
| Quorum strong read | Higher | Load spread | Majority agreement for freshness |

### External leader assignment vs in-band
📄 From the source: early simplicity via ShardManager leader assignment; future desire for in-band detection.  
🧠 Engineering knowledge: In-band election tends to fail over faster but increases complexity inside replication.

### μshards (indirection) vs direct consistent hashing
🧠 Engineering knowledge: Direct hashing maps keys straight to servers; μshards add an indirection layer.

| Approach | Pros | Cons |
|---|---|---|
| Direct hashing | Simpler metadata | Harder to move “just part” of a hot shard |
| μshards indirection | Fine-grained movement and resharding | More metadata and mapping machinery |

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Primary replica crashes | 📄 From the source: ShardManager detects failure (initial design) | Writes unavailable until new leader assigned; strong reads to primary fail | 📄 From the source: bump epoch, assign new leader, restore write availability | Faster in-band detection (future), health checks, redundancy |
| Region outage | Multi-region monitoring | Loss of replicas in that region | Quorum across remaining regions continues if majority alive; followers may be rebuilt | Place quorum across independent regions; test DR |
| Follower falls behind (lag) | 📄 From the source: heartbeats track lag | Eventual reads may be refused or be more stale | Catch up by applying log; route reads elsewhere | Capacity planning; backpressure; bounded-staleness thresholds |
| Fast-ack write lost on crash | Post-failure data divergence checks | Client sees acked write disappear | Application-level reconciliation or retry logic | Use default durability for critical writes |
| Hot shard / hot μshard | Load monitoring | High latency, overload, possible timeouts | 📄 From the source: ShardManager moves shards; split physical shards; remap μshards | Design keyspace to spread load; use μshards/Akkio |
| ZooKeeper/config outage | Config service health | Service discovery/config updates impaired | Fall back to cached config; restore ZK | Multi-AZ ZK, cautious config rollouts |
| Transaction rejected due to epoch change | Client observes commit failure | App must retry transaction | Retry on new primary/epoch | Keep leader stable; tune failover sensitivity |
| Transaction rejected due to old snapshot | Primary compares to min tracked version | App must retry with a fresher snapshot | Client re-read and retry | Ensure clients don’t hold txns open too long |

## 9. Critical evaluation

Strengths:

- 📄 From the source: Standardizes a reusable key/value store so teams move faster and don’t rebuild replication.
- 📄 From the source: Per-request tunability makes one service fit many workloads.
- 📄 From the source: μshards enable transparent resharding and locality-aware placement (Akkio).
- 📄 From the source: Serializable transactions + conditional writes cover a wide set of correctness-sensitive workloads.

Weaknesses / hidden costs (engineering reasoning):

- 🧠 Engineering knowledge: Lease-based strong reads rely on timing assumptions and careful implementation details; bugs can be subtle.
- 🧠 Engineering knowledge: Per-request knobs can lead to misuse (“fast-ack everywhere”) unless the platform educates users and offers safe defaults.
- 🧠 Engineering knowledge: External leader assignment can increase dependency on ShardManager’s availability and responsiveness.
- 🧠 Engineering knowledge: Mixing quorum + followers complicates “what did I read?” debugging unless observability exposes replica lag and routing.

Potential improvements (aligned with blog’s future direction):

- 📄 From the source: storage/compute disaggregation (improve elasticity and utilization).
- 📄 From the source: better membership management + failure detection (reduce failover time).
- 📄 From the source: distributed transactions (expand beyond shard-local serializability).

## 10. Interview angle (Staff / Principal)

### How to present ZippyDB in an interview

Explain it as three layers:

1. **Storage**: RocksDB on each replica (LSM-tree; fast writes; compaction).
2. **Replication/consensus**: Multi-Paxos replicated log per shard (epochs, leader lease, sequence numbers).
3. **Operations/sharding**: ShardManager + μshards + placement (movement, failover, locality).

Then stress the product value: “one service with tunable guarantees and shared capacity”.

### Follow-up questions (with model answers)

**Q1: Why do strong reads go to the primary instead of a quorum?**  
📄 From the source: performance; quorum reads are slower.  
🧠 Engineering knowledge: with a valid leader lease, primary reads can be linearizable without involving other replicas.

**Q2: What’s the purpose of epochs?**  
📄 From the source: they define leadership intervals; leader has a lease for an epoch; failover bumps epoch.  
🧠 Engineering knowledge: epochs make it easy to reject ambiguous operations across leader changes (e.g., transactions spanning epochs).

**Q3: How does ZippyDB make “eventual” reads safer than typical eventual?**  
📄 From the source: total ordering + don’t serve from replicas lagging beyond a threshold, which is closer to bounded staleness.

**Q4: Why introduce μshards instead of mapping keys directly to physical shards?**  
📄 From the source: enables transparent resharding with no client changes.  
🧠 Engineering knowledge: indirection lets you move small partitions (μshards) instead of whole large shards.

**Q5: What are the risks of fast-ack writes?**  
📄 From the source: weaker durability/consistency.  
🧠 Engineering knowledge: ack-before-durable means acknowledged writes can be lost on primary failure before replication.

**Q6: Why reject transactions that span epochs?**  
📄 From the source: it simplifies tracking conflicts on the primary without replicating write history across leaders.

Common mistakes candidates make:

- Claiming “eventual” means “anything can happen”. Here it’s bounded by ordering + lag threshold.
- Ignoring the operational layer (ShardManager, μshards, placement) and focusing only on Paxos.
- Assuming TTL implies immediate physical deletion (in an LSM it’s usually compaction-driven).

## 11. Key insights & reusable patterns

- **Build a platform on proven components**: RocksDB for storage, plus replication + ops around it.
- **Expose tunable guarantees**: per-request consistency/durability is a powerful “one size fits many”.
- **Separate logical partitioning from physical placement**: μshards let you move/split data without client changes.
- **Replicated log + apply state machine**: consensus decides order, then each replica applies deterministically.
- **OCC + serializability within a shard**: strong correctness without complicated isolation-level matrices.

## 12. Common misconceptions

- **“Eventual” always means unbounded staleness.**  
  📄 From the source: ZippyDB’s eventual is closer to bounded staleness due to lag thresholds.

- **TTL means the key disappears from disk immediately at expiry.**  
  🧠 Engineering knowledge: expiry is usually logical first; physical cleanup is compaction-driven.

- **Followers are just backups.**  
  📄 From the source: followers are also used to scale low-latency reads in-region (with relaxed consistency).

- **Transactions imply cross-shard ACID.**  
  📄 From the source: transactions are serializable on a shard; distributed transactions are mentioned as future work.

## 13. Revision cheat sheet

- **Data model**: simple KV + batches + prefix iteration + range delete + TTL  
- **Topology**: tier → shards → replicas across regions  
- **Roles**: global scope quorum (sync Paxos) + followers (async)  
- **Ordering**: leader epoch + lease; sequence numbers; replicated log  
- **Reads**:
  - eventual ≈ bounded staleness (lag threshold)
  - read-your-writes via cached sequence number
  - strong via primary + lease (rare quorum check)
- **Writes**:
  - default: majority log + primary apply
  - fast-ack: enqueue then ack
- **Transactions**: serializable OCC; validate on primary; reject across epochs; min tracked version  

## 14. Self-test questions
1) What does ZippyDB gain by layering on RocksDB instead of building a new engine?  
<details><summary>Answer</summary>📄 From the source: reuse a proven storage engine and focus engineering effort on replication + operations. 🧠 Engineering knowledge: storage engines are complex; reuse reduces risk and time-to-production.</details>
2) Why does ZippyDB have both quorum replicas and followers?  
<details><summary>Answer</summary>📄 From the source: quorum replicas give synchronous durability/availability, while followers improve in-region read latency without increasing quorum size (and therefore write latency).</details>
3) In the blog’s design, what provides a total order of writes in a shard?  
<details><summary>Answer</summary>📄 From the source: the epoch leader assigns monotonically increasing sequence numbers and replicates the ordered stream through a Paxos log (Multi-Paxos).</details>
4) How can ZippyDB’s “eventual” reads be closer to bounded staleness?  
<details><summary>Answer</summary>📄 From the source: writes are totally ordered and ZippyDB avoids serving reads from replicas lagging beyond a configured threshold.</details>
5) Why do read-your-writes reads require client-side state?  
<details><summary>Answer</summary>📄 From the source: the client caches the latest sequence number it observed from writes and issues “at-or-later” reads using that number (within one client process).</details>
6) Why are ZippyDB transactions rejected when they span epochs?  
<details><summary>Answer</summary>📄 From the source: validation uses primary-local write history; rejecting cross-epoch transactions avoids having to replicate that metadata across leader changes.</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Intro + motivation | ZippyDB is Meta’s large strongly consistent geo-distributed KV store, built to avoid every team re-building distributed layers atop RocksDB | Plain English; §2; TL;DR |
| Core architecture | Data Shuttle + RocksDB replicas + ShardManager + ZooKeeper-backed config/discovery | Plain English; §3 diagram; §5 |
| Deployment model | Tiers span regions; wildcard tier for multitenancy; dedicated tiers for stricter isolation | Plain English; §5 Tiers |
| Sharding model | Use cases split into shards; replicas span regions | Plain English; Keywords; §5 |
| Replication modes | Paxos quorum “global scope” + optional async followers/learners | Plain English; §5 replica roles |
| Placement tuning | Stickiness constraints to place replicas in regions for latency/cost trade-offs | Plain English; §5 stickiness |
| Optional integrations | Cache layer and pub-sub mutation subscriptions | Plain English; §5 caching/pubsub |
| API + TTL | KV API plus prefix iteration/range delete/test-and-set/transactions/conditional writes, TTL with compaction cleanup | Plain English; §5 API surface; §5 TTL |
| μshards and mapping | μshards mapped to 50–100 GB p-shards; compact mapping vs Akkio for locality/duplication trade-offs | Plain English; §5 μshards + mapping |
| Paxos internals | Epoch leader with lease; sequence numbers; replicated log; in-order apply | Plain English; §4 sequence; §5 Data Shuttle |
| Read modes | Eventual (bounded-staleness-like), read-your-writes via sequence cache, strong via primary+lease with rare quorum check | Plain English; §5 consistency modes |
| Write modes | Default (majority log + primary apply) vs fast-ack (enqueue then ack) | Plain English; §5 write modes |
| Transactions | Serializable OCC: read from secondary snapshot, validate/admit on primary within epoch; min tracked version; reject spanning epochs | Plain English; §5 transactions |
| Conditional writes | Preconditions turned into server-side transactions | Plain English; §5 conditional writes |
| Future work | Disaggregation, membership, failure detection/recovery, distributed transactions | Plain English; §9 |

## References

- Meta Engineering: [ZippyDB: Facebook's key value store](https://engineering.fb.com/2021/08/06/core-infra/zippydb/)
- RocksDB wiki: [Compaction Filter](https://github.com/meta/rocksdb/wiki/Compaction-Filter)
- Robbert van Renesse and Fred B. Schneider: [Paxos Made Moderately Complex](https://www.cs.cornell.edu/home/rvr/Paxos/paxos.pdf)
