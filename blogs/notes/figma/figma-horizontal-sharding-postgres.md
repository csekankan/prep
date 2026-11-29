# How Figma Horizontally Sharded Postgres on RDS — Explained
> **Source:** [How Figma’s databases team lived to tell the scale](https://www.figma.com/blog/how-figmas-databases-team-lived-to-tell-the-scale/) · Figma · March 14, 2024
> **Concept:** 05-databases-storage-and-caching
> **Related sources used:** [The growing pains of database architecture](https://www.figma.com/blog/how-figma-scaled-to-multiple-databases/) · [PostgreSQL docs: Routine Vacuuming](https://www.postgresql.org/docs/current/routine-vacuuming.html)
> **Access notes:** All sources fetched successfully.
> **Reading time:** ~55–75 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: Figma’s Postgres footprint grew **~100× since 2020**. In 2020 they were on **one** Postgres database on **AWS’s largest physical instance**. By end of 2022 they had a more distributed setup: **caching**, **read replicas**, and about **a dozen vertically partitioned databases** (splitting groups of tables like “Files” or “Organizations” into separate databases).

📄 From the source: Vertical partitioning was a big win, and relatively “easy” compared to what came next. It bought runway. But it couldn’t solve a new class of bottlenecks: **some single tables** had grown to **several terabytes and billions of rows**. At that scale, they saw reliability impact during Postgres **vacuum** (background maintenance that prevents transaction-ID exhaustion). Also, their highest-write tables were on track to exceed **RDS IOPS limits**. Vertical partitioning can move a table to another database, but it **can’t split a single table** across multiple databases. They needed a bigger lever: **horizontal sharding**.

📄 From the source: They set clear goals for the horizontal sharding project:
- **Minimize developer impact**: keep most of the relational model and avoid forcing product teams to rewrite huge parts of the app.
- **Scale out transparently**: after a one-time “make this table shardable” effort, future scale-outs should not require app-layer changes.
- **Skip expensive backfills**: avoid months-long table backfills.
- **Make incremental progress**: roll out gradually, de-risk production changes, avoid big-bang migrations.
- **Avoid one-way migrations**: always preserve rollback paths, even after physical sharding.
- **Maintain strong consistency**: avoid hard-to-get-right approaches like double-writes; aim for **near-zero downtime** scaling events.
- **Play to strengths**: leverage their existing expertise running **RDS Postgres**, under tight runway.

📄 From the source: They evaluated common “distributed SQL” and sharded systems compatible with Postgres/MySQL (they mention **CockroachDB**, **TiDB**, **Spanner**, **Vitess**) and considered NoSQL. They rejected those mainly because switching storage engines required a risky migration and re-learning operational expertise. They had **months of runway** and wanted lower uncertainty.

📄 From the source: Instead, they built a **narrow** horizontally sharded solution on top of their existing vertically partitioned RDS Postgres. “Narrow” here matters: they deliberately chose **not** to support everything Postgres can do. For example, they chose **not** to support atomic cross-shard transactions; they would make app logic resilient to “partial commit failures” instead. They also picked a **colocation strategy** that minimized app changes and let them keep a subset of SQL compatible with most product logic. Crucially, they kept **backwards compatibility** so they could run sharded and unsharded tables side-by-side and roll back.

📄 From the source: They started in late 2022. It took the team **~9 months** end-to-end to horizontally shard their first table in production. Their first milestone was to shard a **simple but very high-traffic table** to prove viability and extend runway on their hottest database.

📄 From the source: Their design has several distinctive pieces:
- **Colos**: groups of related tables sharded together with the same sharding key and shard layout. A colo is the unit developers reason about.
- **Logical vs physical sharding**: they split the rollout into a safer “logical sharding” phase at the application/query-routing layer, and a later “physical sharding” phase at the actual Postgres-host level.
- **DBProxy**: a new Go service between application code and PgBouncer that intercepts SQL, parses it, plans it, and routes it to the right shard(s). DBProxy also added **dynamic load shedding** and **request hedging**.
- **Shadow application readiness**: they replayed/“shadow planned” production queries against proposed sharding keys to predict what would break and to guide product refactors.
- **Full logical replication**: rather than copying only “the shard’s subset” of a table (filtered replication), they copied **the entire dataset** to each physical shard, and then restricted reads/writes so each shard only served the slice it “owned”.

📄 From the source: Picking a shard key is the core modeling decision. Most queries need to include the shard key so the router can target a specific shard. Without it, you do expensive **scatter-gather** (fan out to many shards, then merge results). Some Postgres constraints break: foreign keys and globally unique indexes can’t be enforced across shards. Schema changes must be coordinated across all shards. Transactions might touch multiple shards, so Postgres can’t enforce atomicity end-to-end.

📄 From the source: Figma’s relational model is complex (files, orgs, comments, versions, etc). There wasn’t one universal key that worked everywhere. Instead of forcing a global key and backfilling every table, they chose a **handful of keys** like **UserID**, **FileID**, and **OrgID**, and then grouped tables into colos by key.

📄 From the source: They also had an ID hot-spot problem. Many candidate keys are **auto-incrementing** or **timestamp-prefixed** (Snowflake-like) IDs, which cluster recent data together. If you shard by numeric range, you can easily create a “hot shard.” Their solution was to route by a **hash of the shard key**, which makes distribution uniform if the hash is good. Downside: range scans over the shard key become less efficient because consecutive keys map to different shards. They accepted that trade-off because range scans on shard keys were uncommon.

📄 From the source: Their “logical sharding” idea: make queries behave *as if* the table is sharded before physically moving data. That let them do low-risk, percentage-based rollouts and quick rollback via config toggles. They represent logical shards using **Postgres views** like:

`CREATE VIEW table_shard1 AS SELECT * FROM table WHERE hash(shard_key) >= min AND hash(shard_key) < max`.

Then they route reads/writes through those views (each view via its own sharded connection pooler). Even though all views point to the same underlying physical database at first, the system “looks” sharded to the application and DBProxy.

📄 From the source: Views might change query planning or add overhead, so they validated this carefully. With a corpus of sanitized production queries and load tests, they found views added **minimal overhead in most cases** and **<10% in the worst cases**. They also implemented **shadow reads**: send real production reads through views in parallel and compare correctness and performance.

📄 From the source: DBProxy’s query engine has three major phases:
- **Parser**: SQL → AST (abstract syntax tree)
- **Logical planner**: inspect AST, determine query type (INSERT/UPDATE/…), extract logical shard IDs / keys
- **Physical planner**: map logical shards → physical databases; rewrite queries accordingly

📄 From the source: They also had to evolve their “topology” configuration. Their old vertical-partition config was simple and hard-coded. With horizontal sharding, topology changes during shard splits, and DBProxy must update quickly to avoid routing to the wrong database. They built a topology system that can deliver real-time updates in **under a second** and enforce invariants (e.g., every shard ID maps to exactly one physical database). Separating logical vs physical topology also let them run fewer physical DBs in non-prod while keeping prod-like logical topology (cost + simplicity).

📄 From the source: The risky step is the **physical sharding operation**: fail over from an unsharded database to \(N\) sharded databases (copy data, re-route traffic, handle partial failures).

📄 From the source: Result: They shipped their first horizontally sharded table in **September 2023**. The physical failover had **~10 seconds of partial availability on primaries**, and **no availability impact on replicas**. After sharding, they saw **no regressions in latency or availability**. In 2024 they planned to shard more complex databases with **dozens of tables** and **thousands of code call-sites**.

📄 From the source: To “truly take flight,” they ultimately need to shard **every table**. They list major remaining problems:
- horizontally sharded schema updates
- globally unique ID generation for sharded primary keys
- atomic cross-shard transactions for business-critical use cases
- distributed globally unique indexes (unique only works on indexes that include the shard key today)
- an ORM model that is seamlessly compatible with sharding
- fully automated reshard operations (click-button shard splits)

📄 From the source: They’ll eventually re-evaluate whether continuing with in-house RDS sharding is best, since NewSQL systems keep improving and they may regain bandwidth once runway pressure eases.

📄 From the related source: In their earlier scaling phase (2020→2022), they vertically partitioned to multiple databases. In 2020 they were seeing **upwards of 65% CPU utilization** during peak traffic on a single RDS Postgres. Their traffic grew about **~3× annually**. They added read replicas, PgBouncer, and then moved groups of tables into separate databases via a bespoke migration system using **logical replication**. They targeted **< 1 minute** availability impact per operation; during production operations they saw about **~30 seconds partial availability impact** with **~2% of requests dropped**. Their largest partition ended up with CPU hovering around **~10%**, and they could right-size smaller partitions down.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Postgres / PostgreSQL | The relational database engine Figma runs on AWS RDS. |
| RDS Postgres | AWS-managed Postgres with limits like per-instance IOPS and max instance size. |
| Vertical partitioning | Splitting by table groups: move tables to separate databases to reduce load on one DB. |
| Horizontal sharding | Splitting a *single* table/colo across multiple DB instances by key ranges/hashes. |
| Shard | One slice of data and the DB instance(s) that store/serve it. |
| Shard key | Column used to decide which shard a row belongs to (e.g., `file_id`). |
| Colo (colocation) | Figma abstraction: a group of related tables that share the same shard key + layout. |
| Logical shard | An app-layer shard ID / range definition (may map to the same physical DB initially). |
| Physical shard | The actual Postgres database host/instance that stores data for some shard ranges. |
| Shard split / reshard | Operational change that increases the number of physical shards. |
| Scatter-gather | Router fans a query out to many shards then merges results; expensive at scale. |
| DBProxy | Figma’s Go SQL-proxy that parses, plans, rewrites, and routes SQL to shards. |
| Query parser | Component that turns SQL text into an AST. |
| AST (Abstract Syntax Tree) | Tree representation of a SQL statement; used for planning/rewriting. |
| Logical planner | Component that extracts shard keys/IDs and determines which shards are needed. |
| Physical planner | Component that maps logical shards to physical DBs and rewrites SQL accordingly. |
| Query rewrite | Transforming SQL so it runs against shard-local tables/views or on a target DB. |
| PgBouncer | Lightweight Postgres connection pooler; sits in front of Postgres to manage connections. |
| Connection pool | Reusing a small set of DB connections for many app requests to reduce overhead. |
| Read replica | Postgres instance replicating from primary for reads, with some lag. |
| Cache | Faster store (often in-memory) reducing DB load for read-heavy workloads. |
| IOPS | I/O operations per second, a common cloud storage bottleneck for write-heavy DBs. |
| MVCC | Postgres concurrency model that keeps old row versions until vacuum reclaims them. |
| Vacuum | Postgres maintenance that removes dead tuples, updates stats, and prevents XID wraparound. |
| XID wraparound | Catastrophic failure mode if transaction IDs wrap and old rows look “in the future”. |
| Autovacuum | Postgres daemon that runs vacuum/analyze automatically based on table activity/age. |
| FrozenTransactionId | Special Postgres “always-old” XID used to mark rows safe across wraparound. |
| Views for sharding | Using `CREATE VIEW ... WHERE hash(key) in range` to represent shard slices logically. |
| Feature flag | Config toggle enabling staged rollout/rollback of new routing behavior. |
| Shadow reads | Send production reads through two paths (view vs base table) and compare outputs/latency. |
| Shadow planning | Run the planning stage on real traffic to predict which queries lack shard keys. |
| Hash-based routing | Route by `hash(shard_key)` to distribute sequential IDs evenly across shards. |
| Snowflake IDs | Timestamp-prefixed identifiers that are “monotonic-ish” and can create hot ranges. |
| Foreign key | Constraint Postgres enforces within one DB; becomes hard across shards. |
| Unique index | Uniqueness constraint; globally unique uniqueness is hard without including shard key. |
| Cross-shard transaction | A transaction that touches multiple physical DBs; hard to make atomic. |
| Partial commit failure | Some shard writes succeed while others fail, breaking all-or-nothing semantics. |
| Load shedding | Intentionally rejecting/degrading work under overload to protect core availability. |
| Request hedging | Sending backup requests to reduce tail latency when one backend is slow. |
| Topology | Metadata describing tables → shard keys → shard ranges → physical databases. |
| Topology invariants | Rules like “each shard range maps to exactly one physical database”. |
| Logical replication | Postgres replication method that can replicate selected tables and allow reverse streams. |
| LSN | Log sequence number; a monotonic point-in-WAL used to check replication catch-up. |
| Rollbackability | Ability to undo logical/physical migrations (e.g., reroute back to unsharded). |
| ActiveRecord | Ruby ORM Figma used; makes static analysis of DB access harder. |
| Query corpus | Sanitized production queries used for performance/correctness testing. |
| ORM compatibility | Making the app’s query-generation layer (ORM) work smoothly with sharded SQL rules. |

## TL;DR (5 bullets max)

- **Figma outgrew single-instance Postgres**: some tables hit multi-TB / billions of rows, and vacuum + IOPS became reliability threats, so vertical partitioning wasn’t enough.
- **They built horizontal sharding on RDS** by introducing **DBProxy**, **colos**, and **hash-based shard routing** across multiple Postgres instances.
- **They de-risked rollout** via **logical sharding with views**, feature-flagged percentage rollouts, and shadow planning/reads; view overhead was **<10% worst case**.
- **First production sharded table shipped in ~9 months** (late 2022 → Sept 2023) with **~10s partial availability on primaries** during the physical failover and no steady-state regressions.
- **Hard problems remain**: schema changes across shards, globally unique IDs/indexes, atomic cross-shard transactions, and fully automated resharding.

## 1. Prerequisites — concepts you need first

### 1.1 MVCC and why Postgres needs vacuum

**What it is:** Postgres keeps old row versions around so readers don’t block writers (MVCC). Updates/deletes create “dead tuples” that must be cleaned.

**Why it matters here:** When tables get to **billions of rows**, vacuum work (CPU + I/O) becomes a real reliability factor, and XID wraparound protection becomes non-negotiable.

**How it works (tiny example):**
- Row `id=7` starts as version `v1`.
- Txn A updates it → creates `v2`, `v1` becomes dead once no active txn can see it.
- Vacuum later removes `v1` (or at least marks the space reusable).
🧠 Engineering knowledge: Without vacuum, dead tuples bloat tables/indexes, hurt cache hit rate, and can trigger aggressive anti-wraparound vacuums that are disruptive.

### 1.2 XID wraparound (the “why vacuum can’t be skipped” story)

**What it is:** Postgres transaction IDs are **32-bit**; if they wrap, old rows can appear “from the future” and become invisible.

**Why it matters here:** Figma explicitly calls out vacuum reliability impact and the risk of “Postgres running out of transaction IDs and breaking down.”

**How it works (tiny example):**
- Current XID is near \(2^{32}-1\).
- Counter wraps to 0.
- Comparisons break unless old rows are “frozen.”
📄 From the related source: Postgres requires vacuuming tables often enough to **freeze** old tuples to prevent wraparound failures. The docs state every table must be vacuumed at least once every ~**2 billion transactions**.

### 1.3 Vertical partitioning vs horizontal sharding

**What it is:** Vertical partitioning moves table groups to different databases. Horizontal sharding splits one table/colo across multiple databases by key.

**Why it matters here:** Vertical partitioning bought runway, but couldn’t split the giant tables that were themselves the scaling limit.

**How it works (tiny example):**
- Vertical: move `comments`, `revisions` to DB2, keep `users` in DB1.
- Horizontal: split `comments` rows by `file_id` hash across DB2a/DB2b/DB2c.

### 1.4 Shard keys and why hash-based routing avoids hot shards

**What it is:** A shard key must spread writes/rows evenly; sequential IDs tend to cluster hot traffic.

**Why it matters here:** Figma’s candidate keys were auto-increment / timestamp-prefixed; hashing was the chosen workaround.

**How it works (tiny example):**
- Suppose shard key `file_id=1001`.
- Compute `h = hash(1001)`.
- Route by `h mod 4` → shard 0..3.
🧠 Engineering knowledge: Hashing makes distribution near-uniform, but destroys locality for range queries on the shard key.

### 1.5 Scatter-gather and why “missing the shard key” is a scalability trap

**What it is:** If a query lacks shard key predicates, the router can’t pick one shard, so it fans out to many.

**Why it matters here:** DBProxy complexity and scalability depend on avoiding too many cross-shard operations.

**How it works (tiny example):**
- Good: `SELECT * FROM comments WHERE file_id = 42` → one shard.
- Bad: `SELECT * FROM comments WHERE created_at > now()-1h` → potentially every shard.
🧠 Engineering knowledge: Scatter-gather turns “O(1 shard)” work into “O(number_of_shards)”, and increases tail latency.

### 1.6 Logical replication and “catch up to a point” using LSN

**What it is:** Logical replication copies table changes; an LSN (WAL position) can be used to verify a replica has replayed up to a specific point.

**Why it matters here:** Figma relied on logical replication for earlier vertical partitioning, and horizontal sharding needs similar correctness guarantees during failover.

**How it works (tiny example):**
- Pause writes at time \(T\).
- Record primary LSN = 12345.
- Wait until replica replayed ≥ 12345.
- Switch traffic.

## 2. The problem

### Context and requirements

📄 From the source: Figma’s data is a complex relational model that powers collaborative editing in the browser. They needed to keep:
- **High availability** (no maintenance windows for each scaling step).
- **Strong consistency** (avoid double-writes, avoid long inconsistency windows).
- **Developer velocity** (product teams shouldn’t spend quarters rewriting queries).
- **Operational safety** (rollback paths; incremental rollout).

### Previous architecture and why it broke

📄 From the source: By end of 2022, their scaling playbook looked like:
- caching + read replicas
- multiple vertically partitioned databases

📄 From the source: This broke down because:
- **Single tables** became the bottleneck: multi-TB, billions of rows.
- **Vacuum** started causing reliability impact (can’t be ignored at that scale).
- Highest-write tables approached/exceeded **RDS IOPS** limits.

### Why a new design was necessary

📄 From the source: Vertical partitioning can only go as small as “a table.” If the *table itself* is too big, you must split the table’s rows: **horizontal sharding**.

🧠 Engineering knowledge: At some point, “scale up” and “move tables around” both hit walls:
- instance-size ceilings (CPU/memory/storage bandwidth)
- single-writer limits (write IOPS / WAL)
- maintenance overhead (vacuum, reindex, schema changes)

## 3. The solution at a glance

```mermaid
flowchart LR
  subgraph App["Application services (Ruby, etc)"]
    A1["Web request handler"]
  end

  A1 -->|"SQL"| P["DBProxy (Go)\nparse + plan + route\nload shed + hedge"]
  P --> B1["PgBouncer pool\n(unsharded)"]
  P --> B2["PgBouncer pool\n(shard view 0)"]
  P --> B3["PgBouncer pool\n(shard view 1)"]
  P --> B4["PgBouncer pool\n(shard view 2)"]
  P --> B5["PgBouncer pool\n(shard view 3)"]

  subgraph DB["Postgres (RDS)\nphysical layer"]
    D0["DB0 (unsharded primary)"]
    D1["DB1 (shard host)"]
    D2["DB2 (shard host)"]
  end

  B1 --> D0
  B2 --> D0
  B3 --> D0
  B4 --> D0
  B5 --> D0
  subgraph Topo["Topology metadata"]
    T["Table → shard key\nLogical shards → physical DBs\nupdates < 1s"]
  end

  P <--> T
```
📄 From the source: The “trick” is splitting the migration into two phases:
- **Logical sharding**: add DBProxy + shard-key routing + views so the app behaves as if sharded, with quick rollback.
- **Physical sharding**: copy data to \(N\) databases and update topology so DBProxy routes to new physical shards.

## 4. How it works — step by step

### Running example (we’ll use this throughout)

💭 Assumption / hypothetical: Figma wants to shard a high-traffic `comments` table. Each comment belongs to a `file_id`. Queries commonly include `file_id`, so `FileID` is a good shard key.

Example rows:
| comment_id | file_id | author_user_id | body | created_at |
|---:|---:|---:|---|---|
| 9001 | 42 | 7 | "Looks good" | 2026-11-29T10:00Z |
| 9002 | 42 | 8 | "Nit: rename var" | 2026-11-29T10:01Z |
| 9003 | 99 | 7 | "Ship it" | 2026-11-29T10:02Z |

### Step-by-step flow (steady state)

1. App issues SQL: `SELECT * FROM comments WHERE file_id = 42 ORDER BY created_at DESC LIMIT 50`.
2. DBProxy parses SQL → AST.
3. Logical planner extracts `file_id = 42` and knows `comments` belongs to the `FileID` colo.
4. DBProxy computes `h = hash(42)` and chooses a logical shard range \(r\).
5. Physical planner maps \(r\) to a physical DB via topology (initially this might still be the unsharded DB).
6. DBProxy routes the query through the correct PgBouncer pool (view pool or direct table).
7. Postgres executes the shard-local query and returns rows.

```mermaid
sequenceDiagram
  participant App as App service
  participant Proxy as DBProxy
  participant Topology as Topology store
  participant Pool as PgBouncer
  participant PG as Postgres
  App->>Proxy: SQL, SELECT comments WHERE file_id=42
  Proxy->>Proxy: Parse SQL to AST
  Proxy->>Proxy: Logical plan, extract shard key
  Proxy->>Topology: Lookup: table=comments, key=FileID, hash range
  Topology-->>Proxy: Map logical shard -> physical DB
  Proxy->>Pool: Connect to correct pool (view/shard)
  Pool->>PG: Execute rewritten SQL
  PG-->>Pool: Rows
  Pool-->>Proxy: Rows
  Proxy-->>App: Rows
```
### How “logical sharding via views” looks

📄 From the source: During logical sharding, shard slices are represented as views in a single physical DB:

```sql
-- Conceptual sketch (details vary)
CREATE VIEW comments_shard0 AS
SELECT * FROM comments
WHERE hash(file_id) >= 0 AND hash(file_id) < 25;

CREATE VIEW comments_shard1 AS
SELECT * FROM comments
WHERE hash(file_id) >= 25 AND hash(file_id) < 50;
```
DBProxy rewrites:
- `SELECT ... FROM comments WHERE file_id=42`  
into
- `SELECT ... FROM comments_shard1 WHERE file_id=42`

The important property: **the query path changes**, but **the data hasn’t moved yet**. That is what makes it safe to roll out with feature flags.

## 5. Deep dive — internals

### 5.1 Colos: keeping most joins and transactions intact

In simple terms: a **colo** is Figma’s unit of “things that should live together,” so most requests stay single-shard.

📄 From the source: Figma didn’t force one global key. They chose several keys (UserID, FileID, OrgID) and grouped tables into colos around them. Within a colo, they can still support cross-table joins and full transactions **as long as the request is restricted to one sharding key**.

Why this matters:
- You don’t want every feature team to reason about “which of 64 shards?”
- You want most code paths to be “single-shard” so Postgres still does the heavy lifting.

```mermaid
flowchart TD
  subgraph FileColo["Colo: FileID"]
    F["files"]
    C["comments"]
    V["file_versions"]
  end
  subgraph UserColo["Colo: UserID"]
    U["users"]
    S["sessions"]
    P["preferences"]
  end
  F --- C
  F --- V
  U --- S
  U --- P
```
🧠 Engineering knowledge: Colocation is a common pattern in sharded relational systems: choose boundaries that preserve the majority of transactions and joins. The trade-off is that cross-colo queries become harder and may require denormalization or application-level joins.

### 5.2 Hash-based routing: fixing sequential-ID hot shards

In simple terms: instead of routing by `file_id` ranges, route by `hash(file_id)` ranges.

📄 From the source: Auto-incrementing and Snowflake-like timestamp-prefixed IDs would create hot shards if sharded by ranges. Hashing smooths load distribution. The downside is poorer range scans on shard keys.
Worked example (tiny numbers):
💭 Assumption / hypothetical: 4 logical shards, ranges based on \(hash \bmod 4\).

| file_id | hash(file_id) mod 4 | shard |
|---:|---:|---|
| 42 | 1 | shard1 |
| 43 | 3 | shard3 |
| 44 | 0 | shard0 |
| 45 | 2 | shard2 |

🧠 Engineering knowledge: Hashing prevents hotspots, but it can also:
- reduce locality for adjacent keys
- make “give me a range of IDs” queries expensive (scatter-gather)
- complicate resharding if you don’t use consistent hashing (Figma doesn’t detail their exact hash scheme; treat it as internal).

### 5.3 DBProxy: why they needed a SQL-aware proxy

In simple terms: DBProxy is a “smart switchboard” for SQL. It reads your SQL, figures out which shard(s) it needs, and forwards the work.

📄 From the source: Before sharding, applications talked to PgBouncer directly. After sharding, they needed parsing/planning/rewriting, plus operational features (load-shedding, observability, transaction support, topology management, hedging). That pushed them to create DBProxy as a Go service between apps and PgBouncer.

DBProxy’s query-engine pipeline:

```mermaid
flowchart LR
  Q["SQL string"] --> P["Parser\nSQL -> AST"]
  P --> LP["Logical planner\nextract shard key(s)\nquery type"]
  LP --> PP["Physical planner\nmap logical -> physical\nrewrite SQL"]
  PP --> R["Route to PgBouncer\nand Postgres"]
```
#### Single-shard vs scatter-gather execution

In simple terms: single-shard queries “push down” to Postgres; scatter-gather queries force DBProxy to do distributed query execution.

📄 From the source: DBProxy supports a subset of SQL that covers the most common **~90% of queries** (as measured via shadow planning), while avoiding worst-case router complexity. They allowed range scans and point queries, but restricted joins: joins are only allowed when joining within the same colo, and the join is on the sharding key.

```mermaid
flowchart TD
  A["Query includes shard key"] -->|"Yes"| S["Route to one shard\nPostgres executes query"]
  A -->|"No"| G["Scatter to all shards\nDBProxy merges results"]
  G -->|"Too many of these hurts scalability"| Warn["Prefer refactor to add shard key"]
```
🧠 Engineering knowledge: The fastest sharded system is the one where *most queries* hit exactly one shard. “Distributed query engines” are possible, but they pull you toward rebuilding Postgres in the proxy.

### 5.4 Shadow planning: proving a sharding key won’t explode production

In simple terms: run your planner against real traffic without changing the database, and count how many queries would become scatter-gather or invalid.

📄 From the source: Figma built a “shadow planning” framework that runs the logical planning phase on live production traffic for candidate sharding schemes. They log queries and query plans to **Snowflake** for offline analysis. This is how they chose a SQL subset that covers the most common 90% while avoiding worst-case complexity.

Why it’s needed:
- In dynamic ORM-heavy codebases, static analysis won’t find all query patterns.
- You need real production query shapes to understand what breaks when the shard key becomes mandatory.

```mermaid
flowchart LR
  Live["Live production SQL"] --> Shadow["Shadow logical planner\n(no routing change)"]
  Shadow --> Logs["Plans + shard key presence\n-> Snowflake"]
  Logs --> Report["Report: unsupported queries,\nscatter-gather count,\ncall sites to fix"]
```
### 5.5 Logical sharding via views: de-risking with “looks sharded” before “is sharded”

In simple terms: create shard-slice views on one physical DB, route traffic through them, and only later move data.

📄 From the source: They used Postgres **views** to represent shards without physically moving data. This enabled:
- percentage rollouts via feature flags
- quick rollback by routing back to the main table
- shadow reads to validate correctness

Performance risk and validation:
📄 From the source: Views can add overhead or change query plans. They built a query corpus and load tested with/without views. Results: minimal overhead in most cases, and **<10%** overhead in worst cases. They also ran a shadow reads framework to compare view vs non-view.

```mermaid
flowchart TD
  subgraph OneDB["One physical Postgres instance"]
    T["comments (base table)"]
    V0["comments_view_0\nWHERE hash(file_id) in range0"]
    V1["comments_view_1\nWHERE hash(file_id) in range1"]
    V2["comments_view_2\nWHERE hash(file_id) in range2"]
    V3["comments_view_3\nWHERE hash(file_id) in range3"]
  end
  T --> V0
  T --> V1
  T --> V2
  T --> V3
```
🧠 Engineering knowledge: Views are attractive because they don’t require rewriting storage. But they can:
- inhibit predicate pushdown or index usage depending on definition and planner behavior
- change plan caching behavior
- add CPU overhead in planning/execution
So the “query corpus + load test” discipline is the right safety bar.

### 5.6 Topology: the metadata system DBProxy must trust

In simple terms: topology answers “where does this query go?” and it has to change fast and safely during shard splits.

📄 From the source: Their prior vertical partitioning topology was a simple hard-coded map (table → partition). With horizontal sharding they needed:
- table → shard key
- logical shard → physical DB mapping
- dynamic updates during shard splits
- real-time update delivery in **under a second**
- invariant enforcement (each shard ID maps to exactly one physical DB)

```mermaid
flowchart LR
  subgraph Meta["Topology metadata model"]
    A["Table: comments"]
    B["Shard key: file_id"]
    C["Logical ranges: r0..rN"]
    D["Physical DBs: db1..dbM"]
  end
  A --> B --> C --> D
```
🧠 Engineering knowledge: This topology store becomes a critical dependency. Typical guardrails include:
- versioned topology snapshots
- monotonic rollout rules (“new topology is backwards compatible”)
- fast propagation with caching + leases
- “safe default” behavior when topology is stale (e.g., fail closed or route to known-good)

### 5.7 Physical sharding: failing over from 1 → N safely

In simple terms: copy the data, switch the routing, and be prepared for “some shards succeeded, some didn’t.”

📄 From the source: Their physical sharding operation differs from their earlier partitioning because it’s **1 to N** rather than **1 to 1**. They reused concepts from earlier work but had to handle new failure modes like partial success.

What physically happens (conceptual sequence):

1. Prepare: logical sharding already running; DBProxy already routing by logical shards (still on one DB).
2. Provision \(N\) destination Postgres instances.
3. Copy/replicate data so each new physical shard has the data it needs.
4. Update topology so logical shard ranges map to the new physical databases.
5. Shift traffic; handle brief unavailability windows if needed.
6. Monitor correctness + latency; keep rollback path.

```mermaid
sequenceDiagram
  participant Proxy as DBProxy
  participant Topology as Topology store
  participant Old as Old Postgres (unsharded)
  participant New1 as New shard DB A
  participant New2 as New shard DB B
  Proxy->>Old: Serve traffic (logical views)
  Proxy->>Topology: Read topology v1
  Topology-->>Proxy: v1 maps all logical shards -> Old
  Proxy->>New1: Data copy/replication (full dataset)
  Proxy->>New2: Data copy/replication (full dataset)
  Topology-->>Proxy: v2 maps some logical shards -> New1/New2
  Proxy->>Topology: Switch to v2 (fast propagation)
  Proxy->>New1: Serve shard range r0..rK
  Proxy->>New2: Serve shard range rK..rN
```
📄 From the source: Their first production sharded table shipped September 2023 with **~10 seconds** partial availability on primaries during failover and no steady-state regressions.

🧠 Engineering knowledge: The hard parts in 1→N failovers are usually:
- proving cutover point correctness (no writes lost/duplicated)
- “dual write” avoidance vs brief write pauses
- partial failures (some destinations lagging or unhealthy)
- ensuring all clients route consistently to the same topology version

### 5.8 Full logical replication: “copy everything, then restrict”

In simple terms: instead of trying to replicate only the rows for shard \(i\), replicate the full dataset, then enforce that shard \(i\) serves only its slice.

📄 From the source: They explicitly avoided filtered logical replication. They copied the entire dataset and only allowed reads/writes to the subset of data for a shard.

Why this is appealing:
- simpler replication plumbing (you don’t need to build a filter engine)
- fewer “what if the filter is wrong?” failure modes

Trade-offs:
- higher storage cost (each shard temporarily or permanently has more data)
- more replication bandwidth

```mermaid
flowchart LR
  subgraph Src["Source DB (unsharded)"]
    T["comments (all rows)"]
  end
  subgraph ShA["Physical shard A"]
    TA["comments (full copy)"]
    GA["Guard: only serve rows\nhash(file_id) in range A"]
  end
  subgraph ShB["Physical shard B"]
    TB["comments (full copy)"]
    GB["Guard: only serve rows\nhash(file_id) in range B"]
  end
  T -->|"logical replication\n(all rows)"| TA
  T -->|"logical replication\n(all rows)"| TB
  GA -->|"DBProxy routes only\nrange A traffic"| ShA
  GB -->|"DBProxy routes only\nrange B traffic"| ShB
```
💭 Assumption / hypothetical (tiny worked example): a row with `file_id=42` might be present on multiple physical shards (because replication copied everything), but only the shard that “owns” `hash(42)` is allowed to serve reads/writes for that row.

💭 Assumption / hypothetical: If a table is 5 TB and you have 4 physical shards, “replicate everything” might mean up to ~20 TB of storage across shards until you reclaim/compact. Whether Figma keeps full copies long-term is not specified; treat the long-term data layout as internal.

## 6. Scaling & performance math

💭 Assumption / hypothetical: Suppose a “hot” table receives 20k writes/sec at peak. Each write causes:
- one WAL append
- one or more index updates
- background vacuum overhead over time

If one physical DB can sustain (hypothetically) 5k writes/sec at your target p95 latency before hitting storage IOPS saturation, then you need roughly:

\[
\text{shards} \approx \lceil 20k / 5k \rceil = 4
\]

What changes at 10× scale:
- 200k writes/sec → you need ~40 shard capacity *or* you need additional levers (caching, batching, denormalization, write coalescing).

Where the real bottleneck often is (not just CPU):
- **IOPS / storage bandwidth** (especially with many indexes)
- **vacuum throughput** (dead tuple cleanup, freezing)
- **WAL volume** (replication + durability path)
- **connection churn** (hence PgBouncer)

How Figma’s design addresses it:
- Hash-based sharding spreads writes evenly (avoids single-shard IOPS blowups).
- Logical/physical separation lets them scale out by shard splits without app changes.
- DBProxy reduces app complexity and centralizes routing, plus can shed load under stress.

## 7. Design decisions & alternatives

### Why “in-house sharding on RDS” vs migrating to a distributed database

📄 From the source: They considered CockroachDB, TiDB, Spanner, Vitess, and NoSQL. They avoided migration risk and leveraged existing expertise on RDS Postgres.

Comparison (high level):

| Option | Pros | Cons | When it’s best |
|---|---|---|---|
| Keep scaling single Postgres | Minimal app change | Eventually hits hard ceilings (IOPS, table size, vacuum pain) | Early stage or moderate growth |
| Vertical partitioning | Great leverage; simpler than sharding | Can’t split giant tables | When bottlenecks are “table groups,” not single tables |
| In-house horizontal sharding on Postgres (Figma) | Leverages existing DB; incremental rollout; rollback; tailored feature set | Complex proxy/query engine; sharded constraints; operational complexity | When you need scale soon and can constrain SQL + data model |
| NewSQL / distributed Postgres (Cockroach/TiDB/Spanner-ish) | Built-in sharding, transactions (varies), operational tooling | Big migration; new failure modes; less control; cost | When you can afford migration and want generality |
| Vitess (MySQL) | Mature sharding ecosystem | Not Postgres; migration complexity | When MySQL is acceptable and sharding is a core need |
| NoSQL | Scale-by-default for simple access patterns | Hard for complex relational joins/constraints; major rewrites | When access patterns are key-value/document-like |

### Why views for logical sharding vs immediate physical moves

| Approach | Pros | Cons |
|---|---|---|
| Logical sharding via views | Safe, reversible, feature-flagged rollout; no data move | View overhead; planner surprises |
| Immediate physical sharding | Directly addresses IOPS/table-size | Highest risk; harder rollback; more moving parts at once |

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Hot shard (hashing misconfigured or key skew) | Per-shard CPU/IOPS metrics; p95 latency spikes on one shard | Tail latency, errors on specific key ranges | Reshard/split; adjust key or routing | Validate distribution; hash correctly; monitor skew |
| Too many scatter-gathers | DBProxy query stats; shard fanout counters | Costs scale with shard count; latency blowups | Refactor queries; add shard key; add indexes | Shadow planning; enforce query subset |
| View changes query plans unexpectedly | Load tests; shadow reads diff; planner stats anomalies | Regressed p95, timeouts | Roll back to base table routing | Query corpus testing; per-query allowlist |
| Topology propagation bug | Proxy logs show mixed topology versions; wrong-shard errors | Incorrect reads/writes; data inconsistency | Freeze topology; roll back to last good version | Invariants; versioning; canary proxies |
| Partial physical shard split | Split orchestration logs; replication lag; shard health checks | Some shard ranges unavailable; partial commits | Re-route back; retry copy; isolate shard | Idempotent split tooling; staged cutover |
| XID wraparound pressure | Postgres warnings; `age(datfrozenxid)` | DB may refuse writes; emergency vacuum | End long txns; vacuum; increase capacity | Autovacuum tuning; avoid long transactions |
| Replication lag / slot holding back vacuum | Replication metrics; `pg_replication_slots` age | Vacuum can’t advance; bloat; wraparound risk | Drop stale slots; rebuild replicas | Slot lifecycle mgmt; alerts |
| Proxy overload | Proxy CPU, queue depth, request rejections | Reduced availability even if DB is fine | Shed load; scale proxy; bypass features | Capacity plan; circuit breakers |

## 9. Critical evaluation

Strengths:
- 📄 From the source: **Incremental de-risking**: logical first, physical later; feature flags and shadow reads.
- 📄 From the source: **Developer ergonomics**: colos and SQL subset preserve most product logic.
- 🧠 Engineering knowledge: **Operational leverage**: reusing RDS knowledge reduces migration risk under tight runway.

Weaknesses / hidden assumptions:
- 🧠 Engineering knowledge: DBProxy becomes a critical system with “database-like” complexity (parsing, planning, rewriting, execution semantics).
- 🧠 Engineering knowledge: Schema evolution becomes harder across shards (they list this as future work).
- 📄 From the source: They intentionally sacrificed **atomic cross-shard transactions**, which pushes correctness complexity into application logic and operational tooling.

Potential improvements (directional, not claiming Figma did/should):
- 🧠 Engineering knowledge: Invest early in “schema change orchestration” (versioned migrations, compatibility checks, per-shard rollout).
- 🧠 Engineering knowledge: Add strong tooling for “query linting” (reject queries that lack shard key in hot paths).
- 🧠 Engineering knowledge: Build automated, continuously validated rollback paths (game days for shard split rollback).

## 10. Interview angle (Staff / Principal)

### How to present this design in an interview

Explain it as “incremental sharding with a safety-first rollout”:
- Start with the scaling limit (multi-TB tables, vacuum, IOPS).
- Show why vertical partitioning isn’t enough.
- Propose “logical first, physical later” to de-risk.
- Introduce DBProxy + topology as the control plane.
- Show how you avoid scatter-gather by enforcing shard-key presence and colocation.
- Close with operational discipline (shadow reads, canaries, fast rollback).

### Follow-up questions (with model answers)

1) **How do you choose a shard key?**  
📄 From the source: Pick keys that appear in most queries and distribute data evenly; Figma used UserID/FileID/OrgID.  
🧠 Engineering knowledge: Validate with production traffic (shadow planning) and distribution analysis (skew, write hotspots).

2) **What happens to foreign keys and unique constraints?**  
📄 From the source: Postgres can’t enforce global FKs/unique indexes across shards; unique often must include shard key.  
🧠 Engineering knowledge: Options include application enforcement, centralized services, or moving to a DB that supports distributed constraints.

3) **How do you prevent scatter-gather from killing you as shard count grows?**  
📄 From the source: Restrict SQL subset; allow joins only within colo and on shard key; use shadow planning to measure coverage.  
🧠 Engineering knowledge: Add query linting, cached/materialized summaries, or dedicated analytics stores for “global” queries.

4) **How do you roll out safely?**  
📄 From the source: Logical sharding with views + feature flags + shadow reads; rollback is a config change.  
🧠 Engineering knowledge: Add canaries, topology versioning, and automated diffing between old/new paths.

5) **What’s the hardest operational part of physical sharding?**  
📄 From the source: 1→N failover introduces partial success failure modes.  
🧠 Engineering knowledge: Ensure atomic cutover at the routing layer, idempotent copy, and strong health gates.

6) **When would you stop and switch to a NewSQL system instead?**  
📄 From the source: They plan to re-evaluate once runway pressure eases.  
🧠 Engineering knowledge: When proxy complexity outweighs migration risk, or when you need features like cross-shard transactions and global secondary indexes.

Common mistakes:
- Picking a shard key without measuring real query shapes (leads to widespread scatter-gather).
- Assuming you can “just rebuild Postgres in the proxy.”
- Ignoring vacuum/XID dynamics (wraparound emergencies show up at scale).
- Making irreversible one-way migrations without battle-tested rollback.

## 11. Key insights & reusable patterns

- **De-risk big migrations by separating concerns**: logical behavior change first, physical data move second.
- **Centralize routing logic**: one DBProxy/topology layer can reduce product-team blast radius.
- **Measure with real traffic**: shadow planning and shadow reads catch issues that tests won’t.
- **Design for rollback**: treat rollback as a first-class requirement, not an emergency hack.
- **Optimize for single-shard requests**: colocation + shard-key discipline is the main scalability lever.

## 12. Common misconceptions

- “Sharding just means adding more databases.”  
Sharding also changes your **consistency model**, **constraints**, and **query capabilities**.

- “We can keep full SQL compatibility.”  
📄 From the source: Full compatibility would make DBProxy resemble Postgres’s query engine. Most teams must pick a subset.

- “Vacuum is a background thing; it won’t affect us.”  
📄 From the source + related docs: At large scale, vacuum and anti-wraparound behavior can become a reliability limiter.

## 13. Revision cheat sheet

- **Vertical partitioning**: move tables to separate DBs; can’t split one table.
- **Horizontal sharding**: split rows across DBs by shard key.
- **Colos**: keep related tables together by the same shard key.
- **Hash routing**: avoids sequential-ID hotspots; hurts range scans.
- **DBProxy**: SQL-aware proxy for parsing/planning/rewriting/routing.
- **Logical vs physical sharding**: safe rollout vs real data movement.
- **Scatter-gather**: the enemy at high shard counts.
- **Vacuum/XID**: why giant tables create maintenance-driven scaling pressure.

## 14. Self-test questions

1) Why can vertical partitioning not solve “one table is too big” problems?
<details><summary>Answer</summary>
Vertical partitioning moves whole tables between databases. If a single table’s size or write rate exceeds a single database’s limits, you must split that table’s *rows* across databases, which is horizontal sharding.
</details>

2) Why does a sequential ID shard key cause hotspots, and how does hashing help?
<details><summary>Answer</summary>
Sequential or timestamp-prefixed IDs concentrate recent writes into a narrow key range. If you route by ranges, one shard gets most new writes. Hashing turns sequential keys into pseudo-random values, spreading writes evenly across shards.
</details>

3) What makes scatter-gather queries expensive as shard count grows?
<details><summary>Answer</summary>
The query touches every shard, so the work scales with the number of shards. It also increases tail latency because the overall latency becomes the max of many shard latencies plus merge overhead.
</details>

4) What is the purpose of “logical sharding via views” before physical sharding?
<details><summary>Answer</summary>
It changes the query-routing behavior in a reversible, feature-flagged way while keeping data in one place. That lets you validate correctness and performance and roll back quickly without moving data.
</details>

5) Why does Postgres need vacuum, and what is XID wraparound?
<details><summary>Answer</summary>
Vacuum reclaims dead tuples and freezes old transaction IDs. Transaction IDs are 32-bit; if they wrap, old rows can appear “from the future” and become invisible. Freezing prevents that by marking old tuples as always-old.
</details>

6) What new correctness failure mode appears when transactions span shards?
<details><summary>Answer</summary>
Partial commit failure: writes to some shards succeed while others fail, so the system can’t rely on Postgres to provide all-or-nothing semantics across shards.
</details>

7) What must topology updates guarantee to keep routing correct?
<details><summary>Answer</summary>
Each logical shard range maps to exactly one physical database, and all proxies converge on a consistent version quickly. Updates should be backwards compatible and safely rollable.
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Background: 100× growth since 2020 | DB stack grew ~100×; 2020 single Postgres; 2022 distributed + vertical partitions | Plain English; Problem §2 |
| Background: vertical partitioning bought runway | Vertical partitioning impactful, stepping stone to sharding | Plain English; Prereq §1.3 |
| Background: tables too large | Multi-TB, billions rows; vacuum reliability impact | Plain English; Problem §2; Prereq §1.1–1.2 |
| Background: RDS IOPS ceiling | Highest-write tables nearing max IOPS | Plain English; Scaling §6 |
| Scaffolding goals: minimize dev impact | Keep devs focused; reduce refactors | Plain English; TL;DR; Design §7 |
| Scaffolding goals: scale out transparently | Future scale-outs need no app changes | Plain English; Solution §3 |
| Scaffolding goals: skip backfills | Avoid months-long backfills | Plain English; Solution §3 |
| Scaffolding goals: incremental + rollbackable | Incremental rollout; rollback after physical sharding | Plain English; Deep dive §5.5/§5.7 |
| Scaffolding goals: strong consistency | Avoid double-writes; near-zero downtime | Plain English; Interview Q4 |
| Exploring options: NewSQL tools | Consider Cockroach/TiDB/Spanner/Vitess | Plain English; Alternatives §7 |
| Exploring options: NoSQL rejected | Complex relational model; NoSQL not viable | Plain English; Alternatives §7 |
| Approach highlights: colos | Shard groups of tables into colos | Plain English; Deep dive §5.1 |
| Approach highlights: logical vs physical | Separate logical rollout from physical split | Plain English; Solution §3; Deep dive §5.5/§5.7 |
| Approach highlights: DBProxy | SQL proxy with parsing + routing + hedging + load-shedding | Plain English; Deep dive §5.3 |
| Approach highlights: shadow readiness | Shadow planning to evaluate shard keys | Plain English; Deep dive §5.4 |
| Approach highlights: full logical replication | Copy full dataset; restrict reads/writes | Plain English; Deep dive §5.8 |
| Shard key constraints | Queries need shard key; constraints depend on shard key | Plain English; Prereq §1.4–1.5 |
| Data model: no single key | Use keys like UserID/FileID/OrgID | Plain English; Deep dive §5.1 |
| Hotspot risk from IDs | Auto-increment/Snowflake IDs hotspot; hash routing | Plain English; Deep dive §5.2 |
| Logical sharding definition | Behave as sharded while data still on one host | Plain English; How it works §4 |
| Views strategy | Use views per shard slice | How it works §4; Deep dive §5.5 |
| Views performance evaluation | Minimal overhead mostly; <10% worst case; shadow reads | Plain English; Deep dive §5.5 |
| Query engine components | Parser, logical planner, physical planner | Plain English; Deep dive §5.3 |
| Scatter-gather explanation | Missing shard key triggers fanout | Prereq §1.5; Deep dive §5.3 |
| SQL subset selection | Use shadow planning; support common 90%; restrict joins | Deep dive §5.3; Deep dive §5.4 |
| Topology system | Dynamic; updates under a second; invariants | Plain English; Deep dive §5.6 |
| Physical sharding operation | Failover from unsharded to sharded; 1→N complexity | Deep dive §5.7 |
| Milestone: Sept 2023 | First sharded table shipped in Sept 2023 | Plain English; TL;DR; Deep dive §5.7 |
| Cutover impact numbers | 10s partial availability on primaries; none on replicas; no regressions | Plain English; TL;DR; Deep dive §5.7 |
| Road ahead list | Schema updates, IDs, cross-shard txns, global indexes, ORM, automation | Plain English; TL;DR; Critical eval §9 |
| Earlier blog: CPU 65% in 2020 | Upwards of 65% CPU at peak | Plain English (related source paragraph) |
| Earlier blog: traffic 3× annually | DB traffic grows ~3× annually | Plain English (related source paragraph) |
| Earlier blog: production partitioning impact | ~30s partial availability; ~2% requests dropped | Plain English (related source paragraph) |
| Earlier blog: post-migration headroom | Largest partition ~10% CPU | Plain English (related source paragraph) |
| Postgres docs: vacuum reasons | reclaim space, stats, visibility map, wraparound | Prereq §1.1–1.2 |
| Postgres docs: wraparound mechanism | 32-bit XID; freezing prevents catastrophe | Prereq §1.2 |

## References

- [How Figma’s databases team lived to tell the scale](https://www.figma.com/blog/how-figmas-databases-team-lived-to-tell-the-scale/)
- [The growing pains of database architecture](https://www.figma.com/blog/how-figma-scaled-to-multiple-databases/)
- [PostgreSQL docs: Routine Vacuuming](https://www.postgresql.org/docs/current/routine-vacuuming.html)
