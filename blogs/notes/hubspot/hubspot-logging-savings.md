# Saving Millions on Logging (Parts 1–2) — Explained

> **Source:** [Part 1 — Saving Millions on Logging: Finding Relevant Savings](https://hubspot.engineering/blog/savings-logging-part1/) · HubSpot Engineering · Jan 27, 2023; [Part 2 — Saving Millions on Logging: Delivering Savings](https://product.hubspot.com/blog/savings-logging-part2) · HubSpot Engineering · Feb 28, 2023
> **Concept:** 07-observability-and-logging
> **Related sources used:** none
> **Access notes:** The locally cached sources did not include the inline images/charts/“View full screen” figures (e.g., cost breakdown chart, ORC layout figure, logging architecture diagram). I recreated key diagrams as Mermaid and described what the missing figures imply, but I did not add any numbers that were only present in images.
> **Reading time:** ~55 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

### 📰 Part 1 — Finding Relevant Savings (Discovery → Hypothesize → Measure)

📄 From the source: HubSpot’s Backend Performance team focuses on runtime and **cost performance** of backend systems. This series shows a repeatable framework for **finding and delivering** cost savings, using their **application logging storage** as the case study.

📄 From the source (Discovery): Before changing anything, they first needed **cost visibility**: which parts of their stack are expensive, and why.

- 📄 From the source: HubSpot runs backend microservices on **AWS EC2**, but with heavy virtualization:
  - Deployables run via **Singularity** (HubSpot’s custom layer on **Apache Mesos**) on shared EC2 hosts, so “EC2 instance cost = service cost” does not map cleanly.
  - They also run their own database servers on **Kubernetes** rather than using managed cloud databases, further complicating attribution.
- 📄 From the source: To attribute cost, they built an internal library that **intercepts samples of application network calls** and uses them to correlate applications with resource usage (S3, AWS Lambda, internal hosted databases, etc.). With that, they can:
  - Attribute costs to applications and databases.
  - Attribute utilization of database costs back to applications (cost allocation).
- 📄 From the source: They store cost data in **S3**, query it via **AWS Athena**, and explore it via **Redash**.

📄 From the source: When they looked at their daily cost breakdowns (July), **S3** stood out as a major share: **45% to 50% of daily costs**. That made S3 a good “high leverage” target.

📄 From the source: Drilling into S3 by bucket showed a short list of expensive buckets. Here’s the exact bucket share table they used:

| Bucket | % of S3 Costs |
| --- | --- |
| hubspot-live-logs-prod | 20.0 |
| hubspot-hbase-backups | 19.0 |
| hubspot-athena-primary | 5.0 |
| hubspot-dr-hbase-backups-prod | 4.0 |
| hubspot-hollow-prod | 4.0 |
| hubspot-live-logs-qa | 3.0 |
| cdn1.hubspot.com | 3.0 |

📄 From the source: They followed up with the teams owning the big buckets:

- 📄 From the source: **HBase backups** were already being reduced by the HBase Infrastructure team via a version migration and backup consolidation.
- 📄 From the source: **Logging** revealed a much bigger “systems gap”:
  - Logs are first stored as raw **JSON** in S3.
  - An async **compaction job** converts JSON files into compressed **ORC** files.
  - But only **about 30%** of files end up compacted because the Spark compaction job cannot keep up with volume.

📄 From the source: They then measured which log streams dominated raw JSON storage. Their sizing job found:

- 📄 From the source: **Request logs** were about **31 petabytes**.
- 📄 From the source: **Application logs** were about **10 petabytes** (second largest).

📄 From the source (Hypothesize): The obvious hypothesis followed from the discovery:

- 📄 From the source: **We can store all log files as compressed ORC.**

📄 From the source: They favored ORC because:

- 📄 From the source: HubSpot already had tooling for ORC.
- 📄 From the source: ORC is columnar and tends to compress well.
- 📄 From the source: Athena supports ORC and Parquet.
- 📄 From the source: They believed **ORC compresses a bit better than Parquet** (smaller storage, lower cost).

📄 From the source (Measure): They validated both compression benefit and conversion performance:

- 📄 From the source: The same request log data stored as ORC was about **5%** the size of raw JSON (**20x smaller**).
- 📄 From the source: Converting **122 megabytes** of raw logs to **Snappy-compressed ORC** took about the same CPU+IO time as converting to JSON: **a little over one second**.

📄 From the source: Using those measurements, they estimated:

- 📄 From the source: Keeping the current raw JSON logs would have a remaining lifetime cost in the **7 figures**.
- 📄 From the source: Storing those logs as ORC instead would be in the **low 6 figures**.
- 📄 From the source: That implies **7 figures** of estimated savings.

📄 From the source: Part 1 ends with “Next steps”: move from discovery/measurement into **design and execution**, which is what Part 2 covers.

### 📰 Part 2 — Delivering Savings (Design → Execution → Results)

📄 From the source: Part 2 picks up from the same framework and focuses on how they made “store everything as ORC” actually feasible, and then how they quantified outcomes.

📄 From the source (Design): They revisited assumptions and found **two main levers**:

1) **Retention / TTL mismatch**
- 📄 From the source: ORC files were retained for **460 days**, but raw JSON files for **730 days** (almost **60% longer**).
- 📄 From the source: Engineers run about **2,200 log queries a day**, and most are for **recent logs**.
- 📄 From the source: Truly old regressions (e.g., **6+ months**) are rare.
- 📄 From the source: The use cases did not justify keeping raw JSON for nearly 1–2 years.
- 📄 From the source: By reducing JSON retention from 730 to 460, they remove **63% of the days of logs** (raw JSON days deleted earlier).

2) **Increase the fraction of logs stored as ORC**
- 📄 From the source: Their high-level logging system worked like this:
  - Java deployables append logs to disk in JSON.
  - Host processes rotate files and upload to a short-retention staging S3 bucket.
  - An S3 event listener transforms + partitions by date/deployable into the “live-logs JSON” bucket.
  - **LogFetch** (HubSpot internal log search tool) uses Athena to query both “live-logs” and a secondary “compacted ORC” bucket.
  - A Spark worker asynchronously compacts the last **7 days** of JSON into ORC, doing grouping logic to keep partitions within day boundaries and to merge small files into more uniform ORC file sizes.

📄 From the source (Where can we convert?): They evaluated conversion points:

- 📄 From the source: **On hosts / in Java apps** would be ideal (no JSON stage), but was blocked by operational dependency issues:
  - ORC writing pulls in much of the Hadoop dependency ecosystem, painful for Java version management.
  - Forking ORC/Hadoop code would add high maintenance overhead.
- 📄 From the source: **After writing to the JSON live-logs bucket** is what they already did, but Spark compaction couldn’t keep up.
- 📄 From the source: **After staging to S3 (during transform+partition step)** looked promising:
  - Avoids pushing Hadoop deps into every service.
  - Avoids the later aggregation costs after partitioning.
  - They already had configuration/functionality for ORC conversion at this stage, but an earlier assumption had steered them away from it.

📄 From the source (Revisiting the “small files” assumption): The old assumption was:

- 📄 From the source: Searching many small files would be slow for low-throughput services, so they should merge files (compute-heavy) before writing ORC.

📄 From the source: But the reality at scale was worse:

- 📄 From the source: Only **30%** of logs were compacted overall.
- 📄 From the source: Spark ran in round-robin by deployable, so **small apps got compacted**, but **large apps** (highest log volume) got only a small fraction compacted.
- 📄 From the source: That effectively meant the highest-volume services stayed mostly in JSON, losing the major cost and performance benefits.

📄 From the source (Invalidating the assumption with measurements): They benchmarked Athena queries:

- 📄 From the source: A “scan everything” query (non-existent field equality predicates) on **268.55 GB** of JSON took **34.5 seconds**.
- 📄 From the source: The same data as ORC occupied **9.81 GB** and took **3.9 seconds**.
- 📄 From the source: ORC was faster because there was less data to scan and ORC supports **stripe-level indices**.
- 📄 From the source: Comparing a few large ORC files vs thousands of ORC files:
  - The merged ORC files were slightly better.
  - But overall volume was low enough that both returned quickly, so “many files” did not meaningfully harm user experience in that low-volume case.

📄 From the source (What about existing log files?): Even if new data is converted earlier, there’s still the backlog:

- 📄 From the source: They asked whether they could backfill **roughly 31PB** (request logs) plus **10PB** (service logs) from JSON to ORC to save cost over the remaining **460 days** of retention.

📄 From the source (Current Spark compaction performance): They measured the existing compaction job:

- 📄 From the source: It converted **about 28–42 TB/day** over the trailing 7 days of request data.
- 📄 From the source: With an average of **35 TB/day**, they estimated **907 days** to convert **31 PB**.
- 📄 From the source: Spark’s grouping/reduce costs caused inefficiency and nonlinear scaling:
  - 📄 From the source: **6.4GB** of JSON took **3.3 minutes** to shuffle, plus **6.3 minutes** to write to both HDFS and the ORC bucket.
  - 📄 From the source: A **10.8 MB** dataset took **42 seconds** for shuffle+write.

📄 From the source (Streaming solution): They replaced “big Spark compaction” with a streaming Java application:

- 📄 From the source: Their earlier conversion benchmark was ~**1 second** to write **122MB** of raw log data to JSON or ORC.
- 📄 From the source: They rewrote the pipeline to reduce parsing overhead:
  - Old pipeline: Parse JSON into **gson** datatype → re-parse for lower-cased keys → convert to ORC.
  - New pipeline: Use **Jackson** and implement a **Jackson → ORC writer**, eliminating the second parsing/lower-casing phase.
- 📄 From the source: They made it memory-safe and fast by streaming:
  - Read JSON from S3 input stream in batches into the ORC writer.
  - Implement an S3 ORC writer using **multipart S3 uploads** to flush batches, then complete the multipart upload at end-of-file.
- 📄 From the source: Throughput result: one instance with **14 CPUs** and **7GB heap** could convert **20GB/minute**.
- 📄 From the source: With ~**140TB/day** of logs, roughly **5 instances** could keep up with daily volume.
- 📄 From the source: Because the app is self-contained, they could horizontally scale to process the backlog.

📄 From the source (Execution): They executed three major actions:

- 📄 From the source: Change JSON TTL (done quickly in AWS S3 UI).
- 📄 From the source: Run the backfill:
  - They used a newer custom event logging pipeline to log backfill metadata (schema per file, sizes, remaining costs).
  - They used Athena to aggregate accurate backfill metrics.
  - Scaling to **140 instances**, they converted **34.7 PB** of JSON logs into **1.47 PB** of compressed ORC logs (**4.24% compression rate**).
  - Total runtime: **8 days 8 hours and 22 minutes**.
- 📄 From the source: Flip config so staged request logs are converted to ORC instead of JSON, skipping writes to the live-logs JSON bucket.

📄 From the source (Results): They quantified impact in two ways:

**One-Time Backfill: Cost Breakdown**
📄 From the source: Net Savings: **7 figures (12.8% above estimate)**
- 📄 From the source: Savings from TTL reduction: **6 figures**
- 📄 From the source: Savings from ORC conversion: **7 figures**
- 📄 From the source: Infrequent Access Costs: **5% of total savings**
- 📄 From the source: S3 API Calls Costs: **0.13% of total savings**

📄 From the source: They explain the “why” behind those numbers:

- The remaining cost of **34.7PB** of JSON logs until TTL deletion was **7 figures** more than the remaining cost of the converted ORC logs.
- TTL change from **730 to 460** days saved a “modest **6 figures**” because compaction rates had previously reduced how much JSON existed in that range.
- The biggest one-time cost was reading from the **Infrequent Access** storage class (about **5%** of total savings).
- S3 API request costs were tiny (**0.13%**).
- Server resource costs were negligible during the backfill.

**Yearly Projected Savings: Cost Breakdown**

- 📄 From the source: Average monthly JSON logs cost reduced by **55.7%** (including other log types not in the project).
- 📄 From the source: ORC bucket cost grew **3.2x**, but was only **6.4%** of prior JSON log costs.
- 📄 From the source: Trending bucket costs before/after yields **7 figures** in yearly savings.

📄 From the source: They also got a big UX win: one engineer reported LogFetch now being “BLAZING FAST”, where queries used to take “**30 minutes or more per day of logs queried**” and now a query completed in “**36 SECONDS**”.

📄 From the source: They close by generalizing the framework for cost-savings projects:

1. Discovery - What drives costs?
2. Hypothesize - Revisit assumptions and come up with a high level idea for cost-saving
3. Measure - Do preliminary analysis to estimate value of the idea
4. Design - Flesh out the details, scope, and feasibility of the project
5. Execution - Perform relevant releases, backfills, migrations, and deployments
6. Assess - Quantify the impact of the changes in the cost data

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
| --- | --- |
| Cost of Goods Sold (COGS) | The business accounting bucket for costs to run the product; in SaaS, a lot of it is cloud infrastructure and storage. |
| Backend Performance team | HubSpot team described as responsible for runtime and cost performance of backend software. |
| AWS (Amazon Web Services) | HubSpot’s cloud provider in this story, especially for EC2 and S3 billing/usage data. |
| EC2 host | A virtual machine instance type; here it’s the shared compute substrate where many deployables run together. |
| Apache Mesos | Cluster manager used as the foundation for HubSpot’s custom deployable runtime layer. |
| Singularity | HubSpot’s custom Mesos layer for deploying microservices onto shared EC2 hosts; makes per-service cost attribution harder. |
| Kubernetes | Used by HubSpot to run their own database servers rather than managed cloud databases. |
| Cost attribution | Mapping shared cloud costs (like EC2/S3/database infra) to owning apps/teams based on measured usage. |
| Network-call interception (sampling) | HubSpot’s internal technique: sampling application network calls to infer which AWS/internal resources each app uses. |
| S3 (Simple Storage Service) | AWS object storage used for both cost data and large-scale log storage in this series. |
| S3 bucket | A top-level S3 namespace; HubSpot uses per-purpose buckets like `hubspot-live-logs-prod`. |
| S3 lifecycle / TTL | Bucket rules that delete or transition objects after a set number of days; here, JSON retention moved from 730 to 460 days. |
| S3 storage class (Infrequent Access) | Cheaper storage tier with higher access costs; reading backfill inputs from IA created a one-time cost (~5% of savings). |
| S3 request costs (Get/Multipart Upload/Delete) | Per-request charges for S3 operations; in this project they were tiny (0.13% of savings). |
| Athena | AWS query engine (Presto/Trino-like) that scans data stored in S3; LogFetch uses it to query logs. |
| Redash | Third-party dashboard/query UI HubSpot uses to explore costs (and potentially other analytics). |
| Log streams | Different categories of logs: request logs, application logs, load balancer logs, database logs, etc. |
| Request logs | The largest log category in raw JSON in this story (~31 petabytes). |
| Application logs | Second-largest raw log category (~10 petabytes) in Part 1’s sizing results. |
| JSON (newline-delimited logs) | Row-oriented text format; easy to write, but large to store and expensive to scan at scale. |
| ORC (Optimized Row Columnar) | Columnar file format with compression + indexing; smaller on disk and faster to query in Athena for many workloads. |
| Columnar storage | Stores values column-by-column; enables better compression and skipping irrelevant columns during scans. |
| Parquet | Another columnar format supported by Athena; the source claims ORC compresses “a bit better” for them. |
| Snappy compression | Fast compression codec used for ORC in this project; chosen to reduce size with low CPU overhead. |
| Compaction job | Background process that merges many small files and/or converts from one format to another; here JSON → ORC conversion plus merging to uniform file sizes. |
| Spark | Distributed compute framework used for the original compaction job; shuffles and grouping/reduce were key costs. |
| Shuffle | Spark’s network+disk data movement step for grouping/sorting; expensive and a major bottleneck in their compaction job. |
| HDFS | Distributed filesystem used as part of their Spark pipeline’s write path (they wrote to HDFS and S3). |
| Staging bucket | Short-retention S3 bucket where rotated host log files land before being transformed/partitioned for search. |
| S3 event listener | Component that reacts to new objects in the staging bucket to transform and repartition logs into “live-logs”. |
| Partitioning by date and deployable | Organizing S3 object paths so Athena queries can select a subset efficiently (e.g., `day=.../deployable=...`). |
| Deployable | HubSpot term for a deployed service/application artifact that produces logs. |
| LogFetch | HubSpot internal log search tool built on top of Athena and the S3-backed JSON/ORC log buckets. |
| ORC stripe | A chunk inside an ORC file with statistics and indexes; enables skipping data (“stripe-level indices” in the blog). |
| Round-robin by deployable | The compaction scheduler approach that unintentionally compacted small apps more than large ones when capacity was limited. |
| Gson | Java JSON library used in their older pipeline; they removed a second parsing pass by switching approach. |
| Jackson | Java JSON library they used for the streaming conversion (preferred and more common at HubSpot per the author). |
| Streaming conversion app | A single-process Java application that reads JSON from S3, writes ORC to S3 incrementally, and scales horizontally. |
| Heap space | JVM memory for objects; they report 7GB heap for an instance converting 20GB/min. |
| Multipart S3 upload | Upload protocol where you upload a large object in parts; lets a streaming writer flush data incrementally. |

## TL;DR (5 bullets max)

- **HubSpot found “millions” in savings by treating logs as a storage + query system, not just text files: cut JSON retention from 730 to 460 days and moved high-volume logs from JSON to Snappy-compressed ORC.**
- **Cost attribution was the unlock: S3 was 45%–50% of daily costs, and the `hubspot-live-logs-prod` bucket alone was 20.0% of S3 spend.**
- **The original Spark compaction couldn’t keep up (only ~30% compacted), so high-volume services stayed mostly in expensive JSON.**
- **A streaming Java backfill (Jackson → ORC + multipart uploads) scaled to 140 workers, converting 34.7 PB JSON → 1.47 PB ORC (4.24%) in 8 days 8:22.**
- **Query latency improved dramatically: one engineer saw LogFetch go from “30 minutes or more per day” to “36 SECONDS”.**

## 1. Prerequisites — concepts you need first

### 1.1 Cost attribution for shared infrastructure

**What it is:** When many services share the same hosts and databases, raw cloud bills (per EC2 instance, per bucket) don’t say which service caused which cost. Cost attribution estimates cost by **measured usage**.

**Why it matters here:** HubSpot could only target the right logging changes after learning **which S3 buckets** were expensive and why.

**How it works (tiny example):** 💭 Suppose EC2 host `i-123` costs $24/day and runs `svcA` and `svcB`. If an internal sampler sees 90% of S3 PUT/GET bytes from `svcA` and 10% from `svcB`, you can allocate ~$21.60/day to `svcA` and ~$2.40/day to `svcB` for the “S3-heavy portion” of the host’s cost. This is imperfect, but it’s actionable for “which knob saves money”.

### 1.2 JSON vs ORC (row vs column) and why columnar compresses better

**What it is:** JSON logs are typically “row-oriented” text: every record repeats field names and stores strings verbatim. ORC is “columnar”: it stores columns together and adds indexes/statistics.

**Why it matters here:** HubSpot’s core hypothesis was: “store logs as ORC” because it shrinks size (storage cost) and speeds up scans (query cost and latency).

**How it works (tiny example):** Consider 3 log rows (simplified):

```text
{"ts":"2023-02-01T00:00:01Z","status":200,"path":"/api/a"}
{"ts":"2023-02-01T00:00:02Z","status":500,"path":"/api/b"}
{"ts":"2023-02-01T00:00:03Z","status":200,"path":"/api/a"}
```

- JSON repeats keys (`"ts"`, `"status"`, `"path"`) on every row.
- Columnar storage conceptually stores:
  - `ts` column: `["...01","...02","...03"]`
  - `status` column: `[200,500,200]`
  - `path` column: `["/api/a","/api/b","/api/a"]`

Now compression can exploit repetition in each column (e.g., `path` repeats), and queries that only need `status` can avoid reading `path` entirely.

### 1.3 Snappy compression (why “fast” matters for logs)

**What it is:** Snappy is a compression codec designed for speed (lower CPU), often used when you want good compression without slowing ingestion too much.

**Why it matters here:** HubSpot’s conversion benchmarks showed JSON → Snappy-ORC took ~the same CPU+IO time as JSON, while shrinking size to ~5%.

**How it works (tiny example):** 💭 If your converter can write 122MB to ORC in ~1 second, that’s ~122MB/s per worker. A slower codec might reduce size a bit more but cut throughput enough that backlog grows.

### 1.4 Compaction jobs (merging and converting at scale)

**What it is:** A compaction job takes many small files and produces fewer, larger files (often also changing format), to reduce overhead and improve query efficiency.

**Why it matters here:** HubSpot’s original Spark compaction only kept up with ~30% of logs. That gap created both cost and performance problems.

**How it works (tiny example):** 💭 If a service emits 10,000 small JSON files/day, a compactor might merge them into 100 ORC files/day, each partitioned by day and deployable, so Athena can scan fewer objects with better compression.

### 1.5 S3 lifecycle (TTL) vs “what engineers actually need”

**What it is:** TTL (time-to-live) rules delete or transition objects after N days.

**Why it matters here:** HubSpot discovered raw JSON lived **730 days** while ORC lived **460 days**, despite most queries being for recent data. Aligning TTL to actual use removed **63% of the days of logs** in JSON.

**How it works (tiny example):** 💭 If you keep 730 days and change to 460 days, you delete 270 days sooner. The blog reports this as removing 63% of the days of logs (their context is “raw JSON logs data” and the mismatch across formats), which is the actionable observation: a big chunk of cost can be a stale TTL setting.

### 1.6 Why Athena scan cost and latency are tied to bytes read

**What it is:** Athena queries read data from S3; for scan-heavy queries, less data on disk often means fewer bytes to read and decode, so both cost and latency drop.

**Why it matters here:** Their benchmark: **268.55 GB** JSON scan took **34.5 s**, while **9.81 GB** ORC took **3.9 s** for the same logical query.

**How it works (tiny example):** 💭 If your query must check every row (no selective predicate), runtime roughly scales with “bytes read + decode work”. Shrinking data 20–30× can plausibly shrink runtime by ~10× even before considering ORC’s indexing and skipping.

## 2. The problem

- **Context (business)**: 📄 From the source: HubSpot cares about Cost of Goods Sold (COGS), and a lot of cost is tied to backend infrastructure efficiency.
- **Context (technical)**: 📄 From the source: Their logs are stored in S3, queried with Athena, and searched via an internal tool (LogFetch).
- **Non-functional requirements**:
  - **Keep log search usable** (performance and UX for engineers).
  - **Preserve enough retention** for debugging/regression hunting.
  - **Don’t destabilize the ecosystem** (avoid forcing Hadoop/ORC deps into every Java service).
  - **Make compaction/conversion keep up with volume** (or backlogs will dominate).
- **What was broken**:
  - 📄 From the source: S3 was 45%–50% of daily costs, and log storage buckets were among the biggest contributors.
  - 📄 From the source: Logs were first written as JSON, and Spark compacted some of them to ORC — but only ~30% compacted.
  - 📄 From the source: Because compaction was capacity-limited and scheduled round-robin, high-volume services were least likely to get compacted, so they stayed in expensive JSON (worst case).
- **Why a new design was necessary**:
  - The savings were large (7 figures in estimates and results).
  - The current design could not “naturally grow into” the desired state; it structurally favored the wrong services for compaction.

## 3. The solution at a glance

```mermaid
flowchart LR
  A["Java deployables write JSON logs to local disk"] --> B["Host log rotator uploads rotated files"]
  B --> C["S3 staging bucket, short retention"]
  C --> D["S3 event listener transforms, partitions by day and deployable"]
  D -->|Before| E["S3 live-logs JSON bucket, long retention"]
  D -->|After| F["S3 live-logs ORC bucket (Snappy), long retention"]
  E --> G["Spark compaction job, last 7 days"]
  G --> H["S3 compacted ORC bucket"]
  F --> I["LogFetch queries via Athena"]
  H --> I
  E --> I
```

📄 From the source: HubSpot combined two changes: (1) fix retention mismatch (JSON 730 → 460 days), and (2) move ORC conversion **earlier** (after staging) using a faster streaming converter + large backfill, so high-volume logs are stored as compressed ORC instead of JSON.

## 4. How it works — step by step

We’ll use one running example: request logs from a high-traffic deployable called `orders-api`.

### 4.1 Data flow (new steady-state)

1) `orders-api` writes request logs as JSON to local disk on a shared EC2 host (via Singularity/Mesos scheduling).
2) A host process rotates the file (e.g., hourly), and uploads the rotated file to the S3 **staging bucket** (short TTL).
3) An **S3 event listener** is notified of the new object and performs light transformations (including consistent field-key shaping) and partitions data by:
   - day (date)
   - deployable (`orders-api`)
4) **Instead of writing JSON into the long-retention “live-logs JSON” bucket**, the pipeline converts the object stream to **Snappy-compressed ORC** and writes it to the ORC bucket using **multipart upload**.
5) Engineers use **LogFetch**, which issues **Athena** queries over the ORC partitions for `orders-api`.

### 4.2 The backfill (one-time)

1) Enumerate existing JSON log objects to convert (the blog reports converting 34.7 PB total).
2) For each object:
   - Stream JSON from S3 in batches.
   - Parse with Jackson and serialize rows into ORC.
   - Flush ORC bytes via multipart upload.
3) Scale horizontally: run many identical workers (the blog reports 140 instances).
4) Track conversion metadata (schema, sizes, remaining costs) via a custom event logging pipeline.
5) Aggregate metrics with Athena to quantify compression and cost outcomes.

```mermaid
sequenceDiagram
  participant App as orders-api
  participant Host as Host rotator
  participant Staging as S3 staging bucket
  participant Listener as S3 event listener
  participant Conv as Streaming ORC converter
  participant Orc as S3 ORC bucket
  participant Athena as Athena
  participant Fetch as LogFetch

  App->>Host: Append JSON log lines to local file
  Host->>Staging: Upload rotated log file
  Staging->>Listener: Emit object-created event
  Listener->>Conv: Start transform and convert job
  Conv->>Staging: Read JSON stream in batches
  Conv->>Orc: Multipart upload ORC parts
  Conv->>Orc: Complete multipart upload
  Fetch->>Athena: Submit query for orders-api, day range
  Athena->>Orc: Scan relevant ORC partitions
  Athena->>Fetch: Return results
```

## 5. Deep dive — internals

### 5.1 Cost discovery and cost attribution at HubSpot

In simple terms: HubSpot couldn’t optimize logging cost until they could reliably answer, “which systems and buckets cost the most, and who owns them?”

📄 From the source: Their environment makes attribution hard because EC2 hosts run multiple deployables (Singularity on Mesos), and databases are self-hosted on Kubernetes. So they built an internal library that samples app network calls to correlate apps with usage of S3, Lambda, internal hosted databases, and more.

**What runs where (mental model):**

- Deployables run on shared hosts (many-to-one).
- The attribution library runs alongside apps (or in shared infra) to observe resource usage signals.
- Costs live in S3 and are queried in Athena/Redash.

**Worked example (what “attribution” can look like):** 💭 If a shared cost bucket (like log storage) is driven mostly by bytes written, one simple attribution slice is “who wrote how many bytes”:

| Observed 1-day write bytes into a bucket | deployable `svcA` | deployable `svcB` |
| --- | --- | --- |
| Bytes written | 900 GB | 100 GB |
| Share of writes | 90% | 10% |
| If the bucket cost that day is $1,000 | $900 attributed | $100 attributed |

🧠 Engineering knowledge: Real attribution often blends multiple signals (GET bytes, request counts, database IO) and uses smoothing, but even a coarse split is enough to identify which systems have the biggest cost leverage.

**Why this matters technically:** “S3 is 45%–50% of daily costs” is only actionable if you can drill down to:

- Which buckets dominate S3 spend (table in Part 1).
- Which functional systems those buckets serve (logs vs backups vs CDN).
- Which teams own those systems (so you can execute changes).

### 5.2 JSON logs vs ORC logs: storage and query mechanics

In simple terms: JSON is easy to write but bulky to store and slow to scan; ORC is harder to produce but much smaller and faster to scan at scale.

📄 From the source: The key measurement was: request log data as ORC was ~**5%** the size of JSON (**20x smaller**). Also, in Athena a scan-heavy query went from **268.55 GB / 34.5 s** (JSON) to **9.81 GB / 3.9 s** (ORC).

🧠 Engineering knowledge: Why ORC can be faster even when predicates don’t filter much:

- Columnar layout means fewer bytes read for a given query shape.
- ORC stripes store min/max and other stats per stripe.
- Some engines can skip stripes that cannot match predicate ranges, and can avoid reading unused columns.

**Worked micro-example (stripe skipping intuition):** 💭 Suppose an ORC file has stripes with `status` min/max:

| Stripe | status_min | status_max |
| --- | --- | --- |
| 1 | 200 | 299 |
| 2 | 200 | 299 |
| 3 | 500 | 599 |

A query `WHERE status = 503` can skip stripes 1 and 2 without scanning their rows at all.

### 5.3 The compaction job bottleneck (and the “30% compacted” trap)

In simple terms: Spark compaction did expensive grouping/shuffling and could not keep up, so the system preferentially compacted small apps and left the big expensive ones mostly uncompressed.

📄 From the source: Only ~**30%** of files ended up compacted. In Part 2, they explain why this matters:

- Compaction runs round-robin by deployable.
- When capacity is limited, small deployables get close to 100% compacted.
- Large deployables get a small fraction compacted.
- That is exactly backwards for cost and query performance because high-volume deployables dominate bytes and scan times.

📄 From the source: Spark’s job structure also had expensive shuffle+reduce work:

- **6.4GB** input: **3.3 minutes** shuffle + **6.3 minutes** write.
- **10.8MB** input: **42 seconds** shuffle+write (nonlinear behavior).

**Worked example (why round-robin + limited capacity hurts the biggest services):** 💭 Imagine daily compaction capacity only covers ~30% of total bytes (matching the blog’s “~30% compacted” observation).

| Deployable | Daily JSON volume | Round-robin “fairness” by deployable | Approx % of bytes compacted |
| --- | --- | --- | --- |
| `tiny-svc` | 10 GB/day | Often fully processed | ~100% |
| `big-svc` | 1,000 GB/day | Gets similar turns, each only covers a slice | ~3% |

🧠 Engineering knowledge: This is “wrong fairness” — fair by deployable is unfair by bytes. If cost and query pain are driven by bytes, the scheduler should prioritize by bytes (or at least by the heaviest partitions).

🧠 Engineering knowledge: Why small inputs can be slow in Spark:

- Fixed overhead per job stage (task scheduling, serialization, JVM warmup).
- Shuffle setup and metadata overhead doesn’t shrink proportionally with input size.

### 5.4 “Convert earlier” design: after staging, before long-retention buckets

In simple terms: They moved the ORC conversion to a point in the pipeline where it avoided ecosystem-wide Java dependency pain and avoided Spark’s expensive post-partition merging.

📄 From the source: They considered three conversion points:

- On hosts (ideal, but Hadoop deps and version conflicts).
- After writing JSON to the live-logs bucket (already exists, but too slow).
- After staging to S3 (transform+partition step) — the chosen path.

**Decision matrix (the three conversion points):**

| Convert where? | What you gain | What you pay | Why HubSpot rejected/accepted (per source) |
| --- | --- | --- | --- |
| In each Java deployable (on host) | No long-lived JSON stage, conversion cost amortized across fleet | Hadoop/ORC dependency complexity everywhere | 📄 Too painful for version/dependency management |
| After writing to long-retention JSON (Spark compaction) | Central conversion without touching app deps | Shuffle and grouping overhead, can’t keep up | 📄 Only ~30% compacted, big services stayed in JSON |
| After staging during transform+partition | Central conversion without Spark shuffle | Need a fast converter service | 📄 Already possible via config, and measurements invalidated the small-files fear |

🧠 Engineering knowledge: A useful rule of thumb:

- Convert as early as you can **without** exploding operational coupling.
- If a conversion requires heavy dependencies (Hadoop ecosystem), centralize it into a bounded number of services rather than every deployable.

### 5.5 Streaming JSON → ORC conversion with multipart uploads

In simple terms: They replaced a distributed shuffle-heavy Spark pipeline with many copies of a single-process streaming converter that reads from S3 and writes ORC back to S3 efficiently.

📄 From the source: Their converter design includes:

- Jackson → ORC writer (removes a second JSON parsing pass).
- Batch streaming from S3 input stream (bounded memory).
- Multipart uploads (flush partial output, then finalize).

📄 From the source: Throughput and sizing:

- 1 instance: **14 CPUs**, **7GB heap**, **20GB/min** conversion.
- Daily log volume: **140TB/day**, so ~**5 instances** keep up.
- Backfill execution: **140 instances** converted **34.7PB → 1.47PB** at **4.24%** in **8 days 8 hours and 22 minutes**.

**Streaming converter sketch (single worker):**

```text
S3 JSON object (input)
  -> stream read in batches
  -> Jackson parse
  -> ORC writer (Snappy)
  -> multipart upload parts
  -> complete multipart upload
S3 ORC object (output)
```

**Minimal pseudocode (what “bounded memory streaming” means):**

```java
open s3InputStream(jsonKey);
open multipartUpload(orcKey);
OrcWriter w = new OrcWriter(snappy=true);

for (JsonBatch batch : readBatches(s3InputStream)) {
  for (JsonRow row : jacksonParse(batch)) w.addRow(row);
  uploadPartIfReady(w.drainOutputBytes());
}

uploadPart(w.finish());
completeMultipartUpload();
```

**Throughput math sanity check (ties to reported numbers):**

- 💭 Per-instance daily capacity at 20GB/min:
  - \(20 \text{ GB/min} \times 60 \times 24 = 28{,}800 \text{ GB/day} = 28.8 \text{ TB/day}\)
- 💭 5 instances:
  - \(5 \times 28.8 \approx 144 \text{ TB/day}\), matching the blog’s “~140TB/day”.
- 💭 140 instances:
  - \(140 \times 28.8 = 4{,}032 \text{ TB/day} \approx 4.032 \text{ PB/day}\)
  - \(34.7 \text{ PB} / 4.032 \approx 8.6 \text{ days}\), consistent with “8 days 8 hours and 22 minutes”.

### 5.6 Measuring outcomes: one-time remaining-lifetime vs yearly projected savings

In simple terms: They reported savings in two ways because “one-time lifetime savings” is hard to translate into standard planning horizons.

📄 From the source: One-time (remaining lifetime of files converted):

- Net Savings: **7 figures (12.8% above estimate)**
- Savings from TTL reduction: **6 figures**
- Savings from ORC conversion: **7 figures**
- Infrequent Access Costs: **5% of total savings**
- S3 API Calls Costs: **0.13% of total savings**

📄 From the source: Yearly projection:

- JSON bucket monthly cost reduced **55.7%**.
- ORC bucket cost grew **3.2x**.
- ORC bucket cost became **6.4%** of prior JSON cost.
- Trend implies **7 figures** of yearly savings.

**One-time vs yearly: what each reported metric represents:**

| Metric view | What it’s answering | Exact values reported in the blog |
| --- | --- | --- |
| One-time remaining lifetime of converted objects | “Was the backfill worth doing, given objects age out gradually?” | Net Savings: **7 figures (12.8% above estimate)**, IA: **5%**, S3 API: **0.13%** |
| Ongoing monthly run-rate for planning | “What does ongoing spend look like after the change?” | JSON monthly: **-55.7%**, ORC: **3.2x** but **6.4%** of prior JSON |

🧠 Engineering knowledge: Why both are useful:

- Remaining-lifetime savings tells you “was the backfill worth doing now?”
- Yearly projected savings tells finance “what does next year look like?”

## 6. Scaling & performance math

### 6.1 If Spark compaction can’t keep up, backlog dominates cost

📄 From the source: Spark could do **28–42 TB/day**; at **35 TB/day average**, they estimated **907 days** to convert **31 PB**. That’s almost 2.5 years, longer than the retention window they care about (460 days for ORC), which implies Spark compaction cannot “catch up” once behind.

**Bottleneck:** 🧠 Engineering knowledge: shuffle-heavy grouping and writing to multiple sinks (HDFS + S3) burns IO and cluster resources; compaction becomes a permanent treadmill.

### 6.2 Streaming converter capacity planning

📄 From the source: 1 converter does **20GB/min** with **14 CPUs** and **7GB heap**.

- 💭 For day-to-day steady state at **140TB/day**, you need:
  - \(140 / 28.8 \approx 4.9\) instances → “roughly 5 instances” (matches the blog).
- 💭 For faster backfill, scale horizontally; they used **140 instances**.

**Key insight:** If the converter is stateless and bounded-memory, scaling is mostly a question of:

- S3 throughput limits and request rates
- network bandwidth from workers to S3
- Athena partition conventions staying consistent (so queries keep working)

### 6.3 Compression ratio vs cost

📄 From the source: Backfill achieved **4.24% compression** (34.7 PB → 1.47 PB).

🧠 Engineering knowledge: Cost impact comes from multiple coupled terms:

- Storage \( \propto \) bytes stored × days retained × storage-class price
- Query cost/latency \( \propto \) bytes scanned and decoded (for scan-heavy shapes)
- One-time backfill cost includes reads (IA access) + writes (multipart uploads) + request costs

HubSpot’s reported outcome aligns with those levers: storage shrank massively, scan latency dropped, and request costs were negligible.

## 7. Design decisions & alternatives

| Decision | What HubSpot did | Why (from source + engineering rationale) | Alternatives | When an alternative wins |
| --- | --- | --- | --- | --- |
| Keep a JSON bucket long-term | Reduced JSON retention and largely stopped writing new JSON for request logs | 📄 JSON was expensive and only ~30% compacted; ORC was smaller and faster | Keep JSON forever, or keep JSON as the primary | If your query engine or tooling can’t use columnar formats, or if ingestion format conversion is too risky |
| Choose ORC format | Used Snappy-compressed ORC, Athena-supported | 📄 ORC compresses well and is fast for their Athena use cases | Parquet; JSON+gzip; Avro | Parquet may integrate better with some engines; gzip can be smaller but slower; Avro is row-based but compact and schema-driven |
| Convert after staging | Converted during transform+partition phase | 📄 Avoids Hadoop deps in every app and avoids Spark’s expensive post-partition compaction | Convert in apps; convert later via Spark | In-app conversion wins if you can manage deps and want to distribute work; later conversion wins if you need late-binding schema evolution or merging semantics |
| Backfill existing logs | Ran a scaled streaming backfill (140 workers) | 📄 Captures immediate remaining-lifetime savings and UX wins | Only apply changes going forward | If backfill cost and risk outweigh remaining savings, or if retention window is short |
| Adjust TTL | JSON 730 → 460 days | 📄 Use cases didn’t need 1–2 years; TTL mismatch was accidental | Keep TTL as-is; transition to colder storage | Cold storage can be cheaper if old data is rarely queried but must be retained |

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
| --- | --- | --- | --- | --- |
| Cost attribution is wrong (misallocated buckets) | Sudden shifts in per-team spend; inconsistencies between usage metrics and bills | You optimize the wrong thing, savings don’t materialize | Reconcile with AWS CUR, sampling audits, spot checks by team | Build attribution tests, validate on known workloads, review changes regularly |
| S3 lifecycle misconfiguration | Unexpected deletions or retention drift | Data loss or unexpected cost | Restore from backups if available; revert lifecycle rules | Treat lifecycle as code, review/approval, alarms on unexpected delete volume |
| Event listener backlog | Increased lag between staging upload and searchable availability | Log search missing latest data | Scale listener, increase concurrency, reprocess events | Dead-letter queues, idempotent processing, metrics on lag |
| Streaming converter OOM / crashes | JVM OOM logs; failed jobs | Partial conversions, missing ORC objects | Restart worker, resume from checkpoints, re-run failed partitions | Batch sizes bounded, backpressure, memory profiling, per-object retries |
| Multipart upload left incomplete | S3 lists many in-progress multipart uploads | Storage clutter and possible cost | Abort incomplete uploads, retry conversion | Timeouts and cleanup, periodic “abort old multipart uploads” job |
| Schema drift breaks ORC writing | Conversion errors or Athena query failures | Missing data in ORC, broken searches | Roll forward with schema handling, temporarily fall back to JSON path | Schema versioning, tolerant parsers, canary conversions |
| ORC corruption / bad partitions | Athena errors, mismatched row counts | Wrong query results | Reconvert from source JSON if retained; quarantine partitions | End-to-end validation, checksums, row-count sampling |
| Backfill overloads S3/Athena | Elevated 5xx, throttling, query slowdowns | Slows other workloads | Throttle workers, schedule windows | Rate limits, staged rollout, monitor S3 request rates and errors |

## 9. Critical evaluation

- **Strengths**
  - 📄 Clear, repeatable framework (Discovery → Hypothesize → Measure → Design → Execution → Assess).
  - 📄 Numbers-driven decisions: compression ratio, conversion throughput, query benchmarks, and cost breakdown.
  - 🧠 The “revisit assumptions” step is powerful: they invalidated the small-files premise with actual measurements.
  - 🧠 Streaming conversion is operationally simpler than Spark in many orgs (fewer moving parts, easier horizontal scaling).
- **Weaknesses / hidden assumptions**
  - 💭 ORC schema management becomes critical as logs evolve; the post doesn’t detail long-term schema evolution practices.
  - 💭 Central conversion pipeline can become a shared dependency; failure modes could affect log availability.
  - 💭 The cost attribution library is a foundational dependency; if attribution drifts, prioritization quality degrades.
- **Improvements to consider**
  - 🧠 Treat lifecycle rules and pipeline configs as code with CI checks.
  - 🧠 Add continuous validation that ORC and JSON (if dual-written) stay consistent during transitions.
  - 🧠 If some long-tail log types are rarely queried, consider auto-tiering to colder storage with explicit rehydration workflows.

## 10. Interview angle (Staff / Principal)

### 10.1 How to present this design in an interview

Describe it as a “cost + observability systems redesign”:

- Start with the **business lever** (COGS, S3 being 45%–50% of daily costs).
- Explain the **system constraint** (shared hosts, hard attribution).
- Walk through the **structured method** and show why the measurements justified the change.
- Emphasize the **architecture shift**: moving conversion earlier and replacing Spark compaction with a streaming scalable converter.
- Close with **quantified outcomes** (compression, runtime, query improvement, cost breakdown).

### 10.2 Follow-up questions (with model answers)

**Q1: Why does ORC help both cost and performance?**  
<details><summary>Answer</summary>
📄 From the source: ORC reduced size to ~5% of JSON (20x smaller) and reduced scan time from 34.5s on 268.55GB JSON to 3.9s on 9.81GB ORC. 🧠 Columnar formats compress better and allow skipping/reading fewer bytes, which reduces both storage costs and scan-heavy query time.
</details>

**Q2: Why didn’t “just scale Spark compaction” solve it?**  
<details><summary>Answer</summary>
📄 From the source: Spark compaction did expensive grouping/shuffles and only compacted ~30% of logs. It would take 907 days to backfill 31PB at their observed throughput. 🧠 Even if you add cluster resources, shuffle-heavy jobs can have poor cost efficiency and operational complexity compared to a streaming approach.
</details>

**Q3: What’s the key risk when converting JSON logs to ORC?**  
<details><summary>Answer</summary>
🧠 Schema drift. Logs evolve (new fields, type changes). ORC expects consistent schemas; without a strategy (versioning, tolerant parsing, late-binding), you can break conversion or query correctness.
</details>

**Q4: How would you verify correctness during backfill?**  
<details><summary>Answer</summary>
🧠 Do row-count sampling by partition, compute checksums on stable projections (like `(ts, requestId)`), and run Athena queries comparing aggregates (counts by status/path) between JSON and ORC for sampled days/deployables. Use idempotent conversion so retries don’t create duplicates.
</details>

**Q5: Why did reducing TTL matter even after moving to ORC?**  
<details><summary>Answer</summary>
📄 From the source: JSON TTL was 730 days vs ORC 460 days. Most queries are for recent logs (2,200 queries/day), and 6+ month regressions are rare. Aligning TTL removed 63% of the days of raw JSON logs and produced 6-figure savings even before format conversion benefits.
</details>

**Q6: When would you *not* do a backfill?**  
<details><summary>Answer</summary>
🧠 If remaining retention is short, if conversion risks correctness, if S3 read costs (especially from colder classes) are too high, or if the organization can’t operationally support the conversion pipeline. Then you’d apply changes forward-only and let old data age out.
</details>

### 10.3 Common mistakes candidates make

- Talking about “compression” without explaining **columnar vs row** and why query engines behave differently.
- Ignoring **cost attribution**: assuming you can optimize without measuring where costs come from.
- Suggesting “just use Spark harder” without acknowledging shuffle overhead and nonlinear scaling for small files.
- Missing the operational constraint: pushing Hadoop dependencies into every microservice is usually a non-starter.

## 11. Key insights & reusable patterns

- **Attribute cost before optimizing**: shared infrastructure hides the real owners until you build attribution signals.
- **Retentions rot**: TTL and lifecycle rules drift over time; auditing them can yield “easy wins”.
- **Revisit assumptions with data**: the small-files premise wasn’t wrong forever, but it was wrong in the current reality.
- **Prefer bounded, horizontally-scalable workers for “bulk transform”** when shuffle-heavy distributed jobs are inefficient.
- **Report savings in finance-friendly units** (yearly) and in engineering-friendly units (remaining-lifetime and performance).

## 12. Common misconceptions

- **“ORC is only about storage savings.”** It can also dramatically improve query latency for scan-heavy workloads.
- **“Many small files always ruin query performance.”** Sometimes they do, but the blog’s measurement suggests low-volume small-file workloads can still return quickly, while high-volume JSON scans are the real pain.
- **“Spark is always the right tool for bulk conversion.”** Shuffle-heavy compaction can be slower and costlier than streaming conversion.
- **“Retention is a policy decision, not an engineering lever.”** Retention is an engineering lever because it directly sets storage footprint.

## 13. Revision cheat sheet

- **Framework**: Discovery → Hypothesize → Measure → Design → Execution → Assess
- **What was expensive**: S3 was **45%–50%** of daily costs; `hubspot-live-logs-prod` was **20.0%** of S3.
- **Key problem**: Only **~30%** of logs compacted to ORC; high-volume services stayed in JSON.
- **Key levers**: JSON TTL **730 → 460**; convert to **Snappy ORC** earlier; backfill old JSON.
- **Benchmarks**:
  - ORC size ≈ **5%** of JSON (**20x smaller**).
  - Athena scan: **268.55 GB / 34.5 s (JSON)** vs **9.81 GB / 3.9 s (ORC)**.
  - Streaming: **20GB/min** on **14 CPU, 7GB heap**.
  - Backfill: **34.7 PB → 1.47 PB (4.24%)** in **8 days 8:22** with **140 instances**.
- **Reported savings**:
  - Net: **7 figures (12.8% above estimate)**
  - IA read cost: **5%** of savings
  - S3 requests: **0.13%** of savings
  - Monthly JSON cost: **-55.7%**
  - ORC bucket: **3.2x**, but **6.4%** of prior JSON

## 14. Self-test questions

**1) Why did HubSpot need cost attribution instead of just reading EC2 bills?**  
<details><summary>Answer</summary>
📄 From the source: EC2 hosts run multiple deployables (Singularity on Mesos) and databases are self-hosted on Kubernetes, so “instance cost” doesn’t map to one app. Attribution correlates apps to resource usage (like S3) to allocate costs meaningfully.
</details>

**2) What’s the biggest downside of storing logs as raw JSON at huge scale?**  
<details><summary>Answer</summary>
📄 From the source: JSON is much larger (ORC was ~5% of JSON) so storage cost is high, and scan-heavy queries read far more data (268.55GB JSON vs 9.81GB ORC for the same query).
</details>

**3) What exact mismatch in retention did the team find?**  
<details><summary>Answer</summary>
📄 From the source: ORC retained **460 days**, JSON retained **730 days** (almost 60% longer).
</details>

**4) Why did the Spark compaction approach fail strategically, not just tactically?**  
<details><summary>Answer</summary>
📄 From the source: It only compacted ~30% of logs and did round-robin by deployable, which meant small apps were compacted while large apps (most bytes) stayed in JSON, undermining both cost and performance goals.
</details>

**5) What were the key conversion throughput numbers and what do they imply?**  
<details><summary>Answer</summary>
📄 From the source: One worker with 14 CPUs and 7GB heap converts 20GB/min. That’s ~28.8TB/day, so ~5 workers can keep up with 140TB/day. Scaling to 140 workers enabled backfilling 34.7PB in ~8.3 days.
</details>

**6) What one-time costs did they call out, and how big were they?**  
<details><summary>Answer</summary>
📄 From the source: Reading from Infrequent Access was ~**5% of total savings**; S3 API calls were **0.13%** of total savings.
</details>

**7) What did the engineer quote suggest about user experience?**  
<details><summary>Answer</summary>
📄 From the source: LogFetch query time for a high-throughput service improved from “30 minutes or more per day of logs queried” to “36 SECONDS”, implying a step-function improvement in debugging workflow latency.
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
| --- | --- | --- |
| **Part 1 — Finding Relevant Savings** |  |  |
| Intro | Backend Performance team uses structured approach to save millions on log storage | 📰 Part 1 intro, TL;DR |
| Discovery (goal) | Discovery is first phase, need to know what systems cost | §📰 Part 1, §5.1 |
| Categorizing Costs | Singularity on Mesos on EC2, DBs on Kubernetes make attribution hard | §📰 Part 1, §5.1, Keywords (`Singularity`, `Mesos`, `Kubernetes`) |
| Internal attribution library | Intercepts samples of app network calls to correlate app→S3/Lambda/DB usage | §📰 Part 1, §5.1 |
| Exploring Costs | Store cost data in S3, query with Athena, explore via Redash | §📰 Part 1, Keywords (`Athena`, `Redash`) |
| July daily costs chart takeaway | S3 is 45%–50% of daily costs | §📰 Part 1, TL;DR, §2 |
| Monthly bucket breakdown | Bucket table with % of S3 costs | §📰 Part 1 table |
| Attribute costs to functionality | HBase backups team working on migration, logging uses JSON then ORC compaction | §📰 Part 1, Keywords (`HBase`, `compaction job`) |
| Key revelation | Only ~30% of files get compacted, Spark compaction can’t keep up | §📰 Part 1, §5.3 |
| Log sizing job | Request logs ~31PB, application logs ~10PB | §📰 Part 1, TL;DR |
| Hypothesize | Hypothesis: store all log files as compressed ORC | §📰 Part 1, §2 |
| Why ORC | ORC columnar, Athena supports ORC/Parquet, ORC compresses a bit better | §📰 Part 1, §1.2, Keywords (`ORC`, `Parquet`) |
| Measure (compression) | ORC is ~5% size of JSON, 20x smaller | §📰 Part 1, §5.2, Cheat sheet |
| Measure (conversion time) | 122MB converts in a little over 1 second, JSON vs Snappy ORC same | §📰 Part 1, §1.3, §5.5 |
| Measure (cost estimate) | Raw JSON lifetime cost 7 figures, ORC low 6 figures, savings 7 figures | §📰 Part 1, TL;DR |
| Next Steps | Part 2 will cover design, implementation, results | §📰 Part 1 ending |
| **Part 2 — Delivering Savings** |  |  |
| Intro | Continues framework, now design+implementation+results | 📰 Part 2 intro |
| Design (revisit assumptions) | Cost-saving design requires revisiting assumptions | §📰 Part 2, §9 |
| Retention mismatch | ORC 460 days, JSON 730 days, almost 60% longer | §📰 Part 2, §1.5, Cheat sheet |
| Query behavior | ~2,200 log queries/day, mostly recent, 6+ month regressions rare | §📰 Part 2, §1.5 |
| TTL result | Lower JSON TTL removes 63% of days of raw JSON logs | §📰 Part 2, §1.5 |
| Logging architecture (overview) | JSON on disk → staging bucket → event listener → live-logs JSON | §📰 Part 2, §3 diagram, §4 |
| LogFetch layering | LogFetch uses Athena over live-logs and ORC bucket | §📰 Part 2, Keywords (`LogFetch`) |
| Spark ORC bucket population | Spark worker compacts last 7 days, merges files to uniform ORC sizes | §📰 Part 2, §5.3 |
| Where convert options | On hosts vs after JSON vs after staging | §📰 Part 2, §5.4, §7 |
| Small-files assumption | Many small files hurt search, so merge within day boundaries | §📰 Part 2, §5.3 |
| Compaction skew | Round-robin causes small apps compacted, big apps not, given 30% capacity | §📰 Part 2, §5.3 |
| Athena benchmark JSON vs ORC | 34.5s on 268.55GB JSON vs 3.9s on 9.81GB ORC | §📰 Part 2, §5.2, Cheat sheet |
| Few vs many ORC files | Merged slightly better, but low-volume queries fast either way | §📰 Part 2, §5.2 |
| Existing logs question | Backfill ~31PB request + 10PB service over remaining 460 days | §📰 Part 2, §4.2 |
| Spark conversion throughput | 28–42TB/day, avg 35TB, would take 907 days | §📰 Part 2, §6.1 |
| Spark inefficiency examples | 6.4GB shuffle 3.3 min + 6.3 min write, 10.8MB takes 42s | §📰 Part 2, §5.3 |
| Streaming rewrite idea | Replace Spark with streaming in-process app | §📰 Part 2, §5.5 |
| Pipeline rewrite details | gson parse + reparse lower-case removed via Jackson→ORC writer | §📰 Part 2, §5.5 |
| Multipart upload design | S3 input stream batched, multipart uploads flush ORC output | §📰 Part 2, §5.5 |
| Streaming throughput | 14 CPU, 7GB heap, 20GB/min | §📰 Part 2, §5.5, §6.2 |
| Daily volume sizing | 140TB/day, ~5 instances keep up | §📰 Part 2, §5.5, §6.2 |
| Execution steps | TTL change, backfill, flip config to ORC after staging | §📰 Part 2, §4.2 |
| Backfill metrics pipeline | Custom event logging pipeline + Athena query to aggregate metrics | §📰 Part 2, §4.2 |
| Backfill result numbers | 140 instances, 34.7PB → 1.47PB, 4.24%, runtime 8d 8:22 | §📰 Part 2, §5.5, Cheat sheet |
| One-time savings breakdown | Net savings 7 figures (12.8% above), TTL 6 figs, ORC 7 figs, IA 5%, API 0.13% | §📰 Part 2 Results, §5.6 |
| Yearly savings breakdown | JSON monthly -55.7%, ORC +3.2x, ORC 6.4% of prior JSON | §📰 Part 2 Results, §5.6 |
| Engineer quote | LogFetch improved to 36 seconds from 30+ minutes | §📰 Part 2 Results, TL;DR |
| Closing framework list | Discovery, Hypothesize, Measure, Design, Execution, Assess | §📰 Part 2 closing, §13 |

## References

- [Part 1 — Saving Millions on Logging: Finding Relevant Savings](https://hubspot.engineering/blog/savings-logging-part1/)
- [Part 2 — Saving Millions on Logging: Delivering Savings](https://product.hubspot.com/blog/savings-logging-part2)

