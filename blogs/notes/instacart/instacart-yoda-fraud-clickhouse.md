# Real-time Fraud Detection with Yoda and ClickHouse — Explained

> **Source:** [Real-time Fraud Detection with Yoda and ClickHouse](https://tech.instacart.com/real-time-fraud-detection-with-yoda-and-clickhouse-bd08e9dbe3f4) · Instacart · 2024-03-18
> **Concept:** 12-payments-fraud-and-security
> **Related sources used:** none
> **Access notes:** The original `tech.instacart.com` (Medium-hosted) page returned **403** in our environment. The full text used here was saved locally from the Freedium mirror (`https://freedium-mirror.cfd/https://tech.instacart.com/real-time-fraud-detection-with-yoda-and-clickhouse-bd08e9dbe3f4`). Images were not captured, so diagrams are recreated from the text.
> **Reading time:** ~45 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)
📄 From the source: Instacart operates a large online grocery marketplace with millions of active customers and shoppers. Fraud and abuse show up in many forms (fake accounts, payment fraud, collusion between customers and shoppers), and the company needs to detect and act on them quickly to protect trust and finances.

📄 From the source: Instacart’s Fraud Platform team built **Yoda**, a real-time **decision platform** for fraud and abuse. The idea is to let fraud analysts and operations (ops) teams write “rules” that distinguish legitimate behavior from fraudulent behavior and then trigger actions (flag for review, block a transaction, disable an account, issue shopper warnings, suspend shoppers, require selfie identity checks).

📄 From the source: They call out three key properties they needed:
- **Self-serve and flexible**: analysts/ops should be able to create and maintain rules without engineers hard-coding every heuristic.
- **Low latency**: decisions must be computed quickly (fractions of a second).
- **Real-time**: decisions must use fresh data, not yesterday’s batch exports.

📄 From the source: To make decisions in fractions of a second, Yoda uses **ClickHouse** as its primary real-time datastore. ClickHouse is already widely used inside Instacart for dashboards, A/B testing calculations, and ML signals, and here it also powers real-time fraud features.

📄 From the source: The blog describes the lifecycle of a typical Yoda real-time rule:
1. Analysts CRUD rules in a UI.
2. A decision request arrives to Yoda’s real-time system.
3. A **feature system** fetches and aggregates features using request info + rule configuration. Features can come from ML inference services, Instacart’s in-house Feature Store, and ClickHouse.
4. An **evaluation service** evaluates rules by comparing features against rule logic, producing decisions and actions.
5. **Action dispatch** consolidates the actions and calls the right downstream action services.

📄 From the source: They highlight why ClickHouse is a good fit for the “feature system ↔ real-time datastore” integration:
- It’s **columnar**, so analytical aggregations can read only the needed columns.
- It supports **MergeTree** engines (an LSM-tree-based family) optimized for high write throughput, fitting real-time ingestion.
- It’s explicitly optimized for analytical queries, which matches “continuously analyze recent behavior for fraud patterns.”

📄 From the source: Getting features into ClickHouse starts with a **data ingestion pipeline**. Yoda’s real-time data comes primarily from:
- **PostgreSQL**: Instacart’s primary relational system of record for business-critical entities (orders, card transactions, customer/shop​per info). They use **CDC** to stream changes out of Postgres. Specifically, **Debezium’s Postgres connector** (running in **Kafka Connect**) publishes logical replication records into **Kafka**.
- **Event data**: Instacart has an in-house **event ingester**. Clients (backend services in Ruby/Go/Python, Android, iOS) send events with **JSON Schema**; the ingester validates schemas and publishes events to Kafka.

📄 From the source: To make ClickHouse ingestion self-serve, the team built a **config-driven Flink ingestion job**:
- Users supply YAML config.
- The job reads from Kafka topics, transforms/mapping fields, and writes into ClickHouse.
- The sample config shows per-source mappings (fields list), destination cluster/table, and ingestion knobs like `parallelism`, `flushIntervalSeconds`, `maxBufferSize`.

📄 From the source: This ingestion is running at scale: “as of today, we have ~30 ingestion pipelines running.”

📄 From the source: After ingestion, Yoda supports a workflow where analysts define real-time **feature definitions** (YAML) that contain:
- An explicit list of output features (names + types).
- Query parameters (e.g., `order_delivery_id`).
- A SQL query that computes features from ClickHouse tables, typically in a short look-back window.

📄 From the source: The blog gives an illustrative feature definition and query pattern:
- Aggregate recent transaction amounts for an order over a 24 hour window.
- Join against “checkout” events for the same order over the same window.
- Output features like `pos_amt_usd` and `instore_checkout_amt_usd`.
- Filter to “suspicious” rows where `pos_amt_usd > checkout_usd`.
This feature is then referenced by rules configured in the UI.

📄 From the source: Outcomes and lessons learned:
- **Improved fraud detection**: Catching fraud in real time resulted in “millions of dollars a year in savings.”
- **Flexible development workflow**: self-serve from feature engineering → rule creation → decisioning/actions.
- **Improved engineering productivity**: engineers’ time on heuristic development dropped from **80% to 20%** by shifting from engineering-led to ops/analyst-led workflows.

📄 From the source: ClickHouse-specific operational lessons:
- **Batch inserts** perform best.
- **Sorting key matters**: many queries filter by an identifier (e.g., `shopper_id`, `batch_id`) over a short look-back, so sort keys like `(<identifier>, created_at_ts)` reduce scanned data.
- **Security**: sensitive data is streamed into ClickHouse, so they enforce “two-step access controls” (network/hostname access + dedicated ClickHouse accounts).
- **Data lag consequences**: asynchronous streaming introduces unavoidable lag; teams must balance performance vs rule accuracy/freshness by configuring batch intervals, table TTLs, and even request processing-time delays per use-case.

📄 From the source: Future plans:
- Expand Yoda beyond fraud into more general business use-cases.
- Streamline feature engineering with more UI/tooling.
- Simplify ingestion setup (investigate Flink SQL).
- Mature ClickHouse deployment on Kubernetes for scalability/availability/maintainability.

## 📖 Keywords used in this note
| Term | Gist (what it means here) |
|---|---|
| Yoda | Instacart’s in-house fraud decision platform that evaluates rules in real time and dispatches actions. |
| Fraud Platform team | The Instacart team that builds shared infrastructure for detecting fraud/abuse and taking actions. |
| Fraud analyst | A non-engineering user who defines detection rules and feature definitions in a self-serve workflow. |
| Ops (fraud operations) | The team that operates fraud workflows (review, enforcement) and needs to iterate quickly on rules. |
| Decisioning | The act of evaluating a request (transaction, event) and producing actions such as block, warn, or suspend. |
| Rule | A piece of logic that compares features to thresholds/conditions and triggers actions. |
| Action dispatch | The Yoda component that consolidates evaluated actions and calls downstream action services. |
| Feature system | Yoda’s component that gathers/aggregates the specific features needed to evaluate the relevant rules. |
| Feature (fraud feature) | A computed signal (e.g., “sum of POS swipes in last 24h”) used by rules to decide fraud vs legit. |
| Feature definition | A YAML config authored by analysts that defines output feature fields and the SQL that computes them. |
| In-house Feature Store | Instacart’s internal system that serves curated features; Yoda can fetch features from it. |
| ML inference service | A service that runs a trained model at request time to produce features (scores, embeddings, labels). |
| ClickHouse | The real-time analytical store in Yoda used to query and aggregate recent activity fast. |
| Columnar storage | A layout where each column is stored separately, speeding aggregations that only touch a few columns. |
| MergeTree | ClickHouse’s storage engine family that uses an LSM-tree-like approach, good for high-ingest workloads. |
| LSM-tree | A write-optimized storage design that buffers writes and later merges/sorts them in background compaction. |
| Look-back window | A time range like “last 24 hours” used to bound feature computations to recent events. |
| Identifier (entity key) | A key like `shopper_id` or `order_delivery_id` that most queries filter/group by. |
| Sort key (ClickHouse ORDER BY) | The ordering used inside ClickHouse parts; aligning it with query filters reduces scanning. |
| TTL (table TTL) | A ClickHouse retention rule that expires old data; affects freshness vs storage and performance. |
| Data lag | Delay between event occurrence and when it becomes queryable; unavoidable in async pipelines and must be budgeted. |
| CDC | Change Data Capture, streaming row-level changes from a system of record into an event stream. |
| Logical replication (Postgres) | Postgres’s replication stream of logical changes (row changes), used by CDC tooling. |
| Debezium | A CDC connector that reads Postgres logical replication and emits change events downstream. |
| Kafka | The streaming log used as the hub for CDC and event ingestion before Flink writes into ClickHouse. |
| Kafka Connect | A framework for running connectors (like Debezium) that move data between Kafka and external systems. |
| Flink | A stream processing engine used here for a config-driven job that reads Kafka and writes ClickHouse. |
| Config-driven ingestion | A self-serve model where users provide YAML mappings and destinations instead of writing new jobs. |
| `flushIntervalSeconds` | A batch-write knob in the ingestion job: how often buffered records are flushed to ClickHouse. |
| `maxBufferSize` | A batch-write knob in the ingestion job: maximum memory buffer size before forcing a flush. |
| JSON Schema | A schema definition for JSON-like payloads; used here so the event ingester can validate event shapes. |
| Two-step access controls | Defense-in-depth: clients need both network-level access to the cluster and database-level accounts. |
| Flink SQL | A SQL interface for defining stream processing; mentioned as a possible future simplification for ingestion. |

## TL;DR (5 bullets max)
- **Yoda** is Instacart’s self-serve, low-latency fraud decision platform: analysts define rules + features, services evaluate them in real time and dispatch actions.
- **ClickHouse** is the real-time analytical store powering Yoda’s feature queries, chosen for fast aggregations and high ingest via MergeTree engines.
- Data arrives via **CDC from Postgres** (Debezium → Kafka) and **application/client events** (validated by an in-house ingester → Kafka), then a **config-driven Flink job** writes batches into ClickHouse.
- Analysts define reusable, query-defined **feature definitions** (YAML + SQL) that compute signals over short look-backs (e.g., 24h), then reference them from rules in a UI.
- Reported impact: **millions of dollars/year saved** and engineers’ heuristic-development time reduced from **80% to 20%**.

## 1. Prerequisites — concepts you need first
### Real-time rule evaluation (core)
**What it is:** A rule engine takes a request (say, “checkout for order X”), fetches the needed signals, evaluates conditions, and returns actions immediately.
**Why it matters here:** Yoda is fundamentally a decision engine; everything else (ingestion, ClickHouse) exists to produce features fast enough to evaluate rules in fractions of a second.
**How it works (tiny example):** Suppose a rule is “if `pos_amt_usd > 1.5 * instore_checkout_amt_usd`, then suspend shopper.”
If the feature system returns `pos_amt_usd=120` and `instore_checkout_amt_usd=60`, then \(120 > 1.5 \times 60 = 90\) is true, so Yoda emits action `SUSPEND_SHOPPER`.

### CDC from Postgres (core)
**What it is:** Change Data Capture streams inserts/updates/deletes from a transactional store into a stream so downstream systems can react near-real-time.
**Why it matters here:** Yoda needs “fresh facts” (orders, deliveries, transactions, user/shopper state) that live in Postgres, without hammering Postgres with heavy analytics queries.
**How it works (tiny example):** If `transactions` row `(id=9, order_delivery_id=42, amount_cents=5000)` is inserted at 10:00:00, CDC emits an event like “INSERT transaction id=9 …” into Kafka. A downstream job writes it into ClickHouse so Yoda can query “sum last 24h for order 42.”

### Kafka as a streaming hub (core)
**What it is:** Kafka is a distributed append-only log. Producers write records to topics; consumers read records in order per partition.
**Why it matters here:** The ingestion architecture described in the blog routes both CDC records and event data through Kafka before Flink writes to ClickHouse.
**How it works (tiny example):** Topic `dispatch.order_delivery_batches` receives records keyed by `order_delivery_id`. A Flink job consumes that topic; if there are 4 partitions, parallel consumption can scale, but ordering is guaranteed only within a partition.

### Stream processing with Flink (core)
**What it is:** Flink runs streaming jobs that continuously read from sources, transform data, and write to sinks with controllable parallelism.
**Why it matters here:** Instacart uses a config-driven Flink job to make ingestion self-serve (users provide YAML, not new bespoke code per pipeline).
**How it works (tiny example):** A YAML mapping says “read field `created_at` from Kafka record, write to ClickHouse column `created_at` as `DateTime64(6)`.” Flink applies these mappings record-by-record and batches inserts to ClickHouse.

### Columnar analytics in ClickHouse (core)
**What it is:** A columnar analytical store is optimized for scans/aggregations across many rows but few columns, plus pre-sorted storage layouts.
**Why it matters here:** Fraud features are often “aggregate recent events for an entity over a short window” (sums, max timestamps). ClickHouse is tuned for that access pattern.
**How it works (tiny example):** If a query needs only `order_delivery_id`, `created_at`, and `amount_cents`, columnar storage can read those columns without loading unrelated columns (device info, metadata), reducing IO and CPU.

## 2. The problem

📄 From the source: Fraud patterns are “varied and broad,” from fake accounts to payment fraud and collusion. This makes it hard to solve fraud with one static model or one engineer-coded heuristic.

📄 From the source: Instacart needed a fraud platform with:
- **Self-serve flexibility** for analysts/ops to create and update rules.
- **Fraction-of-a-second decisions** so they can block/flag while the transaction is in flight.
- **Real-time freshness** so decisions reflect the most recent user/shopper behavior.

🧠 Engineering knowledge: The common failure mode for older fraud systems is that they are either:
📄 From the source: Yoda addresses this by making rules + features self-serve and using ClickHouse as a real-time analytical store to serve features quickly.

## 3. The solution at a glance

```mermaid
flowchart LR
  UI["Rule UI (analyst CRUD)"] --> CFG["Rule config store"]

  REQ["Decision request"] --> FS["Feature system"]
  CFG --> FS

  FS --> CH["ClickHouse (real-time features)"]
  FS --> FSTORE["In-house Feature Store"]
  FS --> ML["ML inference services"]

  FS --> EVAL["Evaluation service (rules)"]
  EVAL --> AD["Action dispatch"]
  AD --> ACT["Action services\n(warn, suspend, selfie check, block)"]
```

In one sentence: **Yoda** takes a decision request, gathers the required real-time features (often from **ClickHouse**), evaluates analyst-defined rules, and dispatches actions—while a separate ingestion pipeline continuously keeps ClickHouse fresh with Postgres CDC and event streams.

## 4. How it works — step by step

### Running example (concrete)

We’ll trace one illustrative pattern the blog uses: “POS swipe amount is unusually larger than in-store checkout amount for the same order,” which could indicate fraud/abuse.

💭 Assumption / hypothetical: For `order_delivery_id = 4242` in the last 24 hours:
- Transactions table shows swipes totaling **$120** (`pos_amt_usd=120`).
- Checkouts table shows in-store checkout totaling **$60** (`instore_checkout_amt_usd=60`).
- Rule is “suspend if `pos_amt_usd >= X * instore_checkout_amt_usd`,” with \(X=1.5\).

### Numbered flow

1. **Analyst defines feature definition** `order_checkout_transactions_features` (YAML + SQL) that, for a given `order_delivery_id`, computes `pos_amt_usd` and `instore_checkout_amt_usd` over the last 24 hours.  
   📄 From the source: Feature definitions are reusable across rules.
2. **Analyst references that feature definition in a rule** in the UI.  
   📄 From the source: Rules are created/updated in the UI.
3. **A decision request arrives** for `order_delivery_id=4242`.  
   📄 From the source: “A request comes in for decisioning into the real-time system.”
4. **Feature system runs the query** against ClickHouse using query params (`%{order_delivery_id}`), producing the feature row with `pos_amt_usd=120`, `instore_checkout_amt_usd=60`.  
   📄 From the source: Features can come from ClickHouse, Feature Store, or ML inference.
5. **Evaluation service evaluates the rule**, sees \(120 \ge 1.5 \times 60\), and produces action `SUSPEND_SHOPPER`.  
   📄 From the source: Evaluation compares retrieved features against rule logic.
6. **Action dispatch consolidates and calls downstream action services** to execute the suspension (or other actions like warnings/selfie checks).  
   📄 From the source: Action dispatch calls appropriate action services.

### Sequence diagram

```mermaid
sequenceDiagram
  participant Analyst as Analyst
  participant UI as Rule UI
  participant Yoda as Yoda decisioning
  participant FS as Feature system
  participant CH as ClickHouse
  participant Eval as Evaluation service
  participant AD as Action dispatch
  participant AS as Action service

  Analyst->>UI: Create rule referencing feature definition
  UI->>Yoda: Publish rule config update

  Yoda->>FS: Decision request(order_delivery_id=4242)
  FS->>CH: Query features(last 24h, order_delivery_id=4242)
  CH-->>FS: pos_amt_usd=120, instore_checkout_amt_usd=60
  FS-->>Eval: Provide feature values
  Eval-->>AD: Emit action SUSPEND_SHOPPER
  AD->>AS: Execute suspension workflow
```

## 5. Deep dive — internals

### Yoda components and responsibilities

In simple terms: Yoda is split into “configure rules,” “fetch features,” “evaluate rules,” and “execute actions,” so the latency-critical path is small and predictable.

| Component | What it does | Runs when |
|---|---|---|
| Rule UI + config store | Analysts/ops CRUD rules and feature definitions; config is published to services | Mostly off the hot path |
| Feature system | Given a request + relevant rule config, fetch/aggregate the exact features needed | Hot path |
| Evaluation service | Apply rule logic (thresholds, comparisons) to features, decide actions | Hot path |
| Action dispatch | Deduplicate/consolidate actions, call downstream systems | Hot path |

📄 From the source: Features can come from ML inference services, an in-house Feature Store, and ClickHouse.

🧠 Engineering knowledge: This split keeps the hot path small: feature fetching dominates variability; evaluation is usually just comparisons.

### Why ClickHouse fits real-time fraud features

In simple terms: fraud features look like short-window analytics, and ClickHouse is engineered to do that fast while ingesting continuously.

📄 From the source: The blog’s reasons map to three underlying mechanisms:

1) **Columnar storage for aggregations**  
When you compute `SUM(amount_cents)` and `MAX(user_transaction_time)`, you can often avoid reading dozens of irrelevant columns.

💭 Assumption / hypothetical (worked example): Imagine a `transactions` table with **30 columns** and **10 million rows** for the last 24h. A fraud feature query might need only 3 columns: `order_delivery_id`, `created_at`, `amount_cents`.
- In a row-oriented layout, the engine tends to pull data for many (or all) columns for the qualifying rows, then throw most of it away.
- In a columnar layout, the engine can read only those 3 columns, so the bytes decoded and scanned are closer to “3 columns worth,” not “30 columns worth.”

```mermaid
flowchart LR
  Q["Feature query\n(entity + 24h look-back)"] --> R["Read only needed columns\n(order_delivery_id, created_at, amount_cents)"]
  R --> A["Aggregate\nSUM, MAX"]
  A --> O["Return small feature row\n(pos_amt_usd, last_ts, ...)"]
```

2) **Write-friendly ingestion via MergeTree**  
📄 From the source: ClickHouse supports LSM-tree-based MergeTree engines optimized for writing.  
🧠 Engineering knowledge: MergeTree stores data in “parts” on disk, then merges parts in background. Batch inserts create fewer, larger parts and reduce merge pressure.

```mermaid
flowchart TD
  I["Ingestion writes\n(batch inserts)"] --> P["On-disk parts\n(sorted by ORDER BY)"]
  P --> M["Background merges\n(compaction)"]
  M --> SP["Fewer, larger parts\nmore stable query latency"]
```

3) **Analytical query execution**  
📄 From the source: ClickHouse is designed and optimized explicitly for analytical queries, matching “continuously analyze for patterns.”

### Data ingestion pipeline (Postgres + events → Kafka → Flink → ClickHouse)

In simple terms: Yoda keeps ClickHouse fresh by streaming two sources (CDC + events) into Kafka, then having Flink do the final mapping and batch inserts.

```mermaid
flowchart TD
  PG["PostgreSQL\n(system of record)"] -->|"CDC (logical replication)"| DBZ["Debezium (connector)"]
  DBZ -->|"Kafka Connect"| KC["Kafka topics (CDC)"]

  Apps["Backend services\n(Ruby, Go, Python)"] -->|"events (JSON Schema)"| Ing["In-house event ingester\n(schema validation)"]
  Mobile["Android / iOS"] -->|"events (JSON Schema)"| Ing
  Ing -->|"publish"| KE["Kafka topics (events)"]

  KC -->|"consume"| Flink["Config-driven Flink ingestion job\n(YAML mappings)"]
  KE -->|"consume"| Flink
  Flink -->|"batch inserts"| CH["ClickHouse cluster\n(FRAUD database)"]
```

📄 From the source: Debezium’s Postgres connector publishes logical replication records to Kafka and runs inside Kafka Connect.

📄 From the source: The event ingester validates schemas and publishes events to Kafka.

🧠 Engineering knowledge: The core production tradeoff is “freshness vs efficiency”:
- smaller batches reduce lag but increase per-insert overhead and MergeTree merge pressure,
- larger batches improve throughput but increase data lag (which the blog explicitly calls out).

### Self-serve, config-driven Flink ingestion job (the YAML)

In simple terms: users declare “what to read” and “where to write” in YAML; the platform runs a standard Flink job that interprets this config.

📄 From the source: Example YAML config (excerpted) shows:
- `cdcSource`: topic, consumer group id, parallelism, and a list of field mappings with destination types.
- `clickhouseDestinations`: destination host/port/database/table plus batching knobs.

Here’s the key structure from the blog’s example:

```yaml
cdcSource:
  - name: OrderDeliveryBatches
    topic: dispatch.order_delivery_batches
    sourceGroupId: order_delivery_batches
    parallelism: 1
    fieldsList:
      - fieldName: order_delivery_id
        destinationFieldName: order_delivery_id
        fieldType: Long
      - fieldName: batch_id
        destinationFieldName: batch_id
        fieldType: Long
      - fieldName: created_at
        destinationFieldName: created_at
        fieldType: DateTime64(6)

clickhouseDestinations:
  - name: order_delivery_batches
    source: OrderDeliveryBatches
    config:
      parallelism: 1
      flushIntervalSeconds: 10
      maxBufferSize: 104857600
    destinationList:
      - hostname: yoda.fraud.clickhouse.prod
        port: 8123
        database: FRAUD
        table: order_delivery_batches
```

📄 From the source: With this config, Flink consumes `dispatch.order_delivery_batches`, maps/extracts fields, and inserts into `FRAUD.order_delivery_batches` in the target ClickHouse cluster.

📄 From the source: As of the blog’s writing, they run **~30 ingestion pipelines**.

🧠 Engineering knowledge: Why this is a big deal operationally:
- It turns ingestion into “configuration management” (review + deploy config) rather than “build a new pipeline from scratch.”
- It standardizes batching behavior (flush interval, buffer size), which is important for ClickHouse performance.

### Real-time feature engineering workflow (YAML-defined features + SQL)

In simple terms: analysts define the SQL to compute features in ClickHouse, and Yoda runs that SQL at decision time using request parameters.

📄 From the source: The onboarding steps are:
1. Ingest the raw tables (schema + Flink ingestion config).
2. Define a feature definition (YAML with a query).
3. Reference the feature definition from rules in the UI.

#### Step 1: Table ingestion (one-time per dataset)

📄 From the source: Define ClickHouse table schema for the data source (Postgres or event stream), then configure Flink ingestion. After that, tables are queryable.

🧠 Engineering knowledge: Table design matters for performance. The blog later notes “sorting key matters,” which in ClickHouse is driven by the table’s `ORDER BY` (sort key).

#### Step 2: Feature definition (what analysts author)

📄 From the source: Analysts write YAML-based feature definitions containing:
- output features + types
- query params
- SQL query that extracts/transforms/aggregates from multiple tables

The blog’s illustrative feature definition (trimmed for focus) looks like:

```yaml
Name: order_checkout_transactions_features
Description: >
  [Illustrative purposes] Return features if pos_amt > instore_checkout_amt.
  Rule logic: suspend shopper if swipe amount >= X * in-store checkout amount.

Version: 1
Database: FRAUD

Features:
  - Name: shopper_id
    Type: BIGINT
  - Name: order_delivery_id
    Type: BIGINT
  - Name: pos_amt_usd
    Type: FLOAT
  - Name: instore_checkout_amt_usd
    Type: FLOAT

QueryParams:
  - order_delivery_id   # %{order_delivery_id}
```

📄 From the source: The SQL query pattern is “entity + look-back.” It aggregates recent transactions and joins to recent checkouts for the same entity (`order_delivery_id`), then filters suspicious cases:

```sql
WITH
  transactions_summary AS (
    SELECT
      order_delivery_id,
      driver_id,
      MAX(user_transaction_time) AS last_user_transaction_time,
      SUM(amount_cents * (CASE WHEN type IN ('type_1', 'type_2') THEN -1 ELSE 1 END)) / 100 AS pos_amt_usd
    FROM FRAUD.transactions
    WHERE
      state IN ('STATE_1', 'STATE_2')
      AND type IN ('type_1', 'type_2', 'type_3', 'type_4')
      AND created_at >= NOW() - INTERVAL 24 hour
      AND order_delivery_id = %{order_delivery_id}
    GROUP BY 1,2
  ),
  checkouts_summary AS (
    SELECT
      order_delivery_id,
      JSONExtractFloat(...) AS checkout_usd,
      MAX(created_at) AS last_instore_checkout_ts
    FROM FRAUD.checkouts
    WHERE
      created_at >= NOW() - INTERVAL 24 hour
      AND order_delivery_id = %{order_delivery_id}
    GROUP BY 1,2
  )
SELECT
  ts.order_delivery_id AS order_delivery_id,
  ts.driver_id AS shopper_id,
  ts.pos_amt_usd AS pos_amt_usd,
  cs.checkout_usd AS instore_checkout_amt_usd
FROM checkouts_summary cs
INNER JOIN transactions_summary ts
  ON cs.order_delivery_id = ts.order_delivery_id
WHERE
  ts.pos_amt_usd > cs.checkout_usd
```

🧠 Engineering knowledge: This is the “classic fraud feature query” shape:
- filter by entity id (`order_delivery_id`)
- filter by time window (`created_at >= now - 24h`)
- aggregate (SUM, MAX)
- join multiple behavioral signals
- output a small feature vector for the evaluator

#### Step 3: Rules reference features (reusability)

📄 From the source: Users create/update rules in the UI that reference the feature definitions for real-time evaluation. Feature definitions are reusable across rules.

🧠 Engineering knowledge: Reuse is a safety and speed win:
- analysts don’t copy/paste SQL into many rules (less drift),
- feature definitions can be versioned and validated in one place.

### ClickHouse operational insights from running Yoda

In simple terms: ClickHouse can be extremely fast, but only if you align ingestion and table layout with your query patterns and security requirements.

📄 From the source: Four lessons:

1) **Insert data in batches**  
Batching reduces per-insert overhead and typically reduces MergeTree merge pressure.

2) **Sorting key matters**  
📄 From the source: queries often select by identifier over short look-backs; sort keys like `(<identifier>, created_at_ts)` reduce scanned data.  
🧠 Engineering knowledge: In ClickHouse, this means choosing `ORDER BY (shopper_id, created_at)` (or similar) so “recent events for shopper 17” are clustered on disk.

💭 Assumption / hypothetical (worked example): With `ORDER BY (shopper_id, created_at)`, rows for one shopper tend to sit next to each other inside parts:

| On-disk order (simplified) | What a query for `shopper_id=17` can do |
|---|---|
| `shopper=16` … `shopper=16` | skip |
| `shopper=17 @ t=10:01` | start scanning |
| `shopper=17 @ t=10:05` | keep scanning |
| `shopper=17 @ t=10:59` | stop when past time window |
| `shopper=18` … `shopper=18` | skip |

3) **Security**  
📄 From the source: sensitive data is streamed into ClickHouse; they enforce two-step access controls (cluster access + dedicated accounts).

4) **Data lag consequences**  
📄 From the source: lag is unavoidable; you trade performance vs accuracy/freshness using batch intervals, TTLs, and request-side processing delays per use-case.

🧠 Engineering knowledge: A practical way to reason about lag is:
- If `flushIntervalSeconds = 10`, then even a healthy pipeline can have up to ~10s of “ingestion batching lag” (plus Kafka/Flink/ClickHouse processing time).
- For some fraud use-cases, you can tolerate that; for others (e.g., immediate checkout blocking), you may need smaller intervals or alternate signals.

## 6. Scaling & performance math

💭 Assumption / hypothetical: Suppose Yoda handles 2,000 decision requests/sec at peak, and each decision triggers 1 ClickHouse query that scans recent activity for one entity over 24h.

### Latency budget intuition

💭 Assumption / hypothetical: If the end-to-end decision must complete in 200 ms p99, the usual reality is that **feature queries** dominate the budget. Rule evaluation is typically just a handful of comparisons.

### Why sort keys and batching matter at 10×

💭 Assumption / hypothetical:
- Without a good sort key, a query might scan 500 MB of parts to find “shopper 17 in last 24h.”
- With `ORDER BY (shopper_id, created_at)`, it might scan 20 MB.

At 10× traffic, scan amplification turns into tail latency. Batch inserts help keep MergeTree stable (fewer tiny parts → fewer merges → more predictable queries).

### What changes at 100×

💭 Assumption / hypothetical: At 100×, you usually need to scale ClickHouse out (shards/replicas), tighten retention/TTLs, and add stronger query guardrails so analyst-authored SQL can’t blow up p99 latency.

## 7. Design decisions & alternatives

📄 From the source: Instacart chose ClickHouse because it fits fast analytical queries + real-time ingestion needs.

🧠 Engineering knowledge: ClickHouse is not the only possible choice. Here’s how the main options compare for “real-time fraud feature store” workloads:

| Option | Strengths | Weaknesses | When to choose |
|---|---|---|---|
| ClickHouse (columnar OLAP) | Fast scans/aggregations, great for “recent window analytics,” strong compression | Requires careful schema/sort keys, operational complexity at scale | Many SQL-defined features over recent windows, need low-latency analytics |
| Redis (in-memory KV) | Very low latency, simple get/set | Harder to do ad-hoc analytics and joins, memory cost | Small set of well-defined features, mostly point lookups |
| Postgres read replica | Easy to start, consistency with source | Analytical queries can overload DB, slower at scale | Early-stage, low QPS, limited feature complexity |
| Kafka Streams / Flink-only state | Streaming-first, can compute features incrementally | Harder to support analyst-authored ad-hoc SQL across many entities | Features are mostly streaming aggregates, and you want precomputed state |

🧠 Engineering knowledge: Instacart’s “self-serve feature definitions with SQL” strongly favors an analytical store that can run flexible queries safely.

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| CDC lag spikes (Postgres → Kafka) | Kafka consumer lag metrics, end-to-end lag gauges | Yoda evaluates with stale facts | Scale connector tasks, reduce downstream backpressure | Capacity planning, alerting on lag SLOs |
| Flink backpressure | Flink dashboard: busy time, backpressure, checkpoint delays | Increased data lag, potential drops | Scale parallelism, tune buffers, reduce downstream slowness | Tune batching, isolate heavy pipelines |
| ClickHouse insert errors | Ingestion logs, ClickHouse system tables | Missing data → incorrect features | Retry inserts, route to DLQ, replay from Kafka | Idempotent writes/dedup keys, schema validation |
| MergeTree merge pressure | ClickHouse metrics (parts, merges, CPU) | Query latency spikes | Increase resources, adjust batch sizes, optimize ingestion | Batch inserts, avoid tiny parts |
| Bad analyst-authored SQL | Query timeouts, high scanned rows/bytes | Decision latency regression | Roll back feature definition version | Templates/guardrails, query limits |
| Access control misconfig | Audit logs, unauthorized query attempts | Data exposure risk | Revoke access, rotate credentials | Two-step controls + least privilege (as blog notes) |
| Data lag exceeds use-case tolerance | Lag metrics vs thresholds | Fraud decisions miss newest signals | Adjust flush interval/TTL, add processing delay | Per-use-case SLOs and configs (blog calls this out) |

## 9. Critical evaluation

**Strengths**
- 📄 From the source: Self-serve workflow shifts iteration speed to analysts/ops and reduced engineering heuristic work (80% → 20%).
- SQL-based feature definitions are powerful and align with ClickHouse strengths.
- Config-driven ingestion reduces bespoke engineering effort and standardizes performance knobs.

**Weaknesses / hidden assumptions**
- Analyst-authored SQL can become a production risk without strong guardrails (timeouts, limits, staging).
- Real-time “freshness” depends on the entire streaming chain; data lag is unavoidable and must be surfaced to rule authors.
- ClickHouse performance depends heavily on schema/sort keys and batching discipline.

## 10. Interview angle (Staff / Principal)

### How to present this design

Frame Yoda as a “real-time decision engine” with three hard requirements: low latency, real-time freshness, and self-serve flexibility. Then explain the key architectural move: route operational data into an analytical store (ClickHouse) so decision-time queries are fast and don’t overload transactional systems.

### Follow-up questions (with model answers)

**Q1: Why not query Postgres directly for features?**  
**A:** OLTP systems are optimized for point lookups and transactional consistency, not repeated windowed aggregations across large tables. ClickHouse is built for analytical scans/aggregations and can be tuned with sort keys to match “entity + look-back” queries.

**Q2: How do you keep analyst-authored SQL from breaking production latency?**  
**A:** Put guardrails around queries: enforce timeouts, scanned-bytes limits, allowlisted functions, templates, and pre-deploy validation on representative data. Also version feature definitions so rollbacks are easy.

**Q3: How do you reason about “real-time” when data lag is unavoidable?**  
**A:** Define lag SLOs per use-case, expose freshness metadata, and tune batch flush intervals/TTLs accordingly. For high-stakes actions, you can add request-side delays or alternate signals with better freshness.

**Q4: What’s the main ClickHouse schema decision you’d push on?**  
**A:** The `ORDER BY` (sort key). The blog states most queries filter by identifier over recent time, so sorting by `(identifier, created_at)` is critical for scan reduction and stable latency.

**Common mistakes:** Underestimating data freshness/lag, and treating ClickHouse schema choices (sort key, batching) as “nice to have” instead of latency-critical.

## 11. Key insights & reusable patterns

- **Decision engine pattern**: split configuration, feature fetching, evaluation, and action execution to isolate the hot path.
- **Self-serve + guardrails**: give analysts power through configs/SQL, but constrain it with safety limits and versioning.
- **Streaming → analytical store**: use CDC/events to maintain a real-time analytical mirror for windowed feature queries.
- **Align storage layout to query shape**: choose sort keys to match “entity + time” access patterns.
- **Lag is a product requirement**: treat freshness as part of correctness, not an implementation detail.

## 12. Common misconceptions

- “ClickHouse is only for dashboards.” It can also serve low-latency analytical feature queries when schema and ingestion are tuned.
- “Real-time means zero lag.” 📄 From the source: lag is unavoidable in asynchronous pipelines; you manage and budget it.
- “Rules engines are the hard part.” In practice, **feature computation and freshness** dominate complexity and p99 latency.

## 13. Revision cheat sheet

- Yoda hot path: **request → feature fetch → rule eval → action dispatch**.
- Data path: **Postgres CDC + events → Kafka → Flink (YAML) → ClickHouse**.
- ClickHouse knobs: **batch inserts**, **sort keys**, **TTLs**, **query limits**. Fraud correctness = **right logic** + **fresh enough data**.

## 14. Self-test questions

<details><summary>Why is ClickHouse a good fit for Yoda’s feature system?</summary>
Answer: Because Yoda needs fast analytical aggregations over recent windows. ClickHouse’s columnar storage and analytical query engine make scans/aggregations fast, and MergeTree ingestion supports continuous writes when batched and properly sorted.
</details>

<details><summary>What is CDC and why does Yoda need it?</summary>
Answer: CDC streams changes from Postgres so ClickHouse can stay fresh without heavy analytical queries against Postgres. Yoda needs real-time facts (orders, transactions, identities) that originate in Postgres.
</details>

<details><summary>What’s the purpose of the config-driven Flink ingestion job?</summary>
Answer: It makes ingestion self-serve: users define YAML mappings and destinations instead of writing custom ingestion code, while enforcing consistent batching and transformations into ClickHouse.
</details>

<details><summary>Why does the ClickHouse sort key matter for fraud feature queries?</summary>
Answer: The blog notes most queries filter by an identifier over a short look-back. Sorting by `(identifier, created_at)` clusters relevant rows together, reducing scanned data and improving latency.
</details>

## ✅ Source coverage map
| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Background | Instacart scale, fraud matters | 📰 plain English; §2 |
| Fraud patterns | Fake accounts, payment fraud, collusion | 📰 plain English; §2 |
| Yoda goal | Decision platform to detect and act | 📰 plain English; §3–§5 |
| Actions | Flag, block, disable; warnings, suspensions, selfie checks | 📰 plain English; §4 running example; Keywords |
| Key characteristics | Self-serve, low latency, real-time | 📰 plain English; §2 |
| Yoda lifecycle step 1 | Analysts CRUD rules via UI | 📰 plain English; §4 flow; §5 |
| Yoda lifecycle step 2 | Decision request arrives | 📰 plain English; §4 sequence |
| Yoda lifecycle step 3 | Feature system fetches from ML, Feature Store, ClickHouse | 📰 plain English; §3 diagram; Keywords |
| Yoda lifecycle step 4 | Evaluation service evaluates rules, produces actions | 📰 plain English; §4; §5 |
| Yoda lifecycle step 5 | Action dispatch consolidates and calls action services | 📰 plain English; §4; §5 |
| Why ClickHouse: columnar | Column-per-storage speeds aggregations | 📰 plain English; §1 columnar mini-lesson; §5 |
| Why ClickHouse: MergeTree | LSM-tree based engines optimized for writing | 📰 plain English; Keywords; §5 ClickHouse fit |
| Why ClickHouse: analytical | Optimized for analytical queries | 📰 plain English; §5 |
| Data sources | Postgres + event data | 📰 plain English; §5 ingestion diagram |
| Postgres details | Postgres stores business-critical entities | 📰 plain English; §5 ingestion |
| CDC mechanism | Debezium Postgres connector → Kafka in Kafka Connect | 📰 plain English; Keywords; §5 ingestion |
| Event ingestion | In-house event ingester validates JSON Schema and publishes to Kafka | 📰 plain English; Keywords; §5 ingestion |
| Flink ingestion job | Config-driven, reads YAML, Kafka → ClickHouse | 📰 plain English; §5 config-driven ingestion |
| YAML config: sources | topic, group id, parallelism, fieldsList with types | §5 YAML excerpt |
| YAML config: destinations | host/port/db/table + flush interval + max buffer size | §5 YAML excerpt |
| ~30 pipelines | ~30 ingestion pipelines running | 📰 plain English; §5 self-serve ingestion |
| Feature workflow step 1 | Create tables + Flink config once | 📰 plain English; §5 workflow |
| Feature workflow step 2 | YAML feature definition with SQL | 📰 plain English; §5 feature definition |
| Feature workflow step 3 | Consume feature definitions in rules | 📰 plain English; §5 step 3 |
| Query pattern | Entity + short look-back analytical pattern | 📰 plain English; §5 SQL explanation |
| Illustrative query details | 24h window, SUM/ MAX, join, filter pos_amt > checkout | §4 running example; §5 SQL block |
| Outcomes: savings | Millions of dollars a year savings | 📰 plain English; §TL;DR |
| Outcomes: flexibility | Self-serve end-to-end workflow | 📰 plain English; §TL;DR; §9 |
| Outcomes: productivity | Engineers 80% → 20% on heuristics | 📰 plain English; §TL;DR; §9 |
| ClickHouse insight: batch inserts | Insert in batches for best performance | 📰 plain English; §5 ClickHouse insights |
| ClickHouse insight: sorting key | Sort key like (identifier, created_at_ts) reduces scan | 📰 plain English; §5 + interview Q4 |
| ClickHouse insight: security | Two-step access controls | 📰 plain English; §5 insights; failure table |
| ClickHouse insight: data lag | Tradeoffs with batch interval, TTL, decision delay | 📰 plain English; §5 + §8 |
| Future plans: expand Yoda | Broaden beyond fraud and improve UI/tooling | 📰 plain English; §📰 future plans |
| Future plans: Flink SQL | Investigate Flink SQL to simplify ingestion | 📰 plain English; Keywords |
| Future plans: Kubernetes | Mature ClickHouse on Kubernetes | 📰 plain English; §📰 future plans |
| Acknowledgements | List of stakeholders/partners | 📰 plain English (noted in future plans section) |

## References

- Instacart Engineering blog: [Real-time Fraud Detection with Yoda and ClickHouse](https://tech.instacart.com/real-time-fraud-detection-with-yoda-and-clickhouse-bd08e9dbe3f4) (text obtained via Freedium mirror; see Access notes)
