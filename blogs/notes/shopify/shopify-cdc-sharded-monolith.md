# Capturing Every Change From Shopify’s Sharded Monolith — Explained

> **Source:** [Capturing Every Change From Shopify’s Sharded Monolith](https://shopify.engineering/capturing-every-change-shopify-sharded-monolith) · Shopify · Mar 12, 2021
> **Concept:** 04-streaming-cdc-and-queues
> **Related sources used:** none
> **Access notes:** The full article text was provided from a local cached copy (`sources/cache/shopify-cdc-sharded-monolith.md`). Images were not captured, so diagrams are recreated from the text. One “example Debezium record” code snippet appears to be missing from the cached copy (the article says “looks something like this” but the snippet isn’t present).
> **Reading time:** ~45 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: Shopify’s internal warehouse evolved into a large data lake. As merchant-facing analytics grew, Shopify ended up with two parallel pipelines: (1) batch extraction to cloud storage (Spark/dbt + many sinks), and (2) a fresher merchant analytics path that extracted changes into Kafka and served results from Bigtable. This split meant duplicated work, different toolchains, and inconsistent results between extractors.

📄 From the source: Shopify wanted one unified extraction pipeline with three properties: (1) reach core data in a sharded monolith (100+ MySQL shards), (2) increase freshness, and (3) capture **every change** accurately.

📄 From the source: The legacy extractor, **Longboat** (company-internal), used query-based CDC: per-table queries on read replicas, typically only **once per hour** for expensive tables, so outputs were **≥ 1 hour old**. It relied on an `"updated_at"` watermark, which led to correctness gaps: hard deletes are invisible, missing/incorrect `updated_at` misses changes, intermediate states between polls disappear, cross-table freshness is inconsistent (different high-water marks), and there’s an edge case where frequently updated rows can evade capture.

📄 From the source: Shopify couldn’t simply “poll faster,” because higher frequency would overload the source databases and a batch pipeline still amplifies delays.

📄 From the source: Shopify already used Kafka, so they moved to **log-based CDC** and chose **Debezium** (active project, responsive maintainers, multi-database support). The key insight is that MySQL’s **binlog** already records change events for replication, and CDC can read that stream (typically from a replica) and publish it to Kafka.

📄 From the source: Shopify’s sharding constraint forced a custom topology. Default Debezium would produce one topic per table per shard, so consumers would have to stitch shards. Shopify’s pipeline instead uses: one Debezium connector per shard (Kafka Connect), an SMT (**RegexRouter**) to route per-shard changes into shard-wide topics, and a custom Kafka Streams app to “sift” shard topics into **one topic per logical table**, keyed by primary key and compacted for bootstrapping.

📄 From the source: Results and lessons:

- **Freshness**: p99 source→Kafka latency **< 10s** (replication lag can dominate).
- **Schema governance**: Avro schemas propagate table changes; breaking changes need early warning. Shopify relies on Schema Registry for schemas, discovery, dependency graphs, and lineage.
- **Snapshots/backfills**: Debezium initial snapshots can lock/contend and can block streaming; incremental snapshots are called out as needed.
- **Large records**: Kafka’s default **1 MB** limit required a custom Serde that compresses, and if still too big, writes payloads to **GCS** and streams pointer records.
- **Scale**: **400 TB+** CDC in Kafka; **~150 connectors on 12 Kubernetes pods**; **~65k records/s average** and **100k records/s peaks** during BFCM 2020.
- **Adoption**: a Marketing Engagements pipeline improved freshness from **one day to one hour** by modeling CDC ingest with Beam.

📄 From the source: Next steps included incremental snapshots plus broader adoption of CDC for both streaming and batch workloads (Beam, Kafka Streams, Flink, Materialize).

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| **Longboat** | Shopify’s legacy (company-internal) query-based CDC system that runs periodic per-table queries against MySQL replicas and writes results to cloud storage. |
| **Change Data Capture (CDC)** | Turning database row-level changes (inserts/updates/deletes) into an ordered stream of events so other systems can consume them. |
| **Sharded monolith** | A single logical application backed by many separate database shards (100+ MySQL databases) that each contain a slice of the data. |
| **Query-based CDC** | CDC implemented by periodically running queries like “give me rows where `updated_at > t`,” rather than reading the database log. |
| **Log-based CDC** | CDC implemented by reading the database’s replication log (MySQL binlog) to observe every change event. |
| **MySQL binlog** | The MySQL binary log used for replication, recording change events (DDL/DML) that replicas replay. |
| **Read replica** | A MySQL replica used for read traffic and for CDC reads, to reduce load/locks on primaries. |
| **Replication lag** | The delay between a primary committing a change and a replica applying it; this can increase CDC latency when CDC reads from replicas. |
| **High-water mark (HWM)** | The “latest point” a batch extractor has captured for a table (often a timestamp), used to reason about freshness and consistency. |
| **Soft delete** | A deletion strategy where a row remains but a “deleted” flag is set, so query-based CDC still sees the update. |
| **Hard delete** | A deletion strategy where the row is removed entirely; query-based CDC misses it because there’s nothing to query. |
| **Apache Kafka** | The event log/broker Shopify uses to transport and retain CDC events for many consumers. |
| **Topic** | A named Kafka log. In this post, Shopify targets one topic per logical table (not one per shard). |
| **Partition** | A shard of a Kafka topic that preserves per-partition ordering. Shopify partitions by primary key so all events for a key are ordered together. |
| **Keyed events (by primary key)** | Using the source table’s primary key as the Kafka record key, enabling partitioning and log compaction by key. |
| **Log compaction** | Kafka retention mode that keeps the latest record per key, enabling topics to act like a “materialized latest state” store. |
| **Kafka Connect** | Kafka’s integration framework for running connectors that move data between Kafka and external systems, used to run Debezium. |
| **Debezium connector** | A Kafka Connect source connector that reads MySQL binlog and emits structured change events into Kafka. |
| **Single Message Transform (SMT)** | A Kafka Connect feature to transform records in-flight (e.g., rewrite topic names). |
| **RegexRouter** | A Kafka Connect SMT used here to route each shard’s per-table topics into a single shard-wide topic (topic name rewrite using regex). |
| **Kafka Streams** | A stream processing library used by Shopify to merge/sift shard-wide topics into per-table topics. |
| **Apache Avro** | A schema-based binary encoding used for CDC event payloads, enabling typed records and schema evolution rules. |
| **Schema evolution (compatibility)** | Rules for changing schemas over time without breaking consumers (e.g., add optional fields vs change types). |
| **Schema Registry** | A service (Confluent’s) that stores versions of Avro schemas per topic and enforces compatibility policies. |
| **Kafka ACLs** | Access control rules defining which principals can read/write which topics; Shopify uses them alongside schema registry discovery. |
| **Initial snapshot** | Debezium’s initial full-table read that seeds Kafka with current state before binlog streaming begins. |
| **allow.list** | Debezium configuration listing which tables to capture; adding tables later can lead to missing initial state for those tables. |
| **Incremental snapshot (proposed)** | Shopify’s planned approach to backfill table chunks without long read locks, while reconciling with ongoing binlog events. |
| **Record size limit (1 MB)** | Kafka’s default maximum record size; Shopify hits this due to large blobs stored in MySQL. |
| **Serde** | Serializer/Deserializer logic used by producers/consumers; Shopify uses a custom Serde to compress or externalize large records. |
| **Confluent Avro Converter** | A Confluent component used in Kafka Connect to serialize records to Avro, leveraged inside Shopify’s custom Serde. |
| **GCS (Google Cloud Storage)** | Shopify’s external object storage used for storing too-large payloads, referenced by pointer records in Kafka. |
| **Pointer record** | A Kafka record whose payload is empty/small but whose headers include a pointer (GCS path) to the real payload stored externally. |
| **Bigtable (Google Cloud Bigtable)** | A low-latency, wide-column store used as a serving layer in Shopify’s Merchant Analytics Platform. |
| **Apache Beam** | A unified batch/stream processing model; Shopify cites using it to model CDC ingest streams (e.g., for Marketing Engagements). |

## TL;DR (5 bullets max)

- **Shopify replaced hourly, query-based CDC (Longboat)** with a **log-based CDC pipeline** that reads MySQL binlogs via **Debezium** and publishes changes to **Kafka**.
- **Sharding is hidden from consumers** by merging shard events into **one Kafka topic per logical table**, partitioned by primary key.
- **Compacted topics** let consumers bootstrap “latest state” for a table by replaying the topic, while still seeing every change event.
- Hard production issues weren’t theoretical: **schema changes, snapshot locks, and large records** required platform work (Schema Registry, snapshot mode changes, pointer-to-GCS records).
- At the time of writing, the platform handled **400TB+** CDC data and **100k records/s** peaks, with **p99 < 10s** source-to-Kafka latency.

## 1. Prerequisites — concepts you need first

### CDC and “events vs states”

**What it is:** CDC emits a stream of row-level events (insert/update/delete) instead of periodically exporting “the latest table state.”

**Why it matters here:** Shopify needed correctness (hard deletes + intermediate updates) and freshness without hammering production shards.

**How it works (tiny example):** For `addresses(pk=42)`, log-based CDC can emit three events (insert → update → delete). A polling extractor tends to emit only the latest seen state, and can’t emit a hard delete at all.

### MySQL binlog + replication lag

**What it is:** MySQL writes change events to the binlog; replicas apply them later. Replication lag is the delay between primary commit and replica apply.

**Why it matters here:** Shopify’s CDC reads from replicas, so replica lag can dominate end-to-end CDC latency even if Kafka is fast.

**How it works (tiny example):** If the replica is 4 seconds behind, then no consumer can see a change faster than ~4 seconds (plus connector + Kafka + processing).

### Kafka keys, partitions, and compaction (why Shopify can “bootstrap”)

**What it is:** Ordering is per-partition, so records must be keyed to preserve per-row order. With **compaction**, Kafka retains the latest value per key.

**Why it matters here:** Shopify keys per-table topics by primary key and compacts them so consumers can rebuild “latest table state” by replaying from the beginning.

**How it works (tiny example):** If all `pk=42` events share key `42`, they land on one partition in order; compaction eventually retains only the newest record for key `42` (plus delete markers where applicable).

### Kafka Connect + Debezium

**What it is:** Kafka Connect runs connectors; Debezium is a connector that reads MySQL binlog and produces structured change events.

**Why it matters here:** Shopify’s “single blessed route” turns extraction into configuration (per-shard connectors + transforms) instead of custom polling code.

**How it works (tiny example):** One connector per shard reads binlog positions, publishes to Kafka, and applies SMTs (like RegexRouter) to fit Shopify’s topic naming/merging topology.

## 2. The problem

📄 From the source: Shopify needed to bridge two parallel data platforms into one unified extraction pipeline, driven by merchant-facing freshness and correctness requirements.

### Requirements (functional + non-functional)

- **Functional**
  - Capture **every insert/update/delete** from the core monolith’s MySQL shards.
  - Provide changes as a stream suitable for both analytics and product features.
  - Make sharding invisible to downstream consumers (consume one topic per logical table).
- **Non-functional**
  - **Freshness**: near real time (p99 source-to-Kafka < 10s reported).
  - **Correctness**: don’t miss deletes or intermediate updates.
  - **Operational safety**: avoid overwhelming production databases with constant heavy queries.
  - **Extensibility**: future support for non-MySQL sources.

### Previous architecture and why it broke

📄 From the source: Longboat’s batch query model was at its scaling edge:

- High query load limits frequency (hourly per table).
- Correctness gaps: hard deletes, intermediate states, `updated_at` reliance, “missed row” edge case.
- Inconsistent freshness across tables makes downstream joins hard to reason about.
- Batch scheduling amplifies delays and failures.

### Why the new design is necessary

📄 From the source: Business and product needs moved toward “what’s happening now,” and Shopify wanted to unlock event-driven applications without pulling more directly from operational databases.

🧠 Engineering knowledge: Once freshness requirements get into seconds/minutes, “polling the database harder” tends to fail both economically (too expensive) and technically (contention/locks, heavy reads, variance). Log-based CDC shifts the work to a sequential log reader that naturally observes every change once.

## 3. The solution at a glance

```mermaid
flowchart LR
  subgraph MySQL["MySQL shard (one of 100+)"]
    P["Primary"]
    R["Read replica(s)"]
    P -->|"replicate via binlog"| R
  end

  subgraph KC["Kafka Connect cluster (Kubernetes)"]
    D["Debezium connector (one per shard)"]
    SMT["SMT: RegexRouter"]
    D --> SMT
  end

  subgraph Kafka["Kafka cluster"]
    S1["Topic: shard_1_events (per shard)"]
    ST["Kafka Streams app: merger/sifter"]
    T1["Topic: addresses (per logical table, compacted)"]
    T2["Topic: users (per logical table, compacted)"]
  end

  SR["Schema Registry (Avro schemas)"]
  GCS["GCS (large-record payloads)"]
  C["Consumers (streaming + batch resolvers + serving)"]

  R -->|"read binlog"| D
  SMT --> S1
  S1 --> ST
  ST --> T1
  ST --> T2
  T1 --> C
  T2 --> C
  SR --- D
  SR --- C
  D -->|"oversize payloads via Serde"| GCS
  C -->|"dereference pointer records"| GCS
```

📄 From the source: Shopify runs one Debezium connector per shard, routes each shard’s table events into a shard-wide topic, then uses a custom Kafka Streams app to merge shards into one topic per logical table. Those per-table topics are keyed by primary key and use compaction so consumers can bootstrap latest state. Avro + Schema Registry manage schemas, and large records are externalized into GCS with pointer records.

## 4. How it works — step by step

### Running example: an address update across a sharded monolith

We’ll trace one row in the `addresses` table:

- **Shard:** `shopify_shard_17`
- **Primary key:** `address_id = 42`
- **Change:** buyer edits city from “Toronto” → “Ottawa”

### Numbered flow (end to end)

1. **Write happens**: The monolith updates `addresses` in `shopify_shard_17`’s MySQL primary.
2. **Binlog records it**: MySQL appends the row-change event to the shard’s binlog.
3. **Replica applies it**: The read replica pulls the binlog entry and applies it (subject to replication lag).
4. **Debezium reads it**: The Debezium connector for shard 17 reads the binlog position and emits a CDC event.
5. **RegexRouter rewrites topics**: Instead of `shopify_shard_17.addresses`, the connector routes the record into `shopify_shard_17_events`.
6. **Streams merger “sifts” it**: The Kafka Streams app consumes `shopify_shard_17_events`, recognizes it as an `addresses` change, and writes it to the global `addresses` topic.
7. **Partitioning preserves row order**: The `addresses` topic key is `address_id=42`, so all events for that row go to one partition in order.
8. **Compaction maintains latest state**: Over time, Kafka compaction removes older versions, keeping the latest record for key `42`.
9. **Consumers react**: A serving pipeline (e.g., merchant analytics) consumes `addresses` and updates its materialized view/store. If the record is too large, the consumer dereferences the pointer to GCS.

### Sequence diagram

```mermaid
sequenceDiagram
  participant App as Shopify monolith
  participant MyP as MySQL primary (shard_17)
  participant MyR as MySQL read replica (shard_17)
  participant Conn as Debezium connector (shard_17)
  participant ShardTopic as Kafka topic: shard_17_events
  participant Streams as Kafka Streams merger
  participant TableTopic as Kafka topic: addresses
  participant Cons as Consumer

  App->>MyP: UPDATE addresses[42].city = Ottawa
  MyP->>MyR: Replicate via binlog
  MyR->>Conn: Binlog event available
  Conn->>ShardTopic: Emit CDC record (key=42)
  ShardTopic->>Streams: Consume shard event stream
  Streams->>TableTopic: Write record to addresses topic (key=42)
  TableTopic->>Cons: Consume and apply to downstream state
```

## 5. Deep dive — internals

### Longboat: why query-based CDC hit a wall

In simple terms: Longboat (Shopify-internal) polls replicas with `updated_at` queries. It can’t reliably represent “every change” and it can’t run fast enough without hurting the source.

📄 From the source: Longboat runs per-table queries (no joins) on read replicas and writes extracts to cloud storage; expensive tables run at most hourly, so data is ≥ 1 hour old.

#### Figure 1 (recreated): Longboat overview

```mermaid
flowchart LR
  subgraph Shards["MySQL shards (read replicas)"]
    S1["Shard 1"]
    S2["Shard 2"]
    SN["Shard N"]
  end
  L["Longboat (batch query jobs)"] -->|"write extracts"| CS["Cloud storage"]
  S1 -->|"SELECT changed rows"| L
  S2 -->|"SELECT changed rows"| L
  SN -->|"SELECT changed rows"| L
  CS -->|"downstream joins / snapshots"| DW["Warehouse tables"]
```

#### Figure 2 (recreated): `updated_at` windowing

```text
01:00 job => rows with 00:00 < updated_at <= 01:00
02:00 job => rows with 01:00 < updated_at <= 02:00
```

📄 From the source: This model misses hard deletes, can miss updates when `updated_at` isn’t touched, collapses intermediate states, and yields inconsistent table-by-table high-water marks.

#### Figure 3 (recreated): Soft vs hard delete

```mermaid
flowchart TD
  A["Row exists"] -->|"soft delete (flag update)"| Seen["Query-based CDC can capture"]
  A -->|"hard delete (row removed)"| Missed["Query-based CDC misses"]
```

#### Figure 4 (recreated): Missed update when `updated_at` not changed

```text
UPDATE users SET name='Eli' WHERE id=10  -- updated_at unchanged
Next extract WHERE updated_at > last_run => misses the change forever
```

### Debezium + Kafka Connect: turning 100+ shards into table streams

In simple terms: Shopify runs one Debezium connector per shard, then merges shard outputs so consumers see one topic per logical table (not one per shard).

📄 From the source: Default Debezium would create one topic per table per shard. Shopify instead routes each shard into a shard-wide topic, then uses a Kafka Streams app to sift into per-table topics.

#### Figure 5 (recreated): One shard’s path

```mermaid
flowchart LR
  R["MySQL replica (shard_1)"] -->|"binlog"| D["Debezium connector"]
  D -->|"SMT: RegexRouter"| ShardTopic["shopify_shard_1_events"]
  ShardTopic --> Streams["Kafka Streams sifter"]
  Streams --> Users["users (logical table topic)"]
  Streams --> Products["products (logical table topic)"]
```

#### Figure 6 (recreated): Fan-in across shards

```mermaid
flowchart TD
  S1["shard_1_events"] --> M["Streams merger/sifter"]
  S2["shard_2_events"] --> M
  SN["shard_N_events"] --> M
  M --> Tusers["users (compacted)"]
  M --> Taddr["addresses (compacted)"]
```

📄 From the source: Output topics are keyed by primary key and compacted so consumers can bootstrap table “latest state,” and latency from source→Kafka is p99 < 10s.

### Schemas + Schema Registry: contracts and blast radius

In simple terms: CDC exposes table schemas to many consumers, so schema changes become a coordination problem.

📄 From the source: Shopify uses Avro schemas derived from table definitions, and uses Schema Registry for storage, discovery, dependency graphs, and lineage.

```mermaid
flowchart LR
  Prod["Connect/Debezium"] -->|"register schema"| SR["Schema Registry"]
  SR -->|"compatibility gate"| Gate{"OK?"}
  Gate -->|"yes"| Topic["Topic data flows"]
  Gate -->|"no"| Stop["Breakage risk, coordinate rollout"]
  Cons["Consumers (identified via ACLs)"] -->|"fetch schema"| SR
  SR -->|"who consumes what?"| Graph["Dependency graph"]
```

### Snapshots and backfills: seeding compacted topics safely

In simple terms: “Start with a snapshot, then stream” sounds easy, but snapshots can lock/contend and can stall binlog streaming for hours on huge tables.

📄 From the source: Debezium’s initial snapshots can hold read locks, take hours, block streaming, and don’t work well when tables are added later (missing initial state). Shopify calls out incremental snapshots as needed.

```text
Bad case: snapshot runs for hours => streaming freshness regresses by "snapshot duration"
```

### Large records: pointer records to GCS

In simple terms: If a CDC record is bigger than Kafka’s limits, put the payload in object storage and stream a pointer.

📄 From the source: Shopify chose GCS pointer records via a custom Serde (compress; if still too big, store payload in GCS and publish header pointer). This requires encryption, ACL alignment, and correct deletion when compaction removes keys.

#### Figure 7 (recreated): Chunking option (evaluated)

```mermaid
flowchart LR
  P["Producer"] -->|"chunk 1..N"| K["Kafka topic"] --> C["Consumer reassembles"]
```

#### Figure 8 (recreated): Pointer option (chosen)

```mermaid
flowchart LR
  Serde["Producer/Serde"] -->|"pointer record"| K["Kafka topic"]
  Serde -->|"store payload"| GCS["GCS"]
  K --> Cons["Consumer/Serde"] -->|"fetch payload"| GCS
```

## 6. Scaling & performance math

📄 From the source: Reported production scale includes:

- **400 TB+** CDC data stored in Kafka
- **~150** Debezium connectors
- **12** Kubernetes pods running Kafka Connect
- **~65,000 records/s average**, spikes to **100,000 records/s** (BFCM 2020)
- **p99 < 10 seconds** source-to-Kafka latency

### Throughput → storage (back-of-envelope)

💭 Assumption / hypothetical: average CDC record is 1 KB on the wire (ignoring pointer-record payloads).

- 65k records/s ≈ 65 MB/s ≈ **5.6 TB/day**
- 100k records/s ≈ **8.6 TB/day**

🧠 Engineering knowledge: With **time-based retention**, stored bytes grow with event rate × retention. With **compaction**, steady-state bytes are closer to “distinct keys × latest value size,” while event rate mainly drives broker IO and compaction work.

### Where p99 < 10s can be spent (typical components)

💭 Assumption / hypothetical: replica lag (0–5s) + connector processing (0–2s) + Kafka publish (0–1s) + merger (0–2s). The dominant contributor often shifts between replica lag, Connect throughput, merger capacity, and broker compaction pressure.

## 7. Design decisions & alternatives

### Query-based vs log-based CDC (why log-based wins here)

| Option | Pros | Cons | When to choose |
|---|---|---|---|
| Query-based CDC (Longboat-style) | Simple concept, easy to start, works without binlog access | Misses hard deletes and intermediate states, heavy DB load, unclear cross-table freshness consistency | Small datasets, low freshness needs, or when DB logs aren’t accessible |
| Log-based CDC (Debezium/binlog) | Captures every change, naturally supports deletes, near-real-time possible | Operational complexity, schema coupling, snapshot/backfill challenges | High correctness + freshness needs, desire to power many downstream consumers |

### Debezium vs Maxwell/DIY

📄 From the source: Shopify compared Debezium, Maxwell’s Daemon, Spinal Tap, and a DIY approach; Debezium won due to activity, maintainers, and multi-database support.

🧠 Engineering knowledge: Common tradeoffs:

- Debezium: mature ecosystem, Connect integration, multiple DBs, standard envelopes.
- Maxwell: simpler for MySQL only, different operational characteristics.
- DIY: maximum control, but highest engineering/maintenance cost (and hardest correctness story).

### Topic-per-table-per-shard vs merge-to-logical-table

| Topology | What it looks like | Pros | Cons |
|---|---|---|---|
| Default Debezium | `shard_1.users`, `shard_2.users`, ... | Simple ingestion path | Consumers must stitch shards, topic count explodes, harder discovery/governance |
| Shopify design | shard-wide topics + merger → `users` | Consumers read one topic per logical table; sharding hidden | Requires a merger service and strict key/schema discipline |

### Large-record handling options

| Option | Pros | Cons | Shopify choice |
|---|---|---|---|
| Split into chunks in Kafka | No external store required | Consumer complexity, language-specific reassembly, brittle with batching | Evaluated, not chosen |
| Externalize to object storage | Simple consumers, solves arbitrary size | Another dependency, ACL alignment, lifecycle deletion | Chosen (GCS pointer records) |

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Replica falls behind (replication lag spikes) | CDC latency metrics; replica lag monitoring | p99 source→Kafka increases; freshness SLA violated | Scale replica resources; reduce load; fail over to healthier replica | Capacity planning; alerting; isolate CDC replica from heavy reads |
| Connector crash/restart | Kafka Connect task status; offsets/binlog position checkpoints | Temporary gaps; possible duplicates depending on semantics | Restart connector; replay from last committed offset | Run Connect with HA; set proper offset storage; chaos testing |
| Breaking schema change in source table | Schema Registry compatibility checks; consumer errors | Consumer outages or bad data; broad blast radius | Roll back schema change or deploy consumer fixes; version pinning | Governance and early warnings; automated dependency graphs |
| Snapshot locks cause contention | DB lock metrics; slow query/lock wait time | Increased DB latency; potential production impact | Move snapshot to replica; use improved snapshot mode | Prefer incremental snapshots; schedule snapshots off-peak |
| Adding tables later causes missing initial state | Consumer sees incomplete compacted topic | Incorrect “latest state” bootstraps | Backfill via snapshot/incremental snapshot | Strong onboarding tooling; enforce snapshot/backfill before enabling consumers |
| Oversized records exceed Kafka limit | Producer/connector errors; Serde metrics | Dropped events or connector failures if unhandled | Externalize to GCS; republish pointer records | Avoid blobs in OLTP; enforce size budgets; compression |
| GCS object missing for pointer record | Consumer fetch failure; error logs | Consumer can’t process that record; data gap | Restore object from backups or re-extract; dead-letter queue | Lifecycle coupling between Kafka compaction and GCS deletes; checksums |
| Compaction removes tombstones too early | Stale “deleted” keys reappear in materialized views | Serving layer shows phantom rows | Reprocess from source; adjust compaction settings | Correct tombstone retention; consumer delete semantics tests |

## 9. Critical evaluation

### Strengths

- **Correctness-first extraction**: log-based CDC addresses the core gaps (hard deletes, intermediate state).
- **Consumer ergonomics**: one topic per logical table is a big usability win in a sharded world.
- **Bootstrapping via compaction**: compacted topics are a pragmatic “state distribution” mechanism.
- **Real scale evidence**: the blog provides concrete numbers (latency, throughput, footprint).

### Weaknesses / hidden assumptions

- **Schema coupling**: CDC exposes internal table schemas externally; this is organizationally hard to manage long term.
- **Bootstrap/backfill remains hard**: snapshots lock and don’t scale, incremental snapshots are still “planned,” not solved in the post.
- **Merger correctness and evolution**: the custom Kafka Streams merger becomes a critical correctness component with its own versioning and failure modes.
- **Externalized payloads**: pointer-to-GCS introduces a second storage plane; ACL alignment and lifecycle management must be perfect.

### Improvements worth considering (general patterns)

🧠 Engineering knowledge:

- Introduce a stable “public schema” layer (contract-first streams) rather than exposing raw table schemas when feasible.
- Add a standardized backfill service (incremental snapshots) with explicit SLAs and safety rails.
- Formalize per-topic data quality checks: monotonic offsets, schema compatibility gates, late/duplicate event detection.

## 10. Interview angle (Staff / Principal)

### How to present this design

Tell it as a requirements-driven migration:

- Start with the business need: **fresh, correct analytics** and a unified extraction path.
- Explain why query-based CDC fails at scale (hard deletes, intermediate states, load).
- Propose log-based CDC, then focus on Shopify’s unique constraint: **100+ shards** and consumer usability.
- Describe the **fan-in topology** (one connector per shard, shard-wide topics, merger to per-table topics).
- Close with operational lessons: schema governance, snapshots/backfills, large record strategy, scale numbers.

### Follow-up questions (with model answers)

**Q1: Why not keep one topic per shard per table and let consumers merge?**  
Answer: You can, but it pushes sharding complexity to every consumer, increases topic sprawl, and complicates discovery/governance. Centralizing the merge creates one consistent abstraction and reduces duplicated consumer logic.

**Q2: How do you guarantee ordering and correctness for updates?**  
Answer: You guarantee per-row ordering by keying events with the table primary key and partitioning by that key. Consumers apply idempotent upserts by key. Cross-row or cross-table ordering is not guaranteed and should not be assumed.

**Q3: What happens if a consumer starts from scratch?**  
Answer: With compacted per-table topics keyed by primary key, the consumer can replay from the beginning to reconstruct the latest state for every key, then continue consuming live updates.

**Q4: What’s the hardest unsolved part in the blog?**  
Answer: Backfills/bootstraps for huge tables without locks and without blocking binlog consumption. The post calls out incremental snapshots as needed but not yet fully delivered.

**Q5: How do you manage schema changes safely?**  
Answer: Use a schema registry with enforced compatibility rules, dependency tracking, and proactive notifications. Avoid breaking changes when possible. For unavoidable breaking changes, coordinate rollouts and versioned topic contracts.

**Q6: What risks does the large-record GCS pointer approach add?**  
Answer: It adds a second failure domain (object storage), requires strict ACL alignment, and demands lifecycle coupling between Kafka retention/compaction and object deletion to avoid leaks or missing data.

### Common mistakes candidates make

- Treating Kafka ordering as global rather than partition-scoped.
- Assuming compaction is immediate and deterministic; it’s eventually applied.
- Underestimating schema coupling and org/process costs.
- Ignoring backfill/snapshot strategy as “just an implementation detail.”

## 11. Key insights & reusable patterns

- **Polling → streaming is a correctness upgrade**, not just a latency upgrade.
- **Hide sharding behind a stable event contract** (one topic per logical table) to keep consumers simple.
- **Compacted topics can act as a state distribution mechanism** when keyed correctly.
- **Schema governance is the real long-term battle** for CDC platforms.
- **Large payload strategies must be end-to-end**, including security and deletion semantics.

## 12. Common misconceptions

- **“CDC automatically means real time.”** CDC latency can still be dominated by replication lag, connector throughput, or downstream processing.
- **“Compacted topics are a database.”** They can bootstrap state, but they don’t replace query engines, indexes, or transactional semantics.
- **“Schema registry solves schema problems.”** It helps, but organizational coordination and breaking-change discipline are still required.
- **“Snapshots are a one-time problem.”** Backfills and re-snapshots happen repeatedly in real operations (data loss, new tables, new consumers).

## 13. Revision cheat sheet

- **Old world (Longboat)**: hourly per-table `updated_at` queries → misses hard deletes, misses intermediate updates, stresses DBs.
- **New world (CDC)**: MySQL binlog → Debezium (Connect) → Kafka.
- **Key topology trick**: 100+ shards → shard-wide topics → Kafka Streams merger → **one topic per logical table**.
- **Correctness trick**: key by primary key → per-row ordering + compaction.
- **Operational hot spots**: schema changes, initial snapshots/backfills, large records.
- **Numbers to remember**: 400TB+ Kafka CDC storage, 150 connectors/12 pods, 65k–100k records/s, p99 < 10s.

## 14. Self-test questions

1) What is CDC, in one sentence?
<details><summary>Answer</summary>
CDC turns row-level database changes (insert/update/delete) into an ordered event stream that downstream systems can consume.
</details>

2) Why does query-based CDC miss hard deletes?
<details><summary>Answer</summary>
Because after a hard delete the row no longer exists to be returned by a polling query, so there is nothing to extract.
</details>

3) Why does Shopify key/partition per-table topics by primary key?
<details><summary>Answer</summary>
Kafka ordering is per-partition. Using the primary key as the record key routes all events for one row to the same partition, preserving per-row order.
</details>

4) What does log compaction enable for CDC consumers?
<details><summary>Answer</summary>
Compaction retains the latest record per key, so replaying the topic can reconstruct “latest table state” (useful for bootstrapping).
</details>

5) Why are schema changes painful in CDC systems?
<details><summary>Answer</summary>
CDC exposes internal table schemas to many consumers, so a breaking schema change can break deserialization/semantics across many systems at once.
</details>

6) Why are initial snapshots tricky at Shopify scale?
<details><summary>Answer</summary>
Snapshots can hold read locks/contend, take hours on huge tables, and can delay binlog streaming, causing large freshness regressions.
</details>

7) Why does Shopify use pointer records to GCS for large rows?
<details><summary>Answer</summary>
Kafka has record size limits (default ~1MB). Shopify externalizes oversize payloads to GCS and streams a pointer so consumers can fetch/decompress the real data.
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Title + thesis | Move from query-based CDC to log-based CDC with Debezium + Kafka | 📰; §2–§5 |
| Data platforms context | Warehouse + Merchant Analytics Platform existed in parallel | 📰 |
| Unification requirements | Access monolith data, freshness, correctness | 📰; §2 |
| Longboat overview | Query-based CDC via per-table replica queries; ≥1h freshness | 📰; §5 Longboat + Fig 1/2 |
| Longboat correctness gaps | Hard deletes, `updated_at`, intermediate states, HWM inconsistency | 📰; §5 Fig 3/4; Keywords (HWM) |
| Tool choice | Debezium chosen over alternatives; reads MySQL binlog | 📰; §1 prereqs; §7 |
| Sharding challenge | Default per-shard topics don’t work for consumers | 📰; §5 Debezium topology |
| Figure 5 | Connector → RegexRouter → shard topic → sifter → per-table topics | §5 Fig 5 |
| Figure 6 | Fan-in across 100+ shards to logical table topics | §5 Fig 6 |
| Keying/ordering | Partition by primary key so per-row order preserved | 📰; §1; §4 |
| Compaction/bootstrap | Compacted per-table topics support bootstrapping latest state | 📰; §1; §5 |
| Schema + registry | Avro schemas, breaking changes, Schema Registry discovery/lineage | 📰; §5 Schemas + diagram |
| Snapshots | Initial snapshots cause locks/contend and can delay streaming; incremental snapshots needed | 📰; §5 Snapshots |
| Large records | Kafka 1MB limit, option tradeoff, pointer-to-GCS chosen | 📰; §5 Fig 7/8; §7 |
| Operating scale numbers | 400TB+ stored, 150 connectors/12 pods, 65k–100k records/s, p99 <10s | 📰; §6; Cheat sheet |
| Adoption example | Marketing Engagements improved 1 day → 1 hour freshness | 📰; TL;DR |
| Missing snippet | “Example Debezium record” code block absent from cached copy | Access notes |

## References

- [Capturing Every Change From Shopify’s Sharded Monolith](https://shopify.engineering/capturing-every-change-shopify-sharded-monolith)

