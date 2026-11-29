# The growing pains of database architecture (Figma) — Explained

> **Source:** [The growing pains of database architecture](https://www.figma.com/blog/how-figma-scaled-to-multiple-databases/) · Figma · April 4, 2023
> **Concept:** 05-databases-storage-and-caching
> **Related sources used:** [PostgreSQL docs — Logical Replication](https://www.postgresql.org/docs/current/logical-replication.html), [PgBouncer docs — Usage & admin commands](https://www.pgbouncer.org/usage.html)
> **Access notes:** Source was accessible via WebFetch. Some blog diagrams are images; recreated as Mermaid based on the surrounding text.
> **Reading time:** ~55 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)
📄 From the source: By 2020, Figma’s infrastructure started hitting “growing pains” from new features, preparing to launch a second product, and more users, with database traffic growing about **3× annually**. Most metadata (permissions, file records, comments) lived in **one big Amazon RDS Postgres** instance, and at peak they saw **upwards of 65% CPU utilization** on that single database. They weren’t saturated yet, but if it happened **Figma would stop working**, and latency would get increasingly unpredictable as they approached the limit.

📄 From the source: They applied tactical fixes to buy about **one more year of runway**:
- Upgrade the database instance (**r5.12xlarge → r5.24xlarge**).
- Add multiple **read replicas** (near-real-time copies that can serve some reads).
- Put **new use cases** on **new databases** to slow growth on the original.
- Add **PgBouncer** (Postgres connection pooler) because connections were in the **thousands**.

📄 From the source: These fixes didn’t fully solve it because **writes** still drove a big portion of utilization, and some reads couldn’t move to replicas due to sensitivity to **replication lag**.

📄 From the source: They explored horizontal scaling. They decided against **NoSQL** and **Vitess (MySQL)** because migration would require complex double reads/writes and major app changes. They decided against a Postgres-compatible managed distributed database because they didn’t want to be the first customer to hit edge cases at their scale. They decided against self-hosting due to high operational cost and training burden.

📄 From the source: They pivoted to **vertical partitioning**: move *groups of tables* to separate databases. This both relieves the original database and creates a path to later **horizontal sharding** of only the hottest table sets.

📄 From the source: To choose tables, they optimized for **impact** and **isolation**. They measured impact using **AAS** by sampling `pg_stat_activity` every **10 ms** and aggregating CPU waits by table. Isolation mattered because moving tables breaks cross-database **atomic transactions**, **foreign keys**, and **joins**.

📄 From the source: Because their Ruby/ActiveRecord stack is dynamic, static analysis couldn’t reliably map code to physical tables. They built **runtime validators** in ActiveRecord, shipped production query/transaction metadata (tables + call sites) to **Snowflake**, and found workloads that consistently touched the same table groups.

📄 From the source: Migration had strict requirements (no downtime): availability impact **< 1 minute**, automated/repeatable, and rollback. They built bespoke tooling. The high-level cutover was: prepare multi-DB apps → replicate tables to a new DB → pause → sync → reroute → resume, with steps **3–6 completing within seconds**.

📄 From the source: They used **PgBouncer** as the control plane. They first split PgBouncer into multiple services and locked DB access behind it (security groups), so routing mistakes were detectable while still safe (both PgBouncers initially pointed to the same DB).

📄 From the source: For replication, they chose **logical replication** (over streaming) because it can replicate a **subset of tables**, can replicate across Postgres **major versions**, and supports **reverse replication** for rollback. Initial copy was scary at their scale (**terabytes**, potentially **days/weeks**). They diagnosed a key bottleneck: destination index maintenance during copy is effectively per-row, so they removed indexes during initial copy and rebuilt after, reducing copy time to **hours**.

📄 From the source: The critical cutover steps were: pause PgBouncer, revoke privileges on old tables, then cancel remaining in-flight queries (typically **a little under 10**). They used **LSNs** to prove the replica had caught up: sample an LSN after writes stop, wait for the replica to replay past it, then stop replication/promote, set up reverse replication, reroute PgBouncer, and resume.

📄 From the source: They ran this operation many times. They moved **2 high-traffic tables** in their first operation, and **50 tables by October 2022**. Each operation saw about **30 seconds** of partial availability impact with about **~2% of requests dropped**. After partitioning, the largest partition’s CPU hovered around **~10%**, and they reduced resources for low-traffic partitions. Longer-term, they added a query routing service to centralize routing, and expect some tables will still need horizontal sharding as they grow (billions of rows, terabytes of disk).

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Amazon RDS | AWS managed database service; in this story it’s the managed Postgres that originally held most metadata. |
| PostgreSQL (Postgres) | Relational database Figma uses; supports read replicas and both streaming and logical replication. |
| Metadata | Non-binary application state like permissions, file records, and comments, as opposed to the “document blob” itself. |
| CPU utilization | How much compute the DB instance is using; high CPU drives queueing and tail-latency spikes. |
| Tail latency | High-percentile latency (p95/p99); gets unstable as utilization approaches saturation. |
| Read replica | A copy of the primary that receives changes asynchronously and can serve (usually) read-only queries. |
| Replication lag | How far behind a replica is relative to primary; makes replica reads potentially stale. |
| PgBouncer | Lightweight connection pooler for Postgres; multiplexes many client connections onto fewer server connections. |
| Connection pooling | Reusing TCP and DB sessions; reduces overhead and DB stress from thousands of connections. |
| Instance class (r5.12xlarge, r5.24xlarge) | AWS EC2/RDS sizing; upgrading buys CPU headroom without changing architecture. |
| Vertical partitioning | Splitting a database by moving groups of tables to separate databases, not splitting tables by key. |
| Horizontal sharding | Splitting one table or keyspace across multiple DB nodes, usually by a shard key. |
| NewSQL | Distributed SQL systems with relational semantics; here, Postgres-compatible managed distributed options. |
| NoSQL | Non-relational databases; moving from Postgres to NoSQL often needs application rewrites and migration complexity. |
| Vitess | Sharding middleware for MySQL; mentioned as an alternative that would require a complex migration from Postgres. |
| Double read / double write | Migration pattern where apps read/write to both old and new stores until cutover is safe. |
| Average Active Sessions (AAS) | “How many sessions are actively running or waiting” on average; used to estimate impact. |
| `pg_stat_activity` | Postgres view of current backend sessions; sampled frequently to attribute activity to tables/queries. |
| CPU wait | Time spent waiting for CPU; used by Figma to approximate query CPU cost while sampling. |
| ActiveRecord | Ruby ORM generating SQL dynamically; makes static analysis of table usage difficult. |
| Runtime validator | Instrumentation that observes real production queries/transactions to map code paths → tables. |
| Snowflake | Cloud data warehouse where Figma shipped query telemetry for analysis. |
| Atomic transaction | All-or-nothing set of changes across tables; lost across DB boundaries unless you add distributed transactions. |
| Foreign key (FK) | Constraint referencing another table; cross-database FK enforcement generally isn’t supported. |
| Join | Query combining rows from multiple tables; cross-database joins are not directly available. |
| Streaming replication | Physical replication in Postgres (WAL shipping / byte-level); typically replicates whole instance. |
| Logical replication | Publish/subscribe replication of changes at table/row level; can replicate a subset of tables. |
| Publication | (Postgres logical replication) named set of tables whose changes are published. |
| Subscription | (Postgres logical replication) configuration on subscriber that pulls from a publication. |
| Initial copy | The initial data snapshot and transfer when a subscription starts replicating a table. |
| Index | Data structure accelerating queries; maintaining indexes during bulk copy can dominate time. |
| Rebuild index | Recreating indexes after bulk load; often much faster than per-row index updates. |
| Reverse replication | Replicating from the “new” DB back to the “old” DB to enable rollback after cutover. |
| LSN (Log Sequence Number) | Pointer into WAL stream; used to tell whether replica has replayed up to a point. |
| Cutover | The moment traffic switches from old DB to new DB for a given table group. |
| Pause/resume (PgBouncer) | PgBouncer admin commands to stop new work briefly (`PAUSE`) and continue (`RESUME`). |
| In-flight queries | Queries already running at cutover time; may need cancellation to reach “no new writes” condition. |
| Privilege revocation | Removing permissions on old DB tables so clients can’t write during the synchronization window. |
| Partial availability impact | Some requests failing briefly during cutover (e.g., a small % dropped). |
| Query routing service | Central service that maps a query/table to the right DB partition, reducing app complexity growth. |
| Headroom | Remaining capacity before saturation; here shown by CPU dropping from ~65% peak to ~10% in big partitions. |

## TL;DR

- **Figma outgrew a single RDS Postgres** instance holding most metadata, seeing ~65% peak CPU and worsening tail latency as traffic grew ~3×/year.
- **Instead of full horizontal sharding**, they chose **vertical partitioning** (move groups of tables into separate databases) to reduce risk and complexity.
- They built **runtime query→table telemetry** (ActiveRecord instrumentation into Snowflake) to pick high-impact, high-isolation tables to move.
- Their migration system used **PgBouncer as the coordination plane** plus **Postgres logical replication** (subset-of-tables replication) with **LSN-based sync** to keep downtime ~seconds.
- They repeatedly cut over in production, moving from **2 to 50 tables**, with ~30s partial impact (~2% requests dropped) and post-split CPU headroom (~10% on largest partition).

## 1. Prerequisites — concepts you need first

### PostgreSQL on RDS: what “one big DB” means
**What it is:** A single Postgres primary instance handling reads/writes for many tables, with storage, CPU, and connections bounded by one machine.  
**Why it matters here:** Figma’s bottleneck was fundamentally “one machine doing too much,” especially on CPU.  
**How it works (tiny example):** If the primary has 32 vCPUs and peak workload consumes 20 vCPUs worth of work, you’ll see ~62.5% CPU. Add bursts and connection churn, and p99 latency climbs even if p50 looks fine.

### Read replicas vs replication lag
**What it is:** Replicas apply changes from the primary asynchronously, then serve reads.  
**Why it matters here:** Figma could not push all reads to replicas because some features require read-your-writes or near-real-time consistency.  
**How it works (tiny example):** User posts a comment (write). If their next page load reads from a replica lagging by 500 ms, the comment “disappears” briefly. Some apps tolerate that; collaborative editing often doesn’t.

### Connection pooling and why PgBouncer helps
**What it is:** Poolers reuse a smaller number of backend DB connections for many client connections.  
**Why it matters here:** Figma had thousands of connections; reducing connection overhead stabilizes DB performance and simplifies cutovers.  
**How it works (tiny example):** 4,000 app connections multiplexed onto 400 server connections. The DB sees 400 active sessions instead of 4,000, reducing memory and CPU spent managing connections.

### Vertical partitioning vs horizontal sharding
**What it is:** Vertical partitioning splits by tables (or table groups). Horizontal sharding splits within a table by key ranges/hashes.  
**Why it matters here:** Figma chose vertical partitioning as a lower-risk first step that still unlocks future horizontal sharding.  
**How it works (tiny example):**
- Vertical: move `comments` tables to `db_comments`, keep `files` tables on `db_main`.
- Horizontal: split `comments` into `comments_0..N` by `file_id % N`.

### What you lose when tables move to another database
**What it is:** Database-level guarantees (FKs, joins, cross-table ACID) typically don’t work across database boundaries.  
**Why it matters here:** “Isolation” is about minimizing cross-table invariants that used to be enforced by the DB.  
**How it works (tiny example):** A transaction that inserts a comment and increments a counter in another table can’t be one atomic commit across two DBs unless you build distributed transactions or compensate.

### Logical replication and LSNs (the “synchronization proof”)
**What it is:** Postgres logical replication publishes table changes and subscribers apply them in order; LSNs identify a point in the WAL stream.  
**Why it matters here:** Figma used logical replication to copy only selected tables, then used LSNs to prove the replica had caught up before cutover.  
**How it works (tiny example):** Sample `lsn_cutover = 0/16B6C50` on publisher after writes stop. Wait until subscriber reports replay >= `lsn_cutover`. Only then switch traffic.

## 2. The problem

📄 From the source: Figma’s early architecture used a single, large RDS Postgres database for most metadata. Traffic was growing ~3×/year, and by 2020 they observed ~65% peak CPU utilization.

📄 From the source: Approaching saturation threatened availability (“if DB saturated, Figma stops working”) and caused unpredictable latency that harms core user experience.

📄 From the source: Tactical mitigations (bigger instance, read replicas, PgBouncer, new DBs for new use cases) bought time but didn’t solve the core issue because:
- A large part of utilization was **writes**, not just reads.
- Replica reads were constrained by **replication lag sensitivity**.

📄 From the source: They needed a solution that:
- Offloaded both reads and writes from the original DB.
- Could be deployed with minimal downtime (target **< 1 minute** impact).
- Was safe enough to repeat many times as they kept splitting tables out.

## 3. The solution at a glance

```mermaid
flowchart LR
  A["Apps (Ruby backends)"] --> PB0["PgBouncer: main"] --> DB0["DB0 (original)"]
  A --> PBX["PgBouncer: partition X"] --> DBX["DBX (new partition)"]
  DB0 -->|"logical repl (subset tables)"| DBX
  DBX -->|"reverse repl (rollback)"| DB0
  A --> V["ActiveRecord validator"] --> S["Snowflake"] --> AAS["AAS analysis"]
```

📄 From the source: They used **vertical partitioning**: move table groups into separate databases. To do it without downtime, they built tooling that (a) chooses good tables to move using production telemetry and (b) migrates those tables using **logical replication** while coordinating cutover through **PgBouncer**, proving sync using **LSNs**, and keeping rollback available via **reverse replication**.

## 4. How it works — step by step

### Running example (one partition cutover)

💭 Assumption / hypothetical: Suppose Figma identifies a “comments” workload that is high impact and relatively isolated:
- Tables: `comments`, `comment_mentions`, `comment_threads`
- Primary key: `comment_id`
- Typical request: “load comments for file \(F\)” and “post a new comment”

We’ll partition these tables out of `DB0` into a new `DBX`.

### End-to-end cutover flow (what actually happens)

📄 From the source: The overall operation is “prepare → replicate → brief pause → sync check → reroute → resume,” with the critical pause steps finishing in seconds.

1. **Instrument usage:** 📄 runtime validators (ActiveRecord) → Snowflake, then compute AAS and stable table groups.
2. **Pick a candidate:** 📄 high impact (AAS) and high isolation (few cross-table invariants).
3. **Deploy multi-DB apps:** 📄 apps can route queries to different DBs based on table.
4. **Partition PgBouncer first:** 📄 multiple PgBouncer services + SGs; both still point to DB0 so misroutes are detectable but safe.
5. **Provision DBX:** 🧠 create schema for moved tables.
6. **Start logical replication:** 📄/🧠 publication on DB0 for moved tables, subscription on DBX (subset-of-tables).
7. **Accelerate initial copy:** 📄 drop indexes on DBX during initial sync, rebuild after.
8. **Catch up:** 📄 wait until lag is near 0.
9. **Pause & quiesce:** 📄/🧠 PgBouncer `PAUSE`, revoke privileges on old tables, then cancel remaining in-flight queries (typically <10).
10. **LSN sync proof:** 📄 sample LSN on DB0 after writes stop, wait until DBX replay >= that LSN.
11. **Promote + rollback:** 📄 stop replication, make DBX writable, start reverse replication back to DB0.
12. **Reroute + resume:** 📄 update PgBouncer routing to DBX and `RESUME`.

### Sequence diagram (cutover in production)

```mermaid
sequenceDiagram
  participant App as Apps
  participant PB as PgBouncer
  participant Old as DB0
  participant New as DBX
  PB->>PB: PAUSE
  Old->>Old: Revoke privileges, cancel in-flight (<10)
  Old->>Old: Sample cutover LSN
  New->>New: Wait replay >= LSN
  Old-->>New: Stop replication
  New-->>Old: Start reverse replication
  PB->>PB: Route moved tables to DBX, RESUME
```

## 5. Deep dive — internals

### Selecting tables with impact and isolation

In simple terms: **Move the tables that burn the most DB time, but don’t “glue” your schema together.**

📄 From the source: Figma used two criteria: impact and isolation.

💭 Assumption / hypothetical (worked example): Imagine you compute these two signals for candidate table groups:

| Candidate table group | AAS share (impact) | Coupling score (isolation) | Why it’s a good/bad first move |
|---|---:|---:|---|
| `comments*` | 35% | 2/10 | High CPU share and mostly self-contained read/write paths |
| `permissions*` | 25% | 9/10 | High impact but tightly linked to everything, moving it forces big rewrites |
| `notifications*` | 10% | 3/10 | Easy to isolate but low impact, not worth first |
| `files*` | 30% | 8/10 | Very impactful but highly connected (lots of joins, txns) |

#### Impact: attributing load with AAS

In simple terms: **Estimate “how busy the DB is” and attribute that time to tables/queries.**

📄 From the source: They used AAS derived by sampling `pg_stat_activity` every 10 ms, looking for CPU waits, and aggregating by table.

🧠 Engineering knowledge: This is a pragmatic approach because:
it uses existing DB introspection (`pg_stat_activity`), frequent sampling approximates “how long queries occupy a backend,” and grouping by table highlights where effort pays off most.

💭 Assumption / hypothetical: If `comments` queries contribute 12 AAS out of 32 AAS total, moving them could reclaim ~37.5% of load (if nothing else shifts).

#### Isolation: minimizing cross-table coupling

In simple terms: **The DB used to enforce correctness for you; after partitioning, you have to enforce it yourself.**

📄 From the source: Moving tables to a different database removes:
- Atomic transactions across the boundary
- Foreign keys across the boundary
- Joins across the boundary

🧠 Engineering knowledge: Common patterns to restore these capabilities (each adds complexity):
- Replace joins with **application-side joins** (multiple queries + merge).
- Replace FK enforcement with **application validation** or periodic checks.
- Replace cross-DB atomicity with **sagas** (compensating actions) or careful idempotent workflows.

### Why ActiveRecord made it hard (and why runtime telemetry worked)

In simple terms: **Dynamic ORM-generated SQL hides which tables are actually used. Measure production instead.**

📄 From the source: Ruby + ActiveRecord made static analysis unreliable for mapping code paths to concrete tables.

📄 From the source: They built runtime validators integrated with ActiveRecord and shipped production query/transaction metadata (including call site and tables involved) into Snowflake.

🧠 Engineering knowledge: A good “table usage log” usually includes:
request context, query fingerprint (normalized SQL), tables touched, and transaction boundaries (which queries co-occur in one transaction).

💭 Assumption / hypothetical: With that data you can compute “table co-occurrence graphs”:

```mermaid
flowchart TD
  C["comments"] --- T["comment_threads"]
  C --- M["comment_mentions"]
  C --- F["files"]
  P["permissions"] --- F
  style F stroke-dasharray: 5 5
```

If `comments` mostly co-occurs with its own subgraph and only lightly with `files`, it’s a better partition candidate than `permissions`, which may be “central” to many transactions.

### PgBouncer as the cutover control plane

In simple terms: **Make PgBouncer the only door to the database, then switch which room the door leads to.**

📄 From the source: They created separate PgBouncer services and used security groups to ensure only PgBouncer could connect directly to databases.

📄 From the source: They partitioned PgBouncer first to de-risk application routing mistakes (both PgBouncers initially pointed to the same DB).

🧠 Engineering knowledge: This is powerful because it reduces coordination scope:
instead of coordinating thousands of app processes, you coordinate a small number of PgBouncer nodes while apps keep using stable endpoints.

📄 From the source + 🧠 Engineering knowledge (PgBouncer docs): PgBouncer provides admin commands like:
`PAUSE` (stop serving new connections) and `RESUME` (continue).

Here is a conceptual “three-stage” state progression based on the blog’s images:

```mermaid
flowchart LR
  A0["S0 Apps"]-->PB0["S0 PgBouncer"]-->DB0["S0 DB0 (all tables)"]
  A1["S1 Apps"]-->PB1["S1 PB main"]-->DB0
  A1-->PB2["S1 PB part X"]-->DB0
  A2["S2 Apps"]-->PB3["S2 PB main"]-->DB0b["S2 DB0 (remaining)"]
  A2-->PB4["S2 PB part X"]-->DBX["S2 DBX (moved)"]
```

### Logical replication: why it fit, and what makes initial copy slow

In simple terms: **Logical replication lets you copy only some tables and keep applying changes in order.**

📄 From the source: They chose logical replication because it supports:
- Subset-of-tables replication
- Cross-major-version replication (helpful for upgrades)
- Reverse replication for rollback

🧠 Engineering knowledge (worked example): The “subset-of-tables” part is easiest to visualize as publish/subscribe for a specific table set:

```mermaid
flowchart LR
  Pub["DB0 publisher"] -->|"publication (moved tables)"| Sub["DBX subscriber"]
  Pub -->|"stream ordered changes"| Sub
```

💭 Assumption / hypothetical (what this looks like conceptually in SQL):

```sql
-- On DB0 (publisher)
CREATE PUBLICATION pub_comments FOR TABLE comments, comment_mentions, comment_threads;

-- On DBX (subscriber)
CREATE SUBSCRIPTION sub_comments
  CONNECTION 'host=db0 ... dbname=main user=repl password=...'
  PUBLICATION pub_comments;
```

🧠 Engineering knowledge (Postgres docs): Logical replication is publish/subscribe:
- A **publication** on the publisher defines what changes to stream.
- A **subscription** on the subscriber pulls an initial snapshot and then streams ongoing changes.

#### Why initial copy can be “days/weeks” at TB scale

In simple terms: **If you update indexes per row while ingesting billions of rows, indexes dominate time.**

📄 From the source: Figma found logical replication’s slow initial copy was largely due to destination index maintenance being done “one row at a time.”

🧠 Engineering knowledge: Bulk-loading into a table with indexes can be slow because:
every inserted row must be inserted into each index B-tree, producing CPU-heavy work and expensive random I/O patterns.

📄 From the source: Their mitigation: remove indexes before initial copy, then rebuild afterwards, reducing copy time to hours.

💭 Assumption / hypothetical (why this can be dramatic): If each row insert costs:
~1 unit for heap insert plus ~4 units for index maintenance, then dropping indexes can cut per-row work by ~5× during initial load (and rebuilding later is bulk-optimized).

### Coordinating the “critical steps” safely

In simple terms: **Stop writes briefly, wait for replica to catch up, then switch routing.**

📄 From the source: Their data partitioning phase only needed coordination across a few PgBouncer nodes, not thousands of app nodes.

#### Quiescing: making “no new writes” true

In simple terms: **You can’t prove “caught up” while writes keep happening.**

📄 From the source: They paused PgBouncer, revoked client privileges on old tables, then canceled remaining in-flight queries after a grace period (typically canceling a little under 10).

🧠 Engineering knowledge: These steps form a layered safety net:
PgBouncer pause blocks new work, privilege revocation blocks stragglers, and canceling in-flight queries bounds the time spent waiting for long transactions.

#### Synchronization proof with LSNs

In simple terms: **Pick a point in the old DB’s write-ahead log and wait until the new DB has replayed past it.**

📄 From the source: They sample an LSN on the original once there are no new writes, then wait for the replica to replay past that LSN. Then the two DBs are identical.

```mermaid
flowchart TD
  Old["DB0: sample cutover LSN"] --> Ok["Wait until DBX replay >= LSN"]
  New["DBX: replay position"] --> Ok
```

🧠 Engineering knowledge: The important subtlety is ordering:
- First, you ensure there are no new writes that could advance the “truth.”
- Then, the sampled LSN becomes a stable target.
- Waiting for replay past that target ensures all earlier commits are present.

### Rollback with reverse replication

In simple terms: **Keep the old DB warm so you can switch back quickly if needed.**

📄 From the source: They set up reverse replication from the new DB back to the original, activated after the original stopped receiving traffic, so rollback is possible.

🧠 Engineering knowledge (visual): After cutover, reverse replication makes the old DB a “standby copy” for the moved tables:

```mermaid
flowchart LR
  App["Apps"]-->PB["PgBouncer"]-->New["DBX (live)"]
  New-->|"reverse repl"|Old["DB0 (standby)"]
  Old-. "rollback = route PB to DB0" .->PB
```

🧠 Engineering knowledge: Rollback planning should answer:
how long reverse replication is kept, what happens to writes during rollback, and what you do if rollback fails halfway.

💭 Assumption / hypothetical: A common operational approach is “short rollback window” (e.g., hours/days) where reverse replication stays on until confidence is high, then it is removed to reduce ongoing complexity.

### Living with many databases: routing complexity and the next step

In simple terms: **Splitting DBs reduces load, but increases “where do I query?” complexity.**

📄 From the source: They introduced a query routing service to centralize and simplify routing logic as they add more partitions.

🧠 Engineering knowledge (worked example): A routing service turns “every app hardcodes mappings” into “one place owns the mapping.”

```mermaid
flowchart LR
  App["App"]-->Router["Routing svc"]
  Router-->|"comments* -> DBX"|PBX["PgBouncer DBX"]
  Router-->|"* -> DB0"|PB0["PgBouncer DB0"]
```

💭 Assumption / hypothetical: The mapping can be as simple as a versioned table:

| Table pattern | Destination |
|---|---|
| `comments*` | `DBX` |
| `*` | `DB0` |

🧠 Engineering knowledge: Without central routing, complexity grows quickly:
- Each app needs a mapping: table → DB partition.
- Each new partition forces coordinated config changes in many services.
- Debugging becomes “which DB did this query hit?”

Central routing can also enable guardrails (deny misroutes, enforce migrations) and observability (per-partition metrics).

## 6. Scaling & performance math

📄 From the source: Before, peak CPU was up to ~65% on one big DB. After multiple partitions, the largest partition hovered around ~10% CPU, and they reduced resources for low-traffic partitions.

🧠 Engineering knowledge: CPU utilization by itself doesn’t fully describe capacity, but it’s a strong proxy for “how close are we to the knee of the latency curve.”

### What does splitting buy you? (simple math)

💭 Assumption / hypothetical: Suppose the original DB peak CPU is 65%. If you move table groups that account for 70% of the CPU work into partitions, the “main” DB CPU could drop to:
- \(0.65 \times (1 - 0.70) = 0.195\) → ~19.5% peak CPU

This is the *best case* where nothing else shifts.

🧠 Engineering knowledge: In reality, CPU doesn’t scale linearly because:
- Some overhead remains on the main DB (shared tables still used by many requests).
- Some queries get slower (app-side joins, extra round trips).
- Caches change (buffer cache partitioned across instances).

### Why tail latency improves disproportionately

🧠 Engineering knowledge: Queueing theory intuition:
- As utilization \( \rho \) approaches 1, waiting time rises superlinearly.
- Moving from 65% to 20% utilization can reduce p99 far more than “3×” because you avoid long queues.

### 10× and 100× growth: what changes

📄 From the source: Vertical partitioning isn’t the end state. Some tables have billions of rows / TBs and will hit limits individually.

🧠 Engineering knowledge: At 10× you keep partitioning and routing becomes a primary bottleneck; at 100×, the hottest individual tables typically need **horizontal sharding** or redesign.

## 7. Design decisions & alternatives

📄 From the source: Figma rejected NoSQL / Vitess due to migration complexity and app changes; rejected managed distributed Postgres due to risk of hitting uncharted scale issues; rejected self-hosting due to operational cost and distraction.

### Comparison table (why vertical partitioning was a good “first big step”)

| Option | What you gain | What you pay | When it’s a good fit |
|---|---|---|---|
| Vertical partitioning (chosen) | Quick load reduction, keeps Postgres semantics within each partition, incremental rollout | Cross-DB joins/transactions break, more DB endpoints, routing complexity | When you can isolate table groups and need immediate headroom with moderate risk |
| Horizontal sharding (distributed Postgres/NewSQL) | Single logical DB abstraction, scales a table across many nodes | Operational complexity, tricky failure modes, vendor lock-in or self-host burden | When single-table limits dominate and you can invest in a platform team |
| Read replicas + caching only | Cheap for reads, minimal app change | Doesn’t help write-heavy load; lag breaks semantics | When workload is read-mostly and tolerates staleness |
| Move to NoSQL | Horizontal scalability for some access patterns | Big app rewrite, loss of relational constraints, migration risk | When access patterns are key-value/document and relational semantics aren’t critical |
| Vitess (MySQL) | Mature sharding tooling (for MySQL) | Engine change, double read/write migration, SQL differences | When you already use MySQL or are willing to switch and invest |

### Key design insight

🧠 Engineering knowledge: Vertical partitioning is often a **high-leverage stepping stone** because it forces clear workload boundaries, creates the operational tooling you’ll later reuse for sharding, and lets you shard only what’s truly hot.

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Logical replication falls behind or breaks during initial copy | Replication lag metrics, subscription errors | Cutover delayed; risk if you must restart a long copy | Restart subscription/copy; possibly resnapshot | Automate health checks; minimize restart cost (Figma reduced days→hours) |
| Wrong routing configuration (queries go to wrong DB) | PgBouncer stats, app errors, “table not found” signals | Errors or inconsistent reads/writes | Revert routing to DB0; fix app routing | Two-phase PgBouncer-first approach so misroutes are visible but not fatal |
| In-flight long transaction prevents quiescing | PgBouncer queueing, DB locks, long query logs | Cutover window stretches; more dropped requests | Cancel offending queries; retry cutover | Keep queries short; enforce statement timeouts on moved workloads |
| Privilege revocation incomplete (a writer still writes) | Audit logs, unexpected WAL advance, LSN never stabilizes | Can’t prove sync; risk of data drift | Extend pause; find and stop rogue writer | Ensure DB access only via PgBouncer; strict IAM/SG rules |
| LSN sync check bug / wrong LSN sampled | Cutover validation mismatch; post-cutover data inconsistencies | Data loss risk | Roll back using reverse replication (if still valid) | Build automated “sync proof” and test in staging with fault injection |
| Reverse replication conflict | Replication conflicts/errors | Rollback may fail or be incomplete | Manual reconciliation; choose forward fix | Keep reverse replication window short; constrain writes; monitor conflicts |
| Partition DB overloads (hot tables moved but still too big) | CPU/I/O/disk metrics per partition | Performance issues localized to that partition | Scale up that partition; consider sharding within that table set | Use AAS/telemetry to predict; plan next step (horizontal sharding) |
| Too many partitions increases operational load | Oncall toil, routing bugs, config drift | Slow iteration, more incidents | Central routing service rollout | Standardize tooling, templates, and metrics per partition |

🧠 Engineering knowledge: Operationally, you want a “partition playbook”:
pre-flight checks (replication, lag, indexes), a cutover checklist (pause/revoke/cancel/LSN/route), and post-flight checks (errors, latency, data sanity).

## 9. Critical evaluation

**Strengths**
- 📄 From the source: Achieved meaningful headroom while maintaining reliability, with repeatable operations and small availability impact.
- 🧠 Engineering knowledge: Two-phase “PgBouncer first” is a clever risk reduction technique: you validate routing correctness before the data move.
- 🧠 Engineering knowledge: Building “shard tooling” early (even for vertical partitions) is exactly how large systems avoid one-off migrations.

**Weaknesses / hidden costs**
- 🧠 Engineering knowledge: Cross-partition queries become slower and harder (multiple round trips, app-side joins).
- 🧠 Engineering knowledge: Correctness invariants formerly enforced by the DB (FKs, atomic updates) migrate into application logic, where bugs are easier to introduce.
- 🧠 Engineering knowledge: More DBs means more:
  - Schema migrations to coordinate
  - Backups/restore plans
  - Monitoring dashboards
  - Capacity planning

**Improvements / follow-ons**
- 📄 From the source: They introduced a query routing service; this is a key step to keep complexity from exploding.
- 🧠 Engineering knowledge: Next useful steps often include:
  - Per-partition SLOs and standardized dashboards
  - Automated verification (“shadow reads” or checksum comparisons during replication)
  - Guardrails in routing service (deny unexpected table access)

## 10. Interview angle (Staff / Principal)

### How to present this design in an interview

Explain it as a staged risk-managed migration:
- **Problem framing:** single DB nearing a reliability cliff; traffic growing fast; no downtime allowed.
- **Decision:** choose vertical partitioning as a low-risk high-leverage approach.
- **Key enablers:** workload measurement (AAS + runtime telemetry), safe cutover mechanism (PgBouncer pause + LSN sync), rollback path (reverse replication).
- **Outcome:** repeated partitions with bounded impact and improved headroom.

### Follow-up questions (with model answers)

**Q1: Why not just keep scaling up (bigger instance forever)?**  
<details><summary>Answer</summary>
📄 From the source: They upgraded to the largest available instance as a tactical fix, but that only buys time.  
🧠 Engineering knowledge: Vertical scaling hits hard ceilings (largest instance), and reliability risk rises as you approach saturation; architecture must change to keep tail latency and availability stable.
</details>

**Q2: Why did they care about “isolation” so much?**  
<details><summary>Answer</summary>
📄 From the source: Because cross-database moves break atomic transactions, FKs, and joins.  
🧠 Engineering knowledge: If the tables are tightly coupled, the rewrite cost and correctness risk skyrocket. Isolation reduces the surface area where you must re-implement relational guarantees.
</details>

**Q3: What makes PgBouncer a good place to control cutover?**  
<details><summary>Answer</summary>
📄 From the source: It let them pause/reroute traffic and de-risk routing mistakes by virtual partitioning first.  
🧠 Engineering knowledge: It centralizes coordination. Changing a few PgBouncer nodes is far safer than coordinating thousands of app instances, and it gives strong observability over connection/query behavior.
</details>

**Q4: Why logical replication instead of streaming replication?**  
<details><summary>Answer</summary>
📄 From the source: Logical replication can replicate only a subset of tables, can replicate across major versions, and supports reverse replication for rollback.  
🧠 Engineering knowledge: Streaming replication is physical and typically whole-instance; it’s great for HA read replicas, but not for “move these 50 tables over there.”
</details>

### Common mistakes candidates make

- Treating “add read replicas” as a universal fix (it doesn’t solve write load or lag-sensitive semantics).
- Hand-waving cutover correctness (“we’ll just switch traffic”) without explaining quiescing + a proof like LSN.
- Underestimating the ongoing cost of “N databases” (tooling, routing, deploy coordination).

## 11. Key insights & reusable patterns

- **Two-phase migration reduces blast radius:** split routing first (safe), then move data (critical).
- **Measure real workload boundaries:** runtime telemetry beats static analysis in dynamic stacks.
- **Prove synchronization, don’t assume it:** LSN-based cutover checks are a crisp safety contract.
- **Build for the next step:** vertical partitioning tooling becomes the foundation for future horizontal sharding.

## 12. Common misconceptions

- **“Vertical partitioning is the end state.”** 📄 Some tables still hit single-table limits, so horizontal sharding/redesign may still be needed.
- **“Read replicas solve scaling.”** 📄 They don’t solve write-heavy load, and lag-sensitive reads may not be movable.
- **“Lag near 0 means it’s safe to cut over.”** 🧠 You still need a synchronization proof (e.g., LSN) after writes stop.

## 13. Revision cheat sheet

- **Goal:** reduce instability risk from a saturated single DB while avoiding downtime.
- **Chosen approach:** vertical partitioning (move table groups into separate DBs).
- **Table selection:** high impact (AAS) + high isolation (few cross-table invariants).
- **Safety mechanism:** PgBouncer is the choke point + two-phase (PgBouncer split, then data).
- **Replication:** Postgres logical replication for subset-of-tables + cross-version + reverse replication.
- **Cutover proof + key optimization:** sample LSN after writes stop and rebuild destination indexes after bulk copy.

## 14. Self-test questions

1) Why can p99 latency get worse even if CPU is “only” 65%?  
<details><summary>Answer</summary>
🧠 Engineering knowledge: At higher utilization, queueing grows nonlinearly; small bursts create long waits. You see unpredictable tail latency even if average metrics look acceptable.
</details>

2) What is the key difference between vertical partitioning and horizontal sharding?  
<details><summary>Answer</summary>
Vertical partitioning moves table groups to separate DBs. Horizontal sharding splits a single table’s rows across many DBs by a shard key.
</details>

3) What database features do you lose when you move tables across databases?  
<details><summary>Answer</summary>
📄 From the source: atomic transactions across DBs, foreign key validation across DBs, and joins across DBs.
</details>

4) Why did Figma instrument ActiveRecord at runtime instead of using static code analysis?  
<details><summary>Answer</summary>
📄 From the source: Ruby and ActiveRecord are dynamic, making static analysis unreliable for mapping queries to physical tables. Runtime telemetry shows the truth from production execution.
</details>

5) Why is “replication lag near 0” not sufficient to cut over safely?  
<details><summary>Answer</summary>
🧠 Engineering knowledge: Because writes may still be happening. You need a stable target (like an LSN sampled after writes stop) to prove the replica has applied all changes up to that point.
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Intro (2020 growing pains) | Growth from new features, second product, more users | 📰 plain English; §2 |
| Traffic growth | DB traffic grows ~3× annually | 📰 plain English; TL;DR; §2 |
| Single RDS Postgres | One large RDS DB stores most metadata | 📰 plain English; §2 |
| Metadata examples | Permissions, file info, comments | 📰 plain English; Keywords |
| Peak CPU number | Upwards of 65% CPU at peak | 📰 plain English; §2; §6 |
| Saturation risk | If DB saturated, Figma stops working | 📰 plain English; §2 |
| Tactical fix: upgrade | r5.12xlarge → r5.24xlarge | 📰 plain English; Keywords |
| Tactical fix: read replicas | Multiple read replicas for reads | 📰 plain English; Prereq “read replicas” |
| Tactical fix: new DBs | New DBs for new use cases | 📰 plain English; §2 |
| Tactical fix: PgBouncer | Add PgBouncer, thousands of connections | 📰 plain English; Prereq pooling; Deep dive PgBouncer |
| Limitation: writes heavy | Writes contribute significant utilization | 📰 plain English; §2 |
| Limitation: lag sensitivity | Not all reads can move due to replication lag | 📰 plain English; Prereq lag |
| Exploring options | Consider horizontal scaling; managed not Postgres-compatible | 📰 plain English; §7 |
| Reject NoSQL/Vitess | Complex double read/write and app changes | 📰 plain English; §7 table |
| Reject managed NewSQL | Risky being first at that scale | 📰 plain English; §7 |
| Reject self-hosting | High upfront ops/training cost | 📰 plain English; §7 |
| Pivot: vertical partitioning | Split by moving tables into separate DBs | 📰 plain English; §3; Prereq |
| Benefits | Relieve now; path to future horizontal sharding | 📰 plain English; §7 insights |
| Table selection factors | Impact + isolation | 📰 plain English; Deep dive selection |
| AAS method | Sample pg_stat_activity every 10 ms, CPU waits, aggregate by table | 📰 plain English; Deep dive AAS |
| Isolation costs | Lose atomic txns, FKs, joins across DBs | 📰 plain English; Prereq; Deep dive isolation |
| Stack challenge | Ruby + ActiveRecord makes static analysis hard | 📰 plain English; Deep dive telemetry |
| Runtime validators | Hook into ActiveRecord, send query/txn info to Snowflake | 📰 plain English; Deep dive telemetry |
| Migration constraints | No downtime, coordinate thousands of instances | 📰 plain English; §2; §4 |
| Migration goals | <1 min impact, repeatable, rollback | 📰 plain English; §2 |
| Bespoke solution | Build their own | 📰 plain English; §2 |
| High-level steps | Prepare, replicate, pause, sync, reroute, resume | 📰 plain English; §4 flow |
| Steps 3–6 timing | Complete within seconds | 📰 plain English; §4 |
| PgBouncer de-risking | Split PgBouncer services first; security groups force PgBouncer-only access | 📰 plain English; Deep dive PgBouncer |
| Logical vs streaming replication | Two options; chose logical | 📰 plain English; Deep dive replication |
| Reasons for logical replication | Subset tables, cross-version, reverse replication | 📰 plain English; Deep dive replication |
| TB-scale copy problem | Initial copy could take days/weeks | 📰 plain English; Deep dive initial copy |
| Index bottleneck | Indexes updated one row at a time | 📰 plain English; Deep dive initial copy |
| Index rebuild improvement | Drop indexes then rebuild, copy becomes hours | 📰 plain English; Deep dive initial copy |
| Reverse replication | Replicate back to original after cutover for rollback | 📰 plain English; Deep dive rollback |
| Two-phase coordination | PgBouncers then data so critical step touches few nodes | 📰 plain English; §4; Deep dive coordination |
| Cutover details | Pause PgBouncer, revoke privileges, cancel remaining queries | 📰 plain English; §4; Deep dive coordination |
| Canceled queries count | Typically cancel a little under 10 | 📰 plain English; §4; Deep dive quiescing |
| Sync proof | Use LSNs to ensure identical data | 📰 plain English; Prereq LSN; Deep dive LSN |
| Procedure summary | Stop replication, promote, reverse repl, resume routing | 📰 plain English; §4; sequence diagram |
| Production results | Many successful operations, 2 tables first, 50 tables by Oct 2022 | 📰 plain English; TL;DR |
| Availability impact | ~30s partial impact, ~2% requests dropped | 📰 plain English; TL;DR |
| Headroom outcome | Largest partition ~10% CPU; reduce lower-traffic resources | 📰 plain English; §6 |
| Future work | Routing service, eventual horizontal sharding for hot tables | 📰 plain English; Deep dive routing; §6 10×/100× |

## References

- Figma engineering blog: [The growing pains of database architecture](https://www.figma.com/blog/how-figma-scaled-to-multiple-databases/)
- PostgreSQL documentation: [Chapter 29. Logical Replication](https://www.postgresql.org/docs/current/logical-replication.html)
- PgBouncer documentation: [Usage & administration commands](https://www.pgbouncer.org/usage.html)

