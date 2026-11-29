# Trino at Quora Scale: Cost, Speed, and Reliability — Explained

> **Concept:** 06-data-platforms-and-batch-compute
> **Source:** [Trino at Quora Scale: Cost, Speed, and Reliability](https://quoraengineering.quora.com/Trino-at-Quora-Scale-Cost-Speed-and-Reliability) · Quora · Updated 3y · Eliza Pan (with Gabriel Fernandes de Oliveira)
> **Related sources used:** none
> **Access notes:** fetched directly from local cache; images not captured, diagrams recreated from text. The post does not appear to be part of a multi-part series.
> **Reading time:** ~55 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: Quora’s Data Infrastructure team’s goal is to provide fast, stable data access for data scientists and engineers, because Quora “moves fast” and relies on data-driven decisions.

📄 From the source: In 2017, Quora’s data lived across **Hive Metastore** (metadata), **Amazon S3** and **HDFS** (data files). They wanted a SQL query engine that was **fast**, **easy to use**, and **reliable**. They chose **Trino** (the open-source MPP SQL engine, formerly known as PrestoSQL/Presto).

📄 From the source: Trino fit their existing workflow because they could “plug it in” without moving data. Trino supports many data formats and stores, and Quora used the **Hive connector** to query Hive tables stored in S3 using metadata from the Hive Metastore.

📄 From the source: Early on, one of the first Trino uses at Quora was powering a **time series visualization** tool. At that time, they had **a single Trino cluster on AWS with three `r4.2xlarge` instances**.

📄 From the source: Trino usage grew “hundreds of times” from that starting point. Today they run **multiple clusters with hundreds of instances** dedicated to Trino.

📄 From the source: Trino became a major part of Quora’s tech stack, including a major role in their **A/B testing framework**. This post focuses on what they learned operating Trino at scale, especially around **cost**, **speed (performance predictability)**, and **reliability**.

📄 From the source: Quora runs Trino on AWS, and all Trino clusters run on **Graviton** EC2 instances. They store Hive tables in S3 and metadata in Hive Metastore, and query via the Trino Hive connector.

📄 From the source: Quora uses Trino in four main ways:
- **Ad-hoc interactive queries**: data scientists run interactive SQL in tools like Superset, Jupyter, and Python shells.
- **ETL batch jobs**: scheduled jobs populate a data warehouse (in S3), managed by Airflow.
- **A/B tests**: their experimentation framework migrated from **Amazon Redshift** to Trino. It tracks hundreds of metrics and runs daily, and this is their most resource-intensive use case.
- **Time series dashboards**: daily ETL populates tables; an in-house tool computes time series “on the fly” and caches results.

📄 From the source: Quora maintains many Trino clusters, and they run **one dedicated cluster per use case**. They built command-line tooling to make spinning up and scaling clusters easy.

### What they did about cost

📄 From the source: As Trino use grew, infra costs grew. Quora responded by improving efficiency: architecture choices, configuration choices, and scaling rules.

📄 From the source: Strategy 1 was migrating to **Graviton** (Arm-based) instances. In August 2020, they migrated Intel/AMD clusters to Graviton instances, which were **24% cheaper** (reserved pricing comparison of `r6g` vs `r6i`) and performed better.

📄 From the source: Migrating Trino itself was “easy” because it runs on the JVM; they switched to a compatible JDK (**AWS Corretto JDK 17**). The main caveat was **custom plugins**: their UDF plugin depended on a `hadoop-4MC` library that didn’t support `aarch64`, so they rebuilt it (using `cmake`).

📄 From the source: Strategy 2 was **auto-scaling**. Fixed-size clusters wasted money when load was uneven (for example, many ETL jobs run around midnight, creating a peak). They auto-scaled most clusters, but the policy differed by use case:
- **Ad-hoc**: scale on a fixed schedule (down at night and weekends).
- **ETL**: scale on CPU. If **P90 CPU > 90% for 3 minutes**, add **2** workers. If **P90 CPU < 60% for 2 minutes**, shut down **6** workers, “without killing any queries.”
- **A/B tests**: heavy workload for a couple hours daily. Start the cluster when data is ready, shut down when all analysis queries finish, controlled via Airflow tasks.
- **Backfill**: a separate cluster for heavy historical reruns (like rerunning a year of ETL). It auto-starts when needed so it doesn’t overload other clusters.

📄 From the source: Scaling introduced an AWS capacity problem. Their A/B test cluster needed to start a large number of big Graviton instances daily, and AWS sometimes couldn’t supply them. They improved availability by adjusting:
- **Availability Zone selection**: They tried mixed AZs, which helped capacity but added inter-AZ data transfer charges (**$0.01/GB**) that were too expensive due to high Trino worker-to-worker traffic. They migrated the whole cluster to **a single AZ** with the best availability, avoiding transfer charges.
- **Instance size**: In one AZ, `r6g.16xlarge` was more available than `r6g.12xlarge`, so they used the bigger size.
- **Instance type fallback**: If Graviton instances were unavailable, they fell back to Intel (`r6i`). Since `r6g` and `r6i` have similar CPU/memory/network characteristics, they could run both in the same cluster.

📄 From the source: Strategy 3 was optimizing **query efficiency**, especially repetitive ETL SQL.

📄 From the source: Their Hive tables are “almost all” partitioned by date. They emphasize adding appropriate conditions on the partition key (like `dt`) so Trino can avoid scanning unnecessary partitions.

📄 From the source: Quora built a tool to detect ETL queries that scan too many partitions by parsing the query execution plan produced by `EXPLAIN`. In the plan, `PARTITION_KEY` is marked under the `ScanProject` step. They use this tool to find under-optimized queries and confirm with owners whether scanning many partitions was intentional.

📄 From the source: They also used that tool to find a Trino **predicate pushdown** corner case: even when the correct condition on the partition key is specified, Trino might fail to push down the `WHERE` filter (for the Hive connector) and still do a full table scan.

📄 From the source: They show a production example (table A partitioned by `dt`). With a complicated `WHERE` condition, Trino scanned all dates instead of the **3 required** dates (`'2022-07-17'`, `'2022-07-18'`, `'2022-07-23'`). Rewriting the query to add an explicit `A.dt IN (...)` prevented the full scan.

### What they did about speed (performance predictability)

📄 From the source: They sometimes got complaints like: “Is Trino overloaded? This query is taking **> 40 min** whereas it usually takes **< 5 min**.” This kind of variance hurts developer velocity and frustrates users.

📄 From the source: In their experience, the culprit was often **slow Trino workers** that became slow after running for a long time.

📄 From the source: With Netdata, they observed common slow-worker symptoms:
1. More app open sockets than average.
2. Below-average CPU utilization.
3. Below-average load.

📄 From the source: In the Trino UI they could also see “execution progress skewness”: at the same stage, tasks on the slow worker took much longer and had much lower throughput (bytes/sec). The blog’s screenshot example describes one task taking **40 minutes** while most tasks took **3 minutes**.

📄 From the source: Trino’s design (using the whole cluster for each query) is a double-edged sword: a single slow worker can slow down the entire query, and if slow workers are common, almost all query runtimes increase substantially.

📄 From the source: Their mitigations:
- **Gracefully restart** worker nodes that have been running for more than **24 hours**. They rate-limit restarts to avoid suddenly losing too many workers. This reduced slow-worker complaints.
- Build a slow-worker **detector and alert** when a worker is a low CPU/load outlier, built on top of Netdata (which also monitors other services like Spark).

### What they did about reliability

📄 From the source: Some cost/performance tuning can hurt reliability. They stress being careful with config overrides and monitoring metrics.

📄 From the source: Reliability lesson 1: be careful when overwriting default Trino configs. They give one concrete example: increasing `query.min-expire-age` above the default can make the coordinator unhealthy.

📄 From the source: Quora set `query.min-expire-age` to a higher value “for a very long time,” but as usage increased, the coordinator couldn’t store query history in memory. The coordinator heap was exhausted and GC didn’t help.

📄 From the source: When the coordinator’s heap was exhausted, they observed:
- runnable drivers and worker parallelism dropping to **zero**
- GC pauses over **20 seconds** on the coordinator
- connection errors between workers and coordinator

📄 From the source: Their initial hypotheses were wrong: they suspected heavy queries, GC config issues, or per-query memory limits, so they tried reducing query memory limits, tweaking GC options, and killing long-running queries. None of those fixed it.

📄 From the source: After analyzing a heap dump and Trino source code, they found query history consumed lots of memory. In particular, some `INSERT` queries with many values in the SQL used more memory than other SQL types. Reducing `query.min-expire-age` fixed the issue.

📄 From the source: Reliability lesson 2: comprehensive monitoring. Quora built multiple monitoring components:
- Collect query information via Trino’s **EventListener** interface (user, SQL, query type, use case, completion event, etc). Log to **Kafka**, store in a Hive table for analysis. Also send near-real-time metrics (query count, elapsed time, CPU time) to **Graphite**, and build alerts on top.
- Periodically send **health check** queries using a dedicated **resource group** so they return quickly. Alert if health checks are slow or fail.
- Track worker uptime and alert if any worker runs over **36 hours** (to prevent performance degradation from long uptimes).
- Track Trino **JMX** metrics (GC pauses, heap usage) on each node; alert on long GC pauses or high heap use.

📄 From the source: In summary, Quora is very happy with Trino: easy to use, easy to operate, cost-efficient, and scalable. But operating at their scale required sustained work on autoscaling, tuning, worker health, query efficiency, and monitoring. They expect usage to keep growing, and they plan to keep scaling and adopting new Trino features.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Trino | An open-source distributed SQL engine (MPP) that runs one query across many machines. Quora uses it as a general-purpose SQL layer over their data lake. |
| Presto | The predecessor ecosystem of Trino. The blog references “Presto at Pinterest” as a similar “slow worker” story. |
| MPP (Massively Parallel Processing) | A query execution model where a query is split into many tasks that run in parallel across workers, then merged. |
| Coordinator | The Trino node that parses/plans queries and schedules tasks on workers, and merges results. |
| Worker | A Trino node that executes query tasks (scan, filter, join, aggregate) on splits of data. |
| Hive Metastore | A metadata service storing table schemas, partition info, and file locations for Hive-style tables. |
| Hive table | A table defined by metadata in the metastore whose data lives as files (e.g., Parquet) in S3/HDFS with a partition directory layout. |
| HDFS | A distributed filesystem; Quora historically had data in HDFS as well as S3. |
| Amazon S3 | Object storage where Quora stores Hive table files and partitions. |
| Trino Hive connector | Trino’s connector that reads Hive-style tables (schemas/partitions from metastore, data from S3/HDFS). |
| Superset | A BI/dashboard tool used for interactive Trino queries. |
| Jupyter Notebooks | Notebook environment used by data scientists for interactive analysis against Trino. |
| ETL | Batch jobs that transform raw data into modeled/warehouse tables (in Quora’s case, stored in S3). |
| Airflow | Scheduler/orchestrator used to run and manage ETL jobs and, at Quora, to start/stop the A/B test cluster. |
| A/B testing framework | System that computes hundreds of experiment metrics daily, migrated from Redshift to Trino at Quora. |
| Amazon Redshift | A managed data warehouse previously used by Quora’s experimentation framework. |
| Time series dashboard | A Quora internal tool computing time series from tables, caching results for speed. |
| Backfill | Re-running ETL historically (e.g., a year) to recompute corrected data. |
| Cluster-per-use-case | Quora’s architecture: one Trino cluster dedicated to each major workload type. |
| Graviton | AWS Arm-based CPUs; Quora migrated Trino clusters to Graviton for better price/perf. |
| `r6g` / `r6i` | AWS EC2 instance families: `r6g` is Graviton (Arm), `r6i` is Intel. Quora uses `r6i` as a fallback when capacity is constrained. |
| Reserved pricing | AWS pricing model; Quora’s “24% cheaper” comparison is for reserved pricing between `r6g` and `r6i`. |
| JVM | The Java Virtual Machine. Trino runs on the JVM, which helped portability across CPU architectures. |
| AWS Corretto JDK 17 | A JDK distribution Quora used to run Trino on Graviton. |
| `aarch64` | The 64-bit Arm CPU architecture. A custom library in Quora’s Trino plugin did not support it initially. |
| Trino plugin | Custom code extending Trino (e.g., for UDFs). Plugins can create portability issues when changing CPU/OS. |
| UDF (User Defined Function) | Custom functions used in SQL queries; at Quora these were supported via a plugin. |
| `hadoop-4MC` | A library referenced by the blog as part of Quora’s UDF plugin dependency chain that lacked `aarch64` support. |
| `cmake` | Build system used to rebuild binaries for Arm compatibility. |
| Auto-scaling | Dynamically adding/removing worker nodes so capacity follows demand instead of staying fixed. |
| P90 CPU | The 90th percentile CPU utilization across nodes (or over time), used as a scaling signal for ETL cluster. |
| Availability Zone (AZ) | A distinct datacenter zone within an AWS region. Mixing AZs can improve capacity but adds network costs. |
| Inter-AZ data transfer charge | The blog cites **$0.01/GB** between AZs, which matters for Trino’s large shuffle traffic. |
| Partition key | A column (like `dt`) used to partition tables into directory slices so queries can skip irrelevant data. |
| Partition pruning | The planner’s ability to skip partitions entirely when filters restrict the partition key. |
| Predicate pushdown | Executing parts of `WHERE` filtering as early as possible (at scan time) to reduce data read/processed. |
| `EXPLAIN` | A SQL feature that returns the planned execution plan; Quora parses plans to detect full table scans. |
| `ScanProject` | An operator in Trino’s plan tree where the blog says `PARTITION_KEY` was visible for their detection tool. |
| Trino UI | Web UI showing query stages, tasks, and per-worker throughput (used to see progress skewness). |
| Execution progress skewness | A pattern where one worker’s tasks lag far behind peers, stretching end-to-end runtime. |
| Netdata | Real-time monitoring tool Quora used to spot slow-worker symptoms (sockets, CPU, load outliers). |
| Open sockets | A symptom they saw on slow workers; often correlates with resource leaks or stuck connections. |
| `query.min-expire-age` | Trino config affecting how long query history is retained; setting it too high can bloat memory. |
| Query history | Coordinator-maintained in-memory history of recent queries and their details, which can grow large. |
| Heap dump | JVM snapshot of memory used to diagnose OOM-like problems; Quora used it on the coordinator. |
| GC (Garbage Collection) | JVM memory reclamation; Quora observed >20s GC pauses when the coordinator heap was exhausted. |
| Runnable drivers / worker parallelism | Internal Trino execution concurrency; dropping to zero indicates a severely unhealthy coordinator. |
| Connection errors | Worker-to-coordinator errors observed during coordinator memory exhaustion episodes. |
| JMX | Java management interface exposing JVM and application metrics, used to monitor heap/GC. |
| EventListener (Trino) | Interface that receives query lifecycle events; Quora uses it for logging and metrics. |
| Kafka | Log/event streaming system where Quora logs query events for later analysis. |
| Graphite | Time-series metrics system Quora uses for query metrics and alerting. |
| Resource group | Trino mechanism for workload management; Quora uses a dedicated group for health checks. |
| Health check query | A periodic query used as a synthetic probe of cluster health and responsiveness. |

## TL;DR (5 bullets max)

- **Quora runs Trino as a “SQL layer” over Hive tables in S3**, with metadata in Hive Metastore and one Trino cluster per major workload (ad-hoc, ETL, A/B tests, dashboards/backfills).
- **Cost control came from price/perf and elasticity**: migrating to Graviton (24% cheaper reserved pricing) + per-workload autoscaling policies.
- **A hidden cost/risk at scale is AWS capacity and network pricing**: multi-AZ clusters can fix instance availability but can be prohibitively expensive for Trino due to shuffle traffic ($0.01/GB).
- **Performance pain often looked like “slow workers”**: one degraded worker can stretch many queries; Quora mitigated via restarts after 24h and monitoring outliers.
- **Reliability regressions can come from “innocent” config changes**: increasing `query.min-expire-age` bloated coordinator query history, caused heap exhaustion and >20s GC pauses, fixed by lowering it and adding monitoring.

## 1. Prerequisites — concepts you need first

### 1.1 What Trino is (MPP query engine)

**What it is:** Trino is a distributed SQL engine. One query is split into many tasks and run across many **workers**, coordinated by one **coordinator**.

**Why it matters here:** Almost every Quora problem in the post (cost, slow workers, coordinator OOM) comes from this “one query uses the whole cluster” design.

**How it works (tiny example):** Suppose a table has 1,000 Parquet files. Trino can assign ~1,000 scan tasks across 200 workers. Each worker reads a slice, filters/aggregates locally, and ships partial results back to the coordinator to merge.

### 1.2 Hive tables on S3 (data lake pattern)

**What it is:** A “Hive table” is typically just a set of files in object storage (S3) plus metadata (schema, partitions, file locations) in a metastore.

**Why it matters here:** Quora avoids data movement: Trino reads S3 files directly using Hive metadata, so Trino becomes a general query engine for many workloads.

**How it works (tiny example):** A partitioned table might live like:

```
s3://warehouse/events/dt=2022-07-17/part-000.parquet
s3://warehouse/events/dt=2022-07-18/part-001.parquet
...
```

The metastore maps `events` to that S3 prefix and enumerates partitions.

### 1.3 Partitioning + partition pruning (why `dt` filters matter)

**What it is:** Partitioning splits a table into directory “chunks” by a key like date. Partition pruning means the engine skips whole partitions based on `WHERE dt = ...`.

**Why it matters here:** Quora’s biggest recurring workload is ETL. A missing/ineffective `dt` filter turns a daily job into a full-table scan, wasting a lot of money.

**How it works (tiny example):** If a table has 365 daily partitions and your query is for 3 days, pruning reduces S3 reads by ~\(365/3 \approx 122\times\) (💭 assuming partitions are roughly equal size).

### 1.4 Predicate pushdown (why some filters still scan everything)

**What it is:** Predicate pushdown means pushing filters “down” into the scan so fewer rows are read/decoded/shuffled.

**Why it matters here:** The blog’s corner case is: even with the “right” condition written, Trino sometimes fails to push down a partition-key filter, scanning all partitions.

**How it works (tiny example):** If your filter is written in a complex boolean shape, the optimizer might not extract a clean constraint like `dt IN (...)`. Adding an explicit `dt IN (...)` gives the optimizer a simple constraint to act on.

### 1.5 Autoscaling policies (schedule vs metrics vs workflow-driven)

**What it is:** Autoscaling is deciding when to add/remove workers based on signals: time schedule, CPU metrics, or job/workflow state.

**Why it matters here:** Quora uses different policies per workload because interactive users want fast responses, ETL wants throughput efficiency, and A/B tests are a daily “batch window”.

**How it works (tiny example):** A CPU-driven rule might say “if P90 CPU > 90% for 3 minutes, add 2 workers.” This avoids flapping from a 10-second spike.

### 1.6 JVM heap + GC pauses (why the coordinator can ‘freeze’)

**What it is:** JVM heap is memory for objects. If live objects grow near heap size, GC runs frequently and can pause the process.

**Why it matters here:** Quora’s reliability incident was “coordinator heap exhausted.” In JVM systems, that often appears as long GC pauses and cascading timeouts.

**How it works (tiny example):** If query history stores lots of large strings (SQL text, plans, stats), the live set grows. Once the live set approaches heap size, GC can’t reclaim enough and pauses get longer, eventually causing request failures.

## 2. The problem

📄 From the source: Quora needed a SQL engine that could query data already stored across Hive Metastore + S3 + HDFS, without moving it, and that was fast and stable for many internal stakeholders.

**Functional requirements (implied by the post):**
- Support interactive SQL from BI + notebooks (fast enough for iteration).
- Support scheduled ETL (throughput and predictable completion).
- Support A/B metrics computation at scale (heavy daily batch).
- Support dashboards/time series (fresh daily aggregates + caching).

**Non-functional requirements (explicit + implied):**
- **Cost efficiency** at “hundreds of instances” scale.
- **Predictable performance** (avoid 5 min → 40+ min swings).
- **Reliability** (avoid coordinator instability, avoid cluster-wide slowdowns).
- **Operational agility** (easy cluster management and scaling).

📄 From the source: As usage scaled, they hit three “classes” of issues:
- **Cost**: fixed-size clusters waste money during low load; wrong architecture choices (multi-AZ) can add huge network bills.
- **Speed**: “slow workers” degrade whole-cluster performance and cause massive variance.
- **Reliability**: tuning knobs can destabilize the coordinator; lack of monitoring hides issues until users complain.

## 3. The solution at a glance

```mermaid
flowchart LR
  subgraph Clients["Query clients"]
    S["Superset (BI)"]
    J["Jupyter / Python shells"]
    A["Airflow (ETL scheduler)"]
    TS["In-house time series tool"]
    AB["A/B testing jobs"]
  end

  subgraph Tr["Trino clusters (one per major use case)"]
    C1["Ad-hoc interactive cluster"]
    C2["ETL cluster"]
    C3["A/B test cluster"]
    C4["Backfill cluster"]
    C5["Time-series cluster"]
  end

  HM["Hive Metastore (schemas, partitions)"]
  DL["S3 data lake (Hive tables)"]

  S --> C1
  J --> C1
  A --> C2
  AB --> C3
  TS --> C5

  C1 --> HM
  C2 --> HM
  C3 --> HM
  C4 --> HM
  C5 --> HM

  C1 --> DL
  C2 --> DL
  C3 --> DL
  C4 --> DL
  C5 --> DL
```

In simple terms: Quora runs multiple Trino clusters over the same Hive-on-S3 data lake, and then focuses on (a) lowering \( \$/query \) with Graviton + autoscaling + query efficiency, (b) stabilizing runtime by detecting/mitigating slow workers, and (c) preventing reliability regressions with careful config management and deep monitoring.

## 4. How it works — step by step

We’ll use one running example that matches Quora’s workloads: a daily ETL job writes an aggregated table, then a data scientist queries the last 3 days in Superset for a dashboard, and the cluster logs/monitors what happened.

### Running example data (concrete)

💭 Assumption / hypothetical: You have an events table partitioned by date:
- Table: `events`
- Partition key: `dt` (date)
- Query window: 3 specific days (`2022-07-17`, `2022-07-18`, `2022-07-23`)

Example query (dashboard slice):

```sql
SELECT dt, COUNT(*) AS n_events
FROM hive.warehouse.events
WHERE dt IN (DATE '2022-07-17', DATE '2022-07-18', DATE '2022-07-23')
GROUP BY 1
ORDER BY 1;
```

### Numbered flow (what happens at runtime)

1. **Superset (or a notebook) submits SQL** to the appropriate Trino cluster (ad-hoc for interactive, ETL for scheduled batch).
2. **Trino coordinator parses SQL** and creates a distributed plan (stages and tasks).
3. **Coordinator asks Hive Metastore** for the table schema and partitions matching the filter (`dt IN (...)`).
4. **Coordinator schedules tasks** on workers. Each task scans one or more file “splits” in the matching partitions.
5. **Workers read S3 objects** for only the selected partitions, decode file formats, and compute partial aggregates.
6. **Workers exchange data (shuffle)** for joins/aggregations if needed. (This is why multi-AZ can get expensive: worker-to-worker traffic can be huge.)
7. **Coordinator merges partial results** and streams them back to Superset/notebook.
8. **EventListener emits query events** (user, SQL, timing, use case) into Kafka for later analysis.
9. **Metrics are emitted** (query counts, elapsed time, CPU time) to Graphite for dashboards/alerts.
10. **Health checks run continuously** using a dedicated resource group, providing a fast signal when the cluster is unhealthy or overloaded.

### Sequence diagram (interactive query + monitoring)

```mermaid
sequenceDiagram
  participant DS as Data scientist
  participant BI as Superset
  participant CO as Trino coordinator
  participant WK as Trino workers
  participant HM as Hive Metastore
  participant S3 as S3 data lake
  participant KF as Kafka
  participant GR as Graphite

  DS->>BI: Run SQL (dt IN 3 days)
  BI->>CO: Submit query
  CO->>HM: Get table schema + matching partitions
  HM-->>CO: Partition + location metadata
  CO->>WK: Schedule tasks for splits
  WK->>S3: Read partition files
  S3-->>WK: Data pages
  WK-->>CO: Partial results
  CO-->>BI: Final rows
  BI-->>DS: Render chart/table

  CO->>KF: Emit query lifecycle events
  CO->>GR: Emit query metrics (latency, CPU time)
```

## 5. Deep dive — internals

### 5.1 Data layout: Hive tables in S3 + Hive Metastore

In simple terms: Trino doesn’t “own” the data. It reads files in S3 and asks the metastore how those files map to tables and partitions.

What’s stored where:
- **Hive Metastore**: table schema, partition keys, and for each partition the S3/HDFS locations.
- **S3**: the actual table data files (often Parquet/ORC), physically grouped by partition directories.

Worked example (partition directories):

```
s3://warehouse/tableA/dt=2022-07-17/...
s3://warehouse/tableA/dt=2022-07-18/...
s3://warehouse/tableA/dt=2022-07-23/...
```

🧠 Engineering knowledge: For engines like Trino, partition pruning happens before scanning. If the coordinator can infer “only these partitions”, it doesn’t even generate scan tasks for other directories.

### 5.2 Why Quora uses separate clusters per workload

In simple terms: Different workloads want different “cluster shapes” (latency vs throughput vs batch windows), so Quora isolates them with separate clusters and scaling rules.

📄 From the source: Quora runs one dedicated cluster per use case and built CLI tooling to create/scale clusters quickly.

One reason this helps (🧠 engineering knowledge):
- **Noisy neighbor isolation**: heavy A/B jobs won’t starve interactive notebooks.
- **Different autoscaling**: scheduled scale-down for ad-hoc, CPU-driven for ETL, job-driven for A/B tests.
- **Different risk profiles**: backfills can be allowed to run “aggressively” without hurting others.

Recreated “use cases → clusters” view (based on Fig. 2):

```mermaid
flowchart TD
  U1["Ad-hoc interactive queries"] --> C1["Ad-hoc Trino cluster"]
  U2["ETL (Airflow) batch jobs"] --> C2["ETL Trino cluster"]
  U3["A/B testing analytics (daily heavy)"] --> C3["A/B test Trino cluster"]
  U4["Time series dashboards"] --> C4["Time-series Trino cluster"]
  U5["Large backfills (on demand)"] --> C5["Backfill Trino cluster"]
```

### 5.3 Cost strategy: migrate to Graviton (Arm) safely

In simple terms: Quora reduced \( \$/compute \) by moving to cheaper/faster CPUs, but had to validate all native dependencies used by custom plugins.

📄 From the source: Quora migrated Intel/AMD clusters to Graviton in Aug 2020. They cite **24% cheaper** reserved pricing for `r6g` vs `r6i`.

📄 From the source: Trino migration was straightforward because the JVM is portable. They switched to **AWS Corretto JDK 17**.

📄 From the source: The hard part was plugin compatibility. Their UDF plugin depended on `hadoop-4MC`, which didn’t support `aarch64`, so they rebuilt binaries (using `cmake`).

🧠 Engineering knowledge: Portability checklist for “move JVM service to Arm” usually includes:
- JDK availability (OK here).
- Any JNI/native libraries (the risky part).
- Container base images / AMIs (if used).
- Performance regressions due to CPU microarchitecture differences (benchmark critical paths).

Recreated migration “shape” (what had to change, based on the blog text):

```mermaid
flowchart TD
  Old["Old EC2 fleet (Intel/AMD)"] --> Run["Run Trino on JVM"]
  Run --> JDK["Switch to Arm-compatible JDK (Corretto 17)"]
  Run --> Plug["Check custom Trino plugins"]
  Plug -->|"- JNI/native deps? (hadoop-4MC)"| Rebuild["Rebuild binaries for aarch64 (cmake)"]
  JDK --> New["New EC2 fleet (Graviton r6g)"]
  Rebuild --> New
```

💭 Assumption / hypothetical (quick sizing sanity check): if a plugin includes a single native library and it’s missing Arm builds, the migration’s critical path becomes “produce Arm binaries + run integration tests”, even if the main service (Trino) is portable.

### 5.4 Cost strategy: autoscaling per workload (and why signals matter)

In simple terms: Quora reduced idle compute by scaling clusters differently depending on workload behavior.

📄 From the source: They first ran a fixed number of instances per day, which wasted money during off-peak hours.

Autoscaling policies described (re-stated with intent):
- **Ad-hoc** (schedule-driven): predictable human usage patterns → schedule-based scaling is simple and stable.
- **ETL** (metric-driven): throughput workloads vary with job load → CPU-based scaling reacts to demand.
- **A/B tests** (workflow-driven): known daily “batch window” → start/stop via Airflow tasks to avoid paying outside the window.
- **Backfills** (event-driven): rare but huge jobs → isolate them in a separate cluster and only start when needed.

Worked example (ETL rule interpretation):
- Add workers slowly to avoid overreaction: **+2 workers** after **3 minutes** above threshold.
- Remove workers aggressively to reduce idle time: **-6 workers** after **2 minutes** below threshold, but “without killing queries.”

🧠 Engineering knowledge: “Scale down without killing queries” usually implies draining nodes:
- stop assigning new tasks to a worker
- wait until active tasks complete (or move only if engine supports it)
- then terminate the instance

### 5.5 Capacity and availability: why Quora avoided multi-AZ clusters

In simple terms: Spreading across AZs improves instance availability, but Trino’s worker-to-worker traffic can make inter-AZ network charges enormous.

📄 From the source: Quora hit AWS instance availability issues when starting a big Graviton A/B test cluster daily.

📄 From the source: They tried mixed-AZ clusters, but inter-AZ data transfer charges (**$0.01/GB**) were too expensive due to high data transferred between workers.

So they:
- migrated the whole cluster to **one AZ** with the best availability
- sometimes used **bigger sizes** (`r6g.16xlarge` instead of `r6g.12xlarge`)
- used **mixed instance types** as a fallback (Graviton + Intel `r6i` together)

Recreated “why multi-AZ got expensive” picture:

```mermaid
flowchart LR
  subgraph AZ1["AZ A"]
    W1["Worker group A"]
  end
  subgraph AZ2["AZ B"]
    W2["Worker group B"]
  end
  W1 <-->|"shuffle, $0.01/GB"| W2
```

Worked example (💭 to internalize the $0.01/GB): if a daily job shuffles 10 TB across AZs,
- 10 TB ≈ 10,000 GB
- inter-AZ cost ≈ \(10{,}000 \times 0.01 = \$100\) per day
- ≈ $3,000/month for that one job stream

At Quora’s scale (multiple clusters, heavy A/B workloads), it’s plausible this dominates the savings from better instance availability.

🧠 Engineering knowledge: In distributed SQL engines, network is often the bottleneck:
- joins/aggregations can shuffle huge intermediate datasets
- even “just scanning S3” often creates parallel streams that saturate NICs

That makes network pricing and topology part of the cost model, not an afterthought.

### 5.6 Query efficiency: partition filters + predicate pushdown corner cases

In simple terms: The cheapest query is the one that reads the least data. For Hive-on-S3, that means “read the fewest partitions and the fewest bytes within each partition.”

📄 From the source: Quora partitions almost all Hive tables by date and emphasizes adding partition key conditions.

#### 5.6.1 Detecting wasteful ETL queries via plan parsing

In simple terms: Quora built a static analyzer for ETL queries by looking at `EXPLAIN` plans, then reviewing suspect queries with their owners.

📄 From the source: Their tool parses the execution plan produced by `EXPLAIN SQL statement`. It looks for `PARTITION_KEY` under the `ScanProject` step to infer how many partitions are being scanned.

💭 Assumption / hypothetical: A simplified plan snippet might look like:

```
ScanProject[table = tableA, PARTITION_KEY = dt]
  filterPredicate = (dt = DATE '2022-07-17' AND ...) OR ...
```

The tool’s goal is: “did the plan constrain `dt` to a small set, or are we scanning everything?”

#### 5.6.2 The corner case and the fix (`dt IN (...)`)

In simple terms: Some boolean expressions make it hard for the optimizer to extract a clean partition constraint. Adding an explicit `IN` clause makes the constraint obvious.

📄 From the source: With the original condition, Trino scanned all partitions instead of only **3** dates. They fixed it by adding `WHERE A.dt IN (...) AND (...)`.

Recreated sketch of the pattern (not the exact SQL formatting):

```sql
-- Bad (from the blog’s described behavior): complex boolean, dt constraints
-- are present but not extracted as a clean partition constraint.
WHERE
  (A.dt = DATE '2022-07-17' AND A."time" >= B.time - 604800000000)
  OR (A.dt = DATE '2022-07-18' AND A."time" < 1658188800000000)
  OR (A.dt = DATE '2022-07-23');

-- Better (blog’s fix): explicit dt IN plus the original logic.
WHERE
  A.dt IN (DATE '2022-07-17', DATE '2022-07-18', DATE '2022-07-23')
  AND (
    (A.dt = DATE '2022-07-17' AND A."time" >= B.time - 604800000000)
    OR (A.dt = DATE '2022-07-18' AND A."time" < 1658188800000000)
    OR (A.dt = DATE '2022-07-23')
  );
```

🧠 Engineering knowledge: Even if the second query looks redundant, it can be cheaper because:
- partition pruning uses the simple `dt IN (...)` constraint
- the engine scans only 3 partitions, then applies the more complex row-level logic within those partitions

### 5.7 Performance predictability: slow workers and progress skewness

In simple terms: If one worker is “sick”, a distributed query often finishes when the slowest worker finishes. So one slow worker can stretch everyone’s runtime.

📄 From the source: Quora observed slow workers more often as uptime increased.

#### 5.7.1 Symptoms and detection signals

In simple terms: Quora used both OS-level signals and query-level signals to detect slow workers.

📄 From the source: Netdata symptoms included:
- more open sockets than average
- lower CPU utilization than average
- lower load than average

📄 From the source: Trino UI symptom: progress skewness, where some tasks take far longer and have much lower throughput (bytes/sec). Their example mentions a task running **40 minutes** while most were **3 minutes**.

🧠 Engineering knowledge: These symptoms fit several root causes:
- resource leak (file descriptors/sockets)
- stuck network connections
- JVM-level degradation (fragmentation, GC pressure)
- noisy neighbor on the host, or throttling

The blog doesn’t claim a root cause; it focuses on mitigation.

#### 5.7.2 Mitigation: restart + alert

In simple terms: Quora traded a small amount of controlled churn (restarts) for a big reduction in uncontrolled slowdowns.

📄 From the source: They gracefully restart workers that have been running > **24 hours**, rate-limited so cluster capacity doesn’t drop drastically.

📄 From the source: They also built an alerting detector for low CPU/load outliers, built on Netdata.

### 5.8 Reliability: coordinator memory blow-ups from query history

In simple terms: The coordinator is a single control-plane process. If it becomes memory-bound or GC-bound, the whole cluster can look “down” even if workers are fine.

📄 From the source: Increasing `query.min-expire-age` (keeping query history longer) made the coordinator unhealthy at higher scale.

Recreated failure chain (what “query history → heap exhaustion” looks like operationally):

```mermaid
flowchart TD
  Q["More queries per day"] --> H["More query history retained (min-expire-age high)"]
  H --> Heap["Coordinator heap fills up"]
  Heap --> GC["Long GC pauses"]
  GC --> Un["Coordinator becomes unresponsive"]
  Un --> Sym["Drivers/parallelism drop, connection errors"]
```

Worked example (💭 to build intuition, not from the blog): if Quora runs 5,000 queries/hour on a cluster and retains 12 hours of history, that’s 60,000 queries. If the retained metadata averages just 40 KB/query (SQL text, stats, UI details), that’s:

\[
60{,}000 \times 40\text{ KB} \approx 2.4\text{ GB}
\]

In a JVM process, 2.4 GB of “live” objects can easily translate to much more heap pressure due to object overhead and fragmentation, which matches the blog’s observation that GC “couldn’t help” once the coordinator was saturated.

#### 5.8.1 What they observed during the incident

📄 From the source: When coordinator heap was exhausted:
- runnable drivers and worker parallelism dropped to **zero**
- GC pauses exceeded **20 seconds**
- worker↔coordinator connection errors occurred

🧠 Engineering knowledge: This is consistent with “stop-the-world” GC pauses or a coordinator spending most time in GC, making it unable to schedule or communicate.

#### 5.8.2 Why their initial fixes didn’t work

In simple terms: They tried to treat it like a “bad query” or “bad GC tuning” problem, but the real issue was “too much coordinator state retained.”

📄 From the source: They tried:
- lowering per-query memory limits
- tweaking GC options
- killing long-running queries

None helped.

📄 From the source: Heap dump + Trino source code analysis showed query history was consuming lots of memory, and `INSERT` statements with many inline values were especially heavy.

Fix:

📄 From the source: Lowering `query.min-expire-age` solved the issue.

💭 Assumption / hypothetical: Why “INSERT with many VALUES” is heavy
- Storing the original SQL string can be large.
- The engine may store a parsed/expanded AST or additional details for history/UI.
- Keeping that history for too long multiplies the memory footprint by “queries per time window”.

### 5.9 Comprehensive monitoring: event logs, metrics, health checks, and JMX

In simple terms: Quora built both “forensics” (logs you can query later) and “real-time” (metrics + alerts) to catch issues before users complain.

📄 From the source: Monitoring components included:

```mermaid
flowchart LR
  CO["Trino (EventListener + metrics)"] --> KF["Kafka (query events)"]
  KF --> HT["Hive table (query logs for analysis)"]
  CO --> GR["Graphite (time series metrics + alerts)"]
  HC["Health check runner"] -->|"queries (resource group)"| CO
  JX["JMX scraper"] --> CO
  JX --> GR
```

📄 From the source: Their event logging captures user, SQL, query type, use case, completion event, etc.

📄 From the source: Health checks run in a dedicated resource group so results “usually return right away.” Alert if checks are slow or fail.

📄 From the source: They alert on worker uptime > **36 hours**, and monitor GC pauses and heap usage via JMX.

🧠 Engineering knowledge: This design creates a good feedback loop:
- event logs let you answer “what queries caused pain and why?”
- metrics let you answer “is the cluster healthy right now?”
- health checks give a user-experience proxy, not just CPU metrics

## 6. Scaling & performance math

This section uses small back-of-envelope math. Any numbers not in the blog are clearly marked as 💭.

### 6.1 Price/perf win from Graviton (24% cheaper)

📄 From the source: Graviton was **24% cheaper** than Intel (reserved pricing `r6g` vs `r6i`).

💭 Assumption / hypothetical: If a fixed-capacity cluster costs $100,000/month on `r6i`, moving to `r6g` at 24% lower reserved pricing saves:

\[
100{,}000 \times 0.24 = 24{,}000 \text{ dollars per month}
\]

So cost becomes ~$76,000/month, before any efficiency gains from better performance.

### 6.2 The hidden bill: inter-AZ data transfer at $0.01/GB

📄 From the source: Inter-AZ transfer cost is **$0.01/GB**, and Trino can transfer “high volume of data” between workers.

💭 Assumption / hypothetical: Suppose a big daily A/B job shuffles 50 TB between workers:
- 50 TB = 50,000 GB (approx)
- Cost/day = \(50{,}000 \times 0.01 = \$500\)
- Cost/month = \(500 \times 30 = \$15{,}000\)

That’s for one workload. If multiple clusters do similar shuffles, multi-AZ can quickly dominate your compute savings.

### 6.3 Autoscaling: why thresholds are asymmetric (+2, -6)

📄 From the source: ETL scaling rules: add **2 workers** if P90 CPU > 90% for 3 minutes; remove **6 workers** if P90 CPU < 60% for 2 minutes.

🧠 Engineering knowledge: This asymmetry is a pragmatic hack:
- scaling up too aggressively can over-provision (wasting cost) and cause flapping
- scaling down aggressively reduces idle cost, but requires draining so you don’t kill queries

💭 Assumption / hypothetical: If each worker costs $x/hour, removing 6 workers 4 hours earlier saves \(24x\) dollars for that day.

### 6.4 Slow worker amplification: why one node hurts “everyone”

📄 From the source: Quora’s complaint pattern was a query taking >40 min vs <5 min; and UI skewness where one task took 40 min while most took 3 min.

🧠 Engineering knowledge: In many distributed plans, the stage completion time is roughly:

\[
T_{stage} \approx \max(T_1, T_2, ..., T_N)
\]

If one worker is 10× slower for its tasks, the whole stage time can jump near 10× even if other workers are fine.

This is why “restart after 24h” can produce a big UX improvement even without root-cause elimination.

## 7. Design decisions & alternatives

### 7.1 One cluster per workload vs one shared cluster

📄 From the source: Quora chose one cluster per major use case.

Comparison (🧠 engineering knowledge):

| Option | Pros | Cons | When to choose |
|---|---|---|---|
| Cluster-per-workload (Quora) | Strong isolation, tailored autoscaling, clearer cost attribution | More ops surface area, duplicated coordination/monitoring | When workloads differ sharply (interactive vs batch) and you can afford the operational overhead |
| One big shared cluster with resource groups | Less ops overhead, better pooling | Noisy neighbor risk, more complex capacity planning and fairness | When you have strong workload management and similar SLOs across teams |

### 7.2 Single-AZ vs multi-AZ Trino clusters

📄 From the source: Quora moved to a single AZ to avoid $0.01/GB cross-AZ transfer charges.

| Option | Pros | Cons | When to choose |
|---|---|---|---|
| Single AZ | Lower network cost, lower latency | Lower fault tolerance (AZ outage), capacity constraints can be worse | When shuffle traffic is huge and network cost dominates |
| Multi AZ | Better availability and resilience | Higher network cost, higher latencies | When queries are less shuffle-heavy or resilience requirements are strict |

### 7.3 Graviton-first with Intel fallback vs strict homogeneity

📄 From the source: Quora used Intel fallback (`r6i`) if Graviton capacity was insufficient.

| Option | Pros | Cons | When to choose |
|---|---|---|---|
| Mixed instance types | Higher probability of acquiring capacity | Heterogeneous perf can reintroduce skew, more complicated tuning | When capacity is the bottleneck and you can tolerate some heterogeneity |
| Homogeneous fleet | Predictable perf and tuning | More likely to hit AWS capacity limits | When performance consistency matters more than “always start” |

### 7.4 Trino vs Redshift (as implied by the A/B migration)

📄 From the source: Quora migrated A/B testing from Redshift to Trino.

🧠 Engineering knowledge: Typical tradeoffs:
- Trino excels at querying data in-place in a data lake and federating across sources.
- Redshift is a tightly integrated warehouse with its own storage/compute model.

Choosing between them often comes down to:
- where your source-of-truth data lives (lake vs warehouse)
- concurrency + latency requirements
- operational model (managed warehouse vs OSS engine + your ops)

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Worker becomes “slow” after long uptime | Netdata outliers (low CPU/load, high sockets), Trino UI skewness | Many queries slow down dramatically | Graceful restart of workers >24h, rate-limited | Continuous monitoring + automated restarts; keep Trino upgraded (blog comment suggests upgrades reduced frequency) |
| AWS capacity shortage for large cluster scale-up | Scale-up fails, instances not provisioned | A/B jobs miss their window or run late | Change AZ, change size, allow fallback instance type | Pre-select best AZ, diversify instance sizes/types, plan capacity early |
| Multi-AZ cluster causes huge bills | Cloud cost alerts, unexpectedly high data transfer | Cost blow-up even if queries succeed | Move to single AZ | Understand shuffle-heavy workloads; treat network pricing as first-class |
| Coordinator heap exhaustion from query history | JMX heap usage high, GC pauses, query failures; observed >20s GC pauses | Cluster appears unhealthy, drivers/parallelism drop to 0, connection errors | Lower `query.min-expire-age`, restart coordinator if needed | Avoid risky config overrides; monitor coordinator heap/GC; load test config changes |
| Under-optimized ETL query scans too many partitions | Plan parsing tool flags partition scans; high scan bytes | Longer runtimes and higher S3 + compute cost | Rewrite SQL to include partition key constraints (e.g., `dt IN (...)`) | Education + automated linting of recurring ETL SQL; plan-based detectors |
| Health checks slow/fail | Synthetic probes in dedicated resource group | Early indicator that users will experience slowness | Page on-call; scale up or mitigate | Keep health checks lightweight; isolate them so they run even under load |

## 9. Critical evaluation

**Strengths of Quora’s approach (📄 + 🧠):**
- Clear isolation by workload lets them apply the right scaling/operational playbook per cluster.
- They explicitly manage **cloud constraints** (AZ capacity, transfer costs) instead of assuming compute is the only cost dimension.
- They built **plan-based query efficiency tooling**, which scales better than ad-hoc “optimize when someone complains.”
- Their monitoring design covers logs, metrics, health probes, and JMX—good coverage for both debugging and alerting.

**Weaknesses / hidden assumptions:**
- Restarting workers every 24h mitigates symptoms, but doesn’t prove the root cause is gone. If it’s a resource leak, the best fix is still “find and patch the leak.”
- Single-AZ clusters reduce network cost but increase blast radius for AZ outages. The blog doesn’t discuss disaster recovery for that choice.
- Mixed instance types (Graviton + Intel) can reintroduce performance skew if per-node throughput differs meaningfully, which may fight their “slow worker” problem.

**Improvements you could explore (💭):**
- Automated quarantine: auto-remove a suspected slow worker from scheduling before restarting it.
- “Canary config rollout”: apply risky Trino config changes to one small cluster first, validate with synthetic + real workloads.
- More explicit SLOs per cluster (p95 query latency for interactive, completion deadlines for ETL, daily batch window for A/B).

## 10. Interview angle (Staff / Principal)

### How to present this design in an interview

Frame it as a “data platform reliability + cost” story:
- Start from requirements: one SQL layer over a lake, serving interactive + batch + experimentation.
- Show the architecture: Trino over Hive-on-S3, with separate clusters per workload.
- Walk through the three scaling problems: cost (idle + price/perf), speed (slow worker amplification), reliability (coordinator memory pressure).
- Show the fixes: autoscaling policies, Graviton migration, query efficiency tooling, slow-worker mitigation, monitoring, config discipline.

### Follow-up questions (with model answers)

**Q1: Why can one slow worker inflate query time so much in Trino?**

Answer: Many distributed stages finish at the speed of the slowest task. If tasks are roughly balanced, one degraded worker can lag, and the stage completion time becomes the max of all tasks. That makes variance huge, even if average worker performance is fine.

**Q2: How would you detect “under-optimized ETL queries” automatically?**

Answer: Start with plan-based heuristics like Quora: run `EXPLAIN`, extract partition constraints, estimate partitions scanned, and alert on scans above a threshold. Add exceptions/allowlists for known “full backfill” queries, and route findings to owners.

**Q3: Why did increasing `query.min-expire-age` hurt reliability?**

Answer: It retains more query history in memory on the coordinator. As query volume grows, the retained in-memory structures (SQL strings, stats, possibly ASTs) grow until the heap is saturated. At that point GC pauses spike and the coordinator becomes unresponsive.

**Q4: What’s the tradeoff in moving a Trino cluster to a single AZ?**

Answer: You reduce inter-AZ network cost and potentially latency, which is huge for shuffle-heavy engines. But you increase correlated failure risk: an AZ outage can take down the cluster. You need a story for failover (standby cluster in another AZ/region, or ability to recreate quickly).

**Q5: Why not run everything in one big cluster with resource groups?**

Answer: It can work, but workload isolation is harder: a heavy A/B run can harm interactive users unless you carefully configure queues, priorities, and caps. Separate clusters simplify reasoning and cost attribution, at the cost of more ops.

**Q6: How would you roll out risky Trino config changes safely?**

Answer: Treat it like a production change: test in staging with representative workloads, canary on a small cluster, monitor coordinator heap/GC and query metrics, and have a quick rollback path. Quora’s story shows config changes can create “time bomb” failures as usage scales.

### Common mistakes

- Treating Trino like a single-node database (ignoring shuffle/network and slow worker amplification).
- Optimizing only compute cost and ignoring network charges (multi-AZ surprise bills).
- “Tuning configs” without a canary + rollback plan and without monitoring the coordinator heap/GC.
- Blaming “overload” for every slow query instead of checking for skewness/slow workers.

## 11. Key insights & reusable patterns

- **Use-case isolation is an architectural lever**: separate clusters (or strict resource groups) make cost/SLO tradeoffs explicit.
- **Network is part of the data warehouse bill**: for shuffle-heavy engines, topology and pricing matter as much as instance rates.
- **Plan-based query linting scales**: `EXPLAIN` parsing can find expensive patterns before they become chronic.
- **Stability beats peak speed** for developer productivity: eliminating extreme variance (slow workers) can matter more than micro-optimizing average runtime.
- **Config changes can be “latent” failures**: a safe config at low scale can fail catastrophically later as volumes grow.

## 12. Common misconceptions

- “If CPU is low, the worker is fine.” Low CPU can mean the worker is stuck on I/O, throttled, or otherwise unhealthy—Quora used low CPU/load as a slow-worker signal.
- “Multi-AZ is always better.” For Trino, multi-AZ can be financially disastrous if it triggers large inter-AZ shuffle traffic.
- “Adding `dt = ...` anywhere is enough.” The optimizer may not extract it as a partition constraint in complex boolean expressions. Sometimes you need a redundant-looking `dt IN (...)` to force pruning.
- “GC tuning will fix any JVM issue.” If the live set is too large (like retained query history), GC can’t fix it; you must reduce memory retention.

## 13. Revision cheat sheet

- **Architecture**: Trino clusters (per workload) query Hive tables in S3 via Hive Metastore metadata.
- **Cost**: Graviton migration (24% cheaper reserved pricing) + autoscaling by workload type.
- **Capacity**: Avoid multi-AZ for shuffle-heavy clusters due to $0.01/GB inter-AZ transfer charges; choose best AZ, adjust sizes, allow fallback types.
- **Query efficiency**: enforce partition key filters; parse `EXPLAIN` to detect too-many-partitions scans; add explicit `dt IN (...)` for pushdown corner cases.
- **Performance stability**: detect slow workers (sockets, CPU/load outliers, UI skewness); restart workers after 24h; alert on outliers.
- **Reliability**: don’t override defaults casually; `query.min-expire-age` too high can OOM the coordinator via query history; monitor heap/GC with JMX; use health checks + EventListener logs + metrics.

## 14. Self-test questions

1) Why does Trino’s “whole cluster runs each query” design improve performance but worsen tail latency when workers degrade?

<details><summary>Answer</summary>
It improves performance because you can parallelize scans/joins/aggregations across many workers. But stage completion often depends on the slowest tasks. If one worker is degraded, its tasks lag and can delay the entire stage (max-of-N behavior), inflating tail latency dramatically.
</details>

2) In Hive-on-S3 tables, why is a `dt` partition filter so important for cost?

<details><summary>Answer</summary>
Partitions map to separate S3 directory prefixes and files. If the planner prunes partitions, it avoids scheduling scans for unrelated directories, reducing S3 reads, CPU decoding, and shuffle. Without pruning, you may scan all partitions (e.g., all dates), multiplying cost.
</details>

3) Why can adding an explicit `dt IN (...)` reduce scanned partitions even if you already have `dt = ...` inside a complex predicate?

<details><summary>Answer</summary>
Optimizers don’t always extract constraints from complex boolean logic. `dt IN (...)` gives a simple, explicit constraint that is easy to use for partition pruning, while the rest of the predicate is applied after pruning.
</details>

4) Why did Quora avoid mixed-AZ Trino clusters even though mixed AZs improved instance availability?

<details><summary>Answer</summary>
Because Trino workers can exchange a lot of data during shuffles. The blog cites $0.01/GB inter-AZ charges, which can become extremely expensive at Trino’s data volumes, overwhelming any availability benefits.
</details>

5) What monitoring signals did Quora use to detect slow workers?

<details><summary>Answer</summary>
Netdata signals: high open sockets, below-average CPU utilization, below-average load. Trino UI signal: execution progress skewness (one worker’s tasks have much lower bytes/sec and take much longer).
</details>

6) Why didn’t lowering query memory limits or killing long-running queries fix the coordinator incident?

<details><summary>Answer</summary>
Because the root cause was retained coordinator state (query history) growing too large due to a config override (`query.min-expire-age`). The coordinator remained memory/GC bound even after terminating current heavy queries.
</details>

7) What did Quora use Trino’s EventListener interface for?

<details><summary>Answer</summary>
To collect per-query metadata (user, SQL, type, use case, completion event, etc.). They logged it to Kafka and stored it in a Hive table for analysis, and also emitted real-time metrics to Graphite for alerting.
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Title | “Trino at Quora Scale: Cost, Speed, and Reliability” | Title; TL;DR |
| Author line | Eliza Pan; with Gabriel Fernandes de Oliveira | Header; Plain English |
| Updated date | “Updated 3y” | Header |
| Intro: mission | Data accessibility, fast and stable services for DS/eng | 📰 intro; §2 |
| Intro: 2017 stack | Hive Metastore + S3 + HDFS | 📰 intro; §1.2; §5.1 |
| Intro: chose Trino | Need fast/easy/reliable SQL engine | 📰 intro; §2 |
| Plug-in without movement | No data movement needed; compatible formats/stores | 📰 intro; §5.1 |
| First use case | Time series visualization | 📰; keywords; §4 running example |
| Early cluster size | Single cluster, three r4.2xlarge | 📰 intro |
| Scale today | Hundreds of instances, multiple clusters | 📰 intro; TL;DR |
| Essential role | Essential tech stack; major in A/B testing framework | 📰; TL;DR; §2 |
| Infra description (Fig. 1) | Trino on AWS; Graviton; Hive tables in S3; metastore metadata; Hive connector | 📰; §3 diagram; §5.1 |
| Use case 1 | Ad-hoc interactive queries via Superset/Jupyter/Python | 📰; Keywords; §5.2 |
| Use case 2 | ETL batch jobs scheduled/executed by Airflow | 📰; Keywords; §5.2; §5.4 |
| Use case 3 | A/B testing migrated from Redshift, hundreds of metrics daily, most resource-intensive | 📰; Keywords; §5.2; §7.4 |
| Use case 4 | Time series dashboards, in-house tool computes on the fly and caches | 📰; Keywords; §4; §5.2 |
| Dedicated clusters (Fig. 2) | One cluster per use case; CLI tooling to manage clusters | 📰; §5.2 diagram |
| Cost: Graviton | Migrated Aug 2020; 24% cheaper reserved pricing r6g vs r6i | 📰; §5.3; §6.1 |
| Migration detail | Switch to compatible JDK (Corretto JDK 17) | 📰; §5.3 |
| Plugin caveat | hadoop-4MC in UDF plugin lacked aarch64; rebuild with cmake | 📰; §5.3; Keywords |
| Autoscaling motivation | Fixed size wastes money due to uneven load (ETL peak around midnight) | 📰; §5.4 |
| Ad-hoc scaling | Scheduled scale down nights/weekends | 📰; §5.4 |
| ETL scaling | P90 CPU >90% for 3 min add 2; <60% for 2 min remove 6 without killing queries | 📰; §5.4; §6.3 |
| A/B scaling | Start when data ready, stop when queries done, via Airflow | 📰; §5.4 |
| Backfill cluster | Separate cluster auto-started for heavy backfills | 📰; §5.4; Keywords |
| Capacity issue | AWS instance availability insufficiency for big daily cluster | 📰; §5.5 |
| Mixed AZ attempt | Mixed AZ solves but adds $0.01/GB data transfer, too expensive | 📰; §5.5; §6.2 |
| Single AZ move | Move whole cluster to best-availability AZ, avoid transfer charges | 📰; §5.5; §7.2 |
| Larger sizes | r6g.16xlarge more available than r6g.12xlarge in one AZ | 📰; §5.5 |
| Mixed instance types | Fall back to Intel r6i, can run alongside r6g | 📰; §5.5; §7.3 |
| Query efficiency | Optimize repetitive queries; partition key in WHERE | 📰; §5.6; §1.3 |
| Predicate pushdown | Use WHERE to scan required partitions; avoid full scans | 📰; §1.4; §5.6 |
| Plan parsing tool | Parse EXPLAIN; PARTITION_KEY under ScanProject; confirm with owners | 📰; §5.6.1 |
| Corner cases | Predicate pushdown sometimes fails even with correct condition | 📰; §5.6.2 |
| Example dates | Bad query scans all dt instead of 3 dates: 2022-07-17, 2022-07-18, 2022-07-23 | 📰; §5.6.2 |
| Query rewrite | Add explicit dt IN (...) to prevent full scan | 📰; §5.6.2 |
| Perf challenge quote | Query >40 min but usually <5 min | 📰; §5.7; §6.4 |
| Slow worker observation | Workers become slow after long runtime | 📰; §5.7 |
| Netdata symptoms | Open sockets high, CPU low, load low | 📰; §5.7.1; Keywords |
| Trino UI symptom (Fig. 3) | Progress skewness; one task 40 min vs most 3 min | 📰; §5.7.1; §6.4 |
| Cluster design tradeoff | Whole cluster per query helps perf but slow worker hurts all | 📰; §5.7 |
| Mitigation 1 | Restart workers running >24 hours, limit concurrent restarts | 📰; §5.7.2 |
| Mitigation 2 | Alert on low CPU/load outliers via Netdata | 📰; §5.7.2 |
| Reliability warning | Cost/perf tuning can hurt reliability; monitor configs | 📰; §5.8; §8 table |
| Config pitfall | Increasing query.min-expire-age can make coordinator unhealthy | 📰; §5.8 |
| Coordinator failure signals | Parallelism drop to 0; GC pauses >20s; connection errors | 📰; §5.8.1 |
| Failed attempts | Lower memory limit, tweak GC, kill queries didn’t help | 📰; §5.8.2 |
| Root cause | Query history used lots of memory; INSERT with many VALUES heavy | 📰; §5.8.2 |
| Fix | Reduce query.min-expire-age | 📰; §5.8.2 |
| Monitoring: EventListener | Collect query info, log to Kafka, store in Hive | 📰; §5.9 |
| Monitoring: Graphite | Send real-time metrics and alert | 📰; §5.9 |
| Monitoring: health checks | Health checks in dedicated resource group | 📰; §5.9 |
| Monitoring: uptime | Alert on workers running >36h | 📰; §5.9; §8 table |
| Monitoring: JMX | Track GC pauses and heap usage | 📰; §5.9 |
| Summary | Trino is easy, cost-efficient, scales; ongoing work on cost/speed/reliability | 📰 summary; §11 |

## References

- Trino documentation (EventListener interface)
- Trino documentation (Monitoring with JMX)
- Netdata (real-time monitoring tool)
- Pinterest Engineering: “Presto at Pinterest” (referenced by Quora as similar slow-worker issue)
