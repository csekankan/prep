# The search for speed in Figma (OpenSearch) — Explained

> **Source:** [The search for speed in Figma](https://www.figma.com/blog/the-search-for-speed-in-figma-opensearch/) · Figma (Scott Laird) · 2024-10-10  
> **Related sources used:** [OpenSearch Search API (`took`, `phase_took`)](https://docs.opensearch.org/latest/api-reference/search-apis/search/) · [OpenSearch blog: coordinator-node latency monitoring](https://opensearch.org/blog/using-search-latency-monitoring/)  
> **Access notes:** Fully accessible via WebFetch. (Images omitted by extractor; all technical text was accessible.)  
> **Reading time:** ~55–80 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

Figma’s search team spent months chasing a confusing performance story: the product felt slow, but their dashboards said OpenSearch was “fast.” The post (by **Scott Laird**, Oct 2024) is a debugging narrative about **measuring the right thing**, then optimizing the true bottlenecks across the end-to-end search API.

Here’s the story as the blog tells it, including every concrete number the blog reports:

1. **The mismatch: p99 ~1 second vs “average search” ~8 ms.**  
   Datadog’s OpenSearch integration reported an “average search” of about **8 ms**, while Figma’s own API p99 was **almost 1 second**.

2. **They instrumented the whole pipeline and found the OpenSearch call wasn’t 8 ms at all.**  
   After adding metrics and traces around major blocks of the search code, they saw:
   - OpenSearch “8 ms” vs their OpenSearch library call wrapper: **~150 ms average**, **200–400 ms p99**, and **>40 ms minimum**.  
   - Lots of time spent in **pre-processing** (building queries/filters) before talking to OpenSearch.  
   - Even more time spent in **post-processing** (permission checks) after getting results back.  
   - Big time-of-day variance: at peak times, they were **hundreds of milliseconds** slower than weekends.

3. **The root cause: they were reading a per-shard average metric, not the end-to-end distributed query time.**  
   OpenSearch executes searches via a **coordinator node** that fans out shard-level searches to worker/data nodes (**query phase**), then gathers/sorts and fetches details (**fetch phase**).  
   The “8 ms” was the **single-shard average query time**. In their initial config there could be **~500 per-shard queries per user query**, so end-to-end latency can be large even when the per-shard average looks tiny.

4. **They discovered the only “overall query time” number is `took` in the search response.**  
   After digging through docs and asking AWS, they learned OpenSearch metrics/logs didn’t expose overall coordinator query time. The only place was the API response’s **`took`** field (ms). They started parsing `took` into monitoring, which mostly matched their wrapper timing.

5. **The key attribution: OpenSearch was <30% of total API time.**  
   Once measured correctly, they found they spent **less than 30%** of total query API time waiting on OpenSearch. The larger costs were:
   - **Pre-processing**: fetch which files the user can access and build an OpenSearch filter clause.  
   - **Post-processing**: verify permissions on every returned file (defense-in-depth).

6. **They sped up permissions work (the real bottleneck).**  
   - Reordering permission evaluation could produce the same results faster.  
   - A surprising hotspot was **Ruby runtime type-safety checking**; disabling the most intrusive checks gave substantial speedups.

7. **A cross-cutting win: fixing DB connection pooling/thread initialization.**  
   They saw “oddly slow” DB queries: the DB and proxy were fast, but issuing queries sometimes took **tens of milliseconds**. Root cause: expensive per-thread DB connection setup/teardown plus a pool that wasn’t large enough. Fixing it sped up search and “across all Figma,” and made parallel DB reads reliably beneficial.

8. **Then they tuned OpenSearch using repeatable load tests (and a Go benchmark).**  
   OpenSearch profiling showed most queries only examined a **few hundred docs per shard** because their filters were effective and the optimizer used them well — so query DSL wasn’t the issue.  
   They built non-prod clusters and a load-testing harness. `opensearch-benchmark` wasn’t consistent for their needs and didn’t emphasize server-side `took`, so they wrote a benchmark tool in **Go**.

9. **The OpenSearch-side results (numbers):**
   - **Shard count**: **450 → 180** shards (a **60% reduction**) gave **>50%** boost in maximum query rate before extra latency set in; median latency improved too because coordinators merged fewer shard responses.  
   - **Index size**: reduced **50%**, then an additional **90%** (stripping unused data) **without measurable relevancy impact**. Smaller indexes improved disk cache hit rate and predictability; after the extra 90% cut, the dataset fit in the OS disk cache.  
   - **Node sizing**: nodes with **1/3 the CPU** and **25% more RAM** were about **half the price per node** and slightly faster even before index/shard changes.  
   - **zstd**: not a major win but didn’t hurt.  
   - **Concurrent segment search**: never a win; added latency even at low load and got worse under higher load.

10. **Overall outcome (as stated by the blog):**  
    Figma lowered API latency about **60%**, increased max QPS by at least **50%**, and reduced total cost by **>50%** by fixing observability, removing app-side bottlenecks, shrinking indexes, and choosing configurations that matched their latency-sensitive workload.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Figma | The product/company running the search system described. |
| Search API | The backend API that powers user search in the product, not just OpenSearch itself. |
| Search p99 | 99th percentile end-to-end latency for the Search API, a tail-latency UX metric. |
| OpenSearch | Elasticsearch-compatible search engine (AWS-managed in Figma’s deployment). |
| Elasticsearch | The predecessor search engine version Figma migrated from. |
| AWS managed OpenSearch service | Amazon-operated OpenSearch clusters; Figma’s search runs inside AWS infrastructure. |
| License change (2021) | The event that led to OpenSearch being forked from Elasticsearch, complicating upgrades. |
| Datadog | Observability vendor whose integration reported a misleading “average search” metric. |
| “Average search” metric | The ~8 ms metric Figma initially trusted, later found to be per-shard average time. |
| Metric mismatch | Situation where dashboards disagree with user-visible reality, usually due to measuring different things. |
| Instrumentation | Adding timing/metrics/traces inside the app to pinpoint where time is spent. |
| Tracing | Per-request span breakdown that shows where an individual slow query spent time. |
| Coordinator node | OpenSearch node that receives the query, fans out to shards, and merges results. |
| Worker/data node | Node that executes shard-level search work for its shards. |
| Shard | A partition of an index; a single query can hit many shards. |
| Per-shard average | Average shard time, which can look small even when end-to-end is slow. |
| Fan-out / fan-in | Sending work to many shards and later merging results at the coordinator. |
| Query phase | Distributed phase where shards execute the query and return candidate matches. |
| Fetch phase | Phase that fetches document fields/details for top results from shards. |
| `took` | Search API response field reporting overall coordinator-side time to answer the query (ms). |
| Search thread pool / queueing | Internal OpenSearch resource limits that can cause shard work to queue under load. |
| Pre-processing | Work before OpenSearch, like building permission filters and query DSL. |
| Filter clause | A query constraint that excludes documents the user shouldn’t see, reducing work per shard. |
| Post-processing | Work after OpenSearch, like verifying permissions on returned results. |
| Permissions system | Logic enforcing who can see which files, and a major cost center in the pipeline. |
| Defense-in-depth | Using both pre-filtering and post-verification so one bug doesn’t leak data. |
| Ruby | Language used in parts of the permissions/post-processing pipeline. |
| Runtime type checking | Ruby-level type-safety checks that added overhead; disabling the worst parts improved latency. |
| Database (DB) | Backend DB used during pre-processing/permissions; not OpenSearch. |
| Load balancing proxy | Proxy layer between the app and DB; ruled out as the bottleneck in the blog. |
| Connection pool | Reusable DB connection pool; misconfiguration caused per-thread setup costs. |
| Thread initialization | Per-thread DB connection setup/teardown that made “issuing queries” slow. |
| Query profiler | OpenSearch tool showing where the engine spends time per query. |
| Query optimizer | OpenSearch logic that can exploit selective filters to avoid scanning most docs. |
| Relevancy | Search quality, distinct from latency; index trimming had to avoid harming it. |
| Index size | Amount of data stored in OpenSearch; shrinking it improved caching and cost. |
| Disk cache hit rate | How often reads are served from OS cache rather than disk, affecting tail stability. |
| OS disk cache / page cache | OS-managed cache that can make a dataset “feel in-memory” when it fits. |
| Load testing | Running controlled experiments on non-prod clusters to measure config impacts. |
| `opensearch-benchmark` | Official benchmark tool Figma tried; not ideal for their randomized `took`-focused tests. |
| Go benchmark tool | Figma’s custom benchmark harness written quickly to generate repeatable query load. |
| QPS | Queries per second, a throughput metric; Figma reports ≥50% improvement in max sustainable QPS. |
| P50 | Median latency; improved when shard count was reduced because coordinator overhead dropped. |
| zstd | Zstandard compression option in OpenSearch; tested and found not a major win for this workload. |
| Concurrent segment search | OpenSearch feature to parallelize segment searching; tested and found harmful here. |
| Node shape / instance type | CPU/RAM configuration of OpenSearch nodes; Figma found “more RAM, less CPU” was better. |
| Cost reduction | Reported outcome: >50% lower total cost after multiple improvements. |

## TL;DR (5 bullets max)

- 📄 Figma’s search p99 latency was ~1s, yet Datadog’s OpenSearch integration suggested “average search” was ~8ms. The root cause: they were looking at the **wrong metric** (single-shard average), not end-to-end coordinator latency.  
- 📄 OpenSearch doesn’t expose an “overall query time” metric by default; Figma parsed the `took` field from the Search API response to measure coordinator-side wall-clock latency.  
- 📄 They discovered OpenSearch was <30% of total API time; **pre-processing** (building permission filters) and **post-processing** (verifying permissions on results) dominated. Fixes included reordering permission evaluation and disabling expensive Ruby runtime type checks.  
- 📄 A surprising systemic bug: DB queries were slow to *issue* due to thread connection-pool initialization; fixing the pool made parallel reads pay off and sped up search and other systems.  
- 📄 OpenSearch-side wins came from **shrinking index size** dramatically (50% then additional 90% without relevancy impact) and **reducing shard count** (450 → 180) which improved both throughput and latency.

## 1. Prerequisites — concepts you need first

### How OpenSearch executes a search (query phase vs fetch phase)
📄 When OpenSearch receives a query, it hits a **coordinator node** which fans out to shards on worker/data nodes (query phase), then gathers/sorts results and fetches top documents (fetch phase). (From the source)

🧠 Two core phases:
- **Query phase**: run the query, compute candidate doc IDs/scores on each shard.
- **Fetch phase**: retrieve stored fields / `_source` for top docs and assemble response.

### What the `took` field measures
📄 The Search API response includes `took`: milliseconds from when the coordinating node receives the request until it’s ready to send the response (includes shard comms, queueing in search thread pool, and search execution; excludes network transmission). ([OpenSearch docs](https://docs.opensearch.org/latest/api-reference/search-apis/search/))

### Why “per-shard averages” can be misleading
🧠 If your query hits hundreds of shards, “average shard time” can be small while the total coordinator time is large because:
- fan-out/fan-in overhead exists,
- not all shards run in perfect parallel (thread pools, queueing),
- the slowest shards dominate tail latency,
- and coordinator work itself (merge/sort) is real.

## 2. The problem

### Context
📄 Figma migrated from an older Elasticsearch version to AWS-managed **OpenSearch** (Elasticsearch fork after 2021 license change). Compatibility is high, but differences accumulated, making migration challenging. (From the source)

### The symptom: metrics contradicted reality
📄 Datadog’s native OpenSearch integration suggested “average search” ~8ms, but Figma’s API p99 latency was almost **1 second**. (From the source)

📄 After adding instrumentation, they observed:
1) OpenSearch API calls averaged ~150ms; p99 200–400ms; minimum >40ms.  
2) They spent significant time **building queries** before calling OpenSearch.  
3) They spent even more time in **permissions post-processing**.  
4) Performance varied widely with time of day (peak slower). (From the source)

### Root cause of the 8ms confusion
📄 The “8ms” metric was **single-shard average query time**, not overall query time. Their queries could fan out to ~500 per-shard queries. OpenSearch’s metrics/logs didn’t track overall query time; the only place was the Search API response `took`. (From the source)

## 3. The solution at a glance

```mermaid
flowchart LR
  UI["User action (search box)"] --> API["Figma Search API"]
  API --> Pre["Pre-processing (permission filter build)"]
  Pre --> OS["OpenSearch query (coordinator `took`)"]
  OS --> Post["Post-processing (permission verification)"]
  Post --> API --> UI

  subgraph Metrics["Key metrics to track"]
    Took["OpenSearch `took` (coordinator)"]
    App["End-to-end API latency (p50/p95/p99)"]
    Split["Pre vs OS vs Post timing"]
  end
```

📄 They fixed the investigation first: instrument everything and measure the right backend metric (`took`). Then they improved the true bottlenecks: permissions system, DB connection setup, and finally OpenSearch/index configuration. (From the source)

## 4. How it works — step by step

### Running example: why 8ms can hide 400ms
💭 Suppose:
- an index has 500 shards,
- per-shard query time averages 8ms,
- and the coordinator can run only 50 shard searches concurrently due to thread pools.

Then even if all shards are identical, the coordinator must run 10 “waves” of shards:
- \(10 \times 8\text{ms} = 80\text{ms}\) just for shard compute,
plus fan-out, queueing, merge, and fetch. It’s easy to land at ~150ms.

📄 Figma’s real numbers: OpenSearch said ~8ms, but their observed client-side wrapper was ~150ms average, p99 200–400ms. (From the source)

### 4.1 Fix measurement: parse `took`
📄 Because OpenSearch didn’t provide an overall latency metric in metrics/logs, they parsed the `took` field from each response and monitored it. This mostly matched their timing around OpenSearch API calls. (From the source; definition: [OpenSearch Search API docs](https://docs.opensearch.org/latest/api-reference/search-apis/search/))

### 4.2 Attribution: discover OpenSearch wasn’t the majority
📄 They found they spent **<30%** of total API time waiting on OpenSearch; pre-processing and post-processing took more. (From the source)

### 4.3 Fix permissions post-processing
📄 With the permissions team, they sped up post-processing by:
- evaluating permission checks in a different order (same results, less time),
- disabling the most intrusive parts of runtime type safety checking in Ruby (big speedups). (From the source)

### 4.4 Fix DB thread/connection initialization
📄 They observed slow DB query issuance (tens of ms) even though DB and proxy were fast. Root cause: connection pool wasn’t large enough; per-thread setup/teardown was expensive and unnecessary. Fixing this produced big speedups across search and other Figma systems, and made parallel DB reads more consistently beneficial. (From the source)

### 4.5 Validate OpenSearch queries weren’t the issue
📄 Using OpenSearch query profiler, they discovered most queries only examined a few hundred docs per shard because pre-processing filters removed most inaccessible files and OpenSearch’s optimizer used that effectively. So query DSL wasn’t the bottleneck. (From the source)

### 4.6 Tune configuration with load testing
📄 They built load-testing clusters and wrote a Go benchmark tool because `opensearch-benchmark` didn’t give consistent results and didn’t emphasize `took`. (From the source)

Key wins from testing:
- 📄 Too many shards: 450 → 180 (60% reduction) increased max QPS before latency blow-up by >50%, and improved median latency too. (From the source)
- 📄 Index size reductions: cut 50%, then cut another 90% without measurable relevancy impact; smaller data improved disk cache hit rate and predictability; after the 90% reduction the dataset fit in OS disk cache. (From the source)
- 📄 AWS sizing advice wasn’t right for their latency-sensitive doc search; fewer larger shards outperformed many small shards. (From the source)
- 📄 Node shape: less CPU, more RAM was cheaper and slightly faster. (From the source)
- 📄 zstd wasn’t a major win but didn’t hurt; concurrent segment search was never a win. (From the source)

## 5. Deep dive — internals

### 5.1 What actually happens on the coordinator
📄 Coordinator node responsibilities (from the source):
- fan out query to shards,
- gather partial results,
- sort/merge,
- fetch additional fields for top docs,
- return results to client.

🧠 Coordinator overhead grows with:
- number of shards hit,
- size of top-k,
- complexity of sort/aggregations,
- and network + queueing.

This is why “shard count” is a first-order latency lever, not a detail.

### 5.2 Why `took` is the right metric for this debugging phase
📄 `took` covers coordinator-side wall-clock time excluding network transmission. (OpenSearch docs)

🧠 It’s especially useful because it:
- includes queueing in OpenSearch thread pools,
- is less sensitive to client-side artifacts (GC pauses in your app),
- and is directly comparable across clusters/configurations.

### 5.3 Pre-processing and post-processing: why search systems often spend most time outside the search engine
📄 Figma’s pre-processing fetches info about which files the user can access and builds an OpenSearch filter clause that mostly excludes files they can’t access. Post-processing then verifies permissions on every returned file. (From the source)

🧠 Why teams do both:
- Pre-filtering improves performance and reduces data exposure risk.
- Post-verification is defense-in-depth: protects against filter bugs, stale permissions, or index inconsistencies.

🧠 But it’s easy for post-processing to dominate cost if:
- permission logic is complex,
- result sets are large,
- or implementation overhead (like runtime type checks) is heavy.

### 5.4 Why shrinking index size improved latency stability
📄 Cutting index size improved disk cache hit rate and made performance more predictable; after the additional 90% cut the dataset fit in OS disk cache. (From the source)

🧠 Intuition:
- If your hot working set fits in page cache, you avoid unpredictable disk reads.
- Tail latency often collapses when you eliminate cache-miss variance.

## 6. Scaling & performance math

### 6.1 Shards vs coordinator overhead (worked reasoning)
📄 Initial configuration could send up to ~500 per-shard queries per user query. (From the source)

💭 Hypothetical coordinator overhead model:
- fan-out cost per shard request: 0.05 ms (serialization + dispatch),
- merge cost per shard response: 0.05 ms,
- 500 shards ⇒ 50 ms overhead just in coordination,
before shard compute and fetch.

Even if these constants differ, the linear-in-shards term is real, which explains why 450→180 shards helps both throughput and p50.

### 6.2 Why fewer larger shards can be better for doc-search latency
📄 AWS guidance (keep shards <50GB; ~1 shard per 1.5 CPUs) didn’t match their workload; fewer larger shards performed better. (From the source)

🧠 For latency-sensitive document search with strong filters:
- per-shard doc counts searched can already be small,
- so shard compute isn’t the bottleneck,
- coordinator overhead is.

## 7. Design decisions & alternatives

| Approach | Pros | Cons |
| --- | --- | --- |
| 📄 Parse `took` + instrument pipeline | Correct latency attribution | Requires app changes; still limited phase visibility |
| Use `phase_took=true` / profiling | More phase breakdown | Extra overhead; must sample | 
| Heavy pre-filter + post-verify | Safer permissions | Can dominate latency |
| Push ACLs into index (per-doc ACL field) | Faster queries, less app work | Index bloat; ACL updates expensive |
| Fewer shards | Lower coordinator overhead | Larger shard recovery time; rebalancing costs |
| Smaller indexes | Better cache, stability | Risk losing relevancy if you remove needed fields |

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
| --- | --- | --- | --- | --- |
| Wrong latency metric | p99 high but “search is fast” dashboards | Slow search persists | Instrument `took` + tracing | Metrics hygiene reviews |
| Permissions regression | Increased post-processing time | Latency + correctness risk | Roll back; reorder checks | Perf budgets + unit tests |
| Connection pool exhaustion | Slow query issuance; thread stalls | Latency spikes | Increase pool; fix init | Thread-safe pool sizing; load testing |
| Shard explosion over time | Increased coordinator overhead | Higher latency + lower QPS | Re-shard; reduce indexes | Shard-count SLO; capacity planning |
| Cache misses (working set too big) | Variance increases | Unstable latency | Shrink index; add RAM | Keep hot dataset in cache; alert on hit rate |

## 9. Critical evaluation

### Strengths
- 📄 They started with measurement correctness, not guesses. (From the source)
- 📄 They discovered the real bottleneck was outside OpenSearch (<30% time in OS). (From the source)
- 📄 They validated changes with purpose-built load testing. (From the source)

### Weaknesses / tradeoffs
🧠
- Parsing `took` is necessary but not sufficient; long-term you want phase-level metrics (`phase_took`) and coordinator insights.
- Cutting index size “without relevancy impact” requires strong offline evaluation; the post says no measurable impact, but doesn’t detail methodology.

## 10. Interview angle (Staff / Principal)

### How to present this story
Present it as an investigation:
- Identify metric mismatch.
- Fix observability (parse `took`, add spans for pre/post).
- Move effort to true bottleneck (permissions + DB pooling).
- Then tune OpenSearch (shards, index size, node shape).

### Follow-up questions with model answers

1) **Why did Datadog say 8ms while your app saw 150ms?**  
📄 Because the 8ms metric was per-shard average time, not coordinator end-to-end query time. (From the source)

2) **Why is `took` more reliable for backend search latency?**  
📄 It measures coordinator-side wall-clock time from request receipt to response readiness, excluding network transmission. ([OpenSearch docs](https://docs.opensearch.org/latest/api-reference/search-apis/search/))

3) **What changes improved performance the most?**  
📄 Fixes spanned multiple layers: permissions post-processing optimizations, DB pool/thread initialization fix, shard-count reduction, and index-size reduction. (From the source)

### Common mistakes
- Spending weeks tuning shards before verifying you’re measuring the correct metric.
- Assuming “search engine latency” is the whole story; permission checks and query construction can dominate.
- Treating shard count as purely a throughput choice; it directly impacts latency via coordination overhead.

## 11. Key insights & reusable patterns

- First, make metrics match reality—**measurement is part of the system**.
- Attribute latency across stages (pre/search/post) before optimizing.
- In distributed query engines, **shard fan-out** is a major tail-latency driver.
- Shrinking the working set to fit cache can dramatically stabilize p99.

## 12. Common misconceptions

- “If the search engine is fast, the API is fast.”  
📄 Figma spent <30% time in OpenSearch; the rest was in their own pipeline. (From the source)

- “More shards always means faster queries.”  
📄 For their workload, fewer shards improved both throughput and p50 latency by reducing coordinator overhead. (From the source)

## 13. Revision cheat sheet

- **Metric fix**: per-shard timing misled; parse `took` for coordinator latency.  
- **Attribution**: pre/post permissions work dominated.  
- **Fixes**: reorder permission checks; disable heavy Ruby runtime type checks; fix DB pool/thread init.  
- **OpenSearch tuning**: shrink index (50% then +90%); reduce shards (450→180); pick RAM-heavier node shapes; cache-friendly dataset.  
- **Outcome**: 📄 ~60% lower API latency, ≥50% higher max QPS before extra latency, >50% lower cost. (From the source)

## 14. Self-test questions

1) What is the difference between per-shard average latency and coordinator `took`?  
<details><summary>Answer</summary>
Per-shard average measures individual shard query times; `took` measures the coordinating node’s overall wall-clock time for the full search request (fan-out, queueing, query+fetch, merge), excluding network transmission.
</details>

2) Why did reducing shard count improve both throughput and median latency?  
<details><summary>Answer</summary>
It reduced coordinator fan-out/fan-in overhead and queueing, lowering per-request coordination work even at moderate load.
</details>

3) Why do systems often do both pre-filtering and post-verification for permissions?  
<details><summary>Answer</summary>
Pre-filtering improves performance and reduces exposure risk; post-verification provides defense-in-depth against filter bugs, stale permissions, or index inconsistencies.
</details>

## References

- Figma: [The search for speed in Figma](https://www.figma.com/blog/the-search-for-speed-in-figma-opensearch/)  
- OpenSearch docs: [Search API (`took`, `phase_took`)](https://docs.opensearch.org/latest/api-reference/search-apis/search/)  
- OpenSearch blog: [Coordinator-node latency monitoring](https://opensearch.org/blog/using-search-latency-monitoring/)
