# From Big Data to Better Data: Ensuring Data Quality with Verity — Explained

> **Source:** [From Big Data to Better Data: Ensuring Data Quality with Verity](https://eng.lyft.com/from-big-data-to-better-data-ensuring-data-quality-with-verity-a996b49343f6) · Lyft · Oct 3, 2023
> **Concept:** 06-data-platforms-and-batch-compute
> **Related sources used:** none
> **Access notes:** Source was provided as a cached full-text export at `sources/cache/lyft-verity-data-quality.md` (images not fetched; diagrams recreated from text).
> **Reading time:** ~55 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: Lyft argues that **data quantity is no longer the boundary**, because modern data platforms can generate, transform, store, and analyze data at petabyte scale. The new boundary is **data quality**.

📄 From the source: They define data quality (for Verity) as:
- Being usable as intended, and being **semantically correct, consistent, complete, unique, well-formed, and timely**.

📄 From the source: They also emphasize that **where** you measure quality matters:
- During event generation you can quickly validate “shape” issues like well-formedness and completeness.
- Streaming compute enables more complex checks (for example, windowed semantic correctness).
- Orchestration can check timeliness (partition landing times).
- Warehouse batch analytics is comprehensive but slower, and is the focus of this post.

📄 From the source: Lyft’s biggest consumable data source is their **Hive data warehouse**, used for analysis and experimentation. They connect Hive quality directly to the business:
- Marketplace ML models rely on accurate trends, e.g. predicting ride price or coupon utilization.

📄 From the source: They outline a simplified “Analytic Event Lifecycle”:
1. Services generate analytic event records for units of work (customer interactions, state changes).
2. Events are logged asynchronously at **millions per second**.
3. Events flow through **Kafka** (streaming platform).
4. **Flink** (streaming compute) processes streams and writes data into **Hive**.
5. After landing in Hive, **Airflow ETLs** create derived datasets.
6. Analysts run analysis and model-training data is extracted.

📄 From the source: They give three real examples of “bad data” mapped to their quality definition:
1. **Completeness**: `core.rider_events` has records with `session_id = null`, caused by a bug in a **TrinoSQL** transformation inside Airflow.
2. **Semantic correctness**: `core.rider_events` shows a drastic increase in cancels volume “today,” caused by a bug in the origin web service creating the event.
3. **Timeliness**: `raw_events.bike_sessions` should land in Hive within **5 minutes** of generation, but a Flink backup causes records to arrive **30 minutes late**.

📄 From the source: Consequences were concrete and expensive:
- Tainted experimentation metrics.
- Inaccurate ML features.
- Flawed executive dashboards.
- Slow troubleshooting because there was no unified measurement or centralized result repository.
- Higher backfill cost (late detection means bigger backfills).
- Inefficient data discovery (hard for consumers to decide which datasets are trustworthy).

📄 From the source: Lyft’s response was to build **Verity**, an in-house platform and “center of all things related to data quality” at Lyft.

📄 From the source: The “user story” they want is:
- Producers and consumers define checks and verify data when it is produced or before it is consumed inside **Airflow** or **Flyte**.
- Science/product teams can schedule checks on a fixed schedule too.
- If a “contract” is breached, stakeholders get alerted with a link to **result history UI** for fast debugging.
- The UI has **full-text search** over checks by dataset or owning team, to show coverage and past performance.

📄 From the source: They list explicit design goals:
- Make adding checks, viewing result histories, and receiving alerts easy and transparent.
- Avoid tight coupling to one orchestration engine, data store, or compute technology.
- Be reliable and fault-tolerant.
- Scale for extreme request-volume spikes (especially from daily event-processing ETLs).

📄 From the source: They define core concepts:
- **Check Definition**: user config for a data quality contract + who to notify.
- **Check Result**: numeric measurement, boolean pass/fail, and run metadata.
- **Check Development**: interactive creation/testing via VerityCLI.
- **Check Orchestration**: how a configured check is dispatched.
- **Check Execution**: how Verity services run it after dispatch.
- **Verity UI**: website to view definitions and results.

📄 From the source: A Check Definition is a user-written YAML with:
- **Query**: returns a numeric measurement (count/average) written in raw SQL or a DSL (SQL-less shorthand).
- **Condition**: converts the numeric result into pass/fail (fixed threshold or statistical).
- **Metadata**: name, UUID, ownership info, tags (semantic groupings like `ML-feature`).
- **Notifier**: recipients (PagerDuty, Slack, email).

📄 From the source: They show three example definitions that map to the earlier “bad data” examples:
- Completeness: count rows in `hive.core.rider_events` where `session_id` is null, require max=0.
- Semantic correctness / anomaly: canceled rides today must be within **±3 standard deviations** of the **90-day** historic mean. Dispatched daily at **4 AM** using a CRON expression in the definition.
- Timeliness: ensure no entries where Hive `last_updated_ms` is more than **5 minutes** later than `occurred_at_ms`.

📄 From the source: To develop definitions, they built **VerityCLI**:
- It can validate, backtest, and backfill checks across date ranges interactively before committing.
- The same validation runs on each PR via **GitHub CI Actions**, to prevent bad config landing.

📄 From the source: They include a concrete CLI backtest output for the completeness check:
- SQL executed: `COUNT(*)` from `hive.core.rider_events` for a given `ds` where `session_id IS null`.
- Result set: `2.00`
- Maximum allowed: `0.00`
- Check result: `FAILURE`
- Command runtime: **2.176988840103149 seconds**.

📄 From the source: For orchestration, they support:
- **Airflow** and **Flyte** via `VerityAirflowOperator` and `VerityFlyteOperator`.
  - Operators dispatch checks and poll results.
  - They are “delegators,” adding typed exceptions and retry strategies, delegating core logic to a shared **VeritySDK**.
- A “blocking” Airflow mode to halt a DAG when a check fails, preventing bad data from promoting to production.
  - They name this the **Stage-Check-Exchange** pattern: write to staged schema → run blocking check → exchange/promote if it passes.
- **Verity Scheduled Checks**: checks scheduled by Verity’s own scheduler for users who don’t use ETL tooling, configured by adding CRON into the Check Definition.

📄 From the source: For execution, Verity is an asynchronous compute engine with four backend services:
- **Scheduler**
- **API Server**
- **Executor**
- **Notifier**

📄 From the source: High-level architecture decisions:
- The API Server writes a message to a **Check Queue** using **SQS** (SimpleQueueService).
- Check Results are read/written by `check_id` and time, so they use **DynamoDB** as a key-value NoSQL store for low latency and scalability with schema flexibility.
- Executor consumes from Check Queue, runs **TrinoSQL** via a compute gateway, evaluates condition, and stores results.
- On failure, executor drops a message into a **Notifier Queue** (also SQS).
- Notifier consumes and sends notifications.
- They isolate traffic by deploying **one Check Queue + Executor pair per traffic grouping** (e.g., Airflow-Blocking vs VerityCLI) to keep blocking checks fast and prevent interference.
- They prefer retrying flaky notification dependencies independently, rather than re-running expensive SQL.
- “Client errors” from bad SQL page the author and prevent broken checks from piling up.

📄 From the source: The UI is positioned as a “data discovery” surface:
- Homepage with full-text search over Check Definition metadata.
- Aggregations like owning team, table name, tags.
- Alert links deep-link to result history for fast context.

📄 From the source: They conclude with concrete outcomes (“wins so far”):
- Support for **70+ teams**.
- Coverage of **2,500 Hive tables**.
- **140,000 data quality validations per week**.
- Prevented **13,000+ production data incidents to date** by verifying data as it’s created and before release.
- Reduced incident duration via quick alerting + centralized history UI.
- Reduced time for scientists/analysts in data discovery via holistic coverage view.

📄 From the source: They close with directions for future expansion:
- “Real-time Checks” closer to event production (almost instant time-to-detect).
- Statistical anomaly detection at scale using **Apache Spark** and Python data science libraries to reduce human burden in check development.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Data quality | Fitness-for-use of data, expressed as semantic correctness, consistency, completeness, uniqueness, well-formedness, and timeliness. |
| Semantic correctness | Whether values “mean the right thing” (e.g., cancel counts reflect reality, not a producer bug). |
| Consistent | Data agrees with itself across records/partitions and doesn’t contradict invariants. |
| Complete | Required fields exist (e.g., `session_id` not null). |
| Unique | The same real-world event isn’t duplicated in the warehouse beyond expectations. |
| Well-formed | Data matches required schema/format (types, ranges, required columns). |
| Timely | Data arrives within a defined freshness window (e.g., within 5 minutes). |
| Data platform | End-to-end tooling to generate, transport, store, transform, and analyze data at scale. |
| Hive | A data warehouse technology used at Lyft as their main consumable store for analytics/experimentation. |
| Data warehouse | Centralized analytical store optimized for large scans and batch analytics rather than OLTP. |
| Analytic event | An asynchronous record describing a unit of work (interaction/state change) for later analysis. |
| Kafka | Distributed event streaming platform used as the transport layer for analytic events. |
| Flink | Streaming compute framework used to process events and write them to Hive. |
| Airflow | Workflow orchestrator used to run ETLs that create derived datasets in Hive. |
| ETL | Extract-Transform-Load pipelines that convert raw data into cleaner derived datasets. |
| Derived dataset | A table/view produced from other tables (e.g., `core.rider_events`) for easier consumption. |
| TrinoSQL | SQL dialect/runtime used for transformations and for Verity query execution. |
| Backfill | Recomputing historical data (e.g., rerunning an ETL or check across prior partitions) after a fix. |
| Verity | Lyft’s in-house platform for defining, running, storing, and alerting on data quality checks. |
| Check | A data quality contract that produces a numeric measurement and a pass/fail outcome. |
| Check Definition | A YAML configuration describing query, condition, metadata, and notification targets. |
| YAML | Human-readable config format used for check definitions. |
| UUID | Globally unique identifier used to refer to a check (`check_id`). |
| Tag | Metadata label used to group checks by meaning (e.g., `ML-feature`). |
| DSL | Verity’s “SQL-less” shorthand language for common query patterns. |
| Condition | Rule that maps query result → pass/fail (fixed threshold or statistical). |
| Fixed threshold | Condition like “count must be ≤ 0.” |
| Z-score | Statistical measure in standard deviations from a mean, used for anomaly-style checks. |
| Cron | Schedule expression for running periodic checks (e.g., 4 AM daily). |
| VerityCLI | CLI tool used to validate/backtest/backfill check definitions before committing them. |
| GitHub CI Actions | Automated PR checks used here to validate configuration changes. |
| Orchestration | Triggering and coordinating check runs from Airflow/Flyte or Verity’s scheduler. |
| DAG | Directed acyclic graph of tasks in Airflow (ordering and dependencies). |
| VerityAirflowOperator | Airflow operator that dispatches a check and polls for results. |
| VerityFlyteOperator | Flyte operator with the same purpose for Flyte workflows. |
| VeritySDK | Shared library containing the core logic used by operators to dispatch/poll checks. |
| Stage-Check-Exchange | Pattern: write data to staged schema, run blocking checks, then promote to production. |
| Asynchronous compute engine | Pattern where work is queued and executed by workers, decoupled from requestors. |
| API server | Service that receives “run check” requests and persists results, but does not run queries itself. |
| Executor | Worker service that consumes queued checks, runs queries, evaluates conditions, and writes results. |
| Notifier | Worker service that consumes failure events and sends notifications (Slack/PagerDuty/email). |
| SQS | AWS message queue used for the check queue and notifier queue to buffer spikes and retry failures. |
| DynamoDB | AWS NoSQL key-value store used for low-latency storage of results indexed by id and time. |
| Traffic grouping | Operational isolation approach: separate queue+executor pairs per workload class (blocking vs CLI). |
| Full-text search | UI capability to find check definitions by dataset/team, enabling data discovery/coverage views. |
| Incident | Production data issue that impacts metrics/models/dashboards and requires investigation/backfills. |
| Observability | Visibility into system behavior and quality status via centralized histories, alerts, and UI. |

## TL;DR (5 bullets max)

- **Verity is Lyft’s centralized data quality platform** for Hive: teams define checks as YAML contracts, run them via Airflow/Flyte or a scheduler, store results, and alert on breaches.
- **They make quality actionable** by mapping checks to concrete dimensions (completeness, semantic correctness, timeliness) and tying them to blocking release gates (Stage-Check-Exchange).
- **Execution is asynchronous and decoupled**: API server enqueues checks to SQS, executors run TrinoSQL, results go to DynamoDB, failures trigger notifier workers.
- **They scale and isolate workloads** with queue+executor pairs per traffic grouping so “blocking” checks stay fast during spikes.
- **Reported impact:** 70+ teams, 2,500 Hive tables, 140k validations/week, 13k+ incidents prevented.

## 1. Prerequisites — concepts you need first

### Data quality dimensions (completeness, semantic correctness, timeliness)
**What it is:** A checklist of “ways data can be wrong.” Completeness is about missing required values, semantic correctness is about meaning being wrong, timeliness is about freshness.
**Why it matters here:** Verity’s checks are *implemented* as measurable versions of these dimensions.
**How it works (tiny example):** Suppose `rides` table has 3 rows for `ds=2023-10-15`. If 1 row has `session_id=NULL`, then a completeness metric is `count_null_session_id = 1`. A fixed-threshold rule `max=0` fails.

### Batch vs streaming validation
**What it is:** Streaming checks evaluate data “in flight” (seconds), batch checks evaluate after landing in the warehouse (minutes/hours).
**Why it matters here:** The post focuses on Hive batch analytics because it’s comprehensive, but it’s slower than upstream checks.
**How it works (tiny example):** A streaming job can compute “cancels per minute” windows; a batch job can compute “cancels today compared to 90-day history” using warehouse partitions.

### Partitions and `ds` (date-stamped warehouse layouts)
**What it is:** Many warehouses partition data by date (often called `ds`) so queries can target a slice quickly.
**Why it matters here:** VerityCLI backtests a check for a specific date and shows SQL filtering by `ds = 'YYYY-MM-DD'`.
**How it works (tiny example):** If a table is partitioned by day, `WHERE ds='2023-10-15'` reads only that day’s partition instead of scanning all history.

### Asynchronous queues and worker pools (SQS mental model)
**What it is:** A queue buffers tasks; workers consume tasks at their own pace. This decouples producers from consumers.
**Why it matters here:** Verity’s API server doesn’t execute queries directly; it enqueues, and executors run queries later.
**How it works (tiny example):** If 10,000 checks arrive at 4 AM, the queue holds 10,000 messages and 200 executors pull messages concurrently. Spikes become backlog instead of request timeouts.

### Fixed thresholds vs statistical anomaly checks (z-score)
**What it is:** Fixed thresholds check absolute limits; z-score checks compare a value to historical distribution in standard deviations.
**Why it matters here:** Verity supports both; their cancel-volume example uses ±3 SD over 90 days.
**How it works (tiny example):** If historic mean cancels/day is 100 and SD is 10, then today’s 140 has z-score \((140-100)/10 = 4\), which fails a ±3 rule.

### Idempotency and retries in data platforms
**What it is:** Retried work should not corrupt state or spam expensive compute. Idempotent operations can run multiple times safely.
**Why it matters here:** Verity retries system errors via SQS, and retries notifications without re-running SQL.
**How it works (tiny example):** Store results by `(check_id, check_time)`. If the same execution retries, it overwrites the same key, not a new row, avoiding duplicates.

## 2. The problem

📄 From the source: Lyft’s warehouse (Hive) is central to analytics, experimentation, and ML feature extraction. That makes quality failures high impact.

### Requirements (what the system must do)

📄 From the source:
- Let **producers and consumers** define data quality contracts as checks.
- Verify quality **before consumption** and (optionally) **as data is produced**.
- Support orchestration from **Airflow** and **Flyte**, plus scheduled checks for teams not using ETL tooling.
- Provide **alerts** and **history** for fast debugging.
- Provide **search and discovery** of what’s covered and by whom.
- Be scalable and resilient under **spiky load** (daily ETLs).
- Avoid tight coupling to one orchestrator/store/compute system.

### Previous state (why it broke)

📄 From the source: They lacked:
- A unified approach to assessing quality.
- A centralized repository for results.

This caused slower troubleshooting, more expensive backfills, and inefficient data discovery.

### Why a new design is necessary

🧠 Engineering knowledge: Once data volume is “easy,” quality becomes the real constraint because *every downstream system* trusts warehouse outputs. A small producer bug can cascade into:
- incorrect business decisions (dashboards),
- incorrect ML training labels/features (model drift),
- and time-consuming backfills (reprocessing many partitions).

## 3. The solution at a glance

📄 From the source: Verity provides one platform for:
1. **Defining** contracts (YAML check definitions).
2. **Developing** them (CLI validation/backtest/backfill).
3. **Orchestrating** runs (Airflow/Flyte operators, Verity scheduler).
4. **Executing** checks (async services running TrinoSQL).
5. **Storing and showing** results (DynamoDB + UI).
6. **Notifying** owners (Slack/PagerDuty/email).

```mermaid
flowchart LR
  subgraph Authors["Teams (producers/consumers)"]
    Def["Check Definition (YAML)\nquery + condition + metadata + notifiers"]
    CLI["VerityCLI\nvalidate/backtest/backfill"]
  end

  subgraph Orchestrators["Orchestration"]
    AF["Airflow DAG\nVerityAirflowOperator"]
    FY["Flyte workflow\nVerityFlyteOperator"]
    SCH["Verity Scheduler\ncron-scheduled checks"]
  end

  subgraph VerityBackend["Verity backend (async compute engine)"]
    API["API Server\npersist + enqueue"]
    CQ["Check Queue (SQS)"]
    EX["Executor\nrun TrinoSQL + evaluate condition"]
    RDB["Check Results (DynamoDB)\nkeyed by check_id + time"]
    NQ["Notifier Queue (SQS)"]
    NT["Notifier\nSlack/PagerDuty/email"]
  end

  UI["Verity UI\nsearch + history + drilldowns"]

  Def --> CLI
  CLI --> AF
  CLI --> FY
  Def --> SCH

  AF --> API
  FY --> API
  SCH --> API

  API --> CQ --> EX --> RDB --> UI
  EX -->|"on failure"| NQ --> NT
  UI -->|"deep-link"| NT
```

In one sentence: **Verity turns “data quality” into a repeatable contract → run → result → alert loop, implemented as an async job system around warehouse queries.**

## 4. How it works — step by step

We’ll use one running example throughout: **a derived Hive table** `core.rider_events` for day `ds=2023-10-15`, where `session_id` must never be null.

### Running example: check definition (concrete)

📄 From the source: The completeness check is “`session_id` is not null.” Here is an *equivalent, cleaned up* version of the definition shown in the blog (content preserved, formatting normalized):

```yaml
core rider events session_id is not null:
  metadata:
    id: 90bde4fa-148b-4f06-bd5f-f15b3d2ad759
    ownership_slack: "#dispatch-service-dev"
    tags: [rides, core-data, high-priority]
  query:
    type: dsl
    data_source_id: hive.core.rider_events
    filters:
      - session_id = null
  condition:
    type: fixed_threshold
    max: 0
  notifier_group:
    pagerduty_policy: dispatch-service
    email: dispatch-service@lyft.pagerduty.com
```

### End-to-end flow (numbered)

1. **Author defines a check** in YAML, with `check_id` (UUID), query, and condition.
2. **Author iterates locally** using VerityCLI:
   - validate syntax + semantics,
   - backtest across dates (e.g., `ds=2023-10-15`),
   - backfill (run across a historical range).
3. **Definition is committed**; PR CI runs the same validation to block bad config.
4. **Orchestration triggers a run**:
   - Airflow operator inside a DAG (possibly blocking),
   - Flyte operator,
   - or Verity Scheduler for cron runs.
5. **API Server receives request** to run `check_id` at some `check_datetime`.
6. **API Server enqueues a job** into a workload-specific **SQS Check Queue**.
7. **Executor consumes job** from the queue, runs TrinoSQL via a compute gateway, and computes a numeric metric.
8. **Executor evaluates condition** (e.g., `max=0`).
9. **Executor stores Check Result** in DynamoDB, keyed by `(check_id, time)` so history queries are efficient.
10. If failed, **Executor emits a notification job** to a **Notifier Queue**.
11. **Notifier sends alerts** (Slack/PagerDuty/email).
12. **UI lets humans debug**:
   - alert deep-links to history,
   - homepage search helps find related checks, owners, and coverage.

### Sequence diagram: an Airflow “blocking” run

```mermaid
sequenceDiagram
  participant A as Airflow DAG
  participant O as VerityAirflowOperator
  participant P as Verity API Server
  participant Q as SQS Check Queue
  participant E as Executor
  participant D as DynamoDB Results
  participant NQ as SQS Notifier Queue
  participant N as Notifier

  A->>O: Run task, check_id + ds
  O->>P: Dispatch check run request
  P->>Q: Enqueue check message
  E->>Q: Poll and receive message
  E->>E: Execute TrinoSQL and evaluate condition
  E->>D: Persist Check Result
  alt Check failed
    E->>NQ: Enqueue notification message
    N->>NQ: Poll and receive message
    N->>N: Send Slack/PagerDuty/email
    O->>A: Raise failure to block DAG
  else Check passed
    O->>A: Mark task success
  end
```

## 5. Deep dive — internals

### Check Definition format (query, condition, metadata, notifier)

In simple terms: A check definition is a **versioned contract** that tells Verity what to measure, how to decide pass/fail, and who owns the outcome.

**Data model sketch (conceptual):**

| Field group | What it contains | Why it exists |
|---|---|---|
| `metadata` | `id` (UUID), name, owner, tags | Discovery, ownership routing, stable identifiers |
| `query` | SQL or DSL + data source + filters | Defines the numeric metric |
| `condition` | threshold or statistics rule | Converts metric into pass/fail |
| `notifier_group` | Slack/PagerDuty/email targets | Ensures the right humans get alerted |
| `schedule` (optional) | cron expression | Lets Verity run checks without Airflow/Flyte |

🧠 Engineering knowledge: Treating checks as config (not code) has two practical benefits:
- You can review changes like “policy” in PRs (diff-able YAML).
- You can run the same checks from multiple orchestrators without copying code.

### Queries: SQL vs Verity DSL

In simple terms: Verity needs a number (count/avg/etc). SQL is general; the DSL is a shortcut for common patterns so non-SQL users can write checks quickly.

📄 From the source: The DSL is “SQL-less short-hand for the most common queries.”

**Worked example:** “count null sessions” can be expressed as:

| Expression style | Example | What it does |
|---|---|---|
| DSL | `filters: [session_id = null]` with `type: dsl` | Implicitly builds `WHERE session_id IS NULL` |
| SQL | `SELECT COUNT(*) FROM ... WHERE session_id IS NULL` | Explicit full query |

💭 Assumption / hypothetical: In implementation, a DSL compiler typically maps:
- `filters` → `WHERE` clauses,
- `data_source_id` → database + schema + table,
- default aggregation → `COUNT(*)`.

### Conditions: fixed thresholds and z-scores

In simple terms: Conditions are the “policy” layer: they define what “good” means for a metric.

📄 From the source: Conditions can be:
- fixed thresholds (e.g., max=0),
- statistical (z-score over 90 days, ±3).

**Worked example (from the blog’s anomaly check):**
- Metric: canceled rides “today”.
- History window: 90 days.
- Rule: z-score must be between -3 and +3.

🧠 Engineering knowledge: Statistical checks reduce manual threshold tuning, but require:
- a stable baseline (seasonality can break naive baselines),
- careful handling of missing days,
- and guardrails to avoid “baseline poisoning” (bad days included in history).

### Check Development: VerityCLI (validate, backtest, backfill)

In simple terms: VerityCLI is a safe sandbox for authors to prove a check does what they think before it becomes production gating/alerting.

📄 From the source: CLI supports:
- validate,
- backtest,
- backfill,
and runs in PR CI too.

📄 From the source: Their example backtest output includes:
- SQL query shown,
- result set `2.00`,
- max `0.00`,
- FAILURE,
- runtime `2.176988840103149 seconds`.

**Why this matters operationally:**
- It prevents “broken checks” that either always fail, never fail, or query the wrong partition.
- It encourages authors to pick a `check_id` and keep it stable (so history and ownership remain intact).

### Check Orchestration: Airflow + Flyte operators

In simple terms: Operators are the glue so checks can run *inside* pipelines, not just as after-the-fact monitoring.

📄 From the source:
- `VerityAirflowOperator` and `VerityFlyteOperator` dispatch and poll.
- They delegate core logic to `VeritySDK`.

**Blocking checks and Stage-Check-Exchange**

In simple terms: You can prevent bad data from shipping by checking staged outputs before promotion.

📄 From the source: Stage-Check-Exchange:
1. Create data in a staged schema.
2. Verify data with a blocking operator.
3. Promote (exchange) to production if it passes.

**ASCII sketch:**

```
ETL writes -> hive_staging.core.rider_events
              |
              v
        blocking Verity check
              |
      pass -> promote to hive.core.rider_events
      fail -> stop pipeline + alert owners
```

### Check Orchestration: Verity Scheduled Checks

In simple terms: Verity can run checks “on the clock” without relying on Airflow/Flyte being up.

📄 From the source: Scheduled checks are configured by writing cron expression into the check definition.

📄 From the source: Benefit: checks still run even if Airflow/Flyte are down, so you don’t miss alerts just because a pipeline didn’t start.

🧠 Engineering knowledge: This is the classic separation between:
- **data production** scheduling (ETL),
- and **data quality** monitoring scheduling.

**Worked example (using the blog’s cron field):**

📄 From the source: The anomaly check example includes:
- `expression: "0 0 4 1/1 * ? *"` (intended as “4 AM daily”).

**ASCII timeline sketch:**

```
03:55  Airflow is down (no DAG runs)
04:00  Verity Scheduler triggers scheduled check run (still happens)
04:00  API Server enqueues message -> SQS Check Queue
04:00+ Executor runs TrinoSQL, stores result, notifies on breach
```

### Backend architecture: async compute engine (Scheduler, API Server, Executor, Notifier)

In simple terms: Verity is a distributed job system where “run this check” becomes a queued job executed by workers, with durable result storage and a separate notification pipeline.

📄 From the source: Four backend services:
- Scheduler, API Server, Executor, Notifier.

**Recreated component diagram (from text):**

```mermaid
flowchart TD
  subgraph ControlPlane["Control plane"]
    SCH["Verity Scheduler\nperiodic tasks + scheduled checks"]
    API["Verity API Server\nexternal APIs, persist/retrieve results"]
  end

  subgraph DataPlane["Data plane"]
    CQ["Check Queue (SQS)\n(one per traffic grouping)"]
    EX["Executor\nconsume, run TrinoSQL, evaluate, persist"]
    NQ["Notifier Queue (SQS)"]
    NT["Notifier\nsend Slack/PagerDuty/email"]
  end

  subgraph Storage["Storage"]
    DDB["DynamoDB\n(check_id, time) -> result + metadata"]
  end

  subgraph Compute["Compute"]
    TR["Trino / compute gateway\nruns warehouse queries"]
  end

  SCH --> API
  API --> CQ
  EX --> CQ
  EX --> TR
  EX --> DDB
  EX -->|"on failure"| NQ
  NT --> NQ
```

#### Why SQS for queues?

📄 From the source: SQS provides scalability and consumer-side fault tolerance and helps Verity withstand high peak volume and automatically retry system errors.

🧠 Engineering knowledge: Queues are especially useful when:
- workload is bursty (daily ETLs),
- each job can be slow/expensive (SQL scans),
- and you want backpressure (backlog) instead of cascading failures.

#### Why DynamoDB for results?

📄 From the source: Results are written/read only by `check_id` and time, so DynamoDB (key-value NoSQL) fits for low latency, high scalability, schema flexibility, and minimal maintenance.

🧠 Engineering knowledge: The access pattern “time series per key” is a common DynamoDB fit:
- partition key: `check_id`
- sort key: timestamp
- query last N results quickly for a history chart.

#### Why traffic grouping isolation?

📄 From the source: They deploy a Check Queue + Executor pair per traffic grouping (e.g., Airflow-Blocking vs VerityCLI).

🧠 Engineering knowledge: Isolation avoids “noisy neighbor” effects:
- interactive CLI backfills might queue huge historical runs,
- while blocking checks must be fast to avoid delaying data release.

### Notification pipeline and failure handling

In simple terms: Notifications are decoupled so flaky external dependencies don’t cause re-execution of expensive queries.

📄 From the source:
- Notifier retries failed notifications independently.
- Client errors from bad SQL page the author and stop breaking checks from accruing.

🧠 Engineering knowledge: Separating execution from notification enables:
- different retry/backoff policies,
- dead-lettering,
- and different operational ownership (on-call vs platform team).

**Worked example (why a notifier queue helps):**

| Step | What happens | What should retry? |
|---|---|---|
| 1 | Executor finishes SQL and marks check as failed in results store | Never rerun SQL just to resend alerts |
| 2 | Executor publishes a notification message to the notifier queue | Safe to retry publishing if transient error |
| 3 | Notifier tries Slack/PagerDuty/email and a dependency fails | Retry notification send with backoff |
| 4 | Notification succeeds | Stop retrying; result history remains authoritative |

### Verity UI: discovery, coverage, and history

In simple terms: The UI turns a pile of checks into a navigable catalog: “what checks exist, who owns them, how they’ve been behaving.”

📄 From the source:
- Homepage includes full-text search over metadata.
- Aggregations for owning team/table/tags.
- Alert deep-links into result history for context.

**Practical debugging loop (what a human does):**
1. Get paged (Slack/PagerDuty/email).
2. Click deep-link to result history.
3. See last good vs first bad run times.
4. Correlate with recent code deploys, ETL changes, or upstream lag (Kafka/Flink).
5. Decide: rollback, hotfix, or backfill.

## 6. Scaling & performance math

We only have a few concrete numbers from the blog, so we’ll do back-of-envelope calculations and label assumptions.

📄 From the source: Verity runs **140,000 validations/week**.

### Average rate (baseline)

Compute average validations per second:
- \(140{,}000 / (7 \times 24 \times 3600) \approx 0.23\) validations/sec.

🧠 Engineering knowledge: That average hides the real challenge: **bursty** loads (daily ETLs, scheduled runs).

### Peak spike sizing (hypothetical)

💭 Assumption / hypothetical:
- Suppose 60% of weekly validations occur during a 2-hour “daily ETL window” each day.
- Weekly validations in ETL windows: \(0.6 \times 140{,}000 = 84{,}000\).
- Total ETL window seconds per week: \(7 \times 2 \times 3600 = 50{,}400\) seconds.
- Peak-window average: \(84{,}000 / 50{,}400 \approx 1.67\) validations/sec.

That still might not be the peak. If many DAGs trigger at the same minute (e.g., 4 AM), instantaneous rate can be much higher.

💭 Assumption / hypothetical instantaneous burst:
- 10,000 checks triggered in 10 minutes → \(10{,}000 / 600 \approx 16.7\) validations/sec.

### Latency bottleneck (what dominates end-to-end time)

🧠 Engineering knowledge: For warehouse checks, the dominant cost is usually:
- **query latency** (Trino scanning partitions + shuffle),
not queue overhead.

So scalability is largely about:
- having enough executors to keep queue backlog bounded,
- protecting critical workloads (blocking checks) via traffic grouping,
- and preventing “retry storms” (SQS retries + compute retries).

### What changes at 10× / 100×

If validations become 10× (1.4M/week) or 100× (14M/week):
- **Queueing becomes mandatory** (which Verity already uses).
- You likely need:
  - more aggressive query optimization (precomputed aggregates, sampled checks),
  - limits on “expensive” checks,
  - caching shared subqueries,
  - or moving certain checks upstream to streaming / realtime checks (which Lyft lists as a next step).

## 7. Design decisions & alternatives

### Why centralize in Verity vs “each DAG does its own checks”?

| Approach | Pros | Cons | When to choose |
|---|---|---|---|
| Central platform (Verity) | One catalog, consistent results, shared alerting, reuse across Airflow/Flyte/scheduler | Needs platform engineering + operational burden | Many teams + many datasets, need discovery and standardization |
| Per-pipeline checks only | Simple local ownership, no new platform | No global visibility, inconsistent patterns, harder governance | Very small org or early-stage platform |

### Why check in Hive (batch) vs upstream?

📄 From the source: Quality can be measured at event generation, streaming compute, orchestration timeliness, and warehouse batch analytics.

| Layer | What it catches well | What it misses | Typical latency |
|---|---|---|---|
| Event generation | schema, required fields | semantic correctness across events | seconds |
| Streaming compute | window semantics, trends | full history comparisons may be harder | seconds–minutes |
| Orchestration | freshness/landing time | value-level correctness | minutes |
| Warehouse batch (Hive) | comprehensive checks on consumable datasets | late detection, costly backfills | minutes–hours |

🧠 Engineering knowledge: Mature systems often combine all four, progressively:
- block obvious issues early,
- detect subtle semantic issues later with richer context.

### Platform alternatives (what else could Lyft have used?)

🧠 Engineering knowledge (general): Common open-source alternatives include:
- Great Expectations (data tests),
- Deequ (Spark-based constraints),
- Soda (data quality monitoring).

Tradeoff that pushes toward in-house:
- deep integration with internal orchestration patterns (blocking release gates),
- internal compute gateway, naming conventions, and ownership routing,
- custom DSL and workload isolation policies.

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Check Queue backlog grows | Queue depth, executor lag metrics | Checks run late; stale alerts | Scale executors; shed non-critical workloads | Traffic grouping + autoscaling + rate limiting |
| Trino query slow/timeout | Executor logs + query metrics | False “timeliness” breaches; slow pipelines | Retry with backoff; optimize query | Partition pruning; guardrails on query cost |
| DynamoDB throttling | Write/read throttling metrics | Missing/late histories | Increase capacity; batch writes | Correct key design; capacity planning |
| Notifier dependency down (Slack/PagerDuty) | Notification error rate | No alerts or delayed alerts | Retry via notifier queue | Separate notifier retries from execution |
| Bad check definition (logic error) | High false positives/negatives; CI validation failures | Alert spam or missed incidents | Disable check; fix definition | VerityCLI backtests; PR CI validation |
| Executor crash mid-run | Missing results; duplicate work | Partial coverage | SQS redelivery + idempotent writes | Idempotent result keys; at-least-once safe handling |
| Airflow down | Missing DAG-triggered checks | Gaps in coverage | Scheduled checks still run (if configured) | Use Verity Scheduler for critical monitoring |
| “Blocking” check fails incorrectly | Pipeline halted | Delayed data release | Manual override + re-run | Calibrate thresholds; add “warning mode” before blocking |

## 9. Critical evaluation

### Strengths
- **Contracts + ownership**: UUID + ownership routing turns quality into an accountable artifact.
- **Decoupled async architecture**: queues absorb spikes; executor scaling is straightforward.
- **Workload isolation**: traffic grouping protects critical blocking checks.
- **Actionability**: UI + deep-linked histories shorten time-to-debug.

### Weaknesses / risks (and improvements)

🧠 Engineering knowledge:
- **Late detection cost**: warehouse checks can detect after damage; Lyft’s “real-time checks” direction is the right mitigation.
- **False positives**: statistical rules can page too much if seasonality isn’t handled.
  - Improvement: seasonality-aware baselines (day-of-week), robust statistics, and “alert on sustained deviation.”
- **Check explosion**: 2,500 tables can lead to many checks; governance is needed.
  - Improvement: templates, inheritance, and default coverage rules for critical datasets.
- **Compute cost**: heavy Trino scans can be expensive at scale.
  - Improvement: pre-aggregated monitoring tables, incremental metrics, sampling for non-critical checks.

## 10. Interview angle (Staff / Principal)

### How to present this design

Explain it as a **data quality contract platform** with:
- a declarative spec (YAML),
- development workflow (CLI + CI),
- orchestration integrations (Airflow/Flyte + built-in scheduler),
- and an async execution core (queue + workers + durable results + notifications).

Anchor the narrative on the business pain: incidents, ML feature corruption, dashboard inaccuracies, expensive backfills, and slow debugging.

### Follow-up questions (with model answers)

**Q1: Why not run checks synchronously in the API server?**  
Answer: Warehouse queries are slow and bursty. Synchronous execution ties request latency to query latency and collapses under spikes. Queue+executor decouples, provides backpressure, and enables autoscaling.

**Q2: How do you prevent retries from duplicating results or spamming notifications?**  
Answer: Use idempotent result keys `(check_id, run_time)` and a separate notifier queue. Persist the result once, then send notification based on result state; notifier retries don’t re-run SQL.

**Q3: How do you keep “blocking” checks fast when analysts run huge backfills?**  
Answer: Workload isolation: separate queues and executor pools per traffic grouping, plus prioritization and quotas. That matches Lyft’s “queue+executor per grouping” design.

**Q4: What’s the best layer to measure data quality?**  
Answer: Multiple layers. Early checks catch schema/nulls cheaply; streaming catches near-real-time semantic shifts; orchestration checks freshness; warehouse checks validate consumable datasets comprehensively. Choose based on latency and context needs.

**Q5: How do you choose between fixed thresholds and anomaly checks?**  
Answer: Fixed thresholds for invariants (nulls, ranges). Anomaly checks for metrics with natural variation, but they need good baselines and seasonality handling to avoid false alerts.

**Q6: How would you roll this out safely across 70 teams?**  
Answer: Start with non-blocking alert-only mode, templates for common checks, strong ownership tagging, and a UI that makes coverage transparent. Gradually introduce blocking gates for the most critical datasets.

### Common mistakes
- Treating data quality as “monitoring only,” not a release gate where appropriate.
- Ignoring workload isolation (noisy neighbor causes blocking checks to lag).
- Using anomaly rules without seasonality, leading to alert fatigue.

## 11. Key insights & reusable patterns

- **Quality as contracts**: Make expectations explicit, versioned, and owned.
- **Stage-Check-Exchange**: Gate promotion of derived datasets on checks.
- **Async compute engine for governance tasks**: queues + workers for bursty, expensive validations.
- **Separate execution from notification**: retry flaky notifications without rerunning compute.
- **Catalog + discovery**: quality systems need UI/search, not just pipelines.

## 12. Common misconceptions

- “Data quality is just schema validation.”  
  It also includes semantics, uniqueness, and timeliness, which often require richer context.
- “More checks always means better quality.”  
  Too many noisy checks create alert fatigue; prioritize high-signal contracts with clear owners.
- “Batch warehouse checks are enough.”  
  They are comprehensive but can be late. Upstream real-time checks reduce blast radius.

## 13. Revision cheat sheet

- **Check Definition**: YAML contract (query + condition + metadata + notifiers [+ schedule]).
- **Run paths**: Airflow/Flyte operators or Verity Scheduler → API Server → SQS → Executor → DynamoDB → UI (+ Notifier on failure).
- **Blocking safety**: Stage-Check-Exchange for preventing bad data promotion.
- **Scale levers**: executor autoscaling, queue isolation per traffic grouping, query cost guardrails.
- **When to use z-score**: variable metrics with good baselines; watch seasonality and drift.

## 14. Self-test questions

<details><summary>1) Why is a data warehouse a common place to run data quality checks?</summary>
Answer: Warehouses contain the “consumable” curated datasets used by many downstream teams, so checking there validates what consumers actually use. It also provides broad context for comparisons, but at the cost of slower detection.
</details>

<details><summary>2) What problem does Stage-Check-Exchange solve?</summary>
Answer: It prevents bad derived data from being promoted to production by gating the promotion step on a blocking quality check.
</details>

<details><summary>3) Why does Verity use a queue between the API server and executors?</summary>
Answer: It decouples ingestion from execution, absorbs spikes, enables autoscaling, and provides fault tolerance via retries and redelivery.
</details>

<details><summary>4) What’s the difference between a fixed-threshold check and a z-score check?</summary>
Answer: Fixed thresholds enforce invariants (e.g., count of nulls must be 0). Z-score compares the current metric to historical mean/variance and flags outliers (e.g., cancels today beyond ±3 SD).
</details>

<details><summary>5) Why isolate workloads into different queue+executor pairs?</summary>
Answer: To prevent noisy neighbor interference, keeping critical blocking checks fast while allowing heavier interactive workloads like CLI backfills to run without impacting SLAs.
</details>

<details><summary>6) Why is “who to notify” part of the check definition?</summary>
Answer: Without ownership routing, alerts become unactionable. Including targets ensures breaches reach the responsible team quickly.
</details>

<details><summary>7) What are the biggest risks of statistical anomaly checks?</summary>
Answer: False positives due to seasonality or expected shifts, baseline poisoning from prior incidents, and missing data days that distort mean/variance.
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Intro | Data quantity isn’t the boundary, quality is | 📰 intro; §2 |
| “What and Where is Data Quality?” | Defines data quality (semantic, consistent, complete, unique, well-formed, timely) | 📰 definition; §1 prerequisite; Keywords |
| “Where should we measure it?” | Quality can be checked at generation, streaming, orchestration, warehouse batch | 📰 measurement layers; §7 layer table |
| “Hive: Lyft’s Data Warehouse” | Hive is largest consumable source, used for analysis/experimentation and ML | 📰 Hive section; §2 context |
| Analytic Event Lifecycle diagram | Services → Kafka → Flink → Hive → Airflow ETLs → analysis/model training | 📰 lifecycle; §3 architecture; recreated diagrams |
| Event rate | Events logged asynchronously at millions/sec | 📰 lifecycle (step 2) |
| Data volume | Lyft reads/writes petabytes/day to Hive | 📰 lifecycle lead-in; Keywords |
| Examples (completeness) | `session_id` null due to TrinoSQL bug in Airflow | 📰 examples; running example; §4 |
| Examples (semantic correctness) | Cancels spike due to producer bug | 📰 examples; §5 conditions |
| Examples (timeliness) | Should land in 5 min, arrived 30 min late due to Flink backup | 📰 examples; Keywords; failure scenarios |
| Consequences | Bad data → tainted experiments, bad ML features, flawed dashboards | 📰 consequences; §2 motivation |
| “Verity” | Verity is central data quality platform | 📰 Verity intro; TL;DR |
| User story diagram | Define checks, run in Airflow/Flyte/schedule, alert + UI history + search | 📰 user story; §3 diagram; §5 UI |
| Verity goals | Easy onboarding/alerts; not tightly coupled; scalable spikes | 📰 goals; §2 requirements; §6 scaling |
| High-level concepts list | Check def/result/dev/orchestration/execution/UI | 📰 concepts; Keywords; §5 sections |
| Check Definition fields | Query, condition, metadata, notifier | 📰 check definition; §5 Check Definition |
| Example check 1 | Completeness max=0 with UUID + PagerDuty/email | 📰 examples; §4 YAML; §5 |
| Example check 2 | Cancel volume within ±3 SD, 90-day history, cron at 4 AM | 📰 examples; §1 z-score; §5 conditions |
| Example check 3 | Late data > 5 minutes based on timestamps | 📰 examples; Keywords |
| Check Development | VerityCLI validate/backtest/backfill; PR CI validation | 📰 CLI; §5 VerityCLI |
| Backtest output numbers | Result 2.00, max 0.00, FAILURE, runtime ~2.177s | 📰 CLI paragraph; §5 VerityCLI |
| Orchestration (Airflow/Flyte) | Operators dispatch + poll; delegate to SDK; typed exceptions + retries | 📰 orchestration; §5 operators |
| Stage-Check-Exchange | Staged schema → blocking check → promote to prod | 📰 orchestration; §5 Stage-Check-Exchange |
| Scheduled checks | Cron in definition, runs even if Airflow/Flyte down | 📰 scheduled checks; §5 scheduled |
| Execution architecture diagram | Scheduler + API server + executor + notifier, async pattern | 📰 execution; §5 backend diagram |
| API server role | Handles APIs, persists, enqueues to SQS | 📰 execution; §5 backend |
| DynamoDB rationale | Results keyed by check_id and time, so DynamoDB fits | 📰 execution; §5 DynamoDB section |
| Executor role | Consume SQS, run TrinoSQL, evaluate, store results, enqueue notifier | 📰 execution; §4 flow; §5 executor |
| SQS rationale | Scalability + consumer fault tolerance + retries | 📰 execution; §5 SQS section; §8 |
| Traffic grouping isolation | Queue+executor pair per workload class | 📰 execution; §5 isolation; §6 |
| Notifier rationale | Retry notifications without rerunning costly SQL | 📰 execution; §5 notification |
| UI section | Full-text search, aggregations, deep-link to history | 📰 UI; §5 UI |
| Conclusion | Improved Hive quality + centralized vetting and observability | 📰 conclusion; §11 insights |
| Wins so far | 70+ teams, 2,500 tables, 140k validations/week, 13k incidents prevented | 📰 wins; TL;DR; §6 math |
| Future directions | Real-time checks; anomaly detection at scale with Spark + Python libs | 📰 future work; §6 10×/100×; §9 |
| Acknowledgements | Named Verity team members | 📰 acknowledgements mention (end) |

## References

- Lyft Engineering: “From Big Data to Better Data: Ensuring Data Quality with Verity” (Michael McPhillips, Oct 3, 2023).  
  `https://eng.lyft.com/from-big-data-to-better-data-ensuring-data-quality-with-verity-a996b49343f6`
