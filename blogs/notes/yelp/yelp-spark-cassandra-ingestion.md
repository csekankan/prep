# Boosting ML Pipeline Efficiency: Direct Cassandra Ingestion from Spark — Explained

> **Source:** [Boosting ML Pipeline Efficiency: Direct Cassandra Ingestion from Spark](https://engineeringblog.yelp.com/2024/09/boosting-ml-pipeline-efficiency-direct-cassandra-ingestion-from-spark.html) · Yelp · Sep 19, 2024
> **Concept:** 06-data-platforms-and-batch-compute
> **Related sources used:** none
> **Access notes:** text read in a browser from the live page, then cached locally; images not captured, diagrams recreated from text.
> **Reading time:** ~50 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: Yelp runs many product surfaces (like business search, ads, reviews) on ML models. Those models need **features** (input columns) available in two “modes”:

- **Training**: read historical feature values (a time-series log) to learn patterns.
- **Inference**: read the “current” feature values online, in real time, to score requests.

📄 From the source: Yelp built a **Feature Store** to make this manageable. It’s “an abstraction over real-time and historical datastores” so models can use a unified API.

📄 From the source: At Yelp, the **historical Feature Store** is in the **Data Lake**. The **real-time (online) Feature Stores** are in **Cassandra** or **NrtSearch**. To keep online stores fresh, they run **Sync jobs** that move feature data from the Data Lake into the online stores.

### Status quo (the indirect ingestion path)

📄 From the source: Yelp has a Spark ETL framework (an in-house wrapper around PySpark). But it “did not support direct interactions with any of the online datastores,” so writing to Cassandra had to go through a separate system called Yelp’s **Data Pipeline**.

📄 From the source: Publishing features to Cassandra took **five** steps:

1. **Create a Sync job**: read features from the Data Lake and republish them to the Data Pipeline.
2. **Create and register an Avro schema**: required to publish data to the Data Pipeline.
3. **Schedule** the Spark job in **Tron** (Yelp’s centralized scheduler).
4. **Make Cassandra schema changes**: add the new feature columns (with strict controls and a separate process).
5. **Create a Cassandra Sink connection**: push data from the Data Pipeline into Cassandra.

📄 From the source: This indirect route caused concrete pain:

- It **duplicates data** into the Data Pipeline, which has **cost** implications.
- Engineers must ensure **all five steps** succeed (more “glue work”).
- Because the Cassandra Sink Connector publishes from the Data Pipeline **eventually**, engineers often have **less visibility** into when the feature is fully published and readable from Cassandra.

### Direct feature publication (Spark writes to Cassandra)

📄 From the source: Yelp made Cassandra a “first-class citizen” in its Spark ETL framework by building on the open-source **Spark Cassandra Connector**, enabling Spark DataFrames to be ingested into Cassandra tables (and read back as DataFrames).

📄 From the source: A key goal was to avoid impacting live traffic served by production Cassandra clusters. They considered running a **dedicated datacenter** for Spark workloads, but rejected it because:

- Running more Cassandra clusters would add **cost**.
- Their Spark workloads are more about **writes** than reads, and replication across datacenters means a dedicated datacenter doesn’t add much value.

📄 From the source: The rest of the post focuses on **publisher** design decisions for reliability:

- **Batch mode disabled** for Cassandra writes.
- **Limit concurrent writers** (to protect Cassandra’s Native Transport Request queue, letting Cassandra backpressure “handle it”).
- **Static rate-limiting** tuned so a Spark job cannot overload Cassandra even with lots of executors/cores.
- **Limit the number of concurrent Spark jobs** touching a Cassandra cluster using **ZooKeeper-based distributed locks** (a semaphore), with configurable contention/wait time, and acquiring the lock “just before initiating the Spark job” to avoid allocating Spark resources that sit idle while waiting.

### Results (what changed, and the reported numbers)

📄 From the source: Yelp breaks “cost of moving a feature” into **four components**:

- Compute cost to run the Spark job.
- Storage cost of putting data into Yelp’s Data Pipeline.
- Cost of the Cassandra Sink Connection (ingesting from the Data Pipeline into Cassandra).
- Cost of Cassandra-side I/O operations for publishing data.

📄 From the source: After switching to direct publication:

- Spark jobs take **longer** to complete, but use **much fewer executors**.
- The **Data Pipeline is eliminated completely**.
- The **Cassandra Sink Connection is eliminated completely**.
- Cassandra I/O cost remains **almost unchanged**.

📄 From the source: Overall, they observed **around 30%** ML infrastructure cost savings.

📄 From the source: They also saw developer-experience improvements:

- Engineers no longer need to focus as much on sink-connection setup.
- The Avro schema requirement was downgraded from **hard** to **soft**, mainly to help early validation and verification (Avro schemas were “primarily needed” for the Data Pipeline).
- They report **25%** improvement in engineering effectiveness for feature publishing.

📄 From the source: Developer visibility improved, because with direct ingestion “data is readily available for reads as soon as the Spark job succeeds” (instead of waiting on eventual publication through the Data Pipeline).

📄 From the source: In conclusion, direct Spark→Cassandra publication improved cost and effectiveness. They still want **adaptive rate-limiting** in the Spark Cassandra Connector (they cite `SPARKC-594`). A future improvement they mention is switching to **Spark Bulk Analytics**, which would “by-pass Cassandra’s Native Transport Request limits,” and (theoretically) allow throughput up to hardware limits (disks).

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Feature (ML) | An input column/value a model uses (e.g., “business_has_delivery”). The system must serve it historically (training) and online (inference). |
| Feature Store | A platform abstraction that provides a unified API for reading/writing features across offline (historical) and online (real-time) stores. |
| Offline feature store | The historical log of features used for training (at Yelp, implemented in the Data Lake). |
| Online feature store | The low-latency store used for real-time inference (at Yelp, Cassandra or NrtSearch). |
| Training/serving consistency | Keeping feature definitions and computation aligned so training sees the “same” features as online inference (same meaning, transformations, and freshness). |
| Data Lake | Yelp’s historical storage layer for features (implementation details not given in the source). |
| Sync job | A batch job that copies/transforms features from the Data Lake to an online feature store. |
| Spark | A distributed batch compute engine; here it runs ETL that reads feature data and publishes it. |
| PySpark | Python API for Spark; Yelp’s framework wraps it. |
| Yelp Spark ETL framework | Yelp’s internal wrapper around PySpark; initially lacked direct connectors to online datastores (per source). |
| Yelp Data Pipeline | Yelp’s internal data movement system used as an intermediate hop in the old design; requires Avro schemas (per source). |
| Avro schema | A schema definition used to validate/serialize published records; hard-required for the Data Pipeline in the old flow (per source). |
| Schema evolution | Adding/changing columns over time; here it shows up as needing to add Cassandra columns for new features. |
| Tron | Yelp’s centralized scheduling system for Spark jobs (per source). |
| Cassandra | A distributed wide-column store used as Yelp’s online feature store. |
| Table (Cassandra) | Rows are grouped by partition key; used to store online feature values for fast reads. |
| Partition key | The subset of primary-key columns that decides which node owns a row; crucial for load distribution and write/read efficiency. |
| Clustering columns | The remaining primary-key columns that order rows *within* a partition (used for time-series within one entity). |
| Coordinator node | The Cassandra node that receives a client request and forwards it to replica nodes for the relevant partition. |
| Native Transport | Cassandra’s client protocol (binary protocol on port 9042) used by most drivers/connectors. |
| Native Transport Requests (NTR) queue | Cassandra’s internal queue for incoming native-transport requests; overloading it increases latency/errors. |
| Backpressure | A system pushing back (slowing/rejecting) when overloaded; the post relies on Cassandra backpressure as a safety valve. |
| Spark executor | A JVM process running Spark tasks; more executors/cores means more parallelism (and more pressure on Cassandra). |
| Spark task | A unit of work over one partition; per-source, connector throttling is configured at the “executor core level (Spark task).” |
| Spark Dynamic Resource Allocation (DRA) | Spark can change executor count at runtime; makes “how many cores are active” hard to know ahead of time. |
| Spark partitions | How Spark splits a DataFrame/RDD; it bounds parallelism (and can cap how many concurrent writers exist). |
| Spark Cassandra Connector | The open-source connector used to read/write between Spark and Cassandra, but lacking adaptive rate control (per source). |
| `spark.cassandra.output.throughputMBPerSec` | A static throttling knob (per source) that caps output throughput at per-core/task level. |
| `spark.cassandra.output.concurrent.writes` | A static throttling knob (per source) controlling concurrent writes at per-core/task level. |
| Batch mode (connector) | Grouping multiple mutations into a Cassandra batch statement; Yelp disables this for safety/performance reasons (per source). |
| ZooKeeper | A distributed coordination service used here to implement locks (a semaphore) across concurrent Spark jobs. |
| Distributed lock / semaphore | A shared counter/lock to limit concurrent jobs touching the same Cassandra cluster. |
| Contention time | Configurable time a job waits when a semaphore is fully acquired (per source). |
| Cassandra Sink Connector / Sink connection | The old ingestion component pushing Data Pipeline records into Cassandra; removed by direct writes (per source). |
| Eventual publication | Data becomes visible after some delay; in the old flow this hurt “developer visibility” (per source). |
| NrtSearch | Yelp’s other online feature store option (details not given in the source). |
| Spark Bulk Analytics | A future option mentioned to bypass Native Transport limits by using a bulk path (details not given in the source). |
| `SPARKC-594` | Issue reference indicating a lack of adaptive rate limiting in the Spark Cassandra Connector (per source). |

## TL;DR (5 bullets max)

- **Direct Spark→Cassandra writes removed an entire hop** (Yelp’s Data Pipeline + sink connector), improving visibility and reducing operational steps.
- **Reliability controls matter**: they disabled batch writes, limited concurrent writers, statically throttled connector throughput, and globally limited concurrent Spark jobs via ZooKeeper locks.
- **Cost and velocity moved materially**: Yelp reports **~30%** ML infra cost savings and **25%** improvement in engineering effectiveness for feature publishing.
- **The real risk is online impact**: without adaptive rate control, a big Spark job (or many jobs) can overload Cassandra’s native transport request handling.
- **Future direction**: Spark Bulk Analytics is proposed to bypass native-transport limits and approach disk hardware throughput (theoretically).

## 1. Prerequisites — concepts you need first

### Feature stores: offline vs online (and why consistency matters)

**What it is:** A feature store typically has an **offline** part (historical log) and an **online** part (low-latency serving). The feature store’s job is to keep feature definitions and values consistent across both paths.

**Why it matters here:** This blog is about the “sync” path that copies computed historical features into the online Cassandra store so real-time inference can read them.

**How it works (worked example):** 💭 Suppose we compute a feature `avg_rating_90d` for each business daily.

- **Offline (training)**: we need the full time series so training can learn trends:
  - Row example: `(business_id=123, as_of_date=2026-11-01) -> avg_rating_90d=4.21`
- **Online (serving)**: we want the latest value quickly:
  - Row example: `(business_id=123) -> avg_rating_90d_latest=4.21`

Training/serving consistency means “4.21” must mean the same computation in both places (same windowing, same filters), and freshness must meet product requirements.

### Cassandra partition keys (how one choice shapes everything)

**What it is:** In Cassandra, rows are grouped into **partitions**. The **partition key** determines which nodes store those rows (via hashing/token ranges).

**Why it matters here:** The blog disables “batch mode” because Spark can partition its data differently than Cassandra’s partitioning, leading to one request spanning many Cassandra partitions—an anti-pattern.

**How it works (worked example):** 💭 Consider an online features table:

- Primary key: `((business_id), feature_name)` where `business_id` is the **partition key**.
- If Spark writes rows for `business_id=123` and `business_id=999` in one batch statement, Cassandra must touch multiple partitions (often multiple nodes) for one request, increasing load and latency.

### Cassandra write path (why overload shows up suddenly)

**What it is:** 🧠 Engineering knowledge: Cassandra writes go through a coordinator node over native transport, then to replicas. Each replica appends to a **commit log** (durability), updates an in-memory **memtable**, and later flushes to immutable **SSTables** (LSM-tree style). Compactions and disk I/O happen in the background.

**Why it matters here:** Spark can generate a huge number of concurrent write requests. If native-transport request handling saturates (queues fill, thread pools saturate), latency spikes and errors rise for *both* batch writes and live traffic.

**How it works (worked example):** 💭 If a Spark job has 500 tasks writing concurrently, Cassandra sees 500 concurrent client request streams. Even if each request is “small,” the coordinator and replicas must:

- parse protocol frames,
- enqueue/execute the mutation,
- touch commitlog + memtable,
- do read-modify-write work if needed (depending on query pattern / consistency).

This is why the blog’s controls focus on **concurrency** and **rate limits**, not only total bytes.

### Spark parallelism (executors, cores, tasks, and DRA)

**What it is:** Spark runs many tasks in parallel. The degree of parallelism depends on how many executor cores are allocated and how many partitions the dataset has.

**Why it matters here:** The blog’s key observation is that connector throttles are “per executor core (Spark task),” so total cluster load scales with cores. With **Dynamic Resource Allocation (DRA)**, the number of executors/cores is not fixed, so Yelp computes a maximum bound.

**How it works (worked example):** 📄 From the source, they compute:

\[
\text{max.executor.cores} = \min(\text{max.executors} \times \text{max.cores},\ \text{max.spark.partitions})
\]

💭 Example: if `max.executors=50`, `max.cores=4`, and `max.spark.partitions=120`, then:

- `max.executors * max.cores = 200`
- `min(200, 120) = 120` possible concurrent task slots (upper bound)

That upper bound is what they use to size “job-wide” throttling when DRA is enabled.

### Distributed locks (why ZooKeeper shows up in a data pipeline)

**What it is:** A distributed lock/semaphore is a coordination primitive to limit concurrent work across many independent clients.

**Why it matters here:** Yelp wants to cap **how many Spark jobs** can interact with a given Cassandra cluster at once (not just how many tasks within one job), because many jobs in parallel can overload Cassandra.

**How it works (worked example):** 💭 Think of a semaphore with `max=3` for Cassandra cluster `cassandra-prod-a`.

- Job A acquires slot 1/3.
- Job B acquires slot 2/3.
- Job C acquires slot 3/3.
- Job D blocks (up to some contention/wait time). If it times out, it fails or retries later (implementation choice; the source only says contention time is configurable).

## 2. The problem

📄 From the source: Yelp needs to sync ML features from the historical store (Data Lake) into the online store (Cassandra) so inference can read them with low latency.

📄 From the source: The previous architecture forced Spark writes through Yelp’s Data Pipeline because the Spark ETL framework couldn’t write directly to online datastores.

### Requirements (implied by the post)

- **Functional**: Move feature rows from Data Lake to Cassandra online tables reliably, and make them readable for serving.
- **Operational**: Reduce the multi-step “publish a feature” workflow (5 steps in the status quo).
- **Safety**: Avoid any negative impact on Cassandra clusters serving live production traffic.
- **Visibility**: Make it easy to know when a feature is actually available in Cassandra.
- **Cost**: Remove duplicated storage and extra ingestion components.

### Why the old design broke down

📄 From the source: The indirect approach duplicated data in the Data Pipeline (cost), required more setup steps (developer time), and because sink publication was “eventual,” it reduced visibility into readiness.

## 3. The solution at a glance

```mermaid
flowchart LR
  subgraph Offline["Offline feature store (historical)"]
    DL["Data Lake"]
  end

  subgraph Compute["Batch compute"]
    SEF["Yelp Spark ETL framework (PySpark wrapper)"]
  end

  subgraph Online["Online feature store (real-time)"]
    CAS["Cassandra (online features tables)"]
    NRT["NrtSearch (alternative online store)"]
  end

  DL -->|"Sync job reads features"| SEF
  SEF -->|"Direct publish (Spark Cassandra Connector)"| CAS
  SEF -.->|"also possible"| NRT
```

📄 From the source: The core change is simple—**write directly from Spark to Cassandra** using the Spark Cassandra Connector—then wrap that with **throttling and concurrency controls** so batch publishing cannot overload online Cassandra clusters.

## 4. How it works — step by step

### Running example: one feature table end to end

💭 Assumption / hypothetical: We’ll trace publishing one “wide” online feature table in Cassandra where **each feature is a column** (this matches the source’s mention of “schema changes to add the new Feature columns in Cassandra”).

Example Cassandra table (simplified):

```sql
-- 💭 hypothetical CQL for explanation only
CREATE TABLE online_business_features (
  business_id bigint,
  as_of_date date,
  avg_rating_90d double,
  has_delivery boolean,
  updated_at timestamp,
  PRIMARY KEY ((business_id), as_of_date)
);
```

- **Partition key**: `business_id` (all rows for one business colocated)
- **Clustering**: `as_of_date` (a time-series of daily snapshots per business)
- **Feature columns**: e.g. `avg_rating_90d`, `has_delivery`
- **Metadata columns**: e.g. `updated_at`

And one offline dataset in the Data Lake:

- `offline_business_features_snapshot` with rows like:
  - `(business_id=123, as_of_date=2026-11-01, avg_rating_90d=4.21, has_delivery=true, updated_at="2026-11-01T00:00:00Z")`

### Old vs new data movement (conceptual)

```mermaid
flowchart TD
  DL["Data Lake (offline historical features)"]
  SJ["Sync job (Spark)"]
  DP["Yelp Data Pipeline"]
  AV["Avro schema registry (Schema Store)"]
  TR["Tron scheduler"]
  CS["Cassandra sink connection / connector"]
  CAS["Cassandra (online feature tables)"]

  DL -->|"read"| SJ
  SJ -->|"publish records"| DP
  SJ -->|"scheduled in"| TR
  DP -->|"requires schema"| AV
  DP -->|"eventually ingested"| CS
  CS -->|"writes"| CAS
```

```mermaid
flowchart TD
  DL["Data Lake (offline historical features)"]
  SJ["Sync job (Spark)"]
  ZK["ZooKeeper semaphore (per Cassandra cluster)"]
  TH["Connector throttling + concurrency limits"]
  CAS["Cassandra (online feature tables)"]

  DL -->|"read"| SJ
  SJ -->|"acquire lock just-in-time"| ZK
  SJ -->|"write (Spark Cassandra Connector)"| TH
  TH -->|"native transport writes"| CAS
  SJ -.->|"release lock when done"| ZK
```

### New direct publish flow (numbered)

1. **Spark reads** the offline feature snapshot from the Data Lake into a DataFrame.
2. **Job-level concurrency gate**: just before the write begins, the job acquires a **ZooKeeper semaphore** for the target Cassandra cluster (per-source: to avoid holding Spark resources idle while waiting).
3. **Connector configuration** is set to protect Cassandra:
   - batch mode disabled,
   - static throughput/concurrency caps,
   - a limit on concurrent writers to avoid overfilling Cassandra’s NTR queue.
4. **Spark tasks write partitions** of the DataFrame to Cassandra through the Spark Cassandra Connector.
5. **On success**, the feature rows are immediately readable from Cassandra (per-source: “as soon as the Spark job succeeds”).
6. **Semaphore released** so other jobs may run.

### Sequence diagram (one publish run)

```mermaid
sequenceDiagram
  participant S as Spark driver (Sync job)
  participant Z as ZooKeeper
  participant E as Spark executors (tasks)
  participant C as Cassandra cluster

  S->>Z: Acquire semaphore for target cluster
  Z-->>S: Granted (or wait up to contention time)
  S->>E: Start write stage with connector config
  E->>C: Native Transport writes (throttled)
  C-->>E: Acks (or backpressure/errors)
  E-->>S: Stage completed
  S->>Z: Release semaphore
```

## 5. Deep dive — internals

### The “status quo” pipeline: why it cost more than it looked

In simple terms: the old design put a whole extra system (the Data Pipeline) between Spark and Cassandra, which added storage cost, extra moving parts, and extra “eventual” delays.

📄 From the source: Engineers had to:

- republish from Data Lake → Data Pipeline,
- define/register Avro schemas for Data Pipeline,
- schedule via Tron,
- change Cassandra schema via a separate controlled process,
- configure sink ingestion to Cassandra.

**Worked example (what “five steps” actually means operationally):** 💭

| Step | System touched | Concrete artifact you create/change |
|---|---|---|
| 1 | Spark + Data Lake + Data Pipeline | A Spark sync job that reads offline feature rows and publishes them into the Data Pipeline |
| 2 | Data Pipeline | An Avro schema registered so the pipeline accepts/validates the payload |
| 3 | Tron | A scheduled entry (cron-like) to run the Spark job repeatedly |
| 4 | Cassandra governance | A schema change (e.g., add a new feature column) approved via a separate controlled process |
| 5 | Cassandra sink | A sink connection/config that consumes from the Data Pipeline and writes to Cassandra |

🧠 Engineering knowledge: Indirect pipelines often add:

- **extra persistence** (disk/object storage for intermediates),
- **extra serialization/deserialization** (Avro encoding/decoding),
- **extra failure points** (schema mismatch, sink lag, retries),
- **extra observability surfaces** (you need dashboards/alerts across two ingestion layers).

That’s exactly why removing the middle hop can improve both cost and “developer visibility.”

### Why “batch mode disabled” is a safety feature (not an optimization)

In simple terms: Cassandra batches are only efficient when they stay within one partition. Spark doesn’t necessarily partition data the same way Cassandra does, so batching can accidentally create “multi-partition” batches that stress the cluster.

📄 From the source: Yelp observed Spark can partition a DataFrame by a column that is *not* a Cassandra partition key. Enabling batching without repartitioning could create one request involving multiple partitions. They considered repartitioning excessive and kept batching disabled.

**Worked example (small):** 💭 Suppose Cassandra partition key is `business_id`, but Spark partitions by `feature_name`.

- Spark partition P0 contains:
  - `(business_id=123, feature_name="avg_rating_90d")`
  - `(business_id=999, feature_name="avg_rating_90d")`
- If batching groups rows within P0, one batch would include **two different partitions** (`123` and `999`).

🧠 Engineering knowledge: Multi-partition batches:

- hit multiple replica sets,
- reduce parallelism inside Cassandra,
- can amplify latency and coordination overhead,
- and under stress can worsen tail latency for online traffic.

Disabling batching avoids turning Spark’s “convenient write grouping” into Cassandra’s “worst-case request pattern.”

### Protecting Cassandra’s native transport: concurrency is the first lever

In simple terms: Cassandra’s native-transport request path is optimized for many small online requests. A Spark job can look like a traffic spike; limiting concurrency keeps the cluster stable.

📄 From the source: Yelp limits the number of concurrent writers to avoid putting pressure on Cassandra’s **Native Transport Request (NTR) queue** and lets Cassandra’s backpressure handle it.

**Visual sketch (where overload shows up):** 🧠 Engineering knowledge

```text
Spark executors (many tasks)
    |
    |  native transport requests (writes)
    v
[ Cassandra native transport ] --> [ NTR queue ] --> [ mutation stage ] --> [ commitlog + memtable ]
                                  ^  backpressure manifests here as queueing/timeouts/rejections
```

**Worked example (why concurrency matters):** 💭

- If a job runs with 200 concurrent tasks and each task issues requests independently, Cassandra can see ~200 concurrent request streams.
- Even if you cap throughput per task, the *request handling* overhead (parsing, queueing, thread scheduling) can still saturate first, which is why Yelp explicitly limits concurrent writers.

🧠 Engineering knowledge: Backpressure typically shows up as:

- increased request latency,
- timeouts,
- dropped connections,
- or server-side rejection when queues overflow.

If you do nothing, a single job with enough parallel tasks can behave like a coordinated “thundering herd” against Cassandra.

### Static rate limiting in the Spark Cassandra Connector (and why Yelp had to “globalize” it)

In simple terms: the connector exposes per-task throttles, but Yelp needed job-wide throttles (and cluster-wide concurrency caps) so a job can’t overload Cassandra just by being launched with more cores.

📄 From the source: The Spark Cassandra Connector lacks adaptive rate control (they cite `SPARKC-594`), but it provides static rate limiting via:

- `spark.cassandra.output.throughputMBPerSec`
- `spark.cassandra.output.concurrent.writes`

📄 From the source: These are defined “at per executor core level (Spark task).” The cluster can be stressed if:

- one job runs with lots of executors/cores (many parallel workers),
- many Spark jobs run in parallel against the same Cassandra cluster.

#### Turning per-core limits into a job-wide cap (worked example)

📄 From the source: With DRA, Yelp estimates the maximum possible executor cores:

\[
\text{max.executor.cores} = \min(\text{max.executors} \times \text{max.cores},\ \text{max.spark.partitions})
\]

💭 Assumption / hypothetical: Let’s say you want an overall cap of **240 MB/s** leaving the Spark job towards Cassandra, and your computed `max.executor.cores=120`.

- If the connector throttles are “per core,” then set:
  - `spark.cassandra.output.throughputMBPerSec = 240 / 120 = 2 MB/s` per core

Now, even if DRA expands to the maximum cores, the job stays under ~240 MB/s in aggregate. (Real throughput will differ due to row size, overheads, and backpressure.)

### Limiting concurrent Spark jobs per Cassandra cluster (ZooKeeper semaphore)

In simple terms: Yelp added a “global gate” so only a small number of Spark jobs can write to a given Cassandra cluster at once, regardless of each job’s internal parallelism.

📄 From the source: They implemented concurrency control using distributed locks with ZooKeeper, with configurable lock contention time so jobs can wait if the semaphore is fully acquired.

📄 From the source: They acquire the lock “just before initiating the Spark job” so resources aren’t allocated but idle.

📄 From the source: Because Cassandra cluster capacity is proportional to compute resources, they keep the semaphore maximum count configurable.

**Worked example (how the “just-in-time” acquisition helps):** 💭

- If you acquire the semaphore at the *very start* of the job, you may block early, and Spark might still allocate executors that then sit idle.
- If you acquire it *right before the write stage*, Spark can do earlier work (planning, reading, filtering) and only blocks at the point where Cassandra load begins.

That placement reduces wasted compute and reduces queueing pressure on your Spark cluster.

### Schema + governance: why publishing a “new feature” isn’t just a write

In simple terms: online feature tables are shared production assets. Adding feature columns changes storage layout and operational risk, so Yelp has a controlled process.

📄 From the source: The old process required:

- Avro schemas (for the Data Pipeline),
- and Cassandra schema changes with strict controls and a separate process.

🧠 Engineering knowledge: For Cassandra, schema changes are usually metadata operations, but they still affect:

- column definitions, serialization, validation,
- client code expectations,
- and can interact with table design (wide rows, tombstones, compaction).

**Worked example (adding one new feature column):** 💭

If you introduce a new feature `ads_ctr_7d`, a “wide-table” online schema might require:

```sql
-- 💭 hypothetical CQL for explanation only
ALTER TABLE online_business_features
  ADD ads_ctr_7d double;
```

Then the Spark publisher must ensure its DataFrame includes the new column (and the expected type), otherwise writes can fail or produce unexpected nulls.

Even with direct Spark writes, “feature publishing” still needs good governance around column evolution and table layout.

### Results: why costs drop even when jobs run longer

In simple terms: removing the intermediate pipeline can cut fixed platform costs (storage + connector infrastructure) even if the remaining job is slower.

📄 From the source: They used to pay for four cost components (Spark compute, Data Pipeline storage, sink connection, Cassandra I/O). With direct publishing:

- Spark jobs take longer but use fewer executors.
- Data Pipeline eliminated completely.
- Cassandra sink connection eliminated completely.
- Cassandra I/O cost almost unchanged.

**Before/after cost surface (qualitative):** 📄 From the source

| Cost component | Status quo (indirect) | Direct Spark→Cassandra |
|---|---|---|
| Spark compute | Present | Present (jobs “take longer,” but “much fewer executors”) |
| Data Pipeline storage | Present | Eliminated completely |
| Cassandra sink connection | Present | Eliminated completely |
| Cassandra I/O | Present | Almost unchanged |

📄 From the source: Net effect is **around 30%** ML infrastructure cost savings.

📄 From the source: Developer velocity improved with **25%** improvement in engineering effectiveness, and Avro schemas went from hard requirement to soft requirement (now mostly for early validation).

### Future: Spark Bulk Analytics to bypass Native Transport limits

In simple terms: native transport is a request/response path designed for online workloads; “bulk analytics” paths aim to stream data in a way that saturates disk throughput more efficiently.

📄 From the source: They propose reading/writing with **Spark Bulk Analytics** to bypass Cassandra’s Native Transport Request limits, and “theoretically” reach maximum hardware throughput (disks).

**Comparison (why it might help):** 🧠 Engineering knowledge

| Path | What likely bottlenecks first | Why it’s attractive / risky |
|---|---|---|
| Native transport (today) | Request handling (NTR queues, coordinator CPU), plus disk/compaction later | Simple, uses standard driver protocol, but per-request overhead limits bulk throughput |
| Bulk analytics (future) | Disk throughput / compaction (more “hardware-bound”) | Higher bulk throughput potential, but more operational complexity and different failure modes |

🧠 Engineering knowledge: Bulk ingestion approaches for Cassandra often:

- write SSTables directly (or use bulk loaders),
- reduce per-row protocol overhead,
- and can bypass some coordinator bottlenecks.

But they usually trade off:

- operational complexity,
- backfill coordination,
- and different failure modes (partial loads, sstable validation).

## 6. Scaling & performance math

💭 Assumption / hypothetical: Suppose a single online Cassandra cluster can safely absorb **X** MB/s of feature writes without harming p99 read latency (X is workload-dependent; the source does not provide a number).

### Why per-task throttles can explode at scale

📄 From the source: Connector throughput knobs are per executor core/task.

💭 If each task is capped at \(r\) MB/s and the job can run up to \(N\) cores concurrently, then upper bound aggregate throughput is roughly:

\[
R_{\text{job}} \approx N \times r
\]

This is why Yelp needs:

- a safe upper bound \(N = \text{max.executor.cores}\) (from their formula),
- and cluster-wide job concurrency caps (ZooKeeper semaphore).

### What changes at 10x / 100x scale

- **10x more features to publish**: you may increase job runtime linearly, but cluster impact depends on throttles; if you keep \(R_{\text{job}}\) constant, you mostly pay in time, not in Cassandra impact.
- **10x more concurrent jobs**: without the semaphore, impact is multiplicative; with the semaphore, they queue instead of overload Cassandra.
- **100x backfills**: a bulk ingestion path (like Spark Bulk Analytics) becomes more attractive because protocol overhead and NTR limits dominate.

## 7. Design decisions & alternatives

| Decision in the post | Why Yelp did it (per source) | Alternative | Tradeoff |
|---|---|---|---|
| Direct Spark→Cassandra writes | Remove Data Pipeline hop, improve visibility, reduce steps/cost | Keep pipeline + sink | More components, eventual publication, extra cost |
| Don’t create dedicated Cassandra datacenter | Extra cost, writes dominate, replication reduces value | Dedicated DC for Spark workloads | Isolation, but costly and not as beneficial for write-heavy workloads |
| Disable batching | Avoid multi-partition batches without excessive Spark repartition | Repartition DataFrame by Cassandra partition key then batch | More shuffle cost and complexity; might be worth it for some workloads |
| Static rate limiting | Connector lacks adaptive rate control (`SPARKC-594`) | Adaptive rate limiting in connector | Better DX and safety, but not available (per source) |
| ZooKeeper semaphore | Limit number of concurrent Spark jobs per cluster | Per-cluster admission control service, or queue-based scheduler | ZK is simple but adds coordination dependency; scheduler approach may centralize control |
| Consider Spark Bulk Analytics | Bypass NTR limits, reach disk throughput (theoretically) | Keep native transport | Native transport is simpler; bulk path can be faster but operationally harder |

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Spark job writes too fast and overloads Cassandra | Rising Cassandra latency/timeouts, NTR queue metrics, Spark task failures | Online read traffic degraded; publish job may fail | Reduce job throughput, retry with lower limits | Static throttling + concurrency caps; canary publish; per-cluster SLO guardrails |
| Too many Spark jobs target one Cassandra cluster | ZooKeeper semaphore contention spikes; queued jobs | Longer publish delays | Increase semaphore max cautiously; reschedule jobs | Cluster-wide job concurrency limit (semaphore) |
| ZooKeeper outage / lock service unavailable | Lock acquisition errors/timeouts | Publishing blocked (safe failure) | Fail fast and retry later | HA ZooKeeper ensemble; fallback behavior documented |
| Schema mismatch / missing Cassandra columns | Write errors from Cassandra; task failures | Partial publish; feature not available | Roll back job, apply schema change, rerun | Pre-flight schema checks; controlled schema change workflow |
| DRA unexpectedly increases executors | Spark UI shows scaling; Cassandra load increases | Risk of overload if caps miscomputed | Clamp max executors/cores; recompute bound | Use the max-core bound formula and conservative caps |
| Partial job success (some partitions written) | Job failure after some writes | Inconsistent online feature availability | Rerun idempotently; use overwrite semantics carefully | Idempotent keys, upserts, auditing/validation reads |
| Connector bugs / driver timeouts | Task retry storms; connector logs | Slowdowns, duplicate writes | Tune retries; isolate problematic partitions | Retry budgets; backoff; observability around retries |

## 9. Critical evaluation

**Strengths**

- 📄 From the source: Eliminating the Data Pipeline hop removes cost and complexity and improves “developer visibility.”
- The layered safety approach (batching disabled + throttling + job semaphore) matches the real risk: **online blast radius**.

**Weaknesses / hidden assumptions**

- Static throttles assume you can pick safe limits ahead of time. Real cluster headroom varies with time-of-day and load.
- ZooKeeper-based semaphores can become a single point of coordination if not operated carefully (availability, stuck locks).
- Disabling batching avoids multi-partition pain, but may sacrifice efficiency for some write patterns where data is naturally partition-aligned.

**Improvements (without contradicting the source)**

- Add adaptive control *outside* the connector: read Cassandra health signals (latency, queue depth) and adjust job caps dynamically (still using static connector knobs, but updated per run).
- Add an explicit “publish completeness” signal per feature table (e.g., a watermark row) so online consumers can reason about freshness.

## 10. Interview angle (Staff / Principal)

### How to present this design in an interview

- Start from the feature-store requirement: **offline training + online inference**.
- Describe the status quo and its pain: extra hop, eventual visibility, 5-step workflow, duplicated storage cost.
- Explain the new approach: direct writes via connector, then list the controls that keep online Cassandra safe.
- Close with results: **~30%** infra cost savings and **25%** engineering effectiveness improvement (exact numbers from the source).

### Follow-up questions (with answers)

1) **Why is Spark→Cassandra dangerous without guardrails?**  
Answer: Spark parallelism scales with executors/cores and partitions; without caps, a job can become a sudden high-concurrency write workload that saturates Cassandra’s native transport request handling and harms online reads.

2) **Why not just “batch writes” for better throughput?**  
Answer: In Cassandra, batching across partitions is an anti-pattern. Because Spark may partition by a non-partition-key column, batching can create multi-partition requests unless you reshuffle/repartition—so Yelp disables batching to avoid that risk.

3) **How do you cap job-wide throughput if connector knobs are per task?**  
Answer: Compute an upper bound on possible concurrent cores (per-source formula with DRA), then set per-core limits so \(N \times r\) stays within a safe job-wide budget.

4) **Why add ZooKeeper locks instead of only per-job throttles?**  
Answer: Throttles protect against one job with many tasks; ZooKeeper semaphores protect against *many jobs* targeting the same Cassandra cluster at once.

5) **What’s the “native transport request limit” and why would Bulk Analytics help?**  
Answer: Native transport is per-request protocol handling; overhead and queueing can become the bottleneck. Bulk paths can reduce per-row overhead and (theoretically) saturate disk throughput better, but they add operational complexity.

6) **What would you monitor to ensure safety?**  
Answer: Cassandra p99 latency, timeouts, NTR queue depth/metrics, dropped connections, write/read error rates; Spark task retry rates; semaphore contention/wait time.

### Common mistakes

- Assuming “bytes/sec” is the only bottleneck (it’s often **concurrency** and request handling).
- Picking Cassandra partition keys that don’t match access patterns (causing hot partitions or inefficient reads).
- Not planning for partial publishes and idempotency.

## 11. Key insights & reusable patterns

- **Remove unnecessary hops** when they exist only due to framework limitations—but replace them with explicit safety controls.
- **Throttle at the right scope**: per-task, per-job, and per-cluster concurrency all matter.
- **Just-in-time admission control** avoids wasting resources on work that is blocked on an external dependency.

## 12. Common misconceptions

- “Cassandra batches always improve throughput.” (They often hurt unless strictly partition-local.)
- “If one Spark job is throttled, the cluster is safe.” (Many jobs can still overload Cassandra.)
- “Direct writes are always simpler.” (They shift responsibility for safety, observability, and governance into the Spark publishing layer.)

## 13. Revision cheat sheet

- **Old path**: Data Lake → Spark sync job → Data Pipeline (Avro schema) → Cassandra sink connector → Cassandra
- **New path**: Data Lake → Spark sync job → (ZooKeeper semaphore + connector throttles) → Cassandra
- **Key safety controls**: batching disabled, limit concurrent writers, static rate limiting, job semaphore
- **Reported outcomes**: **~30%** ML infra cost savings, **25%** engineering effectiveness improvement
- **Future**: Spark Bulk Analytics to bypass NTR limits (theoretically reaching disk throughput)

## 14. Self-test questions

1) Why does a feature store need both offline and online stores?  
<details><summary>Answer</summary>Offline stores preserve the full historical log for training, while online stores provide low-latency reads for real-time inference. The feature store unifies access and keeps definitions consistent.</details>

2) What is a Cassandra partition key, and why is it central to throughput?  
<details><summary>Answer</summary>The partition key determines which nodes store a row. It controls data distribution and which replica set each read/write hits. Poor partitioning leads to hot partitions and overload; good partitioning spreads load.</details>

3) Why can Spark “batch writes” become a Cassandra anti-pattern?  
<details><summary>Answer</summary>If Spark partitions by a non-partition-key column, a batch statement can include rows for many Cassandra partitions, forcing the coordinator to touch multiple replica sets in one request, increasing overhead and tail latency.</details>

4) What does it mean that connector throttles are “per executor core (Spark task)”?  
<details><summary>Answer</summary>Total pressure on Cassandra scales with the number of concurrent tasks. If each task can write up to some throughput, doubling tasks can double aggregate write pressure unless you compute an upper bound and adjust per-task limits.</details>

5) Why does Dynamic Resource Allocation complicate safe throttling?  
<details><summary>Answer</summary>DRA can increase executors during runtime, changing concurrency. You need a maximum-bound estimate (like the formula in the post) to size per-task limits conservatively.</details>

6) Why is a ZooKeeper semaphore useful even if each job is throttled?  
<details><summary>Answer</summary>It limits cross-job concurrency against one Cassandra cluster, preventing “many small throttled jobs” from collectively overloading the cluster.</details>

7) What problem is Spark Bulk Analytics supposed to solve here?  
<details><summary>Answer</summary>It aims to bypass native-transport request handling limits by using a bulk path, so throughput can (theoretically) approach hardware limits (disk), though with more operational complexity.</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Intro: Yelp powered by ML | Yelp features power business search, ads, reviews; they built an ML platform | 📰 intro; §2 |
| Feature store definition | Centralized store for ML features used as model inputs | 📰 intro; §1 prereq |
| Why centralized datastore | Data quality/governance, discovery, efficiency, availability | 📰 intro |
| Training vs inference needs | Real-time serving + historical log | 📰 intro; §1 prereq |
| Abstraction layer | Feature store unifies real-time and historical APIs | 📰 intro; §1 |
| Yelp implementations | Historical in Data Lake; real-time in Cassandra or NrtSearch | 📰; Keywords; §3 diagram |
| Sync jobs overview | Sync jobs move data between stores | 📰; §3/§4 |
| Status quo limitation | Spark ETL wrapper couldn’t talk directly to online stores | 📰 status quo; Keywords |
| Status quo step 1 | Create sync job reading Data Lake and republishing to Data Pipeline | 📰 status quo; §5 status quo |
| Status quo step 2 | Create/register Avro schema for Data Pipeline | 📰 status quo; Keywords |
| Status quo step 3 | Schedule Spark job in Tron | 📰 status quo; Keywords |
| Status quo step 4 | Change Cassandra schema (strict controls) | 📰 status quo; §5 schema |
| Status quo step 5 | Create Cassandra sink connection from Data Pipeline to Cassandra | 📰 status quo; §5 status quo |
| Disadvantage: duplication | Data duplicated in Data Pipeline adds cost | 📰 status quo; §5 |
| Disadvantage: five steps | Engineer ensures all steps succeed | 📰 status quo |
| Disadvantage: visibility | Eventual publishing makes readiness harder to track | 📰 status quo; §5 |
| Direct publication idea | Cassandra first-class in Spark ETL using Spark Cassandra Connector | 📰 direct; §3/§4 |
| Dedicated DC considered | Considered dedicated DC, rejected | 📰 direct; §7 table |
| Reject reason 1 | Extra Cassandra clusters cost more | 📰 direct |
| Reject reason 2 | Writes dominate; replication across DCs reduces value | 📰 direct |
| Focus on publisher aspects | Post focuses on Cassandra publisher reliability decisions | 📰 direct; §5 |
| Batch mode disabled | Spark partitions may not align with Cassandra partition key; no repartition | 📰; §5 batching |
| Limit concurrent writers | Protect NTR queue, let Cassandra backpressure | 📰; §5 native transport |
| Static rate limiting | No adaptive mechanism (`SPARKC-594`); use static configs | 📰; §5 throttling |
| Config knobs | `throughputMBPerSec` and `concurrent.writes` shown | 📰; Keywords; §5 throttling |
| Stress scenario 1 | One job with lots of cores/executors | 📰; §5 throttling; §6 |
| Stress scenario 2 | Many jobs in parallel to one cluster | 📰; §5 semaphore; §6 |
| DRA challenge | Hard to know resources; compute max cores | 📰; §1 Spark prereq; §5 |
| Max cores formula | \( \min(max.executors*max.cores, max.spark.partitions) \) | §1 Spark prereq; §5 throttling |
| Limit concurrent jobs | Use ZooKeeper distributed locks/semaphore | 📰; §5 semaphore |
| Contention time configurable | Jobs can wait for semaphore lock | 📰; Keywords; §5 semaphore |
| Acquire timing | Acquire lock just before Spark job initiation | 📰; §4 flow; §5 semaphore |
| Semaphore max configurable | Proportional to cluster resources | 📰; §5 semaphore |
| Cost components list | 4 components of moving a feature | 📰 results |
| Improvement: Spark jobs | Jobs take longer but use fewer executors | 📰 results; §5 results |
| Improvement: Data Pipeline eliminated | Pipeline removed completely | 📰 results; §5 results |
| Improvement: sink eliminated | Cassandra Sink Connection removed completely | 📰 results |
| Improvement: Cassandra I/O unchanged | Cassandra I/O cost almost unchanged | 📰 results |
| Reported savings | Around 30% ML infrastructure cost savings | 📰 results; TL;DR |
| Developer velocity | Less sink setup, Avro hard→soft, 25% effectiveness improvement | 📰 results; TL;DR; §5 results |
| Developer visibility | Direct ingestion means readable as soon as Spark succeeds | 📰; §4 |
| Maintainability | Reduced complexity improved maintainability | 📰; §9 |
| Conclusion: adaptive rate limiting | Adaptive would improve DX; connector lacks it | 📰 conclusion; §5 throttling |
| Future: Bulk Analytics | Use Spark Bulk Analytics to bypass NTR limits and approach disk limits | 📰 conclusion; §5 future |
| Acknowledgements | Names listed | 📰 conclusion (acknowledgements) |

## References

- Yelp Engineering Blog — “Boosting ML Pipeline Efficiency: Direct Cassandra Ingestion from Spark” (Sep 19, 2024) (source linked above)
