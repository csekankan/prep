# Real-Time Denormalized Data Streaming Platform (Parts 1–3) — Explained

> **Source:** [Real-Time Denormalized Data Streaming Platform (Part 1)](https://engineering.razorpay.com/real-time-denormalized-data-streaming-platform-part-1-9f3c730dd9c6) · [Real-Time Denormalized Data Streaming Platform (Part 2)](https://engineering.razorpay.com/real-time-denormalized-data-streaming-platform-part-2-97dfff40fd8d) · [Real-Time Denormalized Data Streaming Platform (Part 3)](https://engineering.razorpay.com/real-time-denormalized-data-streaming-platform-part-3-optimisations-and-monitoring-5f7a58d9d97) · Razorpay Engineering · Mar 30, 2023 / Apr 21, 2023 / May 5, 2023
> **Concept:** 04-streaming-cdc-and-queues
> **Related sources used:** none
> **Access notes:** full text of all 3 parts obtained via browser copy of the original posts; images recreated from text.
> **Reading time:** ~60 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

### 📰 Part 1 — Why daily denormalized facts broke (and why secondary updates are the hard part)

📄 From the source: Razorpay's Merchant Reporting Platform generates reports from denormalized tables called **facts** (wide, pre-joined tables). Facts were refreshed daily, so freshness could be **up to 24 hours**.

📄 From the source: Merchants ask for two classes of reports:
- Till yesterday: query the daily fact.
- Till now: do a **lambda merge** (merge daily fact with a **near-real-time (NRT)** store).

📄 From the source: Their daily fact build is a **full refresh** Spark job: it scans the data lake **since inception**, joins all tables in the fact, and writes the denormalized output to S3 as a **Delta** table.

📄 From the source: This takes **~7–8 hours** on **~15+ high-end EC2 instances**, and gets costlier as data grows.

📄 From the source: Goals:
- Reduce fact freshness from **24h** to **< 1h**.
- Move from full refresh to **incremental refresh**.

📄 From the source: Constraints:
- **Volume**: **~3–6 million events per 10 minutes** for common entities.
- **Mutability**: entities can update multiple times/hour, or even **after 2 years** (refunds).
- **Since inception queries**: time ranges are arbitrary.
- **Correctness**: "100% correct"; losing one event can cause reconciliation issues.
- **Join complexity**: many large joins, avoid wasted shuffles.
- **Schema evolution**: **30+ schema change requests per quarter**.
- **Storage**: facts can be **~300–400 columns** and **TBs**, total "100s of TBs".

📄 From the source: The key technical trap is **secondary-table updates**. They illustrate a fact with a primary table **A** and a secondary table **B**. CDC producers (Maxwell/Debezium) publish changes to Kafka. If you only process A events, B updates never appear in the fact.

📄 From the source: Processing B events is sink-dependent. For an S3-backed (Parquet/Delta) fact, objects are immutable. Updates become read-modify-write of files, but to even find the right files you need the primary table's **partition key** and **primary key**.

📄 From the source: With 10–20 tables, joins form a dependency graph (an **N-ary tree**). Updates can occur deep in the tree. To propagate them, you must walk the graph to discover which primary rows (and thus which partitions/files) are impacted.

📄 From the source: Special cases they call out:
- **High cardinality**: one update fans out to millions of fact rows.
- **Missing dependencies**: child arrives before parent exists in lookup store; retries can be indefinite.
- **One-to-many / many-to-many**: you need composite keys (example: \(A.id, C.id, D.id\)).
- **Redundant events**: two different table events can lead to the same final denormalized state.

📄 From the source: Their first cut solution: Spark Structured Streaming consumes CDC events from Kafka, uses a JSON Fact Config parsed into a dependency graph, uses **TiDB** as an NRT lookup store for indexed fetches, and **upserts** into Delta on S3. Unjoined records go to a temporary store for later retries.

### 📰 Part 2 — The concrete algorithm: config → dependency graph → per-batch node processing

📄 From the source: Part 2 reframes the requirement: microservices normalize data across domains, but reporting needs a unified denormalized view. Daily ETL creates staleness and increasing runtime; real-time use cases depend on reports.

📄 From the source: High-level design:
- Spark streaming listens to change events from Kafka.
- It does indexed lookups against an NRT store.
- It upserts denormalized rows into a Delta table on S3.

📄 From the source: The pipeline starts from a **Fact Config** JSON. The config includes:
- `source-config` (Kafka topics + micro-batch duration)
- `primary_table` (name, database, columns)
- `join_tables` (tables, join type, join condition, columns)
- `lookup-config` (connections for the indexed lookup store)
- `sink-config` (sink type: Pinot or Delta, plus **primary key** and **partition key**)

📄 From the source: **Pre-processing** builds an in-memory **dependency graph** (N-ary tree). Each node stores table details plus child pointers and one parent pointer. This graph is reused for every micro-batch.

📄 From the source: **Micro-batch processing**:
- Read Kafka as a Spark **RDD** of events spanning all tables.
- Traverse the dependency graph in **level order** and process each node.

📄 From the source: Per node:
1) filter records for the node's table
2) repartition by table primary key
3) dedupe to keep the latest record per id
4) join via NRT lookups (primary vs secondary differs)
5) convert to denormalized DataFrame (Avro schema) and **upsert** to Delta

📄 From the source: **Primary table processing** (forward traversal): traverse level-order and perform batched lookups (collect distinct ids then `WHERE id IN (...)`). Independent lookups at the same level run in parallel (example: (Refunds, Payments) in parallel, then (Tokens, Orders) in parallel). Lookup results are stored in a hashmap keyed by table name.

📄 From the source: **Secondary table processing** (backward traversal): for a secondary update (example: Orders), you must back-traverse to root (Orders → Payments → Transactions) to fetch the root's primary key and partition key so the Delta merge can prune. This traversal yields a **partially denormalized** row, and they state Delta supports partial row updates.

📄 From the source: Unjoined records happen when parents are missing/out-of-order (examples: order arrives before payment exists in lookup store; payment has null join key then later update; dependent record never arrives). They initially store unjoined records in a temporary table and retry across batches.

📄 From the source: TTL was introduced to cap retries; the default TTL was **2 years** when no SLA existed. Most entities used default TTL, so the retry table accumulated and increased batch processing time.

### 📰 Part 3 — Production optimizations: skip redundant work, touch fewer files, and monitor it

📄 From the source: Part 3 recaps the same pipeline: config → dependency graph, micro-batch RDD, node-by-node level-order processing, primary forward traversal vs secondary backward traversal, then Delta merge.

📄 From the source: They explain why they chose Delta on S3: upserts, cheap scalable storage, Spark compatibility, ACID guarantees, pruning/indexing, query via Trino/Querybook, compression, and OSS support.

📄 From the source: Delta drawbacks they accept:
- No concurrent writes to the same file.
- Copy-on-write: even one record change rewrites whole files.
- Efficient merge requires partition values (application must compute them).

📄 From the source: Optimizations:
- **Broadcast cache**: per-batch hashmap keyed by (entity, pk) storing `updated_at` and SHA-256 of full record; broadcast to executors; used to drop redundant child events. They filtered **up to 70% of secondary updates** in most cases.
- **Z-ordering**: cluster by `(primary_key, merchant_id)` to colocate related rows into fewer files. They ran Z-order once every **6 batches** for partitions modified in the last **15 days**. With Databricks help, they parallelized Z-order by partition ranges, reducing Z-order time by **75%**.
- **Low shuffle merge**: avoid shuffling unmodified records; modified records still shuffle. File size tradeoffs remain; they use optimizeWrite.
- **Unjoined records redesign**: remove temporary table. Discard unjoined records; later, when a parent arrives, look up downstream children and update then. They modify secondary traversal to (1) back-traverse to root for keys/partition, then (2) forward traverse to leaf nodes to catch missed downstream state.
- **Same-level parallelism**: process nodes in parallel at the same level once parent metadata is available.

📄 From the source: Tuned Spark/Delta configs:
- `spark.databricks.delta.optimizeWrite.enabled true`
- `spark.databricks.delta.autoCompact.enabled false`
- `spark.sql.adaptive.enabled true`
- `spark.databricks.delta.optimize.maxFileSize 134217728`
- `spark.databricks.delta.merge.enableLowShuffle true`

📄 From the source: Monitoring:
- Prometheus client library captures metrics in the job.
- Job pushes to a Prometheus VM agent accessible from Databricks.
- VictoriaMetrics stores metrics.
- Grafana dashboards/alerts.
Metrics include lag (source→target), latency (lookup, batch, Delta writes), throughput, partitions touched, and filtered volume.

📄 From the source: Remaining pain points: fanout/high-cardinality updates (use staging + off-peak merge), multiple Delta writes per batch, partition prefix/pruning uncertainty, schema evolution/backfills, alias handling.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Fact | A denormalized, wide reporting table built from many joins so report queries are fast. |
| Denormalization | Precomputing joins into a single row shape instead of joining at query time. |
| Freshness | Delay between source truth and fact table availability (goal < 1 hour). |
| Full refresh | Rebuilding the entire fact from all history since inception. |
| Incremental refresh | Updating only changed entities rather than recomputing all history. |
| Lambda merge | Serving real-time reports by merging daily facts with near-real-time deltas. |
| CDC | Change Data Capture, emitting inserts/updates/deletes as a stream of events. |
| Maxwell | CDC producer mentioned as a possible event source. |
| Debezium | CDC producer mentioned as a possible event source. |
| Kafka | Messaging/log system carrying CDC events per table/topic. |
| Topic | A Kafka stream, typically one per table/entity in this pipeline. |
| Spark Structured Streaming | Spark's streaming engine, used here as repeated micro-batches. |
| Micro-batch | One streaming iteration, read events, compute joins, merge into sink, commit progress. |
| RDD | Spark Resilient Distributed Dataset, the distributed collection used for batch events in Part 2. |
| Fact Config | JSON configuration that defines tables, joins, lookup store, and sink merge/partition rules. |
| Dependency graph | N-ary tree of joins rooted at the primary table, used to drive lookups/traversals. |
| Level-order traversal | Breadth-first processing of dependency graph nodes (by depth). |
| Primary table | Root table that drives partitioning and merge keys for the fact sink. |
| Secondary table | Joined tables whose updates still must be reflected in the fact. |
| Primary flow | Processing primary table events by traversing forward to fetch join tables. |
| Secondary flow | Processing secondary events by traversing backward to root to recover partition and merge keys. |
| Lookup store | Indexed store holding latest row state for point lookups during denormalization. |
| TiDB | The indexed NRT lookup store used to fetch join-side rows efficiently. |
| Upsert | Update existing row or insert if absent, required for mutable entities. |
| Partition key | Column(s) used to partition the Delta sink for pruning and write isolation. |
| Partition pruning | Restricting merge work to relevant partitions/files using known partition values. |
| Delta Lake | Lakehouse table format, Parquet data files plus transaction log enabling merges. |
| Copy-on-write | Updating data by rewriting the affected data files rather than in-place changes. |
| Transaction log | Delta metadata log that records file adds/removes and table versions atomically. |
| Tombstone | Marking old files as removed after a merge while keeping version history. |
| Z-order | Clustering rows by multiple keys so related rows land in fewer files and skip better. |
| Data skipping | Delta ability to avoid reading files that cannot match predicates due to min/max stats. |
| Broadcast variable | Spark mechanism for sending a read-only object (like a hashmap) to executors. |
| Broadcast cache | Per-batch hashmap used to skip redundant child events (by updated_at + SHA-256). |
| SHA-256 | Hash used to fingerprint record content for redundancy detection. |
| Low shuffle merge | Delta feature to avoid shuffling unmodified rows during merge rewrites. |
| optimizeWrite | Delta setting to target output file sizes and avoid tiny-file churn. |
| AQE | Adaptive Query Execution, Spark feature enabled to optimize plans at runtime. |
| Temporary table | Initial persistent retry store for unjoined records across batches. |
| TTL | Time-to-live to stop retrying unjoined records (default 2 years in Part 2). |
| Staging area | Separate lane for fanout updates, merged back during non-traffic hours. |
| Trino | Query engine used to query Delta facts (via Querybook). |
| Querybook | SQL UI used to run Trino queries over the fact tables. |
| Grafana | Dashboards and alerting UI for pipeline metrics. |
| VictoriaMetrics | Time-series DB storing pipeline metrics, queried by Grafana. |

## TL;DR (5 bullets max)

- **Baseline pain**: daily full refresh took **~7–8h** on **~15+ EC2s** and facts could be **24h stale**.
- **Hard part**: reflecting **secondary-table updates** into an S3-backed Delta fact requires recovering root keys and partitions.
- **Core build**: Fact Config → dependency graph; Spark micro-batches read Kafka CDC; TiDB indexed lookups; Delta upsert merges.
- **Part 2 mechanics**: per node filter → repartition → dedupe latest-per-id; primary forward traversal vs secondary backward traversal and partial updates.
- **Part 3 ops/perf**: broadcast cache filtered **up to 70%** secondary updates; Z-order (pk, merchant_id) and parallel Z-order (**75% faster**); low shuffle merge; monitoring via Prometheus VM agent → VictoriaMetrics → Grafana.

## 1. Prerequisites — concepts you need first

### Denormalized fact tables (wide tables for scan-friendly reporting)

**What it is:** A fact is a wide, denormalized table that pre-joins data for faster report queries.
**Why it matters here:** The whole project exists because query-time joins across 10–20 tables are too slow and operationally painful.
**How it works (tiny example):**
- Normalized: `transactions(txn_id, payment_id)` + `payments(id, status)`.
- Fact row: `(txn_id, payment_id, payment_status)`.
- Reports scan the fact instead of joining at runtime.

### CDC and "latest state" (events are not rows)

**What it is:** CDC is a stream of row changes over time (inserts/updates/deletes).
**Why it matters here:** Reporting wants the *current correct* denormalized state, but the stream can contain multiple updates for the same id in one micro-batch.
**How it works (tiny worked example):**
- CDC events for `payment_id=9` in one batch: (10:00, status=captured) then (10:02, status=refunded).
- The job repartitions by `payment_id` and keeps the record with max `updated_at`.
- Downstream joins and Delta merges run once for payment 9, and the fact ends with `status=refunded`.
- This is why the sink must support **upserts**: you are maintaining *latest state*, not append-only history.

### Kafka ordering limits (why out-of-order joins happen)

**What it is:** Kafka orders only within a partition and topic.
**Why it matters here:** Different tables mean different topics, so parent and child events can arrive in any order.
**How it works (tiny example):**
- Order event arrives, but payment row isn't in TiDB yet.
- Join fails, producing an unjoined record.

### Spark micro-batches and lag (freshness is a runtime property)

**What it is:** Structured Streaming runs a loop: read offsets → compute joins/lookups → merge to sink → commit offsets.
**Why it matters here:** The system's freshness SLO depends on batch runtime. If a batch takes longer than the interval, lag accumulates even if nothing is 'wrong' logically.
**How it works (tiny worked example):**
- Batch interval = 60s. Batch runtime = 90s.
- After 10 batches, backlog is ~10×(90-60)=300s (5 minutes) of delay.
- Optimizations in Part 3 (skip redundant events, touch fewer files, parallelize siblings) are specifically about pulling runtime back under the interval.

### Delta merge and file rewrite amplification (why layout matters)

**What it is:** Delta merges apply upserts by rewriting Parquet data files (copy-on-write) and recording changes in the transaction log.
**Why it matters here:** The pipeline is dominated by how many files a merge must scan and rewrite. Secondary updates are scary because they can scatter across many partitions/files unless you can prune precisely.
**How it works (tiny worked example):**
- Suppose a partition (one day) has 20 data files of ~128 MiB each.
- One secondary update changes 1 row that happens to be in 1 file. The merge rewrites that *entire* ~128 MiB file (plus metadata), not just the row.
- If you cannot provide the correct partition value, the merge may scan many partitions to find matching keys, multiplying work.
- This is why the series emphasizes recovering **partition keys** (secondary flow), clustering (Z-order), and reducing redundant merges (broadcast cache).

### Dependency-graph traversals (forward vs backward)

**What it is:** A join plan represented as a tree rooted at the primary table.
**Why it matters here:** Primary events can traverse forward; secondary events must traverse backward to recover root partition and merge keys.
**How it works (tiny example):** An orders update needs a lookup to payments then transactions to learn `transactions_created_date` for pruning.

## 2. The problem

📄 From the source: Daily fact refresh caused up to **24h staleness** and ran for **~7–8 hours** on **~15+ EC2 instances**. The job scans data since inception and the runtime grows with history.

📄 From the source: The system must satisfy:
- correctness ("100% correct") under mutable updates
- near-real-time freshness (< 1 hour)
- high throughput (3–6M events / 10 minutes)
- deep multi-table joins with tricky cases (fanout, one-to-many, missing deps)
- frequent schema changes and expensive backfills

The hard requirement is: keep a denormalized fact correct when changes come from any table, while writing to an object-store-backed sink that makes updates expensive.

## 3. The solution at a glance

📄 From the source: A Spark streaming job consumes Kafka CDC, builds a dependency graph from config, does indexed lookups in TiDB, and upserts into Delta on S3. Part 3 adds caching, clustering, and monitoring.

```mermaid
flowchart LR
  DB["Microservice DBs"] --> CDC["CDC (Maxwell/Debezium)"] --> K["Kafka"]
  FC["Fact Config (JSON)"] --> DG["Dependency graph"]
  K --> SJ["Spark micro-batches"]
  SJ -->|"point lookups"| TB["TiDB (lookup store)"]
  SJ -->|"upsert"| DL["Delta on S3 (facts)"]
  DL --> TR["Trino/Querybook"]
  SJ --> MET["Metrics"] --> VM["VictoriaMetrics"] --> GR["Grafana"]
```

## 4. How it works — step by step

### Running example (concrete)

Dependency graph:
- `transactions` (primary)
- `payments` joined on `transactions.entity_id = payments.id`
- `orders/refunds/tokens` joined from payments

Concrete rows:
- `orders(id=o10, payment_id=p77, updated_at=10:00)`
- `payments(id=p77, merchant_id=m5, updated_at=10:01)`
- `transactions(id=t42, entity_id=p77, created_date=2023-04-21, updated_at=10:02)`

### Step-by-step batch flow

1) Build dependency graph from Fact Config (startup).
2) Read Kafka micro-batch into an RDD.
3) For each node in level order: filter → repartition by PK → dedupe latest-per-id.
4) Primary node: forward traversal, do batched lookups and assemble full rows.
5) Secondary node: backward traversal to root to fetch `transactions_id` + `transactions_created_date`, then create patch rows.
6) Apply broadcast cache to drop child events already covered.
7) Delta merge patches/rows into S3 partitions.

```mermaid
sequenceDiagram
  participant KF as Kafka
  participant SJ as Spark
  participant TB as TiDB
  participant DL as Delta

  KF->>SJ: CDC events (micro-batch)
  SJ->>SJ: Per node filter, repartition, dedupe
  SJ->>TB: Batched lookups (WHERE IN)
  TB-->>SJ: Latest rows
  SJ->>SJ: Build full rows or patches
  SJ->>DL: Delta merge upsert (partition-aware)
  DL-->>SJ: Commit new version
```

## 5. Deep dive — internals

### Fact Config and dependency graph

In simple terms: config is the contract that lets one generic job build many facts without hardcoding join logic.

📄 From the source: Config includes `source-config`, `primary_table`, `join_tables`, `lookup-config`, and `sink-config` (Pinot/Delta + primary and partition keys). It is parsed into an N-ary tree with parent/child pointers.

Visual (recreated shape from Part 2):

```json
{
  "source-config": {"topics": ["topic_1"], "batch-duration": "X"},
  "primary_table": {"table_name": "transactions"},
  "join_tables": [{"table_name": "payments", "join_info": {"join_type": "left_outer"}}],
  "lookup-config": {"DB1": "conn"},
  "sink-config": {"type": "delta-table", "primary_key": ["transactions_id"], "partition_key": ["transactions_created_date"]}
}
```

### Node processing: dedupe before join

In simple terms: you want one latest state per entity id per batch, otherwise you do wasted joins and wasted merges.

📄 From the source: Per node, they repartition by PK and keep the latest record per id.

Worked example (why this matters):
- If one payment updates 5 times in a batch, joining all 5 would produce 5 candidate merges.
- Deduping to the latest produces 1 join and 1 merge candidate.

### Primary flow: forward traversal and level-parallel lookups

In simple terms: primary events give you root keys, so you can fetch children efficiently and assemble full denormalized rows.

📄 From the source: Lookups are batched by collecting distinct join keys, then querying lookup store with `WHERE id IN (...)`. Same-level nodes are processed in parallel.

Mini table (from the example schedule they described):

| Stage | Lookups in parallel |
|---|---|
| After root | Refunds and Payments |
| After those | Tokens and Orders |

### Secondary flow: backward traversal and partial updates

In simple terms: a secondary event cannot be merged efficiently until you recover the root partition values.

📄 From the source: Secondary processing back-traverses (Orders → Payments → Transactions) to fetch root primary and partition keys. They state Delta supports partial row updates, so the patch can include only the needed columns.

Visual (patch payload shape, schematic):

```text
patch = {
  transactions_id,
  transactions_created_date,
  orders_status,
  orders_updated_at,
  ...
}
```

### Unjoined handling: from retry table to "recover on parent arrival"

In simple terms: retry tables feel safe but can become permanent backlog; the redesign trades retries for extra lookups later.

📄 From the source: Part 2 uses a Temporary Table plus TTL (default **2 years**). Part 3 discards unjoined records and relies on later parent arrivals to pull current child state via lookup, eliminating the temp store.

```mermaid
flowchart LR
  E["Child event"] --> J{"Parent exists in lookup store?"}
  J -- "no" --> D["Part 2: write to temp + retry\nPart 3: discard now"]
  J -- "yes" --> U["Join and upsert"]
  P["Later parent event"] --> L["Lookup child state"] --> U
```

### Broadcast cache: skipping redundant events

In simple terms: if processing a parent already joined the latest child record, later processing that child event often does nothing.

📄 From the source: Cache stores `updated_at` + SHA-256 of complete record keyed by (entity, pk), broadcast to executors. They filtered **up to 70%** of secondary updates in most cases.

Table (recreated from text):

| Key | Value |
|---|---|
| (refunds, r3) | (updated_at=10:03, sha256=...) |

### Delta tuning: Z-order, low shuffle merge, and file size

In simple terms: merge cost is about files touched and shuffle volume, so you cluster data and avoid shuffling unmodified rows.

📄 From the source: Z-order by `(primary_key, merchant_id)`. Run it once every **6 batches** for partitions modified in last **15 days**. Parallelize by partition ranges to reduce time by **75%**. Low shuffle merge avoids shuffling unmodified records. File size is a tradeoff; they use optimizeWrite.

Table (recreated from Part 3 tuning discussion):

| Knob | Value / choice (from source) | What it optimizes | Tradeoff |
|---|---|---|---|
| Z-order keys | `(primary_key, merchant_id)` | fewer files touched via better clustering | expensive shuffle + rewrite |
| Z-order cadence | every 6 batches, last 15 days partitions | limits work to recent hot partitions | may lag clustering for colder partitions |
| Parallel Z-order | partition-range parallelism | shorter Z-order wall time (75% faster) | more concurrent resources |
| Low shuffle merge | enabled | avoids shuffling unmodified rows | can create small files; modified rows still shuffle |
| File sizing | optimizeWrite + max file size 134217728 | controls tiny files vs rewrite amplification | needs tuning per workload |

Small-number intuition (💭 hypothetical): rewriting 20 files of 128 MiB each is ~2.5 GiB of IO per batch, even if only a few rows changed. Reducing files touched is the main win.

### Same-level parallelism and monitoring

In simple terms: parallelize independent sibling nodes, and watch lag/latency so you can keep "near real-time" honest.

📄 From the source: Same-level nodes run in parallel once parent metadata exists. Monitoring uses Prometheus client → VM agent → VictoriaMetrics → Grafana, tracking lag, lookup latency, batch time, Delta write latency, partitions touched, filtered counts, and pipeline status.

```mermaid
flowchart LR
  JOB["Spark job"] -->|"metrics push"| AG["VM agent"] --> VM["VictoriaMetrics"] --> G["Grafana"]
```

## 6. Scaling & performance math

📄 From the source: **3–6 million events per 10 minutes**.

Events/sec:
\[
3{,}000{,}000/600 \approx 5{,}000\;\text{events/s},\quad 6{,}000{,}000/600 \approx 10{,}000\;\text{events/s}
\]

💭 Assumption / hypothetical: If the batch interval is 60 seconds, a batch holds 300k–600k events. Without dedupe and caching, you can easily do duplicate lookups and duplicate merges for the same logical state.

📄 From the source: Broadcast cache filtered **up to 70%** of secondary updates, directly reducing expensive downstream work.

🧠 Engineering knowledge: On a lakehouse sink, the real bottleneck is often merge rewrite amplification (files touched) plus shuffle. That is why Z-order, low shuffle merge, and careful file sizing matter.

At 10× scale (🧠): you need stricter partition strategy, more staging lanes for fanout updates, and protection against lookup-store tail latency. At 100×, you likely need narrower or decomposed facts and clearer "must be real-time" field contracts.

## 7. Design decisions & alternatives

📄 From the source: Delta was chosen for upserts, scalable cost-efficient storage, Spark compatibility, ACID semantics, pruning, and Trino query.

Comparison (aligned to options discussed/mentioned in the series):

| Choice | When it fits | Main tradeoff |
|---|---|---|
| Delta on S3 | TB-scale mutable facts with SQL scans + Spark | Copy-on-write merges require tuning |
| Pinot (supported sink) | Low-latency OLAP serving | Dedicated cluster + different ingestion constraints |
| Plain Parquet | Append-only analytics | Hard to do correct late updates |
| RDBMS / NoSQL | Smaller datasets or point-access patterns | Poor economics for wide scan-heavy facts |

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Growing lag | Lag dashboards/alerts | Facts stale | Scale job, optimize merges | Alert on batch runtime > interval |
| Lookup store slowdown | lookup p95/p99 | Lag grows | Backoff/retry, isolate hot keys | Index tuning, caching, hot-key mitigation |
| Delta write conflicts | Merge failures | Batch retries | Serialize by partition range | Avoid parallel writes to same files |
| Fanout update bomb | Spike in partitions touched | Pipeline stalls | Stage and merge off-peak | Detect high-cardinality patterns |
| Tiny-file churn | Rising file count | Merge/query slow | Optimize/compact | OptimizeWrite tuning, compaction strategy |
| Schema mismatch | Job errors | Outage/corruption risk | Rollback migration | Schema governance, staged changes |

## 9. Critical evaluation

📄 From the source: The design targets the real difficulty (secondary updates + object-store merges) and invests in practical optimizations (skip redundant events, cluster data, tune merge) plus monitoring.

🧠 Engineering knowledge (risks): cache correctness depends on canonical hashing and timestamp semantics; TiDB becomes a critical dependency; schema evolution still forces expensive backfills; multi-merge-per-batch remains a cost driver.

## 10. Interview angle (Staff / Principal)

How to present it:
- Problem: mutable, correct, near-real-time denormalized facts at TB scale.
- Core insight: secondary updates require root key + partition recovery before merge.
- Mechanics: config → graph, per-node dedupe, primary forward vs secondary backward, Delta merge.
- Optimizations: cache, clustering, low-shuffle, parallelism, monitoring.

Follow-up questions (with answers):

**Q1: Why does secondary flow need back-traversal?**
<details><summary>Answer</summary>
📄 From the source: sink is partitioned by primary table columns (e.g., created_date), so you must fetch partition values from root before merging.
</details>

**Q2: Why dedupe latest-per-id before joining?**
<details><summary>Answer</summary>
📄 From the source: they repartition by PK and keep latest record per id.

🧠 Engineering knowledge: it reduces duplicate lookups and prevents redundant merges for the same entity within one batch.
</details>

**Q3: What does broadcast cache optimize?**
<details><summary>Answer</summary>
📄 From the source: it filtered up to 70% of secondary updates by skipping child events already covered by parent processing.
</details>

**Q4: Why does Z-order help merge performance?**
<details><summary>Answer</summary>
📄 From the source: clustering by (pk, merchant_id) improves skipping, reducing data read during merge.

🧠 Engineering knowledge: fewer candidate files match update keys, so fewer files are rewritten.
</details>

**Q5: Why is TTL for unjoined retries difficult?**
<details><summary>Answer</summary>
📄 From the source: default TTL was 2 years for many entities, so records accumulated and were reprocessed too long.
</details>

Common mistakes:
- treating streaming as only primary ingestion and ignoring secondary propagation
- assuming upserts on object storage are cheap
- shipping without lag/latency monitoring and alert thresholds

## 11. Key insights & reusable patterns

- Treat denormalization as a dependency-graph problem with two traversal directions.
- Dedupe early, skip redundant work, and minimize files touched in lakehouse merges.
- Avoid unbounded retry queues for out-of-order joins; prefer designs that recover on later parent arrivals.

## 12. Common misconceptions

- "Consuming CDC from all tables makes the fact correct automatically." → You still need root-key recovery and merge pruning.
- "Delta merge is like UPDATE." → It is file rewrite orchestration; layout dominates.
- "TTL retry tables are always fine." → TTL selection is fundamentally hard when joins can be delayed by months/years.

## 13. Revision cheat sheet

- Inputs: CDC → Kafka.
- Plan: Fact Config → dependency graph.
- Batch loop: filter per node → repartition/dedupe latest-per-id → primary forward vs secondary backward → Delta merge.
- Optimize: broadcast cache (70% skip), Z-order (pk, merchant_id), low shuffle merge, optimizeWrite, same-level parallelism.
- Operate: monitor lag, lookup latency, merge latency, partitions touched, filtered counts.

## 14. Self-test questions

1) Why are secondary updates expensive on S3-backed facts?
<details><summary>Answer</summary>
Because you must discover root keys and partition values before you can prune merges; otherwise updates become broad scans and many file rewrites.
</details>

2) What does repartition-by-PK buy you?
<details><summary>Answer</summary>
It co-locates events for the same entity id so you can dedupe and join once per id per batch.
</details>

3) Why does copy-on-write dominate merge cost?
<details><summary>Answer</summary>
A merge rewrites whole files containing matching rows, so cost scales with files touched, not just rows changed.
</details>

4) Why does broadcast caching reduce merges?
<details><summary>Answer</summary>
If parent processing already incorporated the latest child state via lookup, later processing the child event often produces no change and can be skipped.
</details>

5) Why did the retry table approach degrade over time?
<details><summary>Answer</summary>
Because TTL selection was hard; with default 2-year TTL, unjoined records accumulated and were reprocessed for too long.
</details>

6) What should you alert on first in production?
<details><summary>Answer</summary>
Lag (freshness), batch runtime vs interval, lookup latency tails, Delta merge latency, and partitions touched.
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| **Part 1: Facts + freshness** | Facts refreshed daily, up to 24h stale; lambda merge for real-time. | 📰 Part 1; §2 |
| **Part 1: Full refresh** | Spark scans since inception; joins all tables; writes Delta to S3. | 📰 Part 1 |
| **Part 1: Runtime** | ~7–8h on ~15+ EC2. | 📰 Part 1; TL;DR |
| **Part 1: Goals** | <1h freshness, incremental refresh. | 📰 Part 1 |
| **Part 1: Volume** | 3–6M events/10 minutes. | 📰 Part 1; §6 |
| **Part 1: Mutability** | Frequent updates; refunds can update after 2 years. | 📰 Part 1 |
| **Part 1: Correctness** | "100% correct" requirement. | 📰 Part 1; §2 |
| **Part 1: Schema evolution** | 30+ schema change requests per quarter. | 📰 Part 1 |
| **Part 1: Storage constraints** | 300–400 columns, TB facts, 100s TB total; no ideal store. | 📰 Part 1 |
| **Part 1: Secondary update issue** | Secondary updates must propagate; S3 sink makes it hard. | 📰 Part 1; §1 |
| **Part 1: Dependency graph** | N-ary tree; leaf updates require walking to root to find impacted primaries. | 📰 Part 1 |
| **Part 1: Special cases** | High cardinality, missing deps, composite keys, redundant events. | 📰 Part 1 |
| **Part 1: Initial solution** | Spark streaming + TiDB lookups + Delta merge; temp store for unjoined. | 📰 Part 1 |
| **Part 2: Fact Config** | Config sections: source, primary, join tables, lookup, sink (Pinot/Delta, PK, partition key). | 📰 Part 2; §5 |
| **Part 2: Pre-processing** | Build in-memory dependency graph reused per batch. | 📰 Part 2 |
| **Part 2: Micro-batch RDD** | Read Kafka as RDD; process nodes level-order. | 📰 Part 2; §4 |
| **Part 2: Node steps** | Filter, repartition by PK, dedupe latest, join, upsert DF to Delta. | 📰 Part 2; §5 |
| **Part 2: Primary flow** | Level-parallel batched lookups with `WHERE IN`, hashmap results. | 📰 Part 2; §5 |
| **Part 2: Secondary flow** | Back-traverse to root for PK/partition key; partial denormalized updates. | 📰 Part 2; §5 |
| **Part 2: Unjoined scenarios** | Out-of-order/missing join keys; dependent row never arrives. | 📰 Part 2 |
| **Part 2: TTL** | Default TTL 2 years; accumulation increases batch time. | 📰 Part 2; §5 |
| **Part 3: Delta criteria** | Why Delta: upserts, storage, Spark, ACID, pruning, Trino, compression, OSS. | 📰 Part 3 |
| **Part 3: Delta downsides** | No concurrent writes to same file; copy-on-write; need partition keys for pruning. | 📰 Part 3 |
| **Part 3: Broadcast cache** | updated_at + SHA-256 cache; up to 70% secondary filtered. | 📰 Part 3; §5 |
| **Part 3: Z-order schedule** | Z-order pk+merchant_id; every 6 batches; last 15 days; 75% faster via parallel. | 📰 Part 3; §5 |
| **Part 3: Low shuffle merge** | Avoid shuffling unmodified records; file size tradeoffs; optimizeWrite. | 📰 Part 3; §5 |
| **Part 3: Remove temp store** | Discard unjoined; recover on parent arrival; back then forward traversal. | 📰 Part 3; §5 |
| **Part 3: Same-level parallelism** | Parallelize sibling nodes when cache permits. | 📰 Part 3 |
| **Part 3: Tuning params** | Five Spark/Delta configs with values. | 📰 Part 3 |
| **Part 3: Monitoring stack** | Prometheus client → VM agent → VictoriaMetrics → Grafana; metrics categories. | 📰 Part 3; §5; §8 |
| **Part 3: Pain points** | Fanout staging, multi-Delta writes, pruning uncertainty, schema/backfills, alias handling. | 📰 Part 3 |

## References

- [Real-Time Denormalized Data Streaming Platform (Part 1)](https://engineering.razorpay.com/real-time-denormalized-data-streaming-platform-part-1-9f3c730dd9c6)
- [Real-Time Denormalized Data Streaming Platform (Part 2)](https://engineering.razorpay.com/real-time-denormalized-data-streaming-platform-part-2-97dfff40fd8d)
- [Real-Time Denormalized Data Streaming Platform (Part 3)](https://engineering.razorpay.com/real-time-denormalized-data-streaming-platform-part-3-optimisations-and-monitoring-5f7a58d9d97)
- Spark RDD reference (linked by the source): https://intellipaat.com/blog/tutorial/spark-tutorial/programming-with-rdds/
- Delta Table docs (linked by the source): https://docs.delta.io/latest/delta-intro.html
