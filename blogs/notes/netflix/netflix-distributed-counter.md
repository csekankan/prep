# Netflix’s Distributed Counter Abstraction — Explained

> **Source:** [Introducing Netflix’s TimeSeries Data Abstraction Layer](https://netflixtechblog.com/introducing-netflix-timeseries-data-abstraction-layer-31552f6326f8) · Netflix · Oct 8, 2024; [Netflix’s Distributed Counter Abstraction](https://netflixtechblog.com/netflixs-distributed-counter-abstraction-8d0c45eb66b2) · Netflix · Nov 12, 2024
> **Concept:** 05-databases-storage-and-caching
> **Related sources used:** none
> **Access notes:** Full text for both parts was accessible. Most diagrams in the original posts were images; I recreated them as Mermaid/ASCII here. The posts tease “Part 3” (Graph Abstraction), but it was not available from the sources above at the time of writing this note.
> **Reading time:** ~55 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

### 📰 Part 1 — TimeSeries Abstraction (the foundation)

📄 From the source: Netflix has many “temporal event data” workloads (user interactions like plays/searches, asset impressions, microservice tracing, etc.) that generate huge volumes of immutable events. They want to ingest up to **10M writes/sec**, store **petabytes**, and still serve primary-key reads in **low double-digit milliseconds**—globally, with configurable consistency, retention, and tenant isolation.

📄 From the source: They built a **TimeSeries Data Abstraction Layer** (not a generic TSDB for metrics—that’s handled by Netflix Atlas). The abstraction exposes a small set of APIs for writing and querying immutable events:

- Writes: `WriteEventRecords` (fire-and-forget) and `WriteEventRecordsSync` (returns a **durability ack**).
- Reads: `ReadEventRecords` (fast primary-key reads, sorted by time), plus `SearchEventRecords` and `AggregateEventRecords` (eventual consistency allowed, can be slower).

📄 From the source: Their data model is hierarchical:

- **Event item**: a key/value pair (e.g., `device_type=ios`).
- **Event**: a set of event items at an `event_time` and an `event_id`.
- **Time series ID**: a stream of immutable events for a logical entity (e.g., `device_id`).
- **Namespace**: a dataset that groups many time series IDs; configuration happens at this level.

📄 From the source: Under the hood, the primary durable store is typically **Apache Cassandra**; an optional index store is typically **Elasticsearch** for searches/aggregations. But the abstraction is designed around **storage API contracts**, so the backend is pluggable.

📄 From the source: Cassandra storage is shaped around three core ideas to avoid wide partitions and keep reads fast:

- **Time slices** map to **tables** (e.g., table per N days). Retention is done by dropping whole tables instead of per-row TTL (to avoid tombstones).
- **Time buckets** split each slice into smaller partitions to make range reads targetable.
- **Event buckets** further split hot bursts to avoid overwhelming a single partition.

📄 From the source: TimeSeries also bakes in operational design principles: **idempotency** keys (so clients can retry/hedge safely), **SLO-based hedging**, **partial returns** when latency matters more than completeness, **adaptive pagination** (tuning scatter/gather fanout based on density), a configurable **accept limit** that bounds how far back writes can go (creating an “immutable” historical window), and **buffering writes** in in-memory queues for workloads that can tolerate some loss.

📄 From the source: They observed big tail-latency wins moving to **JDK 21 + ZGC**, reporting an **86%** reduction in tail latency for their in-memory queue workloads.

📄 From the source: At peak, TimeSeries was processing **~15 million events/sec globally** across datasets.

### 📰 Part 2 — Distributed Counter Abstraction (built on TimeSeries)

📄 From the source: Netflix has many counting needs (millions of user interactions, feature impressions, A/B test facets). They split requirements into two categories:

- **Best-effort**: ultra-low latency and low cost, approximate and not necessarily durable/consistent.
- **Eventually consistent**: durable and accurate (within a small lag), global availability; willing to pay more and accept slight staleness.

📄 From the source: They built a **Distributed Counter Abstraction** on top of TimeSeries. It’s highly configurable per **namespace** via the same Data Gateway Control Plane used for their other abstractions. Clients use a simple API (similar to Java `AtomicInteger`) without knowing the storage/aggregation strategy:

- `AddCount` / `AddAndGetCount` with a `delta` (positive or negative), optionally using an **idempotency token** for safe retries/hedging.
- `GetCount` to read the count.
- `ClearCount` to reset to 0 (also can be idempotent).

📄 From the source: They support three counter “types”:

1. **Best-effort regional counter**: implemented using **EVCache** (Netflix’s Memcached-based cache). It’s extremely fast and cheap in a single region, but has no strong consistency, no cross-region replication for increments, and no built-in idempotency (unsafe to retry/hedge).
2. **Eventually consistent global counter**: durable, globally available counts built using an **event log of individual increments** stored in TimeSeries plus a background **rollup** pipeline that continuously aggregates events into a checkpointed “rollup value.”
3. **Experimental accurate global counter**: like “eventual,” but computes a “delta since last rollup” in real time at read time, trading extra read work for a fresher count.

📄 From the source: Before describing their final design, they walk through common counter designs and why they fall short at Netflix scale:

- **One row per counter**: heavy write contention and no native idempotency.
- **Per-instance in-memory aggregation**: less contention, but data loss on crashes and hard-to-define reset semantics; idempotency requires sticky routing/leader election.
- **Durable queue (e.g., Kafka)**: prevents data loss and helps idempotency/resets, but can introduce staleness/backlog and requires partition rebalancing; also makes auditing/recounting hard if you pre-aggregate too early.
- **Event log of individual increments**: supports idempotency, auditability, recounting—but can hurt read latency and storage if you don’t also roll up.

📄 From the source: Netflix’s solution combines “event log” + “queue-driven rollups” + “sliding immutable windows” + “bucketing” to keep both reads and costs under control:

- Every `AddCount`/`ClearCount` writes a durable event into TimeSeries (idempotent by `(event_time, event_id, event_item_key)` semantics) and updates a **last-write timestamp** in a rollup table.
- Reads return a cached/checkpointed **last rollup count** quickly (accepting a small lag), and also trigger rollup work as self-healing.
- A pool of **rollup servers** receives lightweight rollup events (just “this counter was touched”), coalesces duplicates, batches work, and queries TimeSeries over a safe **immutable window** (lagging behind “now” by seconds) to compute and persist new rollups.

📄 From the source: At the time of writing, the Counter service processed **~75K count requests/sec globally**, with **single-digit millisecond** latencies for endpoints.

📄 From the source: Future work focuses on cross-region issues (missed events) and making rollups more reliable (durable rollup events / better stale-count detection).

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| TimeSeries Abstraction | Netflix’s service abstraction for ingesting and querying immutable temporal event data with low-ms reads and configurable storage/backends. |
| Distributed Counter Abstraction | Netflix’s counting service built on top of TimeSeries, offering multiple counter “types” via a simple API. |
| Abstraction (data abstraction layer) | A service layer that hides storage details behind APIs and control-plane configuration, so clients don’t couple to Cassandra/ES directly. |
| Namespace | A logical dataset within an abstraction, configured independently (retention, counter type, partitioning, etc.). |
| Time series ID (`timeSeriesId`) | The entity key whose events are grouped together (e.g., `profile100`); events are appended immutably. |
| Event item | A single key/value attribute inside an event (e.g., `deviceType=ios`). |
| Event | A timestamped (`eventTime`) record with an ID (`eventId`) containing one or more event items. |
| Immutable event | An event that is only appended, not updated in place; immutability enables caching/compaction strategies. |
| Durability acknowledgement | A server response indicating the write is safely persisted (used by `WriteEventRecordsSync`). |
| Cassandra | The primary durable store used in Netflix’s examples; optimized for high write throughput and partitioned reads. |
| Wide partition | A Cassandra partition that accumulates many rows; can make range reads slow and compactions expensive. |
| Time slice | A time-range shard that maps to a Cassandra table, used for retention by dropping tables instead of TTL tombstones. |
| Tombstone | A Cassandra deletion marker created by TTL/DELETE; too many tombstones degrade reads and compactions. |
| Time bucket | A partitioning dimension within a slice that breaks time ranges into smaller queryable chunks. |
| Event bucket | A further partitioning dimension to spread bursty writes and avoid hot partitions. |
| Scatter-gather read | Reading multiple partitions in parallel and merging results, used when queries span many buckets. |
| Clustering key | Cassandra key that defines on-disk sort order within a partition; used to read newest-first efficiently. |
| Elasticsearch | Optional index store in TimeSeries used for search and aggregation by non-primary-key attributes. |
| Storage API contract | An interface boundary allowing TimeSeries/Counter to swap underlying storage implementations. |
| Control plane | The system that stores and distributes namespace configuration, provisioning and deployment settings. |
| Data plane | The serving layer that executes reads/writes using the current control-plane configuration. |
| Data Gateway Platform | Netflix platform that shards/configures/deploys these abstractions globally; hosts the control plane. |
| Consistency scope/target | A configurable policy describing where reads/writes must be consistent (local vs global, eventual vs stronger). |
| Idempotency | A property where retrying the same logical request doesn’t change the final result. |
| Idempotency token | Client-provided token + generation time used by Counter writes to support safe retries/hedging when supported. |
| Hedging | Sending duplicate requests after an SLO threshold to reduce tail latency; only safe with idempotent mutations. |
| SLO (Service Level Objective) | A latency/availability target used to decide hedging timeouts and partial returns. |
| Partial return | Returning incomplete data when latency is more important than completeness (useful for time-sensitive reads). |
| Accept limit (`acceptLimit`) | A time boundary limiting how far back writes can go, creating an “immutable” window for safe rollups. |
| EVCache | Netflix’s distributed caching system built on Memcached; used for low-latency counters and caches. |
| Memcached | An in-memory key/value cache; EVCache is Netflix’s managed distributed version. |
| Best-effort counter | A counter mode optimized for speed/cost; approximate, region-scoped, and not necessarily durable/idempotent. |
| Eventually consistent counter | A counter mode that converges to the accurate value after a small lag; durable and globally readable. |
| Accurate counter (experimental) | A counter mode that computes “delta since last rollup” in real time for fresher reads, trading more read work. |
| Delta | The integer increment/decrement applied by `AddCount`. |
| Rollup / aggregation | Background process that sums individual events over time into a checkpointed counter value. |
| Rollup checkpoint (`lastRollupTs`) | Timestamp up to which events have been aggregated; used to continue rollups incrementally. |
| Immutable window (for rollups) | A time interval guaranteed not to receive new writes (because of acceptLimit + lag), making rollups safe without locks. |
| Lag | Intentionally rolling up “a few seconds behind now” so late/clock-skewed writes don’t mutate already-rolled-up windows. |
| Rollup store | Persistent table storing per-counter rollup values and metadata (e.g., last rollup timestamp, last write timestamp). |
| `USING TIMESTAMP` (Cassandra) | A write feature that sets an explicit timestamp for LWW conflict resolution. |
| LWW (Last-Write-Wins) | Conflict resolution where the value with the latest timestamp “wins”; used for last-write timestamps. |
| Rollup cache | Cached `(count, checkpointTs)` per counter (stored in EVCache) to serve fast `GetCount`. |
| Fire-and-forget | An async request pattern where the caller doesn’t wait for completion; used to trigger rollups cheaply. |
| In-memory queue | Per-instance queue used by rollup servers to collect rollup events and batch work; can lose events on crash. |
| XXHash | A fast non-cryptographic hash used to route the same counter keys to the same queue (reduces duplicate work). |
| Coalescing | Waiting briefly to combine many “rollup this counter” signals into one rollup operation per window. |
| Back-pressure | Slowing producers/consumers based on measured performance to avoid overwhelming downstream stores. |
| Partition rebalancing | Redistributing work/shards when the number of queues/partitions changes (e.g., Kafka partitions or rollup queues). |
| Kafka | Example durable queue system discussed as an alternative approach for counter event ingestion/aggregation. |
| Kafka Streams / Flink | Example stream processors for windowed aggregations (discussed as alternatives and tradeoffs). |
| Auditing / provenance | Ability to verify how a counter reached its value by examining the raw increments and their origins. |
| Recounting | Recomputing a counter over a window (e.g., to correct upstream errors), which requires raw event history. |
| ZGC | Java garbage collector used with JDK 21; reported to reduce tail latency for queue-heavy workloads. |
| Atlas | Netflix’s telemetry/metrics system; explicitly not the target workload for TimeSeries. |

## TL;DR (5 bullets max)

- **Netflix’s Counter Abstraction is a configurable service** with a simple API, supporting best-effort regional counters (cache-based) and durable, globally readable counters (event-log + rollups).
- **TimeSeries is the key building block**: an immutable event store on Cassandra (plus optional Elasticsearch indexing) with careful time-based partitioning and control-plane configurability.
- **Eventually consistent global counters work by rolling up “immutable windows”** (a few seconds behind now), which avoids distributed locking and makes concurrent rollups safe.
- **Performance numbers from the sources**: TimeSeries handles **~15M events/sec** at peak; Counter handles **~75K requests/sec** globally with **single-digit ms** endpoint latency.
- **Main open risks**: cross-region replication gaps and rollup-event loss (in-memory rollup queues), which Netflix calls out as future work.

## 1. Prerequisites — concepts you need first

### Cassandra partitions, wide partitions, and why time-bucketing exists

**What it is:** In Cassandra, all rows with the same partition key live together. If one key gets tons of writes, the partition becomes “wide,” making reads/compactions slower.

**Why it matters here:** Both TimeSeries and the Counter event log can create hot keys (e.g., one popular counter). Netflix uses **time slices + time buckets + event buckets** to keep partitions bounded.

**How it works (tiny example):** If `counter=counter123` gets 10K writes/sec, you don’t want all rows under one partition key forever. Instead, you route writes to partition keys like `(counter123, time_bucket=12:00-12:10, event_bucket=0..3)`, spreading load and bounding partition size.

### Idempotency, retries, and hedging

**What it is:** Idempotency means repeating the same logical request produces the same final state. Hedging reduces tail latency by racing duplicate requests.

**Why it matters here:** Counter writes must be safe to retry/hedge, otherwise you can **over-count**.

**How it works (tiny example):** Client sends `AddCount(delta=+2, token=eventA)`. If the network drops the response, the client retries with the same token. The server must detect “I already applied eventA” and avoid adding +2 again.

### Event logs vs pre-aggregated state

**What it is:** An event log stores every mutation as an append-only event. A pre-aggregated state stores only the current total.

**Why it matters here:** Netflix wants **auditability** and **recounting**, which require raw events. But they also want low-latency reads, which require aggregation.

**How it works (tiny example):** Keep events `(+1, +1, -1, +5)` for a counter. A rollup stores the sum so reads don’t re-scan all events every time.

### “Immutable windows” for safe aggregation

**What it is:** A time interval that is guaranteed not to receive new writes (or only receives writes within strict bounds).

**Why it matters here:** Netflix’s rollups run without distributed locks. That’s only safe if you aggregate events in a window that won’t change later.

**How it works (tiny example):** If `acceptLimit=5s`, then at time `T=12:00:10` you reject events with timestamps newer than `12:00:05`. A rollup can safely aggregate up to `12:00:05` (minus skew margin) because no new events can appear there later.

### Caching and the “stale-but-fast” tradeoff

**What it is:** Caches serve reads from memory, but can be stale relative to the latest writes.

**Why it matters here:** `GetCount` is fast because it reads the **last rollup value** from EVCache, accepting a small staleness window.

**How it works (tiny example):** Cache stores `(count=1200, lastRollupTs=12:00:00)`. A new write at 12:00:03 won’t show up until the next rollup, but reads stay single-digit ms.

### Last-write-wins timestamps (and why Netflix logs `lastWriteTs`)

**What it is:** LWW uses timestamps to resolve concurrent writes; the latest timestamp wins.

**Why it matters here:** Rollup servers need to know whether a counter is still “active” and must keep being rolled up until caught up to the latest write.

**How it works (tiny example):** Each write sets `lastWriteTs=event_time` using Cassandra `USING TIMESTAMP` so updates merge predictably. If `lastWriteTs > lastRollupTs`, keep scheduling rollups.

## 2. The problem

📄 From the source: Netflix needs counters for product and experimentation use cases (impressions, interactions, A/B test facets) with **high throughput**, **high availability**, and **very low read latency**. But “distributed counting” is hard because:

- concurrent writers create **contention** if you store only one mutable row per counter,
- retries and partial failures can cause **double increments** without idempotency,
- global deployments make **clock skew** and cross-region replication delays real,
- low-latency reads conflict with “store every increment forever” (read amplification and storage cost),
- “reset to zero” is hard to define consistently when writes arrive on many hosts/regions.

📄 From the source: Netflix also wants two quite different operating points:

- **Best-effort** counters that are “good enough” but ultra-fast and cheap.
- **Eventually consistent** counters that are durable and close to accurate, with a small lag.

🧠 Engineering knowledge: These are fundamentally different consistency/cost curves. Treating them as one product usually forces the entire system to pay the highest cost (durability + global replication + idempotency tracking) even when many use cases don’t need it.

## 3. The solution at a glance

📄 From the source: Netflix built “Composite Abstractions” where a few shared building blocks (control plane + foundational storage abstractions) can be composed into higher-level services. Counter is built on TimeSeries and integrates with the Data Gateway control plane.

```mermaid
flowchart TD
  CP["Data Gateway Platform<br/>Control Plane"] -->|"config, sharding,<br/>deploy"| TS["TimeSeries Abstraction<br/>(event store)"]
  CP -->|config| CTR["Counter Abstraction<br/>(API + rollups)"]

  subgraph DataPlane["Data plane (serving)"]
    CTR -->|"Best-effort reads/writes"| EVC["EVCache (Memcached)<br/>regional counter/cache"]
    CTR -->|"Durable event log<br/>(per increment)"| TS
    CTR -->|"Rollup checkpoints"| RS["Rollup Store<br/>(Cassandra table)"]
    CTR -->|"Cached rollup value"| EVC
    CTR -->|"Triggers rollup work"| ROLL["Counter Rollup Servers<br/>(in-memory queues + batching)"]
    ROLL -->|"Range scans over<br/>immutable window"| TS
    ROLL -->|"Write new rollup<br/>count + timestamps"| RS
    ROLL -->|"Update cache"| EVC
  end
```

📄 From the source: The key idea is: **store every counter mutation as an idempotent event**, then **continuously roll up** those events in the background into a checkpoint that makes reads fast, while using a **lagged immutable window** to avoid locks.

## 4. How it works — step by step

### Running example (one counter end-to-end)

We’ll track how often a UI banner is shown during an A/B test:

- `namespace = "ui_experiments"`
- `counter_name = "bannerA_impressions"`
- Users globally call `AddCount(delta=+1)` for every impression.
- Product wants `GetCount` quickly (single-digit ms) for dashboards and experiment logic.

📄 From the source: Clients can include an **idempotency token** (event ID + generation time) so retries don’t double count (for counter types that support it).

Example write request (from the source, formatted):

```json
{
  "namespace": "ui_experiments",
  "counter_name": "bannerA_impressions",
  "delta": 1,
  "idempotency_token": {
    "token": "impression-evt-9f3a",
    "generation_time": "2026-11-29T10:00:00Z"
  }
}
```

### Write path (eventually consistent counter)

📄 From the source: `AddCount` / `ClearCount` do three main things:

1. **Durably write an event to TimeSeries** (the event log of individual increments).
2. **Update `lastWriteTs` in the rollup store** using predictable LWW semantics.
3. **Fire-and-forget “rollup this counter”** to a rollup server (lightweight event with just namespace + counter).

```mermaid
sequenceDiagram
  participant C as Client
  participant API as Counter API
  participant TS as TimeSeries
  participant RS as Rollup Store
  participant R as Rollup Server

  C->>API: AddCount(namespace,counter,delta,token)
  API->>TS: Append event (event_time,event_id,event_item_key=delta)
  TS-->>API: Durability ack (for durable mode)
  API->>RS: Update lastWriteTs (LWW by event_time)
  API-->>C: Success (and maybe count for AddAndGet)
  API->>R: rollupEvent {namespace,counter} (fire-and-forget)
```

🧠 Engineering knowledge: The “durable event log first” property is what makes the system recoverable. If rollups lag or fail, you can always re-read raw events to recompute.

### Read path (fast, possibly slightly stale)

📄 From the source: `GetCount` is a fast point read:

1. Read `(lastRollupCount, lastRollupTs)` from the rollup cache (EVCache) or rollup store.
2. Return that value immediately (accepting it may lag by seconds).
3. Also trigger rollup in the background to advance the checkpoint (self-healing).

```mermaid
sequenceDiagram
  participant C as Client
  participant API as Counter API
  participant Cache as Rollup Cache (EVCache)
  participant R as Rollup Server

  C->>API: GetCount(namespace,counter)
  API->>Cache: get(counterKey)
  Cache-->>API: (lastRollupCount,lastRollupTs)
  API-->>C: lastRollupCount (may be stale by seconds)
  API->>R: rollupEvent {namespace,counter} (self-heal)
```

📄 From the source: The counts “continually converge” because reads and writes both nudge rollups forward.

## 5. Deep dive — internals

### TimeSeries data model and idempotency

In simple terms: **TimeSeries stores immutable events keyed by a time-series ID, with built-in idempotency so retries don’t create duplicates.**

📄 From the source: An event has `event_time`, `event_id`, and multiple `event_items`. TimeSeries uses `(event_time, event_id, event_item_key)` as an idempotency key for safe retry/hedging.

Worked example: a client records two device events on `timeSeriesId=profile100`:

```json
{
  "namespace": "ui_experiments",
  "timeSeriesId": "bannerA_impressions",
  "eventTime": "2026-11-29T10:00:00Z",
  "eventId": "impression-evt-9f3a",
  "eventItems": [
    { "eventItemKey": "delta", "eventItemValue": "+1" },
    { "eventItemKey": "region", "eventItemValue": "us-east-1" }
  ]
}
```

🧠 Engineering knowledge: For counters, you can model the counter key as the `timeSeriesId` and store “delta” as an event item. The critical thing is that the write is **append-only** and can be deduplicated by an idempotency key.

### TimeSeries storage: time slices, time buckets, event buckets

In simple terms: **Netflix prevents Cassandra partitions from getting too large by sharding data by time and by write-burst buckets.**

📄 From the source: They map **time slices** to Cassandra tables, enabling retention by dropping tables (avoids TTL tombstones). Within a slice, they use **time buckets** and **event buckets** to prevent wide partitions and hot partitions.

```mermaid
flowchart LR
  subgraph Slice["Time slice (Cassandra table)"]
    subgraph TB["Time buckets (partition dimension)"]
      B1["time_bucket=10:00-10:10"] --> E1["event_bucket=0"]
      B1 --> E2["event_bucket=1"]
      B2["time_bucket=10:10-10:20"] --> E3["event_bucket=0"]
      B2 --> E4["event_bucket=1"]
    end
  end
```

📄 From the source: Reads across time ranges become scatter-gather operations across buckets, then merged and sorted (typically newest-first).

🧠 Engineering knowledge: The design is an explicit tradeoff: you increase read fanout but keep partitions bounded, which is usually the right choice for “lots of writes, bounded-time-range reads” workloads.

### TimeSeries indexing with Elasticsearch (optional)

In simple terms: **Primary-key reads stay in Cassandra; secondary-attribute search/aggregation can be served from Elasticsearch.**

📄 From the source: TimeSeries indexes configured fields into Elasticsearch so `SearchEventRecords` / `AggregateEventRecords` can run, allowing eventual consistency and higher latency (seconds) compared to primary reads.

🧠 Engineering knowledge: This is effectively a dual-store pattern: Cassandra for durability + primary reads, Elasticsearch for flexible queries. The abstraction layer keeps clients from depending on either store’s query model directly.

Visual: where each query goes (and why):

```mermaid
flowchart LR
  W["WriteEventRecords*"] --> TSAPI["TimeSeries API"]
  TSAPI --> CAS["Cassandra (primary store)"]
  TSAPI --> IDX["Indexing pipeline"]
  IDX --> ES["Elasticsearch (optional index)"]

  RPK["ReadEventRecords (primary-key read)"] --> TSAPI
  RS["SearchEventRecords / AggregateEventRecords"] --> TSAPI
  TSAPI -->|"primary-key path"| CAS
  TSAPI -->|"search/agg path"| ES
```

Worked example (tiny): a user wants “all iOS events in the last hour.”

- 📄 From the source: With `ReadEventRecords`, you must know the `timeSeriesId` (primary key), so it’s great for “events for profile100.”
- 📄 From the source: With `SearchEventRecords`, you can filter by event items (e.g., `deviceType=ios`) over a time range; that’s why indexing exists.

### TimeSeries control plane and provisioning

In simple terms: **Every dataset is configured via a control plane, and automation turns “workload desires” into concrete infra + configs.**

📄 From the source: The data plane executes reads/writes, while the control plane configures partitioning, buffering, retention, SLOs, consistency, etc. Control-plane automation helps choose initial provisioning; then systems scale horizontally/vertically and adjust partitioning over time.

🧠 Engineering knowledge: This is what makes “abstraction” scalable organizationally: you can evolve storage/backends/config without forcing every application team to re-learn Cassandra/ES knobs.

Visual: control plane vs data plane (what depends on what):

```mermaid
flowchart TD
  subgraph Control["Control plane"]
    CFG["Namespace config<br/>(partitioning, retention,<br/>SLOs, counter type)"]
    AUTO["Provisioning automation<br/>(capacity planner)"]
  end

  subgraph Data["Data plane"]
    SVC["TimeSeries / Counter services<br/>(serving pods)"]
    STO["Storage backends<br/>(Cassandra, EVCache, ES)"]
  end

  CFG -->|"publish config"| SVC
  AUTO -->|"create/scale infra"| STO
  SVC -->|"read/write"| STO
```

Worked example (tiny): changing the counter rollup fanout.

- 📄 From the source: Updating `num_queues` in control plane and redeploying rebalances rollup queues.
- 🧠 Engineering knowledge: This is “operationally cheap scaling” compared to repartitioning a Kafka topic, because the work distribution is internal to the service.

### Counter API surface: AtomicInteger-like operations

In simple terms: **Clients call `Add*`, `Get`, and `Clear` and pick a counter type at namespace configuration time.**

📄 From the source: Counters live in namespaces; users configure type, TTL, and cardinality through the control plane.

Key operations:

- `AddCount` / `AddAndGetCount(delta)`
- `GetCount`
- `ClearCount`

📄 From the source: The idempotency token is optional and only for counter types that support it.

Visual: endpoint semantics cheat table.

| Endpoint | What it does | Latency goal (qualitative) | Idempotency story |
|---|---|---|---|
| `AddCount(delta)` | Adds/subtracts from a counter | Low ms | 📄 From the source: token-supported types can safely retry/hedge |
| `AddAndGetCount(delta)` | Adds/subtracts and returns count | Low ms | Same as above, but the read may be a checkpointed value |
| `GetCount()` | Reads the current (possibly lagged) count | Single-digit ms (source) | No mutation; may trigger background rollup |
| `ClearCount()` | Resets a counter to 0 | Low ms | 📄 From the source: can use token-supported idempotency |

### Best-effort regional counter (EVCache)

In simple terms: **For approximate, regional counters, Netflix just uses cache increment/decrement primitives with TTL.**

📄 From the source: Implementation is conceptually:

- key: `<namespace>:<counter_name>`
- `incr/decr` for deltas
- `get` for reads
- `delete` across replicas for clear

🧠 Engineering knowledge: This is the classic “cache-as-counter” approach. You get extremely low latency and high throughput, but:

- no durability (cache eviction / failures lose data),
- no cross-region semantics,
- and without an idempotency layer, retries double count.

Worked example (tiny): two increments and a retry hazard.

```
counterCacheKey = "ui_experiments:bannerA_impressions"
TTL = 7d

T=0s: cache.incr(key, 1) -> 101
T=1s: client retries same logical request (network timeout)
T=1s: cache.incr(key, 1) -> 102  (over-count)
```

🧠 Engineering knowledge: This is why Netflix positions this as **best-effort**: the system prioritizes “fast and cheap” over “safe retries.”

📄 From the source: Netflix considered probabilistic data structures (HLL, Count-Min Sketch) but didn’t use them because they don’t meet requirements like reset and TTL cleanly, and Netflix preferred building on stores they already operate at scale; EVCache also stays simple at the cost of per-key memory.

### Eventually consistent global counter: why “single row per counter” fails

In simple terms: **If every write fights over the same row, you get contention and retries become dangerous.**

📄 From the source: Approach 1 (single row per counter) has two major drawbacks:

- No baked-in idempotency key → unsafe retries/hedging without an external idempotency system.
- Heavy contention → compare-and-swap, locks, or transactions on a hot row destroy throughput/latency.

🧠 Engineering knowledge: Even if you bucket writes across `(counter, bucket_id)` to reduce contention, you introduce new tuning problems (static vs dynamic bucket counts) and still need reset + idempotency semantics.

Worked example (tiny): contention on a hot counter row.

💭 Assumption / hypothetical: one counter receives 50K increments/sec, and each increment does a transactional read-modify-write.

- If the DB can only serialize ~5K successful RMW commits/sec per row due to lock contention, 90% of requests queue/retry.
- Retrying without idempotency can double count; retrying with external idempotency adds extra lookups and latency.

```mermaid
sequenceDiagram
  participant W1 as Writer 1
  participant W2 as Writer 2
  participant DB as Single counter row

  W1->>DB: read count=100
  W2->>DB: read count=100
  W1->>DB: write count=101 (commit)
  W2->>DB: write count=101 (conflict -> retry)
```

### Eventually consistent global counter: event log + rollups (Netflix’s approach)

In simple terms: **Store every increment as an idempotent event (durable), then roll up events in the background so reads are fast.**

📄 From the source: Netflix logs each counting activity as an event in TimeSeries, then continuously aggregates (rolls up) these events in the background using a queue-driven pipeline and a sliding immutable window. They also use bucketing to avoid wide partitions.

#### Component: TimeSeries event store (for counter events)

In simple terms: **This is the source of truth. If rollups fail, the raw events still exist.**

📄 From the source: TimeSeries uses Cassandra underneath (configurable), and:

- orders events in descending time (useful for reset semantics),
- uses `event_time + event_id + event_item_key` as an idempotency key,
- has retention policies so events aren’t stored indefinitely.

🧠 Engineering knowledge: Event retention is essential because counters can be extremely high write volume; you don’t want to store infinite raw deltas in the hot store once they’ve been rolled up and (optionally) exported for audits.

#### Component: Rollup store (persistent checkpoints)

In simple terms: **A per-counter checkpoint table stores the last rolled-up count and timestamps so rollups can resume incrementally.**

📄 From the source: Netflix uses Cassandra for the rollup store (one rollup table per dataset/namespace). It stores:

- `lastRollupCount`
- `lastRollupTs` (checkpoint)
- `lastWriteTs` updated on every write using Cassandra `USING TIMESTAMP` to get predictable LWW behavior.

🧠 Engineering knowledge (worked example): Suppose we store:

- `lastRollupTs = 10:00:00`
- `lastRollupCount = 1,200`
- `lastWriteTs = 10:00:07`

Then rollups must keep running until `lastRollupTs >= lastWriteTs - lagMargin`, otherwise `GetCount` will stay behind.

#### Component: Rollup cache (EVCache)

In simple terms: **Cache the rollup checkpoint and count together to serve ultra-fast reads.**

📄 From the source: Netflix caches `(lastRollupCount, lastRollupTs)` as one value per counter to avoid mismatches.

🧠 Engineering knowledge: Treating `(count, checkpoint)` as one atomic cached blob avoids bugs where you read a count from one version and a timestamp from another, which could break incremental rollup correctness.

#### Component: Immutable window + lag (the key safety trick)

In simple terms: **Roll up only data that is guaranteed not to change, by lagging behind now and rejecting writes that are “too new.”**

📄 From the source: Aggregation happens within an immutable window. TimeSeries’s `acceptLimit` rejects incoming events beyond a limit. During aggregations, the window is pushed further back to account for clock skew.

```mermaid
flowchart LR
  NOW["now()"] --- LAG["now() - lag (seconds)"]
  LAG --- ACCEPT["acceptLimit boundary"]
  ACCEPT --- IMM["Immutable window for rollup"]

  style IMM fill:#eef,stroke:#66f
```

📄 From the source: This implies the reported counter value lags behind the most recent update by seconds. Netflix notes this can miss events if there are cross-region replication issues (future work).

🧠 Engineering knowledge: This is the trade that removes distributed locking: if two rollup workers race, they may produce slightly different rollups due to “what is now,” but they’ll still converge as long as they only aggregate immutable windows.

#### Component: Write path + read path (triggering rollups)

In simple terms: **Every touch of a counter creates a “rollup hint,” so the system only rolls up counters that matter.**

📄 From the source:

- Writes durably store events and update `lastWriteTs`, then fire-and-forget a rollup trigger.
- Reads return the last rolled-up value quickly and also trigger rollup, fixing staleness if a prior rollup failed.

🧠 Engineering knowledge: The “hint events” are a classic “avoid scanning the world” optimization. You never want your rollup workers to scan every counter partition to find who changed.

#### Component: Rollup pipeline (in-memory queues, hashing, batching)

In simple terms: **Rollup servers collect “rollup this counter” hints, dedupe them, and then batch range scans to TimeSeries to compute new rollups.**

📄 From the source: Each rollup server has:

- a set of **in-memory queues** to receive rollup events and parallelize rollups,
- fast hashing (XXHash) so the same counters land on the same queue,
- a strategy to reduce duplicate work by running fewer “beefier” instances,
- a Set-based dedupe so a counter rolls up once per window even if many triggers arrive,
- batch rollups that query TimeSeries in parallel across counters and time partitions,
- **dynamic batching** to adjust scanned partitions based on cardinality,
- **adaptive back-pressure**: wait between batches based on previous batch performance.

One way to visualize the pipeline:

```mermaid
flowchart LR
  TRIG["rollupEvent<br/>(namespace,counter)"] --> H["XXHash(counter)"]
  H --> Q1["Queue 0"]
  H --> Q2["Queue 1"]
  H --> QN["Queue N"]

  Q1 --> D1["Drain -> Set (dedupe)"]
  D1 --> B1["Batch rollup work"]
  B1 --> TS["TimeSeries range scans<br/>(immutable window)"]
  TS --> AGG["Sum deltas<br/>update checkpoint"]
  AGG --> RS["Rollup Store"]
  AGG --> CACHE["Rollup Cache"]
```

📄 From the source: Netflix avoids distributed locking. If multiple rollup servers exist, rollup values can be overwritten, but safety holds because aggregation occurs over immutable windows; counts may fluctuate briefly but converge.

🧠 Engineering knowledge: This is an “optimistic concurrency” model: you accept occasional redundant work and last-writer overwrites in exchange for availability and low latency.

#### Component: Convergence control using `lastWriteTs`

In simple terms: **Keep rolling up a counter until rollups catch up to the last observed write time.**

📄 From the source: Low-cardinality counters are kept in constant rollup circulation. For high-cardinality datasets, continuously circulating all counters is too memory-expensive, so the rollup server checks `lastWriteTs` to decide whether to re-queue.

💭 Assumption / hypothetical: If a dataset has 50M counters but only 0.1% are “hot” in any 10-second window, tracking only the hot counters in rollup queues keeps memory bounded while still converging quickly for active keys.

### Experimental accurate global counter

In simple terms: **Read-time work computes “what changed since last rollup” and adds it to the checkpoint, giving fresher reads.**

📄 From the source: Accurate counter computes:

- `delta = sum(events between lastRollupTs and now)`
- `currentAccurateCount = lastRollupCount + delta`

📄 From the source: This can impact performance depending on how many events/partitions must be scanned. If the counter is accessed frequently, the delta window is narrow, making it effective.

🧠 Engineering knowledge: This is similar to “read repair” / “read-time aggregation.” It’s often useful when you want fresher values for hot keys and can tolerate extra read load.

Worked example (tiny): computing the real-time delta.

Suppose:

- `lastRollupCount = 1200`
- `lastRollupTs = 10:00:00`
- The current read happens at `10:00:05`
- TimeSeries has deltas since the checkpoint: `(+1, +1, -1)` between `10:00:00..10:00:05`

Then:

- `delta = +1 + +1 + -1 = +1`
- `currentAccurateCount = 1200 + 1 = 1201`

This read is fresher than returning 1200, but it requires scanning the event log for that 5-second window.

### Control plane configuration (how it’s all managed)

In simple terms: **Namespaces declare their storage + counter type + rollup parameters, and the platform deploys the right containers/config.**

📄 From the source: The Counter control plane configuration composes multiple layers (cache, rollup store, event storage). Example config includes:

- Counter cache uses EVCache.
- Rollup store uses Cassandra, with a `queue_config` (e.g., number of queues, coalesce time, capacity).
- Event storage uses the TimeSeries abstraction on Cassandra with time partition settings and `accept_limit`.
- Event retention example: delete after **7 days** (from the source snippet).

🧠 Engineering knowledge: This style of configuration is a practical way to “productize” distributed-systems tradeoffs. The same API can serve very different workloads by changing configs, without rewriting client code.

## 6. Scaling & performance math

📄 From the source: Observed production scale:

- TimeSeries peak ingest: **~15M events/sec** globally.
- Counter service: **~75K requests/sec** globally.
- Counter endpoint latency: **single-digit ms**.

### Where the real bottleneck likely is (and why rollups exist)

🧠 Engineering knowledge: If you served `GetCount` by scanning raw events every time, your latency would scale with “events since the beginning of time,” which is unacceptable. Rollups convert an unbounded scan into:

- a point read for `GetCount`,
- and bounded background scans over small time windows.

### Back-of-envelope rollup workload (hypothetical, for intuition)

💭 Assumption / hypothetical:

- Counter QPS = 75K/sec (from source).
- 60% writes (`AddCount`/`ClearCount`), 40% reads (`GetCount`).
- Every operation emits a rollup trigger event (source says both writes and reads trigger rollups).
- Coalescing window = 10s (example config shows `coalesce_ms: 10000`).

Then triggers/sec ≈ 75K/sec, but rollup *executions* are bounded by “distinct counters touched per coalesce window.”

💭 Assumption / hypothetical: If 75K ops/sec touch 1M distinct counters over 10s globally, you need to roll up ~1M counters per 10s ⇒ 100K counters/sec rollup throughput across the fleet.

Why batching matters:

- If each counter rollup required a separate TimeSeries range scan, you’d issue 100K QPS of range scans (expensive).
- If you batch 32 counters at a time (source config shows `rollup_batch_count: 32`), the number of concurrent scan batches becomes ~3.1K batches/sec, amortizing overhead and enabling back-pressure control.

🧠 Engineering knowledge: The practical constraint is usually **read IOPS / CPU on the TimeSeries store** during rollups (range reads), not the arithmetic of summing deltas. That’s why dynamic batching and back-pressure are called out explicitly.

### 10x / 100x scaling thought experiment

💭 Assumption / hypothetical:

- 10x load: 750K counter ops/sec.
- 100x load: 7.5M counter ops/sec.

What changes first:

- **Hot-key behavior dominates**: a small fraction of counters get most writes; you need better bucketing and/or more rollup parallelism per hot key.
- **Rollup queue memory** becomes critical: in-memory queues can’t hold “all touched counters” if distinct counter cardinality explodes.
- **Cross-region correctness** risks grow: replication lags or drops become more visible as volume increases.

Design levers (from source + engineering knowledge):

- Increase `num_queues` and deploy more rollup capacity (source mentions config update + redeploy to rebalance).
- Tighten batching/back-pressure to protect TimeSeries from overload.
- Move rollup triggers to a durable queue for reliability (source future work hints).

## 7. Design decisions & alternatives

### Counting strategy comparison (as discussed in the source)

| Approach | Why it’s tempting | Why it breaks (at Netflix scale) | When you’d still use it |
|---|---|---|---|
| Single mutable row per counter | Simple reads/writes | Contention + hard idempotency | Low write concurrency per key, strong DB transactions available |
| Per-instance in-memory aggregation | Avoids hot row contention | Data loss on crashes; reset semantics; idempotency needs sticky routing | Metrics-like best-effort systems where approximate is OK |
| Durable queue + consumers (Kafka) | Durable events, easy ordering per partition | Backlog/staleness; partition rebalancing; auditing/recounting harder if you pre-aggregate | Stream-processing counters where “eventual” is fine and audit isn’t required |
| Event log of individual increments | Great auditability + idempotency | Read latency and storage footprint without rollups | When you can tolerate slower reads or have strong rollup/cache layer |
| Netflix hybrid: event log + rollups + immutable windows | Durable + fast reads + idempotent retries | Complexity (rollup pipeline, windowing, cross-region nuances) | High-scale global systems needing both correctness and low latency |

### Cache-based counter vs durable counter (rule of thumb)

| Option | Pros | Cons | Best for |
|---|---|---|---|
| EVCache `incr/decr` best-effort | Cheapest, simplest, fastest | Not durable, not globally consistent, retries can overcount | A/B experiments, short-lived approximations |
| TimeSeries + rollups (eventual) | Durable, auditable, global | Slight staleness, more infra complexity | Business-critical counts needing correctness |
| “Accurate” (read-time delta) | Fresher reads for hot keys | More read load/latency variance | When fresh counts matter and access frequency is high |

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Rollup server crash (in-memory rollup events lost) | Rollup lag / stale-count metrics | Some counters stay stale until touched again | Reads trigger rollup (self-heal); periodic scans for staleness | Use durable rollup queue (source future work); better stale detection |
| Cross-region replication misses events | Divergence between regions; audit mismatches | Under-count in global view | Regional rollups + global tally (source future work) | Stronger replication guarantees; per-region reconciliation |
| TimeSeries overload from rollups | Elevated read latency / timeouts | Rollups slow, counts get staler | Back-pressure waits longer; reduce batch parallelism | Capacity planning, dynamic batching (source), SLOs |
| Wide partitions for hot counters | Slow range reads in TimeSeries | Rollups cost more, may time out | Increase bucketing; dynamic event bucketing (TimeSeries future work) | Monitor partition histograms; tune bucket configs |
| Clock skew between writers | Late/out-of-order events | Rollups might miss or double-handle window boundaries | Window pushed back for skew; idempotency keys | NTP discipline; conservative lag margins |
| Cache eviction / partition loss (best-effort) | Missing keys / cache miss rates | Counts reset or drop unexpectedly | Acceptable in best-effort; rebuild from traffic | Use eventual counters for durable needs |
| Cassandra issues (compaction, disk pressure) | Latency spikes, error rates | Slower reads/writes; rollups lag | Scale storage, adjust compaction and disk | Time slices reduce tombstones; capacity automation |

## 9. Critical evaluation

**Strengths**

- 📄 From the source: Clear separation of “best-effort” vs “eventual” lets Netflix meet diverse cost/latency/correctness needs.
- 📄 From the source: Immutable-window rollups avoid distributed locks while still converging to correct results.
- 📄 From the source: Event-log foundation supports auditing/recounting (when retained/exported).
- 🧠 Engineering knowledge: Control-plane driven composition reduces client coupling and makes evolution possible.

**Weaknesses / hidden assumptions**

- 📄 From the source: In-memory rollup queues can lose rollup triggers → staleness depends on “being touched again.”
- 📄 From the source: Cross-region replication gaps can cause missed events; the chosen lag/windowing does not fix missing replication.
- 🧠 Engineering knowledge: “Event time” semantics require strong discipline: if clients lie about timestamps, acceptLimit becomes a correctness boundary.

**Improvements (aligned with source future work)**

- Make rollup triggers durable (Kafka/SQS/etc.) with dedupe keys.
- Add explicit staleness SLOs and alarms per namespace.
- Build region-local rollups and a higher-level global aggregator to address replication gaps and clear/reset propagation.

## 10. Interview angle (Staff / Principal)

### How to present this design in an interview

- Start from requirements: “We need low-ms reads, high throughput writes, safe retries, global availability, and sometimes auditability.”
- Explain why the naive approach fails: hot-row contention and retry double-counting.
- Present the key insight: “Event log + rollups, but only roll up immutable windows to avoid locks.”
- Walk the read/write paths, then discuss failure modes and tradeoffs (staleness, cross-region, durability of rollup hints).

### Follow-up questions (with model answers)

**Q1: Why not just store the current count in a single strongly consistent database row?**

Answer: 📄 From the source + 🧠 engineering knowledge: You hit write contention (CAS/locks/transactions) on hot keys, and you still need idempotency for retries. Strong consistency globally also raises latency/cost. Event-log + rollups avoid hot-row contention and keep reads fast.

**Q2: How can multiple rollup workers overwrite each other safely without locks?**

Answer: 📄 From the source: Rollups only aggregate over an immutable window (lagged behind now using acceptLimit). Even if workers disagree slightly on “now,” they only operate on data that won’t change, so counts converge. Overwrites are redundant work, not corruption.

**Q3: What makes `ClearCount` hard in distributed systems, and how does this design help?**

Answer: 📄 From the source: With per-instance aggregation or multi-writer systems, you can’t easily define a single “moment” of reset. With an event log ordered by time (TimeSeries stores events in descending order), you can model resets as events and define rollup logic relative to checkpoints.

**Q4: Where does idempotency live in this design?**

Answer: 📄 From the source: TimeSeries provides event-level idempotency via `(event_time, event_id, event_item_key)`; Counter also exposes an idempotency token. This lets clients retry without over-counting.

**Q5: What’s the biggest operational risk?**

Answer: 📄 From the source: Losing rollup events (in-memory queues) causes stale counts, especially for infrequently accessed counters. Cross-region replication gaps can miss events. Both are called out as future work.

**Q6: When would you choose the “accurate” counter type?**

Answer: 📄 From the source: When counters are read frequently and you need fresher values, so the delta window is narrow. You accept extra read-time scanning cost and some latency variance.

### Common mistakes

- Treating “counter correctness” as a single requirement instead of a spectrum (best-effort vs eventual vs accurate).
- Ignoring retries/hedging and building a system that overcounts under partial failure.
- Rolling up “the latest window” without making it immutable (leads to racey, incorrect aggregates).
- Designing rollups that scan every counter instead of using “hint events” to focus work.

## 11. Key insights & reusable patterns

- **Composite abstractions**: build foundational storage primitives (event store) and compose higher-level services (counters) on top with a shared control plane.
- **Event log + checkpoint**: keep raw events for correctness/audits, but serve reads from checkpoints for speed.
- **Immutable window aggregation**: a powerful alternative to distributed locks for convergent aggregates.
- **Hint-driven background work**: emit lightweight signals so background jobs only process entities that were touched.
- **Configurability as a product feature**: expose tradeoffs (staleness vs cost vs durability) as configuration, not forks.

## 12. Common misconceptions

- **“Eventually consistent means inaccurate.”** Not necessarily. Here it means the count converges to accurate after a small lag (seconds), because rollups run behind “now.”
- **“Caching counts is always wrong.”** It’s wrong only if the use case requires strict freshness; for many product counters, a small lag is acceptable and enables huge performance wins.
- **“You must use distributed locks for correctness.”** Immutable-window rollups show a different correctness strategy: make the aggregated data unchangeable, then locks aren’t needed.
- **“Probabilistic sketches are always cheaper.”** They can be, but they don’t naturally satisfy requirements like reset and TTL without extra structures (as the source notes).

## 13. Revision cheat sheet

- **Best-effort counter**: EVCache `incr/decr` + TTL, region-scoped, not idempotent.
- **Eventual counter**: durable events in TimeSeries + background rollups → fast cached reads.
- **Safety trick**: roll up only **immutable windows** using `acceptLimit` + lag margin.
- **Convergence**: `lastWriteTs` > `lastRollupTs` ⇒ keep re-queueing.
- **Risk**: in-memory rollup triggers can be lost ⇒ staleness (future work: durable triggers).

## 14. Self-test questions

1) Why do time slices map to Cassandra tables in TimeSeries?

<details><summary>Answer</summary>
📄 From the source: It enables retention by dropping whole tables and avoids per-row TTL tombstones, which degrade Cassandra performance. It also helps keep partitions bounded.
</details>

2) What problem does `acceptLimit` solve for rollups?

<details><summary>Answer</summary>
📄 From the source: It prevents writes outside a recent window, creating an immutable historical window. Rollups only aggregate immutable windows, so they can run without locks and remain correct under races.
</details>

3) Why is “single row per counter” a bottleneck?

<details><summary>Answer</summary>
📄 From the source: Hot keys cause contention, requiring CAS/locks/transactions; and idempotency isn’t baked in, making retries unsafe without extra systems.
</details>

4) Why does Netflix store individual increments as events?

<details><summary>Answer</summary>
📄 From the source: It supports idempotency (safe retries), auditing/provenance, and potential recounting. Rollups then keep reads fast.
</details>

5) Why can `GetCount` be fast even if writes are still arriving?

<details><summary>Answer</summary>
📄 From the source: Reads return the last rolled-up checkpoint from cache/store, which is fast but may be slightly stale. Rollups converge counts in the background.
</details>

6) What is the purpose of `lastWriteTs` in the rollup store?

<details><summary>Answer</summary>
📄 From the source: It helps decide whether a counter must remain in rollup circulation until it catches up to the latest write timestamp.
</details>

7) What is the key reliability issue with in-memory rollup queues?

<details><summary>Answer</summary>
📄 From the source: Rollup trigger events can be lost on crashes, leading to stale counts (especially for rarely accessed counters) until another read/write retriggers rollup.
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Part 1: Introduction | Need to store/query huge temporal event data with low-ms access; not a metrics TSDB | 📰 Part 1 — TimeSeries Abstraction |
| Part 1: Challenges | 10M writes/sec, petabytes, global R/W, tunable config, bursty traffic, cost | 📰 Part 1; §2 The problem |
| Part 1: Data Model (Event Item/Event/Time Series ID/Namespace) | Defines the hierarchy and immutability | §5 TimeSeries data model and idempotency |
| Part 1: API (WriteEventRecordsSync/WriteEventRecords) | Durable vs fire-and-forget writes | 📰 Part 1; §5 TimeSeries data model |
| Part 1: API (ReadEventRecords) | Fast primary-key reads newest-first | 📰 Part 1; §5 TimeSeries storage |
| Part 1: API (Search/Aggregate) | Secondary queries via index store, eventual consistency, slower | §5 TimeSeries indexing |
| Part 1: Storage Layer | Primary store + optional index store, via storage contracts | §5 TimeSeries indexing; §5 control plane |
| Part 1: Cassandra partitioning scheme | Time slices/tables, time buckets, event buckets | §5 TimeSeries storage (diagram + explanation) |
| Part 1: Why not TTL | TTL creates tombstones and hurts performance; table drop is better | §5 TimeSeries storage; §14 Q1 |
| Part 1: Scatter-gather reads | Parallel reads across buckets, merge at end | §5 TimeSeries storage |
| Part 1: Metadata table | Stores slice configuration and retention status | §5 TimeSeries control plane (configurable partitioning) |
| Part 1: Control plane | Data plane vs control plane; shared Data Gateway control plane | §5 TimeSeries control plane; §3 solution diagram |
| Part 1: Provisioning | Automation deduces infra + config from workload desires | §5 TimeSeries control plane and provisioning |
| Part 1: Scalability | Horizontal/vertical scaling, disk scaling, re-partitioning | §5 control plane; §6 scaling |
| Part 1: Design principle: Event idempotency | Idempotency enables safe retries and hedging | §1 idempotency prerequisite; §5 TimeSeries idempotency |
| Part 1: Design principle: SLO-based hedging | Hedge after configured latency targets | §1 idempotency prerequisite; Keywords; §5 control plane mention |
| Part 1: Design principle: Partial return | Return partial results for latency-sensitive reads | Keywords; §1 prerequisites (partial returns mentioned) |
| Part 1: Design principle: Adaptive pagination | Adjust fanout based on density | Keywords; §5 storage discussion |
| Part 1: Design principle: Limited write window (acceptLimit) | Creates immutability window for optimizations | §1 immutable windows; §5 immutable window; §14 Q2 |
| Part 1: Design principle: Buffering writes | In-memory queues for bursty workloads; ZGC improves tails by 86% | 📰 Part 1; Keywords; §6 performance |
| Part 1: Real-world performance | Writes low-ms, stable point reads, ~15M events/sec peak | 📰 Part 1; §6 scaling |
| Part 1: Usage at Netflix | Tracing, interactions, rollouts, impressions, billing, etc. | 📰 Part 1 context; §2 problem |
| Part 1: Future enhancements | Tiered storage, dynamic bucketing, caching, counting/aggregations | §8 failures (wide partitions); §9 improvements; patterns |
| Part 2: Introduction | Counter built on TimeSeries; globally sharded via control plane | 📰 Part 2; §3 solution at a glance |
| Part 2: Use cases/requirements | Best-effort vs eventual consistency categories | 📰 Part 2; §2 problem |
| Part 2: Counter abstraction overview | Configurable modes hidden behind API | 📰 Part 2; §5 Counter API |
| Part 2: API payloads | AddCount/GetCount/ClearCount request shapes, idempotency token | §4 running example; §5 Counter API |
| Part 2: Best-effort regional counter | EVCache incr/decr/get/delete; tradeoffs | §5 Best-effort counter; §7 comparison table |
| Part 2: Probabilistic DS note | HLL/CMS considered but rejected for requirements/ops simplicity | §5 Best-effort counter; §12 misconceptions |
| Part 2: Approach 1 | Single row per counter: contention + idempotency gap | 📰 Part 2; §5 why single row fails |
| Part 2: Approach 2 | Per-instance aggregation: data loss, reset/idempotency complexities | 📰 Part 2; §7 alternatives table |
| Part 2: Approach 3 | Durable queues: delays, rebalancing; audit/recount hard if pre-agg | 📰 Part 2; §7 alternatives table |
| Part 2: Approach 4 | Event log of increments: read latency, duplicate work, wide partitions, footprint | 📰 Part 2; §5 event log + rollups motivation |
| Part 2: Netflix’s approach | Combine event log + background rollups + bucketing + immutable window | §3 solution; §5 event log + rollups; diagrams |
| Part 2: Rollup store + lastWriteTs | Persist checkpoints; use LWW timestamps for last write tracking | §5 Rollup store; §1 LWW prerequisite |
| Part 2: Rollup cache | Cache count + checkpoint together in EVCache | §5 Rollup cache |
| Part 2: Write path / read path | Writes trigger rollups; reads return rollup and self-heal | §4 sequence diagrams; §5 write/read path |
| Part 2: Rollup pipeline | In-memory queues, XXHash routing, dedupe set, batching, back-pressure | §5 Rollup pipeline (diagram + explanation) |
| Part 2: Availability/race conditions | No locking, overwrite rollups safely due to immutable windows | §5 rollup pipeline; §10 Q2 |
| Part 2: Accurate counter | Read-time delta + checkpoint | §5 accurate counter |
| Part 2: Control plane config snippet | Example config for cache, rollup store, event store, retention 7 days | §5 control plane configuration |
| Part 2: Performance | ~75K req/sec, single-digit ms latencies | 📰 Part 2; §6 scaling |
| Part 2: Future work | Regional rollups; stale counts and durable retries | §8 failures; §9 improvements |
| Part 2: Conclusion | Tradeoffs to meet diverse requirements; goal is low latency + idempotency | 📰 Part 2; §11 patterns; §13 cheat sheet |

## References

- Netflix Tech Blog: [Introducing Netflix’s TimeSeries Data Abstraction Layer](https://netflixtechblog.com/introducing-netflix-timeseries-data-abstraction-layer-31552f6326f8)
- Netflix Tech Blog: [Netflix’s Distributed Counter Abstraction](https://netflixtechblog.com/netflixs-distributed-counter-abstraction-8d0c45eb66b2)

