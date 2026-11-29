# From Zero to 50 Million Uploads per Day: Scaling Media at Canva — Explained

> **Source:** [From Zero to 50 Million Uploads per Day: Scaling Media at Canva](https://www.canva.dev/blog/engineering/from-zero-to-50-million-uploads-per-day-scaling-media-at-canva/) · Jacky Chen, Robert Sharp (Canva) · Nov 29, 2022
> **Concept:** 09-scalability-performance-and-reliability
> **Related sources used:** none
> **Access notes:** Source was provided as a local cached text file (images not captured). All diagrams and the database-comparison table were recreated from the text; exact table cells from the missing image may differ. Ignored the “More from Canva Engineering” teaser section at the end as instructed.
> **Reading time:** ~55 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: Canva is a design tool whose value comes from two kinds of media: a large stock library (100M+ photos/graphics) and user uploads. Over time Canva grew to 100M+ monthly active users, and users now upload **50M new media items every day**. Keeping the product up 24x7 while this growth happened required Canva to repeatedly evolve how “media” is stored.

📄 From the source: Canva is built as microservices. Most services are “resource-oriented” (each service owns a resource type like users, documents, folders, or media). Each service exposes an API, has isolated persistence (its own database), and is owned by a small team.

📄 From the source: The **media service** encapsulates the state of each media object. For every media item it stores (at least) an ID, the owning user, whether it’s in Canva’s shared media library, external source information, a status (active, trashed, pending deletion), a large set of metadata (title, artist, keywords, color info), and a reference to the media files and where they live.

📄 From the source: Media access patterns matter. The service is **read-heavy** (many more reads than writes). Most media are **rarely modified** after creation. Reads skew toward **recent** media, except for the stock library, which is older but frequently accessed.

📄 From the source: For years, Canva’s services were “thin layers” on top of **MySQL on AWS RDS**. They scaled “up” first (bigger instances), then “out” for reads (read replicas) and sometimes served **eventually consistent** reads.

📄 From the source: As media grew, MySQL started to break down operationally and performance-wise:

- 📄 From the source: Schema changes on the largest media tables took **days**.
- 📄 From the source: Even MySQL “online DDL” still caused severe performance degradation, to the point that Canva could not run those operations while serving user traffic.
- 📄 From the source: `gh-ost` (an online schema migration tool) let them do safer online migrations without user impact, but more problems appeared:
  - 📄 From the source: MySQL 5.6 **replication rate limits** capped how fast they could write to read replicas.
  - 📄 From the source: Even with `gh-ost`, schema migrations eventually took up to **six weeks**, blocking releases.
  - 📄 From the source: They were nearing the RDS MySQL **EBS volume size limit** at the time (**16 TB**).
  - 📄 From the source: Increasing EBS volume size slightly increased I/O latency, which significantly hurt **tail latency** (the slow end of user request latency).
  - 📄 From the source: Serving production traffic required a hot MySQL **buffer pool**, so restarts and upgrades were not possible without accepting some downtime.
  - 📄 From the source: Because their RDS instances came from snapshots using an **ext3** filesystem, MySQL table files were limited to **2 TB**.

📄 From the source: By mid-2017, Canva’s media count approached **1 billion** and was growing exponentially. Canva investigated alternatives with a strong preference for **incremental migration paths**, so they could keep scaling without betting everything on one unproven choice.

📄 From the source: Before leaving MySQL, they extended its life:

- 📄 From the source: They moved the most commonly modified part of the schema (media content metadata) into a **JSON column** whose schema is managed by the media service.
- 📄 From the source: They **denormalized** to reduce lock contention and joins.
- 📄 From the source: They removed repeated content (like S3 bucket names) or encoded it more compactly.
- 📄 From the source: They removed **foreign keys**.
- 📄 From the source: They changed their import flow to reduce metadata updates.

📄 From the source: Near the end of MySQL’s lifetime they implemented a **simple application sharding** approach to dodge key MySQL limits (ext3 2 TB table file limit, replication throughput ceiling) and improve user performance. It was optimized for the most common request: lookup by media ID when loading designs. But it required inefficient **scatter-gather** queries for less common requests like “list all media owned by a user.”

📄 From the source: In parallel, they prototyped long-term solutions. With a short runway, a preference for managed services, existing Canva experience with DynamoDB, and successful prototyping, they chose **DynamoDB** as the tentative target. They still needed to prove it with the real workload and needed a migration strategy that allowed **zero downtime cutover**.

📄 From the source: The hard part wasn’t only picking DynamoDB; it was migrating **live** while the system kept serving traffic. They needed to migrate:
- Old media already in MySQL
- Newly created media
- Updated media

📄 From the source: They considered several replication strategies from MySQL to DynamoDB:
- Dual-write (write to both datastores on create/update)
- Build and replay an ordered log of creates/updates
- AWS DMS

📄 From the source: They chose an approach that gave them control over mapping data into DynamoDB, enabled progressive live migration, and reduced load on MySQL early by migrating recently created, updated, and **recently read** media first.

📄 From the source: The key trick: instead of building an ordered log (or writing a MySQL binlog parser), they **enqueued messages to AWS SQS** whenever a media item was created, updated, or read. Importantly, the message **did not include the update payload**—it only identified which media ID had activity. Worker instances used the message to read the **current state from the MySQL primary**, then wrote the corresponding item to DynamoDB if needed.

📄 From the source: Because these SQS messages were only “hints” (not the source of truth), they could be re-ordered, retried, paused, or slowed down without correctness issues.

📄 From the source: They wanted to serve **eventually consistent** reads from DynamoDB, so they prioritized replicating **writes over reads**. Create/update messages went onto a **high-priority queue**; read messages went onto a **low-priority queue**. Workers drained the high-priority queue first, then the low-priority queue.

📄 From the source: To migrate the remaining media, they ran a **scan** that walked through all media starting from the most recently created items, enqueuing low-priority replication messages. They applied **backpressure** so the scan only advanced while the low-priority queue was approximately empty.

📄 From the source: Before serving reads exclusively from DynamoDB, they “tested in production” by doing **dual reads** and comparing results between MySQL and DynamoDB implementations. After fixing replication bugs found by this comparison, they began serving eventually consistent reads of individual media from DynamoDB, with a fallback to MySQL for the few items not yet replicated.

📄 From the source: Some queries cannot be migrated item-by-item. Requests that don’t identify media by ID (for example, “find all media owned by a user”) could not be served until **all media had replicated** into DynamoDB. After the scan completed, they again used a dual-read period before switching those reads fully to DynamoDB.

📄 From the source: The riskiest step was switching **writes** to DynamoDB. They needed DynamoDB behavior to match the old MySQL “contracts,” so they used **transactional and conditional writes**. To reduce risk they migrated and expanded their integration tests to run against the DynamoDB implementation, tested locally and end-to-end, wrote a cutover runbook, used a flag system for fast rollback (switch reads back to MySQL within seconds), and rehearsed the procedure through dev and staging.

📄 From the source: Production cutover was seamless (no downtime or errors) and media service latency improved significantly (they showed median and p95 latency dropping during the migration).

📄 From the source: Lessons learned:
- Be lazy: understand access patterns and migrate commonly accessed data first.
- Do it live: migrate live to gather information, find bugs early, and learn the technology.
- Test in production: production data reveals issues test data won’t.

📄 From the source: In hindsight, DynamoDB was “rock solid,” auto-scaled as Canva grew, and cost less than the RDS clusters it replaced. They sacrificed some conveniences: schema changes/backfills now require writing and carefully testing parallel scan migration code; they lost ad-hoc SQL queries on a MySQL replica (now served via CDC into a data warehouse); and they needed **composite GSIs** to support access patterns, which they still create manually by concatenating attributes.

📄 From the source: If they faced the same problem today, they’d strongly consider mature hosted “NewSQL” options like **Spanner** or **CockroachDB**.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Microservices | Many small services, each owning a specific resource (e.g., media) with its own API and datastore. |
| Resource-oriented service | A service boundary organized around a domain resource type (media, docs, users) rather than technical layers. |
| Isolated persistence | Each service owns its own database/schema to reduce coupling and enable independent scaling and evolution. |
| Media service | Canva service that stores and serves media records (metadata + pointers to actual files). |
| Media resource | One uploaded or library media item with an ID, owner, state, metadata, and file references. |
| Metadata | Descriptive fields about media content (title, keywords, color info, etc.). |
| Read-heavy workload | A workload where read operations dominate write operations, often with different scaling constraints. |
| Access pattern | The typical query shapes (by ID, by owner, recently created) that should drive data modeling choices. |
| Tail latency | High-percentile latency (e.g., p95/p99) that often determines perceived user performance. |
| AWS RDS | Managed relational database service on AWS (here, hosting MySQL). |
| MySQL read replicas | Secondary instances that replicate from the primary to scale reads, typically with replication lag. |
| Eventually consistent reads | Reads that may return slightly stale data because replication/synchronization lags behind writes. |
| Online DDL | Schema changes applied while the database is serving traffic, ideally without blocking, but often still costly. |
| `gh-ost` | GitHub’s online schema migration tool that copies table data and cuts over to a new table with low impact. |
| Replication throughput ceiling | A hard limit on how fast changes can be replicated, constraining scale-out via replicas. |
| EBS volume | Network-attached block storage for RDS; increasing size can affect performance/latency characteristics. |
| Buffer pool | MySQL’s memory cache for pages; “hot” means it contains frequently accessed pages so reads are fast. |
| ext3 2 TB file limit | A filesystem constraint that limited MySQL table file size in Canva’s historical RDS setup. |
| Application sharding | Splitting data across multiple databases by an application-chosen key (often ID) rather than a single DB. |
| Scatter-gather query | Querying many shards in parallel and merging results, usually expensive for latency and load. |
| DynamoDB | AWS managed NoSQL key-value/document store with partitioned storage and predictable single-key access. |
| Managed service | Cloud service where the provider operates the database infrastructure, reducing operational burden. |
| Incremental migration | Migrating progressively while serving production traffic, rather than a big-bang cutover. |
| Dual-write | Writing to old and new datastores simultaneously during migration (powerful but risky for consistency). |
| Ordered change log | A strictly ordered sequence of data changes used to replay state into a new system. |
| MySQL binlog | MySQL’s replication log (binary log) that records row changes; parsing it can power CDC/migrations. |
| AWS SQS | Managed message queue with at-least-once delivery and no strict ordering guarantee (unless FIFO). |
| Replication “hint” message | A lightweight queue message that identifies a record to refresh, without embedding the update payload. |
| Worker (sync worker) | Background process that consumes SQS messages, reads the latest row from MySQL, and writes to DynamoDB. |
| Backpressure | A mechanism to slow producers (like scanners) when consumers/queues are overloaded, avoiding runaway lag. |
| Scan (migration scan) | Iterating through the dataset to find items that must be copied to the new datastore. |
| Feature flag system | A runtime switch to route reads/writes to MySQL or DynamoDB for safe rollout and fast rollback. |
| Conditional write | A write that only succeeds if a condition on existing state holds (like “status is still active”). |
| Transactional write | An atomic multi-item write (DynamoDB transactions) to maintain invariants across multiple items. |
| GSI (global secondary index) | DynamoDB index enabling queries by alternate keys, often required for non-primary access patterns. |
| Composite GSI key | A manually constructed key (e.g., `userId#createdAt`) used to support multi-attribute query patterns. |
| CDC to data warehouse | Sending changes to an analytics system so teams can run SQL/ad-hoc queries off production data. |
| NewSQL | Distributed SQL systems aiming for SQL + strong consistency + horizontal scale (e.g., Spanner, CockroachDB). |

## TL;DR (5 bullets max)

- **Canva’s media service outgrew “thin MySQL on RDS”** due to operational limits (DDL taking days/weeks, replication ceilings, storage/latency limits, restart constraints).
- **They bridged the gap with app-level sharding and schema tactics** (JSON metadata, denormalization, removing FKs) while proving a long-term store.
- **Their live migration to DynamoDB used SQS “hint” messages** (created/updated/read) so workers could resync items by reading current state from MySQL, tolerating reordering/retries.
- **They migrated what users touch first** by prioritizing write hints over read hints, plus a scan with backpressure for the long tail.
- **Cutover was zero-downtime** using dual reads + comparisons, then transactional/conditional writes, feature flags, and a rehearsed rollback plan.

## 1. Prerequisites — concepts you need first

### Microservices + “service owns its data”
**What it is:** In a microservice architecture, each service owns a slice of the domain and usually owns its datastore.
**Why it matters here:** Canva’s media service can change its storage engine (MySQL → DynamoDB) without every other service migrating at the same time.
**How it works (tiny example):** The `media-service` exposes `GET /media/{id}` and internally decides whether to read from MySQL or DynamoDB behind a feature flag. Other services only know the API, not the datastore.

### Eventually consistent reads (and why they’re often acceptable)
**What it is:** A read may return slightly stale data because replication or synchronization lags behind writes.
**Why it matters here:** Canva wanted to serve reads from DynamoDB before all data was fully migrated.
**How it works (tiny example):** A user updates a media title from “Logo v1” to “Logo v2”. For a short window, `GET /media/m_123` from DynamoDB might still return “Logo v1” until the sync worker catches up; the system must define whether that’s acceptable.

### Why schema changes and replication can become the real bottleneck in MySQL
**What it is:** Large tables make DDL and replication expensive because you must rewrite/copy lots of data and propagate changes.
**Why it matters here:** Canva hit a point where DDL took days or weeks and replication throughput capped overall scaling.
**How it works (tiny example):** Adding an index to a multi-billion-row table can require scanning/copying most of the table’s pages. Even if “online,” this competes with production workload and hurts tail latency.

### DynamoDB mental model: partition key, sort key, and GSIs
**What it is:** DynamoDB stores items by primary key. Efficient queries usually require reading by primary key or by a secondary index that you define ahead of time.
**Why it matters here:** Canva’s “lookup by media ID” is perfect for a DynamoDB primary key, but “list media by user” needs a GSI.
**How it works (tiny example):** Primary key could be `pk = mediaId`. To list per-user, use a GSI with `gsi1pk = userId` and `gsi1sk = createdAt` (or a composite like `userId#createdAt`) so you can query “all items for u_42, newest first.”

### SQS delivery: at-least-once and (usually) not ordered
**What it is:** SQS can deliver the same message multiple times and does not guarantee ordering (standard queues).
**Why it matters here:** Canva’s design explicitly tolerates reordering/retries.
**How it works (tiny example):** If messages “media updated” then “media read” arrive out of order, the worker still reads current state from MySQL and writes the latest snapshot to DynamoDB, making processing idempotent.

### Backpressure via queues
**What it is:** A technique to stop producers from generating work faster than consumers can process.
**Why it matters here:** Canva’s scan should not flood the low-priority queue and starve real-time replication.
**How it works (tiny example):** The scanner enqueues “replicate m_123” only if `lowPriorityQueueDepth < threshold`. If depth grows, it pauses scanning, letting workers catch up.

### Live migration pattern: dual read/compare + phased cutover
**What it is:** Run old and new systems side-by-side, compare outputs, then route traffic gradually.
**Why it matters here:** Canva needed zero downtime and fast rollback.
**How it works (tiny example):** For `GET /media/m_123`, fetch from MySQL and DynamoDB, compare critical fields, emit a metric on mismatch, and keep serving from MySQL until mismatches drop to zero.

## 2. The problem

📄 From the source: Canva’s media service became one of the busiest services. Media grew to ~1B items by mid-2017 and later to 50M uploads/day. The workload is read-heavy, mostly immutable after creation, and biased toward recently created items.

📄 From the source: The initial architecture (“service + MySQL on RDS”) ran into multiple scaling walls:

- **Operational wall:** Schema changes took days, later up to six weeks even with `gh-ost`, slowing shipping velocity.
- **Replication wall:** MySQL 5.6 replication limits capped read scaling and constrained write throughput to replicas.
- **Storage wall:** Approaching RDS EBS size limits (16 TB at the time) and ext3 2 TB table file limit.
- **Performance wall:** Larger EBS volumes slightly increased I/O latency, which hurt tail latency enough to impact user experience.
- **Availability wall:** Restarts/upgrades were risky because the buffer pool needed to be hot to serve traffic without downtime.

📄 From the source: Canva wanted a migration that:

- Keeps the site up (zero downtime).
- Lets them migrate incrementally and shed MySQL load early.
- Preserves existing API contracts/consistency expectations.
- Avoids betting everything on a single unproven solution before it’s validated on real traffic.

## 3. The solution at a glance

📄 From the source: Canva migrated the media service from MySQL to DynamoDB using a live, incremental approach driven by SQS “hint” messages plus a backpressured scan.

```mermaid
flowchart LR
  client["Canva clients\n(web, mobile)"] --> ms["Media service\n(API + domain logic)"]

  ms --> mysqlP["MySQL primary\n(RDS)"]

  ms -->|"enqueue create/update"| sqsH["SQS high-priority queue\n(create/update hints)"]
  ms -->|"enqueue read"| sqsL["SQS low-priority queue\n(read hints + scan hints)"]

  worker["Sync workers"] -->|"consume"| sqsH
  worker -->|"consume"| sqsL
  worker -->|"read current state"| mysqlP
  worker -->|"upsert latest snapshot"| ddb["DynamoDB\n(media table + GSIs)"]

  scanner["Migration scanner"] -->|"recent → old\nenqueue hints"| sqsL

  ms -->|"read path (eventual)"| ddb
  ms -->|"fallback (not yet replicated)"| mysqlP

  ms -.->|"flags\n(rollback)"| flags["Feature flag system"]
```

One-paragraph gist: the service continues to use MySQL as the authoritative source during most of migration, but it “learns” which records are hot via SQS activity hints (creates, updates, reads). Workers use those hints to copy the latest snapshot into DynamoDB. A scan fills in the cold tail, throttled by backpressure. They dual-read/compare to validate correctness, then cut over reads, then writes (with conditional/transactional writes) with a fast rollback flag.

## 4. How it works — step by step

Running example (concrete data): media `m_123` uploaded by user `u_42`.

**MySQL row (conceptual):**

| column | value |
|---|---|
| `media_id` | `m_123` |
| `owner_user_id` | `u_42` |
| `status` | `active` |
| `is_library` | `false` |
| `external_source` | `null` |
| `metadata_json` | `{ "title": "Logo", "colors": ["#ff0000"], "keywords": ["brand"] }` |
| `files_ref` | `s3://media-bucket/...` |

**DynamoDB item (conceptual):**

| attribute | value |
|---|---|
| `pk` | `MEDIA#m_123` |
| `type` | `media` |
| `ownerUserId` | `u_42` |
| `status` | `active` |
| `metadata` | `{...}` |
| `filesRef` | `...` |
| `gsi1pk` | `USER#u_42` |
| `gsi1sk` | `CREATED#2022-11-29T12:34:56Z#MEDIA#m_123` |

### 4.1 Create/update path during migration

1. **Client writes:** client uploads media, media service writes the new record to **MySQL primary** (still the source of truth at first).
2. **Emit a hint:** media service enqueues `Created(m_123)` (or `Updated(m_123)`) to the **high-priority** SQS queue.
3. **Worker resyncs:** a sync worker dequeues the message, reads the latest `m_123` row from MySQL primary, and writes/upserts the corresponding item into DynamoDB.
4. **Retry-safe:** if the message is duplicated or processed late, the worker still writes the latest snapshot because it re-reads MySQL.

### 4.2 Read path during migration (progressively shedding MySQL load)

1. **Client reads:** client requests `GET /media/m_123`.
2. **Media service tries DynamoDB:** for eventually consistent reads, it attempts DynamoDB first.
3. **Fallback if missing:** if DynamoDB doesn’t have `m_123` yet, the service falls back to MySQL.
4. **Emit a read hint:** regardless of whether it served from MySQL or DynamoDB, the service enqueues `Read(m_123)` to the **low-priority** queue so the worker will ensure this “hot” item is replicated.

### 4.3 Scan path (migrating the cold tail)

1. **Scanner starts from newest:** it iterates media from most-recently-created to oldest.
2. **Enqueue replication hints:** for each media ID, it enqueues a low-priority replication hint.
3. **Backpressure:** the scanner only advances when the low-priority queue is approximately empty, ensuring it doesn’t swamp the system.

### 4.4 Dual-read comparison and cutover

1. **Dual read + compare:** media service reads from both MySQL and DynamoDB and compares results to validate replication correctness.
2. **Serve reads from DynamoDB:** once comparisons look good, it serves eventually consistent reads of individual media from DynamoDB with MySQL fallback for not-yet-replicated items.
3. **Wait for full replication for query patterns:** for queries like “list all media for a user,” they wait until scan completes, then dual-read/compare again, then cut over.
4. **Cut over writes last:** switch create/update to DynamoDB, using conditional + transactional writes to preserve old contracts; keep rollback flags.

```mermaid
sequenceDiagram
  participant C as Client
  participant M as MediaService
  participant D as DynamoDB
  participant Y as MySQLPrimary
  participant HQ as SQSHighPriority
  participant LQ as SQSLowPriority
  participant W as SyncWorker

  C->>M: Upload media m_123
  M->>Y: INSERT/UPDATE media row
  M->>HQ: Enqueue Created(m_123)
  W->>HQ: Dequeue Created(m_123)
  W->>Y: Read current row m_123
  W->>D: Upsert item MEDIA#m_123

  C->>M: GET /media/m_123
  M->>D: GetItem MEDIA#m_123
  alt Missing or not yet replicated
    M->>Y: SELECT media m_123
  end
  M->>LQ: Enqueue Read(m_123)
  W->>LQ: Dequeue Read(m_123)
  W->>Y: Read current row m_123
  W->>D: Upsert latest snapshot
```

## 5. Deep dive — internals

### Why MySQL became unworkable at this scale

In simple terms: MySQL didn’t just struggle with raw QPS; it struggled with **operating** a huge dataset (migrations, replication, storage growth) without harming user traffic.

📄 From the source: Specific pain points included DDL taking days (later weeks), online DDL hurting performance, replication limits on MySQL 5.6, EBS volume size and latency effects, buffer pool restart constraints, and ext3 table-file size limits.

🧠 Engineering knowledge: these issues compound because large tables mean every “background” operation touches a huge fraction of data:

- **DDL touches lots of pages:** adding columns/indexes or rebuilding tables consumes I/O and CPU, competing with production workload.
- **Replication is a second write path:** every row change becomes replication work; if replication can’t keep up, replicas lag and can’t serve fresh-ish reads.
- **Storage growth affects I/O:** larger volumes and larger working sets increase cache miss rates and I/O tail latency.

Worked example (why tail latency hurts):

💭 Assumption / hypothetical: Suppose the median request reads from memory (2 ms) but 1% of requests miss cache and must hit storage (200 ms). At 1000 QPS, that’s 10 slow requests per second. Users notice this as “the app sometimes hangs,” even if median looks fine.

### Extending MySQL’s runway (JSON metadata, denormalization, removing FKs)

In simple terms: they reduced the “shape change” and lock contention problems by moving fast-changing fields into JSON and simplifying relational constraints.

📄 From the source: They migrated the most commonly modified media content metadata into a JSON column; denormalized tables; removed repeated content; removed foreign keys; changed imports to reduce metadata updates.

🧠 Engineering knowledge: why these help:

- **JSON metadata:** avoids frequent schema migrations for evolving metadata fields; the service can validate/shape JSON in application code.
- **Denormalization:** trades storage for fewer joins and fewer cross-row locks.
- **Removing foreign keys:** reduces lock amplification and migration complexity, at the cost of needing app-level integrity checks.

Worked example (service-managed JSON schema):

If `metadata_json` contains `{title, colors}`, adding `dominantColor` becomes an app-level change (validate and write new JSON) rather than an immediate DB DDL.

### Application sharding (bridge strategy)

In simple terms: they split MySQL into multiple shards by media ID so that each shard stayed below painful limits, while accepting that some queries became more expensive.

📄 From the source: The sharding was optimized for ID lookups (loading designs) but required scatter-gather for “list media by user.”

🧠 Engineering knowledge: a “simple sharding” scheme often looks like:

- Choose shard count `N`.
- Route `media_id` to shard `hash(media_id) mod N`.
- Store each shard in its own MySQL instance.

Worked example (routing):

💭 Assumption / hypothetical: With `N=64` shards, `shard = crc32(media_id) % 64`. `m_123` routes to shard 17. Lookup by ID hits exactly one shard; listing by user must query all 64 shards and merge results.

### Live migration without an ordered change log: SQS “hint” messages

In simple terms: instead of trying to replay every mutation in exact order, Canva queued “this record changed or was read” hints, then copied the latest snapshot by reading from MySQL.

📄 From the source: They avoided writing a custom binlog parser or producing an ordered log by enqueuing SQS messages for created/updated/read media IDs. The message did not contain update content. A worker read current state from MySQL primary and updated DynamoDB if necessary. Messages could be arbitrarily re-ordered or retried; processing could be paused or slowed.

Why this works (correctness intuition):

- If the worker always computes **target state** from the authoritative source (MySQL primary), then “update events” don’t need to be ordered; the worker converges on the latest state.
- Duplicate messages are harmless if the DynamoDB write is idempotent (same item content overwrites).

Worked example (reordering):

- Message A: `Updated(m_123)` enqueued at 10:00.
- Message B: `Read(m_123)` enqueued at 10:01.
- If B arrives first, worker reads MySQL at 10:02 and writes latest state (including the 10:00 update). Later processing A reads again and writes the same latest state.

### Prioritizing writes over reads (two queues)

In simple terms: they made sure the system replicates new/updated items first so data freshness doesn’t degrade while they also chase “hot reads.”

📄 From the source: Create/update hints go to a high-priority queue; read hints go to a low-priority queue; workers drain high priority until exhausted before consuming low priority.

🧠 Engineering knowledge: this is a practical way to enforce a freshness SLO. Without it, a burst of read hints could delay replication of new writes, increasing user-visible staleness.

Worked example (worker loop pseudocode):

```text
loop:
  if highPriorityQueue not empty:
    process(highPriority)
  else:
    process(lowPriority)
```

### Scanning the cold tail with backpressure

In simple terms: a scan fills in everything that wasn’t touched by a create/update/read hint, but it only runs as fast as workers can keep up.

📄 From the source: They implemented a scan starting from most-recently-created media and enqueueing low-priority replication messages. The scan advanced only while the low-priority queue was approximately empty.

🧠 Engineering knowledge: backpressure keeps costs and lag bounded:

- If you enqueue faster than you consume, queue depth grows, latency grows, and you risk throttling or cost blowups.
- “Approximately empty” is a good heuristic to avoid oscillation.

Worked example (backpressure control):

💭 Assumption / hypothetical: set `LOW_Q_TARGET_DEPTH = 10_000`. Scanner checks `ApproximateNumberOfMessages`. If depth > 10k, sleep/pause; else enqueue next batch.

### Testing in production with dual read + compare

In simple terms: they verified correctness by reading from both systems and comparing results on real production traffic.

📄 From the source: Before serving reads exclusively from DynamoDB, they implemented dual read + compare, fixed replication bugs, then served eventually consistent reads from DynamoDB with fallback for not-yet-replicated items.

🧠 Engineering knowledge: production comparisons find issues that tests miss:

- Unexpected data shapes
- Edge-case statuses
- Rare metadata values
- Inconsistent legacy rows

Worked example (what to compare):

Compare a stable subset first (ID, owner, status, file references). Metadata fields can be compared with normalization (e.g., ordering lists) to reduce false positives.

### DynamoDB data modeling for Canva’s access patterns

In simple terms: DynamoDB is fast when you query by keys you planned for, so you must design keys/GSIs around “by ID” and “by user” access.

📄 From the source: They needed composite GSIs to support access patterns and still had to manually create them by concatenating attributes.

🧠 Engineering knowledge: mapping common access patterns here:

- **Get by media ID:** primary key `pk = MEDIA#<mediaId>`.
- **List by owning user:** GSI with `gsi1pk = USER#<userId>` and `gsi1sk` encoding ordering (e.g., created time).
- **Library vs user uploads:** could be separate GSIs or separate “entity types” depending on query needs.

Worked example (manual composite key):

If you need “list media by (userId, status) ordered by createdAt”, DynamoDB can’t index 3 independent dimensions automatically. A common workaround is `gsi1pk = USER#u_42#STATUS#active` and `gsi1sk = CREATED#<ts>#MEDIA#<id>`.

### Write cutover: preserving old contracts with conditional + transactional writes

In simple terms: switching writes is risky because you can’t “mostly” be correct—writes define the truth. DynamoDB conditions/transactions help enforce invariants.

📄 From the source: Switching all writes to DynamoDB was riskiest. They used transactional and conditional writes to guarantee the same contracts as before.

🧠 Engineering knowledge: typical invariants and how DynamoDB helps:

- **Prevent lost updates:** use optimistic concurrency with a version attribute and conditional update `version == expected`.
- **Enforce state transitions:** e.g., only allow `active -> trashed` if current status is `active`.
- **Multi-item invariants:** write media item + secondary lookup records atomically using DynamoDB transactions.

Worked example (conditional update):

Update request: set `status = trashed` only if current `status = active`.

- If the condition fails, return a conflict and ask client to retry with latest state.

### Why non-ID queries had to wait until full replication

In simple terms: if a query spans many items (like “all media owned by a user”), DynamoDB needs those items present and indexed; partial replication gives incomplete results.

📄 From the source: Queries not identifying media by ID couldn’t be served until all media replicated. After scanning completed, they dual-read both datastores and then switched all eventually consistent reads to DynamoDB.

🧠 Engineering knowledge: during partial migration you can sometimes mix results from both systems, but it’s tricky:

- You risk duplicates.
- You risk missing items.
- You must merge different pagination schemes.

Canva avoided this by waiting for full replication for those access patterns.

Worked example (why “mixing reads” is hard):

💭 Assumption / hypothetical: user `u_42` owns 5 media items, but only 2 have been replicated so far.

| Query: “list media for u_42” | MySQL | DynamoDB |
|---|---:|---:|
| Items present right now | `m_1, m_2, m_3, m_4, m_5` | `m_4, m_5` |
| If you read only this store | correct + complete | fast but **incomplete** |
| If you try to merge both | must dedupe (`m_4, m_5`) and produce stable ordering | must align pagination + ordering with MySQL |

An especially nasty corner: if the API supports pagination like “give me 50 results after cursor X”, then “merge MySQL + DynamoDB” must create a single consistent cursor space across two independently ordered datasets. This is why teams often defer non-key queries until replication is complete.

### Operational safety: rehearsed rollout + fast rollback

In simple terms: the migration plan is as much about operational control as it is about technology choice.

📄 From the source: They migrated tests, ran them side-by-side, tested locally and end-to-end, wrote and rehearsed a runbook, and used a flag system to roll back reads to MySQL within seconds if needed.

🧠 Engineering knowledge: a good rollback plan for datastore migration usually includes:

- Ability to route reads back to old store quickly.
- Clear “point of no return” (often write cutover).
- Metrics for correctness (compare mismatches) and performance (latency percentiles).

Visual (typical phased cutover with fast read rollback):

```mermaid
flowchart TD
  A["Phase 0: All reads+writes → MySQL"] --> B["Phase 1: Dual read + compare (serve from MySQL)"]
  B --> C["Phase 2: Serve reads from DynamoDB (fallback to MySQL if missing)"]
  C --> D["Phase 3: Non-ID reads switch after full replication + compare"]
  D --> E["Phase 4: Writes → DynamoDB (conditional + transactional writes)"]

  C -. "Mismatch spike or latency regression" .-> R["Rollback: reads → MySQL (seconds via flag)"]
  D -. "Mismatch spike or errors" .-> R
```

Worked example (runbook decision):

💭 Assumption / hypothetical: if dual-read comparison finds `status` mismatches > 0.1% over 5 minutes, flip the read flag back to MySQL, pause workers, and investigate the transformation bug. This keeps user experience stable while you fix replication logic.

## 6. Scaling & performance math

📄 From the source: Canva users upload **50M media/day**.

Convert to average write rate:

- 
  \(50{,}000{,}000\ \text{uploads/day} \div 86{,}400\ \text{s/day} \approx 579\ \text{uploads/s}\)

💭 Assumption / hypothetical: traffic is bursty; suppose peak is 10× average → ~5,800 uploads/s at peak.

Implications and where the real bottlenecks likely were:

- **MySQL write + replication ceiling:** at several thousand writes/sec, replication lag and throughput limits become a primary constraint.
- **DDL/migrations:** on billion-row tables, schema evolution dominates engineering velocity (six-week migrations block releases).
- **Queue-driven replication capacity:** workers must process create/update hints at least as fast as the write rate, plus read hints.

💭 Assumption / hypothetical: if peak create/update hints are 6k/s and each worker can do 50 msg/s (including MySQL read + DynamoDB write), you need ~120 workers to keep up at peak (plus headroom). The two-queue approach ensures that create/update freshness isn’t starved by read hints.

10× and 100× thinking:

- **10× uploads/day (500M/day):** average ~5,787/s, peak might be ~58k/s. A design based on single-key writes to DynamoDB can scale, but only if partition keys are well-distributed and capacity autoscaling is tuned; hot partitions become the main risk.
- **100× uploads/day (5B/day):** average ~57.9k/s, peak ~579k/s. At this point, cost modeling and write amplification from GSIs dominates; you’d consider batching, multi-region strategies, and possibly NewSQL if you need richer queries.

## 7. Design decisions & alternatives

Why DynamoDB fit (from the blog + engineering analysis):

- 📄 From the source: Managed solution preference, short runway, prior experience running DynamoDB at Canva, and successful prototyping.
- 🧠 Engineering knowledge: Key-based lookups (by media ID) match DynamoDB’s strengths; autoscaling and managed ops reduce operational overhead compared to self-managed sharded MySQL.

Comparison (conceptual; exact cells in Canva’s original image were not accessible):

| Option | Strengths | Weaknesses | When it wins |
|---|---|---|---|
| Keep scaling MySQL (bigger + replicas) | Familiar, SQL, tooling | Hits hard operational limits (DDL, replication, storage), tail latency issues | Smaller datasets or less frequent schema evolution |
| Application-sharded MySQL | Stays in SQL world, incremental | Scatter-gather queries, operational complexity across shards, migrations still hard | Workloads dominated by primary-key lookups and stable schema |
| DynamoDB (chosen) | Managed, scales key-based reads/writes, autoscaling | Harder schema/backfills, limited ad-hoc querying, needs careful index/key design | Key-value-ish access patterns, strict uptime needs |
| Hosted NewSQL (Spanner, CockroachDB) | SQL + horizontal scale + (often) strong consistency | Higher complexity/cost, different operational model | When you need SQL/ad-hoc queries + scale and can pay/manage |
| Cassandra / wide-column | High write throughput, horizontal scale | Operational burden, modeling constraints, weaker transactional semantics | Very large-scale write-heavy workloads with simpler consistency needs |

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| High-priority SQS backlog grows | Queue depth metric, worker lag | DynamoDB becomes stale for new/updated items | Scale workers, throttle write traffic if needed | Separate queues, autoscaling workers, prioritize creates/updates |
| Low-priority backlog grows (scan/read hints) | Queue depth, scan progress stalls | Cold-tail migration slows; “hot read” replication delayed | Pause scanner; add worker capacity | Backpressure (only scan when low queue ~ empty) |
| Poison message (repeated failures) | DLQ counts, error logs | Worker wastes cycles; replication gaps | Move to DLQ; manual inspection; reprocess | DLQ, idempotent processing, robust parsing |
| MySQL primary overloaded by worker reads | MySQL CPU/IO metrics, slow queries | User-facing writes/reads degrade | Reduce worker concurrency; add read-optimized path | Rate limit workers; batch reads; cache hot rows |
| DynamoDB throttling | `ProvisionedThroughputExceeded` errors | Sync falls behind; increased fallback to MySQL | Increase capacity; tune autoscaling; exponential backoff | Partition key distribution; capacity alarms |
| Hot partition in DynamoDB | Uneven consumed capacity per partition, elevated latency | Elevated p95/p99 for affected keys | Change key design; add sharding prefix | Avoid sequential keys; include randomness or distribute by ID |
| Conditional writes fail unexpectedly | Error rates on conditional checks | User-visible conflicts or failed updates | Retry with latest state; improve client handling | Clear invariants, robust concurrency control |
| Flag rollback misconfigured | Canary metrics, error spikes during cutover | Wrong datastore routed; possible outage | Flip flags back quickly (reads) | Runbook, staged rollout, rehearsals |
| Missing GSI for an access pattern | Product bug reports, query failures | Can’t serve feature without reindex/backfill | Add GSI + scan backfill | Design review of access patterns; stable metadata contracts |

## 9. Critical evaluation

Strengths:

- **Migration strategy is resilient to ordering/retries.** Hint messages + “read authoritative state from MySQL” is a pragmatic way to avoid a fragile ordered-log pipeline.
- **Access-pattern-first migration.** Prioritizing writes and recently-read items reduces user pain early.
- **Operational excellence.** Dual read/compare, rehearsed runbook, and flags for fast rollback reduce risk.

Weaknesses / hidden costs:

- **MySQL primary remains a bottleneck during migration.** Workers read from the primary, so replication must be carefully tuned to avoid self-inflicted overload.
- **DynamoDB modeling tax.** Composite GSIs and manual concatenation are easy to get wrong and hard to evolve.
- **Schema/backfill complexity shifts left.** MySQL DDL pain becomes “write scan migration code and test it,” which is engineering work that never fully goes away.

Potential improvements (generic, not claimed by Canva):

- 💭 Assumption / hypothetical: Use a CDC pipeline (binlog-based) once the system stabilizes to keep a durable ordered stream for audit/replay, while keeping the “hint” approach for fast hot-item backfills.
- 💭 Assumption / hypothetical: Add a “lastSyncedAt” attribute and metrics to monitor freshness per keyspace and detect replication gaps early.

## 10. Interview angle (Staff / Principal)

How to present this design:

- Start with the real constraint: **operations and tail latency**, not just throughput.
- Describe access patterns and why they drove the choice (by-ID reads dominate; most media immutable; recency bias).
- Explain migration safety: **dual read/compare**, **phased cutover**, **feature flags and rollback**.
- Highlight the key insight: **queue hints + authoritative snapshot reads** make reordering and retries safe.

Follow-up questions (with answers):

1) **Why not dual-write from day one?**
<details><summary>Answer</summary>
Dual-write seems simple, but it creates hard consistency problems: you must guarantee atomicity across two datastores and handle partial failures (MySQL succeeds, DynamoDB fails). Canva chose to keep one source of truth (MySQL) while progressively building DynamoDB state via workers, then only switched writes once correctness was proven and DynamoDB contracts were implemented.
</details>

2) **How can SQS reordering be safe here?**
<details><summary>Answer</summary>
Because messages aren’t “apply this delta.” They are “refresh this record.” Workers read the authoritative current row from MySQL primary and write the latest snapshot to DynamoDB. Reordered or duplicated refreshes converge to the same state.
</details>

3) **What’s the downside of reading from the MySQL primary in workers?**
<details><summary>Answer</summary>
It can overload the primary and degrade user traffic. You must rate-limit workers, optimize read paths, and ensure the primary can sustain additional read load. If not, you’d consider reading from a replica (if freshness allows) or capturing changes via CDC.
</details>

4) **Why did non-ID queries need full replication first?**
<details><summary>Answer</summary>
A query like “list all media for user u_42” must be complete. If only some items are in DynamoDB, results are missing. Mixing results across MySQL and DynamoDB is complex (duplicates, pagination differences), so the safe path is to wait until the dataset is fully replicated and indexed.
</details>

5) **How would you design DynamoDB keys for Canva’s access patterns?**
<details><summary>Answer</summary>
Use a primary key for `Get by mediaId` and GSIs for `list by user`, potentially `list by library` or `search by status`. For multi-attribute queries, build composite keys like `USER#<id>#STATUS#<status>` and sort keys encoding time to support range queries and ordering.
</details>

6) **What is your rollback plan around write cutover?**
<details><summary>Answer</summary>
Rollback is easiest for reads: route reads back to MySQL quickly via flags. For writes, you need a pre-planned strategy: either keep dual writes briefly (with strict reconciliation), or keep DynamoDB as the only writer and ensure old MySQL can be resynced if you must revert. Canva emphasized fast read rollback and extensive pre-cutover testing to avoid write rollback.
</details>

Common mistakes candidates make:

- Treating migration as “copy data once” instead of “run two systems safely for weeks/months.”
- Ignoring operational issues (DDL, upgrades, cache warmup) and focusing only on throughput.
- Picking DynamoDB without specifying the access patterns and the required GSIs.

## 11. Key insights & reusable patterns

- **Hint-based resync beats ordered replay when you can tolerate eventual consistency.** If the worker can read authoritative state, the queue doesn’t need ordering.
- **Migrate what users touch first.** “Hot” data yields the biggest user experience wins early.
- **Two-queue prioritization is a powerful lever.** Freshness for writes is protected from read-triggered noise.
- **Backpressured scans are the migration workhorse.** They ensure the long tail finishes without destabilizing production.
- **Dual-read comparison is a production-grade test harness.** It finds bugs that unit/integration tests won’t.

## 12. Common misconceptions

- **“DynamoDB is schemaless so schema changes are free.”** You still have to backfill items and update code paths; the work shifts from DDL to scan/backfill code.
- **“A queue makes migrations ordered.”** Standard SQS is not ordered; correctness must not depend on ordering.
- **“If reads are eventually consistent, correctness doesn’t matter.”** You still need clear contracts: what can be stale, for how long, and for which fields.
- **“Sharding fixes everything.”** It helps with size limits and some throughput constraints, but it makes cross-shard queries and operations more complex.

## 13. Revision cheat sheet

- **Symptoms that force a datastore change:** DDL takes days/weeks, replication ceilings, storage limits, restarts/upgrades require downtime, tail latency increases with data size.
- **Bridge tactics:** JSON columns for fast-evolving fields, denormalization, remove FKs, app-level sharding.
- **Live migration toolkit:** hint queues, sync workers, write-priority queues, scan + backpressure, dual read/compare, staged cutover, fast rollback flags.
- **DynamoDB gotchas:** you must design keys/GSIs for each access pattern; composite keys are often manual; backfills require scan code.

## 14. Self-test questions

1) Why can “schema migrations taking six weeks” block a fast-moving product?
<details><summary>Answer</summary>
Large-schema changes tie up operational attention, can require careful throttling, and often force you to freeze related schema/code changes until the migration completes. This creates a long release bottleneck and increases risk for every subsequent change.
</details>

2) What property makes Canva’s SQS messages safe to reorder?
<details><summary>Answer</summary>
Messages are not deltas. They are “refresh this media ID.” Workers re-read the authoritative current state from MySQL and write the latest snapshot to DynamoDB, so ordering doesn’t matter.
</details>

3) Why prioritize create/update replication over read-driven replication?
<details><summary>Answer</summary>
Create/update replication controls data freshness. If it lags, users are more likely to see stale or missing newly created/updated media. Read-driven replication is helpful for load-shedding but should not starve write freshness.
</details>

4) What’s the purpose of backpressure in the scan?
<details><summary>Answer</summary>
It prevents the scanner from producing work faster than workers can consume, which would create large backlogs, higher lag, and potentially higher cost or throttling.
</details>

5) Why can’t you serve “list all media for user” from DynamoDB until replication is complete?
<details><summary>Answer</summary>
If only some user items exist in DynamoDB, the list is incomplete. Merging results from MySQL and DynamoDB is complex and error-prone (duplicates and missing items), so waiting for full replication is safer.
</details>

6) Give one example of a DynamoDB conditional write you’d use in a media service.
<details><summary>Answer</summary>
Only allow a transition `active -> trashed` if the current stored `status` is `active`. If someone already trashed it, the condition fails and you avoid overwriting a newer state.
</details>

7) What do you lose when moving from MySQL to DynamoDB, and how did Canva compensate?
<details><summary>Answer</summary>
You lose ad-hoc SQL queries and convenient relational modeling. Canva compensated by sending data via CDC into a data warehouse for SQL analytics, and by modeling required access patterns with GSIs.
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Title + subtitle | Evolution of media persistence to support hypergrowth | 📰 intro; §2 |
| Intro numbers | 100M+ stock library, 100M+ MAU, 50M uploads/day | 📰; §6 |
| Microservices overview | Resource-oriented services, APIs, isolated persistence, small teams | 📰; §1 prerequisite |
| Media service responsibilities | Stores ID, owner, library flag, external source, status, metadata, file refs | 📰; running example (§4) |
| Access patterns | Read-heavy, mostly immutable, recency-biased reads, library exception | 📰; §2; §5 data modeling |
| MySQL at Canva | MySQL on RDS, vertical then read replicas + eventual consistency | 📰; §2 |
| Pain: schema changes | Schema changes took days; online DDL hurt performance | 📰; §5 MySQL deep dive |
| `gh-ost` adoption | Enables safer online schema migrations | 📰; Keywords; §5 MySQL deep dive |
| Replication ceiling | MySQL 5.6 replication rate limits capped replica writes | 📰; §2; §6 |
| Migration duration | Schema migrations took up to six weeks | 📰; §2; self-test Q1 |
| Storage limits | Approaching EBS 16 TB limit; ext3 2 TB table file limit | 📰; §2; §5 MySQL deep dive |
| Tail latency observation | Larger EBS volume → slightly higher I/O latency → worse tail | 📰; §5 worked example |
| Buffer pool constraint | Hot buffer pool required; restarts/upgrades implied downtime | 📰; §2; §5 MySQL deep dive |
| Growth graph | Media approaching 1B by mid-2017, exponential | 📰; §2 |
| MySQL runway extensions | JSON metadata, denormalize, remove repetition, remove FKs, change import | 📰; §5 runway section |
| Application sharding diagram | Simple sharding optimized for ID lookup; scatter-gather for listing | 📰; §5 sharding section |
| DynamoDB choice | Managed preference, short runway, prior experience, prototype success | 📰; §7 |
| Comparison table image | Early thinking comparing DB options | Access notes; §7 comparison table |
| Migrating Live requirements | Migrate old/new/updated media; shed MySQL load early | 📰; §2; §4 |
| Replication options list | Dual-write, ordered log replay, AWS DMS | 📰; §2 |
| Chosen approach goals | Control mapping, progressive migration, migrate hot items first | 📰; §4 |
| SQS hint design | Enqueue create/update/read messages without payload; worker reads MySQL and updates Dynamo | 📰; §4; §5 hint section |
| Reordering/retry tolerance | Messages can reorder/retry; processing can pause/slow | 📰; §5 hint section |
| Priority queues | Writes in high-priority, reads in low; workers drain high first | 📰; §5 prioritization |
| Scan + backpressure | Scan newest→oldest; enqueue low-priority; advance only when queue ~ empty | 📰; §4 scan; §5 scan deep dive |
| Testing in prod | Dual read + compare; fix bugs; serve reads from Dynamo with fallback | 📰; §5 dual-read |
| Non-ID reads constraint | User-owned listing cannot be served until all replicated | 📰; §5 non-ID section |
| Zero-downtime cutover | Transactional/conditional writes; tests migrated; runbook; flags; rehearsals | 📰; §5 write cutover; §10 |
| Latency improvement graph | Cutover had no errors/downtime; latency improved (median, p95) | 📰; §2; §6 |
| Lessons learned | Be lazy, do it live, test in production | 📰; TL;DR; §11 |
| DynamoDB hindsight | MAU tripled; DynamoDB rock solid, autoscaling, cheaper; lost ad-hoc SQL; CDC to warehouse; composite GSIs manual | 📰; §7; §9; Keywords |
| Alternative today | Would consider Spanner or CockroachDB | 📰; §7 |
| Acknowledgements | Thanks to teams and individuals | 📰 final paragraph |

## References

- Canva Engineering Blog — “From Zero to 50 Million Uploads per Day: Scaling Media at Canva” (Jacky Chen, Robert Sharp, Nov 29, 2022): `https://www.canva.dev/blog/engineering/from-zero-to-50-million-uploads-per-day-scaling-media-at-canva/`
