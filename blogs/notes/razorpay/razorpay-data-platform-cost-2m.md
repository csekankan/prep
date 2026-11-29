# Reducing Data Platform Cost by $2M — Explained

> **Source:** [Reducing Data Platform Cost by $2M](https://engineering.razorpay.com/reducing-data-platform-cost-by-2m-d8f82285c4ae) · Razorpay · Jun 21, 2023
> **Concept:** 06-data-platforms-and-batch-compute
> **Related sources used:** [Databricks Docs: What is Delta Lake in Databricks?](https://docs.databricks.com/delta/optimizations/file-mgmt.html) · [AWS Docs: Managing the lifecycle of objects (S3 Lifecycle)](https://docs.aws.amazon.com/AmazonS3/latest/userguide/object-lifecycle-mgmt.html)
> **Access notes:** Fetched the full article text successfully via `WebFetch` from `engineering.razorpay.com` (the page is served via Medium). Embedded diagrams are image-only; I did not fetch those image assets, so diagrams below are reconstructed from the article’s descriptions. No retries were needed.
> **Reading time:** ~55 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: Razorpay’s Data Platform team focused on **cost savings** while preserving availability and SLA guarantees. After measuring spend, they saw their **AWS + Databricks (DBU) costs** rising month-over-month from **Aug 2022 to Dec 2022**. Their target was cost reduction that would remain stable going forward, not something that needs constant manual cleanup.

📄 From the source: Outcome: they reduced overall data platform expense by **approximately $2M per year**.

### Their high-level platform (as described in the post)

📄 From the source: Data arrives from OLTP systems such as **MySQL**, is streamed out using **CDC**, pushed into **Kafka** using the **Maxwell replicator**, and then processed by **Spark** jobs that run every few minutes. Those Spark jobs write to **S3** as **Parquet / Delta Lake** data and update event metadata. They use **Trino** as their main analytics query engine.

📄 From the source: A major workload on this platform is **Merchant Reporting**: a dashboard where merchants download transaction reports. Razorpay serves about **10k reports daily**, and the amount of data read per report can reach **a few TB**. Handling spikes and large scans reliably at this scale is hard and expensive.

### Where they found waste (problem identification)

📄 From the source: They emphasize that cost optimization starts with “where to begin?” and that systems often aren’t ideal, so you must identify and segregate issues first. They looked at two broad buckets: **Storage** and **Compute**.

#### Storage issues

📄 From the source: **S3 staging/dev bloat**:
- S3 is cheap, so test and staging data often gets left behind and never used again.
- They reached out to stakeholders to learn whether staging/dev data must be kept longer, or whether lifecycle policies could purge it.

📄 From the source: **Poor data locality for merchant reporting**:
- Merchant reporting uses **denormalized (pre-joined) tables** built on raw tables.
- Most reporting queries filter on `merchant_id`.
- But files contain many merchants mixed together, so reading one merchant often means reading many files, then filtering and shuffling.

📄 From the source: **EBS waste from autoscaling local storage**:
- Databricks jobs had EBS autoscaling enabled, which could resize storage during the job.
- This led to over-provisioning (example: **3 volumes of 100GB** each while the actual need was lower).

#### Compute issues

📄 From the source: **EC2 sizing waste**:
- They analyzed cluster CPU and memory utilization across job runs.
- They used **Ganglia** dashboards for these insights.
- They highlight a common pattern: driver underutilized while workers aren’t (or vice versa).

📄 From the source: **Databricks job cluster startup tax for reports**:
- Report generation runs on Databricks (Spark).
- Each report request started a new job cluster, which required instance negotiation + init scripts.
- Startup time and cost worsen when EC2 capacity is constrained.

📄 From the source: **Query inefficiency**:
- Some raw queries were unoptimized due to missing partition filters or unnecessary nested queries.

### The solution framing: Reduce, Remove, Replace, Reuse

📄 From the source: They group solutions into four categories:
- **Remove**: delete unused objects (S3 cleanup, lifecycle policies).
- **Reduce**: reduce resources or work (read fewer files, fewer shuffles, smaller clusters).
- **Replace**: choose cheaper-but-sufficient options (instance families, Graviton).
- **Reuse**: reuse infrastructure to avoid repeated startup overhead (reuse clusters).

### What they changed (and the reported results)

#### Storage: remove unused S3 objects and stop re-accumulation

📄 From the source: They inventoried S3 data, categorized stale/unaccounted objects, and cleaned up **~300–400 GB**. To prevent re-accumulation, they added **S3 Lifecycle policies** plus strict processes (prefixes + tags). They also applied lifecycle policies to large application logs after due diligence.

📄 From the source: Reported total savings from lifecycle + stage deletions: **~2 PB**.

#### Storage: reduce reads with Z-ordering (instead of partitioning by merchant_id)

📄 From the source: Their reports frequently filter on both `created_date` and `merchant_id`. Their denormalized tables are already partitioned by `created_date` (so date pruning helps), but they don’t partition by `merchant_id` because it is **high cardinality**, which makes partitioning expensive to write and manage.

📄 From the source: They used **Databricks Z-ordering** (`OPTIMIZE ... ZORDER BY (...)`) to cluster data by frequently-filtered columns. They explain that Delta Lake stores **min/max stats for up to 32 fields** per file in metadata, which enables **data skipping** at query time. Z-ordering improves skipping by making those min/max ranges narrower and less overlapping.

📄 From the source: Reported results:
- Average report creation time reduced by **~20%**.
- Cost reduced by **~25%**.
- Fewer S3 API operations like `ListBucket` and `GetObject` because more files are skipped.

#### Compute: EBS savings by disabling autoscaling local storage

📄 From the source: Databricks EBS autoscaling overestimated required volumes for many workloads. They disabled “Enable autoscaling local storage” and set static EBS sizes, which worked because many jobs are light and read a single denormalized table (few joins, fewer shuffles).

#### Compute: EC2 savings (Trino + Databricks report jobs)

📄 From the source (Trino):
1) Migrated Trino clusters to a **multi-arch** model and leveraged **Graviton** instances to reduce infra costs without affecting performance.
2) Tweaked autoscaling to be more aggressive on downscaling when no load.
3) Combined with minor capacity changes, reduced Trino infra cost by **more than 60%**.

📄 From the source (Databricks report generation):
- Reduced driver size by half (from **`r5a.4xlarge`** to **`r5a.2xlarge`**) using Ganglia signals.
- Replaced memory-optimized instances with compute-optimized instances for transformation-heavy workloads.
- Reused clusters: a single job cluster can sequentially create **5 reports**, reducing EC2 wait time by **60%**.

#### Workload optimization: raw queries

📄 From the source: They added partition filters (`created_date`) for all tables used in SQL queries, removed useless nested subqueries, and moved heavy lifting into common shared code.

#### Conclusion

📄 From the source: After a few quarters they saved meaningful cost and shared learnings publicly; they aim to keep optimizing further.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Data platform | Razorpay’s ingestion + storage + query + reporting stack for analytics and merchant reports. |
| Cost optimization | Reducing ongoing cloud spend while keeping SLAs/availability intact. |
| AWS | Cloud provider components mentioned (S3, EBS, EC2). |
| DBU | Databricks billing unit, used to express Databricks compute cost. |
| OLTP | Product-facing transactional databases (e.g., MySQL) optimized for many small reads/writes. |
| MySQL | Example OLTP source database producing events for analytics. |
| CDC | Capturing database changes (binlog-style) and streaming them downstream. |
| Maxwell replicator | Tool that reads MySQL binlogs and emits change events to Kafka. |
| Kafka | Streaming log that buffers CDC events before downstream processing. |
| Spark | Engine used for periodic (minutes) ingestion and transformation into S3 tables. |
| S3 | Object storage used as the data lake storage layer. |
| Data lake | Analytics storage in object-store files (not a single DB server). |
| Parquet | Columnar file format used for analytics reads. |
| Delta Lake | Lakehouse storage layer (Parquet + transaction log + metadata + optimizations). |
| Trino | Distributed SQL query engine used for analytics queries. |
| Merchant reporting | Workload that generates per-merchant downloadable transaction reports. |
| Denormalized table | Pre-joined table created for reporting-friendly reads. |
| Raw table | Less transformed table closer to source schemas. |
| Partitioning | Physically grouping data by a key (e.g., `created_date`) to prune scans. |
| Partition column | Column used for partition pruning (e.g., `created_date`). |
| High cardinality | A column with many distinct values (e.g., `merchant_id`), making partitioning costly. |
| Data locality | Having rows for a merchant co-located so one merchant read touches fewer files. |
| Shuffle | Spark’s network redistribution step for joins/group-bys; often expensive. |
| Spill | Writing intermediate shuffle/sort state to disk when memory is insufficient. |
| EBS | Block storage attached to EC2; used as local disk for Spark/Databricks clusters. |
| EBS autoscaling | Databricks feature that grows local disk during jobs; can over-provision. |
| EC2 | AWS compute instances powering Trino and Databricks clusters. |
| Ganglia | Metrics dashboards used to observe CPU/memory utilization and right-size clusters. |
| Driver | Spark coordinator process; can be independently over/under-sized. |
| Worker | Spark executor nodes doing parallel compute. |
| Job cluster | Per-job Databricks cluster; starting one per report adds overhead. |
| Instance negotiation | Time spent acquiring EC2 capacity during cluster startup. |
| Init scripts | Startup scripts run when bringing up a cluster; adds startup latency. |
| Lifecycle (LC) policy | S3 feature to expire/transition objects automatically based on rules. |
| Prefix + tags | Conventions enabling lifecycle policies to apply safely to intended objects. |
| Z-ordering | Layout optimization that clusters data by chosen columns to improve skipping. |
| OPTIMIZE | Delta command to rewrite/compact files and apply Z-ordering. |
| Data skipping | Skipping file reads at query time using per-file statistics (min/max). |
| Min/max statistics | Column-level stats stored per file used to decide skip/read. |
| `ListBucket` / `GetObject` | S3 API calls whose volume can affect cost when many files are read. |
| Multi-arch | Ability to run on multiple CPU architectures (x86 and ARM/Graviton). |
| Graviton | AWS ARM-based instances with favorable price/performance characteristics. |
| Autoscaling | Dynamically resizing a cluster; needs good downscaling to avoid idle spend. |
| Downscaling | Removing nodes when load is low; if slow/conservative, wastes money. |
| SLA | Availability/latency/success commitments that optimizations must preserve. |

## TL;DR (5 bullets max)

- **$2M/year saved** by attacking both storage (S3 lifecycle + cleanup) and compute (right-sizing, instance choices, reuse) without breaking SLAs.
- **Stop storage bloat from regressing**: cleanup plus lifecycle + prefixes/tags discipline, reported **~2PB** savings.
- **Read less for reports**: Z-ordering improved data skipping, cutting report time by **~20%** and cost by **~25%**.
- **Pay for what you use**: right-size Spark driver/workers using Ganglia; disable wasteful EBS autoscaling.
- **Avoid the startup tax**: reuse clusters (5 reports/cluster) and tune autoscaling (Trino + downscale), with reported **>60%** Trino infra savings.

## 1. Prerequisites — concepts you need first

### CDC (Change Data Capture)

**What it is:** CDC streams database changes out of an OLTP database as an ordered change log (instead of repeated full extracts).

**Why it matters here:** Razorpay’s pipeline begins with MySQL → Kafka CDC, which is how the lake stays current without heavy batch reads.

**How it works (tiny example):** 💭 Suppose MySQL table `payments(id, merchant_id, amount, created_at)` gets `INSERT (101, 'M123', 500, ...)`. A binlog reader emits a Kafka message like `{"op":"insert","pk":101,"after":{"merchant_id":"M123","amount":500}}`. Spark consumes the topic and writes into S3 tables.

### Partition pruning on `created_date`

**What it is:** If files are partitioned by a column, queries with that column in the predicate can skip entire partitions/directories.

**Why it matters here:** Their report tables are partitioned by `created_date`, so date filters are already efficient.

**How it works (tiny example):** A report query for `2026-11-29` reads only `created_date=2026-11-29/` and ignores other date partitions entirely.

### Why high-cardinality partitioning hurts

**What it is:** Partitioning on a key with many distinct values creates too many partitions and too many small files, increasing metadata and write costs.

**Why it matters here:** `merchant_id` is high-cardinality; partitioning by it would be “costly writes” and operational pain.

**How it works (tiny example):** 💭 If you have 1M merchants and partition by `merchant_id`, you can end up with a huge number of tiny partitions that must be tracked and compacted.

### Data skipping and per-file min/max stats

**What it is:** Delta/Parquet engines can store per-file min/max stats for columns and skip files whose ranges cannot match the predicate.

**Why it matters here:** Z-ordering’s value is making these stats “tight” enough to skip most files for `merchant_id` filters.

**How it works (tiny example):** If a file has `merchant_id` min/max range `M001..M050`, a query for `M123` can skip it without reading.

### Spark shuffle cost (why “read less” reduces compute)

**What it is:** Shuffles redistribute data across nodes for joins/group-bys; they are network-heavy and can spill to disk.

**Why it matters here:** If you read many irrelevant merchants’ rows, you shuffle more and pay more compute and EBS spill.

**How it works (tiny example):** 💭 If you accidentally read 10× more rows, shuffle volume often grows close to 10× and can push you into spill and longer runtimes.

### S3 Lifecycle policies

**What it is:** A bucket-level rule set that automatically **expires (deletes)** or **transitions** objects based on age and/or object selectors (prefixes, tags). The important idea is that retention becomes *automatic*, not a quarterly “cleanup drive”.

**Why it matters here:** 📄 The blog’s storage savings depend on stopping dev/staging outputs and large logs from accumulating forever. Without lifecycle + discipline, storage bloat tends to creep back.

**How it works (tiny example):** 💭 Adopt conventions so rules are safe and targeted:

| Data type | Selector (prefix/tag) | Rule |
|---|---|---|
| staging outputs | prefix `staging/` + tag `env=staging` | expire after 14 days |
| dev experiments | prefix `dev/` + tag `env=dev` | expire after 30 days |
| app logs | prefix `logs/` + tag `owner=data-platform` | transition/expire per policy |

Objects that match the selector become eligible automatically; S3 applies actions without a human remembering to delete them. 🧠 Operationally, teams usually pair this with periodic audits (S3 inventory) and strong separation of prod vs non-prod buckets to avoid accidental deletions.

## 2. The problem

📄 From the source: AWS + DBU costs were rising Aug–Dec 2022; merchant reporting was expensive (10k reports/day; scans can reach TBs); and the team wanted cost stability without manual babysitting.

🧠 Engineering knowledge: In data platforms, cost often balloons when multiple “multipliers” stack:
- storage bloat (staging data + logs),
- too many files per query (S3 request volume + scan bytes),
- cluster startup storms (per-request clusters),
- oversized clusters (low utilization),
- heavy shuffles and spills.

The blog’s narrative is: identify these multipliers, then attack the biggest ones with the 4Rs.

## 3. The solution at a glance

```mermaid
flowchart LR
  subgraph Sources["Sources"]
    mysql[(MySQL / OLTP)]
  end
  subgraph Streaming["CDC + streaming"]
    maxwell["Maxwell (CDC)"]
    kafka["Kafka"]
  end
  subgraph Lake["S3 lakehouse"]
    delta[(Delta/Parquet tables)]
    logs[(Staging/dev + logs)]
  end
  subgraph Compute["Compute"]
    spark["Spark pipelines (minutes)"]
    trino["Trino (analytics SQL)"]
    dbx["Databricks (report jobs)"]
  end
  mysql --> maxwell --> kafka --> spark --> delta
  trino --> delta
  dbx --> delta
  logs -. "S3 Lifecycle policies" .-> logs
  delta -. "OPTIMIZE + Z-order" .-> delta
  dbx -. "right-size + reuse + static EBS" .-> dbx
  trino -. "Graviton + aggressive downscale" .-> trino
```

The essence: delete what you don’t need (and automate that), read far less per report using table layout, and ensure compute is right-sized and reused so you pay for productive work instead of overhead.

## 4. How it works — step by step

Running example (concrete): 💭 Merchant `M123` requests a report for `created_date` in `2026-11-22..2026-11-29`.

### Numbered flow

1) **CDC to Kafka:** MySQL changes stream into Kafka via Maxwell.  
2) **Kafka to S3:** Spark ingests Kafka every few minutes and writes Delta/Parquet to S3 partitioned by `created_date`.  
3) **Denormalized reporting tables:** Reporting-friendly (pre-joined) tables are maintained in the lake.  
4) **Maintenance:** An OPTIMIZE job Z-orders recent partitions by `merchant_id`.  
5) **Report job submission:** Merchant request triggers a Databricks report job (queued).  
6) **Partition pruning:** The job reads only date partitions in the requested range.  
7) **Data skipping:** Within those partitions, min/max stats let the engine skip most files not containing `M123`; Z-ordering makes skipping effective.  
8) **Transform + format:** Spark transforms produce the final report. Lower input size → fewer shuffles and less spill to EBS.  
9) **Reuse:** The cluster stays up to run multiple reports sequentially (e.g., 5/report cluster).  
10) **Deliver:** Report artifact is served to the merchant dashboard.

```mermaid
sequenceDiagram
  participant M as Merchant
  participant API as Reporting API
  participant Q as Job Queue
  participant DBX as Databricks Cluster
  participant S3 as S3 Delta Tables

  M->>API: Request report (merchant_id, date range)
  API->>Q: Enqueue job
  Q->>DBX: Dispatch job (reuse existing cluster)
  DBX->>S3: Read created_date partitions
  DBX->>S3: Skip files via stats (Z-order helps)
  DBX->>DBX: Transform, aggregate, format
  DBX->>API: Report ready
  API->>M: Download link / file
```

## 5. Deep dive — internals

### Remove: S3 lifecycle + cleanup discipline

In simple terms: **delete stale staging/dev/log objects automatically so storage bloat doesn’t return.**

📄 From the source: Manual cleanup removed ~300–400GB. Then lifecycle rules + strict prefixes/tags were added to keep staging/dev buckets and logs from accumulating. Reported savings: ~2PB.

🧠 Engineering knowledge: The key is making lifecycle rules *targeted* (avoid accidental deletion) and making writers compliant (prefixes/tags enforced).

Worked example (prefix/tag-based rules): 💭

| Prefix | Tags | Intended data | Lifecycle action |
|---|---|---|---|
| `staging/` | `env=staging` | test outputs | expire after 14 days |
| `dev/` | `env=dev` | developer experiments | expire after 30 days |
| `logs/` | `owner=data-platform` | application logs | transition/expire per policy |

```mermaid
flowchart TD
  Writers["Test jobs / dev jobs"] -->|"write with prefixes + tags"| B["S3 bucket"]
  B -->|"Lifecycle evaluation"| LC["S3 Lifecycle"]
  LC -->|"expire/transition"| B
```

### Reduce: why merchant locality dominates report cost

In simple terms: **if your “one merchant” report reads “everyone’s” files, you pay for reads and shuffles you don’t need.**

📄 From the source: Their denormalized reporting tables lacked merchant locality; rows for many merchants were intermixed across files.

Tiny layout example (conceptual): 💭

| Layout | Files containing `M123` rows | Files read for `merchant_id=M123` |
|---|---:|---:|
| Mixed | spread across most files | many (almost all) |
| Clustered | concentrated | few |

### Reduce: Z-ordering + data skipping (instead of merchant_id partitioning)

In simple terms: **rewrite files so each file’s min/max ranges get tighter, making it cheap to skip most files at query time.**

📄 From the source: They couldn’t partition by `merchant_id` (high cardinality), so they used Z-ordering and Delta data skipping. They call out “min/max stats for up to 32 fields” as the skipping mechanism.

Worked min/max example (matches the post’s explanation): 💭

| File | min(merchant_id) | max(merchant_id) | Query `merchant_id=M123` reads? |
|---|---|---|---|
| f1 | M001 | M050 | No |
| f2 | M051 | M100 | No |
| f3 | M101 | M150 | Yes |

Command shape (as described):  
`OPTIMIZE <table> WHERE <recent partitions> ZORDER BY (merchant_id)`

📄 From the source: Results from this change: ~20% faster average report creation and ~25% cost reduction; fewer S3 `ListBucket`/`GetObject` calls because fewer objects are touched.

```mermaid
flowchart LR
  Q["Report query: date range + merchant_id"] --> P["Partition pruning (created_date)"]
  P --> S["Check file stats (min/max)"]
  S -->|"skip many"| Skip["Skipped files"]
  S -->|"read few"| Read["Read relevant files"]
  Read --> T["Transforms with less shuffle/spill"]
```

### Reduce: right-size Spark driver/workers using utilization

In simple terms: **measure CPU/memory, then shrink the parts that are consistently idle.**

📄 From the source: They used Ganglia dashboards and highlight driver/worker imbalance. They cut report driver size from `r5a.4xlarge` to `r5a.2xlarge`.

Concrete “what to look at” table (worked example): 💭

| Component | Look for in metrics | If it’s consistently low… | Risk if you go too far |
|---|---|---|---|
| Driver | CPU%, GC time, memory%, scheduling delay | downsize driver instance type | planning slowdowns, instability |
| Workers | CPU%, memory%, spill/shuffle, stragglers | downsize worker type/count (carefully) | longer runtime, spill failures |

```mermaid
flowchart LR
  D["Driver (planning + scheduling)"] --> W["Workers (tasks + shuffles)"]
  M["Ganglia / metrics"] --> D
  M --> W
  D -->|"downsize if idle"| Cost["Lower $ without SLA hit"]
  W -->|"downsize if idle"| Cost
```

Worked sizing decision: 💭 If Ganglia shows driver CPU ~10–15% with large memory headroom, but workers are busier, you downsize the driver first and re-check runtime/GC behavior (mirrors the blog’s driver cut).

### Replace: instance family choice (memory-optimized → compute-optimized)

In simple terms: **choose instances that match your bottleneck (CPU transforms vs memory joins).**

📄 From the source: They used compute-optimized instances because reporting jobs read one denormalized table and do heavy transformations.

🧠 Engineering knowledge: A quick diagnostic table:

| Symptom | Likely bottleneck | Better choice |
|---|---|---|
| high CPU, low memory | CPU-bound transforms | compute-optimized |
| frequent spills, big shuffles | memory/disk bound | memory-optimized + layout fixes |

### Reuse: cluster reuse to amortize startup overhead

In simple terms: **keep a cluster alive for multiple sequential report jobs instead of paying the startup tax per report.**

📄 From the source: Per-report job clusters cost extra time (instance negotiation + init scripts). They reused clusters; one cluster can sequentially create 5 reports and reduced EC2 wait time by 60%.

```mermaid
flowchart TB
  subgraph Before["Before: one cluster per report"]
    R1["Report request"] --> S1["Start cluster (wait + init)"] --> J1["Run job"] --> X1["Terminate"]
  end
  subgraph After["After: reuse cluster"]
    R2["Report requests"] --> S2["Start cluster once"] --> J2["Run job 1 → job 2 → ... → job 5"] --> X2["Terminate later"]
  end
```

### Reduce: EBS autoscaling local storage → static sizing

In simple terms: **autoscaling disks can overshoot, so set a static size when workload spill is predictable.**

📄 From the source: EBS autoscaling overestimated needs; they disabled it and set static EBS sizes per job, which worked because jobs were light and read a single denormalized table.

Sizing sketch (worked example): 💭

| Observed behavior | Interpretation | Static EBS action |
|---|---|---|
| spill near 0 across runs | mostly not shuffle-bound | set smaller static EBS |
| occasional moderate spill | bounded shuffle variance | set static EBS = peak spill × safety margin |
| frequent large spill | shuffle-heavy or regressions | keep autoscaling or redesign query/layout |

```mermaid
flowchart TD
  J["Spark job"] --> S{"Does it spill to disk?"}
  S -->|"No / small"| Static["Static EBS OK"]
  S -->|"Large / unpredictable"| Auto["Autoscaling safer"]
  Static --> Guard["Alert if disk use >80%"]
```

Worked guardrail: 💭 Track spill + disk usage; if peak usage approaches ~70–80% of the static disk, alert and re-evaluate job changes to avoid disk-full failures.

### Replace + Reduce: Trino multi-arch (Graviton) and aggressive downscaling

In simple terms: **use cheaper compute per unit work (Graviton) and stop paying for idle workers (downscale faster).**

📄 From the source: They migrated Trino clusters to multi-arch, adopted Graviton, and tuned autoscaling to downscale more aggressively when idle; plus minor capacity changes. Net result: **>60%** Trino infra cost reduction.

Concrete comparison table (to satisfy “example/visual”): 🧠

| Option | What changes | Typical upside | Typical risks |
|---|---|---|---|
| x86-only Trino | standard instance types | simplest compatibility | higher $/perf |
| multi-arch + Graviton | ARM instances + compatible images/libs | lower $/perf at same throughput | dependency compatibility, perf validation |
| aggressive downscale | faster worker removal on low load | less idle spend | cold-cache latency spikes, bursty load risk |

### Reduce: query hygiene for raw queries

In simple terms: **make expensive scans “hard to do by accident” by requiring partition filters and simplifying SQL.**

📄 From the source: Added `created_date` partition filters, removed nested subqueries, and centralized heavy lifting into common code.

Worked example: 💭 A governance rule can reject raw queries that access partitioned tables without a `created_date` predicate.

## 6. Scaling & performance math

We’ll connect the reported improvements to plausible cost drivers without inventing company-specific dollars.

📄 From the source: ~10k reports/day; some reports read a few TB; Z-order reduced report time by ~20% and cost by ~25%.

💭 Assumption / hypothetical: Suppose average report reads 200 GB (some far larger). Then daily scanned volume is:
\[
10{,}000 \times 200\text{ GB} = 2\text{ PB/day}
\]
Even if the true average differs, it illustrates why “read less” is often the dominant lever.

### Why Z-order can reduce both compute and S3 request costs

🧠 Engineering knowledge:
- Fewer files read → fewer S3 `GetObject`/`ListBucket` calls and less bytes scanned.
- Less input → smaller shuffles → less spill → shorter job runtime → fewer EC2-hours/DBUs.

### Cluster reuse math intuition

📄 From the source: one cluster runs 5 reports; wait time reduced 60%.

💭 Assumption / hypothetical: If startup tax is 6 minutes and job runtime is 14 minutes, “one cluster per report” bills ~20 minutes per report; “reuse 5 jobs” bills \((6 + 5×14)/5 = 15.2\) minutes per report (~24% reduction). If “wait time” refers specifically to startup/idle, a 60% reduction is plausible.

### What changes at 10× or 100× scale

🧠 Engineering knowledge: Without layout + reuse, growth creates nonlinear pain (cluster startup storms, S3 request explosion, contention). With lifecycle, skipping, right-sizing, and reuse, your per-report unit cost grows more slowly and you avoid “manual cleanup treadmill.”

## 7. Design decisions & alternatives

| Decision from the blog | Why it fits | Alternatives | When the alternative wins |
|---|---|---|---|
| Lifecycle policies for dev/stage/logs | Prevents bloat from returning | Manual cleanup | Only for tiny scale or one-off migrations |
| Z-order instead of `merchant_id` partition | Avoids high-cardinality partition explosion | Partition by `merchant_id` | If merchant set is small/bounded or data is naturally grouped |
| Static EBS sizing | Avoids autoscaling overshoot | Keep autoscaling | If workloads are unpredictable and spill bounds unknown |
| Cluster reuse | Cuts startup tax | Per-request clusters | If strict isolation is required or jobs are long-running anyway |
| Graviton + aggressive downscale for Trino | Lower $/perf and less idle spend | x86-only + conservative autoscale | If ARM compat is hard or workloads are extremely bursty |

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Lifecycle deletes needed data | Missing objects, report failures, audit logs | Data loss/SLA issues | Restore (if versioned/backed up), disable rule | Separate prod/non-prod buckets; narrow prefix/tag targeting; reviews/alerts |
| Lifecycle doesn’t match objects (missing tags/prefix discipline) | Storage keeps growing | Costs creep back | Fix writers; backfill tags | Enforce tagging/prefix conventions in code; periodic audits |
| Z-order/OPTIMIZE too frequent | DBU spikes, write contention | Higher cost, ingestion lag | Reduce cadence/scope | Run off-peak; optimize only hot partitions; monitor ROI |
| Z-order ineffective | Bytes scanned/report unchanged | No speedup | Revisit clustering column(s) and compaction | Track scan bytes/files per report and alert regressions |
| Static EBS too small | Job failures (disk full) | Report failures | Increase disk, retry | Monitor spill; add safety margins; change reviews |
| Aggressive downscale harms latency | Query latency SLO violations | User experience degradation | Tune downscale windows | Add hysteresis; keep warm baseline; separate pools |
| Cluster reuse noisy-neighbor | Longer queues, higher p95 | SLA risk | Split job pools | Fair scheduling, quotas, per-tenant guardrails |
| Missing partition filters in raw queries | Unexpected huge scans | Cost/runaway jobs | Kill job; add filters | Query linting/guardrails at submission time |

## 9. Critical evaluation

**Strengths:** 📄 The blog targets “multipliers” (storage bloat, scan amplification, cluster startup tax) and adds mechanisms to prevent regression (lifecycle + processes). It uses measurement-driven right-sizing (Ganglia) rather than guesswork.

**Weaknesses / unknowns:** 📄 The post reports percentage improvements but not methodology (workload mix, variance). 🧠 Z-order/OPTIMIZE has write amplification; the right cadence depends on workload and table size. 🧠 Cluster reuse trades off isolation; you need scheduling and failure containment.

**Improvements to consider (engineering knowledge):** Add explicit “unit economics” metrics (bytes scanned/report, $/report, cluster startup time share), automate query guardrails (reject missing partition filters), and treat lifecycle configs as code with review + alerting.

## 10. Interview angle (Staff / Principal)

How to pitch it: Rising costs came from scanning too much data and paying repeated startup/idle overhead. The solution was the 4Rs: remove waste (lifecycle), reduce work (data skipping), replace expensive compute (Graviton/right instance families), reuse infrastructure (clusters), all with guardrails to preserve SLAs.

Follow-up questions (with model answers):

1) How do you validate Z-order ROI?  
<details><summary>Answer</summary>Measure bytes scanned, files touched, runtime, shuffle/spill before/after, and compare to OPTIMIZE rewrite cost. ROI is positive if read-side savings over the table’s hot window exceed rewrite overhead.</details>

2) Why is partitioning by `merchant_id` risky?  
<details><summary>Answer</summary>High-cardinality partitioning can create massive partition counts and small files, increasing metadata overhead, write costs, and operational complexity.</details>

3) What’s the main lifecycle risk?  
<details><summary>Answer</summary>Accidental deletion of needed data. Mitigate with separate buckets, narrow prefixes/tags, change review, monitoring, and backups/versioning.</details>

4) How do you safely reuse clusters?  
<details><summary>Answer</summary>Use a queue, limit concurrency, isolate heavy job classes, add timeouts, and keep report jobs idempotent so retries are safe. Monitor noisy-neighbor behavior.</details>

5) What can go wrong with aggressive downscaling?  
<details><summary>Answer</summary>Burst traffic can hit cold capacity and cold caches, increasing latency. Add hysteresis and maintain a warm baseline.</details>

Common mistakes: focusing only on instance price instead of bytes scanned; adding lifecycle rules without governance; using high-cardinality partitions; reusing clusters without isolation/scheduling.

## 11. Key insights & reusable patterns

- **Automate cleanup** (lifecycle) so you don’t rely on recurring manual drives.
- **Optimize layout for the dominant predicate** (merchant_id), but avoid high-cardinality partitions.
- **Measure utilization** and right-size (driver vs worker separately).
- **Amortize fixed overhead** (cluster startup tax) by reuse where acceptable.
- **Downscale aggressively but safely** (hysteresis + warm baseline).

## 12. Common misconceptions

- “S3 is cheap so we can ignore it.” Storage + scan amplification + request costs can still be big at scale.
- “Partition on every filter column.” High-cardinality partitioning is often worse than clustering + skipping.
- “Autoscaling always saves money.” If downscale is slow or disk autoscaling overshoots, it can waste spend.

## 13. Revision cheat sheet

| If you see… | Try… | Because… |
|---|---|---|
| staging buckets growing forever | lifecycle + prefixes/tags | prevents re-accumulation |
| reports reading TBs | Z-order + skipping + file compaction | cuts bytes scanned and shuffles |
| low CPU/mem utilization | right-size driver/workers | pay only for needed capacity |
| long cluster startup delays | reuse clusters + batching | amortize startup tax |
| idle Trino workers | faster downscale | reduce idle spend |

## 14. Self-test questions

1) Why does Z-order help queries with `merchant_id` predicates?  
<details><summary>Answer</summary>It clusters merchant rows into fewer files, making file-level min/max stats tighter so the engine can skip most files quickly.</details>

2) Why can’t you just partition by `merchant_id`?  
<details><summary>Answer</summary>It’s high-cardinality, which can create too many partitions/small files and high write/metadata overhead.</details>

3) How does “read less data” reduce compute cost?  
<details><summary>Answer</summary>Fewer rows/files means fewer tasks, less decoding, smaller shuffles, less spill, and shorter runtimes, which reduces billed compute.</details>

4) What’s the main risk of static EBS sizing?  
<details><summary>Answer</summary>If workload spill exceeds disk capacity, jobs can fail with disk-full errors; you need monitoring and safety margins.</details>

5) What guardrail prevents raw queries from scanning the entire lake?  
<details><summary>Answer</summary>Require partition predicates (e.g., `created_date`) at query submission time via linting/policy enforcement.</details>

6) What’s the tradeoff of cluster reuse?  
<details><summary>Answer</summary>Lower startup overhead vs reduced isolation and potential noisy-neighbor effects; requires fair scheduling and failure containment.</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Intro | Focus on cost savings for data platform | 📰 plain English; TL;DR |
| Headline result | Reduced expenses by ~$2M/year | 📰 plain English; TL;DR |
| Architecture | OLTP→CDC→Kafka→Spark→S3 Parquet/Delta; Trino for analytics | 📰 plain English; §3 diagram |
| Merchant reporting | Dashboard downloads; ~10k reports/day; reads can be TBs | 📰 plain English; §2; §6 |
| Cost concern chart | AWS+DBU costs rising Aug–Dec 2022 | 📰 plain English; §2 |
| Goal | Reduce cost without affecting SLA/availability | 📰 plain English; §2 |
| Identification framing | Problem identification first; storage + compute focus | 📰 plain English |
| Storage: S3 bloat | Staging/dev data left forever; stakeholder check | 📰 plain English; §5 lifecycle |
| Storage: locality | No localization by merchant_id; heavy reads/shuffles | 📰 plain English; §5 locality |
| Storage: EBS autoscaling | Autoscaling local storage over-provisions; 3×100GB example | 📰 plain English; §5 EBS |
| Compute: underutilization | Ganglia shows clusters bigger than needed | 📰 plain English; §5 right-size |
| Cluster startup overhead | New job cluster per report: negotiation + init scripts | 📰 plain English; §5 reuse |
| Workload inefficiency | Missing partition filters; nested queries | 📰 plain English; §5 query hygiene |
| 4Rs framing | Reduce/Remove/Replace/Reuse approach | 📰 plain English; §7 |
| Cleanup activity | Categorized stale data; 300–400GB cleaned | 📰 plain English; §5 lifecycle |
| Lifecycle + process | LC policies, prefixes/tags, logs LC | 📰 plain English; §5 lifecycle |
| Reported LC savings | ~2PB savings from LC + deletions | 📰 plain English; TL;DR |
| Z-order choice | merchant_id partition too costly; Z-order used | 📰 plain English; §5 Z-order |
| Data skipping explanation | min/max for up to 32 fields; skipping | 📰 plain English; §5 Z-order |
| Z-order benefits | ~20% faster report time; ~25% lower cost; fewer S3 API ops | 📰 plain English; §6 |
| EBS fix | Disable autoscaling local storage; static EBS | 📰 plain English; §5 EBS |
| Trino savings | Multi-arch + Graviton + downscale; >60% infra savings | 📰 plain English; §5 Trino |
| Driver reduction | r5a.4xlarge → r5a.2xlarge | 📰 plain English; §5 right-size |
| Instance replacement | memory-optimized → compute-optimized for transforms | 📰 plain English; §5 replace |
| Cluster reuse numbers | 5 reports per cluster; 60% wait-time reduction | 📰 plain English; §5 reuse |
| Raw query improvements | Partition filters, remove nested queries, common code | 📰 plain English; §5 query hygiene |
| Conclusion | Long journey, learnings, ongoing optimization | 📰 plain English; §9 |

## References

- Razorpay Engineering: [Reducing Data Platform Cost by $2M](https://engineering.razorpay.com/reducing-data-platform-cost-by-2m-d8f82285c4ae)
- Databricks Docs: [What is Delta Lake in Databricks?](https://docs.databricks.com/delta/optimizations/file-mgmt.html)
- AWS Docs: [Managing the lifecycle of objects (S3 Lifecycle)](https://docs.aws.amazon.com/AmazonS3/latest/userguide/object-lifecycle-mgmt.html)

