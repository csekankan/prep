# Herding elephants (sharding Postgres at Notion) — Explained
> **Source:** [Herding elephants: Lessons learned from sharding Postgres at Notion](https://www.notion.com/blog/sharding-postgres-at-notion) · Notion · Oct 6, 2021
> **Concept:** 05-databases-storage-and-caching
> **Related sources used:** [PostgreSQL docs: Routine Vacuuming](https://www.postgresql.org/docs/current/routine-vacuuming.html), [PostgreSQL docs: Logical Replication](https://www.postgresql.org/docs/current/logical-replication.html)
> **Access notes:** Source was accessible via WebFetch.
> **Reading time:** ~55 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: Notion ran on a single PostgreSQL database (“the Postgres monolith”) for about five years while the product grew by **four orders of magnitude**. By mid‑2020, usage had climbed to “billions of new blocks, files, and spaces”, and the monolith was showing classic signs of strain: **database CPU spikes**, and even “catalog‑only migrations” (schema changes that don’t rewrite user tables) became risky.

📄 From the source: The “when should we shard?” question forced a tradeoff. Sharding too early is infamous for adding operational burden and constraining product evolution. But waiting too long means you’re attempting major surgery on a patient who is already unstable.

📄 From the source: Notion’s inflection point came from **Postgres VACUUM stalling**. VACUUM reclaims space from “dead tuples” (old row versions left behind by updates/deletes). At first, “disk capacity can be increased”, but the scary part was **transaction ID (TXID) wraparound**: if old row versions aren’t vacuumed/frozen, Postgres can reach a safety limit and **stop processing writes** to prevent corruption. Notion viewed that as an “existential threat” and prioritized sharding.

📄 From the source: They chose **application‑level sharding**: the application decides where a request’s data lives and routes queries to that shard. They considered packaged clustering solutions like **Citus** (Postgres) and **Vitess** (MySQL), plus more drastic alternatives (DynamoDB; running Postgres on NVMe‑heavy bare metal), but they wanted control over distribution and didn’t want opaque clustering logic.

📄 From the source: Application‑level sharding required three big decisions:

- **What data to shard?** Notion’s central table is `block`, which stores trees of user content. A single large enterprise workspace can produce more load than many small workspaces. They wanted to shard only what was necessary while keeping related data colocated.
- **How to partition?** Partition keys should distribute data evenly; cross‑shard joins are expensive; transactions usually only hold within a single database.
- **How many shards and how to map them to hardware?** You need a plan that hits performance, reliability, and cost goals.

📄 From the source: Decision #1 was to shard **all tables transitively related to `block` via foreign keys**. The reason is transactional consistency: if blocks live on one shard and their comments live elsewhere, deleting a block and updating/removing comments can’t be done atomically across two databases; partial failure could create inconsistencies.

📄 From the source: Decision #2 was to partition by **workspace ID** (Notion sometimes calls this `space_id`). Every workspace is assigned a **UUID**, so they partition the UUID space into uniform buckets. Because every block belongs to exactly one workspace, and most user operations stay within one workspace, this avoided most cross‑shard joins.

📄 From the source: Decision #3 was capacity planning, with constraints:

- They needed at least **60K total IOPS** to meet existing demand (with room to scale).
- To “keep Postgres humming” and preserve RDS replication guarantees, they targeted **≤ 500 GB per table** and **≤ 10 TB per physical database**.
- More instances increase operational cost, but improve robustness.
- They wanted cost to scale roughly linearly, and to scale compute vs disk separately.

📄 From the source: Their final design was **480 logical shards** distributed across **32 physical databases**.

- One physical database (32 total) contains **15 logical shards**.
- Each logical shard is represented as a **Postgres schema** (so: 480 schemas total).
- Inside each schema they created a copy of each sharded table: `schema001.block`, `schema001.space`, `schema001.collection`, etc.

📄 From the source: They intentionally picked **480** (not a power of two) because it has many factors. That gives flexibility to add/remove physical hosts while keeping shards evenly distributed (e.g., 32 → 40 → 48 hosts).

📄 From the source: They also chose **separate tables per logical shard** (`schema001.block`, `schema002.block`, …) rather than using native Postgres partitioning with one parent table plus partitions. Their reason: native partitioning adds an extra routing layer (the database still has to route a partition), while they wanted a single source of truth in the application that maps `workspace_id → shard`.

📄 From the source: Then came migration. Their generic framework:

1. **Double‑write**: apply all new writes to both monolith and shards.
2. **Backfill**: copy old data to shards.
3. **Verification**: validate shard data matches monolith.
4. **Switch‑over**: move reads (and then the primary writes) to shards, typically incrementally.

📄 From the source: For double‑writes they considered:

- Writing to both databases directly (rejected as “too flaky” if either write fails).
- Postgres **logical replication** (publish/subscribe). It had limited ability to transform data, and it struggled during the initial snapshot step under their write volume.
- An **audit log + catch‑up script** (chosen). They logged writes to an audit table, then a catch‑up process replayed them into the sharded databases (with whatever transformations/backfills were needed).

📄 From the source: They also built a **reverse** audit log + script so they could revert from shards back to the monolith if needed (contingency plan).

📄 From the source: Backfilling used a large instance (**`m5.24xlarge` with 96 CPUs**) and took about **three days** in production. Their backfill compared record versions before writing, so that if a record had been updated more recently via the catch‑up stream, the backfill would skip it. That “commutative” property let catch‑up and backfill run in any order and still converge.

📄 From the source: Verification had two layers:

- A **verification script** that checked a contiguous range of UUIDs and compared monolith vs shard records. Full scans were too expensive, so they used **random sampling** of UUIDs and then verified adjacent ranges.
- **“Dark reads”**: a flag to read from both monolith and shards for live requests, compare results, throw away the shard result, and log discrepancies. This increased API latency but gave confidence before the cutover.

📄 From the source: A “human process” lesson: the migration and verification logic were implemented by different people to reduce the chance of correlated bugs (the same mistaken assumption baked into both).

📄 From the source: The switchover required **~5 minutes of scheduled downtime**. Afterward, users noticed the product was faster.

📄 From the source: In hindsight, Notion lists three difficult lessons:

- **Shard earlier.** They waited until the monolith was heavily strained. That forced them to avoid additional load from “nice to have” migrations. For example, their partition key column (workspace/`space_id`) was not populated everywhere in the monolith, and backfilling it would have increased load. Instead they backfilled `space_id` **on the fly during sharded writes** and implemented a custom catch‑up script.
- **Aim for zero‑downtime.** In the final cutover, the bottleneck was double‑write throughput: after taking the server down, they had to let the catch‑up script finish. With additional optimization (they speculate “another week”), they might have reduced catch‑up to **<30 seconds**, enabling a hot swap at the load balancer.
- **Use a combined primary key.** After sharding, each row effectively had a composite identity: `id` (old primary key) plus `space_id` (partition key). Since they were scanning anyway, they could have introduced a single combined key column, avoiding passing `space_id` throughout the app.

📄 From the source: Net: sharding was a success. It made Notion “tangibly faster” and reduced existential database risk, at the cost of new distributed‑systems constraints.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| PostgreSQL (Postgres) | A relational database with MVCC, vacuuming, and rich SQL features. Notion ran a single Postgres “monolith” and then split it into many Postgres databases. |
| Monolith database | One physical database that contains essentially all tables and tenants. Easy joins/transactions; eventually hits CPU/IO/storage limits and operational risk. |
| Sharding | Horizontally splitting data across multiple databases/hosts. Each shard holds a subset of rows (typically by a partition key). |
| Application-level sharding | The application computes “which shard?” and sends queries to that database, rather than relying on a database cluster/router product to do it. |
| Physical database | A concrete Postgres instance (e.g., an RDS instance) with its own storage and WAL. Notion used 32 physical databases. |
| Logical shard | A logical bucket of tenant/data assignments. Notion used 480 logical shards and placed 15 on each physical database. |
| Schema (Postgres schema) | A namespace inside a database used to group tables, types, etc. Notion used one schema per logical shard (e.g., `schema123`). |
| Table-per-shard | Design where each shard has its own set of tables (e.g., `schema123.block`). Helps strict routing; increases schema/table count. |
| Native partitioning | Postgres feature where one “parent” table routes to many partitions based on a key. Notion chose not to use this for sharded tables. |
| Partition key | Attribute used to decide shard placement. Notion used workspace ID (a UUID) as the partition key. |
| Workspace / `space_id` | A tenant boundary in Notion. Each block belongs to exactly one workspace. Used as the sharding key. |
| UUID | 128-bit identifier with a large uniform space. Notion bucketed UUID space into shards. |
| Locality | Keeping related rows physically close (same shard) so joins/transactions are local and cheap. |
| Distributed join | Join across databases. Usually slow, complex, and often avoided in sharded architectures. |
| Transactionality | “All-or-nothing” guarantees for a group of writes. Typically limited to a single database instance in sharded designs. |
| Foreign key relationship | A reference from one table to another (e.g., comment → discussion → block). Used to decide which tables to shard together. |
| MVCC | Multiversion concurrency control. Postgres keeps old row versions so readers don’t block writers. Leads to “dead tuples” that need vacuuming. |
| Tuple | A row stored in Postgres’ heap file. Updates create new tuple versions. |
| Dead tuple | An old tuple version that is no longer visible to any transaction. Vacuum reclaims/reuses its space. |
| `VACUUM` | Postgres maintenance that cleans dead tuples, updates visibility map, and prevents TXID wraparound. |
| Autovacuum | Background vacuuming daemon that triggers vacuums based on table activity and wraparound risk. |
| TXID / XID | Transaction ID used by Postgres to order transactions for MVCC visibility checks. 32-bit counter that can wrap. |
| TXID wraparound | When the XID counter cycles; if old tuples aren’t “frozen”, visibility rules break. Postgres will stop writes before that. |
| Freezing | Marking very old tuples as “always visible” (conceptually setting their XID to `FrozenTransactionId`) so wraparound cannot invalidate them. |
| IOPS | I/O operations per second. Notion needed ~60K total IOPS for existing demand. |
| RDS | AWS managed relational database service. Notion references RDS constraints/replication guarantees in capacity planning. |
| Replication guarantees | Properties like durability and replica consistency within an RDS instance. Notion bounded DB size to keep replication healthy. |
| Double-write | During migration, write to both old and new systems so new system stays up to date while you backfill. |
| Audit log (migration) | A table/stream that records writes in order so a replayer can apply them to the target database safely. |
| Catch-up script | A process that reads the audit log and replays writes into the shard determined by the partition key. |
| Backfill | Bulk copying historical data from monolith to shards. Often parallelized. |
| Verification script | Program that compares monolith vs shard data to detect mismatches before cutover. |
| Dark read | Serving a request from the old system but also reading from the new system for comparison (and discarding the new result). |
| Scheduled downtime | A planned maintenance window where writes/reads may be paused to complete cutover safely. Notion used ~5 minutes. |
| Hot shard | A shard that receives disproportionate load due to skew (e.g., one large workspace). A risk of tenant-key sharding. |
| Composite key | Key made of multiple columns. Notion ended up with `id` + `space_id` as a composite identity for rows. |
| Directory-based partitioning | Alternative sharding design that uses a lookup table (directory) mapping entities to shards, enabling rebalancing. Mentioned as an alternative class in the blog footnotes. |
| Vitess | A database clustering/sharding system for MySQL. Considered as an off-the-shelf alternative. |
| Citus | A Postgres extension/system for distributed Postgres. Considered as an off-the-shelf alternative. |
| DynamoDB | AWS NoSQL database. Considered but deemed too risky for Notion’s use case. |
| NVMe | Fast local SSD storage. Considered via bare-metal instances for more throughput; rejected due to operational cost. |
| Load balancer hot-swap | Switching traffic between systems at the LB layer (ideally no downtime) if the new system is caught up. |

## TL;DR (5 bullets max)

- **Notion sharded because vacuum stalling risked TXID wraparound**, which can force Postgres into “no new writes” mode to avoid data loss.
- **They used application-level sharding by workspace UUID**, sharding `block` and every table transitively related to it to avoid cross-database inconsistencies.
- **Their architecture: 480 logical shards as schemas across 32 physical Postgres DBs** (15 schemas per DB), picked for factor-rich flexibility.
- **Migration strategy: audit-log-based double-write + catch-up, 3-day backfill, verification + dark reads**, then a ~5-minute cutover.
- **Lessons: shard earlier, design for near-zero-downtime, and choose keys/IDs that don’t force plumbing partition keys everywhere.**

## 1. Prerequisites — concepts you need first

### MVCC and why dead tuples exist
**What it is:** 🧠 Engineering knowledge: MVCC lets readers see a consistent snapshot without blocking writers; updates create new row versions rather than overwriting in place.
**Why it matters here:** 📄 From the source: Notion’s “VACUUM stalling” was the sharding trigger; MVCC is why VACUUM is mandatory.
**How it works (tiny example):** 🧠 Engineering knowledge: Row `balance=10` is updated to `balance=11`. Postgres writes a new tuple (new version), marks old version as dead once no active transaction can see it. VACUUM later reclaims the dead version’s space.

### TXID wraparound (what “existential threat” means)
**What it is:** 🧠 Engineering knowledge: Postgres XIDs are 32-bit; after ~4B transactions, numbers wrap. Old tuples can look “newer” than current transactions unless frozen.
**Why it matters here:** 📄 From the source: Notion feared TXID wraparound would stop writes and threaten product availability.
**How it works (tiny example):** 🧠 Engineering knowledge: Imagine a clock from 0..9 that wraps. If “current time=1”, then “9” might compare as “in the future” unless you treat very old times specially. Postgres “freezes” old tuples so they’re always “in the past”.

### Sharding vs partitioning (and why people mix them up)
**What it is:** 🧠 Engineering knowledge: “Sharding” usually means across databases/hosts; “partitioning” often means within one database. Both route rows by a key.
**Why it matters here:** 📄 From the source: Notion used both a physical fleet (sharding) and logical routing (schemas and key bucketing), and deliberately avoided native Postgres partitioning.
**How it works (tiny example):** 🧠 Engineering knowledge: If workspace UUID hashes to bucket 123, app routes to DB #8 and schema `schema123`. Native partitioning would add another in-DB routing step after that.

### Why distributed joins and distributed transactions hurt
**What it is:** 🧠 Engineering knowledge: Joins/transactions across databases require network round trips, coordination, and failure handling (2PC, sagas, or app retries).
**Why it matters here:** 📄 From the source: They chose workspace-locality and sharded all FK-related tables to keep most operations within one shard.
**How it works (tiny example):** 🧠 Engineering knowledge: Deleting a block and its comments across two DBs can “half succeed”. Keeping them colocated makes it a single ACID transaction.

### Double-write + backfill migration pattern
**What it is:** 🧠 Engineering knowledge: A safe migration pattern: start writing to both systems, backfill old data, verify, then switch reads.
**Why it matters here:** 📄 From the source: Their migration is structured exactly this way; the hardest parts were catch-up throughput and correctness verification.
**How it works (tiny example):** 🧠 Engineering knowledge: Write event `update block 42` goes to monolith + audit log; replayer applies it to shard. Meanwhile backfill copies older blocks; it checks a “version” to avoid overwriting newer changes.

### Logical replication (what it gives you, and what it doesn’t)
**What it is:** 📄 From the source + 🧠 Engineering knowledge: Postgres logical replication is publish/subscribe for table changes; it starts with an initial snapshot and then streams changes in order within a subscription.
**Why it matters here:** 📄 From the source: Notion found logical replication struggled with their write volume during initial snapshot and had limited flexibility for transformations.
**How it works (tiny example):** 🧠 Engineering knowledge: Publisher takes a consistent snapshot, copies rows to subscriber, then streams changes. It’s great for “copy these tables”, less great when you need to compute missing `space_id` on the fly while catching up.

## 2. The problem

### Context and requirements

📄 From the source: Notion stores user content as **blocks** organized in trees, with widely varying sizes. One large enterprise customer can dominate load.

The system had to satisfy:

- **Functional requirements**
  - Store and serve block trees and all related tables (spaces/workspaces, collections, discussions, comments, files, …).
  - Preserve correctness under concurrent edits (collaboration).
  - Support ongoing migrations while the product keeps growing.
- **Non-functional requirements**
  - **Reliability**: avoid existential failure modes like TXID wraparound.
  - **Performance**: keep p95 latency acceptable as data grows; avoid CPU spikes.
  - **Operational safety**: migrate without corrupting data; have a rollback plan.
  - **Cost scaling**: scale compute/storage “linearly-ish”, and independently where possible.

### Previous architecture and why it broke

📄 From the source: A single Postgres monolith worked through years of growth, but by mid‑2020 it hit soft limits:

- Autovacuum/VACUUM began **stalling**, meaning dead tuples and old XIDs weren’t being cleaned/frozen reliably.
- On-call engineers saw **CPU spikes**.
- Even “safe” migrations became risky because any extra load could push the system over.

### Why the new design was necessary

📄 From the source: TXID wraparound is the forcing function. At that point, “we’ll just scale vertically again” stops being a strategy: you can buy more disk, but you cannot buy your way out of operational safety mechanics that depend on keeping tables maintainable.

🧠 Engineering knowledge: Sharding doesn’t remove all Postgres limits, but it does:

- reduce per-table bloat pressure and vacuum work by splitting tables into smaller pieces,
- reduce “blast radius” (one shard’s issue doesn’t necessarily take down all tenants),
- give you a path to keep adding capacity without growing a single database forever.

## 3. The solution at a glance

```mermaid
flowchart TD
  A["Notion API servers"] -->|"compute shard from workspace UUID"| R["Shard router (in app code)"]
  R -->|"connect + query"| D1["Postgres DB #1 (physical)"]
  R -->|"connect + query"| D2["Postgres DB #2 (physical)"]
  R -->|"..."| DX["Postgres DB #32 (physical)"]

  subgraph D1["One physical DB"]
    S01["schema001 (logical shard)"]
    S02["schema002 (logical shard)"]
    S15["schema015 (logical shard)"]
  end

  subgraph S01["One logical shard schema"]
    B["block table"]
    C["collection table"]
    SP["space table"]
    DI["discussion table"]
    CO["comment table"]
  end

  A -->|"writes"| M["Monolith (during migration)"]
  M -->|"append"| L["Audit log table"]
  L -->|"replay"| R
```

📄 From the source: Notion moved from one Postgres monolith to **32 Postgres databases**. Each physical database hosts **15 logical shards**, implemented as **schemas**. The app routes by workspace UUID to one logical shard, and therefore to one physical database and one schema. Migration used **audit-log-based double-write**, a **multi-day backfill**, then **verification + dark reads**, then cutover.

## 4. How it works — step by step

We’ll use one running example throughout: a workspace with ID

💭 Assumption / hypothetical: `space_id = 8b2a4c2a-7aa2-4e4f-9b5c-7b0d0b9d2e1a` (UUID).

This workspace has a page tree (blocks):

💭 Assumption / hypothetical:

- Page “Roadmap” (`block_id=200`)
  - Heading “Q4” (`block_id=201`)
  - Bullet “Ship sharding” (`block_id=202`)

And it has one discussion thread on “Ship sharding” (`discussion_id=900`) with two comments (`comment_id=901, 902`).

### 4.1 Compute the shard for a request

📄 From the source: Notion partitions by workspace UUID. A simple approach is to bucket UUID space into 480 ranges (or hash into 0..479).

💭 Assumption / hypothetical: Use a stable hash:

- `logical_shard = hash(space_id) mod 480`
- `physical_db = logical_shard / 15` (integer division, since 15 shards per physical DB)
- `schema = schemaNNN` where `NNN = logical_shard + 1` padded

Example:

- `hash(space_id) mod 480 = 123`
- physical DB index \(= \lfloor 123/15 \rfloor = 8\)
- schema name: `schema124` (1-indexed display)

Now every query for that workspace is scoped to:

- physical DB #9 (if you label them 1..32),
- schema `schema124`,
- tables like `schema124.block`, `schema124.comment`, etc.

### 4.2 Normal read path after cutover

1. Client requests blocks for “Roadmap” in workspace `space_id`.
2. API server computes logical shard from `space_id`.
3. API server gets a connection to the correct physical DB.
4. API server runs SQL against the shard schema (schema-qualified table names).
5. Response returns.

### 4.3 Normal write path after cutover

1. Client updates block 202’s text.
2. API server routes by `space_id` to the correct shard.
3. API server writes to `schema124.block` (and any other sharded tables touched) inside a single local transaction.

### 4.4 Migration write path (audit-log double-write)

During migration, Notion avoided “write to both DBs inline” because any partial failure could diverge the two.

Instead:

1. App writes to monolith (the source of truth at the time).
2. App appends a row to an audit log with the mutation.
3. Catch-up worker reads audit log in order and applies the mutation to the shard (possibly computing/filling `space_id`).

```mermaid
sequenceDiagram
  participant Client as Client
  participant API as Notion API
  participant Mono as Postgres monolith
  participant Audit as Audit log table
  participant Worker as Catch-up worker
  participant Shard as Sharded Postgres DB

  Client->>API: Update block 202 (space_id, block_id, new text)
  API->>Mono: BEGIN, UPDATE block, COMMIT
  API->>Audit: INSERT audit_event(op, table, pk, payload, ts)
  Worker->>Audit: Poll new audit events
  Worker->>Shard: Route by space_id, apply mutation
```

📄 From the source: Notion also built a reverse audit log path to roll back to the monolith if needed.

## 5. Deep dive — internals

### 5.1 Why VACUUM stalling is a “hard” limit (not just “add disk”)

In simple terms: **Postgres doesn’t overwrite rows on update; it accumulates dead versions, and VACUUM must clean them up**. If vacuum can’t keep up, performance degrades and eventually TXID wraparound protection can block writes.

📄 From the source: Notion’s shard decision was driven by VACUUM stalling and TXID wraparound risk.

🧠 Engineering knowledge (with a tiny worked example):

Suppose table `block` has one row:

| tuple version | block_id | text | inserted_by_xid |
|---|---:|---|---:|
| v1 | 202 | "Ship sharding" | 100 |

Then you edit it twice:

- Tx 200 updates text → v2 (old v1 becomes dead eventually)
- Tx 300 updates text → v3 (old v2 becomes dead eventually)

Now the heap stores v1, v2, v3, but only v3 is visible to new readers. VACUUM:

- removes dead versions’ index entries,
- marks space as reusable,
- and (critically) freezes very old tuples so they remain visible across TXID wraparound.

📄 From related source (Postgres docs): VACUUM exists to reclaim space, update planner stats, update the visibility map, and **protect against transaction ID wraparound**. It explains why wraparound can cause catastrophic visibility bugs, and why Postgres will force anti-wraparound vacuums and eventually refuse to assign new XIDs if ignored.

Connection to sharding:

- With one enormous `block` table, vacuum has more work and higher risk of falling behind.
- With many smaller `block` tables spread across shards, each vacuum unit is smaller and can be scheduled/parallelized across hosts.

### 5.2 Picking what to shard: “transitively related to block”

In simple terms: **Shard a whole “consistency island” together**. If two rows must be updated atomically for correctness, they should live on the same shard.

📄 From the source: Notion sharded all tables reachable from `block` via foreign-key-like relationships. They explicitly call out the failure mode where block deletion succeeds but comment cleanup fails if comments are in another database.

🧠 Engineering knowledge: This is the core sharding tradeoff:

- **Shard fewer tables**: you keep more global tables in one place (simpler), but you risk cross-shard writes and partial failure.
- **Shard more tables**: you preserve transaction boundaries and locality, but you copy more schema across shards and increase operational work (migrations, indexes, constraints) across many tables.

Concrete worked example (why “transitive” matters):

💭 Assumption / hypothetical schema chain:

- `block(block_id PK, space_id, parent_block_id, ...)`
- `discussion(discussion_id PK, block_id FK, space_id, ...)`
- `comment(comment_id PK, discussion_id FK, space_id, ...)`

If `block` is sharded but `comment` isn’t, then deleting a page:

1. Delete blocks in shard DB.
2. Delete comments in central DB.

If step (1) succeeds and step (2) fails, your UI could show orphaned comments or leak data. Sharding the whole chain by `space_id` keeps it in one DB transaction on one shard.

### 5.3 Partition key choice: workspace UUID (and what it buys you)

In simple terms: **Pick a key that matches how users access data**. Notion users mostly operate within one workspace at a time, so routing by workspace keeps most queries local.

📄 From the source: Notion partitions by workspace ID (UUID). They bucket the UUID space into uniform buckets.

What it buys you:

- **Locality for common reads**: lists of pages, page content, comments, permissions are typically within one workspace.
- **Locality for writes**: edits usually affect one workspace.
- **Operational clarity**: one workspace belongs to exactly one shard, simplifying debugging and ownership.

What it costs you (you need to plan for it):

- **Hot shard risk**: 📄 From the source: one enterprise workspace can generate disproportionate load.
- **Cross-workspace features**: anything “global search across all workspaces” becomes cross-shard fanout unless you build an index/aggregator.

Worked example: which operations stay single-shard?

💭 Assumption / hypothetical:

| Product operation | Natural key | Shards touched | Example SQL shape |
|---|---|---:|---|
| Load a page | `space_id` | 1 | `SELECT * FROM schema124.block WHERE block_id IN (...)` |
| Add a comment | `space_id` | 1 | `INSERT INTO schema124.comment (...) VALUES (...)` |
| List all pages in workspace | `space_id` | 1 | `SELECT ... FROM schema124.block WHERE space_id = $1` |
| Global “admin report” across all workspaces | none | 32+ | fan-out query + merge results |
| Global search across all workspaces | none | 32+ | build separate index service, or fan-out |

### 5.4 “480 logical shards across 32 physical DBs”: why that shape matters

In simple terms: **They separated “how many buckets of data” (logical shards) from “how many machines” (physical DBs)** so they can rebalance later without changing the shard key.

📄 From the source: 480 logical shards, 32 physical DBs, 15 logical shards per DB, schemas as the boundary.

Why 480 (factor-rich numbers):

📄 From the source: 480 has many divisors (2, 3, 4, 5, 6, 8, 10, 12, 15, 16, 20, 24, 30, 32, 40, 48, 60, 80, 96, 120, 160, 240), enabling incremental scaling (32→40→48…).

🧠 Engineering knowledge: This is a pragmatic rebalancing trick. If you keep the *number of logical shards fixed*, you can:

- move logical shards between physical DBs during maintenance (resharding),
- add new physical DBs and redistribute shards,
- keep the routing key function stable (hash mod 480 stays constant).

Visual intuition (logical buckets grouped onto physical hosts):

```mermaid
flowchart LR
  subgraph P1["Physical DB #1"]
    L0["Logical shards 0..14"]
  end
  subgraph P2["Physical DB #2"]
    L1["Logical shards 15..29"]
  end
  subgraph P9["Physical DB #9"]
    L8["Logical shards 120..134"]
  end
  subgraph P32["Physical DB #32"]
    L31["Logical shards 465..479"]
  end

  W["Workspace UUID"] --> H["hash(UUID) mod 480 = logical shard"]
  H -->|"group by /15"| Psel["choose physical DB"]
  Psel -->|"schemaNNN"| Q["query schemaNNN.tables"]
```

### 5.5 “Schema per shard” vs “database per shard” vs “table partitioning”

In simple terms: **Schema-per-shard is a middle ground**: you get many logical shards without creating hundreds of Postgres clusters.

Options:

| Approach | What it looks like | Pros | Cons |
|---|---|---|---|
| DB-per-shard | 480 separate Postgres clusters | Isolation, independent tuning, blast radius small | Operationally heavy (backups, failover, monitoring, connection pools) |
| Schema-per-shard (Notion) | 32 Postgres clusters, each with 15 schemas, each schema with sharded tables | Fewer clusters to run, still many logical buckets | Many tables; migrations/index changes must be rolled out carefully |
| Native partitioning | 32 clusters; each sharded table is a partitioned parent with 15 partitions | Built-in pruning/routing, fewer “duplicate tables” | Adds DB-level routing logic; planner/stats complexity; still many partitions |

📄 From the source: Notion chose schema-per-shard with separate tables, to keep a single routing source of truth in the application and avoid an extra routing step.

🧠 Engineering knowledge (important nuance): Even with separate tables, you still need to deal with:

- many identical indexes (write amplification during migrations),
- many connections/pools (32 DBs),
- schema/migration rollout complexity across many tables.

### 5.6 Routing implementation (what app-level sharding usually requires)

In simple terms: **Every code path that touches sharded tables must carry a shard key and choose the right connection + schema**.

📄 From the source: Notion’s lesson “introduce a combined primary key” reveals a common tax: you end up threading `space_id` everywhere so you can route.

💭 Assumption / hypothetical: A routing function might look like:

```ts
type ShardTarget = { host: string; db: string; schema: string };

function shardForSpaceId(spaceId: string): ShardTarget {
  const logical = stableHash(spaceId) % 480;      // 0..479
  const physical = Math.floor(logical / 15);     // 0..31
  const schema = `schema${String(logical + 1).padStart(3, "0")}`;
  return CONFIG.physicalDbs[physical].withSchema(schema);
}
```

Operational requirements this implies:

- **A single source of truth** for the mapping (config/service discovery).
- **Connection pooling** per physical DB (you cannot open a new TCP connection per request).
- **Guardrails**: if a request lacks `space_id`, you either fetch it via a directory lookup, or you fail fast.

### 5.7 Migration strategy: audit log + catch-up vs logical replication

In simple terms: **Logical replication is great when “copy tables as-is” is enough. Audit-log replay is better when you must transform, enrich, or re-key writes during migration.**

📄 From the source: Notion chose an audit log because logical replication struggled with `block` write volume during the initial snapshot, and because they needed flexibility (e.g., populating `space_id` on the fly).

📄 From related source (Postgres docs): Logical replication uses publications/subscriptions. It starts by copying a snapshot of table data to the subscriber, then streams changes. The subscriber applies changes in order, giving transactional consistency within a subscription.

What audit-log replay buys you:

- **Transformations**: enrich payloads, compute missing shard keys.
- **Retry & idempotency control**: design your own at-least-once or exactly-once behavior.
- **Explicit rollback path**: Notion built a reverse replay script.

What it costs:

- you must build, test, and operate a custom replication pipeline,
- you must ensure ordering guarantees are “good enough” for your workload,
- you must handle failure modes (stuck replayer, audit table growth, replay skew).

Worked example: “on-the-fly backfill of missing `space_id`”

📄 From the source: The partition key column wasn’t fully populated in the monolith. Instead of running a heavy migration to backfill it, they computed/backfilled it while writing to shards and in catch-up.

💭 Assumption / hypothetical approach:

- Audit log event contains `block_id` and “new text”.
- Catch-up script needs `space_id` to route.
- It does a lookup (maybe in monolith) to find the block’s workspace, then routes.

This is exactly the kind of logic logical replication can’t easily express: it replicates row changes, but it doesn’t naturally do “lookup + derived columns + route to different DB based on derived key”.

### 5.8 Backfill: converge safely with version checks

In simple terms: **Backfill copies old rows, but must not overwrite newer edits that arrived via the write stream.** The fix is “compare versions; skip if target is newer”.

📄 From the source: Notion’s backfill took ~3 days on a 96‑CPU instance. They explicitly say backfills should compare record versions before writing, and that catch-up + backfill can run in any order and still converge.

🧠 Engineering knowledge: The “version” can be:

- an `updated_at` timestamp,
- a monotonically increasing revision,
- a transaction log position,
- or a content hash plus timestamp.

Tiny worked example:

- Backfill reads block 202 with `updated_at = 10:00`.
- Catch-up already applied an edit making `updated_at = 10:05` on the shard.
- Backfill compares and skips (does not overwrite 10:05 with 10:00).

This is the same convergence principle behind many CDC (change data capture) systems.

### 5.9 Verification: why “dark reads” are so effective

In simple terms: **Dark reads turn real production traffic into a correctness test suite**.

📄 From the source: Notion used a verification script with random sampling (plus adjacent UUID ranges), and dark reads that compared monolith vs shard results while returning the monolith answer. They note it increased latency but boosted confidence.

🧠 Engineering knowledge: Dark reads catch:

- query differences (different index usage can surface missing rows),
- serialization/ordering issues,
- application routing bugs (wrong shard),
- schema drift (a column default differs, etc.).

An important implementation detail:

💭 Assumption / hypothetical: You should define what “equal” means.

- For unordered lists, compare sets (or sort).
- For floating point values, compare within tolerance.
- For timestamps, normalize timezone/precision.
- For derived fields, compare canonical representations.

Concrete dark-read flow:

```mermaid
sequenceDiagram
  participant API as API server
  participant Mono as Monolith DB
  participant Shard as Sharded DB
  participant Log as Mismatch log

  API->>Mono: Read blocks/comments for space_id
  API->>Shard: Read blocks/comments for space_id
  API->>API: Canonicalize + compare results
  alt mismatch
    API->>Log: Emit diff + request context
  else match
    API->>Log: Emit success sample (optional)
  end
  API-->>API: Return monolith response
```

Tiny worked example (why canonicalization matters):

💭 Assumption / hypothetical:

- Monolith returns comments list `[902, 901]` (unspecified ordering).
- Shard returns `[901, 902]`.

If you compare arrays directly, you’ll log a false mismatch. If you sort (or compare as a set), you treat them as equal.

### 5.10 Why “different people wrote migration vs verification” matters

In simple terms: **If the same person makes the same wrong assumption in both the copier and the checker, you can “prove” a broken migration is correct.**

📄 From the source: Notion separated authorship for that reason.

🧠 Engineering knowledge: In high-stakes migrations, you want “independent implementations”:

- independent checks (two ways to compute expected results),
- cross-validation via queries at different abstraction levels (raw rows vs API responses),
- canaries on a small shard subset before full cutover.

Worked example: correlated bug that hides itself

💭 Assumption / hypothetical:

| Component | Bug | Result |
|---|---|---|
| Migrator | Copies only “non-archived” blocks, accidentally drops archived rows | Shard is missing archived content |
| Verifier (if written with same assumption) | Also queries “non-archived” blocks only | Verifier reports “match”, missing data goes unnoticed |
| Verifier (independent) | Counts raw rows by primary key range, regardless of archived flag | Detects missing archived rows immediately |

## 6. Scaling & performance math

### 6.1 What 480 logical shards means for “average shard size”

📄 From the source: Constraints were **≤ 500 GB per table** and **≤ 10 TB per physical DB**.

💭 Assumption / hypothetical: If `block` data totals 150 TB, then with 480 logical shards the average per-shard `block` footprint is \(150 / 480 \approx 0.3125\) TB ≈ **320 GB**, under the 500 GB/table target.

This is why sharding can relieve VACUUM pressure: vacuum and index maintenance cost scale with table size and churn.

### 6.2 Why 60K IOPS pushes you toward more physical DBs

📄 From the source: They needed at least **60K total IOPS**.

The key idea: IOPS needs are about **parallelism** (many small IOs), not just disk size. Splitting load across more physical DBs raises the aggregate IO ceiling.

### 6.3 The “real bottleneck” in the final cutover: catch-up time

📄 From the source: Double-write throughput was the bottleneck; after taking the server down, they needed catch-up to finish. They believe <30 seconds catch-up might have enabled a zero-downtime LB hot swap.

💭 Assumption / hypothetical: If you’re 5 minutes behind at 5K events/sec, you have ~1.5M events to replay. Reducing downtime means pushing replay throughput high enough that this backlog drains in seconds, not minutes.

## 7. Design decisions & alternatives

### 7.1 Why application-level sharding (and when it’s worth it)

📄 From the source: Notion wanted control and found packaged solutions “opaque”.

Comparison (high-level):

| Option | Strengths | Weaknesses | When to choose |
|---|---|---|---|
| Application-level sharding (Notion) | Full control of routing and data distribution; can encode domain constraints | App complexity; must build tooling, migrations, rebalancing | When your data model and access patterns are unique, and you can invest in infra |
| Citus (distributed Postgres) | SQL interface with distributed tables; tooling | Opacity; extension constraints; may not fit all workloads | When you want Postgres semantics with distributed scale and accept product constraints |
| Vitess (MySQL) | Mature sharding + tooling for MySQL; operational patterns | Requires MySQL; architecture shift | When you’re on MySQL or can migrate, and want a proven sharding stack |
| Switch to DynamoDB | High scale, managed | New data model; consistency/query limitations; migration risk | When access patterns are key-value and you can redesign for NoSQL |
| Bare-metal NVMe Postgres | Great IO; fewer cross-shard complexities | You operate everything (backups, failover, replication) | When your bottleneck is IO and you can afford ops complexity |

### 7.2 Why shard-by-workspace is common (and when it backfires)

🧠 Engineering knowledge: Tenant-key sharding is popular because it keeps most operations single-shard.

But it backfires when:

- one tenant is too large (“elephant tenant”) → hot shard,
- many features require global aggregates or cross-tenant analytics,
- tenants need to be moved frequently (rebalancing pressure).

Mitigations usually involve adding indirection (directory-based partitioning), splitting elephant tenants further, or offloading “global” features to dedicated services (e.g., search/indexing).

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Catch-up worker falls behind | Replay lag metric grows; audit table size grows | Longer cutover window; stale data on shards | Scale workers; optimize writes; temporarily slow monolith writes | Capacity plan replay throughput; backpressure; load test cutover scenario |
| Bug routes a workspace to wrong shard | Dark read mismatches; “workspace not found” errors; data inconsistencies | Wrong data returned or written | Disable flag; fix router; replay/repair data | Centralize routing library; end-to-end tests; dark reads pre-cutover |
| Partial writes across sharded tables | Application errors; referential integrity violations | Inconsistent state within a workspace | Retry transaction; repair script | Keep all related tables on same shard; use DB transactions |
| Hot workspace overwhelms a shard | Elevated CPU/IO on one DB; p95 latency spikes | One tenant (and colocated tenants) degraded | Move shard/tenant; allocate bigger instance | Monitor per-shard load; plan “elephant tenant” strategy |
| Schema drift across shards | Migration tool reports mismatch; query errors | Some shards fail reads/writes | Roll forward migration; block traffic to bad shard | Versioned migrations; apply in waves; verify per-shard schema |
| Vacuum falls behind on a shard | Table bloat; autovacuum warnings; `age(datfrozenxid)` rising | Performance regressions; wraparound risk | Tune autovacuum; manual vacuum | Keep shard sizes bounded; tune per-table autovacuum; alerting |
| Cutover requires longer downtime than planned | Maintenance window metrics; replay not caught up | User-visible outage beyond plan | Extend maintenance; roll back to monolith if needed | Practice cutover; aim for <30s catch-up; have reverse replay tested |

## 9. Critical evaluation

### Strengths

- 📄 From the source: **Correctness-first migration**: double-write, backfill with version checks, verification, dark reads, and a rollback plan.
- 📄 From the source: **Sharding key matches product reality**: most operations are within one workspace.
- 🧠 Engineering knowledge: **Factor-rich shard count** is a thoughtful operational choice for future rebalancing.

### Weaknesses / hidden assumptions

- **Workspace-key sharding assumes locality**. If product evolves toward cross-workspace features, you may end up building many cross-shard systems anyway.
- **Schema-per-shard multiplies operational surface area**: migrations, indexes, constraints, and tooling across many tables.
- **Hot workspace remains hard**: the blog acknowledges skew; sharding alone doesn’t solve elephant tenants.
- **Audit-log replay correctness is subtle**: ordering, idempotency, and exactly-once semantics are hard under failures. (Notion doesn’t describe all internal safeguards, so treat details as unknown.)

### Improvements (general patterns, not claims about Notion)

💭 Assumption / hypothetical options:

- Add a directory layer so you can move a workspace without changing its ID.
- Use a combined key early (as Notion notes) so routing key is intrinsic in row identity.
- Invest early in “cutover drills” and replay performance optimization to reduce downtime.

## 10. Interview angle (Staff / Principal)

### How to present this design in an interview

Frame it as: **A forced-march migration from a single Postgres monolith to a sharded fleet**, driven by vacuum/wraparound risk, executed with a correctness-first plan (double-write + backfill + verification + controlled cutover).

Highlight Staff/Principal behaviors:

- you identify the true existential risk (wraparound),
- you pick a partition key that matches access patterns,
- you design for rollback and independent verification,
- you do capacity planning with explicit constraints (IOPS, table size, replication).

### Follow-up questions (with model answers)

**Q1: Why is TXID wraparound so scary that you’d shard for it?**  
<details><summary>Answer</summary>
Postgres uses 32-bit transaction IDs for MVCC visibility. If old tuples aren’t vacuumed/frozen, wraparound risk rises and Postgres can eventually refuse new write transactions to prevent data loss. Sharding reduces per-table size and spreads maintenance work across many databases, lowering the chance of falling behind.</details>

**Q2: Why shard “all tables transitively related to `block`”? Isn’t that overkill?**  
<details><summary>Answer</summary>
It defines a “consistency island”: everything that must change together lives on one shard, so you can use a normal single-database transaction. If related rows are split across shards, partial failures can create orphaned or inconsistent data.</details>

**Q3: Why use 480 logical shards instead of 512?**  
<details><summary>Answer</summary>
480 has many divisors, which makes it easier to redistribute logical shards evenly as you change the number of physical databases (e.g., 32 → 40 → 48) without changing the shard function. With 512, you tend to be forced into power-of-two scaling steps (32 → 64) to keep the distribution even.</details>

## 11. Key insights & reusable patterns

- **Sharding is often triggered by operations, not just query latency**: vacuuming, replication, and migrations can break long before disk fills.
- **Choose a partition key that matches correctness boundaries** (what must be updated together).
- **Separate logical shards from physical hosts** so you can rebalance later.
- **Audit-log-based double-write is a powerful migration primitive** when you need transformations and tight control.
- **Dark reads are the fastest path to confidence** in a new read path.

## 12. Common misconceptions

- **“We can always scale vertically.”** You can buy bigger boxes, but some failure modes (like wraparound risk from vacuum stalling) become operationally unmanageable before you hit hardware maximums.
- **“Sharding fixes performance.”** It fixes some bottlenecks and creates others (connections, cross-shard queries, migrations across many tables).
- **“Tenant-key sharding eliminates cross-shard work.”** It reduces it for core product paths, but global features still need separate architectures.

## 13. Revision cheat sheet

- **Trigger**: VACUUM stalling → TXID wraparound risk → hard stop on writes.
- **Key**: Shard by workspace UUID (`space_id`) to preserve locality.
- **Scope**: Shard `block` + all transitively related tables to keep transactions local.
- **Shape**: 480 logical shards (schemas) across 32 physical DBs (15 schemas/DB).
- **Migration**: audit-log double-write → 3-day backfill → verification + dark reads → ~5 min cutover.
- **Lessons**: shard earlier, optimize for near-zero downtime, avoid plumbing partition keys everywhere (combined key).

## 14. Self-test questions

**Q1: Why do updates create dead tuples in Postgres?**  
<details><summary>Answer</summary>
Because Postgres uses MVCC: it creates a new row version for an update and keeps the old version until no transaction can see it. The old version becomes a dead tuple later reclaimed by VACUUM.</details>

**Q2: What is TXID wraparound and how does Postgres avoid it?**  
<details><summary>Answer</summary>
TXIDs are 32-bit and wrap after ~4B. Wraparound would break MVCC visibility (old rows can look “in the future”). Postgres avoids this by vacuuming and freezing old tuples, and by forcing anti-wraparound vacuums and ultimately refusing new write TXIDs if needed.</details>

**Q3: Why is “shard all tables transitively related to `block`” a correctness choice?**  
<details><summary>Answer</summary>
It keeps data that must be updated together inside one shard, so a normal single-database transaction can enforce atomicity. Otherwise cross-shard updates can partially fail and cause inconsistencies.</details>

**Q4: What is a “dark read” and why does it increase latency?**  
<details><summary>Answer</summary>
A dark read reads from both old and new systems, compares, returns the old answer, and logs mismatches. It increases latency because it performs extra reads and comparison work on the critical path.</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Intro + 5-minute maintenance | Notion did ~5 minutes planned downtime to shard; users noticed speed | Plain English; TL;DR; §4; §13 |
| “Deciding when to shard” | Growth to billions of blocks; monolith strained; CPU spikes; migrations unsafe | Plain English; §2 |
| Inflection point | VACUUM stalling; TXID wraparound risk is existential | Plain English; §2; §5.1 |
| Why not vertical scaling | “Cookie Clicker with RDS resize” isn’t viable; soft limits happen before max size | Plain English; §2 |
| “Designing a sharding scheme” overview | Define shard scope, key, shard count/organization | Plain English; §4; §5 |
| App-level sharding choice | Considered Citus/Vitess; wanted control; clustering logic opaque | Plain English; §7.1 |
| Decision 1 | Shard all tables transitively related to `block` | Plain English; §5.2 |
| Example inconsistency | Block delete could succeed while comment update fails across DBs | Plain English; §5.2 |
| Decision 2 | Partition by workspace ID (UUID buckets) | Plain English; §4.1; §5.3 |
| Avoid cross-shard joins | Users query within one workspace; joins across shards expensive | Plain English; §5.3 |
| Decision 3 constraints | Need 60K IOPS; cap 500GB/table and 10TB/DB; cost linear; compute/disk independent | Plain English; §6 |
| Final architecture numbers | 480 logical shards, 32 physical DBs, 15 shards/DB; schema-per-shard | Plain English; §5.4 |
| Why 480 (factors) | Factor-rich shard count enables incremental scaling | Plain English; §5.4 |
| Tables vs native partitions | Separate tables per shard; avoid two layers of routing | Plain English; §5.5 |
| Migration framework | Double-write, backfill, verification, switch-over | Plain English; §4.4; §5.7–§5.9 |
| Double-write options | Direct dual write too flaky; logical repl limitations; audit log chosen | Plain English; §5.7 |
| Reverse audit log | Prepared rollback path from shards back to monolith | Plain English; §4.4; §5.7 |
| Backfill runtime | Used 96 CPU m5.24xlarge; took ~3 days | Plain English; §5.8 |
| Backfill convergence | Compare versions; catch-up + backfill can run in any order | Plain English; §5.8 |
| Verification script | Randomly sample UUIDs; verify adjacent ranges; full scans too expensive | Plain English; §5.9 |
| Dark reads | Read from both DBs, compare, discard shard result; increased latency | Plain English; §5.9; Self-test Q4 |
| Independent implementers | Different people wrote migration vs verification to avoid correlated bugs | Plain English; §5.10 |
| Lessons learned: shard earlier | Waiting too long limited migrations; couldn't backfill `space_id`; did on-the-fly | Plain English; §5.7 |
| Lessons learned: zero downtime | Catch-up throughput bottleneck; <30s catch-up might have avoided downtime | Plain English; §6.3 |
| Lessons learned: combined key | Composite `id` + `space_id`; could have combined to avoid plumbing | Plain English; §5.6 |
| Footnote: premature sharding risk | Sharding too early can constrain product model | Plain English; §2; §9 |
| Footnote: alternatives | Considered DynamoDB and NVMe bare metal; rejected for risk/ops cost | Plain English; §7.1 |
| Footnote: other partitioning approaches | Vertical partitioning by service; directory-based partitioning | Keywords; §7.2 |

## References

- 📄 Notion (Garrett Fidalgo). [Herding elephants: Lessons learned from sharding Postgres at Notion](https://www.notion.com/blog/sharding-postgres-at-notion), Oct 6, 2021.
- 📄 PostgreSQL Documentation. [24.1. Routine Vacuuming](https://www.postgresql.org/docs/current/routine-vacuuming.html).
- 📄 PostgreSQL Documentation. [Chapter 29. Logical Replication](https://www.postgresql.org/docs/current/logical-replication.html).
