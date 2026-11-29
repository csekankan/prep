# The Great Re-shard (Notion) — Explained

> **Source:** [The Great Re-shard: adding Postgres capacity (again) with zero downtime](https://www.notion.com/blog/the-great-re-shard) · Notion · July 17, 2023
> **Concept:** 05-databases-storage-and-caching
> **Related sources used:** [Herding elephants: Lessons learned from sharding Postgres at Notion](https://www.notion.com/blog/sharding-postgres-at-notion) · [PostgreSQL docs: Logical Replication](https://www.postgresql.org/docs/current/logical-replication.html)
> **Access notes:** Fully accessible via WebFetch (no paywall). Images were described and re-created as diagrams.
> **Reading time:** ~55 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: Earlier in 2023, Notion replaced (“swapped out”) its live Postgres cluster backing Notion workspaces with a larger one **without downtime**. The goal was to add headroom after traffic growth made the previous generation risky.
📄 From the source: Notion’s app servers talk to Postgres through a **proxy layer**: **PgBouncer** (a Postgres connection pooler). App servers connect to PgBouncer; PgBouncer connects to Postgres; Postgres executes queries and returns results.
📄 From the source: Notion has multiple essential database clusters, but this post focuses on the cluster that stores workspace content, called **“space shards.”**
📄 From the source: Before this project, **space shards = 32 databases**. They store “all the content generated inside a Notion workspace,” including **blocks**, **comments**, and **collections** (Notion databases).
📄 From the source: Data is **partitioned by workspace ID**. A workspace is assigned a random unique ID (a **UUID**) when created, and that ID maps the workspace to **one** of the 32 shards. After that, all data for that workspace stays on that shard to keep the user experience fast (locality, no cross-shard joins for most reads).
📄 From the source: By late 2022, Notion was **running out of headroom** on those 32 databases:

- 📄 From the source: Some shards exceeded **90% CPU utilization** at peak.
- 📄 From the source: Many were nearing full utilization of provisioned disk bandwidth (**IOPS**).
- 📄 From the source: They were hitting **connection limits** scaling PgBouncer.
📄 From the source: With an anticipated New Year spike (historically big spikes in sign-ups and usage), they believed they were at risk and needed to increase capacity quickly and safely.
📄 From the source: They chose **horizontal re-sharding** (splitting shards into smaller shards) over scaling up to bigger machines (vertical scaling). Reasons:

- 📄 From the source: Vertical scaling would hit the same ceiling again later; horizontal scaling is the eventual destination anyway.
- 📄 From the source: More machines lets them **tune instances** to their traffic, since load differs shard-to-shard. Vertical scaling doesn’t help unevenness.
📄 From the source: After capacity planning, they decided to **triple** the fleet from **32 to 96** database instances (3×). The promise: CPU and IOPS drop a lot, leaving headroom for the spike and “many months into the future.”
📄 From the source: They also used **smaller instances and disks** per shard to control cost. Example they give: no need to triple disk because disk size can be increased later and disk capacity wasn’t the current bottleneck.
📄 From the source: The rest of the post covers two implementations:

1. 📄 From the source: Horizontally re-sharding the Postgres fleet.
2. 📄 From the source: A “detour” to shard PgBouncer itself (their connection pool layer), because the initial plan would blow up downstream connections.

### What “3× more shards” meant in their specific architecture

📄 From the source: Notion’s sharded Postgres design (from their previous architecture) already partitions data inside each physical database into **15 logical schemas** per database.
📄 From the source: To spread load across more machines, they **divided the logical schema partitions across more machines**. With a 3× scale factor:

- 📄 From the source: **15 schemas per shard → 5 schemas per shard**
- 📄 From the source: **32 databases → 96 databases**

So conceptually, each old shard’s 15 schemas become three groups of 5 schemas, each group moved to a new physical database.

### How they copied data while staying “live”

📄 From the source: After provisioning the new databases, they copied all production data into them while continuing to serve production traffic.
📄 From the source: They used **built-in Postgres logical replication** to:

- copy historical data (“initial copy”) from old shards to new shards, and
- continuously apply new changes so the new shards stayed in sync.
📄 From the source: Their tooling:

- On each existing (old) database, they created **3 Postgres publications**.
  - 📄 From the source: Each publication covered **5 logical schemas** worth of tables.
  - 📄 From the source: All tables from those logical schemas were added to the publication.
- On each new database, they created **subscriptions** to consume one of those publications.
  - 📄 From the source: That subscription copied the relevant subset of data.
📄 From the source: They monitored replication closely for data loss/corruption, and tested that replication traffic didn’t wreck performance.
📄 From the source: Key learning: the copy was much faster if they **skipped creating indexes** when setting up the new database, then **rebuilt indexes after** data copy finished.
📄 From the source: Reported result: **total time to synchronize decreased from 3 days to 12 hours.**

### The PgBouncer problem they hit during “verification”

📄 From the source: After replication caught up, they wanted to begin using the 96 new shards in application code.
📄 From the source: Because PgBouncer acts as a “load balancer” for Postgres traffic, they could add entries for all **96** shards and initially point them back at the old **32** shards, migrating traffic slowly as they verified.
📄 From the source: But testing with a single shard exposed a problem: if they add 3 new entries for one shard, during the period before cutover, PgBouncer would open too many connections to the old databases.
📄 From the source: Their scale:

- They had about **100 PgBouncer instances**.
- Each PgBouncer instance could open up to **6 connections to each space shard**.
- That means about **600 connections to each shard** total (100 × 6).
📄 From the source: If they naively introduced 3 logical entries per old shard (to prepare for 3× scaling), each PgBouncer instance might open **18 connections per old shard**, tripling total connections during migration. Too many server connections can overwhelm Postgres.
📄 From the source: Could they lower per-entry connections? They tested and saw what they expected: if they made connections too small, queries queued up and latency got worse.
📄 From the source: Their answer was to **shard PgBouncer itself**:

- Instead of one PgBouncer “cluster” talking to all databases, they created multiple PgBouncer clusters:
  - 📄 From the source: one cluster for each unsharded database, plus
  - 📄 From the source: clusters for groups of space shards.
- 📄 From the source: For space shards, they split into **4 groups**, with **24 databases downstream of each PgBouncer shard** (96 / 4 = 24).
- 📄 From the source: They could have done one PgBouncer cluster per DB shard, but avoided making clusters too small (that would create “other problems”).

📄 From the source: Rolling this out:

- They used a similar migration style, but “in miniature.”
- Instead of updating PgBouncer, they updated the **load balancer** in small steps.
- PgBouncer is “fairly stateless,” so migration was mostly “move new traffic, then wait for connections to drain.”
📄 From the source: After this, they had room to increase downstream connections safely and isolate PgBouncer cluster issues to **25% of the fleet** (since 4 shards).
### How they validated correctness: “dark reads”

📄 From the source: Even after sharding PgBouncer, before failing over to new shards in production they wanted more tests.
📄 From the source: They ran the process end-to-end in staging first, to ensure the tooling worked and there was no perceived downtime.
📄 From the source: They also wanted to verify the new machines were caught up and no data corruption existed, using **dark reads**:

- 📄 From the source: A “dark read” is a parallel read query issued to a follower database, whose result is compared with the primary’s result to confirm equality.
📄 From the source: They learned two key things:

1. 📄 From the source: Extra CPU work in the main query path, when multiplied by prod traffic, can cause real latency. So they **limited comparison** to:
   - queries returning **up to 5 rows**, and
   - only a **small sampling of requests**.
2. 📄 From the source: To allow replication to catch up to WAL changes before comparing:
   - they inserted a **1 second pause** in their NodeJS web server using `setTimeout`,
   - then issued the dark read and compared,
   - then emitted metrics to **Datadog**.
📄 From the source: Result: they saw “near 100% equivalence” between dark-read and primary-read samples. The remaining mismatches were “probably” due to nondeterministic queries (e.g., `LIMIT`) or extended replication lag.

### The actual production failover (no downtime)

📄 From the source: For each database, they ran a scripted failover via PgBouncer commands. High-level steps:

1. 📄 From the source: **Pause all traffic** for the existing database in PgBouncer:
   - stop accepting client connections,
   - let server connections finish queries.
2. 📄 From the source: Verify logical replication has **caught up** on the new databases (no data loss).
3. 📄 From the source: Update PgBouncer mapping to point to new database URLs; **reload PgBouncer**.
   - 📄 From the source: Revoke login access to the old DB for the app user.
   - 📄 From the source: Flip replication direction: the new DBs replicate **back** to the old DB (reverse stream) as rollback safety.
4. 📄 From the source: **Resume traffic** to the new shards.
📄 From the source: Each step had checkpoints and rollback ability. They tested multiple times in staging.
📄 From the source: Production outcome: it went smoothly across the new **96 shards**, they observed healthy read/write transitions, and they verified no writes hit old shards after cutover (except the old shard consuming WAL from the new shard for rollback readiness).
📄 From the source: Importantly, there was **no reported/observed user downtime**. Worst case, a user might see about **1 second** of a “saving” spinner while the system waited for queries to finish, updated configs, swapped replication direction, and reloaded the proxy layer.
📄 From the source: After the migration, peak CPU and IOPS utilization “hover around **20%**” (dramatic drop from the risk state).
📄 From the source: Interesting post-migration observation: distributing load across more machines can **reveal outliers** more clearly (some workspaces consuming outsized CPU become exaggerated when the baseline per-shard load is lower).

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Postgres / PostgreSQL | The relational database Notion runs for core workspace content, sharded across many instances. |
| Amazon RDS | AWS managed database service; Notion’s early architecture used a single large RDS Postgres instance. |
| Shard | One piece of a horizontally partitioned database fleet. Often used for a physical DB instance, but can also mean a logical partition. |
| Horizontal sharding | Splitting data across multiple database servers (scale out) instead of one bigger server (scale up). |
| Vertical scaling | Buying a larger machine (more CPU/RAM/IOPS) for one database. Simpler short-term, capped long-term. |
| Space shard | Notion’s cluster that stores workspace content (blocks, comments, collections) partitioned by workspace ID. |
| Workspace | A Notion “space” / tenant boundary. All content is associated with a workspace. |
| Workspace ID / space_id | The partition key used to decide where a workspace’s rows live. |
| UUID | A random unique identifier used for workspaces, helpful for uniform distribution across shards. |
| Partition key | The attribute used to route a row/workspace to a shard (workspace ID here). |
| Data locality | Keeping related data together (all a workspace’s data on one shard) to avoid cross-shard joins. |
| Application web servers | The app tier (NodeJS mentioned) that serves requests and talks to PgBouncer / Postgres. |
| PgBouncer | A Postgres connection pooler/proxy that multiplexes many client connections onto fewer server connections. |
| Client connection | A connection from app servers to PgBouncer. Often numerous and short-lived. |
| Server connection | A connection from PgBouncer to Postgres. More expensive; too many can crush the DB. |
| Connection limits | Hard/soft limits on how many server connections Postgres can handle; also PgBouncer constraints. |
| Database cluster | A logical group of databases/instances managed together. The post swaps one cluster for another. |
| Physical shard (instance) | A single Postgres server/instance (32 old, 96 new). |
| Logical shard / logical schema | A subdivision inside a physical Postgres database, represented as separate schemas and tables. |
| Postgres schema | A namespace for tables, like `schema003.block`; Notion uses schemas as logical shards. |
| Index | A data structure (e.g., B-tree) speeding reads at the cost of extra write and build overhead. |
| Logical replication | Postgres replication mode that copies table rows and changes (not raw disk blocks), using publication/subscription. |
| Publication | On the publisher DB, a named set of tables (optionally filtered) whose changes are streamed out. |
| Subscription | On the subscriber DB, a configuration that connects to a publication and applies its changes. |
| WAL (Write-Ahead Log) | The append-only log of changes in Postgres; used for crash recovery and replication. |
| Replication lag | Delay between a write on the primary and the change appearing on the replica/subscriber. |
| Initial copy / initial sync | The first-time snapshot copy of existing table data from publisher to subscriber. |
| Terraform | Infrastructure-as-code tool used to provision and configure many DB instances consistently. |
| IOPS | Input/output operations per second. A practical measure of disk throughput limits for databases. |
| Dark read | Reading from the “new” (follower) DB in parallel with the “old” primary, and comparing results silently. |
| Sampling | Only comparing a small fraction of requests to keep overhead low. |
| Nondeterministic query | A query that can return different results even on identical data (e.g., `LIMIT` without stable ordering). |
| Failover / cutover | The moment you switch production traffic from old DBs to new DBs. |
| Pause traffic | Temporarily stop accepting new work so in-flight queries can drain before switching mappings. |
| Reload PgBouncer | Applying a new backend mapping/config while PgBouncer is running. |
| Rollback | Ability to revert to the old system if problems appear after cutover. |
| Reverse replication stream | Replicating new→old after cutover so old stays current and can serve rollback quickly. |
| Load balancer | Network layer used to route app traffic to the right PgBouncer shard/cluster. |
| Datadog | Monitoring system used to emit metrics for dark-read equivalence and other health indicators. |
| Zero downtime | Achieving the migration with no user-visible outage; at worst, brief spinners/latency. |

## TL;DR (5 bullets max)
- **Notion’s “space shards” went from 32 → 96 Postgres instances** (3×) to regain CPU/IOPS headroom, using **logical replication** to keep new shards synced while serving live traffic.
- **They rebalanced “logical shards” (Postgres schemas) from 15 → 5 per instance**, so each old shard’s data moved into three new instances.
- **Copy speedup: 3 days → 12 hours** by skipping index creation during bulk copy, then building indexes afterward.
- **They had to shard PgBouncer first** (4 PgBouncer groups × 24 DBs each) to avoid tripling server connections during migration.
- **Failover per shard was scripted and reversible**, with reverse replication for rollback; user impact was at worst ~**1 second** “saving” spinner.

## 1. Prerequisites — concepts you need first
### Sharding vs partitioning (and why Notion does both)

**What it is:** Sharding splits data across multiple databases/servers. Partitioning splits data inside one database (e.g., tables or schemas).  
**Why it matters here:** Notion uses **physical sharding** (32→96 instances) and **logical partitioning** (schemas per instance).  
**How it works (tiny example):** Suppose workspace IDs map to 6 buckets. With 2 physical shards, you might map buckets `{0,1,2}` → DB-A and `{3,4,5}` → DB-B. Inside DB-A, you can further split buckets by schema: `schema0.*`, `schema1.*`, `schema2.*`.

### Postgres schemas as “logical shards”

**What it is:** A schema is a namespace: `schema003.block` and `schema004.block` are different tables.  
**Why it matters here:** The re-shard works by redistributing **schemas** across more **physical** DBs (15→5 schemas per instance).  
**How it works (tiny example):** If `schema01` holds workspaces whose hash bucket is 1, and `schema02` bucket 2, then moving `schema01` to a new DB moves those workspaces without changing application logic for table names.

### PgBouncer and the “too many connections” trap

**What it is:** PgBouncer multiplexes many client connections onto fewer server connections to Postgres.  
**Why it matters here:** During migration, adding “more shard entries” can accidentally multiply server connections to old DBs and overload them.  
**How it works (tiny example):** 💭 If an app tier opens 1,000 client connections, PgBouncer might keep only 100 server connections to Postgres. If you triple backends during migration and each PgBouncer instance opens per-backend pools, server connections can jump toward 300 unless you redesign topology.

### Postgres logical replication (publication/subscription)

**What it is:** A publisher streams row-level changes for selected tables (publication). A subscriber pulls and applies them (subscription).  
**Why it matters here:** Notion uses logical replication to copy historical data and then continuously replay new writes onto the new shards.  
**How it works (tiny example):** Publisher has publication `pub_schema_1_to_5` containing tables in schemas 1–5. Subscriber creates subscription `sub_to_pub` pointing at that publisher. Postgres performs an initial snapshot copy, then streams subsequent changes in order (transactional for tables in that subscription).

### WAL and replication lag (why dark reads need a delay)

**What it is:** WAL is the ordered log of changes. Replication lag is how far behind the subscriber is in applying that ordered stream.  
**Why it matters here:** If you compare “primary read” vs “replica read” too soon, the replica may be missing the just-written row.  
**How it works (tiny example):** Primary inserts row at time \(t=0\). Subscriber applies it at \(t=0.7s\). If you dark-read at \(t=0.1s\), you’ll see a mismatch. Waiting ~1s (as Notion did) makes false mismatches rarer (but not impossible).

### Zero-downtime migrations (the generic pattern)

**What it is:** A careful sequence that keeps service live while moving data: provision → sync → verify → cutover → rollback path.  
**Why it matters here:** Notion’s core requirement is “no downtime” while swapping databases.  
**How it works (tiny example):** You first mirror data into the new system, then send a small slice of reads there (dark reads), then pause/drain, flip the routing pointer, and keep the old system updated for rollback.

## 2. The problem
📄 From the source: Notion’s 32 space-shard databases were nearing their limits by late 2022.

- **Functional requirements**
  - Keep Notion’s workspace content storage correct and fast (blocks/comments/collections).
  - Preserve routing by workspace ID (one workspace stays on one shard for locality).
- **Non-functional requirements**
  - **Zero downtime** or at least no user-observable outage.
  - Avoid data loss/corruption during migration.
  - Add headroom quickly (ahead of a known seasonal spike).
  - Manage cost (don’t blindly triple disk and compute).

📄 From the source: Symptoms forcing action:

- Some shards exceeded **90% CPU** at peak.
- Many neared disk bandwidth (**IOPS**) limits.
- PgBouncer scaling hit **connection limits**.

**Why the previous architecture “broke”:** it didn’t fail outright, but it had too little margin. Once a shard is near CPU/IOPS saturation, small traffic spikes or background work (vacuum, index maintenance, migrations) can push it into bad tail latency or outages.

🧠 Engineering knowledge: Saturated databases get fragile in three common ways:

- **Queueing effects:** small increases in load cause large increases in latency (classic utilization curve).
- **Amplification from hotspots:** one “elephant” tenant can dominate a shard.
- **Operational risk:** recovery, maintenance, and scaling actions become dangerous because they add load.

## 3. The solution at a glance
```mermaid
flowchart LR
  subgraph App["Notion application tier"]
    WS["Web servers (NodeJS)"]
  end

  subgraph Pool["Connection pooling / routing"]
    LB["Load balancer"]
    PB1["PgBouncer shard group A"]
    PB2["PgBouncer shard group B"]
    PB3["PgBouncer shard group C"]
    PB4["PgBouncer shard group D"]
  end

  subgraph Old["Old space shards (32)"]
    O1["Old shard i\n15 schemas"]
  end

  subgraph New["New space shards (96)"]
    N1["New shard i-a\n5 schemas"]
    N2["New shard i-b\n5 schemas"]
    N3["New shard i-c\n5 schemas"]
  end

  WS -->|"SQL over pooled conns"| LB
  LB --> PB1
  LB --> PB2
  LB --> PB3
  LB --> PB4

  PB1 -->|"steady state"| N1
  PB2 -->|"steady state"| N2
  PB3 -->|"steady state"| N3

  O1 -.->|"logical replication\n(publications)"| N1
  O1 -.->|"logical replication\n(publications)"| N2
  O1 -.->|"logical replication\n(publications)"| N3
```

One paragraph view: Notion provisioned a new 96-instance Postgres fleet, used logical replication to keep it in sync with the live 32-instance fleet, re-architected PgBouncer into 4 groups to prevent connection explosion, validated correctness with low-overhead dark reads, then performed scripted per-shard cutovers (pause → catch up → remap → resume) with a reverse replication stream for rollback.

## 4. How it works — step by step
We’ll use one running example: a workspace **Acme** with a workspace UUID `W`.

### Running example: routing before and after

🧠 Engineering knowledge: A typical routing stack for this kind of system looks like:

1. Compute a shard bucket from workspace ID: `bucket = hash(W) mod 480` (example from the 2021 design: 480 logical shards).
2. Map bucket → (physical DB, schema number).
3. Execute SQL against `schemaXYZ.*` tables on that physical DB.

📄 From the source: In the 2023 re-shard, an old physical DB with **15 schemas** becomes three new physical DBs with **5 schemas each**.

So for Acme:

- Before: `W` maps to old physical shard `S17`, schema `schema011` (example).
- After: `schema011` is part of schemas 11–15, so it maps to new physical shard `S17-c` (the third 5-schema group).

### Step-by-step flow (numbered)

1. **Provision new fleet**
   - 📄 From the source: Use Terraform to provision the new DB instances.
   - 📄 From the source: Configure schemas so each new instance holds 5 schemas (not 15).

2. **Start logical replication old → new**
   - 📄 From the source: On each old shard (like `S17`), create **3 publications**, each covering tables for 5 schemas.
   - 📄 From the source: On each corresponding new shard (`S17-a`, `S17-b`, `S17-c`), create a **subscription** to one publication.

3. **Speed up initial copy**
   - 📄 From the source: Don’t build indexes before copying; rebuild after.
   - 📄 From the source: Synchronization time improves **3 days → 12 hours**.

4. **Prepare routing entries**
   - 📄 From the source: Add new backend entries in PgBouncer for the 96 shards, initially pointing them back to the old 32 shards so traffic can be introduced safely.

5. **Shard PgBouncer**
   - 📄 From the source: Because each PgBouncer instance can open per-shard server connections, the naive plan would triple server connections.
   - 📄 From the source: Split PgBouncer into **4 groups**, each owning **24** DBs.
   - 📄 From the source: Roll out by changing the load balancer in small steps; wait for connections to drain.

6. **Verify with dark reads**
   - 📄 From the source: In staging, run end-to-end rehearsal.
   - 📄 From the source: In prod, sample small requests and compare:
     - only compare queries returning **≤ 5 rows**,
     - add **1 second** delay (NodeJS `setTimeout`) before reading the new shard,
     - emit match/mismatch metrics to Datadog.

7. **Fail over shard-by-shard**
   - 📄 From the source: For each shard, run a script issuing PgBouncer commands:
     - pause/drain,
     - confirm replication caught up,
     - remap and reload,
     - flip replication direction for rollback,
     - resume.

### Sequence diagram: per-shard failover

```mermaid
sequenceDiagram
  participant S as FailoverScript
  participant P as PgBouncer
  participant O as OldShard
  participant N as NewShard

  S->>P: Pause client traffic for shard i
  Note over P: Drain in-flight server conns
  S->>N: Check replication caught up
  S->>P: Update mapping old->new
  S->>P: Reload config
  S->>O: Revoke app login
  S->>S: Flip replication direction (new->old)
  S->>P: Resume traffic to new shard i
```

## 5. Deep dive — internals
### Logical topology: physical shards + logical schemas

In simple terms: Notion doesn’t just shard by “one DB per shard.” Each DB also contains multiple “mini-shards” (schemas). The re-shard works by moving those schema sets onto more physical DBs.

📄 From the source: Before:

- 32 physical DB instances
- 15 logical schemas per instance

📄 From the source: After:

- 96 physical DB instances
- 5 logical schemas per instance

🧠 Engineering knowledge: Why schemas are attractive here:

- They let you keep table names consistent: `schema007.block` always means “block rows for logical shard 7.”
- They reduce the number of physical DB instances you need early on (you can pack multiple logical shards per machine).
- Later, you can move schema sets across machines (as Notion did) without changing the “schema-per-bucket” mental model.

Here’s the concrete “3× split” the blog describes:

```text
Old physical shard S17:
  schemas 01..15

New physical shards:
  S17-a: schemas 01..05
  S17-b: schemas 06..10
  S17-c: schemas 11..15
```

### Provisioning & schema layout (Terraform + smaller boxes)

In simple terms: They created a fresh fleet of DBs and pre-created the schema structure on each so replication could populate the right tables.

📄 From the source: They used Terraform to provision the new databases and intentionally picked smaller instances/disks, because each would handle less traffic.

🧠 Engineering knowledge: The hidden detail is that “smaller” must still satisfy:

- peak write throughput (WAL generation and apply rate),
- peak read throughput,
- background costs (vacuum, checkpointing),
- and the migration’s temporary replication + index build load.

Worked example (what “smaller boxes” must cover):

| Dimension | Normal steady-state need | Migration-time extra need | Why it matters |
|---|---|---|---|
| CPU | Serve OLTP queries | Apply replication + build indexes | If CPU saturates, latency spikes and replication lag grows |
| Disk IOPS / bandwidth | Read/write user traffic | Bulk copy writes + index build reads/writes | IOPS limits can dominate copy time and degrade prod |
| Network | App traffic | Replication stream + snapshot transfer | If network saturates, replication falls behind |
| Connections | PgBouncer server conns | Temporary connection topology changes | Too many server conns can overwhelm Postgres |

💭 Assumption / hypothetical: If the old shard ran at 90% CPU, then after a clean 3× split you’d hope for ~30% CPU each on the new shards. They report ~20% peak after completion, which suggests extra benefits from tuning, load skew changes, and removing hotspots.

### Synchronizing data with logical replication (what actually happens)

In simple terms: Each old DB streamed changes for subsets of tables to three new DBs, which first copied a snapshot and then replayed new writes continuously.

📄 From the source: Their plan:

- Old DB: create 3 publications, each covering 5 logical schemas worth of tables.
- New DB: create subscriptions to consume one publication each.

🧠 Engineering knowledge (from Postgres docs): Logical replication is publication/subscription:

- A **publication** is a named set of tables whose changes are sent to subscribers.
- A **subscription** connects to a publisher and pulls changes.
- Replication is based on a table’s **replica identity** (usually a primary key) so updates/deletes can be applied.
- Startup includes an **initial snapshot** copy, then continuous change streaming, applying in order (transactional within a subscription).

Worked example (small and concrete):

Assume old shard `S17` has schemas 11–15, and each schema has tables `block`, `comment`.

- Publication `pub_c` includes:
  - `schema011.block`, `schema012.block`, … `schema015.block`
  - `schema011.comment`, … `schema015.comment`
- New shard `S17-c` creates subscription `sub_c` → `pub_c`.

Then:

1. Postgres copies existing rows of those tables to `S17-c`.
2. As new edits happen, `S17` streams new row changes (insert/update/delete) for those tables.
3. `S17-c` applies them in order.

Why this fits a re-shard: publications let you slice replication by schema-set. You don’t need to replicate the whole DB into each new shard, only the slice that shard will own.

### Why skipping index creation can cut sync time 6× (3 days → 12 hours)

In simple terms: Bulk copying data while maintaining indexes is expensive. Copy first, index later.

📄 From the source: The copy ran “significantly faster” when they skipped creating indexes up front. They rebuilt indexes after copy. Reported improvement: **3 days → 12 hours**.

🧠 Engineering knowledge: Index overhead during bulk loads comes from:

- Every inserted row must also insert entries into each index (random-ish I/O and CPU).
- Index maintenance amplifies WAL volume and replication traffic.
- B-tree splits happen under load, increasing write amplification.

Worked example (copy now vs index later):

| Strategy | During copy | After copy | Typical effect |
|---|---|---|---|
| Build indexes first | Each inserted row updates heap + every index | None | Slower copy, lots of random I/O and WAL |
| Defer indexes (Notion’s learning) | Insert heap rows only | Build each index by scanning table once | Faster copy, index build is more sequential and cache-friendly |

💭 Assumption / hypothetical (tiny math): Suppose a table has 4 secondary indexes. Loading 1 row means ~5 writes worth of work (heap + 4 index entries). If you defer indexes, you do 1× heap inserts during copy, then build each index in a sequential scan pass. That can easily be faster on SSDs, especially if the initial copy is constrained by IOPS.

### The PgBouncer scaling trap (and why they sharded PgBouncer first)

In simple terms: Their migration required “pretending” there are more shards before those shards exist for real. That made PgBouncer multiply server connections to the same old shards.

📄 From the source: Baseline numbers:

- ~100 PgBouncer instances
- Up to 6 connections from each PgBouncer to each space shard
- ~600 connections per shard (100 × 6)

What goes wrong during migration:

- If PgBouncer now has 3 “entries” per old shard (to represent the future three shards), each PgBouncer might open 3× server pools.
- That pushes 6 → 18 connections per PgBouncer instance to that old shard.
- Total per old shard becomes 100 × 18 = **1,800** server connections (3×).

🧠 Engineering knowledge: Postgres can’t efficiently handle thousands of active connections:

- Each connection costs memory, bookkeeping, and context switching.
- Many workloads become CPU-bound on lock management and scheduling, not the actual query.
- Even idle connections can be harmful if they hold resources (prepared statements, temp buffers).

📄 From the source: They tested reducing connections per new shard entry, but then queries queued up (too little concurrency), so they needed a different topology.

📄 From the source: Their solution was to shard PgBouncer:

- 4 PgBouncer groups
- 24 DBs per PgBouncer group

Re-created diagram in words:

```text
Before:
  One big PgBouncer fleet talks to all 96 DBs

After:
  PgBouncer group A -> DB shards 1..24
  PgBouncer group B -> DB shards 25..48
  PgBouncer group C -> DB shards 49..72
  PgBouncer group D -> DB shards 73..96
```

Why this helps:

- Each PgBouncer instance only maintains server pools for 1/4 of the DBs.
- During migration, the “connection explosion” is contained because fewer PgBouncer instances target a given old shard.
- Operational blast radius improves: PgBouncer issues affect ~25% of shard fleet.

### Dark reads: correctness checks without taking prod down

In simple terms: They compared results from the new shard to the old shard for a small sample of reads, without changing what users see.

📄 From the source: Their constraints:

- Must not add too much CPU overhead to the hot path.
- Must account for replication lag.

📄 From the source: Their choices:

- Only compare queries returning **≤ 5 rows**.
- Only sample a small fraction of requests.
- Add a **1 second delay** using NodeJS `setTimeout` to allow replication to catch up.
- Emit match/mismatch metrics to Datadog.

Worked example (why the 1 second delay reduces false mismatches):

| Time | Primary (old shard) returns | Follower (new shard) returns | Comparison outcome |
|---|---|---|---|
| \(t = 0.0s\) write happens | Row `block_id=7` now exists | Replication not applied yet | N/A |
| \(t = 0.1s\) dark read too early | `[7]` | `[]` | Looks like mismatch, but it’s just lag |
| \(t = 1.1s\) after delay | `[7]` | `[7]` | Match, more trustworthy signal |

🧠 Engineering knowledge: Why “≤ 5 rows” matters:

- Comparing large result sets is expensive in CPU (serialization + deep equality) and memory.
- Many queries return large blobs; you’d want to compare stable keys / checksums instead.

💭 Assumption / hypothetical: A common alternative is to compare `sha256(canonical_json(rows))` instead of row-by-row equality to reduce CPU, but hashing also costs CPU; with “≤5 rows,” brute comparison is fine.

### Failover scripting: making “pause → flip → resume” safe

In simple terms: They turned a risky manual operation into a scripted, checkpointed runbook per shard.

📄 From the source: Failover per database (their steps, slightly expanded):

1. **Pause / drain**
   - Stop accepting new client conns for that shard.
   - Wait for existing server conns to finish queries.
2. **Confirm caught up**
   - Ensure the subscriber applied all changes through the current WAL position.
3. **Flip mapping**
   - Update PgBouncer mapping to point to new DB URLs.
   - Reload PgBouncer.
   - Revoke old DB login to prevent accidental writes to old.
   - Flip replication to new→old for rollback.
4. **Resume**
   - Start accepting traffic again, now targeting the new shard.

🧠 Engineering knowledge: The subtlety is the “exact moment” of consistency:

- You want a point where no new writes can land on old (paused/drained).
- You want new to be fully caught up (replication confirmed).
- Then you switch routing and resume.

That creates a tiny “write freeze” window. The blog says the worst case is ~1 second spinner, which is consistent with draining in-flight queries + PgBouncer reload + mapping flip.

## 6. Scaling & performance math
### Connection math: why PgBouncer sharding is mandatory

📄 From the source: Baseline: 100 PgBouncers × 6 server conns/shard = 600 server conns/shard.

If migration introduces 3 entries/shard and PgBouncer maintains pools per entry:

- Old shard server conns per PgBouncer: 6 → 18
- Total per old shard: 100 × 18 = 1,800 server connections

💭 Assumption / hypothetical: If each server connection consumes ~10 MB of memory in backend + buffers (order-of-magnitude), 1,800 connections could imply ~18 GB memory pressure plus massive scheduler overhead. Even if the real per-connection cost is smaller, the concurrency overhead is still severe.

Sharding PgBouncer into 4 groups reduces how many PgBouncer instances talk to a given shard:

- If the same 100 instances are split evenly, each shard might see ~25 PgBouncers instead of 100.
- Then 25 × 18 = 450 server connections during the dangerous phase, which is much closer to the original 600 baseline.

That’s the key: don’t allow the migration topology to triple the *fan-in* to the old shards.

### CPU/IOPS headroom: why 3× yielded ~20% peak

📄 From the source: Some shards were at >90% CPU peak. After migration, CPU and IOPS hover around ~20% peak.

🧠 Engineering knowledge: A “3× shard count” does not guarantee a 3× improvement because:

- load isn’t evenly distributed (hot workspaces),
- some work is cross-shard (metadata clusters, global tables),
- migration may change caching and query plans,
- smaller instances may have different I/O profiles.

But in broad strokes, distributing a fixed load across 3× instances should reduce average utilization significantly. If you also address connection bottlenecks (PgBouncer) and tune instance sizing, landing at ~20% peak is plausible.

### Time to sync: what “12 hours” implies

📄 From the source: Sync time dropped from 3 days to 12 hours via index deferral.

🧠 Engineering knowledge: The initial copy time is often bounded by:

- disk read throughput on old shards,
- disk write throughput on new shards,
- network throughput,
- index maintenance overhead (if not deferred),
- and WAL generation/apply overhead.

💭 Assumption / hypothetical back-of-envelope: If a shard’s initial copy reads/writes ~4 TB of data at an effective 100 MB/s, that’s ~11.1 hours. That’s “in the ballpark” of 12 hours, suggesting the optimized path may be close to raw throughput limits instead of index-overhead limits.

## 7. Design decisions & alternatives
| Option | What it is | Pros | Cons | When to choose |
|---|---|---|---|---|
| **Horizontal re-shard (chosen)** | Increase shard count (32→96) and redistribute logical schemas | Scales out long-term, reduces hotspots, per-shard tuning, strong headroom | Complex migration, replication tooling, routing complexity | When you’re nearing hard ceilings and expect continued growth |
| Vertical scaling | Move to larger instances/disks | Simpler operationally, fewer moving parts | Eventually capped, doesn’t fix uneven shards, expensive | When you need a quick small bump and have large instance headroom |
| Read replicas only | Add replicas for reads | Can reduce read load | Doesn’t help write-heavy workload, adds replication lag complexity | Read-dominated workloads, tolerant to slightly stale reads |
| Partitioned tables (native) | Use Postgres partitioning instead of schema-per-shard tables | Built-in pruning, fewer tables | Adds routing layer (partition + shard), operational complexity | When you want single-table semantics and Postgres-native tooling |
| Distributed Postgres (Citus) | Use a sharding extension | Handles routing, distributed queries | Operational opacity, constraints, vendor/extension risk | When your team prefers off-the-shelf and can accept tradeoffs |
| Separate “elephant” workspaces | Move hotspots to dedicated shards | Attacks load skew directly | Adds special-case routing and operational burden | When a few tenants dominate load and shard count alone isn’t enough |

📄 From the source: Notion explicitly rejected vertical scaling as the primary long-term path, preferring to bite the bullet and reshard horizontally.

🧠 Engineering knowledge: Their specific choice of “96 shards + 5 schemas each” is a nice trick: they keep the logical-shard abstraction, but increase physical granularity so future splits can be done by reassigning schema sets again.

## 8. Failure scenarios & operations
| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Replication lag grows (new behind old) | Replication monitoring; dark-read mismatch rate increases | Dark reads show mismatches; risk of cutover with missing data | Pause cutover; wait for catch-up; reduce load | Capacity test replication; throttle copy; monitor lag SLO |
| Logical replication breaks (slot/publication/subscription error) | Replication worker errors; subscription status alerts | New shard stops receiving updates | Fix subscription; re-init sync for affected tables | Automate setup; run staging rehearsal; alerting |
| Old shard overloaded by initial copy | CPU/IOPS metrics spike; query latency increases | User-facing latency; potential incidents | Slow down copy; reschedule; scale temporarily | Defer indexes; run off-peak; rate limit copy |
| PgBouncer connection explosion | DB connection count alarms; Postgres CPU spikes | Outage or severe latency | Roll back config; shard PgBouncer (as Notion did) | Model connection math before migration; isolate pools |
| PgBouncer reload/mapping error | Errors at PgBouncer; increased connection failures | Partial outage for affected shard group | Roll back mapping; restart PgBouncer; route around group | Canary rollouts; config validation; smaller blast radius |
| Cutover with lingering old writes | Write metrics on old shard after cutover | Split-brain-like inconsistency risk | Re-pause; reconcile WAL positions; potentially re-cutover | Revoke old logins; enforce routing invariants |
| Nondeterministic query mismatches in dark reads | Low mismatch rate clustered by query type | False positives in verification | Exclude such queries; compare ordered results | Add stable `ORDER BY`; compare canonical forms |
| Rollback needed after cutover | Elevated errors/latency after cutover | User impact and data risk | Use reverse replication stream; flip mapping back | Keep rollback plan tested; practice in staging |

📄 From the source: Notion emphasized checkpoints and rollback ability, including reverse replication from new→old after cutover.

## 9. Critical evaluation
**Strengths**

- 📄 From the source: Clear, staged migration with multiple verification layers (staging rehearsal + dark reads).
- 📄 From the source: Connection scaling was treated as a first-class constraint (PgBouncer sharding).
- 🧠 Engineering knowledge: Using Postgres logical replication avoids application-level double-writes for this migration, reducing custom code risk.

**Weaknesses / risks**

- 🧠 Engineering knowledge: Logical replication initial snapshot can be expensive and tricky for very hot tables; if lag grows, you can get stuck in a long tail.
- 🧠 Engineering knowledge: “All workspace data on one shard” is great for locality but amplifies hot-tenant risk. They note outliers become more visible after reshard.
- 🧠 Engineering knowledge: Sharding PgBouncer adds operational surface area (more clusters, more configs, more partial failures).

**Improvements you might consider**

- 🧠 Engineering knowledge: Automate “hot workspace isolation” (detect elephants and move them to dedicated shards) to prevent needing another full re-shard too soon.
- 🧠 Engineering knowledge: Add a robust, query-class-aware dark read framework (exclude nondeterministic queries automatically, compare canonical results).
- 🧠 Engineering knowledge: Consider “rehash without move” strategies (directory-based indirection) if future reshards become frequent (tradeoff: extra hop/lookup).

## 10. Interview angle (Staff / Principal)
### How to present this design in an interview

Frame it as: “We needed 3× capacity on a critical Postgres fleet with near-zero downtime, so we used logical replication to build a shadow fleet, validated with dark reads, and cut over shard-by-shard with a reversible runbook. The tricky part was connection fan-out, solved by sharding PgBouncer.”

### Follow-up questions (with answers)

**Q1: Why doesn’t ‘just add shards’ automatically work?**  
**Answer:** Because routing + pool topology can create temporary fan-in explosions during migration; here, PgBouncer’s per-shard pools would have tripled server connections to the old shards.

**Q2: How does Postgres logical replication help a re-shard?**  
**Answer:** It copies a subset of tables (publications) into new databases and streams ongoing row-level changes, so you can cut over without a long write stop.

**Q3: What’s the biggest risk during cutover?**  
**Answer:** Cutting over before the new shard is caught up, or letting writes hit both old and new. Mitigate by pause/drain, verify caught-up replication, revoke old creds, then flip routing.

**Q4: What are dark reads and what can go wrong with them?**  
**Answer:** Dark reads query the new DB in parallel and compare results. Pitfalls: replication lag (false mismatches) and nondeterministic queries (e.g., `LIMIT`). Mitigate with delay, sampling, and query selection.

**Q5: What’s your rollback plan?**  
**Answer:** Keep old shards updated after cutover (reverse replication new→old). If issues appear, pause/drain and flip PgBouncer mapping back; test rollback in staging.

### Common mistakes

- Treating DB migration purely as “data movement,” ignoring connection limits and pool behavior.
- Verifying correctness only at the end, instead of continuously (dark reads, checksums, sampling).
- No tested rollback plan (rollback scripts that have never run are fiction).
- Overloading production with verification or copy traffic because rate limits weren’t designed.

## 11. Key insights & reusable patterns
- **Shard migrations are network-topology problems as much as they are storage problems.**
- **Shadow traffic (dark reads) + metrics** is a scalable way to build confidence without stopping the world.
- **Pause/drain + flip pointer** is the clean cutover primitive; everything else is preparation.
- **Defer expensive structures (indexes) during bulk copy** when you can rebuild them deterministically afterward.
- **Always design rollback as a first-class feature**, not an afterthought.

## 12. Common misconceptions
- “Logical replication is free.” It adds load (snapshot + apply) and can lag under heavy write volume.
- “More shards means fewer hotspots.” It helps average load, but a single hot tenant can still dominate one shard.
- “Connection pools always reduce load.” Pools can *increase* load if misconfigured or multiplied by topology changes.
- “If staging works, prod will too.” Prod has different load, different tail behaviors, and different failure modes.

## 13. Revision cheat sheet
- **Goal:** Add Postgres capacity with zero downtime.
- **Old → New:** space shards **32 → 96**; schemas per shard **15 → 5**.
- **Data movement:** Postgres **logical replication** (publications/subscriptions).
- **Speedup trick:** Copy without indexes, rebuild later (**3 days → 12 hours**).
- **Key migration blocker:** PgBouncer server connection fan-out.
- **Fix:** Shard PgBouncer into **4 groups**, **24** DBs each.
- **Verification:** Dark reads (≤5 rows, sampled) + **1s delay** + Datadog metrics.
- **Cutover steps:** Pause/drain → verify caught up → remap/reload → reverse repl for rollback → resume.
- **User impact:** at worst ~**1s** saving spinner.

## 14. Self-test questions
1) Why did Notion need to shard PgBouncer before cutting over to 96 DBs?

<details><summary>Answer</summary>
During migration, adding 3 entries per old shard would have tripled downstream server connections (e.g., 600 → 1,800 per shard), risking overload. Sharding PgBouncer reduced how many PgBouncers talked to each shard and made connections manageable.
</details>

2) In logical replication, what do “publication” and “subscription” mean?

<details><summary>Answer</summary>
A publication is the set of tables whose changes are streamed out from a publisher. A subscription is the configuration on a subscriber that connects to the publisher and applies those changes (including initial snapshot + continuous updates).
</details>

3) Why can dark reads show mismatches even when the migration is correct?

<details><summary>Answer</summary>
Replication lag means the new shard may not have applied the latest write yet. Also, nondeterministic queries (e.g., LIMIT without stable ORDER BY) can return different row sets.
</details>

4) Why does deferring index creation speed up large copies?

<details><summary>Answer</summary>
Maintaining indexes during inserts adds extra writes and random I/O per row. Deferring indexes makes the copy mostly sequential heap writes, then builds indexes in efficient bulk passes.
</details>

5) What’s the “safe moment” to flip traffic from old to new?

<details><summary>Answer</summary>
After pausing/draining traffic to the old shard so no new writes occur, and verifying the new shard has caught up to the old shard’s latest changes (replication caught up). Then flip routing and resume.
</details>

6) Why is “reverse replication stream new→old” useful post-cutover?

<details><summary>Answer</summary>
It keeps the old shard current, so rollback is possible without losing data if you need to flip traffic back to the old shard.
</details>

## ✅ Source coverage map
| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Title / premise | Swapped live cluster for larger with zero downtime | Plain English intro; TL;DR; §2 |
| Primer: proxy layer | App servers → PgBouncer → DBs | Plain English intro; Keywords; §3 diagram |
| “Space shards” definition | Cluster storing workspace content | Plain English; Keywords; §2 |
| Old state (32 DBs) | Space shards were 32 DBs partitioned by workspace ID | Plain English; §3; §5 topology |
| Workspace mapping | Workspace UUID maps to one shard; stays there | Plain English; Prereqs (routing); §4 running example |
| Running out headroom (3 bullets) | >90% CPU, IOPS near limit, PgBouncer connection limits | Plain English; §2 |
| New Year spike risk | Historically dramatic traffic spikes | Plain English; §2 |
| Chosen solution | Horizontal re-sharding better than vertical scaling | Plain English; §7 table |
| Capacity plan result | Tripled fleet 32 → 96 | Plain English; TL;DR; §5; cheat sheet |
| Cost note | Smaller instances/disks; no need to triple disk | Plain English; §5 provisioning |
| Implementation overview | Re-shard Postgres + detour to shard PgBouncer | Plain English; TL;DR; §4 steps |
| New shard setup | 15 logical schemas per old shard; now 5 per new | Plain English; Prereqs; §5 topology |
| Replication approach | Use Postgres logical replication for copy + sync | Plain English; Prereqs; §5 replication |
| Publication/subscription detail | 3 publications per old DB, 5 schemas each; subs on new | Plain English; §5 replication; worked example |
| Index deferral learning | Skip indexes during copy, rebuild after | Plain English; §5 index section |
| Sync time result | 3 days → 12 hours | Plain English; TL;DR; §5; §6 |
| Verification approach | Add 96 entries in PgBouncer and slowly migrate | Plain English; §4 steps |
| Connection math | ~100 PgBouncers × 6 conns/shard = 600 | Plain English; §5 PgBouncer; §6 math |
| Migration failure mode | Naive approach would open too many conns | Plain English; §5 PgBouncer |
| “Too few conns queues queries” | Lowering conns per shard entry caused backlog | Plain English; §5 PgBouncer |
| PgBouncer sharding design | 4 groups, 24 DBs each; avoid per-shard clusters | Plain English; §5 PgBouncer |
| PgBouncer rollout method | Do it in LB, small steps, wait for drain | Plain English; §4 steps; §5 PgBouncer |
| Isolation benefit | PgBouncer issues isolated to 25% | Plain English; §5 PgBouncer |
| Staging rehearsal | Ran the whole process in staging | Plain English; §4; §5 |
| Dark reads definition | Parallel read on follower, compare with primary | Plain English; Keywords; §4 diagram |
| Dark reads learning #1 | Extra CPU overhead matters; limit to ≤5 rows, sample | Plain English; §5 dark reads |
| Dark reads learning #2 | Wait 1 second via setTimeout; emit to Datadog | Plain English; §5 dark reads; §4 sequence |
| Dark reads result | Near 100% equivalence; remainder likely nondeterminism/lag | Plain English; §5 dark reads |
| Failover (4 steps) | Pause, catch up, remap+reload+reverse repl, resume | Plain English; §4 sequence; §5 failover |
| Rollback confidence | Reverse replication stream for rollback | Plain English; §5 failover; interview Q6 |
| Outcome | Smooth cutover across 96 shards | Plain English; conclusion notes; §2 |
| User impact | At worst ~1 second “saving” spinner | Plain English; TL;DR; cheat sheet |
| Post-migration metrics | CPU/IOPS hover ~20% | Plain English; TL;DR; §6 |
| Observation | More machines reveals outliers | Plain English; critical eval; §9 |

## References
- Notion (2023): [The Great Re-shard: adding Postgres capacity (again) with zero downtime](https://www.notion.com/blog/the-great-re-shard)
- Notion (2021): [Herding elephants: Lessons learned from sharding Postgres at Notion](https://www.notion.com/blog/sharding-postgres-at-notion)
- PostgreSQL docs: [Chapter 29. Logical Replication](https://www.postgresql.org/docs/current/logical-replication.html)
