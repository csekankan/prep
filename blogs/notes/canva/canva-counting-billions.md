# Scaling to Count Billions — Explained

> **Source:** [Scaling to Count Billions](https://www.canva.dev/blog/engineering/scaling-to-count-billions/) · Canva · Apr 12, 2024
> **Concept:** 06-data-platforms-and-batch-compute
> **Related sources used:** none
> **Access notes:** Source text was provided from a local cache (no live fetch). Images were not captured, so diagrams below are recreated from the article text.
> **Reading time:** ~55 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: Canva runs a program called Canva Creators. Canva pays creators based on how much their content gets used. Usage includes templates, images, videos, and more.

📄 From the source: Since launch (3 years before the post), creator-content usage has doubled every 18 months. At the time of writing, Canva pays creators based on **billions of content usages each month**.

📄 From the source: Building a counting service for payments is hard for three reasons:
- Accuracy: the count must not be wrong, and they want to minimize data loss and overcounting (creator income + trust).
- Scalability: they must store and process huge volumes that keep growing.
- Operability: as volume grows, maintenance and incident response/recovery get harder.

📄 From the source: The post walks through several architectures Canva tried, and what they learned.

### Where they ended up

📄 From the source: Their latest architecture makes two big shifts:
- They move away from **OLTP** databases for counting, toward an **OLAP** database for scalable storage + compute.
- They move away from scheduled worker services that do step-by-step incremental updates, toward an **ELT** pipeline where the OLAP system performs end-to-end calculations.

📄 From the source: With the new pipeline, they can aggregate **billions of usage events in only a few minutes** and scale with growth.

📄 From the source: The pipeline simplification reduced operational burden: incidents went from **1+ per month in the worst case** to **about 1 every few months**. Troubleshooting and recovery became easier.

📄 From the source: Their “counting pipeline” is described as three stages:
1. Data collection: receive events from browsers, mobile apps, etc, then validate/filter.
2. Identify meaningful usage via deduplication: remove duplicates and apply classification rules (what counts as distinct usage, and how it’s paid).
3. Aggregation: compute totals of deduplicated usage by dimensions (for example per design template or per brand).

### How they started (MySQL + workers)

📄 From the source: They started with a stack they knew: MySQL.

📄 From the source: They implemented pipeline stages as separate worker services and persisted multiple layers of intermediate outputs. Example described:
- A deduplication worker scanned a “deduplicated usage table” and updated each record by classifying it into an event type.
- Then they aggregated by scanning the updated deduplication table and incrementing counters persisted in another table.

📄 From the source: This architecture worked for a while, but ran into three issues: processing scalability, incident handling difficulty, and storage consumption.

#### Processing scalability (round trips)

📄 From the source: Their dedup scan was **single-threaded and sequential**, with a pointer storing the latest record scanned.

📄 From the source: This was easy to reason about and troubleshoot (you can clearly tell what is processed vs not), but it was not scalable. Each usage record produced at least one DB round trip with **one read** of the event record and **one write** to increment the counter.

📄 From the source: That yields a full scan that costs **O(N) database queries** for N usage records. Batching helps but does not change the order: O(N/C) is still O(N) for constant batch size C.

📄 From the source: Multi-threaded scanning might help but would significantly increase code complexity and make maintenance/troubleshooting harder.

📄 From the source: Also, an error on any record delays all following records (and downstream stages).

#### Incident handling

📄 From the source: Incident handling was “daunting”. Engineers had to inspect databases and fix broken data.

📄 From the source: They group incidents into four types:
- Overcounting: a new event type should be excluded, but consumers don’t know, so it gets counted. Recovery requires identifying the event type, pausing pipeline, computing how many were processed, removing those rows from dedup, and correcting aggregation.
- Undercounting: a new event type should be included, but sources fail to integrate so events aren’t counted. Fix requires identifying missing window, collecting from a backup data source, backfilling into the service. Backfill can take **several days** depending on volume, delaying payments.
- Misclassification: during deduplication, events get assigned to wrong type; different types pay differently. Rules change over time. Recovery requires root cause (often code bug), fixing code, pausing pipeline, then recalculating dedup + all later tables; can take **days of effort** with multiple engineers cross-verifying.
- Processing delay: architecture performance issue due to sequential scan + frequent DB round trips. Normally kept up, but workers could get stuck on special cases (unexpected data), delaying subsequent processing.

#### Storage consumption

📄 From the source: Storage grew quickly. MySQL RDS does not horizontally scale by itself (for example via partitioning).

📄 From the source: They doubled the RDS instance size each time they needed more storage, every **8–10 months**.

📄 From the source: A shown chart indicated free storage decreased by almost **500 GB** (about **50%** of total free storage) within **6 months**.

📄 From the source: Eventually the MySQL RDS reached **several TBs**. Maintenance became harder than expected: the DB was initially shared with other critical features, so downtime risk affected those too. “Close to zero downtime” upgrades increased operational complexity.

📄 From the source: They mitigated by splitting the database and implementing sweepers to clean old data, but with exponential growth, continually increasing RDS size was not a good long-term plan.

### A partial migration attempt (DynamoDB)

📄 From the source: To meet increasing scalability needs, they moved raw usage events (collection stage) to **DynamoDB**, which eased some storage stress.

📄 From the source: They considered moving the rest of the pipeline data to DynamoDB (rewriting most code), but chose not to. The reason: DynamoDB would help storage scalability, but processing scalability would still be hard because they couldn’t get away from per-record database round trips.

### The big change (OLAP + ELT)

📄 From the source: They combined steps in deduplication + aggregation into end-to-end computation directly from source data (rather than incremental updates + persisted intermediate layers).

📄 From the source: This is “drastic” because it requires processing the entire month’s usage data (which was twice larger than before) within a short time, demanding much more compute.

📄 From the source: They chose an OLAP database for large analysis/reporting. They chose **Snowflake** for most regions, because it was already their primary data warehouse and they had infrastructure support.

#### Extract and load

📄 From the source: They extract usage data from service databases and load it into the warehouse using a replication pipeline from Canva’s data platform. Replication reliability is vital.

#### Transform

📄 From the source: They define calculations as scheduled transformations using **dbt**. Each transformation is an SQL query selecting from the previous stage and outputting to the next.

📄 From the source: Intermediate outputs are materialized as SQL Views, which are simpler and flexible to change.

📄 From the source: They gave an SQL snippet aggregating brand usage counts using `GROUP BY` from a previous step `daily_template_usages`.

📄 From the source: Major transform steps include:
- Project JSON properties into table columns (DynamoDB JSON was not optimal for warehouse query processing).
- Deduplicate and aggregate using rules + `GROUP BY`.

### What got better (and what stayed hard)

#### Improved performance and scalability

📄 From the source: Snowflake (as an OLAP system) separates storage and compute, so they can scale compute independently.

📄 From the source: They can aggregate billions of records in a few minutes because most computation happens in memory (orders of magnitude faster than DB round trips).

📄 From the source: They reduced pipeline latency from **over a day** to **under 1 hour**.

#### Reduced operational complexity

📄 From the source: They no longer have processing-delay incidents.

📄 From the source: Overcounting/undercounting/misclassification may still happen, but fixes are mostly rerunning the pipeline end-to-end, without humans logging into databases to manually patch broken data.

📄 From the source: They implement this “rerun fixes output” behavior using an aggregation transformation that compares new aggregated results against prior aggregated results via an **outer join**, and overwrites old results if different.

📄 From the source: They provided rules via an example table:
- If old = X and new = X, output X.
- If old = X and new = Y, output Y.
- If old = null and new = X, output X.
- If old = X and new = null, output 0.

#### Simplified data and codebase

📄 From the source: They reduced **over 50%** of stored data and eliminated **thousands of lines** of dedup/aggregation code by moving logic into OLAP + dbt SQL.

📄 From the source: Incident frequency dropped to **once every few months or fewer**.

#### Challenges

📄 From the source: They list three challenge areas:
- Transformation: dbt code is deployed as a standalone service separate from main services, with a different release schedule. Schema changes need compatibility thinking. Separate CI/CD has extra cost.
- Unloading results from warehouse: OLAP is not good for serving huge low-latency request volumes. They built a scheduled worker that queries Snowflake, uses **S3** as intermediate storage, integrates with **SQS** for durability. Hard parts: optimizing ingestion query and rate limiting throughput so service DBs don’t throttle. A diagram shows RDS CPU spikes when ingestion throughput was too high.
- Infrastructure complexity: replication integration + standalone transformation services add infra complexity; they need extra observability because tooling differs.

📄 From the source: They end with lessons:
- Simplicity improves reliability: fixing code is usually easier than fixing broken data, so reduce intermediate persisted outputs; compute end-to-end.
- Start small and be pragmatic: MySQL wasn’t “bad”, it served the first 2 years. Later, scalability became bottleneck; measure growth and consider infra readiness before changing.
- Observe from day 1: monitor pipeline parts (latency/throughput of unload, RDS workload, missing data) because it’s hard to predict where issues happen; the overhead pays off for fast diagnosis.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Canva Creators | 📄 From the source: A program where Canva pays creators based on usage of their content (templates, images, videos, etc). |
| Usage event | 📄 From the source: A record emitted when creator content is used. This is the raw input to counting. |
| Counting pipeline | 📄 From the source: The end-to-end system that collects, deduplicates/classifies, and aggregates usage events for payment. |
| Data collection | 📄 From the source: Ingesting usage events from clients/services, then validating and filtering them. |
| Validation / filtering | 🧠 Engineering knowledge: Checking schema/fields, dropping known-bad events, and enforcing constraints before counting to protect accuracy. |
| Deduplication | 📄 From the source: Removing duplicated usage events so the same real-world action isn’t counted twice. |
| Classification rules | 📄 From the source: Rules that map events into “types” and define what counts as distinct usage and how it’s paid. |
| Aggregation | 📄 From the source: Summing deduplicated events into totals across dimensions (template, brand, event type, day, month, etc). |
| Dimension | 🧠 Engineering knowledge: A grouping key in analytics, e.g. `day_id`, `template_id`, `brand_id`, `event_type`. |
| OLTP | 📄 From the source: Online Transaction Processing DBs (like MySQL) optimized for many small reads/writes and transactional workloads. |
| OLAP | 📄 From the source: Online Analytical Processing DBs (like Snowflake) optimized for large scans, aggregations, and reporting. |
| MySQL | 📄 From the source: The initial OLTP database Canva used for counting and intermediate tables. |
| Amazon RDS | 📄 From the source: Managed database service where their MySQL ran; also used later as a service DB that receives exported results. |
| DynamoDB | 📄 From the source: A managed key-value/document database used to store raw usage events (collection stage) to ease storage scaling. |
| Round trip | 📄 From the source: Per-record DB interaction pattern: read a record, then write an updated counter (or updated row) back. |
| Sequential scan with pointer | 📄 From the source: A single-threaded worker that processes records in order using a “latest processed” pointer. |
| Backfill | 📄 From the source: Reprocessing historical data (often from backup) to fix undercounting or fill missing windows. |
| Overcounting | 📄 From the source: Counting events that should have been excluded, often due to new event types added upstream. |
| Undercounting | 📄 From the source: Missing events that should be counted, often due to source integration failures. |
| Misclassification | 📄 From the source: Assigning an event to the wrong type, changing payouts. |
| Processing delay | 📄 From the source: Pipeline falling behind due to workers stuck/slow; eliminated in the OLAP approach. |
| Horizontal scaling (storage) | 🧠 Engineering knowledge: Increasing capacity by adding partitions/shards/nodes instead of just “bigger box”; the article notes RDS didn’t do this automatically for them. |
| Partitioning | 📄 From the source: An example mechanism that MySQL RDS does not provide automatically for horizontal scaling. |
| OLAP storage/compute separation | 📄 From the source: OLAP systems like Snowflake can scale compute independently of storage. |
| Data replication pipeline | 📄 From the source: Canva data platform pipeline that reliably copies data from service DBs into the warehouse. |
| Data warehouse | 📄 From the source: The OLAP system (Snowflake) where large-scale transformations and aggregation run. |
| ELT | 📄 From the source: Extract + Load data into the warehouse, then Transform inside the warehouse (SQL/dbt). |
| dbt | 📄 From the source: A tool for defining scheduled transformations as SQL models and dependencies. |
| SQL view | 📄 From the source: Materialized intermediate outputs as views (logical layers) instead of persisted intermediate tables. |
| `GROUP BY` | 📄 From the source: SQL operation used to aggregate counts across dimensions. |
| Outer join reconciliation | 📄 From the source: Technique that compares “new” aggregates to “old” aggregates and overwrites output if changed, enabling reruns. |
| Unload / export | 📄 From the source: Moving computed results from Snowflake to service databases that can serve low-latency reads. |
| Amazon S3 | 📄 From the source: Object storage used as intermediate durable storage for exports. |
| Amazon SQS | 📄 From the source: Durable queue used to ensure exported data isn’t lost and can be processed reliably. |
| Rate limiting | 📄 From the source: Tuning ingestion throughput to avoid throttling the downstream service database. |
| Throttling | 📄 From the source: Downstream DB rejecting/slowdown when write throughput is too high (observed via CPU spikes). |
| Observability | 📄 From the source: Monitoring latency, throughput, DB workload, and missing data across pipeline components. |
| CI/CD (separate pipeline) | 📄 From the source: Transform jobs run as a separate service with their own release cycle and deployment pipeline. |

## TL;DR (5 bullets max)

- **Canva’s original MySQL + worker pipeline hit a scaling wall**: single-threaded scans and per-record DB round trips made counting (and backfills) slow and incidents painful.
- **They shifted counting from OLTP to OLAP** (Snowflake) and from incremental workers to **ELT/dbt SQL**, letting the warehouse do end-to-end recomputation.
- **Reruns became the primary recovery tool**: an **outer-join reconciliation** step overwrites prior aggregates when new recomputation differs.
- **Performance and ops improved materially**: billions of events aggregated in minutes, latency down from >1 day to <1 hour, incidents reduced to every few months.
- **The main new tradeoffs**: separate transformation release cycles, export/unload complexity (S3+SQS+rate limiting), and additional infra/observability surface.

## 1. Prerequisites — concepts you need first

### OLTP vs OLAP (and why this blog migrates)

**What it is:** OLTP systems (like MySQL) optimize for many small point reads/writes with transactions. OLAP systems (like Snowflake) optimize for big scans and aggregations.

**Why it matters here:** Canva’s early design did “counting” as millions/billions of tiny OLTP updates (round trips). Their later design rewrites counting as a small number of large OLAP queries.

**How it works (tiny example):**
- OLTP style: for each event row, `SELECT event` then `UPDATE counter SET count = count + 1`.
- OLAP style: load events into a table and run one query:

```sql
select template_id, count(*) as usage_count
from events
where event_type = 'TEMPLATE_USED'
group by template_id;
```

🧠 Engineering knowledge: The OLAP query is executed as a parallel scan + hash-aggregation across many partitions, which is why it can finish quickly even for huge N.

### ELT vs ETL (why transform in the warehouse)

**What it is:** ETL transforms before loading into the warehouse. ELT loads raw-ish data first, then transforms inside the warehouse.

**Why it matters here:** 📄 From the source: Canva chooses ELT so deduplication/classification/aggregation happens “end-to-end” in Snowflake via dbt SQL, reducing service-side code and intermediate persistence.

**How it works (tiny example):**
- Extract: copy JSON events from DynamoDB.
- Load: land them into `raw_usage_events`.
- Transform: create curated tables/views like `clean_usage_events`, `deduped_usage_events`, `daily_template_usages`.

### Deduplication + idempotency (count each real action once)

**What it is:** Deduplication removes duplicates. Idempotency means reprocessing does not change the outcome beyond the correct final result.

**Why it matters here:** 📄 From the source: Accuracy is top priority; duplicates and reruns must not inflate payouts.

**How it works (tiny example):** Suppose we decide that a “meaningful usage” key is:

💭 Assumption / hypothetical: `dedup_key = (month_id, template_id, design_id, user_id)`.

Events:
- `e1`: `(Apr, T7, D9, U1)`
- `e2`: duplicate retry of `e1`

Deduplication keeps one row per `dedup_key`. Then rerunning the pipeline produces the same deduped set, so aggregations are stable.

### SQL `GROUP BY` aggregation (turn events into payout totals)

**What it is:** `GROUP BY` collects rows that share keys and applies aggregates like `sum`, `count`.

**Why it matters here:** 📄 From the source: aggregation by dimensions (template, brand, event type, day) is the core “counting” output.

**How it works (tiny example):**

```sql
select day_id, template_brand, sum(usage_count) as usage_count
from daily_template_usages
group by day_id, template_brand;
```

📄 From the source: This is the exact style shown in the post (using dbt’s `ref('daily_template_usages')`).

### FULL OUTER JOIN reconciliation (why reruns can overwrite output)

**What it is:** A full outer join aligns rows from “new” and “old” aggregates even when one side is missing, letting you decide what to output.

**Why it matters here:** 📄 From the source: Canva uses an outer join to let reruns correct overcounting/undercounting/misclassification without manual DB surgery.

**How it works (tiny example):**

```sql
-- pseudocode
select
  coalesce(new.key, old.key) as key,
  case
    when new.count is null then 0
    else new.count
  end as output_count
from old
full outer join new using (key);
```

📄 From the source: If a row disappears in `new` (because misclassified events moved elsewhere), the output becomes 0.

### Exporting from OLAP to serving stores (why Snowflake isn’t your API DB)

**What it is:** Warehouses excel at batch analytics, not millisecond low-latency high-QPS serving. You often compute in OLAP then copy results to an OLTP serving DB.

**Why it matters here:** 📄 From the source: Canva built a scheduled worker to unload from Snowflake into service databases, using S3 + SQS for durability and rate limiting to avoid throttling.

**How it works (tiny example):** A worker queries Snowflake for “changed aggregates since last run”, writes files to S3, enqueues SQS messages, then a consumer applies writes into an RDS table.

## 2. The problem

📄 From the source: Canva needs to count creator-content usage accurately to pay creators.

- **Functional requirements (what it must do)**
  - 📄 From the source: collect usage events from many sources (browser, mobile, etc).
  - 📄 From the source: deduplicate and classify events according to rules that define “distinct usage” and payout logic.
  - 📄 From the source: aggregate usage counts by dimensions such as template or brand.
  - 📄 From the source: support backfills when data is missing (undercounting).

- **Non-functional requirements (how it must behave)**
  - 📄 From the source: **accuracy**: minimize data loss and overcounting.
  - 📄 From the source: **scalability**: billions/month and doubling every 18 months.
  - 📄 From the source: **operability**: incident handling + recovery must remain manageable as data grows.

- **Why the previous architecture broke**
  - 📄 From the source: processing was dominated by per-record DB round trips, making total work proportional to number of records.
  - 📄 From the source: sequential scans meant one bad record could stall the whole pipeline.
  - 📄 From the source: storage growth in MySQL RDS forced repeated vertical scaling and made maintenance/near-zero-downtime upgrades painful.

## 3. The solution at a glance

📄 From the source: The key shift is: compute end-to-end in OLAP (Snowflake) via ELT (dbt SQL), then export results to serving databases.

```mermaid
flowchart LR
  subgraph Producers[Event producers]
    W[Web browser]
    M[Mobile app]
    S[Backend services]
  end

  subgraph Collection[Stage 1, data collection]
    C[Collector, validation + filtering]
    DDB[(DynamoDB, raw events)]
  end

  subgraph Warehouse[Stage 2-3 in OLAP]
    RP[Replication pipeline]
    SF[(Snowflake, warehouse)]
    DBT[dbt scheduled transforms]
    V[Views and curated tables]
    AGG[(Monthly aggregates)]
  end

  subgraph Export[Unload to serving stores]
    EX[Export worker, queries Snowflake]
    S3[(S3, intermediate storage)]
    Q[SQS, durable queue]
    ING[Ingestion worker, rate-limited]
    RDS[(RDS/MySQL, serving DB)]
  end

  W --> C
  M --> C
  S --> C
  C --> DDB

  DDB --> RP --> SF
  SF --> DBT --> V --> AGG

  AGG --> EX --> S3 --> Q --> ING --> RDS
```

In one sentence: instead of “touching the OLTP database for every event”, Canva loads events into the warehouse, runs a small number of large SQL transformations to deduplicate and aggregate, and then exports the final counts to a serving database.

## 4. How it works — step by step

We’ll trace one concrete running example end-to-end.

### Running example: one template used in a design

💭 Assumption / hypothetical: A usage event schema (simplified):

```json
{
  "event_id": "evt_001",
  "ts": "2024-04-10T12:34:56Z",
  "user_id": "u_17",
  "design_id": "d_99",
  "content_type": "template",
  "template_id": "t_42",
  "template_brand": "BrandA",
  "raw_event_type": "TEMPLATE_APPLIED",
  "client": "web"
}
```

💭 Assumption / hypothetical: A “meaningful usage” for payment might be “a given user applies a template to a design at least once per day”, so duplicates/retries don’t multiply count.

### Numbered flow

1. **Event collection**
   - 📄 From the source: web/mobile/services send usage events.
   - 📄 From the source: the collector validates and filters events.
   - Output: accepted events are written to raw storage (DynamoDB).

2. **Replicate into the warehouse**
   - 📄 From the source: a data-platform replication pipeline loads service data into Snowflake.
   - Output: a raw-ish warehouse table like `raw_usage_events`.

3. **Extract JSON fields into columns**
   - 📄 From the source: DynamoDB JSON is not ideal for warehouse processing, so they project JSON properties into separate columns.
   - Output: a structured table/view like `usage_events_structured`.

4. **Deduplicate + classify**
   - 📄 From the source: deduplication removes duplicates, classification rules map into event types for payout.
   - Output: a deduped/classified dataset like `deduped_usage_events`.

5. **Aggregate**
   - 📄 From the source: group by dimensions like day/template/brand/event-type and sum counts.
   - Output: tables/views like `daily_template_usages` and then monthly aggregates.

6. **Reconcile (rerun-safe output)**
   - 📄 From the source: an outer join compares “new aggregate” vs “old aggregate” so output can be overwritten when recomputation differs.

7. **Export to serving DB**
   - 📄 From the source: a scheduled worker queries Snowflake, uses S3 + SQS, and rate-limits ingestion into a service DB.

### Sequence diagram

```mermaid
sequenceDiagram
  participant Client as Web or Mobile
  participant Collect as Collector
  participant DDB as DynamoDB
  participant Rep as Replication pipeline
  participant SF as Snowflake
  participant Dbt as dbt transforms
  participant Exp as Export worker
  participant S3 as S3
  participant Sqs as SQS
  participant Ingest as Ingestion worker
  participant Db as RDS/MySQL

  Client->>Collect: Emit usage event
  Collect->>Collect: Validate and filter
  Collect->>DDB: Store raw event
  Rep->>DDB: Read changes
  Rep->>SF: Load raw events
  Dbt->>SF: Run SQL models, extract, dedupe, aggregate
  Dbt->>SF: Write views and aggregate tables
  Exp->>SF: Query aggregates for export
  Exp->>S3: Write export files
  Exp->>Sqs: Enqueue export tasks
  Ingest->>Sqs: Consume tasks
  Ingest->>Db: Upsert counts, rate-limited
```

## 5. Deep dive — internals

### The original MySQL worker pipeline (why round trips hurt)

In simple terms: the first design did one small DB transaction per event (or per dedup row), which is simple to reason about but scales poorly at billions of rows.

📄 From the source: Their worker scanned sequentially with a pointer, reading each record and writing an increment.

Recreated flow (based on the text description):

```mermaid
flowchart TD
  P[Pointer: last processed id] --> W[Dedup worker, single-thread]
  W --> R1[(MySQL: usage events table)]
  W --> R2[(MySQL: deduplicated usage table)]
  W --> R3[(MySQL: aggregation counters table)]

  R1 -->|"read event"| W
  W -->|"write dedup/classification"| R2
  R2 -->|"scan dedup table"| A[Agg worker]
  A -->|"write +1 counter"| R3
```

🧠 Engineering knowledge: The bottleneck isn’t just “MySQL is slow”. The bottleneck is per-row coordination work:
- Network latency for each query.
- Transaction overhead and locking.
- Random I/O patterns (depending on schema and indexes).

📄 From the source: Even batching doesn’t change the order: you still do work proportional to N records, and batch size is a constant.

### Incident taxonomy (why “fixing data” is expensive)

In simple terms: when you persist lots of intermediate tables, bugs and rule changes force you to surgically repair multiple layers of derived state.

📄 From the source: Canva saw four incident types: overcounting, undercounting, misclassification, processing delay.

A useful mental model:
- **Overcounting** often means “a subset of events should not have existed in the counted dataset”.
- **Undercounting** often means “some source-of-truth events never reached the pipeline”.
- **Misclassification** means “events exist but are in the wrong bucket”.
- **Processing delay** is the pipeline falling behind, risking late payments.

📄 From the source: In the MySQL design, recovery required pausing the pipeline, manipulating dedup tables, and correcting aggregation tables, often taking days.

A compact view of the incident types and why intermediate tables make recovery expensive:

| Incident type | Typical trigger (from the post) | What’s broken | MySQL + intermediates recovery cost | OLAP + ELT recovery model |
|---|---|---|---|---|
| Overcounting | New event type should be excluded, consumers unaware | Too many rows enter dedup/agg | Pause pipeline, identify event type + window, delete/repair multiple derived tables | Rerun end-to-end after excluding the type, overwrite aggregates |
| Undercounting | New event type should be included but source doesn’t emit/forward it | Missing rows | Find missing window, collect from backup, backfill (days at scale) | Load missing source data, rerun end-to-end (still bounded by warehouse + export) |
| Misclassification | Rule changes or code bugs map events to wrong type | Rows in wrong bucket | Fix code, pause pipeline, recompute and repair downstream tables (days, cross-verify) | Fix rules and rerun, outer-join reconciliation clears obsolete counts |
| Processing delay | Worker stuck on unexpected data | Pipeline lag | Unstick worker, sometimes manual cleanup, backlog grows | 📄 From the source: eliminated in the OLAP approach |


### Why DynamoDB helped storage but not compute

In simple terms: moving raw events to DynamoDB can relieve MySQL storage pressure, but it doesn’t automatically reduce the number of per-event operations your pipeline executes.

📄 From the source: Canva migrated raw event storage to DynamoDB, which eased storage stress.

📄 From the source: They chose not to migrate the rest of the pipeline to DynamoDB because processing scalability would still be limited by DB round trips.

🧠 Engineering knowledge: DynamoDB is excellent for scalable key-based access patterns, but “scan everything and compute complex joins/aggregations” is exactly where warehouses shine.

A tiny worked example of the access-pattern mismatch:

- **Key-based lookup (good fit for DynamoDB):** “Give me event `evt_001`” or “all events for `design_id = d_99`”.
- **Scan + aggregate (poor fit for DynamoDB, great fit for OLAP):** “Count distinct meaningful usages per `template_brand` for the whole month.”

| Question you need to answer | DynamoDB shape | Warehouse shape |
|---|---|---|
| Fetch a specific event | `GetItem(event_id)` | `select * from events where event_id = ...` |
| Fetch recent events for one design | `Query(partition_key=design_id)` | `select * from events where design_id = ... and ts between ...` |
| Monthly payout aggregates across all templates/brands | Requires scanning huge keyspace + app-side aggregation | `group by` queries executed in parallel close to storage |

📄 From the source: Canva’s decision point was that moving storage to DynamoDB did not remove the *compute* problem, which was dominated by round trips and scan-heavy aggregation.


### The ELT warehouse pipeline (compute where scans are cheap)

In simple terms: instead of storing many intermediate OLTP tables and updating counters incrementally, they load events into Snowflake and express the pipeline as a DAG of SQL transformations.

📄 From the source: Extract + load into Snowflake uses a data replication pipeline.

📄 From the source: Transform is implemented as dbt scheduled jobs, with intermediate outputs as SQL views.

A typical dbt-style dependency chain (illustrative):

```mermaid
flowchart LR
  RAW[(raw_usage_events)] --> STR[usage_events_structured]
  STR --> VAL[validated_filtered_events]
  VAL --> DEDUP[deduped_classified_events]
  DEDUP --> DAILY[daily_template_usages]
  DAILY --> MONTH[monthly_template_usages]
  MONTH --> OUT[(final payout aggregates)]
```

🧠 Engineering knowledge: This changes your operational unit from “one event update” to “one transformation query”. You scale by allocating more warehouse compute for the query, not by scaling worker fleets that each hammer the DB.

### Extracting JSON into columns (making OLAP fast)

In simple terms: JSON is flexible but expensive to query at scale, so you denormalize commonly-used JSON fields into typed columns.

📄 From the source: They projected JSON properties into separate table columns for optimization.

💭 Assumption / hypothetical: Example:

```sql
select
  json_value(raw, '$.event_id') as event_id,
  to_timestamp(json_value(raw, '$.ts')) as ts,
  json_value(raw, '$.template_id') as template_id,
  json_value(raw, '$.template_brand') as template_brand,
  json_value(raw, '$.raw_event_type') as raw_event_type
from raw_usage_events;
```

### Deduplication and classification as SQL

In simple terms: dedup becomes “pick one row per dedup key”, and classification becomes “compute `event_type` via rules”.

📄 From the source: Deduplication removes duplicated usage events and applies classification rules.

💭 Assumption / hypothetical: SQL approach:

```sql
with ranked as (
  select
    *,
    row_number() over (
      partition by day_id, template_id, design_id, user_id
      order by ts asc
    ) as rn,
    case
      when raw_event_type in ('TEMPLATE_APPLIED') then 'TEMPLATE_USED'
      else 'EXCLUDED'
    end as event_type
  from validated_filtered_events
)
select *
from ranked
where rn = 1 and event_type != 'EXCLUDED';
```

🧠 Engineering knowledge: You still must be careful: rule changes can reclassify historical data, so the ability to recompute end-to-end is crucial.

### Aggregation in OLAP (why “in memory” changes everything)

In simple terms: warehouses scan columnar data in parallel and aggregate in memory, avoiding billions of network round trips.

📄 From the source: They can aggregate billions of records in minutes because computation is in memory, which is orders of magnitude faster than DB round trips.

Recreated “OLAP workflow” concept (based on text):

```mermaid
flowchart TD
  SF[(Snowflake storage)] --> WH[Compute warehouse]
  WH -->|"parallel scan"| AG[Hash aggregate, in memory]
  AG --> OUT[(Aggregated tables/views)]
```

🧠 Engineering knowledge: The OLAP execution plan typically uses:
- Partition pruning (when possible).
- Vectorized scans of compressed columnar blocks.
- Distributed hash aggregation grouped by keys.

### Outer-join reconciliation (making reruns fix output)

In simple terms: each run computes “the truth” from source data, then the final step overwrites the existing output when it differs.

📄 From the source: They compare prior aggregated results and new results using an outer join so old results are overwritten if different.

The rule table from the post:

| Event type | Old count | New count | Output |
| --- | --- | --- | --- |
| Event type A | X | X | X |
| Event type B | X | Y | Y |
| Event type C | null | X | X |
| Event type D | X | null | 0 |

💭 Assumption / hypothetical: A concrete SQL sketch for the logic:

```sql
with new as (
  select key_cols..., sum(usage_count) as new_count
  from recomputed
  group by key_cols...
),
old as (
  select key_cols..., usage_count as old_count
  from prior_output
)
select
  coalesce(new.key1, old.key1) as key1,
  coalesce(new.key2, old.key2) as key2,
  case
    when new.new_count is null then 0
    else new.new_count
  end as usage_count
from old
full outer join new
  on old.key1 = new.key1 and old.key2 = new.key2;
```

📄 From the source: This is how rerunning clears obsolete counts (for example, event type D becomes 0 if it disappears in new output due to reclassification).

### Exporting results (Snowflake → S3 → SQS → RDS)

In simple terms: Snowflake is great for computing big aggregates, but downstream services need low-latency reads and controlled writes. So export in batches with durable handoff.

📄 From the source: Canva built a scheduled worker to query Snowflake periodically and chose S3 as intermediary storage, integrated with SQS for durability.

📄 From the source: The hard part was optimizing ingestion query and tuning the rate limit so ingestion is fast enough but doesn’t throttle service DBs.

Recreated export path:

```mermaid
flowchart LR
  SF[(Snowflake)] --> EX[Export worker]
  EX --> S3[(S3 files)]
  EX --> Q[SQS messages]
  Q --> ING[Ingestion worker]
  ING --> RDS[(RDS/MySQL)]
  ING -->|"rate limited writes"| RDS
```

🧠 Engineering knowledge: S3 + SQS gives you durable “store then signal” semantics:
- If ingestion crashes, messages can be retried.
- If export produces a file, consumers can re-read it.
- You can throttle consumers by controlling concurrency.

### Operability shifts (what got simpler, what moved)

In simple terms: the OLAP approach removes a class of incidents (processing delay) and replaces “manual DB surgery” with “rerun the pipeline”, but introduces new operational areas (transform deploys + exports).

📄 From the source: They reduced incidents, eliminated processing delay incidents, and reduced the need to log into DBs to patch data.

📄 From the source: But they added complexity: separate transformation services and additional observability work.

A “before vs after” operability checklist (what simplified, what moved elsewhere):

| Area | MySQL workers + intermediates | OLAP + ELT/dbt pipeline |
|---|---|---|
| Fixing wrong derived data | Manual DB surgery across multiple tables | 📄 From the source: rerun end-to-end, overwrite output via reconciliation |
| Processing stalls | 📄 From the source: sequential scan could block following records | 📄 From the source: processing-delay incidents removed |
| Rule changes | Reprocess and repair multiple layers | Change SQL rules/models and rerun |
| Deploy cadence | One service codebase | 📄 From the source: separate transformation service + CI/CD, compatibility constraints |
| New bottleneck | OLTP query load + storage growth | 📄 From the source: export/unload tuning and downstream throttling risk |

Recreated “recovery action” diagram:

```mermaid
flowchart LR
  I[Incident detected] --> CH{Cause}
  CH -->|"wrong rules or bad derived output"| RR[Rerun ELT pipeline]
  RR --> RJ[Outer-join reconciliation]
  RJ --> OUT[(Overwrite aggregates)]
  CH -->|"missing source data"| BK[Backfill raw events]
  BK --> RR
```


## 6. Scaling & performance math

All numbers below are illustrative unless explicitly marked as from the source.

### Why per-record DB round trips don’t scale

📄 From the source: The MySQL approach required at least one read + one write per usage record and had O(N) queries.

💭 Assumption / hypothetical: Suppose you process 3 billion events/month.
- If you do 2 queries per event, that is 6 billion queries/month.
- Even at an optimistic average of 2 ms per query round trip end-to-end (network + server + commit), total wall-clock query time is:

\[
6\times 10^9 \text{ queries} \times 0.002 \text{ s/query} = 1.2\times 10^7 \text{ s} \approx 139 \text{ days}
\]

🧠 Engineering knowledge: You can parallelize, batch, and tune, but the core issue remains: “coordination per row” dominates. The OLAP approach replaces billions of tiny operations with a small number of large operations.

### Why OLAP makes “billions in minutes” plausible

📄 From the source: They aggregate billions in a few minutes because computation is in memory and storage/compute are separable.

💭 Assumption / hypothetical: If the warehouse scan rate is 5 GB/s per compute cluster (varies widely), scanning 2 TB of columnar-compressed event data is ~400 seconds (~7 minutes), leaving time for aggregation in a “few minutes” ballpark with sufficient compute.

🧠 Engineering knowledge: Warehouses also cache, prune partitions, and operate on compressed formats, so the effective scan volume can be much lower than raw JSON size.

### Pipeline latency improvement

📄 From the source: End-to-end pipeline latency dropped from **over a day** to **under 1 hour**.

🧠 Engineering knowledge: This is a common pattern when moving from sequential incremental batch workers to warehouse-native parallel queries: “daily job” becomes “hourly job” or faster, until exports to serving DB become the dominant delay.

### 10× / 100× growth thought experiment

📄 From the source: Usage doubled every 18 months (exponential growth). 10× eventually happens.

💭 Assumption / hypothetical:
- At 10× event volume, your storage grows 10× and compute required for full recomputation grows roughly 10× (assuming similar query complexity).
- In OLAP, you often respond by scaling compute warehouses (more nodes/bigger cluster) for the heavy transformations, then optimizing the export step and rate limits.
- At 100×, export/unload often becomes the bottleneck first: you may need to redesign serving (for example, pre-aggregating to smaller grain, partitioned writes, or different serving stores).

## 7. Design decisions & alternatives

📄 From the source: Canva chose Snowflake for most regions because it was already their primary data warehouse and they had strong infra support.

### Option comparison (counting at scale)

| Approach | Pros | Cons | When to choose |
|---|---|---|---|
| OLTP incremental counters (MySQL workers) | Simple mental model, pointer shows progress | 📄 From the source: per-record round trips, hard incident recovery, storage growth pain | Small scale, early stage, low volume, when correctness debugging needs per-row traceability |
| Key-value store (DynamoDB everywhere) | Scalable storage for raw events, managed ops | 📄 From the source: hard to avoid round trips for compute-heavy scans/aggregations | When access is key-based and you don’t need complex aggregations across huge history |
| OLAP ELT (Snowflake + dbt) | 📄 From the source: compute/storage scaling, fast aggregation, recomputation for recovery, less service code | Export complexity, separate release cycles, warehouse cost, needs strong data platform | When batch recomputation + complex aggregation is the core workload |
| Streaming compute (Kafka + Flink/Spark) | Low latency, continuous updates, can do stateful dedup | Operational complexity, hard correctness for late/out-of-order, state management | When you truly need near-real-time counts and can invest in streaming ops |
| Hybrid (streaming for near-real-time + OLAP for correctness) | Fast “approx” + nightly correct | Two pipelines to reconcile | When product needs real-time dashboards but payments require audited monthly truth |

🧠 Engineering knowledge: For payout systems, recomputation + auditability is often more valuable than microsecond freshness.

## 8. Failure scenarios & operations

📄 From the source: Canva’s key incident types are overcounting, undercounting, misclassification, and (previously) processing delay.

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Overcounting (new event type should be excluded) | 📄 From the source: discovered when consumers realize wrong type included; also via anomaly monitoring | Overpay creators, loss of trust | 📄 From the source: identify event types, pause pipeline, remove from dedup/aggregation or rerun end-to-end in OLAP | Strong event-type contracts, validation allowlists, monitors on event-type distribution |
| Undercounting (missing events) | 📄 From the source: “missing window” analysis; monitors on source vs sink counts | Underpay creators, delayed payments | 📄 From the source: collect from backup, backfill (can take days in old system); in OLAP rerun once data is present | Backup sources, replication reliability, end-to-end reconciliation checks |
| Misclassification (rules/bugs) | 📄 From the source: often from rule changes; detected via audits | Mis-payout across types | 📄 From the source: fix code/rules, rerun pipeline end-to-end; outer join clears obsolete counts | Tests for rule changes, versioned rules, data quality checks |
| Processing delay (worker stuck) | Lag metrics, pointer not advancing | Late aggregates, delayed payments | 📄 From the source: eliminated in OLAP approach | Avoid per-record sequential processing; robust validation |
| Replication lag/failure into warehouse | Data freshness checks, replication alerts | Aggregates stale/incomplete | Retry replication, rerun transforms after catch-up | Redundant pipelines, idempotent loads, SLAs |
| dbt transform job failure | Job monitoring/alerts | Missing or partial outputs | Fix query/schema, rerun job DAG | CI for dbt, staged rollouts |
| Export overload throttles RDS | 📄 From the source: CPU spikes when throughput too high | Serving DB instability | Tune rate limits, optimize queries | Backpressure, adaptive throttling, partitioned upserts |
| Schema change incompatibility | Deploy pipeline errors | Broken transforms/export | Coordinate releases across services | 📄 From the source: compatibility planning due to separate release schedule |

## 9. Critical evaluation

- **Strengths**
  - 📄 From the source: Huge speedup: billions aggregated in minutes, latency <1 hour.
  - 📄 From the source: Recovery becomes “rerun” instead of manual data surgery.
  - 📄 From the source: Less data persisted (>50% reduction) and less service code (thousands of lines removed).

- **Weaknesses / hidden assumptions**
  - 🧠 Engineering knowledge: Reruns only fix output if the source data is accurate and complete. If upstream emits wrong events, the warehouse will compute wrong answers faster.
  - 🧠 Engineering knowledge: Outer-join reconciliation can hide mistakes if you don’t also preserve audit trails (what changed, why changed).
  - 🧠 Engineering knowledge: Warehouse cost can grow with volume and recomputation frequency; you need cost controls.
  - 📄 From the source: Separate transform services and release schedules reduce flexibility and increase CI/CD overhead.

- **Potential improvements (hypothetical)**
  - 💭 Assumption / hypothetical: Make classification rules explicitly versioned by month, and store rule version in outputs to improve auditability.
  - 💭 Assumption / hypothetical: Add “data contracts” for event producers (schema + allowed event types) with automated gating.
  - 💭 Assumption / hypothetical: Use incremental warehouse models (where safe) to reduce recomputation cost, while keeping a periodic full recompute for correctness.

## 10. Interview angle (Staff / Principal)

### How to present this design

- Start with the domain: payout correctness at huge volume.
- State the core tension: accuracy + operability vs scale.
- Explain why OLTP increment-per-event breaks: per-row round trips and layered derived tables make incidents expensive.
- Explain the key move: warehouse-native recomputation (ELT) + rerun-safe reconciliation + export to serving DB.
- Finish with tradeoffs: separate release cycles, export throttling, infra/observability overhead.

### Follow-up questions (with model answers)

1) **Why not just shard/partition MySQL harder?**

<details><summary>Answer</summary>
📄 From the source: They saw MySQL RDS scaling pain and constant resizing. 🧠 Engineering knowledge: Sharding can scale storage, but the per-event update pattern still costs huge coordination. It also increases operational complexity (routing, rebalancing, hot shards) and doesn’t make recomputation/backfills easy.
</details>

2) **How does rerunning fix misclassification without manual cleanup?**

<details><summary>Answer</summary>
📄 From the source: They recompute aggregates from source and use an outer join to overwrite old results. If an event type disappears from the new computation, the join logic outputs 0 (clearing obsolete counts). If counts change, new values replace old.
</details>

3) **What are the new failure modes after moving to Snowflake + dbt?**

<details><summary>Answer</summary>
🧠 Engineering knowledge: Transform job failures, schema evolution mismatches, replication lag, and export bottlenecks become primary. 📄 From the source: They specifically call out transformation release schedule compatibility, and export tuning to avoid RDS throttling.
</details>

4) **How would you validate counting accuracy in production?**

<details><summary>Answer</summary>
🧠 Engineering knowledge: Use reconciliation checks between sources and warehouse (counts by event type/day), anomaly detection on distribution shifts, sampling audits (raw events vs deduped outputs), and end-to-end invariants (for example, non-negative counts, monotonic monthly totals once the month is closed). “Observe from day 1” is explicitly recommended in the post.
</details>

5) **Why export to an OLTP database at all? Why not query Snowflake directly?**

<details><summary>Answer</summary>
📄 From the source: OLAP systems are not good at serving large volumes of millisecond low-latency requests. 🧠 Engineering knowledge: Using Snowflake as a serving store typically yields higher latency and cost per request; OLTP is optimized for that access pattern.
</details>

6) **If usage doubles every 18 months, what becomes the bottleneck next?**

<details><summary>Answer</summary>
🧠 Engineering knowledge: Often export/unload and downstream serving writes become the bottleneck earlier than warehouse compute. You may need more aggressive pre-aggregation, partitioned writes, or a different serving store, plus cost controls on recomputation.
</details>

### Common mistakes

- Treating “move to OLAP” as only a performance decision, ignoring operability (reruns, incident recovery).
- Not designing for schema evolution across producers, transforms, and exporters.
- Underinvesting in observability of the replication and export edges.

## 11. Key insights & reusable patterns

- Replace per-row updates with set-based computation: one big query can be more reliable than billions of tiny transactions.
- Design for reruns: idempotent loads + recomputation lets you recover from rule bugs and partial failures.
- Separate compute from storage: use systems that let you scale compute for heavy transforms without reshaping storage.
- Export is a first-class pipeline: treat Snowflake-to-serving as its own system with backpressure, durability, and monitoring.

## 12. Common misconceptions

- “OLAP databases can replace OLTP serving DBs.” 📄 From the source: They explicitly say OLAP is not good at serving huge low-latency request volumes.
- “Batch recomputation means you can ignore data quality.” 🧠 Engineering knowledge: recomputation amplifies upstream mistakes if not validated.
- “Views mean no operational cost.” 🧠 Engineering knowledge: views reduce stored intermediates, but you still pay compute cost at query time and must manage dependencies.

## 13. Revision cheat sheet

- Problem: payout counting must be accurate, scalable, operable at billions/month.
- Old design: MySQL + sequential workers + intermediate tables → round trips + slow backfills + painful incident recovery.
- New design: ELT into Snowflake + dbt SQL transforms + rerun-safe outer-join reconciliation + export to serving DB via S3/SQS.
- Why it works: set-based parallel aggregation in OLAP, fewer moving parts in service code, reruns fix derived data.
- Main tradeoffs: transform release schedule, export throttling, infra/observability surface, warehouse cost.

## 14. Self-test questions

1) Why is O(N) round trips the wrong scaling model at billions/month?
<details><summary>Answer</summary>
Because latency and transaction overhead per operation dominate; even small per-query overhead multiplied by billions becomes infeasible. OLAP replaces billions of operations with a few parallel scans and aggregations.
</details>

2) What incident types did Canva describe, and which one disappears with the OLAP design?
<details><summary>Answer</summary>
📄 From the source: overcounting, undercounting, misclassification, processing delay. Processing delay incidents are removed in the OLAP approach.
</details>

3) What does the outer join reconciliation step accomplish?
<details><summary>Answer</summary>
📄 From the source: it compares new vs old aggregates and overwrites output when different, so reruns can fix overcounting/undercounting/misclassification without manual DB edits.
</details>

4) Why did Canva not migrate the whole pipeline to DynamoDB?
<details><summary>Answer</summary>
📄 From the source: storage scaling would improve, but processing scalability would still be constrained by per-record database round trips.
</details>

5) What extra system do you need once you compute in OLAP but serve from OLTP?
<details><summary>Answer</summary>
An export/unload pipeline with durability (S3/SQS), rate limiting/backpressure, and monitoring so downstream DBs do not throttle.
</details>

6) What is the key tradeoff of running dbt transforms as a separate service?
<details><summary>Answer</summary>
📄 From the source: less flexibility due to a different release schedule and the need to coordinate schema changes, plus extra CI/CD cost.
</details>

7) What does “observe from day 1” mean in this context?
<details><summary>Answer</summary>
📄 From the source: monitor latency/throughput of unload, RDS workload, and potential missing data across the pipeline so problems are detected quickly.
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Title + framing | Scaling to count billions, content usage counting for payments | 📰 plain English intro; §2 |
| Creators program | Usage used to pay creators | 📰 intro; Keywords `Canva Creators` |
| Growth rate | Usage doubled every 18 months; billions/month | 📰 intro; §6 |
| Challenges bullets | Accuracy, scalability, operability | 📰 intro; §2 |
| “The Solution” bullets | Move OLTP→OLAP; workers→ELT | 📰 “Where they ended up”; §3 |
| Performance result | Billions aggregated in minutes | 📰 “Where they ended up”; §6 |
| Incident reduction | Incidents from 1+/month worst to 1 every few months | 📰 “Where they ended up”; TL;DR |
| Pipeline stages list | Collection, dedup/classify, aggregation | 📰 “Where they ended up”; Keywords; §4 |
| MySQL initial architecture | Workers, persisted intermediates | 📰 “How they started”; §5 “original pipeline” |
| Processing scalability section | Sequential scan with pointer; per-record read+write; O(N) | 📰 processing; §5; §6 |
| Batching note | O(N/C) still O(N) | 📰 processing; §5 |
| Multi-threading tradeoff | More complexity, harder troubleshooting | 📰 processing; §6 (round trips); §7 |
| Incident handling intro | Troubleshooting required DB fixes | 📰 incident handling; §5 incident taxonomy |
| Overcounting | New event type should be excluded, recovery steps | 📰 incident handling; §8 |
| Undercounting | Missing event type, find window, backup, backfill days | 📰 incident handling; §8 |
| Misclassification | Rules change, wrong type affects payout, recovery days | 📰 incident handling; §5; §8 |
| Processing delay | Worker stuck on unexpected data delays downstream | 📰 incident handling; §8 |
| Storage consumption chart | RDS doesn’t horizontally scale, doubled size every 8–10 months | 📰 storage; §2; Keywords |
| Storage numbers | ~500 GB free storage drop in 6 months, several TB total | 📰 storage; §2 |
| DynamoDB migration | Moved raw events to DynamoDB, eased stress | 📰 DynamoDB; §5 |
| Not migrating rest to DynamoDB | Compute still round-trip bound | 📰 DynamoDB; §7 |
| Simplify using OLAP + ELT | End-to-end calc from source; drastic; month data twice larger | 📰 OLAP shift; §5 |
| Snowflake selection | Chosen for most regions, existing infra | 📰 OLAP shift; §7 |
| Extract and load | Replication pipeline from data platform, reliability vital | 📰 extract/load; §4; §5 |
| Transform with dbt | SQL scheduled jobs, views as intermediate outputs | 📰 transform; §5 |
| JSON projection | Extract JSON fields into columns | 📰 major steps; §5 |
| Dedup + aggregate with GROUP BY | Rule-based dedup and GROUP BY aggregation | 📰 transform; Prereqs; §5 |
| OLAP scalability diagram | Storage/compute separation, compute in memory | 📰 improvements; §5; §6 |
| Latency improvement | Pipeline latency from >1 day to <1 hour | 📰 improvements; §6 |
| Ops improvement | No processing delay, rerun end-to-end fixes | 📰 reduced ops; §5; §8 |
| Outer join diagram + rules table | Outer join overwrites old output, sets missing to 0 | §1 prereq; §5 reconciliation |
| Simplified data/codebase | >50% less data, thousands of lines removed, incidents down | 📰 simplified; TL;DR; §9 |
| Challenges: transformation | Separate service, compatibility + separate CI/CD | 📰 challenges; §8; §10 |
| Challenges: unload | OLAP not good for low latency, S3+SQS, rate limit, CPU spikes | 📰 challenges; §5 export; §8 |
| Challenges: infra complexity | More infra + observability due to tooling | 📰 challenges; §8 |
| Conclusion lessons: simplicity | Fixing code easier than fixing data, reduce intermediates | 📰 conclusion; §11 |
| Conclusion lessons: pragmatic start | MySQL served first 2 years, then scale forced change | 📰 conclusion; §7 |
| Conclusion lessons: observe day 1 | Monitor latency/throughput/RDS/missing data | 📰 conclusion; §8 |
| Acknowledgements | Names thanked | (Not technically relevant to architecture, intentionally omitted) |

## References

- 📄 From the source: [Scaling to Count Billions](https://www.canva.dev/blog/engineering/scaling-to-count-billions/)
