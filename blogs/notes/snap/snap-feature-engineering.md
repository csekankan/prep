# Speed Up Feature Engineering for Recommendations — Explained

> **Concept:** 14-applied-ml-and-ml-platforms
> **Source:** [Speed Up Feature Engineering for Recommendations](https://eng.snap.com/speed-up-feature-engineering) · Snap · September 29, 2022
> **Related sources used:** none
> **Access notes:** fetched directly; images not captured, diagrams recreated from text.
> **Reading time:** ~55 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: Snap teams building recommendation models spent a lot of time on **feature engineering** (turning raw engagement data into model inputs). Unlike vision/NLP where deep learning often learns features from pixels/text, recommender systems still heavily rely on engineered behavioral signals.

📄 From the source: Snap observed a repeated pattern: teams would implement features inside **online serving components** (the production services that compute/fetch features during inference), log those feature values, and then wait **weeks** to accumulate enough feature logs to train a model. The blog calls this workflow **forward fill** (log what you served online, then use those logs for training).

📄 From the source: This became a major bottleneck:

1. ML engineers often aren’t familiar with (and don’t want to risk changing) online serving services.
2. Feature usefulness feedback loops were too slow (weeks before first training run).
3. Teams built overlapping, bespoke feature infra, making it hard to share features and leaving smaller teams behind.

📄 From the source: Snap built **Robusta** (an internal “feature platform”, named after a coffee bean) to streamline and accelerate iteration on recommendation features. Robusta’s key bet: a very large fraction of recommendation signals can be expressed as **associative and commutative aggregation features**, and those properties unlock scalable distributed computation, near-real-time updates, and offline recomputation.

📄 From the source: Robusta targets aggregation features that are **associative** (\((a \oplus b) \oplus c = a \oplus (b \oplus c)\)) and **commutative** (\(a \oplus b = b \oplus a\)). The blog notes these features sometimes account for **more than 80%** of model signals at Snap. (That’s a claim about their internal feature mix, not a universal rule.)

📄 From the source: Robusta models aggregation computation with three functions (similar to MapReduce / Beam patterns):

- A **map** step transforms an input event into an intermediate representation.
- A **combine** step merges intermediate representations (thanks to associativity/commutativity).
- A **finalize** step turns the merged representation into the feature value used by models.

📄 From the source: Some useful “features” can even be “lists of sparse events” (e.g., store contextual info for rare events like sharing a Snap) that the model consumes directly or that is further processed in finalize.

📄 From the source: Many recommendation features are **sliding window** counters like “views in the last 24 hours”. These are tricky because the value changes as time moves forward even if there are no new events. Robusta precomputes and stores intermediate blocks at a hierarchy of time granularities (e.g., 5-min, 1-hour, 12-hour, day). At query time, it assembles the needed blocks to answer “last \(W\)” windows efficiently (Figure 1).

📄 From the source: Robusta’s system architecture (Figure 2) uses a **lambda architecture** in Spark:

- A **streaming Spark** job emits minute-level pre-aggregations for freshness.
- A **batch Spark** job emits hourly/daily pre-aggregations for completeness.

Both produce intermediate representation blocks and write them to **Apache Iceberg** tables for offline access. For online serving, blocks can be written into a **key-value store** (the blog mentions **Aerospike** as an example) and either assembled at scoring time or preassembled offline depending on the use case.

📄 From the source: Robusta supports two broad ways to produce training features:

- **Forward fill**: log the feature values that were used online.
- **Offline generation**: compute features offline directly from the stored intermediate blocks (especially for experimental features or features too expensive to store fully online).

📄 From the source: The blog describes “Accessing the features” scenarios:

- **S1 (preassemble offline)**: candidate-ranking features where each request scores many candidates and candidates recur across requests. Precompute final features offline and push them to an online store or index.
- **S2 (assemble online)**: smaller scale or low cache hit-rate use cases where assembling from intermediate blocks online is acceptable.
- **S3 (point-in-time lookup offline)**: training pipelines that must compute feature values “as they were” at inference time (point-in-time correctness).

📄 From the source: The hardest part is **point-in-time correctness** (avoiding offline/online mismatch). Online scoring fetches “latest available” features; offline training must reproduce that exact view of the world for each historical impression.

📄 From the source: A naive “store every feature value at every timestamp” approach is infeasible at Snap scale. The blog gives an example: \(100M\) keys at 1-minute granularity for 30 days would imply
\(100M \times 60 \times 24 \times 30 = 4320\) **billion** key-timestamp entries, and sliding windows would require recomputing most keys every minute.

📄 From the source: Robusta instead stores **intermediate blocks** in Iceberg, partitioned by **primary key** and **time bucket**. In offline generation, the input table includes:

- impression time,
- lookup keys (e.g., user id, snap id),
- and a **feature version pointer** logged online that indicates the latest time bucket ingested into the online DB at the time features were fetched.

Offline computation limits itself to blocks up to that version pointer, matching what online could have seen.

📄 From the source: To scale, offline point-in-time generation is broken into work items by shard and impression time range. Each worker loads only the relevant Iceberg partitions, builds an in-memory map keyed by primary key, and uses a **binary search tree** for fast “time range → blocks” queries per impression (Figure 4). After processing, it finalizes representations into feature values.

📄 From the source: The blog also addresses **backfill** (late-arriving data or new columns/features for past time ranges). It contrasts:

- **Copy-on-write**: rewrite original files with modifications.
- **Merge-on-read**: write new files and merge old+new during reads.

Robusta chooses **merge-on-read**, because feature backfills are frequent and often add new columns; rewriting all data repeatedly would be too expensive. The “small files” downside can be mitigated by consolidation jobs or batching backfills.

📄 From the source: Finally, offline-generated features must be joined with other training data. Robusta uses a **bucketed join**: enforce consistent partitioning (especially by user id) so each worker can compute RHS (Robusta features) per partition on-demand and join with LHS (impressions + logged features) efficiently. For non-user features, shuffles are needed to align partitioning. Output is written as Parquet, and Robusta uses a custom Parquet writer to append generated columns without loading all LHS columns into memory (Figure 5).

📄 From the source: Snap reports that freeing ML engineers from touching online systems and waiting for logs accelerates feature creation, and gives teams access to more advanced feature types (e.g., sparse id list features, long windows, near-real-time features). They say Robusta produced impactful features and sizable business gain (no numbers provided).

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Feature engineering | Turning raw engagement data into model inputs that are predictive for recommendations. |
| Recommendation system | A model-driven system that ranks/selects content (Snaps) for a user, using behavioral and contextual signals. |
| Training | Building model parameters from historical labeled data (e.g., impressions and outcomes). |
| Inference (online scoring) | Using a trained model in production to score/rank candidates for a request, using the latest available features. |
| Training-serving skew | A mismatch between features used in training vs inference (different data, timing, transforms, or join logic), leading to degraded online performance. |
| Forward fill (feature logging) | Logging feature values from online serving, then using those logs as the training feature matrix. |
| Backfill | Recomputing or adding features for historical data ranges (often due to new feature definitions, bug fixes, or late data). |
| Robusta | Snap’s in-house feature platform focused on scalable aggregation features with offline generation + near-real-time updates. |
| Feature platform | Infra that standardizes how features are defined, computed, stored, served, logged, and reused across models/teams. |
| Associative operator | An operator where grouping doesn’t change the result, enabling tree-style parallel reduction. |
| Commutative operator | An operator where order doesn’t matter, enabling flexible partitioning/shuffling. |
| Aggregation feature | A feature computed by aggregating events (e.g., counts/sums over a window) by one or more keys. |
| Map / combine / finalize | Robusta’s decomposition of aggregation: map event→state, combine states, finalize state→feature value. |
| Intermediate representation (state) | The stored “partial aggregate” (e.g., count, sketch, list) that can be merged and later finalized. |
| Sliding window | “Last \(W\)” time range features (e.g., views in last 24h) whose value changes as time passes. |
| Pre-aggregated block | An intermediate representation computed for a fixed time bucket (e.g., one 5-min block for user X). |
| Granularity hierarchy | Multiple bucket sizes (5m, 1h, 12h, 1d…) used so windows can be assembled from fewer blocks. |
| Lambda architecture | Using both streaming (fresh, low-latency) and batch (complete, correct) pipelines to compute the same logical result. |
| Spark | The distributed compute engine used by Robusta for both streaming and batch aggregation jobs. |
| Dataproc Spark | A managed Spark runtime referenced by the blog (Google Cloud Dataproc). |
| Dataset API | Spark’s typed API to implement custom data sources/loaders. |
| Spark SQL | SQL execution on Spark used to transform input engagement data before aggregation. |
| Declarative feature spec | A YAML config that defines the SQL transform + aggregation definitions without manual service changes. |
| Base feature | In the blog’s config model, one aggregation definition that can produce multiple windowed features. |
| Aggregation key | The group-by keys that define “who/what” the feature is about (user, snap, channel, etc.). |
| `group_by_selectors` | A mapping in the YAML that pins input columns to semantic concepts for consistent serving-time lookup. |
| Selector enum | The “semantic concept” values used to map differently named IDs across contexts (e.g., `snap_id` vs `id`). |
| `DOCUMENT_ID` | The blog’s example selector concept for a content identifier used consistently across training/serving. |
| `primary_selector` | The YAML field that defines the primary key for the base feature (how the state is stored/partitioned). |
| Feature store | The online storage/service used to fetch feature values (or intermediate representations) during inference. |
| Key-value store | A low-latency store for point lookups (the blog mentions Aerospike as an example). |
| Aerospike | An example key-value database for serving intermediate blocks or final features online. |
| Iceberg table | An Apache Iceberg table storing intermediate blocks for high-throughput offline access and point-in-time computation. |
| Time bucket | A discretized time interval (e.g., 5-min) used to store blocks and support point-in-time constraints. |
| Point-in-time correctness | For each training impression at time \(t\), compute features exactly as they would have been available online at \(t\). |
| Feature version pointer | A value logged online indicating the latest ingested time bucket, used to bound offline computation to match online availability. |
| Shard | A partition of keys assigned to a worker for scalable offline computation. |
| In-memory map | A per-worker map keyed by primary key holding loaded blocks for fast repeated access during point-in-time generation. |
| Binary search tree | The blog’s data structure to quickly find blocks overlapping a time range for a specific impression. |
| Candidate ranking | A stage where many candidate items are scored and sorted per request, often benefiting from precomputed candidate features. |
| Document index | An online index that can store preassembled features for candidates (mentioned as an option). |
| Copy-on-write | Backfill strategy that rewrites old files with updates, expensive when backfills are frequent. |
| Merge-on-read | Backfill strategy that writes new files and merges at read time, favored by Robusta for frequent new columns. |
| Compaction / consolidation | Periodic jobs that combine many small files into larger ones to reduce read overhead. |
| Bucketed join | Join strategy where both sides are partitioned/bucketed by the join key(s) to reduce shuffle and enable per-bucket compute. |
| LHS / RHS | “Left hand side” input dataset (impressions + other features) and “right hand side” on-demand Robusta features. |
| Shuffle | A distributed repartitioning step in Spark needed when partitioning doesn’t align (e.g., non-user features). |
| Parquet | Columnar file format used for training datasets and the joined output. |
| Columnar append | Appending new feature columns without materializing all existing columns in memory, using a custom Parquet writer. |
| Sparse id list features | Feature type mentioned by the blog: store lists of sparse events/IDs with context for modeling. |

## TL;DR (5 bullets max)

- **Robusta** is Snap’s feature platform for recommendation systems that speeds iteration by automating many aggregation features.
- It relies on **associative/commutative** aggregations, enabling scalable distributed computation via **map/combine/finalize**.
- It supports **near-real-time sliding windows** by storing hierarchical **pre-aggregated blocks** and assembling windows on demand.
- It tackles **training-serving skew** via **point-in-time correctness**: offline features are bounded by a logged **feature version pointer**.
- It reduces dependence on risky online code changes by enabling **offline feature generation** plus efficient **bucketed joins** into training data.

## 1. Prerequisites — concepts you need first

### Feature engineering for recommendation models

**What it is:** Feature engineering is turning raw engagement events (views, likes, shares, follows) into numerical/categorical inputs a model can learn from.

**Why it matters here:** Robusta exists because recommender performance often depends on many “count-like” behavioral features (recent views, long-term preferences, popularity over windows) that must be computed consistently for both training and inference.

**How it works (tiny example):** Suppose user `u1` views Snap `s9` at times \(t_1, t_2, t_3\). A simple feature at inference time might be:

- `user_views_last_24h(u1) = 3`
- `snap_views_last_6h(s9) = 1200`

These are not raw events; they are aggregations that compress many events into stable signals.

### Training vs inference (and why their pipelines differ)

**What it is:** Training runs on historical data and can do heavy offline joins and scans. Inference runs per request, has strict latency budgets, and can only access what has been ingested into online stores.

**Why it matters here:** Robusta deliberately separates where work happens:

- **Training** can compute features offline from Iceberg blocks for quick experiments.
- **Inference** fetches latest blocks/features from an online store and scores candidates in real time.

**How it works (tiny example):** For an impression at `2026-05-31T10:03Z`, training must compute features “as-of 10:03Z”, not “as-of now”.

### Training-serving skew (the silent model killer)

**What it is:** Training-serving skew happens when training features are computed differently than serving features: different transforms, missing/extra data, different window alignment, different join keys, or different “latest available” semantics.

**Why it matters here:** The blog’s point-in-time system is mainly a skew-prevention system. Without it, the model learns on one distribution but is evaluated in production on another.

**How it works (tiny example):** If inference uses “latest ingested minute bucket” and training uses “complete future data”, then training sees higher counts than inference. The model may over-weight these features and underperform online.

### Feature logging (forward fill) vs offline backfill/generation

**What it is:** Two common ways to get training features:

- **Forward fill (logging):** record the features served online alongside each impression.
- **Offline generation/backfill:** recompute features for impressions later from stored raw data or intermediate blocks.

**Why it matters here:** Forward fill is slow to iterate (wait weeks for logs) and forces feature logic into online services. Offline generation accelerates experimentation but must solve point-in-time correctness to avoid skew.

**How it works (tiny example):**

- Forward fill: at serving time, log `snap_views_last_24h=1200` with impression row.
- Offline generation: later, compute that 1200 from blocks up to the same ingestion watermark as serving had at that moment.

### Associative + commutative aggregation (why Robusta can scale)

**What it is:** If you can represent a feature as a “mergeable state” where merge is associative/commutative, you can shard data arbitrarily, compute partials in parallel, and merge results later.

**Why it matters here:** Robusta’s entire pipeline (streaming + batch, rolling up windows, point-in-time assembly) depends on this property.

**How it works (tiny example):** For counts:

- Map: event → `1`
- Combine: `a + b`
- Finalize: identity (the count)

For approximate quantiles, the intermediate state might be a sketch (mergeable summary).

### Point-in-time correctness (what “as-of” really means)

**What it is:** For each training example (an impression at time \(t\)), compute the feature values using only the data that would have been available online by time \(t\) (and by the ingestion status at that time).

**Why it matters here:** It is the key mechanism to align training and serving and avoid optimistic leakage.

**How it works (tiny example):** If the online feature store had ingested data only up to bucket `10:00`, then for an impression at `10:03`, offline must also cap itself at `10:00`, even if later buckets exist offline.

## 2. The problem

📄 From the source: Snap’s recommendation teams faced high friction extracting modeling signals:

- **Risky dependency on online code**: forward fill required implementing features in critical serving services.
- **Slow iteration**: wait weeks for enough feature logs to train a model.
- **Duplicate infra**: each team rebuilt similar pipelines; sharing features was “almost impossible”.

🧠 Engineering knowledge: These symptoms usually indicate the org lacks a “feature contract” that spans:

- consistent definitions (keys, windows, transforms),
- shared computation infrastructure,
- and point-in-time semantics (to avoid skew).

## 3. The solution at a glance

```mermaid
flowchart TD
  A["Engagement events (views, shares, etc.)"] --> B["Robusta feature spec (YAML)"]
  B --> C["Spark SQL transform"]
  C --> D["Aggregation engine (map/combine)"]
  D --> E["Streaming Spark (minute blocks)"]
  D --> F["Batch Spark (hour/day blocks)"]
  E --> G["Intermediate blocks (Iceberg table)"]
  F --> G
  E --> H["Online store (e.g., Aerospike)"]
  F --> H

  subgraph Serving["Online inference (low latency)"]
    I["Scoring service"] --> J["Fetch blocks or final features"]
    J --> H
    J --> K["Assemble + finalize"]
    K --> I
  end

  subgraph Training["Offline training (heavy compute)"]
    L["Impressions + labels"] --> M["Point-in-time feature generator (S3)"]
    M --> G
    M --> N["Training dataset (Parquet)"]
  end
```

In one paragraph: Robusta lets ML engineers define aggregation features declaratively, computes mergeable intermediate blocks in Spark using a streaming+batch lambda pipeline, stores blocks in Iceberg (and optionally in an online KV store), serves features either preassembled or assembled at scoring time, and generates training features offline with point-in-time correctness using a logged “feature version pointer” to match what the online store had ingested.

## 4. How it works — step by step

We’ll trace one running example end-to-end, and we’ll explicitly distinguish **training** vs **inference** at each step.

### Running example: “Snap popularity” and “user engagement” features

💭 Assumption / hypothetical: We are building a model that ranks candidate Snaps for the “Discover” surface.

We want features like:

- `snap_total_views_{6h,30d}` grouped by `snap_id` (candidate-level popularity)
- `user_total_views_{24h,30d}` grouped by `user_id` (user-level activity)

Both are sliding-window counters and fit Robusta’s associative/commutative aggregation model.

### Step-by-step flow

1. **Define features (declarative spec).** An ML engineer writes a YAML config with:
   - a SQL query to clean/transform raw engagement data, and
   - a `features` section that defines aggregations and windows.
2. **Compute intermediate blocks (Spark).**
   - **Streaming Spark** emits minute-level blocks for freshness.
   - **Batch Spark** emits hour/day blocks for completeness and rolls up larger intervals.
3. **Store intermediate blocks.**
   - In **Iceberg** for offline point-in-time generation and experimentation.
   - Optionally in a **KV store** (e.g., Aerospike) for fast online lookups.
4. **Inference (online scoring).**
   - The scoring service either fetches **final features** (preassembled, S1) or fetches **blocks** and assembles+finalizes on the request path (S2).
5. **Training (offline feature generation).**
   - For each historical impression at time \(t\), compute feature values using only blocks up to the **feature version pointer** that was logged online at time \(t\) (S3).
6. **Join into training data.**
   - Use **bucketed joins** to limit shuffle and append generated columns to Parquet efficiently.

### Sequence diagram: inference vs training

```mermaid
sequenceDiagram
  participant User as User
  participant Score as Scoring service
  participant Store as Feature store (KV)
  participant Model as Ranking model
  participant Log as Feature logger
  participant Train as Offline training pipeline
  participant Ice as Iceberg blocks table

  User->>Score: Request candidates for user u1
  Score->>Store: Fetch latest blocks/features (u1, snap candidates)
  Store-->>Score: Blocks or final feature values
  Score->>Model: Assemble/finalize and score candidates
  Model-->>Score: Scores
  Score->>Log: Log impression, feature version pointer, keys

  Train->>Ice: Load blocks up to logged version pointer
  Ice-->>Train: Intermediate blocks for keys
  Train->>Train: Assemble/finalize features as-of impression time
  Train-->>Train: Write training rows (Parquet)
```

## 5. Deep dive — internals

### Declarative feature definition (YAML + semantic selectors)

In simple terms: Robusta uses a declarative YAML spec so ML engineers can add aggregation features without touching risky online services.

📄 From the source: The config has two parts: (1) a SQL statement to transform/filter/deduplicate, and (2) aggregation definitions that reference the SQL output columns.

🧠 Engineering knowledge: The tricky part isn’t “SQL vs not SQL”; it’s making sure the same **keys** and **definitions** are used consistently across:

- offline aggregation jobs,
- online serving lookups,
- and point-in-time training generation.

Below is a simplified, faithful-to-the-blog shape of the spec (names are illustrative):

```yaml
query: |
  SELECT
    user_id,
    snap_id,
    discover_channel,
    event_time,
    1 AS viewed
  FROM discover_view_events
  WHERE is_valid = true

features:
  - name: discover_snap_total_viewed_counts
    primary_selector: DOCUMENT_ID
    group_by_selectors:
      snap_id: DOCUMENT_ID
      discover_channel: CHANNEL_ID
    aggregations:
      - op: sum
        input: viewed
        windows: [six_hours, thirty_days]
```

📄 From the source: `group_by_selectors` maps input columns to an enum that pins the column to a semantic concept (e.g., `snap_id` pinned to `DOCUMENT_ID`). The point is: the same concept might be named differently in different contexts (training data vs serving request); pinning reduces accidental mismatch.

### The aggregation model: map, combine, finalize

In simple terms: each event becomes a small “state”, states are merged, then state is turned into a feature value.

📄 From the source: Robusta’s core assumption is associative + commutative operations, enabling efficient distributed aggregation.

🧠 Engineering knowledge: This is a “monoid-like” design: define a mergeable state with an identity element, so you can reduce in parallel.

Worked example (count views):

| Function | Input | Output |
|---|---|---|
| `map(event)` | `view(user=u1, snap=s9, t=...)` | `state = 1` |
| `combine(a, b)` | `a=17`, `b=5` | `22` |
| `finalize(state)` | `22` | feature value `22` |

Worked example (list of sparse events):

| Function | Input | Output |
|---|---|---|
| `map(event)` | `share(user=u1, snap=s9, ctx={camera=..., country=...})` | `[(t, ctx)]` |
| `combine(a, b)` | two lists | concatenated list (order-insensitive if treated as a multiset) |
| `finalize(state)` | list | truncated list / embedding / derived stats |

### Sliding windows via pre-aggregated blocks (Figure 1)

In simple terms: instead of recomputing “last 24h” from raw events, precompute blocks at multiple time bucket sizes and assemble the window from a few blocks.

📄 From the source: Robusta stores intermediate representations for a hierarchy of time ranges (e.g., 5-min granularity as the smallest), then assembles blocks to answer sliding window queries.

Here’s the idea in a diagram:

```mermaid
flowchart LR
  subgraph Timeline["Time (bucketed)"]
    t0["..."] --> t1["12:00"] --> t2["12:05"] --> t3["12:10"] --> t4["..."] --> tN["13:10"]
  end

  subgraph Blocks["Pre-aggregated blocks per key"]
    b5["5-min blocks"] --> b1h["1-hour rollups"] --> b12h["12-hour rollups"] --> b1d["1-day rollups"]
  end

  t2 -. "events in bucket" .-> b5
  b5 -. "combine (associative)" .-> b1h
  b1h -. "combine" .-> b12h
  b12h -. "combine" .-> b1d
```

📄 From the source: For a window query at (example) “5/5 1:14pm with a 24-hours sliding window”, timestamps are rounded down to the smallest granularity (5 min), and the system assembles blocks that cover the window. The blog gives a worst-case combine count:

📄 From the source: If each granularity contains \(M\) smaller granularities (e.g., 1h has 12×5m) and the window uses \(N\) consecutive granularities, the worst case does \(((M-1)\*N - 1)\) combines to assemble blocks.

🧠 Engineering knowledge: Practically, you tune the hierarchy so typical windows assemble from \(O(\log W)\) or a small constant number of blocks, and you cache common assemblies if needed.

### The lambda pipeline in Spark (Figure 2)

In simple terms: streaming keeps features fresh, batch fixes completeness and provides larger rollups.

📄 From the source: Both streaming and batch components run in Spark. Streaming emits minute-level pre-aggregations for freshness. Batch emits hour/day-level for completeness; larger intervals (like week) roll up smaller intervals.

ASCII sketch of the pipeline:

```
Raw events -> Spark SQL transform -> map/combine -> blocks
  - streaming: minute blocks
  - batch: hour/day blocks, rollups
Blocks -> Iceberg (offline) and/or KV store (online)
```

🧠 Engineering knowledge: Lambda architectures add operational complexity (two paths) but are often a pragmatic compromise when you need both “fast” and “complete” in the presence of late/out-of-order data.

### Where data lives: Iceberg vs online KV store

In simple terms: Iceberg is for big offline scans and point-in-time computation; KV stores are for low-latency point lookups in serving.

📄 From the source: Intermediate representations can be stored in a KV store like Aerospike or in Iceberg tables. Iceberg enables offline feature generation and point-in-time lookups at scale.

🧠 Engineering knowledge: The key is that **the stored unit is the intermediate block/state**, not necessarily the final feature, which makes backfills and “as-of” computation tractable.

Concrete mental model (table):

| Dimension | Iceberg (offline blocks) | KV store (online blocks/features) |
|---|---|---|
| Typical access pattern | Large scans, partition pruning by shard + time bucket | Point lookups by key (+ sometimes bucket) |
| Latency goal | Throughput over latency | Low p99 latency per request |
| Best for | Offline training datasets, point-in-time joins, experimentation | Online inference feature fetches |
| Point-in-time semantics | Natural (cap by bucket/version pointer) | Possible but expensive to store all timestamps |
| Backfill behavior | Append/merge new files, then read with merge-on-read | Usually avoid large historical rewrites; keep latest |

### Serving modes S1 and S2: preassemble vs assemble at scoring time

In simple terms: if you’ll reuse candidate features many times, precompute them; otherwise assemble on-demand.

📄 From the source: S1 corresponds to candidate ranking features; it makes sense to assemble blocks offline and push final features to a KV store or document index. S2 assembles online and is suitable for low cache hit-rate or smaller-scale use cases.

Comparison table:

| Mode | What is stored online? | Serving compute | When it’s attractive |
|---|---|---|
| S1 | Final features | Low | Many repeated candidates, high reuse, tight latency |
| S2 | Intermediate blocks | Medium | Lower scale, low reuse, or you want flexibility per-request |

### Point-in-time lookup (S3): the “feature version pointer” trick

In simple terms: log what the online store had ingested at serving time, then cap offline computation to that same ingestion frontier.

📄 From the source: Online scoring always fetches the latest available feature values. Offline feature generation must reproduce the same behavior; otherwise, it introduces discrepancy (training-serving skew).

📄 From the source: Storing every key’s value at every minute is infeasible. The blog’s example: \(100M\) keys with 1-minute granularity for 30 days would be \(4320\) billion key-timestamps.

📄 From the source: Offline generation inputs include impression time, lookup keys, and a **feature version pointer** that indicates the latest time bucket ingested into the online DB when features were fetched online.

Here’s an end-to-end diagram of the S3 worker flow (Figure 4 recreated):

```mermaid
flowchart TD
  A["Input table: impressions\n(impression_time, keys, feature_version_pointer)"] --> B["Shard + time-range planner"]
  B --> C["Worker for shard S, time range R"]
  C --> D["Iceberg scan\n(load blocks for shard S,\nfor needed granularities,\nup to version pointer)"]
  D --> E["In-memory map\nkey -> blocks by time bucket"]
  E --> F["Per-impression query\n(find buckets overlapping window)"]
  F --> G["Assemble blocks\n(combine)"]
  G --> H["Finalize"]
  H --> I["Output: feature columns\n(Parquet)"]
```

📄 From the source: To speed repeated “range queries” over time buckets per key, Robusta uses a **binary search tree** (BST) to locate blocks for the needed intervals.

🧠 Engineering knowledge: In practice you could implement this as:

- a sorted array of bucket timestamps with binary search,
- an interval tree,
- or a B-tree-like structure,

as long as per-impression lookups are \(O(\log B)\) rather than scanning all buckets.

Worked example (tiny):

- Impression at `13:14`, window = last `24h`.
- Logged version pointer = `13:10` (meaning online had ingested up to 13:10).
- Offline loads blocks up to 13:10, then assembles the window ending at 13:10, matching online’s “latest available” behavior at that time.

### Backfill: copy-on-write vs merge-on-read

In simple terms: Robusta prefers “append new backfill files and merge when reading” instead of rewriting huge historical files every time you add a feature column.

📄 From the source: The blog describes two approaches:

- Copy-on-write: rewrite old files with modifications.
- Merge-on-read: write new files and merge old and new at read time.

📄 From the source: Robusta chooses merge-on-read because:

- backfills touch many files and are frequent for experimentation,
- many backfills add brand-new columns (rewriting doesn’t reduce reads much),
- merging is relatively cheap since the system already loads relevant data per shard.

🧠 Engineering knowledge: Merge-on-read’s common pain is “small files”, which increases read overhead. Compaction/consolidation jobs mitigate this by periodically merging small files into larger ones.

Worked example (what actually changes on disk):

```
Base data (already written):
  file F0: [ (key=u1, bucket=13:00, state=count=7), (key=u2, bucket=13:00, state=count=3) ]

Backfill adds a new derived column/state, e.g. state2=approx_quantile_sketch:

Copy-on-write:
  - read F0
  - write F0' with extra column/state2 for every row
  - delete/replace F0

Merge-on-read:
  - write a delta file D1 containing only the new column/state2:
      D1: [ (key=u1, bucket=13:00, state2=...), (key=u2, bucket=13:00, state2=...) ]
  - keep F0 unchanged
  - readers load F0 + D1 and merge in memory at read time
```

### Bucketed join + columnar append (Figure 5)

In simple terms: partition training data by user id, compute user features per partition, and append feature columns to Parquet without loading all existing columns.

📄 From the source: Robusta’s offline feature computation requires input partitioning aligned with Iceberg stats partitioning. They enforce consistent user-id partitioning to reduce shuffles, then use bucketed joins.

Diagram:

```mermaid
flowchart LR
  subgraph LHS["LHS: impressions + logged features (bucketed by user_id)"]
    L1["bucket 17"] --> L2["bucket 18"]
  end
  subgraph RHS["RHS: Robusta features (computed on demand per bucket)"]
    R1["compute features for bucket 17"] --> R2["compute features for bucket 18"]
  end
  L1 --> J1["join in worker 17"]
  R1 --> J1
  L2 --> J2["join in worker 18"]
  R2 --> J2
  J1 --> O["Output Parquet\n(append feature columns)"]
  J2 --> O
```

📄 From the source: For non-user features, the LHS lookup keys must be shuffled to align partitioning; after producing features, they shuffle again to match LHS partitioning on user ids.

📄 From the source: Output rows preserve the same order as input rows within a partition. A custom Parquet writer appends generated columns without loading all LHS columns into memory.

## 6. Scaling & performance math

### Why “store every timestamp” explodes

📄 From the source: With \(100M\) keys, 1-minute buckets, 30 days:

\[
100{,}000{,}000 \times 60 \times 24 \times 30 = 4{,}320{,}000{,}000{,}000
\]

That is **4.32 trillion** key-minute entries. Even if each entry were only 16 bytes (💭 hypothetical), that’s \(\approx 69\) TB just for raw values, before overheads, indexing, replication, and multiple features/windows.

### Why intermediate blocks are the right “unit”

🧠 Engineering knowledge: Storing mergeable intermediate blocks:

- avoids recomputing final values for every key every minute,
- enables cheap rollups (combine blocks),
- and enables point-in-time capping (load only blocks \(\le\) version pointer).

### Assembly cost intuition

📄 From the source: worst-case assembly combines scale like \(((M-1)\*N - 1)\) when composing granularities.

💭 Assumption / hypothetical: Suppose smallest granularity is 5 minutes, and you have 1-hour blocks (12×5m). If a 24h window is assembled from 24×1h blocks, \(M=12, N=24\) gives:

\[
((12-1)\*24 - 1) = 263
\]

combines in the worst case. This motivates using coarser rollups (12h, 1d) to reduce combines in typical queries, and/or preassembly for heavy-reuse scenarios (S1).

### What changes at 10x / 100x

🧠 Engineering knowledge:

- **10x events/day**: Spark aggregation throughput and shuffle pressure become the bottleneck; you’ll need careful partitioning, skew handling, and possibly approximate states.
- **100x keys**: online KV footprint and cache hit-rates dominate; S1 preassembly becomes more attractive, and offline point-in-time generation must shard more aggressively and avoid per-impression overhead.
- **More windows/features**: intermediate block storage grows; compaction and table maintenance become critical (especially with merge-on-read backfills).

## 7. Design decisions & alternatives

| Decision in Robusta | Why it helps | Alternatives | When alternatives win |
|---|---|---|---|
| Declarative spec (YAML + SQL) | Lowers barrier for ML engineers, centralizes logic | Embed logic in services; custom DSL; feature store UI | If you need arbitrary per-request logic tightly coupled to service behavior |
| Associative/commutative focus | Enables scalable merging and rollups | Support arbitrary transforms with full recompute | If your most valuable features are non-mergeable (complex sessionization, heavy joins) |
| Lambda (streaming + batch) | Freshness + completeness | Pure streaming; pure batch | Pure streaming if late data handling is robust and ops are mature; pure batch if freshness isn’t needed |
| Store intermediate blocks | Enables point-in-time and backfills | Store only final features | Final-only if features are stable, cheap to backfill, and point-in-time is handled elsewhere |
| Merge-on-read backfill | Cheaper frequent experimentation | Copy-on-write | Copy-on-write when reads must be minimal-latency and write rates are low |
| Bucketed join + column append | Lower shuffle/memory and stable ordering | Standard repartition+join | Standard joins when partition alignment is hard or datasets are small |

🧠 Engineering knowledge: A key architectural choice is **where you enforce correctness contracts**:

- “semantic selectors” enforce key consistency,
- “feature version pointers” enforce ingestion frontier consistency,
- and the shared aggregation engine enforces transform consistency.

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Online/offline mismatch (skew) due to missing version pointer | Training eval drops vs online metrics | Model underperforms in prod | Recompute training set with correct pointers | Make pointer logging mandatory; validate as-of behavior in tests |
| Late/out-of-order events | Data quality checks; batch-stream deltas | Incorrect short-window features | Backfill affected buckets | Watermarks, dedupe, and batch reconciliation |
| Hot partitions (skewed keys) | Spark task time skew; KV hotspots | Slow jobs; serving latency spikes | Add salting / split hot keys | Adaptive partitioning; detect and special-case hot keys |
| Iceberg small-file explosion (merge-on-read) | Table metadata size; scan planning time | Slower offline generation | Run compaction/consolidation | Batch backfills; periodic compaction |
| Streaming lag (minute blocks delayed) | Pipeline lag metrics | Serving uses stale features | Fall back to coarser blocks | Alerting + autoscaling; backpressure controls |
| Wrong selector mapping (`DOCUMENT_ID` mismatch) | Feature null rates; join miss rates | Missing features in serving/training | Fix mapping; backfill | Schema registry + semantic validation |
| KV store capacity/latency issues | p99 fetch latency; error rates | Serving errors or timeouts | Degrade gracefully (S1 cache); fallback to offline-preassembled | Capacity planning; multi-tier caches |

## 9. Critical evaluation

**Strengths**

- **Strong abstraction:** mergeable state (map/combine/finalize) makes many feature types operationally tractable.
- **Faster iteration:** offline generation avoids waiting weeks for forward-fill logs and reduces risky service changes.
- **Correctness story:** feature version pointers are a concrete mechanism to enforce as-of semantics.

**Weaknesses / limitations**

- **Scope constraint:** non-associative features (sessionization, exact distinct with deletes, complex joins) are harder or impossible without approximation or redesign.
- **Lambda complexity:** dual pipelines raise operational burden (two sources of truth to reconcile).
- **Semantic mapping risk:** selector enums help, but incorrect mappings can silently drop features.

**Improvements (general)**

- Add “contract tests” that compare online assembly vs offline point-in-time assembly for sampled keys/times.
- Provide tooling to surface feature lineage (spec → blocks → serving fetch → training join) for debugging skew.

## 10. Interview angle (Staff / Principal)

### How to present this design

Describe Robusta as a **feature computation and correctness platform**:

- The computation contract: associative/commutative mergeable states.
- The serving contract: fetch latest ingested blocks and assemble/finalize under latency constraints.
- The training contract: reproduce serving semantics with point-in-time correctness using version pointers.

### Follow-up questions (with model answers)

1. **How does this reduce training-serving skew?**
   <details><summary>Answer</summary>It logs the ingestion frontier (feature version pointer) seen online and caps offline computation to that same frontier, so training features reflect what serving could actually access at the time of impression.</details>

2. **Why store intermediate blocks instead of final features?**
   <details><summary>Answer</summary>Intermediate blocks are mergeable, cheaper to roll up, and allow point-in-time recomputation without materializing values for every key at every timestamp. They also make backfills practical.</details>

3. **When would you choose S1 vs S2 for serving?**
   <details><summary>Answer</summary>S1 when features are reused across many requests/candidates and latency is tight (precompute final features). S2 when scale is smaller or reuse is low and you prefer flexibility (assemble from blocks on-demand).</details>

4. **What’s the biggest operational risk?**
   <details><summary>Answer</summary>Silent correctness drift: selector mismatches, ingestion frontier mismatches, or stream/batch divergence can degrade models without obvious failures. You need strong validation and observability.</details>

5. **How do backfills interact with point-in-time?**
   <details><summary>Answer</summary>Backfills add new blocks/files for past buckets. Point-in-time queries must still cap by the version pointer that was logged online at impression time; otherwise backfilled data can leak “future” into training.</details>

6. **How would you handle a non-associative feature request?**
   <details><summary>Answer</summary>Either approximate it with a mergeable sketch/state, redesign it into mergeable components, or explicitly route it through a different pipeline (accepting higher cost) while maintaining point-in-time semantics.</details>

### Common mistakes

- Treating “offline is more complete” as harmless (it causes leakage/skew).
- Not standardizing key semantics (IDs named differently across contexts).
- Ignoring small-file/metadata overhead in merge-on-read storage layouts.

## 11. Key insights & reusable patterns

- **Store mergeable states, not just final values.**
- **Make “as-of” semantics explicit** (version pointers, watermarks) instead of implied.
- **Partition-aligned computation** (bucketed joins) is often more impactful than micro-optimizing transforms.
- **Offer multiple serving modes** (precompute vs assemble) and let use cases choose.

## 12. Common misconceptions

- “If I train on more complete offline data, the model will be better.” (Not if serving can’t see that data.)
- “Feature stores solve feature engineering.” (They solve serving/storage; you still need computation, backfills, and correctness.)
- “Sliding windows only change when new events arrive.” (Windows change with time passing even without new events.)

## 13. Revision cheat sheet

- **Forward fill (logging)**: fast to implement once, slow to iterate, ties you to online services.
- **Offline generation**: faster iteration, requires **point-in-time correctness**.
- **Core abstraction**: event → state (`map`), state ⊕ state (`combine`), state → feature (`finalize`).
- **Sliding windows**: assemble from hierarchical pre-aggregated blocks.
- **Skew prevention**: cap offline by logged **feature version pointer**.
- **Backfill strategy**: merge-on-read + compaction to manage small files.
- **Join strategy**: bucketed join aligned on user-id partitions + columnar Parquet append.

## 14. Self-test questions

1. Why do associative and commutative properties matter for a feature platform?
   <details><summary>Answer</summary>They allow arbitrary partitioning and parallel reduction, so you can compute and roll up features at scale, and assemble windows from precomputed blocks without depending on event order.</details>

2. What is training-serving skew, and how does it show up in production?
   <details><summary>Answer</summary>It’s when training features differ from serving features due to timing/transforms/joins/availability. The model may validate well offline but underperform online because it sees a different feature distribution.</details>

3. What is the “feature version pointer” used for?
   <details><summary>Answer</summary>It records the online ingestion frontier at the moment of scoring, so offline point-in-time generation can cap itself to the same frontier and reproduce online behavior.</details>

4. When is it better to preassemble final features offline (S1)?
   <details><summary>Answer</summary>When the same candidates are scored repeatedly across many requests and you need low-latency serving, so you trade offline compute for faster online fetches.</details>

5. Why does merge-on-read make sense for feature backfills?
   <details><summary>Answer</summary>Because backfills are frequent and often add new columns, rewriting entire datasets (copy-on-write) is too expensive, while merging at read time is manageable given per-shard loads and can be optimized with compaction.</details>

6. Why is bucketed join useful in Robusta’s offline pipeline?
   <details><summary>Answer</summary>It aligns partitioning between impressions (LHS) and feature computation (RHS), reducing shuffle and enabling per-partition on-demand feature generation and efficient Parquet column appends.</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Introduction | Feature engineering is crucial for recommendation systems, less so for CV/NLP | 📰 plain English; §1 Feature engineering prerequisite |
| Intro (Snap context) | Snap ML surfaces right content; engineers spent lots of time on features | 📰 plain English; §2 The problem |
| “We present Robusta” | Introduces Robusta feature platform | 📰 plain English; Keywords: Robusta; §3 diagram |
| Feature Engineering Challenges | Teams relied on forward fill, logging features in serving and waiting weeks | 📰 plain English; §2; §1 logging vs offline generation |
| Bottleneck (1) | MLEs unfamiliar with online services, risky to touch | 📰 plain English; §2 |
| Bottleneck (2) | Long turnaround time to evaluate features | 📰 plain English; §2 |
| Bottleneck (3) | Duplicate infra, hard to share features | 📰 plain English; §2 |
| Designing Robusta | Focus on associative/commutative aggregation features | 📰 plain English; §5 map/combine/finalize |
| “>80% signals” | Aggregation features sometimes more than 80% of signals | 📰 plain English; §5 aggregation model |
| Similar systems | References Airbnb Zipline and Uber Palette | 📰 plain English; References |
| Goals | Unified framework, share features, near-real-time updates, offline generation | 📰 plain English; §3 solution |
| Challenges: Velocity | Declarative spec, no manual deployments, low risk | §5 declarative YAML; §3 overview |
| Challenges: Scale | Thousands of features, many windows/keys, billions events/day | §2; §6 scaling; Keywords: sharding |
| Challenges: Correctness | Point-in-time correctness for near-real-time sliding windows | §1 point-in-time prerequisite; §5 S3 deep dive |
| Associative and commutative operators | Defines properties and why they help | §1 associative/commutative prerequisite; §5 aggregation model |
| MapReduce/Beam analogy | map/combine/finalize like data processing frameworks | §5 aggregation model |
| Example ops | count, sum, approximate quantiles are expressible | §5 aggregation model |
| “List” representation | Can model operations by restoring input elements, useful for sparse signals | §5 aggregation model (list example); Keywords: sparse id list features |
| Sliding Window Support | Sliding windows change with time, need decomposability | §5 sliding window deep dive |
| Figure 1 | Pre-aggregated blocks hierarchy to assemble windows | §5 sliding window diagram |
| Assembly example | Rounding to 5-min, assembling blocks for 24h window | §5 sliding window explanation |
| Combine-count formula | Worst-case combines \(((M-1)\*N-1)\) | §5 sliding window; §6 assembly math |
| System components | Architecture: Spark aggregation engine, lambda (stream + batch) | §3 architecture mermaid; §5 lambda pipeline |
| Streaming path | Minute-level emits for freshness | §5 lambda pipeline; §4 flow |
| Batch path | Hour/day emits for completeness | §5 lambda pipeline; §4 flow |
| Iceberg sink | Write blocks to Iceberg for offline generation | §3 diagram; §5 Iceberg vs KV |
| Online serving options | Write blocks to store and assemble at scoring or preassemble offline | §5 serving modes; §4 step-by-step |
| Two training modes | Forward fill logs vs offline generation | 📰 plain English; §1 logging vs backfill; §4 flow |
| Bucketed join mention | Implemented bucketed join to join feature sources | §5 bucketed join deep dive |
| Declarative Feature Definition | YAML has SQL + aggregation definitions | §5 declarative spec |
| Figure 3 | Example feature config and explanation of base features/windows | §5 YAML example; Keywords: base feature |
| Why separate features section | Hard to express multiple keys/windows in one SQL | §5 declarative spec |
| Selector enum pinning | `group_by_selectors` pins semantic concepts like `DOCUMENT_ID` | §5 declarative spec; Keywords: selectors |
| Near-realtime pipeline | Both streaming and batch in Spark; customers implement data sources via Dataset API | §5 lambda pipeline; Keywords: Dataset API |
| SQL transform step | Use Spark SQL to apply query in spec | §3/§4 flow; §5 lambda pipeline |
| Hundreds of aggregations | Execute map/combine to produce blocks for intervals | §5 aggregation model; §4 flow |
| Accessing the features | Intermediate reps in KV store or Iceberg; need combine/finalize | §5 Iceberg vs KV; §5 serving modes |
| S1 | Candidate ranking features, preassemble offline, push to KV/index | §5 serving modes S1/S2 |
| S2 | Assemble online from KV blocks | §5 serving modes S1/S2 |
| S3 | Point-in-time lookup in offline generation | §5 point-in-time deep dive |
| Point in Time Query intro | Need reproduce online behavior offline to avoid discrepancy | §1 skew prerequisite; §5 S3 deep dive |
| Naive timestamp table | Infeasible at scale | §5 S3; §6 scaling math |
| “100M keys” math | 4320B keys for 30 days, plus recompute per minute | §5 S3; §6 math |
| Store blocks in Iceberg | Partition by primary key and time bucket | §5 S3; Keywords: time bucket |
| Offline input schema | impression time, version pointer, lookup keys | §5 S3; §4 flow |
| Work items | Break down by shards and impression time range | §5 S3 diagram; Keywords: shard |
| Load intervals | Load relevant shard + aggregation intervals | §5 S3 explanation |
| In-memory map | Map keyed by primary key | §5 S3 |
| BST acceleration | Use binary search tree for time range queries | §5 S3 |
| Figure 4 | Illustrates point-in-time process | §5 S3 mermaid diagram |
| Backfilled data question | Copy-on-write vs merge-on-read | §5 backfill deep dive |
| Merge-on-read reasons | Frequent backfills, new columns, merge cheap | §5 backfill deep dive |
| Merge-on-read downside | Smaller files mitigated by consolidation/batching | §5 backfill; §8 failure scenarios |
| Bucketed Join section | Align partitioning by user id, reduce shuffles | §5 bucketed join deep dive |
| Non-user features | Shuffle LHS keys to align partitions | §5 bucketed join deep dive |
| Parquet output | Ensure output rows preserve order within partition | §5 bucketed join; Keywords: Parquet |
| Custom Parquet writer | Append columns without loading all LHS columns | §5 bucketed join deep dive |
| Summary (impact) | Accelerated feature creation; advanced features; business gain | 📰 plain English; TL;DR; §9 evaluation |
| References list | Zipline, Palette, point-in-time correctness, Dataflow, Spark, Iceberg, YouTube recsys | References |

## References

- 📄 From the source: Zipline: Airbnb’s Machine Learning Data Management Platform. (Referenced by the blog.)
- 📄 From the source: Michelangelo Palette: A Feature Engineering Platform at Uber. (Referenced by the blog.)
- 📄 From the source: Point-in-Time Correctness in Real-Time Machine Learning. (Referenced by the blog.)
- 📄 From the source: The Dataflow Model: A Practical Approach to Balancing Correctness, Latency, and Cost in Massive-Scale, Unbounded, Out-of-Order Data Processing. (Referenced by the blog.)
- 📄 From the source: Apache Spark. (Referenced by the blog.)
- 📄 From the source: Apache Iceberg. (Referenced by the blog.)
- 📄 From the source: Covington, Adams, Sargin. “Deep Neural Networks for YouTube Recommendations.” RecSys 2016. (Referenced by the blog.)

