# How to index hundreds of millions of series in a time-series database — Explained

> **Source:** [How to index hundreds of millions of series in a time-series database](https://medium.com/agoda-engineering/how-to-index-hundreds-of-millions-of-series-in-a-time-series-database-38e61c90c826) · Agoda Engineering · 2022-12-09
> **Concept:** 07-observability-and-logging
> **Related sources used:** none
> **Access notes:** Source was provided via local cache (`sources/cache/agoda-timeseries-indexing.md`). Post images were not captured; diagrams below are recreated from the text.
> **Reading time:** ~55 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)
📄 From the source: Agoda built an in-house time-series database called **WhiteFalcon**, inspired by **Apache Druid**. It has a **RealTime** component that ingests fresh measurements and keeps the last few hours **in memory** because most users (dashboards and alerting) query only recent data.

📄 From the source: A measurement looks like:

```json
{
  "metric": "service.a.request.duration",
  "value": 50,
  "timestamp": 1661067352,
  "tags": {
    "server": "A1",
    "cluster": "C1",
    "status": "200"
  }
}
```

📄 From the source: Each measurement has:
- a **metric name**
- a **timestamp**
- a numeric **value** (long or double)
- **tags** (Prometheus would call them **labels**)

📄 From the source: Every unique combination of **metric + tags** defines a **time-series** (“series”). WhiteFalcon assigns each series an integer **series id**.

📄 From the source: WhiteFalcon doesn’t store raw samples as-is in RealTime. Instead, it **aggregates** them into **data points** depending on the configured **granularity** (examples mentioned: sum/count, quantiles, HyperLogLog). Each series therefore owns a set of aggregated data points.

📄 From the source: WhiteFalcon queries filter series by tags. A query can include and exclude tag values (including wildcards), and then it reaggregates the filtered series together. Example query shape from the blog:

```json
{
  "metric": "service.a.request.duration",
  "include_tags": {
    "server": ["A1", "A2", "B.*"],
    "cluster": ["A", "B"]
  },
  "exclude_tags": {
    "status": ["503", "4.*"]
  },
  "granularity": 60,
  "start": "2022-08-21T08:10:00",
  "end": "2022-12-21T09:11:00"
}
```

📄 From the source: This query means:
- pick series whose `server` matches one of A1/A2/`B.*`
- AND whose `cluster` is A or B
- AND whose `status` is NOT 503 or `4.*`
- then return data between `start` and `end` at a 60-second step

📄 From the source: To serve queries efficiently, WhiteFalcon’s in-memory index must support two operations:
- **Ingestion lookup**: “find the specific series to aggregate new measurements into (or create a new one)”
- **Query filtering**: “find all series matching the query”

📄 From the source: Their original query filtering approach was a **brute-force sequence scan**:
- take “all series for queried metrics”
- test every series against the query’s include/exclude logic
- complexity is \(O(N)\) where \(N\) is number of series for that metric

📄 From the source: Even though this sounds “a bit silly”, it had benefits:
- **Simple**
- **Flexible** (easy to add features)
- **Low ingestion impact** (just one KV lookup/insert)
- **Low memory overhead** (one lookup)

📄 From the source: To speed up filtering without touching ingestion too much, they introduced an **inverted index** per tag value:
- for each **tag value**, store the **set of series ids** that have that value

📄 From the source: Then to answer a query:
- for each tag key, compute the union of series sets for all requested values of that key
- intersect the results across different tag keys
- finally subtract (remove) any excluded-tag unions

📄 From the source: Example:

```json
{
  "include_tags": { "server": ["A1", "B1"] },
  "exclude_tags": { "cluster": ["B"] }
}
```

📄 From the source: Execution:
- union(series(server=A1), series(server=B1))
- subtract series(cluster=B)

📄 From the source: For a more complex query with wildcards and both include/exclude:

```json
{
  "include_tags": { "server": ["A.*"], "status": ["200", "500"] },
  "exclude_tags": { "server": ["A2"] }
}
```

📄 From the source: Their step-by-step algorithm:
- expand wildcard `A.*` into the matching concrete server values
- union all series sets for those servers
- union series sets for status 200 and 500
- intersect server-union with status-union
- remove the series set for server A2

📄 From the source: They emphasize a subtlety: you must union all values for a tag **before** intersecting with other tags, otherwise you get wrong results.

📄 From the source: Edge case: if `include_tags` is empty, the query means “all series”, so they start from the set of all series for the metric and subtract the excluded unions.

📄 From the source: Data structure choice matters. A plain **HashSet** makes insertion fast, but union/intersection/removal are \(O(N)\) and repeated creation of fresh sets per operation hurts performance and increases GC pressure.

📄 From the source: Because series ids are positive integers starting at 0 (and allocated continuously globally), a **BitSet** is a natural representation:
- it’s an array of 64-bit words
- set operations become fast bitwise operations (AND/OR/XOR)
- memory is much lower than HashSet for dense ids
- intersection complexity drops from \(O(N)\) elements to \(O(K)\) machine words where \(K = \lceil N/64 \rceil\)

📄 From the source: But BitSet has a big weakness when ids are **sparse for a metric**: if a metric’s series ids go up to 100260 but only a few are present, you still need a BitSet large enough to represent bit 100260. The blog gives an example: for id 100260 you need ~1567 longs (\(100260/64\)), “which is 100 KB” just to store a single value.

📄 From the source: The fix is **compressed bitsets**. WhiteFalcon uses **RoaringBitmap**, which compresses bitmaps and tends to outperform older compressed bitmap formats (WAH, EWAH, Concise).

📄 From the source: Why Roaring still works for them: even if ids are sparse globally, series ids within the same metric are “often being allocated together”, so Roaring can compress well while retaining fast set operations.

📄 From the source: Production results after adoption:
1. Filtering time reduced **4–6×** on average — “from 20 ms per minute to 3–5 ms per second.” (Reported exactly as written in the post.)
2. Spikes for high-series metrics reduced; the curve “flattened”.
3. Index memory increased by **20%** (vs the plain hash map baseline).
4. Ingestion speed dropped by **2–3%** (because they now accumulate per-tag series sets).

## 📖 Keywords used in this note
| Term | Gist (what it means here) |
|---|---|
| WhiteFalcon | Agoda’s in-house time-series database discussed in the post, with an in-memory “RealTime” ingestion/query component. |
| Apache Druid | A columnar analytics datastore; here it’s referenced as inspiration for WhiteFalcon’s architecture. |
| RealTime component | The in-memory part that ingests new measurements and serves “last few hours” queries fast. |
| measurement | One incoming data record: metric + timestamp + numeric value + tags. |
| metric (time-series) | The measurement name (e.g. `service.a.request.duration`) that groups related series. |
| tag | A key/value dimension attached to a measurement (e.g. `server=A1`); used for filtering. |
| label | Prometheus’s term for “tag”; the post treats them as equivalent. |
| series | A unique time-series identified by (metric + full tag set). |
| series id | Integer id assigned to each series (the post assumes non-negative ints, allocated continuously). |
| cardinality | Number of distinct values (or combinations) a tag or metric can take; high cardinality means “many series”. |
| granularity | Query/aggregation step size (e.g. 60 seconds), controlling how raw samples are rolled up. |
| data point (aggregated) | A rollup bucket result (e.g. sum/count over 60s) stored per series instead of raw samples. |
| quantiles | Aggregations estimating distribution percentiles (e.g. p50/p95) over many samples. |
| HyperLogLog | Probabilistic data structure for approximate distinct counts; mentioned as an aggregation type. |
| ingestion | The pipeline of receiving measurements and writing/aggregating them into in-memory structures. |
| query filtering | Finding which series match include/exclude tag constraints before reaggregating results. |
| include_tags | Query part specifying acceptable tag values; series must match (after combining values per tag). |
| exclude_tags | Query part specifying forbidden tag values; matching series are removed after include filtering. |
| wildcard | A pattern like `A.*` used to match many tag values; must be expanded to actual values. |
| sequence scan | Brute-force filtering by iterating all series for a metric and checking each one. |
| inverted index | Mapping from (tag key, tag value) → set of series ids that contain that value. |
| set union (\(\cup\)) | Combine members from multiple sets; used to merge multiple values for the same tag key. |
| set intersection (\(\cap\)) | Keep only members present in both sets; used to apply AND across different tag keys. |
| set difference | Remove members of one set from another; used to apply `exclude_tags`. |
| HashSet | Unordered set data structure; fast inserts but expensive unions/intersections and high overhead per element. |
| BitSet | Bitmap over integer ids implemented as an array of machine words; enables fast bitwise AND/OR. |
| sparse ids | When a metric’s series ids have large gaps; naive BitSet wastes memory on the empty ranges. |
| compressed bitmap | Bitmap encoding that avoids storing long runs of zeros explicitly while keeping set ops efficient. |
| RoaringBitmap | A popular compressed bitmap format used in the post; supports fast union/intersection with compression. |
| GC (garbage collection) | Runtime memory management; frequent allocations of temporary sets can increase GC overhead/pauses. |
| “ms per minute” chart | The post’s measurement of filtering cost over time; the blog reports 4–6× improvement and fewer spikes. |

## TL;DR (5 bullets max)
- **WhiteFalcon’s problem**: quickly filter series for tag-based queries in an in-memory “last few hours” store without killing ingestion performance.
- **Key idea**: maintain an inverted index mapping each **(tag key, tag value)** to the **set of series ids** that contain it, then answer queries via **union → intersection → difference**.
- **Why union-first matters**: for a single tag key with multiple allowed values, you must union those values before intersecting with other tags to preserve OR semantics.
- **Data structure win**: switch from HashSets to **compressed bitmaps (RoaringBitmap)** to make set algebra fast and memory-efficient even with sparse ids.
- **Results (from the post)**: ~**4–6×** faster filtering, flatter spikes; **+20%** index memory; **−2–3%** ingestion speed.

## 1. Prerequisites — concepts you need first

### 1.1 “Series = metric + tags” (the core TSDB data model)
**What it is:** A metric name plus a full set of tag key/value pairs defines one logical time-series. Each incoming measurement belongs to exactly one series.
**Why it matters here:** WhiteFalcon’s indexing problem is fundamentally “map each measurement to its series id” (ingestion) and “find all series ids matching tag filters” (queries).
**How it works (tiny example):**
- Metric: `request.duration`
- Tags: `{server=A1, status=200}` → series S0
- Tags: `{server=A2, status=200}` → series S1
Even though both share the same metric, they’re different series because the tag sets differ.

### 1.2 Inverted indexes (from search engines to tag filtering)
**What it is:** Instead of “series → tags”, build “tag value → series”. This is the same trick used in information retrieval: “term → documents”.
**Why it matters here:** Query filtering becomes set operations over precomputed postings lists/bitmaps, rather than scanning every series.
**How it works (tiny example):**
- `server=A1` → {S0, S3}
- `status=200` → {S0, S1, S4}
Then `server=A1 AND status=200` becomes intersection → {S0}.

### 1.3 OR-within-a-tag vs AND-across-tags (why union-first is required)
**What it is:** In most tag query languages:
- multiple values for the same tag key are OR’d
- different tag keys are AND’d
**Why it matters here:** If you intersect too early, you accidentally force an AND between values of the same tag key.
**How it works (tiny example):**
- Want: `server in {A1, A2} AND status=200`
- Correct: \((server=A1 \cup server=A2) \cap status=200\)
- Wrong: \((server=A1 \cap status=200) \cup (server=A2 \cap status=200)\) can still be correct logically, but if you accidentally do \(server=A1 \cap server=A2\) you get empty. The post’s warning is about preserving the intended grouping: union all values for one key before moving on.

### 1.4 Bitmaps / BitSets (dense integer sets as bits)
**What it is:** Represent a set of integers by a bit-array: bit \(i\) is 1 if id \(i\) is in the set.
**Why it matters here:** WhiteFalcon’s sets are series ids (integers), so unions/intersections can be done with fast word-wise bit operations.
**How it works (tiny example):**
- ids 0..7, bitmap is 8 bits
- set {1, 4, 6} → `01001010`
- set {4, 5, 6} → `00011100`
- intersection (AND) → `00001000` = {4}

### 1.5 Sparsity and why naive BitSet can explode memory
**What it is:** A set is sparse when the max id is large but only a small number of ids exist.
**Why it matters here:** The blog’s key pitfall: per-metric ids can be sparse, so BitSet must still allocate up to max id.
**How it works (tiny example):**
- Only one id: 100260
- BitSet length must reach bit 100260 → needs \(\lceil 100261/64\rceil \approx 1567\) 64-bit words
- That is a lot of memory to store “just one 1-bit”.

### 1.6 Roaring bitmaps (compressed bitmaps that stay fast)
**What it is:** A compressed bitmap format that partitions the integer space into chunks and stores each chunk in an efficient representation (e.g., array vs bitmap vs runs).
**Why it matters here:** It keeps bitmap set operations fast while compressing sparse regions, which is exactly what WhiteFalcon needs.
**How it works (tiny example):**
- Low-density chunk: store explicit sorted ints (array container).
- High-density chunk: store a full 2^16 bitmap.
- Long runs: store run-length encoded intervals.
Operations choose specialized algorithms per container type.

## 2. The problem
📄 From the source: WhiteFalcon’s RealTime component keeps recent data in memory because dashboards and alerting mostly query “the last few hours”.

📄 From the source: That means:
- **Ingestion is continuous** (new measurements always arrive).
- **Query filtering must be fast** even when a single metric has many series (hundreds of millions overall).

📄 From the source: Requirements implied by the post:
- **Functional**
  - Map incoming measurement → series id (create series if new).
  - Filter series by include/exclude tag constraints (plus wildcards).
  - Reaggregate filtered series’ data points into the query result.
- **Non-functional**
  - Query filtering should not be \(O(N)\) over all series for a metric.
  - Ingestion should remain fast (index updates must be cheap).
  - Memory overhead should be acceptable (RealTime is in-memory).

📄 From the source: Initial design was brute-force scan for filtering:
- Iterate all series for the metric and check tags against query.
- Complexity grows linearly with series count, causing spikes for “metrics with many series”.

📄 From the source: They liked the initial approach because ingestion was just one KV lookup (metric+tags → series id) and memory use was minimal.

📄 From the source: The new design is needed because query filtering dominates for high-cardinality metrics, and brute force doesn’t scale.

## 3. The solution at a glance

```mermaid
flowchart TD
  subgraph RT["WhiteFalcon RealTime (in-memory)"]
    I["Ingest measurement\n(metric,timestamp,value,tags)"]
    SR["Series registry\n(metric + full tagset → series id)"]
    AGG["Per-series aggregated datapoints\n(sum/count, quantiles, HLL, …)"]
    INV["Inverted index for filtering\n(tag key, tag value → roaring bitmap of series ids)"]
  end

  Q["Query\n(metric, include_tags, exclude_tags,\nstart/end, granularity)"] --> QE["Query engine"]
  I --> SR
  SR --> AGG
  SR --> INV
  QE -->|"1) fetch per-value bitmaps"| INV
  QE -->|"2) union per tag key"| QE
  QE -->|"3) intersect across tag keys"| QE
  QE -->|"4) subtract excludes"| QE
  QE -->|"5) read+reaggregate datapoints"| AGG
  QE --> OUT["Result time-series"]
```

One paragraph explanation: WhiteFalcon keeps the ingestion-friendly “series registry” lookup for mapping measurements to series ids, but adds a second structure: for each tag value, store the set of series ids that contain it. Queries become bitmap set algebra (union/intersection/difference) to compute matching series ids quickly, then the engine reaggregates those series’ in-memory data points.

## 4. How it works — step by step
We’ll use one concrete running example and trace both ingestion and query filtering end-to-end.

### Running example data (a tiny metric)
💭 Assumption / hypothetical: Metric `service.a.request.duration` has 6 series in memory right now, each identified by tags:

| series id | server | cluster | status |
|---:|---|---|---|
| 0 | A1 | A | 200 |
| 1 | A2 | A | 200 |
| 2 | A1 | B | 500 |
| 3 | B1 | B | 200 |
| 4 | B2 | A | 503 |
| 5 | A3 | A | 500 |

### 4.1 Ingestion: measurement → series id → aggregation update
📄 From the source: Each unique (metric + tags) is assigned an integer id, and incoming points are aggregated into per-series data points.

🧠 Engineering knowledge: A typical ingestion step for one measurement is:
1. Compute a canonical “series key” from metric + tags (e.g., sorted tag pairs).
2. Lookup `series_id = series_registry[series_key]`.
3. If absent, allocate a new id and insert into the registry.
4. Update the per-series aggregation bucket for the measurement’s timestamp.

### 4.2 Query filtering: sets per tag value + set algebra
Suppose the query is:

```json
{
  "metric": "service.a.request.duration",
  "include_tags": { "server": ["A.*"], "status": ["200", "500"] },
  "exclude_tags": { "server": ["A2"] }
}
```

📄 From the source: The algorithm is:
1. Expand wildcard `A.*` into actual server values.
2. Union all bitmaps for those server values.
3. Union all bitmaps for the status values 200 and 500.
4. Intersect the server-union and status-union.
5. Remove series that match `server=A2`.

In our running example:

#### Step 1 — wildcard expansion
💭 Assumption / hypothetical: `A.*` expands to `{A1, A2, A3}` (because those are the known values in the index for tag `server`).

#### Step 2 — get+union server bitmaps
Inverted index provides:
- `server=A1` → {0, 2}
- `server=A2` → {1}
- `server=A3` → {5}

Union → `{0, 1, 2, 5}`.

#### Step 3 — get+union status bitmaps
- `status=200` → {0, 1, 3}
- `status=500` → {2, 5}

Union → `{0, 1, 2, 3, 5}`.

#### Step 4 — intersect across tag keys (AND semantics)
Intersection → `{0, 1, 2, 5}`.

#### Step 5 — apply excludes (difference)
Exclude bitmap:
- `server=A2` → {1}

Final result → `{0, 2, 5}`.

### 4.3 Sequence diagram (query path)

```mermaid
sequenceDiagram
  participant C as Client
  participant QE as QueryEngine
  participant INV as InvertedIndex
  participant AG as AggStore

  C->>QE: Query(metric, include_tags, exclude_tags, time range, granularity)
  QE->>INV: Lookup values for wildcards, e.g. server matches A.*
  INV-->>QE: Matching concrete values, e.g. A1,A2,A3
  QE->>INV: Get bitmap for each (tag,value)
  INV-->>QE: Roaring bitmaps (series id sets)
  QE->>QE: Union per tag key
  QE->>QE: Intersect across tag keys
  QE->>QE: Subtract excludes
  QE->>AG: Read datapoints for matching series ids
  AG-->>QE: Per-series datapoints
  QE->>QE: Reaggregate to requested granularity
  QE-->>C: Result time-series
```

## 5. Deep dive — internals

### 5.1 Core index for ingestion (series registry)
In simple terms: ingestion needs a fast way to map “metric + exact tagset” to a single series id.

📄 From the source: “Each metric has its map of tags to series id. This helps to efficiently search the series to aggregate new measurements using a single kv lookup.”

Recreated diagram (from text):

```mermaid
flowchart LR
  M["metric: service.a.request.duration"] --> REG["Map(tagset → series id)"]
  REG -->|"server=A1,cluster=C1,status=200"| ID0["series id 0"]
  REG -->|"server=A2,cluster=C1,status=200"| ID1["series id 1"]
  REG -->|"..."| IDn["series id n"]
```

🧠 Engineering knowledge: Practical details that matter in production:
- **Canonical tag ordering**: you need a stable representation of the tagset so `{a=1,b=2}` equals `{b=2,a=1}`.
- **Concurrency**: ingestion and queries run concurrently; the registry must be thread-safe (locks, sharding, or lock-free structures).
- **Series id allocation**: the post states ids are continuously allocated from 0; global allocation simplifies bitmap usage but means per-metric ids can be sparse.

### 5.2 Why brute-force filtering doesn’t scale
In simple terms: scanning “all series for the metric” makes query time proportional to series count, regardless of how selective the query is.

📄 From the source: “iterate through all series for queried metrics and filter out those applicable to the query… complexity grows in O(N).”

Recreated diagram (sequence scan):

```mermaid
flowchart TD
  Q["Query with include/exclude tags"] --> SCAN["For each series in metric:\ncheck tags match?"]
  SCAN --> KEEP["keep matching series ids"]
  SCAN --> DROP["drop non-matching series ids"]
```

📄 From the source: Benefits they highlight (important nuance for interviews):
- sequence scans are **simple** and **flexible**
- ingestion stays fast because the filtering index doesn’t exist
- memory stays low

🧠 Engineering knowledge: This is the classic “late binding” tradeoff:
- fewer indexes → cheaper writes / ingestion
- but slower reads / queries, especially for high cardinality

### 5.3 Inverted index by tag value (series sets)
In simple terms: store, for each tag value, the set of series ids that contain it.

📄 From the source: “For each tag value, let’s store a set of series where it was seen.”

Recreated diagram:

```mermaid
flowchart LR
  subgraph IDX["Per-metric inverted index"]
    direction TB
    TV1["server=A1"] --> S1["{0,2,5,…}"]
    TV2["server=B1"] --> S2["{3,7,9,…}"]
    TV3["status=200"] --> S3["{0,1,3,…}"]
    TV4["cluster=B"] --> S4["{2,3,…}"]
  end
```

🧠 Engineering knowledge: Two important design choices lurk behind the blog’s simplified picture:
- **Index scope**: indexes are typically scoped per metric (to keep sets smaller and avoid mixing series across metrics).
- **Value dictionary**: wildcard expansion (“A.*”) requires you to know the universe of values for a tag key, which implies storing/tagging a value dictionary per tag key (or enabling scan over keys).

### 5.4 Query execution as set algebra (union → intersection → difference)
In simple terms: compute the matching series ids using set operations, then fetch/reaggregate only those.

📄 From the source: For includes, you union values per tag key, then intersect across tag keys. For excludes, union excluded values and subtract.

#### Worked example: simple include+exclude
📄 From the source example:

```json
{
  "include_tags": { "server": ["A1", "B1"] },
  "exclude_tags": { "cluster": ["B"] }
}
```

Recreated diagram:

```mermaid
flowchart TD
  A1["server=A1 bitmap"] --> U1["Union (server values)"]
  B1["server=B1 bitmap"] --> U1
  U1 --> D1["Difference (remove excludes)"]
  CLB["cluster=B bitmap"] --> D1
  D1 --> OUT["Matching series ids"]
```

#### Worked example: include is empty (start from “all series”)
📄 From the source: If `include_tags` is empty, return all series minus excluded unions.

Recreated diagram:

```mermaid
flowchart LR
  ALL["All series for metric"] --> DIFF["Subtract excluded union"]
  E1["status=400 bitmap"] --> EU["Union excluded values"]
  E2["status=500 bitmap"] --> EU
  EU --> DIFF
  DIFF --> OUT["Matching series ids"]
```

🧠 Engineering knowledge: This “all series” set must come from somewhere:
- it can be maintained incrementally as “series ids in this metric”
- or it can be derived as the union of all tag-value sets (usually too expensive)

### 5.5 HashSet vs BitSet: why representation is the real bottleneck
In simple terms: the same algorithm can be slow or fast depending on whether a “set” is a hash-based object graph or a cache-friendly bitmap.

📄 From the source: HashSet insertion is fast, but union/intersection/removal are \(O(N)\) and repeated allocations impact GC.

Recreated comparison diagram:

```mermaid
flowchart LR
  subgraph HS["HashSet of ints"]
    direction TB
    H1["bucket array"] --> H2["node objects\n(per element)"]
    H2 --> H3["pointers, hashing,\nrandom memory access"]
  end

  subgraph BS["BitSet / bitmap"]
    direction TB
    B1["contiguous long[]"] --> B2["bit i means id i present"]
    B2 --> B3["AND/OR is word-wise,\nsequential memory access"]
  end
```

🧠 Engineering knowledge: Why this matters in hot paths:
- HashSet unions touch memory randomly (cache misses) and allocate new sets.
- Bitmaps do tight loops over arrays of machine words, which CPUs love (prefetching, SIMD opportunities).

📄 From the source: They quantify memory intuition:
- HashSet with 64 ints needs at least \(64 \times 4\) bytes plus overhead for buckets.
- BitSet can store 64 flags in one 8-byte long (plus array header).

### 5.6 BitSet’s Achilles’ heel: sparsity per metric
In simple terms: a BitSet pays for the maximum id, not the number of present ids.

📄 From the source: For series id 100260, BitSet needs ~1567 longs (~100 KB per the post) to store a single bit if ids are sparse.

Recreated diagram:

```mermaid
flowchart LR
  ID["Single id present: 100260"] --> BS["Naive BitSet must allocate\nbits 0..100260"]
  BS --> MEM["~1567 longs (100260/64)\nlarge mostly-zero array"]
```

🧠 Engineering knowledge: This is a common trap in TSDB / observability systems:
- global ids are nice for compression and CPU operations
- but per-metric sparsity emerges naturally with churn, high-cardinality tags, and uneven series creation across metrics

### 5.7 RoaringBitmap: compressed bitmaps that keep set ops fast
In simple terms: Roaring stores sparse regions compactly while still supporting fast unions/intersections.

📄 From the source: WhiteFalcon uses RoaringBitmap and quotes its advantages over WAH/EWAH/Concise.

🧠 Engineering knowledge: A simplified mental model of Roaring:
- Split 32-bit integers into:
  - **high 16 bits** → which chunk
  - **low 16 bits** → position inside the chunk
- For each chunk, pick a container:
  - **array container** (sparse): sorted list of 16-bit ints
  - **bitmap container** (dense): 65536-bit bitmap (8192 bytes)
  - **run container** (runs): compressed intervals

Worked example (small and conceptual):
- ids: {1, 2, 3, 1000, 1001}
- all in same 16-bit chunk → can be stored as a small array container
- union/intersection across arrays uses merge-like algorithms
- if the container becomes dense, it automatically switches to bitmap form

Recreated diagram:

```mermaid
flowchart TD
  IDS["series ids (32-bit ints)"] --> PART["Partition by high 16 bits"]
  PART --> C1["Chunk 0x0001 → container"]
  PART --> C2["Chunk 0x0002 → container"]
  C1 --> A["Array container\n(sparse)"]
  C1 --> B["Bitmap container\n(dense)"]
  C1 --> R["Run container\n(long runs)"]
```

📄 From the source: Why it fits WhiteFalcon: “series for the same metric are often being allocated together” → ids cluster → better compression.

### 5.8 Update path: how ingestion affects the inverted index
In simple terms: every new series (or new tag value for a series) requires updating multiple bitmaps—one per tag value—so ingestion becomes slightly more expensive.

📄 From the source: “Ingestion speed dropped by 2–3% due to the accumulation of series sets for each tag.”

🧠 Engineering knowledge: What likely happens per new series creation:
1. Allocate new `series_id`.
2. For each tag `(k=v)` in the series:
   - fetch bitmap for `(k,v)` (create if missing)
   - add `series_id` to the bitmap
3. Also add `series_id` to the metric’s “all series” bitmap/set (needed for empty include case).

This is write amplification, but bounded by “number of tags per series”.

## 6. Scaling & performance math
This section uses back-of-envelope math to explain why the Roaring approach can beat scans and hash sets. All numbers here are illustrative unless explicitly reported by the blog.

### 6.1 Cost model: scan vs set algebra
💭 Assumption / hypothetical:
- A “hot” metric has \(N = 50{,}000{,}000\) series in memory.
- Each series has ~6 tags.
- A typical query mentions 3 tag keys, with 2 values each (after wildcard expansion).

#### Brute-force scan
- Work: check \(N\) series → \(O(N)\)
- Even if each check is “cheap”, \(50M\) iterations is large and produces latency spikes.

#### Inverted index + bitmaps
Work splits into:
- Fetch a handful of bitmaps (one per tag value).
- Do unions for values per key, then intersections across keys.

If a bitmap operation processes \(K\) 64-bit words (BitSet) or \(K'\) compressed words/containers (Roaring), then:
- union/intersection ~ \(O(K)\) or \(O(K')\)
- and **\(K\) depends on bitmap length / density**, not on raw \(N\) elements with pointer chasing.

Key intuition: you pay proportional to “how much of the id space is populated for this metric”, and Roaring reduces that when sparse.

### 6.2 Why HashSet unions cause GC pain
💭 Assumption / hypothetical: A query builds temporary unions/intersections by allocating new sets.
- Each temporary set contains millions of ints in the worst case.
- That means millions of boxed objects (language-dependent) or large backing arrays.

🧠 Engineering knowledge: Frequent allocations in a RealTime JVM-like system (the post’s terminology suggests Java/Kotlin, e.g., BitSet, GC) can cause:
- GC pauses
- CPU overhead in allocator/collector
- cache-unfriendly pointer graphs

This matches the blog’s motivation: avoid “fresh instance of sets on every union/intersection”.

### 6.3 Memory tradeoff: why +20% can be reasonable
📄 From the source: Index memory increased by 20% compared to “just a plain hash map”.

🧠 Engineering knowledge: Interpreting that:
- baseline: only series registry (metric+tagset → series id) i.e., ingestion lookup
- new: registry + inverted index (tag value → bitmap)

If query performance is a top priority for alerting/dashboards, a +20% memory cost can be worth it—especially in an in-memory RealTime component where latency budgets are tight.

### 6.4 What happens at 10× / 100× scale?
Let \(N\) be series count per metric.
- **Scan approach**: query cost grows ~10× / 100× with \(N\).
- **Bitmap approach**: cost depends on bitmap density and compressed representation size:
  - if ids stay clustered, Roaring’s compressed size grows sublinearly
  - worst case (fully dense), Roaring approaches an uncompressed bitmap cost, still enabling fast word-wise ops

The limiting bottlenecks become:
- wildcard expansion returning too many values (lots of bitmaps to union)
- very high-cardinality tags where “many bitmaps are large”
- reaggregation cost after filtering (not covered deeply by the blog, but can dominate when many series match)

## 7. Design decisions & alternatives

### 7.1 Options for “tag value → series ids”
| Approach | Pros | Cons | When to choose |
|---|---|---|---|
| Sequence scan (no inverted index) | simplest, minimal memory, minimal ingestion overhead | \(O(N)\) per query, spikes on high-cardinality metrics | small metrics or low QPS, rapid feature experimentation |
| HashSet postings | easy to implement, fast inserts | unions/intersections are expensive; high memory per element; GC churn | small sets, low query load, or when values rarely combined |
| Sorted int lists | compact, fast intersections (merge), can be cache-friendly | unions/differences can be expensive; updates require inserts/merges | mostly-static indexes (batch-built), fewer updates |
| Uncompressed BitSet | very fast set algebra, compact for dense ids | disastrous for sparse ids (per-metric gaps) | ids are dense per metric and max id isn’t huge |
| **RoaringBitmap (chosen)** | compresses sparse regions, fast set ops, mature implementation | more complex; ingestion updates still cost per tag | mixed sparse/dense, high QPS queries, need fast unions/intersections |

### 7.2 Why Roaring is a reasonable “middle ground”
📄 From the source: series ids are globally continuous, but per metric they can be sparse; still, allocation tends to be clustered per metric. That is exactly the “Roaring sweet spot”: sparse overall, locally clustered.

🧠 Engineering knowledge: This is a common pattern in observability:
- ids allocated as series appear
- active series for a metric often come in bursts (deploys, autoscaling, traffic changes)
- churn creates holes, so compression matters

## 8. Failure scenarios & operations
This is the production “what can go wrong” layer implied by the design (some items go beyond the blog; those are labeled).

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| 📄 Query spikes on high-series metrics (pre-change) | p95/p99 query latency spikes, CPU saturation | dashboards/alerts lag | mitigate with timeouts, sampling, caching | add inverted index + efficient set ops (the blog’s fix) |
| 🧠 Memory blow-up from high-cardinality tags | RealTime memory usage climbs, OOM alerts | process crash, data loss for “last few hours” | restart RealTime, rebuild in-memory index | enforce tag cardinality limits, drop/normalize tags, compress (Roaring) |
| 🧠 Ingestion regression from index update overhead | ingest throughput decreases, backlog grows | fresher data delayed | scale ingest workers, shed load | keep index update path tight; batch updates; reduce tag count |
| 🧠 GC pauses from temporary set allocations (HashSet path) | GC pause time metrics, allocation rate spikes | tail latency spikes | tune GC / heap, restart | prefer bitmap ops; reuse buffers |
| 🧠 Wildcard expansion explosion (`A.*` matches too much) | query planner shows huge expansions | slow query, high CPU | cap expansion, require explicit values | maintain per-tag value dictionaries and limits |
| 🧠 Concurrent updates corrupt bitmap (bug) | checksum/assertion failures, incorrect query results | wrong dashboards/alerts | restart/rebuild index | thread-safe mutation; copy-on-write or lock striping |
| 🧠 “All series set” missing/incorrect | empty-include queries return wrong results | incorrect dashboards | rebuild per-metric all-series bitmap | keep it updated on series creation/deletion |

## 9. Critical evaluation
Strengths (grounded in the post):
- 📄 Strong win on filtering latency (**4–6×** average) with reduced spikes.
- 📄 Acceptable memory trade (**+20%**) compared to baseline.
- 📄 Small ingestion penalty (**−2–3%**) suggests write amplification is manageable.

Weaknesses / hidden assumptions:
- 🧠 The approach assumes queries are mostly tag filters. If workloads shift to heavy reaggregation over many matching series, reaggregation may dominate.
- 🧠 Wildcard expansion requires maintaining a value dictionary and can be a hidden cost if patterns are broad.
- 🧠 Indexing all tag values means ingestion cost scales with “tags per series”; systems with very large tag sets might see larger write penalties than 2–3%.

Potential improvements (hypothetical):
- 💭 Assumption / hypothetical: Cache union results for popular “include value groups” (e.g., `server=A.*`) for a short TTL, if value dictionaries are stable.
- 💭 Assumption / hypothetical: Query planner could order intersections by increasing selectivity to reduce intermediate result size (bitmap libraries often do this internally, but planning still matters when mixing include/exclude and wildcards).

## 10. Interview angle (Staff / Principal)
How to present this design in an interview:
- Start with the core requirement: **low-latency tag filtering** over **high-cardinality series** in an in-memory TSDB component.
- Explain the initial brute-force approach and why it’s attractive (simple, low write overhead).
- Introduce the inverted index and the key semantic rule: **OR within tag key (union), AND across keys (intersection), then NOT (difference)**.
- Dive into data structure choice: HashSet vs BitSet vs compressed bitmap; highlight sparsity pitfall and why Roaring works.
- Close with measured tradeoffs: faster reads, +memory, slight write penalty.

Follow-up questions (with model answers):

1) **Q: Why do you need to “union first, then intersect”?**
<details><summary>Answer</summary>
Because multiple values for the same tag key represent OR semantics. You must build the per-key result (union of all allowed values) before applying AND with other tag keys via intersection; otherwise you can accidentally require a series to match multiple values of the same key simultaneously (impossible).
</details>

2) **Q: Why not just use HashSets for postings lists?**
<details><summary>Answer</summary>
HashSets are insertion-friendly but poor for repeated unions/intersections: pointer-heavy memory access, high per-element overhead, and temporary allocations that stress GC. Bitmap operations are cache-friendly and can use word-wise AND/OR, which is far faster for large sets.
</details>

3) **Q: If BitSet is so fast, why not use it directly?**
<details><summary>Answer</summary>
Naive BitSet size is proportional to the maximum id, not the number of present ids. If ids are sparse per metric, a BitSet wastes huge memory for mostly-zero ranges. The blog’s example: needing ~1567 longs to represent a single id at 100260.
</details>

4) **Q: What makes Roaring a good fit for time-series ids?**
<details><summary>Answer</summary>
Roaring compresses sparse regions while staying fast for set operations by using adaptive container types (array/bitmap/run). Time-series ids are often locally clustered (bursty allocation) even if sparse overall per metric, so compression is effective without sacrificing union/intersection speed.
</details>

5) **Q: What are the operational tradeoffs of adding this inverted index?**
<details><summary>Answer</summary>
You trade ingestion cost and memory for query speed. Each new series requires updating multiple bitmaps (one per tag value), so ingestion slows a bit (the post reports 2–3%). Memory increases (reported 20%). In return, query filtering gets much faster and less spiky.
</details>

Common mistakes to watch for:
- Treating multiple values of a tag key as AND instead of OR.
- Building postings lists as HashSets and then wondering why unions/intersections are slow.
- Ignoring sparsity: uncompressed bitmaps can OOM you.
- Forgetting the “include_tags empty” case, which needs a maintained “all series” set.

## 11. Key insights & reusable patterns
- **Inverted index + set algebra** is the canonical pattern for fast tag filtering.
- **Semantics drive operator ordering**: union within a tag key first; intersection across keys; subtract excludes last.
- **Representation matters as much as algorithm**: bitmaps turn set algebra into tight loops; compressed bitmaps preserve this with sparsity.
- **Measured tradeoffs**: faster queries often mean more memory and some write amplification—quantify and decide.

## 12. Common misconceptions
- “A scan is always bad.” → Scans can be great when series counts are small, or when you want maximum flexibility with minimal write/index cost.
- “Bitmaps are always compact.” → Only when the id space is dense (or compressed); sparse max ids can be disastrous.
- “Wildcard filters are free.” → They require expanding patterns into values, which can become the dominant cost if unbounded.

## 13. Revision cheat sheet
- **Data model**: series = metric + full tagset → integer series id.
- **Indexes**:
  - ingestion: (metric + tagset) → series id
  - filtering: (tag key, tag value) → set/bitmap of series ids
- **Query semantics**: OR within a key → union; AND across keys → intersection; NOT → difference.
- **Data structures**: HashSet (slow unions, GC) → BitSet (fast but sparse problem) → Roaring (compressed + fast).
- **Reported outcomes (source)**: 4–6× faster filtering; spikes flatter; +20% memory; −2–3% ingestion.

## 14. Self-test questions

1) Why is “series = metric + tags” a helpful model for indexing?
<details><summary>Answer</summary>
It turns ingestion into a deterministic lookup (series key → id) and turns query filtering into constraints over tags, which can be accelerated with an inverted index.
</details>

2) In a query with `server in {A1,B1}` and `status=200`, which operations are performed and in what order?
<details><summary>Answer</summary>
Union the series sets for `server=A1` and `server=B1` (OR), then intersect that result with the set for `status=200` (AND).
</details>

3) What goes wrong if you intersect per-value sets for the same tag key instead of unioning them?
<details><summary>Answer</summary>
You enforce AND semantics between mutually exclusive values of the same key (e.g., server=A1 AND server=B1), which yields incorrect (often empty) results.
</details>

4) Why do HashSet-based postings lists often perform poorly for unions/intersections at scale?
<details><summary>Answer</summary>
They require iterating and hashing elements with random memory access, often allocating temporary sets; this is CPU- and GC-heavy compared to sequential bitmap operations.
</details>

5) Explain the BitSet sparsity pitfall using the blog’s example id 100260.
<details><summary>Answer</summary>
A BitSet must allocate enough 64-bit words to reach bit 100260, i.e., about 100260/64 ≈ 1567 longs, even if only that one id is present. That wastes memory for the empty range.
</details>

6) What property of RoaringBitmap helps in the “sparse but locally clustered” case?
<details><summary>Answer</summary>
It partitions ids into chunks and stores each chunk in an adaptive container (array/bitmap/run), so sparse chunks stay compact while dense chunks still allow fast word-wise operations.
</details>

7) What are the tradeoffs reported by the blog after adopting Roaring-backed series sets?
<details><summary>Answer</summary>
Filtering time improved 4–6× and spikes flattened, but index memory increased by 20% and ingestion speed decreased by 2–3%.
</details>

## ✅ Source coverage map
| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Intro: WhiteFalcon + RealTime | In-memory last few hours because most dashboards/alerts query recent data | 📰 intro; §2 |
| Measurement format | measurement has metric, value, timestamp, tags | 📰 measurement JSON |
| Tags vs labels | Prometheus calls tags “labels” | 📰 + Keywords |
| Series definition | metric + tags = series; each gets integer id | 📰; §1.1; §5.1 |
| Aggregation instead of raw storage | aggregates into datapoints (sum/count, quantiles, HLL) depending on granularity | 📰; Keywords; §4.1 |
| Query interface example | include/exclude tags, metric, granularity, start/end | 📰 query example |
| Query meaning | AND across tags, include and exclude semantics | 📰; §1.3; §4.2 |
| Required index ops | ingestion lookup + query filtering | 📰; §2 |
| Core index structure | each metric has map of tags to series id for single kv lookup | 📰; §5.1 diagram |
| Initial brute force | sequence scan over all series; \(O(N)\) | 📰; §5.2 |
| Seq scan benefits | simple, flexible, low ingestion impact, minimal memory | 📰; §5.2 |
| New idea: per-tag-value sets | store set of series for each tag value | 📰; §5.3 |
| Simple example query | include server A1/B1; exclude cluster B | 📰; §5.4 worked example |
| Set algebra diagram | union per tag key then intersection across tags | §5.4 diagram + explanation |
| More complex example | add status; include wildcard A.* and status 200/500; exclude A2 | 📰; §4.2; §4.2 steps |
| Step list (5 steps) | expand wildcard, union servers, union statuses, intersect, remove A2 | 📰; §4.2 |
| Notation note | ∪ means union, ∩ means intersection | 📰; Keywords; §5.4 |
| Union-before-intersect warning | must union values for a tag before proceeding, else incorrect results | 📰; §1.3; §4.2 |
| Empty include case | if include_tags empty, start from all series and subtract excludes | 📰; §5.4 empty-include |
| HashSet critique | unions/intersections/removals are \(O(N)\) and create fresh sets impacting GC | 📰; §5.5 |
| BitSet introduction | series ids are positive ints, continuous from 0 → BitSet fits | 📰; §1.4; §5.5 |
| BitSet internals | array of 64-bit longs; bitwise ops AND/OR/XOR | 📰; §1.4; §5.5 |
| Memory comparison | HashSet needs much more than bitset for 64 ints | 📰; §5.5 |
| Complexity claim | intersection drops from \(O(N)\) elements to \(O(K)\) longs | 📰; §1.4; §5.5 |
| Sparse-id pitfall | per metric ids may be sparse | 📰; §1.5; §5.6 |
| 100260 example | needs ~1567 longs (~100 KB) to store one value | 📰; §5.6 |
| Compressed bitsets | solution is compressed bitsets | 📰; §1.6; §5.7 |
| RoaringBitmap chosen | they use roaring; quote about outperforming WAH/EWAH/Concise | 📰; Keywords; §5.7 |
| Why roaring works here | ids sparse but per-metric allocations clustered | 📰; §5.7 |
| Result #1 | filtering time reduced 4–6× (20 ms/min → 3–5 ms/sec as written) | 📰 results; TL;DR; §13 |
| Result #2 | spikes reduced and curve flattened | 📰 results; TL;DR; §9 |
| Result #3 | memory increased by 20% | 📰 results; TL;DR; §6.3 |
| Result #4 | ingestion speed dropped 2–3% | 📰 results; TL;DR; §5.8 |

## References
- Agoda Engineering blog post (cached locally): “How to index hundreds of millions of series in a time-series database”, Evgeniy Zuykin, 2022-12-09.
