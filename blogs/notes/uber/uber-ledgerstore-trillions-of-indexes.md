# LedgerStore Trillions of Indexes (and the migration behind it) — Explained

> **Source:** [How LedgerStore Supports Trillions of Indexes at Uber](https://www.uber.com/en-IN/blog/how-ledgerstore-supports-trillions-of-indexes/) · Uber · April 4, 2024; [Migrating a Trillion Entries of Uber’s Ledger Data from DynamoDB to LedgerStore](https://www.uber.com/us/en/blog/migrating-from-dynamodb-to-ledgerstore/) · Uber · April 11, 2024
> **Concept:** 05-databases-storage-and-caching
> **Related sources used:** [How Uber Migrated Financial Data from DynamoDB to Docstore](https://www.uber.com/us/en/blog/dynamodb-to-docstore-migration/) · Uber · November 10, 2021
> **Access notes:** All sources were accessible via `WebFetch`.
> **Reading time:** ~55 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

This note covers a 2-part Uber LedgerStore series:
- Part 1 explains **how Uber builds and operates multiple kinds of indexes** (strongly consistent, eventually consistent, and time-range) at **trillion-scale**, including the tradeoffs and the “gotchas” that show up at petabyte index footprints.
- Part 2 explains **how Uber migrated more than a trillion ledger entries** (and “a few petabytes of data”) from DynamoDB (and their blob store for cold data) into LedgerStore, with a focus on validation, backfill safety, and rollout risk.

### 📰 Part 1 (Apr 4, 2024) — How LedgerStore supports trillions of indexes

📄 From the source: Uber runs **billions of trips and deliveries** and **tens of billions of financial transactions every quarter**. Those money-movement events are stored in **LedgerStore**, an **immutable** (append-only) storage system with **verifiable completeness/correctness guarantees**.

📄 From the source: In ledger systems, the ledger is the **source of truth**, but the business needs many “views” of that data (by trip, by user, by authorization hold, by time window, by merchant, etc.). So Uber needs to support **many access patterns** via **indexes**, leading to the need for **trillions of indexes** to index **hundreds of billions of ledgers**, with a **petabyte-scale index storage footprint**.

📄 From the source: The blog splits ledger indexes into three types, each with different correctness/latency/operability requirements.

1) **Strongly consistent indexes** (read-your-writes for specific use cases)  
📄 From the source: Example: the credit-card authorization flow at trip start places a **hold** that must later be **charged or voided**. If reads don’t immediately see the hold index after writing it, systems can create **duplicate charges** while the original hold still exists.

📄 From the source: Uber implements these indexes with a **2-phase commit** pattern using **index intents**:
- **Write path**: write index intent first → write record → commit intent asynchronously (so it doesn’t add user-visible latency). If the intent write fails, the whole insert fails (otherwise you can’t guarantee consistency).
- **Read path**: if an index entry is still in intent state, read the record; if record exists, commit the intent; otherwise roll it back (done asynchronously, and only a small % end up as intents).

📄 From the source: This achieves strong consistency but costs:
- Higher write latency (serial intent + record write).
- Lower availability (any intent write failure forces the whole write to fail).

2) **Eventually consistent indexes** (background-built, accept small lag)  
📄 From the source: Example: a payment history page can tolerate a few seconds of lag.  
📄 From the source: Uber builds these in a separate process isolated from the online write path using **Materialized Views** from Uber’s **Docstore** database, so they avoid adding write latency or reducing availability of the LedgerStore online path.

3) **Time-range indexes** (deterministic batch reads over time windows)  
📄 From the source: Because ledgers are immutable, they grow forever, so Uber **offloads older ledgers** in deterministic event-time batches to cheaper cold storage (and also uses this for “sealing” data). Each ledger has a **business/event timestamp**, and time-range indexes support queries over a time window (e.g., “between T0 and T1”) with batch sizes **orders of magnitude larger** than typical OLTP queries.

📄 From the source: The blog contrasts building the time-range index atop **DynamoDB** versus atop **Docstore**.

- **DynamoDB design**  
📄 From the source: Writes cluster around “now”, so if you partition by time buckets you get **hot partitions** and **write throttling** (not acceptable on the online write path). The blog gives an example: assuming **1K peak Uber trips/s**, even a 1-second time bucket implies ~**1K WCU** to one partition, which is “the peak allowed QPS before throttling happens.”

📄 From the source: Uber used a **dual-table design**:
- A **write-optimized buffer index** table: hash-modulo into **M buckets** to spread writes uniformly.
- A **read-optimized permanent index** table: partition by timestamp aligned to **N-minute windows** (example: \(N=10\) minutes). Background batch jobs move data from buffer tables to permanent, then delete buffer tables. Reads scan permanent tables by N-minute windows (no scatter-gather), but the design needs **state management/coordination** to ensure reads go to the right table.

- **Docstore design**  
📄 From the source: The DynamoDB approach works but was operationally challenging: if buffer tables aren’t created in time, writes fail (availability incidents happened). Uber migrated index storage from DynamoDB to **Docstore** for cost efficiency and improved the time-range index design to eliminate the two-table complexity.

📄 From the source: Two Docstore properties are key:
1) Docstore is built on MySQL and has a **fixed number of shards** assigned across a variable number of physical partitions (shards can be re-assigned as partitions grow), which means there’s an upper bound on physical partitions.
2) Data is stored sorted by the **primary key** (partition + sort key).

📄 From the source: Uber uses **one table** partitioned on the full timestamp (very granular), avoiding hot partitions. Reads do a bounded **prefix scan** across each shard for each sub-window (e.g., 10-minute intervals), then do **scatter-gather + sort-merge** across shards to produce sorted time-range results. Because shard count is fixed, they can precisely bound the number of read requests (unlike DynamoDB where partitions keep increasing with table size).

📄 From the source: Finally, Part 1 describes **index lifecycle management** so Uber can add/modify indexes safely:
- A lifecycle **state machine** for creating index tables, backfilling, validating completeness, swapping old/new indexes for reads/writes, and decommissioning old indexes.
- A historical backfill component that pulls historical data from cold storage, with configurable batching and rate limiting, using a “batch processor plugin” approach.
- A validation job that computes **order-independent checksums** per time window and compares source-of-truth vs index table; any missing entry causes mismatch, catching bugs in backfill.

📄 From the source: Reported outcomes (“Highlights”):
- **Over 2 trillion unique indexes** built; **no data inconsistency detected** so far; architecture in prod for **over 6 months**.
- **No production incident** during backfill.
- Migration of indexes from **DynamoDB to Docstore** (dependency consolidation).
- Estimated yearly savings: **over $6M/year** (reduced DynamoDB spend).

📄 From the source: Part 1 ends by previewing Part 2, a **migration from DynamoDB to LedgerStore**.

### 📰 Part 2 (Apr 11, 2024) — Migrating a trillion ledger entries to LedgerStore

📄 From the source: The migration target is **LedgerStore (LSG)**, described as an append-only ledger-style database that is “verifiably immutable”, supports tiered storage, and has better lag for eventually consistent secondary indexes.

📄 From the source: Context (“History”):
- **Gulfstream** is Uber’s payment platform, launched in **2017** using **DynamoDB**.
- DynamoDB became expensive at Uber’s scale, so they kept only **12 weeks** of hot data in DynamoDB and used Uber’s blob store **TerraBlob** (similar to S3) for older cold data.
- By **2021**, they were using a combo: DynamoDB (12 weeks) + TerraBlob (cold) + LSG (writing, and wanted to migrate to it).

📄 From the source: “Why migrate?” reasons include:
- Cost savings (moving off DynamoDB).
- Simplifying services (going from three storages to one).
- Better indexing lag and better network latency because LSG runs on-prem in Uber’s data centers.

📄 From the source: Size and risk:
- Ledger corpus since 2017.
- **Immutable records: 1.2 PB compressed**.
- **Secondary indexes: 0.5 PB uncompressed**.
- Immutable records “can’t be changed” in practice once written, but indexes can be modified to correct problems.

📄 From the source: Migration “Checks” criteria:
- Completeness, correctness, load handling, P99 latency within bounds, and secondary index lag within acceptable limits.

📄 From the source: They used two complementary validation approaches:

1) **Shadow validation** (online, using production traffic)  
📄 From the source: Compare responses from the old source vs what would be returned using LSG as the data source, so you can detect traffic disruptions due to migration issues or code bugs.
📄 From the source: They wanted at least **99.99%** completeness/correctness as measured by shadow validation, and set an upper bound of **99.9999%** to avoid needing to chase every “potential” issue.
📄 From the source: Why an upper bound is needed:
- At large scale, some corruption is expected; the blog gives a worked intuition: if S3 has 11 nines durability, you can “expect 10 corruptions in 1 trillion records.”
- Eventually consistent indexes create false positives (missing now, appear seconds later).
- To have confidence at 6 nines, you need ~100M comparisons; at 1,000 comparisons/s, that’s a bit over a day; for 7 nines, ~12 days.
- Even “6 nines” might still mean ~1M corrupt records, but the business savings outweighed the risk.
📄 From the source: Shadow validation also exercises LSG under production load, giving confidence in latency/lag and data for hot paths; they built a generic validator reused across migration parts. It found latency/lag bugs they fixed (examples: partition key optimization for better distribution of index data, and index issues that caused scans instead of point lookups).

2) **Offline validation + incremental backfill** (batch, full corpus)  
📄 From the source: Needed because production traffic mostly hits recent data; cold, rarely accessed data might hide issues that shadow validation won’t catch.
📄 From the source: Scale details:
- Largest offline compare: **70 TB compressed** (~**300 TB uncompressed**).
- Compared **760 billion records** in a single job.
- Used Apache Spark; the blog cites “Distributed Shuffle as a Service for Spark” plus Dynamic Resource Allocation and Speculative Execution to handle shuffle-heavy workloads under constraints.
📄 From the source: Offline validation found missing records; they iterated between “validate → incremental backfill” until complete.

📄 From the source: Backfill issues and operational safety practices:
- **Scalability**: scale up gradually to find bottlenecks; don’t DDoS yourself.
- **Incremental backfills**: backfilling years of data quickly can generate **10x normal traffic load**; example math: 100B records at 10K/s takes **120 days** when production is 1K/s; jobs must be idempotent and track batch stats.
- **Rate control**: use a rate limiter (e.g., Guava RateLimiter).
- **Dynamic rate control**: adjust RPS using additive increase/multiplicative decrease, with an upper bound for safety.
- **Emergency stop**: be able to stop quickly during outages or suspected overload.
- **Data file sizing**: keep dumps ~**1GB** (with ~10x flexibility) to avoid multipart/tooling limits or too-many-files overhead.
- **Fault tolerance**: skip over bad/corrupt records but separately log/measure; handle RPC timeouts with bounded retries; don’t let occasional failures halt progress.
- **Logging**: avoid overwhelming logging infra; rate limit logs, especially high-volume paths.

📄 From the source: Risk mitigation during rollout:
- Conservative rollout over **weeks**, with go-aheads from on-calls of major callers.
- Temporary fallback: if not found in LSG, fetch from DynamoDB; inspect fallback logs and verify “missing” records aren’t truly missing.
- Keep DynamoDB data for **a month** after removing fallback, then stop writes, take final backup, and drop the table.

📄 From the source: Part 2 concludes the migration ran over **two years** with **no downtime or outages during or after** the migration.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| LedgerStore (LSG) | Uber’s immutable, ledger-style storage system for money-movement events, designed for auditability and correctness guarantees. |
| Ledger | An append-only record of a financial event or data movement that becomes the “source of truth” for downstream systems. |
| Index | Data structure that maps a query key (e.g., `hold_id`, time window) to records, so reads don’t require scanning the full ledger table. |
| Secondary index | Any index beyond the primary key of the record store, used for alternative access patterns. |
| Strongly consistent index | Index that provides read-your-writes: once a write succeeds, later reads must see the index entry immediately. |
| Eventually consistent index | Index built asynchronously; reads may lag behind writes by seconds, but the system favors latency/availability. |
| Read-your-writes | Consistency guarantee where a client that writes data will immediately see it on subsequent reads. |
| Two-phase commit (2PC) | Protocol that coordinates multiple writes so they appear atomic, typically via a “prepare/intent” then “commit” step. |
| Index intent | A “prepared but not committed” index entry used to keep record and index in sync during 2PC. |
| Commit / rollback | Finalizing an intent (commit) or deleting it (rollback) depending on whether the record exists. |
| Online write path | The code path that serves user-facing write requests, where added latency/availability risks are costly. |
| Asynchronous commit | Doing some work (like committing intents) in background so it doesn’t add user-visible latency. |
| Materialized view | A maintained, query-ready projection of base data, used here to build indexes in the background. |
| Docstore | Uber’s distributed database (built on MySQL per the source) that supports features like materialized views and sorted primary keys. |
| DynamoDB | AWS key-value / document database with partitioning, capacity units, and throttling when partitions get hot. |
| Partition key | Key component used to distribute data across partitions/shards; bad choices cause hotspots. |
| Sort key | Key component used to order data within a partition/shard; enables range queries and scans. |
| Hot partition | A partition receiving disproportionate traffic, causing throttling or latency spikes. |
| Throttling | Rate limiting by the database when a partition/throughput limit is exceeded (e.g., writes rejected or delayed). |
| WCU (Write Capacity Unit) | DynamoDB capacity unit used for provisioned throughput; the source uses it to reason about throttling limits. |
| Scatter-gather read | Query strategy that fans out requests to many partitions/shards and then merges results. |
| Sort-merge | Merging multiple sorted lists (from shards) into one sorted output; common after scatter-gather. |
| Prefix scan | Scan bounded by key prefix/range boundaries, so you only read keys in a time-window rather than the whole table. |
| Shard | A fixed logical partition (per the source) in Docstore that maps onto physical partitions over time. |
| Physical partition | A physical storage partition that can host one or more shards; count can grow as data grows. |
| Buffer index table | In the DynamoDB design, a temporary, write-optimized table that spreads writes across buckets. |
| Permanent index table | In the DynamoDB design, a read-optimized table organized by larger time windows for efficient reads. |
| Hash modulo bucketing | Technique: choose bucket = hash(record) mod M, to spread load across M partitions. |
| Time-range index | Index optimized for reading immutable data in deterministic time windows (e.g., 10-minute batches) for sealing/tiering. |
| Cold storage | Cheaper storage tier used for older immutable data; accessed for backfills and long-tail queries. |
| Sealing window | A fixed event-time range that is “closed” so it becomes immutable and verifiable; used for auditability. |
| Order-independent checksum | A checksum that doesn’t depend on record ordering, used to verify completeness of a set within a time window. |
| Index lifecycle | Operational process for creating, backfilling, validating, swapping, and decommissioning index definitions safely. |
| Backfill | Populating a new store/index with historical data, often via batch jobs. |
| Validation | Checking completeness/correctness of migrated/backfilled data against a source of truth. |
| Shadow validation | Compare live responses from old vs new system under production traffic to catch bugs and assess SLOs. |
| Offline validation | Full-data comparison (typically batch/Spark) that can cover cold/rarely accessed data beyond live traffic. |
| Apache Spark | Distributed compute framework used by Uber for offline validation and backfills at massive scale. |
| Shuffle | Spark phase that re-partitions data across the cluster; required for large joins/comparisons and can be the bottleneck. |
| Speculative execution | Spark feature to re-run slow tasks to reduce tail latency in batch jobs. |
| Dynamic resource allocation | Spark feature to adjust resources during runtime based on job phase and demand. |
| Rate limiter | Mechanism to cap request rate during backfill to avoid overloading services. |
| AIMD | Additive-increase/multiplicative-decrease control loop, used here to adjust backfill rate safely. |
| Emergency stop | Ability to shut down migration/backfill quickly during outages or overload suspicion. |
| Fallback reads | During rollout, if new store misses a record, fetch from old store to avoid correctness/availability regressions. |
| P99 latency | 99th percentile latency, used as an acceptance criterion for the migrated system. |
| Index lag | Delay between writing a record and the background creation of its eventually consistent indexes. |
| Gulfstream | Uber’s payment platform (per Part 2), the primary workload migrating to LedgerStore. |
| TerraBlob | Uber’s internal blob store, used for cold data; compared to S3 in the source. |

## TL;DR (5 bullets max)

- **LedgerStore needs trillions of index entries** because it stores hundreds of billions of immutable ledgers and must support many access patterns, at a petabyte index footprint.
- **Strongly consistent indexes** are built via **index intents + 2PC**, plus read-time repair for stuck intents, but this costs latency and availability.
- **Eventually consistent indexes** are built out-of-band (materialized views) to keep the online write path fast and available.
- **Time-range indexes** are a data-tiering/sealing primitive; Uber moved from an operationally complex DynamoDB dual-table design to a simpler Docstore single-table + bounded scatter-gather model.
- Uber migrated **>1T ledger entries** (PB-scale) to LedgerStore with **shadow + offline validation**, incremental idempotent backfills, strict rate control, and conservative rollout with fallback.

## 1. Prerequisites — concepts you need first

### 1.1 Secondary indexes and access patterns

**What it is**: A secondary index is a mapping from a query key to record IDs (or records) so you can do fast lookups without scanning the whole dataset.  
**Why it matters here**: LedgerStore is a source of truth, but many teams need to find the “same” ledger by different keys (hold ID, user ID, time window), so indexes become the product.  
**How it works (tiny example)**:

```text
Record (ledger):
  ledger_id = L-9001
  user_id   = U-7
  hold_id   = H-123
  event_ts  = 2024-04-04T10:01:00Z

Secondary index "by_hold_id":
  key H-123 -> [L-9001]

Secondary index "by_user_id":
  key U-7   -> [L-9001]
```

🧠 Engineering knowledge: In distributed databases, the “hard part” isn’t the mapping itself; it’s keeping the mapping correct under failures, concurrency, and scale.

### 1.2 Consistency levels: strong vs eventual (and what “read-your-writes” buys you)

**What it is**: Strong consistency means reads reflect completed writes immediately; eventual consistency allows reads to lag, converging later. Read-your-writes is a strong consistency property from the client’s perspective.  
**Why it matters here**: Uber uses strong consistency when the business outcome is dangerous if you miss a write (e.g., duplicate charges), and uses eventual consistency where a few seconds of lag is acceptable (e.g., history page).  
**How it works (tiny example)**:

```text
Step 1: write hold(H-123) succeeds
Step 2: read by_hold_id(H-123)

Strong index: must return L-9001 at Step 2.
Eventual index: might return empty at Step 2, then return L-9001 later.
```

📄 From the source: Part 1 explicitly calls out this tradeoff: strong indexes increase write latency and reduce availability because failures must fail the whole write.

### 1.3 Two-phase commit and “intent” records

**What it is**: 2PC coordinates multiple updates by first writing a “prepared” state (intent), then committing it once the rest succeeds.  
**Why it matters here**: LedgerStore uses index intents so the index can’t get permanently ahead of the record (or vice versa) for strongly consistent indexes.  
**How it works (tiny example)**:

```text
Goal: insert record L-9001 and index by_hold_id(H-123 -> L-9001)

Phase 1 (prepare): write index-intent(H-123 -> L-9001, state=INTENT)
Phase 2 (commit):  write record(L-9001)
Then:              flip index-intent state -> COMMITTED (async)
```

🧠 Engineering knowledge: Many systems do the inverse order (record then index), but the key is you must detect and repair partial failures either way.

### 1.4 Hot partitions: why time-based keys can melt a distributed store

**What it is**: If many writes share the same partition key (e.g., “current minute”), they land on one physical partition, saturating throughput and triggering throttling.  
**Why it matters here**: Part 1’s time-range indexes need to ingest events clustered around now, so naive “bucket-by-time” partitioning creates hotspots in DynamoDB.  
**How it works (tiny example)**:

```text
Naive partition key: floor(event_ts / 1s)
At 1K events/s, all 1K writes share the same partition key for that second.
Result: one partition gets hammered -> throttling -> online write failures.
```

📄 From the source: The blog explicitly uses the “1K peak trips/s” + “G=1 second” example to show why it’s not acceptable.

### 1.5 Scatter-gather and sort-merge across shards

**What it is**: To answer a query, you fan out reads to multiple shards, then merge results (often by sorting) into a single response.  
**Why it matters here**: Docstore time-range reads do prefix scans across a fixed set of shards and then sort-merge results to return a globally sorted time window.  
**How it works (tiny example)**:

```text
Query: [10:00, 10:10]
Shard A returns: [10:01, 10:07]
Shard B returns: [10:02, 10:09]

Sort-merge => [10:01, 10:02, 10:07, 10:09]
```

🧠 Engineering knowledge: Bounding shard count matters because scatter-gather cost is roughly proportional to “number of shards * sub-windows”.

### 1.6 Backfills at scale: idempotency and rate control

**What it is**: A backfill replays historical data into a new system. At huge scale, it must be restartable (idempotent) and throttled to avoid overloading production.  
**Why it matters here**: Part 2 describes multi-petabyte backfills that can generate 10x production traffic, so the migration requires batch checkpoints, dynamic rate control, and emergency stops.  
**How it works (tiny example)**:

```text
Batch = 1 minute of data, keyed by (start_ts, end_ts)
Store stats: records_read, records_written, failures

If job crashes mid-batch:
  rerun the same batch safely (idempotent writes)
  continue from the next checkpoint
```

📄 From the source: The blog explicitly recommends batches that finish in minutes, plus additive-increase/multiplicative-decrease tuning and an emergency stop.

## 2. The problem

- **Functional requirements**
  - Serve many ledger lookups by different keys (holds, users, time ranges, etc.).
  - Support correctness-sensitive flows (no duplicate charges, reproducible audit queries).
  - Support time-batch queries for sealing and data tiering.
  - Allow teams to add/modify indexes safely without regressions.

- **Non-functional requirements**
  - **Correctness**: for some flows, indexes must be strongly consistent with records.
  - **Low latency + high availability**: online writes must not throttle or fail due to indexing mechanisms.
  - **Operational safety**: index definitions evolve; migrations/backfills must not cause incidents.
  - **Scale**: trillions of index entries, hundreds of billions of ledgers, and petabyte storage footprints.
  - **Cost**: DynamoDB cost at Uber scale is material; consolidation into in-house systems matters.

- **What broke / what was hard**
  - Time-based partition keys create hot partitions (especially on DynamoDB), causing throttling.
  - Strong consistency is expensive: if you strictly couple index updates to writes, you pay latency/availability costs.
  - Backfills/migrations at trillion-scale amplify load and expose bugs in indexing and partitioning.

## 3. The solution at a glance

📄 From the source: Uber builds a unified indexing platform for LedgerStore with multiple index types plus lifecycle orchestration, and migrates storage/massive historical data with layered validation and conservative rollout.

```mermaid
flowchart TD
  C["Caller (Gulfstream, etc.)"] -->|"write ledger"| LS["LedgerStore API"]

  subgraph OnlinePath["Online write path"]
    LS -->|"1, index intent (strong indexes)"| SI["Strong index table(s)"]
    LS -->|"2, write record"| REC["Record store (ledger table)"]
    LS -->|"3, async commit/rollback"| SI
  end

  subgraph AsyncIndexing["Async / background indexing"]
    REC -->|"CDC / MV input"| MV["Materialized View builder (Docstore)"]
    MV --> EC["Eventually consistent index table(s)"]
  end

  subgraph TimeRange["Time-range indexing (sealing, tiering)"]
    REC -->|"event_ts"| TR["Time-range index table"]
    TR -->|"prefix scan per shard + merge"| Q["time-window query results"]
  end

  subgraph Lifecycle["Index lifecycle management"]
    IM["Index lifecycle state machine"] -->|"create/backfill/swap"| SI
    IM --> EC
    IM --> TR
    BF["Historical backfill (cold storage)"] --> SI
    BF --> EC
    BF --> TR
    VAL["Completeness validation (order-independent checksums)"] --> IM
  end
```

One-paragraph explanation: LedgerStore stores immutable ledgers, then builds multiple index families depending on correctness and performance needs. Strong indexes use a 2PC intent scheme plus read-time repair. Eventual indexes are produced in the background via Docstore materialized views so the online path stays fast and available. Time-range indexes are modeled specifically to avoid hot partitions and to support deterministic window reads for sealing/tiering. Over all of this, an index lifecycle system creates and backfills new indexes, validates them, then swaps them into production safely.

## 4. How it works — step by step

We’ll use one running example ledger record throughout:

```json
{
  "ledger_id": "L-9001",
  "user_id": "U-7",
  "trip_id": "T-42",
  "hold_id": "H-123",
  "event_ts_ms": 1712224860000,
  "type": "trip_authorization_hold",
  "amount_cents": 2599
}
```

### 4.1 Strongly consistent index: charge/void flow (Part 1)

📄 From the source: this is the “credit card hold → charge/void” flow where missing a hold read can cause duplicate charges.

Numbered flow:
1. Client writes ledger record `L-9001`.
2. LedgerStore writes an **index intent** into `by_hold_id(H-123)` (prepare step).
3. LedgerStore writes the **record** into the ledger table.
4. LedgerStore asynchronously commits the intent to make the index entry visible as committed.
5. A later read by hold ID must observe the index entry (or repair it if still in intent state).

```mermaid
sequenceDiagram
  participant App as App
  participant LS as LedgerStore
  participant IDX as StrongIndex
  participant REC as RecordStore

  App->>LS: Insert ledger L-9001
  LS->>IDX: Put intent (H-123 -> L-9001, INTENT)
  LS->>REC: Put record (L-9001)
  LS-->>IDX: Async commit intent (H-123 -> COMMITTED)
  App->>LS: Read by_hold_id(H-123)
  LS->>IDX: Get index entry
  alt Entry is COMMITTED
    LS-->>App: Return L-9001
  else Entry is INTENT
    LS->>REC: Get record L-9001
    alt Record exists
      LS-->>IDX: Async commit intent
      LS-->>App: Return L-9001
    else Record missing
      LS-->>IDX: Async rollback intent
      LS-->>App: Return not found
    end
  end
```

### 4.2 Eventually consistent index: payment history (Part 1)

📄 From the source: some UX pages tolerate “a few seconds” of lag, so LedgerStore keeps the online write path clean.

Numbered flow:
1. Online path writes the record.
2. A background indexer (materialized views in Docstore) observes changes and updates the index.
3. Reads consult the index, possibly missing very recent writes.

### 4.3 Time-range index: sealing/tiering windows (Part 1)

📄 From the source: time-range queries read deterministic windows (e.g., 10-minute chunks) at much higher volume than typical point lookups.

Numbered flow (Docstore-style):
1. Partition time-range index entries by full `event_ts`.
2. Query a 30-minute window as three 10-minute sub-windows.
3. For each sub-window, prefix scan each shard for `[start, end)`.
4. Merge sorted results across shards.

### 4.4 Migration safety loop (Part 2)

📄 From the source: the migration used online shadow validation + offline validation, and a cautious rollout with fallback.

Numbered flow:
1. Backfill historical records into LSG (batch, idempotent).
2. Run offline validation to find holes, then incremental backfill just the missing pieces.
3. Turn on shadow validation on live traffic and track correctness + SLOs.
4. Roll out traffic gradually, initially with fallback reads to DynamoDB.
5. Once confidence is high, remove fallback, keep old data around for a month, then stop writes, final backup, and drop old table.

## 5. Deep dive — internals

### 5.1 Strongly consistent index intent protocol

In simple terms: LedgerStore treats the index update like a tiny transaction with a “pending” state, so crashes don’t permanently desync index and record.

📄 From the source: The protocol is “index intent first, then record; commit intent asynchronously; handle leftovers at read time.”

Worked example (failure matrix):

| Step | Intent write | Record write | Outcome | Read-time behavior |
|---|---:|---:|---|---|
| A | ✅ | ✅ | Correct entry exists (maybe as intent briefly) | Commit async; reads succeed |
| B | ✅ | ❌ | Intent without record | On read, see intent → record missing → rollback intent async |
| C | ❌ | (not attempted) | Write fails | Client gets failure (strong guarantee requires this) |
| D | ✅ | ✅ but commit fails | Intent persists | On read, see intent → record exists → commit intent async |

🧠 Engineering knowledge: This is effectively “read repair” applied to index intents. The source emphasizes these repairs are asynchronous to avoid user-visible latency.

### 5.2 Eventually consistent indexing via materialized views

In simple terms: Instead of doing index maintenance inside user-facing writes, Uber builds some indexes from a change stream in the background.

📄 From the source: Uber leverages Docstore “Materialized Views” for generating eventually consistent indexes, isolated from the online write path.

ASCII sketch:

```text
Record writes  --->  (change log / MV input)  --->  MV builder  --->  Index table
  fast & safe             async ingestion           background         eventual
```

🧠 Engineering knowledge: The key property is decoupling. When the indexer is behind, the record store remains available; the “cost” is staleness on reads.

### 5.3 Time-range indexes on DynamoDB: buffer + permanent tables

In simple terms: DynamoDB throttles hot partitions, so Uber first spreads writes with hashing (buffer), then periodically compacts into time-window partitions optimized for reads.

📄 From the source: The dual-table pattern exists to avoid hot partitions on the online path while keeping reads efficient later.

```mermaid
flowchart LR
  W["Online writes (event_ts ~ now)"] --> B["Buffer index table (M hash buckets)"]
  B -->|"batch offload"| P["Permanent index table (N-minute windows)"]
  P --> R["Reads by time window (no scatter-gather)"]
  B -->|"scatter-gather"| R2["Reads need fanout across M buckets"]
```

📄 From the source: The tradeoff is operational: you must create buffer tables on time and coordinate which table to read, and missing buffer creation caused availability issues.

### 5.4 Time-range indexes on Docstore: single table + bounded scatter-gather

In simple terms: Docstore’s fixed shard count and sorted primary key let Uber keep one table and do controlled scans per shard for each time window.

📄 From the source: Design details:
- Partition on full timestamp (very granular) to avoid hot partitions.
- For each shard, prefix-scan the key range that corresponds to the window boundary.
- Scatter-gather + sort-merge across shards.

Worked example (bounded request count):

| Variable | Meaning | Example |
|---|---|---|
| S | number of shards (fixed) | 💭 256 |
| W | number of sub-windows | 3 (30 min as 3 × 10 min) |
| Requests | prefix scans | \(S \times W\) scans |

🧠 Engineering knowledge: This turns “time-range reads” into a predictable fanout, which matters for capacity planning and tail latency.

### 5.5 Index lifecycle state machine (create → backfill → validate → swap)

In simple terms: Uber treats “adding an index” like a controlled deployment, with explicit states and safety checks.

📄 From the source: The lifecycle orchestrates:
- Create the index table.
- Backfill historical entries.
- Validate completeness.
- Swap old vs new index for reads/writes.
- Decommission old index.

Minimal state machine sketch:

```mermaid
flowchart TD
  A["Create index table"] --> B["Backfill historical data"]
  B --> C["Validate completeness"]
  C -->|pass| D["Swap reads/writes to new index"]
  C -->|fail| B
  D --> E["Decommission old index"]
```

### 5.6 Historical index backfill from cold storage

In simple terms: Uber replays older sealed data from cheaper storage and regenerates indexes in batches, with shared plumbing for rate limiting and batching.

📄 From the source: The backfill component is reusable and pluggable: the framework handles rate limiting/batching, while business logic is a batch-processor plugin.

Example “batch processor” contract (pseudocode):

```text
for each time_window in cold_storage:
  rows = read(window)
  index_entries = build(rows)
  write_batch(index_entries, rate_limited=True)
```

### 5.7 Index completeness validation via order-independent checksums

In simple terms: Uber fingerprints each time window of data in a way that doesn’t depend on row order, then compares fingerprints between source-of-truth and index to catch missing entries.

📄 From the source: If even one entry is missed, the window’s aggregate checksum mismatches.

Tiny worked example:

```text
Window W has ledger_ids: [L-1, L-2, L-3]
Define per-ledger hash h(L-i)
Order-independent checksum = XOR(h(L-1), h(L-2), h(L-3))

If index misses L-2 => checksum differs => window flagged
```

🧠 Engineering knowledge: XOR is a common toy example; production systems often use stronger commutative aggregates to reduce collision risk, but the principle is the same.

### 5.8 Migration checks: shadow vs offline validation (Part 2)

In simple terms: Shadow validation tells you “will live traffic break?”, while offline validation tells you “is the whole corpus correct?”.

📄 From the source: Shadow validation:
- Compares old vs new responses on production traffic.
- Acceptance target: ≥ 99.99% correctness/completeness; upper bound 99.9999%.
- Also validates latency/lag under real load; found and fixed real bugs.

📄 From the source: Offline validation:
- Compared up to 760B records.
- Largest run: 70TB compressed (~300TB uncompressed).
- Iterated “validate → fill holes” until complete.

Comparison table:

| Method | Covers | Strength | Weakness |
|---|---|---|---|
| Shadow validation | Hot paths / recent data | Catches code bugs + SLO regressions early | Misses cold/rarely accessed data |
| Offline validation | Entire corpus | Strong completeness/correctness coverage | Expensive shuffle-heavy jobs; needs careful ops |

### 5.9 Backfill safety patterns (Part 2)

In simple terms: Treat backfill like a controlled load test that can be paused, tuned, and rolled back.

📄 From the source: Key patterns include:
- Start small, scale carefully to find bottlenecks.
- Use short idempotent batches (finish in minutes).
- Rate limit and dynamically tune using AIMD.
- Keep an emergency stop.
- Keep dump files ~1GB to balance tooling constraints.
- Handle corruption/timeouts without halting overall progress.
- Rate limit logs to protect the logging pipeline.

Worked example (AIMD control loop sketch):

```text
if errors_low and latency_ok:
  rps = rps + delta
else:
  rps = rps * 0.5
cap rps at safe_max
```

### 5.10 Rollout with fallback reads (Part 2)

In simple terms: During rollout, correctness beats purity. If the new store misses, fall back to the old store while you investigate.

📄 From the source: Uber rolled out over weeks, used fallback reads to DynamoDB, inspected fallback logs, verified “missing” records weren’t truly missing, kept DynamoDB data around for a month, then stopped writes, backed up, and dropped the table.

ASCII sketch:

```text
read(key):
  v = LSG.get(key)
  if v found: return v
  else: return DynamoDB.get(key)   // temporary safety net
```

## 6. Scaling & performance math

### 6.1 Index count explosion

📄 From the source: “hundreds of billions of ledgers” and “trillions of indexes”.  
💭 Assumption / hypothetical: suppose 200B ledgers and 2T index entries. Then the average indexes-per-ledger is:

\[
\text{indexes per ledger} = \frac{2\times 10^{12}}{2\times 10^{11}} = 10
\]

🧠 Engineering knowledge: That “10” is plausible when you count multiple query patterns (by hold, by user, by trip, by merchant, by event-time buckets, plus internal indexes for lifecycle/validation).

### 6.2 Hot partition math on time keys (DynamoDB)

📄 From the source: with 1K peak trips/s, a 1-second granularity time-bucket partition key can concentrate ~1K writes into one partition and hit throttling.  
🧠 Engineering knowledge: The core is correlation: “time” is not a good partition key for ingestion workloads without an additional salting dimension (like hash bucketing).

### 6.3 Offline validation shuffle math intuition (Part 2)

📄 From the source: they compared 760B records; the biggest dataset was 70TB compressed (~300TB uncompressed).  
🧠 Engineering knowledge: Large comparisons usually mean joins or grouped comparisons, which means shuffle. Shuffle volume can approach “input size × replication/overhead”, so you need:
- enough network bandwidth,
- spill-to-disk handling,
- and tail mitigation (speculative execution) for stragglers.

### 6.4 Backfill throughput vs production load (Part 2)

📄 From the source: the blog’s example: to backfill 100B records at 10K/s takes 120 days when production is 1K/s, implying a backfill load ~10× production.  
🧠 Engineering knowledge: This is why “incremental batches that finish in minutes” plus emergency stop is non-negotiable: you’re running an extended, carefully controlled stress test.

## 7. Design decisions & alternatives

### 7.1 Strongly consistent vs eventually consistent indexes

📄 From the source: Strong indexes trade higher write latency and lower availability to guarantee read-your-writes; eventual indexes isolate indexing from the online path.

| Choice | When it fits | Pros | Cons |
|---|---|---|---|
| Strong (2PC intents) | Payment holds, correctness-sensitive flows | Prevents duplicate/unsafe outcomes | More latency; lower availability; more complex |
| Eventual (background MV) | History pages, analytics-like reads | Keeps online path fast and resilient | Staleness; needs lag monitoring |

### 7.2 Time-range index design: DynamoDB dual table vs Docstore single table

📄 From the source: DynamoDB required buffer+permanent to avoid throttling; Docstore enabled one-table design with bounded scatter-gather.

| Dimension | DynamoDB dual-table | Docstore single-table |
|---|---|---|
| Online writes | Buffered + hash-bucketed to avoid hotspots | Partition by full timestamp (very granular) |
| Reads | Permanent table reads efficient; buffer reads scatter-gather | Scatter-gather across fixed shards + sort-merge |
| Ops complexity | Needs table creation + coordination; past incidents | Simpler (one table), lower maintenance |
| Fanout bound | Partitions can grow over time | Shard count fixed, fanout more predictable |

### 7.3 Migration validation: shadow vs offline vs “trust and hope”

📄 From the source: Uber combined methods rather than relying on one.  
🧠 Engineering knowledge: A common failure mode is to do only shadow validation (miss cold data issues) or only offline validation (miss live-SLO regressions).

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Index intent commit fails | Higher % of intent-state entries; read-time repairs rising | Slight extra load; potential read repair churn | Read-time async commit/rollback (per source) | Make commit retriable; monitor intent backlog |
| Record write fails after intent | Intents with missing records observed on reads | Index “ghosts” if not repaired | Read-time rollback intent | Ensure repair always runs; periodic sweeps |
| Hot partition throttling (time keys) | DynamoDB throttling metrics; elevated write errors | Online write failures | Buffer table + hashing; or redesign | Salt partition keys; capacity planning |
| Buffer tables not created (DynamoDB design) | Missing table alarms; write failures | Availability incidents | Emergency creation; failover | Automate lifecycle; eliminate dual-table (Docstore redesign) |
| Scatter-gather overload (Docstore reads) | Increased fanout latency; shard saturation | Slow time-range queries | Reduce window size; throttle queries | Bound shard fanout; pre-aggregate if needed |
| Backfill overloads prod systems | Latency spikes; error rates; on-call alerts | Partial outage risk | Emergency stop; reduce rate | Rate control + AIMD; canary scale-up |
| Data corruption in source dump | Offline validation mismatch; error counters | Missing/incorrect records | Skip bad records; incremental repair | Separate bad-record pipeline; checksum validation |
| RPC timeouts during migration | Timeout metrics; retry counters | Slow/partial backfill | Retry with bounds; continue | Tune timeouts; capacity; batch sizing |
| Logging overload during backfill | Logging infra alerts; dropped logs | Reduced observability, infra strain | Rate limit logs | Design minimal metrics-first logging |
| Fallback reads spike during rollout | Fallback logs increase | Hidden correctness/perf issues | Investigate missing cases; rollback | Gate rollout; validate missing vs lag |

## 9. Critical evaluation

- **Strengths**
  - 📄 From the source: Clear separation of index types by business need avoids “one-size-fits-all” consistency.
  - 📄 From the source: Validation strategy recognizes that online traffic does not cover cold data.
  - 🧠 Engineering knowledge: Using “intent + read repair” is a pragmatic way to get strong semantics without synchronous commits in the critical path.

- **Weaknesses / hidden assumptions**
  - 💭 Assumption / hypothetical: Read-time repair assumes reads are frequent enough to clean intents promptly; if an index is rarely read, intents could linger without a periodic sweeper.
  - 🧠 Engineering knowledge: Scatter-gather designs can struggle with tail latency if even one shard is slow; bounding shard count helps, but you still need good p99/p999 engineering.
  - 📄 From the source: Eventual indexes introduce false positives in shadow validation; systems must be careful not to treat “missing now” as “missing forever.”

- **Potential improvements (general)**
  - 🧠 Engineering knowledge: For time-range queries, consider additional pre-aggregation or hierarchical indexes for very large windows.
  - 🧠 Engineering knowledge: For strong indexes, measure intent rates and consider background “intent vacuuming” for low-read workloads.

## 10. Interview angle (Staff / Principal)

How to present this design in an interview:
- Start with the business: money movement needs auditability + correctness.
- Explain why “indexes are the product”: many access patterns, trillion-scale.
- Split the system by consistency needs: strong vs eventual vs time-range.
- Highlight operational safety: lifecycle state machine, validation, rollout with fallback.
- Do the math: show hot partition reasoning and backfill load amplification.

Follow-up questions (with model answers):

1) **Why not make all indexes strongly consistent?**  
<details><summary>Answer</summary>
📄 From the source: Strong consistency raises write latency and reduces availability because any intent write failure must fail the whole write. Many use cases tolerate lag, so eventual indexes are better engineering economics.
</details>

2) **Why does time-based partitioning create hot partitions?**  
<details><summary>Answer</summary>
📄 From the source: Writes cluster around current time, so partitioning on time buckets sends most writes to one partition. The blog’s 1K trips/s example shows even 1-second buckets can hit throttling. Add a salting dimension (hash buckets) or use a store/model that avoids dynamic partition hotspots.
</details>

3) **What’s the point of “index intents” if commits are async?**  
<details><summary>Answer</summary>
📄 From the source: Intents prevent exposing an index entry as committed until the record exists. If commits fail or record writes fail, read-time logic can commit or roll back safely, preserving correctness without adding synchronous latency.
</details>

4) **Why do both shadow and offline validation?**  
<details><summary>Answer</summary>
📄 From the source: Shadow validation exercises live traffic and SLOs but misses cold data. Offline validation covers the full corpus (760B records compared) and drives incremental repairs.
</details>

5) **How do you keep a backfill from taking production down?**  
<details><summary>Answer</summary>
📄 From the source: Use rate control (and AIMD), incremental idempotent batches that finish in minutes, monitor after each scale-up, and keep an emergency stop. Also limit logging volume.
</details>

6) **What’s the biggest operational risk in these designs?**  
<details><summary>Answer</summary>
Hybrid answer: 📄 From the source, dual-table DynamoDB time-range indexes caused incidents when buffer tables weren’t created. 🧠 Engineering knowledge: scatter-gather tails and uncontrolled backfill load are the other big risks; both require bounding and strong ops controls.
</details>

Common mistakes:
- Treating “eventual index missing” as data loss instead of lag.
- Ignoring hot partition risks when choosing time-based partition keys.
- Running one giant backfill job without idempotency, checkpoints, or emergency stop.
- Using only one validation method and over-trusting it.

## 11. Key insights & reusable patterns

- **Intent + read-repair** is a practical pattern for strong semantics without heavy synchronous transactions.
- **Isolate background work** (eventual indexes) from the online path to protect availability.
- **Time is not a partition key** unless you salt it; ingestion workloads are time-correlated.
- **Bound your fanout** (fixed shard count) to make scatter-gather predictable.
- **Backfill = controlled load test**: rate limit, checkpoint, and be ready to stop instantly.
- **Two validation lenses**: live traffic for SLOs, offline batch for full correctness.

## 12. Common misconceptions

- “Eventual consistency means incorrect.”  
  It means correct *eventually*, but reads can be stale. Use it when staleness is acceptable.

- “If shadow validation is 99.99%, the migration is done.”  
  📄 From the source: shadow validation doesn’t cover cold/rarely accessed data; offline validation is needed.

- “Scatter-gather is always bad.”  
  It can be fine when the fanout is bounded and you can capacity plan precisely (as Docstore’s fixed shard count enables per the source).

## 13. Revision cheat sheet

- **Index types**
  - Strong: 2PC + intent + read-time repair.
  - Eventual: background materialized views.
  - Time-range: window queries for sealing/tiering, design must avoid hot partitions.

- **DynamoDB time-range approach**: buffer (hash buckets) → batch offload → permanent (N-minute windows).
- **Docstore time-range approach**: one table keyed by granular timestamps + prefix scan per shard + sort-merge.
- **Migration playbook**: shadow validation + offline validation + incremental idempotent backfill + rate control + fallback rollout.

## 14. Self-test questions

1) Why does LedgerStore need multiple index types instead of one universal index mechanism?  
<details><summary>Answer</summary>
Because different use cases need different tradeoffs: strong read-your-writes for money-critical flows, eventual consistency for tolerant UI pages, and time-range batch reads for sealing/tiering. The source explicitly calls out latency/availability costs of strong consistency.
</details>

2) In the strong-index write path, why does an index intent failure abort the whole write?  
<details><summary>Answer</summary>
📄 From the source: If the intent write fails, LedgerStore cannot guarantee index-record consistency, so it fails the insert to preserve strong semantics.
</details>

3) What are the two “intent left behind” cases and how are they repaired?  
<details><summary>Answer</summary>
📄 From the source: (1) commit failed after record write, (2) record write failed after intent. On read, LedgerStore reads the record: if present, commit; if missing, roll back; both async.
</details>

4) Why does the DynamoDB design need two tables for time-range indexes?  
<details><summary>Answer</summary>
📄 From the source: To avoid hot partitions on writes (buffer hash buckets), while enabling efficient time-window reads later (permanent N-minute partitions without scatter-gather).
</details>

5) What makes the Docstore single-table design operationally simpler?  
<details><summary>Answer</summary>
📄 From the source: It eliminates the buffer table lifecycle/coordination and relies on fixed shard count + sorted primary key to bound reads.
</details>

6) Why is offline validation required even after shadow validation looks good?  
<details><summary>Answer</summary>
📄 From the source: Live traffic focuses on recent/hot data; cold data might never be exercised. Offline validation compares the full corpus (760B records in a job).
</details>

7) Name three safety mechanisms for backfills at 10× production load.  
<details><summary>Answer</summary>
📄 From the source: incremental idempotent batches with checkpoints, rate control (and AIMD), and an emergency stop (plus conservative scale-up and limited logging).
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| **Part 1: Introduction** | LedgerStore is immutable, verifiable; needs trillions of indexes for hundreds of billions of ledgers; petabyte index footprint | 📰 Part 1 intro; §2; §6.1 |
| **Part 1: Strongly consistent indexes** | Credit card hold must be visible immediately to avoid duplicate charges | 📰 Part 1; §4.1 |
| **Part 1: Figure 1** | Trip hold → charge/void flow | §4.1 narrative (hold example) |
| **Part 1: Write Path** | 2PC with index intent first; commit async; intent failure aborts write | 📰 Part 1; §4.1; §5.1; Q2 in §14 |
| **Part 1: Figure 2** | Two-phase commit write flow | §4.1 sequence + §5.1 table |
| **Part 1: Read Path** | Handle intents by reading record then commit/rollback async; intents are rare | 📰 Part 1; §4.1; §5.1 |
| **Part 1: Figure 3** | Read flow for intent handling | §4.1 sequence + §5.1 |
| **Part 1: Eventually consistent indexes** | Payment history tolerates seconds of lag; strong indexes trade higher write latency/lower availability | 📰 Part 1; §4.2; §7.1 |
| **Part 1: Figure 4** | Payment history served by eventual indexes | §4.2; §5.2 |
| **Part 1: Time-range indexes** | Needed for offloading to cold storage; deterministic batches; example SQL BETWEEN | 📰 Part 1; §4.3; keywords + example |
| **Part 1: DynamoDB design** | Time-correlated writes cause hot partitions; 1K trips/s example; WCU throttling risk | 📰 Part 1; §1.4; §6.2 |
| **Part 1: Buffer index table** | Hash modulo into M buckets to spread writes; tradeoff is scatter-gather reads | 📰 Part 1; §5.3 |
| **Part 1: Permanent index table** | Partition into N-minute windows (example 10 min); batch offload; reads without scatter-gather | 📰 Part 1; §5.3 |
| **Part 1: Figure 6** | DynamoDB time-range index flow with dual tables | §5.3 diagram |
| **Part 1: Docstore design properties** | Fixed shards across physical partitions; sorted by primary key | 📰 Part 1; §5.4 |
| **Part 1: Prefix scanning** | Read per-shard bounded scans by time windows, then scatter-gather + sort-merge | 📰 Part 1; §1.5; §5.4 |
| **Part 1: Figure 7** | Docstore time-range index design | §5.4 explanation + bounded fanout math |
| **Part 1: Index lifecycle state machine** | Create, backfill, validate, swap, decommission | 📰 Part 1; §5.5 |
| **Part 1: Figure 8** | Lifecycle state machine diagram | §5.5 Mermaid |
| **Part 1: Historical backfill** | Backfill from cold storage with rate limiting, batching, plugin logic | 📰 Part 1; §5.6 |
| **Part 1: Figure 9** | Backfill module diagram | §5.6 pseudocode + description |
| **Part 1: Index validation** | Order-independent checksums per time window; mismatch catches missing entries | 📰 Part 1; §5.7 |
| **Part 1: Figure 10** | Completeness validation diagram | §5.7 worked example |
| **Part 1: Highlights** | 2T indexes; 6 months; no inconsistency; no incidents; $6M/year savings | 📰 Part 1; §6; TL;DR |
| **Part 1: Conclusion** | Petabyte indexes cause partition imbalance, amplification, noisy neighbors; DB choice changes design | 📰 Part 1; §11; §9 |
| **Part 1: Part 2 teaser** | Next week migration from DynamoDB to LedgerStore | 📰 Part 1; overall series structure |
| **Part 2: Introduction** | Migrate >1T entries (PB-scale) transparently without disruption | 📰 Part 2 intro; §4.4 |
| **Part 2: History** | Gulfstream launched 2017 on DynamoDB; 12 weeks hot; TerraBlob for cold; by 2021 used DynamoDB+TerraBlob+LSG | 📰 Part 2; Keywords; §2 |
| **Part 2: Why migrate** | Cost, simplify from 3 to 1 store, better index lag, on-prem latency | 📰 Part 2; §2 |
| **Part 2: Figure 1** | Data flow before/after migration | §4.4 narrative + §10 interview framing |
| **Part 2: Data size & risk** | 1.2PB compressed records; 0.5PB uncompressed indexes; immutability constraints | 📰 Part 2; §6.3 |
| **Part 2: Checks criteria** | completeness, correctness, load, P99 latency, lag | 📰 Part 2; §5.8 |
| **Part 2: Shadow validation** | Compare responses; targets 99.99% and upper bound 99.9999%; reasons; found bugs | 📰 Part 2; §5.8 |
| **Part 2: Offline validation** | 70TB compressed (300TB uncompressed), 760B records, Spark shuffle tooling | 📰 Part 2; §5.8; §6.3 |
| **Part 2: Backfill issues list** | Scalability, incremental batches, rate control, AIMD, emergency stop, file sizing (~1GB), fault tolerance, logging | 📰 Part 2; §5.9; failures table §8 |
| **Part 2: Mitigating risk** | Weeks rollout; fallback to DynamoDB; keep old data a month; final backup and drop | 📰 Part 2; §5.10; §4.4 |
| **Part 2: Figure 2** | LSG rollout depiction | §4.4 + §5.10 |
| **Part 2: Conclusion** | Migration took two years, no downtime/outages | 📰 Part 2 conclusion; TL;DR |

## References

- [How LedgerStore Supports Trillions of Indexes at Uber](https://www.uber.com/en-IN/blog/how-ledgerstore-supports-trillions-of-indexes/)
- [Migrating a Trillion Entries of Uber’s Ledger Data from DynamoDB to LedgerStore](https://www.uber.com/us/en/blog/migrating-from-dynamodb-to-ledgerstore/)
- [How Uber Migrated Financial Data from DynamoDB to Docstore](https://www.uber.com/us/en/blog/dynamodb-to-docstore-migration/)
