# Taking Charge of Tables: Introducing OpenHouse for Big Data Management — Explained

> **Concept:** 06-data-platforms-and-batch-compute
> **Source:** [Taking Charge of Tables: Introducing OpenHouse for Big Data Management](https://www.linkedin.com/blog/engineering/data-management/taking-charge-of-tables--introducing-openhouse-for-big-data-mana) · LinkedIn · July 19, 2023
> **Related sources used:** none
> **Access notes:** fetched directly from local cache, images not captured, diagrams recreated from text
> **Reading time:** ~55 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: LinkedIn runs an open source “data lakehouse” to power analytics and ML. The foundation is:
- Compute engines (Apache Spark, Trino, Apache Flink)
- Distributed storage (HDFS or cloud blob/object stores)
- Metadata catalogs and table formats (Apache Iceberg, Delta, Hudi, Hive Metastore)

📄 From the source: In this world, users create relational **tables** over structured / semi-structured data. The table’s **metadata** lives in a catalog (think “table definitions and pointers”), while the table’s **data files** live in distributed storage.

📄 From the source: LinkedIn’s existing table management was “fragmented.” The pieces (compute engines, storage, catalogs) operate independently as part of the **data plane** (the systems that actually execute reads/writes and store bytes). But there wasn’t an open source system that unified them through a single **control plane** (a management layer that defines policies, enforces governance, and orchestrates maintenance).

📄 From the source: This missing control plane matters because it prevents a consistent, low-toil developer experience for tables:
- It’s harder to organize data for query performance.
- It’s harder to apply governance consistently.
- It’s harder to do declarative metadata management (users state intent, system makes it happen).
- Engineers end up juggling multiple systems and can hit inconsistencies and operational “toil.”

📄 From the source: LinkedIn’s developers want a workflow where they can declare table definitions and policies using an API like SQL, and “the lakehouse should take care of the rest.”

📄 From the source: To solve this, LinkedIn built **OpenHouse**, a control plane for tables in an open source lakehouse. OpenHouse lets developers interface with **managed tables**: tables that live in a controlled storage namespace, are governed, and are regularly maintained/optimized.

📄 From the source: The blog lays out four guiding principles for OpenHouse:
1. **Tables are the only API abstraction** for end users (not files/blobs). All tabular access goes through a table interface, not direct filesystem/object-store writes.
2. **Tables live in a protected namespace** fully controlled by the control plane, so it can enforce layout, transactional semantics, security, HA/DR, and quotas.
3. **Tables are governed** by company standards (data model constraints, compliance annotations, metadata).
4. **Tables are maintained regularly**: OpenHouse can adjust sorting/partitioning/clustering based on query statistics, and garbage-collect expired versions.

📄 From the source: The “northstar UX” OpenHouse aims for is a single chain of API calls (mostly SQL or DataFrame APIs) where a user:
- creates a table,
- updates metadata and policies,
- loads data,
- shares the table, and grants access,
without context switching between many systems.

📄 From the source: The blog shows an example sequence of SQL-ish actions:

```sql
-- create table in openhouse
CREATE TABLE openhouse.db.table (id bigint COMMENT 'unique id', data string);

-- manipulate table metadata
ALTER TABLE openhouse.db.table_partitioned SET POLICY ( RETENTION=30d );
ALTER TABLE openhouse.db.table ALTER COLUMN measurement TYPE double;
ALTER TABLE openhouse.db.table SET TBLPROPERTIES ('key1' = 'value1');

-- manipulate table data
INSERT INTO openhouse.db.table VALUES ('1', 'a');

-- share table
ALTER TABLE openhouse.db.table_partitioned SET POLICY ( SHARING=true );
GRANT SELECT ON TABLE openhouse.db.table TO user;
```

📄 From the source: OpenHouse’s control plane centers on a RESTful **Table Service**. It provides secure and scalable table provisioning and declarative metadata management. It can also orchestrate **data services** (maintenance jobs) that keep tables:
- **configured** (retention, replication),
- **optimal** (compaction, sorting, clustering),
- **compliant** (GDPR purge).

📄 From the source: The Table Service acts as a central metadata repository (a catalog). It exposes standard catalog APIs for CRUD on managed tables. The blog frames it as “an evolution of Hive metastore” plus additional capabilities:
- Declarative APIs (desired state) with reconciliation to observed state
- Secure table sharing via built-in RBAC for table operations
- Governance and data quality enforcement (gateway)
- Opinionated table layout in storage namespaces and quota management
- Support for multiple table formats (Iceberg/Delta/Hudi) via core APIs + format-specific extensions
- Horizontal scalability, noisy-neighbor prevention, and granular observability on table access patterns

📄 From the source: “Data services” are table maintenance jobs (compaction, purging, replication, etc.). The framework is extensible for custom jobs.

📄 From the source: LinkedIn’s deployed OpenHouse system includes:
1. Table Service: REST web service on Kubernetes, fronted by Envoy.
2. REST clients: apps like compliance, replication, discovery (DataHub), IaC/Terraform providers, quality checkers. Some have higher privileges.
3. Metastore Catalog: an OpenHouse-specific catalog implementation so compute engines (Spark/Trino/Flink) can integrate with OpenHouse tables.
4. House Database Service: stores metadata for Table Service + Data Services; key-value interface intended for a NoSQL backend, but currently backed by MySQL for ease of development/deployment.
5. Managed namespace: a managed HDFS namespace where tables are persisted in **Iceberg** format; Table Service sets up directory structure and permissions. The blog mentions a “novel HDFS permissioning scheme” so ETL flows can publish directly to Iceberg tables securely into the managed namespace.
6. Data services: reconciliation/maintenance services. Each maintenance activity is scheduled as a Spark job per table; triggered by a Kubernetes cronjob on a schedule; job bookkeeping lives in House DB (jobs metadata table) for debugging/monitoring.

📄 From the source: LinkedIn says OpenHouse can run in any cloud environment (blob stores, managed compute, cloud databases), and both Table Service and Data Services are containerized. They’re working on Terraform recipes for fast deployment.

📄 From the source: LinkedIn’s “Managed Iceberg Lakehouse” uses HDFS + Iceberg. They contrast Iceberg vs Hive tables: Iceberg provides incremental processing, snapshot isolation, ACID transactions, and time travel queries, improving reliability on HDFS.

📄 From the source: Supporting Iceberg at scale required investments in data services:
- For “optimal”: snapshot expiration, orphan file deletion, quarantine zones for deleted files, manifest compaction
- For “compliant”: purging user-requested deletes and time-partition expiration deletes
- For disaster recovery: replicating Iceberg snapshots efficiently across data centers
And these data services can be triggered “almost instantaneously” as Iceberg snapshots are committed.

📄 From the source: Impact: LinkedIn observed two categories of tables:
- Centrally managed tables: publicly shareable, robust management (compaction, replication)
- Self-managed tables: private, inconsistent management
They report **65% of tables are self-managed**.

📄 From the source: Their centrally managed platform had laborious onboarding with human intervention, taking **2 to 3 weeks**. Ingestion was eventually consistent, causing operational complexity for SREs and end users.

📄 From the source: With OpenHouse, end users can self-serve creation of centrally managed, publicly shareable, compliant tables “in seconds,” reducing friction and operational complexity while enabling collaboration and compliance.

📄 From the source: Roadmap: OpenHouse has been deployed since late 2022 and serves part of production traffic for LinkedIn GoToMarket systems (Sales and Marketing). Early users include data engineers/scientists using dBT for ETL. LinkedIn planned to ramp to all lakehouse tables over coming quarters and hinted at open-sourcing “early next year” (relative to July 2023).

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| OpenHouse | LinkedIn’s control plane for managed tables in an open source lakehouse deployment. |
| Lakehouse | An architecture combining data lake storage (files in HDFS/object storage) with warehouse-like table management and governance. |
| Data plane | The systems that store bytes and execute reads/writes (compute engines + storage + format readers/writers). |
| Control plane | The management layer that defines desired state, enforces policies, and orchestrates maintenance across the data plane. |
| Table service | OpenHouse’s REST service that provisions tables, stores table metadata, enforces governance, and exposes catalog APIs. |
| Catalog | A service that stores table metadata (schemas, properties, snapshot pointers, locations) and lets engines find/operate on tables. |
| Metastore | A catalog specifically associated with table metadata (historically Hive Metastore). Many engines call it “metastore.” |
| Hive Metastore | A widely used metastore for Hive-style tables, often a baseline for “catalog” services in open source data platforms. |
| Managed table | A table whose storage location/layout/permissions and maintenance policies are controlled and enforced by OpenHouse. |
| Protected namespace | A dedicated HDFS namespace / object store bucket prefix that the control plane owns and locks down. |
| Declarative API | APIs where clients specify desired state (policy, schema, sharing) and the system reconciles to it. |
| Desired state vs observed state | Desired is what users request (e.g., retention 30 days), observed is what exists now (files/snapshots). Reconciliation closes the gap. |
| Reconciliation loop | A controller-like process that continuously checks observed state and performs actions to match desired state. |
| Apache Iceberg | An open table format with explicit metadata and snapshots, enabling ACID-ish semantics and time travel on file-based storage. |
| Table format | The rules + metadata layout that define how “a table” maps to files in storage (e.g., Iceberg/Delta/Hudi). |
| Snapshot (Iceberg) | A committed table state referencing manifests and data files, enabling time travel and isolation. |
| Manifest (Iceberg) | A metadata file listing data files and their stats/partition info; snapshots reference manifests. |
| Orphan file deletion | Maintenance that removes data/metadata files no longer referenced by any valid snapshot. |
| Snapshot expiration | Maintenance that deletes old snapshots to cap metadata growth and enforce retention windows. |
| Manifest compaction | Maintenance that merges many small manifest files to reduce planning overhead and metadata IO. |
| Compaction | Rewriting many small data files into fewer larger ones to improve scan performance and reduce storage overhead. |
| Quarantine zone | A holding area/strategy to avoid immediately deleting files, reducing risk during retention/cleanup workflows. |
| Time travel query | Querying an older snapshot or timestamped view of a table. |
| Snapshot isolation | A transaction model where readers see a consistent snapshot, and writers atomically publish new snapshots. |
| ACID transactions | Atomicity, Consistency, Isolation, Durability — properties associated with database-style transactions. |
| RBAC | Role-based access control. The blog says OpenHouse supports RBAC for table operations/sharing. |
| Table sharing | Allowing other users/teams to access managed tables, enforced at the control plane layer. |
| Envoy | A network proxy used as a front door for the Table Service in LinkedIn’s deployment. |
| Kubernetes cronjob | A Kubernetes scheduler primitive; the blog uses it to trigger periodic maintenance scheduling. |
| Spark maintenance job | A Spark job run per table per maintenance task (compaction, snapshot expiration, etc.). |
| House Database Service | LinkedIn internal metadata store for OpenHouse (table + job metadata), currently backed by MySQL in deployment. |
| Noisy neighbor | One tenant/workload harming others by consuming shared resources; OpenHouse aims to prevent this. |
| Observability | Visibility into usage/access patterns; OpenHouse claims granular observability into table access patterns. |
| HDFS namespace | An HDFS directory tree and its permissions/layout where tables’ files live. |
| Terraform (IaC) | Infrastructure-as-code tool; LinkedIn mentions Terraform providers/recipes for deployment and integration. |
| DataHub | A data discovery/metadata product; mentioned as a REST client integrating with OpenHouse. |
| dBT | Data build tool for ETL pipelines; mentioned as an early-user workflow at LinkedIn. |
| Cross-cluster replication | Copying table state (e.g., Iceberg snapshots) across datacenters for disaster recovery. |

## TL;DR (5 bullets max)

- **OpenHouse is a control plane for tables** in an open source lakehouse: users declare tables/policies (SQL/API), OpenHouse provisions, governs, and maintains them.
- **The key abstraction is “managed tables in a protected namespace”**: no direct file writes for tabular data, and OpenHouse controls layout, permissions, and quotas.
- **OpenHouse centers on a REST Table Service (catalog) plus data services (maintenance jobs)** that reconcile desired state to observed state.
- **LinkedIn uses Iceberg on HDFS** for managed tables, with automated jobs for snapshot expiration, orphan file deletion, manifest compaction, retention/purge, and snapshot replication.
- **Reported impact**: 65% of tables were self-managed; centralized onboarding took 2–3 weeks, while OpenHouse enables self-serve creation “in seconds.”

## 1. Prerequisites — concepts you need first

### Table formats (Iceberg/Delta/Hudi) vs “just files”

**What it is:** A table format defines how a logical table maps to many files in storage, including metadata that makes reads/writes safe and fast.

**Why it matters here:** OpenHouse’s core promise is “tables, not files.” That only works if the format provides strong, explicit metadata that engines can rely on.

**How it works (tiny example):** Imagine you store `events` as files `part-000.parquet`, `part-001.parquet`. Without a format, an engine “discovers files” by listing directories (slow, inconsistent). With a format, the engine loads one metadata pointer like “current snapshot = S42,” then reads an explicit manifest list saying exactly which files belong to S42.

### Apache Iceberg (core concepts)

**What it is:** Apache Iceberg is a table format where every commit produces a new snapshot that references manifests and data files.

**Why it matters here:** The blog’s “managed Iceberg lakehouse” uses Iceberg features (snapshot isolation, time travel) and invests heavily in Iceberg-specific maintenance.

**How it works (tiny example):** A write doesn’t “edit a file in place.” It writes new data files, then atomically updates a metadata pointer to a new snapshot. Readers that started before the pointer update keep reading the old snapshot; readers after see the new one.

### Catalogs/metastores (where table metadata lives)

**What it is:** A catalog/metastore stores table definitions (schema, properties, location) and a pointer to current table metadata/snapshot.

**Why it matters here:** OpenHouse’s Table Service is explicitly a catalog and an “evolution of Hive metastore.” Engines must query it to find and operate on managed tables.

**How it works (tiny example):** Spark wants to read `openhouse.analytics.events`. It calls the catalog: “get table metadata.” The catalog returns the Iceberg table location and current snapshot pointer, so Spark can plan the read without scanning HDFS directories.

### Control plane vs data plane (the blog’s main framing)

**What it is:** The control plane defines intent and orchestrates actions (policies, governance, maintenance). The data plane executes queries and stores data.

**Why it matters here:** LinkedIn’s pain was “fragmented management” because the data plane pieces weren’t unified by a control plane.

**How it works (tiny example):** Data plane: Trino executes `SELECT ...` against Iceberg files. Control plane: OpenHouse enforces retention=30d by scheduling snapshot expiration and file cleanup so old data becomes inaccessible and eventually deleted.

### Declarative desired state + reconciliation loops

**What it is:** Clients declare a desired configuration; controllers repeatedly reconcile observed reality to match the desired state.

**Why it matters here:** The blog emphasizes “declarative table management APIs” and reconciling observed state to desired state via data services.

**How it works (tiny example):** Desired: `RETENTION=30d`. Observed: “table has snapshots back 180d.” Reconciler: expire snapshots older than 30d, then delete orphan files, until observed history window ≤ 30d.

### Table maintenance jobs (why they exist)

**What it is:** Background work that rewrites/cleans up metadata and data files to keep performance and cost stable over time.

**Why it matters here:** OpenHouse’s “data services” are maintenance jobs (compaction, snapshot expiration, orphan deletion, replication).

**How it works (tiny example):** If writers create many small files (say 10,000 files/day), queries slow down (planning + IO). A compaction job merges small files into larger ones and publishes a new snapshot that references the compacted files.

## 2. The problem

📄 From the source: LinkedIn’s lakehouse used open source compute engines, storage, and catalogs/table formats. But table management was **fragmented**: each building block operated independently in the data plane.

📄 From the source: The missing piece was an open source system that unifies the pieces through a **single control plane**, which matters for:
- **Lakehouse management** (consistent workflows)
- **Data organization** for optimal query performance
- **Governance** (constraints, compliance annotations)
- **Declarative metadata management** (users state “what,” system does “how”)
- **Developer experience** (less toil)

📄 From the source: This fragmentation forced data scientists/engineers/product engineers to manage tables individually across multiple systems, increasing complexity and inconsistency risk.

📄 From the source: The “ask” from developers was clear: declare table definitions and policies with a familiar API (SQL) and have the platform handle provisioning, policies, and ongoing maintenance.

## 3. The solution at a glance

📄 From the source: OpenHouse is a **control plane** for “managed tables” in a lakehouse deployment. It provides:
- A RESTful **Table Service** (catalog + governance gateway)
- **Data services** that keep tables configured/optimal/compliant
- Integrations so compute engines treat OpenHouse like a catalog/metastore
- A managed storage namespace where Iceberg tables live under controlled permissions/layout

```mermaid
flowchart TD
  subgraph CP["Control plane (OpenHouse)"]
    OH["OpenHouse Table Service<br/>(REST + catalog + governance)"]
    HDB["House Database Service<br/>(table + job metadata)"]
    DS["Data Services<br/>(reconciliation + maintenance)"]
  end

  subgraph DP["Data plane (query + storage)"]
    ENG["Compute engines<br/>(Spark, Trino, Flink)"]
    CAT["OpenHouse metastore catalog<br/>(engine integration)"]
    FS["Storage namespace<br/>(HDFS or blob store)<br/>Iceberg tables"]
    JOB["Maintenance compute<br/>(Spark jobs per table)"]
  end

  U["Users & apps<br/>(SQL, DataFrames, IaC, compliance, discovery)"] -->|"declare tables, policies, sharing"| OH
  OH <--> HDB
  ENG --> CAT --> OH
  OH -->|"provision + enforce layout/permissions"| FS
  DS -->|"schedule"| JOB -->|"rewrite/clean/replicate"| FS
  DS <--> HDB
```

🧠 Engineering knowledge: This is similar to how Kubernetes works: you “apply” a desired state, and controllers reconcile continuously. OpenHouse applies this control-plane pattern to data tables, with the data plane consisting of engines + storage + table-format metadata.

## 4. How it works — step by step

We’ll trace one concrete running example end-to-end.

### Running example: a managed events table

💭 Assumption / hypothetical: You want a shareable, governed table of job application events used by analytics and ML.

- Table name: `openhouse.gtm.job_apply_events`
- Schema: `(event_id BIGINT, member_id BIGINT, job_id BIGINT, ts TIMESTAMP, source STRING)`
- Policies:
  - Retention: 30 days
  - Sharing: enabled
  - (Optional) Replication: cross-datacenter

### User-facing workflow (northstar UX)

📄 From the source: OpenHouse aims for a single chain of API calls (mostly SQL/DataFrame) to create, modify metadata, load data, and share tables.

Example (adapted from the blog’s snippet):

```sql
CREATE TABLE openhouse.gtm.job_apply_events (
  event_id bigint COMMENT 'unique id',
  member_id bigint,
  job_id bigint,
  ts timestamp,
  source string
);

ALTER TABLE openhouse.gtm.job_apply_events SET POLICY ( RETENTION=30d );
ALTER TABLE openhouse.gtm.job_apply_events SET POLICY ( SHARING=true );
GRANT SELECT ON TABLE openhouse.gtm.job_apply_events TO analyst_role;

INSERT INTO openhouse.gtm.job_apply_events
VALUES (101, 42, 9001, TIMESTAMP '2023-07-19 12:00:00', 'email');
```

### What happens behind the scenes (numbered flow)

1. **Create table**
   - Client calls OpenHouse (via SQL integration or REST) to create a managed table.
   - OpenHouse records table metadata (schema, properties, policies) in its metadata store (House DB) and registers the table in the catalog.
   - OpenHouse provisions storage layout under the managed namespace and sets permissions.

2. **Apply policies (desired state)**
   - Client sets `RETENTION=30d` and `SHARING=true`.
   - OpenHouse stores this as desired state for the table.

3. **Write data (data plane)**
   - An engine (Spark/Flink) writes data files and commits an Iceberg snapshot.
   - OpenHouse’s managed namespace + permissioning ensures the write is allowed only through the expected table interface.

4. **Share and access**
   - RBAC decisions (who can `SELECT`, who can alter policies) are enforced through OpenHouse table operations.
   - Engines resolve table metadata through OpenHouse’s catalog integration.

5. **Maintenance and compliance**
   - A reconciliation loop sees policies like retention and schedules maintenance jobs.
   - Data services run jobs (Spark) for snapshot expiration, orphan file deletion, compaction, and possibly replication.
   - When jobs commit new Iceberg snapshots, the catalog pointer updates atomically.

### Sequence diagram (one “day in the life”)

```mermaid
sequenceDiagram
  participant Dev as Developer
  participant Eng as Spark/Trino/Flink
  participant OH as OpenHouse Table Service
  participant DB as House Database
  participant FS as Managed HDFS Namespace
  participant DS as Data Services Scheduler
  participant Job as Spark Maintenance Job

  Dev->>OH: CREATE TABLE openhouse.gtm.job_apply_events (...)
  OH->>DB: Persist table metadata + desired policies
  OH->>FS: Provision table directories + permissions
  OH-->>Dev: Table created

  Dev->>OH: ALTER TABLE ... SET POLICY (RETENTION=30d)
  OH->>DB: Update desired state
  OH-->>Dev: Policy stored

  Eng->>OH: Resolve table via catalog integration
  OH-->>Eng: Iceberg table location + current metadata pointer
  Eng->>FS: Write data files
  Eng->>FS: Commit Iceberg snapshot

  DS->>DB: Read desired state + observed snapshot history
  DS->>Job: Schedule snapshot expiration, orphan deletion, compaction
  Job->>FS: Rewrite metadata and data files as needed
  Job->>FS: Commit new Iceberg snapshot
  Job->>DB: Record job run status
```

## 5. Deep dive — internals

### 5.1 OpenHouse’s “tables, not files” contract

In simple terms: **OpenHouse wants you to treat a table like a product interface**, not like “a pile of Parquet files” you can mutate however you want.

📄 From the source: A guiding principle is that “Tables (not files/blobs) are the only API abstraction,” and direct reads/writes to files/blobs for tabular data are not permitted.

🧠 Engineering knowledge: This rule exists because direct file writes bypass:
- Access controls (someone can write to a path they shouldn’t),
- Table-format correctness (partial writes, non-atomic updates),
- Governance (schema constraints, annotations),
- Maintenance invariants (retention and cleanup become unsafe).

Worked example (bad vs good):

| Action | What you do | Why it’s risky |
|---|---|---|
| Bad | `hdfs dfs -put some.parquet /tables/events/` | No atomic commit, no snapshot, queries can see partial state. |
| Good | `INSERT INTO openhouse.gtm.job_apply_events ...` | Engine writes files then atomically commits a new Iceberg snapshot. |

### 5.2 Control plane vs data plane (what runs where)

In simple terms: **the control plane makes promises and schedules work, the data plane executes queries and moves bytes.**

📄 From the source: LinkedIn describes compute engines + storage + catalogs as the data plane, and introduces OpenHouse as the missing control plane unifying these pieces.

```mermaid
flowchart LR
  CP["Control plane"] -->|"Policies: retention, sharing, governance"| DP["Data plane"]
  CP -->|"Provision: namespaces, permissions"| DP
  CP -->|"Orchestrate: maintenance jobs"| DP
  DP -->|"Signals: access patterns, stats, observed state"| CP
```

🧠 Engineering knowledge: Many systems fail without this split:
- If you push policy into every engine, you get inconsistent enforcement.
- If you put execution into the control plane, you risk bottlenecks and tight coupling.

### 5.3 Table Service as a catalog (and “evolution of Hive metastore”)

In simple terms: **OpenHouse’s Table Service is the system of record for what a table is and what policies should apply.**

📄 From the source: The Table Service provides secure/scalable provisioning and declarative metadata management, and acts as a central metadata repository (catalog). It exposes standard catalog APIs for CRUD operations on managed tables.

```mermaid
flowchart LR
  Client["Clients (SQL, REST, IaC)"] -->|"create / alter / share"| TS["OpenHouse Table Service"]
  TS -->|"persist desired state"| DB["House DB"]
  Eng["Engines (Spark, Trino, Flink)"] -->|"catalog lookup"| TS
  TS -->|"table metadata + snapshot pointer"| Eng
  Eng -->|"read/write via Iceberg"| Store["HDFS/blob store"]
```

📄 From the source: The blog lists additional capabilities beyond a basic Hive metastore:
- Declarative “desired state” APIs + reconciliation
- RBAC for table operations and sharing
- Governance/data quality gateway enforcement
- Opinionated layout/quotas in storage
- Multi-format support via core APIs + extensions
- Horizontal scalability and noisy-neighbor prevention
- Granular observability into table access patterns

🧠 Engineering knowledge: “Catalog API” is the handshake boundary between engines and table management. If you can integrate Spark/Trino/Flink with your catalog, you can centralize:
- how tables are discovered (namespaces, DBs),
- which tables exist,
- how schema changes are coordinated,
- where the current snapshot is.

### 5.4 Catalog/metastore integration for engines

In simple terms: **compute engines need a plug-in that makes OpenHouse look like their native metastore.**

📄 From the source: Spark/Trino/Flink are described as “a special flavor of REST clients,” and LinkedIn built an “OpenHouse specific metastore catalog implementation” to integrate engines with OpenHouse tables.

Worked example:

1. Trino receives `SELECT * FROM openhouse.gtm.job_apply_events WHERE ts >= now()-30d`.
2. Trino asks the catalog: “what is `openhouse.gtm.job_apply_events`?”
3. OpenHouse returns the Iceberg table location and metadata pointers.
4. Trino plans the query using Iceberg manifests and file-level stats.

🧠 Engineering knowledge: This pattern keeps engines stateless about governance and provisioning. They do what they’re good at: execution. The catalog does what it’s good at: metadata and policy enforcement at boundaries.

### 5.5 House Database Service (metadata store)

In simple terms: **OpenHouse needs a durable store for table metadata, policies, and job bookkeeping.**

📄 From the source: LinkedIn uses an internal “House database service” that exposes a key-value interface designed for a NoSQL DB, but the deployed system is currently backed by MySQL (ease of development and deployment).

🧠 Engineering knowledge: A key-value-ish interface is a common abstraction for swapping storage engines later. But you still need:
- strong durability guarantees for metadata,
- concurrency control (two callers altering schema/policies),
- high read QPS (engines resolving table metadata),
- auditability (who changed what).

💭 Assumption / hypothetical: A practical schema might include:
- `tables` (table id, name, namespace, owner, created_at)
- `schemas` (current schema version, columns)
- `policies` (retention, sharing, replication)
- `jobs` (job id, table id, job type, status, started_at, finished_at, error)

Concrete example (one table’s stored “control-plane state”):

| Entity | Example key | Example value (sketch) | Used for |
|---|---|---|---|
| Table definition | `tables/openhouse.gtm.job_apply_events` | `{owner: "gtm-data", location: "/openhouse/gtm/job_apply_events"}` | Discovery, ownership, storage binding |
| Schema version | `schemas/openhouse.gtm.job_apply_events/v3` | `{columns: ["event_id", "member_id", "job_id", "ts", "source"]}` | Schema evolution + validation |
| Policies (desired state) | `policies/openhouse.gtm.job_apply_events` | `{retention_days: 30, sharing: true}` | Reconciliation planning |
| Maintenance job run | `jobs/2026-11-29/expire-snapshots/...` | `{status: "SUCCESS", duration_s: 83}` | Debugging, SLOs, retries |

### 5.6 Managed namespace and permissioning (why “protected” matters)

In simple terms: **OpenHouse owns the storage prefix so it can enforce invariants and prevent bypasses.**

📄 From the source: Another guiding principle is tables stored in a protected namespace that the control plane fully controls. In LinkedIn’s deployment, this is a managed HDFS namespace where tables persist in Iceberg format, with Table Service setting up directory structure and permissions.

📄 From the source: The blog mentions a “novel HDFS permissioning scheme” enabling ETL flows to publish directly to Iceberg tables securely into the managed namespace.

🧠 Engineering knowledge (one likely mental model): You want a layout like:

```text
/openhouse/
  gtm/
    job_apply_events/
      metadata/    (Iceberg metadata + manifests)
      data/        (Parquet/ORC files)
      staging/     (temporary writer output, if used)
```

and permissions so:
- writers can only write via the expected table APIs / identities,
- readers can read only approved tables,
- nobody can arbitrarily delete metadata/data files.

### 5.7 Data services: reconciliation + maintenance framework

In simple terms: **OpenHouse runs “table upkeep” continuously so tables don’t decay.**

📄 From the source: Data services keep tables configured/optimal/compliant. Examples include compaction jobs, purger jobs, and cross-cluster replication jobs; the framework is extensible.

📄 From the source: In the deployed system, each maintenance activity is scheduled as a Spark job per table, triggered by a Kubernetes cronjob on a schedule, with bookkeeping in House DB.

```mermaid
flowchart TD
  Tick["Kubernetes cronjob tick"] --> Scan["Scan tables + desired policies"]
  Scan --> Plan["Plan per-table maintenance actions"]
  Plan --> Enq["Enqueue Spark jobs (per table)"]
  Enq --> Run["Run job: rewrite/cleanup/replicate"]
  Run --> Commit["Commit Iceberg snapshot (if changes)"]
  Run --> Log["Write job status to House DB"]
  Commit --> Observe["Observed state updated"]
  Observe --> Scan
```

🧠 Engineering knowledge: Doing this as per-table jobs isolates noisy neighbors: one problematic table’s compaction shouldn’t block other tables’ retention enforcement.

### 5.8 Iceberg internals (why it enables OpenHouse’s guarantees)

In simple terms: **Iceberg makes “table state” explicit and versioned, so control-plane-driven maintenance can be safe and auditable.**

📄 From the source: LinkedIn uses Iceberg on HDFS, highlighting incremental processing, snapshot isolation, ACID transactions, and time travel queries.

🧠 Engineering knowledge: A simplified Iceberg structure looks like:

```mermaid
flowchart LR
  C["Catalog entry<br/>table -> current metadata pointer"] --> M["Metadata.json<br/>(schema, properties, snapshots)"]
  M --> S["Snapshot S42<br/>(manifests list)"]
  S --> ML["Manifest list"]
  ML --> MF1["Manifest file A<br/>(data file entries + stats)"]
  ML --> MF2["Manifest file B<br/>(data file entries + stats)"]
  MF1 --> DF1["Data file<br/>data-000.parquet"]
  MF2 --> DF2["Data file<br/>data-001.parquet"]
```

Key behaviors:
- Writes create new data files and update metadata to point to a new snapshot.
- Readers use one snapshot to get a consistent view.
- Maintenance can safely publish a new snapshot (e.g., compaction) without mutating old snapshots in place.

### 5.9 Iceberg-specific data services mentioned in the blog

In simple terms: **LinkedIn automated the “boring but critical” cleanup and optimization tasks Iceberg needs at scale.**

📄 From the source: To keep tables optimal, they orchestrate:
- Snapshot expiration
- Orphan file deletion
- Quarantine zones for deleted files
- Manifest compaction

📄 From the source: To keep tables compliant, they built purging services for:
- user-requested deletes
- time partition expiration deletes

📄 From the source: For disaster recovery, they replicate Iceberg snapshots efficiently across data centers.

Worked example (retention with snapshots):

💭 Assumption / hypothetical:
- Table receives daily writes.
- Each day produces 24 snapshots.
- Retention policy is 30 days.

Without snapshot expiration, you might have \(30 \times 24 = 720\) snapshots in the “retained” window plus older history, which grows unbounded. Snapshot expiration caps snapshot history; orphan deletion cleans up files that become unreferenced after expiration; manifest compaction keeps metadata fast.

### 5.10 Security and sharing: RBAC at the table interface

In simple terms: **OpenHouse is the gate that decides who can do what to which table.**

📄 From the source: OpenHouse includes built-in RBAC for table operations and abstracts away underlying filesystem/blob-store permission schemes from end users.

🧠 Engineering knowledge: This reduces “permission drift.” Instead of manually managing HDFS ACLs plus engine-specific grants plus ad-hoc sharing, you centralize operations:
- create/alter/drop table
- set retention/sharing policies
- grant read access

Worked example: a simple RBAC matrix for managed tables (illustrative)

| Operation | Table owner role | Writer role | Reader role | Compliance app |
|---|---:|---:|---:|---:|
| `CREATE TABLE` | ✅ | ❌ | ❌ | ❌ |
| `ALTER TABLE` (schema/properties) | ✅ | ❌ | ❌ | ❌ |
| `SET POLICY` (retention/sharing) | ✅ | ❌ | ❌ | ✅ (policy-specific) |
| `INSERT INTO` | ✅ | ✅ | ❌ | ❌ |
| `GRANT SELECT` | ✅ | ❌ | ❌ | ❌ |
| `SELECT` | ✅ | ✅ | ✅ | ✅ |

## 6. Scaling & performance math

The blog does not provide throughput/latency numbers, so we’ll do back-of-envelope reasoning with explicit assumptions.

### Metadata lookups: catalog QPS can dominate at scale

💭 Assumption / hypothetical:
- 5,000 analysts/engineers run queries during peak hour.
- Each query triggers 1–3 catalog lookups (resolve table + load current metadata).
- Peak: 2 queries/min/user average.

Then peak lookups/min \(\approx 5{,}000 \times 2 \times 2 = 20{,}000\) lookups/min \(\approx 333\) lookups/sec.

Implication:
- Table Service must be horizontally scalable (the blog explicitly claims this).
- Caching (client-side or service-side) can reduce repeated lookups for hot tables.
- Preventing noisy neighbors matters: one “catalog stampede” from a hot dashboard can harm others.

### Maintenance jobs: per-table scheduling trades simplicity for scale

📄 From the source: Each maintenance activity is scheduled as a Spark job per table.

💭 Assumption / hypothetical:
- 100,000 managed tables
- Each runs 2 maintenance activities/day on average (e.g., snapshot expiration + orphan deletion)

That’s 200,000 Spark jobs/day. This can be too many if each job has high startup overhead.

🧠 Engineering knowledge: Common mitigations include:
- Batch many small tables per job run (multi-table maintenance batches),
- Run “micro-jobs” in a lighter execution runtime,
- Trigger maintenance on event signals (snapshot commit) for some tasks, rather than purely cron,
- Prioritize by table size/hotness (optimize where it matters).

📄 From the source: LinkedIn notes their data services can be triggered “almost instantaneously as Iceberg snapshots are committed,” suggesting some event-driven triggers in addition to periodic scheduling.

### Query performance: why compaction and manifest compaction matter

💭 Assumption / hypothetical:
- A table accumulates 1,000 small files/day from streaming or micro-batch writes.
- A scan query needs to open 30,000 files for a 30-day window.

Even if each file is “small,” planning and opening that many files costs:
- metadata reads for file lists,
- network round trips,
- scheduler overhead,
- reduced scan efficiency.

Maintenance like compaction reduces file counts, and manifest compaction reduces the number of metadata files the engine must read to discover those data files.

## 7. Design decisions & alternatives

### Why a control plane instead of “just use Iceberg/HMS directly”?

📄 From the source: The key motivation is unifying fragmented systems to reduce toil, improve governance, and provide a declarative UX.

🧠 Engineering knowledge: Iceberg + a catalog gives you a table format and metadata. It does not automatically give you:
- end-to-end managed namespaces and permissioning,
- a consistent API for policy declaration (retention, sharing, replication),
- automated reconciliation and maintenance orchestration,
- org-wide governance enforcement,
- cross-cutting observability and quotas.

### Alternatives table

| Approach | What you get | What you miss / tradeoffs | When it fits |
|---|---|---|---|
| Direct filesystem + engine-managed tables | Maximum flexibility, low platform complexity | Easy to bypass policy, inconsistent governance, operational toil | Small teams, low governance needs |
| Hive Metastore + Hive-style tables | Familiar ecosystem, simple metadata | Weak or ad-hoc transactional guarantees on file stores, hard to do time travel | Legacy Hive deployments |
| Iceberg/Delta/Hudi + “thin catalog” | Stronger table semantics and snapshots | Still need a control plane for policies, maintenance, sharing, quotas | Teams that can self-operate maintenance |
| OpenHouse-style control plane | Declarative UX, managed namespaces, maintenance orchestration, governance/RBAC | More moving parts, control plane availability becomes critical | Large orgs with many tables and compliance needs |

### Multi-format support (Iceberg vs Delta vs Hudi)

📄 From the source: OpenHouse core APIs are designed to support multiple formats (Iceberg/Delta/Hudi), with format-specific features via extensions.

🧠 Engineering knowledge: This is a strategic tradeoff:
- Pro: flexibility, less lock-in, easier adoption across teams.
- Con: harder API design (you need a least-common-denominator core + extension mechanism).

## 8. Failure scenarios & operations

The blog doesn’t list concrete incidents, but the architecture implies predictable failure modes.

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Table Service outage | API errors, engine catalog lookup failures, elevated 5xx | Users can’t create/alter tables; some engines may fail to resolve metadata | Restore service, fail over, use caches carefully | HA deployment, rate limiting, circuit breakers |
| House DB outage/corruption | DB health checks, missing metadata, reconciliation failures | Control plane loses ability to persist desired state and job status | Restore from backups, replay audit logs | Strong backups, schema migrations, durability tests |
| Misconfigured permissions in managed namespace | Access denied errors or unauthorized access detected | ETL fails or security breach risk | Fix ACLs/roles; audit accesses | Centralized permission templates, automated validation |
| Maintenance backlog (jobs not running) | Growing file counts, increased query planning time, stale retention | Costs rise, performance regresses, compliance risk | Scale job runners, prioritize critical jobs | Capacity planning, SLOs for maintenance lag |
| Orphan file deletion bug | Unexpected missing files or data loss signals | Data loss or query failures | Restore from replica/snapshots if possible | Quarantine zones, staged deletes, integration tests |
| Snapshot replication lag/failure | DR metrics, replica snapshot age | DR objectives not met | Re-run replication, re-sync snapshots | Monitoring, retry with idempotency |
| Noisy neighbor in Table Service | High p99 latency, CPU saturation | Other tenants experience slow operations | Throttle offenders, scale out | Per-tenant quotas, request shaping |

📄 From the source: OpenHouse is designed for horizontal scalability, noisy neighbor prevention, and granular observability—these are exactly the operational needs to address the table above.

## 9. Critical evaluation

### Strengths

- **Clear abstraction boundary:** “Tables are the API” is a strong contract that enables governance and reliability.
- **Control-plane pattern fits the problem:** declarative APIs + reconciliation are a proven design (Kubernetes-style).
- **Format leverage:** using Iceberg provides atomic snapshot commits, time travel, and safe maintenance workflows.
- **Operational focus:** the blog explicitly calls out noisy neighbor prevention and observability, which matter at scale.

### Weaknesses / risks

- **Control plane becomes a critical dependency:** if Table Service is down, operations and possibly metadata resolution can stall.
- **Job explosion risk:** “Spark job per table per maintenance activity” can be expensive at very large table counts (startup overhead).
- **Policy enforcement gaps:** “no direct file access” is easy to state, harder to guarantee across all identities and tools unless permissions are airtight.
- **Multi-format complexity:** supporting Iceberg/Delta/Hudi under one API can lead to leaky abstractions.

### Improvements (engineering ideas, not from the source)

🧠 Engineering knowledge:
- Add event-driven maintenance triggers (snapshot commits) for tasks that must be near-real-time (compliance windows).
- Use tiered maintenance: aggressive optimization for hot tables, minimal maintenance for cold ones.
- Provide safe “escape hatches” with auditable break-glass access, not silent bypasses.

## 10. Interview angle (Staff / Principal)

### How to present this design in an interview

- Start with the **pain**: fragmented table management across engines/storage/catalogs causes toil, governance gaps, and inconsistent performance.
- Propose the **control plane**: declarative APIs where users set desired table state (schema, retention, sharing), and controllers reconcile state via maintenance jobs.
- Anchor on **core technical enablers**: Iceberg snapshots + a catalog boundary make atomic commits, time travel, and safe maintenance possible.
- Discuss **operational scaling**: horizontal Table Service, noisy neighbor controls, maintenance scheduling strategy, and observability.

### Follow-up questions (with model answers)

1) **Why is “tables, not files” so important?**  
<details><summary>Answer</summary>
Because direct file writes bypass atomic commits, RBAC, governance rules, and maintenance invariants. You need a single abstraction to enforce policy consistently and keep table formats correct.
</details>

2) **Where do you enforce retention: at query time or via deletion?**  
<details><summary>Answer</summary>
Ideally both: enforce access via policy-aware table interfaces (query-time guardrails), and enforce storage cleanup via snapshot expiration + orphan deletion (durable cost and compliance). Iceberg enables safe “remove old snapshots” semantics.
</details>

3) **What makes Iceberg a good match for a control plane?**  
<details><summary>Answer</summary>
Iceberg publishes state as immutable snapshots. Maintenance jobs can produce new snapshots (compaction, cleanup) without in-place mutation, making operations atomic and auditable. Time travel provides rollback and debugging benefits.
</details>

4) **How would you prevent a single tenant from overloading the Table Service?**  
<details><summary>Answer</summary>
Per-tenant quotas, request shaping, caching for hot metadata, and horizontal scaling. Also design engine integrations to reuse metadata within a query and avoid redundant calls.
</details>

5) **What’s the biggest risk in scheduling Spark jobs per table?**  
<details><summary>Answer</summary>
Job startup overhead and scheduler saturation. You may need batching (multi-table maintenance), adaptive scheduling by table size/hotness, or a lighter-weight execution runtime for small tasks.
</details>

6) **How do you ensure “no direct file access” in practice?**  
<details><summary>Answer</summary>
Own the storage namespace, lock down permissions so only approved service identities can write metadata paths, and enforce writes through engines configured with the correct identities. Add auditing, anomaly detection, and break-glass workflows.
</details>

### Common mistakes

- Treating “catalog” as only a lookup service and ignoring governance/RBAC needs.
- Forgetting maintenance as a first-class requirement (tables degrade quickly without it).
- Over-centralizing execution in the control plane (it should orchestrate, not run all compute).

## 11. Key insights & reusable patterns

- **Control-plane / data-plane split** generalizes well: apply it to tables, pipelines, feature stores, vector indices, and more.
- **Declarative APIs scale** when paired with reconciliation loops and observable state.
- **Immutable snapshots** (Iceberg-like) make safe maintenance and rollback possible in file-based systems.
- **Managed namespaces** are a security and correctness primitive, not just an organizational choice.

## 12. Common misconceptions

- “If we use Iceberg, we automatically get governance and maintenance.”  
  Iceberg gives a strong table format, but governance and upkeep still need orchestration and enforcement.

- “A catalog is just a registry.”  
  In practice, a catalog is where you can enforce naming, schema evolution rules, access policies, and auditing.

- “Compaction is optional.”  
  Without compaction and metadata compaction, many-table systems often become unmanageable due to file explosion and planning overhead.

## 13. Revision cheat sheet

- **Control plane:** OpenHouse Table Service + policies + reconciliation + RBAC + governance.
- **Data plane:** Spark/Trino/Flink + HDFS/blob store + Iceberg readers/writers.
- **Catalog/metastore:** the metadata boundary engines depend on for table discovery and planning.
- **Iceberg:** snapshots + manifests + metadata files; atomic snapshot commits enable time travel and safe maintenance.
- **Data services:** compaction, snapshot expiration, orphan deletion, purge, replication; can be cron-triggered or event-triggered.

## 14. Self-test questions

1) What problem does a “table control plane” solve that Iceberg alone does not?  
<details><summary>Answer</summary>
It unifies governance, policy declaration (retention/sharing/quotas), maintenance orchestration, and consistent UX across engines and storage.
</details>

2) In one sentence, define “control plane” vs “data plane” for this system.  
<details><summary>Answer</summary>
Control plane manages intent and orchestration (OpenHouse), while the data plane executes queries and stores data (engines + storage + format).
</details>

3) Why are Iceberg snapshots useful for compliance-oriented deletion workflows?  
<details><summary>Answer</summary>
They let you atomically publish new table states after deletions and safely garbage-collect unreferenced files, while keeping auditable history (within policy).
</details>

4) What’s the difference between snapshot expiration and orphan file deletion?  
<details><summary>Answer</summary>
Snapshot expiration removes old snapshot references from metadata; orphan deletion removes files that are no longer referenced by any remaining snapshot.
</details>

5) Why does OpenHouse need a “protected namespace”?  
<details><summary>Answer</summary>
So it can enforce permissions, prevent bypasses, standardize layout, and safely run maintenance without unexpected external mutations.
</details>

6) What is “desired state,” and what produces “observed state” signals in OpenHouse?  
<details><summary>Answer</summary>
Desired state is the user-declared policy/config stored in Table Service; observed state is what exists in storage and metadata (snapshots, file counts, job status), produced by engines and data services.
</details>

7) What is a realistic scaling risk if you run maintenance as “Spark job per table”?  
<details><summary>Answer</summary>
Job startup overhead and scheduler saturation, especially when table counts are large or maintenance frequency is high.
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Title | Introduces OpenHouse for big data management | Title + throughout |
| Authorship/date | Authored by Sumedh Sakdeo, July 19, 2023, co-authors listed | Header (Source line) |
| Introduction: lakehouse foundation | Compute engines + storage + catalogs/table formats | 📰 plain English + Keywords |
| Introduction: tables as relational entities | Tables over structured/semi-structured data | 📰 plain English |
| Introduction: fragmented management | Building blocks operate independently in data plane | 📰 plain English + §2 |
| Introduction: missing control plane | No system unifies through a control plane | §1 prerequisites + §2 |
| Developer ask | Declarative table definitions/policies via SQL; platform handles rest | 📰 plain English + §4 |
| OpenHouse overview | OpenHouse is a control plane for managed tables | 📰 plain English + §3 |
| Guiding principles (4) | Tables-only API, protected namespace, governance, regular maintenance | 📰 plain English + §5.1/§5.6/§5.7 |
| Figure 1 northstar UX | Chain of API calls for create/alter/insert/share | §4 user-facing workflow |
| SQL snippet | CREATE/ALTER/INSERT/GRANT example | 📰 plain English + §4 |
| Control plane section | RESTful Table Service + data services orchestration | 📰 plain English + §3 |
| Figure 2 control plane diagram | OpenHouse in broader lakehouse deployment | §3 Mermaid diagram + §5.2 |
| Table Service as catalog | Central metadata repository, exposes catalog APIs | §5.3 |
| Hive metastore evolution | Adds declarative APIs, RBAC, governance gateway, layout/quotas, multi-format, scalability, observability | §5.3 bullets |
| Data services definition | Maintenance jobs for storage health, compaction/purger/replication, extensible framework | §5.7 |
| Deployed system figure | Components of deployed OpenHouse system | 📰 plain English + §3/§5 |
| Component #1 | Table Service on Kubernetes, fronted by Envoy | 📰 plain English + Keywords |
| Component #2 | REST clients (compliance, replication, DataHub, IaC, Terraform, quality checkers), some privileged | 📰 plain English + Keywords |
| Component #3 | Metastore catalog integration for engines | §5.4 |
| Component #4 | House DB service: KV interface, currently MySQL | §5.5 |
| Component #5 | Managed namespace in HDFS, Iceberg tables, Table Service sets dirs/permissions, novel permissioning scheme | §5.6 |
| Component #6 | Data services: reconciliation, Spark jobs per table, K8s cronjob triggers, job bookkeeping in House DB | §5.7 |
| Cloud portability | Should run in any cloud, containers, Terraform recipes | 📰 plain English + Keywords |
| Managed Iceberg lakehouse | Tables persisted on HDFS in Iceberg; Iceberg improves reliability vs Hive tables | 📰 plain English + §5.8 |
| Iceberg features list | Incremental processing, snapshot isolation, ACID, time travel | §1 prerequisites + §5.8 |
| Iceberg services investments | Maintenance jobs: snapshot expiration, orphan deletion, quarantine zones, manifest compaction | §5.9 |
| Compliance services | Purge services for user deletes and partition expiration | §5.9 |
| DR service | Replicate Iceberg snapshots across datacenters | §5.9 + failure table |
| Trigger timing | Data services can be triggered almost instantaneously as snapshots commit | §6 maintenance discussion |
| Impact: two table categories | Centrally managed vs self-managed tables | 📰 plain English + TL;DR |
| Impact: 65% self-managed | Reported percentage | TL;DR + 📰 plain English |
| Impact: onboarding pain | 2–3 weeks onboarding; eventually consistent ingestion; operational complexity | 📰 plain English + TL;DR |
| OpenHouse impact claim | Self-serve creation in seconds, shareable, compliant tables | TL;DR + 📰 plain English |
| Roadmap | Deployed since late 2022; GoToMarket traffic; dBT early users; ramp to all tables; open source path | 📰 plain English |
| Acknowledgements | Names and leaders thanked | 📰 plain English (acknowledgements noted implicitly by “co-authors listed”) |

## References

- LinkedIn Engineering Blog: “Taking Charge of Tables: Introducing OpenHouse for Big Data Management” (July 19, 2023) — `https://www.linkedin.com/blog/engineering/data-management/taking-charge-of-tables--introducing-openhouse-for-big-data-mana`
- Apache Iceberg project documentation — `https://iceberg.apache.org/`
- Apache Hive Metastore (project overview) — `https://hive.apache.org/`
- Delta Lake project overview — `https://delta.io/`
- Apache Hudi project overview — `https://hudi.apache.org/`
- Envoy Proxy documentation — `https://www.envoyproxy.io/`
- Kubernetes documentation (cronjobs, deployments) — `https://kubernetes.io/`
