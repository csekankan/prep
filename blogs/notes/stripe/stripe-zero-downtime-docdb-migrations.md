# How Stripe’s document databases supported 99.999% uptime with zero-downtime data migrations — Explained

> **Source:** [How Stripe’s document databases supported 99.999% uptime with zero-downtime data migrations](https://stripe.dev/blog/how-stripes-document-databases-supported-99.999-uptime-with-zero-downtime-data-migrations) · Stripe · 2024-06-06
> **Concept:** 05-databases-storage-and-caching
> **Related sources used:** none
> **Access notes:** Full source text was provided locally (URL above). Images weren’t captured, so diagrams below are recreated from the text.
> **Reading time:** ~60 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 **From the source:** In 2023, Stripe processed **$1T** in total payments volume while maintaining **99.999% uptime**. Stripe’s database infrastructure team runs a database-as-a-service layer called **DocDB** that underpins Stripe’s APIs.

📄 DocDB is an in-house platform built as an extension of **MongoDB Community** (the open-source edition of MongoDB). It serves **over five million queries per second** from product applications. It’s also large and diverse: Stripe mentions **10,000+ distinct query shapes**, **petabytes** of financial data, **5,000+ collections**, and **2,000+ shards**.

📄 Stripe picked MongoDB back in 2011 largely for developer productivity and the flexibility of the **document model** (store records as JSON-like documents). MongoDB Atlas (a managed MongoDB service) didn’t exist in 2011, so Stripe built and ran its own self-managed MongoDB clusters in the cloud.

📄 Stripe’s DocDB stack has a few key building blocks:
- **Proxy servers (in Go)** in front of the databases. Product apps talk to these proxies, not directly to MongoDB. The proxies enforce platform requirements like reliability controls, scalability, admission control (reject/throttle risky traffic), and access control.
- **Sharding** (horizontal partitioning). Stripe spreads each collection’s data over many shards so it can scale out.
- A **chunk metadata service** that maps chunks of data (“chunks”) to the physical database shards that store them. Proxies consult this mapping to route each query to the right shard(s).
- A **CDC pipeline** (change data capture). When data is written, the resulting change events flow into streaming systems and are eventually archived into object storage.

📄 At the control-plane level, Stripe teams provision a **logical database** (a user-facing container) that contains one or more **DocDB collections**. Under the hood, each collection is spread over multiple **physical databases** (the actual MongoDB replica sets). Each shard is a **replica set** with a **primary** and several **secondaries** (replicas), including automated failover.

📄 The core engineering problem Stripe focuses on is: how do you **move data between shards** frequently (for scaling, consolidation, upgrades, and tenancy changes) while still meeting five-nines availability? You can’t take shards offline for long, and you can’t silently lose or duplicate financial data.

📄 Stripe’s answer is a “Data Movement Platform” (DMP). It started as a scaling tool (migrating data to overcome vertical scaling limits of single machines), and grew into a general online-migration primitive used for:
- **Splitting** shards to gain storage/throughput headroom.
- **Merging / consolidating** underutilized shards to improve efficiency.
- **Upgrading** the MongoDB major version by moving data (“fork-lifting”) rather than doing in-place upgrades.
- **Moving** large customers from multitenant to single-tenant layouts.

📄 The key claim: DMP enables **client-transparent migrations with zero downtime**. In practice, Stripe describes a brief “critical phase” (the traffic switch) that should be shorter than a planned primary failover—**a few seconds**—so application retries can mask it.

📄 Stripe lays out the DMP migration protocol as six steps:
1. **Register the migration**: record the intent to move one or more chunks from source shards to target shards in the metadata service, then build required indexes on the target.
2. **Bulk import**: take a **snapshot** of the chunk data on the source at a specific time \(T\), then load that snapshot onto the target shard(s). Stripe found bulk import throughput was initially poor, even after batching and tuning. They got a big win by sorting the imported data by common index attributes (DocDB arranges data using a **B-tree**), then inserting in sorted order. This improved write throughput by **10×**.
3. **Async replication**: after the bulk import, start replicating all writes from time \(T\) onward from source to target for the migrating chunks. Stripe’s replication service reads mutations from the CDC pipeline and issues writes to the target shards. Stripe exports each shard’s **oplog** (operations log) into **Kafka** and archives it into object storage (like S3), so replication doesn’t need to read from the source shard’s live data path (protecting source throughput).
4. **Correctness check**: once replication catches up, compare **point-in-time snapshots** of source and target to ensure data completeness and correctness, and do it in a way that avoids impacting shard throughput.
5. **Traffic switch**: reroute reads and writes to the target using a protocol based on **versioned gating**. Each proxy annotates requests with a **version token**. Stripe patched MongoDB so shards reject requests whose token is older than the shard’s known token. For cutover, they bump the token on the source shard (reject traffic for the migrating chunk), wait for replication to catch up, then update the routing metadata (chunk → target) and token in the metadata service. Stripe reports the traffic switch takes **less than two seconds**, and failed operations succeed on retries.
6. **Deregister + cleanup**: mark the migration complete in the metadata service and drop the migrated chunk data from the source shard.

📄 Stripe highlights fleet-level applications and impact:
- Engineers can **split shards** for size and throughput “with a click of a button”.
- In 2023, Stripe used DMP to **bin-pack** underutilized databases: they migrated **1.5 PB** of data transparently and reduced the number of underlying shards by **approximately three quarters**.
- They used DMP to upgrade their MongoDB fleet by **fork-lifting** data to a later major version in one step (without stepping through intermediate versions via in-place upgrades).

📄 Stripe ends by saying they’re prototyping a **heat management** system to proactively rebalance shards based on size and throughput, and investing in **shard autoscaling** to respond dynamically to traffic pattern changes.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
| --- | --- |
| DocDB | Stripe’s in-house document database platform (a DBaaS) built as an extension of MongoDB Community, with proxies + routing metadata + migration tooling. |
| MongoDB Community | The open-source MongoDB distribution that Stripe extends and operates, rather than a managed service. |
| Document model | Data is stored as JSON-like documents (with nested fields), grouped into collections. |
| DBaaS | “Database-as-a-service”, a platform team runs the database fleet and offers safe, standardized database access to product teams. |
| Proxy servers | Stripe’s Go services that sit between apps and shards, parsing queries, routing them, enforcing quotas/policies, and merging results. |
| Admission control | Platform logic that rejects or throttles potentially harmful workloads (for example, too expensive queries or too much concurrency). |
| Access control | Enforcement that only authorized applications/users can read or write certain data. |
| Shard | One horizontal partition of the dataset, typically a replica set (primary + secondaries) that stores a subset of collections’ data. |
| Replica set | A high-availability MongoDB deployment with one primary that accepts writes and multiple secondaries that replicate and can take over on failover. |
| Primary / secondary | The primary is the leader for writes, secondaries copy changes; automatic failover promotes a secondary if primary fails. |
| Chunk | The smallest independently movable unit of sharded data in Stripe’s platform, mapped to a shard by metadata. |
| Chunk metadata service | The routing map from chunk ranges to shards, consulted (and cached) by proxies to route queries. |
| Query shape | A distinct pattern of query (filters/projections/sorts) that matters for index design and performance. |
| Logical database | A product-facing container for one team’s data, which may map to multiple physical shards internally. |
| Physical database | The concrete storage instance(s) (shard replica sets) that store a subset of a logical database’s collections. |
| Oplog | The per-shard operations log of data mutations; Stripe exports it into the CDC pipeline for replication. |
| CDC (change data capture) | A pipeline that exports mutations (writes) into streams (Kafka) and archives (object storage) so other systems can consume them. |
| Kafka | The event streaming system Stripe uses to transport oplog-derived mutation events. |
| Object storage | Durable blob storage (for example S3) used to archive change logs so they can be replayed later. |
| Data Movement Platform (DMP) | Stripe’s system for orchestrating online chunk migrations across shards, used for scaling, consolidation, and upgrades. |
| Coordinator | The control-plane component that drives each migration step and invokes services (bulk import, replication, checks, cutover). |
| Snapshot at time \(T\) | A point-in-time view of a chunk’s data used as the bulk-import baseline, so later changes can be replayed. |
| Bulk import | Copying the snapshot data to a target shard at high throughput, without taking the source offline. |
| Index build | Creating indexes on the target before cutover so query latency doesn’t spike when traffic moves. |
| B-tree | A tree data structure used for ordered storage/indexing; write locality depends heavily on insertion order. |
| Sorted insert order | Inserting rows/documents in an order that matches common index keys, improving locality and bulk ingestion throughput. |
| Async replication | Background replay of post-\(T\) mutations from source to target until the target “catches up”. |
| Mutation | A data-changing operation (insert/update/delete) that must be applied consistently across source and target during migration. |
| Checkpoint | A durable “how far we’ve replicated” marker, so replication can pause/resume without redoing everything. |
| Replication lag | How far behind the target is compared to the source’s mutation stream, used to decide when cutover is safe. |
| Bidirectional replication | During migration, Stripe replicates source→target and target→source to preserve an easy rollback path. |
| Loop prevention / tagging | Marking replicated writes so they don’t re-enter the replication stream and cause infinite cycles. |
| Correctness check | Validating the target contains exactly the right documents (complete, no extras, and matching contents) before switching traffic. |
| Traffic switch / cutover | The short critical phase where routing changes from source to target for a chunk. |
| Version token | A number attached to each request; shards reject requests with stale tokens during cutover to force retries and avoid split-brain routing. |
| Versioned gating | The mechanism of rejecting old-version traffic so cached routing metadata can’t cause writes to hit the wrong shard. |
| Bin packing | Consolidating many small/underutilized databases onto fewer shards to improve utilization and reduce fleet size. |
| Fork-lift upgrade | Upgrading a database engine by migrating data into a new fleet/version rather than in-place upgrade steps. |
| Multitenancy / single tenancy | Many customers sharing one physical cluster (multi) vs dedicating isolated resources for one large customer (single). |
| Heat management | Proactive rebalancing so no shard becomes “hot” (too large or too much throughput) compared to others. |
| Shard autoscaling | Automatically adding/removing shard capacity (or reshaping shard sizes) in response to traffic changes. |
| Retry budget | The amount of time and number of retries apps can afford before user-visible failure; cutover must fit inside it. |

## TL;DR (5 bullets max)

- **📄 Stripe runs DocDB (MongoDB-based DBaaS) at massive scale**: 5M+ QPS, 10k+ query shapes, petabytes, 5k+ collections, 2k+ shards, while reporting 99.999% uptime and $1T TPV in 2023.
- **📄 The Data Movement Platform is the “online migration primitive”** that powers elasticity: split shards during surges, consolidate via bin packing when load is low, do major upgrades by moving data.
- **📄 Migrations use “snapshot at time \(T\) + change replay”**: bulk import a point-in-time snapshot, then replicate all post-\(T\) mutations via CDC (oplog exported to Kafka + object storage).
- **📄 Cutover is made safe with versioned gating**: proxies send a version token; Stripe patches shards to reject stale tokens, so a <2s traffic switch becomes “fail fast + retry”.
- **📄 Bulk import throughput improved by 10×** by sorting inserts by common index attributes to match B-tree locality.

## 1. Prerequisites — concepts you need first

### 1.1 Sharding with chunks (and why routing metadata exists)

**What it is:** Sharding splits one logical dataset into many shards. Each shard owns specific **chunks** (ranges/partitions of the shard key). A routing map says which shard owns which chunk.  
**Why it matters here:** The Data Movement Platform migrates *chunks* as the unit of movement, and proxies must route each query to the correct shard even while chunks move.  
**How it works (tiny example):** Suppose shard key is `account_id`, and chunk ranges are \([0, 1000)\) on `S1`, \([1000, 2000)\) on `S2`. A query `account_id = 1507` must route to `S2`. After migration, the routing map flips that range to `S9`—but caches and in-flight requests make the flip tricky.

### 1.2 Replica sets and failover (availability baseline)

**What it is:** A replica set is a group of database nodes with one **primary** and multiple **secondaries** that replicate the primary’s writes; a secondary can be promoted on failure.  
**Why it matters here:** Stripe sets its migration “critical phase” target to be comparable to a planned primary failover (seconds), because applications are already designed to retry through failover.  
**How it works (tiny example):** If primary `P` fails, a secondary `S` is elected as new primary. Clients see brief errors, then succeed on retry against the new primary.

### 1.3 Snapshot + log replay (the standard online-move pattern)

**What it is:** Copy a point-in-time snapshot of data as a baseline, then replay all changes after that snapshot from a change log until the target catches up.  
**Why it matters here:** Stripe explicitly uses a snapshot at time \(T\) for bulk import, then replicates all mutations from \(T\) onward so correctness doesn’t depend on “timing luck”.  
**How it works (tiny example):** If snapshot at \(T\) includes `{_id: 1, status: "new"}`, and later you get mutations `set status="paid"` and `set status="captured"`, replaying those after import yields the correct final state.

### 1.4 CDC streams, checkpoints, and duplicates

**What it is:** CDC exports a stream of mutations into a durable log (Kafka + archives). Consumers track a checkpoint so they can resume after crashes. Delivery is often at-least-once, so duplicates can happen.  
**Why it matters here:** Stripe’s replication service pauses/resumes from checkpoints and must not corrupt data if it sees the same mutation twice.  
**How it works (tiny example):** If event \(e42\) is delivered twice, the target apply logic must treat it as idempotent (apply-once semantics), typically by keying dedupe on `(source, position)` or designing operations to be safe to replay.

### 1.5 B-trees and why sorted bulk imports can be 10× faster

**What it is:** B-trees store keys in sorted order and are optimized for sequential locality. Random inserts can cause page splits and scattered writes.  
**Why it matters here:** Stripe’s biggest bulk import win came from sorting the import by common index keys, dramatically improving locality and throughput.  
**How it works (tiny example):** Inserting keys `1,2,3,4` tends to touch nearby pages. Inserting `1,100000,2,99999` bounces across pages, thrashes cache, and does more structural work.

### 1.6 Safe cutovers with version tokens (and retries)

**What it is:** A cutover changes routing. Because proxies cache routes, old routes can linger. A version token lets shards reject stale requests so clients are forced to refresh routes and retry.  
**Why it matters here:** Stripe’s traffic switch depends on versioned gating to keep the “stop traffic” window under two seconds without risking split-brain writes.  
**How it works (tiny example):** If shard `S_old` requires token ≥ 41872 but a proxy sends token 41871, the shard rejects; the proxy retries, reloads routing metadata, and sends the write to `S_new` with token 41872.

## 2. The problem

- **Context and requirements**
  - 📄 Stripe runs DocDB (a DBaaS) serving **millions of QPS** (the post says “over five million queries per second”) with **petabytes of data** spread across **thousands of shards** and **thousands of collections**.
  - 📄 They needed to migrate data frequently for:
    - Horizontal scaling (splitting large shards).
    - Consolidation / bin packing (merging underutilized shards).
    - Major-version upgrades (“fork-lifting data”).
    - Multitenant → single-tenant transitions for large users.
  - 📄 Key non-functional requirements:
    - **Consistency and completeness** during migration (no missing/duplicated updates).
    - **Availability**: the “key phase” should be **seconds**, comparable to a planned primary failover, so application retries can mask it.
    - **Granularity + parallelism**: arbitrary number of chunk migrations, no global limit on in-flight migrations; shards may participate in many.
    - **No performance impact to the source shard**: avoid stealing read throughput during migration.

- **Previous architecture and why it broke**
  - 🧠 A naive approach to moving data between shards (stop writes, copy, resume) causes minutes-to-hours of downtime at terabyte scale.
  - 🧠 Alternative “dual write” patterns are risky for correctness (ordering, partial failures, schema drift) and impose application complexity.

- **Why the new solution is necessary**
  - 📄 To be an **elastic DBaaS**, Stripe needed a **client-transparent, online migration primitive** that can be composed into higher-level operations (split/merge/upgrade/tenancy moves).

## 3. The solution at a glance

- **High-level diagram**

```mermaid
flowchart LR
  A["Product application"] --> P["DocDB proxy fleet (Go)"]
  P --> M["Chunk metadata service"]
  P --> S1["Shard A (MongoDB replica set)"]
  P --> S2["Shard B (MongoDB replica set)"]

  subgraph CDC["CDC pipeline (oplog-based)"]
    S1 --> O1["Oplog events"]
    S2 --> O2["Oplog events"]
    O1 --> K["Kafka"]
    O2 --> K
    K --> OS["Object storage (e.g., S3)"]
  end

  subgraph DMP["Data Movement Platform"]
    C["Coordinator"] --> BI["Bulk import service"]
    C --> R["Async replication service"]
    C --> CC["Correctness checker"]
    C --> M
  end
```

- **One-paragraph explanation**
  - 📄 Stripe’s DocDB proxies route each request to the right MongoDB shard(s) using a **chunk metadata service**.  
  - 📄 The Data Movement Platform migrates a chunk by (a) copying a **snapshot at time \(T\)** to a target shard, (b) replaying **all mutations after \(T\)** via a CDC stream derived from the shard oplog, (c) verifying correctness via snapshot comparisons, and (d) performing a **fast cutover** where proxies flip routing using a **version token** protocol that briefly blocks writes on the old shard and relies on retries.

## 4. How it works — step by step

### Running example: migrating one chunk

💭 **Assumption / hypothetical (for a concrete trace):**
- Collection: `payments.charges`
- Shard key: `account_id` (ranged)
- Chunk being migrated: \([1000, 2000)\) for `account_id`
- Source shard: `shard-rs-12`
- Target shard: `shard-rs-77`
- Snapshot time: \(T =\) `Timestamp(1717700000, 1)` (MongoDB-style “seconds, increment”)
- Migration id: `mig_2024_06_06_000123`

📄 **From the source:** Stripe calls these units **chunks**, and the metadata service maps chunks → shards.

### End-to-end flow (numbered)

1. **Register intent** in the chunk metadata service (and build indexes on target).  
   - 📄 Coordinator registers the chunk migration (source→target) and then indexes are built on the target.
2. **Bulk import snapshot at time \(T\)** onto target.  
   - 📄 Bulk import uses a snapshot “at a specific time \(T\).”
   - 📄 Stripe improved import throughput by sorting by common index attributes (B-tree locality).
3. **Async replication from \(T\)** using CDC (oplog exported to Kafka/S3).  
   - 📄 Replication service reads mutations from CDC systems and writes them to the target.
   - 📄 Stripe exports each shard’s oplog to Kafka and archives to object storage.
4. **Bidirectional replication + loop prevention** during migration.  
   - 📄 Stripe replicates mutations **both directions** and tags writes to avoid cycles, enabling rollback of traffic if needed.
5. **Correctness check** via point-in-time snapshot comparison.  
   - 📄 Stripe compares snapshots to avoid impacting shard throughput.
6. **Traffic switch** with **versioned gating**.  
   - 📄 Proxies annotate requests with a version token.
   - 📄 Stripe patched MongoDB so a shard rejects requests whose version token is older than the shard’s known token.
   - 📄 Switch protocol: bump token on source (reject traffic) → wait for replication to catch up → update route+token in metadata → proxies refresh and route to target.
7. **Deregister + cleanup**.  
   - 📄 Mark migration complete and drop chunk data from source.

### Sequence diagram (one chunk)

```mermaid
sequenceDiagram
  participant App as Product app
  participant Px as DocDB proxy
  participant Meta as Chunk metadata service
  participant Coord as DMP coordinator
  participant Src as Source shard (primary)
  participant Tgt as Target shard (primary)
  participant CDC as CDC (Kafka/S3)
  participant Repl as Replication service
  participant Check as Correctness checker

  Coord->>Meta: Register migration (chunkRange, src, tgt)
  Coord->>Tgt: Build required indexes
  Coord->>Src: Request snapshot at time T
  Coord->>Tgt: Bulk import (sorted insert order)

  Src-->>CDC: Export oplog events (>= T)
  Repl->>CDC: Consume oplog-derived events
  Repl->>Tgt: Apply mutations for migrated chunk
  Repl->>Src: Apply reverse-direction mutations (tagged)

  Coord->>Check: Compare point-in-time snapshots
  Check-->>Coord: Pass/fail + diffs

  Coord->>Src: Bump version token => reject old-version traffic
  Coord->>Repl: Wait until lag == 0 for chunk
  Coord->>Meta: Update route (chunk -> target) + new token

  App->>Px: Retry failed request
  Px->>Meta: Refresh route/token
  Px->>Tgt: Route reads/writes with new token
  Coord->>Meta: Mark migration complete
  Coord->>Src: Drop migrated chunk data
```

## 5. Deep dive — internals

### 5.1 DocDB architecture: proxy, metadata service, physical shards

In simple terms: apps talk to proxies, proxies consult routing metadata, and the proxies fan queries out to the right MongoDB replica sets (shards).

- 📄 **DocDB is an extension of MongoDB Community** operated as a self-managed DBaaS.
- 📄 **Proxy fleet (Go)**:
  - Parses incoming queries.
  - Routes to one/many shards.
  - Combines results and returns to the app.
  - Enforces reliability/scalability/admission control/access control (the post explicitly calls these out).
- 📄 **Chunk metadata service**:
  - Maps “chunks” → “physical databases” (Stripe’s shards).
  - Proxies depend on it to route among thousands of shards.
- 📄 **Physical databases/shards**:
  - Each shard is a **replica set** (primary + secondaries) with automated failover.
  - Data is spread over many shards; each shard holds “a small chunk of the collection.”

```mermaid
flowchart LR
  App["Product apps"] --> Px["DocDB proxy fleet (Go)"]
  Px -->|"route lookup"| Meta["Chunk metadata service"]
  Meta -->|"chunk->shard map"| Px
  Px --> Shard["Shard (MongoDB replica set)"]
  Shard --> Px
  Px --> App
```

🧠 **How this compares to upstream MongoDB sharding**
- 🧠 In a typical sharded MongoDB deployment, a routing tier caches “which shard owns which chunk range” from a replicated metadata store. Stripe’s DocDB proxies + chunk metadata service play a similar role at the platform layer.
- 📄 Stripe built its own equivalent metadata + routing tier (DocDB proxies + chunk metadata service), because DocDB is a platform layer sitting above MongoDB Community.

### 5.2 What exactly is a “chunk”?

In simple terms: a chunk is the smallest slice of a collection that the system can move between shards while keeping routing correct.

📄 **From the source (Stripe):**
- A “chunk” is a “small chunk of the collection” placed on a physical database shard, and the metadata service maps chunks to shards for routing.

🧠 **Engineering knowledge (a useful mental model):**
- In MongoDB sharding, a **chunk is a shard-key range**:
  - Lower bound is inclusive; upper is exclusive.
  - Smallest chunk can be one shard-key value.
- A practical mental model for DocDB:
  - A DocDB “chunk” is the smallest unit that can be **moved independently** by the Data Movement Platform.
  - The proxy must be able to answer: “Given this query predicate, which chunk(s) might contain matching documents?”

💭 **Assumption / hypothetical (a simple chunk record shape):**

```json
{
  "collection": "payments.charges",
  "shardKey": {"account_id": 1},
  "min": {"account_id": 1000},
  "max": {"account_id": 2000},
  "currentShard": "shard-rs-12",
  "routeVersion": 41871,
  "migration": {
    "id": "mig_2024_06_06_000123",
    "state": "REGISTERED",
    "targetShard": "shard-rs-77",
    "snapshotTimeT": {"ts": "Timestamp(1717700000, 1)"}
  }
}
```

### 5.3 Data Movement Platform (DMP): components and responsibilities

In simple terms: DMP is an orchestrator plus a few specialized services (import, replicate, check, switch) that together move chunks online.

📄 **From the source:**
- The Data Movement Platform sits “at the heart” of DocDB.
- A **Coordinator** orchestrates the steps and invokes “purpose-built services.”

```mermaid
flowchart TD
  Coord["Coordinator"] --> Reg["Step 1: Register + build indexes"]
  Coord --> Imp["Step 2: Bulk import (snapshot @ T)"]
  Coord --> Repl["Step 3: Async replication (CDC replay)"]
  Coord --> Check["Step 4: Correctness checks (snapshots)"]
  Coord --> Cut["Step 5: Traffic switch (version tokens)"]
  Coord --> Clean["Step 6: Deregister + cleanup"]
```

🧠 **Engineering knowledge: why a separate coordinator**
- Migrations are multi-step workflows with:
  - Long-running phases (bulk import, async replication).
  - Short critical cutover (traffic switch).
  - Retries, checkpoints, and operator visibility.
- A coordinator gives you:
  - A single “source of truth” about migration state.
  - Exactly-once-ish orchestration semantics (idempotent steps).
  - Control-plane rate limiting (avoid overloading shards).

### 5.4 Step 1 — Chunk migration registration (and index build)

In simple terms: record “this chunk is moving from A to B” and prepare the target (indexes) before copying any data.

📄 **From the source:**
- “First we register the intent … in the chunk metadata service.”
- “Subsequently, we build indexes on the target shards for the chunks being migrated.”

💭 **Assumption / hypothetical (what a registration record might include):**

```json
{
  "migrationId": "mig_2024_06_06_000123",
  "collection": "payments.charges",
  "chunk": {"min": {"account_id": 1000}, "max": {"account_id": 2000}},
  "sourceShard": "shard-rs-12",
  "targetShard": "shard-rs-77",
  "state": "REGISTERED",
  "createdAt": "2024-06-06T00:00:00Z"
}
```

🧠 **What registration must accomplish**
- Ensure proxies can route correctly during migration. Common patterns:
  - Keep routing to source (steady state), but record target + migration id.
  - Introduce a “migration state” machine for each chunk.
- Ensure idempotency:
  - If coordinator retries registration, it must not create duplicate migrations.
- Make index build deterministic:
  - Index DDL should match source (or at least the required query patterns).

💭 **Assumption / hypothetical (state machine):**
- `REGISTERED` → `IMPORTED` → `REPLICATING` → `CHECKED` → `SWITCHING` → `COMPLETED`

### 5.5 Step 2 — Bulk data import (snapshot at time \(T\) + sorted insert order)

In simple terms: copy a point-in-time snapshot to the target as fast as possible, and make the copy fast by writing in B-tree-friendly order.

📄 **From the source:**
- Bulk import uses “a snapshot of the chunks on the source shards at a specific time \(T\).”
- They hit throughput limits until they **optimized insertion order**.
- Sorting by “the most common index attributes” and inserting in sorted order improved throughput by **10×**.
- They attribute the win to DocDB arranging data using a **B-tree**.

🧠 **Tiny worked example: why order matters**

Suppose the dominant index key is `(account_id, created_at)` and we need to import 6 docs:

```text
Unsorted import order (bad locality):
(42, 100) (7, 900) (42, 101) (7, 901) (42, 102) (7, 902)

Sorted import order (better locality):
(7, 900) (7, 901) (7, 902) (42, 100) (42, 101) (42, 102)
```

In a B-tree-like layout, the sorted order tends to touch nearby pages repeatedly instead of bouncing between distant key ranges, reducing page splits and cache churn during bulk load.

🧠 **Why “snapshot at time \(T\)” matters**
- If you copy “live” without a defined cut, you can’t reason about completeness:
  - You’ll miss writes that happen during the copy unless you also replicate them.
  - You might double-apply writes depending on timing.
- Choosing \(T\) creates a clean partition of history:
  - **Before \(T\)**: bulk copy (snapshot).
  - **After \(T\)**: incremental replication (CDC/oplog replay).

🧠 **Why sorted insertion speeds up B-tree ingestion**
- Many storage engines store table/collection data in B-trees (or B+-trees).
- Random-key inserts cause:
  - Frequent page splits.
  - More scattered writes.
  - Worse cache locality.
- Bulk inserting in (roughly) index order tends to:
  - Append to rightmost pages for ascending keys.
  - Improve locality and reduce fragmentation.

💭 **Assumption / hypothetical (what is being sorted)**
- If the dominant index is `{ account_id: 1, created_at: 1 }`, the import pipeline might sort exported documents by `(account_id, created_at)` before inserting.

### 5.6 Step 3 — Async replication via CDC/oplog (and why oplog matters)

In simple terms: after the bulk copy, continuously replay every write that happened after \(T\) so the target converges to the source.

📄 **From the source:**
- After import, they replicate writes starting at time \(T\) for the migrated chunks.
- Replication reads “mutations … from the CDC systems” and issues writes to target.
- Oplog is “a special collection … that keeps a record of all operations that mutate data.”
- Stripe exports oplog to Kafka and archives to object storage.
- They chose CDC/oplog rather than reading source directly to:
  - Avoid slowing user queries by consuming read throughput on source.
  - Avoid being constrained by oplog size on the source shard.

🧠 **Oplog properties you typically rely on**
- The oplog records data-mutating operations in a per-shard ordered log.
- Replica secondaries use the oplog to replicate the primary’s changes.
- Many oplog entries are safe to replay (designed to be idempotent as operations), which is why log-based replication works at all.
- Retention matters: if you only keep a small oplog window, consumers that fall too far behind can’t catch up without a new baseline snapshot.

🧠 **Replication service mechanics (why this is “hard” in practice)**
- **Ordering**:
  - Oplog is totally ordered per replica set (by timestamp + increment).
  - Your replication service must preserve the relative order of operations that touch the same document (or enforce conflict resolution).
- **Filtering to “only this chunk”**:
  - Oplog is for the whole shard, so you need to decide whether an operation belongs to the migrating chunk.
  - Common approaches:
    - Recompute shard-key from the oplog document and check whether it is in the chunk range.
    - Maintain a “chunk membership” index for fast checks.
  - Edge case: updates that modify the shard key (MongoDB now allows shard key refinement/changes in some cases; but systems often avoid this).
- **Idempotency and deduplication**:
  - CDC pipelines can be at-least-once; replayed events must not corrupt data.
  - MongoDB oplog entries are idempotent *as operations*, but your cross-shard replication may still need to avoid applying the same oplog entry twice if it was already applied (checkpointing by event id / timestamp).

💭 **Assumption / hypothetical (a representative oplog entry)**

```json
{
  "ts": "Timestamp(1717700005, 12)",
  "op": "u",
  "ns": "payments.charges",
  "o2": { "_id": "ch_123" },
  "o": { "$set": { "status": "captured" } }
}
```

🧠 A common implementation trick is to represent mutations in a replay-safe form (for example, expressing “increment” as “set to value”) so repeated application doesn’t corrupt state.

### 5.7 Bidirectional replication and loop prevention

In simple terms: keep source and target in sync both ways during migration so you can safely revert traffic, while tagging replicated writes so they don’t bounce forever.

📄 **From the source:**
- Stripe replicates mutations for migrating chunks **bidirectionally** (source→target and target→source).
- The replication service **tags** the writes it issues to avoid cyclical replication.
- Motivation: allows reverting traffic back to source if issues appear after cutover.

```mermaid
flowchart LR
  Src["Source shard"] -->|"CDC events"| Repl["Replication service"]
  Repl -->|"apply writes (tagged)"| Tgt["Target shard"]
  Tgt -->|"CDC events"| Repl
  Repl -->|"apply writes (tagged)"| Src
```

🧠 **How loop prevention usually works**
- Add an internal marker to replicated writes, so when the replication service reads CDC again it can ignore those mutations. Options:
  - A special field in the write payload (not always possible at storage level).
  - A special write concern / comment / metadata (depends on driver features).
  - A dedicated namespace / side channel.
- The Stripe post doesn’t specify the exact mechanism, so treat the above as design patterns, not Stripe specifics.

### 5.8 Step 4 — Correctness checks via snapshot comparison

In simple terms: don’t cut over until you’ve proven the target has exactly the right data, using checks that don’t steal too much shard throughput.

📄 **From the source:**
- After replication “syncs,” they compare **point-in-time snapshots** to check completeness/correctness.
- They chose snapshot comparison to **avoid impacting shard throughput**.

🧠 **What “correctness” means for a migrated chunk**
- For all documents in the chunk’s shard-key range:
  - **Completeness**: every document that should exist exists on the target.
  - **No extras**: target doesn’t contain documents outside the chunk range.
  - **Equivalence**: document contents match (or match within acceptable tolerances for fields like timestamps if your system has them).

🧠 **Practical snapshot-check designs**
- **Count + checksum by sub-range**:
  - Split the chunk into smaller key ranges; compute `(count, hash)` for each range on source and target.
  - Hash often uses a stable canonicalization of selected fields.
- **Merkle-tree style**:
  - Compute hashes hierarchically so you can localize differences.
- **Sampling + full scan fallback**:
  - Full checks are expensive; sample for early warning, but run full checks before cutover.

💭 **Assumption / hypothetical (sub-range checksum record)**

```json
{
  "migrationId": "mig_2024_06_06_000123",
  "range": {"min": 1000, "max": 2000},
  "bucket": {"min": 1000, "max": 1100},
  "source": {"count": 183421, "xxh3_128": "0x8f..."},
  "target": {"count": 183421, "xxh3_128": "0x8f..."},
  "status": "MATCH"
}
```

### 5.9 Step 5 — Traffic switch with version tokens (“versioned gating”)

In simple terms: briefly reject traffic on the old shard using a new token, wait until replication is caught up, then update routing so retries land on the new shard.

📄 **From the source:**
- Proxies annotate requests with a **version token number**.
- Stripe patched MongoDB so a shard enforces: request token must be **newer** than what the shard knows, else it rejects.
- Cutover algorithm:
  1. “Bump up the version token number on the source shard” → reject reads/writes for that chunk.
  2. Wait for replication service to replicate outstanding writes.
  3. Update the chunk route → target shard and store the new token in the metadata service.
- Entire protocol “takes less than two seconds,” and failed operations succeed on retries.

🧠 **Why “versioned gating” is the critical correctness lever**
- The cutover problem is: you must avoid a “split brain” where some clients write to old shard while others write to new shard.
- A pure metadata flip is unsafe because:
  - Proxies cache routes and refresh asynchronously.
  - Some in-flight requests may still hit the old shard after the metadata update.
- Versioned gating gives you a strict rule:
  - Old shard **refuses** traffic once you bump the token.
  - Clients retry; retries will consult refreshed metadata and go to the new shard.

🧠 **What must be stored where**
- On the **source shard**: current “minimum accepted token” for that chunk.
- In the **metadata service**: (chunk → shard) mapping plus the “current token” proxies should use.
- In each **proxy**:
  - Cache of chunk → shard route.
  - Cache of current token.
  - Retry logic + backoff within an app’s retry budget.

💭 **Assumption / hypothetical: a request routed via proxy**

```json
{
  "op": "update",
  "ns": "payments.charges",
  "filter": {"_id": "ch_123", "account_id": 1507},
  "update": {"$set": {"status": "captured"}},
  "chunkRoute": {"shard": "shard-rs-12", "min": 1000, "max": 2000},
  "versionToken": 41871
}
```

💭 **Assumption / hypothetical: token bump**
- Coordinator writes a special doc on the source shard:

```json
{
  "_id": "chunk_token:payments.charges:[1000,2000)",
  "minAcceptedToken": 41872
}
```

- After this, requests with token `41871` are rejected.

🧠 **Why the brief “write block” is safe**
- Writes are not accepted on the old shard after token bump.
- Before routing flips, the coordinator waits for async replication lag to reach zero (or “caught up”) for this chunk.
- Once metadata updates and proxies refresh, writes go to target.
- Retries bridge the <2s rejection window.

🧠 This is analogous to “versioned routing metadata” designs in many sharded systems: when a router’s view is stale, requests fail fast and the router refreshes before retrying.

### 5.10 Step 6 — Deregistration and cleanup

In simple terms: once traffic is safely on the target, mark the move complete and delete the old copy.

📄 **From the source:**
- Mark migration complete in metadata service.
- Drop migrated chunk data from the source shard.

🧠 **Cleanup checklist (why this step exists)**

| Cleanup action | Why it matters | What can go wrong if you do it too early |
| --- | --- | --- |
| Mark complete in metadata | Proxies/ops tools need a single truth for “this chunk moved” | Confusing or inconsistent routing decisions |
| Keep source data until safe | Enables revert/forensics if post-cutover issues appear | You lose rollback capability |
| Drop source copy | Avoid paying double storage and reduce read-amp on old shard | Dropping during replication can cause data loss |

🧠 **Why cleanup is last**
- If cleanup happens too early, rollback-to-source is impossible.
- Cleanup can also be asynchronous:
  - Data deletion can be expensive.
  - Deletions can create write amplification and impact compaction.

## 6. Scaling & performance math

### 6.1 What “99.999% uptime” means in minutes/year

📄 **From the source:** Stripe reports **99.999% uptime** (five nines) in 2023.

🧠 **Convert to downtime budget**
- Total minutes/year (non-leap year): \(365 \times 24 \times 60 = 525{,}600\)
- Allowed downtime fraction: \(1 - 0.99999 = 0.00001\)
- Downtime minutes/year: \(525{,}600 \times 0.00001 = 5.256\) minutes/year  
  - That’s **~5 minutes 15 seconds per year** (\(31536000 \text{ sec} \times 0.00001 = 315.36 \text{ sec}\)).

💭 **Assumption / hypothetical: monthly and weekly budgets (for intuition)**
- Minutes/month: \(525{,}600/12 \approx 43{,}800\) → downtime \( \approx 0.438 \) min \( \approx 26.3 \) sec/month.
- Minutes/week: \(525{,}600/52 \approx 10{,}108\) → downtime \( \approx 0.101 \) min \( \approx 6.1 \) sec/week.

### 6.2 Why bulk import ordering can be a bottleneck

📄 Stripe observed bulk ingestion throughput limitations, and achieved a **10×** improvement by sorting inserts.

🧠 **Back-of-envelope (hypothetical)**
- Suppose a chunk is **500 GB** and network throughput is **5 GB/s** end-to-end.  
  - 💭 Copy time lower bound: \(500 / 5 = 100\) seconds.
- In practice, ingestion is often limited by:
  - Index maintenance cost (CPU + random I/O).
  - Page splits / write amplification in B-trees.
  - Write concern and journaling settings.
- Sorting inserts reduces random I/O, so the bottleneck can shift from storage to network/CPU.

### 6.3 Async replication lag and oplog retention

📄 Stripe uses CDC + Kafka/S3 so replication does not consume source shard read throughput and is not limited by the shard’s oplog size.

🧠 **Why oplog retention still matters (in MongoDB generally)**
- In native replica-set replication, a node can only catch up if it reconnects within the oplog window.
- Stripe’s design (📄) archives oplog into object storage, which effectively provides “infinite retention” for replication replay, assuming:
  - CDC export is lossless.
  - Offsets/checkpoints are durable.

### 6.4 What changes at 10× / 100× scale

- **10× shards / migrations** (🧠):
  - Metadata service becomes a bigger bottleneck: cache invalidations, version propagation, and hot-key chunk ranges.
  - Coordinator needs admission control: too many concurrent imports can saturate network/storage.
- **100× traffic spikes** (📄 + 🧠):
  - 📄 Stripe explicitly calls out split/merge elasticity: split shards during surges, consolidate during low traffic.
  - 🧠 The hardest part is keeping cutovers within the retry budget while also maintaining replication catch-up speed under heavy write load.

## 7. Design decisions & alternatives

### 7.1 Why not just use MongoDB’s built-in chunk migration?

🧠 MongoDB’s standard sharding architecture includes a routing layer that consults a replicated metadata store to decide which shard owns which chunk ranges.

🧠 But Stripe’s requirements differ from “vanilla” Mongo sharding:
- Need a DBaaS layer with strict admission control and security via proxies.
- Need high migration concurrency at fleet scale (Stripe says no restrictions on number of in-flight migrations).
- Need to avoid source performance impact (Stripe explicitly uses CDC to avoid consuming source read throughput).
- Need bidirectional replication and a revert path under a tight cutover budget.

### 7.2 Alternative migration strategies (tradeoffs)

- **Offline migration (stop writes, copy, restart)**  
  - **Pros**: simplest correctness story.  
  - **Cons**: downtime scales with data size; violates five-nines constraints.

- **Application-level dual write (write to old+new)**  
  - **Pros**: can avoid storage-level complexity.  
  - **Cons**: complex correctness (ordering, partial failure, retries), leaks migration concerns into product code, hard to revert cleanly.

- **Read-repair / lazy backfill**  
  - **Pros**: spreads load over time.  
  - **Cons**: inconsistent reads; unacceptable for “important financial data” (Stripe’s phrasing).

- **Native MongoDB change streams as the CDC source** (🧠)  
  - 🧠 Change streams are derived from oplog and are resumable, but in many designs they still depend on some form of retention window to resume from older positions.  
  - Stripe (📄) exports oplog to Kafka/S3 directly, which is better aligned with “don’t depend on oplog window” and “don’t hit source” goals.

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
| --- | --- | --- | --- | --- |
| **CDC gap (missed oplog events)** | Snapshot check mismatches; replication lag never converges; missing offsets | Data loss / inconsistency on target | Halt cutover; re-run bulk import from earlier \(T\); repair from source | Strong durability in CDC pipeline; end-to-end checksums; store offsets transactionally |
| **Replication service duplicates events (at-least-once)** | Divergent correctness check; unexpected version conflicts | Possible corruption if not idempotent | Rebuild chunk on target and re-replicate | Idempotent apply keyed by `(sourceShard, ts, opId)`; dedupe store; rely on oplog idempotency carefully |
| **Target shard unavailable mid-migration** | Replication lag metric; health checks | Migration stalls; cutover blocked | Pause replication; retry; possibly abort and continue serving from source | Multi-AZ replica sets; backpressure; circuit breakers |
| **Source shard overload during bulk export** | Increased latency, CPU, disk I/O | Violates “no performance impact” | Throttle export; switch to CDC-only approach | Use CDC derived from oplog export (📄 Stripe’s rationale); rate limits per shard |
| **Metadata staleness in proxies** | Increased `version token` rejections; route mismatch metrics | Brief elevated retries; tail latency spike | Proxies refresh metadata; exponential backoff | Fast metadata cache invalidation; prefetch before switch |
| **Version token bump succeeds but metadata update fails** | Coordinator step failure; alarms | Proxies keep routing to source and get rejected | Roll back token bump (if supported) or complete metadata update; temporary error rate | Make metadata update atomic with token bump via two-phase commit pattern |
| **Replica set failover during cutover** | Election + connection errors | Extends brief write block beyond retry budget | Coordinator retries, re-evaluates replication lag, possibly aborts | Schedule cutovers away from maintenance; keep cutover under seconds (📄 goal) |
| **Rollback scenario in underlying replica set** | Replica-set rollback logs/metrics | Could invalidate CDC correctness assumptions | Rewind replication checkpoints; re-validate snapshot | Prefer stronger durability settings where needed; alert on rollbacks and design CDC/replay to handle them |

Operational notes (🧠):
- Treat migrations as production changes:
  - Canary a small chunk first.
  - Monitor: replication lag, proxy rejection rate, tail latency, correctness checker diffs, shard CPU/disk.
- Keep an “abort + revert” playbook:
  - Stripe’s bidirectional replication (📄) exists largely to support safe revert.

## 9. Critical evaluation

- **Strengths**
  - 📄 **Clear separation of long-running work vs short critical cutover**; cutover fits into retry budgets.
  - 📄 **Source performance protection** via CDC/oplog export rather than direct reads.
  - 📄 **Revert capability** via bidirectional replication + loop prevention.
  - 🧠 **Strong correctness story**: snapshot at \(T\) + ordered mutation replay + explicit routing gate.

- **Weaknesses / hidden assumptions**
  - 🧠 **CDC must be lossless and ordered enough** for replay semantics. Kafka partitions, retries, and compaction can complicate this if not designed carefully.
  - 🧠 **Filtering “only this chunk” from oplog** is non-trivial and can be expensive without careful indexing or precomputation.
  - 🧠 **Version token semantics require careful definition** (per-chunk? per-collection? per-shard?) to avoid unnecessary blocking.
  - 🧠 Correctness checks via snapshots can be expensive; doing them at scale requires careful cost management (incremental checks, sampling, caching).

- **Potential improvements (hypothetical)**
  - 💭 Use Merkle-tree checks to speed up diff localization.
  - 💭 Adaptive throttling: tune import/replication rates based on live shard headroom.
  - 💭 Proactive “heat management” (Stripe says they are prototyping this) to reduce emergency migrations.

## 10. Interview angle (Staff / Principal)

### How to present this design in an interview

- **Start with the requirements** (availability under five-nines, correctness, no source impact, massive parallelism).
- **State the core trick**: define a time boundary \(T\), copy snapshot, replay oplog mutations after \(T\), then do a fast, retry-friendly cutover using version tokens.
- **Emphasize operational safety**: correctness checks, reversible cutover, metrics, and throttling.

### Follow-up questions with model answers

- **Q: Why is a time \(T\) snapshot + oplog replay sufficient for correctness?**  
  - **A (🧠):** Because it partitions history. The snapshot captures a consistent state up to \(T\). The oplog-derived stream contains all mutations after \(T\) (assuming CDC is lossless). Applying those mutations in order yields the same final state, as long as replay is ordered enough and mutations are safe to reapply.

- **Q: Why do you need version tokens? Can’t you just update routing metadata?**  
  - **A (🧠):** Routing metadata propagation is not instantaneous. Without gating, some proxies will keep sending writes to the old shard after the flip, creating divergence. Versioned gating forces old routes to fail fast and pushes clients onto the new route via retries.

- **Q: What’s the hardest production failure mode here?**  
  - **A (🧠):** CDC gaps or mis-ordering. If you miss or reorder mutations, the target diverges silently. You need strong end-to-end checks (snapshot comparison) and robust checkpointing/dedup.

- **Q: Why bidirectional replication?**  
  - **A (📄):** Stripe wanted the flexibility to revert traffic to the source if issues arise after cutover. Bidirectional replication keeps both sides converged, as long as cycles are prevented.

### Common mistakes

- **Ignoring caching**: assuming metadata flips are instantly respected by all routers/proxies.
- **Underestimating idempotency**: replay pipelines must tolerate duplicates and partial failures.
- **Skipping correctness checks**: “it probably copied right” is not acceptable for financial data.
- **Overloading shards**: running bulk import at full speed without admission control can cause outages.

## 11. Key insights & reusable patterns

- **Pattern: snapshot + log replay** (bulk copy + CDC) to migrate state online with a clear correctness boundary.
- **Pattern: fast cutover with retry budget**: keep the “stop-the-world” window below a few seconds.
- **Pattern: versioned routing**: route changes are made safe by explicit version/token gating, not by hoping caches refresh fast enough.
- **Pattern: reversible migrations**: design for rollback (bidirectional replication, cleanup last).

## 12. Common misconceptions

- **“Zero downtime means no failed requests.”**  
  - 🧠 In practice, you often allow a brief window of request failures that succeed on retries within the application’s retry budget. Stripe explicitly relies on retries during a sub-2s cutover.

- **“Oplog replay is automatically exactly-once.”**  
  - 🧠 Oplog ops are designed to be idempotent, but your delivery pipeline can duplicate or reorder events; you still need robust checkpointing and dedup semantics.

- **“Bulk copy is the hard part; cutover is easy.”**  
  - 🧠 Usually the opposite. Bulk copy can be slow but is straightforward; cutover is where correctness is most fragile.

## 13. Revision cheat sheet

- **Chunk migration in 6 steps (📄)**: register → bulk import snapshot at \(T\) → async replicate mutations after \(T\) (CDC/oplog) → correctness check → traffic switch with version tokens (brief rejection + retry) → deregister + drop old data.
- **Oplog facts (📄)**:
  - Stored in `local.oplog.rs`, capped, rolling record of data-mutating ops.
  - Used for replication; many ops are safe to replay; retention defines the “oplog window.”
- **Five nines budget (🧠)**: ~**5.26 min/year** downtime.
- **Cutover safety (🧠)**: versioned gating prevents split-brain writes across old/new routes.

## 14. Self-test questions

<details><summary>Answer</summary>

**Q1: Why does the migration protocol need both a bulk snapshot and async replication?**  
Because the snapshot copies a consistent point-in-time state efficiently, but it cannot capture writes that happen while copying; async replication replays those post-\(T\) mutations so the target converges.

</details>

<details><summary>Answer</summary>

**Q2: What could go wrong if you flip routing metadata without version tokens?**  
Some proxies keep using cached routes and send writes to the old shard after the flip, while others write to the new shard. You get divergence and potentially lost updates depending on which shard becomes authoritative.

</details>

<details><summary>Answer</summary>

**Q3: What MongoDB oplog properties make it suitable as a replication input?**  
It records all data-mutating operations in order, is used by replica set replication, and is designed to support replay-based replication (so consumers can catch up and reapply changes when needed).

</details>

<details><summary>Answer</summary>

**Q4: Why does Stripe export oplog to Kafka/S3 instead of reading from the source shard during migration?**  
📄 Stripe states this avoids consuming read throughput on the source shard (protecting user query performance) and avoids being constrained by the shard’s oplog size by using CDC archives.

</details>

<details><summary>Answer</summary>

**Q5: Compute the yearly downtime budget for 99.999% uptime.**  
\(525{,}600 \text{ min/year} \times 0.00001 = 5.256 \text{ min/year}\) ≈ 5m 15s.

</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
| --- | --- | --- |
| Intro, scale + reliability | 2023, $1T TPV and 99.999% uptime | 📰 retelling, §6.1 |
| DocDB background | DocDB is built as an extension of MongoDB Community | 📰 retelling, §5.1 |
| Fleet scale | 5M+ QPS, 10k+ query shapes, petabytes, 5k+ collections, 2k+ shards | 📰 retelling, TL;DR |
| Why MongoDB (2011) | Productivity and document model, Atlas didn’t exist | 📰 retelling |
| Proxies | Go proxy servers route/merge and enforce reliability/scaling/admission/access control | 📰 retelling, §5.1 |
| Sharding and chunks | Collections split across shards, chunks mapped by metadata service | 📰 retelling, §5.2, §1.1 |
| Logical vs physical DBs | Logical DB contains collections, physical DBs are the underlying shards | 📰 retelling, Keywords table |
| Replica sets | Each shard is a replica set with automated failover | 📰 retelling, §1.2 |
| DMP motivation | Built to move data online for scaling, later generalized | 📰 retelling, §2 |
| Requirements | Consistency/completeness, seconds-long key phase, massive parallelism, no source perf impact | §2, §8 |
| DMP architecture | Proxies + metadata + shards, plus migration coordinator/services | §3 diagram, §5.1–§5.3 |
| Step 1 | Register intent in metadata and build indexes on target | 📰 retelling, §4, §5.4 |
| Step 2 | Bulk import uses snapshot at time \(T\) | 📰 retelling, §4, §5.5, §1.3 |
| Step 2 result | Sorting inserts by common index attributes improved throughput by 10× | 📰 retelling, TL;DR, §5.5, §6.2, §1.5 |
| Step 3 | Async replication replays post-\(T\) mutations from CDC | 📰 retelling, §4, §5.6, §1.4 |
| CDC pipeline | Export oplog to Kafka and archive to object storage | 📰 retelling, §3 diagram, §5.6 |
| CDC rationale | Avoid consuming source read throughput and avoid oplog-size limits via archives | 📰 retelling, §5.6, §6.3 |
| Bidirectional replication | Replicate both directions, tag writes to avoid loops, enables revert | 📰 retelling, §5.7, §9 |
| Correctness checks | Compare point-in-time snapshots without impacting shard throughput | 📰 retelling, §5.8, §8 |
| Step 5 mechanism | Proxies attach version token; shard rejects stale token (patched MongoDB) | 📰 retelling, §5.9, §1.6 |
| Traffic switch | Bump token on source, wait catch-up, update routing+token, retries succeed | 📰 retelling, §4 sequence, §5.9 |
| Cutover latency | Entire protocol takes <2 seconds | 📰 retelling, §5.9, §6.1 |
| Step 6 | Deregister and drop chunk data on source | 📰 retelling, §5.10 |
| Elastic operations | Split shards during surges, consolidate during low traffic | 📰 retelling, §6.4 |
| 2023 bin packing | 1.5 PB moved, reduced shards by ~three quarters | 📰 retelling, §6.4, §9 |
| Fleet upgrades | Fork-lift major version upgrade by moving data | 📰 retelling, §2, §7 |
| Future work | Heat management and shard autoscaling | 📰 retelling, §9 |

## References

- Stripe: [How Stripe’s document databases supported 99.999% uptime with zero-downtime data migrations](https://stripe.dev/blog/how-stripes-document-databases-supported-99.999-uptime-with-zero-downtime-data-migrations)
