# Horizontally scaling the Rails backend of Shop app with Vitess — Explained

> **Source:** [Horizontally scaling the Rails backend of Shop app with Vitess](https://shopify.engineering/horizontally-scaling-the-rails-backend-of-shop-app-with-vitess) · Shopify · 2024-01-17
> **Concept:** 05-databases-storage-and-caching
> **Related sources used:** none (offline run; no web fetches)
> **Access notes:** Used local cached source text at `sources/cache/shopify-vitess-shop-app.md` (includes the original URL). Images/diagrams from the post weren’t captured, so diagrams below are recreated from the text. Linked docs/blogs in the post were not fetched (offline constraint).
> **Reading time:** ~55 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: Shopify’s Shop app had “hockey stick” growth, with millions of users onboarding. The backend was a Ruby on Rails monolith using MySQL (internally managed as **KateSQL**) as the primary datastore.

📄 From the source: The team first did a lot of sensible scaling work around the database:
- Horizontally scaled background jobs.
- Added/expanded caching.
- Used a horizontally scaled message bus where it helped.
- Looked for classic DB bottlenecks (slow queries, limited connections).

📄 From the source: Even with those improvements, MySQL was still the main bottleneck. They tried splitting the primary database into multiple databases (“federation”). Rails supports multiple databases, so they grouped large tables into separate DBs and used **GhostFerry** (an online data migration tool) to move some tables.

📄 From the source: Federation bought them time and reduced blast radius (one domain breaking didn’t take down everything). But eventually they hit the limit of “one big MySQL” again:
- Disk grew to many terabytes.
- Schema migrations took **weeks** for the biggest tables.
- They throttled background jobs when the database was too busy.
- They couldn’t keep splitting without more app-layer complexity and cross-database transactions.

📄 From the source: They held off on **sharding** because of complexity, but incremental improvements were no longer enough. They needed an overhaul.

📄 From the source: They evaluated multiple approaches:
- **Multi-tenant pod architecture** (Shopify’s broader “pods” model), but Shop app has different properties (many more end-users; one user has small impact vs one big merchant).
- Move frequent writes to key-value stores (but they wanted SQL + indexes and needed durability).
- Federation across many MySQLs (already used; issues include slow migrations, hard cross-DB joins, higher app complexity).
- Managed horizontally scaled cloud databases (they preferred to run primary datastores themselves; also needed SQL compatibility in an existing Rails app).

📄 From the source: **Vitess** stood out. It’s an open-source layer on top of MySQL that:
- Lets you shard and re-shard MySQL.
- Coordinates schema migrations across shards.
- Provides connection pooling and some protection from bad queries.
- Is mostly SQL-compatible.

📄 From the source: The blog defines key terms:
- **Shard**: subset of a database, with a single writer and multiple replicas.
- **Keyspace**: logical database containing tables on one or more shards; can be sharded or unsharded.
- **VSchema**: Vitess schema that describes keyspaces/shards, helping routing and advanced features.
- **VTGate**: proxy/query router and transaction coordinator; query path is `App → VTGate → VTTablet → MySQL`.
- **VTTablet**: runs alongside MySQL; handles features including connection pooling.

📄 From the source: First big decision: choose a sharding key. They chose `user_id` because most data is user-owned. They planned:
- A sharded `users` keyspace for user-owned tables.
- An unsharded `global` keyspace for non-user-owned data.
- They enforced that `users` contains only user-owned tables, to keep the system easier to reason about.

📄 From the source: Before migration, they had to fix their data model. Some data belonged to an **Account** that belonged to a **User**, and many tables had `account_id` but not `user_id`. They added `user_id` columns and backfilled them. This was time-consuming because some tables had **billions of rows** and the DB was already near capacity. Their takeaway: do it early.

📄 From the source: They built **query verifiers** in the application layer to find queries incompatible with Vitess. They credit verifiers as the single most important reason the move succeeded. The verifiers checked correctness, routing, and data distribution, preventing:
- Cross-shard performance landmines (scatter queries).
- Data inconsistencies from partially committed cross-shard transactions.

📄 From the source: Their verifier types:
- **Missing sharding key**: for sharded tables, ensure queries include sharding key in the `WHERE` clause.
- **Cross database transaction**: ensure all writes in a transaction go to the same database (regardless of Vitess vs non-Vitess).
- **Cross shard transaction**: ensure all writes in a transaction (within the sharded keyspace) target the same shard. They avoided cross-shard transactions because Vitess’s default atomicity model can partially commit: if shard 1 commits but shard 2 fails, shard 1 won’t roll back.
- **Cross shard write**: like cross-shard transaction, but for non-transactional multi-row writes (`update_all`, `delete_all`).
- **Cross keyspace query**: block joins across keyspaces (table in keyspace A joined to table in keyspace B).

📄 From the source: They rolled out verifiers carefully:
- Enforced in dev/test first so new code couldn’t introduce violations.
- Ran a parallel CI pipeline using Vitess as backend to catch violations early.
- Built a list of offending queries, enabled verifiers for new code early, and gradually fixed old violations.
- Added patches to inject the sharding key when appropriate.
- Built “Danger” helper methods (company-internal convention) to explicitly bypass verifiers for rare cases (like maintenance tasks spanning many users).
- In production, started with log-only mode (no exceptions), plus weekly reports of violations + callsites.

📄 From the source: They explain why sharding key matters for performance. Without `user_id`, a query like `SELECT * FROM orders WHERE id = ?` can become a **scatter query** (sent to all shards). With `user_id`, `SELECT * FROM orders WHERE user_id = ? AND id = ?` can be routed to one shard.

📄 From the source: Because Rails 7.0 didn’t make “always include sharding key” easy, they created some temporary ActiveRecord patches:
- A way to get a sharding key from any ActiveRecord object.
- Patches so sharding key is propagated to `update`, `delete`, `lock/reload`.
- A `join_condition` option for associations so `has_many` / `belongs_to` / `has_one` queries become shard-targeted.
They expected Rails 7.1 **composite keys** to reduce the need for patches later.

📄 From the source: Schema migrations were a major pain point pre-Vitess (weeks for large tables). Vitess supports migration strategies like `vitess` (native) and `gh-ost`. They initially tested on Vitess v14 when native migrations were experimental and found a bug where long throttling (>10 minutes due to replication lag) could terminate migrations. The community fixed it. In production they use Vitess v15 and the native `vitess` strategy, which is now recommended. They also built a custom UI on top of Vitess SQL commands to manage migrations.

📄 From the source: Rails schema caching mattered operationally. To avoid overloading the DB on deploy boot, they used Rails schema cache dumps. But Vitess didn’t provide a convenient hook from app code “when migration is complete”. They built an application-layer background job that:
- Queues when a Vitess migration is submitted,
- Polls status,
- When complete on all shards and no other migrations are active, dumps the new schema.
This avoids inconsistent schema reads (Rails might connect to a shard that hasn’t finished migrating).

📄 From the source: Migration plan happened in three phases.

📄 From the source: **Phase 1: “Vitessifying”**
- Start: regular MySQL (KateSQL) with connections via **ProxySQL**.
- End: a “vitessified” MySQL behind Vitess, as a single unsharded `users` keyspace containing all tables; all connections go through VTGate.
Their term **Vitessifying** means taking an existing MySQL and turning it into a keyspace in a Vitess cluster without explicitly moving data.
Implementation details:
- Run a **VTTablet** alongside each `mysqld`. VTTablet and MySQL can communicate via a socket on same host (or across network if separated).
- Allocate resources: Vitess rule-of-thumb is VTTablet gets about as many CPUs as mysqld; VTTablet memory use is generally low.
- Ensure keyspace is accessible via **VTGates**.
It required no downtime and was transparent to the app.

📄 From the source: They then did a safe connection switch:
- Added ability for app code to connect via VTGate.
- Built a dynamic connection switcher (application-layer feature flag / staged rollout primitive) so they could choose per-request whether to route through ProxySQL (old) or VTGate (new).
- Started with low-risk production components like background jobs that have automatic retries.
- Gradually increased percentage through VTGate while monitoring.
- Once fully rolled out, removed ProxySQL.

📄 From the source: **Phase 2: split into multiple keyspaces**
- Start: one unsharded keyspace with all tables.
- End: three unsharded keyspaces: `global`, `users`, `configuration`.
Rationale:
- `users`: user-owned tables.
- `global`: non-user-owned tables.
- `configuration`: rarely written tables; also used later for sequences.

📄 From the source: They used Vitess **MoveTables** workflow to move tables between keyspaces:
- Practiced every step in staging (they had two staging environments).
- Built checklists and “bail out” commands.
- In production: blocked schema migrations, disabled schema caches for safety.
- Created the new keyspaces.
- Added Rails `database.yml` entries per keyspace (treating each keyspace like a separate DB).
- Used a cross-keyspace verifier to prevent future cross-keyspace joins.
- Discovered issues in staging: canceled operations can leave journal entries/artifacts; they had to clean up before retrying.
- After moving, ran **VDiff** to verify integrity; also manually checked collation and character set stayed unchanged.
- Switched traffic, completed MoveTables with `--keep_data --keep_routing_rules`.
  - They avoided dropping big tables to prevent stalls in MySQL 5.7.
  - Instead, renamed old tables with `_old`, then removed routing rules.

📄 From the source: **Phase 3: shard the “users” keyspace**
- Start: 3 unsharded keyspaces.
- End: `users` is sharded; `global` and `configuration` stay unsharded; plus a sharded lookup keyspace for **Lookup Vindexes**.
They note: Vitess looks like regular MySQL when unsharded; sharding introduces complexity (VSchema management).
Prerequisites before sharding: **Sequences** and **Vindexes**.

📄 From the source: Sequences solve auto-increment in sharding:
- Rails default integer auto-increment IDs don’t work when IDs must be unique across shards.
- Vitess sequences are backed by a table in an unsharded keyspace (so there is one coordinator).
- VTTablet reserves and caches a block of IDs to reduce writes.
- In production, they set cache to **1000**.
- Cache is a tradeoff: too small → sequence table becomes bottleneck; too large → more “lost” IDs when VTTablet restarts.
Migrating existing tables to sequences required:
1) find current max id,
2) set sequence `next_id` to `max_id + buffer`,
3) update VSchema to start using the sequence.

📄 From the source: Vindexes help with global uniqueness and cross-shard queries:
- Unique indexes in MySQL only guarantee uniqueness within one shard.
- If you don’t pass the sharding key, queries can become cross-shard.
- **Lookup Vindexes** are lookup tables maintained by Vitess on insert/update/delete.
They chose between:
- `consistent_lookup_unique` (preferred), and
- `lookup_unique` (older, slower, requires 2PC).
They used `consistent_lookup_unique` to enforce global uniqueness, created them before sharding (so sharding doesn’t break uniqueness).
They later adopted a philosophy of avoiding lookup vindexes unless necessary because:
1) writes are slower (extra maintenance work),
2) test suite becomes slower because `consistent_lookup` has a limitation: an insert then update/delete in same transaction for the same lookup value isn’t supported. They kept parity between dev/prod to avoid CI vs prod differences.
They also explain when lookup vindexes are not needed: UUID-like keys, or unique indexes that include the sharding key (so uniqueness is “global” because all rows for a sharding key are in one shard).
They created a separate sharded keyspace for lookup vindexes to (a) learn sharding earlier, (b) enforce correct sharding IDs in users keyspace, (c) improve tooling/observability, and (d) avoid a single unsharded DB being bottleneck for lookup inserts.

📄 From the source: Actually adding shards was the riskiest step. They ran a week-long hackathon to learn sequences/vindexes/sharding. They encountered ~**25 bugs** across Vitess and app/infrastructure layers.

📄 From the source: Production resharding steps:
- Disabled schema caches and migrations.
- Disabled Vitess tablet throttler because it caused issues in tests.
- Created new shards matching the source shard specs.
- Kicked off **Reshard** workflow.
- Process took about **a week**.
During copy, replication flow throttled when MySQL **history list length (HLL)** was too high, then resumed as HLL came down.

📄 From the source: After copying, they ran VDiffs:
- Saw HLL grow to **over 1 million** in about **15 minutes** during VDiff.
- Saw transient connection errors that typically auto-recovered.
- VDiff uses long-running queries on source and target.
- On a larger table, VDiff error actually stopped the workflow; reshard resumed after they stopped the VDiff.
They found VReplication resilient: it survived unplanned failover and a config change that required instance replacement.

📄 From the source: They switched replica reads to new shards, waited a few hours, then switched primary reads and writes. At that point, writes went to new shards and reverse replication flowed back to the original shard. About an hour later, reverse replication stopped with a duplicate key error.

📄 From the source: Root cause was a “complex flow” doing `UPDATE row_1 → INSERT row_2 → DELETE row_1` quickly. This worked on a single shard but broke with shards because row_1 and row_2 can be on different shards and there are no ordering guarantees across shards. Vitess has a feature to minimize skew, but it only mitigates. They were replicating from replica tablets (which might reduce skew by removing replica lag), but didn’t know if it would fully prevent it. Since new shards were healthy, they proceeded to complete the reshard.

📄 From the source: Cleanup after sharding:
- Schema migrations across shards have edge cases because shards finish at different times.
- They require added/removed columns be included in Rails `ignored_columns` so queries don’t reference columns mid-rollout.
- They run schema migrations with `--singleton` so only one migration runs at a time per keyspace.
- They removed MySQL auto-increment from tables once sequences are in charge, reducing a low-probability/high-impact failure where MySQL auto-increment might be used incorrectly.

📄 From the source: Parting thoughts: sharding their primary datastore “unlocked unrestricted growth.” Migrations now take **hours instead of weeks**. They no longer hit capacity-driven throttling (replica lag, MySQL threads). Now they can scale by adding shards. Cost: more complexity; developers must learn sequences, vindexes, and VSchemas. They compare learning Vitess abstractions to learning MySQL indexes.

📄 From the source: Their lessons:
- Pick sharding strategy earlier than you think; backfilling huge tables is painful.
- Practice important steps thoroughly in staging (including high-volume dummy data).
- Invest heavily in query verifiers; remove cross keyspace/shard transactions; reduce cross keyspace/shard queries; keep a list of violations and burn it down; triple check verifiers.

📄 From the source: What’s next: stabilize and simplify, fix issues found during switch. After upgrading to Rails 7.1 (composite keys), remove most custom patches and align with Rails future.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| **Vitess** | An open-source system that sits “in front of” MySQL to provide sharding, resharding, schema migration coordination, and request routing. |
| **Shard** | One partition of a logical database; in this blog it’s “one writer + multiple replicas” that owns a slice of the rows. |
| **Keyspace** | Vitess’s logical database boundary. A keyspace can be unsharded (one shard) or sharded (many shards) and contains a set of tables. |
| **Sharding key** | The column used to decide which shard a row belongs to (Shop app chose `user_id`). |
| **Scatter query** | A query VTGate can’t route to one shard, so it fans out to many/all shards and merges results. |
| **VSchema** | The Vitess schema/config that tells VTGate how tables are sharded and which vindexes/sequences apply. |
| **VTGate** | Vitess’s query router/proxy that plans queries and routes them to the right VTTablet(s). |
| **VTTablet** | A Vitess process deployed next to MySQL that serves queries for that shard and can cache/coordinate things like sequence IDs. |
| **ProxySQL** | The pre-Vitess MySQL proxy Shop app used; they gradually replaced it with VTGate. |
| **KateSQL** | Shopify-internal managed MySQL offering used by Shop app before (and under) Vitess. |
| **Vitessifying** | Shopify-internal term for converting an existing MySQL into a Vitess keyspace (adding VTTablet + routing via VTGate) without moving data. |
| **GhostFerry** | An online MySQL migration tool they used earlier to move tables to new databases (federation). |
| **Query verifier** | App-layer correctness checks that flag/stop unsafe SQL patterns before they reach Vitess (missing sharding key, cross-shard transactions, etc.). |
| **Cross-keyspace query** | A query that joins or otherwise uses tables from multiple keyspaces, which they forbade for safety/performance. |
| **Cross-shard transaction** | A transaction that writes to more than one shard; they avoided it due to partial-commit risk. |
| **MoveTables** | Vitess workflow to move tables from one keyspace to another while keeping the system online. |
| **VReplication** | Vitess’s replication/workflow machinery used to copy data during MoveTables/Reshard and keep it in sync. |
| **VDiff** | Vitess verification step that compares source vs target data during workflows to detect mismatches. |
| **Reshard** | Vitess workflow to split one shard into multiple shards (or otherwise change shard layout). |
| **Sequence (Vitess)** | Vitess mechanism that replaces MySQL `AUTO_INCREMENT` to generate unique IDs across shards, backed by a table in an unsharded keyspace. |
| **Sequence cache (block allocation)** | VTTablet optimization: reserve a block of sequence IDs (Shopify set 1000) so not every insert hits the sequence table. |
| **Vindex** | A Vitess “virtual index” that helps map values to shards; includes “primary vindex” (distribution) and lookup vindexes (global uniqueness / routing). |
| **Lookup Vindex** | A Vitess-maintained lookup table used to map a value to a shard and optionally enforce global uniqueness. |
| **`consistent_lookup_unique`** | A specific lookup-vindex type they chose to enforce uniqueness across shards (and avoid older 2PC behavior). |
| **Two-phase commit (2PC)** | A distributed commit protocol; mentioned because older lookup vindexes require it, adding latency and failure modes. |
| **ActiveRecord** | Rails ORM layer; they patched it to propagate sharding keys into generated SQL so queries stay shard-targeted. |
| **`join_condition` (custom option)** | Their patch/extension so Rails associations include sharding key constraints, avoiding scatter queries. |
| **Schema cache (Rails)** | A dumped snapshot of table schema Rails loads on boot to avoid hitting the DB for schema metadata during deploys. |
| **Migration strategy `vitess`** | Vitess-native online migration mode; on v15 it’s recommended and supports resilience/fast revert. |
| **Migration strategy `gh-ost`** | GitHub’s online schema migration tool supported by Vitess as an alternative strategy. |
| **History list length (HLL)** | MySQL internal pressure signal (undo history length). In their reshard copy/VDiff, high HLL caused throttling/pauses. |
| **Tablet throttler** | A Vitess component that can throttle replication/workflows; they disabled it during sharding due to issues in tests. |
| **`ignored_columns` (Rails)** | Rails setting to ignore columns in queries; used to survive a period where shards differ during rolling migrations. |
| **`--singleton` (migrations)** | Running one schema migration at a time per keyspace to reduce shard skew and edge cases. |
| **“Danger helpers”** | Company-internal convention: explicit escape hatches to bypass verifiers for rare maintenance operations, with extra scrutiny. |
| **Staged rollout primitive** | Shopify-internal gradual rollout control used to shift traffic from ProxySQL to VTGate safely. |

## TL;DR (5 bullets max)

- **Vitess let Shop app keep SQL/MySQL while unlocking horizontal scale**: sharding + resharding + coordinated migrations + better connection management.
- **They made `user_id` the sharding key** and enforced that the sharded `users` keyspace contains only user-owned tables to simplify reasoning.
- **Query verifiers were the critical safety net**: they prevented scatter queries, cross-keyspace joins, and cross-shard partial-commit hazards.
- **The migration was phased**: “vitessify” (no downtime) → split keyspaces with MoveTables + VDiff → shard `users` with sequences + lookup vindexes + reshard workflows.
- **Outcome**: schema migrations dropped from **weeks to hours**, and future scaling becomes “add shards,” at the cost of more abstraction/operational complexity.

## 1. Prerequisites — concepts you need first

### Sharding and why the sharding key dominates performance
**What it is:** Sharding splits one logical database into multiple physical databases (“shards”), each owning a subset of rows.

**Why it matters here:** In Vitess, routing depends on the sharding key. If your SQL doesn’t include it, you risk scatter queries or cross-shard writes.

**How it works (tiny example):** Suppose you shard by `user_id % 4`:
- Shard 0 has users where `user_id` mod 4 = 0, etc.
- Query A: `SELECT * FROM orders WHERE id = 99` → you don’t know which shard owns it → fan out.
- Query B: `SELECT * FROM orders WHERE user_id = 42 AND id = 99` → route to shard \(42 % 4 = 2\).

### Vitess query path: VTGate vs VTTablet (who does what)
**What it is:** Vitess inserts a routing layer between the app and MySQL: `App → VTGate → VTTablet → MySQL`.

**Why it matters here:** The whole migration is about moving connections behind VTGate and shaping SQL so VTGate can route it.

**How it works (tiny example):**
- App sends SQL + bind params to VTGate.
- VTGate consults VSchema to decide shard(s).
- VTGate sends the query to the VTTablet(s) that front the correct MySQL instance(s).

### Cross-shard transactions and “partial commit” risk
**What it is:** A transaction that writes to more than one shard becomes a distributed transaction problem.

**Why it matters here:** The blog explicitly chose to avoid cross-shard transactions because Vitess’s default atomicity model can partially commit.

**How it works (tiny example):**
- Tx writes `UPDATE` on shard A and `INSERT` on shard B.
- Shard A commit succeeds, shard B fails.
- You now need compensation logic; rollback is not automatic across shards.

### Sequence-based ID generation in a sharded database
**What it is:** A single coordinator hands out unique IDs, and shards allocate IDs in blocks to reduce coordinator load.

**Why it matters here:** Rails defaults (`AUTO_INCREMENT`) don’t produce global uniqueness across shards.

**How it works (tiny example):**
- A central “sequence table” stores next id, say 1,000,000.
- VTTablet reserves a block, e.g. [1,000,000 … 1,000,999].
- Inserts use IDs from the local cache until it’s exhausted, then reserve the next block.

### Lookup Vindexes: global uniqueness without a single “hot” shard
**What it is:** A Vitess-maintained lookup table that maps a value to its owning shard and can enforce uniqueness across shards.

**Why it matters here:** Unique constraints in MySQL are per-shard. Lookup vindexes restore a “global uniqueness” notion.

**How it works (tiny example):**
- You want `email` unique across all users.
- On insert, Vitess writes to both the main table and a lookup table keyed by `email`.
- If the lookup table already has the `email`, insertion fails globally (not just per shard).

### Online migration workflows (MoveTables / Reshard) need verification (VDiff)
**What it is:** Online data moves replicate changes from source to target, then cut over reads/writes.

**Why it matters here:** The blog relies on workflows staying correct under load and verifies them with VDiff.

**How it works (tiny example):**
- Start copying `orders` from keyspace A to keyspace B while still writing to A.
- Replication keeps B caught up.
- VDiff compares A vs B for correctness before switching traffic.

## 2. The problem

📄 From the source: Shop app’s Rails backend hit scaling limits around a single primary MySQL:
- **Capacity ceiling**: DB pushed close to its limit.
- **Operational drag**: migrations took **weeks**.
- **Workload throttling**: background jobs were throttled when DB was too busy.
- **Dataset size**: disk grew to many terabytes; some tables had **billions of rows**.

📄 From the source: Federation (splitting tables across multiple MySQL databases) helped, but it increased application complexity and created hard problems:
- Cross-database joins are difficult/inefficient.
- Schema migrations remain painful on very large tables.
- Developers must reason about “where the table lives.”

📄 From the source: Sharding was the next step, but they wanted a system that:
- Preserves SQL compatibility for a mature Rails app.
- Supports resharding (because you rarely get shard count right on day 1).
- Helps coordinate schema migrations across shards.
- Provides guardrails against bad queries and connection overload.

## 3. The solution at a glance

```mermaid
flowchart LR
  subgraph App["Shop app Rails backend"]
    R["Rails + ActiveRecord\n(query verifiers + sharding key propagation)"]
  end

  subgraph Vitess["Vitess cluster"]
    G["VTGate\n(query planning + routing\n+ transaction coordination)"]
    subgraph UsersKS["Keyspace: users (sharded by user_id)"]
      U1["Shard 0\nVTTablet + MySQL\n(writer + replicas)"]
      U2["Shard 1\nVTTablet + MySQL\n(writer + replicas)"]
      U3["Shard N\nVTTablet + MySQL\n(writer + replicas)"]
    end
    subgraph GlobalKS["Keyspace: global (unsharded)"]
      GL["Shard 0\nVTTablet + MySQL"]
    end
    subgraph ConfigKS["Keyspace: configuration (unsharded)"]
      CF["Shard 0\nVTTablet + MySQL\n(sequences live here)"]
    end
    subgraph LookupKS["Keyspace: lookup (sharded)\n(lookup vindex tables)"]
      LK["Lookup shards\nVTTablet + MySQL"]
    end
  end

  R -->|"SQL over MySQL protocol"| G
  G -->|"route to correct keyspace/shard"| U1
  G --> U2
  G --> U3
  G --> GL
  G --> CF
  G --> LK
```

In one sentence: 📄 From the source: Shop app put Vitess between Rails and MySQL so they could gradually migrate traffic behind VTGate, reorganize tables into keyspaces, and then shard the user-owned data by `user_id`—using sequences for IDs, vindexes for uniqueness/routing, and app-layer verifiers to prevent unsafe cross-shard/keyspace behavior.

## 4. How it works — step by step

We’ll use one running example: **creating a new order** for `user_id = 42`, then reading it back.

### Steady-state request flow (after Phase 3)

1. **Rails builds the write** for `orders` (sharded table) and includes `user_id = 42` in the query shape (or via association constraints).
2. **Rails sends SQL to VTGate**, not directly to MySQL.
3. **VTGate consults VSchema**:
   - `orders` is in keyspace `users`.
   - Sharding key is `user_id`.
4. **VTGate routes to one shard** (the shard for user 42).
5. **VTTablet executes** against the local MySQL for that shard.
6. **If the insert needs a new primary key**, VTTablet obtains one from a **sequence** (cached block allocation).
7. **If uniqueness is enforced by a lookup vindex**, Vitess updates the lookup table as part of the write.
8. **Reads for that order** include `user_id` so VTGate routes to the same shard.

### Migration flow (how they got there safely)

```mermaid
sequenceDiagram
  participant Rails as Rails app
  participant Switch as Connection switcher (Shopify-internal)
  participant Old as ProxySQL → KateSQL
  participant Gate as VTGate
  participant Tablet as VTTablet
  participant My as MySQL

  Rails->>Switch: make DB request
  Switch->>Old: route some % (early rollout)
  Old->>My: execute SQL
  My-->>Old: results
  Old-->>Switch: results
  Switch-->>Rails: results

  Rails->>Switch: make DB request
  Switch->>Gate: route some % (gradually increasing)
  Gate->>Tablet: planned + routed SQL
  Tablet->>My: execute SQL
  My-->>Tablet: results
  Tablet-->>Gate: results
  Gate-->>Switch: results
  Switch-->>Rails: results
```

📄 From the source: They started routing low-risk background jobs through VTGate first, then expanded until ProxySQL was removable.

## 5. Deep dive — internals

### Query verifiers (application layer)
In simple terms: **They enforced “sharding correctness” in Rails before sharding**, so they didn’t discover unsafe queries during a production cutover.

📄 From the source: Verifiers prevented:
- Missing sharding key → scatter queries.
- Cross-keyspace joins.
- Cross-shard transactions → partial commits.

Worked example (what the verifier blocks):

| Query pattern | Why it’s dangerous after sharding | Preferred rewrite |
|---|---|---|
| `SELECT * FROM orders WHERE id = ?` | VTGate can’t infer the shard, so it may scatter to all shards. | `SELECT * FROM orders WHERE user_id = ? AND id = ?` |
| `BEGIN; UPDATE user_profiles ...; UPDATE global_settings ...; COMMIT;` | Cross-keyspace transaction (sharded + unsharded) complicates atomicity and rollback. | Split transaction; build idempotent steps + compensations if needed. |
| `BEGIN; UPDATE orders ...user_id=1...; UPDATE orders ...user_id=2...; COMMIT;` | Cross-shard transaction can partially commit. | Restrict a transaction to one user/shard at a time. |

🧠 Engineering knowledge: Even if your database claims to support cross-shard atomicity, you still pay with higher latency, coordination complexity, and harder failure handling. Shopify chose the conservative route: ban cross-shard writes in a transaction.

### Sharding key propagation in Rails (why they patched ActiveRecord)
In simple terms: **They made Rails automatically “carry” `user_id` into generated SQL** so the DB layer stays shard-targeted without every developer hand-writing constraints.

📄 From the source: Rails associations (`has_many`, `belongs_to`, `has_one`) often produce queries that don’t include the sharding key. They added a `join_condition` option and patches so `user_id` flows into association queries and into `update/delete/lock/reload`.

Worked example (association query shape):

| Intent (Rails-ish) | SQL shape without sharding-key propagation | SQL shape with propagation (what they aimed for) |
|---|---|---|
| “Load order 99 for user 42” | `SELECT * FROM orders WHERE id = 99 LIMIT 1` (can scatter) | `SELECT * FROM orders WHERE user_id = 42 AND id = 99 LIMIT 1` (targeted) |

🧠 Engineering knowledge: This is the “ORM tax” of sharding. Your database is now topology-aware (needs a shard key), but ORMs try to hide topology. You either:
- enforce conventions and linting,
- teach developers to always include shard key,
- or patch the ORM so “good shapes” become the default (what they did).

### Vitessifying (Phase 1): adding VTTablet/VTGate without moving data
In simple terms: **They changed the *query path* before changing the *data layout*.**

📄 From the source: They ran VTTablet next to mysqld for the existing database and exposed it as a new Vitess keyspace. Then they taught the app to connect via VTGate and switched traffic gradually.

Recreated diagram (from text):

```mermaid
flowchart LR
  A["Rails app"] --> P["ProxySQL (old path)"] --> K["KateSQL MySQL"]
  A --> G["VTGate (new path)"] --> T["VTTablet (sidecar)"] --> K
```

📄 From the source: This required no downtime and was transparent to the application.

### Keyspace split (Phase 2): MoveTables + VDiff
In simple terms: **They separated “user-owned” and “global/config” data while still unsharded**, so they could ban cross-keyspace queries before sharding.

📄 From the source: Operational playbook highlights:
- Practice in staging, use checklists, have bail-out commands.
- Disable migrations/schema cache during the operation.
- Run VDiffs, plus manual checks like collation/charset.
- Keep old tables (rename to `_old`) instead of dropping (MySQL 5.7 stall risk).

Recreated workflow sketch:

```mermaid
flowchart TD
  S["Source keyspace (single shard)\n(all tables)"] -->|"MoveTables (copy + replicate)"| T["Target keyspace (single shard)\n(subset of tables)"]
  T -->|"VDiff"| V["Verified equal"]
  V -->|"Switch traffic"| C["Cutover complete\n(keep old data, remove routing rules)"]
```

🧠 Engineering knowledge: MoveTables is essentially an online rehoming of tables: you copy data, stream changes, verify, then atomically flip routing. The tricky bits are human: checklists, abort paths, and knowing which safety features to disable temporarily.

### Sharding prerequisites: Sequences
In simple terms: **One unsharded coordinator produces unique IDs; each shard caches blocks so writes don’t bottleneck on the coordinator.**

📄 From the source: Their production sequence cache size is 1000.

Worked example (ID loss tradeoff):
- 💭 Assumption / hypothetical: VTTablet reserves 1000 IDs at a time.
- If a tablet restarts after using only 10 IDs, ~990 reserved IDs are “skipped.”
- That’s usually acceptable (IDs don’t need to be gapless) but must be understood operationally.

### Sharding prerequisites: Lookup Vindexes and uniqueness
In simple terms: **Lookup vindexes are extra tables Vitess maintains so “unique across all shards” remains true.**

📄 From the source: They preferred `consistent_lookup_unique` and avoided lookup vindexes unless necessary due to write overhead and test complications.

Worked example (uniqueness without lookup vindex):
- If you shard by `user_id`, then a unique index on `(user_id, name)` is effectively global because all rows for a `user_id` live on one shard.
- But a unique index on just `email` is not global unless `email` is also constrained to a single shard (often not true).

### Reshard (Phase 3): VReplication + VDiff + cutover
In simple terms: **Resharding is a controlled “split one shard into many shards” operation, driven by Vitess workflows and guarded by verification.**

📄 From the source: What they observed during sharding:
- Whole process took about a week.
- Copy paused/throttled when MySQL HLL was too high.
- VDiff can spike HLL (they saw >1M in ~15 minutes).
- VDiff is long-running and can hit transient connection errors; usually recovers.
- They hit a VDiff error that stopped the workflow on a large table; workflow resumed after stopping VDiff.
- VReplication survived an unplanned failover and instance replacement.

Recreated cutover timeline:

```mermaid
flowchart LR
  A["Start: users keyspace\n1 shard"] --> B["Create new shards\n(match specs)"]
  B --> C["Reshard workflow\n(copy + replicate (VReplication))"]
  C --> D["VDiff verification\n(source vs target)"]
  D --> E["Switch replica reads\n→ new shards"]
  E --> F["Switch primary reads+writes\n→ new shards"]
  F --> G["Complete reshard\n(source shard retired)"]
```

### The “UPDATE → INSERT → DELETE” ordering hazard
In simple terms: **When rows involved in a multi-step flow land on different shards, “obvious” ordering can break, and uniqueness constraints can trip.**

📄 From the source: After cutover, reverse replication back to the old shard hit a duplicate-key error. The flow:
`UPDATE row_1 → INSERT row_2 → DELETE row_1`
worked on one shard, but with multiple shards there’s no ordering guarantee across shards, so the insert can “arrive” before the update and violate uniqueness.

Recreated failure sketch (cross-shard reorder):

```mermaid
sequenceDiagram
  participant S1 as Shard 1 (row_1)
  participant S2 as Shard 2 (row_2)
  participant Rep as Reverse replication stream

  S1->>Rep: UPDATE row_1 (frees unique key)
  S2->>Rep: INSERT row_2 (claims same unique key)
  note over Rep: Across shards, event order is not guaranteed
  Rep-->>S2: INSERT row_2 arrives first
  note over S2: Unique constraint violated, duplicate key error
  Rep-->>S1: UPDATE row_1 arrives later
```

🧠 Engineering knowledge: This is the same category as cross-partition reorder in distributed logs: once operations are on different partitions/shards, “happens-before” is no longer preserved unless you enforce it (single shard key, explicit sequencing, or compensation logic).

### Schema migrations on a sharded system: skew control
In simple terms: **Different shards finish migrations at different times; you must keep app code compatible across versions.**

📄 From the source: Their mitigations:
- Put added/removed columns in Rails `ignored_columns` during rollout.
- Use `--singleton` so only one migration runs at a time per keyspace.
- Remove MySQL auto-increment once sequences are authoritative.

Worked example (why `ignored_columns` helps):

| Moment in time | Shard A schema | Shard B schema | Risk | Mitigation |
|---|---|---|---|---|
| During rollout | `orders(id, user_id, total_cents)` | `orders(id, user_id, total_cents, currency)` | App might start selecting `currency` and crash on Shard A | Add `currency` to `ignored_columns` until all shards have it, then remove |

## 6. Scaling & performance math

These numbers are illustrative only.

### Why scatter queries explode your work

💭 Assumption / hypothetical:
- 32 shards in `users`.
- A single “get order by id” query takes 5 ms on one shard.

If the query is shard-targeted (has `user_id`):
- Work: 1 shard × 5 ms.

If it becomes a scatter query:
- Work: 32 shards × 5 ms in parallel plus merge overhead.
- Even if parallel, you now consume 32× DB capacity for one user request.

📄 From the source: This is why they invested in sharding-key verifiers and ActiveRecord patches to force shard-targeted query shapes.

### Why sequences need caching

💭 Assumption / hypothetical:
- Peak: 50k inserts/sec across the cluster.
- Without caching, every insert updates a single sequence table → 50k writes/sec to one coordinator → bottleneck.

With cache size 1000 (📄 From the source):
- Sequence table writes drop to ~50 writes/sec (50k / 1000) in the steady state.
- Tradeoff: you may “lose” (skip) reserved IDs on tablet restarts.

### Why coordinated migrations change product velocity

📄 From the source: Biggest tables took **weeks** to migrate before; after Vitess they take **hours**.

🧠 Engineering knowledge: Even if absolute QPS doesn’t change, “weeks-long migrations” create a backlog of schema debt. Reducing migration duration tends to:
- reduce risky “big bang” migrations,
- encourage smaller, more frequent changes,
- and reduce operational toil around deploy freezes.

### What happens at 10× and 100×

- **10× users/traffic:** add shards, but only if your app enforces shard-targeted queries (otherwise scatter queries become the limiting factor).
- **100×:** you likely need more than “add shards”:
  - rebalance shard key hot spots,
  - re-evaluate lookup vindex overhead,
  - invest heavily in operational tooling (workflow safety, verification speed, observability),
  - and design for shard-level isolation (rate limits, load shedding per shard).

## 7. Design decisions & alternatives

📄 From the source: Options they considered included pods, key-value stores, federation, and managed cloud horizontal databases. They chose Vitess.

Comparison (in the context of a mature Rails + MySQL app):

| Approach | Pros | Cons | When it’s a better fit |
|---|---|---|---|
| Vertical scale one MySQL | Simple, strongest consistency | Hard ceiling; migrations become painful at TB scale | Medium scale, or short-lived products |
| Federation (many MySQL DBs) | Fast to start; Rails supports multi-DB | Cross-DB joins/transactions hurt; migrations still hard; app complexity grows | Domain boundaries are clean and few |
| Key-value store for hot writes | Great horizontal write scale | Weaker SQL/index flexibility; often different durability/story | Data access is simple and key-based |
| Managed distributed SQL | Operationally simpler for sharding | Vendor lock-in; migration complexity; perf/cost surprises | Teams prioritizing managed ops |
| **Vitess (chosen)** | Sharding + resharding; MySQL compatibility; migration workflows; routing/pooling | New abstractions (VSchemas, vindexes, sequences); operational complexity | MySQL investment is large, need sharding without rewriting everything |

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Missing sharding key causes scatter queries | Verifier logs; elevated shard fanout; DB load spikes | Latency and capacity collapse at scale | Fix query shape; patch ORM; add targeted indexes | Enforce verifiers in CI + dev; weekly reports (📄) |
| Cross-shard transaction partially commits | App-level invariants break; inconsistent state | Data anomalies requiring manual repair | Compensating transactions; reconcile jobs | Ban cross-shard transactions (📄) |
| MoveTables leaves artifacts/journals after cancel | Workflow fails to restart cleanly | Migration stalled | Clean up artifacts; retry from checklist | Practice in staging; “bail out” commands (📄) |
| VDiff spikes HLL / causes workflow stop | HLL metrics; workflow state | Copy slows/pauses; possible workflow interruption | Stop/restart VDiff; let HLL recover | Throttle/plan VDiff; ensure capacity headroom |
| Reverse replication hits duplicate key | Replication errors; workflow alarms | Workflow completion blocked; risk of inconsistency | Analyze ordering hazard; complete reshard when safe | Avoid cross-shard reorder flows; redesign uniqueness patterns |
| Schema skew across shards during migration | App errors on missing/extra columns | Deploy instability | `ignored_columns`; controlled rollout | `--singleton`; compatibility testing (📄) |
| VTTablet restart “loses” reserved sequence IDs | Observed gaps in IDs | Usually harmless; surprises humans | Accept gaps; adjust cache | Document ID gap behavior; choose cache carefully (📄) |

## 9. Critical evaluation

- **Strength:** The phased migration is the right shape: change routing first (Vitessify), then logical boundaries (keyspaces), then physical partitioning (shards).
- **Strength:** The project is “app-aware,” not just DB-aware. Verifiers + ORM patches address the real failure mode: developers shipping unsafe queries.
- **Strength:** They treated workflows as production software (checklists, staging, abort paths) rather than “run the tool and pray.”
- **Weakness / risk:** Lookup vindexes add write amplification and test complexity; at very high write rates they can become a persistent tax.
- **Weakness / risk:** ORM patching can create long-term maintenance drag until upstream Rails features (composite keys) eliminate it.
- **Hidden assumption:** `user_id` is a good shard key long-term. If there are “hot users” or non-user-owned hot tables, you may still get hot shards.
- **Improvement idea (general):** add “shard fanout” budgets and SLOs per query in CI (e.g., assert max targeted shards per request path) to prevent regressions beyond simple key presence.

## 10. Interview angle (Staff / Principal)

How to present this design:
- Start with the real pain: “weeks-long migrations + DB near capacity means your iteration loop is broken.”
- Explain the constraints: mature Rails app, must keep SQL, must avoid downtime.
- Propose a phased migration with safety rails: route switch → keyspace boundaries → sharding, all guarded by verifiers and verification workflows.

Follow-up questions (with model answers):

1) **Why ban cross-shard transactions instead of relying on Vitess features?**  
<details><summary>Answer</summary>
Because partial-commit scenarios create high-severity correctness bugs. Even if the DB offers mechanisms, the operational and latency cost is high. Constraining transactions to one shard makes correctness and recovery simpler, and you can handle cross-user flows with sagas/compensation.
</details>

2) **How do you prevent scatter queries in a Rails codebase?**  
<details><summary>Answer</summary>
Use app-layer verifiers/lints + CI enforcement, plus ORM support to propagate shard key through associations and updates. Track violations centrally (weekly reports) so regressions are visible and prioritized.
</details>

3) **What’s the hardest operational part of resharding?**  
<details><summary>Answer</summary>
Verification and workflow resilience under load. You need observability for internal MySQL pressure (like HLL), the ability to pause/throttle workflows safely, and clear rollback/abort steps. Also watch for multi-step flows that reorder across shards.
</details>

4) **How do you handle schema changes when shards are temporarily inconsistent?**  
<details><summary>Answer</summary>
Run migrations in a controlled, singleton manner. Keep application code compatible with both old and new schema versions, e.g., by ignoring new/removed columns until the migration is fully complete across shards.
</details>

5) **How do sequences scale? Isn’t it a single bottleneck?**  
<details><summary>Answer</summary>
The sequence table is centralized, but VTTablets reserve IDs in blocks (cache), reducing coordinator writes by the cache factor. You tune cache size to balance coordinator load vs “skipped ID” tolerance.
</details>

Common mistakes to call out:
- Sharding before you can enforce shard-key query shapes.
- Ignoring cross-shard ordering hazards in multi-step flows.
- Treating resharding as a one-off task rather than a workflow you’ll run again.

## 11. Key insights & reusable patterns

- **Make correctness cheap:** verifiers + ORM support make the safe path the default.
- **Migrate in layers:** routing layer first, then logical boundaries, then physical partitioning.
- **Assume workflows fail:** build checklists, abort paths, and verification steps.
- **Design for skew and reorder:** once operations span shards, ordering assumptions break.

## 12. Common misconceptions

- “Sharding is just adding shards.”  
It’s also changing how you write queries, handle IDs, manage uniqueness, and think about transactions.

- “Unique indexes remain unique.”  
They’re only unique per shard unless you include the sharding key or add a global mechanism (like lookup vindexes).

- “ORMs will handle it.”  
ORM defaults often generate scatter queries. You need explicit constraints or patches.

## 13. Revision cheat sheet

- **Pick shard key**: align with most queries, keep related data together.
- **Enforce query shapes early**: verifiers in dev/CI, log-only in prod first.
- **Phase 1**: Vitessify (VTTablet + VTGate), add safe connection switcher.
- **Phase 2**: MoveTables to split keyspaces, VDiff, cutover, keep old tables.
- **Phase 3**: Add sequences + vindexes, then reshard with VReplication + VDiff.
- **Operate sharded schema changes**: control skew (`ignored_columns`, singleton migrations).

## 14. Self-test questions

1) Why does adding `user_id` to a query often change it from scatter to targeted?  
<details><summary>Answer</summary>
Because `user_id` is the sharding key. VTGate can compute the shard and route to exactly one shard instead of fanning out.
</details>

2) Why can a “perfectly valid” single-shard flow break after sharding?  
<details><summary>Answer</summary>
Because operations that used to happen within one shard (with implicit ordering) may now happen on different shards with no global ordering guarantee, causing races and uniqueness violations.
</details>

3) What problem do sequences solve, and what new tradeoff do they introduce?  
<details><summary>Answer</summary>
They provide globally unique IDs across shards. Tradeoff: caching blocks can lead to skipped IDs on tablet restart.
</details>

4) When can a MySQL unique index still be “globally” unique in a sharded system?  
<details><summary>Answer</summary>
When the unique index includes the sharding key (e.g., `(user_id, name)`), since all rows for a given `user_id` live on one shard.
</details>

5) What are the practical benefits of “vitessifying” before sharding?  
<details><summary>Answer</summary>
You change the connection/routing layer without changing data placement. That reduces risk, enables gradual rollout, and lets you validate VTGate/VTTablet behavior in production early.
</details>

6) Why did Shopify build query verifiers instead of only relying on developer discipline?  
<details><summary>Answer</summary>
Because sharding constraints are easy to violate unintentionally (ORM-generated SQL, joins, migrations). Automated enforcement prevents regressions and catches edge cases early.
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Title + metadata | Rails backend scaled with Vitess; author/date | Header + 📰 retelling opening |
| Good problems | Hockey stick growth; MySQL bottleneck | 📰 “Good problems” paragraphs |
| Early scaling work | Jobs/cache/message bus; slow queries; connections | 📰 early scaling bullets |
| Federation step | Split DBs; GhostFerry; blast radius | 📰 federation paragraphs; Keywords `GhostFerry` |
| Limits hit | TB disks; migrations weeks; throttling jobs | 📰 + §2 The problem |
| Alternatives list | Pods, KV stores, federation, cloud | 📰 + §7 table |
| Why Vitess | Shard/reshard; migrations; pooling; compatibility | 📰 + §3 diagram + TL;DR |
| Terminology: shard | Shard definition | 📰 terminology + Keywords `Shard` |
| Terminology: keyspace | Keyspace definition | 📰 terminology + Keywords `Keyspace` |
| Terminology: VSchema | VSchema role | 📰 + Keywords `VSchema` |
| Terminology: VTGate/VTTablet | Query path and responsibilities | 📰 + §1 prerequisite + §5 deep dive |
| Sharding key choice | `user_id`; users vs global keyspaces; enforce user-owned tables | 📰 + §1 sharding prerequisite + §3 diagram |
| Data model reorg | Add `user_id` where only `account_id`; backfill; billions rows; do early | 📰 data-model paragraphs |
| Query verifiers importance | Critical to success | 📰 verifier section + §5 Query verifiers |
| Verifier types | Missing key, cross DB tx, cross shard tx, cross shard write, cross keyspace | 📰 verifier list + §5 table |
| Verifier rollout | Dev/test, parallel CI, list of offenders, “Danger” helpers, prod log-only + weekly report | 📰 rollout paragraphs + Keywords rows |
| Why include sharding key | Scatter query vs targeted | 📰 scatter query example + §1/§6 |
| ActiveRecord patches | Sharding key propagation; join_condition; composite keys later | 📰 + §5 sharding key propagation |
| Schema migrations | Vitess vs gh-ost; v14 bug; v15 recommended; custom UI | 📰 migrations paragraphs + Keywords migration strategies |
| Schema caches | Need hook after migration; built background job to dump schema after all shards complete | 📰 schema caches paragraphs + §5 schema skew control |
| Phase 1 start/end | KateSQL + ProxySQL → single unsharded keyspace via VTGate | 📰 Phase 1 + §5 Vitessifying diagram |
| Phase 1 details | VTTablet alongside mysqld; socket; CPU rule-of-thumb | 📰 Phase 1 details + §5 Vitessifying |
| Safe switching | Dynamic connection switcher; staged rollout; start with retryable jobs; remove ProxySQL | 📰 safe switching + §4 sequence diagram |
| Phase 2 start/end | One keyspace → global/users/config keyspaces | 📰 Phase 2 |
| MoveTables prep | Practice in staging; block migrations; disable schema cache; database.yml entries | 📰 MoveTables + §5 workflow sketch |
| MoveTables execution details | Journals/artifacts cleanup; VDiff; collation/charset checks; keep_data/keep_routing_rules; rename _old | 📰 MoveTables details + §5 |
| Phase 3 start/end | Shard users; new lookup keyspace | 📰 Phase 3 overview + §3 diagram |
| Sequences explanation | Backed by unsharded table; VTTablet caches; cache=1000; migration steps | 📰 sequences + §5 Sequences deep dive + §6 math |
| Vindexes explanation | Lookup vindexes; consistent vs older; downsides; dev/prod parity | 📰 vindexes + §5 Lookup vindexes |
| When vindexes not needed | UUID; unique index including sharding key | 📰 vindex exceptions + §5 worked example |
| Separate lookup keyspace rationale | Learn sharding; enforce sharding id; observability; avoid single bottleneck | 📰 lookup keyspace rationale |
| Adding shards risk | Riskiest step; hackathon; ~25 bugs | 📰 adding shards paragraphs |
| Reshard steps | Disable caches/migrations/throttler; create shards; reshard workflow; week | 📰 reshard paragraphs + §5 cutover timeline |
| Copy throttling due to HLL | VReplication pauses when HLL high | 📰 reshard copy notes + Keywords `HLL` |
| VDiff observations | HLL > 1M in 15 min; transient errors; long queries; large table stop/resume | 📰 VDiff paragraphs + §5 |
| Cutover reads/writes | Switch replica reads, wait, switch primary reads+writes | 📰 cutover paragraphs + §5 timeline |
| Reverse replication error | Duplicate key error after ~1 hour | 📰 ordering hazard section |
| Root cause flow | UPDATE→INSERT→DELETE reorder across shards; skew mitigation not enough | 📰 + §5 ordering hazard explanation |
| Cleanup | ignored_columns; singleton migrations; remove auto_increment | 📰 cleanup + §5 schema skew control |
| Parting thoughts outcome | Unrestricted growth; migrations hours not weeks; no capacity throttling; add shards | 📰 parting thoughts + TL;DR |
| Major considerations | Sequences, vindexes, VSchemas; developers must learn abstractions | 📰 major considerations + §11/§13 |
| Lessons list | Pick strategy early; staging practice; invest in verifiers | 📰 lessons + §11 patterns |
| What’s next | Stabilize/simplify; Rails 7.1 composite keys remove patches | 📰 what’s next + §5 ActiveRecord patches |
| Co-authors | List of co-authors | Included implicitly in source metadata only (no further technical impact) |

## References

- Shopify Engineering: “Horizontally scaling the Rails backend of Shop app with Vitess” (Jan 17, 2024): `https://shopify.engineering/horizontally-scaling-the-rails-backend-of-shop-app-with-vitess`
- Local cached source text used for this note: `sources/cache/shopify-vitess-shop-app.md`
