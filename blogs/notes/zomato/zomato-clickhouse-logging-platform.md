# Zomato: A Petabyte-Scale Logging Platform on ClickHouse — Explained

> **Source:** [Building a cost-effective logging platform using Clickhouse for petabyte scale](https://www.zomato.com/blog/building-a-cost-effective-logging-platform-using-clickhouse-for-petabyte-scale/) · Zomato · (date on page: 2023)  
> **Related sources used:** [ClickHouse MergeTree engine](https://clickhouse.com/docs/reference/engines/table-engines/mergetree-family/mergetree) · [Table parts](https://clickhouse.com/docs/concepts/core-concepts/parts) · [Part merges](https://clickhouse.com/docs/concepts/core-concepts/merges) · [Sparse primary indexes](https://clickhouse.com/docs/guides/clickhouse/data-modelling/sparse-primary-indexes) · [Data skipping indexes](https://clickhouse.com/docs/concepts/features/performance/skip-indexes/skipping-indexes) · [LowCardinality(T)](https://clickhouse.com/docs/reference/data-types/lowcardinality) · [Map(K,V)](https://clickhouse.com/docs/reference/data-types/map) · [Native protocol](https://clickhouse.com/docs/resources/develop-contribute/native-protocol/protocol) · [Selecting an insert strategy](https://clickhouse.com/docs/concepts/best-practices/selecting-an-insert-strategy) · [TTL (move/delete)](https://clickhouse.com/docs/concepts/features/operations/delete/ttl)
> **Access notes:** Zomato post was fully accessible via WebFetch.  
> **Reading time:** ~40–55 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: Zomato’s internal services produce enormous log volume. At peak they generate **150 million logs per minute**, which adds up to **50+ TB/day of uncompressed logs**. They needed engineers to be able to query recent and historical logs quickly (including during incidents when query volume spikes), but their existing log stack had become expensive and operationally hard to manage.

### What they had before (and why it hurt)

📄 From the source: They previously stored logs in **self-hosted Elasticsearch**. As Zomato traffic grew, log volume grew “exponentially,” and the Elasticsearch clusters became difficult to operate. They also had to **over-provision** for variable traffic patterns, driving cost up while still not delivering the experience they wanted.

📄 From the source: They experimented with a cheaper architecture: store logs in **S3** as **ORC** files written by **Apache Spark**, queryable through **Trino**. It reduced cost, but it failed on latency goals:

- Queries over huge log datasets could not reliably stay under **~10 seconds**.
- Ingestion lag was **~5–10 minutes** because they wrote large files to improve query performance.

📄 From the source: Their target was much tighter: **end-to-end query latency under 1 second** and **ingestion lag under 1 minute**.

### Why ClickHouse (and what they built)

📄 From the source: They chose **ClickHouse** as the main storage/query engine because it can ingest and query large volumes with low latency and scales horizontally with a shared-nothing design. They built an internal platform called **LogStore** on top of ClickHouse.

📄 From the source: The scale they designed for and operated at:

- Up to **50+ TB/day** of uncompressed logs
- Peaks of **150M logs/min**
- About **12,000 queries/day**
- Typical query time ranges: **15 minutes → 7 days**
- ClickHouse cluster: **10 AWS EC2 nodes (M6g.16xlarge)**, scaled up to handle “burst queries” during incidents

### The design decisions that made it fast *and* cheap

📄 From the source: They highlight several concrete decisions across ingestion, schema, query speedups, storage lifecycle, frontend UX, reliability, monitoring, and security.

1) **Ingestion: custom Go workers, big batches, native protocol**

📄 From the source: Instead of using ClickHouse’s Kafka engine/plugins, they built **custom Golang workers** that:

- batch requests to reduce ClickHouse overhead,
- run on **spot instances** to save cost.

📄 From the source: They batch up to **20,000 messages per table** with a maximum lag of **~5 seconds**, reducing the number of inserts and the CPU/I/O overhead on ClickHouse.

📄 From the source: They insert using ClickHouse’s **native format/protocol**, reporting it is **~1.8× faster** than inserting over HTTP and is less I/O intensive.

📄 From the source: Workers insert in **round-robin** across ClickHouse nodes. If a node is unavailable or overloaded, the worker redirects the batch to another node, improving ingestion robustness.

2) **Schema design: “stable columns + Map for the rest”**

📄 From the source: Logs are semi-structured, so schemas can explode if every key becomes its own column. Their solution is a semi-structured table design:

- keep common/stable fields as typed top-level columns,
- dump unpredictable fields into a `_others` **`Map<String, String>`** (in the blog they show `Map<LowCardinality(String), String>`).

📄 From the source: They “explode” that map at the API layer so clients can still access fields easily. They also use per-column codecs and **LowCardinality(String)** to improve compression.

3) **Developer behavior: a structured logging SDK**

📄 From the source: They built an SDK to push teams toward **structured logging** (fields like `user_id`, `url`, `err`) instead of stuffing everything into an unstructured `message` string. This enables filters like `user_id.equals(1)` rather than expensive `message LIKE '%...'`.

4) **Frontend: fast log exploration UI**

📄 From the source: They built a custom dashboard for filtering and viewing logs and report strong web performance:

- **FCP ~0.95 seconds**
- **LCP ~1.90 seconds**

📄 From the source: Because logs are huge (they cite roughly **~3K records per 1 MB**), they use **DOM virtualization** so the UI renders only what is visible. They also use lazy loading to defer non-critical resources.

5) **Replication choice: opt out to simplify**

📄 From the source: They opted out of ClickHouse replication (and therefore ZooKeeper) to simplify operations because data is persisted on **S3** and the attached **EBS** volumes are backed up. In disaster scenarios, they can attach the EBS to a new node and bring it up quickly.

6) **Data lifecycle: hot/cold tiering + retention via TTL**

📄 From the source: They manage lifecycle using ClickHouse **TTL** rules:

- move data from hot to cold tier after **24 hours**
- delete data after **3 months**

📄 From the source: They use **AWS Graviton C6g** instances for CPU/I/O-bound workloads and attach multiple **gp3** disks per node, configured at **4000 IOPS** and **1000 MB/s**.

7) **Secondary indexes: token Bloom filters, not inverted indexes (yet)**

📄 From the source: They use ClickHouse’s `tokenbf_v1` index to speed up `LIKE`-style queries by skipping parts/granules that don’t match tokens. They tried ClickHouse’s experimental inverted index but saw frequent memory issues and performance degradation in their POC, so they deferred switching until it matures.

📄 From the source: They even show how they sized Bloom filters. For each block of **8000 records**, with an average of **50 words/record**, they estimate \(n \approx 400K\) elements, use **false positive probability \(p=0.1\)** and **\(k=3\)** hash functions, and compute a Bloom filter size of about **235 KiB per block**.

8) **Resiliency: query throttling and killing bad queries**

📄 From the source: To keep the system available under incident-driven “query storms” and unoptimized queries, they implemented query throttling at user/system levels and selectively terminate resource-hogging queries. They also adjust read “niceness” to prioritize writes when needed.

9) **Monitoring and security**

📄 From the source: They scrape ClickHouse metrics with **Prometheus** and visualize/alert with **Grafana**. They monitor CPU/memory/network plus ClickHouse-specific metrics (delayed/rejected inserts, insert time, query time) and track **95th percentile query runtime** per table to guide improvements.

📄 From the source: Security controls include **Google authentication**, **table-level access control**, and **query auditing**.

### Impact (the results they claim)

📄 From the source: After migrating to ClickHouse/LogStore, they report:

- **Ingestion lag < 5 seconds** (“real-time data ingestion”).
- **P99 query time ~10 seconds**.
- With the right filters, **7-day queries over the largest index take < 20 seconds**.
- Cost savings: potential to save **more than $1M/year** compared to the previous setup (they mark this with an asterisk).

### What they want to do next

📄 From the source: Their roadmap includes better full-text search via inverted indexes, **LogQL** support, “similar logs/patterns” features, automated index tuning based on query patterns, and migrating toward **OpenTelemetry** logging standards.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Zomato | The company describing their internal petabyte-scale logging platform redesign. |
| Logging platform | The end-to-end system for ingesting, storing, querying, and visualizing application logs for engineers. |
| LogStore | Zomato’s internal ClickHouse-backed logging product/platform name. |
| Log | A record emitted by an application about an event, error, or debug info; often semi-structured JSON. |
| Microservice | A small independently deployable service; Zomato has many producing logs. |
| Monolith | A larger, single-deploy application; also produces logs at scale. |
| Elasticsearch (ES) | The prior storage/query system for logs; became expensive and hard to operate at Zomato scale. |
| ELK stack | Elasticsearch + Logstash + Kibana; shorthand for a common log stack they wanted to replace. |
| Over-provisioning | Buying extra capacity to survive peaks (incidents/traffic spikes), which drives cost. |
| Amazon S3 | Object storage used in an alternative architecture and also referenced as durable persistence for backups. |
| ORC | Columnar file format they tried storing on S3 for cheaper log storage. |
| Apache Spark | Batch/stream compute used to write ORC files in the alternative architecture. |
| Trino | SQL query engine used to query ORC data on S3; couldn’t meet latency goals here. |
| Ingestion lag | Time between a log being produced and becoming queryable. |
| End-to-end query latency | Time from a user issuing a query to seeing results; target was <1s in their design goals. |
| ClickHouse | Columnar OLAP database chosen for high ingestion throughput and low-latency queries. |
| Shared-nothing | Architecture where each node owns its data/compute with minimal shared coordination, enabling horizontal scale. |
| AWS EC2 | The compute service used for ClickHouse nodes and worker fleets. |
| M6g.16xlarge | The instance type Zomato used for their 10-node ClickHouse cluster (Arm/Graviton-based). |
| AWS Graviton | Arm-based CPU platform used for cost/performance benefits in their workload. |
| C6g instance | A Graviton instance family they mention using for CPU/I/O bound workloads. |
| Spot instances | Discounted but interruptible VMs; used for ingestion workers to cut cost. |
| Golang (Go) workers | Custom ingestion services that batch logs and insert them into ClickHouse. |
| Batch (≤20,000 messages/table) | Their ingestion batching strategy to reduce insert overhead while keeping lag ≤5s. |
| Native protocol / native format | ClickHouse’s optimized binary protocol; they report ~1.8× faster than HTTP inserts. |
| HTTP inserts | The simpler insert path; slower and more I/O intensive than native protocol in their measurements. |
| Round-robin | Load distribution strategy where workers cycle through nodes to spread inserts evenly. |
| Redirect on overload | Worker behavior of sending inserts to another node if a node is down or overloaded. |
| Semi-structured logs | Logs that share some common fields but can contain many optional keys across services/events. |
| Schema explosion | When too many distinct keys become distinct columns/mappings, increasing complexity and cost. |
| `_others` map column | A ClickHouse `Map` column used to store unpredictable key/value pairs from logs. |
| `Map(K,V)` | ClickHouse data type for key/value maps; used to store extra log attributes. |
| LowCardinality(String) | ClickHouse type that dictionary-encodes strings to save space and speed common filters. |
| Codec | Compression/encoding per column (e.g., DoubleDelta + ZSTD) to reduce size and I/O. |
| MergeTree | ClickHouse storage engine family used for fast ingestion + background merges + sorted parts. |
| Partition | How ClickHouse splits data into partition directories (e.g., by day) to manage lifecycle efficiently. |
| `ORDER BY` | ClickHouse’s sorting key inside parts; functions as a “primary key” for sparse indexing. |
| TTL (move/delete) | ClickHouse feature to move data between tiers and delete it after retention windows. |
| Hot tier / cold tier | Storing recent data on faster storage and older data on cheaper storage, managed by TTL. |
| EBS | AWS block storage attached to nodes; they rely on backups and reattachment for recovery. |
| gp3 disk | EBS volume type; they mention using gp3 at 4000 IOPS and 1000 MB/s. |
| IOPS | Input/output operations per second; used to characterize storage performance. |
| Token Bloom filter (`tokenbf_v1`) | A ClickHouse data-skipping index that tests token membership to skip blocks for `LIKE`-style searches. |
| Secondary index (ClickHouse) | A data-skipping structure (not a B-tree) that helps avoid reading irrelevant blocks. |
| Inverted index | Full-text search index mapping tokens → postings; ClickHouse’s feature was experimental and unstable in their POC. |
| Bloom filter | Probabilistic set-membership structure (no false negatives, possible false positives); used for token filtering. |
| False positive | Bloom filter says “maybe present” when it’s not, causing extra reads but not wrong results. |
| False negative | Bloom filter incorrectly says “definitely not present”; standard Bloom filters do not allow this. |
| Granule / block | The chunk of rows ClickHouse processes/skips together; they size Bloom filters per block (8000 rows in the blog’s example). |
| Query throttling | Limiting query concurrency/rate to protect the cluster under heavy load. |
| Killing queries | Terminating expensive or runaway queries to preserve availability. |
| Query niceness | Lowering read priority so writes can proceed when the system is stressed (as described in the post). |
| Prometheus | Metrics scraping/collection system used to gather ClickHouse server metrics. |
| Grafana | Dashboard/alerting visualization used to monitor ClickHouse and platform health. |
| FCP / LCP | Web Vitals metrics (First Contentful Paint / Largest Contentful Paint) reported for their frontend. |
| Lazy loading | Frontend technique to delay non-critical resource loading to improve initial load performance. |
| DOM virtualization | Rendering only visible rows/items in the UI to handle huge log result sets efficiently. |
| Google authentication | Login/SSO mechanism used to restrict access to log querying. |
| Table-level access control | Restricting which users can read which log tables, improving security. |
| Query auditing | Recording who queried what, for governance and security investigations. |
| LogQL | A log query language (Grafana Loki-style) they want to support in the future. |
| OpenTelemetry | A standard for telemetry (logs/metrics/traces) they plan to migrate toward. |

## TL;DR (5 bullets max)

- **📄 From the source:** Zomato replaced an Elasticsearch-based log system with a ClickHouse-based “LogStore” to handle **up to 150M logs/min** and **50TB/day uncompressed** while keeping queries fast (typical time ranges 15 min → 7 days).
- **📄 From the source:** They use **custom Go ingestion workers** that batch up to **20,000 messages/table** with **≤5s lag**, and insert using the **Native format**, reporting **~1.8× faster** ingestion vs HTTP.
- **📄 From the source:** Schema strategy: keep “stable” fields as typed columns and put unpredictable fields into a **Map(LowCardinality(String), String)** (named `_others`) so they avoid a schema explosion while still exposing fields in the API.
- **🧠 Engineering knowledge:** ClickHouse performance here comes from MergeTree internals: **immutable sorted parts**, a **sparse primary index** over **granules** (default ~8192 rows), column-wise compression, and background **merges** (LSM-tree-like).
- **🧠 Engineering knowledge:** Their `tokenbf_v1` secondary index is a **data-skipping Bloom filter**: it can **skip granules/blocks** that definitely don’t contain a token, but it can have **false positives** (extra reads, not wrong results).

## 1. Prerequisites — concepts you need first

- **Columnar storage**: Values of the same column are stored together, which compresses well and allows reading only the columns used by a query.
- **Immutable “parts” (LSM-like)**: Instead of rewriting large files for every insert, the engine writes new immutable chunks and merges them later in the background.
- **Primary key in ClickHouse (ORDER BY)**: Defines on-disk sort order inside each part; enables a **sparse** index (not row-level like B-trees).
- **Granule / mark**: ClickHouse reads data in chunks (“granules”); the primary index stores one “mark” per granule.
- **Data skipping index**: Per-block metadata that lets ClickHouse skip blocks that can’t match a filter (e.g., min/max, set membership, Bloom filter).
- **Dictionary encoding (LowCardinality)**: Stores unique strings once + per-row integer IDs; compresses and speeds up group/filter on repeated strings.

## 2. The problem

### Context and requirements (functional + non-functional)

- **📄 From the source:** Zomato produces huge log volume from microservices + monoliths, with a **maximum production rate of 150M logs/min** and **>50TB/day uncompressed**.
- **📄 From the source:** Requirements included **querying within seconds of log production**, supporting incident-driven bursts, and handling around **12,000 queries/day** with time ranges from **15 minutes to 7 days**.
- **📄 From the source:** Cost mattered; they wanted a “cost-effective” platform at very large scale.

### Previous architecture and why it broke

- **📄 From the source:** They previously used Elasticsearch (ES), but moved away due to scaling/cost/operational concerns (the blog positions ClickHouse as the better fit for their workload).
- **🧠 Engineering knowledge:** Log workloads are brutal for ES when you have:
  - Very high ingest rates
  - High-cardinality fields and mapping growth
  - Large retention windows
  - “Scan-like” queries (grep-ish `LIKE '%...'`) across huge datasets
  - JVM heap pressure from segment merges, field data, and query caches

### Why the new solution is necessary

- **🧠 Engineering knowledge:** At this scale, you must:
  - Make writes cheap (append-ish, minimal coordination)
  - Make storage very compact (compression + right data types)
  - Allow big scans efficiently (columnar + skipping)
  - Protect the cluster from query bursts (throttling, limits, isolation)

## 3. The solution at a glance

```mermaid
flowchart LR
  S["Services (microservices/monoliths)"] --> C["Log collector/agent"]
  C --> Q["Queue / buffer (optional)"]
  Q --> W["Go ingestion workers (spot)"]
  W -->|batch ≤ 20k msgs/table| CH["ClickHouse cluster (10 nodes)"]
  UI["Log UI / API"] --> CH
  CH --> M["Prometheus + Grafana"]
```

- **📄 From the source:** ClickHouse cluster: **10 AWS EC2 nodes (M6g.16xlarge)**, scaled for burst queries during incidents.
- **📄 From the source:** Ingestion: custom **Golang workers** on spot; **round-robin** inserts across nodes; redirect on overload.
- **📄 From the source:** Storage: **hot/cold tiering** via **TTL** (move after 24h, delete after 3 months); multiple disks per node.
- **📄 From the source:** Query performance: `tokenbf_v1` helps `LIKE`-style queries by bypassing many parts/blocks.

## 4. How it works — step by step

### Running example (we’ll trace this end-to-end)

One application log line (simplified):

```json
{
  "ts": "2026-11-29T10:00:01.123Z",
  "service": "orders",
  "env": "prod",
  "level": "ERROR",
  "trace_id": "4f2b...9aa",
  "msg": "Payment failed for order=O1234 user=U99 reason=INSUFFICIENT_FUNDS",
  "http": {"path": "/checkout", "status": 500},
  "k8s": {"pod": "orders-7d9c4", "node": "ip-10-0-1-23"},
  "extra": {"cart_value": 799, "partner": "bankA"}
}
```

We want:

- “Show me errors from `orders` in the last 15 minutes”
- “Search by token `INSUFFICIENT_FUNDS` in `msg` (a grep-like query)”
- “Filter by a key that isn’t always present (e.g., `extra.partner`)”

### 4.1 Ingestion flow (from source)

1. **📄 From the source:** Logs arrive at “LogStore” ingestion.
2. **📄 From the source:** Go workers **batch up to 20,000 messages per table**, enforcing **≤5 seconds lag**.
3. **📄 From the source:** Workers insert using **Native format**; they report **~1.8× speedup** vs HTTP.
4. **📄 From the source:** Workers insert in **round-robin** across ClickHouse nodes; if a node is unavailable/heavily loaded, requests are redirected.

### 4.2 Storage layout (MergeTree) — what ClickHouse actually writes

This is where the “why ClickHouse works for logs” really lives.

- **🧠 (ClickHouse docs)** Each INSERT into a MergeTree-family table creates a new immutable **data part**:
  1. Sort rows by the table’s `ORDER BY` key.
  2. Split into columns.
  3. Compress each column.
  4. Write column files + indexes into a new part directory.  
  Source: ClickHouse “Table parts”.

- **🧠 (ClickHouse docs)** Background **merges** continuously combine smaller parts into larger parts within the same partition (LSM-tree-like), rebuilding indexes and rewriting compressed columns.  
  Source: ClickHouse “Part merges”.

### 4.3 Query flow (typical log search)

1. API/UI issues a query like:
   - `WHERE ts >= now()-15m AND service='orders' AND level='ERROR'`
   - optionally: `AND hasToken(lower(msg), 'insufficient_funds')` or `msg ILIKE '%insufficient_funds%'`
2. ClickHouse prunes:
   - **Partitions/parts** (via partition key + min/max metadata)
   - **Granules** (via sparse primary index + skip indexes)
3. ClickHouse reads only needed columns (e.g., `ts, service, level, msg, trace_id`), decompresses, evaluates filters, returns results.

### Sequence diagram (ingest + query)

```mermaid
sequenceDiagram
  participant App as Service
  participant W as Go worker
  participant CH as ClickHouse node
  participant API as Log API/UI

  App->>W: emit log events
  W->>W: batch (≤20k msgs/table, ≤5s lag)
  W->>CH: INSERT ... (Native format)
  CH-->>W: OK / retryable error

  API->>CH: SELECT ... WHERE ts>=... AND service=...
  CH-->>API: rows (fast scan + skipping)
```

## 5. Deep dive — internals

### 5.1 MergeTree internals: parts, partitions, granules, marks (the core)

**Parts**

- **🧠 (ClickHouse docs)** A table is a set of immutable **parts** on disk. Each insert creates a new part.
- Parts are “self-contained”: they carry column data files and metadata (checksums, min/max, skip indexes, etc.).

**Partitioning**

- **🧠** Partitioning is a *data organization* feature: parts belong to partitions (e.g., by day). Merges happen **within** a partition (parts in different partitions aren’t merged).
- **📄 From the source:** Zomato uses TTL moves after 24h and deletion after 3 months; for TTL efficiency, partitioning aligned to time is typically important (the blog doesn’t spell out their exact partition key).

**ORDER BY and the sparse primary index**

- **🧠 (ClickHouse docs)** ClickHouse’s “primary key” is the `ORDER BY` sort key. Data inside each part is sorted by that key.
- **🧠 (ClickHouse docs)** The primary index is **sparse**: it stores one entry (“mark”) per **granule** (default around 8192 rows, adaptive by row size).

**Granules and marks (small worked example)**

- **🧠 (ClickHouse docs)** Think of a part as a sorted table, cut into granules:

```text
Part (sorted by ORDER BY (service, ts)):

Granule 0: rows 0..8191   service='orders', ts 10:00..10:02
Granule 1: rows 8192..16383 service='orders', ts 10:02..10:04
Granule 2: rows 16384..24575 service='payments', ts 10:00..10:03
...

Primary index stores (service, ts) from the first row of each granule:
  mark0 = ('orders', 10:00:00)
  mark1 = ('orders', 10:02:00)
  mark2 = ('payments', 10:00:00)
```

Now query: `WHERE service='orders' AND ts >= 10:01 AND ts < 10:03`.

- ClickHouse binary-searches marks to find candidate mark ranges.
- It will read at granule resolution (so it may read some extra rows around boundaries), but it avoids scanning unrelated granules (`payments`).

**Why this is good for logs**

- Logs are often queried by time range and a small set of dimensions (service/env/level). If you include those in `ORDER BY` appropriately, the sparse index prunes a lot.
- Even when you *must* scan, columnar layout means you scan fewer bytes because you read fewer columns.

### 5.2 Background merges: why batching matters

- **🧠 (ClickHouse docs)** Inserts create parts; too many tiny parts increase:
  - filesystem overhead
  - per-part metadata and query planning work
  - merge pressure (CPU/IO) as ClickHouse tries to compact them

- **📄 From the source:** Zomato batches inserts (up to 20k messages/table, ≤5s lag) explicitly “to minimize I/O and CPU cycles” and reduce insert overhead on ClickHouse.

**Rule of thumb**

- **🧠** High ingest systems typically want “fewer, larger inserts” to control part counts, but not so large that you increase end-to-end lag or blow worker memory.

### 5.3 Compression & data types: why LowCardinality is huge for logs

- **📄 From the source:** They use `LowCardinality(String)` “wherever possible” to achieve “very high compression ratio” for columns.
- **🧠 (ClickHouse docs)** `LowCardinality(String)` dictionary-encodes strings:
  - Dictionary stores unique strings.
  - Rows store small integer IDs.
  - Filters and group-bys compare integers instead of strings.

**Where it helps in logs**

- `service`, `env`, `level`, `k8s.cluster`, `region`, `host` often have low-to-medium cardinality relative to rows.

**Where it might hurt**

- **🧠 (ClickHouse docs)** If distinct values get very large (e.g., >100k), LowCardinality can become slower; you should measure.

### 5.4 Handling unpredictable fields: Map + API “explode”

- **📄 From the source:** They store unknown fields in `_others Map<LowCardinality(String), String>` and “explode” it to top-level in the API so clients can access it easily.
- **🧠 (ClickHouse docs)** `Map(K,V)` is stored internally as an `Array(Tuple(K,V))` and `m[k]` is linear scan (so it’s not a free lunch).

**Implication**

- **🧠** For frequently queried keys, it’s usually better to promote them to dedicated typed columns (so they can be indexed/compressed efficiently). Map is best as a “catch-all” for sparse, rarely queried attributes.

### 5.5 `tokenbf_v1`: how it speeds up grep-like queries

- **📄 From the source:** `tokenbf_v1` improved `LIKE` queries because many parts were bypassed when the index didn’t match; their experimental “inverted index” POC caused memory issues.

**What `tokenbf_v1` really is**

- **🧠 (ClickHouse docs)** It’s a **data skipping index** that builds a Bloom filter over **tokens** extracted from a string expression, per indexed block.
  - Tokens split on non-alphanumeric characters.
  - Bloom filters can have false positives (extra reads), but should never skip true matches.
  - Index granularity controls how many primary-index granules are grouped into one indexed “block”.

**Worked example (why it can skip a lot)**

Assume:

- primary index granularity: 8192 rows/granule (default)
- skip index `GRANULARITY 1` (one Bloom filter per granule)

Granule 0 messages contain tokens: `{payment, failed, insufficient_funds}`
Granule 1 messages contain tokens: `{timeout, gateway, retry}`

Query: “find `insufficient_funds`”

- Bloom filter for granule 1 says “definitely not present” → ClickHouse skips reading that granule’s `msg` blocks entirely.
- Bloom filter for granule 0 says “might be present” → ClickHouse reads and confirms via full filter evaluation.

**Tradeoff**

- **🧠** Bloom filters can be large and expensive to build; you tune the bloom size and hashes (and the index granularity) based on workload.
- **📄 From the source:** Their `tokenbf_v1` definition uses parameters `(212062, 3, 0)` (from the blog’s snippet), indicating they tuned size/hashes for their data.

### 5.6 Hot/cold tiering and retention: TTL in ClickHouse

- **📄 From the source:** Move data from hot → cold after **24 hours** using TTL; delete after **3 months**.
- **🧠 (ClickHouse docs)** TTL actions (move/delete/recompress) are evaluated during **background merges**, not at insert time. You can `MATERIALIZE TTL` to force evaluation.
- **🧠** Hot/cold tiering requires storage policies (volumes/disks) configured at the server level; TTL can move **whole parts** to another disk/volume when the TTL condition holds for the part.

### 5.7 Native protocol vs HTTP: why Native is faster

- **📄 From the source:** Native-format insertion was **~1.8× faster** and “less I/O intensive” than HTTP.
- **🧠 (ClickHouse docs)** The native interface:
  - Transmits columnar **Native blocks** with minimal parsing overhead
  - Supports block-wise compression and lower per-row overhead
  - Avoids expensive server-side parsing like JSON

## 6. Scaling & performance math

### 6.1 Converting the source numbers

- **📄 From the source:** 150M logs/min peak.

\[
150{,}000{,}000 / 60 \approx 2{,}500{,}000\ \text{logs/sec}
\]

- **📄 From the source:** 50TB/day uncompressed.

Average uncompressed ingest bandwidth:

\[
50\ \text{TB/day} \approx \frac{50 \times 10^{12}\ \text{bytes}}{86{,}400\ \text{s}} \approx 579\ \text{MB/s}
\]

- **💭 Assumption / hypothetical:** If the 50TB/day coincides with sustained peak, the instantaneous bandwidth could be multiple GB/s before compression; in practice, diurnal spikes likely dominate.

### 6.2 Batching and part count

- **📄 From the source:** batch ≤20,000 messages/table, lag ≤5s.

- **🧠** If average log record is \(B\) bytes compressed, a batch is roughly \(20{,}000 \times B\) bytes. Larger batches mean fewer parts per time window, reducing merge overhead; too large increases ingestion memory and tail lag.

### 6.3 Bottlenecks to watch (and why)

- **CPU bound**: decompression + filter evaluation + JSON-ish parsing (if you used JSON formats).
- **IO bound**: scanning large columns, merge read/write amplification, disk throughput.
- **Merge backlog**: too many small parts → merges fall behind → queries touch too many parts → slower.
- **Network bound**: high-rate inserts + query bursts across nodes; replication (if enabled) adds more.

## 7. Design decisions & alternatives

### 7.1 Why ClickHouse over Elasticsearch for this workload

- **📄 From the source:** ClickHouse fit their needs for low latency over huge data and horizontal scaling with shared-nothing.
- **🧠** Typical tradeoffs:
  - ClickHouse excels at analytical scans and aggregations with strong compression.
  - ES excels at inverted-index full-text search and flexible per-document retrieval, but can become expensive for “store everything forever + scan/grep at scale”.

### 7.2 Custom workers vs ClickHouse Kafka engine

- **📄 From the source:** They avoided ClickHouse Kafka plugins and wrote custom workers to batch and reduce ClickHouse overhead.
- **🧠** This gives tighter control over:
  - batch sizing
  - retry/idempotency
  - backpressure
  - routing to nodes
  - cost (spot workers)

### 7.3 Schema: typed columns + `_others` Map vs fully schemaless JSON

- **📄 From the source:** Typed columns enable better codecs/compression; Map avoids schema explosion for long-tail fields.
- **🧠** Fully schemaless JSON tends to:
  - compress worse (unless you parse into columns)
  - query slower (parsing + extraction)
  - make indexing/skip indexes harder

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention / mitigation |
|---|---|---|---|---|
| **Insert node overload/unavailable** | Increased insert latency, “rejected inserts” metrics | Ingestion lag, potential data loss if buffers overflow | **📄** Worker reroutes to healthy nodes; retry | Backpressure, bounded queues, rate limits |
| **Too many parts / merge backlog** | `system.parts` count grows; merges lag; disk IO spikes | Queries slow (many parts), higher IO | Increase batch sizes, tune merge settings, add nodes/disks | Batch inserts; monitor merges; avoid tiny inserts |
| **Disk throughput saturation** | High disk util, slow queries/inserts | Elevated p95/p99 latency | Add disks / increase gp3 throughput, scale out | **📄** multiple disks, high IOPS/MB/s settings |
| **Runaway incident queries** | High concurrency, slow queries, queueing | Cluster brownout | **📄** query throttling user/system | Per-user quotas, query limits, workload isolation |
| **TTL not applying promptly** | Old data not moving/deleting | Disk fills | Trigger `MATERIALIZE TTL`, fix merges | Partition alignment; monitor TTL + disk usage |
| **Spot worker loss** | Worker heartbeats missing | Temporary ingestion reduction | Restart workers | Overprovision workers; use queues to absorb |

## 9. Critical evaluation

- **Strengths**
  - **📄** Clear focus on write amplification control (batching) and cost (spot workers).
  - **📄** Practical “schema discipline”: typed columns for hot fields; Map for the long tail.
  - **🧠** Using MergeTree’s strengths (compression + skipping + merges) is exactly right for log analytics.
- **Weaknesses / risks**
  - **🧠** Map lookups are linear in map size; heavy queries on `_others` can be expensive.
  - **🧠** `tokenbf_v1` is probabilistic and not a full text index; for real full-text needs, you may require ClickHouse `text` index (newer) or an external search system.
  - **🧠** Large merge backlogs can create cascading degradation; this must be monitored like a first-class SLO.
- **Possible improvements (general)**
  - **🧠** Separate “incident grep” workload from “dashboards/aggregations” via resource groups or separate clusters.
  - **🧠** Promote frequently queried `_others` keys into first-class typed columns based on observed query patterns (automatic schema evolution).

## 10. Interview angle (Staff / Principal)

### How to present this design in an interview

Frame it as building a log analytics platform under extreme write load:

- Requirements: ingest millions/sec, query within seconds, keep costs manageable, survive incident bursts.
- Key decisions:
  - ClickHouse MergeTree for compressed columnar storage with cheap inserts.
  - Custom batching workers to control part counts and reduce server overhead.
  - Schema discipline: typed columns + Map for long tail.
  - Data skipping for grep-like queries + throttling for reliability.
  - Tiering + retention via TTL.

### Follow-up questions (with model answers)

- **Q: What makes MergeTree good for high ingest?**  
  **A:** Inserts create immutable sorted parts (cheap), and expensive consolidation happens asynchronously via background merges (LSM-like).

- **Q: Why does too many small inserts hurt?**  
  **A:** Each insert creates a part. Too many parts increases metadata overhead, slows queries (more parts to scan), and creates merge backlog (IO amplification).

- **Q: Why is ClickHouse “primary key” different from OLTP DBs?**  
  **A:** It’s a sort key + sparse index per granule, not a row-level lookup structure; it helps range pruning and sequential reads, not point lookups.

- **Q: What does `tokenbf_v1` guarantee?**  
  **A:** It can say “definitely not present” (safe to skip) or “maybe present” (must read). False positives only add IO; they don’t change correctness.

## 11. Key insights & reusable patterns

- **Batching is a storage-engine feature.** Your ingest client determines part counts and merge pressure.
- **Schema discipline beats “schemaless” at scale.** Keep stable fields typed; isolate the long tail.
- **Pick an ORDER BY that matches your filters.** Time + service/env is common for logs.
- **Use probabilistic skipping for grep workloads.** Bloom-based skipping can turn “scan everything” into “scan the few blocks that might match”.
- **Always throttle queries.** Incident-driven traffic is your worst case.

## 12. Common misconceptions

- **“ClickHouse primary key is like a B-tree.”** It’s sparse and works at granule/block level.
- **“Bloom index makes grep free.”** It only helps when tokens are sparse per block and the index is tuned; otherwise you still scan.
- **“Map makes schema problems go away.”** It postpones them; hot keys should become typed columns for performance.

## 13. Revision cheat sheet

- **MergeTree parts**: each insert → immutable sorted part; background merges compact parts.  
- **Granule/mark**: smallest read unit; primary index has one entry per granule (~8192 rows).  
- **ORDER BY**: defines sort order within part; crucial for pruning.  
- **LowCardinality**: dictionary encoding for repeated strings → better compression + faster group/filter.  
- **`tokenbf_v1`**: skip index using token Bloom filters; false positives OK, false negatives not allowed.  
- **TTL**: move/delete evaluated during merges; enables hot/cold + retention.

## 14. Self-test questions

<details><summary>Answer</summary>

**1) Why do merges exist in MergeTree?**  
To keep inserts cheap (append new parts) while consolidating many small parts into fewer large ones asynchronously for better query performance.

**2) What does a sparse primary index mean in practice?**  
ClickHouse finds candidate *granules* (blocks) that might match, then scans within them; it doesn’t jump directly to a single row like a B-tree.

**3) What kind of workload is `tokenbf_v1` best for?**  
Word/token searches on large strings where most blocks don’t contain the token, so blocks can be skipped cheaply.

**4) Why does LowCardinality help?**  
Repeated strings become small integers; compression improves and comparisons/group-bys become cheaper.

</details>

## References

- Zomato Engineering — ClickHouse logging platform: `https://www.zomato.com/blog/building-a-cost-effective-logging-platform-using-clickhouse-for-petabyte-scale/`  
- ClickHouse docs — MergeTree engine: `https://clickhouse.com/docs/reference/engines/table-engines/mergetree-family/mergetree`  
- ClickHouse docs — Table parts: `https://clickhouse.com/docs/concepts/core-concepts/parts`  
- ClickHouse docs — Part merges: `https://clickhouse.com/docs/concepts/core-concepts/merges`  
- ClickHouse docs — Sparse primary indexes: `https://clickhouse.com/docs/guides/clickhouse/data-modelling/sparse-primary-indexes`  
- ClickHouse docs — Skipping indexes: `https://clickhouse.com/docs/concepts/features/performance/skip-indexes/skipping-indexes`  
- ClickHouse docs — LowCardinality: `https://clickhouse.com/docs/reference/data-types/lowcardinality`  
- ClickHouse docs — Map type: `https://clickhouse.com/docs/reference/data-types/map`  
- ClickHouse docs — Native protocol: `https://clickhouse.com/docs/resources/develop-contribute/native-protocol/protocol`  
- ClickHouse docs — TTL: `https://clickhouse.com/docs/concepts/features/operations/delete/ttl`

