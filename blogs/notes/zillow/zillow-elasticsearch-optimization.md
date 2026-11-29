# Optimizing Elasticsearch for Low Latency, Real-Time Recommendations (Zillow) — Explained

> **Source:** [Optimizing Elasticsearch for Low Latency, Real-Time Recommendations](https://www.zillow.com/tech/optimizing-elasticsearch/) · Zillow · 2022-08-15
> **Concept:** 01-search-and-autocomplete
> **Related sources used:** [Elasticsearch docs: `doc_values`](https://www.elastic.co/guide/en/elasticsearch/reference/current/doc-values.html), [Elasticsearch docs: Near real-time search (refresh, segments)](https://www.elastic.co/guide/en/elasticsearch/reference/current/near-real-time.html)
> **Access notes:** The full post text was accessible. The fetched content did not include an author name, so attribution is “Zillow Front Porch”.
> **Reading time:** ~50 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: Zillow uses **personalized recommendations** in multiple places: blended into search results, as recommendation modules on a Home Detail Page, and in personalized collections (like a mobile updates tab). Because these render during page loads, recommendation APIs must be **low latency**.

📄 From the source: Zillow historically relied heavily on **batch** pipelines for many recommendation experiences (except personalized search results). In 2022, they focused on generating **most recommendations in real time** so they can include:
- Newly listed homes (fresh inventory)
- The most up-to-date user preferences

📄 From the source: Their real-time recommendation architecture uses:
- **Java and Python** services
- **Redis** as a distributed cache
- **Elasticsearch** for candidate generation
- A streaming data architecture that updates listings and user profiles in near real time (not shown in their diagram)

📄 From the source: They chose Elasticsearch as their listing backend because they need **custom relevance sorting for each request** (personalized scoring).

📄 From the source: When a request hits their real-time recommendation service (`rt-recs`), it does:
1. **Check Cache** (Redis): return a cached response if possible.
2. **Get User Profile**: request a near-real-time user profile from a dedicated service.
3. **Candidate Generation** (Elasticsearch): build an Elasticsearch request using profile + request args (location, price, etc.) + config.  
   Elasticsearch must return a maximum of **100 candidates** from approximately **1.3 million listings**. The relevance score is based on a **linear model** derived from the user profile.
4. **Score Candidates**: a Python “relevance scorer” reranks and typically returns **< 10** recommendations.
5. **Write to Cache**: cache the response (when applicable).

📄 From the source: Every stage has a **Hystrix circuit breaker timeout** to enforce the SLA. The request spends the largest portion of time in **candidate generation**, which historically caused the most bottlenecks/timeouts.

---

📄 From the source: Zillow breaks down an Elasticsearch request into:
- **Queue**: waiting if all search threads are busy
- **Query**: find matching document IDs and compute scores
- **Fetch**: load the requested document fields for the top hits

📄 From the source: Consistently long queues or thread pool rejections point to a **capacity issue**.

📄 From the source: In addition, end-to-end time includes **network latency** between `rt-recs` and the Elasticsearch cluster (affected by location and payload size).

📄 From the source: Zillow used `GET /_stats/search` to estimate average query vs fetch time from cumulative totals (since last restart). Their cluster showed a **40%–60% split** between average query and fetch time, suggesting fetch optimizations could pay off.

📄 From the source: A high share of time in fetch can indicate slow disks, document enrichment during fetch (not applicable for them), or returning many/large documents.

---

📄 From the source: Zillow discusses three ways Elasticsearch can fetch fields:
- **`_source`**: the original JSON document indexed. You can “filter” it, but Elasticsearch still reads the whole `_source` then filters. Default behavior.
- **Stored fields**: stored on disk per document ID; accessing a later field can require skipping earlier fields.
- **Doc values**: on-disk **columnar** storage (values for a field stored consecutively). Supported for many field types; not for text-like fields.

📄 From the source: Rule of thumb they present:
- If you need most of the document, fetching `_source` is best.
- If you need only a small number of fields, doc values are most efficient.
- Stored fields are a tradeoff between the two extremes.

📄 From the source: Zillow switched production fetches from `_source` to doc values and saw significant improvements:
- `rt-recs` CPU decreased **38.7%**
- Elasticsearch dropouts decreased **54.7%**
- Relevance scorer dropouts decreased **44.1%**
- Total dropouts decreased **2.5%**
- End-to-end latency decreased by **11.5% / 14.6% / 22.2% / 25.6%** at **p50 / p75 / p95 / p99**
- Reduced payload size implied forecasted AWS data transfer cost savings

📄 From the source: They show latency before rollout, during a 50% A/B test, and at full rollout.

---

📄 From the source: Zillow describes Elasticsearch caches:
- **Filesystem (page) cache**: OS-level caching of disk reads; Elasticsearch relies heavily on it, so guidance is to reserve at least half of system memory for it.
- **Request cache**: per-shard full-response caching. Zillow didn’t use it because they already cache full responses in Redis.
- **Query cache**: caches parts of a query (bitsets of matching documents). Enabled by default and uses **10% of heap**.

📄 From the source: Zillow’s UI design creates cacheable ranges (dropdowns/suggested values like common price ranges). They report ~**63%** average query cache hit rate and view stats via `GET /_stats/query_cache?human`.

---

📄 From the source: Zillow highlights a tradeoff: indexing performance vs search performance. For their use case, **very low latency** recs matter more than perfect consistency, so they accept slightly stale data (e.g., a price update not immediately reflected).

📄 From the source: Updates arrive via streaming architecture, including new/updated listings and enrichment updates (home insights, popularity score, predicted time-to-sell). They rate limit updates and use the **bulk processor** to batch indexing. Too large a bulk size causes memory pressure; they found an optimal bulk size empirically via load tests.

📄 From the source: They increased **refresh interval** (default is **1s**) because refresh invalidates query cache and they didn’t need immediate search visibility.

📄 From the source: Conclusion: by load-testing and tuning fetch type, caching, and indexing settings, they adapted Elasticsearch for low-latency real-time recommendations with customized relevance scoring.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| `rt-recs` | Zillow service orchestrating cache, profile lookup, candidate generation, and reranking. |
| Candidate generation | Fast first-stage retrieval: get a small set of plausible listings (≤100) from a large corpus. |
| Elasticsearch | Distributed search engine used here to retrieve and partially score listing candidates. |
| Lucene | Search library under Elasticsearch. Its segment + refresh model shapes performance. |
| Redis | Distributed cache storing full recommendation responses. |
| User Profile Service | Service returning near-real-time user preference features. |
| Linear model | Weighted-sum scoring used to influence relevance (personalization). |
| Custom relevance sorting | Per-request ranking behavior (varies by user profile) rather than global rank. |
| SLA | Latency/availability targets the pipeline must meet. |
| Hystrix | Library providing timeouts/circuit breakers to prevent cascading failures. |
| Circuit breaker | Stops calling a slow/failing dependency, returning fallback to protect the system. |
| Search thread pool | Elasticsearch worker threads that run search work; saturation causes queueing. |
| Queue phase | Waiting time before a search thread starts processing. |
| Query phase | Work to compute matches + scores and choose top doc IDs. |
| Fetch phase | Work to load requested fields and build the hits payload. |
| Payload size | Bytes transferred; larger payloads increase network + parse overhead. |
| `_source` | Original indexed JSON document. Convenient but often heavy to fetch/parse. |
| Source filtering | Returning only parts of `_source`, but ES still reads full `_source` then filters. |
| Stored fields | On-disk stored values per document. Alternative to `_source` fetching. |
| Doc values | On-disk columnar values per field, efficient for accessing selected fields. |
| Columnar storage | Layout storing values for the same field together across docs (good locality). |
| Filesystem/page cache | OS memory cache of disk pages; crucial for Lucene segment reads. |
| Request cache | ES cache of full responses per shard (unused here due to Redis). |
| Query cache | ES cache of reusable filter results (bitsets) for common query parts. |
| Bitset | Bitmap of matching docs for a filter; reusable and cheap to AND/OR. |
| Refresh | Operation that opens new segments, making indexed docs visible to search. |
| Segment | Immutable Lucene index piece. Searches run over many segments. |
| Bulk processor | Client-side helper that batches indexing operations into bulk requests. |
| Refresh interval | How often refresh happens automatically (default 1s). |
| Percentiles (p50/p95/p99) | Latency distribution metrics; p99 reflects tail behavior and overload risk. |
| Dropouts | Requests that fail or time out (often due to overload/tail latency). |
| A/B rollout (50%) | Deploying a change to 50% traffic to measure impact before full rollout. |

## TL;DR (5 bullets max)

- **Zillow decomposed ES latency into queue/query/fetch** and saw a **40%–60%** query/fetch split, which made fetch a top optimization target.
- **Switching fetch from `_source` → doc values** cut payload + JSON parsing, reducing **CPU (-38.7%)**, **dropouts**, and **end-to-end latency (-11.5% to -25.6%)**.
- **They rely on the OS filesystem cache** and **Elasticsearch query cache** (reported **63% hit rate**); they skip ES request cache because Redis caches full responses.
- **They accept slight staleness** (refresh interval > 1s) to reduce cache churn and improve performance.
- **They tune indexing throughput** via bulk size (empirically) and rate limiting, to protect search latency.

## 1. Prerequisites — concepts you need first

### Inverted index vs field-value access

**What it is:** Search uses an inverted index (term → docs). Fetching fields needs doc/field → value access.

**Why it matters here:** Zillow’s bottleneck was in the “field retrieval” side, not necessarily the “find matching docs” side.

**How it works (tiny example):** “Seattle” lookup returns doc IDs fast. But to send candidates downstream, you must read fields (price, beds, IDs). If you read full JSON `_source` for each doc, you pay heavy bytes + parse cost.

### Lucene segments and refresh (near real-time)

**What it is:** Lucene writes new data into new **segments**. Elasticsearch **refresh** opens segments for search, making docs visible in near real time.

**Why it matters here:** Refresh impacts both freshness and performance/caches.

📄 From the related docs: default refresh is ~1s (only for indices recently searched); refresh is cheaper than a full commit but still introduces churn.

**How it works (tiny example):**

💭 Assumption / hypothetical: refresh interval is 5s. A new listing arrives at `t=0.2s`.

```text
t=0.2s  index request accepted, listing is in in-memory buffer
t=1.0s  user searches, listing still invisible (no refresh yet)
t=5.0s  refresh runs, new segment opened, listing becomes searchable
```

This is the “slightly stale but fast” trade Zillow says they accept.

### The queue/query/fetch breakdown

**What it is:** A request may wait (queue), compute matches/scores (query), and then load fields (fetch).

**Why it matters here:** Optimizing fetch only helps if fetch is meaningful in your latency budget, which Zillow confirmed.

**Worked check:** `GET /_stats/search` gives totals for query and fetch; average = total time ÷ total count.

**How it shows up (tiny example):**

| Symptom you see | Likely dominating phase | Typical cause |
|---|---|---|
| High queue length, rejections | Queue | Not enough capacity, expensive queries |
| CPU high, but queue stable | Query | Heavy scoring, too many clauses |
| Network bytes large, parse CPU high | Fetch + client parse | Fetching large `_source` payloads |

### `_source` vs stored fields vs doc values

**What it is:** Three representations for returning fields:
- `_source` is the original JSON blob.
- Stored fields are per-doc stored values.
- Doc values are per-field columnar values.

**Why it matters here:** Zillow needed a small set of fields for ≤100 candidates, so doc values fit.

**How it changes cost (tiny example):**

💭 Assumption / hypothetical:
- `_source` per listing is 5 KB
- Minimal doc-values fields per listing are 300 B
- Need 100 candidates

Then payload is roughly:
- `_source`: \(100 \times 5\text{ KB} = 500\text{ KB}\)
- doc values: \(100 \times 300\text{ B} = 30\text{ KB}\)

That difference is exactly the kind of “fetch + parse” savings Zillow reports.

### Field types and doc values support (the practical constraint)

**What it is:** Doc values work best for “structured” fields (numbers, dates, keywords). Many text-oriented fields don’t have doc values enabled by default or aren’t supported the same way.

**Why it matters here:** Zillow’s optimization assumes the candidate payload is mostly structured fields (IDs, prices, geo, counts). If your reranker needs long descriptions or other text blobs, you may still need `_source` (or redesign what stage 1 returns).

📄 From the related docs: doc values are supported on most field types, but there are exclusions and defaults that depend on field type.

**Tiny example (field mapping):**

| Candidate field | Likely ES field type | Doc-values friendly? |
|---|---|---|
| `listing_id` | `keyword` | Yes |
| `price` | `long` | Yes |
| `beds` | `short` / `integer` | Yes |
| `lat, lon` | `geo_point` | Yes |
| `description` | `text` | Often no (or not enabled by default) |

### Cache layers in search systems

**What it is:** OS page cache, engine caches (query cache/request cache), and app caches (Redis).

**Why it matters here:** Zillow uses Redis for full responses, so ES request cache provides little value; query cache still helps common filters.

**How the layers stack (tiny sketch):**

```text
Disk segments -> OS filesystem cache -> Elasticsearch -> rt-recs -> Redis (full responses)
                     |-> ES query cache (bitsets on heap)
```

### Tail latency, timeouts, and “dropouts”

**What it is:** Tail latency (p95/p99) reflects overload, queueing, and GC pauses. Timeouts can convert tails into failures.

**Why it matters here:** Zillow’s change improved p99 and reduced dropouts, which is what keeps user-facing systems stable.

**Tiny example (why p99 matters):**

💭 Assumption / hypothetical: 100 requests. 99 finish in 50 ms, 1 finishes in 900 ms (GC pause + queueing).
- p50 ≈ 50 ms
- p99 ≈ 900 ms  
If your Hystrix timeout is 500 ms, that 1% becomes “dropouts”.

## 2. The problem

📄 From the source: Zillow wants real-time recommendations (fresh listings + updated preferences) **without impacting page load time**.

Key constraints in plain terms:
- Every request must retrieve personalized candidates from a large corpus (**~1.3M listings**) quickly.
- The candidate set is intentionally capped (**≤100**) to bound downstream work.
- The system has multiple dependencies (Redis, profile service, Elasticsearch, scorer), so it needs strict timeouts to avoid cascading latency.

📄 From the source: Candidate generation in Elasticsearch consumed the most time and was the biggest source of bottlenecks/timeouts.

🧠 Engineering knowledge: In two-stage recommenders, stage 1 must be fast and cheap. If stage 1 uses large payloads (full JSON `_source`), you can blow the budget even if the query is “fast enough”.

## 3. The solution at a glance

```mermaid
flowchart LR
  U[User request] --> R["`rt-recs`"]
  R -->|"cache lookup"| C[(Redis)]
  R -->|"profile lookup"| P[User Profile Service]
  R -->|"candidate generation"| E[Elasticsearch]
  R -->|"rerank"| S["Python scorer"]
  R -->|"write cache"| C
  R --> U
```

📄 From the source: The key Elasticsearch optimization was changing **what gets fetched**: instead of pulling full `_source` JSON for candidates, Zillow fetched a smaller set of fields via **doc values**, reducing fetch time, payload size, and downstream JSON parsing.

## 4. How it works — step by step

Running example:

💭 Assumption / hypothetical: user `u-123` asks for “Seattle” homes priced \$600k–\$900k with 2+ bedrooms. The UI needs results in a tight latency budget.

### Numbered flow

1. `rt-recs` receives request args + user ID.
2. `rt-recs` checks Redis for a cached response.
3. On cache miss, `rt-recs` fetches the user profile (preference features).
4. `rt-recs` builds an ES query:
   - filters: location, price range, bedrooms
   - score: a linear model derived from profile features
5. ES executes search (queue → query → fetch).
6. ES returns ≤100 candidates with only the minimal fields needed by the scorer (doc values).
7. Python scorer reranks and returns <10 recs.
8. `rt-recs` caches the response and returns it.

### Sequence diagram

```mermaid
sequenceDiagram
  participant U as User
  participant R as rt-recs
  participant C as Redis
  participant P as ProfileSvc
  participant E as Elasticsearch
  participant S as Scorer

  U->>R: Request recs
  R->>C: Cache read
  alt cache hit
    C-->>R: Cached result
    R-->>U: Response
  else cache miss
    C-->>R: Miss
    R->>P: Fetch profile
    P-->>R: Profile features
    R->>E: Search candidates
    note right of E: queue, query, fetch
    E-->>R: Candidates with minimal fields
    R->>S: Rerank candidates
    S-->>R: Top < 10
    R->>C: Cache write
    R-->>U: Response
  end
```

## 5. Deep dive — internals

### Measuring query vs fetch with `_stats/search`

In simple terms: you need proof that fetch is worth optimizing.

📄 From the source: Zillow used `GET /_stats/search` and computed average query/fetch time by dividing time totals by request totals (since last restart).

Worked mini-example (numbers are illustrative):

| Stat | Meaning | Example | Avg |
|---|---|---:|---:|
| `query_time_in_millis` / `query_total` | avg query time | 900,000 / 300,000 | 3.0 ms |
| `fetch_time_in_millis` / `fetch_total` | avg fetch time | 1,100,000 / 300,000 | 3.7 ms |

If fetch is comparable to query, optimizing fetch can move the needle.

### Why `_source` can be expensive even with filtering

In simple terms: `_source` is a big JSON blob; filtering does not avoid reading it.

📄 From the source: Elasticsearch reads `_source` then filters down to requested fields.

Bytes-and-CPU intuition (illustrative):

💭 Assumption / hypothetical:
- `_source` is 5 KB per listing
- You fetch 100 candidates

That’s ~500 KB of JSON per request, plus parsing work in `rt-recs` and the scorer.

Concrete “what changed” table:

| Approach | Bytes sent to `rt-recs` | What `rt-recs` must do |
|---|---:|---|
| Fetch `_source` | High (hundreds of KB) | Parse JSON, allocate objects, discard unused fields |
| Fetch doc values | Low (tens of KB) | Parse far less, or map a few typed fields directly |

### Stored fields vs doc values (why “layout” matters)

In simple terms: stored fields are organized around “all fields for one doc”, while doc values are organized around “one field for many docs”.

📄 From the source: Zillow explains stored fields as per-document rows (potentially requiring skipping) and doc values as columnar storage.

Mini-comparison (for “fetch 5 fields for 100 docs”):

| Method | What ES likely does | Typical cost driver |
|---|---|---|
| Stored fields | Jump to each doc’s stored row and extract fields | per-doc overhead, skipping, IO locality |
| Doc values | Read a few columns and pick values for doc IDs | sequential column reads, fewer bytes |

### Doc values: what Zillow changed and why it helped

In simple terms: doc values store field values in a columnar format so reading a small set of fields is cheaper than parsing whole JSON documents.

📄 From the source: Zillow switched from `_source` to doc values and saw big improvements in latency, CPU, and dropouts.

📄 From the related docs: doc values are built at index time and store the same values as `_source`, but columnar, optimized for efficient access.

One concrete “candidate payload” sketch:

```text
Needed for rerank: listing_id, price, beds, lat, lon, maybe 2-3 more fields

Option A: fetch full _source
  -> read + parse JSON, send many unused fields

Option B: fetch doc values
  -> read only the requested columns, send far fewer bytes
```

📄 From the source: Reported production impact from this change:

| Metric | Change |
|---|---:|
| `rt-recs` CPU | -38.7% |
| Elasticsearch dropouts | -54.7% |
| Scorer dropouts | -44.1% |
| Total dropouts | -2.5% |
| Latency p50/p75/p95/p99 | -11.5% / -14.6% / -22.2% / -25.6% |

🧠 Engineering knowledge: Smaller payloads reduce (1) ES fetch work, (2) network transfer time, and (3) client-side JSON parsing/allocation, which often reduces tail latency and timeouts.

### Caching: filesystem cache vs query cache vs Redis

In simple terms: different caches accelerate different work, and you shouldn’t enable them blindly.

📄 From the source: Zillow uses:
- OS filesystem cache heavily (reserve ~half memory)
- Redis to cache full responses (so ES request cache is unnecessary)
- ES query cache to speed up reusable filters (reported ~63% hit rate; 10% heap)

Cache placement diagram:

```mermaid
flowchart TD
  A["Lucene segments on disk"] -->|"read"| B["OS filesystem cache"]
  B --> C["Elasticsearch (query + fetch)"]
  C -->|"hits payload"| D["rt-recs"]
  D -->|"full response"| E[(Redis)]
  C -->|"bitsets for common filters"| F["ES query cache (heap)"]
```

### Indexing knobs: bulk size and refresh interval

In simple terms: indexing and searching share resources; tuning indexing can protect search latency.

📄 From the source: Zillow rate limits streaming updates and uses a bulk processor. Too-large bulk batches cause memory pressure; they found an optimal bulk size via load tests.

📄 From the source: They increased refresh interval above the default 1s to reduce query cache invalidation, since they can tolerate slight staleness.

📄 From the related docs: refresh writes buffered docs to a new segment and opens it so documents become visible to search (near real time).

Tiny worked example (freshness vs churn):

💭 Assumption / hypothetical:
- Refresh interval = 1s: a listing update becomes searchable within ~1s, but caches churn more often.
- Refresh interval = 5s: update becomes searchable within ~5s, but query-cache bitsets can stay valid longer between refreshes.

Visual of the mechanism:

```mermaid
flowchart LR
  A["Indexing buffer (RAM)"] -->|"refresh"| B["New segment opened"]
  B --> C["Search sees new docs"]
  B --> D["Query cache invalidated"]
```
## 6. Scaling & performance math

### Why payload reduction is “multiplicative”

💭 Assumption / hypothetical:
- `_source` payload per request: 500 KB (100 × 5 KB)
- doc values payload per request: 30 KB (100 × 300 B)
- savings: 470 KB/request

At 200 QPS, savings is ~94 MB/s of inter-service bandwidth (illustrative), plus a large drop in parsing CPU and allocation.

📄 From the source: Zillow observed CPU and tail latency reductions consistent with “less to fetch + less to parse”.

### 10x and 100x scale (what changes)

🧠 Engineering knowledge:
- At 10x, you’ll hit new bottlenecks: shard fanout overhead, queueing, and cache miss storms. You must keep per-request work minimal.
- At 100x, you typically redesign: more aggressive caching, tiered indices, tighter candidate caps, or different retrieval backends.

## 7. Design decisions & alternatives

### Alternative 1: stay on `_source`, but “filter harder”

🧠 Engineering knowledge: Source filtering reduces what you return, but not necessarily what ES must read. If `_source` is the cost driver, doc values or stored fields are more direct.

### Alternative 2: store a compact “candidate doc” index

🧠 Engineering knowledge: Maintain a second ES index containing only the fields needed for candidate generation/rerank input. This makes fetch cheap even if the full listing document is large. Downsides are duplication and extra write paths.

### Alternative 3: precompute candidates in batch

Pros: low online latency. Cons: staleness; misses fresh inventory/preferences. Zillow explicitly wanted real-time freshness.

### When doc values are not the answer

📄 From the source: Doc values don’t support text fields in general.  
🧠 Engineering knowledge: If your scorer needs large text fields or complex nested JSON, `_source` might be unavoidable (or you redesign features to be doc-values-friendly).

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| ES search queue grows | Queue length, thread pool rejections | Latency spikes, timeouts | Shed load, reduce candidate work | Capacity planning, cheaper queries, circuit breakers |
| Cold filesystem cache | Higher fetch time, disk IO spikes | p99 regressions | Warmup queries after restart | Rolling restarts, pre-warming |
| Bulk batches too large | JVM heap/GC metrics | Indexing failures, search regression | Reduce bulk size, throttle stream | Empirical bulk tuning, dynamic throttling |
| Refresh too frequent | Low query cache hit rate | More CPU and cache churn | Increase refresh interval | Tune per freshness need |
| Refresh too infrequent | Fresh listings missing | Stale recs | Reduce refresh interval | Hot index for new listings |
| Redis cache outage | Redis latency/errors | Downstream overload | Fail open with tighter budgets | Timeouts, circuit breakers |
| Scorer overload | Scorer latency/CPU | Timeouts/dropouts | Degrade scoring complexity | Autoscaling, candidate caps |

## 9. Critical evaluation

What’s strong:
- 📄 From the source: The change is based on phase-level measurement and validated by rollout metrics (A/B then full).
- 📄 From the source: The optimization improved multiple stages (ES fetch + network + CPU parsing).

What’s missing / what you’d ask:
- 🧠 Engineering knowledge: What fields were fetched and how were mappings configured (keyword/numeric) to enable doc values?
- 🧠 Engineering knowledge: What shard counts, replica counts, and hardware (disk type) were used? These can dominate queue/fetch behavior.
- 🧠 Engineering knowledge: How do they handle cache keying and TTLs in Redis to avoid stampedes?

## 10. Interview angle (Staff / Principal)

How to pitch it:
- “We needed fresh personalized recs on page load. We used a two-stage pipeline: ES candidate generation (≤100) + Python rerank (<10). We decomposed ES latency into queue/query/fetch and optimized fetch by switching from `_source` to doc values to reduce bytes and parsing.”

Follow-up questions (with answers):

1) Why did optimizing fetch reduce `rt-recs` CPU?  
<details><summary>Answer</summary>
Because less data is transferred and less JSON is parsed/allocated. Fetch choice changes payload size and parse overhead, not just ES internal time.
</details>

2) How would you detect a capacity issue in ES?  
<details><summary>Answer</summary>
Sustained queue growth or thread pool rejections. Also rising p99 and timeouts. These indicate the cluster can’t keep up with workload.
</details>

3) What’s the risk of increasing refresh interval?  
<details><summary>Answer</summary>
New/updated listings appear later in search results, so recommendations can be slightly stale. It’s a conscious tradeoff for performance/cache stability.
</details>

4) Why skip ES request cache if you have Redis?  
<details><summary>Answer</summary>
Redis caches full end-to-end responses (including profile/scorer work). ES request cache is per shard and may be redundant for this pipeline.
</details>

5) What metrics would you track after this change?  
<details><summary>Answer</summary>
End-to-end p50/p95/p99 latency and dropout rate, ES query/fetch times, ES queue/rejections, payload sizes, cache hit rates (Redis and ES query cache), and CPU/GC for services.
</details>

Common mistakes:
- Optimizing queries while still fetching huge `_source` payloads.
- Ignoring tail latency and timeouts in a user-facing pipeline.

## 11. Key insights & reusable patterns

- **Measure by phase**: queue vs query vs fetch points you at the right lever.
- **Bytes/request is a first-class metric** in low-latency systems.
- **Doc values are a powerful “field retrieval” optimization** when you only need a few numeric/keyword fields.
- **Refresh interval is a freshness/performance knob**, and query cache invalidation makes it visible.

## 12. Common misconceptions

- “Source filtering means ES doesn’t read `_source`.”  
  📄 From the source: ES still reads `_source` then filters.

- “If query time is small, ES can’t be the bottleneck.”  
  📄 From the source: fetch time can be comparable to query time (their 40%–60% split).

## 13. Revision cheat sheet

- Pipeline: Redis cache → profile → ES top 100 → Python rerank → <10 results
- ES phases: queue, query, fetch (+ network)
- Debug API: `GET /_stats/search` and compute avg query vs avg fetch
- Fetch choice:
  - `_source` when you need most of the doc
  - doc values when you need a few fields
- Zillow results from doc values switch:
  - CPU -38.7%
  - Latency -11.5% (p50) to -25.6% (p99)
  - Dropouts reduced (ES -54.7%, scorer -44.1%, total -2.5%)
- Caches: OS filesystem cache, ES query cache (63% hit), Redis full-response cache
- Indexing knobs: bulk size (empirical), refresh interval (default 1s, increased for performance)

## 14. Self-test questions

1) Why can fetch dominate end-to-end latency even if the query is simple?
<details><summary>Answer</summary>
Because fetching fields can involve heavy disk/page-cache reads and large payloads, plus client-side parsing. Query finds doc IDs, fetch materializes the data.
</details>

2) What does the ES query cache store, and why did Zillow’s UI help it?
<details><summary>Answer</summary>
It stores reusable filter results as bitsets. Dropdowns/suggested ranges increase repetition, so cached bitsets get reused more.
</details>

3) What is the freshness cost of increasing refresh interval?
<details><summary>Answer</summary>
New/updated documents take longer to appear in search results, so recommendations may use slightly stale listing data.
</details>

4) When would doc values not help you?
<details><summary>Answer</summary>
When you need large parts of `_source` or fields that aren’t doc-values-friendly (especially text-like fields), or when your bottleneck is queue/capacity instead of fetch/payload.
</details>

5) What operational signal tells you “we need more ES capacity”?
<details><summary>Answer</summary>
Persistent queueing or thread pool rejections, plus rising tail latencies and timeouts.
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Use cases | Recs appear in search, HDP modules, collections | 📰 intro |
| Goal | Low latency, real-time to capture new listings + preferences | 📰 intro; §2 |
| Architecture components | Java/Python, Redis, ES, streaming updates | 📰 architecture; §3 |
| Why ES | Need per-request custom relevance sorting | 📰; §7 |
| `rt-recs` flow | Cache → profile → ES candidates → scorer → cache | 📰; §4 |
| Scale numbers | ≤100 candidates from ~1.3M listings; <10 output | 📰; §4 |
| Hystrix timeouts | Circuit breaker timeouts per stage | 📰; §1; §8 |
| ES phases | queue, query, fetch + network latency | 📰; §1; §5 |
| `_stats/search` | Use it to compute avg query/fetch | 📰; §5 |
| Observed split | 40%–60% query/fetch split | 📰; §5 |
| Fetch methods | `_source`, stored fields, doc values; tradeoffs | 📰; §1; §5; §7 |
| Source filtering nuance | ES reads full `_source` then filters | 📰; §5 |
| Switch to doc values | Production change reduced payload and parsing | 📰; §5 |
| Results numbers | CPU -38.7%, dropouts -54.7/-44.1/-2.5, latency -11.5/-14.6/-22.2/-25.6 | 📰; §5; §13 |
| Cache types | filesystem, request, query cache | 📰; §5 |
| Query cache stats | 10% heap, 63% hit rate, `_stats/query_cache` | 📰; §5 |
| Consistency tradeoff | Prefer speed, accept slightly stale data | 📰; §5 |
| Bulk updates | Streaming updates, rate limiting, bulk processor, optimal bulk size via tests | 📰; §5 |
| Refresh interval | Default 1s, increased to reduce query-cache invalidation | 📰; §5 |
| Conclusion | Tuned fetch, caching, indexing via load tests | 📰 conclusion; §11 |

## References

- Zillow Front Porch: [Optimizing Elasticsearch for Low Latency, Real-Time Recommendations](https://www.zillow.com/tech/optimizing-elasticsearch/)
- Elastic docs: [doc_values](https://www.elastic.co/guide/en/elasticsearch/reference/current/doc-values.html)
- Elastic docs: [Near real-time search](https://www.elastic.co/guide/en/elasticsearch/reference/current/near-real-time.html)
