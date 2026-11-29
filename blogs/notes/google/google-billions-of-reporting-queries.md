# Answering billions of reporting queries each day with low latency — Explained

> **Source:** [Answering billions of reporting queries each day with low latency](https://research.google/blog/answering-billions-of-reporting-queries-each-day-with-low-latency/) · Google · October 20, 2023
> **Concept:** 05-databases-storage-and-caching
> **Related sources used:** [Progressive Partitioning for Parallelized Query Execution in Google’s Napa (PVLDB 2023)](https://www.vldb.org/pvldb/vol16/p3475-sankaranarayanan.pdf)
> **Access notes:** Fully accessible (blog HTML, paper PDF).
> **Reading time:** ~45 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: Google Ads runs an internal data warehouse called **Napa**. Ads customers use **reporting queries** to power dashboards that answer questions like “What did my campaign do by region and device?” These queries run against huge tables of ad performance records keyed by identifiers like `customer_id` and `campaign_id`.

📄 From the source: The hard part is **skew**. Some customers/campaigns are tiny, so a query touches a few records. Others are massive, so the “same shape” query touches **millions** of records. But users still expect **strict low latency** (sub-second, often much less).

📄 From the source: Napa meets the latency SLO by **parallelizing query execution**. It tries to split the query’s work into “even sections” and run them on multiple machines. If each machine gets roughly the same amount of work, the slowest machine finishes quickly, and the whole query finishes quickly.

📄 From the source: Partitioning is a per-query decision. For each query, Napa needs to quickly decide:
- How many workers should run it (parallelism).
- How to split the work so each worker gets about the same amount.

📄 From the source: It can’t be perfectly accurate. To split perfectly, you’d have to examine all matching records, which is basically “run the query first.” So Napa must split based on **metadata/statistics**, and do it in **tens of milliseconds** (because total latency might be a few hundred ms).

📄 From the source: There are multiple competing failure modes:
- **Under-partition**: one worker gets too much and becomes a straggler → misses latency target.
- **Over-partition**: too many tiny pieces → overhead and underutilization → worse performance and wasted resources.
- **Imperfect estimates**: any error in estimating “how much data is behind this key” turns into skew at runtime.

📄 From the source: Napa’s data is so large that even “statistics” are huge. At petabyte scale, the metadata needed for parallelization can be **terabytes**. So the problem is not only collecting stats, but storing and accessing them fast enough per query.

📄 From the source: Napa tables are continuously updated, so Napa uses **log-structured merge forests (LSM trees)**. Updates are ingested into new sorted structures (deltas), and queries run against a stable version that is atomically swapped in when ready.

📄 From the source: Napa stores its statistics in **B-trees**, and each B-tree node records summary information (including counts) about the subtree below. That means a query planner can learn “how big is this key range” without touching the actual data blocks.

📄 From the source: The blog frames query partitioning as splitting a **forest of B-trees** (one B-tree per LSM “delta”) into equal-sized pieces, then assigning those pieces to machines.

📄 From the source: The key idea is **“good enough” partitioning**. Napa starts with a coarse answer, tracks an **error estimate** (how uneven partitions could be if we stopped now), then spends more time only where it reduces the error the most.

📄 From the source: Napa’s **progressive partitioning algorithm** repeatedly “drills down” deeper into B-tree nodes only in the parts of the keyspace where the split is still uncertain or skewed. If the split is already “accurate enough” (within a chosen error bound), it stops early.

📄 From the source: Compared to earlier approaches that use **sampling** (taking a sample of rows to estimate distributions), tree-based partitioning can be much more efficient. Even a sample can be massive at petabyte scale, and tree structure lets you selectively refine only where needed.

📄 From the source: The paper and experiments show progressive partitioning is faster than sample-based alternatives, and its speedup grows as queries use more machines (bigger, more parallel queries benefit most).

📄 From the source: Bottom line: progressive, skew-aware partitioning lets Google Ads serve **billions of reporting queries/day** with low latency, using a simple but carefully engineered tree traversal technique.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Napa | Google’s internal data warehouse used by Google Ads (and more broadly in the paper) for large-scale ingestion + low-latency queries. |
| Reporting query | A dashboard-style query that filters by campaign/customer/etc and computes aggregates like sums, used interactively with strict latency. |
| Google Ads | The product context for the blog: advertisers view performance dashboards powered by Napa. |
| Key / token | A column used to identify and filter records (e.g., `customer_id`, `campaign_id`). “Token” is used as “identifier.” |
| `customer_id`, `campaign_id`, `adgroup_id` | Example key columns; higher-level keys select large slices, deeper keys can refine to smaller slices. |
| Metric (`SUM(cost)`, clicks) | Aggregated values computed after filtering (cost, clicks, etc.). |
| Skew | Highly uneven distribution where some keys/ranges contain orders of magnitude more rows/bytes than others. |
| Parallel query execution | Splitting work across multiple machines/threads (“workers”) to reduce wall-clock latency. |
| Worker | A machine process (or task) that scans a partition of data and produces partial results. |
| Straggler | The slowest worker that determines overall query latency when tasks must all finish. |
| Partitioning | Dividing the query’s scan input into partitions (key ranges) to be processed in parallel. |
| Query-specific partitioning | Picking partition boundaries per query, not fixed at write time, to match that query’s selectivity and worker budget. |
| Write-time partitioning | Pre-splitting the table when storing it (e.g., fixed range partitions or hashes), which may not match a specific query’s needs. |
| LSM-tree | Log-Structured Merge Tree: append-only runs merged by compaction, good for high write throughput with snapshot reads. |
| LSM forest | The blog’s phrasing: multiple sorted runs (deltas), each with its own index, queried together. |
| Delta | An immutable sorted run in the LSM structure representing updates for a time range. |
| Compaction | Background merging of deltas to reduce read amplification and storage overhead. |
| Snapshot read | Querying a consistent view of data at some logical time/version, even while updates continue. |
| B-tree | A balanced tree index storing sorted keys; internal nodes guide searches; leaves point to data blocks. |
| Size-enhanced B-tree | A B-tree augmented with subtree size stats (rows/bytes per key range) to support fast size estimation. |
| Index block | A physical unit of B-tree storage (a page/block) that may require I/O if not cached. |
| Matching entry set | (Paper) The current set of B-tree entries that overlap the query range, used to estimate sizes. |
| Prefix key range | (Paper) A query range defined on a prefix of a compound key, with possibly a range on the last prefix column. |
| Histogram (approximate) | An approximate distribution of matching data sizes derived by merging entry sizes across deltas. |
| Split point candidate | A potential boundary between two consecutive keys where a partition could be split. |
| Error bound / error margin | A bound on how far a partition’s true size could deviate from the estimate due to coarse stats. |
| Error margin ratio (\(\theta\)) | (Paper) Threshold: size-margin / estimated-size must be \(\le \theta\) to accept a split as “good enough.” |
| Drill down | Replacing a coarse entry with its child entries (lower B-tree level) to get finer-grained stats. |
| Progressive algorithm | The partitioner runs iteratively, improving accuracy when needed, and can stop early with a usable answer. |
| Fixed-size partitioning | Baseline: use precomputed fixed-size ranges (e.g., 250MB–2GB), which can under-parallelize or skew. |
| Fixed-level sampling | Baseline: read a fixed B-tree level (e.g., leaf vs one above) once, no further refinement. |
| Sampling | Baseline: use sampled rows/keys at some resolution to infer sizes; can be expensive at PB scale. |
| Cache miss | When an index block needed for partitioning is not in cache, forcing slower storage access. |
| Distributed cache | (Paper) Layer that caches index blocks across query servers to reduce storage I/O. |
| Colossus | (Paper) Google’s distributed file system storing deltas + indexes. |
| Spanner | (Paper) Metadata store for Napa. |
| F1 Query | (Paper) System that builds distributed SQL query plans; asks Napa for scan partitions during planning. |
| PAX | (Paper) A storage layout; used to motivate why short partition boundary keys can be cheaper to compare/access. |
| SLO / QoS | Service-level objective (latency target) and quality-of-service requirements for interactive reporting. |
| Planning time | Time spent deciding partitions and building the distributed plan; included in end-to-end latency. |
| Tail latency | High-percentile latency (e.g., p90/p99) dominated by rare slow events like cache misses or stragglers. |

## TL;DR (5 bullets max)

- **Napa serves skewed, interactive reporting queries** at huge scale, so it must split each query’s scan into balanced parallel tasks fast.
- **Stats are stored inside B-tree indexes** (one per LSM delta) so Napa can estimate “how much data is behind this key range” without reading data blocks.
- **Progressive partitioning** repeatedly proposes split points, computes an explicit uncertainty/error bound, and only **drills down** into the B-tree where the split is still too uncertain.
- The algorithm is **anytime**: it can stop early when “good enough” and trade partitioning time vs runtime skew under a fixed latency budget.
- **Baselines like fixed-size partitions or flat sampling** either spend too much time partitioning or produce skew/under-parallelism, especially as worker counts grow.

## 1. Prerequisites — concepts you need first

### LSM-trees and why warehouses use them
**What it is:** An LSM-tree stores writes by appending new sorted “runs” (deltas) and later merging them by compaction. Reads consult multiple runs.
**Why it matters here:** Partitioning must consider that a query’s keys can match rows in many deltas, and the “work size” is the sum across deltas.
**How it works (tiny example):** Suppose key `K=42` is updated twice. Delta A (old) has 1,000 rows for `K=42`; Delta B (new) has 10 rows. A snapshot read might need both deltas, then merge versions. The scan cost is \(1010\) rows, not just “the latest delta.”

### B-trees + subtree size statistics (“size-enhanced B-trees”)
**What it is:** A B-tree index where each node stores not only separator keys, but also “how many rows/bytes live in each child subtree.”
**Why it matters here:** You can estimate the size of a key range by looking at a few index nodes, without scanning data.
**How it works (tiny example):** Root has children ranges `[A..M)` and `[M..Z)`. If root says sizes 90GB and 10GB, and your query is `K in [A..M)`, you already know it’s “big” without reading leaves.

### Parallel scans and the straggler problem
**What it is:** Split a scan into \(P\) partitions processed by \(P\) workers. Total time is often \(\max_i t_i\) (slowest worker).
**Why it matters here:** If one partition is 10× bigger (skew), you lose the benefit of parallelism.
**How it works (tiny example):** Two workers: partition sizes 90GB and 10GB. If scan speed is 1GB/s, worker times are 90s and 10s, so query takes ~90s (almost no speedup vs 100GB single worker).

### “Good enough” answers via explicit error bounds
**What it is:** Instead of perfect partitioning, compute a bound on how wrong the split could be given coarse stats, and stop when that bound is acceptable.
**Why it matters here:** Partitioning itself must finish in milliseconds; perfect accuracy may be too expensive.
**How it works (tiny example):** You estimate a partition is 35 units, but it could be anywhere from 15 to 55 → margin 40. If your acceptable ratio is \(\theta=1.0\), then \(40/35 \approx 1.14\) is too high, so you refine.

### Prefix keys and prefix key ranges
**What it is:** With a compound sorted key like \(\langle K1, K2, K3 \rangle\), filtering on \(\langle K1, K2 \rangle\) defines contiguous ranges in storage.
**Why it matters here:** Reporting queries often specify a few “prefix” dimensions (customer, campaign, date), which is what the scan workers partition.
**How it works (tiny example):** Key order \(\langle customer, date \rangle\). Query `customer in {1,2}` and `date in [2026-11-01..2026-11-07]` becomes 2 contiguous ranges: `⟨1,[..]⟩` and `⟨2,[..]⟩`.

### Why cache behavior dominates low-latency planners
**What it is:** Even if compute is cheap, a few cache misses (index block reads) can dominate tail latency.
**Why it matters here:** Progressive partitioning is designed to minimize how many index blocks it must read; that reduces cache misses.
**How it works (tiny example):** If reading one cold index block costs 5ms and your partitioning budget is 20ms, you can only afford a handful of misses before you blow the budget.

## 2. The problem

📄 From the source: A reporting query filters by a set of keys and aggregates metrics. The cost depends heavily on which keys appear in the filter.

📄 From the source: Napa wants to answer “billions of reporting queries each day,” with “stringent latency expectations.” That implies:
- **Functional:** return correct aggregates for the chosen filters.
- **Non-functional:** low latency, low variance, high availability, and efficient resource use.

📄 From the source: The previous “obvious” approach—parallelize by splitting the query into equal work chunks—hits three blockers:
- **Unknown work size:** You don’t know how many rows match the filter without doing most of the work.
- **Skew:** some keys map to huge campaigns and others to tiny ones; naive splits produce stragglers.
- **Overhead tradeoff:** too many partitions wastes resources; too few partitions misses latency.

📄 From the source: Even collecting and managing the metadata for planning is hard: at petabyte scale, “the size of the data statistics needed for parallelization may be several terabytes.”

🧠 Engineering knowledge: This is a classic online planning problem. You need a partitioning that is:
- **Fast to compute** (planning time is part of latency).
- **Robust to skew** (avoid stragglers).
- **Aware of storage layout** (you can only split where the index gives you boundaries).
- **Cache-friendly** (minimize random I/O and tail effects).

## 3. The solution at a glance

```mermaid
flowchart LR
  Q["Client reporting query<br/>filters + aggregate"] --> S["Napa query server"]
  S --> P["Progressive partitioner<br/>(uses B-tree stats)"]
  P --> C["Distributed cache<br/>index blocks"]
  C --> I["B-tree indices per delta<br/>(LSM forest)"]
  P --> R["Partition plan<br/>P key ranges"]
  R --> F["Distributed query engine<br/>(e.g., scan workers)"]
  F --> D["Read deltas + compute partials"]
  D --> A["Merge/aggregate results"]
  A --> O["Answer to client"]
```

📄 From the source: Napa stores tables as LSM deltas, each with a B-tree that also stores subtree counts/sizes. Partitioning uses those statistics to estimate work size, picks split points, and refines only where needed.

🧠 Engineering knowledge: Think of progressive partitioning as an **anytime query planner**: start with coarse histograms from top-level index nodes, and only pay extra I/O to refine skewed ranges until the split is accurate enough for the latency target.

## 4. How it works — step by step

We’ll use one running example throughout.

💭 Assumption / hypothetical: Table `advertiser_table` is sorted by compound key \(\langle customer\_id, campaign\_id, adgroup\_id, ... \rangle\). Values include `cost`, `clicks`, etc. Data is stored as an LSM with multiple deltas (runs).

Example query (blog’s shape):

```sql
SELECT customer_id, campaign_id, SUM(cost)
FROM advertiser_table
WHERE customer_id IN (1, 7, ..., x)
  AND campaign_id IN (10, 20, ..., y)
GROUP BY customer_id, campaign_id;
```

📄 From the source: Suppose `customer_id` + `campaign_id` selects too many rows for one machine. Napa may need to use a subsequent key like `adgroup_id` (or a finer boundary inside the key ranges) to break up the work.

### Numbered flow (planning + execution)

1. **Parse + plan:** The query server identifies the scan portion: which prefix key ranges are needed to satisfy the `WHERE`.
2. **Pick target parallelism \(P\):** Based on latency SLO + resource budget, Napa decides how many scan workers to use. (📄 From the paper: this is tuned by an external module; details out of scope.)
3. **Initialize coarse stats:** Start with each delta represented by a single “virtual root entry” with total size. (📄 From the paper.)
4. **Merge stats across deltas:** Build a merged view of boundary keys and cumulative sizes across all deltas that overlap the query.
5. **Choose split points:** Pick \(P-1\) split points so each partition has ~TotalSize/\(P\) estimated work.
6. **Compute uncertainty:** For each split point, compute min/max possible cumulative sizes (because coarse entries can straddle the split), yielding an error margin.
7. **If not “good enough,” drill down:** Identify which entries cause the uncertainty at problematic split points and fetch their child index blocks to refine. (📄 From the paper; 📄 From the source’s “drill down” idea.)
8. **Repeat until error bound met:** Stop when every split point’s margin ratio is within \(\theta\) (or you can’t refine further).
9. **Dispatch scan workers:** The query engine runs \(P\) scan workers, each assigned one partition (a set of key ranges) and scanning across all relevant deltas.
10. **Partial aggregation + merge:** Workers compute partial aggregates; downstream stages merge to produce the final `SUM(cost)` per `(customer_id, campaign_id)`.

### Sequence diagram (who calls whom)

```mermaid
sequenceDiagram
  participant Client as Client
  participant Napa as Napa query server
  participant Part as Progressive partitioner
  participant Cache as Distributed cache
  participant Index as B-tree indices
  participant Exec as Query engine
  participant W as Scan workers

  Client->>Napa: Submit reporting query
  Napa->>Part: Request P partitions for scan
  Part->>Cache: Fetch needed index blocks
  Cache->>Index: Read B-tree blocks (if miss)
  Index-->>Cache: Return blocks + sizes
  Cache-->>Part: Return stats
  Part-->>Napa: Partition plan (key ranges)
  Napa->>Exec: Build distributed plan
  Exec->>W: Dispatch partitions to workers
  W-->>Exec: Partial results
  Exec-->>Napa: Aggregated result
  Napa-->>Client: Query answer
```

## 5. Deep dive — internals

### 5.1 Napa’s storage model: LSM deltas + snapshot reads

In simple terms: **Writes go into new sorted “deltas,” reads consult a set of deltas for a consistent snapshot, and partitioning must estimate work across all those deltas.**

📄 From the source: Napa uses log-structured merge forests (LSM trees) to manage constant updates. Queries run on a stable version that is atomically updated when a new ingest batch (“delta”) is ready.

📄 From the paper: A table is multiple **deltas** (immutable sorted runs), each with its own B-tree index. Deltas are non-overlapping in ingestion time, but can overlap in keyspace, so a query key may match rows in many deltas.

🧠 Engineering knowledge: Why this matters for partitioning:
- Each worker’s “true” work is the sum of matching rows across deltas.
- Skew can differ by delta: some deltas may contribute a lot to a key range, others almost nothing.
- You want to avoid doing expensive refinement for deltas that barely matter for this query.

ASCII sketch of “LSM forest” for one table:

```
Snapshot T
  Level 0 deltas (new):   D0a   D0b   D0c
  Level 1 deltas:         D1a         D1b
  Level 2 delta (old):              D2

Query must read a covering set of deltas for snapshot T,
then merge versions for overlapping keys.
```

### 5.2 The partitioning problem as “splitting a forest of trees”

In simple terms: **You want to cut the combined keyspace across multiple B-trees into \(P\) chunks with roughly equal total size.**

📄 From the source: Each delta has its own B-tree, and partitioning becomes “partitioning a forest of trees.” You need a traversal algorithm that can quickly split into equal parts without visiting everything.

📄 From the paper: Progressive partitioning maintains per-delta **matching entry sets**, merges their boundaries into global split candidates, then chooses split points to approximate equal partitions.

Worked toy example (derived from the paper’s Figure 5, simplified):

💭 Assumption / hypothetical: Two deltas overlap the query range. Their root-level matching entries are:
- Delta 1: `[1,3)` size 15, `[4,8)` size 20
- Delta 2: `[2,5)` size 20, `[6,7)` size 15
Total estimated size = \(15+20+20+15=70\).

Goal: \(P=2\) partitions → target size ≈ 35 each → pick a split between `K4` and `K5`.

But both `[4,8)` and `[2,5)` straddle the split, so we don’t know precisely how much of their 20-unit sizes should fall left vs right. That uncertainty is exactly what progressive partitioning quantifies and reduces.

### 5.3 Size-enhanced B-trees (how stats are stored)

In simple terms: **Each B-tree entry covers a key range and stores the size of data in that range, so higher levels give coarse estimates and lower levels give fine estimates.**

📄 From the source: B-trees store summary info hierarchically; nodes record number of entries in each subtree, which aids parallelization.

📄 From the paper: Each delta’s B-tree is augmented so index nodes maintain size information for key ranges. The partitioner starts from high-level blocks and selectively descends (“drill down”) to lower levels only where needed.

One concrete representation (paper):

📄 From the paper: A size-embedded entry can be viewed as:
\(e = \langle start, end, size, level, blockPtr \rangle\)
meaning range \([start,end)\) has approximate size `size`. If `level>0`, you can follow `blockPtr` to a child index block and get more detailed entries.

Mermaid sketch of one delta’s B-tree:

```mermaid
flowchart TD
  R["Root entries<br/>coarse ranges + sizes"] --> N1["Internal node<br/>finer ranges + sizes"]
  R --> N2["Internal node<br/>finer ranges + sizes"]
  N1 --> L1["Leaf index entries<br/>near data-block granularity"]
  N1 --> L2["Leaf index entries<br/>near data-block granularity"]
  N2 --> L3["Leaf index entries<br/>near data-block granularity"]
  N2 --> L4["Leaf index entries<br/>near data-block granularity"]
```

🧠 Engineering knowledge: This structure gives you a natural performance knob:
- Reading only root/internal nodes → fewer I/Os, more uncertainty.
- Reading leaves → many more I/Os, precise boundaries.
Progressive partitioning chooses “how deep” per query and per split point.

### 5.4 Progressive partitioning: split selection + explicit uncertainty

In simple terms: **Propose split points from current stats, compute a min/max bound on partition sizes, and refine only if the bound is too loose.**

📄 From the source: Napa maintains an “error estimate” while cutting; each traversal step reduces error; stop when pieces are approximately equal.

📄 From the paper: For each potential split, maintain **minimum** and **maximum** cumulative size estimates; use these to compute:
- Estimated partition size (average of min and max).
- Size margin (max − min) as uncertainty.
Accept if margin / estimate \(\le \theta\).

Worked numerical example (paper’s logic):

We pick a split so estimated left partition is 35 units. But because two 20-unit entries straddle the split, the left partition could be as low as 15 (if all straddling data is actually on the right) or as high as 55 (if it’s on the left). So:
- min = 15
- max = 55
- estimate = (15 + 55)/2 = 35
- margin = 55 − 15 = 40

Then margin/estimate = \(40/35 \approx 1.14\). If \(\theta = 1.0\), this is **not** good enough, so we drill down on the straddling entries and try again with finer stats.

Pseudo-code (faithful to paper’s Algorithm 2, simplified):

```text
E = { virtual-root-entry for each delta }
repeat:
  (K, C, M) = accumulateDistinctKeysAndCumulativeSizes(E)
  S = chooseSplitPointsGreedy(C, P)          # target sizes = Total/P, 2*Total/P, ...
  U = findUnqualifiedSplitPoints(S, K, C, θ) # empty partition or margin too large
  if U is empty: return partitions
  X = chooseEntriesToDrillDown(U, M, E)      # only those causing uncertainty
  if X is empty: return partitions           # cannot refine further
  E = drillDown(E, X, queryRange)            # fetch child index blocks (I/O)
```

### 5.5 Drill-down selection: spending I/O where it matters

In simple terms: **Only refine the entries that cross the “bad” split points, because those entries are exactly what creates the uncertainty.**

📄 From the paper: For an unqualified split point \(u\), the algorithm identifies entries cut by that point:
\(Cut(E,u) = \{ e \in E \mid e.start \le u < e.end \}\)
These are the entries included in max-but-not-min cumulative size, i.e., the uncertainty contributors.

📄 From the paper: It avoids building huge per-key maps (which would be \(O(mD)\) memory) and instead stores a compact mapping from each entry to its start/end key indices, then does fast integer binary searches.

📄 From the paper: When multiple cut entries exist, a heuristic is used: drill down entries with the **maximum tree level** first (larger deltas / coarser entries), because refining small deltas often has smaller impact.

🧠 Engineering knowledge: This is the core “budgeting” idea:
- If you have 20ms to plan, you spend I/O on the boundaries that actually decide straggler risk.
- You also batch drill-down reads to exploit parallelism and cache prefetching.

Worked example (tiny, concrete):

💭 Assumption / hypothetical: You chose a split point at `K4`, but it’s unqualified because the margin is too large.

| Entry (start,end) | Size | Cut by split at `K4`? | Why it adds uncertainty |
|---|---:|---|---|
| `[1,3)` | 15 | No | Fully left of the split, so it contributes precisely to “left size.” |
| `[4,8)` | 20 | Yes | Part of its 20 could be left or right; without drilling down you don’t know the fraction. |
| `[2,5)` | 20 | Yes | Same problem: it straddles the boundary, so it appears in “max” but not “min.” |
| `[6,7)` | 15 | No | Fully right of the split, so it contributes precisely to “right size.” |

So the drill-down candidates are exactly the two cut entries (`[4,8)` and `[2,5)`), because those are the ones that can shrink the split’s margin.

### 5.6 How it fits into the real query engine (planning-time constraint)

In simple terms: **Partitioning happens during query planning, is included in end-to-end latency, and must be robust to cache misses and tail events.**

📄 From the paper: Napa uses **F1 Query** to execute general SQL. Napa’s query server decides scan parallelism and partitioning at planning time, and F1 dispatches scan partitions to parallel workers.

📄 From the paper: Deltas and indices live on **Colossus**; metadata in **Spanner**. Query servers read index blocks via a **distributed cache** and use caching + prefetching, but the working set is larger than cache, so cache misses still happen.

📄 From the paper: The system uses different \(\theta\) values by workload:
- For latency-sensitive queries, \(\theta = 1.0\) (allow up to ~2× partitions relative to estimate) to reduce partitioning time.
- For batch workloads, \(\theta = 0\) (most accurate), and it can afford drilling down to leaf level.

🧠 Engineering knowledge: This is the practical “SLO math”:
- Partitioning too slow → directly adds latency.
- Partitioning too coarse → skew → straggler dominates and adds even more latency.
Progressive partitioning provides a smooth tradeoff curve you can tune per workload.

One “what runs where” table (so you can reason about latency):

| Component | Stored / runs where | In the critical path for a query? | Notes |
|---|---|---|---|
| Deltas (data files) | 📄 From the paper: Colossus | Yes (execution) | Workers scan matching ranges across snapshot deltas. |
| B-tree index blocks | Colossus + distributed cache | Yes (planning + execution) | Planning reads some index blocks; execution reads index blocks to seek to data. |
| Partitioning logic | Napa query server | Yes (planning) | Must finish quickly to avoid adding latency directly. |
| Metadata | 📄 From the paper: Spanner | Indirect | Used for management/config; usually not per-row scan work. |
| Distributed query plan | F1 Query + workers | Yes | Partition plan determines how many workers and what each scans. |

Mini timeline (illustrative):

```
Client request
  -> plan: partitioning (read a few cached index blocks, maybe drill down)
  -> execute: parallel scans (many more data reads, but balanced)
  -> reduce: merge partial aggregates
  -> response
```

### 5.7 What the experiments say (the numbers you should remember)

In simple terms: **Baselines either skew badly or fail to achieve effective parallelism; progressive partitioning keeps skew lower while keeping planning time manageable.**

📄 From the paper: Benchmark setup includes a 15-dimensional key, with \(K1\) as an “id” dimension and \(K2\) temporal. They pick 8 ids where 1 “large” id has **57K×** more rows than the other 7 combined (extreme skew).

📄 From the paper: Fixed-size partitioning (logical sizes \(S \in \{250\text{MB}, 500\text{MB}, 1\text{GB}, 2\text{GB}\}\)) underperforms progressive partitioning for \(P > 10\). To achieve sub-second latency with 100 workers, you’d need partitions smaller than 250MB; that would imply ~10 million partitions for a 1PB table (impractical).

📄 From the paper: Table 1 reports skew ratio (max worker time / average worker time) for their benchmark:
- For \(P=10\): Progressive 1.48 vs fixed-size 1.49 (250MB) up to 4.31 (2GB).
- For \(P=100\): Progressive 1.64; fixed-size shows worse skew and often **lower effective worker count** (e.g., 60, 32, 19, 12 effective workers as size grows).

📄 From the paper: For production query logs (after filtering tiny queries), progressive vs fixed-level and fixed-size shows:
- Progressive partitioning time is only a few percent of total time (avg ~3.5%, p90 ~5.4%).
- Fixed-level 1 can have very low partitioning time, but often achieves much lower effective parallelism (avg ~5 workers, p90 ~10, max 77).

## 6. Scaling & performance math

💭 Assumption / hypothetical: Your end-to-end latency budget is 300ms for an interactive dashboard query.

🧠 Engineering knowledge: Planning time must be a small slice of this, because execution has real I/O + compute. If planning consumes 100ms, you’ve already spent 33% of the budget.

### Partitioning time budget vs index I/O

💭 Assumption / hypothetical:
- Cold index block read through distributed cache: 5ms at p50, 15ms at p99.
- Partitioning budget: 20ms (to keep planning overhead small).

Then:
- At p50 you can afford ~4 cold reads.
- At p99 you can afford ~1 cold read (otherwise you blow the budget).

🧠 Engineering knowledge: This is why “read all leaf nodes” is toxic to tail latency. Progressive partitioning tries to find acceptable splits after reading only a few high-level blocks and drilling down only where needed.

### Why fixed-size partitions explode metadata

📄 From the paper: A 1PB table with 250MB partitions implies:
\[
1\text{PB} / 250\text{MB} \approx 4{,}000{,}000 \text{ partitions}
\]
And if you need “much smaller than 250MB” to reliably parallelize with 100 workers, the number of partitions goes toward “order of 10 million.”

🧠 Engineering knowledge: More partitions means:
- more metadata entries,
- more per-partition scheduling overhead,
- more compaction/file management complexity,
- worse caching behavior (bigger working set of metadata).

### Why progressive partitioning scales with \(P\) (worker count)

📄 From the paper: Progressive partitioning speedups increase as queries require more machines (larger \(P\)).

🧠 Engineering knowledge: Intuition:
- Larger \(P\) requires finding more split points.
- Baselines either read too much (leaf-level everywhere) or too little (coarse fixed-level) and fail.
- Progressive can “spend” a bit more where it matters most (the few split points near heavy skew) rather than uniformly reading everything.

### A mental model: the true objective is minimizing \(\max\) worker time

🧠 Engineering knowledge: For a parallel scan,
\[
T \approx T_\text{plan} + \max_i T_{\text{worker},i} + T_\text{reduce}
\]

So there are two knobs:
- Reduce \(T_\text{plan}\): fewer index reads, fewer refinement rounds.
- Reduce \(\max_i T_{\text{worker},i}\): make partitions more even (less skew).

Progressive partitioning is a way to “buy” reductions in \(\max_i T_{\text{worker},i}\) with a controlled increase in \(T_\text{plan}\), stopping when the tradeoff is acceptable for the SLO.

### What changes at 10× / 100× scale

💭 Assumption / hypothetical: Today a query reads ~10GB of matching data and uses \(P=50\) workers.

- **10× data (100GB), same \(P\)**: average partition grows from 200MB to 2GB, so any skew becomes dramatically more expensive. You either miss SLO or increase \(P\).
- **10× data and increase \(P\) to 200**: you need 199 split points, and the chance that some split hits a “bad” skew region rises. Progressive becomes more valuable because it can selectively refine just a few problematic regions.
- **100× query volume**: tail planning latency (cache misses while partitioning) becomes a fleet throughput limiter. Any algorithm that sometimes reads “too many” index blocks can create correlated p99 spikes.

## 7. Design decisions & alternatives

### Why B-tree stats instead of a separate sampling system?

In simple terms: **You want hierarchical, cache-friendly stats aligned with real key boundaries.**

📄 From the source: Napa stores summary information in B-tree nodes, enabling partitioning without reading the underlying data blocks.

🧠 Engineering knowledge: Embedding stats in the B-tree gives:
- **Granularity ladder**: root is coarse, leaves are fine, perfect for progressive refinement.
- **Shared hot set**: query execution already touches indexes, so some blocks are likely cached.
- **Boundary correctness**: split points align to representable key ranges.

### Alternatives (tradeoffs table)

| Approach | Idea | Main win | Main loss | When to use |
|---|---|---|---|---|
| Fixed write-time range/hash partitions | Store as pre-split shards/files | Simple, predictable | Doesn’t match per-query selectivity + skew, stragglers persist | Stable workloads with predictable access patterns |
| Fixed-size partitions (250MB–2GB) | Precompute boundaries by size | Low planning overhead | Either too coarse (skew) or too fine (metadata explosion) | Batch scans where latency is looser |
| Flat sampling/histograms | Maintain samples per table | Familiar technique | Samples at PB scale are costly; hard to refine selectively | Systems that already maintain robust samples |
| Fixed index level (no progressive) | Read one B-tree level once | Stable compute | Too coarse for selective queries or too much I/O for large scans | Narrow workload where “right level” is known |
| Progressive partitioning (Napa) | Drill down only where needed | Robust across diverse queries | More complex, depends on good stats + caching | Strict-latency interactive reporting under heavy skew |

📄 From the paper: fixed-size and fixed-level baselines often reduce effective parallelism or increase skew; progressive achieves better tradeoffs across workloads.

## 8. Failure scenarios & operations

In simple terms: **In production you worry about tail latency and stragglers more than average-case.**

| Failure mode | Detection | Impact | Mitigation (recovery) | Prevention |
|---|---|---|---|---|
| Partitioning hits cold index blocks | Partitioning p99 spikes; cache-miss metrics | Planning latency SLO misses | Stop earlier (accept higher \(\theta\)), reduce \(P\) | Prefetch, keep upper B-tree levels hot, minimize reads |
| Partitions still skewed | Worker skew ratio (max/avg), straggler logs | Slowest worker dominates | More drill-down next time; adjust \(\theta\) | Focus drill-down on cut entries; tune per table |
| Over-partitioning (too many tiny tasks) | High overhead per query; low worker utilization | Worse latency, higher cost | Enforce minimum partition size | Clamp \(P\), derive \(P\) from estimated size (paper mentions variants) |
| Under-partitioning (effective workers \(\ll P\)) | “effective workers” metric | Limited speedup | Drill down deeper to get more split candidates | Detect empty partitions; refine when candidates are too few |
| LSM delta count grows too high | More deltas per snapshot; higher read amplification | Higher scan + partition complexity | Compaction/view maintenance | Operational SLOs for compaction + delta sizes |

## 9. Critical evaluation

### Strengths
- **Anytime planning**: a usable plan exists at every iteration.
- **Uncertainty-aware**: explicit min/max bounds make stop/refine decisions principled.
- **Skew-targeted effort**: drill-down is focused on cut entries at problematic splits.

### Limitations / risks
- **“Size” is a proxy**: bytes/rows may not perfectly predict CPU time (e.g., heavy UDFs).
- **Key-order dependence**: benefits are strongest when filters align with the sort key prefix.
- **Stats correctness is critical**: if subtree sizes drift, plans degrade.

### Practical improvement ideas (general)

🧠 Engineering knowledge:
- Feed back observed worker times to learn “bytes → time” per table (lightweight online calibration).
- Make \(\theta\) adaptive based on predicted skew risk (stricter only when needed).

## 10. Interview angle (Staff / Principal)

### How to pitch it

“We have interactive, skewed analytics queries where planning is on the critical path and metadata is huge. We store hierarchical size stats inside the B-tree and run an anytime progressive partitioner that refines only where uncertainty would cause stragglers.”

### Follow-up questions (with model answers)

1) **Why not pre-partition into tiny fixed chunks?**  
Answer: 📄 From the paper: achieving good parallelism for strict-latency queries could require far smaller than 250MB chunks, implying millions to ~10M partitions for 1PB tables, which is operationally expensive.

2) **What determines “good enough”?**  
Answer: 📄 From the paper: the error margin ratio \(\theta\) bounds margin/estimate at each split. Smaller \(\theta\) means more drill-down, higher accuracy, more planning time.

3) **Where do you spend I/O, and why?**  
Answer: drill down only entries cut by unqualified split points, because those entries create the uncertainty bound.

4) **What metrics prove success?**  
Answer: partitioning time percentiles, effective workers vs requested \(P\), worker skew ratio, query latency percentiles, and cache hit rate by B-tree level.

## 11. Key insights & reusable patterns

- **Anytime algorithms** are a strong fit when planning must respect strict latency budgets.
- **Make uncertainty explicit** so you can stop early safely.
- **Selective refinement** (only where the error is) beats uniform sampling at scale.

## 12. Common misconceptions

- “If we have stats, we can split perfectly.” Stats are always coarse somewhere; the question is how to bound and reduce uncertainty cheaply.
- “More workers always helps.” Over-parallelization increases overhead and tail risk.

## 13. Revision cheat sheet

- **Inputs:** query prefix key ranges, target workers \(P\), error margin ratio \(\theta\)
- **Stats:** size-enhanced B-trees per LSM delta
- **Loop:** propose split points → compute margins → drill down cut entries → stop when qualified
- **Goal:** reduce stragglers without blowing planning time

## 14. Self-test questions

1) What exactly makes a split point “unqualified” in progressive partitioning?
<details><summary>Answer</summary>
📄 From the paper: empty partitions (two targets choose same split), or the size margin at the split is too large relative to adjacent partition sizes, i.e., margin/estimate \(>\theta\).
</details>

2) Why does the LSM “many deltas” model make partitioning harder?
<details><summary>Answer</summary>
📄 From the paper: the same key can match in many deltas; worker work is the sum across deltas, and different deltas may contribute unevenly, so you need a merged view of sizes across multiple B-trees.
</details>

3) Why is drilling down only cut entries a big deal for tail latency?
<details><summary>Answer</summary>
Because each drill-down may require index-block reads. Avoiding unnecessary reads reduces cache misses, which dominate p99 planning latency.
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Title + framing | Napa answers billions of reporting queries with low latency | 📰; §2 |
| Intro dashboards | Reporting queries power advertiser dashboards | 📰 opening |
| Skew statement | Some keys touch millions of records | 📰; §2; §1 (stragglers) |
| Parallelization | Split into even sections across machines | 📰; §3; §4 |
| Perfect estimation too costly | Need stats-based estimation | 📰; §2; §5.4 |
| Under/over partitioning | Too little or too much parallelism harms | 📰; §2; §8 |
| SQL query example | Example `SUM(cost)` query with keys | §4 running example |
| Stats are huge | Metadata can be TBs at PB scale | 📰; §2 |
| LSM forests | Versioned data, deltas, compaction | 📰; §5.1 |
| B-tree subtree stats | Nodes store summary counts | 📰; §5.3 |
| Partitioning as forest split | Partition across B-trees/deltas | 📰; §5.2 |
| “Good enough” + error estimate | Stop when equal enough under bound | 📰; §5.4 |
| Drill down idea | Refine only where needed | 📰; §5.5 |
| Sampling baseline | Prior sampling-based work | §7 alternatives |
| Speedup claim | Progressive faster, more gain with more machines | §5.7; §6 |
| Conclusion | Simple tree traversal becomes critical at scale | §11 patterns |
| Acknowledgements | Contributor list | Mentioned briefly (not technically relevant) |

## References

- [Answering billions of reporting queries each day with low latency](https://research.google/blog/answering-billions-of-reporting-queries-each-day-with-low-latency/) (Google Research Blog, Oct 20, 2023)
- [Progressive Partitioning for Parallelized Query Execution in Google’s Napa](https://www.vldb.org/pvldb/vol16/p3475-sankaranarayanan.pdf) (PVLDB 16(12), 2023)
