# Enabling near real-time data analytics on the data lake — Explained

> **Source:** [Enabling near real-time data analytics on the data lake](https://engineering.grab.com/enabling-near-realtime-data-analytics) · Grab Engineering · 23 Feb 2024
> **Concept:** 06-data-platforms-and-batch-compute
> **Related sources used:** none (offline-only; source text provided locally)
> **Access notes:** Used locally cached source text at `sources/cache/grab-near-realtime-analytics.md` (first line contains the URL). Page images were not captured; diagrams were recreated from the text.
> **Reading time:** ~45 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: Grab’s data analysts run ad hoc queries on a **data lake**. The lake is intentionally an interface layer between analytics users and production systems, so downstream queries do not slow or destabilise upstream ingestion pipelines.

📄 From the source: Grab’s “vanilla” data lake stores data in cloud object storage, uses a **Hive metastore**, and writes data files in **Parquet**. This is great for typical analytics workloads (big scans, column pruning, predicate pushdown), but it performs poorly when the data changes frequently.

📄 From the source: Two concrete reasons make frequent updates painful:
- Updating data in a Hive-style Parquet table often implies **rewriting Parquet files**. For an unpartitioned table, updating a single record may require reading all data, modifying one record, and writing the entire dataset back.
- Writing Parquet itself is **expensive**: columnar, compressed layout requires more CPU and orchestration than writing a row-oriented format.

📄 From the source: The situation gets worse when “scheduled downstream transformations” exist (jobs that clean/transform data before it is queryable). Each scheduled job interval adds to end-to-end latency; if you chain scheduled jobs, the total delay becomes the sum of their intervals.

📄 From the source: Grab’s key enabler is adopting **Apache Hudi** as the table format on the lake. Hudi supports fast writes by letting **Avro** and **Parquet** co-exist in a **Merge-On-Read (MOR)** table. Hudi also maintains a **commit timeline**, which helps serve data with **ACID** guarantees on the lake.

📄 From the source: Grab uses different configurations based on two characteristics of the input source:
- **Throughput:** “high throughput” sources (e.g., booking events from user transactions) vs “low throughput” sources (e.g., nightly reconciliation events).
- **Source type:** **Kafka (unbounded)** vs **relational database (bounded)** sources.

📄 From the source: For **high-throughput** sources, Grab chooses **MOR** tables:
- They use **Flink** for stream processing and write **log files in Avro** for fast writes.
- A separate **Spark writer** periodically converts Avro log files into **Parquet** via Hudi **compaction**.
- To reduce coordination complexity, the Flink writer enables **asynchronous services** so it can **generate compaction plans** that Spark jobs execute later.
- This puts orchestration “solely on the Flink writer”, reducing concurrency issues (one actor coordinates the table services).

📄 From the source: For **low-throughput** sources, Grab uses **Copy-On-Write (COW)** tables:
- Only one component is involved: the Flink writer.
- The tradeoff is higher data latency: data snapshots are produced as Parquet at each Flink checkpoint interval, typically **10–15 minutes**.

📄 From the source: For Kafka sources, Grab uses **Protobuf** as a central format and relies on schema evolution compatibility. But to write into Hudi, they still need schema transformation to something Hudi accepts (Avro-compatible), including:
- Ensuring Avro record fields don’t contain only a single array field.
- Handling logical decimal types by transforming them into “fixed byte” schema for Spark compatibility.

📄 From the source: Because Kafka is unbounded, Grab partitions Hudi tables by **Kafka event time** (up to **hour** granularity). This speeds up operations:
- Parquet writes touch fewer files (bounded to the partition).
- Files in a monotonically increasing event-time partition stay bounded in size.

📄 From the source: Event-time partitioning also improves compaction planning via `BoundedPartitionAwareCompactionStrategy`:
- Only log files in recent partitions are considered for compaction.
- The job manager no longer lists every partition during planning, reducing file lookups.

📄 From the source: For RDS sources, Grab uses **Flink Change Data Capture (CDC)** connectors (Ververica), reading **MySQL binlogs**:
- RDS treats Flink as a replication server and streams binlog entries for each change.
- The CDC connector uses Debezium under the hood and presents changes as **Kafka Connect SourceRecords**.
- Since the SourceRecord contains Avro schema + data change info already, it’s straightforward to deserialize and transform to Hudi records.
- They emit binlog timestamps as ingestion metrics to monitor observed latency.

📄 From the source: RDS ingestion has two resource phases:
- A **cold start incremental snapshot** to load the current DB state into the Hudi table (resource-heavy due to lots of ingestion and file writes).
- After snapshotting, steady-state binlog processing runs at a throughput similar to DB write throughput, requiring fewer resources.

📄 From the source: Hudi upserts require an index to find file groups for records to update. As of Hudi 0.14, Flink supports **Bucket Index** or **Flink State Index**:
- Flink State Index keeps a key→file map in memory. With unbounded Kafka sources, state can grow indefinitely, and preserving state across upgrades/config changes adds operational complexity.
- Grab chooses Bucket Index for simplicity and because partition sizes don’t vary drastically week-to-week.
- Limitation: bucket count is hard to change and it caps how far parallelism can scale; over time, the configuration can become obsolete as traffic grows.
- Future improvement: explore **consistent hashing** for Bucket Index, to keep file sizes healthy while letting bucket count grow more seamlessly.

📄 From the source: Impact:
- Data analysts can run ad hoc queries on lower-latency data; Hudi tables can be joined with Hive tables in **Trino** for context, enabling operational dashboards with “fresh business metrics” (e.g., during high-demand events like F1 or seasonal holidays).
- Fraud analysts can access fresh transaction events for rapid investigation of new attack patterns, running multi-day lookbacks without impacting production RDS/Kafka, reducing data latency to “the minute level”.

📄 From the source: What’s next:
- Evaluate new features such as **record-level indexing** and **pre-join tables**.
- Continue tracking other table formats (Iceberg, Delta Lake) and adopt useful features as the ecosystem evolves.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Data lake | An analytics storage layer (often object storage + table metadata) where analysts query data without hitting production systems directly. |
| Cloud object storage | Durable blob storage (e.g., S3/GCS/Azure Blob) storing table files; great for cheap scalable storage but slower for small random updates. |
| Hive metastore | A metadata catalog for tables (schemas, partitions, locations) used by query engines to discover files. |
| Parquet | Columnar, compressed file format optimized for analytics reads; expensive to write frequently, especially for updates. |
| Columnar storage | Data stored by column rather than by row, enabling predicate pushdown and column pruning for analytics queries. |
| Avro | Row-oriented serialization format; cheaper to write in streaming pipelines and used by Hudi for log files in MOR tables. |
| Apache Hudi | A “lakehouse” table format that adds record-level upserts, incremental pulls, and a commit timeline on top of object storage. |
| Table format (lakehouse) | A layer defining how files + metadata represent a table (snapshots, commits, schemas, deletes, compaction). |
| ACID | Atomicity, Consistency, Isolation, Durability; here, “query a coherent snapshot even while writes continue”. |
| Commit timeline | Hudi’s ordered history of commits that defines which data files belong to a consistent snapshot. |
| Upsert | Update-or-insert: write new records and updates keyed by a primary key (record key). |
| Merge-On-Read (MOR) | Hudi layout where fast writes go to log files (often Avro) and are compacted later into Parquet base files for fast reads. |
| Copy-On-Write (COW) | Hudi layout where writes produce new Parquet files for each commit/checkpoint, simplifying reads but increasing write cost/latency. |
| Log file (Hudi MOR) | Append-friendly files holding recent changes; later merged into columnar base files during compaction. |
| Compaction | Background process that merges MOR log files into Parquet base files to improve query performance. |
| Compaction plan | A description of which file groups/logs should be compacted; here generated by the Flink writer for Spark to execute. |
| Hudi table services | Background maintenance (compaction, cleaning, clustering, indexing) that keeps Hudi tables performant. |
| Flink | Stream processing engine used as the writer for both high- and low-throughput sources. |
| Checkpoint | Flink’s periodic consistent snapshot of state; here also a cadence for producing queryable data in COW. |
| Spark | Batch compute engine used here as an external writer to perform compaction work. |
| Kafka | Distributed log used for event streams; “unbounded” means events keep arriving indefinitely. |
| Unbounded source | A stream that does not have an end (Kafka topics), so ingestion and indexing state can grow without bound. |
| Bounded source | A dataset with a current “full state” (RDS tables) that can be snapshotted, then updated with change streams. |
| Event time | Timestamp when an event actually occurred (vs processing time); used here to partition Kafka-derived tables. |
| Partitioning (by hour) | Organizing table files into directory partitions by hour of event time, limiting the file set touched by writes/compaction. |
| `BoundedPartitionAwareCompactionStrategy` | Hudi compaction planner strategy that only considers recent partitions, reducing file listing overhead. |
| Protobuf | Binary schema-based serialization used by Grab for Kafka messages; supports schema evolution with compatibility rules. |
| Schema evolution | Changing schemas over time while keeping old/new producers and consumers interoperable. |
| Avro schema | A schema format Hudi/Spark can work with; Protobuf-derived schemas often need transformation to become valid Avro. |
| Logical decimal type | High-level decimal type that may need special encoding; the blog notes converting to fixed bytes for Spark compatibility. |
| Flink CDC | Flink connectors that stream database changes (binlog/redo log) into Flink jobs. |
| Ververica | Vendor/maintainer associated with Flink CDC connectors referenced by the source. |
| Debezium | CDC framework used under the hood to read MySQL binlogs and emit change events. |
| MySQL binlog | The append-only log of changes in MySQL used for replication; CDC reads it to capture inserts/updates/deletes. |
| Kafka Connect SourceRecord | The record format emitted by Kafka Connect connectors; contains schema + payload for CDC events. |
| Cold start incremental snapshot | Initial phase where the entire current DB state is read and written to the lake before streaming incremental binlog updates. |
| Bucket Index | Hudi index approach hashing record keys into fixed buckets mapped to file groups; simple but hard to resize. |
| Flink State Index | Hudi index stored in Flink state (in-memory + checkpointed), mapping record keys to files; can grow indefinitely. |
| Consistent hashing | Hashing scheme that minimizes remapping when adding buckets, proposed to allow bucket growth over time. |
| Trino | Distributed SQL query engine used to query/join lake tables (Hudi + Hive). |
| Record-level indexing | Table-format feature enabling faster point lookups/upserts by indexing individual record locations. |
| Pre-join tables | Precomputed joins/materializations to speed up queries by avoiding expensive runtime joins. |
| Iceberg | Alternative lakehouse table format; mentioned as an evolving ecosystem option. |
| Delta Lake | Alternative lakehouse table format; mentioned as an evolving ecosystem option. |

## TL;DR (5 bullets max)

- **Hudi enables near real-time lake analytics** by supporting upserts + ACID snapshots on object storage via a commit timeline.
- **High throughput uses MOR**: Flink writes fast Avro logs, Spark compacts to Parquet; Flink generates compaction plans to avoid coordination issues.
- **Low throughput uses COW** for simplicity, trading off latency (Parquet snapshots each ~10–15 min checkpoint).
- **Kafka sources are partitioned by event time (hourly)** and use bounded compaction planning so planning doesn’t list every partition.
- **RDS sources use Flink CDC (Debezium/MySQL binlog)** with a heavy initial snapshot phase and a lighter steady-state binlog phase.

## 1. Prerequisites — concepts you need first

### 1.1 Columnar vs row formats (Parquet vs Avro)
**What it is:** Columnar files store values column-by-column; row formats store each record contiguously.  
**Why it matters here:** Frequent updates are costly in columnar layouts; fast streaming ingestion prefers append-friendly row/log encodings.  
**How it works (tiny example):** Suppose a table has columns `(order_id, amount, status)` and you only query `amount`. In Parquet, reading `amount` can skip the other columns. But updating one row’s `status` may require rewriting an entire compressed column chunk. Avro logs can append “order_id=7 status=REFUNDED” cheaply, deferring expensive re-encoding.

### 1.2 What a lakehouse table format adds (Hudi)
**What it is:** A table format defines snapshot/commit semantics and metadata on top of raw files in object storage.  
**Why it matters here:** Without it, “update one record” tends to mean “rewrite many files”; with Hudi you can upsert by record key and query a consistent snapshot.  
**How it works (tiny example):** Each commit produces metadata like “these file groups are part of snapshot \(t\)”. Queries read snapshot \(t\) (atomic view), while writers create snapshot \(t+1\) (isolation), and commit makes it visible (durability via persisted files/metadata).

### 1.3 MOR vs COW tradeoff
**What it is:** MOR writes changes to log files and merges later; COW rewrites data files as part of the commit.  
**Why it matters here:** High-throughput streams need fast writes (MOR), while low-throughput can accept slower writes for simpler operations (COW).  
**How it works (tiny example):** MOR: write 100 updates into a small Avro log now, then compact into Parquet every N minutes. COW: at each checkpoint, write a new Parquet snapshot so readers can query immediately without merging logs at read time.

### 1.4 Flink checkpoints as a “data visibility cadence”
**What it is:** Flink checkpoints periodically snapshot operator state to make stream processing fault-tolerant.  
**Why it matters here:** The blog ties COW’s “data snapshot” availability to checkpoint intervals (~10–15 minutes).  
**How it works (tiny example):** If checkpoint interval is 10 minutes, a successful checkpoint can correspond to a Hudi commit. Data written since last checkpoint may not be visible as a new consistent snapshot until the next checkpoint/commit completes.

### 1.5 CDC from MySQL binlog (bounded → incremental)
**What it is:** CDC reads the database’s change log (binlog) to stream inserts/updates/deletes, often after an initial full snapshot.  
**Why it matters here:** For RDS sources, Grab wants the lake to track DB state with low latency without running heavy ad hoc queries on production.  
**How it works (tiny example):** At time \(t_0\), snapshot all rows of `accounts`. After \(t_0\), stream binlog entries like “UPDATE accounts SET balance=… WHERE id=42” and apply them as Hudi upserts keyed by `id`.

### 1.6 Partitioning by event time reduces file fan-out
**What it is:** Partitioning stores data into directory shards by partition key (here: event-time hour).  
**Why it matters here:** It bounds the set of files that writes and compaction need to touch, improving performance on object storage where listing many files is expensive.  
**How it works (tiny example):** Events with timestamps `2026-11-29T13:xx` go to `dt=2026-11-29/hr=13/…`. An upsert for an event at 13:42 only needs to search that hour’s partition instead of scanning the whole table.

## 2. The problem

📄 From the source: Analysts query the data lake so analytics workloads don’t impact production ingestion systems. That separation is intentional, but it means the lake must also support frequent queries and frequent updates without becoming a bottleneck.

📄 From the source: The previous (“vanilla”) lake design uses object storage + Hive metastore + Parquet files. It struggles with frequent updates because:
- Updating even one record may force broad **file rewriting**, especially for unpartitioned layouts.
- Parquet writes have high overhead vs row/log writes.

📄 From the source: Scheduled downstream transformation jobs further increase latency: end-to-end delay includes the combined scheduling intervals of multiple jobs.

**So the requirement becomes:**
- **Functional:** ingest continuously changing data from Kafka and RDS into the lake; support upserts; keep data queryable with consistent snapshots; allow joining with existing Hive tables.  
- **Non-functional:** **low data latency** (“minute level” target implied by impact), low operational risk (avoid concurrency races between writers), and scalability as throughput grows.

## 3. The solution at a glance

```mermaid
flowchart TD
  subgraph Sources
    K["Kafka topics (Protobuf events)\n(unbounded)"]
    DB["RDS / MySQL\n(bounded + binlog)"]
  end

  subgraph IngestionWriters["Flink ingestion layer"]
    F1["Flink writer\n(Hudi sink)"]
    CDC["Flink CDC connector\n(Debezium under hood)"]
  end

  subgraph Lake["Data lake on object storage"]
    HM["Hive metastore\n(table + partition metadata)"]
    HudiMOR["Hudi MOR table\n(Avro logs + Parquet base)"]
    HudiCOW["Hudi COW table\n(Parquet snapshots)"]
  end

  subgraph Maintenance["Table services"]
    SparkComp["Spark compaction job\n(executes compaction plan)"]
  end

  subgraph Query["Query / users"]
    Trino["Trino\n(ad hoc SQL, joins)"]
    Analysts["Analysts + operators\n(dashboards, investigations)"]
  end

  K -->|"stream"| F1
  DB -->|"snapshot + binlog"| CDC --> F1

  F1 -->|"high throughput"| HudiMOR
  F1 -->|"low throughput"| HudiCOW
  F1 --> HM

  F1 -. "compaction plans" .-> SparkComp
  SparkComp -->|"compaction (Avro->Parquet)"| HudiMOR

  Trino --> HM
  Trino --> HudiMOR
  Trino --> HudiCOW
  Analysts --> Trino
```

In one sentence: **Grab keeps the lake “analytics-friendly” while cutting latency** by writing updates into Hudi tables—using MOR for fast streaming writes with later compaction, and COW for simpler low-throughput ingestion—so query engines can read consistent snapshots from object storage.

## 4. How it works — step by step

### Running example
We’ll follow two inputs and one output table:
- **Kafka stream:** `booking_events` topic (Protobuf), events like “booking created/updated/cancelled”.
- **RDS table:** `merchant_risk_flags` in MySQL, updated occasionally, plus a binlog stream.
- **Lake tables:** `lake.booking_events_hudi` (high throughput, MOR) and `lake.merchant_risk_flags_hudi` (low throughput, COW).

💭 Assumption / hypothetical: A `booking_event` has `(booking_id, event_time, status, fare_amount)` and uses `booking_id` as the Hudi record key.

### End-to-end flow (numbered)
1. **Ingest from source**
   - Kafka: Flink consumes `booking_events` continuously (unbounded).
   - RDS: Flink CDC performs initial snapshot + then reads MySQL binlog (bounded state + incremental changes).
2. **Transform schemas for Hudi**
   - Kafka path: Protobuf schema is transformed into an Avro/Hudi-compatible schema (including decimal logical types → fixed bytes for Spark).
   - RDS path: CDC emits Kafka Connect SourceRecords, which already contain Avro schema + change payload, simplifying mapping to Hudi records.
3. **Partition records**
   - Kafka-derived tables are partitioned by **event time hour**: `dt=YYYY-MM-DD/hr=HH`.
4. **Write to Hudi via Flink**
   - High throughput → MOR: Flink appends changes into Avro log files quickly and commits to Hudi’s timeline.
   - Low throughput → COW: Flink writes Parquet snapshot output on each checkpoint/commit (~10–15 minutes).
5. **Maintain table services**
   - MOR: Flink generates compaction plans asynchronously; Spark periodically runs and executes those plans, converting logs into Parquet base files.
6. **Query**
   - Trino queries Hudi tables directly (using Hive metastore for table/partition discovery) and can join with existing Hive tables for context.

### Sequence diagram (high-throughput MOR path)
```mermaid
sequenceDiagram
  participant K as Kafka
  participant F as Flink writer
  participant H as Hudi MOR table
  participant S as Spark compactor
  participant T as Trino

  K->>F: Consume Protobuf event
  F->>F: Transform schema to Avro-compatible
  F->>H: Write Avro log + commit metadata
  F-->>S: Publish compaction plan (async)
  S->>H: Compact logs into Parquet base files
  T->>H: Query latest committed snapshot
```

## 5. Deep dive — internals

### 5.1 Why “updates are hard” on Parquet + Hive (and what Hudi changes)
In simple terms: **Parquet is great for reads, but “mutating” Parquet on object storage is naturally heavyweight**, and Hive tables don’t give you record-level update semantics without rewriting files.

🧠 Engineering knowledge:
- Object storage is optimized for storing immutable blobs. “In-place update” usually means “write a new object and change metadata pointers”.
- Columnar compression groups many rows into row groups/pages; changing a single row can invalidate compression and statistics, forcing rewrites of larger chunks.

Concrete mental model:
- Hive+Parquet: “table” ≈ “a set of Parquet files + a catalog entry”. Update often means rewrite affected files.
- Hudi: “table” ≈ “files + metadata + commit timeline”. Upsert means (a) identify where the old record lives, (b) write a new version in a new commit, (c) expose a consistent snapshot via the timeline.

Worked example (why “one-row update” explodes)

| Operation | Hive + Parquet on object storage (typical) | Hudi table format (conceptual) |
|---|---|---|
| Update `booking_id=7` | Find Parquet file(s) containing the row → rewrite file(s) (or even whole dataset if unpartitioned) because objects/files are immutable units | Locate file group for record key via index → write new record version into a new commit (log/base depending on MOR/COW) → timeline marks new snapshot visible |
| Read latest snapshot | Read latest set of Parquet files referenced by Hive partitions | Read the latest committed snapshot defined by the timeline (with MOR, may involve base + logs until compacted) |

### 5.2 Hudi MOR architecture (Figure 1 recreated)
In simple terms: **Flink writes fast Avro logs; Spark periodically compacts logs into Parquet so queries stay fast.**

```mermaid
flowchart LR
  K["Kafka (high-throughput topic)"] --> F["Flink stream job\n(Hudi MOR sink)"]
  F -->|"append"| L["Avro log files\n(MOR delta logs)"]
  F -->|"async"| P["Compaction plan\n(metadata)"]
  P --> S["Spark compaction job\n(periodic)"]
  S -->|"merge"| B["Parquet base files\n(compacted)"]
  Q["Trino / analysts"] -->|"read snapshot\n(base + logs or base only)"| R["Query layer"]
  R --> L
  R --> B
```

📄 From the source: The coordination is simplified by enabling asynchronous services on the Flink writer so it generates compaction plans for Spark to act on, reducing concurrency issues by having a single actor orchestrate Hudi table services.

🧠 Engineering knowledge: Why coordination can get tricky
- If multiple writers/services independently schedule compaction, cleaning, or writes, they can race on the same file groups/partitions.
- Centralizing “who decides” (here: Flink generates plans; Spark only executes) reduces conflicting decisions even if Spark is a separate compute system.

### 5.3 Hudi COW architecture (Figure 2 recreated)
In simple terms: **Flink writes Parquet snapshots directly; you get simplicity, but your “freshness” is limited by checkpoint cadence.**

```mermaid
flowchart LR
  Src["Low-throughput source\n(Kafka or RDS changes)"] --> F["Flink writer\n(Hudi COW sink)"]
  F -->|"checkpoint commit\n(~10–15 min)"| P["Parquet files\n(new snapshot)"]
  T["Trino / analysts"] -->|"read latest committed snapshot"| P
```

📄 From the source: This design involves one component (Flink writer) and produces Parquet data snapshots at each checkpoint interval (typically 10–15 minutes).

🧠 Engineering knowledge: Why latency increases
- In COW, you often trade lower operational complexity for a coarser commit cadence (and/or larger write batches), so “latest visible snapshot” updates less frequently.

### 5.4 Kafka ingestion details: Protobuf → Hudi schema compatibility
In simple terms: **even if Kafka uses Protobuf with schema evolution, you still must map it into a schema that Hudi/Spark can interpret safely.**

📄 From the source: Grab uses Protobuf as the central data format for Kafka topics for schema evolution compatibility, but still performs transformations to make schemas compatible with Hudi.

📄 From the source: Two examples of transformations:
- Avoid Avro records that contain only a single array field.
- Convert logical decimals into fixed-byte schemas for Spark compatibility.

🧠 Engineering knowledge: Why this happens
- Hudi integrates deeply with Avro + Parquet + Spark/Hive type systems. Some Protobuf patterns do not map cleanly to Avro records.
- “Logical types” (like decimal) can have multiple physical encodings; Spark compatibility constraints may push you toward a specific encoding (fixed bytes with scale/precision metadata).

Worked example (simplified)

💭 Assumption / hypothetical: You receive a Protobuf field `decimal fare_amount = 7;` with precision 10 and scale 2.
- Logical value: `1234.56`
- One Spark-friendly encoding approach: store it as **fixed bytes** representing an unscaled integer `123456` plus scale=2 metadata.
- Your schema mapping layer must guarantee that the writer (Flink) and compactor (Spark) interpret it identically, or you will get silent value corruption.

### 5.5 Partitioning by Kafka event time (hourly) and why it matters
In simple terms: **hourly event-time partitions bound how many files each write/compaction needs to touch, which is critical on object storage.**

📄 From the source: Grab partitions Kafka-derived Hudi tables by Kafka event time up to the hour.

📄 From the source: Benefits called out:
- Faster Hudi operations; Parquet writes affect only files within the same partition.
- Each Parquet file within an event-time partition has a bounded size because event time increases monotonically.

Small concrete example

💭 Assumption / hypothetical:
- You have 24 hourly partitions per day.
- Each hour has ~10 GB of new data.

Then a compaction/planning operation that only looks at the last 2 hours touches ~20 GB worth of partition directories, instead of listing file groups across a multi-week table that could be tens/hundreds of TB and millions of objects.

### 5.6 Compaction planning optimization: `BoundedPartitionAwareCompactionStrategy`
In simple terms: **compaction planning can be dominated by “listing and scanning metadata” rather than compaction compute, so bounding partitions is a big win.**

📄 From the source: By partitioning by event time, Grab can reduce file lookups required for compaction planning by using `BoundedPartitionAwareCompactionStrategy`, selecting only log files in recent partitions and avoiding listing every partition.

🧠 Engineering knowledge:
- Object storage “LIST” operations can be slow and expensive at scale.
- Compaction planning often needs to discover candidate file groups/log files and decide which to compact; reducing the search space reduces time-to-plan and load on metadata systems.

Worked example (planning scope)

| Planner approach | What it has to list/scan | Practical effect |
|---|---|---|
| “Scan everything” compaction planning | All partitions ever written (e.g., weeks/months of hourly partitions) | Planning time grows with table age; can dominate end-to-end freshness |
| `BoundedPartitionAwareCompactionStrategy` | Only “recent” partitions (as defined by strategy config) | Planning time becomes roughly constant, tied to a sliding window |

### 5.7 RDS ingestion via Flink CDC (Ververica + Debezium)
In simple terms: **Flink CDC reads MySQL binlogs like a replication client, turning DB changes into a stream that can be upserted into Hudi.**

📄 From the source: Grab uses Ververica Flink CDC connectors to obtain binlog streams. RDS treats Flink as a replication server and streams binlog data for each MySQL change.

📄 From the source: The connector uses Debezium and outputs Kafka Connect SourceRecords with Avro schema + change data, making it straightforward to map into Hudi records.

🧠 Engineering knowledge: What “snapshot + binlog” means operationally
- **Snapshot phase:** read the current full table content (possibly chunked) to establish a baseline.
- **Streaming phase:** then consume binlog events from a consistent position.
- **Correctness requirement:** you must avoid missing or duplicating changes during the snapshot→stream handoff (CDC frameworks manage offsets and snapshot boundaries).

```mermaid
sequenceDiagram
  participant DB as MySQL (RDS)
  participant C as Flink CDC connector
  participant F as Flink writer
  participant H as Hudi table

  DB->>C: Initial snapshot rows
  C->>F: SourceRecords (snapshot)
  F->>H: Upsert baseline into Hudi
  DB->>C: Binlog change events
  C->>F: SourceRecords (binlog)
  F->>H: Upsert incremental changes
```

### 5.8 Resource phases for bounded sources (snapshot vs steady state)
In simple terms: **the initial load is the expensive part; steady-state CDC should track DB write rates.**

📄 From the source: Grab optimizes RDS sources in two phases:
1) Allocate more resources for cold start incremental snapshot (resource-heavy due to many writes).  
2) After snapshot completes, binlog processing throughput drops to DB write throughput and needs fewer resources.

| Phase | Dominant work | Typical limiting factor (🧠) | What you tune (🧠) |
|---|---|---|---|
| Snapshot | Bulk read + bulk write into lake | DB read capacity, network, sink write throughput | Parallelism, snapshot chunk size, throttling, backpressure |
| Steady state | Apply incremental binlog updates | DB change rate, serialization, state/index overhead | Task slots, checkpointing, buffer sizes, lag alerts |

🧠 Engineering knowledge: Practical capacity planning
- Snapshot is often throughput-bound by DB read capacity, network, serialization, and lake write IO.
- Steady-state is bounded by change volume; if DB writes spike, CDC backlog can grow, so you still need headroom and alerting.

### 5.9 Indexing for Hudi upserts (Bucket vs Flink State index)
In simple terms: **upserts need to quickly find where a record key lives; your index choice can become your scalability ceiling.**

📄 From the source: As of Hudi 0.14, Flink supports Bucket Index and Flink State Index.

📄 From the source: Flink State Index stores key→file mappings in memory. With unbounded Kafka sources, state can grow indefinitely, and preserving state across deployments/config updates adds complexity.

📄 From the source: Grab chooses Bucket Index because partitions don’t change drastically across the week and it’s simpler operationally.

📄 From the source: Limitation: bucket count is hard to update, and it imposes a parallelism limit as traffic grows.

🧠 Engineering knowledge: Why bucket count relates to parallelism
- Bucket Index typically maps a record key to a bucket ID, and each bucket maps to file groups that can be written in parallel.
- If bucket count is fixed and your pipeline wants to scale beyond it, you can end up with hot buckets or parallelism caps.

Worked example (Bucket Index mapping)

💭 Assumption / hypothetical: `bucket_id = hash(booking_id) mod 8` for an hour partition.

| booking_id | hash(booking_id) (toy) | bucket_id | file group |
|---:|---:|---:|---|
| 7 | 103 | 7 | `bucket-7/filegroup-…` |
| 42 | 210 | 2 | `bucket-2/filegroup-…` |
| 99 | 305 | 1 | `bucket-1/filegroup-…` |

If you later want to scale from 8 buckets to 16 buckets, naive modulo hashing remaps many keys to new buckets (mass movement). Consistent hashing is designed to reduce that remapping when adding buckets.

📄 From the source: Future direction is to explore consistent hashing so the number of buckets can grow “seamlessly” while maintaining Parquet file sizing.

## 6. Scaling & performance math

💭 Assumption / hypothetical: You ingest a high-throughput Kafka topic at 50,000 events/sec, average event payload 500 bytes (after serialization), and you target “minute-level” lake freshness.

### Write volume per hour partition
- Events per hour: \(50{,}000 \times 3600 = 180{,}000{,}000\) events
- Raw bytes per hour: \(180{,}000{,}000 \times 500 \approx 90\,GB\) (before compression and Parquet encoding)

**Implication:** Hourly partitioning makes operational sense because:
- The partition is “large but bounded”, allowing compaction jobs to focus on recent partitions.
- Without partitioning, compaction planning might have to scan many days/weeks worth of objects.

### Compaction planning vs compaction compute
🧠 Engineering knowledge: In lakehouse systems, “planning” (listing files, reading metadata, selecting candidates) can be a dominant bottleneck when:
- You have millions of objects in a table directory.
- You do frequent commits (common in near-real-time ingestion).

📄 From the source: `BoundedPartitionAwareCompactionStrategy` reduces planning cost by restricting planning to recent partitions.

### Bucket Index growth pressure
💭 Assumption / hypothetical: With a fixed 256 buckets, if traffic grows 10x and your desired writer parallelism grows 10x, you may hit:
- Hot buckets (skewed writes) → larger files, slower compaction.
- Parallelism cap (cannot scale tasks independently of bucket mapping) → backlog increases → freshness degrades.

**Real bottleneck called out by the blog:** bucket count “cannot be updated easily” and becomes obsolete as traffic grows.  
**Mitigation direction (blog):** consistent hashing to allow bucket growth with minimal remapping.

### 10x / 100x scale thinking
- **10x events:** planning and indexing overhead grows; partition-bounded planning becomes even more important; compaction must scale (more Spark resources or more frequent runs).
- **100x events:** you likely need additional strategies beyond what’s in the blog (e.g., better indexing, smarter clustering, tighter schema discipline, isolating hot keys/partitions).  
💭 Assumption / hypothetical: At this scale, object store request rates and metadata contention often become first-order constraints.

## 7. Design decisions & alternatives

### Why MOR for high throughput, COW for low throughput
| Choice | Why it helps | Main tradeoff |
|---|---|---|
| MOR (Flink writes Avro logs; Spark compacts) | Fast streaming writes, can reach “minute-level” freshness while keeping Parquet query performance via compaction | Added moving parts (Spark compaction), operational coordination, and compaction backlog risk |
| COW (Flink writes Parquet snapshots) | Simpler system (one writer), simpler query path (read Parquet snapshot) | Higher write cost / higher visibility latency (tied to checkpoint interval ~10–15 min) |

📄 From the source: Grab explicitly makes this throughput-based tradeoff.

### Why event-time partitioning (hourly) for Kafka
| Option | Pros | Cons |
|---|---|---|
| Partition by event-time hour (chosen) | Bounds file fan-out; compaction planning can focus on recent partitions; aligns with monotonic event-time growth | Late events (out-of-order) may land in older partitions and complicate compaction/backfills (not discussed in source) |
| Partition by ingestion time | Operationally simpler when events arrive late | Queries by event time may scan more; semantics can be confusing |
| No partitioning | Simplifies layout | Writes/compaction touch more files; planning costs explode as table grows |

🧠 Engineering knowledge: Event-time partitioning is a common analytics pattern, but you must define how to handle late arrivals (watermarks, allowed lateness), which the blog does not cover.

### Hudi vs Iceberg vs Delta Lake (blog mentions ecosystem)
📄 From the source: Grab plans to evaluate features like record-level indexing and pre-join tables and notes the ecosystem includes Hudi, Iceberg, and Delta Lake.

🧠 Engineering knowledge (high-level, not Grab-specific):
- **Hudi:** strong streaming upsert story; MOR/COW choices; commit timeline + table services.
- **Iceberg:** snapshot-based tables with strong schema evolution and partition spec evolution; good for multi-engine reads/writes.
- **Delta Lake:** transaction log approach popular in Spark ecosystems; good incremental processing patterns.

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Compaction lags behind (MOR) | Growing number/size of log files; compaction queue metrics; slower queries | Query performance degrades; “minute-level” freshness may remain but reads get costlier | Scale Spark compaction; adjust compaction frequency; temporarily relax freshness targets | Capacity planning; bounded partition planning; alert on backlog |
| Bucket Index becomes bottleneck | Writer throughput plateaus; increasing lag; hot buckets | Ingestion falls behind; partitions produce overly large/small Parquet files | Repartition / redesign bucket strategy (potentially disruptive) | Explore consistent hashing; monitor key distribution; avoid fixed bucket counts that can’t evolve |
| CDC snapshot overloads RDS | DB read latency/CPU spikes during snapshot | Production impact risk; snapshot slows; lake freshness delayed | Throttle snapshot; run off-peak; increase DB read replicas | Limit snapshot concurrency; carefully size snapshot resources (blog suggests “more resources” in this phase) |
| CDC offset/state mismatch during upgrades | Wrong offsets or missing state detected in logs; data anomalies | Duplicate/missing updates; inconsistent table state | Re-bootstrap from snapshot; validate with reconciliation jobs | Strict deployment process; checkpoint/offset management; staging validations |
| Schema evolution breaks Hudi/Spark compatibility | Job failures on deserialize; wrong types in queries | Pipeline stops or silent data corruption risk | Roll back schema; add translation; backfill | Contract tests for schema mapping; enforce compatibility rules across Protobuf/Avro/Spark |
| Object storage listing latency | Slow compaction planning; high metadata operation times | Increased end-to-end latency and cost | Reduce planning scope; cache metadata; tune strategies | Partitioning by event time; bounded planning strategies (as in blog) |

## 9. Critical evaluation

- **Strength: pragmatic pipeline split (Flink for ingest, Spark for compaction).** It matches engine strengths: streaming writes vs heavy batch merge work.
- **Strength: explicit source-aware configurations.** Separating high/low throughput and Kafka/RDS is realistic and reduces “one size fits none” failures.
- **Risk: compaction as a second system of truth.** MOR relies on compaction health; if compaction falls behind, query performance suffers even if ingestion is healthy.
- **Risk: bucket index scalability ceiling.** The blog correctly identifies that a fixed bucket count can age poorly; migrating indexing strategies later can be painful.
- **Gap (not in source): late/out-of-order event handling.** Event-time partitioning interacts with late arrivals and watermark policies; implementations must define allowed lateness and backfill behavior.
- **Gap (not in source): governance and quality controls.** Near-real-time pipelines often need data quality checks, schema registry policies, and backfill tooling to handle bad writes.

## 10. Interview angle (Staff / Principal)

### How to present this design in an interview
Frame it as a lakehouse ingestion problem with competing constraints:
- Analysts need low-latency data without touching production systems.
- Storage is object storage (immutable blobs), so updates and indexing are non-trivial.
- Need a table format for ACID snapshots and incremental maintenance.
- Use different ingestion strategies based on throughput and source type.

### Follow-up questions (with model answers)

1) **Why does Parquet + Hive struggle with frequent updates?**  
<details><summary>Answer</summary>
Parquet is columnar/compressed; updating a single record often requires rewriting large portions of a file/row group. Hive-style tables typically treat files as immutable units, so record-level updates are not first-class. On object storage, “update” becomes “write new objects + update metadata”.
</details>

2) **What does MOR buy you compared to COW?**  
<details><summary>Answer</summary>
MOR decouples “fast ingestion” from “optimized analytics layout”: you append changes quickly to log files, then compact in the background into Parquet. COW simplifies reads because each commit is already a Parquet snapshot, but the write path is heavier and can increase latency.
</details>

3) **Why centralize compaction planning in Flink?**  
<details><summary>Answer</summary>
Multiple independent actors planning compaction/writes can race on the same partitions/file groups. Having Flink (the primary writer) generate compaction plans gives a single coordinator. Spark becomes an executor, reducing concurrency hazards.
</details>

4) **Why partition by event time hour for Kafka?**  
<details><summary>Answer</summary>
It bounds the working set for writes and compaction to a small set of recent partitions. That reduces file listing/lookup overhead, which is often expensive on object storage. Hour granularity balances too many partitions (minute) vs too much data per partition (day).
</details>

5) **What’s the biggest long-term scaling risk in the blog’s approach?**  
<details><summary>Answer</summary>
The Bucket Index with a fixed bucket count can become the parallelism ceiling and can lead to hot buckets as traffic grows. Re-indexing or changing bucket layouts later can be disruptive, so you need a growth plan (e.g., consistent hashing).
</details>

6) **How would you measure “near real-time” success here?**  
<details><summary>Answer</summary>
Track end-to-end freshness: source event time or binlog time to “query-visible commit time”. For CDC, emit binlog timestamps at ingestion (the blog does this). For Kafka, track watermark lag and commit visibility lag. Alert on sustained lag and compaction backlog.
</details>

### Common mistakes
- Treating compaction as optional and not budgeting resources/alerts for it.
- Ignoring schema/type-system differences between Protobuf, Avro, Spark, and SQL engines.
- Choosing a partition key without considering late data and operational backfills.
- Picking an index strategy that can’t evolve as volume grows.

## 11. Key insights & reusable patterns

- **Use a table format, not just files.** ACID snapshots on object storage require metadata and commit semantics.
- **Split fast writes from optimized reads.** MOR is a general pattern: append cheaply, compact later.
- **Bound your maintenance work.** Partitioning + bounded planning is a common fix for object-store listing overhead.
- **Plan for index evolution.** Indexing choices often become scaling bottlenecks; bake in a growth path early.
- **Treat CDC as two phases.** Snapshot and steady state have different bottlenecks and resource needs.

## 12. Common misconceptions

- “Object storage tables can be updated like a database.”  
  They can, but only with a table format and metadata semantics; you usually rewrite files, not update in place.
- “MOR always gives the lowest latency.”  
  MOR can have low write latency, but freshness and query performance depend on compaction health and commit cadence.
- “CDC is cheap once you set it up.”  
  Snapshot phase can be the hardest and riskiest part for production DBs; it needs careful resource planning and throttling.

## 13. Revision cheat sheet

- **Parquet vs Avro:** Parquet = read-optimized columnar; Avro = write-friendly row/log encoding.  
- **Hudi MOR:** fast log writes now, compact to Parquet later.  
- **Hudi COW:** write Parquet snapshots directly, simpler but higher latency/cost.  
- **Kafka (unbounded):** partition by event time hour; use bounded compaction planning.  
- **RDS (bounded):** snapshot + binlog (CDC); resource-heavy snapshot, lighter steady state.  
- **Indexing:** Bucket Index is simple but hard to resize; state index can grow without bound and complicate upgrades.

## 14. Self-test questions

1) Why does “update one record” often mean “rewrite a lot” in Parquet-on-object-storage systems?  
<details><summary>Answer</summary>
Because Parquet is columnar and compressed; files are immutable blobs in object storage, so changes produce new files/objects and updated metadata, often at a granularity larger than a single record.
</details>

2) In MOR, what can go wrong if compaction falls behind?  
<details><summary>Answer</summary>
Queries may have to scan/merge many log files, increasing latency and cost. Maintenance backlog can also increase metadata overhead and delay optimizations that keep files well-sized.
</details>

3) What’s the key operational reason to have a single actor coordinate compaction plans?  
<details><summary>Answer</summary>
To avoid concurrency conflicts where multiple services schedule overlapping maintenance work or write to the same file groups, leading to failures or inconsistent metadata.
</details>

4) Why does partitioning by event time help compaction planning?  
<details><summary>Answer</summary>
It limits the number of partitions and files the planner must list and inspect. Bounded strategies can focus on recent partitions instead of scanning the entire table namespace.
</details>

5) Why can a Flink State Index be risky for unbounded streams?  
<details><summary>Answer</summary>
Because the key→file mapping can grow without bound as new keys appear. Preserving and migrating that state safely across upgrades/config changes adds operational complexity.
</details>

6) What is the main limitation of a fixed Bucket Index as volume grows?  
<details><summary>Answer</summary>
You can hit a parallelism ceiling and hot buckets. Resizing bucket counts is hard, so the configuration can become obsolete and require disruptive changes later.
</details>

7) For CDC from RDS, why do snapshot and steady-state phases need different resource plans?  
<details><summary>Answer</summary>
Snapshot reads and writes the entire current dataset, which is IO/compute heavy. Steady state follows binlog change rate, which is typically lower and more stable than full-table load.
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Title | Near real-time analytics on the data lake | Title; §§2–4 |
| Authors/date/read time | Shi Kai Ng, Shuguang Xiang; 23 Feb 2024 | Header |
| Introduction: analysts query data lake | Lake is interface between analytics and production | 📰 paragraphs 1–2; §2 |
| Vanilla lake stack | Object storage + Hive metastore + Parquet | 📰; Keywords; §5.1 |
| Problem reason #1 | Hive Parquet updates require rewriting; unpartitioned update implies rewrite all | 📰; §5.1 |
| Problem reason #2 | Parquet writes expensive vs row format | 📰; §1.1; §5.1 |
| Scheduled downstream transformations | Scheduled jobs add latency cumulatively | 📰; §2 |
| Hudi introduction | Hudi supports fast writes with Avro+Parquet on MOR | 📰; §1.2; §5.2 |
| Commit timeline | Timeline allows ACID guarantees | 📰; §1.2; Keywords |
| Source characteristics | Config differs by throughput and Kafka vs RDS | 📰; §2 |
| High throughput section | Choose MOR; Flink writes Avro logs | 📰; §5.2 |
| Figure 1 | MOR architecture with Flink + Spark compaction | §5.2 diagram |
| Coordination simplification | Flink async services generate compaction plans for Spark | 📰; §5.2; Interview Q3 |
| Low throughput section | Choose COW; only Flink writer | 📰; §5.3 |
| Figure 2 | COW architecture | §5.3 diagram |
| Checkpoint latency number | Parquet snapshots each checkpoint ~10–15 minutes | 📰; §1.4; §5.3 |
| Kafka sources: Protobuf | Protobuf central format; schema evolution compatible | 📰; Keywords |
| Kafka schema transformations | Fix single-array-field Avro record; decimal logical→fixed bytes | 📰; §5.4 |
| Kafka partitioning choice | Partition by Kafka event time up to hour | 📰; §5.5 |
| Partitioning benefits | Faster ops; bounded file sizes; Parquet writes limited to partition | 📰; §5.5 |
| Compaction planning optimization | Use `BoundedPartitionAwareCompactionStrategy` to reduce partition listing | 📰; §5.6 |
| RDS sources: Flink CDC | Use Ververica connectors, stream binlog as replication server | 📰; §5.7 |
| Debezium / KC SourceRecord | CDC uses Debezium; emits Kafka Connect SourceRecord | 📰; Keywords; §5.7 |
| Binlog timestamp metric | Emit binlog timestamp to monitor observed ingestion latency | 📰; Interview Q6 |
| RDS optimization phase 1 | More resources for cold start incremental snapshot | 📰; §5.8 |
| RDS optimization phase 2 | Lower resources after snapshot; throughput ~DB writes | 📰; §5.8 |
| Indexing need | Index needed to locate file groups for upserts | 📰; §5.9 |
| Index options | Flink supports Bucket Index or Flink State Index (Hudi 0.14) | 📰; §5.9 |
| State index concerns | Unbounded sources grow indefinitely; state preservation across deployments complex | 📰; §5.9; failures table |
| Bucket index chosen | Simplicity; partition sizes stable across week | 📰; §5.9 |
| Bucket index limitation | Bucket count hard to update; parallelism limit; config obsoletes | 📰; §6; §5.9 |
| Consistent hashing future | Explore consistent hashing for scalable buckets | 📰; §6; §5.9 |
| Impact: business metrics | Lower-latency ad hoc queries; join Hudi with Hive in Trino; fresh dashboards | 📰; TL;DR; Keywords |
| Impact: fraud | Minute-level latency; multi-day lookbacks; avoid impacting prod RDS/Kafka | 📰; TL;DR |
| What’s next | Record-level indexing, pre-join tables; evaluate Iceberg and Delta Lake | 📰; Keywords; §7 |
| References list | Hudi, Ververica Flink CDC, Debezium | References |

## References

- 📄 From the source: Apache Hudi overview: `https://hudi.apache.org/docs/next/overview/`
- 📄 From the source: Ververica Flink CDC connectors: `https://github.com/ververica/flink-cdc-connectors`
- 📄 From the source: Debezium MySQL connector docs: `https://debezium.io/documentation/reference/stable/connectors/mysql.html`

