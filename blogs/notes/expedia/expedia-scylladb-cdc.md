# Inside Expedia’s Migration to ScyllaDB for Change Data Capture — Explained

> **Source:** [Inside Expedia’s Migration to ScyllaDB for Change Data Capture](https://medium.com/expedia-group-tech/inside-expedias-migration-to-scylladb-for-change-data-capture-706365c8e2cf) · Expedia Group Tech · 2024-09-10
> **Concept:** 04-streaming-cdc-and-queues
> **Related sources used:** none
> **Access notes:** Full source text was provided locally (no web fetching). The original post’s images weren’t captured, so diagrams are recreated from the text.
> **Reading time:** ~55 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: Expedia Group runs a critical “Identity” Cassandra cluster used for user authentication and session data. If it loses data or becomes unresponsive, “a large percentage” of Expedia applications look down and users can’t log in. The cluster stores sensitive data, so client connections use TLS.

📄 From the source: Some Identity tables have a special requirement: when they get updates, those changes must be replicated to other services. To avoid “dual writing on different datastores,” the application team relied on Cassandra’s Change Data Capture (CDC) plus a Debezium connector.

📄 From the source: This Cassandra+Debezium setup had two big problems:
- Debezium runs as a separate process that must be deployed and monitored, adding “another point of failure.”
- Cassandra CDC can block writes if the Debezium connector stops consuming events. If CDC log storage fills up (`cdc_free_space_in_mb`), a CDC-enabled table may start rejecting writes, which can destabilize the cluster.

📄 From the source: The team chose to migrate from Apache Cassandra to ScyllaDB mainly to use ScyllaDB’s “straightforward and uncomplicated” CDC capabilities. ScyllaDB provides a Debezium-compatible connector called **Scylla CDC Source Connector**. It handles events, schema changes, topology changes, retries, and fault tolerance via checkpoints.

📄 From the source: The migration had to move ~1TB of non-compressed data. With replication, that was ~3TB of raw data. Constraints made it harder:
- **Zero downtime** (Identity cannot go down or users can’t log in).
- **TLS connections must stay** for applications.
- **No data loss** during migration, so writes must be replicated to ScyllaDB until apps fully switch.
- Cassandra: **15 nodes** of type **i3.xlarge**, version **4.0.1**.
- Applications are **latency sensitive**.

📄 From the source: Their strategy was to do **dual writes from the application** (write to Cassandra and ScyllaDB) before bulk migration. That keeps both clusters consistent while data copy runs.

📄 From the source: They evaluated two bulk-migration approaches recommended by ScyllaDB:
- **Option 1: `sstableloader`**: run on separate machines; copying SSTables around is expensive; if the load fails, there’s no checkpoint and you restart from the beginning; and you may need to copy the data “3 times” to be confident it’s consistent.
- **Option 2: `scylla-migrator` (Spark-based)**: reads from the live Cassandra cluster (no SSTable transfer); supports **save points** to track migrated token ranges (restart from where you left off); can scan with a chosen consistency level; can run on a Spark cluster for parallelism; and includes a **validator job**.

📄 From the source: They chose option 2: **scylla-migrator**.

📄 From the source: To run it, they built a Spark cluster:
- **6 nodes** of type **i4i.4xlarge**
- **Spark 2.4.4** (needed for scylla-migrator)
- 52 tables to migrate, each with a **config file** used by `spark-submit` (source/target contact points, table name, and tuning like `SplitCount`).
- They used an **Ansible playbook** to install Spark and deploy configs to each node, making restarts/config changes easier.

📄 From the source: Tuning was required to keep the migration working and to control impact on production:
- Spark tuning:
  - `spark.driver.memory` set to **5GB** (increased so validator runs)
  - `SPARK_DAEMON_MEMORY` increased to **50GB** (to avoid OOM on big partitions)
- scylla-migrator tuning:
  - Started at **8** `SPARK_WORKER_INSTANCES` and **8** `SPARK_WORKER_CORES` per node
  - `SplitCount` default **256**; increased for large tables
  - More workers = more concurrent connections to Cassandra = potential latency impact

📄 From the source: They hit several real-world issues and solved them:
- **TLS problem**: Cassandra accepted TLS and non-TLS concurrently, but ScyllaDB did not. Their certs were self-signed and apps skipped validation; scylla-migrator could use TLS but could not skip certificate validation. So they migrated **without TLS** (Cassandra → ScyllaDB), then created a **second ScyllaDB datacenter** with TLS enabled and moved applications there after validation.
- **Bad data (null clustering key)**: some partitions had null values in the clustering key. scylla-migrator tried to insert them; ScyllaDB rejected them. They wrote a small Scala job to find the offending partition keys, purged that data from Cassandra, and reran the migration successfully.
- **Large tables/partitions**: initial ScyllaDB cluster was **9 i4i.xlarge nodes**. Some Spark migrations for tables > **20GB** caused “high write pressure.” They:
  - Increased `SplitCount` from **256 → 768** (more tasks, longer runtime).
  - Avoided raising `SPARK_WORKER_INSTANCES` (too many connections can saturate).
  - Temporarily scaled ScyllaDB from **9 → 15 nodes** for migration, and increased `SPARK_WORKER_CORES` for parallelism.
  - After migrating large tables smoothly, scaled back down to 9 nodes.
- **CDC tables**: they disabled CDC before migration to avoid a known blocking issue (linked in the post), then re-enabled CDC after migration and switched applications.

📄 From the source: Validation focused on data correctness:
- They compared **values** instead of timestamps (`compareTimestamps=false`) because apps had their own timestamp columns.
- Validator doesn’t scan the entire table; it samples/compares a set of rows influenced by `failuresToFetch`. They increased it to **100,000** depending on table importance and size.
- Validator can affect production latency, so they reduced cores/workers during validation vs migration.
- The migration was declared done when validator reports showed **zero missing values** for all **52 tables**.

📄 From the source: After validation, they kept dual writes for a few days as monitoring. Then they migrated reads to ScyllaDB. No issues happened during the read cutover, so they stopped dual writes and concluded the migration.

📄 From the source: Lessons learned:
- Create a new CDC on the source cluster to isolate scylla-migrator reads from production traffic (helps especially for validator).
- Tables using CQL “collection types” can’t be migrated with the original timestamp (ScyllaDB team said it’s due to the CQL protocol, not the migrator).
- Purging data before migration can be handy.
- Moving to ScyllaDB simplified CDC, reduced node count vs Cassandra, reduced AWS cost, and kept the same high availability.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Apache Cassandra | Distributed wide-column NoSQL database. Here it’s the “Identity” source cluster being migrated away from. |
| ScyllaDB | Cassandra-compatible wide-column database implemented in C++ with a different storage/runtime model. Here it’s the target cluster mainly chosen for CDC ergonomics. |
| Change Data Capture (CDC) | Capturing row-level changes (inserts/updates/deletes) so other systems can react to them. Here it’s needed to replicate changes from Identity tables to downstream services. |
| Debezium | CDC framework that reads a database’s change log and emits change events (often to Kafka). Here it’s a separate process for Cassandra CDC and a key operational risk. |
| Debezium connector | A specific integration component that knows how to read change logs and track offsets/checkpoints. Here it’s “another point of failure” and can cause backpressure. |
| `cdc_free_space_in_mb` | Cassandra CDC setting limiting CDC log storage. If full and not consumed, CDC-enabled tables may reject writes. |
| Scylla CDC Source Connector | ScyllaDB’s Debezium-compatible connector. Here it’s described as handling retries, schema/topology changes, and checkpoints. |
| Checkpoint | Persistent “how far have I processed?” state. Here it makes the CDC connector and the migration job fault tolerant and restartable. |
| Dual writes | Application writes to both source and target databases during migration to keep them in sync. Here it’s the core zero-downtime strategy. |
| Zero downtime | Migrating without taking the system offline. Here it means users must keep logging in throughout data copy, validation, and cutover. |
| TLS (Transport Layer Security) | Encryption for client connections. Here it’s required for applications connecting to the Identity datastore. |
| Self-signed certificate | A cert not issued by a public CA. Here apps skip validation, but scylla-migrator can’t skip, forcing a non-TLS migration path. |
| Certificate validation | Verifying a server cert chain/hostname. Here it’s the missing knob in scylla-migrator that forces design changes. |
| Datacenter (DC) | Cassandra/Scylla concept for a logical grouping of nodes, often used for multi-DC replication and routing. Here they created a second Scylla DC to enable TLS. |
| i3.xlarge / i4i.xlarge / i4i.4xlarge | AWS EC2 instance families. Here they anchor the cluster sizing and migration hardware choices. |
| Persistent connections | Long-lived client connections to the database. Here “thousands” of them constrain how much disruption is acceptable. |
| Wide-column / CQL | Data model and query language (Cassandra Query Language). Here it implies partition keys, clustering keys, and token ranges. |
| Partition key | Primary-key prefix that determines which node owns a row. Here it drives token range splitting for parallel migration. |
| Clustering key | Primary-key suffix used for sort order within a partition. Here bad data (null clustering key) caused insert errors in ScyllaDB. |
| Token range | A slice of the partition-key hash space. Here scylla-migrator tracks migrated token ranges in save points. |
| `sstableloader` | Tool that bulk-loads SSTables into a Cassandra/Scylla cluster. Here it was rejected due to operational cost and lack of checkpointing. |
| SSTable | Immutable on-disk table file. Here it’s what `sstableloader` would require moving around. |
| `scylla-migrator` | Spark-based tool for migrating Cassandra→Scylla by scanning token ranges and writing into the target. Here it’s the chosen approach. |
| Apache Spark | Distributed compute engine. Here it runs parallel migration and validation tasks via `spark-submit`. |
| `spark-submit` | Command to launch Spark jobs. Here it runs per-table migration using per-table configs. |
| `SplitCount` | scylla-migrator tuning that controls how much a table/token space is split into parallel tasks. Higher values increase parallelism but also overhead/time. |
| Save point | scylla-migrator’s persisted progress marker for token ranges. Here it enables pause/resume after failures. |
| Validator job | scylla-migrator companion job that checks completeness/consistency. Here it determines success (“zero missing values”). |
| `compareTimestamps` | Validator setting. Here it’s set false because application timestamps are app-specific and not a reliable equality check. |
| `failuresToFetch` | Validator setting controlling how many rows to compare/fetch before declaring results. Here it was increased to 100,000. |
| Consistency level | Read/write quorum behavior. Here scylla-migrator can scan with a chosen level to trade speed vs confidence. |
| Write pressure | Sustained high write throughput overwhelming compaction/memtable flush paths. Here it was observed when migrating tables >20GB. |
| CQL collection types | Types like list/set/map. Here they interact with timestamp semantics and prevented migrating “original timestamp” per lesson learned. |
| Topology change | Adding/removing nodes or changing ring layout. Here the Scylla connector is described as handling it. |
| Schema change | Table/column changes. Here the Scylla connector is described as handling it. |

## TL;DR (5 bullets max)

- **Expedia migrated a critical Cassandra “Identity” cluster to ScyllaDB with zero downtime** by doing application-level dual writes plus a restartable bulk copy using Spark-based `scylla-migrator`.
- **They moved ~1TB (≈3TB raw with replication) across 52 tables** using a 6-node Spark cluster and per-table configs, then validated success with scylla-migrator’s validator reports.
- **Operational edge cases drove key design choices**: Cassandra CDC + Debezium can block writes when CDC space fills; scylla-migrator couldn’t skip self-signed cert validation, so migration ran non-TLS and apps later switched to a TLS-only Scylla datacenter.
- **Large tables required tuning and temporary scaling**: higher `SplitCount`, careful Spark parallelism, and scaling ScyllaDB from 9→15 nodes during heavy migration.
- **After validator showed zero missing rows**, they kept dual writes briefly for monitoring, cut reads to ScyllaDB, then turned dual writes off.

## 1. Prerequisites — concepts you need first

### Change Data Capture (CDC)
**What it is:** CDC is a way to turn database writes into a stream of “change events” (row X was inserted/updated/deleted).
**Why it matters here:** Identity tables need to replicate updates to other services without making every app do dual writes to multiple downstream systems.
**How it works (worked example):** Suppose `sessions_by_user(user_id, session_id)` stores session state.
1. App updates `last_seen=2026-11-29T10:00Z` for `(u=42, s=abc)`.
2. CDC emits an event like `{op:"u", pk:{user_id:42, session_id:"abc"}, after:{last_seen:"..."}}`.
3. A consumer reads the event stream and updates downstream stores or triggers workflows.

### Partition keys, token ranges, and “splitting”
**What it is:** Cassandra/Scylla hash the partition key into a token space. Each node owns token ranges.
**Why it matters here:** scylla-migrator copies data by scanning token ranges; parallelism depends on how finely you split ranges.
**How it works (worked example):** 💭 Suppose tokens are \(0..99\) and table data spans the whole range.
- With `SplitCount=4`, you might create 4 tasks scanning ranges `[0..24],[25..49],[50..74],[75..99]`.
- With `SplitCount=8`, you get 8 smaller tasks. More tasks can improve parallelism, but adds overhead and can increase load on source/target.

### Dual writes (keeping two databases consistent)
**What it is:** The application writes to both old and new databases during migration.
**Why it matters here:** It prevents data loss while bulk copy is running, because new writes still go to the target.
**How it works (worked example):**
- App receives `POST /login` and writes a new session row.
- It writes to Cassandra first, then to ScyllaDB (or vice versa) and returns success only when both writes succeed (or uses compensating logic).
- 🧠 Engineering knowledge: To make this safe, you usually need idempotency (retries shouldn’t create duplicates) and monitoring for divergence.

### Spark execution basics (driver, executors, OOM)
**What it is:** Spark runs jobs with a driver coordinating many parallel tasks (executors) across a cluster.
**Why it matters here:** scylla-migrator is Spark-based, and the blog reports tuning memory because tasks OOMed on big partitions.
**How it works (worked example):** 💭 If one partition is huge, one task might try to buffer too much data in memory, causing OOM. Increasing daemon/driver memory can avoid crashes, but also signals you may need to split work differently (e.g., higher `SplitCount`).

### TLS and certificate validation (why “self-signed” bites migrations)
**What it is:** TLS encrypts traffic; certificate validation checks that the server cert is trustworthy and matches the host.
**Why it matters here:** Apps skipped validation for self-signed certs, but scylla-migrator couldn’t skip, blocking a TLS migration path.
**How it works (worked example):**
- App sets “trust all” and connects anyway (risky, but common in legacy/internal setups).
- Migration tool enforces validation and fails the handshake.
- Fix options: install the CA cert properly, or avoid TLS for migration traffic, or route via a TLS-terminating proxy—each has tradeoffs.

### Validation by sampling vs full scan
**What it is:** A validator can compare a subset of rows to estimate correctness, instead of scanning everything.
**Why it matters here:** The blog says validator doesn’t scan full tables and can increase production latency; they tune `failuresToFetch`.
**How it works (worked example):** 💭 If validator checks 100,000 rows in a big table and finds no missing rows, that increases confidence but doesn’t prove absolute equality. In practice, teams combine it with careful dual-write monitoring before final cutover.

## 2. The problem

- **Context:** A critical Cassandra cluster (“Identity”) backs authentication and sessions. It must stay highly available and low latency. It also uses TLS because it stores sensitive data. (📄)
- **Functional requirements:** Migrate all tables and keep CDC-based replication of changes to downstream services. (📄)
- **Non-functional requirements:** (📄)
  - Zero downtime.
  - No data loss.
  - Keep TLS for applications.
  - Avoid latency regressions for sensitive apps.
- **Previous architecture and why it broke:** Cassandra CDC + Debezium introduced an extra component to run/monitor. Worse, if Debezium stops consuming and CDC log space fills (`cdc_free_space_in_mb`), CDC-enabled tables can reject writes—unacceptable for Identity. (📄)
- **Why a new solution is necessary:** They wanted CDC that’s more “built-in” and operationally simpler, while still enabling a safe, restartable migration of large data volumes. (📄)

## 3. The solution at a glance

```mermaid
flowchart LR
  A[Applications] -->|"dual writes"| C["(Cassandra: Identity)"]
  A -->|"dual writes"| S["(ScyllaDB)"]

  subgraph CDC_OLD["CDC path (Cassandra era)"]
    C -->|"CDC log"| D["Debezium connector\n(separate process)"]
    D --> E["Downstream services\n(consumers)"]
  end

  subgraph MIGRATE["Migration path"]
    SP["Spark cluster\n(6 x i4i.4xlarge)"] --> M[scylla-migrator\nSpark jobs]
    M -->|"read scan (token ranges)"| C
    M -->|"write"| S
    M --> V["Validator job\n(reduced parallelism)"]
    V -->|"reports: missing rows?"| R[Cutover decision]
  end

  subgraph CDC_NEW["CDC path (Scylla era)"]
    S -->|"CDC"| SC["Scylla CDC Source Connector\n(checkpoints)"]
    SC --> E
  end
```

In one sentence: **keep serving traffic** while you (1) start **dual writes** to keep Cassandra and Scylla consistent, (2) bulk-copy historical data with a **restartable, parallel Spark migration**, (3) validate until reports show **no missing rows**, and then (4) cut reads and finally stop dual writes.

## 4. How it works — step by step

### Running example (concrete data)

We’ll use a simplified “Identity” table:
- `sessions_by_user(user_id, session_id) -> {status, last_seen, ttl_seconds}`

Example row in Cassandra before migration:
- `user_id=42, session_id="abc", status="ACTIVE", last_seen="2026-11-29T10:00:00Z", ttl_seconds=86400`

### Numbered flow (migration + correctness)

1. **Prepare ScyllaDB target** cluster (initially 9 nodes i4i.xlarge in the blog’s story). (📄)
2. **Enable dual writes in applications** so every write goes to Cassandra and ScyllaDB. (📄)
3. **Run scylla-migrator per table** from the Spark cluster, using each table’s config. (📄)
4. scylla-migrator **splits token ranges** (via `SplitCount`) and runs many tasks in parallel:
   - Each task reads a slice from Cassandra and writes it into ScyllaDB. (📄)
5. During migration, applications continue serving requests. New writes land in both DBs via dual writes. (📄)
6. When bulk copy is done, run **validator jobs** to compare Cassandra vs ScyllaDB:
   - Use `compareTimestamps=false`. (📄)
   - Tune `failuresToFetch` (set to 100,000 for some tables). (📄)
7. If validation reports show **zero missing rows** across all 52 tables, treat migration as complete. (📄)
8. Keep dual writes **for a few days** to monitor for divergence. (📄)
9. **Cut reads** to ScyllaDB. If stable, **stop dual writes**. (📄)
10. After cutover, use ScyllaDB CDC + the Scylla CDC Source Connector for ongoing CDC needs. (📄)

### Sequence diagram (request + migration task interleaving)

```mermaid
sequenceDiagram
  participant App as Application
  participant Cas as Cassandra
  participant Scy as ScyllaDB
  participant Mig as scylla-migrator task
  participant Val as validator

  App->>Cas: Write session update (u=42,s=abc)
  Cas-->>App: OK
  App->>Scy: Write same update (dual write)
  Scy-->>App: OK

  par Bulk migration
    Mig->>Cas: Scan token range slice
    Cas-->>Mig: Rows batch
    Mig->>Scy: Insert rows batch
    Scy-->>Mig: OK / errors
  and Validation (later, reduced parallelism)
    Val->>Cas: Fetch sample rows
    Cas-->>Val: Rows
    Val->>Scy: Fetch corresponding rows
    Scy-->>Val: Rows
    Val-->>Val: Compare (timestamps ignored)
  end
```

## 5. Deep dive — internals

### Cassandra CDC + Debezium failure mode

In simple terms: **Cassandra’s CDC needs an external consumer**, and if that consumer stops, CDC storage can fill up and the table may reject writes.

```mermaid
flowchart TD
  W[Application writes] --> C["(Cassandra table\nCDC enabled)"]
  C --> L[CDC log files\nbounded by cdc_free_space_in_mb]
  L --> D[Debezium connector\nseparate process]
  D --> X[Downstream consumers]
  D -. "stops / lag" .-> L
  L -. "fills up" .-> B["Writes rejected\n(table blocked)"]
```

📄 From the source: Debezium is another process to deploy and monitor (a new failure domain).
📄 From the source: If Debezium stops consuming, `cdc_free_space_in_mb` can fill, leading CDC-enabled tables to reject writes.

🧠 Engineering knowledge: This is a classic “bounded log” backpressure problem. If the log has a fixed size and the consumer is down, the producer must either:
- block/reject new writes (safe for log integrity but breaks availability), or
- drop CDC events (keeps availability but breaks downstream consistency).

### Why ScyllaDB CDC changes the operational shape

In simple terms: **ScyllaDB offers a first-class CDC pipeline and a dedicated connector** that tracks progress and handles cluster changes.

```mermaid
flowchart LR
  S[(ScyllaDB)] -->|"CDC stream"| CDC[CDC records]
  CDC --> Conn[Scylla CDC Source Connector]
  Conn -->|"events + checkpoints"| Down[Downstream services]
  Conn -->|"store progress"| CP[(Checkpoint state)]
  Conn -. "schema/topology change" .-> Conn
```

📄 From the source: The Scylla connector is fault tolerant via checkpoints and handles schema/topology changes plus retries.

🧠 Engineering knowledge: The important operational difference is **offset durability**:
- If the connector crashes, you want it to resume from a durable checkpoint so it doesn’t skip or duplicate events beyond what your consumers can handle.
- Even with checkpoints, you still design consumers to be idempotent, because duplicates can happen during retries/rebalances.

### Migration architecture: why `scylla-migrator` beat `sstableloader`

In simple terms: `sstableloader` moves files, while `scylla-migrator` moves **queries**—and queries are easier to checkpoint and parallelize safely.

| Option | How it moves data | Operational downside (from the blog) | Why it matters |
|---|---|---|---|
| `sstableloader` | Copy SSTables to loader machines, then stream-load into target | Impacts latency if run on Cassandra nodes, requires multiple data copies, no checkpoint (restart from scratch), may need triple copying to ensure completeness | Hard to pause/resume; high transfer overhead; harder to prove correctness quickly |
| `scylla-migrator` | Spark scans live cluster token ranges and writes into target | Needs Spark tuning, can impact live cluster if too parallel | Checkpointable save points, parallelizable, and has a validator job |

📄 From the source: They chose scylla-migrator because it supports save points, reads live data, avoids multiple copies, can parallelize on Spark, and includes validation.

### Spark cluster setup and per-table configs

In simple terms: They treated migration as **52 separate Spark jobs**, each driven by a config that says “what to read, where to write, and how much to split.”

Worked config example (illustrative; not from the source):

```yaml
source:
  contactPoints: ["cassandra-1","cassandra-2"]
  table: identity.sessions_by_user
target:
  contactPoints: ["scylla-1","scylla-2"]
tuning:
  SplitCount: 768
  consistencyLevel: LOCAL_QUORUM
```

📄 From the source: Each table needs a config with contact points, table name, and tuning properties like `SplitCount`, passed to `spark-submit`.
📄 From the source: They used Spark 2.4.4 on a 6-node i4i.4xlarge cluster and used an Ansible playbook to install Spark and deploy configs.

🧠 Engineering knowledge: Treating tables independently is practical because:
- tables vary wildly in size and partition shape,
- you can tune `SplitCount` only where needed,
- you can schedule heavy tables off-peak to protect latency-sensitive apps.

### Fine-tuning: controlling load without breaking production

In simple terms: Migration parallelism is a dial. Turning it up speeds migration but increases connections, reads, and writes—hurting latency if you overdo it.

```mermaid
flowchart LR
  Dial1["More Spark workers/cores"] --> Load1["More concurrent reads\nfrom Cassandra"]
  Dial2["Higher SplitCount"] --> Load2["More tasks\nmore parallel writes"]
  Load1 --> Risk1["Source latency impact"]
  Load2 --> Risk2["Target write pressure"]
```

📄 From the source: They started with 8 worker instances and 8 worker cores per node; more workers increases connections to Cassandra and can impact latency.
📄 From the source: `SplitCount` default 256 needed to increase for large tables.
📄 From the source: They increased `spark.driver.memory` to 5GB and `SPARK_DAEMON_MEMORY` to 50GB to address validator runs and OOM errors.

🧠 Engineering knowledge: The “right” tuning depends on the bottleneck:
- If Cassandra reads are hot, you throttle connections and scan rate.
- If Scylla writes are hot, you reduce parallel writes or temporarily add nodes (as the blog did).

### TLS constraint: why they created a second Scylla datacenter

In simple terms: **Applications required TLS**, but the migration tool couldn’t do “TLS without validation” for self-signed certs, so they migrated without TLS and then moved apps to a TLS-only Scylla datacenter.

```mermaid
flowchart TD
  subgraph Phase1["Phase 1: bulk copy without TLS"]
    Cas[(Cassandra)] -->|"non-TLS\n(sc ylla-migrator)"| Scy1[(ScyllaDB DC1\nnon-TLS)]
  end

  subgraph Phase2["Phase 2: application cutover with TLS"]
    App[Applications] -->|"TLS"| Scy2[(ScyllaDB DC2\nTLS enabled)]
    Scy1 -->|"replication"| Scy2
  end
```

📄 From the source: Cassandra can accept TLS and non-TLS simultaneously, but ScyllaDB doesn’t offer that option.
📄 From the source: scylla-migrator supports TLS but cannot skip certificate validation; their certs were self-signed and apps skip validation.
📄 From the source: So they migrated without TLS and later created a second Scylla datacenter with TLS enabled for applications.

🧠 Engineering knowledge: This is a migration-specific example of “meet tools where they are.” Another common solution is to fix cert validation properly (distribute the CA cert and validate), but that can be a bigger coordination effort than a migration-time workaround.

### Data hygiene: null clustering keys

In simple terms: Some source rows were invalid (null clustering key). scylla-migrator tried to copy them, and ScyllaDB correctly rejected them—so they had to find and delete the bad rows first.

```mermaid
flowchart LR
  Mig[scylla-migrator] -->|"read row"| Cas[(Cassandra)]
  Cas -->|"row with null clustering key"| Mig
  Mig -->|"insert"| Scy[(ScyllaDB)]
  Scy -->|"error: null clustering key not allowed"| Mig
  Fix[Scala scan job] -->|"find partition keys"| Cas
  Fix -->|"purge bad rows"| Cas
```

📄 From the source: They found partitions with null clustering key values; scylla-migrator did not skip them; ScyllaDB errored; they wrote Scala code to find keys, purged the source data, and reran successfully.

🧠 Engineering knowledge: Migrators often assume the source obeys schema constraints. In practice, old bugs, partial writes, and historical schema quirks mean you must budget time for “data archaeology.”

### Large tables: write pressure, SplitCount, and temporary scale-up

In simple terms: When tables were large (>20GB), parallel migration writes overwhelmed the target. They reduced per-node pressure by splitting work differently and adding target capacity temporarily.

Worked example (small numbers to show the mechanism):
- 💭 Suppose table `T` has 24 token-range slices and each slice writes 1,000 rows/sec.
- If you run 24 tasks at once into a 9-node cluster, each node may receive ~2–3 tasks’ worth of writes.
- If compaction can’t keep up, memtables flush frequently, latency rises, and you see “write pressure.”

Actions from the blog (📄):
- Increase `SplitCount` **256 → 768** for large tables (more tasks, slower overall, but smaller per-task chunks).
- Don’t increase `SPARK_WORKER_INSTANCES` too much (more connections saturated nodes).
- Scale ScyllaDB **9 → 15 nodes** during migration and increase `SPARK_WORKER_CORES` for parallel transfers.
- Scale back to 9 nodes after migrating heavy tables.

```mermaid
flowchart LR
  A["SplitCount 256"] -->|"fewer, larger tasks"| B["bursty writes\nhot partitions"]
  C["SplitCount 768"] -->|"more, smaller tasks"| D["smoother writes\nmore overhead"]
  B --> P["write pressure"]
  D --> Q["longer runtime"]
  P -->|"add nodes temporarily"| N["scale 9 -> 15"]
```

### CDC-enabled tables during migration

In simple terms: CDC can interact badly with bulk reads/writes, so they disabled CDC during migration to avoid a known blocking bug, then re-enabled it after.

📄 From the source: CDC must be disabled before migration to avoid a known blocking issue (the post links an upstream Scylla issue). After migration, they enabled CDC and switched applications.

🧠 Engineering knowledge: This is common: “turn off reactive side-effects while doing bulk state transfer,” then re-enable once you’re stable.

| Phase | CDC on ScyllaDB tables | Who reads changes | Why |
|---|---|---|---|
| Bulk copy (scylla-migrator) | Off | Nobody (Cassandra + Debezium still serve consumers) | Avoid the known blocking issue during bulk writes |
| Validation + dual-write soak | Off → On after migration | Debezium on Cassandra remains the live feed | Keep one trusted change feed while data is checked |
| After cutover | On | Scylla CDC Source Connector | ScyllaDB becomes the system of record and the change source |

### Validation strategy: correctness vs production latency

In simple terms: Validation is itself a load test on your source cluster. You want enough checking to trust the data, while not hurting login latency.

```mermaid
flowchart TD
  Val[Validator job] --> R1[Reads from Cassandra]
  Val --> R2[Reads from ScyllaDB]
  R1 --> Impact["Production latency risk"]
  Knob1["Reduce cores/workers"] --> Impact
  Knob2["compareTimestamps=false"] --> Confidence["Compare values, not app timestamps"]
  Knob3["failuresToFetch=100000"] --> Confidence
```

📄 From the source:
- They set `compareTimestamps=false`.
- Validator compares a set of rows (not full scan) depending on `failuresToFetch`; they increased it to 100,000 for important/large tables.
- Validator can significantly affect latency, so they reduced cores/workers vs migration.
- Migration completion was determined by validator reports showing **zero missing values** across all 52 tables.

🧠 Engineering knowledge: If you can’t do a full scan, the usual safety net is: dual writes + validator + monitoring for divergence (and keeping dual writes for a soak period, as they did).

### Cutover: soak, read switch, stop dual writes

In simple terms: They treated “data copied” as the start of a careful cutover, not the end. Dual writes stayed on as a safety harness until reads were stable on ScyllaDB.

📄 From the source:
- Dual writes remained for “some days” after validation as monitoring.
- Then they migrated application reads to ScyllaDB.
- They watched for timeouts, connection issues, or access-privilege issues.
- No issues occurred, so they stopped dual writes and concluded migration.

🧠 Engineering knowledge: This sequencing minimizes blast radius:
1) copy history, 2) validate, 3) soak with dual writes, 4) cut reads, 5) cut writes, 6) decommission old.

```mermaid
flowchart LR
  A["Copy history + validate (0 missing values, 52 tables)"] --> B["Soak: dual writes for some days"]
  B --> C["Switch reads to ScyllaDB"]
  C --> D{"Timeouts / connection / privilege errors?"}
  D -->|"no"| E["Stop writes to Cassandra"]
  D -->|"yes"| F["Roll reads back to Cassandra (still current via dual writes)"]
```

## 6. Scaling & performance math

📄 From the source: Data size was ~1TB non-compressed (≈3TB raw with replication), across 52 tables.

💭 Assumption / hypothetical: Suppose you want the bulk copy to finish in 24 hours.
- Data to copy: 1 TB \(=\) 1,000,000 MB (decimal TB for simplicity).
- Required average throughput: \(1{,}000{,}000 / 86{,}400 \approx 11.6\) MB/s end-to-end.

Why this is deceptively hard in production (🧠):
- Reads must not overload Cassandra and increase login latency.
- Writes must not trigger severe write pressure / compaction backlog on Scylla.
- Validation adds extra reads on both clusters.
- “1TB logical” can expand in-flight due to protocol overhead, retries, wide partitions, and read amplification.

Where the real bottleneck tends to be (🧠):
- **Hot partitions / large partitions**: one Spark task can become huge and cause OOM or long tail.
- **Target compaction bandwidth**: sustained write throughput can be limited by compaction and storage IO, not CPU.
- **Connection/concurrency**: too many concurrent reads can hurt Cassandra latency.

How the blog’s design addresses 10×/100× (📄 + 🧠):
- **Restartability:** save points prevent “start over,” which becomes essential as data size grows.
- **Adjustable parallelism:** `SplitCount`, worker instances/cores, and temporary target scale-up allow you to tune without architecture changes.
- **Validation knobs:** sampling size (`failuresToFetch`) can be increased for high-risk tables while keeping production safe.
- At 10× data (10TB), you likely need longer windows, bigger Spark clusters, and/or incremental migration by keyspace/table priority.
- At 100× (100TB), you likely need multi-phase migration, dedicated read replicas, or routing reads to reduce pressure, plus far stricter SLO-aware throttling.

## 7. Design decisions & alternatives

### Bulk migration options: file-based vs scan-and-copy

| Choice | When it’s good | When it’s risky |
|---|---|---|
| `sstableloader` (file-based) | When you can afford offline export/copy and want deterministic, file-based transfer | When you need pause/resume, low operational overhead, or minimal extra data copying |
| `scylla-migrator` (scan-and-copy) | When you need checkpointing, live-cluster reads, and Spark parallelism | When your source cluster is extremely latency sensitive and can’t tolerate scan load without careful throttling |

📄 From the source: Expedia chose scylla-migrator due to save points, fewer copies, Spark parallelism, and validation tooling.

### Consistency and correctness tradeoffs during dual writes

🧠 Engineering knowledge:
- Dual writes can still diverge if one write succeeds and the other fails.
- Common mitigations:
  - write-ahead “outbox” pattern,
  - retries with idempotency keys,
  - reconciliation jobs (compare by partition ranges),
  - monitoring for per-table mismatch counters.

💭 Assumption / hypothetical: If strict atomic dual-write semantics are hard, you can accept small windows of inconsistency as long as your validator + reconciliation catches them before cutover.

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Debezium connector stops consuming Cassandra CDC (old system) | CDC lag metrics, connector down alerts | CDC log fills; CDC tables may reject writes (📄) | Restart connector; expand CDC space temporarily; pause writes if necessary | Reduce dependency on external connector; move to Scylla CDC (motivation) |
| scylla-migrator task OOMs | Spark executor/daemon OOM logs | Migration stops mid-table | Restart from save point (📄) after tuning memory | Increase memory (`SPARK_DAEMON_MEMORY`), split more (`SplitCount`), fix huge partitions |
| Migration overloads Cassandra | App latency SLOs, Cassandra read latency, connection counts | Login latency regressions | Throttle Spark concurrency (fewer workers/cores) | Run on dedicated CDC/read path (lesson), schedule off-peak, cap connections |
| Target write pressure on Scylla | Scylla write latency, compaction backlog, “write pressure” symptoms (📄) | Slow migration, possible timeouts | Increase `SplitCount`, reduce concurrency, temporarily scale nodes (📄) | Capacity planning, staged migration by table size |
| TLS validation mismatch (self-signed) | Migration TLS handshake failures (📄) | Can’t run TLS migration jobs | Migrate non-TLS + second Scylla DC with TLS (📄) | Properly distribute CA certs; avoid “skip validation” in prod |
| Bad source rows (null clustering key) | Insert errors from Scylla (📄) | Migration blocks | Scan + purge bad keys, rerun (📄) | Data quality checks before migration; guardrails in app writes |
| Validator hurts production latency | Latency metrics during validation (📄) | User impact during checks | Reduce validator parallelism (📄) | Separate CDC/read path, run in low-traffic windows |
| CDC tables migration blocking bug | Known issue reference (📄) | Migration can block | Disable CDC before migration (📄) | Always verify CDC interactions with migrator; test on staging |

## 9. Critical evaluation

**Strengths (📄 + 🧠):**
- Restartable save points reduce operational risk vs “start from scratch.”
- Treating migration and validation as first-class workflows is mature.
- The cutover sequence (dual writes → validate → soak → read switch → stop dual writes) is a strong pattern for zero downtime.

**Weaknesses / hidden assumptions (🧠):**
- Dual writes are tricky: without transactional coupling, you need a clear divergence strategy. The post doesn’t describe how partial failures were handled.
- Validator sampling can miss rare inconsistencies. Keeping dual writes for days helps, but you ideally also measure divergence directly (e.g., periodic range checksums).
- Migrating without TLS is operationally acceptable only if network boundaries are strong and temporary. It’s safer to fix cert validation for long-term posture.

**Possible improvements (💭):**
- Add per-table “throttle budgets” tied to login latency SLOs (automatic reduction when p95 rises).
- Add structured “bad row quarantine” (skip invalid rows with a report) to avoid blocking the whole table migration.
- Build a reconciliation job that compares partition-level counts or hashes, not just row sampling.

## 10. Interview angle (Staff / Principal)

### How to present this design in an interview

Explain it as a **zero-downtime migration** of a critical authentication datastore, with three pillars:
- **Safety:** dual writes + validation + soak period.
- **Speed with control:** Spark-based parallel copy with tuning knobs.
- **Operability:** checkpointed progress, clear cutover gates, rollback posture.

### Follow-up questions (with model answers)

**Q1: Why not just replicate at the database layer instead of dual writes?**  
Answer: 📄 The blog chose dual writes to keep both clusters consistent during migration. 🧠 In general, cross-cluster replication between heterogeneous setups can be complex, and app-layer dual writes give explicit control. But you must handle divergence with idempotency and reconciliation.

**Q2: What’s the biggest risk in “dual writes + bulk copy”?**  
Answer: Divergence. Bulk copy might overwrite newer values, or one of the dual writes might fail. You need ordering rules (e.g., last-write-wins via timestamps if valid) and a plan to detect/repair mismatches before cutover.

**Q3: Why did `SplitCount` matter so much?**  
Answer: 📄 It controls how much work is split into parallel tasks. 🧠 Too low means huge tasks and long tails/OOM; too high increases overhead and can still overload the target if you run too many tasks concurrently.

**Q4: How do you protect production latency during migration?**  
Answer: Limit concurrent connections and read rate from Cassandra; schedule heavy tables off-peak; monitor p95/p99; and have an automated throttle. 📄 The blog explicitly warns that both migration and validator jobs can affect live latency.

**Q5: How would you validate correctness if you can’t afford a full scan?**  
Answer: Combine multiple layers: sampling validator, per-partition counts/hashes on critical tables, divergence metrics during dual writes, and a soak period. 📄 The blog used validator reports and then kept dual writes for days.

**Q6: What’s your rollback plan after switching reads?**  
Answer: Keep Cassandra warm and dual writes on until you’re confident; if Scylla read errors spike, flip reads back. The longer dual writes run, the easier rollback is.

### Common mistakes

- Cutting reads immediately after bulk copy (without validation + soak).
- Turning migration parallelism up until “it’s fast,” then discovering you broke login latency.
- Assuming source data is clean; one invalid row can block a whole table migration if not handled.
- Treating validation as a checkbox instead of a production workload that needs tuning.

## 11. Key insights & reusable patterns

- **Checkpoint everything** that can fail (CDC connectors, migration progress, validators).
- **Dual writes are a migration safety harness**, but only if you design for divergence detection and idempotency.
- **Separate “historical backfill” from “live changes”**: bulk copy + CDC/dual writes covers both timelines.
- **Tune with SLOs in mind**: migration throughput is secondary to login latency for Identity.
- **Soak periods catch edge cases** that validators miss.

## 12. Common misconceptions

- “If bulk copy finished, we’re done.” No—cutover is a separate risk phase.
- “More Spark workers always means faster.” Often it just means more pressure on Cassandra and worse tail latency.
- “Validation is free.” It’s a heavy workload and can harm the live cluster if not throttled.
- “Skipping TLS validation is harmless.” It can hide active attacks; it’s acceptable only as a tightly scoped temporary workaround (and sometimes not even then).

## 13. Revision cheat sheet

- **Goal:** Cassandra → ScyllaDB migration with zero downtime and no data loss.
- **Key pattern:** dual writes + checkpointed bulk copy + validator + soak + read cutover + stop dual writes.
- **Core knobs:**
  - `SplitCount` (parallelism granularity)
  - Spark workers/cores (connection and task concurrency)
  - Validator `failuresToFetch`, `compareTimestamps`
- **Core risks:** CDC backpressure (old), write pressure (new), TLS constraints, dirty data, validator load.

## 14. Self-test questions

1) Why can Cassandra CDC + Debezium cause write rejection on CDC-enabled tables?  
<details><summary>Answer</summary>📄 Because if the Debezium connector stops consuming, CDC log storage can fill up (`cdc_free_space_in_mb`), and the CDC-enabled table may start rejecting writes.</details>

2) What does scylla-migrator’s “save point” enable operationally?  
<details><summary>Answer</summary>📄 It records progress (token ranges migrated) so if a job fails you can restart from where you left off, instead of starting the migration from the beginning.</details>

3) Why might increasing `SplitCount` reduce write pressure but increase total migration time?  
<details><summary>Answer</summary>More splits produce smaller tasks and smoother per-task batches, which can reduce burstiness per node. But it also increases overhead (more tasks, scheduling, coordination) and may reduce per-task efficiency, so wall-clock time can increase.</details>

4) Why did the team migrate without TLS but still end with TLS for applications?  
<details><summary>Answer</summary>📄 Their certs were self-signed and apps skipped validation, but scylla-migrator couldn’t skip certificate validation. Cassandra could accept TLS/non-TLS simultaneously, ScyllaDB couldn’t. So they migrated non-TLS and later created a TLS-enabled Scylla datacenter for applications.</details>

5) Why did they set `compareTimestamps=false` in validation?  
<details><summary>Answer</summary>📄 Because applications used their own timestamps stored in table columns, so timestamp equality wasn’t a reliable correctness check. They cared about value equality more than timestamp equality.</details>

6) What is the risk of validator sampling (not full scan), and what mitigations help?  
<details><summary>Answer</summary>Sampling can miss rare mismatches. Mitigations include increasing sample sizes for critical tables, running additional reconciliation checks, and keeping dual writes during a soak period while monitoring for divergence.</details>

7) Why disable CDC on tables before migration?  
<details><summary>Answer</summary>📄 The blog says CDC must be disabled before migration to avoid a known blocking issue; after migration they re-enabled CDC and switched applications.</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Title + subtitle | Migration to ScyllaDB for CDC, “without downtime” | 📰 plain English; §2 |
| Introduction | Migrating Cassandra (50+ tables, thousands of persistent conns) to ScyllaDB; need pause/resume; migrations can take >48h | 📰; §2; §5 (checkpointing) |
| Company/team presentation | Expedia handles 70TB+ data; Cerebro provisions DBs on AWS; maintains ~170 ScyllaDB clusters | 📰; §2 context |
| Why migrate | Primary reason is ScyllaDB’s advanced CDC capabilities | 📰; TL;DR; §2 |
| Context: Identity cluster | Cassandra “Identity” cluster is 15 nodes i3.xlarge; critical for auth/sessions; TLS; data loss/unresponsive causes apps down | 📰; §2 |
| Special tables replication | Some tables need changes replicated to other services | 📰; prerequisites CDC; §2 |
| Cassandra CDC + Debezium choice | App team used Cassandra CDC + Debezium to avoid dual writes across datastores | 📰; §5 (Cassandra CDC) |
| Debezium is separate process | Needs deploy/monitor; adds failure point | 📰; §5 (failure mode) |
| Cassandra CDC blocking writes | If connector stops and `cdc_free_space_in_mb` fills, CDC table can reject writes | 📰; §5 (diagram + explanation) |
| Choosing ScyllaDB | Scylla CDC Source Connector; transparent fetch; handles schema/topology changes; retries; fault tolerant with checkpoints | 📰; keywords; §5 (Scylla CDC) |
| Migration constraints | ~1TB non-compressed, ~3TB raw with replication; zero downtime; keep TLS; no data loss; Cassandra 4.0.1; latency sensitive | 📰; §2; §6 |
| Strategy | Dual writes from app side before starting data migration | 📰; §4; prerequisites dual writes |
| Option 1: sstableloader | Run on separate machines; copying needed; restart from beginning on fail; copy 3 times for confidence | 📰; §5 (comparison table) |
| Option 2: scylla-migrator | Save points; reads live cluster; scan once at chosen consistency; Spark parallelism; validator job | 📰; §5 (architecture + config) |
| Migration chosen | They chose scylla-migrator | 📰; §5 |
| Spark cluster build | 6 nodes i4i.4xlarge; Spark 2.4.4; 52 tables with per-table configs; Ansible playbook | 📰; §5 |
| Spark tuning | `spark.driver.memory` set to 5GB; `SPARK_DAEMON_MEMORY` to 50GB due to OOM and validator | 📰; §5 (tuning) |
| Migrator tuning | Started with 8 worker instances and 8 worker cores; raising workers increases connections/latency impact; `SplitCount` default 256, increased for large tables | 📰; §5 (tuning) |
| TLS constraint details | Cassandra accepts TLS & non-TLS; Scylla doesn’t; scylla-migrator can’t skip cert validation; used second Scylla DC with TLS | 📰; §5 (TLS diagram) |
| Null clustering key issue | Found partitions with null clustering key; Scylla rejects; wrote Scala scan, purged, reran | 📰; §5 (data hygiene) |
| Large tables/partitions | Initial Scylla 9 i4i.xlarge; tables >20GB caused write pressure; increased SplitCount 256→768; avoid more worker instances; scaled Scylla 9→15 then back | 📰; §5 (large tables) |
| CDC tables | Disable CDC before migration due to known blocking issue; re-enable after and switch apps | 📰; §5 (CDC tables) |
| Validation settings | Compare values not timestamps (`compareTimestamps=false`); increase `failuresToFetch` to 100,000; reduce cores/workers; conclude when zero missing values | 📰; §5 (validation) |
| Post-validation soak | Keep dual writes for days as monitoring | 📰; §5 (cutover) |
| Read cutover | Move reads to Scylla; monitor timeouts/connections/access; no issues; stop dual writes | 📰; §5 (cutover); §8 failures |
| Lessons learned (CDC isolation) | Create new CDC on source cluster to isolate migrator reads from production traffic | 📰 lessons; §8 (operations); §11 patterns |
| Lessons learned (collection types) | Collection types can’t migrate with original timestamp due to CQL protocol | 📰 lessons; keywords; §8 failures |
| Lessons learned (purge) | Purging data before migration is handy | 📰 lessons; §5 (data hygiene) |
| Lessons learned (outcome) | Scylla simplified CDC, reduced nodes vs Cassandra, reduced AWS cost, kept HA | 📰; TL;DR; §11 |

## References

- Expedia Group Tech: [Inside Expedia’s Migration to ScyllaDB for Change Data Capture](https://medium.com/expedia-group-tech/inside-expedias-migration-to-scylladb-for-change-data-capture-706365c8e2cf)
- ScyllaDB issue referenced by the blog (blocking CDC tables): `https://github.com/scylladb/scylladb/issues/7251`
