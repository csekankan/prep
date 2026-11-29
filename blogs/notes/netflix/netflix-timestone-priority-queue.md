# Timestone (Netflix) — High-throughput priority queue with exclusivity — Explained
> **Source:** [Timestone: Netflix’s High-Throughput, Low-Latency Priority Queueing System with Built-in Support for Non-Parallelizable Workloads](https://netflixtechblog.com/timestone-netflixs-high-throughput-low-latency-priority-queueing-system-with-built-in-support-1abf249ba95f) · Netflix · Sep 28, 2022
> **Concept:** 04-streaming-cdc-and-queues
> **Related sources used:** none
> **Access notes:** Full article text fetched successfully.
> **Reading time:** ~55 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: Netflix built **Timestone**, an in-house **high-throughput, low-latency priority queueing system**. It started as infrastructure for the media encoding platform **Cosmos**, and later became the priority queue engine for **Conductor** (workflow orchestration) and **BDP Scheduler** (data pipelines). Netflix says **millions of critical workflows** run through it daily.

📄 From the source: Timestone clients can:
- create queues
- enqueue messages with a user-defined **deadline/priority** plus metadata
- dequeue in **earliest-deadline-first (EDF)** order
- dequeue using **metadata filters** (and query depth using filters)

The distinguishing feature is **exclusive queues**:
- 📄 From the source: They let you mark work as **non-parallelizable** per key (e.g., per `project`) without consumer-side locking.
- 📄 From the source: The queue enforces “only one consumer per exclusivity value at a time.”

### Why Netflix needed it

📄 From the source: In 2018, while building the successor to **Reloaded** (a legacy media encoding system), Netflix needed queues between Cosmos subsystems (Figure 1): **Optimus** (API layer), **Plato** (forward-chaining workflow/rule engine), and **Stratum** (serverless compute).

📄 From the source: They had five core requirements:
1) **No double assignment**: a message must be assigned to only one worker at a time → pushes toward **queue-level linearizability** (eventual consistency + replication lag can waste expensive compute).  
2) **Non-parallelizable workloads**: while Plato is executing a workflow for a project, it must not dequeue another request for that same project → motivates exclusive queues.  
3) **Dequeue + depth queries with filters** on metadata key-value pairs.  
4) **Auto-create queues on ingestion.**  
5) **Make messages dequeueable within ~1 second** of ingestion.

Netflix says they built Timestone because they couldn’t find an off-the-shelf system that met all these constraints together.

### What they built (high level)

📄 From the source: Timestone is a **gRPC** service defined with **protocol buffers**. Its **system of record** is a durable **Redis cluster**.

📄 From the source: Every write to Redis (including **dequeue**, since it changes queue state) is **persisted to a transaction log** before Redis responds.

📄 From the source: Redis modeling:
- queue ordering: **sorted set** of message IDs by priority
- message + queue config: **hashes**
- per-queue structures live on one Redis shard using a **Redis hash tag** (shared prefix)
- payload is opaque, up to **32 KiB**
- most Redis interactions are **atomic Lua scripts**, leaving the system consistent “in the ACID sense”

📄 From the source: For observability and “query views,” they maintain two **best-effort** Elasticsearch indexes:
- “current” index: best-effort view of current state
- “historic” index: best-effort longitudinal history (time in state, errors)

📄 From the source: When Redis returns a write response, Timestone returns to the client and also emits an event to **Kafka**; **Flink** jobs consume events and update Elasticsearch. A per-message **version counter** orders events in the historic index; events are retained for a finite number of days.

### The production numbers Netflix shared

📄 From the source: The system is dequeue-heavy:
- **30K dequeue RPS** at **45 ms P99**
- **1.2K enqueue RPS** at **25 ms P99**
- **5K enqueue bursts** at **85 ms P99**
- **15B** messages enqueued since the beginning of the year, **400B** total dequeues, **10M** pending messages regularly
- expected usage to **double** the following year with more Reloaded migrations

### Key concepts Netflix defines

📄 From the source: A **message** has payload, integer priority, optional metadata (mandatory for exclusive queues), optional invisibility duration, and a finite number of dequeue **attempts**.

📄 From the source: **Priority** is an integer (lower = higher). Commonly it’s a Unix timestamp in ms, so the queue behaves like EDF by deadline. One Cosmos pipeline uses “mail” priority classes by shifting priorities by multiples of ~10 years; a studio tag like `DAY_OF_BROADCAST` can override defaults.

📄 From the source: Messages move through six states: **invisible**, **pending**, **running**, **completed**, **canceled**, **errored**. Dequeue leases a pending message for a **lease duration** (pending → running). Completing, canceling, or extending the lease moves/keeps it in running; missing the lease deadline makes it pending again and spends an attempt; attempts exhausted → errored. Terminal states are garbage-collected periodically.

📄 From the source: Queues have configs (type, defaults for lease/invisibility, attempts, and flags to temporarily block enqueue/dequeue). Producers can override defaults per message.

📄 From the source: Queue types:
- **simple**: regular EDF priority queue
- **exclusive**: created with an **exclusivity key** (e.g., `project`); messages must include that key, and at most one worker can hold a running message per exclusivity value at a time (so lower-priority work might run first if the higher-priority work is blocked by exclusivity, as in Figure 5).

### What Netflix said they were working on next

📄 From the source:
1) A dedicated **query service** with a distinct query model (more queue depth queries).  
2) **Queue sharding**, because today a queue and its contents must fit in one Redis shard (hot queues can grow when compute is scarce).  
3) Reducing dequeue-by-filter indexing cost: up to **4** metadata pairs and \(O(2^n)\) time/space today; move to **lexicographical ordering on sorted sets** to cut index count in half.

📄 From the source: The post ends with acknowledgements of contributors from the Cosmos team.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Timestone | Netflix’s in-house priority queueing system used by multiple workflow platforms. |
| Priority queue, EDF (earliest-deadline-first) | The queue removes work by priority; here, “earliest deadline” means the smallest integer priority dequeues first. |
| Deadline / priority value | App-defined integer; Netflix often uses Unix timestamps in milliseconds so priorities behave like deadlines. |
| Queue, queue configuration | A named container plus defaults like lease duration, invisibility duration, attempts, and queue type (simple/exclusive). |
| Message | Unit of work carrying payload, priority, metadata, attempts, and state. |
| Payload | Opaque bytes carried by a message; Netflix says up to 32 KiB. |
| Metadata, filter | Key-value pairs used for dequeue-by-filter and (for exclusive queues) to define non-parallelizable groups. |
| Enqueue, dequeue | Enqueue inserts a message; dequeue selects an eligible message and leases it, changing queue state. |
| Lease duration | Time-limited claim on a message while it is processed (running). |
| Invisibility duration (visibility timeout) | Delay window where a message exists but cannot be dequeued (invisible). |
| Attempts | Bounded retry budget; each lease-expiry without completion spends an attempt, then messages can become errored. |
| Message states: invisible, pending, running, completed, canceled, errored | The state machine controlling eligibility, leasing, retries, terminal outcomes, and GC. |
| Non-parallelizable workload | Work that must not run concurrently for a given key (e.g., per project). |
| Exclusive queue, exclusivity key/value | Queue contract: at most one running lease per metadata value (e.g., `project=foo`) at a time. |
| gRPC, Protocol Buffers | The RPC API stack Netflix uses to expose Timestone operations. |
| System of record | The authoritative durable data store whose state transitions define truth. |
| Redis cluster, shard | Redis is the system of record; a shard holds a subset of keys in Redis Cluster. |
| Redis hash tag, hash slot | Redis Cluster feature used to force related keys (a whole queue’s structures) onto the same shard. |
| Sorted set (Redis ZSET) | Ordered mapping (member → score), used to rank message IDs by priority. |
| Hash (Redis HASH) | Field map, used to store message fields and queue configs. |
| Lua script, atomic execution | Redis runs a script as one atomic operation, so multi-structure updates don’t interleave. |
| ACID (as used in the post) | Netflix uses this to mean scripts leave related Redis structures mutually consistent after a successful write. |
| Linearizable consistency | Strong consistency where each operation appears instantaneous and globally ordered; used to avoid double assignment. |
| Eventually consistent | Weaker consistency that can expose stale state across replicas; Netflix says it can waste expensive compute. |
| Idempotent operations | State-modifying calls can be retried safely without double-applying effects. |
| Transaction log (Redis write-ahead log) | Netflix says Redis persists writes to a log before acknowledging, increasing durability. |
| Secondary indexes | Derived data structures maintained for search/debugging rather than correctness-critical state. |
| Kafka → Flink → Elasticsearch | Event pipeline used to build best-effort “current” and “historic” indexes from Redis write responses. |
| Current index, historic index | “Current” is a best-effort snapshot view; “historic” tracks longitudinal transitions and durations. |
| Version counter | Per-message counter incremented on each write, used to order events in the historic index. |
| RPS, P99 latency | Load and tail-latency metrics Netflix reports for enqueue/dequeue performance. |
| Dequeue-by-filter | Selecting the earliest-deadline eligible message among those matching metadata constraints. |
| Lexicographical ordering (sorted sets) | Ordering approach Netflix plans to use to reduce index count for filtering. |
| \(O(2^n)\) indexing cost | Exponential time/space growth Netflix reports for filter indexing with \(n\) metadata pairs. |
| Hot queue, queue sharding | A hot queue can exceed a single shard’s capacity; sharding splits a logical queue across shards. |
| Cosmos, Reloaded | Cosmos is the media encoding platform; Reloaded is the legacy system being migrated. |
| Optimus, Plato, Stratum | Cosmos subsystems: API layer, forward-chaining workflow/rule engine, and serverless compute layer. |
| Conductor, BDP Scheduler | Other Netflix workflow/scheduling systems that Timestone backs, per the post. |
| Studio tag (`DAY_OF_BROADCAST`) | Example metadata that can override default priority behavior in one Netflix pipeline. |

## TL;DR (5 bullets max)

- **Timestone is a Redis-backed, gRPC priority queue** designed for extremely heavy dequeue workloads, with reported **30K dequeue RPS at 45 ms P99**. 📄
- **Queue-level linearizability matters** when “double-assigned work” is very expensive (media encoding fan-out). 📄
- **Exclusive queues** enforce “one consumer per exclusivity value” (e.g., `project=foo`) so some workflows can’t run in parallel, without consumer-side locks. 📄
- **Leasing + attempts + state machine** (invisible/pending/running/terminal) gives controlled retries and timeouts. 📄
- **Metadata filtering and observability** are powered by extra indexes (Kafka → Flink → Elasticsearch), and Netflix is evolving the design to reduce \(O(2^n)\) indexing cost. 📄

## 1. Prerequisites — concepts you need first

### Priority queues and earliest-deadline-first (EDF)
**What it is:** A priority queue removes the “most important” item first. In EDF, “importance” means “earliest deadline.”  
**Why it matters here:** Timestone dequeues in EDF order, and Netflix encodes “deadline” as an integer priority value.  
**How it works (tiny example):** Suppose three messages have priorities \(p\): `A:100`, `B:90`, `C:110` (lower is higher priority). EDF dequeues `B` first, then `A`, then `C`.

### Linearizability (and why eventually consistent queues can waste compute)
**What it is:** Linearizability means operations appear to happen atomically in real-time order, as if there’s one single timeline.  
**Why it matters here:** 📄 From the source: With replication lag, an eventually consistent queue could show the same message as available on two nodes, so two workers both “get” it. For expensive work, that’s unacceptable.  
**How it works (tiny example):** Worker A dequeues `msg_1` at time \(t\). Under linearizability, any later dequeue must “see” `msg_1` as already leased, so worker B cannot also lease it.

### Leasing / visibility timeouts (the “claim work, then renew/finish” pattern)
**What it is:** A lease is a time-limited claim on a job. If the worker fails to finish in time, the job becomes eligible again.  
**Why it matters here:** 📄 From the source: Timestone uses a lease duration on dequeue and moves messages through running/pending based on lease expiry and retries.  
**How it works (tiny example):** Dequeue `msg` with a 30s lease. If the worker crashes at 10s, the lease expires at 30s and the message returns to pending for another attempt.

### Redis data modeling: sorted sets, hashes, hash tags, and Lua scripts
**What it is:** Redis offers multiple structures. A sorted set orders members by score; a hash stores fields; hash tags force related keys onto the same shard; Lua scripts run atomically.  
**Why it matters here:** 📄 From the source: Timestone stores queue ordering in sorted sets, messages/configs in hashes, pins per-queue keys to one shard, and uses Lua scripts for atomic multi-structure updates.  
**How it works (tiny example):** Add `msgId` to `ZSET queue:order` with score=priority, and store message fields in `HASH msg:<id>`. Use a Lua script to update both or neither.

### Idempotency and retries in distributed APIs
**What it is:** Idempotent write operations are safe to retry: duplicates don’t create duplicate side effects.  
**Why it matters here:** 📄 From the source: All state-modifying API operations are idempotent (important because enqueue/dequeue/complete can be retried on network failure).  
**How it works (tiny example):** If a client times out after `complete(msg_1)`, retrying `complete(msg_1)` should keep the message completed, not move it again or error out.

### Streaming secondary indexes (Kafka → Flink → Elasticsearch)
**What it is:** A system writes authoritative state to a store, then emits events to build “derived views” (indexes) asynchronously.  
**Why it matters here:** 📄 From the source: Timestone returns Redis responses immediately and separately emits events so Flink jobs update Elasticsearch “current” and “historic” indexes.  
**How it works (tiny example):** Redis write returns “running,” Timestone emits event `{msgId, state=running, version=7}`, Flink applies it to Elasticsearch; late/out-of-order events are handled via versioning.

## 2. The problem

Netflix needed a queueing system for Cosmos and other workflow engines where “a job” is both expensive and deeply stateful.

- **Functional requirements (what it must do)**  
  - 📄 From the source: EDF dequeue based on user-defined deadline/priority.  
  - 📄 From the source: Dequeue and queue-depth queries with metadata filters.  
  - 📄 From the source: Auto-create queues on message ingestion.  
  - 📄 From the source: Make a message dequeueable within ~1 second of enqueue.  
  - 📄 From the source: Support non-parallelizable workloads natively (exclusive queues).

- **Non-functional requirements (how it must behave)**  
  - 📄 From the source: Prevent double assignment of expensive work, pushing toward queue-level linearizability.  
  - 📄 From the source: High throughput and low latency under dequeue-heavy traffic patterns.

### What was hard about this combination

🧠 Engineering knowledge: Many systems can do *some* of these well, but not all at once:

- Kafka-style logs excel at ordered durable streams but don’t naturally give per-message leasing semantics and “remove the earliest deadline job.”
- Typical distributed queues offer visibility timeouts, but not strict EDF priority at very high throughput with strong consistency.
- “Non-parallelizable per key” is usually implemented by consumer-side coordination (locks), which is operationally painful and error-prone.
- Metadata filtering can blow up indexing complexity (and Netflix explicitly calls out \(O(2^n)\) cost for their earlier approach).

## 3. The solution at a glance

```mermaid
flowchart LR
  C["Client (Cosmos, Conductor, BDP Scheduler)"] -->|"gRPC, protobuf"| S["Timestone service"]

  S -->|"Lua scripts (atomic ops)"| R["Redis cluster (system of record)"]
  R -->|"transaction log (durable write)"| L["Redis transaction log"]

  S -->|"emit events (async)"| K["Kafka (write-response events)"]
  K -->|"consume"| F1["Flink job: current index"]
  K -->|"consume"| F2["Flink job: historic index"]
  F1 --> E["Elasticsearch: current (best effort)"]
  F2 --> E2["Elasticsearch: historic (best effort)"]
```

In one sentence: **Timestone does correctness-critical queue state transitions atomically in Redis (via Lua scripts), and separately builds query/observability views asynchronously in Elasticsearch by streaming events through Kafka and Flink.** 📄

## 4. How it works — step by step

We’ll trace one running example end-to-end.

### Running example: “encode titles for a project” with exclusivity

💭 Assumption / hypothetical: A Cosmos workflow generates encoding tasks per title. The tasks must not run in parallel *per project* because Plato’s inference engine expects one active workflow per project at a time (the exact reason is in the source).

We create an **exclusive queue** with exclusivity key `project`, then enqueue messages for projects `foo` and `bar` with deadlines (priorities) and limited attempts.

#### Data we enqueue (concrete payload sketch)

```text
queue="encode_work" type=exclusive exclusivity_key="project"
msg_1 p=100 meta={project:"foo"} payload="encode title A" attempts=3
msg_2 p=90  meta={project:"foo"} payload="encode title B" attempts=3
msg_3 p=95  meta={project:"bar"} payload="encode title C" attempts=3
```

Lower priority value means earlier deadline / higher priority, so globally the EDF order would be `msg_2 (90)`, then `msg_3 (95)`, then `msg_1 (100)`.

### Numbered flow (enqueue → dequeue → complete/retry)

1. **Client enqueues** `msg_1`, `msg_2`, `msg_3` to queue `encode_work`. 📄  
2. **Timestone atomically writes** message records + queue ordering structures into Redis using a Lua script. 📄  
3. **Messages become pending** (immediately, or after invisibility elapses) and are eligible for dequeue. 📄  
4. **Worker_1 dequeues** with a lease duration (say 30s). The message transitions to running. 📄  
5. **Worker_2 dequeues** concurrently. Because the queue is exclusive and `project=foo` is already leased by Worker_1, Worker_2 must not receive another `project=foo` message. 📄  
6. **Worker completes** within the lease window, transitioning running → completed. 📄  
7. **If a worker fails** to complete or extend the lease, the message becomes pending again, consuming an attempt; once attempts hit 0, it transitions to errored. 📄 (Separately, best-effort indexing + periodic GC happen in the background. 📄)

### Sequence diagram: exclusive dequeue behavior

```mermaid
sequenceDiagram
  participant P1 as Producer
  participant W1 as Worker_1
  participant W2 as Worker_2
  participant T as Timestone
  participant R as Redis

  P1->>T: Enqueue msg_2 (project=foo, priority=90)
  T->>R: Lua script, write msg and queue order
  T->>P1: Enqueue OK

  W1->>T: Dequeue (lease=30s)
  T->>R: Lua script, pick eligible EDF msg
  R->>T: msg_2 leased to W1, state=running
  T->>W1: msg_2

  W2->>T: Dequeue (lease=30s)
  T->>R: Lua script, pick eligible EDF msg
  R->>T: msg_3 (project=bar) leased, msg_1 blocked by exclusivity foo
  T->>W2: msg_3

  W1->>T: Complete msg_2
  T->>R: Lua script, state running->completed
  T->>W1: Complete OK
```

## 5. Deep dive — internals

### 5.1 API surface: queues, enqueue, dequeue, complete, extend, cancel

In simple terms: Timestone is a gRPC queue service where every operation is scoped to a queue, and state changes are idempotent. 📄

| Operation (conceptual) | What it does | Why it matters |
|---|---|---|
| CreateQueue | Create a queue config (simple/exclusive, defaults) | Lets apps pick simple vs exclusive semantics. |
| Enqueue | Insert message with priority, metadata, payload, invisibility | Feeds the EDF-ordered queue; invisibility enables delay scheduling. |
| Dequeue | Atomically select a message and lease it | The core correctness-critical path (avoid double assignment). |
| Complete | Mark running work as done | Stops retries and allows GC. |
| ExtendLease | Keep control beyond initial lease | Prevents premature retry on long-running work. |
| Cancel | Stop work that’s no longer needed | Avoids wasted compute and provides a terminal state. |

📄 From the source: All API operations are queue-scoped, and all state-modifying ones are idempotent.

### 5.2 Redis as the system of record (and why Lua scripts matter)

In simple terms: Redis holds the authoritative queue state, and Lua scripts update all related keys atomically so the queue never “half updates.” 📄

📄 From the source: Each queue uses:

- a **sorted set** to order message IDs by priority
- **hashes** to store message contents and queue configuration

🧠 Engineering knowledge: Without atomic multi-key updates, a crash between “add ID to ZSET” and “write message hash” could create dangling IDs, missing messages, or inconsistencies that break dequeue correctness.

#### Worked example: atomic update for enqueue

💭 Assumption / hypothetical: A single Lua script can (a) validate/auto-create the queue, (b) write the message hash, (c) add the message ID to either `pending` (scored by priority) or `invisible` (scored by wakeup time), and (d) bump a version counter. Because Redis runs the script atomically, either all of these happen or none of them.

### 5.3 Data locality with Redis hash tags (why “queue lives on one shard”)

In simple terms: Timestone forces all keys for a queue onto one Redis shard so atomic scripts can touch all of them without cross-shard transactions. 📄

📄 From the source: “All data structures related to a queue … are placed in the same Redis shard” by sharing a common prefix that is codified as a Redis hash tag.

#### Worked example: hash tags pin a queue’s keys to one shard

🧠 Engineering knowledge: In Redis Cluster, if a key contains a substring in braces (like `{encode_work}`), **only that substring is hashed** to choose the hash slot. So different keys that share the same `{...}` land on the same shard.

```text
Queue name: encode_work
Hash tag:   {encode_work}

queue:{encode_work}:pending        (ZSET of pending msg IDs scored by priority)
queue:{encode_work}:running        (ZSET or structure tracking leased messages)
msg:{encode_work}:msg_123          (HASH storing payload, metadata, state, attempts)
cfg:{encode_work}                  (HASH storing queue configuration)
idx:{encode_work}:meta:project=foo (secondary structure for dequeue-by-filter)
```

```mermaid
flowchart LR
  K1["queue:{encode_work}:pending"] --> H["hash slot = hash(encode_work)"]
  K2["msg:{encode_work}:msg_123"] --> H
  K3["idx:{encode_work}:meta:project=foo"] --> H
  H --> S["one Redis shard"]
```

🧠 Engineering knowledge: In Redis Cluster, multi-key operations (including Lua scripts) only work atomically if all keys map to the same hash slot. Hash tags are the standard way to enforce that.

Tradeoff (important later): 📄 From the source: This design means a queue cannot exceed one shard’s capacity, motivating future **queue sharding** work.

### 5.4 Message state machine and background processes

In simple terms: Messages move between invisible/pending/running and then into terminal states, via worker calls and periodic background transitions. 📄

#### State transitions (recreated from the blog)

```mermaid
flowchart TD
  I["invisible"] -->|"invisibility window elapses"| P["pending"]
  P -->|"dequeue (lease)"| R["running"]
  R -->|"complete"| C["completed"]
  R -->|"cancel"| X["canceled"]
  R -->|"lease expires"| P
  P -->|"no attempts left"| E["errored"]
  R -->|"no attempts left after expiry"| E
```

📄 From the source: A message can be enqueued as invisible or pending. Dequeue moves pending → running. Lease expiry without completion returns it to pending and spends an attempt. If attempts are exhausted, the message moves to errored. Terminal states are garbage-collected periodically.

🧠 Engineering knowledge: The “lease expiry returns to pending” step is the queue’s built-in failure detector. It converts process crashes and timeouts into controlled retries.

### 5.5 Exclusive queues: non-parallelizable work without worker coordination

In simple terms: Exclusive queues ensure that, for a chosen metadata key (like `project`), only one worker can hold a running message for each value at a time. 📄

📄 From the source: An exclusive queue is created with an exclusivity key (e.g., `project`). Messages must include that key. If one message with `project=foo` is running, other messages with `project=foo` are not dequeueable.

#### Recreated behavior (Figure 5 idea)

```text
Queue: exclusive by key "project"

Pending:
  msg_1 priority=100 metadata {project=foo}
  msg_2 priority= 90 metadata {project=foo}
  msg_3 priority= 95 metadata {project=bar}

Worker_1 dequeues => msg_2 (project=foo) becomes running
Worker_2 dequeues => msg_3 (project=bar) becomes running

msg_1 (project=foo) stays blocked, even though it is next in EDF after msg_3,
because project=foo is already leased.
```

💭 Assumption / hypothetical (one possible implementation): In Redis, a dequeue script can:
scan EDF candidates and skip any whose `exclusivity_value` is currently leased (e.g., tracked in a per-queue set), then lease the first eligible candidate and mark its value leased until completion/lease-expiry.

Labeling note: Netflix did not publish the exact key layout or algorithm; the above is a plausible pattern consistent with the stated contract.

### 5.6 Dequeue-by-filter and why the indexing cost can explode

In simple terms: If you want “earliest deadline among messages matching metadata constraints,” you need extra indexing beyond a single EDF sorted set. Netflix built secondary structures to do this, and it can get expensive as metadata keys increase. 📄

📄 From the source: Messages can have up to **4 key-value pairs**, and they use them to populate secondary indexes to support dequeue-by-filter.  
📄 From the source: This is \(O(2^n)\) in time and space (exponential in number of keys \(n\)).

🧠 Engineering knowledge: The exponential factor appears when you precompute indexes for every combination of metadata keys (e.g., by storing a sorted set for `{k1}`, `{k2}`, `{k1,k2}`, etc.). Each message must be inserted into multiple indexes, and each index consumes memory.

📄 From the source: Netflix plans to switch to **lexicographical ordering on sorted sets** to cut index count in half and handle metadata more cost-efficiently.

### 5.7 Observability and query views via Elasticsearch (“current” and “historic”)

In simple terms: Redis is authoritative, but Elasticsearch provides searchable best-effort views for debugging and metrics. 📄

📄 From the source: For each Redis write response, Timestone concurrently:

1) returns to the client  
2) emits an event to Kafka

Then:

- 📄 From the source: Flink job #1 updates Elasticsearch “current” index (best-effort current state)
- 📄 From the source: Flink job #2 updates Elasticsearch “historic” index (best-effort history of transitions)

#### Why versioning is needed (worked example)

Suppose a message has events:

```text
v=7 running
v=8 completed
```

If Kafka delivers `v=8` before `v=7` to the historic indexer (retries, partitions, etc.), the system uses the **version counter** to order them so the history is consistent. 📄

## 6. Scaling & performance math

We’ll do back-of-envelope calculations using Netflix’s reported numbers, clearly marking assumptions.

### 6.1 What “30K dequeue RPS” implies for the hot path

📄 From the source: 30K dequeue requests/sec, P99 45 ms.

💭 Assumption / hypothetical: If average dequeue latency is ~10–15 ms (P99 is 45 ms), then at 30K RPS the service is sustaining significant concurrency:

Using \(L=\lambda W\) with \(\lambda=30{,}000\ \text{req/s}\) and \(W=0.015\ \text{s}\), we get \(L \approx 450\) in-flight dequeue requests on average.
That concurrency must be absorbed by the gRPC server runtime, Redis connections, and (most importantly) Redis-side script execution; the usual limiter is **single-threaded Redis Lua script throughput per shard**, so keeping scripts short and shard-local is crucial. 🧠

### 6.2 Writes vs reads: why dequeue dominates

📄 From the source: enqueue is 1.2K RPS (25 ms P99), but dequeues are 30K RPS (45 ms P99).

🧠 Engineering knowledge: In leasing systems, a dequeue is effectively a write:
it changes message state (pending → running), records lease metadata, and may update multiple indexes/sets. So the system is write-heavy at Redis even if it “feels like reading work.”

### 6.3 Storage pressure from 10M pending messages and 32 KiB payloads

📄 From the source: pending messages regularly reach 10M; payload up to 32 KiB.

💭 Assumption / hypothetical: If the average payload were only 2 KiB (not stated), then payload bytes at 10M pending would be ~20 GiB, before Redis overhead, metadata, hashes, indexes, and replicas. If average payload were 10 KiB, that’s ~100 GiB. This illustrates why:
payload caps matter, index amplification (like \(O(2^n)\)) can dominate memory, and “one queue on one shard” can saturate a node. We can’t compute Netflix’s real memory usage without their payload distribution and Redis config (so treat this as illustrative only).

### 6.4 Why dequeue-by-filter indexing can dominate cost

📄 From the source: With up to 4 metadata key-value pairs, a design that indexes every combination has \(O(2^n)\) index growth.

If \(n=4\), then \(2^n = 16\). That means **each message could be inserted into up to 16 different indexes** (worst case), multiplying write work and memory.

📄 From the source: Netflix is addressing this by moving to lexicographical ordering on sorted sets to cut index count by half.

### 6.5 What changes at 10x / 100x scale (qualitatively)

- **10x scale**: shard CPU, memory, and background work (GC, invisibility/lease expirations) become the bottlenecks; **queue sharding** and less expensive scripts/indexing become mandatory. 🧠/📄  
- **100x scale**: you likely need multi-shard queue partitions plus tighter limits on message sizes and metadata indexing. 📄/🧠

## 7. Design decisions & alternatives

### Why Redis + Lua + per-queue shard locality?

📄 From the source: Netflix uses Redis as durable system of record, Lua scripts for atomic state transitions, and hash tags to place all per-queue structures on one shard.

🧠 Engineering knowledge: This is a pragmatic way to get:

- atomic multi-key updates (Lua)
- predictable low-latency operations (in-memory)
- strong per-queue consistency without building a custom consensus layer

### Alternatives comparison (high level)

| Option | What it’s good at | What breaks vs Timestone’s needs |
|---|---|---|
| Kafka-style log | High throughput append, replay, consumer groups | Not a native EDF priority queue; leasing semantics and “remove earliest deadline” are non-trivial. |
| SQS / managed queues | Visibility timeouts, durability, simplicity | Strong EDF ordering + filter-based dequeue + per-key exclusivity are not typical guarantees. |
| RabbitMQ / AMQP | Flexible routing, work queues | Strict linearizability + EDF priority at Netflix scale can be hard; consumer-side coordination for exclusivity is common. |
| Redis lists / basic queues | Low latency, simple | Doesn’t natively handle EDF + filters + exclusivity + state machine without substantial custom logic. |
| DB-backed queue (SQL) | Transactions and strong consistency | High throughput / low tail latency at 30K dequeue RPS can be challenging; indexing for filters may be expensive. |

### When to choose an “exclusive queue” design

Choose it when:

- your correctness requires “at most one running job per key” (e.g., `project`, `account`, `tenant`)  
- consumer coordination is brittle (many workers, failures, multiple languages/teams)

Avoid it when:

- you can enforce mutual exclusion inside the worker using a partitioning strategy (e.g., consistent hashing by key)  
- you need maximum throughput and keys are extremely skewed (exclusive semantics can reduce parallelism)

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Worker crashes while processing | Lease expires (timer/background process) 📄 | Message retries; an attempt is spent 📄 | Message returns to pending; worker fleet picks it up | Choose appropriate lease durations; extend leases for long tasks 📄 |
| Worker is slow (near lease expiry) | Client observes nearing lease deadline | Risk of duplicate work if lease expires and another worker dequeues | Extend lease call 📄 | Instrument and auto-extend; set lease to match p99 work time 🧠 |
| Redis shard overloaded (hot queue) | Increased Redis latency, timeouts | Dequeue latency spikes; missed SLAs; backlog grows | Reduce load, add capacity, mitigate hot partitions | 📄 Queue sharding (future work); load shedding; limit message size 🧠 |
| Network timeout causes client retry | Client retry logic triggers | Without idempotency, could double-enqueue or double-complete | 📄 Operations are idempotent; safe retries | Use request IDs / idempotency keys (typical) 🧠 |
| Consumer forgets to complete | Lease expires; attempts decrement 📄 | Extra retries; possible waste | Eventually errored if attempts exhausted 📄 | Enforce completion in SDK; alert on high retry/attempt spend 🧠 |
| Elasticsearch index lags behind | Monitoring of event lag/consumer lag | “Current” view stale; “historic” incomplete | Catch up consumers; reprocess from Kafka | Treat ES as best-effort, not source of truth 📄 |
| Out-of-order events to historic index | Version gaps detected | Wrong timeline if not handled | 📄 Use per-message version counter to order | Ensure idempotent index updates by version 🧠 |
| Message stuck invisible | Invisibility window too long or bug | Starvation (not processed) | Adjust invisibility; inspect historic index | Validate configs; alert on old invisible messages 🧠 |

## 9. Critical evaluation

### Strengths

- **Correctness-first dequeue:** 📄 queue-level linearizability prevents double assignment of expensive work.  
- **Exclusive queues reduce consumer complexity:** 📄 “non-parallelizable per key” without consumer-side locking.  
- **Atomic state updates via Redis Lua scripts:** 📄 consistent multi-structure updates.  
- **Operational debuggability:** 📄 historic index supports tracing time-in-state and processing errors.

### Weaknesses / hidden costs

- **One queue per shard is a scaling ceiling:** 📄 hot queues can saturate a shard; sharding is non-trivial.  
- **Index amplification for filter-based dequeue:** 📄 \(O(2^n)\) can be a major cost driver.  
- **Exclusive queues can reduce parallelism:** if many tasks share a small set of exclusivity values, throughput drops (head-of-line blocking). 🧠  
- **Best-effort secondary indexes:** 📄 ES views are not authoritative; operational tooling must respect that.

### Improvements / questions a Staff engineer would ask

- How is exclusivity enforced under lease expiration and worker retries (race conditions)?  
- How are “blocked-by-exclusivity” queues prevented from starvation (e.g., if EDF messages are mostly blocked, do you scan deep)?  
- What is the cost of dequeue scanning (especially with exclusivity + filters) as queue depth grows?  
- How is backpressure applied when pending reaches 10M and compute is scarce?

Some of these are explicitly in Netflix’s future work (query service, sharding, index redesign). 📄

## 10. Interview angle (Staff / Principal)

### How to present this design in an interview

Frame it as: “We needed a priority queue that is both **strongly consistent** and supports **per-key non-parallelism**, plus **leases** and **filtering** at Netflix scale. We used Redis + atomic scripts for the source of truth, and event-driven secondary indexes for observability and query.”

### Follow-up questions (with model answers)

1) **Why is dequeue treated as a write?**  
<details><summary>Answer</summary>
Because dequeue changes shared state: it assigns a lease, transitions pending → running, updates per-queue ordering/indexes, and must be linearizable to prevent double assignment. Timestone explicitly counts dequeue as a write in the system-of-record path. 📄
</details>

2) **How does an exclusive queue avoid consumer-side locking?**  
<details><summary>Answer</summary>
The exclusivity rule (“one consumer per exclusivity value at a time”) is enforced by the queue during dequeue selection. Consumers just call dequeue; they don’t coordinate. Netflix calls this out as a defining feature of exclusive queues. 📄
</details>

3) **What are the core data structures in Redis?**  
<details><summary>Answer</summary>
Per Netflix: sorted sets order message IDs by priority, hashes store messages and queue configs, and additional in-memory secondary index structures support dequeue-by-filter. All per-queue structures share a hash tag so they live on one shard. 📄
</details>

4) **How do retries work safely when workers crash?**  
<details><summary>Answer</summary>
Workers get messages with a lease duration. If they don’t complete or extend in time, the lease expires and the message becomes pending again; an attempt is spent. When attempts run out, it transitions to errored. Terminal states are garbage-collected periodically. 📄
</details>

### Common mistakes

- Treating dequeue as a “read” and relaxing consistency (leads to double assignment).  
- Ignoring tail latency at high RPS (P99 dominates user experience).  
- Pushing “non-parallelizable per key” to consumers (leads to subtle locking bugs and deadlocks).  
- Forgetting that secondary indexes are best-effort and can lag.

## 11. Key insights & reusable patterns

- **Lease-based queues** turn worker failures into controlled retries with bounded attempts.  
- **Strong consistency at the queue boundary** can be a direct cost optimization when work is expensive.  
- **“Non-parallelizable per key”** is often better expressed as a queue contract (exclusive queues) than ad-hoc locks in workers.  
- **Split truth from views**: authoritative state in Redis, derived query/observability views in Elasticsearch via Kafka/Flink.  
- **Index amplification is real**: metadata filtering can dominate compute/memory unless carefully designed.

## 12. Common misconceptions

- “A priority queue is just a sorted list.”  
  - Not at this scale; you need atomic state transitions, leasing, retries, and filter selection under heavy concurrency.
- “Dequeue can be eventually consistent if workers dedupe.”  
  - 📄 From the source: Netflix explicitly wants linearizable consistency to avoid wasting expensive compute.
- “Exclusive queues are the same as FIFO per key.”  
  - Exclusive queues enforce “one running per key,” but still prioritize globally by EDF among *eligible* messages.

## 13. Revision cheat sheet

- **Priority:** integer, lower = higher priority; often Unix ms timestamps (EDF). 📄  
- **States:** invisible → pending → running → terminal (completed/canceled/errored). 📄  
- **Lease:** dequeue grants time-limited ownership; expiry triggers retry and spends an attempt. 📄  
- **Exclusive queue:** queue-level contract, one running message per exclusivity value at a time. 📄  
- **Storage:** Redis sorted sets + hashes; per-queue keys pinned to one shard via hash tags; Lua scripts for atomic ops. 📄  
- **Observability:** events → Kafka → Flink → Elasticsearch current/historic best-effort indexes. 📄  
- **Pain points:** hot queues on one shard; \(O(2^n)\) filter indexing; future work includes sharding and query service. 📄

## 14. Self-test questions
1) Why does Netflix say they need linearizable consistency at the queue level?  
<details><summary>Answer</summary>
Because double-assigned work wastes expensive compute due to replication lag in eventually consistent solutions; they want each message assigned to only one worker at a time. 📄
</details>
2) What problem do exclusive queues solve in Cosmos?  
<details><summary>Answer</summary>
They prevent non-parallelizable work (e.g., per-project workflow evaluation in Plato) from being dequeued concurrently, avoiding incorrect workflow state transitions. 📄
</details>
3) What Redis structures does Timestone use to store a queue and its messages?  
<details><summary>Answer</summary>
A sorted set ranks message IDs by priority, and hashes store messages and queue configurations. 📄
</details>
4) What happens when a lease expires and the worker didn’t complete?  
<details><summary>Answer</summary>
The message becomes dequeueable again (returns to pending) and an attempt is spent; if attempts are exhausted, it moves to errored. 📄
</details>
5) Where does the \(O(2^n)\) metadata indexing cost come from?  
<details><summary>Answer</summary>
Netflix says dequeue-by-filter indexing is exponential in number of metadata key-value pairs; a typical cause is maintaining indexes for combinations of keys, which multiplies per-message write and memory costs. 📄/🧠
</details>

6) What are Netflix’s three “next” projects for Timestone?  
<details><summary>Answer</summary>
A dedicated query service with a distinct query model, queue sharding to support arbitrarily large queues, and a new metadata/indexing approach using lexicographical ordering on sorted sets to reduce index count and cost. 📄
</details>
## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Introduction | Timestone is a high-throughput, low-latency priority queue built for Cosmos; now used by Conductor and BDP Scheduler; millions of workflows daily | 📰 intro; TL;DR |
| Introduction | Clients create queues, enqueue with deadlines/metadata, dequeue EDF, and can filter by metadata | 📰 intro; §4; §5.1 |
| Introduction | Exclusive queues support non-parallelizable workloads without consumer locking | 📰 intro; §4; §5.5 |
| Why Timestone + Figure 1 | Cosmos has Optimus (API), Plato (workflow/rule engine), Stratum (serverless compute); Timestone sits between them | 📰 “Why they needed…”; Keywords (Cosmos/Optimus/Plato/Stratum) |
| Requirement 1 | Message can only be assigned to one worker at a time; replication lag makes eventual consistency unacceptable; want linearizability | 📰 requirement list; §1 (linearizability); §2 |
| Requirement 2 | Need non-parallelizable work because Plato polls queues; per-project parallelism breaks inference/state | 📰 requirement list; §4 running example; §5.5 |
| Requirement 3 | Dequeue and queue depth querying using metadata filters | 📰 requirement list; §5.6; §6.4 |
| Requirement 4 | Auto-create queue on message ingestion | 📰 requirement list; §5.2 (enqueue script example mentions auto-create as hypothetical) |
| Requirement 5 | Make message dequeueable within a second of ingestion | 📰 requirement list |
| System Architecture overview + Figure 2 | gRPC service; Redis system of record; events to Kafka; Flink jobs update Elasticsearch indexes | 📰 architecture; §3 diagram; §5.7 |
| System of record | Redis persists every write to a transaction log before responding | 📰 architecture; §3; §5.2 |
| System of record | Queue=sorted set by priority; messages/config=hashes; all per-queue structures on same shard via hash tag; payload up to 32 KiB | 📰 architecture; Keywords (Redis structures); §5.2–§5.3; §6.3 |
| System of record | Almost all interactions are Lua scripts; scripts are atomic and keep ACID-like consistency | 📰 architecture; Keywords; §5.2 |
| Secondary indexes | Two ES indexes (current, historic) built from Kafka events via Flink; historic orders events via per-message version counter; finite retention | 📰 architecture; §5.7; Keywords (version counter) |
| Current Usage | 30K dequeue RPS (45ms P99); 1.2K enqueue RPS (25ms P99); 5K bursts (85ms P99); 15B enqueued YTD; 400B dequeues; 10M pending; expected to double | 📰 performance numbers; §6 |
| Message concept | Message includes payload, priority, metadata, invisibility; finite attempts | 📰 key concepts; Keywords; §4 running example |
| Priority concept + Figure 3 | Priority is integer; lower is higher; often Unix ms timestamps; apps define classes; studio tag `DAY_OF_BROADCAST` can override | 📰 priority section; Keywords (studio tag); §1 EDF |
| Message states + Figure 4 | Six states and transitions; dequeue lease; complete/extend/cancel; lease expiry consumes attempt; terminal GC | 📰 message states; §5.4 diagram; §8 failures |
| Queues concept | Queue config includes type, lease/invisibility defaults, attempts, block flags; producer can override per message | 📰 queues; §5.1 table; Keywords |
| Exclusive queues + Figure 5 | Exclusive queue uses exclusivity key; messages must carry it; at most one consumer per exclusivity value, blocking other same-value messages | 📰 exclusive queues; §4 sequence; §5.5 recreated behavior |
| What We Are Working On (1) | Building a dedicated query service with a distinct query model | 📰 “What they were working on”; §9 questions |
| What We Are Working On (2) | Queue sharding to support arbitrarily large queues; hot queues can get big when compute scarce | 📰 “What they were working on”; §6.5; §7 alternatives |
| What We Are Working On (3) | Filter indexing is \(O(2^n)\); move to lexicographical ordering on sorted sets to cut indexes by half | 📰 “What they were working on”; §5.6; §6.4 |
## References
- Netflix Tech Blog: [Timestone: Netflix’s High-Throughput, Low-Latency Priority Queueing System with Built-in Support for Non-Parallelizable Workloads](https://netflixtechblog.com/timestone-netflixs-high-throughput-low-latency-priority-queueing-system-with-built-in-support-1abf249ba95f)
