# How to Design & Maintain a High-Performing Data Pipeline (Agoda) — Explained

> **Source:** [How to Design & Maintain a High-Performing Data Pipeline](https://medium.com/agoda-engineering/how-to-design-maintain-a-high-performing-data-pipeline-63b1603b8e4a) · Agoda Engineering (BI-Infra-Ops) · 2023-09-27
> **Concept:** 06-data-platforms-and-batch-compute
> **Related sources used:** none (no web fetching, local cache only)
> **Access notes:** The original post is on Medium, but this note was written from a locally cached **Freedium mirror text** (first line in the cache contains `https://freedium-mirror.cfd/...`). The post references multiple screenshots (dashboards, anomaly charts, alerts) but the images were not captured in the cache, so diagrams here are **recreated from the text**.
> **Reading time:** ~45 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: The BI-Infra-Ops team at Agoda describes practical best practices for **designing**, **monitoring**, and **ensuring quality** for data pipelines. Their core claim is simple: if pipelines are unhealthy, data arrives late (missed SLAs) or incorrect, which breaks downstream analytics and decision-making.

📄 From the source: They define a **data pipeline** as a process that **extracts** data from one or more sources, **transforms** it into a suitable format, and **loads** it into a target destination (often a table).

📄 From the source: They explain why “healthy” matters:
- Data must arrive **on time** (freshness) and be **usable** (quality).
- Good design improves **reliability** (error handling, recovery, monitoring).
- Good design improves **performance and cost** (faster processing, less waste).
- Pipelines must be **flexible** (new sources/formats/schemas) and **scalable** (growing volumes without performance collapse).

📄 From the source: They list five factors to consider when designing a healthy pipeline:
1. **Data**: where it’s stored and how it behaves (static vs changing, granularity).
2. **Resource used**: how much compute/memory to allocate (too little fails/slow, too much wastes and hurts others).
3. **Partitioning** (in Hadoop): how to partition tables to improve write performance and runtime.
4. **Job scheduling**: how often to run, based on usage, SLA, duration, source freshness.
5. **Data dependency**: when pipelines depend on upstream tables, you must sequence them or you load incomplete data.

📄 From the source: For the **Data** factor, they give a concrete example: a pipeline that loads a data-warehouse **fact table** called **Fact Booking** (booking-level rows) designed using a **star schema**. They split the pipeline into three sub-processes based on the data characteristics:
- **Original column process**: columns that never change after booking creation (static). Implementation: “snap” the value at creation time and ignore later changes. Sources: MSSQL + Hadoop.
- **Current column process**: columns that can change over time (dynamic). Implementation: allow updates when the source updates. Sources: MSSQL + Hadoop.
- **Flatten process**: update dimensional columns by joining with dimension tables (source: Hadoop).

📄 From the source: For **Resource Used**, they say most Agoda pipelines run on **Apache Spark**, and correct resource allocation is key:
- Too few resources → jobs run too long and may fail.
- Too many resources → waste and can negatively affect other pipelines.

📄 From the source: They mention Spark resource knobs like **driver memory** and the **number of executors**. They also note they separate processes based on how much data is consumed each round: higher-volume processes run less frequently to avoid frequent heavy resource use.

📄 From the source: For **Partitioning** in Hadoop, they describe splitting tables into partitions by one or more columns. Good partitioning can improve write performance and reduce runtime. They highlight two considerations:
- **Size and number of partitions** should be “not too much or too little”.
- **Distribution of data** should be relatively even across partitions.

📄 From the source: For Fact Booking, they partition by `datamonth` (month of booking date). Their rationale:
- Bookings are “distributed equally across months” (so partitions are balanced).
- If partitioning by day, partitions would be too small and there would be too many partitions.

📄 From the source: For **Job Scheduling**, they argue pipelines are typically automated (not manually run). The main design choice is schedule frequency, which depends on:
- Data usage (daily report vs heavy use)
- SLA strictness (lower allowed delay → run more frequently)
- Pipeline duration
- Freshness of the source (if source updates daily, don’t run every 5 minutes)

📄 From the source: For **Data Dependency**, they show a concrete timing example:
- Pipeline A loads Table A daily at 10:00.
- Pipeline B loads Table B daily at 10:30, using Table A as a source.
If Pipeline B does not enforce dependency on A, it might start even when A is late, producing incomplete Table B.

📄 From the source: After building a pipeline, they emphasize **monitoring**. In Agoda’s BI team, they primarily monitor:
- Pipeline **duration**
- Pipeline **status** (succeeded/failed)

📄 From the source: They explain that when Spark jobs are submitted, there are **log tables** that record metadata like start/end time and success/failure. The Hadoop Data team manages the platform and logs. The BI team builds ETLs that consolidate these logs into destination tables that feed monitoring dashboards.

📄 From the source: They then cover **data quality**, framing pipeline output as data that must be tested and monitored across these dimensions:
- **Freshness** (timeliness)
- **Integrity** (often uniqueness)
- **Consistency** (matching between source and destination)
- **Completeness** (no NULL/empty where not allowed)
- **Accuracy** (values align with expected trends)

📄 From the source: Freshness example: they built an in-house tool that tracks a column such as `booking_datetime`. If the Fact Booking table has an SLA of **6 hours**, the tool alerts if the latest `booking_datetime` is older than 6 hours.

📄 From the source: Integrity/completeness: they validate data before writing to the target table; if integrity or completeness tests fail, they do not write.

📄 From the source: Accuracy: they use **ThirdEye** for anomaly detection, comparing current values to predicted values from past trends. If the difference exceeds a threshold, ThirdEye notifies. They mention ThirdEye provides “four basic instant algorithms” for prediction.

📄 From the source: Consistency: they use **Quilliup** after pipeline completion. It compares a source dataset (from source tables) with a destination dataset (from the destination table) and checks they match.

📄 From the source: Data monitoring/response: they have a centralized in-house alerting system called **Hedwig** that receives results from data quality tools and sends alerts via email and Slack. They also automate **JIRA ticket creation** from Hedwig alerts and maintain dashboards summarizing those tickets.

📄 From the source: Conclusion: good pipeline design + monitoring + data quality practices are crucial for efficient and accurate data flow.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Data pipeline | A repeatable process that moves data from sources to a target table, typically via extract/transform/load steps. |
| Extract / Transform / Load (ETL) | The classic pipeline pattern: pull data out, reshape it, and write it into a curated destination (often a warehouse table). |
| Data warehouse | An analytics-optimized datastore organized for reporting and BI queries (tables, partitions, historical loads). |
| Fact table | A table of events/transactions at a chosen grain (here: one row per booking), usually with foreign keys to dimensions. |
| Star schema | Warehouse modeling style with one central fact table connected to multiple dimension tables. |
| Dimension table | A table holding descriptive attributes (e.g., hotel, customer) that the fact table joins to for analytics. |
| Grain (granularity) | The level of detail per row (e.g., “booking-level” means one record per booking). |
| Static column | A field that should not change after the entity is created (e.g., booking creation channel). |
| Dynamic column | A field that can change over time and must be updated (e.g., booking status). |
| Snapshot (snap the value) | Record the value as of creation time and keep it fixed even if the source later changes. |
| Flatten process | A step that denormalizes/join-enriches fact rows with dimensional attributes, producing “wide” analytics-ready columns. |
| Apache Spark | A distributed compute engine commonly used for large-scale batch processing, with a driver coordinating parallel executors. |
| Spark driver | The coordinating process that plans work (stages/tasks) and communicates with executors. |
| Spark executor | Worker processes that run tasks, hold memory for shuffles/caches, and write output partitions. |
| Cluster manager | A system that allocates compute resources to jobs, e.g., Apache YARN or Kubernetes. |
| Apache YARN | Hadoop’s resource manager, scheduling containers (CPU/memory) for distributed jobs like Spark. |
| Kubernetes | A container orchestration system; Spark can run on it to manage compute resources. |
| Hadoop | An ecosystem for distributed storage + processing; in this note, it’s the environment where partitioned tables live. |
| Partitioning (Hadoop tables) | Physically splitting a table into directory-like partitions by column values (e.g., `datamonth=2023-09`). |
| Partition key/column | The column whose values decide which partition a row is written to (here: `datamonth`). |
| Small files problem | Many tiny partition files increase metadata overhead and slow reads/writes (a common partitioning pitfall). |
| Service-level agreement (SLA) | A timeliness expectation, e.g. “Fact Booking must be updated within 6 hours”. |
| Freshness | Whether data is up-to-date relative to “now” and the SLA window. |
| Data dependency | When pipeline B cannot safely run until pipeline A (or its data) is complete. |
| Orchestrator (job scheduling) | A system that triggers jobs on a schedule and/or based on dependencies (DAGs), rather than manual runs. |
| Log table | A structured table storing job metadata (start time, end time, status) for monitoring and dashboards. |
| Dashboard | A visual reporting surface (charts/tables) used to monitor pipeline metrics such as duration and failures. |
| Data integrity (uniqueness) | A rule that identifiers are unique (no duplicate `id` values) and relationships make sense. |
| Data completeness | A rule that required fields are present (not NULL/empty) and expected coverage is met. |
| Data consistency | A rule that source and destination datasets match (same results for the same logical data). |
| Data accuracy | A rule that values look “right”, often checked statistically by comparing to historical baselines/trends. |
| ThirdEye | An anomaly detection tool used to compare observed metrics to predicted values and alert on deviations. |
| Quilliup | A data consistency testing tool that compares computed datasets from source and destination. |
| Hedwig | An in-house centralized alerting system that aggregates test results and notifies via email/Slack, also opening JIRA tickets. |
| JIRA | An issue tracking system used to create and manage incident/problem tickets for data quality/pipeline failures. |

## TL;DR (5 bullets max)

- **Healthy pipelines require design choices** around data behavior, resource sizing, partition strategy, schedules, and explicit dependencies.
- **Agoda’s example Fact Booking pipeline** splits processing by column behavior (static snapshot vs dynamic updates) and by data volume (heavy steps run less often).
- **Hadoop partitioning is a performance knob**: pick a partition key with balanced distribution and a sensible number/size of partitions (e.g., month vs day).
- **Monitoring and data quality are “part of the product”**: track job duration/status from log tables, and test freshness, integrity, completeness, accuracy, and consistency.
- **Operationalize quality** with tools + alerting: freshness checks, ThirdEye for anomalies, Quilliup for source-destination consistency, and centralized alerting (Hedwig) that creates JIRA tickets.

## 1. Prerequisites — concepts you need first

### ETL vs ELT (and why the blog says “pipeline” not “tool”)
**What it is:** ETL transforms data before loading into the target; ELT loads raw data then transforms inside the destination system.
**Why it matters here:** The blog’s recommendations (partitioning, Spark resources, pre-write validation) assume **batch ETL-style jobs** writing into curated tables.
**How it works (tiny example):**
- 💭 Assumption / hypothetical: Source table `booking` has `status` values like `"CONF"`, `"CXL"`. Target wants `status` standardized to `"CONFIRMED"` / `"CANCELLED"`.
- ETL: read from source → map status → write cleaned rows to `fact_booking`.
- ELT: copy source rows into a raw zone → run SQL to create `fact_booking`.

### Star schema: fact vs dimension tables
**What it is:** A modeling pattern where a **fact table** stores events (bookings) and links out to **dimensions** (hotel, customer) for descriptive fields.
**Why it matters here:** Agoda’s example splits processing into “fact booking” updates and a “flatten” step that enriches with dimensional attributes.
**How it works (tiny example):**
- Fact row: `(booking_id=7, hotel_id=42, booking_datetime=2023-09-27T10:15Z, amount=120)`
- Dimension row: `hotel_dim(hotel_id=42, city='Bangkok', stars=4)`
- Flatten: join to produce `fact_booking` columns like `city`, `stars` for easy analytics.

### Spark execution model (driver/executors)
**What it is:** Spark runs a job with a **driver** that builds an execution plan and multiple **executors** that do parallel work.
**Why it matters here:** The blog explicitly calls out tuning driver memory and number of executors as key for pipeline performance and reliability.
**How it works (tiny example):**
- 💭 Assumption / hypothetical: You process 1 billion booking rows.
- Driver splits work into partitions/tasks.
- Executors each process a slice (e.g., 200 partitions), shuffle/join as needed, and write output files per table partition.

### Partitioned tables in Hadoop-style storage
**What it is:** A partitioned table is stored as separate physical chunks (often directories/files) keyed by one or more columns.
**Why it matters here:** The blog’s partitioning advice aims to reduce runtime and improve writes by controlling how data is physically laid out.
**How it works (tiny example):**
- Partition by month: `datamonth=2023-09/part-0001.parquet`, `datamonth=2023-10/part-0002.parquet`.
- A write for September only touches the September partition; queries for September can prune other months.

### SLA and freshness checks
**What it is:** An SLA is an expectation like “data must be updated within N hours”. Freshness checks verify the data is within that window.
**Why it matters here:** The blog’s concrete example is a 6-hour SLA freshness alert on `booking_datetime`.
**How it works (tiny example):**
- If now is 12:00 and max(`booking_datetime`) in the table is 05:30, then lag is 6.5 hours → fail SLA.

### Data dependency as a DAG (directed acyclic graph)
**What it is:** Pipelines form a dependency graph where downstream jobs must wait for upstream outputs.
**Why it matters here:** The blog’s Pipeline A / Pipeline B example is exactly a missing edge in a DAG causing incomplete data.
**How it works (tiny example):**
- A finishes at 10:20, but B triggers at 10:30 regardless.
- If A is late (finishes 10:45), B runs on partial Table A.
- Fix: B depends on A completion (or on a data-ready signal).

### Data quality dimensions (freshness, integrity, completeness, accuracy, consistency)
**What it is:** A set of “ways data can be wrong”, spanning timeliness, schema/constraints, statistical reasonableness, and source/destination agreement.
**Why it matters here:** The second half of the blog is about turning these dimensions into automated checks and alerts.
**How it works (tiny example):**
- Integrity: `booking_id` must be unique.
- Completeness: `booking_datetime` must not be NULL.
- Consistency: aggregate revenue by day in source and destination should match.

## 2. The problem

📄 From the source: Organizations depend on pipelines for strategic decisions and operational efficiency. When pipelines are unhealthy:
- Data arrives late (freshness failure) → dashboards are outdated.
- Data arrives wrong (quality failure) → decisions are wrong.

🧠 Engineering knowledge: A “healthy pipeline” typically needs to satisfy these non-functional requirements:
- **Timeliness**: meet freshness SLAs.
- **Correctness**: preserve meaning and constraints.
- **Reliability**: recover from transient failures; avoid partial writes.
- **Cost control**: avoid over-provisioning compute.
- **Scalability**: handle data growth (volume + number of sources).
- **Operability**: monitoring, alerting, easy backfills.

📄 From the source: Agoda frames five design dimensions that directly drive these requirements: data behavior, compute sizing, table partitioning, scheduling frequency, and explicit data dependencies.

## 3. The solution at a glance

```mermaid
flowchart TD
  S1["Source systems\nMSSQL, Hadoop tables"] --> E["Extract"]
  E --> T["Transform (Spark)\n- static snapshots\n- dynamic updates\n- flatten joins"]
  T --> L["Load\nPartitioned fact table\n(e.g., datamonth)"]

  L --> Q["Quality checks\n- freshness\n- integrity/completeness\n- accuracy (ThirdEye)\n- consistency (Quilliup)"]
  Q --> A["Alerting + ops\nHedwig -> Email/Slack\n+ auto JIRA tickets"]

  E --> M["Job logs\n(start/end/status)"]
  T --> M
  L --> M
  M --> D["Monitoring dashboards\n- duration\n- status"]
```

In one sentence: you design the pipeline around **data behavior**, **resource constraints**, and **storage layout**, then you “productize” it with **monitoring** (job logs → dashboards) and **quality gates** (tests → centralized alerting and incident tracking).

## 4. How it works — step by step

### Running example: Fact Booking (booking-level star schema fact)

💭 Assumption / hypothetical: A simplified Fact Booking schema:

```text
fact_booking(
  booking_id STRING,          -- unique
  booking_datetime TIMESTAMP,  -- for freshness SLA
  datamonth STRING,            -- YYYY-MM, partition key

  -- static at creation
  channel STRING,
  created_country STRING,

  -- dynamic over time
  status STRING,
  cancelled_datetime TIMESTAMP NULL,

  -- dimensional attributes (flattened)
  hotel_city STRING,
  hotel_stars INT,
  customer_tier STRING
)
```

### Numbered pipeline flow

1. **Extract** booking records from MSSQL and/or existing Hadoop tables.
2. **Classify columns** by behavior:
   - Static → snapshot at creation.
   - Dynamic → update whenever source updates.
3. **Run three sub-processes** (as described by Agoda):
   - Original column process (static)
   - Current column process (dynamic)
   - Flatten process (join dimension tables)
4. **Allocate resources per process** (Spark driver/executors sized by data volume).
5. **Write output** into a partitioned table (e.g., `datamonth`).
6. **Pre-write validations** for integrity/completeness; block writes if checks fail.
7. **Post-load checks**:
   - Freshness tool checks max(`booking_datetime`) vs SLA window.
   - Consistency checks (Quilliup) compare source vs destination.
   - Accuracy checks (ThirdEye) detect metric anomalies.
8. **Monitor and operate**:
   - Job log tables record start/end/status.
   - Dashboards summarize duration and success/failure.
   - Hedwig centralizes alerts and opens JIRA tickets.

### Sequence diagram (one daily run)

```mermaid
sequenceDiagram
  participant Orchestrator as Scheduler
  participant Source as Sources (MSSQL,Hadoop)
  participant Spark as Spark job
  participant Target as Fact Booking table
  participant Logs as Log tables
  participant DQ as Quality tools
  participant Hedwig as Hedwig alerts
  participant Jira as JIRA

  Orchestrator->>Spark: Trigger run (daily)
  Spark->>Source: Read source data
  Spark->>Spark: Transform (static,dynamic,flatten)
  Spark->>Logs: Write start,end,status
  Spark->>Target: Write partitions (datamonth)

  Spark->>DQ: Run checks (integrity,completeness)
  DQ->>DQ: Freshness,accuracy,consistency
  DQ->>Hedwig: Send pass/fail results
  Hedwig->>Jira: Auto-create ticket on failure
```

## 5. Deep dive — internals

### 5.1 Understand your data: “static vs dynamic vs dimensional” is a design choice

In simple terms: your pipeline is faster and simpler when you treat columns according to how they change, instead of applying one generic process to everything.

📄 From the source: Agoda splits Fact Booking processing into three sub-processes.

A practical way to implement the split is to define column groups and per-group logic.

```text
STATIC columns:  channel, created_country
DYNAMIC columns: status, cancelled_datetime
DIMENSIONAL:     hotel_city, hotel_stars, customer_tier
```

💭 Assumption / hypothetical worked example:

| booking_id | channel (static) | status (dynamic) | hotel_city (dim) |
|---|---|---|---|
| 7 | app | CONFIRMED | Bangkok |

- Static snapshot: channel stays `app` forever, even if the source later corrects it.
- Dynamic update: status may change to `CANCELLED` later.
- Flatten: hotel_city comes from `hotel_dim` join, not from the booking event itself.

🧠 Engineering knowledge: This split reduces unnecessary recomputation. You don’t want to re-join dimension tables (expensive) every time a single status flips if you can isolate the update path.

### 5.2 Spark resource allocation: the reliability-performance-cost triangle

In simple terms: Spark resource tuning prevents two failure modes—jobs that time out or OOM, and jobs that hog the cluster.

📄 From the source: Too little resource makes jobs slow/fail; too much wastes resources and affects other pipelines.

A minimal mental model:

```mermaid
flowchart LR
  D["Driver\nplans stages"] --> E1["Executor 1\nruns tasks"]
  D --> E2["Executor 2\nruns tasks"]
  D --> E3["Executor N\nruns tasks"]
  E1 --> W["Writes output files\n(per partition)"]
  E2 --> W
  E3 --> W
```

🧠 Engineering knowledge: Common tuning levers (exact names vary by deployment):
- Driver memory: avoids driver OOM on large plans / metadata.
- Executor count/cores/memory: controls parallelism and shuffle capacity.

📄 From the source: Agoda allocates resources per process based on data volume and runs high-volume processes less frequently.

💭 Assumption / hypothetical: If flatten joins touch 500 GB while dynamic updates touch 5 GB, then:
- Dynamic updates can run hourly with small executors.
- Flatten runs daily with more executors (and costs more) but less frequently.

### 5.3 Partitioning in Hadoop tables: choose “just enough” partitions

In simple terms: partitions are a physical layout choice—too many creates overhead, too few creates hot/huge files and slow writes.

📄 From the source: Factors include partition count/size and balanced distribution.

Recreated table-layout sketch:

```text
fact_booking/
  datamonth=2023-08/  part-000*.parquet
  datamonth=2023-09/  part-000*.parquet
  datamonth=2023-10/  part-000*.parquet
```

📄 From the source: Agoda partitions Fact Booking by `datamonth` (month of booking date) because distribution is roughly even and daily partitions would be too many and too small.

🧠 Engineering knowledge: What “too many partitions” looks like in practice:
- Millions of files → metadata pressure on the metastore + slower planning.
- Wasted time in task scheduling overhead.

💭 Assumption / hypothetical math: if you have 365 daily partitions per year and each daily partition produces 200 small files, that’s 73,000 files/year. If monthly partitions produce 800 files/month, that’s 9,600 files/year—often easier to manage.

### 5.4 Job scheduling: frequency is constrained by SLA, duration, and source freshness

In simple terms: schedule too often and you waste compute or read unchanged sources; schedule too rarely and you miss your freshness SLA.

📄 From the source: Schedule frequency depends on usage, SLA, duration, and source freshness.

A schedule decision checklist (recreated from the blog’s bullets):

| Input | What you ask | Typical effect |
|---|---|---|
| Data usage | Is it needed daily or near-real-time? | Drives cadence (daily/hourly) |
| SLA | How late can it be? | Tighter SLA → more frequent runs |
| Pipeline duration | How long does one run take? | Duration limits how frequent you can be |
| Source freshness | How often does upstream data change? | Don’t run faster than upstream updates |

🧠 Engineering knowledge: Many teams end up with a “fast lane” and a “slow lane”:
- Fast lane: small incremental updates.
- Slow lane: large recomputations/backfills.
This matches Agoda’s “high volume runs less often” guidance.

### 5.5 Data dependencies: treat pipelines like a graph, not a calendar

In simple terms: calendar schedules alone can’t guarantee correctness; you must encode dependencies so downstream runs only when upstream data is ready.

📄 From the source: Pipeline B depends on Table A loaded by Pipeline A. Without dependency enforcement, B may load incomplete data.

Recreated dependency graph:

```mermaid
flowchart LR
  A["Pipeline A\nloads Table A\n10:00 daily"] --> B["Pipeline B\nloads Table B\n10:30 daily"]
  B --> U["Downstream dashboards/users"]
```

🧠 Engineering knowledge: In practice, “dependency” can mean:
- Upstream job success signal.
- Data watermark/partition availability (e.g., `datamonth=2023-09` present).
- A completeness condition (row count within expected range).

### 5.6 Monitoring: use log tables to build “duration” and “status” observability

In simple terms: if you can’t answer “Is it running, did it finish, how long did it take?”, you can’t operate pipelines at scale.

📄 From the source: Spark submissions generate log tables with start/end time and status. The Hadoop Data team manages the platform/logs; BI builds ETLs that consolidate logs into monitoring tables used by dashboards.

Recreated monitoring data flow:

```mermaid
flowchart TD
  Spark["Spark applications"] --> LogTables["Platform log tables\n(start,end,status,...)" ]
  LogTables --> ETL["BI ETL\nconsolidate logs"]
  ETL --> MonTable["Monitoring table"]
  MonTable --> Dash1["Dashboard: duration"]
  MonTable --> Dash2["Dashboard: status"]
```

🧠 Engineering knowledge: A “good enough” monitoring table often contains:
- pipeline_id, run_id
- scheduled_time, start_time, end_time
- status (success/fail)
- runtime_seconds
- error category

### 5.7 Data quality: turn “dimensions” into concrete checks and gates

In simple terms: pipelines should ship with tests; bad data should fail fast and page humans with context.

📄 From the source: Agoda measures freshness, integrity, consistency, completeness, accuracy.

#### Freshness checks

In simple terms: freshness is “how old is the newest data?”

📄 From the source: Agoda’s in-house freshness tool tracks a column (example: `booking_datetime`) and alerts if it’s older than the Fact Booking SLA of **6 hours**.

💭 Assumption / hypothetical check (SQL-ish):

```sql
-- freshness lag in hours
SELECT (unix_timestamp(current_timestamp()) - unix_timestamp(max(booking_datetime))) / 3600 AS lag_hours
FROM fact_booking;
```

If `lag_hours > 6`, alert.

#### Integrity & completeness checks (pre-write gating)

In simple terms: block the load if primary keys duplicate or required fields are NULL.

📄 From the source: Agoda validates before writing to the target table; if integrity/completeness fail, the pipeline does not write.

💭 Assumption / hypothetical examples:

```sql
-- integrity: uniqueness
SELECT booking_id, count(*) c
FROM staged_fact_booking
GROUP BY booking_id
HAVING c > 1;

-- completeness: required field not null
SELECT count(*)
FROM staged_fact_booking
WHERE booking_datetime IS NULL;
```

🧠 Engineering knowledge: Blocking writes avoids “half-correct” tables that poison downstream queries.

#### Accuracy checks (ThirdEye anomaly detection)

In simple terms: accuracy here means “does a metric look wrong compared to historical patterns?”

📄 From the source: Agoda uses ThirdEye to compare current values with predicted values from previous trends and alert when deviation exceeds a threshold.

Recreated anomaly picture (conceptual):

```text
metric value
  |
  |        x  (actual spikes)
  |      x
  |    x
  |  x
  | x    ......... predicted (baseline)
  +------------------------------- time
```

🧠 Engineering knowledge: Even simple baseline models (moving average, seasonal median) catch many pipeline issues: missing partitions, duplicated loads, or upstream outages.

#### Consistency checks (Quilliup)

In simple terms: compute “the same thing” from source and destination and ensure results match.

📄 From the source: Quilliup compares a source dataset (from source tables) with a destination dataset (from the destination table) after the pipeline completes.

Recreated consistency check pattern:

```mermaid
flowchart LR
  Src["Source tables"] --> Q1["Compute source dataset\n(aggregations/joins)"]
  Dst["Destination table"] --> Q2["Compute destination dataset\n(same logic)"]
  Q1 --> C["Compare"]
  Q2 --> C
  C --> R["Pass/Fail report"]
```

💭 Assumption / hypothetical: Compare daily booking counts by country.
- Source query result: `(2023-09-27, TH, 1200)`
- Destination query result: `(2023-09-27, TH, 1180)`
Mismatch → fail.

### 5.8 Centralized alerting and incident workflow (Hedwig + JIRA)

In simple terms: one place collects test results, notifies humans, and creates work items so issues don’t get lost.

📄 From the source: Hedwig receives results from multiple tools and sends alerts via email and Slack. It also auto-creates JIRA tickets and supports dashboards summarizing created tickets.

Recreated operational flow:

```mermaid
flowchart TD
  Tools["DQ tools\nFreshness, ThirdEye, Quilliup, pre-write checks"] --> Hedwig["Hedwig\ncentral alert hub"]
  Hedwig --> Slack["Slack / Email alerts"]
  Hedwig --> Jira["Auto JIRA ticket"]
  Jira --> Dash["Ticket summary dashboard"]
```

🧠 Engineering knowledge: Centralizing alerts matters because otherwise each pipeline/tool pages differently (noise, missed incidents, inconsistent ownership).

## 6. Scaling & performance math

### Where performance really goes (and why the blog emphasizes partitioning + resources)

🧠 Engineering knowledge: For batch pipelines on Spark/Hadoop-style storage, the biggest runtime drivers are usually:
- Input size scanned
- Shuffle volume (joins/aggregations)
- Output file count/size
- Cluster contention (shared resources)

### Back-of-envelope example (clearly hypothetical)

💭 Assumption / hypothetical:
- 200 million bookings/month.
- Each enriched row is ~500 bytes on disk (Parquet-ish average).
- Monthly partition size  200,000,000 * 500 B = 100 GB/month.

**Partition choice impact:**
- Monthly partitions: 12 partitions/year, ~100 GB each.
- Daily partitions: ~365 partitions/year, ~3.3 GB each.

If each partition write produces ~200 files (parallel tasks), file count/year is:
- Monthly: 12 * 200 = 2,400 files
- Daily: 365 * 200 = 73,000 files

🧠 Engineering knowledge: This is why the blog warns about “too many partitions” (metadata/task overhead). But too few partitions can also create huge files and reduce parallelism.

### 10x / 100x growth thought experiment

💭 Assumption / hypothetical:
- 10x growth → 1 TB/month partitions.
- 100x growth → 10 TB/month partitions.

What changes:
- You may need to introduce **incremental processing** (process only changed bookings) to avoid full scans.
- You may need a different partition scheme (e.g., month + region) to distribute writes.
- Your resource sizing must scale with shuffle and join costs (flatten step becomes dominant).

## 7. Design decisions & alternatives

### Key choices from the blog, plus realistic alternatives

| Design dimension | Blog’s direction | Alternatives | When to choose the alternative |
|---|---|---|---|
| Column handling | Split by static/dynamic/dimensional | Single unified transform path | Small datasets, low complexity, few updates |
| Compute engine | Spark (most pipelines) | SQL ELT in warehouse, Flink/Beam | ELT when warehouse is powerful; streaming engines for low-latency needs |
| Partitioning | Use `datamonth` to balance partitions | `date`, `region`, `date+region` | Use more granular keys when one month becomes too large/hot |
| Scheduling | Frequency based on SLA/usage/duration/source freshness | Event-driven triggers | When upstream emits “data ready” events or you need immediate propagation |
| DQ gating | Validate before write + post-load checks | Only post-load checks | Acceptable only when downstream is isolated from partial/bad data |
| Accuracy detection | ThirdEye anomaly detection | Custom baselines, Great Expectations rules | Custom baselines for simple metrics; rule engines for strict constraints |
| Alerting | Central hub + JIRA automation | Decentralized alerts per tool | Avoid unless small org; decentralization increases noise and missed ownership |

🧠 Engineering knowledge: The big tradeoff is usually **operational complexity vs correctness**. Central platforms (like Hedwig) add setup cost but dramatically reduce long-term firefighting.

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Upstream source late (MSSQL extract delayed) | Freshness tool flags lag > SLA | Stale dashboards, missed decisions | Rerun when source catches up; backfill partitions | Dependency on upstream readiness; source monitoring |
| Spark job OOM / executor lost | Spark status failed; logs show OOM | No data update; partial outputs possible | Retry with adjusted resources; rollback partial writes | Right-size executors; guardrails and quotas |
| Over-allocating resources | Cluster metrics show contention | Other pipelines slow/fail | Reduce resources; reschedule heavy jobs | Resource policies; run heavy steps less frequently |
| Bad partitioning (too many small partitions/files) | Runtime increases; metastore slow | Slow reads/writes; higher cost | Compaction job; repartition table | Partition strategy review; file compaction |
| Missing dependency (B runs before A) | Consistency mismatch; data completeness anomalies | Incomplete downstream tables | Rerun downstream after upstream complete | Encode DAG dependencies; data-ready checks |
| Duplicate keys / integrity violation | Pre-write integrity check fails | Prevents corrupt table, but blocks freshness | Fix source or transform; rerun | Dedup logic; enforce constraints |
| Null required columns | Completeness check fails | Blocks write | Fill defaults or fix upstream; rerun | Schema contracts; upstream validation |
| Metric anomaly (accuracy) | ThirdEye alert | Potentially wrong insights | Investigate root cause; backfill | Baselines, canaries, change control |
| Source-destination mismatch | Quilliup fails | Destination untrustworthy | Identify divergence; rerun/backfill | Deterministic transforms; idempotent loads |
| Alert fatigue | Too many alerts from tools | Missed real incidents | Tune thresholds; aggregate alerts | Central routing (Hedwig), dedup, severity |

## 9. Critical evaluation

**Strengths (what this post gets right):**
- It treats pipeline health as a combination of **design** (data/resource/partition/schedule/deps) and **operations** (monitoring + quality + alerting).
- It gives a concrete mental model (Fact Booking) and ties design decisions (like partition month) to consequences.

**Gaps / hidden assumptions (not addressed in the post):**
- 🧠 Engineering knowledge: **Idempotency** (safe retries) is critical for batch pipelines; the post implies gating but doesn’t explain how to avoid duplicates on retry.
- 🧠 Engineering knowledge: **Backfills and late-arriving data** can break monthly partitions if updates arrive for past months; you need policies for “how far back can updates go?”.
- 🧠 Engineering knowledge: **Schema evolution** (new columns, changed meaning) needs explicit handling and versioning.
- 🧠 Engineering knowledge: “Distributed equally across months” may not hold for all businesses (seasonality). Partition balance should be validated with real histograms.

**Practical improvements you can apply immediately:**
- Add a “data-ready contract” for each upstream dependency (partition presence + row count range + completeness) instead of only job success.
- Add compaction policies and file-size targets to fight small-files issues.
- Define severity for each check: freshness breach might be SEV-2; integrity breach might be SEV-1.

## 10. Interview angle (Staff / Principal)

### How to present this design in an interview
Explain it as an end-to-end reliability system:
- **Design layer**: pick partitioning, schedules, resource sizing, dependency graph.
- **Correctness layer**: pre-write gates + post-load reconciliation.
- **Operations layer**: monitoring dashboards + alert routing + ticketing.

### Follow-up questions (with model answers)

**Q1: How do you pick partition keys and granularity?**
Answer: Start from access patterns + write patterns. Validate distribution histograms to avoid skew. Pick a granularity that avoids both extremes: too many tiny partitions/files (metadata overhead) and too few huge partitions (slow writes, poor parallelism). Iterate with benchmarks.

**Q2: Why do you need both pre-write validation and post-load tests?**
Answer: Pre-write validation blocks known-bad data from landing. Post-load tests catch issues that only appear after landing (source-destination drift, statistical anomalies, freshness breaches), and they validate the end product consumers actually use.

**Q3: How do you handle pipeline dependencies beyond “job A succeeded”?**
Answer: Use data-level readiness (watermarks/partitions) and completeness conditions (row count within range, no NULLs). Encode dependencies in a DAG so downstream won’t run until upstream is truly ready.

**Q4: What causes Spark jobs to become slow over time?**
Answer: Data growth (more input/shuffles), skewed partitions, increasing small files, cluster contention, and code changes that increase shuffles. Monitoring duration trends helps detect regressions early.

**Q5: How do you avoid duplicates when retrying failed loads?**
Answer: Make the job idempotent: write to a staging location, then atomically swap/commit; or upsert by primary key; or load into a new partition version and publish via metadata. (Pick based on storage/engine constraints.)

**Q6: How would you reduce alert fatigue in a centralized system like Hedwig?**
Answer: Deduplicate repeated alerts, group by root cause, add severity/routing, and require actionable context (pipeline id, run id, failing check, sample diffs) so each alert can be handled quickly.

### Common mistakes
- Scheduling jobs on a clock without encoding dependencies.
- Over-partitioning (tiny partitions) or under-partitioning (giant partitions) without measuring.
- Adding DQ checks but not integrating them into an incident workflow (no ownership, no tickets).
- Treating Spark resource allocation as static rather than adjusting per process and data volume.

## 11. Key insights & reusable patterns

- **Split transforms by data behavior** (static snapshot vs dynamic updates vs dimension joins) to minimize recomputation.
- **Size resources per workload** and reduce frequency of the heavy steps.
- **Partition for manageability**: aim for balanced distribution and “just enough” partitions.
- **Use layered quality**: block bad writes early, then reconcile and monitor the published table.
- **Centralize alert routing** so every failure results in consistent paging and tracked remediation.

## 12. Common misconceptions

- “More partitions always means faster.” Not true—too many partitions can slow everything via metadata and task overhead.
- “If the job succeeded, the data is correct.” Success only means the code finished, not that the output matches business reality.
- “Accuracy checks are only for ML.” Trend-based anomaly detection often catches broken pipelines earlier than strict rules.
- “Monitoring is optional.” Without duration/status monitoring, you discover failures via angry downstream users.

## 13. Revision cheat sheet

| Topic | One-liner you should remember |
|---|---|
| Healthy pipeline | Meets SLA, produces correct data, scales, and is operable. |
| Key design factors | Data behavior, resources, partitioning, scheduling, dependencies. |
| Partitioning goal | Balanced distribution + sensible partition count/size. |
| Scheduling inputs | Usage, SLA, duration, source freshness. |
| Dependency rule | Downstream runs when upstream data is ready, not just when the clock says so. |
| Monitoring basics | Track duration and success/failure from log tables into dashboards. |
| DQ dimensions | Freshness, integrity, completeness, accuracy, consistency. |
| Ops loop | Tests → Hedwig alerts → JIRA tickets → fix + backfill. |

## 14. Self-test questions

1) What are the five design factors Agoda lists for healthy pipelines?
<details><summary>Answer</summary>Data behavior/source, resource allocation, partitioning, job scheduling frequency, and data dependency.</details>

2) Why would you split a pipeline by “static vs dynamic columns”?
<details><summary>Answer</summary>Static columns can be snapshotted once; dynamic columns need updates. Splitting reduces unnecessary recomputation and lets you tune resources/schedules per workload.</details>

3) What two partitioning concerns does the blog highlight?
<details><summary>Answer</summary>Partition count/size should be neither too big nor too small, and data should be distributed evenly across partitions.</details>

4) Why might partitioning by day be worse than by month in some cases?
<details><summary>Answer</summary>Daily partitions can create too many partitions and too many small files, increasing metadata and scheduling overhead.</details>

5) What determines how frequently you should schedule a pipeline?
<details><summary>Answer</summary>Data usage patterns, SLA strictness, pipeline duration, and freshness/update frequency of the source.</details>

6) In the Pipeline A/B example, what goes wrong without dependency enforcement?
<details><summary>Answer</summary>Pipeline B may start before Table A is fully loaded, producing incomplete Table B.</details>

7) Give one example each of freshness, integrity, and consistency checks.
<details><summary>Answer</summary>Freshness: max timestamp within 6h. Integrity: booking_id unique. Consistency: source and destination aggregates match.</details>

8) Why centralize alerts and auto-create tickets?
<details><summary>Answer</summary>It reduces missed incidents and ensures ownership/traceability from detection through resolution.</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| What is a Data Pipeline | Extract from sources, transform, load into target table | 📰 + §1 (ETL) + §3 diagram |
| Designing a Healthy Data Pipeline (why it matters) | Unhealthy pipelines cause late/incorrect data and hurt decisions | 📰 + §2 |
| Benefits of good design | Reliability, less downtime, faster/cost-effective processing, flexibility, scalability | 📰 + §2 |
| Five factors list | Data, resources, partitioning, scheduling, dependency | 📰 + TL;DR + §2 |
| Quote on resources/partitioning/scheduling/deps | Proper allocation, partitioning improves writes/runtime, schedule based on SLA/duration/freshness, consider deps | 📰 + §5.2–§5.5 |
| 1. Data (source + behavior) | Data source location and behavior (changes over time, granularity) | 📰 + §5.1 |
| Fact Booking example | Fact Booking fact table, booking-level, star schema | 📰 + §4 running example + §1 star schema |
| Original column process | Static columns, snapshot at booking creation, sources MSSQL+Hadoop | 📰 + §5.1 |
| Current column process | Dynamic columns updated over time, sources MSSQL+Hadoop | 📰 + §5.1 |
| Flatten process | Update dimensional columns by joining with dimension tables, source Hadoop | 📰 + §5.1 |
| 2. Resource Used (too little) | Too little resources → too slow or fail | 📰 + §5.2 |
| 2. Resource Used (too much) | Too many resources → hurts others, wastes | 📰 + §5.2 |
| Spark is used | Most pipelines run on Spark; configure per job/stage; YARN or K8s | 📰 + Keywords + §5.2 |
| Split processes by data volume | High-volume processes run less often | 📰 + TL;DR + §5.2 + §5.4 |
| Spark knobs | Driver memory, number of executors | 📰 + Keywords + §5.2 |
| Dashboards for Spark metrics | Engineering dashboards track Spark metrics | 📰 + §5.6 |
| 3. Partitioning definition | Divide into partitions by columns | 📰 + Keywords + §1 partitioning |
| Partitioning benefit | Improves write performance and reduces runtime | 📰 + §5.3 |
| Partition factors | Size/count not too much/little; balanced distribution | 📰 + §5.3 |
| Fact Booking partition key | Uses `datamonth` (month of booking date) | 📰 + §5.3 |
| Why month not day | Day partitions too small and too many | 📰 + §5.3 + scaling math |
| Practical tuning note | Start reasonable, then fine-tune via performance testing | 📰 + §7 + §6 |
| 4. Job Scheduling definition | Automate pipelines, choose frequency | 📰 + §5.4 |
| Scheduling factors list | Usage, SLA, duration, source freshness | 📰 + §5.4 |
| 5. Data Dependency definition | Downstream depends on upstream tables | 📰 + §5.5 |
| Dependency example | Pipeline B uses Table A loaded by Pipeline A; without rule, B loads incomplete | 📰 + §5.5 |
| Monitoring your Data Pipeline | Monitoring is crucial; BI monitors duration and status | 📰 + §5.6 |
| Spark log tables | Logs store start/end/success/fail; Hadoop team manages platform/logs | 📰 + §5.6 |
| BI consolidates logs | BI builds ETL to consolidate logs into tables used by dashboards | 📰 + §5.6 |
| Monitoring dashboards | Examples: duration dashboard; status dashboard | 📰 + §5.6 |
| Ensuring Data Quality | Quality measured by freshness, integrity, consistency, completeness, accuracy | 📰 + §5.7 |
| Freshness section | In-house tool tracks `booking_datetime`; SLA 6 hours; alert if older | 📰 + §5.7 freshness |
| Integrity and Completeness | Integrity=uniqueness; completeness=no NULL/empty; validate before writing | 📰 + §5.7 integrity/completeness |
| Accuracy section | ThirdEye compares current vs predicted; threshold; notifies; four instant algorithms | 📰 + §5.7 accuracy + Keywords |
| Consistency section | Quilliup compares source vs destination datasets; run after pipeline completes | 📰 + §5.7 consistency + Keywords |
| Data Monitoring section | Collect/respond to test results; Hedwig central alerts; email/Slack; auto JIRA; ticket dashboards | 📰 + §5.8 + failure table |
| Conclusion | Best practices enable efficient and accurate pipelines | 📰 + §11 |

## References

- Cached source text (Freedium mirror of the Medium post): `https://freedium-mirror.cfd/https://medium.com/agoda-engineering/how-to-design-maintain-a-high-performing-data-pipeline-63b1603b8e4a`
- ThirdEye (mentioned by source): `https://github.com/project-thirdeye/thirdeye`
- Quilliup docs (mentioned by source): `https://quilliup.zendesk.com/hc/en-us`
