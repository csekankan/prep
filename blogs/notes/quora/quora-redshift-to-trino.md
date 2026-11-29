# Migrating a decade of Redshift usages to Trino at Quora — Explained

> **Source:** [Migrating a decade of Redshift usages to Trino at Quora](https://quoraengineering.quora.com/Migrating-a-decade-of-Redshift-usages-to-Trino-at-Quora) · Quora · 2y
> **Concept:** 06-data-platforms-and-batch-compute
> **Related sources used:** none
> **Access notes:** fetched directly from a local cached copy; the cached text did not include a calendar publish date beyond Quora’s relative “2y” label; images/screenshots weren’t captured (original diagrams recreated from text).
> **Reading time:** ~55 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: Quora’s offline data processing historically revolved around **Redshift** and **Apache Spark**.

- **Spark** was used for ETL and ML pipelines.
- **Redshift** was used for “SQL-heavy” analytics: time-series KPI dashboards, Quora’s A/B testing framework, and ad-hoc analysis by scientists.

📄 From the source: A key difference was where data lived:

- **Redshift**: a managed data warehouse that **stores data inside the warehouse** and queries it there.
- **Spark at Quora**: computed over **external tables** (Hive tables) whose data lived in **S3 and HDFS**, with schemas registered in **Hive Metastore**.

📄 From the source: Over time, Quora pursued two big simplifications:

- Deprecate **HDFS** in favor of **S3**.
- Migrate **all Redshift use cases** to **Trino** (previously named PrestoSQL).

That left them with a simpler world: one main storage system (S3) and query engines (Spark and Trino) that both read the same Hive tables on S3.

### What pushed them away from Redshift

📄 From the source: Redshift was initially attractive:

- **Ease of setup**: managed service.
- **Fast small queries**: low overhead vs Spark scheduling.
- **Good OLAP SQL performance**: worked well for dashboards and A/B tests.
- **Relational features**: `UPDATE`/`DELETE` on Redshift tables (not supported on Hive external tables in the same way).

📄 From the source: But the downsides became decisive.

📄 From the source: **Having three storage systems (Redshift + HDFS + S3) created complexity**:

- Tables had to be **duplicated** to enable joins across systems.
- Schema evolution required integrating Redshift table definitions and Hive definitions.
- Engineers had to learn **multiple SQL dialects** and tools, and move data across systems.

📄 From the source: **Redshift DS instances (bundled compute+storage) were painful for Quora’s unbalanced needs**:

- They repeatedly had **storage shortages** even with enough compute.
- Scaling storage meant buying more nodes (expensive and increased compute idleness).
- They ran into “**90% storage**” incidents, triggering on-call work:
  - Run **VACUUM** to reclaim space (could take **up to 10 hours**).
  - VACUUM **delayed table updates** while it ran.
- They managed retention policies; for long retention tables they split:
  - recent data in Redshift
  - older data only in S3
- Still, storage filled again within months as traffic and tables grew.

### Why Trino fit the roadmap

📄 From the source: Quora’s roadmap emphasized simplification and open source:

1. **Consolidate storage** to S3 only (no HDFS, no Redshift-internal storage).
2. **Unify table management** on Hive tables (drop Redshift tables).

They needed a query engine that could:

- read Hive tables stored in S3
- replace Redshift for interactive-ish analytical SQL
- remain easy to use and performant

📄 From the source: Trino was a great fit and had existed at Quora since 2017; by late 2022 they committed to migrating all Redshift workloads to Trino.

📄 From the source: Redshift can read Hive tables in S3 via **Spectrum**, but that feature bills by scanned data and can get costly.

### How they migrated: automate everything

📄 From the source: Scope: **over 2k daily Redshift queries**, accumulated over ~10 years. Manual migration was not feasible.

They built a migration “factory” with four main pieces:

1. **Usage analysis / observability**: add logging in the Redshift query client to record every query’s SQL, referenced tables, runtime, and caller location in code (Python module + function). This also let them find and drop unused Redshift tables.
2. **Double-write tables into Hive**: create recurring copy jobs to ensure every Redshift table also existed in Hive with the same data, so SQL migrations never got blocked on missing datasets.
3. **Automated SQL conversion**:
   - First: a **regex-based** converter (string substitutions like `DATEDIFF`→`DATE_DIFF`, `NVL`→`COALESCE`, and table renames).
   - Then: switch to **SQLGlot** (AST-based conversion) after regex fell apart on non-trivial syntax.
4. **Automated data validation at scale**: for each Airflow task writing to Redshift, run the converted Trino SQL in a **shadow pipeline** writing into a **temporary Hive test table**, then **compare** results and alert on differences.

### What broke during the migration (and how they fixed it)

📄 From the source: They hit “surprises” where migrated queries became dramatically slower (minutes → hours) or failed.

📄 From the source: Biggest performance root cause: **inefficient joins due to missing table statistics**.

- Trino uses table stats (row counts, min/max per column) for **cost-based optimization** (join reordering, etc).
- Trino automatically computes stats when Trino writes the table.
- But in their ecosystem, Spark also wrote data to S3; Trino could read it, but it might lack stats unless they ran `ANALYZE`.

📄 From the source: A real join example:

- Query: `users LEFT JOIN action_log` on `id`.
- With missing stats, Trino assumes the **left** table is larger, and can build the hash table on the wrong side.
- In the motivating case, `action_log` was **~200× larger**, leading to huge memory usage and failures.
- Fixes:
  - swap join order (use `RIGHT JOIN` so `users` becomes the build side), or
  - compute stats with `ANALYZE` so optimizer picks the right plan.

📄 From the source: Another performance fix: **sort Hive tables**.

- Redshift tables are typically created with a `SORTKEY` (data stored sorted).
- Hive external tables are not sorted by default.
- Some queries relied on that sortedness; moving to unsorted Hive tables slowed them down.
- They used **Hive bucketed tables** to define both:
  - sort order (`sorted_by`)
  - distribution (`bucketed_by`, with a number of buckets)

📄 From the source: Functionality gaps: **in-place updates** and fast “swap rename” overwrites.

- Redshift supports `DELETE`/`UPDATE` efficiently inside the warehouse.
- With external Hive tables on S3, they often had to rewrite entire partitions even for small updates.
- Redshift can overwrite with seconds of downtime by writing to a temp table then renaming; external Hive tables couldn’t do the same rename, so Trino overwrites increased read downtime.

📄 From the source: Cluster cost/reliability: they had to scale Trino for A/B testing.

- A/B testing pipeline had a tight SLA: daily analysis by **10am**.
- They used to run Trino with fixed worker counts.
- Tests indicated they needed about **3×** more Trino workers for A/B testing load, which would be idle most of the day.
- They added **autoscaling** of Trino workers based on **CPU** and **heap utilization**.
- Using self-managed **AWS AutoScaling Groups (ASG)** gave flexibility:
  - trigger scale-up from Airflow right before A/B jobs
- They ran on **Graviton EC2 R7G** instances.
- Result: ~**50%** cost reduction vs previous Redshift costs.

### Bottom-line outcomes and tradeoffs

📄 From the source: They completed the migration and were proud of these outcomes:

- **Reduced complexity**: removing Redshift let them remove **thousands of lines** of code and documentation.
- **Reduced maintenance work**: fewer Redshift storage/slowness issues; better on-call sleep.
- **Cost saving**: autoscaled Trino on newer instances cut ~**50%** of earlier costs.

📄 From the source: Tradeoffs:

- Some migrated queries required considerable optimization work.
- Trino setup has slower `UPDATE/DELETE` and table overwrites.
- Moving from managed Redshift to self-hosted Trino means:
  - more effort/lead time for upgrades (test + rollout)
  - less “premium support”; rely more on community answers.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Redshift | AWS-managed data warehouse with tightly coupled storage + SQL execution, typically scaled by adding nodes. |
| Redshift DS instances | Redshift node type that bundles compute and storage, making “need more disk” force “buy more compute”. |
| VACUUM | Redshift maintenance to reclaim space (e.g., from deletes/updates and internal fragmentation), can be long-running and operationally disruptive. |
| Data warehouse | A system optimized for analytical queries, often storing data in its own managed storage format and executing SQL close to that data. |
| Data lake | Storage-first approach (often object storage like S3) holding files (e.g., Parquet/ORC) that many compute engines can read. |
| Trino | Open-source distributed SQL query engine (formerly PrestoSQL) that queries data via connectors (e.g., Hive connector for S3-backed tables). |
| PrestoSQL | Earlier name for Trino mentioned in the blog; same general architecture (coordinator + workers). |
| Spark | Distributed compute engine used for ETL and ML at Quora; writes data files to S3 in their later architecture. |
| HDFS | Hadoop Distributed File System; Quora migrated away from it to S3. |
| S3 | AWS object storage used as the consolidated storage layer (data lake) after migrations. |
| Hive table (external) | A table definition stored in a metastore, pointing to files in external storage (S3). Data is not “inside” the query engine. |
| Hive Metastore | Metadata service that stores table schemas, partitions, and locations for Hive-compatible tables. |
| Spectrum | Redshift feature to query S3-backed data; billed by data scanned (noted as potentially costly in the source). |
| SQL dialect | A specific SQL “flavor” (syntax + semantics + functions + type rules) that varies across engines (Redshift vs Trino). |
| ANSI SQL | A more strictly standardized flavor of SQL; Trino is described as more strict/ANSI than Redshift for types/coercions. |
| SQL conversion | Rewriting Redshift SQL into Trino SQL so results match and the query runs on S3/Hive tables. |
| Regex-based converter | First migration tool: text substitutions to rewrite function names, casts, and table names. |
| SQLGlot | Open-source SQL parser/translator using a syntax tree (AST), enabling more reliable dialect conversion than regex. |
| AST (syntax tree) | Parsed structure of SQL (or code) that makes transformations safer than string matching. |
| Type cast (`::`) | Redshift syntax for casting (e.g., `'2024-01-01'::DATE`), which must be rewritten for Trino. |
| Lateral column alias | Redshift feature allowing references to a `SELECT` alias later in the same query (e.g., `ORDER BY total_count` where `total_count` is `SUM(count)`); Trino doesn’t support it the same way. |
| Airflow | Workflow orchestrator used for scheduled data jobs; tasks became the unit for shadow runs + comparisons. |
| Shadow pipeline | Parallel version of a production job that runs converted Trino SQL and writes to temp Hive tables for validation. |
| Temporary test table | A Hive table created for validation to avoid writing into production tables while testing `INSERT` migrations. |
| Data comparator | Custom tool to compare Redshift output with Trino output at scale, with batching + tolerant float comparison + sampling for huge tables. |
| Floating-point tolerance | Comparing floats with a small allowable relative error to handle rounding differences (IEEE754 still allows small representational differences). |
| Table statistics | Metadata like row counts and column min/max used for planning; missing stats can cause very poor join planning. |
| Cost-based optimizer (CBO) | Planner that chooses execution strategies using stats (join order, join type, etc.). |
| Hash join | Join algorithm that builds a hash table from the “build side” (smaller) and probes it with the “probe side” (larger). |
| ANALYZE | SQL command to compute table statistics for the optimizer (explicitly called out in the source as a fix). |
| SORTKEY | Redshift table property that keeps data sorted by chosen columns, aiding query performance. |
| Hive bucketed table | Hive table layout that can bucket (distribute) rows by keys and optionally sort within buckets to improve performance. |
| `bucketed_by` / `sorted_by` | Hive table attributes used to define distribution across buckets and sort order within data. |
| Partition rewrite | Updating a subset of a Hive table often means rewriting whole partitions (coarser-grained than in-place row updates). |
| Trino coordinator/worker | Common Trino deployment model: coordinator plans/schedules; workers execute tasks on splits and exchange data. |
| Autoscaling | Dynamically changing worker count to match load, reducing idle cost while meeting peak SLAs. |
| ASG (AutoScaling Group) | AWS mechanism Quora used to add/remove EC2 workers based on metrics and custom triggers. |
| Heap utilization | JVM memory usage metric used to trigger Trino autoscaling in the source. |
| SLA | Time-based requirement (here: A/B test analysis must finish by 10am). |
| Graviton / R7G | AWS ARM-based CPU platform and instance family used for Trino workers in their cost-optimized setup. |
| Observability (query logging) | Instrumentation capturing SQL text, referenced tables, runtime, and caller location to understand workload and drive migration safely. |

## TL;DR (5 bullets max)

- **Quora migrated ~a decade of Redshift usage to Trino** to simplify their data stack (single storage on S3 + Hive tables) and cut operational toil and cost.  
- **Core migration loop**: log Redshift usage → double-write Redshift tables into Hive → convert SQL (regex → SQLGlot) → run shadow pipelines in Airflow → compare outputs automatically.  
- **Biggest performance surprise in Trino** was missing **table statistics**, which caused bad join choices and even failures; `ANALYZE` and join rewrites fixed it.  
- **Some Redshift conveniences don’t map cleanly** to S3/Hive tables: `UPDATE/DELETE` and fast table swaps become partition rewrites and longer downtime windows.  
- **Autoscaling Trino** (CPU + heap triggers, ASG workers, plus Airflow pre-scale) helped meet A/B testing SLAs while cutting costs (~50% vs Redshift).  

## 1. Prerequisites — concepts you need first

### Data warehouse vs query engine over a data lake

**What it is:** A warehouse like Redshift usually owns both storage and compute. A query engine like Trino often treats storage as external (S3) and focuses on distributed query execution across files.  
**Why it matters here:** The whole migration is “move from warehouse-managed tables to Hive tables on S3 + a query engine”.  
**How it works (tiny example):**  
💭 Assumption / hypothetical: You have `events` (1 TB/day) stored as Parquet files in S3. Trino reads file “splits” in parallel across workers; Redshift typically requires loading data into Redshift-managed storage (or scanning via Spectrum).

### Hive external tables + Hive Metastore

**What it is:** A Hive external table is “schema + location” metadata. Data lives as files in S3, and the metastore records the schema and where partitions are stored.  
**Why it matters here:** Quora’s goal was to make Hive tables the single source of truth for offline data, usable by Spark and Trino.  
**How it works (tiny example):**  
💭 Assumption / hypothetical: Table `action_log` is partitioned by `dt`. Metastore stores entries like `dt=2026-11-29 -> s3://bucket/action_log/dt=2026-11-29/`. Engines list partitions, then read the referenced files.

### SQL dialects and why regex conversions fail

**What it is:** “SQL” varies: functions, casting syntax, name resolution rules, and type coercions differ by engine. Regex rewriting treats SQL as text, but SQL is a structured language with nested expressions.  
**Why it matters here:** Quora started with regex conversions, but moved to SQLGlot because complex cases (casts, parentheses/quotes, lateral aliases) are hard to rewrite safely as strings.  
**How it works (tiny example):**  
Redshift cast: `'2024-01-01'::DATE`  
Trino cast: `CAST('2024-01-01' AS DATE)`  
Regex might miss `"time"::BIGINT` (quotes) or `(col)::VARCHAR` (parentheses). An AST-based converter can transform the cast node regardless of formatting.

### Migration validation: shadow writes + deterministic comparison

**What it is:** To migrate safely, you run the old system and new system in parallel, then compare outputs.  
**Why it matters here:** Quora scaled migration by generating a shadow pipeline per Airflow task and comparing Redshift vs Trino outputs automatically.  
**How it works (tiny example):**  
💭 Assumption / hypothetical: Task writes `daily_kpi(dt, metric, value)` for `dt=2026-11-29`. Shadow task writes into `daily_kpi__shadow_<run_id>`. Comparator checks row counts and values, allowing tiny float error, then posts a Slack report.

### Table statistics + hash join build/probe sides

**What it is:** Many distributed SQL engines choose plans using stats. Hash join performance depends heavily on which side is hashed (“build”) vs streamed (“probe”).  
**Why it matters here:** Missing stats was the #1 cause of query regressions/failures for Quora’s Trino migration.  
**How it works (tiny example):**  
If `users` has 1M rows and `action_log` has 200M, the build side should be `users`. Without stats, engine might build on the wrong side and OOM. Computing stats (`ANALYZE`) lets the optimizer pick correctly.

## 2. The problem

📄 From the source: Quora had an offline ecosystem where Redshift and Spark served different use cases, but they were backed by different storage systems (Redshift-managed storage vs Hive tables on HDFS/S3). This created growing complexity.

### Context and requirements

- **Functional requirements (from the story):**
  - keep dashboards, A/B testing analysis, and ad-hoc analytics working
  - preserve query results (transparent migration)
  - keep pipelines meeting time-based deadlines (e.g., A/B testing by 10am)

- **Non-functional requirements (implied by the source):**
  - reduce operational load from storage incidents and VACUUM
  - reduce system complexity (fewer storage systems, fewer table definitions)
  - reduce costs

### Previous architecture and why it broke

📄 From the source: Maintaining **three storage systems** (Redshift + HDFS + S3) forced duplication and made schema/tooling harder.  
📄 From the source: Redshift DS instance scaling forced buying compute to get disk, leading to wasted capacity, repeated storage pressure, and costly/long VACUUM operations (up to 10 hours).

### Why the new design was necessary

📄 From the source: Quora chose a roadmap to consolidate storage (S3 only) and unify tables (Hive tables only), requiring a high-performance SQL engine over Hive/S3. Trino was already in use and fit this role.

## 3. The solution at a glance

```mermaid
flowchart LR
  subgraph Old["~2017 Quora offline stack (from source)"]
    RS["Redshift (warehouse)\n- storage + compute\n- Redshift tables"]:::engine
    SP["Spark (compute engine)"]:::engine
    HM["Hive Metastore\n(table schemas + locations)"]:::meta
    HDFS["HDFS (files)"]:::store
    S3["S3 (files)"]:::store

    SP -->|"reads/writes via Hive tables"| HM
    HM -->|"points to"| HDFS
    HM -->|"points to"| S3
    RS -->|"reads/writes"| RS
  end

  subgraph New["After two migrations (from source)"]
    TR["Trino (distributed SQL engine)\n- queries Hive tables on S3"]:::engine
    SP2["Spark (ETL/ML)\n- writes Hive tables on S3"]:::engine
    HM2["Hive Metastore"]:::meta
    S32["S3 (single storage)"]:::store

    TR -->|"Hive connector"| HM2
    SP2 -->|"table definitions"| HM2
    HM2 -->|"points to"| S32
  end

  classDef engine fill:#eef,stroke:#446,stroke-width:1px;
  classDef store fill:#efe,stroke:#464,stroke-width:1px;
  classDef meta fill:#ffe,stroke:#664,stroke-width:1px;
```

📄 From the source: The core simplification is **storage consolidation (S3)** and **query consolidation (Trino over Hive tables)**, replacing Redshift’s warehouse-managed tables and removing HDFS.

## 4. How it works — step by step

We’ll trace one running example end-to-end: a Redshift task that builds a daily KPI table used by dashboards and A/B testing.

### Running example (concrete SQL)

💭 Assumption / hypothetical: A legacy Redshift ETL task runs daily and writes into `rs.daily_kpi`:

```sql
INSERT INTO rs.daily_kpi (dt, metric, value)
SELECT
  '2024-01-01'::DATE AS dt,
  metric,
  NVL(SUM(count), 0) AS total_count
FROM rs.action_log al
LEFT JOIN rs.users u
  ON u.id = al.user_id
WHERE DATEDIFF(day, al.event_time, GETDATE()) < 7
GROUP BY 1, 2
ORDER BY total_count;
```

This sample contains exactly the kinds of issues the source calls out:

- Redshift casts with `::`
- function differences (`DATEDIFF`, `NVL`)
- a potential “bad join side” trap if stats are missing (big `action_log`, small `users`)
- a lateral alias reference (`ORDER BY total_count`) which Redshift allows but Trino does not in the same way

### Migration factory: numbered flow

1. **Observe** (Redshift query logging)  
   📄 From the source: log every query’s SQL, referenced tables, runtime, and caller (module+function) so you can rank work, find owners, and locate code.

2. **Ensure data exists in Hive/S3** (double-writing tables)  
   📄 From the source: create recurring copy jobs for any Redshift table missing in Hive so migrations don’t stall on data availability.

3. **Convert SQL** (regex → SQLGlot)  
   📄 From the source: start with regex substitutions, then move to SQLGlot for AST-based rewriting and custom rules for ANSI strictness.  
   Example transformations for our query:
   - `NVL(x,0)` → `COALESCE(x,0)`
   - `DATEDIFF(day, a, b)` → `DATE_DIFF('day', a, b)` (Trino signature)
   - `'2024-01-01'::DATE` → `CAST('2024-01-01' AS DATE)`
   - `ORDER BY total_count` → rewrite to `ORDER BY COALESCE(SUM(count),0)` (inline expression), or wrap in a subquery (see deep dive).

4. **Run a shadow write** (Airflow shadow pipeline)  
   📄 From the source: for every Airflow task that writes into Redshift, create a Trino version writing into a **temporary Hive test table**.

5. **Compare results** (custom data comparator)  
   📄 From the source: compare batches (and sample ~10% for huge tables) and allow small float error. Post a Slack report.

6. **Diagnose mismatches**  
   📄 From the source: investigate failures carefully to ensure transparent migration without unwanted result differences.

7. **Cut over**  
   💭 Assumption / hypothetical: once a task consistently matches in shadow runs and performance is acceptable, switch downstream dependencies to the Hive/Trino-produced table and drop the Redshift table when unused.

### Sequence diagram: one task’s shadow validation loop

```mermaid
sequenceDiagram
  participant A as Airflow
  participant R as Redshift
  participant T as Trino
  participant S as S3 Hive tables
  participant C as Comparator
  participant K as Slack

  A->>R: Run legacy task (writes Redshift table)
  R-->>A: Task finished
  A->>T: Run shadow task (converted SQL, writes Hive temp table)
  T->>S: Write files for temp table
  T-->>A: Task finished
  A->>C: Compare Redshift output vs Hive temp output
  C->>R: Read batches (or summary)
  C->>T: Read batches from Hive table
  C-->>A: Pass or mismatch details
  A->>K: Post validation report
```

## 5. Deep dive — internals

### Redshift vs Trino architecture (warehouse vs query engine over a data lake)

In simple terms: **Redshift is a managed warehouse that owns storage**; **Trino is a distributed query engine that reads external storage** (like S3 via Hive tables).

| Dimension | Redshift (warehouse) | Trino + Hive tables on S3 (query engine over data lake) |
|---|---|---|
| Storage location | Inside warehouse-managed storage | S3 object storage (files), referenced by Hive metadata |
| Compute scaling | Add nodes (often coupled with storage, e.g., DS instances) | Add/remove workers; storage scales separately |
| Maintenance | Managed service, but can still have operational work at scale (VACUUM, storage alarms) | Self-managed engine plus S3 + metastore, upgrades and ops are your responsibility |
| Data mutation | Supports relational features like `UPDATE/DELETE` efficiently | Often file/partition rewrites for updates; depends on table format, but source describes slower ops |
| Multi-engine access | Harder: data is “in Redshift” unless exported | Natural: Spark + Trino can read same S3 files via Hive tables |

📄 From the source: Quora’s pain points line up exactly with this table: DS instance coupling led to storage incidents and VACUUM toil, while S3/Hive consolidation removed duplication and unifies access.

### Why “multiple storage systems” creates hidden coupling

In simple terms: if different engines can’t easily join across their native storage, teams start duplicating data, and duplication becomes the real “integration API”.

📄 From the source: They had to duplicate tables so that Redshift-only tables could join with Hive tables; schema changes needed integration across both systems; teams learned multiple dialects and tools.

Here’s the hidden mechanism:

1. A table is built “where it’s easy” for the producing team (say, Redshift).
2. A consumer needs it with a different engine (Spark/Hive).
3. Because cross-system joins are limited/expensive, the consumer asks for a copy.
4. Now you have:
   - two definitions (Redshift DDL + Hive schema)
   - two pipelines (warehouse load + file write)
   - two backfills and retention policies
5. Schema evolution becomes a coordination problem.

That’s why consolidation is powerful: it removes an entire class of work (not just “one system”).

### SQL dialect translation: regex vs AST (SQLGlot)

In simple terms: regex translation is a quick win for shallow syntax changes, but SQL is nested and context-sensitive. An AST lets you rewrite “meaning” safely.

📄 From the source: Their regex converter handled simple substitutions but struggled with:

- casts with parentheses or quotes: `(column)::VARCHAR`, `"time"::BIGINT`
- casts of expressions: `CASE WHEN dt > '2028-01-21'::DATE THEN 'aaa'`
- lateral column aliases (supported in Redshift, not in Trino)

#### Worked example: fixing lateral column alias safely

💭 Assumption / hypothetical: Redshift query:

```sql
SELECT
  SUM(count) AS total_count
FROM t
ORDER BY total_count;
```

Trino often requires you to avoid referencing the alias directly in the same SELECT scope. Two robust patterns:

1) **Inline the expression**

```sql
SELECT
  SUM(count) AS total_count
FROM t
ORDER BY SUM(count);
```

2) **Wrap in a subquery**

```sql
SELECT *
FROM (
  SELECT SUM(count) AS total_count
  FROM t
) q
ORDER BY total_count;
```

Regex rewriting can’t reliably know which alias refers to what expression (especially across nested SELECTs). An AST converter can:

- build symbol tables per query block
- locate references to select-list aliases
- rewrite them to the original expression or apply a subquery transform

📄 From the source: SQLGlot handled their earlier corner cases out-of-the-box, and custom rules were easier because they manipulated a parsed tree.

#### Custom rules driven by ANSI strictness

In simple terms: Trino is described as stricter about types and compatibility than Redshift, so “it worked before” queries may need explicit casts or type harmonization.

📄 From the source: Many custom conversion rules were caused by Trino’s stricter ANSI behavior vs Redshift’s lenient type conversion.

🧠 Engineering knowledge: Common ANSI strictness pitfalls you should expect in such migrations:

- implicit casts that worked in Redshift may fail in Trino (e.g., comparing `varchar` to `date`)
- `NULL` typing can require explicit casts
- function signatures differ (argument order, units, return types)

### Migration validation at scale: shadow pipelines + comparator design

In simple terms: to migrate 2k daily queries safely, you need an automated “prove equivalence” loop that runs continuously and produces actionable diffs.

📄 From the source: Their validation system:

- created a Trino shadow version for each Airflow SQL-writing task
- wrote into temporary Hive test tables
- compared Redshift and Trino results
- reported pass/fail to Slack

#### Why naïve “Python set equality” fails

📄 From the source: They first tried set equality in Python, but it broke down:

- full dataset comparisons could require **hundreds of GB of memory** and run for hours
- strict float equality produced false mismatches (tiny rounding differences)

#### Comparator approach (from the source, with explicit design choices)

| Problem | Comparator tactic |
|---|---|
| Too much data to compare at once | Compare in **batches** (read subsets and compare incrementally). |
| Huge tables too expensive to fully compare | Compare about **10%** of rows for very large tables (sampling). |
| Floating point tiny differences | Allow small **relative error** tolerance rather than exact equality. |

📄 From the source: Example float mismatch:

- Trino row has `0.002912686164189048`
- Redshift row has `0.00291268616418905`

🧠 Engineering knowledge: A practical comparator usually implements:

- canonical ordering (sort keys or stable hashing)
- per-column comparators (exact for ints/strings, tolerant for floats, normalized for timestamps)
- “diff previews” (show a few mismatching rows and aggregate stats)

#### Diagram: shadow validation architecture

```mermaid
flowchart TD
  subgraph Orchestrator["Airflow (orchestrator)"]
    DAG["DAG: SQL-writing task"]
    DAGS["Shadow DAG: converted SQL"]
    CMP["Comparator task"]
  end

  subgraph Systems["Execution systems"]
    RS["Redshift"]
    TR["Trino"]
    HM["Hive Metastore"]
    S3["S3 (Hive tables)"]
  end

  DAG -->|"run legacy SQL"| RS
  DAGS -->|"run converted SQL"| TR
  TR -->|"write temp Hive table"| S3
  TR --> HM
  CMP -->|"read legacy output"| RS
  CMP -->|"read shadow output"| TR
  CMP -->|"post result"| SL["Slack report"]
```

### Diagnosing mismatches: a systematic playbook

In simple terms: when results differ, you need a repeatable “triage tree” so engineers don’t guess and waste time.

📄 From the source: They followed targeted questions when a check failed. The source text doesn’t include the actual question list (it was likely an image), but the intent is clear: mismatches often come from semantic differences (types, time zones, NULL handling), not “bad SQL”.

🧠 Engineering knowledge: A practical mismatch triage checklist for Redshift→Trino looks like:

1. **Row set mismatch or value mismatch?**  
   - If row counts differ, check join condition semantics and filters.
2. **Type differences?**  
   - e.g., `timestamp` vs `timestamp with time zone`, or implicit casts.
3. **Aggregation differences?**  
   - float rounding, order of operations, distinct handling.
4. **NULL behavior changes?**  
   - `NULL` sorting, `COALESCE/NVL` placement, division by zero.
5. **Time zone and date boundary effects?**  
   - day truncation functions, `DATEDIFF` semantics and units.
6. **Non-determinism?**  
   - missing `ORDER BY` on a `LIMIT`, or approximate functions.

💭 Assumption / hypothetical: This is the kind of “question tree” Quora likely encoded in their investigation workflow.

### Trino performance regressions: table stats and join order

In simple terms: Trino can be extremely fast, but it needs statistics to choose good plans. Without stats, it can pick join directions that blow up memory.

📄 From the source: Missing statistics was the #1 reason for runtime increase and failures.

#### Worked example with small numbers (mirrors the source’s story)

💭 Assumption / hypothetical:

- `users`: 1,000,000 rows
- `action_log`: 200,000,000 rows (200× larger)

If Trino wrongly builds the hash table on `action_log`, the build-side hash table can be enormous. If instead it builds on `users`, memory stays manageable.

📄 From the source: When stats are missing, Trino assumes the left side is larger and may pick the wrong build side. Two mitigations:

- **Rewrite join order** (swap sides, e.g. `RIGHT JOIN`)
- **Compute stats** with `ANALYZE` so the optimizer can decide.

### Sorting and bucketing Hive tables (recreating the blog’s bucketed-table diagram)

In simple terms: Redshift’s `SORTKEY` often gave “free” performance. On S3/Hive, you must explicitly choose layouts (bucket + sorted) if you want similar locality.

📄 From the source: They used Hive bucketed tables with `sorted_by` and `bucketed_by`.

#### Recreated diagram: bucketed + sorted layout

```mermaid
flowchart LR
  subgraph Table["Hive bucketed table: users"]
    subgraph Meta["Table attributes"]
      B["bucketed_by: age\nbuckets: 3"]:::meta
      S["sorted_by: name"]:::meta
    end

    subgraph S3Layout["S3 files (conceptual)"]
      subgraph BK0["bucket=0 (hash(age)%3=0)"]
        F00["file 0: name sorted"]:::file
        F01["file 1: name sorted"]:::file
      end
      subgraph BK1["bucket=1 (hash(age)%3=1)"]
        F10["file 0: name sorted"]:::file
        F11["file 1: name sorted"]:::file
      end
      subgraph BK2["bucket=2 (hash(age)%3=2)"]
        F20["file 0: name sorted"]:::file
        F21["file 1: name sorted"]:::file
      end
    end
  end

  classDef meta fill:#ffe,stroke:#664,stroke-width:1px;
  classDef file fill:#eef,stroke:#446,stroke-width:1px;
```

🧠 Engineering knowledge: Why this helps:

- Bucketing can reduce shuffle for joins/group-bys on the bucket key.
- Sorting improves predicate pruning and scan efficiency for range filters or top-k patterns (depending on file format and engine capabilities).

### Updates/deletes and overwrites on S3-backed tables

In simple terms: warehouses can do row-level mutations internally. File-based tables often rewrite bigger chunks (partitions/files), increasing latency and downtime.

📄 From the source:

- `DELETE`/`UPDATE` were hard to support efficiently on external Hive tables; they had to rewrite whole partitions.
- Redshift could do fast “swap rename” overwrites; Hive external tables couldn’t do the same, increasing read downtime.

🧠 Engineering knowledge: This is the core tradeoff of “data lake + query engine” unless you adopt table formats that support row-level changes (not discussed in the source).

#### Worked example: “overwrite” on Redshift vs Hive-on-S3

💭 Assumption / hypothetical: Suppose a daily job rebuilds `daily_kpi` for `dt=2024-01-01` (millions of rows). You want to publish the new partition while minimizing how long readers see inconsistent data.

```mermaid
flowchart LR
  subgraph RS["Redshift table overwrite pattern (warehouse-managed storage)"]
    R1["Write new contents\ninto temp table"] --> R2["Drop old table"]
    R2 --> R3["Rename temp table\ninto original name"]
    R3 --> R4["Readers query\nnew table name\nimmediately"]
  end

  subgraph HV["Hive external table on S3 (file-backed storage)"]
    H1["Write new files\nfor a partition\n(dt=2024-01-01)"] --> H2["Update table metadata\n(partition points to\nnew S3 location)"]
    H2 --> H3["Readers may observe\nlonger 'publish' window\nif metadata update\nis not equivalent to\nan atomic rename swap"]
  end
```

🧠 Engineering knowledge: This explains the source’s point about increased downtime:

- In Redshift, the “swap” is a metadata operation inside the warehouse namespace (temp table → rename).
- With external tables on S3, publishing new data often means coordinating:
  - writing new files (slow, proportional to partition size)
  - updating metastore metadata (fast)
  - ensuring readers don’t see partially-written partitions (requires careful write patterns)

### Autoscaling Trino to hit SLAs without paying all day

In simple terms: A/B testing created predictable daily peaks. Autoscaling workers handles the peak cheaply if scale-up happens early enough.

📄 From the source:

- A/B testing has SLA: results by 10am.
- Fixed-size Trino clusters would need ~3× workers to meet the peak.
- That would be idle later, so they used autoscaling on CPU + heap, with ASG, and even Airflow-driven pre-scale triggers.

#### Recreated diagram: autoscaling control loop

```mermaid
flowchart TD
  AF["Airflow\n(A/B test DAG)"] -->|"pre-scale signal"| ASG["AWS ASG\n(desired workers)"]
  MET["Metrics\nCPU + heap utilization"] -->|"scale policies"| ASG
  ASG -->|"launch/terminate"| W["Trino workers\n(EC2 R7G)"]
  C["Trino coordinator"] -->|"schedule tasks"| W
  W -->|"read/write"| S3["S3 Hive tables"]
```

## 6. Scaling & performance math

We’ll do only math that’s grounded in the source and explicitly label assumptions.

### Migration throughput and validation cost (back-of-envelope)

📄 From the source: the target was **2k+ daily queries**.

💭 Assumption / hypothetical:

- If you validate 2,000 queries/day and each shadow run produces a compare report, that’s 2,000 comparator executions/day.
- If “big tables” require sampling at 10%, you are trading:
  - lower compute cost
  - for a non-zero probability of missing rare mismatches

🧠 Engineering knowledge: To make sampling safe, you typically:

- bias samples toward recent partitions and high-value slices
- also run periodic full comparisons on a rotating subset

### Join planning bottleneck

📄 From the source: missing stats caused minute→hours regressions and failures.

💭 Assumption / hypothetical: If a wrong build-side hash table is 200× bigger, memory pressure can jump roughly proportionally, leading to spills or OOM. The “real bottleneck” is **memory** (heap) and **network shuffle**, not CPU.

### Peak load and autoscaling

📄 From the source: they needed ~**3×** scale for A/B testing peak.

💭 Assumption / hypothetical:

- Let baseline be \(N\) workers. Peak requires \(3N\).
- Fixed cluster wastes roughly \((3N-N)/(3N)=67\%\) of workers outside the peak window.

📄 From the source: autoscaling + modern instances reduced costs by ~**50%** vs Redshift, while meeting reliability/SLA needs.

### What changes at 10× / 100× scale

🧠 Engineering knowledge:

- At **10× queries**, SQL conversion and validation become an “assembly line” problem: more emphasis on automatic triage, flake reduction, and owning the long tail of dialect quirks.
- At **100× data**, stats and data layout become existential: missing stats and poor file organization can dominate cost; you’ll likely need stronger partitioning/bucketing conventions and more aggressive metadata management.

## 7. Design decisions & alternatives

### Why consolidate storage on S3 + Hive tables

📄 From the source: consolidation eliminated duplication, reduced schema-management complexity, and unified access for Spark and Trino.

### Redshift vs Trino (and when you might choose each)

| Choice | When it shines | Main costs/tradeoffs (as seen in the source) |
|---|---|---|
| Redshift (managed warehouse) | Easy onboarding, strong “it just works” experience for many analytic queries; supports relational mutations | Can accumulate operational toil at scale (storage pressure, VACUUM), DS instance coupling, and “data trapped in warehouse” integration friction |
| Trino over S3/Hive tables | Great for querying a data lake with one storage for many engines; flexible scaling; open-source control | Self-managed ops and upgrades; performance requires stats/layout work; mutations/overwrites can be slower on file-backed tables |
| Spark-only | Great for complex processing and ML; good for huge datasets | Higher overhead for small interactive queries; less convenient for ad-hoc SQL UX |

🧠 Engineering knowledge: Many organizations land on “data lake storage + multiple compute engines” as the stable end state, but you must invest in metadata, table layout, and validation tooling to keep it reliable.

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Redshift storage reaches 90% | Alerts (from source) | On-call runs VACUUM; updates delayed; risk of downtime | Run VACUUM (up to 10h, per source) and manage retention | Migrate off bundled storage, consolidate data in S3 (goal in source) |
| SQL conversion bug (dialect mismatch) | Comparator reports mismatches; unit tests on converter | Wrong results after cutover if missed | Fix SQLGlot rules; rerun shadow validations | AST-based conversion; build a growing regression suite from mismatches |
| Comparator false mismatch (float) | Many “tiny diff” alerts | Engineer time wasted | Add tolerance comparator (source) | Use per-type comparators and stable tolerances |
| Comparator false pass (sampling misses rare diff) | Hard; later downstream inconsistencies | Silent correctness bug | Expand sample; rerun full compare; backfill | Targeted sampling, periodic full compares, compare aggregates too |
| Trino join OOM due to missing stats | Query fails; heap spikes (source uses heap for autoscaling) | SLA misses; job failures | Rewrite join order; run `ANALYZE` (source) | Compute stats on write or scheduled ANALYZE; enforce writer conventions |
| Performance regression due to unsorted Hive layout | Increased runtime | SLA risk; higher cost | Convert to bucketed/sorted tables (source) | Define table layout standards for hot tables |
| Trino autoscaling too slow | CPU/heap high; queueing increases | Peak SLA misses | Pre-scale via Airflow triggers (source) | Warm pools, predictive scaling, schedule-aware policies |
| Self-hosted upgrade regression | Failing queries after upgrade | Reliability risk | Roll back, pin versions | Staging cluster, canaries, automated query suites |

## 9. Critical evaluation

**Strengths (from the source):**

- Clear migration goals: reduce complexity, toil, cost.
- Automated approach scales to 2k queries/day: observability + conversion + validation.
- They identified and fixed the “real production gotcha” early: missing stats causing join disasters.

**Weaknesses / hidden assumptions:**

- Sampling 10% on huge tables reduces cost but introduces correctness risk (rare slice mismatches).
- “Trino computes stats when it writes” assumes Trino is the primary writer; with Spark writing, you need an explicit stats strategy.
- Moving off managed Redshift shifts responsibility to the team (upgrades, incident response, capacity planning). The source acknowledges this.

**Improvements (engineering suggestions):**

- Treat the converter as a compiler: build a test corpus from real queries, add golden-result tests, and run them in CI against both dialects.
- Add tiered validation:
  - cheap invariants (row counts, checksum by partition, aggregate comparisons)
  - expensive full row-by-row compare for a rotating subset
- Make stats computation a first-class pipeline step for Spark-written tables read by Trino (the “stats gap” was their #1 pain).

## 10. Interview angle (Staff / Principal)

### How to present this design in an interview

Explain it as a controlled, automated refactor of a critical data platform:

- **Goal:** simplify storage + compute and reduce cost/toil.
- **Constraints:** correctness must match, SLAs must be met, migration must scale to thousands of queries.
- **Strategy:** build a migration factory: observability → data availability → SQL conversion → parallel validation → cutover.
- **Key engineering risk:** semantic differences + performance regressions; mitigated by AST conversion + comparator + stats/layout work + autoscaling.

### Follow-up questions (with model answers)

**Q1: How do you ensure correctness without manually inspecting results?**  
Answer: Run old and new pipelines in parallel (shadow writes) and compare outputs automatically. Use batching for scale, per-type comparisons (tolerant floats), and targeted sampling for huge tables. Add cheaper invariants (counts/checksums) and periodic full compares to reduce sampling risk.

**Q2: Why did regex-based SQL conversion fail, and why does AST conversion help?**  
Answer: Regex lacks structure; SQL is nested and context-sensitive. Casts and alias references appear in many syntactic contexts. An AST converter parses SQL into nodes so you can reliably transform “cast expressions” or “alias references” regardless of whitespace, parentheses, or quoting.

**Q3: What’s the biggest performance trap when moving to Trino over S3?**  
Answer: Missing statistics and poor data layout. Without stats, the optimizer can pick catastrophic join plans. With unsorted/unbucketed layouts, scan and shuffle costs explode. The fix is explicit stats computation (`ANALYZE`) and careful table layout for hot paths.

**Q4: How do you cut costs while meeting a daily peak SLA?**  
Answer: Autoscale workers around the peak window. Use CPU/heap metrics plus schedule-aware triggers (e.g., scale up before A/B tests start). This avoids paying 3× capacity all day while still meeting the 10am deadline.

**Q5: What tradeoffs do you accept by moving from Redshift to self-hosted Trino?**  
Answer: You gain storage/compute decoupling and stack simplicity but accept ownership of upgrades and operational maturity. You may also lose some warehouse-native mutation capabilities, making updates and overwrites slower on file-backed tables.

**Common mistakes:**

- Assuming “SQL is SQL” and underestimating dialect + semantic differences.
- Migrating without parallel validation.
- Ignoring statistics and data layout, then blaming the engine for regressions.
- Forgetting the on-call/upgrade burden of self-hosting.

## 11. Key insights & reusable patterns

- **Consolidate storage first** to remove duplication as an integration pattern.
- **Treat SQL migration like compiler work**: parse → transform → test → validate at scale.
- **Shadow pipelines are the safest migration primitive** for data systems: they turn correctness into automation.
- **Stats are part of data correctness for performance**: missing stats can turn “correct” SQL into SLA failures.
- **Autoscaling needs schedule awareness** for batch peaks; reactive scaling alone can be too slow.

## 12. Common misconceptions

- “Trino is slower than Redshift.”  
  Not inherently. The source’s worst regressions were due to missing stats and data layout differences, not an intrinsic engine limitation.

- “If both engines follow IEEE754, floats should match exactly.”  
  IEEE754 defines representation and rounding, but differences in execution order and intermediate precision can still produce tiny representational differences. The source observed this directly.

- “Regex conversion is fine if you add enough rules.”  
  The source shows the long tail: nested casts, quoted identifiers, alias scoping. At some point you need a parser/AST.

## 13. Revision cheat sheet

- **Core migration loop:** log usage → double-write tables to Hive → AST SQL conversion (SQLGlot) → Airflow shadow tasks → comparator + Slack → cutover.  
- **Redshift vs Trino:** warehouse (storage+compute) vs query engine over S3 data lake.  
- **Top Trino performance fix:** compute stats (`ANALYZE`) and ensure join order/build side is correct.  
- **Data layout fix:** bucket/sort Hive tables when you depended on Redshift `SORTKEY`.  
- **Validation gotchas:** batching, sampling, float tolerance.  
- **Ops tradeoff:** self-hosted upgrades and support burden after leaving managed Redshift.  

## 14. Self-test questions

<details><summary>1) Why did Quora want to consolidate to S3-only storage?</summary>
Answer: 📄 From the source, multiple storage systems forced data duplication, complicated schema changes and tooling, and required engineers to learn multiple dialects/tools. Consolidating to S3 reduces these integration costs and simplifies the stack.
</details>

<details><summary>2) Give two concrete examples where regex SQL rewriting broke in this migration.</summary>
Answer: 📄 From the source, regex rewriting struggled with (a) casts with parentheses/quotes like `(column)::VARCHAR` or `"time"::BIGINT`, and (b) expression casts like `CASE WHEN dt > '2028-01-21'::DATE THEN ...`, plus lateral alias behavior.
</details>

<details><summary>3) Why did they create Hive copies of all Redshift tables before migrating queries?</summary>
Answer: 📄 From the source, guaranteeing every Redshift table had a Hive equivalent removed data-availability blockers during query migration and let them automate SQL conversion without constantly pausing to build new Hive datasets.
</details>

<details><summary>4) What was the #1 cause of Trino query regressions and failures, and what are two fixes?</summary>
Answer: 📄 From the source, missing table statistics caused inefficient joins. Fixes include rewriting join order (so the smaller side is the hash-build side) and running `ANALYZE` to compute stats for Trino’s cost-based optimizer.
</details>

<details><summary>5) Why does comparing full table outputs with Python set equality not scale?</summary>
Answer: 📄 From the source, it can require hundreds of GB of memory and run for hours. It’s also too strict for floats, leading to false mismatches due to tiny rounding differences.
</details>

<details><summary>6) What’s the main tradeoff of moving from managed Redshift to self-hosted Trino?</summary>
Answer: 📄 From the source, you take on more responsibilities: upgrades must be tested and rolled out manually, and support shifts from AWS premium support to community support with slower responses.
</details>

<details><summary>7) Why did autoscaling matter for A/B testing workloads?</summary>
Answer: 📄 From the source, A/B testing created heavy peak demand with a 10am SLA. A fixed cluster would need ~3× capacity that would sit idle later. Autoscaling based on CPU and heap utilization, plus Airflow pre-scale triggers, provided peak capacity without paying all day.
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Title | Migration from Redshift to Trino at Quora | Title; TL;DR |
| Authors | Written by Eliza Pan and Gabriel Fernandes (Data Infrastructure team) | 📰 intro; Source line notes |
| 1 Introduction | Define Redshift (managed warehouse) and Trino (distributed query engine); migration helped simplify, reduce maintenance, save costs | 📰 intro; Keywords; TL;DR |
| 1.1 Data infrastructure state | Spark for ETL/ML, Redshift for dashboards, A/B tests, ad-hoc; ease-of-use vs Spark overhead | 📰 intro; §2 |
| Key difference: data sources | Redshift manages its data; Spark uses Hive external tables in S3/HDFS via Hive Metastore | 📰 intro; Prereq “Hive tables”; §3 diagram |
| Diagram (2017) | Shows Redshift + Spark with access paths to storage | §3 Mermaid diagram (Old) |
| After migrations diagram | Architecture simplified after HDFS→S3 and Redshift→Trino | §3 Mermaid diagram (New); 📰 intro |
| 1.2 Motivation benefits | Redshift benefits: managed setup, fast small queries, good OLAP, relational features | 📰 “What pushed them away”; Keywords |
| 1.2.1 Complexity multiple storage | Duplication for joins, schema change complexity, multiple dialect learning | 📰 motivation; Deep dive “multiple storage systems” |
| 1.2.2 DS instance challenges | DS bundles compute+storage; storage shortages; must buy nodes; 90% alerts; VACUUM up to 10h; retention splits; fills again | 📰 DS section; Failure table; Keywords |
| 1.3 Decision | Roadmap: consolidate storage to S3; remove Redshift tables in favor of Hive; need engine over Hive/S3; Trino fit; introduced 2017; late 2022 commit | 📰 “Why Trino fit”; §2; §3; Keywords |
| Spectrum note | Redshift can read Hive on S3 via Spectrum but billed by scan (costly) | 📰 “Why Trino fit”; Keywords |
| 2 Migration process overview | Need plan for 2k+ daily queries; manual out of question; automate with limited staffing | 📰 “How they migrated”; §4 flow |
| 2.1 Usage analysis | Add logging in Redshift client: SQL, tables, runtime, caller location | 📰 “Usage analysis”; §4 flow step 1 |
| Usage analysis benefit | Understand use cases, heavy queries, locate code; determine unused tables to drop | 📰 “Usage analysis” |
| 2.2 Double-writing to Hive | Ensure all Redshift tables exist in Hive via recurring copy jobs; temporary cost; no delay to existing pipelines (new tasks) | 📰 “Double-write”; §4 flow step 2; Self-test Q3 |
| 2.3.1 Regex converter | Regex substitutions (`DATEDIFF`→`DATE_DIFF`, `NVL`→`COALESCE`, rename tables); breaks on casts, lateral alias | 📰 SQL conversion; Prereq “dialects”; Deep dive “regex vs AST” |
| Cast example | Convert `'2024-01-01'::DATE` to `CAST('2024-01-01' AS DATE)`; regex v1 failed for parentheses/quotes/expression casts | Prereq “dialects”; Deep dive “regex vs AST”; §4 step 3 |
| Lateral alias example | Redshift supports alias reference; Trino doesn’t; hard in regex | Deep dive “lateral alias” worked example |
| 2.3.2 SQLGlot | SQLGlot handles corner cases; custom rules easier by AST; strict ANSI rules in Trino vs Redshift | 📰 SQLGlot; Keywords; Deep dive “SQLGlot”; §4 step 3 |
| Insert-to-test-table rule | Converter can redirect `INSERT` targets to temp test tables and create them | §4 step 4; Keywords (“temporary test table”) |
| 2.4 Validation intro | Need bulk validation without manual comparison; shadow pipelines per Airflow task writing to Redshift; compare Redshift output vs temp Hive table | 📰 validation; §4; §5 validation deep dive; sequence diagram |
| 2.4.1 Custom comparator | Set equality too heavy (hundreds of GB RAM, hours); batching; compare ~10% for big tables; float tolerance | §5 comparator table; failure table; Self-test Q5 |
| Float mismatch example | Shows two very close float values differ | §5 comparator section; Keywords; misconceptions |
| Slack reporting | Post pass/fail comparison results to Slack | §5 validation diagram; §4 sequence diagram |
| 2.4.2 Diagnose inconsistencies | Investigate mismatch root causes; must guarantee transparent migration | §5 “Diagnosing mismatches” playbook; §4 flow step 6 |
| 3 Challenges | Some migrated queries too slow or error in Trino | 📰 challenges; §5 performance sections |
| 3.1.1 Join efficiency + stats | #1 cause is missing table stats; Trino uses stats for CBO; stats auto-computed when Trino writes; Spark-written tables lack stats; fix by join inversion or ANALYZE | 📰 join section; Prereq stats/hash join; §5 “performance regressions”; §6 |
| Join example numbers | Real case: action_log about 200× larger; wrong join order OOM; invert join order helps | 📰 join story; §5 worked example |
| 3.1.2 Sorting Hive tables | Redshift sorted by SORTKEY; Hive not sorted; use Hive bucketed tables with sorted_by and bucketed_by | 📰 sorting; Keywords; §5 bucketed-table diagram |
| 3.1.3 Updates/overwrites | Trino on external Hive tables slower for UPDATE/DELETE; partition rewrites; no fast rename swap, more downtime | 📰 updates section; §5 updates/deletes deep dive |
| 3.2 Autoscaling | A/B testing is heavy, SLA by 10am; needed ~3× workers; too costly fixed; autoscale on CPU + heap; ASG; Airflow pre-scale; Graviton R7G; ~50% cost reduction vs Redshift | 📰 autoscaling; §5 autoscaling diagram; §6 math; failure table |
| 4 Lessons + conclusion | Migration complex after decade integration; automation made it efficient; met goals | 📰 bottom line; TL;DR; Key insights |
| Goal: reduce complexity | Removing system removed thousands of lines of code/docs | 📰 outcomes; Critical evaluation |
| Goal: reduce maintenance | Less Redshift toil, better on-call sleep | 📰 outcomes; failure table |
| Goal: cost saving | ~50% cost reduction | 📰 outcomes; §6 |
| Tradeoff: optimize queries | Time invested to optimize migrated queries | 📰 tradeoffs; Critical evaluation |
| Tradeoff: slower updates/overwrites | Slower UPDATE/DELETE and overwrites in Trino | 📰 tradeoffs; §5 updates/deletes |
| Tradeoff: self-hosted responsibilities | Upgrades require manual testing/rollout; community support slower | 📰 tradeoffs; failure table; interview Q6 |

## References

- Source blog: `https://quoraengineering.quora.com/Migrating-a-decade-of-Redshift-usages-to-Trino-at-Quora`
- Related local note (not consulted while writing): `notes/quora/quora-trino-at-scale.md`
