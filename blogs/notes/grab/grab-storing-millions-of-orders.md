# How we store and process millions of orders daily — Explained

> **Source:** [How we store and process millions of orders daily](https://engineering.grab.com/how-we-store-millions-orders) · Grab · 15 Aug 2022
> **Concept:** 05-databases-storage-and-caching
> **Related sources used:** none
> **Access notes:** The original post was provided as a local cached text file (`sources/cache/grab-storing-millions-of-orders.md`). Images were not captured, so diagrams are recreated from the text.
> **Reading time:** ~45 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: Grab’s “Order Platform” is the backend system that processes millions of GrabFood/GrabMart orders per day. When a passenger places an order, merchants prepare it, drivers pick it up, and the system needs to reliably create, update, and query orders throughout this lifecycle.

📄 From the source: The team started by deriving requirements from **query patterns** and **traffic patterns**.

- 📄 From the source: The critical **write queries** are “create an order” and “update an order”.
- 📄 From the source: The critical **read queries** include “get order by id” and “get ongoing orders by passenger id”.
- 📄 From the source: The “historical” / “statistics” reads include “get historical orders by various conditions” and “get order statistics (e.g., count of orders)”.

📄 From the source: They group queries into two categories:

- **Transactional queries** (OLTP-style): needed for live order creation/completion. This includes all writes and latency-sensitive reads like “get by id” and “get ongoing orders for a passenger”.
- **Analytical queries** (OLAP-style): historical lookup and statistics “on demand”. These are not essential for on-call order processing.

📄 From the source: Their traffic observation during peaks: **write QPS is 3× primary-key read QPS**, and **range/batch query QPS is 4× primary-key read QPS**.

📄 From the source: From those patterns, they define three design goals:

- **Stability**: handle high read/write QPS and keep online order processing highly available, even if some components are down (degraded experience is acceptable, but users should still be able to create/complete orders).
- **Scalability and cost**: support fast evolving requirements at large scale (“up to a million orders per month” is stated), and stay cost-effective.
- **Consistency**: **strong consistency** for transactional queries, and **eventual consistency** for analytical queries.

📄 From the source: Their first principle is to **separate transactional and analytical workloads** using two databases:

- An **OLTP database** is the “single source of truth” for online processing, and keeps only short-retention data.
- An **OLAP database** stores the same data for longer retention, and serves historical/statistical queries.

📄 From the source: This separation improves stability (OLAP failures don’t block ordering), and cost/scalability (keep OLTP dataset smaller, evolve OLAP schema/indexing more freely).

📄 From the source: Their second principle is to keep OLTP and OLAP aligned via an **asynchronous data ingestion pipeline**. The platform writes to OLTP for online processing, then pushes data asynchronously into the pipeline, which updates OLAP and achieves eventual consistency.

📄 From the source: For OLTP they use **DynamoDB** because it’s partitioned and **three-way replicated**, supports **strongly consistent reads by primary key**, and has **adaptive capacity** to handle hot keys/partitions. They highlight a DynamoDB internal limit per partition: **up to 3000 read capacity units (RCU)** and **1000 write capacity units (WCU)**.

📄 From the source: Their DynamoDB table models each order as an item with `order_id` as the partition key (to support “get by order id”). To support “get ongoing orders by passenger id”, they use a **Global Secondary Index (GSI)** where the partition key is `pax_id_gsi` and the sort key is `created_at`.

📄 From the source: They use a GSI “sparse index” trick: when an order becomes completed, they set `pax_id_gsi` to empty so the item disappears from the GSI. That keeps the GSI small and makes “ongoing orders” queries cheaper.

📄 From the source: Retention for DynamoDB is a challenge. They want a **three-month** retention period. DynamoDB has **TTL** (time-to-live) deletion, but adding TTL to a big table can overload the background scanner and risk outages. Their approach is a careful migration: add TTL only to new items, manually delete items without TTL, run a script to delete old TTL-tagged items, and only after the table shrinks enable the TTL feature safely.

📄 From the source: For OLAP they use **MySQL on RDS** to serve historical/statistical queries. They explicitly did not pick Aurora because RDS was “mature enough” for less critical use cases and cheaper for their access pattern: Aurora charges for storage and requested IOPS; RDS charges for storage, and with General Purpose (SSD) storage IOPS is “free” up to **16k IOPS**.

📄 From the source: They use **MySQL partitioning** for retention: partition the order table **monthly by creation time**, and drop partitions older than **six months** at the beginning of each month.

📄 From the source: The ingestion pipeline is powered by a **Kafka stream** (chosen for a **99.95% SLA**). They also handle producer failures by writing failed messages to **SQS** for retry, and sending to an **SQS DLQ** if retries still fail.

📄 From the source: On the consumer side, they use **back-off retries** at both stream and database layers, and in worst cases can **rewind** Kafka events.

📄 From the source: The pipeline must handle **duplicate messages** and **out-of-order messages**. Duplicates are handled with a database **unique key** (example: `order_id + creation_time`). Out-of-order is handled with (1) a “version update” rule: update only if the event is newer (update-time precision is microseconds), and (2) an **upsert** simulation: if an update arrives before a create, insert-or-update so the final state is correct.

📄 From the source: Impact-wise, after launching this year they “saved significantly on cloud costs” compared to an earlier design that synchronously wrote to DynamoDB and Aurora and retained data forever.

📄 From the source: What’s next: RDS is hard for free-text search, so they plan to explore NoSQL systems like **Elasticsearch**.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
| --- | --- |
| Grab Order Platform | Grab’s distributed backend system for order creation, updates, and query serving for GrabFood/GrabMart orders. |
| GrabFood / GrabMart | Grab’s food delivery and grocery/retail ordering products that produce the “orders” handled by the platform. |
| Query pattern | The shape of reads/writes the system must serve (point reads by id, range queries, stats queries, etc.). |
| Traffic pattern | Observed workload proportions and peaks, used to size and choose storage systems (e.g., writes vs reads QPS ratios). |
| QPS | Queries per second, a way to quantify load for reads/writes. |
| Transactional query | The latency/availability-critical reads/writes used during live order processing. |
| Analytical query | Historical or statistical queries that can tolerate eventual consistency and lower criticality. |
| OLTP | Online Transaction Processing, meaning a database workload optimized for small, critical reads/writes with strict correctness. |
| OLAP | Online Analytical Processing, meaning a database workload optimized for historical queries, scans, aggregates, and flexible indexing. |
| Single source of truth | The authoritative storage system whose state is considered correct (here, DynamoDB for transactional order state). |
| Eventual consistency | A consistency model where replicas/derived stores converge over time, but may temporarily be stale. |
| Strong consistency (point read) | Reads return the latest committed value (here, DynamoDB strongly consistent reads by primary key). |
| Data ingestion pipeline | The asynchronous mechanism that copies OLTP data into OLAP storage and resolves failures/ordering issues. |
| DynamoDB | AWS managed key-value/document store with automatic partitioning, replication, and capacity management. |
| DynamoDB partition | A unit of storage/throughput allocation inside DynamoDB; capacity is distributed across partitions. |
| Replication (three-way) | DynamoDB replicates each partition’s data three ways to survive failures. |
| Partition key (DynamoDB) | The key used to place an item into a partition, enabling fast key-value access. |
| Sort key (DynamoDB) | A secondary key enabling range queries within a partition key (e.g., by time). |
| Range query (DynamoDB) | A query that scans/filters over a range of sort keys (more expensive than point reads). |
| Hot key / hot partition | A key/partition that receives disproportionate traffic, risking throttling or latency spikes. |
| Adaptive capacity | DynamoDB mechanism that shifts capacity to hot partitions and can isolate hot items to dedicated partitions. |
| Read Capacity Unit (RCU) | DynamoDB throughput unit for reads; the blog mentions up to 3000 RCU per partition. |
| Write Capacity Unit (WCU) | DynamoDB throughput unit for writes; the blog mentions up to 1000 WCU per partition. |
| Global Secondary Index (GSI) | A DynamoDB index that provides an alternate key schema for queries (eventually consistent with base table). |
| Sparse index (GSI pattern) | Indexing only a subset of items by making the indexed attribute present only for items of interest. |
| TTL (Time To Live) | DynamoDB feature that auto-deletes items after an expiry time using a background scanner. |
| Background TTL scanner | DynamoDB process that scans for expired items; at very large scale it can create heavy load. |
| Retention period | How long data is kept before deletion (3 months in DynamoDB, 6 months in MySQL partitions per the blog). |
| MySQL RDS | AWS managed MySQL database on RDS, used here for OLAP-style historical/statistical queries. |
| Aurora | AWS database product compatible with MySQL/Postgres; considered but not chosen for OLAP in this post. |
| IOPS | Input/Output operations per second; Aurora bills requested IOPS, while RDS GP SSD includes up to 16k IOPS. |
| MySQL partitioning | Table feature that physically/logically splits data by partition key to prune scans and ease retention drops. |
| Kafka | Distributed log / streaming system, used as the backbone of the ingestion pipeline with 99.95% SLA. |
| Stream rewind | Re-consuming past Kafka events from an earlier offset to rebuild state after a failure or bug. |
| SQS | AWS queue used as a fallback store when producing to Kafka fails, enabling retry without data loss. |
| DLQ (dead letter queue) | A queue where “poison” or repeatedly failing messages are parked for later inspection/replay. |
| Back-off retry | Retry strategy that waits longer between retries to avoid overload and increase chance of recovery. |
| Duplicate message | The same logical event delivered more than once (common in distributed systems during retries). |
| Out-of-order message | Events arriving in a different order than they occurred, requiring versioning/merging logic. |
| Unique key (dedupe) | A database constraint ensuring only one row per logical event/entity key (used to ignore duplicates). |
| Upsert | Insert-or-update write that ensures a row exists and gets updated even if events arrive in unexpected order. |
| Version update | A rule to apply updates only if the incoming event is newer than what’s already stored. |

## TL;DR (5 bullets max)

- **Split OLTP from OLAP**: DynamoDB is the transactional source of truth, while MySQL RDS serves historical/statistical queries.
- **Use an ingestion pipeline for eventual consistency**: OLTP writes are replicated asynchronously into OLAP via Kafka, with SQS/DLQ fallbacks.
- **Model “ongoing orders” with a sparse GSI**: keeping the GSI small makes the hottest passenger queries cheaper.
- **Treat retention as a first-class scaling problem**: TTL/partition drops reduce cost, but must be rolled out carefully to avoid outages.
- **Design for duplicates and reordering**: idempotency (unique keys), versioning, and upserts are mandatory when copying data via streams.

## 1. Prerequisites — concepts you need first

### OLTP vs OLAP (why you often split them)
**What it is:** OLTP systems are optimized for many small, correctness-critical reads/writes. OLAP systems are optimized for flexible queries over lots of data (filters, aggregates, reports).

**Why it matters here:** The blog’s entire architecture is “OLTP for live ordering, OLAP for history/statistics”, with different retention and consistency needs.

**How it works (tiny example):**
- OLTP query: “`GET /orders/{id}`” needs a single item lookup in milliseconds.
- OLAP query: “How many completed orders did we have last month in region X?” scans/aggregates many rows.
Splitting prevents OLAP scans from stealing resources from order placement.

### Strong consistency vs eventual consistency (choosing what must be correct now)
**What it is:** Strong consistency means reads reflect the latest committed write. Eventual consistency means derived copies might lag but will converge.

**Why it matters here:** Grab needs strong consistency for “create/update/get ongoing order” (a user can’t see the wrong state), but can accept eventual consistency for “historical stats”.

**How it works (tiny example):** If an order transitions `Ongoing → Completed` at 10:00:00.123456, OLTP must reflect that immediately. OLAP may reflect it seconds/minutes later; the UI for stats tolerates that.

### DynamoDB keys + GSI (how you get different query shapes)
**What it is:** DynamoDB’s base table uses a partition key (and optional sort key) to serve point and range queries. A GSI provides an alternate key schema for different query patterns.

**Why it matters here:** The blog’s two OLTP read paths are “get by order id” (base table PK) and “get ongoing orders by passenger” (GSI by passenger).

**How it works (tiny example):**
- Base table PK: `order_id=order2` → returns the order item.
- GSI PK: `pax_id_gsi=Alice` and SK prefix/time range → returns multiple order ids for Alice.

### Sparse index pattern (index only what you need)
**What it is:** A sparse index is an index where only items with a specific attribute are included.

**Why it matters here:** Grab wants the “ongoing orders” index to contain only ongoing orders, so the index stays small/cheap.

**How it works (tiny example):** Store `pax_id_gsi='Alice'` only while state is `Ongoing`. When state becomes `Completed`, set it to empty/null so the item vanishes from the GSI.

### Stream-based replication (why duplicates/out-of-order are normal)
**What it is:** Copying data by emitting events to a stream and consuming them elsewhere.

**Why it matters here:** The OLAP store is filled via Kafka, not by synchronous dual-writes.

**How it works (tiny example):** If producer retries, the same “order updated” event can be published twice. If partitions/consumers reorder delivery, “update” can appear before “create”. Your consumer+DB writes must be idempotent and order-aware.

### Partitioning for retention (dropping data cheaply)
**What it is:** Partitioning splits a large table by a key (often time) so old partitions can be dropped quickly.

**Why it matters here:** Grab keeps short retention in OLTP (3 months) and longer in OLAP (6+ months); dropping old partitions avoids row-by-row deletes.

**How it works (tiny example):** If the OLAP table is partitioned by month, dropping `p2026_05` deletes May’s data by metadata operation instead of deleting millions of rows.

## 2. The problem

### Requirements

📄 From the source: The system must support:

- Create orders and update order state.
- Read by order id.
- Read “ongoing orders by passenger id”.
- Read historical orders by various filters and fetch order statistics.

📄 From the source: The system must survive component failures with degraded operation (still create/complete orders), scale with high peak QPS, remain cost-effective, and meet consistency goals (strong for transactional, eventual for analytical).

### What broke / why the earlier approach was risky

📄 From the source: The earlier solution synchronously wrote to **DynamoDB and Aurora**, and kept data forever.

🧠 Engineering knowledge: Synchronous dual-writes to two databases are a classic failure-mode amplifier:
- If either DB is slow/unavailable, your order-placement path becomes slow/unavailable.
- If you partially succeed (one DB write succeeds, other fails), you have inconsistency that is hard to repair.
- “Keep data forever” makes storage cost grow without bound and makes retention operations more dangerous.

### Why a new design is necessary

📄 From the source: Peak traffic is write-heavy and range/batch queries are even heavier relative to point reads. Serving everything from one system forces a single storage engine to satisfy conflicting goals.

🧠 Engineering knowledge: When workloads mix, “noisy neighbors” appear: analytics scans and secondary-index maintenance can steal CPU/IO from transactional operations. Splitting OLTP/OLAP is a stability pattern: protect the user-facing path.

## 3. The solution at a glance

```mermaid
flowchart LR
  OP["Order Platform (services)"] -->|"sync writes/reads"| DDB["DynamoDB (OLTP, source of truth)\n- short retention (3 months)"]

  OP -->|"async events"| ING["Data ingestion pipeline"]

  ING -->|"consume & write"| RDS["MySQL RDS (OLAP)\n- longer retention\n- history + stats queries"]

  subgraph ING["Data ingestion pipeline"]
    P["Producer"] -->|"publish"| K["Kafka stream (99.95% SLA)"]
    P -->|"on failure"| Q["SQS retry queue"]
    Q -->|"replay"| K
    Q -->|"too many failures"| DLQ["SQS DLQ"]
    K --> C["Consumer"]
    C -->|"back-off retry"| RDS
  end
```

One-paragraph explanation:

📄 From the source: The Order Platform treats DynamoDB as the stable, scalable transactional database for live order processing (including strong consistent reads by primary key). A separate MySQL RDS database stores longer-lived order history and supports less critical analytical queries. An asynchronous ingestion pipeline (Kafka + SQS fallback) copies changes from OLTP to OLAP, achieving eventual consistency without coupling OLAP failures to the ordering path.

## 4. How it works — step by step

### Running example

We’ll trace one passenger, Alice, creating and completing two orders.

- `order1` created at 09:00, state `Ongoing`
- `order2` created at 09:30, state `Ongoing`
- Later `order1` transitions to `Completed`

### Step-by-step flow (transactional + ingestion)

1. **Create order**: Order Platform writes `order_id=order1` to DynamoDB base table.
2. **Index for ongoing orders**: In the same logical update, it sets `pax_id_gsi='Alice'` so the order appears in the GSI for Alice.
3. **Serve transactional reads**:
   - “Get order by id”: strongly consistent read by `order_id`.
   - “Get ongoing orders by passenger”: query GSI by `pax_id_gsi='Alice'`, ordered by `created_at`.
4. **Emit change event**: Order Platform asynchronously publishes an “order created/updated” event into Kafka.
   - If Kafka publish fails, it stores the message in SQS for retry; repeated failures go to DLQ.
5. **Consumer writes OLAP**: A Kafka consumer reads events and writes them into MySQL RDS, retrying with back-off on transient errors.
6. **Handle duplicates**: MySQL enforces a unique key (e.g., `order_id + creation_time`) so replayed events don’t create duplicates.
7. **Handle out-of-order**:
   - If an “update” arrives before a “create”, consumer performs an upsert simulation to ensure the row exists.
   - If older updates arrive late, consumer applies version-update logic using microsecond-precision update time.
8. **Complete order**: When `order1` becomes `Completed`, Order Platform updates the DynamoDB item and sets `pax_id_gsi` to empty so the item disappears from the “ongoing orders” GSI (sparse index).
9. **Retention**:
   - DynamoDB items expire after 3 months (managed carefully via TTL migration).
   - MySQL partitions older than 6 months are dropped monthly.

### Sequence diagram

```mermaid
sequenceDiagram
  participant U as User
  participant OP as Order Platform
  participant D as DynamoDB OLTP
  participant P as Ingestion Producer
  participant K as Kafka
  participant Q as SQS
  participant C as Ingestion Consumer
  participant M as MySQL RDS OLAP

  U->>OP: Place order (order1)
  OP->>D: PutItem(order1, state=Ongoing, pax_id_gsi=Alice)
  OP->>P: Emit event(order_created)
  alt Kafka publish succeeds
    P->>K: Produce(event)
  else Kafka publish fails
    P->>Q: SendMessage(event)
    Q->>K: Retry publish later
  end

  C->>K: Poll events
  C->>M: Upsert row (dedupe + versioning)

  U->>OP: Complete order (order1)
  OP->>D: UpdateItem(state=Completed, pax_id_gsi=empty)
  OP->>P: Emit event(order_completed)
  P->>K: Produce(event)
  C->>K: Poll events
  C->>M: Update row (version update)
```

## 5. Deep dive — internals

### DynamoDB for OLTP (why it matches the hot path)

In simple terms: DynamoDB is used for the user-facing order lifecycle because it scales horizontally, stays highly available, and supports strong point reads by primary key.

📄 From the source: DynamoDB tables are partitioned and each partition is three-way replicated. It supports strong consistent reads by primary key, and adaptive capacity to handle hotkey traffic.

```mermaid
flowchart TD
  A["Incoming OLTP traffic\n- writes (create/update)\n- reads by order_id\n- reads by passenger ongoing"] --> B["DynamoDB table"]
  B --> C["Partitions (sharded internally)"]
  C --> R1["Replica 1"]
  C --> R2["Replica 2"]
  C --> R3["Replica 3"]
  B --> AC["Adaptive capacity\nshifts throughput to hot partitions\nmay isolate hot items"]
```

🧠 Engineering knowledge: The key design question with DynamoDB is always “what is my partition key, and what queries does that unlock?” The blog’s approach chooses `order_id` as the partition key because “get order by id” is the most fundamental lookup.

### DynamoDB table modeling (base item schema)

In simple terms: Each order is stored as a single DynamoDB item keyed by `order_id`, enabling constant-time reads/writes for the order lifecycle.

📄 From the source: The table contains multiple order items and uses `order_id` as the partition key.

Worked example (from the blog’s table, lightly reformatted):

| order_id (PK) | state | pax_id | created_at | pax_id_gsi |
| --- | --- | --- | --- | --- |
| order1 | Ongoing | Alice | 9:00am | (present) |
| order2 | Ongoing | Alice | 9:30am | (present) |
| order3 | Completed | Alice | 8:30am | (empty) |

🧠 Engineering knowledge: For OLTP, this “single item per order” shape makes updates straightforward: status transitions become `UpdateItem` operations. The main risk becomes hot partitions if some key is overloaded—here, using a high-cardinality order id helps distribute writes.

### GSI for “ongoing orders by passenger” (batch query)

In simple terms: A GSI lets DynamoDB answer queries by passenger id, returning multiple ongoing orders without scanning the whole base table.

📄 From the source: The GSI uses `pax_id_gsi` as its partition key and is eventually consistent with the main table.

Worked example (from the blog’s GSI table):

| pax_id_gsi (PK) | created_at (SK) | order_id |
| --- | --- | --- |
| Alice | 9:00am | order1 |
| Alice | 9:30am | order2 |

🧠 Engineering knowledge: GSIs trade off cost and correctness:
- They add write amplification (base-table writes must update the index).
- They are commonly eventually consistent, so a just-created ongoing order might not appear instantly in the GSI.
The blog’s design accepts eventual consistency for this specific batch query because the platform prioritizes strong consistency “by primary key”.

### Sparse index trick (keeping the GSI tiny)

In simple terms: Only ongoing orders are indexed; completed orders are removed from the index by clearing the indexed attribute.

📄 From the source: When an order status changes from ongoing to completed, they set `pax_id_gsi` to empty so DynamoDB automatically deletes the linked GSI item. At any time, the GSI stores only ongoing orders.

ASCII sketch:

- Base table always keeps all orders (within retention).
- GSI keeps only orders where `pax_id_gsi` is set.

```
Base table item:
  order_id=order1, state=Completed, pax_id=Alice, pax_id_gsi=""  -> not in GSI

GSI item exists only when pax_id_gsi is non-empty:
  pax_id_gsi=Alice, created_at=09:30, order_id=order2
```

🧠 Engineering knowledge: This pattern reduces index size and improves query latency/cost because the “ongoing orders per passenger” set is typically much smaller than “all orders per passenger”.

### Data retention in DynamoDB (TTL without self-inflicted outages)

In simple terms: TTL is useful but dangerous to enable on giant tables; migrate carefully so the TTL scanner doesn’t overload the system.

📄 From the source: Their DynamoDB retention is three months. Enabling TTL on big tables can overload the background scanner and might cause outages. Their solution:

1. Add a TTL attribute only to new items.
2. Manually delete items without TTL attributes.
3. Run a script to delete items with TTL attributes that are too old.
4. After the table becomes small, enable TTL on the TTL attribute.

```mermaid
flowchart LR
  subgraph Phase1["Phase 1: Prepare"]
    N["New items get ttl_at"]
    O["Old items have no ttl_at"]
  end

  Phase1 --> Phase2["Phase 2: Shrink table\n- delete old items without ttl_at\n- script delete too-old ttl_at items"]
  Phase2 --> Phase3["Phase 3: Enable TTL safely\n(background scanner load is manageable)"]
```

🧠 Engineering knowledge: TTL deletion is asynchronous and not instantaneous. A safe operational mindset is to treat “deletion load” as real workload. If deletes spike, they can consume write capacity, increase latency, and trigger throttling. That’s why this staged strategy exists.

### Why MySQL RDS for OLAP (and why not Aurora)

In simple terms: MySQL RDS is used for less critical analytics/history because it’s mature and cost-effective for their access pattern.

📄 From the source: They chose RDS over Aurora. Even if Aurora has better HA, RDS is “enough” for less critical use cases. Cost-wise, Aurora charges for storage + requested IOPS; RDS charges for storage, and with General Purpose SSD, IOPS is free up to 16k IOPS.

Table (what the blog is optimizing for):

| Dimension | Aurora (as described in the blog) | MySQL RDS (GP SSD, as described in the blog) | Why that matters here |
| --- | --- | --- | --- |
| Billing drivers | Storage + **requested IOPS** | Storage (IOPS included up to **16k**) | If you need high IOPS for bursts, paying per requested IOPS can dominate cost. |
| HA posture | Potentially higher | “Enough” for less critical OLAP queries | OLAP failures shouldn’t break ordering, so the system can accept a simpler HA tier. |

💭 Assumption / hypothetical (cost intuition): Suppose the OLAP workload needs bursts of ~8k IOPS and stores ~2 TB.
- With Aurora-style billing (storage + requested IOPS), you would pay for provisioning ~8k IOPS even if it’s only needed during peaks.
- With RDS GP SSD (storage-priced, IOPS free up to 16k), the same burst stays within the “included” IOPS envelope, so the cost pressure shifts mainly to storage size and instance sizing.

This matches the blog’s stated tradeoff: accept “good enough” availability for OLAP in exchange for a simpler, cheaper cost model.

🧠 Engineering knowledge: OLAP here is not “warehouse scale” in the Redshift/Snowflake sense; it’s “serve historical queries on demand.” A relational database can be a pragmatic choice if queries are moderate and operational complexity must stay low.

### MySQL partitioning for retention (drop old data by month)

In simple terms: Partitioning by creation month makes “delete old data” cheap and helps queries that filter by month.

📄 From the source: The order table is partitioned monthly by creation time. Since access is mostly by month, this reduces cross-partition queries. Partitions older than six months are dropped at the beginning of each month.

Worked example:

| Partition | Time range | Action |
| --- | --- | --- |
| `p2026_11` | Nov 2026 | kept |
| `p2026_10` | Oct 2026 | kept |
| `p2026_05` | May 2026 | dropped (if now Dec 2026) |

🧠 Engineering knowledge: Partition pruning means a query like “orders in Oct 2026” touches only `p2026_10`, not the whole table. Dropping an old partition avoids expensive row deletes.

### Ingestion pipeline architecture (Kafka + SQS + DLQ)

In simple terms: The pipeline copies order changes from OLTP to OLAP using a stream, with a queue fallback to avoid losing events.

📄 From the source: Kafka is used because it has 99.95% SLA and is decoupled from the database types. If the producer fails, store the message in SQS and retry; if retry fails, move to SQS DLQ.

```mermaid
flowchart LR
  OP["Order Platform"] -->|"emit event"| P["Producer"]
  P -->|"publish"| K["Kafka"]
  P -->|"failure"| Q["SQS retry"]
  Q -->|"retry publish"| K
  Q -->|"give up"| D["SQS DLQ"]
  K -->|"consume"| C["Consumer"]
  C -->|"write"| M["MySQL RDS"]
```

🧠 Engineering knowledge: This is essentially “durable asynchronous replication”. Kafka provides ordered logs per partition; SQS is used as an emergency buffer when the primary stream write path is broken.

### Consumer correctness: retries, duplicates, out-of-order

In simple terms: When you replicate via streams, you must assume events can be repeated or reordered; correctness comes from idempotent writes plus versioning.

📄 From the source: Consumers use back-off retry at stream and database levels, and can rewind Kafka events in worst cases. Duplicates are handled with a unique key (example `order_id + creation_time`). Out-of-order is handled via version update (microsecond precision update time) and upsert simulation (update before create).

Worked example (out-of-order):

- Event A: `Update(order1, state=Completed, updated_at=10:00:00.900000)`
- Event B: `Create(order1, state=Ongoing, created_at=09:00:00.100000)`

If A arrives before B:
1. Consumer upserts row for `order1` (inserts if missing) with state Completed.
2. When B arrives later, version-update logic sees `updated_at` is older than what we have and ignores/downgrades it.

🧠 Engineering knowledge: This is the heart of “exactly-once effect” even when delivery is at-least-once. You rarely get exactly-once delivery; you engineer exactly-once outcomes.

## 6. Scaling & performance math

📄 From the source: Peak writes are 3× primary-key reads, and range/batch queries are 4× primary-key reads.

💭 Assumption / hypothetical: Suppose peak primary-key reads are 5,000 QPS. Then:
- Writes ≈ 15,000 QPS
- Range/batch queries ≈ 20,000 QPS

### Where is the real bottleneck likely to be?

🧠 Engineering knowledge: Range/batch queries (like “ongoing orders by passenger”) are often the bottleneck because:
- They return multiple items.
- They depend on index/table locality and can hit hot passengers.

### DynamoDB partition capacity (back-of-envelope)

📄 From the source: A DynamoDB partition can deliver up to 3000 RCU and 1000 WCU.

💭 Assumption / hypothetical: If each order update consumes ~1 WCU (depends on item size), then 15,000 writes/sec would need at least 15 partitions’ worth of write throughput (
\(15000 / 1000 = 15\)). In practice you provision headroom and avoid hot partitions.

💭 Assumption / hypothetical: If “get order by id” uses strongly consistent reads and costs ~1 RCU per read (depends on item size), then 5,000 reads/sec needs ~2 partitions’ worth of read throughput (
\(5000 / 3000 \approx 1.67\)). Again, the real risk is hot-key skew, not average throughput.

### Why the sparse GSI matters

🧠 Engineering knowledge: The GSI query “ongoing orders by passenger” will scale with “number of ongoing orders per passenger” rather than “total orders per passenger”. If you keep only ongoing orders in the index, you lower:
- storage cost for the index,
- query read units,
- response payload sizes,
- and the likelihood of scanning irrelevant completed orders.

### MySQL partitioning impact

📄 From the source: Partitioning is monthly and aligns with access patterns.

🧠 Engineering knowledge: Partition pruning can turn a “scan 6+ months of data” query into “scan 1 month partition”, which is a multiplicative improvement. Retention as partition drops keeps table size bounded, improving index/cache behavior.

### What changes at 10× / 100× scale?

- **10× orders**:
  - DynamoDB: watch hot partitions (adaptive capacity helps, but model keys carefully).
  - Kafka: watch consumer lag and partition count (increase partitions to scale consumers).
  - MySQL: may require read replicas or moving heavy analytics to a warehouse.
- **100× orders**:
  - OLAP likely becomes the limiter; “MySQL for OLAP” may need to evolve to Elasticsearch/ClickHouse/warehouse depending on query complexity.
  - Operational load from retention, backfills, and stream rewinds grows dramatically; you need automated replay tooling and strong observability.

## 7. Design decisions & alternatives

### Why “separate OLTP and OLAP” is a good stability decision

📄 From the source: OLTP is the single source of truth; OLAP failures won’t affect online transactions.

🧠 Engineering knowledge: This is a classic “blast radius” reduction pattern.

### Alternative choices (table)

| Decision point | Chosen in blog | Plausible alternatives | When you’d choose the alternative |
| --- | --- | --- | --- |
| OLTP store | DynamoDB | MySQL/Postgres, Cassandra, Aurora | Choose relational if you need rich transactions/joins; choose Cassandra if you want wide-column + self-managed tradeoffs. |
| Ongoing orders query | DynamoDB GSI + sparse index | Separate “ongoing orders” table, Redis cache, materialized views | Choose separate table if you want stronger control; choose Redis if you can tolerate cache invalidation complexity. |
| OLAP store | MySQL RDS | Aurora, Elasticsearch, ClickHouse, Redshift/Snowflake | Choose Elasticsearch for search-heavy queries; ClickHouse/warehouse for heavy aggregates and BI. |
| Replication mechanism | Kafka + SQS fallback | Kinesis, DynamoDB Streams, CDC (binlog) | Use CDC if OLTP is relational; use DynamoDB Streams if you want native DDB change events; use Kinesis if you prefer managed stream ops. |
| Consistency model | Strong in OLTP, eventual in OLAP | Strong everywhere (dual-write), eventual everywhere | Strong everywhere raises availability risk; eventual everywhere risks user-visible staleness in core flows. |

### Why not synchronous dual writes (most of the time)

📄 From the source: Earlier they wrote synchronously to DynamoDB and Aurora.

🧠 Engineering knowledge: Dual writes make correctness and availability worse unless you add distributed transactions (usually impractical). A pipeline with replay (Kafka rewind) is easier to recover from.

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
| --- | --- | --- | --- | --- |
| DynamoDB hot partition or hot passenger in GSI | Elevated latency/throttles, WCU/RCU throttling metrics | Slow “ongoing orders” queries; possibly degraded UX | Increase capacity, adjust access patterns, consider sharding keys | Use high-cardinality keys; rely on adaptive capacity; enforce per-user rate limits |
| TTL migration overload | Increased write throttling, elevated error rates during deletes | Potential partial outage (blog warns TTL scanner load can cause outages) | Pause/slow deletes, temporarily increase capacity | Stage TTL rollout as described; run controlled scripts |
| Kafka producer failure | Producer error rates, SQS queue depth rising | OLAP lag increases; OLTP still works | Use SQS retries; later replay into Kafka | Multi-AZ Kafka, strong producer retry + backpressure |
| Poison messages in pipeline | DLQ depth increases | Some orders missing/stale in OLAP | Inspect DLQ, fix consumer, replay | Schema validation, compatibility checks, robust parsing |
| Consumer lag/backlog | Kafka consumer lag metrics | OLAP becomes stale; stats/historical queries delayed | Scale consumers, add partitions, rewind safely | Capacity planning, autoscaling, backpressure |
| Duplicate events due to retries | Unique-key violations or idempotency counters | Without dedupe, OLAP would overcount or create duplicates | Rely on unique key + upsert to make duplicates harmless | Enforce idempotent writes by design |
| Out-of-order events | Version conflicts, older timestamps arriving late | Incorrect final state if not handled | Apply version update rule; use upsert | Store event time/update time; microsecond precision; deterministic merge rules |
| MySQL partition drop mistake | Missing partitions, query failures | Loss of historical data beyond intended | Restore from backups, re-ingest if possible | Strict retention policy automation, runbooks, backups |

## 9. Critical evaluation

### Strengths

- 📄 From the source: OLTP/OLAP split isolates critical ordering from analytics failures.
- 📄 From the source: DynamoDB + adaptive capacity addresses scaling/hotkey issues.
- 📄 From the source: Pipeline explicitly handles retries, duplicates, and out-of-order.
- 🧠 Engineering knowledge: Sparse GSI is a high-leverage cost/latency optimization.

### Weaknesses / hidden assumptions

- 🧠 Engineering knowledge: “Get ongoing orders by passenger” relies on an eventually consistent GSI. If the product requires immediate correctness for that view, you may need stronger guarantees (or fallback to base-table point reads).
- 🧠 Engineering knowledge: MySQL for OLAP can hit limits as query complexity grows (search, large aggregates, concurrent scans). The blog already hints at this (free text search difficulty).
- 🧠 Engineering knowledge: The TTL migration procedure is operationally complex; scripts must be safe, throttled, and observable.

### Improvements you might explore

- Add a “reconciliation” job that periodically compares OLTP vs OLAP for a sample of orders to detect drift.
- Add schema/versioning to events so consumers can handle evolution safely.
- If search becomes a core requirement, push a subset of OLAP fields to Elasticsearch with its own ingestion + retention plan.

## 10. Interview angle (Staff / Principal)

### How to present this design in an interview

Explain it as “protect the hot path”:

1. Identify the two workloads (live order processing vs historical/statistics).
2. Show why a single database or dual-write approach creates instability/cost.
3. Propose OLTP/OLAP split with an async ingestion pipeline.
4. Highlight correctness techniques: idempotency, dedupe keys, versioning, upserts, replay/rewind.
5. Highlight operational techniques: retention, partitioning, DLQ, metrics, runbooks.

### Follow-up questions (with model answers)

**Q1: How do you guarantee OLAP correctness if Kafka is at-least-once?**

<details><summary>Answer</summary>
Use idempotent writes: a unique key per logical entity/event, plus upserts. Duplicates become harmless because the DB rejects/overwrites the same logical row. For ordering, store a version/timestamp and apply updates only if newer.
</details>

**Q2: What happens if OLAP is down for hours?**

<details><summary>Answer</summary>
OLTP remains available because it’s decoupled. OLAP becomes stale. Recovery is to resume consumers, process backlog, and optionally rewind/replay. You should monitor consumer lag and have SLOs for “time-to-consistency”.
</details>

**Q3: Why is the sparse GSI important beyond cost?**

<details><summary>Answer</summary>
It improves latency and reduces hot-partition pressure by shrinking the index working set. It also makes the query semantics cleaner: “ongoing orders” query naturally returns only ongoing orders without additional filtering.
</details>

**Q4: How would you evolve the event schema without breaking consumers?**

<details><summary>Answer</summary>
Version events and use backward/forward-compatible encoding. Consumers should tolerate unknown fields and have explicit defaults. Roll out producers first, then consumers, with a compatibility test pipeline.
</details>

**Q5: When would MySQL stop being viable for OLAP here?**

<details><summary>Answer</summary>
When query complexity becomes search-heavy, aggregation-heavy, or high concurrency causes IO/CPU saturation. At that point you might introduce Elasticsearch for search, or a columnar store/warehouse for analytics.
</details>

**Q6: How do you handle “exactly once” requirements?**

<details><summary>Answer</summary>
You typically engineer exactly-once effects, not delivery: dedupe keys, idempotent upserts, deterministic merge/version rules, and replay capability. If you truly need transactional exactly-once across stream+DB, you might use Kafka transactions + idempotent producers and carefully manage consumer offsets with DB commits.
</details>

### Common mistakes

- Treating OLAP as equally critical and coupling it to OLTP (dual writes).
- Ignoring duplicates/out-of-order events until production incidents.
- Designing DynamoDB keys based on “entities” rather than query patterns.
- Forgetting retention and paying an ever-growing storage bill.

## 11. Key insights & reusable patterns

- Split critical OLTP workloads from analytical workloads to reduce blast radius.
- Use a stream-based ingestion pipeline with replay to avoid dual-write coupling.
- Model “active set” queries (like “ongoing orders”) with sparse indexes to keep hot indexes small.
- Treat retention (TTL/partition drops) as a scaling feature, not cleanup.
- Build correctness for at-least-once + reordering: idempotency, versioning, upsert.

## 12. Common misconceptions

- “Kafka’s SLA means I’ll never lose events.” (You still need retries, DLQs, and replay.)
- “Eventual consistency is sloppy.” (It’s a deliberate tradeoff: protect the hot path while still serving history/stats.)
- “TTL is just a toggle.” (At large scale, TTL deletion load can cause real outages; rollout matters.)
- “A GSI is just an index like SQL.” (It’s a separate physical structure with its own consistency and cost behavior.)

## 13. Revision cheat sheet

- **Workload split**: OLTP (DynamoDB) for live ordering, OLAP (MySQL RDS) for history/stats.
- **Consistency**: strong for point reads/writes in OLTP, eventual for OLAP via ingestion pipeline.
- **Ongoing orders query**: GSI by passenger id + sparse index pattern.
- **Retention**: DynamoDB 3 months (staged TTL rollout), MySQL partitions monthly and drop >6 months.
- **Ingestion correctness**: back-off retries, unique keys for dedupe, version updates + upsert for out-of-order, rewind for recovery.

## 14. Self-test questions

1) Why does splitting OLTP and OLAP improve stability?

<details><summary>Answer</summary>
Because OLAP failures/slow queries can’t take down the online ordering path; OLTP stays small and optimized for the hot path.
</details>

2) In the blog’s design, which queries require strong consistency, and which can be eventual?

<details><summary>Answer</summary>
Transactional queries (create/update/get by id, and core online flows) require strong correctness; analytical history/stats can be eventual. The blog explicitly calls for strong consistency for transactional and eventual for analytical.
</details>

3) How does the sparse GSI make “ongoing orders by passenger” cheaper?

<details><summary>Answer</summary>
Completed orders are removed from the GSI by clearing the indexed attribute, so queries scan a smaller active set and the index storage stays small.
</details>

4) Why can enabling DynamoDB TTL on a huge table be risky?

<details><summary>Answer</summary>
TTL deletions are driven by a background scanner; at very large scale, the delete workload can overload capacity and contribute to outages. The blog warns about this and uses a staged rollout.
</details>

5) Why do duplicates naturally occur in the ingestion pipeline?

<details><summary>Answer</summary>
Retries can publish the same message more than once; at-least-once delivery is common. Correctness requires idempotent writes (unique keys, upsert).
</details>

6) How do you handle out-of-order events in a stream-to-DB replication?

<details><summary>Answer</summary>
Use versioning (only apply newer updates) and upsert so updates before creates still result in a correct final row.
</details>

7) What operational signals would you watch to ensure OLAP freshness?

<details><summary>Answer</summary>
Kafka consumer lag, SQS queue depth, DLQ size, consumer error rates, and “time since last processed event” per partition.
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
| --- | --- | --- |
| Title / premise | Order Platform stores/processes millions of orders daily | 📰 plain English; §2 problem |
| Introduction | Real-world order lifecycle and goal of sharing DB design journey | 📰 plain English intro |
| Background: query patterns | Lists create/update, get by id, get ongoing by pax, historical, stats | 📰 plain English; §2 requirements |
| Transactional vs analytical | Defines transactional (critical) vs analytical (history/stats) | 📰 plain English; §1 prerequisites |
| Traffic patterns | Peak writes 3× pk reads; range QPS 4× pk reads | 📰 plain English; §6 scaling math |
| Design goals (3) | Stability, scalability+cost, consistency (strong vs eventual) | 📰 plain English; §2; TL;DR |
| Solution principle 1 | Separate OLTP and OLAP databases | 📰 plain English; §3 diagram; §7 |
| Benefits of split | OLTP as SoT, OLAP failures won’t affect transactions; cost/scaling benefits | 📰 plain English; §2; §7 |
| Solution principle 2 | Add ingestion pipeline for eventual consistency | 📰 plain English; §3 diagram; §4 flow |
| Figure 1 | Overview: OLTP + ingestion pipeline + OLAP | §3 Mermaid architecture diagram |
| OLTP detail: query categories | Key-value (by order id) vs batch (ongoing by pax) | §5 DynamoDB modeling + GSI |
| OLTP DB choice | Use DynamoDB for OLTP | 📰 plain English; §5 DynamoDB |
| DynamoDB reason 1 | Partitioned and three-way replicated | 📰 plain English; §5 DynamoDB diagram |
| DynamoDB reason 2 | Strong consistent reads by primary key | 📰 plain English; §1 consistency; §5 |
| DynamoDB reason 3 | Adaptive capacity handles hot keys, can isolate hot items | 📰 plain English; §5 DynamoDB |
| DynamoDB partition limits | Up to 3000 RCU and 1000 WCU per partition | 📰 plain English; §6 scaling math |
| Figure 2 description | DynamoDB table structure overview (PK/SK) | §5 table modeling; prerequisites |
| Base table schema | Items with partition key `order_id` to support get-by-id | §5 table modeling |
| Example order table | Shows orders with state/pax_id/created_at | §5 table modeling table |
| GSI usage | Uses GSI for ongoing orders by passenger id | 📰 plain English; §5 GSI |
| GSI example table | `pax_id_gsi` PK, `created_at` SK, returns order ids | §5 GSI table |
| Sparse index feature | Clear `pax_id_gsi` on completion to delete from GSI | 📰 plain English; §5 sparse index |
| Retention problem | TTL on big tables overloads scanner, risk outage | 📰 plain English; §5 retention |
| Retention solution steps | TTL only on new items, manual delete, script delete, then enable TTL | §5 retention flowchart |
| DynamoDB retention period | Keep DynamoDB data for three months | 📰 plain English; §5 retention |
| DynamoDB cost note | Charged by storage + provisioned read/write, on-demand, cheaper than RDS | §2 (earlier cost risk); §9 notes |
| OLAP DB choice | Use MySQL RDS for historical/statistical OLAP queries | 📰 plain English; §5 OLAP |
| Why not Aurora | RDS mature enough; Aurora charges IOPS, RDS GP SSD includes IOPS | 📰 plain English; §5 OLAP |
| IOPS number | GP SSD supports up to 16k IOPS | 📰 plain English; Keywords; §5 |
| OLAP retention | MySQL partitioning monthly; drop partitions older than six months monthly | 📰 plain English; §5 partitioning |
| Figure 3 | Data ingestion pipeline architecture | §3 and §5 Mermaid diagrams |
| Kafka choice | Kafka stream used, 99.95% SLA, DB-type agnostic | 📰 plain English; §5 ingestion |
| Producer failure handling | On producer failure store in SQS and retry; else DLQ | 📰 plain English; §3; §5 ingestion |
| Consumer reliability | Back-off retry at stream+DB; can rewind events | 📰 plain English; §5 consumer correctness |
| Duplicate handling | Use DB unique key (order_id + creation time example) | 📰 plain English; §5 consumer correctness |
| Out-of-order handling 1 | Version update using microsecond precision update time | 📰 plain English; §5 consumer correctness |
| Out-of-order handling 2 | Upsert simulation for update-before-create | 📰 plain English; §5 consumer correctness |
| Impact | Saved significantly on cloud costs vs synchronous dual-write forever retention | 📰 plain English; §2 problem |
| Conclusion recap | DynamoDB for stability, RDS for flexible OLAP, retention for cost, pipeline for eventual consistency | 📰 plain English; TL;DR; §11 |
| What’s next | RDS hard for free text search; explore Elasticsearch | 📰 plain English; §9 improvements |
| References | AWS DynamoDB intro video is cited | References section |

## References

- Grab Engineering. “How we store and process millions of orders daily.” 15 Aug 2022. `https://engineering.grab.com/how-we-store-millions-orders`
- Amazon Web Services. “Build with DynamoDB: S1 E1 – Intro to Amazon DynamoDB” (YouTube video referenced by the blog). `https://www.youtube.com/`
