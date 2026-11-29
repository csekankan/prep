# A Deep Dive into Data Replication Mechanisms — Explained

> **Concept:** 04-streaming-cdc-and-queues
> **Source:** [A Deep Dive into Data Replication Mechanisms](https://tech.target.com/blog/Data-Replication-Mechanisms) · Target · 2025-01-31
> **Related sources used:** none
> **Access notes:** Source text was fully accessible. The blog’s diagrams are images that were not included in the fetch output, so they are **recreated as Mermaid** based on the surrounding captions (“in the above/below diagram…”).
> **Reading time:** ~55 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)
📄 From the source: Target defines **data replication** as keeping the same data available in multiple places at once, to avoid data loss and slowdowns and to keep guest experiences consistent during high volume.

📄 From the source: Replication is **not backup**. Replication can propagate failures and mistakes; Target calls out the need to **verify backups** (prove they are restorable and retrievable) so you can recover from replication failures or accidental deletions.

📄 From the source: They motivate a common pattern: **primary–replica**. A single DB is a single point of failure; if it goes down, clients stall. With a replica synchronized from the primary, **writes** go to the primary, changes flow to replicas, and **reads** can be distributed.

📄 From the source: Replication benefits they list:
- **Backup-ish safety** (a copy exists if a server crashes)
- **Speed** (place data closer to apps, spread reads)
- **Reliability** (copies exist, plus verified backups)

📄 From the source: Primary–replica benefits they list: fault tolerance (failover), improved read speed (read scaling), and simplicity. Drawbacks they list: lag/consistency issues (stale reads), slightly slower writes, and increased latency due to synchronization.

📄 From the source: Mechanism: primary–replica uses a **Write Ahead Log (WAL)**. Both sides start aligned; when a write occurs, it is recorded in the WAL and applied sequentially so replicas can replay/rollback changes. WAL logs changes before applying them, enables crash recovery by reapplying logged changes, and supports atomicity (no partial updates). They also note WAL downsides: replicas can fall behind, and timestamps between nodes can confuse debugging.

📄 From the source: Next they introduce **Change Data Capture (CDC)**: watch the database transaction log, capture insert/update/delete entries, and publish them as **change events** to subscribers (other DBs, data lakes, microservices). CDC can be real-time or near-real-time and is helped by connectors/libraries; they mention it can support transformations.

📄 From the source: They warn that “two primaries” can cause **split brain** (conflicting simultaneous updates like 10 vs 30). They mention last-write-wins, manual reconciliation, and quorum as attempted mitigations.

📄 From the source: Multiple read replicas improve read performance but add **write amplification** and synchronization latency. With three replicas, a replica failure forces a choice: accept (risk inconsistency) vs hold (increase latency/reduce fault tolerance), and pushing changes to many replicas increases primary load.

📄 From the source: To avoid split brain and get strong consistency, they recommend **consensus** (Paxos/Raft): nodes (or replicas) agree before a write. They motivate Paxos as “majority agreement” under failures and illustrate why **operation order** matters using updates like \(X += 10\), \(Y -= 10\), \(Y += 10\). They frame consensus as agreeing on a **log line / position** to record the next change; once a majority locks that position, the system proceeds. They conclude CDC, WAL, and Paxos are key for consistency, availability, and resiliency.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Data replication | Keeping the same logical data available in multiple locations (nodes/regions/systems) to improve availability and read performance. |
| Backup | A separate recovery mechanism (often to object storage/tape) meant for restoring data after corruption/deletion, not for serving live traffic. |
| Verified backups | Backups that are regularly tested by actually restoring and checking that data is retrievable and correct. |
| Primary (leader) | The node that accepts writes and defines the authoritative order of updates. |
| Replica (follower) | A node that replays the primary’s ordered changes to maintain (near) the same state. |
| Failover | Switching traffic from a failed primary to a replica promoted to primary. |
| High availability (HA) | Designing so the system continues serving despite failures (node/zone/region). |
| Load balancing (reads) | Distributing read queries across multiple replicas to reduce load/latency. |
| Replication lag | The delay between a commit on the primary and that change becoming visible on replicas. |
| Consistency (general) | How “up to date” reads are relative to the latest committed writes, and whether all clients see the same order. |
| Strong consistency | A property where reads observe a single, agreed order of writes (often “read-your-writes” and linearizable semantics). |
| Eventual consistency | A property where replicas converge over time, but reads can be stale or diverge temporarily. |
| Write amplification | One logical write causing multiple physical writes/replications (e.g., apply to 3 replicas) which increases work and latency. |
| Latency | End-to-end time for an operation (especially a write) to be acknowledged to the client. |
| Throughput | The rate of operations processed (e.g., writes/sec, events/sec). |
| Transaction | A grouped set of database changes that must be applied atomically (all-or-nothing). |
| ACID | Database guarantees: Atomicity, Consistency, Isolation, Durability. This note focuses on atomicity/durability as tied to logs. |
| Write-ahead log (WAL) | An append-only log of intended changes written before applying them, used for crash recovery and replication. |
| Transaction log | Another term for WAL / redo log (DB-specific), a sequential record of changes. |
| Redo | Reapplying logged changes during recovery or replication. |
| Rollback | Undoing a transaction so partial writes don’t become visible. |
| Log sequence number (LSN) | 🧠 Engineering knowledge: A monotonically increasing “position” in the WAL used to order and resume replication. |
| Change data capture (CDC) | Emitting a stream of insert/update/delete events by reading the database’s logs. |
| Change event | A structured message representing a row/document change (before/after, key, timestamp, etc.). |
| Subscriber | A downstream system that consumes CDC events (another DB, service, lakehouse, cache). |
| Microservice | A service owning a small domain; CDC is often used to fan out changes to multiple microservices. |
| Data lake | A large-scale analytic storage system where CDC events can land for batch/stream analytics. |
| Split brain | A failure mode where multiple primaries accept writes independently, leading to conflicting histories. |
| Last write wins (LWW) | A conflict resolution rule that picks the write with the “latest timestamp/version,” which can discard correct business ordering. |
| Manual reconciliation | Humans or custom jobs resolving conflicts after divergence; slow and error-prone. |
| Quorum | A majority (or configured subset) of nodes required to accept/commit an operation. |
| Consensus | Protocols that make a cluster agree on a single ordered log of operations despite failures (within limits). |
| Paxos | A consensus family where a majority agrees on chosen values for log slots; often used as a foundation for replicated logs. |
| Raft | A consensus algorithm designed to be easier to understand/implement; provides a replicated log with leader election. |
| Two-phase commit (2PC) | A coordination protocol for committing distributed transactions; can block under failures. Mentioned in the source as a locking/commit approach. |
| Disaster recovery (DR) | Plans and systems to restore service/data after major outages (region loss, data corruption). |
| Timestamp skew | Different clocks/commit timestamps across nodes, which can confuse debugging or LWW conflict resolution. |

## TL;DR (5 bullets max)

- **Replication improves availability and read scale**, but it introduces **consistency and latency tradeoffs**, especially under replication lag.
- **WAL-based replication** works by copying an ordered log of changes, replaying it on replicas to converge state.
- **CDC turns database changes into events** so multiple downstream systems (services, lakes, caches) can react in near real time.
- **Multi-primary without careful conflict handling risks split brain**; “last write wins” is often unsafe for business correctness.
- **Consensus (Paxos/Raft) gives a single agreed write order** (replicated log), trading higher write latency for strong consistency.

## 1. Prerequisites — concepts you need first

### Replication vs backup (why both exist)

In simple terms: **replication keeps systems running**, **backups get you back in time**.

🧠 Engineering knowledge: Replication copies changes to another live node so you can fail over quickly and serve reads.
Backups are usually point-in-time snapshots stored separately, used when data is corrupted/deleted or replication propagated a bad change.

Tiny example: you accidentally run `DELETE FROM inventory;`.
- Replication: the delete may replicate quickly to all replicas (bad everywhere).
- Backup: a point-in-time snapshot from 10 minutes ago lets you restore.

### What a write-ahead log (WAL) really is

In simple terms: WAL is an **append-only “intent log”** that says “I will do these writes,” before the DB applies them.

🧠 Engineering knowledge: For each transaction, the DB writes log records (redo) to stable storage, then later applies them to data pages.
Crash recovery replays WAL to get back to a consistent state.

Tiny example (one-row update):
- Transaction wants `reserved_qty: 3 → 5`.
- WAL record: `UPDATE inventory_reservations(pk=...) SET reserved_qty=5`.
- If crash happens after WAL fsync but before data page write, recovery replays WAL and the value becomes 5.

### Replication lag and what “stale reads” mean

In simple terms: a replica can be **behind** the primary, so it can return **old values**.

🧠 Engineering knowledge: Lag happens when the primary generates changes faster than replicas can apply them (CPU, IO, network), or during transient failures.

Tiny example:
- Client writes `reserved_qty=5` at 12:00:00.000 to primary.
- Replica applies it at 12:00:00.250.
- A read at 12:00:00.100 from the replica returns the old value (3).

### Change Data Capture (CDC) as “log → events”

In simple terms: CDC is a process that **tails the transaction log** and emits **events** to other systems.

🧠 Engineering knowledge: Log-based CDC preserves the DB’s **commit order** and captures inserts/updates/deletes without polling tables.
The connector reads the log in order, but only emits changes once it knows they are **committed** (so aborted transactions don’t leak).
To survive crashes, the connector stores a **checkpoint** (the last processed log position, often an LSN/offset) and resumes from there.
Many CDC setups also do an initial **snapshot** (copy current rows) and then switch to **streaming** from a log position so downstream starts consistent.

Tiny example event (JSON-ish):
`{key: {item_id: "A1"}, op: "u", before: {qty: 3}, after: {qty: 5}}`.

Tiny worked example (why checkpoints matter):
- Connector reads WAL up to LSN 101 and publishes the update event.
- It records `checkpoint_lsn=101`.
- If it crashes and restarts, it resumes at 101 and may re-emit LSN 101 once.
- A safe consumer uses the LSN (or another version) to ignore duplicates: “apply only if LSN is newer than last seen.”

### Ordering, idempotency, and why they matter in CDC

In simple terms: downstream consumers must handle **retries** and **reordering** without corrupting state.

🧠 Engineering knowledge: Event delivery is often “at least once,” so duplicates can happen.
A common pattern is to include a monotonically increasing version (like an LSN) and apply events only if newer.

Tiny example:
- Consumer receives event LSN 100 twice.
- Idempotent apply rule: “only apply if `lsn > last_seen_lsn`”.

### Quorums and majorities (the core Paxos/Raft idea)

In simple terms: if **a majority agrees**, the cluster can keep moving even if some nodes are down.

🧠 Engineering knowledge: In a 3-node cluster, quorum is 2.
In a 5-node cluster, quorum is 3.
This gives safety because any two majorities intersect (they share at least one node).

Tiny example: with 3 DB nodes, if 1 is down, the other 2 can still form quorum and decide the next log slot.

### Split brain (what goes wrong with “two primaries”)

In simple terms: if two nodes accept writes independently, you can get **two different histories** that can’t be merged cleanly.

🧠 Engineering knowledge: It’s not just “different final values”; it’s that **the order and causality** can differ, breaking invariants.

Tiny example:
- Primary A: `balance = 10`, then `withdraw 10` → `balance = 0`.
- Primary B: `balance = 10`, then `withdraw 10` → `balance = 0`.
Looks fine—until both also accept independent `withdraw 10` and you end up with double-spend.

## 2. The problem

📄 From the source: A single database is a **single point of failure**.
When it fails, clients wait for restart, degrading user experience.

📄 From the source: Target cares about maintaining **great and consistent guest experiences** during high volume.

🧠 Engineering knowledge: In practice, the “problem” breaks down into requirements:

- **Functional requirements**
  - Writes must be accepted and persisted safely.
  - Reads should be served with low latency (often from replicas).
  - Other systems (services, data lakes) should learn about changes (CDC).

- **Non-functional requirements**
  - **Availability**: survive node/zone failures.
  - **Durability**: don’t lose committed data.
  - **Performance**: scale reads; keep write latency within SLO.
  - **Consistency**: define what staleness is acceptable; avoid split brain.
  - **Recoverability**: restore after bad writes/deletes (backups + verification).

🧠 Engineering knowledge: The hard part is that you can’t maximize everything at once.
Replication gives you options, but you must choose tradeoffs:
- async replication → lower latency, but stale reads and data-loss risk on failover
- sync replication / consensus → stronger correctness, but higher write latency and lower peak throughput

## 3. The solution at a glance

```mermaid
flowchart LR
  C["Client / checkout service"] -->|"write: reserve item"| API["Inventory API"]
  API -->|"tx commit"| P["Primary DB (leader)"]
  P -->|"append WAL records"| WAL["WAL / transaction log"]

  WAL -->|"stream / ship log"| R1["Read replica 1"]
  WAL -->|"stream / ship log"| R2["Read replica 2"]

  WAL -->|"tail log (CDC)"| CDC["CDC connector / tailer"]
  CDC -->|"publish change events"| K["Kafka topic: inventory_changes"]
  K -->|"consume"| SVC["Downstream service (pricing, search, cache)"]
```

In simple terms: **one node decides the write order** (primary/leader), and everyone else **replays that same ordered log** (replicas and CDC).
If you need to tolerate split brain and get strong consistency across multiple nodes, you add **consensus** so the “ordered log” is agreed by a quorum, not a single machine.

## 4. How it works — step by step

We’ll use one running example throughout:

💭 Assumption / hypothetical: Target has a table `inventory_reservations` keyed by `(item_id, store_id)`.
When a guest adds an item to cart, we “reserve” units.

Example row:

| item_id | store_id | reserved_qty |
|---|---:|---:|
| `A1` | 101 | 3 |

Client request: “Reserve 2 more units of `A1` in store 101.”
Expected result: `reserved_qty` becomes 5.

### Step-by-step flow (primary → replica and CDC)

1. Client calls the Inventory API.
2. Inventory API runs a DB transaction on the primary.
3. The primary appends the change to the WAL (and fsyncs/flushes per its durability rules).
4. The primary commits the transaction (now the write is “durable” on the primary).
5. Replicas receive WAL records and replay them to update their local state.
6. CDC tailer reads the WAL and emits a change event (insert/update/delete).
7. Downstream consumers update caches/materialized views or trigger workflows.

### Sequence diagram (one write)

```mermaid
sequenceDiagram
  participant C as Client
  participant A as Inventory API
  participant P as Primary DB
  participant W as WAL
  participant R as Read replica
  participant T as CDC tailer
  participant K as Kafka topic
  participant D as Downstream consumer

  C->>A: Reserve 2 units for (A1,101)
  A->>P: BEGIN, read row, compute new qty
  P->>W: Append WAL record (reserved_qty 3 -> 5)
  W-->>P: WAL flush ack
  P-->>A: COMMIT ok
  A-->>C: 200 OK (reservation accepted)

  W-->>R: Stream WAL record
  R->>R: Replay record, reserved_qty becomes 5

  W-->>T: CDC reads committed record
  T->>K: Publish event key=(A1,101), after.reserved_qty=5
  K-->>D: Deliver event
  D->>D: Update cache or derived view
```

### Where the blog’s mechanisms fit

- 📄 From the source: **WAL** is the mechanism used to record and apply changes sequentially.
- 📄 From the source: **CDC** reads transaction logs and emits events to subscribers.
- 📄 From the source: **Paxos/Raft** are consensus mechanisms to avoid split brain when multiple nodes must agree on ordering.

## 5. Deep dive — internals

### Primary–replica replication with WAL shipping

In simple terms: the primary writes an ordered log of changes, and replicas **replay that same log**.

🧠 Engineering knowledge: Many databases implement replication by streaming WAL records (or logical changes derived from WAL) from primary to replicas.
The ordering property is key: replicas apply operations in the same sequence so they converge.

Recreated diagram (based on “Replication Scenarios: Primary-Replica Architecture”):

```mermaid
flowchart LR
  C1["Client 1"] -->|"reads/writes"| P["Primary DB"]
  C2["Client 2"] -->|"reads"| R["Replica DB"]
  P -->|"replicate changes"| R
  C3["Client 3"] -->|"reads"| P
```

What actually happens under the hood (simplified):

1. **Transaction executes** on primary (locks rows, checks constraints).
2. Primary appends WAL records:
   - record describes the change, plus metadata (tx id, LSN, etc.).
3. Primary flushes WAL to durable storage (durability boundary depends on config).
4. Primary returns “commit ok” to client.
5. Replica receives WAL stream and tracks its last applied LSN.
6. Replica replays records and updates local pages/indexes.

Worked example: one update as WAL records (conceptual)

| LSN | Record (conceptual) |
|---:|---|
| 100 | `BEGIN tx=77` |
| 101 | `UPDATE inventory_reservations pk=(A1,101) reserved_qty=5` |
| 102 | `COMMIT tx=77` |

Replica logic (simplified pseudocode):

```text
last_applied_lsn = 0
for record in wal_stream:
  if record.lsn <= last_applied_lsn:
    continue
  apply(record)
  last_applied_lsn = record.lsn
```

📄 From the source: A key benefit is efficient transfer of only the necessary operations (you stream “deltas,” not full table copies).

📄 From the source: A key drawback is consistency issues if replicas can’t keep up (lag grows).

### WAL properties: durability, atomicity, and crash recovery

In simple terms: WAL makes “committed means recoverable” true by ensuring the log is durable before changes are considered committed.

📄 From the source: WAL logs changes before applying them, helps crash recovery by reapplying logged changes, and supports atomicity and consistency by avoiding partial updates.

🧠 Engineering knowledge: A common mental model is:
- WAL is the **source of truth for recovery**.
- Data pages can be written later (lazy).

Crash scenario (tiny):

1. WAL has `UPDATE reserved_qty=5` flushed.
2. The data page on disk still says `reserved_qty=3`.
3. Crash.
4. On restart, DB scans WAL from last checkpoint and replays update.
5. Final state becomes 5.

Why timestamps can be confusing (ties to the source’s note):

📄 From the source: They mention confusion due to different timestamps between primary and replica.

🧠 Engineering knowledge: You can see:
- commit time on primary vs apply time on replica
- clock skew between machines
- “event time” in CDC vs “processing time” in consumers

This matters because “last write wins” based on timestamps can pick the wrong winner if clocks differ.

### CDC: turning the database log into an event stream

In simple terms: CDC is “take the DB’s ordered change log and publish it as events to many subscribers.”

📄 From the source: CDC observes transaction logs; inserts/updates/deletes are logged; CDC captures entries and sends them as change events to subscribers (DBs, lakes, microservices) in real-time or near-real-time.

CDC pipeline (conceptual):

```mermaid
flowchart LR
  P["Primary DB"] -->|"transaction log"| WAL["WAL / redo log"]
  WAL -->|"tail & decode"| CDC["CDC connector"]
  CDC -->|"events (op, key, before/after)"| BUS["Event bus / stream (Kafka)"]
  BUS -->|"fan-out"| S1["Service A"]
  BUS -->|"fan-out"| S2["Service B"]
  BUS -->|"fan-out"| DL["Data lake / warehouse ingest"]
```

🧠 Engineering knowledge: CDC events usually need these fields for correctness:
- stable key (primary key)
- operation type (insert/update/delete)
- ordering token (LSN / tx id / commit offset)
- schema/version

Worked example: our running update as a CDC event:

```text
key: {item_id:"A1", store_id:101}
op: "update"
before: {reserved_qty:3}
after:  {reserved_qty:5}
order:  lsn=101
```

📄 From the source: CDC helps when DBs are optimized for reading/writing and supports data transformations.

🧠 Engineering knowledge: The “transformation” is often done:
- in-stream (consumers)
- in the CDC connector (projection, masking)
- in a stream processor (Flink/Spark Streaming/Kafka Streams)

Important CDC pitfall: duplicates and retries

🧠 Engineering knowledge: If a CDC connector crashes after publishing but before checkpointing its position, it can re-emit some events.
Consumers should be idempotent (apply only if “newer”).

### Two primaries and split brain: why it’s dangerous

In simple terms: two independent primaries can both accept writes, producing conflicts you can’t safely auto-merge.

📄 From the source: With two primaries, split brain can occur—two servers update the same value differently (10 vs 30), and it’s unclear which is correct.

Recreated diagram (conceptual):

```mermaid
flowchart LR
  C["Client"] -->|"write X=10"| P1["Primary A"]
  C -->|"write X=30"| P2["Primary B"]
  P1 <-->|"replicate?"| P2
  note["Conflict: two different truths"] --- P1
  note --- P2
```

📄 From the source: They mention “last write wins,” manual reconciliation, and quorums as approaches, with risks/complexity.

🧠 Engineering knowledge: The key question is:
“Is your application semantics commutative and mergeable?”
If not, you typically need a single ordered log (leader or consensus) to avoid invalid states.

### Multiple read replicas: write amplification and ack choices

In simple terms: more replicas improve read scale, but each write causes more replication work, and failures force you to choose between latency and consistency.

📄 From the source: Multiple read replicas can cause write amplification and increased latency.
If one replica fails, you can accept the operation (risk inconsistency) or hold the client request (increase latency, reduce fault tolerance).

Recreated diagram (based on “Challenges with Multiple Read Replicas”):

```mermaid
flowchart LR
  C["Client"] -->|"write X = X + 1"| P["Primary"]
  P -->|"replicate change"| R1["Replica 1"]
  P -->|"replicate change"| R2["Replica 2"]
  P -->|"replicate change"| R3["Replica 3"]
  R2 -.->|"failure"| X["Replica 2 down"]
```

The real decision hidden in that “accept vs hold” choice is the **write acknowledgment policy**:

🧠 Engineering knowledge: Common policies:
- **Async**: ack to client after primary commit only.
  - pro: low latency
  - con: if primary dies before replicas catch up, failover can lose acknowledged writes
- **Sync to 1 replica**: ack after at least one replica confirms apply/receipt.
  - pro: lower data-loss risk
  - con: higher latency, potential blocking on replica
- **Quorum**: ack after majority confirms (this moves toward consensus-style semantics).

Worked micro-math: write amplification

💭 Assumption / hypothetical:
- primary writes 1 WAL record per update
- each replica replays 1 record

With \(N\) replicas:
- primary work: 1 log append
- replica work: \(N\) replays
- total “apply” operations per write: \(1 + N\)

If you go from 1 replica to 3 replicas, you roughly triple the replication apply work.

### Consensus (Paxos/Raft) as an “agreed log”

In simple terms: consensus protocols ensure **everyone agrees on the order of writes** by requiring a quorum to choose each next log slot.

📄 From the source: Target recommends a consensus mechanism like Paxos or Raft to ensure replicas agree on values during replication, providing strong consistency.

🧠 Engineering knowledge: The cleanest mental model is “replicated log”:
- the cluster stores a log of commands: \(cmd_0, cmd_1, cmd_2, ...\)
- to commit \(cmd_i\), a leader proposes it and a quorum accepts it
- each node applies committed commands in index order

This matches the blog’s “log line” explanation.

Recreated diagram: agreeing on a “log line” before writing

```mermaid
sequenceDiagram
  participant S as Server
  participant D1 as DB node 1
  participant D2 as DB node 2
  participant D3 as DB node 3

  S->>D1: Propose log line 0 = (X += 10)
  S->>D2: Propose log line 0 = (X += 10)
  S->>D3: Propose log line 0 = (X += 10)
  D1-->>S: Accept
  D2-->>S: Accept
  D3-->>S: Reject or timeout
  S->>S: Quorum reached (2 of 3)
  S->>D1: Commit log line 0
  S->>D2: Commit log line 0
  S->>D3: Commit log line 0 when back
```

How the blog’s ordering example fits

📄 From the source: They show concurrent commands: \(X += 10\), \(Y -= 10\), \(Y += 10\).
Even if \(Y\)’s net effect is 0, the order matters for constraints like “insufficient balance.”

🧠 Engineering knowledge: Consensus enforces a single order:
- maybe \(Y -= 10\) happens before \(Y += 10\)
- or the reverse
But importantly, **everyone sees the same order**, so constraints are checked consistently.

What consensus is not (important nuance)

🧠 Engineering knowledge: Consensus does not mean “everyone must be up.”
It means “a quorum must agree,” so the system can continue with some failures, but it will stop if it can’t form quorum.

## 6. Scaling & performance math

💭 Assumption / hypothetical baseline:
- writes: 5,000 updates/sec to primary
- average WAL bytes per update: 300 bytes (including overhead)
- replicas: 2
- CDC publishes 1 event/update

### WAL bandwidth

Primary WAL generation rate:

\[
5000 \ \text{updates/s} \times 300 \ \text{bytes/update} = 1{,}500{,}000 \ \text{bytes/s} \approx 1.5 \ \text{MB/s}
\]

Replication network out of primary (2 replicas):

\[
1.5 \ \text{MB/s} \times 2 = 3 \ \text{MB/s}
\]

At 10x writes (50,000 updates/s):
- WAL: ~15 MB/s
- 2 replicas: ~30 MB/s egress

At 100x writes (500,000 updates/s):
- WAL: ~150 MB/s
- 2 replicas: ~300 MB/s egress

Real bottlenecks you hit first (typically):

🧠 Engineering knowledge:
- primary fsync/flush throughput (storage latency)
- primary CPU for concurrency control and index maintenance
- replica apply CPU/IO (they must replay everything)
- network egress (especially cross-region)
- CDC decoding + event serialization overhead

### Replication lag growth (queueing intuition)

🧠 Engineering knowledge: If replica apply capacity is 4,500 updates/sec but primary generates 5,000 updates/sec, the lag grows at 500 updates/sec.
After 60 seconds, you’re 30,000 updates behind.

That’s why “replica can’t keep up” (from the source) quickly becomes user-visible staleness.

### Consensus write latency tradeoff (why strong consistency costs)

💭 Assumption / hypothetical:
- network RTT between nodes: 2 ms
- quorum requires 2 round trips for proposal/commit (very simplified)

Then consensus overhead could add on the order of \( \approx 4\text{–}8 \) ms to write latency (plus processing).

🧠 Engineering knowledge: The point isn’t the exact number; it’s that strong consistency requires coordination across nodes, and coordination costs latency.

## 7. Design decisions & alternatives

Comparison (high-level):

| Approach | What you get | What you pay | When it’s a good fit |
|---|---|---|---|
| Primary + async replicas | Read scale + fast writes | Stale reads, possible data loss on failover | Read-heavy systems where a little staleness is acceptable |
| Primary + sync replica | Lower data-loss risk | Higher write latency, can block on replica | Systems that need stronger durability but can tolerate some added latency |
| Multi-primary (active-active) | Write availability in multiple places | Conflict resolution complexity, split brain risk | Workloads with mergeable semantics (rare) or with CRDT/conflict logic |
| Consensus (Raft/Paxos) replicated log | Strong consistency with failures (until quorum lost) | Higher latency, lower throughput ceiling, operational complexity | When correctness/order matters most (money, inventory, locks) |
| CDC event stream to downstream | Decouple systems, fan-out changes | Ordering/idempotency burden on consumers | Microservices/data platform integrations, caches, analytics |

How to choose (rules of thumb):

- If your primary need is **read scale** and you can handle some staleness → primary + read replicas.
- If your primary need is **correct ordering under concurrency** (inventory, payments) → consensus or a single leader + careful failover.
- If you need **many downstream consumers** and “reactive” data propagation → CDC into a stream, with strict ordering/idempotency contracts.
- Always keep **backups + restore drills** even if you replicate; replication copies mistakes too.

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Primary DB crashes | health checks, connection failures, error rate | writes unavailable; reads may continue on replicas | promote replica, re-route traffic | HA setup, automated failover, test runbooks |
| Replica falls behind (lag) | replication lag metrics (LSN gap), stale read reports | stale reads; increased failover data loss risk | scale replica, reduce load, resync | capacity planning, backpressure, limit fan-out reads |
| Network partition primary↔replica | heartbeat timeouts, lag spike | replicas stop updating; possible split brain if misconfigured | restore link, rejoin, resync | proper fencing, avoid two primaries, use consensus when needed |
| CDC connector down | missing offsets, no new events in topic | downstream caches/views go stale | restart connector, resume from last checkpoint | HA connectors, monitoring on event freshness |
| Duplicate CDC events | consumer sees same key+order twice | double-apply bugs if not idempotent | de-dup by order token, fix consumer | idempotent consumers, store last-seen LSN/version |
| Kafka/topic backlog | consumer lag metrics | delayed propagation to services | scale consumers, add partitions, catch up | capacity planning, rate limits, backpressure |
| Accidental deletion/update | audit logs, anomaly detection | bad data replicated everywhere | restore from backup, replay forward | least privilege, guardrails, verified backups and restore tests |
| Clock skew across nodes | NTP alerts, inconsistent timestamps | confusing debugging; unsafe LWW choices | fix time sync, avoid LWW on clocks | time sync, prefer version/LSN over wall time |
| Quorum lost (consensus cluster) | inability to elect leader, commit stalls | writes stop (safety) | restore nodes to regain quorum | odd number nodes, failure-domain planning, DR playbooks |

📄 From the source: Verifying backups (restorable/retrievable) is essential because replication failures and accidental deletions still happen.

🧠 Engineering knowledge: A practical “backup verification” loop:
- restore last night’s backup to a test environment
- run consistency checks (row counts, checksums, application queries)
- practice point-in-time recovery procedures

## 9. Critical evaluation

Strengths of the blog:

- 📄 From the source: It clearly connects replication to practical outcomes: availability, performance, and consistent experiences.
- 📄 From the source: It correctly highlights that replication is not a substitute for backup verification.
- 📄 From the source: It surfaces real tradeoffs: lag/consistency, write overhead, and the coordination problem behind split brain.

Limits / clarifications (important for production design):

- 🧠 Engineering knowledge: “WAL replication” and “CDC” are related but not identical:
  - WAL replication targets another DB instance (replica) for serving reads/failover.
  - CDC targets many downstream systems and needs stronger event contracts (schema, idempotency).
- 🧠 Engineering knowledge: Paxos is presented as the fix for split brain; in practice many systems use:
  - a single leader with strong fencing and failover
  - or a consensus-based replicated log (Raft/Paxos) for the *whole cluster*
  The key is choosing the right consistency target and failure model.
- 🧠 Engineering knowledge: “Two-phase commit locks rows” is a simplified framing; 2PC is about coordinating commit across participants and can block under failures. Many DBs avoid distributed transactions by design (single-writer partitioning + async replication/CDC).

## 10. Interview angle (Staff / Principal)

How to present this design in an interview:

- Start with requirements: availability target, latency SLO, acceptable staleness, RPO/RTO, number of downstream consumers.
- Offer the baseline: primary + replicas for read scale, WAL-based replication, CDC to stream for fan-out.
- Call out tradeoffs: lag vs latency, data loss on failover, operational cost.
- If strong consistency is required across nodes, propose consensus and explain quorum behavior.
- End with ops: backups, restore drills, monitoring lag, chaos testing failover.

Follow-up questions (with model answers):

1) **Q: If the business can’t tolerate stale reads for inventory, what do you do?**  
<details><summary>Answer</summary>
Use reads from the leader for inventory-critical paths, or require synchronous replication/consensus so reads are consistent. You can still use replicas for non-critical reads (search/browse) with clear freshness semantics.
</details>

2) **Q: How do you prevent data loss during failover with async replicas?**  
<details><summary>Answer</summary>
Track replica apply position (LSN). Only promote replicas that have replayed up to a safe point, or require a synchronous ack from at least one replica before acknowledging the write. Be explicit about RPO in the SLOs.
</details>

3) **Q: CDC is “just events,” why is it hard?**  
<details><summary>Answer</summary>
Because delivery is often at-least-once and distributed, you must handle duplicates, ordering, schema evolution, and consumer idempotency. You need stable keys, ordering tokens (LSN), and monitoring for event freshness/lag.
</details>

4) **Q: Why is “last write wins” risky?**  
<details><summary>Answer</summary>
Because it replaces business ordering with timestamp ordering, which can be wrong under clock skew and can violate invariants (e.g., withdrawals, reservations). Many domains need a single agreed order or explicit conflict resolution.
</details>

5) **Q: When do you choose consensus (Raft/Paxos) vs primary-replica?**  
<details><summary>Answer</summary>
Choose consensus when correctness requires a single agreed order across failures and you can accept higher write latency and operational complexity. Choose primary-replica when you mainly need read scale/availability and can accept some staleness or minimal RPO risk.
</details>

Common mistakes candidates make:

- Treating replication as backup, ignoring accidental deletion/corruption propagation.
- Saying “add more replicas” without discussing write amplification and ack semantics.
- Proposing multi-primary without a real conflict resolution story.
- Ignoring how CDC consumers achieve idempotency and ordering.

## 11. Key insights & reusable patterns

- **Ordered log is the core abstraction**: WAL, CDC streams, and consensus logs are all “ordered operations over time.”
- **Separate serving path vs recovery path**: replicas serve reads; backups recover from bad writes.
- **Make freshness explicit**: track and expose replication lag; route “must-be-fresh” reads to a safe source.
- **Design CDC contracts**: stable keys, schemas, ordering tokens, and idempotent consumers.
- **Quorum-based decisions avoid split brain** but require careful failure-domain planning to preserve quorum.

## 12. Common misconceptions

- “Replication means no data loss.”  
Replication reduces downtime, but async replication can still lose recent writes on failover, and it replicates mistakes.

- “CDC is simpler than replication.”  
CDC is replication to *many* heterogeneous consumers, so it adds contracts, schema evolution, and consumer correctness burdens.

- “Two primaries are fine if we do last write wins.”  
LWW can violate business rules and can be wrong under clock skew; it’s often unacceptable for money/inventory.

- “More replicas always improve reliability.”  
More replicas can increase failure surface area and write amplification; reliability depends on quorum/ack choices and ops.

## 13. Revision cheat sheet

- **Primary–replica**: one writer decides order; replicas replay.
- **WAL**: append log first; recovery/replication replay the log.
- **Replication lag**: primary ahead of replicas; stale reads possible.
- **CDC**: tail log → publish events; consumers must be idempotent.
- **Split brain**: multiple writers accept conflicting histories.
- **Quorum**: majority required to decide; intersects with other majorities.
- **Consensus (Paxos/Raft)**: agreed replicated log; strong consistency with higher coordination cost.
- **Backups**: only protection against “bad but valid” writes; verify by restore drills.

## 14. Self-test questions

1) Why can replication make accidental deletion worse?
<details><summary>Answer</summary>
Because the delete is a legitimate write that gets replicated quickly to every replica/consumer, spreading the damage. Backups (with tested restore) are what let you recover.
</details>

2) What is the minimum information a CDC event needs for safe consumer updates?
<details><summary>Answer</summary>
A stable key, operation type, new value (and ideally old value), and an ordering/version token (like an LSN) so consumers can deduplicate and apply in order.
</details>

3) Why does adding read replicas increase write amplification?
<details><summary>Answer</summary>
Because each logical write must be shipped and applied to every replica. More replicas mean more network and apply work per write, increasing latency/capacity needs.
</details>

4) What’s the difference between “commit time on primary” and “apply time on replica,” and why do you care?
<details><summary>Answer</summary>
Commit time is when the primary considers the write durable/visible. Apply time is when the replica replays it. The gap is replication lag, which determines staleness of replica reads and data loss risk on failover.
</details>

5) In a 3-node consensus group, how many nodes must be up to commit writes? Why?
<details><summary>Answer</summary>
Two nodes (a majority). Majorities intersect, ensuring safety: two different “majorities” always share at least one node, preventing two conflicting commits for the same log slot.
</details>

6) Give one reason “last write wins” can choose the wrong value.
<details><summary>Answer</summary>
Clock skew can make an earlier write appear later. Also, timestamps don’t encode business semantics—an older but causally dependent write might be overwritten incorrectly.
</details>

7) If a replica is down, what are your two broad choices for write acknowledgment, and what are the tradeoffs?
<details><summary>Answer</summary>
Ack after primary commit (low latency, possible inconsistency/data loss on failover) or wait for replica/quorum (higher latency, stronger durability/consistency).
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Intro | Replication helps avoid data loss and slowdowns | 📰 intro; §2 |
| Definition | Replication = same data in multiple places at once | 📰 intro; Keywords |
| Replication vs backups | Replication isn’t enough; verify backups are restorable/retrievable | 📰; §1 “Replication vs backup”; §8 |
| Target context | Helps keep guest experiences consistent under high volume | 📰; §2 |
| Benefits list | Backup, speed (closer data), reliability | 📰 benefits; §2 |
| Primary-replica scenario | Single DB is single point of failure; add replica and sync | 📰; §3 diagram; §5 |
| Read distribution | Reads can be distributed across primary and replica | 📰; §5 primary-replica diagram |
| Benefits (replication) | Fault tolerance, improved reads, simplicity | 📰; §7 table |
| Drawbacks (replication) | Lag consistency issues, slower writes, increased latency | 📰; §2; §6 |
| How it works | Primary and replica start same; writes copied to replica | 📰; §4 flow; §5 |
| WAL intro | Uses WAL to record/apply sequentially; allows rollback | 📰; §1 WAL; §5 WAL internals |
| WAL concepts | Log changes before applying, durability, crash recovery, atomicity | 📰; §5 WAL properties |
| WAL benefit | Efficient transfer of necessary operations | 📰; §5 WAL shipping |
| WAL drawbacks | Replica can’t keep up (consistency); timestamp confusion | 📰; §5 WAL; Keywords “timestamp skew” |
| CDC section | CDC monitors and records DB changes to keep systems consistent | 📰; §4 fit; §5 CDC section |
| CDC mechanism | Observe transaction logs; insert/update/delete; send change events | 📰; §5 CDC diagram + worked event |
| CDC subscribers | Events can go to DBs, lakes, microservices | 📰; §5 CDC pipeline; Keywords |
| CDC timing | Real-time or near-real-time depends on needs | 📰; §5 CDC pitfalls; §7 |
| CDC advantages | Useful for read/write optimized DBs; transformations; connectors | 📰; §5 CDC; Keywords |
| Primary-replica vs two primaries | Two primaries can cause split brain | 📰; §1 split brain; §5 split brain section |
| Split brain example | Two servers set value to 10 vs 30 simultaneously | 📰; §5 recreated split brain diagram |
| Split brain mitigations | LWW, manual reconciliation, quorum | 📰; §1 quorum; §12 misconceptions |
| Multiple read replicas | Improves reads but challenges (write amplification, latency) | 📰; §5 multiple replicas deep dive |
| Replica failure choice | Accept operation (inconsistency) vs hold request (latency) | 📰; §5 ack policy discussion |
| Increased load | More replicas increase primary load due to more change requests | 📰; §5 write amplification math |
| Recommended solution | Use Paxos/Raft consensus for agreement, strong consistency | 📰; §5 consensus section; §7 table |
| Paxos explanation | Majority decisions; avoids requiring all nodes | 📰; §1 quorum; §5 consensus |
| Ordering scenario | Concurrent X+=10, Y-=10, Y+=10; order matters | 📰; §5 ordering explanation |
| Consensus definition | System agrees on single value; e.g., 2/3 accept | 📰; §1 quorum; §5 |
| Log line idea | Agree and lock log line/position before persisting value | 📰; §5 “agreed log” and sequence diagram |
| Dialogue snippet | Ask current log line; propose line 0; quorum locks it | 📰; §5 sequence diagram narrative |
| Conclusion | CDC, WAL, Paxos support consistency/availability/resiliency | 📰 conclusion; §11 key insights |
| References | Links Paxos Algo medium article | References section (as cited by source) |

## References

- [A Deep Dive into Data Replication Mechanisms](https://tech.target.com/blog/Data-Replication-Mechanisms) (Target, 2025-01-31)
- Paxos Algo (linked by the Target post): `https://medium.com/coccoc-engineering-blog/distributed-computing-paxos-algorithm-part-2-4d684b2c504d`
