# eBay’s Blazingly Fast Billion-Scale Vector Similarity Engine — Explained
> **Source:** [eBay’s Blazingly Fast Billion-Scale Vector Similarity Engine](https://innovation.ebayinc.com/stories/ebays-blazingly-fast-billion-scale-vector-similarity-engine/) · eBay · May 1, 2023
> **Concept:** 02-vector-search-and-embeddings
> **Related sources used:** none
> **Access notes:** Full source text was available locally. The blog’s benchmark plots are images; I can’t extract their curves, so I restate the qualitative tradeoffs from the text and recreate architecture/flow diagrams from the prose.
> **Reading time:** ~85 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: eBay’s marketplace experience needs to show buyers (a) listings similar to ones they viewed and (b) personalized recommendations from their behavior (clicks, views, add-to-cart). eBay says these are core to shopping UX, so they continuously push for better accuracy and robustness (scalability + latency).

📄 From the source: Scale is extreme: as of Dec 2022 eBay had **~134 million users** and **~1.7 billion live listings**. Searching or recommending across that corpus must still feel instant.

📄 From the source: eBay’s CoreAI team launched an **Approximate Nearest Neighbor (ANN)** vector similarity engine that acts as a platform for multiple use cases:

- **Item-to-item similarity**: given a listing, find semantically similar listings using embeddings built from **text** (title/aspects) and **images**
- **User-to-item recommendations**: generate listing recommendations from a user’s historical behavior

📄 From the source: The post explains the architecture eBay built to make vector similarity work at this scale, focusing on:

- meeting scale via **sharding, partitioning, and replication**
- “pluggable” ANN backends (they use **HNSW** and **ScaNN**) chosen by tradeoffs among **recall**, **latency**, **index build time**, and **memory footprint**
- **attribute-based filtering** at query time (category, location, item attributes, etc.)

📄 From the source: Why vectors at all: keyword retrieval struggles with **homonyms**, **long-tail queries** (very specific phrases), and **intent** (users don’t know the right jargon). With deep learning embeddings, “semantic similarity” becomes “nearest neighbors” in a vector space.

📄 From the source: Why ANN: exact nearest neighbor search is too expensive for low-latency applications on high-dimensional embeddings at billion scale. ANN preprocesses vectors into an index (graphs/trees/inverted files) to trade a small amount of accuracy for speed.

📄 From the source: eBay’s Similarity Engine capabilities (as listed in the post):

- Deployed on eBay’s **private cloud**
- Serves **thousands of requests per second**
- Returns results in **< 25 ms for 95%** of responses while searching across the full **1.7B** active inventory
- Supports **attribute-based filtering** at query time
- Supports multiple distance functions: **Squared L2**, **inner product**, **cosine similarity**, **Hamming distance**
- Supports multiple ANN backends:
  - **HNSW**: graph-based ANN; eBay uses a *modified* version with “various improvements”
  - **ScaNN**: Google’s implementation based on **product quantization** and **partitioning**

📄 From the source: The system is built from “building blocks”:

- **Index Builder**: distributed index build that shards/partitions embedding files and builds an HNSW or ScaNN index per shard; an ingestion service records build requests in a job-metadata store; a task scheduler orchestrates and retries
- **Query Nodes**: high-performance **C++** microservices that load shard indexes into memory, pick up the newest index by timestamp, and **hot swap** with no downtime; query nodes are replicated across eBay clusters for HA
- **Real-time updates**: add/update/remove listing events go through a near-real-time pipeline that calls an embeddings service, stores embeddings in a **TSDB**, and streams updates to query nodes, which update their in-memory HNSW index
- **Central Control Plane (CCP)**: monitors query nodes and maintains the “grid” (shards + query nodes holding them) and coordinates shard transitions; replicated for HA and *not* on the critical path (system can operate in degraded mode if CCP is down)
- **Ingest Gateway**: hides fanout complexity; uses CCP’s shard grid to route to shard replicas, merges results into one ranked response, and load-balances among replicas

📄 From the source: They benchmark and discuss HNSW vs ScaNN tradeoffs:

- memory usage grows linearly with index size; **8-bit quantization** uses “a lot less memory” than 32-bit
- ScaNN often has faster build time for many index sizes in their tests
- memory and build time grow linearly with vector dimension; they state HNSW has a “better tradeoff” for large vectors (in memory) and ScaNN “does better” on index build time
- for near-real-time dynamic updates, ScaNN “typically loses less recall over time” and doesn’t need special maintenance, while HNSW needs periodic maintenance to maintain high recall; ScaNN should be configured with a maximum index size to avoid expensive reallocations

📄 From the source: They discuss the “top-k accuracy/speed tradeoff”:

- With higher \(k\), **HNSW gets slower** due to `efSearch` (a dynamic candidate list used during search) which increases accuracy at the cost of longer search time, but “does not lose quality”
- ScaNN doesn’t slow down as much from \(k\) directly, but **full-precision rescoring becomes a bottleneck** for large \(k\)

📄 From the source: Filtering is the stubborn problem:

- **Post-filtering** (filter after top-k) can return too few or zero results with strict filters, especially with multiple conditions
- You can crank \(k\) up to compensate, but that increases latency for high-\(k\) searches
- Their better solution is **inline attribute-based filtering**: apply filters during ANN traversal (they describe it as merging the vector and metadata indexes into one index)
- Restrictive filters can spike latency (search becomes exhaustive), mitigated by:
  - `max_SearchSteps=800` to cap traversal work
  - brute-force fallback over a limited candidate set (`bruteforce_500k`)

📄 From the source: Adoption and reported production stats:

- They measure performance by **latency**, **throughput (QPS)**, **build time**, and **accuracy (recall)** and these trade off
- They say the platform generates “**millions of dollars** in revenue per year” for teams using it
- They run **13 indices** in production across tasks (item-to-item, query-to-item, query-to-query, user-to-item) and modalities (text and image)
- Their biggest index stores **1.7B listing embeddings** and returns **top \(k=200\)** within **12 ms at p95**

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Similarity Engine | 📄 From the source: eBay’s internal platform for ANN vector similarity (item-to-item + user-to-item) over active inventory. |
| CoreAI | 📄 From the source: the eBay org that launched the ANN similarity engine. |
| Live listings (1.7B) | 📄 From the source: scale of active inventory searched by the engine (Dec 2022). |
| Users (134M) | 📄 From the source: marketplace user scale motivating throughput/latency requirements. |
| Embedding | 📄 From the source: a deep-learning vector representation of an entity (listing/user/query) used for similarity. |
| Vector similarity | 📄 From the source: measuring similarity as “nearness” in embedding space under a distance metric. |
| kNN | 📄 From the source: exact nearest neighbors, too expensive at this scale. |
| ANN | 📄 From the source: approximate nearest neighbors via an index, trading some recall for speed. |
| Shard | 📄 From the source: unit of scale, a partition of the corpus with its own ANN index. |
| Sharding | 📄 From the source: splitting embeddings into shards so serving can scale horizontally. |
| Replication | 📄 From the source: each shard replicated on multiple query nodes for HA/load balancing. |
| Partitioning | 📄 From the source: dividing embeddings by shard key or clustering before indexing. |
| Index Builder | 📄 From the source: distributed build system that produces shard indexes. |
| Ingestion service | 📄 From the source: records index build requests into the job-metadata store. |
| Job-metadata store | 📄 From the source: persistent store of index build requests/state for orchestration. |
| Task scheduler | 📄 From the source: monitors index build tasks, restarts/reschedules on failures. |
| Shared storage | 📄 From the source: stores built shard index artifacts for query nodes to load by timestamp. |
| Query node | 📄 From the source: high-performance C++ microservice serving ANN queries from in-memory shard indexes. |
| In-memory index | 📄 From the source: serving approach where shard indexes are loaded into RAM. |
| Hot swap | 📄 From the source: switch active in-memory index to a newer one without downtime. |
| Delta service | 📄 From the source: service query nodes can poll for new/modified embeddings. |
| NRT (near-real-time) | 📄 From the source: update path that propagates add/update/remove within seconds. |
| Embeddings service | 📄 From the source: generates embeddings for changed listings in the NRT pipeline. |
| TSDB | 📄 From the source: time-series DB storing generated embeddings for streaming updates. |
| Ingest Gateway | 📄 From the source: API layer that fans out to shards, merges results, and load-balances replicas. |
| Central Control Plane (CCP) | 📄 From the source: maintains shard grid and coordinates shard movement, not on critical path. |
| Shard grid | 📄 From the source: mapping of shards to query nodes, used for routing/load balancing. |
| Degraded mode | 📄 From the source: system can keep serving using existing shard allocations if CCP is down. |
| Distance metrics | 📄 From the source: squared L2, inner product, cosine similarity, Hamming distance. |
| Inner product | 📄 From the source: dot-product similarity, common for embedding retrieval. |
| Cosine similarity | 📄 From the source: normalized dot product (equivalent to dot product on normalized vectors). |
| HNSW | 📄 From the source: graph-based ANN backend, used in a modified form. |
| HNSWLib | 📄 From the source: HNSW implementation whose parameters (`M`, `ef`, `efConstruction`) the post explains. |
| `M` | 📄 From the source: HNSW node degree knob (more edges improves recall but costs memory/CPU). |
| `efSearch` | 📄 From the source: HNSW search-time candidate list size (higher recall, higher latency). |
| `efConstruction` | 📄 From the source: HNSW build-time candidate list size (higher quality, higher build cost). |
| ScaNN | 📄 From the source: ANN backend based on product quantization and partitioning. |
| Quantization (8-bit) | 📄 From the source: store vectors with fewer bits to reduce memory footprint. |
| Product quantization | 📄 From the source: compression technique used by ScaNN, combined with partitioning and rescoring. |
| Rescoring | 📄 From the source: full-precision re-evaluation of candidates in ScaNN; bottleneck for large k. |
| Attribute-based filtering | 📄 From the source: filter by metadata (category, location, attributes) at query time. |
| Post-filtering | 📄 From the source: filter after ANN top-k retrieval, which can return too few/zero results. |
| Inline filtering | 📄 From the source: apply filters during graph traversal, merging vector and metadata indexing. |
| `max_SearchSteps` | 📄 From the source: cap (e.g., 800) on iterations to bound worst-case filter latency. |
| Brute-force fallback | 📄 From the source: fallback to bounded brute-force (e.g., 500k) under restrictive filters. |
| p95 | 🧠 Engineering knowledge: 95th percentile, used to report tail latency like “12 ms p95.” |

## TL;DR (5 bullets max)

- **📄 eBay built a sharded + replicated ANN platform** that can search **1.7B** listing embeddings with **top \(k=200\)** in **12 ms p95** (biggest index) and claims **< 25 ms for 95%** of responses overall.
- **📄 It’s a full “index lifecycle” system**: distributed index building, versioned artifacts, background load + hot swap, and near-real-time updates.
- **📄 It’s pluggable (HNSW + ScaNN)** because production needs differ across recall/latency/memory/build-time/update behavior.
- **📄 Filtering is first-class**: they move from post-filtering to inline attribute-based filtering, plus caps and fallbacks for restrictive filters.
- **🧠 At this scale, memory layout and tail latency dominate**: sharding fanout and random memory access (graph traversals, rescoring) are often the real bottlenecks.

## 1. Prerequisites — concepts you need first

### Embeddings / vectors (and cosine vs dot vs L2), with a tiny worked example

**What it is:** An embedding is a vector \(x \in \mathbb{R}^d\) produced by a model (text, image, user behavior) so that “similar things” land near each other in vector space.

**Why it matters here:** eBay’s engine is “given a query vector, find nearby vectors” at huge scale.

**How it works (worked example):** Suppose we embed three listings into 2D vectors and use cosine similarity.

- \(q = [1, 0]\) (query listing)
- \(a = [0.8, 0.2]\) (candidate A)
- \(b = [0, 1]\) (candidate B)

Cosine similarity is:
\[
\cos(q, x) = \frac{q \cdot x}{\|q\|\|x\|}
\]

Compute:

- \(q \cdot a = 0.8\), \(\|q\| = 1\), \(\|a\|=\sqrt{0.8^2+0.2^2}=\sqrt{0.68}\approx 0.825\)  
  \(\Rightarrow \cos(q,a) \approx 0.8/0.825 \approx 0.970\)
- \(q \cdot b = 0\), \(\|b\| = 1\)  
  \(\Rightarrow \cos(q,b) = 0\)

So A is much more similar than B.

🧠 Engineering knowledge: cosine similarity is inner product on normalized vectors. Squared L2 is common when the embedding space is trained for L2 distances.

### kNN vs ANN (why exact is impossible), with a cost sketch

**What it is:** kNN means compute the distance between the query and *every* vector, then pick the top \(k\).

**Why it matters here:** eBay has **1.7B listings**. Doing exact search for each request would blow up latency/cost.

**How it works (worked example):** If \(N=6\) and \(d=2\), exact kNN computes 6 distances and sorts.

At eBay scale, even reading vectors dominates:

💭 Assumption / hypothetical: \(N=1.7\text{B}\), \(d=128\), float32 embeddings (\(4\) bytes/float).  
That’s \(1.7\text{B} \cdot 128 \cdot 4 \approx 870\) GB. You cannot stream ~870 GB per request inside a 25 ms budget.

**ANN idea:** build an index so a query touches only a tiny fraction of vectors.

### kNN vs ANN (graph view), with a tiny HNSW layer walk

**What it is:** HNSW is an ANN index that links vectors in a multi-layer neighbor graph so queries can “walk” the graph.

**Why it matters here:** The post’s core backend is (modified) HNSW, and its parameters control the speed/recall tradeoff.

**How it works (worked example):**  
💭 Assumption / hypothetical: 6 points in 2D, with 2 HNSW layers:

- Layer 1 has hubs {A, D}
- Layer 0 has all points with neighbor edges

Search for query \(q\):

1. Start at entry A in layer 1.
2. Greedily move to a neighbor if it is closer to \(q\) (maybe A → D).
3. Drop to layer 0 at the best node (D).
4. Explore neighbors in layer 0 while keeping a candidate list of size `efSearch`.
   - bigger `efSearch` explores more nodes → higher recall, higher latency.

### Recall@k (accuracy metric), computed by hand

**What it is:** Recall@k measures whether your ANN top-k results include the true top-k neighbors from exact search.

**Why it matters here:** The post explicitly evaluates backends by recall vs latency/memory/build time.

**How it works (worked example):**

- Exact top-3 neighbors are \([A, C, D]\).
- ANN returns \([A, B, D]\).

Then:

- Recall@1 = \(1/1\) (A is correct)
- Recall@3 = \(|\{A,C,D\} \cap \{A,B,D\}| / 3 = 2/3\)

### Sharding and replication (and why fanout hurts tail latency), with a micro-example

**What it is:** Sharding splits the corpus into partitions; replication duplicates shard indexes across query nodes.

**Why it matters here:** The blog’s architecture is built around shards as the unit of scale and replicas for HA/load balancing.

**How it works (worked example):**

- 2 shards: S1 holds listings 1–500M, S2 holds 500M–1.7B
- 2 replicas each: S1 on Q1/Q2, S2 on Q3/Q4
- Gateway fans out to one replica per shard, collects per-shard top-k, then merges to global top-k

🧠 Engineering knowledge: if you wait for all shards, end-to-end latency often tracks \(\max(T_1..T_S)\), so more shards means more “one slow shard ruins p95” risk without deadlines/hedging.

### Quantization (int8), with a tiny worked example

**What it is:** Quantization stores vectors in fewer bits (e.g., int8) instead of float32.

**Why it matters here:** The post discusses 8-bit vs 32-bit memory tradeoffs and uses quantization in evaluation.

**How it works (worked example):** Quantize a value \(x=0.73\) in range \([-1,1]\) to int8:

- \(q=\text{round}(127\cdot x)=\text{round}(92.71)=93\)
- Dequantize \(x' = q/127 \approx 0.732\)

You lose some precision, but cut memory 4× per dimension. At billion scale this can decide whether the index fits in RAM.

## 2. The problem

📄 From the source: eBay needs a retrieval system that can:

- find similar items and personalize recommendations
- search across **1.7B** listings at **thousands of QPS**
- stay under tight tail latency (**<25 ms for 95%** overall; **12 ms p95** for top-k=200 on their biggest index)
- support attribute-based filters (category/location/attributes)
- keep results fresh via near-real-time add/update/remove updates

🧠 Engineering knowledge: the “hard parts” aren’t just ANN math, but building a platform that:

- builds and deploys huge indexes safely (versioning + rollout + rollback)
- stays reliable under failures and hot shards
- keeps latency low despite fanout and random memory access
- handles filters without returning empty results or exploding latency

## 3. The solution at a glance

```mermaid
flowchart TD
  App["Applications\n(item-to-item, user-to-item)"]
  GW["Ingest Gateway\n(fanout, merge, LB)"]

  subgraph DP["Data plane (serving)"]
    QN["Query nodes (C++)\n(in-memory shard indexes)"]
  end

  subgraph CP["Control plane"]
    CCP["CCP\n(shard grid, allocation)"]
  end

  subgraph Build["Build plane (indexing)"]
    Ingest["Ingestion service\n(submit build)"]
    Meta["Job-metadata store"]
    Sched["Task scheduler"]
    Builder["Index builder nodes\n(shard + build HNSW/ScaNN)"]
    Store["Shared storage\n(shard index artifacts)"]
  end

  subgraph NRT["Near-real-time updates"]
    Events["Add/update/remove events"]
    EmbedSvc["Embeddings service"]
    TSDB["TSDB"]
    Delta["Delta service\n(stream or poll)"]
  end

  App --> GW
  GW -->|"fanout to shards"| QN
  CCP --> GW
  CCP <--> QN

  Ingest --> Meta
  Meta --> Sched
  Sched --> Builder
  Builder --> Store
  QN -->|"load newest index\nand hot swap"| Store

  Events --> EmbedSvc
  EmbedSvc --> TSDB
  TSDB --> Delta
  Delta --> QN
```

📄 From the source: The Similarity Engine separates index building (distributed build of sharded HNSW/ScaNN indexes) from online serving (replicated C++ query nodes that load shard indexes into memory). A gateway fans out queries to shards and merges results; a control plane maintains shard grid; and an NRT pipeline updates embeddings and streams deltas to query nodes.

## 4. How it works — step by step

### Running example (concrete data)

We’ll walk one item-to-item query: “Find top \(k=5\) listings similar to listing `L123`, filtered to category `Sneakers`, location `US`.”

💭 Assumption / hypothetical: embeddings are 128-d vectors; IDs are 64-bit integers.

### Numbered flow (build → serve → refresh → updates)

1. **Embed listings and write embedding files** (`(listing_id, vector, metadata)`)
   - 📄 From the source: embeddings represent text/image/user/query.
2. **Submit an index build request**
   - 📄 From the source: ingestion service records build requests in a job-metadata store.
3. **Shard/partition embeddings**
   - 📄 From the source: builder partitions by shard key or clustering.
4. **Build an ANN index per shard**
   - 📄 From the source: build HNSW or ScaNN per shard; scheduler monitors and retries.
5. **Publish shard indexes**
   - 📄 From the source: copy shard indexes to shared storage.
6. **Query nodes warm + hot swap**
   - 📄 From the source: pick newest by timestamp, load in background, then hot swap with no downtime.
7. **Serve queries (fanout + merge)**
   - 📄 From the source: gateway uses CCP shard grid to dispatch to shards, load-balance replicas, merge results.
8. **Apply NRT updates**
   - 📄 From the source: consume events, generate embeddings, store in TSDB, stream/poll deltas, update in-memory HNSW.

```mermaid
sequenceDiagram
  participant App as Application
  participant GW as Ingest Gateway
  participant CCP as CCP
  participant QN as Query node

  App->>GW: Similarity lookup, vector + k + filters
  GW->>CCP: Read shard grid
  CCP-->>GW: Shard->replicas mapping
  par Fanout
    GW->>QN: Search shard S1
    GW->>QN: Search shard S2
    GW->>QN: Search shard ...
  end
  QN-->>GW: Per-shard top-k candidates
  GW-->>App: Merged global top-k
```

## 5. Deep dive — internals

### Index Builder and sharded index artifacts

In simple terms: the index builder turns raw embedding files into many smaller shard indexes that can be loaded into RAM and served in parallel.

📄 From the source: index builder is distributed; ingestion service writes to job-metadata store; task scheduler orchestrates; builder partitions files by shard key or clustering; builds HNSW/ScaNN per shard; copies artifacts to shared storage.

```mermaid
flowchart LR
  Req["Index build request"] --> Meta["Job-metadata store"]
  Meta --> Sched["Task scheduler"]
  Sched --> Shard["Shard step\n(partition embedding files)"]
  Shard --> Build["Build per-shard\nHNSW/ScaNN index"]
  Build --> Store["Shared storage\n(index artifacts by timestamp)"]
```

🧠 Engineering knowledge: “artifact by timestamp” enables safe rollout: warm → verify → swap → rollback to previous timestamp on regression.

### Query nodes: in-memory serving + hot swap

In simple terms: query nodes keep shard indexes in RAM for low latency and refresh them without downtime by warming a new version then swapping.

📄 From the source: query nodes are high-performance C++ microservices, replicated for HA; they pick newest index by timestamp, load in background, then hot swap; shards are redistributed in background with minimal data movement; a single shard is replicated on multiple query nodes.

Worked hot-swap timeline (conceptual):

- \(t_0\): `activeIndex=v17`, serve traffic
- \(t_1\): download `v18` for shard S7 into memory (“warm”)
- \(t_2\): atomically switch to `activeIndex=v18`
- \(t_3\): retire old index after in-flight requests finish

```mermaid
flowchart LR
  Store["Shared storage\n(shard S7 artifacts)"] -->|"download v18"| Warm["warmingIndex=v18\n(not serving)"]
  Warm -->|"atomic swap"| Active["activeIndex=v18\n(serving)"]
  Active -->|"free after drain"| Old["oldIndex=v17\n(retire)"]
```

### Sharding + replication: scaling knobs and the merge step

In simple terms: sharding reduces per-node memory footprint, replication adds QPS + HA, and the gateway merges per-shard top-k into a global top-k.

📄 From the source: shards are the unit of scale; each shard is replicated on multiple query nodes; gateway dispatches to all shards and combines results ranked by distance.

Worked merge example:

💭 Assumption / hypothetical: \(S=4\) shards, \(k=5\). Each shard returns 5 candidates.

- Gateway receives \(S\cdot k = 20\) candidates.
- Keep the best 5 by the chosen distance metric.

🧠 Engineering knowledge: more shards means more fanout RPCs, more merge work, and higher probability of a slow shard affecting p95 unless mitigated with deadlines/hedging.

### Near-real-time updates (NRT): seconds-level freshness without a full rebuild

In simple terms: NRT updates insert/update/delete vectors in the live index so new listings show up quickly, without waiting for a full batch rebuild.

📄 From the source: add/update/remove events are consumed; embeddings service generates embeddings and records in TSDB; updates stream to query nodes which update their in-memory HNSW; query nodes can poll a delta service for modified embeddings.

```mermaid
flowchart LR
  Events["Listing add/update/remove events"] --> EmbedSvc["Embeddings service"]
  EmbedSvc --> TSDB["TSDB\n(store embeddings)"]
  TSDB --> Delta["Delta service\n(stream or poll)"]
  Delta --> QN["Query nodes\n(update in-memory HNSW)"]
```

📄 From the source: for NRT, ScaNN loses less recall over time and needs less maintenance, while HNSW needs periodic maintenance; ScaNN should pre-set max index size to avoid expensive reallocations.

### Control plane (CCP): shard grid management, not on the query hot path

In simple terms: CCP decides where shards live and tells the gateway how to route, but queries can keep running with cached shard grids if CCP is down.

📄 From the source: CCP coordinates shard transitions, maintains shard grid (shards + query nodes holding them), reacts to nodes joining/leaving, and provides updated config to the ingest gateway; it’s replicated for HA and not critical-path (degraded mode possible).

```mermaid
flowchart LR
  QN["Query nodes"] -->|"heartbeats, load info"| CCP["CCP\n(compute shard grid)"]
  CCP -->|"publish grid updates"| GW["Ingest Gateway\n(cache latest grid)"]
  GW -->|"route by grid"| QN
```

### Ingest Gateway: fanout, load balancing, and merging

In simple terms: the gateway is the single front door, hiding distributed fanout/merge and picking healthy shard replicas for each request.

📄 From the source: gateway provides high-level APIs; uses shard grid config from CCP to dispatch to all shards; combines shard results into a ranked response; load-balances across query nodes holding the same shard; keeps shard grid in sync.

ASCII request flow:

```
Client -> Gateway
  -> Shard S1 replica (QN)
  -> Shard S2 replica (QN)
  -> ...
Gateway merges (S*k -> k) -> returns
```

### HNSW backend: what `M` and `efSearch` really mean

In simple terms: HNSW stores a multi-layer neighbor graph; queries walk it, exploring more nodes when you increase `efSearch` to improve recall.

📄 From the source: eBay uses a modified HNSW; HNSWLib parameters: `M` controls graph degree, `efSearch` controls candidate list size at query time, `efConstruction` controls candidate list size at build time.

Tiny “knobs → outcomes” table:

| Knob | Turn it up | What usually improves | What usually gets worse |
|---|---|---|---|
| `M` | more neighbor links per node | recall (more graph connectivity) | memory, build time, sometimes latency |
| `efConstruction` | explore more during build | index quality / recall | build time, build RAM |
| `efSearch` | explore more during query | recall@k | query latency |

Worked micro-example (why `efSearch` affects recall):  
💭 Assumption / hypothetical: suppose a query is currently considering candidates \([A, B]\) but the true nearest neighbor \(C\) is only reachable by a path discovered when the candidate list grows to size 4 (so the search doesn’t prematurely prune). With `efSearch=2`, \(C\) may never be visited; with `efSearch=8`, the search explores more frontier nodes and is more likely to reach \(C\).

Worked intuition: why larger `M` costs memory  
💭 Assumption / hypothetical: if each node stores `M=16` neighbor IDs (4 bytes each) at the main layer, that’s \(16\cdot4=64\) bytes per vector just for links. With `M=48`, it’s \(192\) bytes. At billions of vectors, this dominates.

### ScaNN backend: partitioning + quantization + rescoring (and why large k can bottleneck)

In simple terms: ScaNN narrows the search with partitioning, scores quickly with compressed vectors, then rescoring computes full-precision similarity on a shortlist.

📄 From the source: ScaNN uses partitioning + product quantization; for large k, full-precision rescoring becomes a bottleneck; build time is often faster; for NRT it loses less recall over time; it needs max size preset to avoid reallocation.

Worked micro-example (rescoring cost grows with k):  
💭 Assumption / hypothetical: compressed scoring produces shortlist size \(L\), then rescoring does \(L\) dot products.

- If \(k\) increases from 200 to 2000, you often increase \(L\) too to keep recall stable.
- If \(L\) goes 500 → 5000, full-precision rescoring is 10× more work.

### Evaluation: what the post claims about the tradeoffs (qualitative, not curve-fitting)

In simple terms: you pick a backend + parameters based on which resource you can afford to spend: memory, build time, latency, or recall.

📄 From the source (restated):

- memory grows linearly with index size; 8-bit uses much less memory than 32-bit
- ScaNN often has faster build time for most index sizes tested
- memory/build time grow linearly with vector dimension; HNSW has better memory tradeoff for large vectors, ScaNN has better build time

Concrete “tradeoff map” (from the above claims):

| Choice | Effect on memory | Effect on build time | Effect on query latency | Effect on recall |
|---|---|---|---|---|
| int8 vs float32 | ↓ a lot | ~ | often ↓ (better cache) | ↓ slightly (depends) |
| larger vector dimension | ↑ linearly | ↑ linearly | often ↑ | can ↑ (more capacity) |
| HNSW vs ScaNN | “better” memory tradeoff for large vectors (per source) | “worse” build time (per source) | depends on params | depends on params |

### Filtering: post-filtering failure mode, and inline filtering with caps + fallbacks

In simple terms: filters can make ANN “miss” valid items unless filtering is applied during traversal, but inline filtering can also explode work unless bounded.

📄 From the source:

- post-filtering can return too few or zero results under strict/multi-condition filters
- increasing k improves chance of matching but increases latency
- inline filtering applies filter criteria to graph nodes during greedy search
- restrictive filters can spike latency; mitigated with `max_SearchSteps=800` and brute-force fallback (`bruteforce_500k`)

Worked toy example (post-filter empty):

- ANN returns top-5 neighbors \([x_1..x_5]\).
- Only one matches `category=Sneakers AND location=US AND size=9`.
- Post-filter output size becomes 1.

Inline filtering biases traversal toward nodes that can satisfy the predicate, making it more likely you find 5 valid items without huge k.

## 6. Scaling & performance math

### Memory math: float32 vs int8 (why 8-bit matters)

📄 From the source: they discuss 8-bit vs 32-bit memory tradeoffs; their biggest index holds 1.7B embeddings.

💭 Assumption / hypothetical: \(N=1.7\text{B}\), \(d=128\).

- float32: \(N\cdot d\cdot 4 \approx 870\) GB
- int8: \(N\cdot d\cdot 1 \approx 217\) GB

This excludes index overhead (graph edges, metadata), which is why the “a lot less memory” claim is plausible.

### Fanout throughput math (and why tail latency can dominate)

📄 From the source: the gateway dispatches to all shards and merges; query nodes are replicated; serving is thousands to tens of thousands of QPS.

💭 Assumption / hypothetical: total gateway traffic 20k QPS, shard count \(S=200\), replication \(R=2\).

- shard-query QPS = \(20k \cdot 200 = 4,000,000\) shard-queries/sec
- per shard replica (evenly spread): \(4,000,000 / (200\cdot2)=10,000\) shard-queries/sec

🧠 Engineering knowledge: at these rates, random memory access patterns (graph traversals, rescoring) tend to be the bottleneck rather than pure FLOPs.

### 10x / 100x scale thought experiment (what changes)

💭 Assumption / hypothetical:

- 10× corpus size means 17B vectors.
- 10× QPS means 200k QPS at the gateway.

What breaks first (likely):

- **Memory footprint** (index + metadata) grows linearly with \(N\).
- **Fanout tail latency** worsens if shard count grows and stragglers become more frequent.
- **Update pipeline** capacity must scale (embedding generation + TSDB writes + delta distribution).

Knobs that help:

- stronger quantization (int8/PQ), more shards (to keep per-shard index in RAM), and more replicas (to absorb QPS), plus deadline-based merges.

## 7. Design decisions & alternatives

### Why a pluggable backend is useful (HNSW vs ScaNN vs others)

📄 From the source: they pick backends based on recall/latency/build time/memory/update behavior.

🧠 Engineering knowledge: alternatives you might consider in similar systems include IVF+PQ (FAISS-style), DiskANN-style disk indexes, or GPU kNN for small corpora, but each has different operational tradeoffs.

| Approach | Strengths | Weaknesses | When it fits |
|---|---|---|---|
| HNSW | high recall at low latency; simple query path | random memory access; memory overhead; may need maintenance | strong latency/recall targets, in-memory serving |
| ScaNN | good build time; strong compression + rescoring; good MIPS tradeoffs | rescoring bottlenecks for large k; max-size constraints | large corpora with strong memory constraints, tunable recall |
| Post-filtering | simplest filtering implementation | can go empty; forces huge k and latency | weak filters or when empty results acceptable |
| Inline filtering | better chance to return k valid items | harder to bound worst-case; needs caps/fallbacks | strict filters required for relevance |

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Index build task fails | 📄 scheduler monitoring | delayed refresh / stale index | retry/reschedule | idempotent jobs, capacity headroom |
| Corrupt shard artifact | checksums, load failures | shard unavailable, recall drop | rollback to previous timestamp | validate before publish, canary warm |
| Query node crash/OOM | host metrics, restarts | replica loss, tail latency | shift traffic to other replicas, restart | right-size shards, quantize, admission control |
| CCP outage | health checks | 📄 degraded mode | restore CCP; gateways keep cached grid | multiple replicas + cache |
| Restrictive filters spike latency | p95/p99 + step counters | timeouts, worse UX | cap via `max_SearchSteps`; brute-force fallback | guardrails + monitoring |
| NRT update lag | backlog depth + freshness | stale results | scale update pipeline, catch up | backpressure and separate capacity |

## 9. Critical evaluation

📄 From the source: the system is “platform complete” (build + serve + refresh + updates + filters).

🧠 Engineering knowledge: the blog omits (understandably) several key production details you’d want before betting your whole marketplace on it:

- how the gateway handles stragglers (deadline merges, hedging)
- how they measure recall online (proxy metrics, shadow evaluation)
- how metadata indexes are represented for inline filtering (bitmaps, inverted lists, per-node tags)

Improvements you might explore:

- “filter selectivity aware” routing (send query only to shards likely to contain matches)
- adaptive parameter tuning (`efSearch` vs k vs filter selectivity)
- explicit SLO-based early termination on shard responses

## 10. Interview angle (Staff / Principal)

### How to present it

- Start from requirements (billion-scale + filters + freshness + tail-latency).
- Describe the split: build plane, data plane, control plane.
- Quantify memory and tail latency. Use rough math (float32 vs int8, fanout QPS).
- Explain the backend tradeoffs (HNSW vs ScaNN) and why a platform needs both.

### Follow-up questions with model answers

1. **How do you choose HNSW parameters (`M`, `efSearch`)?**  
<details><summary>Answer</summary>
📄 From the source: larger values increase accuracy but cost memory/latency. 🧠 Engineering knowledge: sweep recall@k vs p95 latency curves on representative traffic, then pick the smallest `efSearch` that meets recall targets under SLOs, with guardrails for filter-heavy queries.
</details>

2. **How do you make shard fanout safe for tail latency?**  
<details><summary>Answer</summary>
🧠 Engineering knowledge: use deadlines per shard, hedged requests to a second replica on slow responses, and merge partial results under an end-to-end budget, plus monitoring for hot shards.
</details>

3. **Why does filtering need special design?**  
<details><summary>Answer</summary>
📄 From the source: post-filtering can go empty and pushes you to large k, increasing latency. Inline filtering improves result completeness but can be exhaustive without caps, so you need `max_SearchSteps` and fallbacks.
</details>

4. **How do you roll out a new index safely?**  
<details><summary>Answer</summary>
🧠 Engineering knowledge: build -> validate -> publish artifact -> warm on a small % -> shadow queries / compare metrics -> gradual shift -> rollback on regressions. Hot swap enables zero downtime.
</details>

5. **How do NRT updates affect recall over time?**  
<details><summary>Answer</summary>
📄 From the source: HNSW needs periodic maintenance to keep recall high; ScaNN typically loses less recall over time. 🧠 Engineering knowledge: measure recall drift, schedule rebuild/maintenance, and separate update throughput from query SLO enforcement.
</details>

### Common mistakes

- Treating ANN as a library-only problem (ignoring build/rollout/observability).
- Ignoring shard fanout stragglers.
- Assuming post-filtering is good enough for strict predicates.

## 11. Key insights & reusable patterns

- **Build plane vs data plane** is the reusable pattern for index-backed retrieval systems.
- **Warm + hot swap** is the pattern for safe index refresh without downtime.
- **Inline filtering with guardrails** is often required for strict metadata predicates at scale.
- **Backend plurality** (graph + quantization) is pragmatic: different workloads want different tradeoffs.

## 12. Common misconceptions

- “Quantization only saves memory.”  
  🧠 Engineering knowledge: smaller vectors often speed search by improving cache locality and reducing memory bandwidth.

- “More shards always means faster.”  
  🧠 Engineering knowledge: per-shard work shrinks, but fanout and tail latency can grow.

- “Recall is fixed for an index.”  
  🧠 Engineering knowledge: recall depends on k, filter selectivity, parameter settings, and freshness/update drift.

## 13. Revision cheat sheet

- **Platform blocks (📄)**: Index Builder, Query Nodes (C++), NRT updates (TSDB + delta), CCP, Ingest Gateway
- **Backends (📄)**: HNSW (`M`, `efSearch`, `efConstruction`), ScaNN (partitioning + PQ + rescoring)
- **Tradeoffs (📄)**: recall vs latency vs build time vs memory
- **Filtering (📄)**: post-filter can go empty; inline filter + `max_SearchSteps` + brute-force fallback
- **Big numbers (📄)**: 134M users, 1.7B listings, 13 indices, top-k=200 in 12 ms p95

## 14. Self-test questions

1. Compute cosine similarity between \(q=[1,0]\) and \(a=[0.8,0.2]\).  
<details><summary>Answer</summary>
\(\cos(q,a) \approx 0.970\) (see §1 worked example).
</details>

2. Compute Recall@3 for true \([A,C,D]\) vs ANN \([A,B,D]\).  
<details><summary>Answer</summary>
Recall@3 = \(2/3\).
</details>

3. Why is exact kNN infeasible for 1.7B vectors under 25 ms?  
<details><summary>Answer</summary>
Even reading all vectors dominates: with \(d=128\) float32, it’s ~870 GB of data per query. ANN avoids touching most vectors.
</details>

4. Why can post-filtering return empty results?  
<details><summary>Answer</summary>
Because the ANN top-k may not satisfy strict metadata predicates, so filtering after retrieval removes most/all results unless k is increased (which increases latency).
</details>

5. Why does increasing shard count risk worse p95?  
<details><summary>Answer</summary>
Fanout means end-to-end latency tends to track the slowest shard response. More shards increases probability of a straggler.
</details>

6. Why can ScaNN bottleneck at large k?  
<details><summary>Answer</summary>
Full-precision rescoring over a larger shortlist can dominate runtime as k (and shortlist size) increases.
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Motivation (similarity + recs) | Similar items + personalized recommendations are core | 📰 + §2 |
| Scale | 134M users, 1.7B live listings (Dec 2022) | 📰 + §13 |
| Why vectors | Keyword mismatch: homonyms, long-tail, intent | 📰 |
| Why ANN | Exact kNN too slow for low latency | 📰 + §1 kNN vs ANN |
| ANN techniques listed | Inverted files, trees, neighborhood graphs | 📰 |
| Platform goals | Improve scalability, latency, throughput, build time, recall | 📰 + §5 evaluation + §6 |
| Deployment | Private cloud | 📰 |
| Throughput claim | Thousands of requests/sec | 📰 + §6 |
| Latency claim | <25 ms for 95% responses | 📰 + TL;DR |
| Backends | Uses HNSW + ScaNN | 📰 + §5 HNSW + §5 ScaNN |
| Metrics supported | Squared L2, inner product, cosine, Hamming | 📰 + Keywords |
| Filtering feature | Attribute-based filtering at query time | 📰 + §5 filtering |
| Index Builder | Distributed sharded build; shards are unit of scale | 📰 + §5 index builder |
| Build orchestration | Ingestion -> job store -> scheduler | 📰 + §5 index builder diagram |
| Shard preprocessing | Partition by shard key or clustering | 📰 + §4 flow |
| Query nodes | C++ microservice; in-memory indexes | 📰 + §5 query nodes |
| Hot swap | Background load newest timestamp, swap w/o downtime | 📰 + §5 query nodes |
| Replication | Shards replicated across query nodes for HA/LB | 📰 + §1 sharding + §5 sharding |
| Shard redistribution | Background movement, minimal data, no traffic impact | §5 query nodes |
| NRT updates | Add/update/remove within seconds | 📰 + §5 NRT |
| NRT pipeline detail | Events -> embeddings service -> TSDB -> stream/poll -> update HNSW | §5 NRT diagram |
| CCP role | Maintains shard grid; orchestrates shard transitions | 📰 + §5 CCP |
| CCP availability | Replicated; not critical path; degraded mode | 📰 + §5 CCP + §8 |
| Gateway role | Dispatch to all shards, merge, load balance | 📰 + §5 gateway |
| Evaluation measures | Latency, QPS, build time, recall | 📰 + §5 evaluation |
| Memory results | Linear growth; 8-bit uses a lot less memory | 📰 + §6 memory |
| Build time results | ScaNN often builds faster for many sizes | 📰 + §5 evaluation |
| Dim scaling | Memory/build time scale linearly with dimension | 📰 + §5 evaluation |
| Large vector note | HNSW better memory tradeoff; ScaNN better build time | 📰 + §5 evaluation |
| NRT behavior | ScaNN loses less recall; HNSW needs maintenance; max size config | §5 NRT |
| Top-k tradeoff | Higher k changes HNSW/ScaNN behavior | 📰 + §5 HNSW/ScaNN |
| HNSW top-k note | efSearch increases time, improves accuracy, no quality loss | §5 HNSW |
| ScaNN top-k note | rescoring bottleneck for large k | §5 ScaNN |
| Filtering: post-filter downside | Strict filters return too few/zero results | 📰 + §5 filtering |
| Filtering: inline method | Apply filter criteria to graph nodes during greedy search | §5 filtering |
| Restrictive filter latency | Search becomes exhaustive, latency spikes | 📰 + §8 |
| `max_SearchSteps=800` | Bound worst-case traversal | §5 filtering + Keywords |
| `bruteforce_500k` | Brute-force fallback for restrictive filters performs well | §5 filtering + Keywords |
| Adoption numbers | 13 indices in production; millions revenue | 📰 + TL;DR |
| Biggest index stat | 1.7B embeddings; top k=200 within 12 ms p95 | 📰 + TL;DR |

## References

- eBay (Innovation). [eBay’s Blazingly Fast Billion-Scale Vector Similarity Engine](https://innovation.ebayinc.com/stories/ebays-blazingly-fast-billion-scale-vector-similarity-engine/). May 1, 2023.
