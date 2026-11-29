# MySQL sharding at Quora — Explained

> **Source:** [MySQL sharding at Quora](https://quoraengineering.quora.com/MySQL-sharding-at-Quora) · Quora · n.d. (date not stated in cached source text)
> **Concept:** 05-databases-storage-and-caching
> **Related sources used:** none (local cache only)
> **Access notes:** fetched directly (local cached source); images not captured, diagrams recreated from text; no other parts of a series were referenced in the cached text.
> **Reading time:** ~55 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: Quora stores “critical data” (questions, answers, upvotes, comments) in MySQL. The dataset is **tens of TB** (excluding replicas) and the traffic is **hundreds of thousands of QPS**. MySQL slowness has major site impact, so Quora invested in both **caching** (Memcache + Redis) and **sharding**.

📄 From the source: Quora first built **vertical sharding**: the ability to move *entire tables* between MySQL hosts. A “partition” at Quora means “one master and its slaves” (a MySQL replication topology) holding some subset of tables. Metadata lives in **ZooKeeper (ZK)**: which tables are in which partitions, and which physical hosts are master/slaves for a partition.

📄 From the source: To move a table from one partition to another, Quora designed a process that:

1. Dumps the table in a **single transaction** using `mysqldump`, while also recording a **binlog position**.
2. Restores the dump on the destination master.
3. **Replays binlog entries** for that table onto the destination master to catch up.
4. Performs a manual **cutover**:
   - Rename the table on the source (e.g., `T` → `T__bak`) so application traffic stops.
   - Update ZK so the application routes to the destination partition.

📄 From the source: This cutover favors **consistency over availability** because there is a brief window where requests can get “table not found” errors between the rename and the ZK update.

📄 From the source: A big benefit is reversibility. If something breaks, Quora can “undo” by replaying changes **in reverse** (new → old) and flipping the ZK mapping back.

📄 From the source: Vertical sharding helped Quora scale out, but had drawbacks:

- It works well for small tables, but for **large tables** it can cause **replication lag** on the destination partition’s slaves (because restore + replay add load).
- If multiple tables are moved together and the total is large, lag becomes more likely.
- Any two tables that need to be joined must live on the same partition. Quora strongly discouraged joins in MySQL to keep freedom to move tables.
- Vertical sharding also meant giving up “some transactional functionality” (cross-table, cross-partition transactions become difficult).

📄 From the source: Quora then decided it also needed **horizontal sharding** (splitting *one logical table* into multiple physical shards). The “why now” reasons were practical and operational:

- **Unknown risks**: most companies scaling MySQL use horizontal sharding; not doing it means being exposed to large-table edge cases.
- **Online schema change pain** (`pt-online-schema-change`):
  - Needs **2×** space.
  - Can take **hours to more than a day** at safe load.
  - Takes a short-duration **X lock** to create triggers; they observed production impact.
  - Keeps triggers on the table for the entire change; if the table has \(X\) modifications/sec for \(H\) hours, triggers add \(X\) extra modifications/sec for \(H\) hours.
  - With 10 shards, only ~10% of the table is locked/has triggers at a time.
- Large tables are poor candidates for the vertical “table move” process, limiting scale-out options.
- Other surprises hurt more with huge tables (e.g., MySQL picking a wrong index on a 1TB table vs a 100GB table).

📄 From the source: The blog then walks through the major **design decisions** and core components for Quora’s horizontal sharding:

- Build vs buy: Quora chose to build in-house.
- Shard at logical database level vs table level: they chose **table-level sharding**.
- Range-based vs hash-based sharding: they chose **range-based**, because they do many range queries.
- Metadata management: store shard metadata in **ZK**, extending vertical sharding metadata.
- Access API: introduce wrapper APIs like `sharded_select()` that understand shard routing.
- Choosing sharding columns and dealing with non-sharding-column queries (including a “cross-shard index” approach).
- How many shards to create and how to choose boundaries (using Hive dumps).
- How to migrate a table from unsharded → sharded safely (copy + binlog replay + extended dark testing + cutover + reverse replay).
- How to split a shard that becomes too large (using MySQL “exchange partition”).

📄 From the source: Why build, not buy (3rd-party sharding middleware)?

- Integration and expertise costs are high; Quora had “several hundred tables” but fewer than 10 large enough to shard at the time.
- They could reuse infrastructure from vertical sharding (table placement) and binlog replay tooling.
- Their database APIs already avoid raw SQL text to reduce SQL injection risk; APIs take structured arguments and build SQL. That makes it easier to add shard-aware routing without needing to parse and rewrite arbitrary SQL strings.
- Joins make sharding harder; Quora has very few joins and expects to move more of those into the app.
- They also planned to move toward graph-based APIs (like Facebook TAO / Pinterest Zen). Combining 3rd-party sharding middleware plus graph middleware would add two layers between web and MySQL, potentially hurting latency.

📄 From the source: Database-level sharding (shard whole schema into `quoradb1`, `quoradb2`, …) would be simplest. But Quora’s code uses many secondary indexes, and those indexes would only be “inside a shard”, so many index-based queries would have to query **all shards** unless Quora re-architected indexes into separate tables with different shard strategies. That was too much work, so they chose **table-level sharding**: only shard the few huge tables; keep the rest unsharded.

📄 From the source: Range-sharding details:

- Each shard has a range \([x, y)\) of sharding keys.
- Quora encodes the range into the physical table name: `T_shard_x_y`, with `MIN` and `MAX` sentinels.
- If the sharding column is a string/binary type, boundaries \(x,y\) may contain characters undesirable in a MySQL table name; Quora converts \(x,y\) to **hex strings** for naming.

📄 From the source: Shard metadata in ZK:

- A ZK node `sharded_tables` lists sharded tables as children.
- Each sharded table node lists all shard names as children.

📄 From the source: Shard-aware query APIs:

- Base APIs like `select()` take structured args (columns, table, conditions, order_by, limit) and build SQL text.
- Shard wrappers like `sharded_select()` add:
  - `sharding_col` (string) to sanity-check callers use the expected sharding column.
  - `sharding_key` (union) that can express:
    - `None` → query all shards
    - single key → query one shard
    - list of keys → query all shards containing them
    - range `(start, end)` → query shards overlapping the range
- Limitations at the time:
  - no joins / group by / having / offset
  - order-by only on the sharding column

📄 From the source: Picking the sharding column matters because queries that filter by another column \(y\) may need to scan **all shards**. If that query pattern has high QPS or is latency sensitive, sharding can hurt. A mitigation is a **cross-shard index**: a separate table mapping \(y \rightarrow x\) (non-shard key to shard key). If the mapping returns one \(x\), you can route to one shard; if it returns many \(x\), you still fan out. Cross-shard index updates are not atomic with base table updates (no distributed transaction), so you need detection and repair for inconsistencies. The three large tables Quora had sharded so far did not need a cross-shard index, but they expected it later.

📄 From the source: How many shards?

- Too many shards amplifies the penalty of non-sharding-column queries (fanout).
- If sharding on an auto-increment column, most new rows go to the “last shard”; so Quora targets “a few hundred GB” shard size for older shards and creates a very small initial last shard when first sharding.
- If sharding on a non-auto-increment column, all shards grow; Quora targeted initial shard sizes under **100GB**.
- They chose shard boundaries by analyzing **Hive dumps** of each table.

📄 From the source: Migration unsharded → sharded (their end-to-end recipe):

- Put shards on a different partition from the source at first; initially all shards may be on one partition, later moved independently.
- **Data copy phase**: copy source → shards in batches; run \(N\) threads for \(N\) shards; rate limit to control replication lag; record starting binlog position.
- **Binlog replay phase**: replay binlogs from that starting position, routing each change to the correct shard. They use **row-level binlogs** (not statement-based). Duplicate insert errors can happen and are ignored (because replay starts at “copy start”, so some operations may already exist in destination).
- **Extended dark read testing**: send shadow reads to both source and sharded and compare via `shadow_select()`; some mismatches may be due to replay lag.
- **Extended dark write testing**: stop replay and do “dark writes” via APIs like `shadow_insert()` (write to both); for auto-increment shard keys you can choose to reuse IDs or generate new IDs (the latter diverges quickly). Some mismatches can occur because there’s no **2-phase commit** between the two writes.
- **Fresh copy**: if happy, restart with a fresh full copy because data may have diverged during dark write testing.
- **Replay again**, then a **short dark read** sanity check.
- **Cutover**: rename the unsharded table (one manual step) to stop traffic; record destination binlog position; replay script sees the rename and concludes all updates are applied; then it updates ZK so sharded table is the source of truth. There’s again a brief “table not found” window during cutover.
- **Reverse replay**: replay changes back from shards → unsharded so rollback is possible later.

📄 From the source: Handling very large shards: they can split a shard *more easily than the initial sharding* by using MySQL’s **exchange partition** to “instantly” swap a partition with an unpartitioned table.

- To split shard `T_shard_x_y` at \(z\):
  1. Convert `T_shard_x_y` into a *partitioned table* with two partitions \(P0(<z)\) and \(P1(\ge z)\) using Percona online schema change tooling.
  2. Rename `T_shard_x_y` to stop reads/writes.
  3. Create two empty shard tables `T_shard_x_z` and `T_shard_z_y`, then exchange \(P0 \leftrightarrow T_shard_x_z\) and \(P1 \leftrightarrow T_shard_z_y\).
  4. Atomically update ZK metadata to remove the parent shard and add the two child shards, resuming traffic.
- Special case: if sharding is on auto-increment and the “last shard” gets most writes, it’s easier to split the last shard at the end boundary (keep existing data, create a new empty last shard), skipping the expensive online schema change and exchange partition.

📄 From the source: Current status & future work:

- They had sharded **three large production tables** at the time of writing.
- They were considering moving some HBase use cases to **MyRocks** (sharded MySQL with RocksDB storage engine), expecting the same sharding approach to mostly work.
- They were considering building a graph storage service (TAO / Zen-like) to hide sharding complexity from product teams.

📄 From the source: They acknowledge the Vitess team for sharding docs/talks and thank several Quora engineers for vertical sharding, API changes, and design discussions.

📄 From the source (comments/Q&A in the cached text): Readers suggested moving to NoSQL or “Distributed SQL” systems (TiDB, MariaDB Xpand, DynamoDB). The author responded that Quora already uses HBase for some use cases, but they were unhappy with HBase **p99 read latency** and felt slowness could “spread” across machines, motivating interest in moving some HBase use cases back toward MySQL/MyRocks.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| MySQL | The primary relational database Quora uses for critical content data (questions, answers, votes, comments). |
| Sharding | Splitting database load/data across multiple machines so no single MySQL instance or table becomes too large or too hot. |
| Vertical sharding | Moving whole tables between MySQL instances (different “partitions” host different tables). |
| Horizontal sharding | Splitting one logical table into multiple physical shard tables (each shard holds a subset of rows). |
| Partition (Quora term) | One MySQL master plus its slaves/replicas, treated as a unit for placement and movement. |
| Master / slave (replica) | Replication topology where a primary accepts writes and replicas apply changes; used for scale and redundancy. |
| Replication lag | Delay between a write on the master and when replicas apply it, often worsened by bulk loads/replays. |
| `mysqldump` | A tool used to export a MySQL table; Quora uses it in a single transaction to get a consistent snapshot. |
| Transaction (single transaction dump) | Running the dump under a consistent snapshot so all rows reflect one point in time. |
| Binlog | MySQL binary log containing the ordered history of changes; used for replication and for Quora’s replay tooling. |
| Binlog position | A pointer into the binlog stream that lets you replay changes starting from a specific moment. |
| Row-based binlog | Binlog format that records row changes (not SQL statements), simplifying correct replay onto shards. |
| Statement-based binlog | Binlog format that records SQL statements; harder to replay safely due to non-determinism and context. |
| Cutover | The moment traffic is switched from the old location to the new one (and/or metadata is flipped). |
| “Table not found” window | Brief period during cutover where the old table name is gone but routing metadata isn’t updated yet. |
| Undo / reverse replay | Rolling back a move by replaying changes in the opposite direction and restoring metadata. |
| ZooKeeper (ZK) | A distributed coordination service used here as a strongly-consistent metadata store for table/shard placement. |
| ZK node | A path in ZooKeeper’s hierarchical namespace used to store structured metadata (children, values). |
| Memcache | A cache system Quora uses to reduce load on MySQL for reads. |
| Redis | A cache system Quora uses partly because it supports richer data structures (like lists). |
| QPS | Queries per second; Quora reports “hundreds of thousands” of MySQL QPS. |
| Online schema change | Changing a table schema while serving production traffic, minimizing blocking and downtime. |
| `pt-online-schema-change` | A Percona tool that performs online schema changes using triggers and a shadow table. |
| X lock | Exclusive lock; Quora observed a short exclusive lock when triggers are created by the tool. |
| Trigger overhead | Cost of extra writes/reads introduced by triggers used during online schema change. |
| Secondary index | Non-primary-key index; in sharding, many secondary-index lookups become cross-shard fanouts. |
| Shard key / sharding column | The column used to decide which shard holds a row, and thus where to route queries/writes. |
| Range-based sharding | Shards hold contiguous ranges of shard-key values, supporting efficient range queries. |
| Hash-based sharding | Shards hold hash partitions of the key, good for even distribution but poor for range scans. |
| Range query | Query that asks for rows with shard keys in an interval (e.g., `x BETWEEN a AND b`). |
| Shard naming `T_shard_x_y` | Quora encodes shard key bounds directly into physical shard table names. |
| Hex-encoding shard bounds | Converting string/binary key bounds into hex so shard names are legal table identifiers. |
| `sharded_select()` | Quora’s shard-aware wrapper around `select()` that routes to one/many shards based on a sharding key. |
| `shadow_select()` | A testing API that reads from both unsharded and sharded tables and compares results. |
| Dark read | Shadowing production reads to a new system for comparison, without affecting users. |
| Dark write | Writing to a new system in parallel with the old one, without relying on it for correctness. |
| 2-phase commit (2PC) | Protocol for atomic commit across multiple resources; Quora notes they do not have 2PC here. |
| Cross-shard index | Separate table mapping a non-shard key to the shard key to reduce fanout for common lookup patterns. |
| Hive dump | Offline export of table data used to analyze distributions and choose shard boundaries. |
| Exchange partition | MySQL feature to swap a partition of a partitioned table with a standalone table “instantly”. |
| Partitioned table (MySQL partitions) | A single logical table split into partitions, used temporarily here to split a shard. |
| MyRocks | MySQL with RocksDB as the storage engine; Quora considers using it for some HBase migrations. |
| Vitess | Open-source MySQL sharding middleware; Quora thanks the Vitess team as an influence. |
| TAO / Pinterest Zen | Graph storage services cited as inspiration for a future layer that hides sharding complexity. |
| Middleware layer | A service between application and MySQL that adds routing/abstraction but can add latency. |

## TL;DR (5 bullets max)

- **Quora scaled MySQL first with vertical sharding** (move whole tables between master+replica groups) with ZooKeeper metadata and binlog-replay cutovers.
- **Huge tables made operations painful**, especially online schema changes and replication lag during moves, motivating horizontal sharding.
- **Quora built table-level, range-based sharding** with shard ranges encoded into shard names and all shard metadata stored in ZooKeeper.
- **Shard-aware DB APIs (`sharded_select`, dark reads/writes, binlog replay)** made migrations safer without needing to parse arbitrary SQL strings.
- **Shard splitting uses MySQL exchange partition** plus an atomic ZooKeeper metadata update, and is simpler than initial sharding.

## 1. Prerequisites — concepts you need first

### 1.1 MySQL replication + binlog replay (why “binlog position” matters)
**What it is:** MySQL writes an ordered change log (the **binlog**) on the primary. Replicas read and apply it in order. If you record a **binlog position**, you can replay exactly “all changes after time \(t\)”.

**Why it matters here:** Quora’s moves and migrations work by taking a consistent snapshot (dump/copy) and then **catching up** by replaying binlogs from the snapshot’s start point. This is how they avoid long downtime.

**How it works (tiny example):** Suppose table `T` has rows `{(id=1,v=10)}` at binlog position 100.

- At pos 100 you copy/dump `T`.
- Later, at pos 120, a write happens: `UPDATE T SET v=11 WHERE id=1`.
- If you restore the dump elsewhere and replay binlog entries from pos 100 → 120, the destination ends up identical.

🧠 Engineering knowledge: “Row-based binlogs” replay changes deterministically (the row values) and are typically easier for this kind of tooling than statement logs (which can depend on session state, non-deterministic functions, etc.).

### 1.2 Vertical vs horizontal sharding (what changes operationally)
**What it is:** Vertical sharding moves **whole tables** (or groups of tables) across servers. Horizontal sharding splits **one table’s rows** across shard tables.

**Why it matters here:** Quora uses vertical sharding as a placement primitive (and later even places different **shards** on different partitions). Horizontal sharding adds complexity in routing and migrations, but reduces “giant table” pain.

**How it works (tiny example):**

- Vertical: `users` table lives on MySQL-A, `posts` lives on MySQL-B.
- Horizontal: `posts` becomes `posts_shard_MIN_100`, `posts_shard_100_200`, `posts_shard_200_MAX`.

### 1.3 ZooKeeper as routing metadata (why it’s central)
**What it is:** ZooKeeper is a strongly-consistent coordination store (hierarchical nodes, watches). It’s often used for **authoritative configuration** that needs atomic updates and consistent reads.

**Why it matters here:** Quora stores:

- which tables live in which partitions (vertical sharding), and
- which shards exist and their names (horizontal sharding).

Cutovers are implemented by changing **ZK metadata** so application clients route reads/writes differently.

**How it works (tiny example):**

- `/partitions/p3/tables` contains `user_topic2_shard_MIN_abc`, …
- A cutover updates a ZK node from `partition=p1` to `partition=p3`.

🧠 Engineering knowledge: ZK gives you linearizable writes for small metadata, which reduces split-brain routing during cutover.

### 1.4 Online schema change via triggers (why big tables hurt)
**What it is:** Tools like `pt-online-schema-change` often create a new table with the desired schema, copy rows over, and attach **triggers** to mirror changes from old → new while copying.

**Why it matters here:** The blog notes multiple operational costs that scale with table size: space overhead, long runtime, lock during trigger creation, and sustained trigger overhead for the whole duration.

**How it works (tiny example):**

- You want to add an index.
- Tool creates `T_new` with the index.
- It copies rows from `T` → `T_new`.
- It installs triggers on `T` so each `INSERT/UPDATE/DELETE` is also applied to `T_new`.

If `T` is sharded into 10 shards, you can perform the change shard-by-shard and keep triggers active on only ~10% of the rows at a time.

### 1.5 Dark reads/writes (how to test migrations safely)
**What it is:** “Dark” traffic means sending requests to a new system in parallel, but not using it to serve the user. Dark reads compare results; dark writes keep a shadow copy.

**Why it matters here:** Quora uses extended dark read and write phases to build confidence that sharded tables behave correctly before switching the source of truth.

**How it works (tiny example):**

- Dark read: application reads from old table; additionally reads from sharded table and compares; logs mismatches.
- Dark write: application writes to old table; additionally writes to sharded table.

🧠 Engineering knowledge: Dark writes without 2PC can diverge (one side writes successfully, the other fails). You then need repair tooling or accept small mismatch during testing.

### 1.6 Fanout and “cross-shard indexes” (why shard-key choice dominates)
**What it is:** If a query can’t be routed to a single shard, it must query many shards (“fanout”). A cross-shard index reduces fanout by mapping a lookup key to a shard key.

**Why it matters here:** Quora chose table-level sharding partly because many secondary-index patterns would otherwise fan out to all shards. They also propose cross-shard indexes as a mitigation.

**How it works (tiny example):**

- Base table `T` is sharded by `user_id` (shard key \(x\)).
- Query pattern: `WHERE email = ?` (non-shard key \(y\)).
- Cross-shard index table `email_to_user_id(email) -> user_id` lets you first find `user_id`, then route the base query to the right shard.

## 2. The problem

### Context and requirements
📄 From the source: Quora’s MySQL stores critical content data. It is already very large (tens of TB excluding replicas) and very busy (hundreds of thousands of QPS). If MySQL becomes slow/unresponsive, the site is “severely impacted”.

Non-functional requirements implied by the blog:

- **Availability:** avoid long read/write downtime for migrations.
- **Consistency:** prefer correctness of content over serving stale/wrong results during cutover.
- **Operational safety:** ability to undo a move/migration.
- **Performance:** avoid huge-table pathologies (wrong index, schema change overhead).
- **Developer safety:** prevent SQL injection and prevent developers from writing hard-to-shard SQL patterns.

### Previous architecture (vertical sharding) and why it wasn’t enough
📄 From the source: Quora already scaled reads with Memcache + Redis, but growth in **data size and write QPS** forced sharding.

📄 From the source: Vertical sharding helped scale out, but:

- Large tables are hard to move without causing replication lag.
- Individual tables still grow very large.
- Many operational tools behave poorly on huge tables (schema changes, index mistakes).

### Why a new approach (horizontal sharding) was necessary
📄 From the source: Horizontal sharding reduces the size of each physical table, which:

- reduces blast radius of schema changes/locks/triggers,
- avoids unknown large-table risks,
- improves the ability to move shards independently,
- limits “wrong index” disasters to a shard, not the entire 1TB table.

## 3. The solution at a glance

```mermaid
flowchart LR
  App["Quora application"] -->|"DB API (structured args)"| API["DB API layer"]

  subgraph ZK["ZooKeeper (metadata)"]
    ZKp["/partitions (vertical)"]
    ZKs["/sharded_tables (horizontal)"]
  end

  API -->|"read placement + shard list"| ZK

  API -->|"unsharded_select() / insert()..."| P1
  API -->|"sharded_select() / sharded_insert()..."| Router["Shard router\n(range lookup by key)"]
  Router --> P2
  Router --> P3

  subgraph P1["Partition A (master+slaves)"]
    M1["MySQL master"]
    R1["MySQL replicas"]
    M1 --> R1
  end

  subgraph P2["Partition B (master+slaves)"]
    M2["MySQL master"]
    R2["MySQL replicas"]
    M2 --> R2
    M2 -->|"tables + shards"| S2["T_shard_MIN_x\nT_shard_x_y\n..."]
  end

  subgraph P3["Partition C (master+slaves)"]
    M3["MySQL master"]
    R3["MySQL replicas"]
    M3 --> R3
    M3 -->|"tables + shards"| S3["Other shards / other tables"]
  end
```

In one paragraph: Quora keeps MySQL data on multiple “partitions” (a master with replicas). ZooKeeper stores which tables and shards live where. The DB API layer routes normal queries to a single unsharded table, and shard-aware queries to the right shard(s) based on the sharding key (single key, list, or range). Migrations are done with snapshot copy plus binlog replay, then dark testing, then a ZooKeeper cutover.

## 4. How it works — step by step

### Running example used throughout this note
💭 Assumption / hypothetical (for illustration): We shard a large table `user_topic2(user, network_id, topic_id, creation_time, ...)` by `user` (the blog’s API example uses `user`).

We create three range shards (toy boundaries):

- `user_topic2_shard_MIN_1000` has users `< 1000`
- `user_topic2_shard_1000_2000` has users `>=1000 and <2000`
- `user_topic2_shard_2000_MAX` has users `>=2000`

### Step-by-step: serving a sharded read

1. Application calls:
   - `table="user_topic2"`, `sharding_col="user"`, `sharding_key=1500`,
   - conditions include `("user","=",1500)` and other filters like `network_id`.
2. DB API checks (sanity): the table is sharded, and caller used the expected `sharding_col`.
3. Router finds which shard range contains 1500 → `user_topic2_shard_1000_2000`.
4. API builds SQL using structured args (no raw SQL strings) and sends it to that shard’s MySQL master/replica (depending on read policy).
5. Returns rows to app.

### Step-by-step: migrating an unsharded table to sharded

```mermaid
sequenceDiagram
  participant A as App
  participant API as DB API layer
  participant Src as Source partition
  participant Dst as Sharded partition
  participant ZK as ZooKeeper
  participant R as Replay tool

  A->>API: writes/reads on table T
  API->>Src: normal select/insert/update

  note over Src,Dst: Data copy phase (snapshot-ish)
  R->>Src: read T in batches
  R->>Dst: write rows to shards (N threads)
  R->>Src: record start binlog position

  note over Src,Dst: Binlog replay phase (catch up)
  R->>Src: stream binlog from pos
  R->>Dst: apply row changes to correct shard

  note over API: Extended dark read testing
  A->>API: read T (shadow_select)
  API->>Src: select()
  API->>Dst: sharded_select()
  API-->>A: serve from Src, log mismatches

  note over API: Extended dark write testing
  A->>API: write T (shadow_insert)
  API->>Src: insert()
  API->>Dst: sharded_insert()

  note over Src,Dst: Fresh copy + replay again
  R->>Src: copy again
  R->>Dst: replay again

  note over Src,ZK: Cutover
  R->>Src: rename old table (stop traffic)
  R->>ZK: flip metadata to sharded as source of truth

  note over Dst,Src: Reverse replay (rollback insurance)
  R->>Dst: stream changes
  R->>Src: apply changes back
```

## 5. Deep dive — internals

### 5.1 Vertical sharding: moving a table between partitions
In simple terms: Quora “moves” a table by copying a consistent snapshot to a new master, replaying binlog changes to catch up, then flipping traffic by renaming + changing ZooKeeper metadata.

📄 From the source: Table move steps: dump with `mysqldump` (single transaction + binlog pos), restore on destination, replay binlogs for that table, then cutover (rename and ZK update). Undo is possible via reverse replay and metadata flip.

**What runs where**

- Copy/replay tooling runs as an operational job (script) outside MySQL.
- ZooKeeper is the authoritative metadata store for routing.
- App uses DB APIs that consult ZK.

**Why replication lag happens (mechanism)**

🧠 Engineering knowledge: Restoring a huge table and replaying many changes produces:

- heavy write load on the destination master,
- heavy apply load on destination replicas,
- large binlog volume.

Replicas can fall behind (lag). If lag becomes too large, read replicas may serve stale data or become unusable for traffic.

**Cutover consistency vs availability tradeoff**

📄 From the source: There is a brief unavailability window (“table not found”) between rename and ZK update. This is a consistency-first choice: you’d rather fail fast than route writes to two divergent copies.

```mermaid
flowchart TD
  S["Source partition\n(has table T)"] -->|"1. mysqldump + binlog pos"| Dump["Snapshot dump\n(T at pos P)"]
  Dump -->|"2. restore"| D["Destination partition\n(restored T)"]
  S -->|"3. binlog stream from P"| Replay["Replay filter\n(only table T)"]
  Replay -->|"apply"| D
  D -->|"4a. rename old T -> T__bak"| S
  S -->|"4b. update table->partition mapping"| ZK["ZooKeeper"]
  ZK -->|"new routing"| App["DB clients"]
```

### 5.2 Why horizontal sharding targets operational pain (schema changes and blast radius)
In simple terms: the biggest practical win of horizontal sharding is that many operational tasks become shard-scoped, not table-scoped.

📄 From the source: Quora calls out `pt-online-schema-change` costs on huge tables: 2× space, multi-hour runtime, an X lock to create triggers, and sustained trigger overhead.

**Trigger overhead math (from the blog’s intuition)**

📄 From the source: If a table sees \(X\) modifications/sec and a schema change takes \(H\) hours, triggers add another \(X\) modifications/sec for \(H\) hours.

💭 Assumption / hypothetical: If \(X=2{,}000\) writes/sec and \(H=10\) hours, that’s:
\[
2{,}000 \times 10 \times 3600 = 72{,}000{,}000
\]
extra triggered modifications. Sharding into 10 shards lets you apply the change one shard at a time, keeping triggers active on roughly 1/10th the data at once (the blog’s point).

**Worked example: why sharding reduces the “surface area” of an online schema change**

💭 Assumption / hypothetical (numbers picked only to make the idea concrete):

| Schema change plan | What triggers/locks apply to | What you can do operationally | Why it’s safer |
|---|---|---|---|
| Unsharded `T` (1 huge physical table) | 100% of `T` for the full duration | You either run it “all at once” or not at all | Any spike/lock/trigger overhead hits the whole dataset and the whole traffic pattern |
| Sharded `T` (10 shard tables) | ~10% of `T` at a time (one shard) | Run shard-by-shard, pause between shards, change shard order | A bad shard run has smaller blast radius, and you can throttle/rollback before impacting the rest |

This is the operational motivation the blog is pointing at: even if total work is similar, you can *schedule and control risk* shard-by-shard.

### 5.3 Table-level sharding vs database-level sharding (why “secondary indexes” force the choice)
In simple terms: sharding an entire database is conceptually simpler, but it can make common index-based queries explode into “query all shards”, which is too slow and too much engineering churn.

📄 From the source: Quora’s large codebase uses many secondary indexes assuming “no sharding”. With database-level sharding, those indexes only cover one shard, so many queries would need to query all shards unless Quora reworked indexes into separate, differently-sharded tables.

**A concrete example**

💭 Assumption / hypothetical: Suppose you have `answers(id, question_id, author_id, created_at, ...)`, sharded at DB level by `author_id`.

- Query: “all answers for question_id = 42” uses a secondary index on `question_id`.
- At DB-level sharding, answers for question 42 could be spread across many author-based shards.
- Result: you need to query all shards for question 42, then merge.

Table-level sharding lets you avoid sharding tables where this fanout would be unacceptable.

### 5.4 Range-based shard routing and shard names as metadata
In simple terms: Quora uses range sharding and encodes each shard’s key range directly into the shard table name, so the system can infer routing from names stored in ZooKeeper.

📄 From the source: Shard names look like `T_shard_x_y` where shard holds keys \(>=x\) and \(<y\). First/last shards use `MIN` / `MAX`. For binary/string keys, bounds are hex-encoded to make valid identifiers.

**Shard lookup algorithm (small)**

🧠 Engineering knowledge (typical approach consistent with the blog): keep a sorted list of shard ranges and binary-search for the range containing the key.

Example:

| Shard | Range |
|---|---|
| `T_shard_MIN_1000` | \((-\infty, 1000)\) |
| `T_shard_1000_2000` | \([1000, 2000)\) |
| `T_shard_2000_MAX` | \([2000, +\infty)\) |

Key \(k=1500\) routes to `T_shard_1000_2000`.

For a range query \([900, 2200)\), route to all shards that overlap: first two and last.

### 5.5 Sharded query API: why “structured args” matter
In simple terms: because the API already builds SQL from structured inputs, adding sharding mostly requires adding routing (choose shards) rather than parsing and rewriting arbitrary SQL.

📄 From the source: Quora’s DB APIs avoid SQL text to reduce SQL injection risk. They take explicit args like columns, conditions, order_by, etc. Sharded wrappers add `sharding_col` and `sharding_key` (None/single/list/range).

**API example (from the source, paraphrased)**

📄 From the source: Unsharded:

- columns: `["topic_id","creation_time"]`
- table: `"user_topic2"`
- conditions: `network_id = ? AND user = ?`
- order_by: `creation_time DESC`
- limit: 1

📄 From the source: Sharded wrapper adds:

- `sharding_col="user"`
- `sharding_key=user_id`

**Limitations and why they exist**

📄 From the source: joins/group-by/having/offset not supported; order-by only on sharding column.

🧠 Engineering knowledge: these features typically require either:

- distributed query planning/merge (e.g., distributed sort, group-by aggregation across shards), or
- restricting queries so they are “single shard” and thus equivalent to normal MySQL semantics.

Quora chose simpler semantics first.

### 5.6 Choosing the sharding column + cross-shard index
In simple terms: shard by the column that keeps your high-QPS/latency-sensitive queries “single shard”, otherwise you pay a heavy fanout cost.

📄 From the source: If you shard table `T` by `x`, queries filtering by `y` must examine all shards unless you introduce a cross-shard index `y -> x`. Cross-shard index updates aren’t atomic, so you need inconsistency detection/repair.

**Worked fanout example**

💭 Assumption / hypothetical:

- `T` has 20 shards.
- A user request triggers a lookup by a non-shard column \(y\).

If you fan out to 20 shards and each shard has a p99 of 8ms, your end-to-end latency is closer to the slowest shard response plus merge overhead (and you consume 20× DB capacity).

With a cross-shard index that returns a single `x`, you pay 1 lookup + 1 shard query instead of 20.

### 5.7 Migration mechanics: why “fresh copy after dark writes” is a big deal
In simple terms: dark writes are great for testing but can intentionally create divergence; doing a fresh copy resets to a clean baseline before final cutover.

📄 From the source: During extended dark write testing, mismatches can happen because there is no 2PC. If sharding uses independent auto-increment IDs, data will diverge quickly. Therefore Quora does a **fresh copy** before final replay/cutover.

**Worked example: how dark writes create divergence, and how “fresh copy” fixes it**

💭 Assumption / hypothetical:

| Time | Event | Unsharded table (source of truth) | Sharded tables (shadow) |
|---|---|---|---|
| \(t0\) | Start dark writes | consistent | consistent |
| \(t1\) | `INSERT` succeeds on unsharded, fails on one shard (no 2PC) | row exists | row missing |
| \(t2\) | Another `INSERT` uses independent auto-increment on sharded side | row id=101 | row id=9001 (different) |
| \(t3\) | You stop dark writes | has “real” state | has drift (missing rows, different IDs) |

If you cut over at \(t3\), you inherit drift. A **fresh copy** restarts from a clean snapshot of the unsharded state, discarding the drift, and then binlog replay catches up deterministically from a known position (the blog’s workflow).

**Duplicate inserts during replay**

📄 From the source: Quora may ignore duplicate insert errors during replay because replay starts at the binlog position when copy started, so some writes can be replayed even though they’re already in the copied dataset.

🧠 Engineering knowledge: this is essentially “at-least-once apply” during the transition; idempotency (or tolerating duplicates) is required.

### 5.8 Splitting a shard with exchange partition
In simple terms: Quora splits a shard by temporarily converting it into a partitioned table, then swapping each partition out into its own new shard table, and finally atomically updating metadata.

📄 From the source: Steps: online schema change to make two partitions \(<z\) and \(\ge z\), rename to stop traffic, create empty child shards, exchange partitions, atomically update ZK metadata.

```mermaid
flowchart LR
  Old["Old shard table\nT_shard_x_y"] -->|"online schema change"| Part["Partitioned table\nP0 (<z), P1 (>=z)"]
  Part -->|"rename + stop traffic"| Stop["Traffic paused\nfor this shard"]
  Stop -->|"exchange partition P0"| New1["New shard\nT_shard_x_z"]
  Stop -->|"exchange partition P1"| New2["New shard\nT_shard_z_y"]
  Stop -->|"atomic metadata update"| ZK["ZooKeeper\n(remove old, add new)"]
  ZK -->|"routing resumes"| Live["Traffic resumes\non child shards"]
```

## 6. Scaling & performance math

📄 From the source: Data in MySQL is “tens of TB” excluding replicas; QPS is “hundreds of thousands”.

### 6.1 What “hundreds of thousands QPS” implies for shard fanout
💭 Assumption / hypothetical:

- Total MySQL QPS: 300k.
- Only 2% of requests use a non-shard-key query that fans out.
- Number of shards for that table: 20.

Fanout QPS load on shards from those requests alone:

\[
300{,}000 \times 0.02 \times 20 = 120{,}000 \text{ shard-queries/sec}
\]

That’s why Quora is cautious about:

- choosing too many shards, and
- allowing arbitrary query patterns (joins, group by, offsets).

### 6.2 The real bottlenecks described by the blog

- **Operational throughput bottleneck:** schema changes and table moves on huge tables take too long, consume too much space, and create risky locks/triggers.
- **Replication bottleneck:** restores and replays can create replica lag.
- **Tail-latency bottleneck:** a single huge table makes index mistakes and maintenance operations have massive blast radius.

### 6.3 What changes at 10× / 100×
🧠 Engineering knowledge (consistent with the blog’s direction):

- At 10× size, operations become the limiting factor (schema changes, shard splitting, moving shards).
- At 100×, you likely need stronger automation: continuous rebalancing, hot-shard mitigation, more systematic cross-shard indexes, and/or a higher-level storage API (graph storage service) that constrains access patterns.

## 7. Design decisions & alternatives

| Decision | Quora chose | Why (from the source) | Plausible alternative | Tradeoffs |
|---|---|---|---|---|
| Build vs buy sharding | Build | Integration cost, reuse vertical sharding + replay tools, structured DB APIs, avoid extra middleware layers | Vitess or other sharding middleware | Faster start but more coupling/operational surface, plus potential latency and SQL parsing needs |
| Shard DB vs shard tables | Table-level | Avoid reworking large codebase’s secondary-index patterns that would fan out | DB-level sharding (`quoradb1`, `quoradb2`, …) | DB-level is conceptually simpler but can require huge query/index refactors |
| Range vs hash sharding | Range | Frequent range queries; similar to HBase region ranges | Hash | Hash evens distribution but makes range queries expensive |
| Metadata store | ZooKeeper | Already used for vertical sharding metadata | Service registry DB / config service | Need strong consistency and atomic updates; ZK is common but operationally non-trivial |
| Query semantics | Limited (no joins, etc.) | Keep API and routing simple | Distributed query engine | More power but more latency/complexity and harder correctness |

📄 From the source + comments: Readers proposed NoSQL (DynamoDB), HBase, or distributed SQL (TiDB, MariaDB Xpand). The source notes Quora already uses HBase but dislikes p99 latency and “slowness spreading”; Quora considers MyRocks and a graph storage layer.

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Destination replica lag during move/migration | Replica lag metrics, replay backlog | Stale reads, reduced capacity | Rate limit copy/replay, pause, add replicas | Keep bulk ops throttled; schedule ops; capacity headroom |
| “Table not found” during cutover | Application error spikes | Brief request failures | Retry at app layer, complete ZK update | Minimize window; automate cutover sequence; staged routing |
| Wrong shard routing (bad metadata / bug) | Mismatch logs, error rates | Wrong reads/writes | Roll back ZK mapping; reverse replay | Strong validation, sanity checks (`sharding_col`), canary dark reads |
| Binlog replay duplicates | Replay job logs duplicate key errors | Noise, partial inconsistency if mishandled | Ignore duplicates where safe (as source says) | Use idempotent apply; row-based binlogs |
| Cross-shard index inconsistency | Periodic audits, mismatch rates | Fanout regressions or wrong routing | Repair job recomputes index | Design repair pipelines; accept eventual consistency |
| Schema change abort due to load spike | Tool status, on-call alerts | Delayed schema rollout | Restart, shard-by-shard | Schedule, throttle, shard to reduce trigger surface |
| Hot last shard (auto-increment) | Per-shard QPS/size metrics | Skewed load; tail latency | Split last shard at end boundary | Pre-split, small initial last shard, proactive growth monitoring |

## 9. Critical evaluation

**Strengths**

- 📄 From the source: Consistency-first cutovers and an undo path reduce data-loss risk.
- 📄 From the source: Structured DB APIs reduce SQL injection risk and make sharding integration feasible.
- 📄 From the source: Range sharding matches workload with frequent range queries.
- 🧠 Engineering knowledge: Reusing binlog replay is a strong pattern because it leverages MySQL’s existing replication semantics.

**Weaknesses / hidden costs**

- 🧠 Engineering knowledge: Restricting query semantics pushes complexity into the application (manual joins/aggregations).
- 🧠 Engineering knowledge: ZooKeeper as a central metadata dependency can become an operational single point of failure if clients can’t read routing metadata (mitigated by caching but still tricky).
- 📄 From the source: Cutovers still have a brief unavailability window.
- 🧠 Engineering knowledge: Fanout queries are a constant threat; cross-shard indexes add correctness and repair complexity.

**Potential improvements (hypothetical)**

- 💭 Assumption / hypothetical: add “single-shard proof” static checks in the DB API layer (reject queries that can’t be proven to target ≤1 shard for latency-critical paths).
- 💭 Assumption / hypothetical: add automated shard rebalancing and background consistency audits (especially if cross-shard indexes expand).

## 10. Interview angle (Staff / Principal)

### How to present this design in an interview
Frame it as an operations-driven redesign:

- Start with scaling signals (tens of TB, 100k+ QPS) and operational pain (schema changes, huge-table risks).
- Describe vertical sharding as the initial scale-out mechanism (table placement + ZK metadata + binlog replay cutover).
- Motivate horizontal sharding specifically as a way to reduce blast radius and unlock more scale-out.
- Highlight the “migration safety playbook”: copy → replay → dark reads/writes → fresh copy → cutover → reverse replay.
- Call out explicit tradeoffs: limited query semantics, consistency-first cutover, metadata centralization.

### Follow-up questions (with model answers)

**Q1: Why not just use Vitess or a distributed SQL DB?**  
📄 From the source: Quora’s reasons were integration cost, reuse of existing infra, and avoiding extra middleware layers. 🧠 Engineering knowledge: managed/distributed SQL can reduce sharding pain but adds new operational models and query semantics; the choice depends on org maturity and workload.

**Q2: Why does the migration include “fresh copy” after dark writes?**  
📄 From the source: dark writes can diverge without 2PC, so a fresh copy resets state before final cutover. This turns a messy parallel-write phase into a clean snapshot + replay again.

**Q3: What’s the biggest risk in range-based sharding?**  
🧠 Engineering knowledge: hot ranges (skew) and uneven growth (especially the last shard for auto-increment) can cause hotspots. Quora mitigates by keeping a small last shard initially and splitting the last shard at the end boundary.

**Q4: Why are joins/group-by/offset hard in sharded APIs?**  
🧠 Engineering knowledge: they require distributed query execution and global ordering/aggregation across shards, which adds complexity and often hurts latency. Quora chose to start with restricted semantics.

**Q5: How do you ensure shard metadata updates are safe?**  
📄 From the source: use ZK and do atomic updates when changing shard lists (especially for shard splits) and when flipping source-of-truth during cutover.

**Q6: How do you detect “bad routing” bugs?**  
📄 From the source: dark reads compare old vs new results; mismatches are logged. 🧠 Engineering knowledge: add invariants (sanity-check shard key constraints), canaries, and replay audits.

### Common mistakes candidates make

- Ignoring operational workflows (schema changes, migrations, rollback paths) and only describing steady-state routing.
- Proposing hash sharding for workloads dominated by range queries (or vice versa).
- Pretending fanout is “fine” at 100k+ QPS without doing the math.
- Assuming cross-shard indexes are “free” (they create repair/consistency work).

## 11. Key insights & reusable patterns

- **Snapshot + log replay + metadata cutover** is a powerful general pattern for migrations (databases, queues, caches).
- **Constrain query shape** (via APIs) to make sharding tractable; arbitrary SQL is a sharding tax you pay forever.
- **Shard for operations**: schema changes and maintenance are often the real scaling bottleneck, not just steady-state reads.
- **Design rollback early**: reverse replay and metadata flip keep changes reversible.

## 12. Common misconceptions

- “Sharding is only about QPS.” In practice, the blog shows it’s often about **operational pain** (schema changes, huge-table risks).
- “Range sharding always hotspots.” It can, but if your workload needs range queries, hash sharding can be worse; you mitigate hotspots with careful boundaries and splits.
- “Dark writes prove correctness.” They increase confidence but also introduce divergence without 2PC; you still need a clean final snapshot/replay.

## 13. Revision cheat sheet

- **Vertical sharding**: move whole tables between partitions (master+replicas). Snapshot dump + binlog replay + rename + ZK flip. Undo via reverse replay.
- **Horizontal sharding**: split a big table into shard tables. Quora chose **table-level** + **range-based**.
- **Metadata**: ZooKeeper stores table placement and shard lists.
- **API**: structured DB API + `sharded_*` wrappers with `sharding_col` + `sharding_key`.
- **Migration**: copy → replay → dark reads → dark writes → fresh copy → replay → cutover → reverse replay.
- **Shard split**: online schema change to partitions + exchange partition + atomic ZK update.

## 14. Self-test questions

1. Why does Quora prefer range-based sharding over hash-based sharding?
2. What exactly causes the “table not found” window during cutover?
3. Why is sharding at the database level harder for Quora than sharding at the table level?
4. What does `sharding_key=None` mean in `sharded_select()` and why is it dangerous at scale?
5. Why can binlog replay produce duplicate insert errors, and why is it acceptable to ignore them in this workflow?
6. Why do dark writes without 2PC create divergence, and how does the “fresh copy” phase address it?
7. How does exchange partition make shard splitting “instant” compared to row-by-row copy?

<details><summary>Answer</summary>

1. 📄 From the source: Quora has frequent range queries, which range sharding supports efficiently. Hash sharding would make range queries fan out to all shards.
2. 📄 From the source: the table is renamed on the source partition to stop traffic, and only after that is ZK updated to route to the destination. Between those steps, clients can look up the table and find it missing.
3. 📄 From the source: Quora’s large codebase uses many secondary indexes. With DB-level sharding, many index queries would need to query all shards unless they rework indexes into separate tables with different sharding.
4. 📄 From the source: it means query all shards. It’s dangerous because it multiplies load and tail latency by the number of shards.
5. 📄 From the source: replay starts from the binlog position at the *start* of the copy, so some inserts might already have been copied and then also replayed. Ignoring duplicates is acceptable if the replay is otherwise correct and idempotent.
6. 📄 From the source: without 2PC, writing to old and new can partially fail or use different auto-increment IDs, causing mismatches. A fresh copy resets the destination to a consistent snapshot before final cutover.
7. 📄 From the source: exchange partition swaps a partition with a standalone table at metadata level, avoiding copying rows.

</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Intro + team | Quora scaled MySQL; focus on sharding challenge; team listed | 📰 intro; Keywords (context) |
| MySQL at Quora | Critical data in MySQL; tens of TB (excl replicas); hundreds of thousands QPS; HBase also used; MySQL slowness severely impacts site | 📰 “MySQL at Quora”; §2; §6 |
| Caching | Memcache + Redis used; Redis lists are a reason for both | 📰 intro; Keywords (Memcache, Redis) |
| Vertical Sharding (definition) | Move tables between hosts; multiple masters with different tables; “partition” = master + slaves | 📰 Vertical sharding; Keywords (Partition) |
| ZK metadata for vertical sharding | Partition→tables and partition→hosts mappings in ZK | 📰 Vertical sharding; §1.3; §5.1 |
| Table move step 1 | `mysqldump` single transaction + binlog position | 📰 Vertical sharding steps; §5.1; §1.1 |
| Table move step 2 | Restore dump on destination master | 📰 Vertical sharding steps; §5.1 |
| Table move step 3 | Replay binlogs for table on destination | 📰 Vertical sharding steps; §5.1 |
| Table move cutover steps | Rename table then update ZK; window of “table not found” | 📰 Vertical sharding; §5.1; §4 seq diagram |
| Consistency vs availability | Approach favors consistency over availability | 📰 Vertical sharding; §5.1 |
| Undo for table move | Reverse replay + ZK flip back | 📰 Vertical sharding; §5.1; §11 |
| Vertical sharding disadvantages | Large tables cause replication lag; join constraint; few joins; transactional functionality reduced | 📰 Vertical sharding drawbacks; §2 |
| Need for Horizontal Sharding | Individual tables still huge; reasons for horizontal sharding | 📰 Need for horizontal; §2 |
| Reason: unknown risks | Most companies shard; not doing is risky | 📰 Need for horizontal; §2 |
| Reason: online schema change issues | 2× space; hours/day; X lock; triggers overhead; sharding reduces % locked | 📰 Need for horizontal; §5.2; §1.4 |
| Reason: limits vertical sharding | Huge tables not good for table move | 📰 Need for horizontal; §2 |
| Reason: other issues | MySQL wrong index on 1TB is worse than on 100GB | 📰 Need for horizontal; §2; §6 |
| Horizontal Sharding topics list | Enumerates decisions/components to discuss | 📰 “Horizontal sharding” roadmap; structure of note |
| Build vs buy decision | Quora chose build; multiple reasons listed | 📰 Build vs buy; §7 table; §5.5 |
| Shard DB vs table | DB-level simpler; table-level less effort due to secondary index patterns | 📰 DB vs table; §5.3 |
| Range vs hash | Quora uses range queries; starts with range-based; HBase regions are range-based | 📰 Range vs hash; §5.4; Keywords |
| Shard naming | Encode range into `T_shard_x_y`, MIN/MAX, hex for string bounds | 📰 Range-based details; §5.4 |
| Shard metadata in ZK | `sharded_tables` node; children are tables; table node children are shards | 📰 Metadata; §1.3; §5.4 |
| API for sharded tables | Existing structured API; add `sharded_*` wrappers; `sharding_col` and `sharding_key` union; limitations | 📰 API; §5.5; §4 |
| Choosing sharding column | Non-shard column queries fan out; cross-shard index concept + consistency issues | 📰 Choosing column; §5.6; Keywords |
| How many shards | Avoid too many shards due to fanout; shard size targets; use Hive dumps for boundaries | 📰 How many shards; §6; Keywords |
| Migration steps | Copy, replay, dark read, dark write, fresh copy, replay, short dark read, cutover, reverse replay | 📰 Migration recipe; §4 seq; §5.7 |
| Row-based binlogs + duplicates | Use row-based binlogs; ignore duplicate inserts during replay | 📰 Migration; §5.7; §1.1 |
| Shard grows too large | Splitting shard via exchange partition; steps; special case for last shard in auto-increment | 📰 Shard split; §5.8 |
| Current status / future work | Sharded three tables; consider MyRocks + graph storage service | 📰 Current status; §7 alternatives; Keywords |
| Acknowledgements | Thanks Vitess team + named Quora engineers | 📰 acknowledgements; References |
| Comments (NoSQL / TiDB / DynamoDB) | Readers suggest alternatives; author notes HBase p99 issues and slowness spreading | 📰 comments section; §7 |

## References

- 📄 Source (cached locally in this workspace): “MySQL sharding at Quora” (Quora Engineering, Vamsi Ponnekanti) — URL listed above.
- 📄 From the source: Facebook TAO paper: “TAO: Facebook’s Distributed Data Store for the Social Graph” (referenced by the post).
- 📄 From the source: Pinterest Zen talk/blog (referenced by the post).
- 📄 From the source: Percona `pt-online-schema-change` documentation (referenced by the post).
- 📄 From the source: MySQL docs on binary logs and “exchange partition” (referenced by the post).
