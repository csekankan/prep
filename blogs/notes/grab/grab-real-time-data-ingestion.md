# Real-time data ingestion in Grab — Explained

> **Source:** [Real-time data ingestion in Grab](https://engineering.grab.com/real-time-data-ingestion) · Grab Engineering · 14 Mar 2022  
> **Concept:** 04-streaming-cdc-and-queues  
> **Related sources used:** none  
> **Access notes:** Source was provided as local cached text (no web fetch). The post references multiple figures; images weren’t captured, so diagrams below are reconstructed from the text. Figures 2–3 (“binlog record schema” and “DynamoDB stream record schema”) are mentioned but their field tables are not present in the cached text, so the schema tables here are partial reconstructions (labelled). The post also says “In our next blog…” about ordering and custom partitioning; a web search of engineering.grab.com (Nov 2026) found no such follow-up, so it appears never to have been published. Closest related Grab posts: [How Kafka Connect helps move data seamlessly](https://engineering.grab.com/kafka-connect) and [The Hugo evolution](https://engineering.grab.com/one-click-data-ingestion-platform-with-apache-flink).  
> **Reading time:** ~55 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: Grab runs many services, and those services use different databases: MySQL, Aurora, and DynamoDB. Over time, many teams wanted to consume **real-time changes** in those databases (inserts/updates/deletes) to drive decisions for “hundreds of teams”.

📄 From the source: Historically, service teams often wrote each transaction **twice**:
- once into the service’s database (the “source of truth”), and
- once into Kafka (to communicate between services and to keep audit logs).

📄 From the source: That “dual write” approach causes practical problems:
- **Data integrity risk**: if one write succeeds and the other fails, Kafka and the DB disagree.
- **Schema maintenance burden**: teams have to maintain the Kafka message schema in producer code (the blog mentions a “Golang writer” and the need to register/modify mapped table schemas).

📄 From the source: You might ask: “why not use one distributed transaction across Kafka and the database?” Grab says that doesn’t work because **Kafka can’t be enlisted in distributed transactions**, so you can still end up with “data persisted in the DB but no corresponding message in Kafka”.

📄 From the source: Grab’s answer is **real-time ingestion**: capture database changes from the database’s own change stream (MySQL/Aurora binlog, DynamoDB streams) and push those changes into Kafka. With that, teams no longer need to write twice, and they get:
- better **schema evolution** (Kafka inherits schema changes from the DB), and
- **guaranteed data consistency** between DB and Kafka (in the sense that Kafka is derived from the DB change log rather than application code trying to mirror it).

📄 From the source: While designing the platform, Grab identified three high-priority goals:
- make transactional data available in real time at scale,
- capture audit trails for a database, and
- eliminate “burst reads” on databases caused by SQL-based ingestion.

📄 From the source: The architecture has four main components:
- **Stream data storage**
- **Event producer**
- **Message queue** (Kafka)
- **Stream processor**

📄 From the source: Stream storage is the database-native transaction/change log:
- For **MySQL/Aurora**, transaction data is stored in **binlog** files “in sequence and rotated”, so it provides a **global order**. That means when downstream consumers replay logs, the order reflects the real-time ordering of transactions (example in the blog: consumer A’s order at 12:01:44 always appears before consumer B’s order at 12:01:45).
- For **DynamoDB**, stream storage is **partitioned**. Changes to the same record land in the same partition and preserve a consistent order **within that partition**, but there is no single global order across all records. So replay might show B’s order before A’s even if A happened first.

📄 From the source: Grab chose stream record formats that include “before and after” images:
- MySQL `binlog_format=ROW`
- DynamoDB stream view type `NEW_AND_OLD_IMAGES`
These capture detailed record-level changes.

📄 From the source: The **event producer** is what reads the stream storage and publishes changes into Kafka.
- For MySQL/Aurora, Grab evaluated **Debezium**, **Maxwell**, and **Canal**, and chose **Debezium** because it integrates deeply with **Kafka Connect** and could be extended to other systems for moving large datasets in/out of Kafka.
- For DynamoDB, Grab considered a Kafka Connect-based connector approach (an open-source “custom DynamoDB connector”), but rejected it because it “spawns only a single thread task to process all shards of a given DynamoDB table”, which hurts latency when write traffic surges.
- Instead, Grab chose **AWS Lambda** as the event producer for DynamoDB streams: Lambda scales concurrency based on traffic, and the trigger frequency can be tuned.

📄 From the source: **Kafka** is the message queue. Grab encodes messages in **Protobuf**.

📄 From the source: The **stream processor** consumes Kafka messages and writes to **S3 every minute**. The blog notes that Spark and Flink are common processors, but Grab uses a **Golang library** to handle the traffic. (Later, the blog names an internal Coban “archiver” library that dumps data from Kafka on a minute-level frequency.)

📄 From the source: Grab highlights four use cases for real-time ingestion:

1) **Data pipelines**
- Grab runs “thousands of pipelines hourly”.
- Some tables grow big enough that SQL-based extraction causes **read spikes** on production DBs, draining CPU/memory and harming other services.
- SQL extraction often needs indexes on `created_at`, `updated_at`, `id`; missing indexes either cause high resource usage or fail.
- Adding indexes to a huge table is costly (disk for the index, memory residency; also operational cost to build/maintain).
- With real-time ingestion, pipelines can consume incrementally over time rather than spiking reads.
- Grab says you can “spawn a new connector, archiver … and compaction job” to move table records from binlog → Kafka → data lake destination table.

2) **Drive business decisions**
- In a microservice world, Grab uses the **Saga pattern** (a big business transaction is a series of DB transactions) and services communicate via Kafka.
- A Grab Search team blog (referenced but not included here) used Debezium to map each MySQL table to a Kafka topic, then build an Elasticsearch index.
- With this approach, Grab reports: no data loss (even DB admin tool changes get captured), natural schema evolution (Kafka inherits new MySQL schema), no producer code changes for consistency, and **90% reduction in database reads** (including Data Synchronisation Platform efforts).
- For GrabFood and DynamoDB, the same advantages apply, plus Lambda parallelism that auto-scales and adjustable trigger frequency.

3) **Database replication**
- For disaster recovery, Grab enables DynamoDB streams on “tier 0 and critical” tables and propagates `insert/delete/modify` to DR tables in another availability zone.
- For migrations/replication, Grab mentions using the **strangler fig pattern**: incrementally grow the new system on top of the old, shift traffic gradually, then remove the old.

4) **Deliver audit trails**
- Audit trails help with regulatory requirements and with ML use cases like fraud detection.
- Grab shows an audit trail delivery flow (diagram reconstructed below).

📄 From the source: In summary, the platform:
- boosts pipelines by reducing read pressure,
- enables real-time decisions efficiently,
- supports replication across regions/zones, and
- delivers audit trails for full history or fraud detection.

📄 From the source: Since launch, Grab added operational enhancements for onboarding, data quality, freshness, etc., and plans to unify internal tools and extend ingestion to Azure and GCP, with multi-catalog and multi-tenancy support.

📄 From the source: The blog teases a next post that will “drill down” into ordering and custom partitioning. That next post is not included in the cached source we were given.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Change Data Capture (CDC) | Capturing inserts/updates/deletes from a database’s change log and emitting them as an ordered event stream. |
| Dual write | Writing the same logical change to two systems (DB + Kafka) inside application code, risking inconsistency if one write fails. |
| Distributed transaction (2PC) | Coordinating a single atomic commit across multiple systems, typically via a transaction coordinator; the blog notes Kafka isn’t enlisted here. |
| Outbox pattern | A CDC-friendly alternative to dual write, storing events in a DB table as part of the DB transaction and emitting them asynchronously (explained in prerequisites). |
| Stream storage | The database-native change stream: MySQL/Aurora binlog or DynamoDB Streams. |
| MySQL `binlog` | MySQL’s binary log containing ordered change events, used for replication and CDC. |
| Binlog rotation | Rolling binlog files as they fill up; requires consumers to track positions to avoid missing data. |
| `binlog_format=ROW` | MySQL binlog mode that records row-level before/after changes, enabling accurate CDC. |
| Global order | A single total order of events across the whole stream (MySQL binlog provides this per server). |
| DynamoDB Streams | DynamoDB’s ordered change log delivered as multiple shards/partitions, ordered per-shard rather than globally. |
| Shard (DynamoDB streams) | A partition of the DynamoDB stream; events are ordered within a shard, and shards scale as throughput changes. |
| `NEW_AND_OLD_IMAGES` | DynamoDB stream view that includes both pre-change and post-change item images. |
| Event producer | Component that reads the change log and publishes events into Kafka. |
| Debezium | Open-source CDC platform that reads DB logs (e.g., MySQL binlog) and produces change events, commonly via Kafka Connect. |
| Kafka Connect | Kafka framework for running connectors that ingest from/extract to external systems with managed offsets and scaling. |
| Connector task | A unit of work inside Kafka Connect; the blog notes an evaluated DynamoDB connector used a single-thread task. |
| Maxwell | A MySQL binlog parser/CDC tool that can publish changes to Kafka (evaluated by Grab). |
| Canal | Alibaba’s MySQL binlog incremental subscription tool; another CDC option evaluated by Grab. |
| AWS Lambda | Serverless compute used here to process DynamoDB stream records and push them into Kafka, scaling concurrency with load. |
| Trigger frequency | How often Lambda is invoked from a stream trigger; impacts latency vs cost (blog says it’s adjustable). |
| Kafka topic | A named log of messages; in this design, often one topic per DB table (as described in the referenced Grab Search use case). |
| Kafka partition | A shard of a topic that provides ordering within the partition and parallelism across partitions. |
| Consumer group | A set of consumers that share partitions to scale processing while keeping per-partition ordering. |
| Protobuf | A binary serialization format; Grab encodes Kafka messages in Protobuf. |
| Stream processor | Service that consumes Kafka and writes to sinks like S3; Grab uses a Golang library. |
| S3 data lake | Object storage used to store ingested changes and build downstream tables/pipelines. |
| Coban archiver | 📄 From the source: internal Golang library that dumps data from Kafka at minute-level frequency. |
| Compaction job (data lake) | Batch job that merges CDC events into a “latest state” table (upserts/deletes) for analytics consumption. |
| Freshness | Operational SLO for how up-to-date downstream data is vs the source DB; mentioned as an ops feature area. |
| Audit trail | A complete history of changes to records for compliance/forensics/ML features. |
| Saga pattern | Microservice transaction pattern where a business workflow is a sequence of local transactions with compensations. |
| Elasticsearch index | Search-optimized data structure built from ingested changes; used in the referenced Grab Search example. |
| Disaster recovery (DR) replication | Replicating critical tables to another zone/region using the change stream. |
| Strangler fig pattern | Migration approach that incrementally routes traffic to the new system while the old remains running. |
| Exactly-once (goal) | Each source change is reflected once in the derived stream/sink (no drops, no duplicates), typically achieved with offsets + idempotent sinks. |
| Ordering (future post) | The blog hints they’ll discuss ordering guarantees and custom partitioning in a follow-up not included here. |

## TL;DR (5 bullets max)

- **Grab moved from “dual write” (DB + Kafka) to CDC-based ingestion**, deriving Kafka events directly from MySQL/Aurora binlogs and DynamoDB Streams.  
- **Debezium + Kafka Connect** is used for MySQL/Aurora; **AWS Lambda** is used for DynamoDB Streams to scale with shard/traffic dynamics.  
- **Ordering differs by source**: MySQL binlog gives global order, DynamoDB streams give per-partition order only—important for downstream correctness.  
- **Downstream processors write to S3 every minute**, enabling incremental pipelines, audit trails, DR replication, and near-real-time decisioning without hammering production DBs.  
- The platform reduces operational burden: **schema evolution comes “for free”** from the DB schema, and Grab reports **~90% fewer DB reads** in a referenced search ingestion use case.

## 1. Prerequisites — concepts you need first

### CDC vs dual write (and why Kafka can’t save you)
**What it is:** CDC reads the database’s own change log and emits a stream of changes. Dual write emits events from application code while also writing to the DB.  
**Why it matters here:** Grab’s key motivation is to avoid DB/Kafka divergence when one of two writes fails.  
**How it works (tiny example):**  
💭 Assumption / hypothetical: You create order `O-7` and also want a Kafka event.
- Dual write: app does `INSERT orders(O-7)` then `produce(order_created O-7)`. If producing fails, Kafka misses `O-7`.
- CDC: app only does `INSERT orders(O-7)`. Later, CDC reads that insert from the binlog and produces `order_created O-7`.  
🧠 Engineering knowledge: CDC doesn’t magically eliminate all issues—you still need correct offset tracking and idempotent downstream consumers—but it aligns Kafka with the DB’s “source of truth”.

### MySQL binlog in `ROW` format
**What it is:** MySQL’s binlog is a sequential log of changes; `ROW` format records row-level changes rather than SQL statements.  
**Why it matters here:** Grab selects `ROW` so downstream gets “before/after” row images needed for audit trails and correct upserts/deletes.  
**How it works (tiny example):**  
If a row changes from `(id=7, status='PLACED')` to `(id=7, status='PREPARING')`, a row-based change event can include both images. A consumer can then:
- update a “current state” table (set status to `PREPARING`), and
- append a record to an audit log (“status changed from PLACED → PREPARING at time T”).

### DynamoDB Streams shard ordering
**What it is:** DynamoDB Streams is an ordered change stream split into shards; ordering is guaranteed within a shard (typically per partition key), but not globally across shards.  
**Why it matters here:** The blog calls out that replay order can differ from wall-clock ordering across records, which affects downstream assumptions (e.g., “latest event wins” logic).  
**How it works (tiny example):**  
💭 Assumption / hypothetical: Two items have different partition keys: `PK=A` and `PK=B`. Updates to `A` and `B` may be in different shards. During replay, you might read `B@12:01:45` before `A@12:01:44`, even though `A` happened first.

### Kafka partitions, offsets, and consumer groups
**What it is:** Kafka stores ordered logs per partition; consumers track offsets to resume from the last processed message. Consumer groups scale out by assigning partitions to members.  
**Why it matters here:** Grab’s platform depends on Kafka as the “buffer + fanout” layer between CDC producers and many downstream consumers.  
**How it works (tiny example):**  
If topic `orders` has 12 partitions, a consumer group with 3 instances might each get 4 partitions. Ordering is preserved within each partition, so choosing a partition key (e.g., `order_id`) is a correctness decision, not only a scaling decision.

### Exactly-once: what it can (and can’t) mean
**What it is:** “Exactly-once” usually means every source change appears once in the output, despite retries, failures, and restarts.  
**Why it matters here:** The blog claims stream storage has “exactly-once guarantee” and positions ingestion as “guaranteed consistency”.  
**How it works (tiny example):**  
🧠 Engineering knowledge: In practice, systems combine:
- **offset checkpointing** (so you don’t skip events), and
- **idempotent sinks** or **deduplication** (so retries don’t double-apply).  
Example: a sink table keyed by `(primary_key, source_lsn)` can ignore duplicates.

### Schema evolution from DB → Kafka (and why Protobuf matters)
**What it is:** Schema evolution is safely adding/removing/renaming fields over time without breaking consumers.  
**Why it matters here:** Grab wants teams to avoid maintaining Kafka producer schemas manually; instead, Kafka messages reflect DB schema changes.  
**How it works (tiny example):**  
💭 Assumption / hypothetical: You add `delivery_fee` to `orders`. With CDC, the row image includes the new column; with Protobuf, you can add a new optional field while keeping old consumers compatible (they ignore unknown fields).

## 2. The problem

- **Context (heterogeneous databases):** 📄 From the source: Grab uses MySQL, Aurora, and DynamoDB across services, but many teams need real-time changes from those DBs to make online/offline decisions.
- **Previous architecture (dual write):** 📄 From the source: services wrote transactions into Kafka and the DB separately to enable inter-service communication and audit logs.
- **Why it broke:**
  - **Inconsistency risk:** 📄 From the source: if a transaction fails partway, DB and Kafka can diverge.
  - **Distributed transactions aren’t available:** 📄 From the source: Kafka can’t participate in distributed transactions, so you can’t “atomically commit DB+Kafka”.
  - **High dev overhead:** 📄 From the source: teams had to maintain Kafka schema mapping code (e.g., a Golang writer) and often avoided it.
  - **Operational pain from SQL ingestion:** 📄 From the source: SQL-based ingestion causes burst reads and can require expensive indexing on large tables.
- **Why the new design is needed:** 📄 From the source: a standardized ingestion platform can provide consistent, real-time access to transactional changes, audit trails, and reduced DB read pressure.

## 3. The solution at a glance

```mermaid
flowchart LR
  subgraph DB["Source databases"]
    M["MySQL / Aurora\n(binlog, ROW)"]
    D["DynamoDB\n(Streams, NEW_AND_OLD_IMAGES)"]
  end

  subgraph Producers["Event producers (CDC)"]
    Deb["Debezium on Kafka Connect\n(MySQL/Aurora)"]
    Lam["AWS Lambda trigger\n(DynamoDB Streams)"]
  end

  K["Kafka\n(Protobuf messages)"]

  subgraph Consumers["Downstream consumers"]
    SP["Stream processor\n(Golang, minute-level)"]
    S3["S3 data lake\n(minute files)"]
    Apps["Online / offline consumers\n(indexing, pipelines, audit, DR)"]
  end

  M -->|"CDC events"| Deb -->|"produce"| K
  D -->|"stream records"| Lam -->|"produce"| K
  K -->|"consume"| SP -->|"write every minute"| S3
  K -->|"fanout"| Apps
  S3 -->|"batch compaction / analytics"| Apps
```

In one sentence: **the database is the source of truth**, and Grab turns database change logs into Kafka events (without application dual write), then fans those events out to consumers and a minute-level S3 landing zone.

## 4. How it works — step by step

### Running example (concrete data)
💭 Assumption / hypothetical: A GrabFood order is stored in MySQL table `orders`:

| column | value |
|---|---|
| `order_id` | `O-7` |
| `user_id` | `U-42` |
| `status` | `PLACED` |
| `updated_at` | `2026-11-29T12:01:44Z` |

Later, it updates to `status=PREPARING`.

### End-to-end flow (numbered)
1. **Service writes once (DB only).**  
   📄 From the source: teams no longer need to write into Kafka directly.
2. **Change enters stream storage.**  
   📄 From the source: MySQL/Aurora record changes go into binlog (globally ordered); DynamoDB changes go into streams (partition-ordered).
3. **Event producer reads the change.**  
   📄 From the source: Debezium reads MySQL/Aurora binlog; Lambda reads DynamoDB stream records.
4. **Producer publishes to Kafka.**  
   📄 From the source: messages are encoded in Protobuf and sent to Kafka topics.
5. **Consumers process.**  
   📄 From the source: a stream processor consumes Kafka and writes to S3 every minute; other consumers build indexes, replicate tables, or deliver audit trails.
6. **Batch compaction creates “current state” tables.**  
   📄 From the source: for pipeline ingestion, Grab mentions an “archiver” and “compaction job” to bubble up binlog events to destination tables.

### Sequence diagram (MySQL/Aurora path)
```mermaid
sequenceDiagram
  participant S as Service
  participant DB as MySQL/Aurora
  participant B as Binlog
  participant KC as KafkaConnect
  participant DZ as Debezium
  participant K as Kafka
  participant P as StreamProcessor
  participant O as S3

  S->>DB: UPDATE orders SET status=PREPARING WHERE order_id=O-7
  DB->>B: Append ROW change event
  KC->>DZ: Run connector task loop
  DZ->>B: Read from last binlog position
  DZ->>K: Produce Protobuf change event
  P->>K: Poll messages
  P->>O: Write minute file with change events
```

## 5. Deep dive — internals

### Stream storage (binlog vs DynamoDB streams)
In simple terms: **the “stream storage” is the database’s built-in source of change events**, and its ordering semantics become your downstream truth.

#### Ordering semantics: global vs partitioned
📄 From the source:
- MySQL/Aurora binlog provides **global order** (single ordered sequence of transactions per instance).
- DynamoDB streams provide **partitioned order** (ordered per partition/shard).

Why this matters:
- 🧠 Engineering knowledge: If downstream builds a “latest state” view by applying events, it can rely on **per-key ordering** (e.g., all updates for an `order_id` arrive in order) but cannot rely on a single global order across keys unless the source provides it.

Worked micro-example (ordering pitfall):
💭 Assumption / hypothetical:
- Event A: `order_id=O-7 status=PLACED` at \(t=10\)
- Event B: `order_id=O-9 status=PLACED` at \(t=11\)  
If A and B land in different DynamoDB shards, replay might deliver B then A. If a consumer incorrectly assumes “event time is increasing”, it might compute wrong aggregates unless it uses event timestamps or per-key logic.

#### Record format choices: “before and after” images
📄 From the source: Grab sets:
- MySQL binlog format to `ROW`
- DynamoDB stream view type to `NEW_AND_OLD_IMAGES`

🧠 Engineering knowledge: “old/new image” enables:
- **Upserts**: write the new image as the latest state.
- **Deletes**: represent delete events explicitly.
- **Audit trails**: store the old and new images (or at least the diff).

#### Schema tables (partial reconstruction)
📄 From the source: Figures 2–3 tabulate main fields, but the cached text does not include them. Below is a minimal, partial reconstruction to ground the rest of the note.

**MySQL binlog event (ROW-based) — partial**
| Field | Meaning |
|---|---|
| `server_id` | 🧠 The MySQL instance identifier emitting the binlog. |
| `binlog_file` + `position` | 🧠 Offset identifying where the event sits in the log. |
| `table` | 🧠 Which table changed (e.g., `orders`). |
| `op` | 🧠 Operation: INSERT/UPDATE/DELETE. |
| `before` | 🧠 Old row image (for UPDATE/DELETE). |
| `after` | 🧠 New row image (for INSERT/UPDATE). |

**DynamoDB stream record — partial**
| Field | Meaning |
|---|---|
| `eventName` | 🧠 INSERT/MODIFY/REMOVE. |
| `Keys` | 🧠 Partition/sort key(s) for the item. |
| `NewImage` | 🧠 New item image. |
| `OldImage` | 🧠 Old item image. |
| `SequenceNumber` | 🧠 Monotonic per-shard sequence for ordering/offset. |
| `ApproximateCreationDateTime` | 🧠 Event time metadata. |

### Event producers: Debezium for MySQL/Aurora
In simple terms: **Debezium tails the binlog, converts each DB change to a structured change event, and publishes it to Kafka with stored offsets**.

📄 From the source: Grab evaluated Debezium, Maxwell, and Canal, and chose Debezium because:
- it’s “deeply integrated with Kafka Connect”, and
- it can be extended to other external systems when moving large collections of data in/out of Kafka.

What “Kafka Connect integration” buys you (practical internals):
- 🧠 Engineering knowledge: Connect runs connector tasks, handles connector lifecycle, and persists offsets (so a task restart resumes from a safe position).
- 🧠 Engineering knowledge: For MySQL CDC, offsets commonly include binlog file + position (or GTID), so the connector can resume exactly where it left off.

#### CDC event shape (worked example)
💭 Assumption / hypothetical: Debezium emits a change event like:
| Field | Example |
|---|---|
| `source.table` | `orders` |
| `source.binlog` | `mysql-bin.00321:9812331` |
| `op` | `u` (update) |
| `before` | `{order_id: O-7, status: PLACED}` |
| `after` | `{order_id: O-7, status: PREPARING}` |

Downstream uses `source.binlog` as a unique id for deduplication if needed.

### Event producers: Lambda for DynamoDB streams
In simple terms: **Lambda is used as a “naturally autoscaling” worker that reads DynamoDB stream shards and publishes records to Kafka**.

📄 From the source: Grab considered a Kafka Connect DynamoDB connector but found it:
- uses a “single thread task to process all shards” of a DynamoDB table, and
- therefore increases latency when write traffic surges (because shards/partitions are inherently parallel and dynamic).

📄 From the source: Lambda fits better because:
- concurrency scales up/down with traffic, and
- trigger frequency is configurable.

Key engineering points (no Grab-specific claims):
- 🧠 Engineering knowledge: When using Lambda with DynamoDB Streams triggers, AWS manages shard iterators and invokes Lambda with batches of stream records. Scaling follows shard count and concurrency limits.
- 🧠 Engineering knowledge: To get end-to-end exactly-once effects, Lambda handlers should be idempotent when producing to Kafka (e.g., include a stable event id derived from DynamoDB `SequenceNumber` and keys).

Worked example (record → event id):
💭 Assumption / hypothetical: A DynamoDB stream record for `order_id=O-7` might look like:

| Field | Example |
|---|---|
| `eventName` | `MODIFY` |
| `Keys` | `{order_id: "O-7"}` |
| `OldImage.status` | `PLACED` |
| `NewImage.status` | `PREPARING` |
| `SequenceNumber` | `49600000000001234567890` |

💭 Assumption / hypothetical: You can derive a stable event id like:
`event_id = "orders#O-7#49600000000001234567890"`

On retry, the Lambda produces the same `event_id`, letting consumers deduplicate.

### Kafka: topics, partitioning, and Protobuf encoding
In simple terms: **Kafka is the durable fanout bus that decouples CDC ingestion from many consumers**, and message encoding determines compatibility and tooling.

📄 From the source: Grab encodes messages in Protobuf.

Why Protobuf is a good fit here:
- 🧠 Engineering knowledge: compact binary payloads (lower network and disk usage than JSON),
- 🧠 Engineering knowledge: built-in forward/backward compatibility rules (unknown fields ignored),
- 🧠 Engineering knowledge: strongly typed schemas, which helps consumer implementations.

Partitioning (what you likely must decide):
- 📄 From the source: not specified.
- 🧠 Engineering knowledge: for CDC topics, a common choice is to partition by primary key (e.g., `order_id`) so all updates for a row are ordered in the same partition, which simplifies compaction and audit logic.

Concrete example (partitioning + Protobuf shape):

| Message | Partition key | Ordering guarantee you get |
|---|---|---|
| `order_id=O-7 status=PLACED` | `O-7` | All events for `O-7` are ordered (same partition) |
| `order_id=O-7 status=PREPARING` | `O-7` | Applies after the prior event |

💭 Assumption / hypothetical: A minimal Protobuf schema could be:

```proto
message CdcEvent {
  string table = 1;          // e.g. "orders"
  string op = 2;             // "INSERT" | "UPDATE" | "DELETE"
  string event_id = 3;       // stable dedupe id (binlog pos or stream sequence)
  bytes  before_image = 4;   // encoded old row/item image
  bytes  after_image = 5;    // encoded new row/item image
  int64  event_time_ms = 6;  // when the change happened (best-effort)
}
```

### Stream processor: minute-level landing to S3
In simple terms: **a stream processor reads Kafka continuously but writes to S3 in small periodic batches** (the blog says every minute).

📄 From the source: the stream processor “writes into S3 every minute”; Grab uses a Golang library rather than Spark/Flink for this workload.

Why write every minute (tradeoffs):
- 🧠 Engineering knowledge: S3 is optimized for object writes/reads; writing one object per event would be inefficient. A minute-level batch gives:
  - lower object-count explosion,
  - reasonably low end-to-end latency for offline consumers,
  - easier backfills (you can re-read minute partitions).
- 🧠 Engineering knowledge: The downside is extra latency (up to 1 minute) and the need for compaction to build “current state” tables.

#### Reconstructed “pipeline ingestion” architecture (Figure 4)
📄 From the source: for pipelines, you can spawn a connector + Coban archiver + compaction job.

```mermaid
flowchart TD
  DB["MySQL/Aurora\n(binlog ROW)"] --> DZ["Debezium connector"]
  DZ --> K["Kafka topic per table\n(Protobuf)"]
  K --> A["Coban archiver\n(minute dumps)"]
  A --> S3["S3 landing zone\n(minute partitions)"]
  S3 --> C["Compaction job\n(upsert/delete merge)"]
  C --> DL["Data lake destination table\n(analytics-friendly)"]
```

### Use case deep dives

#### 5.1 Data pipelines: eliminating burst reads
In simple terms: **instead of “SELECT * WHERE updated_at >= t” repeatedly (which can spike reads), you ingest the change stream continuously and compact it**.

📄 From the source:
- thousands of hourly pipelines,
- SQL ingestion can create read spikes that drain CPU/memory and degrade other services,
- missing indexes cause high resource usage or failures,
- adding indexes to huge tables is costly (disk + memory + maintenance).

🧠 Engineering knowledge: CDC flips the cost profile:
- the DB already produces the change log for replication; reading it is often cheaper than running ad-hoc large queries,
- consumers can spread processing over time (smooth load),
- the data lake compaction job can be tuned independently from the production DB.

Worked example: “incremental pipeline without an index”
💭 Assumption / hypothetical:
- A table has 2B rows; you want all changes in the last hour.
- Without an index on `updated_at`, an hourly query might scan a huge fraction of the table.
- With CDC, you process only the actual changes that occurred (say 2M updates/hour), then compact in S3/compute.

#### 5.2 Business decisioning: indexing/search without touching the DB
In simple terms: **CDC turns DB changes into a stream that can feed online systems (e.g., search indices) without expensive DB reads**.

📄 From the source (Grab Search example):
- MySQL tables map to Kafka topics,
- topics build an Elasticsearch search index,
- “no data loss” because even CLI/DB management tool changes are captured,
- schema evolution is inherited automatically,
- no producer code changes for schema consistency,
- database reads reduced by **90%** (including Data Synchronisation Platform efforts).

Reconstructed “search indexing” architecture (Figure 5)
```mermaid
flowchart LR
  DB["MySQL tables"] --> DZ["Debezium"]
  DZ --> K["Kafka topics\n(1+ per table)"]
  K --> IDX["Indexer service"]
  IDX --> ES["Elasticsearch index"]
  ES --> Q["Search queries"]
```

#### 5.3 DynamoDB decisioning: scaling with traffic
In simple terms: **DynamoDB streams naturally shard with traffic, and Lambda matches that scaling model better than a single-thread connector**.

📄 From the source:
- Lambda parallelism auto-scales with traffic,
- trigger frequency is adjustable.

Reconstructed “DynamoDB ingestion” architecture (Figure 6)
```mermaid
flowchart LR
  DDB["DynamoDB table"] --> ST["DynamoDB Streams\n(shards)"]
  ST --> L["Lambda workers\n(auto-scale)"]
  L --> K["Kafka topic\n(Protobuf)"]
  K --> C["Consumers\n(online/offline)"]
```

#### 5.4 Database replication: DR and migrations
In simple terms: **use CDC to keep a replica table in another zone/region up-to-date, and migrate incrementally using strangler fig**.

📄 From the source:
- DynamoDB streams enabled for tier 0 / critical tables,
- propagate insert/delete/modify to DR tables in another availability zone,
- strangler fig pattern used for migrations/replication.

Reconstructed replication architecture (Figure 7)
```mermaid
flowchart TD
  subgraph R1["Region / AZ A"]
    T1["DynamoDB table (primary)"]
    S1["Streams"]
  end
  subgraph R2["Region / AZ B"]
    T2["DynamoDB table (DR replica)"]
  end
  S1 --> L["Lambda replication workers"]
  L --> T2
```

#### 5.5 Audit trails: keeping full history
In simple terms: **CDC naturally produces an append-only history of changes, which you can store and query for compliance or ML features**.

📄 From the source: audit trails support regulatory requirements and ML fraud detection.

Reconstructed audit trail architecture (Figure 8)
```mermaid
flowchart LR
  DB["DB change stream\n(binlog / streams)"] --> P["CDC producer\n(Debezium / Lambda)"]
  P --> K["Kafka"]
  K --> A["Audit consumer"]
  A --> S3["Immutable audit log\n(S3 / lake)"]
  A --> Q["Query & ML features\n(fraud detection)"]
```

### Operational capabilities (mentioned briefly in the blog)
In simple terms: **a CDC platform only helps if onboarding and ongoing ops are smooth**.

📄 From the source: after launch, Grab added “crucial enhancements” for:
- onboarding,
- quality checking,
- maintaining freshness,
- and other daily operations via in-house products.

📄 From the source: Grab plans to unify internal tools and extend ingestion to Azure/GCP with multi-catalog and multi-tenancy.

Operational view (what you typically need to run this day-to-day):

| Capability | What it means in practice | Example signal/metric | Example response |
|---|---|---|---|
| Onboarding | Safely add a new table/topic/consumer | Backfill progress %, connector status | Snapshot+CDC catch-up, then enable consumers |
| Quality checking | Detect missing/invalid events | Count deltas, schema decode errors | Alert, quarantine bad records, reprocess window |
| Freshness | Keep lag within an SLO | Producer lag, consumer lag, S3 partition delay | Scale producers/consumers, tune batch window |
| Governance | Keep schemas and contracts stable | Compatibility checks, schema diff | Block breaking changes, version schemas |

## 6. Scaling & performance math

💭 Assumption / hypothetical: Suppose you ingest 2,000 tables total across MySQL/Aurora/DynamoDB.

### Throughput and storage
💭 Assumption / hypothetical:
- Average change event size after Protobuf: 1.0 KB
- Average change rate across all tables: 150,000 events/sec peak (bursty workloads)

Then:
- Kafka ingress bandwidth \(\approx 150{,}000 \times 1.0\text{ KB} = 150\text{ MB/s}\) (before replication factor overhead).
- Daily volume \(\approx 150\text{ MB/s} \times 86{,}400 \approx 12.96\text{ TB/day}\).

### Minute-level S3 writes
If you write S3 files every minute:
- Events/minute \(\approx 150{,}000 \times 60 = 9{,}000{,}000\)
- Data/minute \(\approx 9{,}000{,}000 \times 1\text{ KB} \approx 9\text{ GB}\)

🧠 Engineering knowledge: you’d likely:
- split by topic/partition and write multiple files per minute,
- compress (Snappy/Zstd/Gzip), often dropping on-disk size significantly depending on payload redundancy.

### The real bottleneck (typical for CDC pipelines)
🧠 Engineering knowledge: bottlenecks often shift:
- **Producer side:** parsing binlog / stream batch size / connector CPU; for DynamoDB, Lambda concurrency limits and Kafka producer throughput.
- **Kafka:** broker IO and network; partition count vs hot keys; replication factor cost.
- **Processor side:** per-record serialization/deserialization and S3 write amplification (small files).
- **Compaction:** CPU + IO in the data lake when turning an event stream into “current state” tables.

How the design addresses it:
- 📄 From the source: avoids DB read spikes by not using SQL queries.
- 📄 From the source: uses Lambda for DynamoDB to scale with partitioning dynamics.
- 🧠 Engineering knowledge: minute batching reduces S3 overhead, and Kafka decouples producers from slower sinks.

### What changes at 10× / 100×
- **10× event rate:** you primarily add Kafka partitions, scale connector tasks/Lambda concurrency, and scale stream processor instances. Watch hot partitions caused by skewed keys.
- **100× event rate:** compaction becomes a major cost center; you may need hierarchical compaction, tiered storage, and stricter schemas to keep payload size small.

## 7. Design decisions & alternatives

### CDC ingestion options (MySQL/Aurora)
| Option | Pros | Cons | When to choose |
|---|---|---|---|
| Debezium + Kafka Connect | 📄 Deep KC integration, reusable connector framework | Operational overhead of Connect clusters; CDC semantics must be understood | Many tables, many consumers, need standard ops and offset mgmt |
| Maxwell | Simpler deployment for some cases | Less standardized connector ecosystem vs KC; feature differences | Smaller setups or teams that prefer a lightweight CDC pipeline |
| Canal | Mature in some ecosystems | More bespoke deployment; integration work | When you already standardize on Canal or need its specific capabilities |

### DynamoDB ingestion options
| Option | Pros | Cons | When to choose |
|---|---|---|---|
| Kafka Connect DynamoDB connector | Unified “connector” approach | 📄 Single-thread limitation in evaluated connector, poor scaling with shards | If you have a connector that truly parallelizes by shard and handles scaling |
| Lambda stream processing | 📄 Auto-scales concurrency with traffic; adjustable frequency | Must build/operate producer code; handle retries/idempotency | Spiky traffic, dynamic shard scaling, desire serverless ops |

### Stream processing engine choice
| Option | Pros | Cons | When to choose |
|---|---|---|---|
| Golang service/library | 📄 Grab uses this; low overhead, tailored | You own state mgmt and exactly-once logic | “Simple” transform + write workloads, high performance needs |
| Spark Structured Streaming | Rich ecosystem | Higher overhead; operational complexity | Complex analytics transforms, existing Spark platform |
| Flink | Strong streaming semantics | Operational complexity | Stateful stream processing with low latency and sophisticated windows |

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Binlog retention/rotation causes missed events | Connector lag metrics; missing binlog file error | Data loss in Kafka-derived stream | Restore from backup and backfill; re-snapshot table | Size binlog retention; monitor lag; alert before expiration |
| Debezium/Kafka Connect task crashes | Task status, restart loops | Increased ingestion latency; potential duplicates on restart | Restart task; ensure offsets persisted | Run HA Connect; resource limits; graceful shutdown |
| DynamoDB stream shard burst overwhelms single worker | Lambda iterator age spikes | High latency, stale downstream | Scale concurrency; increase batch size cautiously | Use Lambda approach as Grab did; set concurrency limits/alarms |
| Kafka broker outage | Broker health, under-replicated partitions | Producer/consumer errors; ingestion pause | Failover; reassign partitions | Replication, multi-AZ, capacity planning |
| Hot partition (skewed key) | Partition-level lag/QPS metrics | Increased latency for “hot key” entities | Repartition by better key; add sharding salt | Choose partition key carefully; detect skew early |
| Stream processor writes too many small S3 files | S3 object count growth; cost anomalies | Higher query cost, slower compaction | Increase batch window; merge files | Tune batching; use compaction/merge policies |
| Consumer applies duplicates | Downstream consistency checks | Over-counts; incorrect state | Deduplicate by event id; rebuild from source | Idempotent writes; store source offset/sequence |
| Schema change breaks consumers | Consumer errors on decode | Pipeline outage | Roll forward with compatible schema | Protobuf evolution rules; compatibility tests |
| DR replication falls behind | Replica lag metrics | DR not up-to-date | Catch up by replaying stream | Monitor lag; scale replication workers |

## 9. Critical evaluation

- **Strength:** Deriving Kafka from DB logs addresses the core correctness issue of dual write. CDC is a well-established way to do this.  
- **Strength:** Recognizing that DynamoDB streams scale dynamically, and choosing Lambda to match that, avoids the “one thread reads all shards” anti-pattern the blog describes.  
- **Strength:** Minute-level landing to S3 creates a pragmatic bridge from streaming to batch pipelines.

- **Hidden assumption:** “Schema evolution is naturally supported” depends on how schemas are represented in Protobuf and how consumers handle missing/unknown fields. Without governance, schema drift can still break downstream.  
- **Hidden assumption:** “Exactly-once” depends on end-to-end offset + idempotency design; the blog doesn’t detail the mechanisms.  
- **Potential improvement (generic):** Add a clear contract for partition keys (per-table) and publish ordering/uniqueness guarantees per source (MySQL global vs Dynamo per-shard) so consumers don’t make unsafe assumptions.  
- **Potential improvement (generic):** Provide a standardized backfill/re-snapshot mechanism (initial snapshot + CDC catch-up) for new consumers and disaster recovery.

## 10. Interview angle (Staff / Principal)

How to present this design:
- Start from the **dual-write correctness problem** and why distributed transactions don’t solve it here.
- Explain CDC as the central idea, then walk through the architecture: **stream storage → producers → Kafka → processors/sinks**.
- Call out the **ordering difference** (MySQL global vs Dynamo partition order) and why it changes downstream logic.
- Discuss operational realities: lag, backfills, schema evolution, compaction, and cost.

Follow-up questions (with answers):

1) **Why does CDC reduce inconsistency compared to dual write?**  
<details><summary>Answer</summary>
CDC treats the DB commit as the single source of truth; events are derived from the DB’s own committed log. Dual write risks writing DB without Kafka or Kafka without DB. CDC still needs robust offset tracking and idempotent consumption, but it removes the “two independent side effects” problem from application code.
</details>

2) **What ordering guarantees can downstream consumers rely on?**  
<details><summary>Answer</summary>
📄 From the source: MySQL/Aurora binlog gives global order; DynamoDB streams give per-partition (per-shard) order. Practically, consumers should rely on per-key ordering (when partitioned by key) and use event timestamps/versioning rather than assuming global time order across keys.
</details>

3) **How would you ensure “exactly-once effects” in the sink?**  
<details><summary>Answer</summary>
Use stable event identifiers (binlog position/GTID for MySQL, sequence number for DynamoDB) and make sink writes idempotent (e.g., store the last applied offset per key/table, or write records keyed by event id and ignore duplicates). Also monitor lag to avoid binlog retention loss.
</details>

4) **Why write to S3 every minute rather than per event?**  
<details><summary>Answer</summary>
S3 prefers fewer, larger objects. Per-event writes create too many tiny files, increasing cost and query latency. Minute micro-batches keep near-real-time freshness while controlling object count. The tradeoff is up to a minute of extra latency and the need for compaction.
</details>

5) **Why was Lambda better than a Kafka Connect-based DynamoDB connector here?**  
<details><summary>Answer</summary>
📄 From the source: the evaluated connector used a single-thread task across shards, which can’t track DynamoDB’s dynamic shard scaling under surges. Lambda naturally scales concurrency with traffic and shard structure (within account limits), improving latency during bursts.
</details>

Common mistakes to avoid:
- Treating Kafka as a transactional participant in DB transactions (it isn’t here).
- Assuming global ordering when the source only provides partition ordering.
- Ignoring backfill/onboarding: new consumers usually need an initial snapshot plus CDC catch-up.
- Underestimating compaction cost and the “small files” problem in the data lake.

## 11. Key insights & reusable patterns

- CDC is a robust way to eliminate dual-write inconsistency when a message queue can’t join distributed transactions.  
- Ordering is a property of the **source log** and the **partitioning strategy**; consumers must be designed around the weakest ordering guarantee.  
- “Streaming to lake” architectures often use micro-batches (e.g., one minute) plus compaction to balance freshness and cost.  
- Operational features (onboarding, quality checks, freshness) are as important as the core data path.

## 12. Common misconceptions

- “CDC means exactly-once automatically.” It doesn’t; you need offsets + idempotent sinks.  
- “A single consumer can preserve global order.” Only if the source provides it; DynamoDB streams don’t.  
- “Schema evolution is free.” It’s cheaper with Protobuf/CDC, but still requires compatibility rules and governance.

## 13. Revision cheat sheet

- **Goal:** derive Kafka events from DB change logs to avoid dual writes.  
- **MySQL/Aurora:** binlog (`ROW`) → Debezium (Kafka Connect) → Kafka (Protobuf).  
- **DynamoDB:** Streams (`NEW_AND_OLD_IMAGES`) → Lambda → Kafka (Protobuf).  
- **Ordering:** MySQL global; DynamoDB per-shard.  
- **Downstream:** stream processor writes to S3 every minute; compaction builds analytics tables; consumers build indices/DR/audit trails.  
- **Risks:** lag + retention, duplicates, hot partitions, small files, schema breaks.

## 14. Self-test questions

1) Why is dual write risky, and how does CDC reduce that risk?  
<details><summary>Answer</summary>
Dual write can commit to DB but fail to publish to Kafka (or vice versa). CDC publishes from the DB’s committed log, making Kafka derived from DB state rather than parallel side effects.
</details>

2) What ordering guarantee does MySQL binlog provide that DynamoDB streams do not?  
<details><summary>Answer</summary>
MySQL binlog provides a single global order of events (per instance). DynamoDB streams provide ordering per shard/partition only.
</details>

3) What is the main scaling problem with a single-threaded DynamoDB connector task?  
<details><summary>Answer</summary>
It can’t exploit parallelism across many shards and can’t keep up during surges when shards scale dynamically, leading to latency.
</details>

4) Why is `ROW` binlog format important for audit trails?  
<details><summary>Answer</summary>
It captures row-level before/after images, enabling you to record exactly what changed and to apply precise upserts/deletes downstream.
</details>

5) Why do “minute-level” S3 dumps often require a compaction job?  
<details><summary>Answer</summary>
Because you store a stream of changes (multiple updates per key). Compaction merges those events into a clean “latest state” table and handles deletes.
</details>

6) Give one technique to deduplicate CDC events in a sink.  
<details><summary>Answer</summary>
Use a stable event id like (binlog file, position) or (keys, sequence number) and store last-applied ids; ignore repeats on retry.
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Title | Real-time data ingestion in Grab | Title, 📰 |
| Databases used | MySQL, Aurora, DynamoDB | 📰, §2 |
| Motivation | Need real-time data for hundreds of teams | 📰 intro, §2 |
| Dual write | Teams wrote to Kafka and DB | 📰, §2, Prereq “CDC vs dual write” |
| Data integrity issue | Transaction failure causes inconsistency | 📰, §2 |
| Schema maintenance burden | Hard to maintain schemas in Kafka writers | 📰, §2 |
| Kafka not in distributed transactions | Can’t have single transaction spanning DB + Kafka | 📰, §2, Prereq |
| Better schema evolution & consistency | Real-time ingestion improves schema evolution and consistency | 📰, TL;DR, Prereq “Schema evolution” |
| Heterogeneous DB exchange | Useful for hetero DB exchange/replication | 📰, §2, use cases |
| Requirements list | Real-time availability, audit trails, reduce burst reads | 📰, §2 |
| Architecture components | Stream storage, producer, Kafka, processor | 📰, §3 diagram |
| Figure 1 | Architecture diagram | §3 Mermaid diagram |
| Stream storage definition | Stores transactions with exactly-once; ordering differs by DB | 📰, §5 Stream storage |
| MySQL binlog global order | Binlog sequential and rotated, global ordering example | 📰, §5 ordering, prerequisites |
| DynamoDB partition order | Partitioned streams; per-record order only | 📰, §5 ordering, prerequisites |
| Format choices | `ROW` and `NEW_AND_OLD_IMAGES` chosen | 📰, prerequisites, §5 |
| Figures 2–3 | Binlog schema and DynamoDB stream schema tables | §5 “Schema tables (partial reconstruction)” + Access notes limitation |
| Producer options MySQL | Evaluated Debezium/Maxwell/Canal; chose Debezium for KC integration | 📰, §5 Debezium, §7 table |
| Extensibility example | DynamoDB connector built on Kafka Connect exists | 📰, §5 Lambda section |
| Connector limitation | Single-thread task hurts latency during surges | 📰, §5 Lambda, failures table |
| Lambda advantages | Auto-scale concurrency; adjustable trigger frequency | 📰, §5 Lambda |
| Kafka description | Kafka scalable/fault-tolerant/parallel; Protobuf encoding | 📰, §5 Kafka |
| Stream processor | Consumes Kafka and writes to S3 every minute; Grab uses Golang | 📰, §5 Stream processor |
| Use case 1 | Data pipelines: burst reads, missing index, index cost, connector+archiver+compaction | 📰, §5.1, Figure 4 diagram |
| Use case 2 | Business decisions: saga, search indexing, no data loss, schema evolution, 90% read reduction | 📰, §5.2, Figure 5 diagram, TL;DR |
| Use case 2 (DDB) | GrabFood: lambda frequency adjustable, parallelism auto-scales | 📰, §5.3, Figure 6 diagram |
| Use case 3 | DR replication with DynamoDB streams; strangler fig migrations | 📰, §5.4, Figure 7 diagram |
| Use case 4 | Audit trails for regulation and ML fraud | 📰, §5.5, Figure 8 diagram |
| Summary bullets | Benefits list (pipelines, decisions, replication, audit trails) | 📰 summary, TL;DR |
| Ops enhancements | Onboarding, quality checking, freshness tools | §5 ops capabilities |
| Future roadmap | Unify tools; extend to Azure/GCP; multi-catalog; multi-tenancy | §5 ops capabilities, Critical eval |
| Next blog teaser | Ordering and custom partitioning to be covered next | Access notes + coverage row here |

## References

- Grab Engineering. *Real-time data ingestion in Grab*. 14 Mar 2022. `https://engineering.grab.com/real-time-data-ingestion`

