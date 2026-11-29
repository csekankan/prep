# How Discord Creates Insights from Trillions of Data Points — Explained
> **Source:** [How Discord Creates Insights from Trillions of Data Points](https://discord.com/blog/how-discord-creates-insights-from-trillions-of-data-points) · Discord · November 18, 2021 (updated November 19, 2021)
> **Concept:** 06-data-platforms-and-batch-compute
> **Related sources used:** none
> **Access notes:** The source was provided as a local cached text file (no web access). Images were not captured, so diagrams are recreated from the text. The cached text appears to omit the bullet list immediately after “when a pod starts up, it runs through the following steps:” (the steps are not present), so that sub-list is discussed but not quoted verbatim.
> **Reading time:** ~55 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: Discord’s Data Platform team exists to help the company “analyze, understand, and leverage data” so Discord can make better product decisions at scale. Discord uses data for things like:

- identifying bad actors and harmful communities,
- informing product and strategy decisions,
- training and evaluating machine learning models.

📄 From the source: Discord’s raw inputs are (a) production datastore exports and (b) product telemetry. At the time of writing, Discord had collected **15+ trillion records total**, with **billions more generated daily**.

📄 From the source: Early on, Discord could manually compute useful datasets “as needed”. That became impossible as Discord grew. By 2021 they were processing **petabytes of data** using **30,000 vCPUs** in the cloud.

📄 From the source: To make raw data useful, Discord needs to:

- **clean** it,
- **privatize** it according to data governance policies,
- **transform** it into a “complex schema” of **thousands of precomputed tables**
- stored in a **30+ petabyte** data warehouse (Discord uses **Google BigQuery**).

📄 From the source: The subset of the Data Platform team responsible for ingesting and making raw data accessible was **eight people** (and smaller historically). That constraint shaped everything: the system needed to be **self-serve** and **as automated as possible**.

📄 From the source: The blog is the story of how Discord built a system to maintain those precomputed tables, internally called **Derived**.

### What problem “Derived” is solving

📄 From the source: Discord needed a system to maintain a **complex Directed Acyclic Graph (DAG)** of precomputed data. In Discord’s case, the DAG nodes are **BigQuery tables** and each node is defined by a transformation:

1. A **derived table** is essentially a transformation that depends on other tables (raw or derived). You can think of a derived table definition as a **SQL `SELECT`** that references its inputs.
2. In the DAG:
   - top: raw sources + lookup tables,
   - middle: reusable “golden” core tables (example given: normalized daily signups across platforms),
   - bottom: tables consumed directly by analysis, BI tools, or ML models.
3. The DAG can have **thousands** of tables, so the system must scale.

### Requirements: what Derived needed to do (end state)

📄 From the source: Discord wanted the eventual system (built via milestones) to satisfy seven goals:

1. **Update tables as soon as new data is available (but no sooner).**
2. Maintain an **audit trail** of mutations to each table.
3. Provide primitives for **data lineage** and a **data catalog**.
4. Make table modifications **intuitive and self-serve** for stakeholder teams (engineering, data science, ML).
5. Integrate with **data access controls** and scalable **privacy policy enforcement**.
6. **Export derived data** to production datastores for user-facing product use.
7. Be **simple and easy to operate** inside Discord’s infrastructure.

📄 From the source: Discord looked at existing tools (dbt, Airflow, Looker). They cover parts of this, but Discord chose a **custom** solution that could integrate with their existing systems and extend beyond analytics.

### Why existing Airflow usage wasn’t enough

📄 From the source: Discord already used Airflow for batch jobs and simpler datasets, but ran into major limitations:

1. **Job authoring complexity**: writing jobs required deep knowledge of Python, SQL, and Airflow → violates “self-serve”.
2. **Hard-to-reason scheduling across dependencies**: e.g., table A weekly depends on table B monthly.
3. **Hard to understand DAG placement + blast radius**: where to insert a table build and what other tables are impacted (including backfills because upstream data changed).
4. **Incremental build logic was copy-paste and error-prone**: appending/merging data while handling rebuild/backfill conditions took lots of bespoke logic.

### The design choices Discord made up front

📄 From the source: Derived’s initial design choices were:

1. People should only need to know **SQL** to define derived tables.
2. People should not need to understand the DAG: the system will **infer dependencies from SQL**.
3. Everything should live in **git** for full history and easy lookup of production config.
4. Integrate data processing with existing **privatization** + **governance** systems (privacy is paramount).
5. Store metadata history + current state for each table in an accessible format, to build monitoring, lineage, and performance tooling.
6. Make data repair operations (**backfills**) easy and ensure warehouse-wide consistency.

### Version One: “MVP” — git, correctness, and basic operations

📄 From the source: For the MVP, Discord prioritized:

- transformations in git,
- consistency across the warehouse,
- simpler operations.

📄 From the source: Version 1 had:

- **SQL in Jinja template files**: each table in its own file, stored in git.
- A framework that builds the **DAG of dependencies** from configs and builds out the warehouse, using **Airflow** for scheduling jobs, visualization, monitoring.
- A basic **CLI** to rebuild/backfill tables accurately.
- A simplification: **group tables by update schedule** (hourly/daily/weekly/monthly) to avoid complex dependency resolution. Tradeoff: can’t easily mix tables with different schedules.

📄 From the source: Version 1 also defined table build strategies:

- **Replace**: replace the entire table on schedule.
- **Append**: add data incrementally on schedule.
- **Merge**: merge incoming data with existing data using configured criteria. This was used for cohort analysis with attributes like “first time user used voice chat” or “most recent time user joined a server”.

📄 From the source: The blog says “Derived was born and fit into our architecture as illustrated below” (image not available in cached text). This note recreates that architecture diagram later.

### Version Two: “Ergonomics” — make it actually self-serve

📄 From the source: Version 1 proved the core tech (construct DAG, build tables, operate warehouse), but creating new tables was still too complicated and obscure; people struggled without help from Data Engineers. Version 2 focused on a **user interface** to create new tables and write documentation next to code.

📄 From the source: Version 2 features:

- Move to a **YAML format** so authors mostly write SQL and learn only a few properties (frequency + window).
- Allow dependencies between tables with **any combination** of schedule, window, and strategy, while still hiding DAG structure from users (system infers dependencies).

📄 From the source: Version 2 limitation:

- Table metadata still lived in **Airflow**, so repair operations required **pausing the Airflow DAG**.
- Syncing table state with Airflow metadata after rebuilds was complex.

📄 From the source: Operational behavior described:

- When a table definition is merged to main, Derived **creates** the table and **initially populates** it with all existing data.
- For subsequent runs, it **upserts one hour** of data into the table (a BigQuery **`MERGE`** operation).
- Documentation for the table and column definitions lives with the table definition, minimizing drift.
- The standardized interface provides an abstraction layer to iterate on internal systems without impacting teams.

### Version Three: “Automation” — reliability, testing, and independent repair

📄 From the source: Version 2 enabled Data Science teams to self-serve and they created **hundreds** of tables within the first year. That success caused new problems:

1. Updating tables still required manual steps by Data Engineers: DAG builds/rebuilds weren’t automated; needed engineer triggers; maintenance tasks became frequent.
2. A single SQL bug could block all tables from progressing; bugs increased with adoption. Tests didn’t cover all generated SQL combinations and dependency interactions; worse, bugs often only showed up in production due to wrong assumptions; recovery required backfills and table repair.
3. Using Derived outputs for application features was hard because BigQuery isn’t designed for millisecond latency; query response times were often **> 1 second**.

📄 From the source: Version 3 focus areas: **ergonomics, testing, automation**.

#### Testing (Version 3)

📄 From the source: Discord added:

- Local CLI validation: load real configs and validate dependencies across the whole DAG.
- “Shadow production data” table builds for test versions of tables to verify output.
- CI: when a PR is created, CI deploys new tables to a **shadow production environment** so authors can validate with real data before merging.

#### Automation (Version 3)

📄 From the source: Because metadata was tracked in Airflow (Version 2), maintenance required manual steps (pause DAG, run backfill, sync true state back to Airflow). Version 3 moved table state tracking out of Airflow and into a **metadata log**, so Derived could decide when to repair/rebuild/add data to tables.

📄 From the source: More detailed table-level state tracking unlocked **parallel computation**. Instead of a parent process sequencing 900+ tables, tables can run concurrently and as frequently as desired. Each table updater runs as its own **Kubernetes Pod**.

📄 From the source: The blog says that when a pod starts it runs through “the following steps,” but the cached text does not include that step list. This note explains the intent and provides a clearly-labeled hypothetical execution loop later.

📄 From the source: The metadata log is stored in **BigQuery** and enables:

- detailed monitoring (“When was the table last updated? How recent is the data?”),
- performance analysis (join metadata log to BigQuery `information_schema` for query execution details),
- data lineage (track predecessor dependencies when tables update; reconstruct lineage by traversing the log).

#### Powering Discord features (Version 3)

📄 From the source: Derived initially operated only on BigQuery datasets, which often have query latency > 1s. But user-facing features (especially ML features) need a flow like:

1. receive a user request,
2. query multiple Derived datasets to construct a feature set,
3. run prediction,
4. respond within ~1 second.

📄 From the source: To make that possible, Discord added a Derived configuration option to automatically **export from BigQuery to Scylla**, so datasets are available in an online, high-performance database.

### Where Discord landed (so far)

📄 From the source: Discord has run Version 3 in production for **over a year** and claims they achieved all seven original goals:

- update when new data is available (but no sooner),
- audit trail of dataset mutations,
- primitives for lineage + catalog,
- self-serve DAG modifications,
- access controls + scalable privacy enforcement,
- automatic export to production datastores,
- simple operations in Discord’s environment.

📄 From the source: The journey continues: now there are **thousands** of tables in production; Derived processes petabytes daily from trillions of points; Discord continues improving performance/features; they are working on a “Version Four”.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Derived | Discord’s internal system for defining, building, operating, and repairing a large DAG of derived datasets (mostly BigQuery tables). |
| Data warehouse | An analytics-optimized database for large scans/aggregations; here it’s Google BigQuery, used to store raw + derived tables. |
| Google BigQuery | A serverless columnar data warehouse with SQL, large-scale batch execution, and features like `MERGE` and `information_schema`. |
| Production datastore exports | Periodic dumps/exports from Discord’s online databases into analytics storage for offline processing. |
| Product telemetry | Event logs emitted by product clients/services (e.g., “user_clicked_x”), forming high-volume raw analytical data. |
| DAG (Directed Acyclic Graph) | A graph with directed edges and no cycles; used to model table dependencies where parents must run before children. |
| Derived table | A precomputed dataset defined by a SQL transformation that reads from raw tables and/or other derived tables. |
| Dependency inference from SQL | Building the DAG by parsing which tables/views a SQL query references, rather than forcing authors to declare dependencies manually. |
| Golden core tables | Shared, normalized mid-layer datasets meant to be reused across many downstream tables (e.g., normalized daily signups). |
| Schedule (hourly/daily/weekly/monthly) | How often a derived table is updated; V1 grouped tables by schedule to avoid complex resolution logic. |
| Window | The time range of data a run processes (e.g., “the last hour”); used to do incremental updates. |
| Replace strategy | Rebuild a whole table from scratch each run; simpler but can be expensive for large tables. |
| Append strategy | Add new rows to a table each run; requires stable partitioning and careful handling of late data/duplicates. |
| Merge strategy | Upsert using keys/criteria (BigQuery `MERGE`); used for tables whose rows can change over time (e.g., cohort attributes). |
| Backfill (data repair) | Recomputing a historical window (or full history) to correct bugs, incorporate upstream changes, or handle late/corrupt data. |
| Airflow | A workflow scheduler/orchestrator; Discord used it for scheduling and UI/monitoring, but hit ergonomics/metadata limitations. |
| dbt | A SQL-centric transformation framework with DAGs and incremental models; mentioned as a partial fit vs Discord’s broader requirements. |
| Looker | A BI tool; mentioned as partial coverage of requirements (analysis layer), not full pipeline orchestration + governance. |
| Jinja templating | Template language used to parameterize SQL/config in V1, before moving to a simpler YAML interface. |
| YAML table config | V2+ interface allowing authors to define SQL + a few properties (frequency, window, strategy) and docs together. |
| CLI (command-line interface) | Tooling for local validation, rebuild/backfill operations, and shadow table builds during development. |
| Shadow production environment | A production-like environment using real data, used to validate changes safely (locally and in CI) before merging. |
| CI (continuous integration) | Automated testing/deployment pipeline that deploys proposed tables to shadow prod to catch issues before merge. |
| Metadata log | A table (stored in BigQuery) recording per-table runs, state, dependencies, mutations, and metrics; replaces Airflow as state source. |
| Audit trail | The historical record of what changes were applied to a derived table, when, and by which pipeline/run. |
| Data lineage | The graph/history of how a dataset was produced (which upstream datasets were used), reconstructed from metadata + dependencies. |
| Data catalog | Searchable inventory of datasets + metadata + docs; Derived aims to provide primitives for it (schemas, owners, lineage, freshness). |
| Information schema | BigQuery’s system tables about jobs/queries/tables; used to join run metadata to execution stats for performance analysis. |
| Kubernetes Pod | The unit of deployment in Kubernetes; in V3, each table updater runs as a separate pod for concurrency and isolation. |
| vCPU | Virtual CPU; Discord mentions using 30,000 vCPUs for data processing at the time of writing. |
| Scylla | A high-performance, Cassandra-compatible NoSQL database; used as an online store for low-latency feature serving. |
| Feature set (ML) | The collection of input signals for an ML model; here assembled by querying multiple derived datasets per request. |
| Privatization | Discord’s internal process of transforming raw data to comply with governance/privacy policies before broad access. |
| Data governance policies | Rules controlling who can access which data, and how user data must be handled, retained, and used. |
| Access controls | Mechanisms limiting dataset access by role/team; Derived needs to integrate with them as tables are created/updated. |

## TL;DR (5 bullets max)

- **Derived is Discord’s internal “dbt++”**: a SQL-first system that infers DAG dependencies, keeps everything in git, and manages thousands of precomputed BigQuery tables.
- **The core pain was operational, not just scheduling**: self-serve authoring, safe incremental updates, and easy backfills across a huge dependency graph.
- **V1 proved correctness + basic ops**, V2 made it self-serve via YAML + docs-in-code, V3 made it reliable via testing, automation, and a BigQuery-backed metadata log.
- **Moving table state out of Airflow into a metadata log enabled concurrency** (900+ tables) and unlocked monitoring, performance analysis, and lineage reconstruction.
- **To power low-latency product/ML features**, Derived can export datasets from BigQuery into **Scylla** for millisecond reads.

## 1. Prerequisites — concepts you need first

### DAGs for data transformations

**What it is:** A DAG is a directed graph with no cycles. In data pipelines, each node is a dataset (table) and each edge means “B depends on A,” so A must be built before B.

**Why it matters here:** Derived’s entire job is to keep a huge DAG of tables correct and fresh without making humans wire dependencies manually.

**How it works (tiny example):** If `daily_signups` reads raw events and `weekly_signup_retention` reads `daily_signups`, then:

- raw events → `daily_signups` → `weekly_signup_retention`

If raw events arrive for hour 13:00–14:00, Derived must update `daily_signups` for that hour before it updates any downstream tables that aggregate it.

### Columnar warehouse vs online database

**What it is:** A data warehouse (like BigQuery) is optimized for scanning lots of columns/rows and doing aggregates. An online store (like Scylla) is optimized for low-latency key-based lookups.

**Why it matters here:** Discord’s analytics/ETL lives in BigQuery, but product features need millisecond latency. Derived bridges this by exporting to Scylla.

**How it works (tiny example):** For a user request, a feature service might need:

- `user_id=123` → fetch `last_server_join_timestamp`, `num_messages_7d`, `safety_risk_score` quickly.

Those are “get by key” reads → better in Scylla than running BigQuery SQL at request time.

### Incremental builds: replace vs append vs merge

**What it is:** Three common strategies to update a table over time:

- Replace: recompute everything.
- Append: add only new rows.
- Merge (upsert): update existing rows and insert new ones.

**Why it matters here:** Derived provides these as primitives so authors don’t rewrite incremental logic for every table.

**How it works (tiny example):**

- Replace: `CREATE OR REPLACE TABLE t AS SELECT ...` (full scan).
- Append: `INSERT INTO t SELECT ... WHERE event_time in last_hour`.
- Merge: `MERGE t USING delta ON t.user_id=delta.user_id WHEN MATCHED THEN UPDATE ... WHEN NOT MATCHED THEN INSERT ...` (upsert).

### Backfills and “data repair” in a dependency graph

**What it is:** A backfill recomputes historical data (a time window or the full table) to fix bugs, apply new logic, or incorporate corrected upstream data.

**Why it matters here:** Discord explicitly calls out the need for easy repairs and consistency across the entire warehouse. Bugs and upstream changes mean you must rebuild not just one table, but the affected downstream subgraph.

**How it works (tiny example):** If you fix a bug in `daily_signups` for Oct 1–7, then every downstream table that aggregates that week must be recomputed (or at least incrementally corrected) for that same window.

### “Metadata log” as the source of truth

**What it is:** Instead of relying on an orchestrator’s internal state (like Airflow), you write explicit run state into a queryable table: what ran, which window, which upstream versions, what succeeded/failed, and when.

**Why it matters here:** Discord moved state tracking to a BigQuery metadata log so Derived can independently decide what needs repair and so teams can build monitoring, lineage, and performance tooling by querying it.

**How it works (tiny example):** A row like:

- `table=weekly_retention`, `window=2021-11-17`, `status=success`, `upstreams=[daily_signups@run_987]`, `output_row_count=...`

lets you compute freshness dashboards, lineage graphs, and “what changed when?” audits.

## 2. The problem

- **Context:** Discord collects production exports and telemetry at massive scale (15T+ records total; billions/day) and wants to support analytics, safety, and ML.
- **What they’re building:** Thousands of precomputed warehouse tables (30+ PB in BigQuery) arranged as a dependency DAG.
- **Constraints:** A small team (8 people for ingestion/access layer) needs the system to be self-serve and automated.
- **Previous approach (Airflow-heavy):**
  - complex for authors (Python + SQL + Airflow),
  - hard to reason about dependency scheduling across mixed cadences,
  - hard to understand where your table fits and which tables need backfills,
  - incremental logic was repeated and error-prone.
- **Why it broke:** As the number of tables/users grew, manual operations (rebuilds/backfills), weak testing, and a single bug blocking progress became unacceptable; and BigQuery latency limited product feature use.

## 3. The solution at a glance

```mermaid
flowchart TD
  subgraph Sources["Raw sources (top of DAG)"]
    A["Production datastore exports"] --> R["Raw tables (BigQuery)"]
    B["Product telemetry (events)"] --> R
    L["Lookup tables"] --> R
  end

  subgraph Governance["Governance + privacy"]
    R --> P["Clean + privatize (policy enforcement)"]
  end

  subgraph DerivedDAG["Derived (DAG of tables)"]
    P --> G["Golden core tables (reusable)"]
    G --> M["Domain data marts (BI / analysis)"]
    G --> F["ML feature tables"]
  end

  subgraph Consumption["Consumption"]
    M --> BI["BI tools + ad-hoc analysis"]
    F --> BQML["Offline ML training/eval (warehouse)"]
    F --> X["Export jobs"]
    X --> S["Scylla (online store)"]
    S --> OL["Online services (product/ML inference)"]
  end
```

In simple terms: **Derived treats warehouse tables like code**. Teams define tables in git using SQL + a small amount of configuration. Derived infers dependencies from SQL, updates tables only when upstream data is available, logs every mutation, makes backfills/repairs repeatable, and (for low-latency use cases) can export results into an online store (Scylla).

## 4. How it works — step by step

Running example (concrete): we’ll follow a small slice of the DAG that supports an ML feature for a “trust & safety” model.

- `raw_message_events` (telemetry) contains message sends.
- `daily_user_message_counts` is a golden core table.
- `user_safety_features_hourly` is an ML feature table that needs to be fresh hourly.
- `user_safety_features_online` is exported to Scylla for millisecond reads.

### Step-by-step flow (what Derived does)

1. **Author defines the derived table in git** (SQL + config + docs).
   - 📄 From the source: this is Jinja in V1 and YAML in V2+; docs live with code in V2+.
2. **Derived infers dependencies from SQL.**
   - Example: if `user_safety_features_hourly`’s SQL references `daily_user_message_counts`, an edge is added automatically.
3. **New raw data arrives** (e.g., telemetry for 13:00–14:00).
4. **Derived determines “new data is available (but no sooner!)”.**
   - 🧠 Engineering knowledge: Usually this means checking upstream partitions/watermarks (e.g., “hour 13 is complete”) before running downstream work.
5. **Derived runs the required upstream updates** for that window (incremental).
6. **Derived updates downstream tables** using the declared strategy.
   - 📄 From the source: Version 2 describes upserting one hour per run via BigQuery `MERGE`.
7. **Derived writes a metadata log record** capturing what changed, what upstreams were used, and run stats.
8. **(Optional) Derived exports the updated dataset into Scylla** for online feature serving.

### Sequence diagram (one hourly update)

```mermaid
sequenceDiagram
  participant Src as Raw data source
  participant BQ as BigQuery
  participant Or as Derived orchestrator
  participant Up as Table updater pod
  participant Log as Metadata log (BQ table)
  participant Sc as Scylla

  Src->>BQ: Append new hour partition (13:00-14:00)
  Or->>BQ: Check upstream readiness (hour complete)
  Or->>Up: Start/update job for table window (13:00-14:00)
  Up->>BQ: Run SQL (MERGE/INSERT/REPLACE) for window
  Up->>Log: Write run record (status, window, upstreams, metrics)
  Or->>BQ: Detect downstream tables unblocked by this run
  Or->>Up: Trigger downstream table updates (same window)
  Up->>BQ: Build downstream tables (incremental)
  Up->>Log: Write downstream run record
  Or->>BQ: Export-ready tables changed
  Or->>Sc: Upsert keys for changed window (online export)
```

## 5. Deep dive — internals

### 5.1 Table definitions as “data pipeline code”

In simple terms: Derived makes the unit of work a **table definition file** (SQL + config + docs), reviewed and versioned in git.

📄 From the source:

- V1: SQL stored in **Jinja** template files, one file per table.
- V2+: configuration became **YAML**, so authors only learn a few properties (frequency + window), and documentation lives alongside table/column definitions.

🧠 Engineering knowledge: A good table config typically includes:

- logical name + dataset,
- schedule (cadence),
- window (time slice per run),
- incremental strategy (replace/append/merge),
- ownership + docs,
- access/privacy classification,
- export targets (if any).

Example config sketch (illustrative only; not from Discord):

| Field | Example | Why it exists |
|---|---|---|
| `schedule` | hourly | controls “how often” it is eligible to run |
| `window` | 1 hour | defines the incremental slice |
| `strategy` | merge | allows upserts for mutable facts |
| `export` | scylla | makes outputs usable by online systems |

### 5.2 Inferring the DAG from SQL

In simple terms: instead of asking authors to list dependencies, Derived **extracts referenced tables** from the SQL and creates edges automatically.

📄 From the source: This is a core design choice: people “should not need to know about the specific structure of the DAG” because the system will infer it “from within the SQL.”

🧠 Engineering knowledge: Dependency inference usually looks like:

1. Parse SQL into an AST (abstract syntax tree).
2. Extract table references (`FROM`, `JOIN`, subqueries).
3. Resolve references through a catalog (schemas, datasets, aliases).
4. Build a graph and detect cycles (cycles would violate DAG).

Worked example (tiny):

- `SELECT ... FROM derived.daily_user_message_counts d JOIN raw.users u ...`

Dependencies:

- `derived.daily_user_message_counts`
- `raw.users`

Graph edges:

- `raw.users -> <this table>`
- `derived.daily_user_message_counts -> <this table>`

### 5.3 Incremental strategies: replace / append / merge

In simple terms: Derived standardizes the common patterns of “how this table changes over time” so authors don’t reinvent them.

📄 From the source: Derived supports three strategies:

- Replace
- Append
- Merge (used for cohort-style analyses like “first time voice chat” or “most recent server join”)

Table: tradeoffs (engineering knowledge)

| Strategy | Strength | Weakness | Typical fit |
|---|---|---|---|
| Replace | simple correctness model | expensive for large history | small/medium tables, or when logic changes often |
| Append | cheap and fast | late data + duplicates become tricky | immutable event facts partitioned by time |
| Merge | supports mutable facts | more complex keys and correctness | user profile-like facts, cohorts, slowly changing attributes |

### 5.4 Version evolution: why V1→V2→V3 was necessary

In simple terms: the technical heart (build tables from DAG) was “solved” early, but the hard part was making it **usable at org scale** (ergonomics) and **safe at scale** (testing + automation).

📄 From the source: The evolution is:

- V1: git + CLI + Airflow scheduling; grouped by schedule (limitation).
- V2: YAML + UI + docs-in-code; mixed schedules/windows/strategies; but metadata still in Airflow (ops friction).
- V3: strong testing (local + CI shadow prod), and automation by moving state to a metadata log so Derived can decide repairs and parallelize 900+ tables.

Recreated “version timeline” diagram (from text):

```mermaid
flowchart LR
  V1["V1: MVP\n- Jinja SQL in git\n- Airflow schedules\n- CLI rebuild/backfill\n- Tables grouped by schedule"] --> V2["V2: Ergonomics\n- YAML configs\n- UI for creating tables\n- Docs live with code\n- Mixed schedules/windows/strategies\n- Metadata still in Airflow"]
  V2 --> V3["V3: Automation\n- Local + CI shadow prod testing\n- State moved to BigQuery metadata log\n- Parallel per-table K8s pods\n- Export to Scylla for online use"]
```

### 5.5 Metadata log: the “control plane” for freshness, audit, and lineage

In simple terms: Derived writes a **run ledger** into BigQuery, and that ledger becomes the system’s brain: it tells you what ran, what’s fresh, what broke, what depends on what, and what needs repair.

📄 From the source:

- Version 3 moved state tracking out of Airflow into a **metadata log**.
- The log is in BigQuery and enables monitoring, performance analysis, and lineage.
- For performance analysis, Discord joins this log with BigQuery `information_schema`.
- For lineage, Discord tracks predecessor dependencies when tables are updated, and reconstructs lineage by traversing the log.

🧠 Engineering knowledge: A minimal metadata log schema might include fields like:

| Column | Meaning | Example value |
|---|---|---|
| `table_name` | which derived table | `user_safety_features_hourly` |
| `run_id` | unique run | `2026-11-29T14:00Z#abc` |
| `window_start` / `window_end` | what slice was processed | `13:00`–`14:00` |
| `strategy` | replace/append/merge | `merge` |
| `status` | success/fail/partial | `success` |
| `upstream_runs` | which upstream versions were used | `[daily_user_message_counts@...]` |
| `bytes_processed` | cost proxy | `...` |
| `row_count_delta` | how many rows changed | `...` |
| `query_job_id` | link to BigQuery job details | `job_123` |
| `error` | failure details | `...` |

Important note on fidelity:

- 📄 From the source: Discord states they track predecessor dependencies “when tables are updated”.
- 🧠 Engineering knowledge: There are two common ways:
  - store a snapshot of upstream table versions / last-modified timestamps,
  - store explicit `(table, run_id) -> (upstream_table, upstream_run_id)` edges.

### 5.6 Parallel execution with per-table Kubernetes pods

In simple terms: Instead of one orchestrator running table updates serially, Derived can run many table updates concurrently by running each updater in its own pod.

📄 From the source:

- More detailed table state unlocks “parallel computations”.
- They mention avoiding blocking “while sequencing and scheduling 900+ tables”.
- Each table updater is deployed as its own Kubernetes pod.

Recreated component diagram:

```mermaid
flowchart TD
  Or["Derived scheduler/orchestrator"] --> Q["Queue of runnable tables\n(eligible windows)"]
  Q --> P1["Pod: updater for table A"]
  Q --> P2["Pod: updater for table B"]
  Q --> P3["Pod: updater for table C"]
  P1 --> BQ["BigQuery: execute SQL"]
  P2 --> BQ
  P3 --> BQ
  P1 --> Log["Metadata log (BigQuery)"]
  P2 --> Log
  P3 --> Log
  Log --> Or
```

About the “pod startup steps”:

- 📄 From the source: The post says “when a pod starts up, it runs through the following steps,” but the cached text omits the list.
- 💭 Assumption / hypothetical: A reasonable loop is:
  1. Read desired config from git (or a compiled artifact).
  2. Read last-successful window and upstream run IDs from metadata log.
  3. Decide next eligible window where upstreams are complete.
  4. Execute BigQuery job (MERGE/INSERT/REPLACE).
  5. Write run record and discovered dependency edges.
  6. Repeat / exit.

This is consistent with the stated purpose (freshness, “no sooner”, repair automation), but is not claimed verbatim by Discord in the cached text.

### 5.7 Exporting from BigQuery to Scylla for online use

In simple terms: Derived can materialize analytics features into a fast key-value-ish store so online services can fetch them within milliseconds.

📄 From the source:

- BigQuery often has query times > 1 second.
- ML features often require querying multiple datasets per request, then predicting, then responding within 1 second.
- Derived added a configuration option to automatically export from BigQuery to **Scylla**.

🧠 Engineering knowledge: A common export design is:

- Choose a primary key (e.g., `user_id`).
- Denormalize into one “wide row” per key (or a few tables keyed by `user_id`).
- Export only the changed keys per window to keep costs down.

Worked example (hypothetical data):

| BigQuery feature table row | Scylla row (keyed by `user_id`) |
|---|---|
| `user_id=123, hour=13, msgs_7d=42, joins_30d=3` | `pk=123, msgs_7d=42, joins_30d=3, updated_at=...` |

## 6. Scaling & performance math

📄 From the source: Discord reports **petabytes of data** processed with **30,000 vCPUs**, and a **30+ PB** BigQuery warehouse, with **billions** of new records daily.

The blog doesn’t provide enough numeric detail to compute exact throughput/costs, but we can do a clearly-labeled back-of-envelope to reason about bottlenecks.

💭 Assumption / hypothetical: Suppose Discord generates 3 billion telemetry records/day, with ~300 bytes/record after encoding and minimal fields.

- Daily raw volume \( \approx 3 \times 10^9 \times 300 \text{ B} = 9 \times 10^{11} \text{ B} \approx 0.9 \text{ TB/day} \).

If instead records average 1 KB, that becomes ~3 TB/day. “Petabytes/day” suggests either:

- many more records, or
- larger per-record payloads (richer events), or
- counting multiple stages (raw + intermediate + derived) scanned repeatedly by jobs.

🧠 Engineering knowledge: In BigQuery-style warehouses, the dominant cost/perf drivers are often:

- **bytes scanned** (big scans are expensive),
- **shuffle** during joins/aggregations,
- **concurrency** (many jobs + resource quotas),
- **freshness constraints** (hourly updates for many tables).

Derived’s bottleneck (as implied by the post) is less “BigQuery can’t run queries” and more:

- **operational complexity** at scale: safely running thousands of interdependent updates,
- preventing a **single bug** from blocking the DAG,
- making **backfills** predictable and correct,
- making the system **self-serve**.

What changes at 10x / 100x scale?

- **10x more tables**: Without per-table parallelism and a robust state log, a central orchestrator becomes a bottleneck (scheduling overhead, retries, state drift). V3’s per-table pods + metadata log directly address this.
- **10x more raw data**: Replace strategies become infeasible; incremental windows and partition pruning become mandatory; export becomes “changed keys only”.
- **100x more users of the system**: Ergonomics dominate; YAML/docs-in-code, UI, and shadow validation become non-negotiable to keep Data Engineers from being a gate.

## 7. Design decisions & alternatives

📄 From the source: Discord chose custom Derived because existing solutions (dbt, Airflow, Looker) didn’t meet all goals and they needed deeper integration with privacy/governance and eventual online exports.

Comparison (🧠 engineering knowledge; not Discord claims):

| Option | Strengths | Gaps vs Discord’s stated requirements | When to choose |
|---|---|---|---|
| Airflow-only | flexible orchestration, mature UI | authoring complexity, state drift, incremental “copypasta”, harder self-serve | teams with strong DE ownership, smaller DAGs, non-SQL heavy workloads |
| dbt + warehouse | SQL-first, DAG inference, incremental models, docs lineage | may not integrate with org-specific privacy systems; online export not first-class | analytics-first orgs, transformations mostly SQL, fewer online serving needs |
| Looker/BI-first | strong semantic layer for metrics | not a full transformation/orchestration system | orgs needing governed metrics, with separate ETL |
| Custom “Derived-like” | tailored to governance + org workflows; can unify offline + online exports | high build/maint cost; risk of reinventing wheel | very large scale, unique privacy/serving requirements, small platform team with strong mandate |

Why Discord’s choices make sense under their constraints:

- **SQL-only authoring** lowers the bar for DS/ML/eng teams.
- **Git as source of truth** provides change history + review workflows.
- **Metadata log in BigQuery** makes state queryable and enables lineage/perf tooling without poking orchestrator internals.
- **Scylla export** bridges offline compute and online serving latency.

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Upstream raw data arrives late | Freshness dashboards from metadata log; missing partitions | Downstream tables blocked (or stale) | Backfill missed windows once data arrives | Explicit readiness checks (“but no sooner”), upstream SLAs, late-data handling |
| SQL bug in one table | CI shadow deployment fails; runtime job error | Can block dependent tables (V2 pain) | Fix SQL, then backfill affected windows/subgraph | Strong CI, shadow-prod validation, isolate failures, partial DAG progress |
| Bad assumptions only show in production | Metrics anomalies, data quality checks, downstream model drift | Wrong insights/models, costly backfills | Repair + backfill; audit which downstream tables used bad runs | Add data quality tests, contracts, sampled validation on real data |
| Metadata log incorrect or unavailable | Missing run records; lineage/freshness tools fail | Orchestrator may make wrong decisions about what’s fresh | Restore metadata table; re-derive state from warehouse + git | Durable logging, backups, idempotent run writes, invariants checks |
| Airflow state drift (V2) | Manual reconciliation needed | Repairs require pausing DAG, ops overhead | Sync true table state after rebuilds | Move state out of Airflow (Discord’s V3 change) |
| BigQuery latency too high for online feature needs | P99 request latency in serving service | Online features miss deadlines | Export features to Scylla | Separate offline compute from online storage; denormalize; cache |
| Export job writes wrong keys / schema mismatch | Serving errors; schema validation | Wrong online features | Re-export fixed window; rollback | Schema versioning, compatibility checks, dual writes, canaries |

## 9. Critical evaluation

Strengths (consistent with the post):

- **Human scale:** SQL-first + inferred DAG + docs-in-code are powerful for making a data platform self-serve.
- **Operability:** a queryable metadata log is a strong foundation for audit, lineage, freshness, and performance.
- **Scalability model:** per-table pods matches “many independent units of work” and avoids a single serial bottleneck.

Weaknesses / risks (🧠 engineering knowledge):

- **Custom systems accrue maintenance cost:** every feature (testing, lineage UI, governance integration, exports) must be built and operated long-term.
- **Dependency inference edge cases:** dynamic SQL, late-binding, and macros can make inference ambiguous; you may need explicit overrides.
- **Backfills are hard:** correctness across a huge DAG requires careful handling of upstream versioning and “what changed”.
- **Online export consistency:** bridging warehouse-to-online stores introduces new failure modes (partial exports, schema drift, dual-read transitions).

Improvements you might expect in a “Version Four” (💭 hypothetical, not from the post):

- stronger data contracts + quality checks,
- automated impact analysis (“this PR affects these downstream tables and dashboards”),
- better isolation so one broken table doesn’t block unrelated DAG regions,
- cost-aware scheduling and adaptive windows.

## 10. Interview angle (Staff / Principal)

How to present this design in an interview:

- Start from **requirements**: thousands of interdependent derived datasets, self-serve across teams, strict privacy/governance, fast repairs, and bridging offline → online.
- Describe the **core insight**: treat tables like code (git + review), infer the DAG from SQL, and make state queryable in a metadata log to power operations and tooling.
- Emphasize **evolution**: V1 correctness, V2 ergonomics, V3 automation + reliability + serving integration.

Follow-up questions (with model answers):

1. **How do you ensure “run as soon as data is available, but no sooner”?**  
   🧠 Engineering knowledge: Track upstream readiness via partitions/watermarks and only run when upstream windows are complete. Record the exact upstream run IDs in the metadata log so downstream builds are reproducible.

2. **How do you avoid one broken table blocking the entire DAG?**  
   🧠 Engineering knowledge: Run independent subgraphs in parallel, isolate failures, and allow partial progress. Use CI/shadow runs to catch errors early, and have retry/backoff policies scoped per table, not global.

3. **What does a metadata log buy you that Airflow metadata doesn’t?**  
   📄 From the source: Discord moved state out of Airflow to automate repairs and enable monitoring/perf/lineage.  
   🧠 Engineering knowledge: A queryable log is easier to join with system tables (`information_schema`) and to use as a stable API for internal tools; it’s also easier to make idempotent and durable.

4. **How do you design backfills at scale?**  
   🧠 Engineering knowledge: Treat backfills as first-class runs with explicit windows, record upstream versions, and compute the affected downstream closure. Make backfills idempotent and resumable.

5. **How do you export derived data for online serving safely?**  
   🧠 Engineering knowledge: Version schemas, export only changed keys, validate counts/samples, support rollback, and use canary reads. Keep warehouse and online stores consistent via run IDs/timestamps.

6. **When would you not build a custom Derived?**  
   🧠 Engineering knowledge: If requirements are mostly analytics transformations, dbt + a warehouse + good governance tools might suffice. Custom is justified when you need deep privacy integration, unusual operational constraints, or offline-to-online exports as a core product.

Common mistakes candidates make:

- Talking only about orchestration (Airflow) and missing the real challenge: self-serve authoring, correctness, and repair across the dependency graph.
- Ignoring privacy/governance integration, which is explicitly a requirement here.
- Assuming warehouse outputs can be used directly for online latency needs without an export/serving layer.

## 11. Key insights & reusable patterns

- **Make the unit of work “data artifact as code”**: versioned definitions, docs, and ownership in git.
- **Infer dependencies when possible** to reduce cognitive load and prevent wiring mistakes.
- **Separate “execution” from “state”**: use a metadata log as an explicit control plane for audit/freshness/lineage.
- **Design for repair/backfill early**: correctness over time is the hardest part of large DAGs.
- **Bridge offline and online** by exporting curated features to an online store when latency matters.

## 12. Common misconceptions

- “If we use Airflow, we’ve solved the data platform problem.”  
  Airflow schedules tasks; it doesn’t automatically solve self-serve authoring, incremental correctness, lineage, or repairs at scale.

- “SQL-only pipelines are automatically simple.”  
  SQL-only reduces the surface area, but you still need robust tooling (testing, backfills, metadata, docs, governance).

- “A metadata log is just for monitoring.”  
  Done right, it’s the control plane: scheduling decisions, lineage reconstruction, audit history, and performance/cost analysis.

## 13. Revision cheat sheet

- **Derived:** SQL-first, git-backed DAG of derived BigQuery tables + metadata log + exports.
- **Why it exists:** thousands of interdependent tables, tiny platform team, self-serve requirement.
- **V1:** Jinja SQL + Airflow scheduling + CLI + grouped schedules; strategies replace/append/merge.
- **V2:** YAML + UI + docs-in-code; mixed schedules/windows/strategies; metadata still in Airflow (ops pain).
- **V3:** testing (local + CI shadow prod), automation via BigQuery metadata log, per-table K8s pods, export to Scylla for online needs.
- **Core mechanism:** infer dependencies from SQL; update only when upstream data is ready; log every run for audit/lineage/perf.

## 14. Self-test questions

1. Why is “self-serve” hard to achieve with an Airflow + Python job model?
2. What is the difference between append and merge incremental strategies, and when would you choose each?
3. Why does moving state out of Airflow into a queryable metadata log help with automation and lineage?
4. If a bug is found in an upstream golden table for a specific week, what downstream actions are required?
5. Why can’t BigQuery alone satisfy millisecond latency requirements for online features in many cases?
6. What failure modes are introduced when exporting from a warehouse to an online store?

<details><summary>Answer</summary>
1) Self-serve is hard with Airflow+Python because authors must learn Airflow semantics (operators, scheduling, retries), Python glue code, and SQL, and must reason about dependencies and incremental/backfill edge cases that don’t live “in the table definition” by default.

2) Append vs merge: append only adds new rows (good for immutable event facts), while merge upserts by key (good when a row’s values can change over time, like “most recent server join”). Choose merge when you need correctness for mutable facts, at the cost of more complexity and potentially higher write cost.

3) A queryable metadata log helps because it becomes a stable, explicit source of truth for “what ran, for which window, using which upstream runs, and what happened.” That supports automation (decide what’s eligible / needs repair), lineage reconstruction, and performance monitoring by joining to BigQuery `information_schema`.

4) If an upstream golden table is wrong for a week, you must (a) repair/backfill that week in the upstream table, then (b) recompute (or incrementally correct) every downstream table that consumed that upstream data for that same week, i.e., the transitive closure of dependencies for that window.

5) BigQuery is built for large scans and batch analytics, not consistent millisecond key-value lookups. When online inference must query multiple feature datasets and still respond within ~1 second, warehouse query latency (often >1s, per the source) can consume the whole budget.

6) Exporting warehouse data to an online store introduces new failure modes: partial exports (some keys missing), schema mismatches between writer/reader, lag (online store behind warehouse), double-write/rollback complexity, and “which version is truth?” questions unless you stamp exports with run IDs/timestamps and validate.
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Intro (mission) | Data Platform empowers Discord to analyze/understand/leverage data for belonging | 📰 intro paragraphs; §2 |
| Uses of data | Bad actors, product/strategy insights, ML training/eval | 📰 intro bullets |
| Raw data scale | 15T+ records so far, billions daily | 📰 intro; §6 |
| Compute scale | Petabytes processed with 30,000 vCPUs | 📰 intro; §6 |
| Warehouse scale | 30+ PB warehouse in BigQuery; thousands of precomputed tables | 📰 intro; §2; diagram §3 |
| Need clean + privatize | Raw must be cleaned and privatized per governance | 📰 intro; diagram §3; Keywords |
| Team size | 8 people responsible for ingest/access | 📰 intro; §2 |
| System name | The system is called Derived | 📰 intro; Keywords |
| Requirements heading | Need system for DAG of derived tables | 📰 “What problem…”; Prereqs DAGs |
| Derived table definition | Derived table is a SQL select referencing dependencies | 📰 “What problem…”; §5.1/§5.2 |
| DAG layering | top raw/lookup, middle golden core, bottom consumption tables | 📰 “What problem…”; diagram §3 |
| Scale requirement | DAG can contain thousands of tables | 📰 “What problem…”; §2 |
| 7 requirements list | freshness gating, audit, lineage/catalog, self-serve, access/privacy, export, simple ops | 📰 requirements section; TL;DR; failures |
| Existing tools | dbt/Airflow/Looker solve some but not all; chose custom | 📰 requirements section; §7 |
| Airflow limitation #1 | Jobs complicated; need Python/SQL/Airflow | 📰 Airflow limitations; §2 |
| Airflow limitation #2 | Hard scheduling when dependencies have different schedules | 📰 Airflow limitations; Prereqs + §2 |
| Airflow limitation #3 | Hard to insert into graph + understand backfill impact | 📰 Airflow limitations; Prereqs backfills |
| Airflow limitation #4 | Incremental build logic is error-prone copypasta | 📰 Airflow limitations; Prereqs incremental |
| Design choice #1 | Only need SQL | 📰 design choices; TL;DR; §7 |
| Design choice #2 | Infer DAG from SQL | 📰 design choices; §5.2 |
| Design choice #3 | Everything in git | 📰 design choices; §5.1 |
| Design choice #4 | Integrate privatization + governance | 📰 design choices; diagram §3; Keywords |
| Design choice #5 | Metadata history/current state accessible | 📰 design choices; §5.5 |
| Design choice #6 | Backfills should be easy + consistent | 📰 design choices; Prereqs backfills; failures |
| V1 deliverables | Jinja SQL per table in git, DAG build, Airflow schedule/monitor, CLI rebuild/backfill | 📰 V1 section; §5.1; timeline |
| V1 simplification | Group by update schedule; can’t intermix schedules | 📰 V1 section; timeline; §5.4 |
| V1 strategies | Replace/Append/Merge and merge used for cohorts (first voice, most recent server join) | 📰 V1 section; Prereqs incremental; §5.3 |
| V2 motivation | V1 too obscure; people struggled without DEs | 📰 V2 intro; §5.4 |
| V2 features | YAML config; enable dependencies across any schedule/window/strategy | 📰 V2 features; Keywords; §5.1 |
| V2 limitation | Metadata in Airflow; pause DAG for repairs; syncing state complex | 📰 V2 limitation; §5.4 |
| V2 behavior | Merge to main creates table + full backfill; then upsert one hour via BigQuery MERGE | 📰 V2 behavior; §4; §5.3 |
| Docs-in-code | Table/column docs live with table definition minimizing drift | 📰 V2 behavior; §5.1 |
| V3 new problems #1 | Updating tables required manual DE triggers | 📰 V3 problems; §5.4 |
| V3 new problems #2 | One SQL bug blocks all tables; tests incomplete; prod-only bugs; backfills required | 📰 V3 problems; failures table; §5.4 |
| V3 new problems #3 | BigQuery too slow for product needs (>1s) | 📰 V3 problems; §5.7 |
| V3 testing | Local CLI validation; shadow prod table builds; CI shadow prod deploy | 📰 V3 testing; Keywords |
| V3 automation change | Move table state out of Airflow into metadata log | 📰 V3 automation; §5.5 |
| Parallelism | Table-level state enables parallel computations; avoid blocking scheduling 900+ tables | 📰 V3 automation; §5.6 |
| K8s pods | Each table updater is its own Kubernetes pod | 📰 V3 automation; §5.6 |
| Missing “pod steps” list | Text says steps follow, but cached text omits them | Access notes; §5.6 |
| Metadata log uses | Monitoring freshness, perf joins to information_schema, lineage reconstruction via predecessors | 📰 V3 automation; §5.5 |
| Powering features | ML flow needs multiple derived queries + predict + respond <1s | 📰 V3 “Powering features”; §5.7 |
| Export to Scylla | Derived can export BigQuery → Scylla for online performance | 📰 V3 “Powering features”; §5.7 |
| Conclusion claim | Running V3 for >1 year, achieved all 7 original goals | 📰 conclusion; TL;DR |
| Future work | Thousands of tables now; improving; working on V4 | 📰 conclusion; §9 |

## References

- Discord blog: [How Discord Creates Insights from Trillions of Data Points](https://discord.com/blog/how-discord-creates-insights-from-trillions-of-data-points)
