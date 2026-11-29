# Building Embedding Search at Quora — Explained

> **Source:** [Building Embedding Search at Quora](https://quoraengineering.quora.com/Building-Embedding-Search-at-Quora) · Quora Engineering · Updated ~2025 (post says “Updated 1y”)
> **Related sources used:** [Qdrant “Indexing” docs](https://qdrant.tech/documentation/manage-data/indexing/), [Qdrant “Snapshots” docs](https://qdrant.tech/documentation/snapshots/), [Qdrant “Quantization” docs](https://qdrant.tech/documentation/manage-data/quantization/), [HNSW paper (arXiv:1603.09320)](https://arxiv.org/abs/1603.09320)
> **Access notes:** Quora post was fully accessible via `WebFetch` (no paywall). Related Qdrant and arXiv pages were accessible.
> **Reading time:** ~55 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

**Who wrote it and what it’s about.** The post is by **Wenhao Su, Lida Li, and Michael Ran Chen** from Quora’s **ML Platform** team. It describes how Quora rebuilt its “embedding search” (vector similarity search) platform to support two major use cases:

1. **Recommender candidate retrieval**: fetch “thousands of candidates” quickly so ranking stages can score them.
2. **Knowledge retrieval for RAG on Poe**: users upload documents, Quora chunks them, embeds them, and retrieves relevant chunks to add into an LLM prompt.

**What they had before (and why it wasn’t enough).** They previously operated two separate in-house systems:

1. An **exact** system built on **C++ Eigen** (linear algebra) that stores embeddings in matrices and uses matrix multiplication to scan exhaustively. It supports incremental updates and some filtering, but becomes too slow at large sizes.
2. An **ANN** system based on **HNSW** (a graph-based approximate nearest neighbor index) that scales to big collections, but **can’t do incremental updates** because updates require a **global read/write lock**. That forces offline rebuilds and makes realtime freshness hard.

Maintaining two systems plus missing features became a blocker, so they decided to overhaul the architecture.

**The concrete requirements they set.**

- **Low latency**: “low tens of milliseconds” for searches that return thousands of embeddings.
- **Large scale**: support **hundreds of millions of embeddings** → needs **horizontal scaling**.
- **Bulk load**: handle cases where **daily model updates refresh an entire embedding set**.
- **Easy operations**: small team → fewer moving pieces, good reliability, strong visibility/monitoring.

**Why they didn’t stop at “use an ANN library”.** They mention having used libraries like **FAISS, HNSWLib, NGT**, but say these aren’t full high-throughput realtime systems (sharding, filtering, ingestion, ops) without lots of extra engineering. They wanted a more complete solution.

**Why they chose Qdrant.** They picked **Qdrant** because it:

- Uses **HNSW** (familiar to them) and is built for low-latency vector similarity search.
- Has built-in **distributed mode** for horizontal scaling to hundreds of millions of vectors.
- Is relatively **self-contained** and easier to operate, with built-in metrics/monitoring.
- Supports **snapshots** for bulk refresh.
- Supports **metadata filtering** combined with vector search.

**The benchmark numbers they report.** They benchmarked Qdrant vs their in-house HNSW ANN system by retrieving **top 2000** results from a collection of **~1.16 million** vectors, each of dimension **513**. They report:

- Qdrant was **~5–6 ms faster** under similar load.
- Qdrant had **lower variance** (smaller standard deviations).
- Qdrant was **much better at higher dimensions** (they call out **1024-dim**), which “unblocks” future use cases.

**What they built: two request paths.** Their system needs to support:

1. **Embedding search** requests (query vectors + filters).
2. **Embedding update** requests, with two update modes:
   - **Realtime ingestion** for incremental changes.
   - **Snapshot restoration** for full refreshes.

### Embedding search: why a proxy exists

They have many clients in different languages (Python, Go, C++). Instead of duplicating client logic everywhere, they put a **`qdrant-proxy`** in front of Qdrant. The proxy provides:

- A **unified interface** for multi-language clients.
- Centralized **monitoring** and **traffic throttling**.
- **Routing** across many collections spread across multiple Qdrant clusters.
- **Migration support** while some collections still live on the old in-house system (proxy can split/redirect requests).

### Realtime ingestion: Kafka → Qdrant

They want user activity (upvotes, follows) to affect recommendations quickly. They:

1. Log embedding update events from user activity into a **Kafka topic**.
2. Run an **ingestion service** that consumes Kafka and writes updates into Qdrant.

### Bulk refresh: build snapshot offline → restore into prod

Some embedding models retrain offline; some collections must be fully refreshed when that happens. They keep a **version number** per collection and increment it on each refresh.

They explicitly avoid pushing full refreshes through Kafka, because it would take too long and cause frequent re-indexing pressure on hot clusters. Instead they use Qdrant **snapshots**, orchestrated by **Airflow**:

1. Start a new local empty Qdrant instance.
2. Create the collection with the new version number locally.
3. Ingest the full refreshed embedding set into that local collection.
4. Use the Qdrant API to create a snapshot file.
5. Upload the snapshot to **S3**.
6. A **snapshot-restorer** watches S3 and restores the new-version snapshot into the production Qdrant cluster.

**Collection management (configuration-as-code).** They let ML engineers define per-collection configs in code (shards, replicas, HNSW params, payload-index settings). A deployment pipeline applies config changes to the corresponding Qdrant collections automatically.

**What they learned (the parts you only discover in production).**

1. **Distributed mode vs standalone mode.**
   - In **distributed mode**, collections are sharded across nodes with replication (their example figure uses a **3-node** cluster where each shard has **2 replicas**). This gives horizontal scalability and HA.
   - The downside is operational complexity: scaling triggers **shard transfers** (background rebalancing) that consume CPU/memory and can spike latency and cause errors.
   - For huge collections with heavy update traffic, shard transfers were too risky; they moved those collections into **standalone mode** clusters.
   - In their “standalone mode” description, each collection is **1 shard**, and each node holds a **copy of every collection** (nodes act as replicas), eliminating shard transfers at the cost of limiting horizontal scaling per collection.

2. **Quantization can create a disk bottleneck.**
   - They describe quantization like **float32 → int8** as a **75% memory reduction** and sometimes faster search.
   - But recall dropped, so they enabled **oversampling + reranking**, which requires reading original (non-quantized) vectors from disk.
   - That increased **disk I/O** substantially. After a restart, the **OS disk cache** is cold, so it takes time to warm up before serving high traffic without elevated errors.
   - Their conclusion: on cloud disks like **Amazon EBS**, if you serve high traffic, avoid combining **quantization + oversampling + reranking**.

3. **Online + offline sub-collections prevent missing updates during snapshot restore.**
   - Snapshot restore takes about **30 minutes**.
   - During restore, realtime updates still go into the old version, so the newly restored version would miss those updates.
   - Their fix: maintain both **online** (delta) and **offline** (snapshot) sub-collections per version. When starting a new version, create the new-version **online** collection immediately and write realtime updates there; at query time, the proxy queries **both** and merges results.
   - This avoids update loss, but increases query fanout and proxy-side merge complexity.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Quora | The company/product rebuilding an internal embedding (vector) search platform for recommendations and RAG. |
| Quora ML Platform team | The team that authored the post and owns the embedding-search platform described. |
| Poe | Quora’s bot platform; used here as the RAG use case that needs embedding search over uploaded documents. |
| Embedding | A fixed-length numeric vector representing content/users so semantic similarity becomes geometric proximity. |
| Vector | Another word for an embedding array (e.g., 513-dimensional float values). |
| Vector similarity search | Finding items whose vectors are nearest to a query vector under cosine/dot/L2-like metrics. |
| Candidate retrieval | Recommender stage that retrieves thousands of candidates quickly before heavier ranking models. |
| First-stage / second-stage ranking | Downstream recommender stages that score the candidate set with progressively heavier models/features. |
| Reranking | A final stage that reorders a smaller shortlist with more expensive logic/models. |
| RAG (Retrieval-Augmented Generation) | Retrieve relevant chunks and add them to an LLM prompt so generation can cite/ground on them. |
| Chunking | Splitting documents into smaller chunks for embedding and retrieval. |
| LLM | Large Language Model; in the blog, retrieved chunks are added to its context window. |
| In-house embedding search systems | Quora’s older internally-built vector-search implementations (exact Eigen-based and ANN HNSW-based). |
| C++ | Systems language used for the Eigen-based exhaustive search system (and common in vector search infra). |
| Eigen | C++ linear algebra library used to store embeddings as matrices and do exhaustive matrix multiplication. |
| Exhaustive (exact) search | Compare a query against every vector; accurate but too slow at hundreds of millions scale. |
| ANN | Approximate Nearest Neighbor search; returns good neighbors quickly by using an index instead of scanning all vectors. |
| HNSW | Graph-based ANN index (Hierarchical Navigable Small World) used by Qdrant and Quora’s old ANN system. |
| Qdrant | Vector database Quora adopted as the core of the new embedding search architecture. |
| Vector database | A database-like system for storing vectors + metadata and serving ANN + filtering queries with ops tooling. |
| FAISS | ANN library option; powerful but not a complete realtime distributed “system” by itself. |
| HNSWLib | HNSW implementation/library option; would need extra sharding/ops layers to meet Quora’s needs. |
| NGT | ANN library option mentioned; another “index library” rather than a full distributed realtime service. |
| Milvus | Example dedicated vector database considered during evaluation. |
| LanceDB | Example vector database considered during evaluation. |
| Postgres / MySQL | Traditional databases that can add vector search features, mentioned as part of the solution space. |
| Elasticsearch | Search engine that can support vector search; mentioned as an alternative category of solution. |
| Pinecone | SaaS vector DB example mentioned as an option in the market. |
| `qdrant-proxy` | A proxy service Quora put in front of Qdrant to unify clients, throttle/monitor, route, and support migration. |
| Proxy service | A middle layer that centralizes API shape and operational controls instead of duplicating logic in every client. |
| Python / Go | Client languages that need to call vector search; part of why Quora wanted a unified proxy interface. |
| Migration support | Proxy logic that can split/redirect queries while some collections are still on older backends. |
| Routing layer | Proxy responsibility: send requests to the right cluster/collection(s) among many. |
| Monitoring | Observability (metrics/logs) the proxy and Qdrant provide to understand latency/errors and traffic. |
| Throttling | Limiting traffic rate to protect Qdrant clusters and preserve latency/SLOs. |
| Realtime ingestion | Streaming incremental embedding updates so user actions can quickly affect retrieved candidates. |
| Kafka | Message/log system used to publish user-activity update events for ingestion into Qdrant. |
| Kafka topic | The named stream where Quora writes embedding-update events from user activities. |
| Ingestion service | Service that consumes Kafka topics and writes corresponding vector/payload updates into Qdrant. |
| Bulk load | Efficiently replacing/loading an entire embedding collection (e.g., after model retraining). |
| Snapshot | A Qdrant collection export used as the vehicle for bulk refresh/restore. |
| Snapshot restoration | Restoring a snapshot into production to load a fully-built collection version without streaming via Kafka. |
| Airflow | Workflow orchestrator used to run the offline snapshot-build pipeline steps. |
| S3 | Object storage used to store snapshot files so a restorer can detect and load them. |
| Snapshot-restorer | Service that monitors S3 for new snapshots and restores them into the production Qdrant cluster. |
| Collection | Qdrant’s named dataset (like a table) that stores vectors plus payload (metadata). |
| Collection version number | A version increment Quora uses to manage full refreshes safely and explicitly. |
| Metadata filtering | Restricting vector search by payload fields (attributes) so results satisfy constraints. |
| Payload index | Index over payload/metadata fields to make filtered queries fast and predictable. |
| HNSW parameters | Tunable knobs (e.g., `m`, `ef_construct`, query `ef`) controlling recall/latency/build cost. |
| Distributed mode | Qdrant mode where collections are sharded across nodes with replication for horizontal scale. |
| Standalone mode | Qdrant mode (as described by Quora) that avoids shard transfers by keeping one shard per collection and replicating collections across nodes. |
| Shard | A partition of a collection’s data/index placed on a node to scale and manage resource use. |
| Replica | A duplicate copy of a shard (or collection) on another node for high availability and throughput. |
| Shard transfer | Background shard movement during cluster scaling/rebalancing that can burn CPU/memory and hurt latency. |
| Quantization | Compressing vectors (e.g., float32 → int8) to cut memory and sometimes improve speed, at accuracy cost. |
| float32 / int8 | Numeric storage formats; converting float32 to int8 reduces vector bytes by ~75% per the source. |
| Recall | Retrieval accuracy measure; quantization may lower recall, requiring compensating techniques. |
| Oversampling | Retrieving more than \(k\) candidates from a compressed index so a later reranker can recover quality. |
| Reranking / rescoring | Computing more accurate similarity on a shortlist (often using original float vectors) after oversampling. |
| Disk I/O | Storage reads/writes; becomes a bottleneck when reranking forces reading original vectors from disk. |
| OS disk cache (page cache) | Memory cache for disk pages; cold after restart, causing worse latency/error rates until warmed. |
| Amazon EBS | Cloud block storage cited as a case where disk I/O limits make quantization+rerank risky at high traffic. |
| Online + offline sub-collections | Quora’s “base + delta” pattern so realtime updates aren’t lost during snapshot restore windows. |

## TL;DR (5 bullets max)

- **Quora replaced two in-house vector search systems with Qdrant** to get low tens-of-ms latency, horizontal scale, bulk refresh via snapshots, and easier operations. 📄
- **They inserted a `qdrant-proxy` layer** to unify multi-language clients, add throttling/monitoring, route across clusters, and support gradual migration. 📄
- **They use two update paths**: Kafka-based real-time ingestion for incremental updates, and snapshot restore for full refreshes to avoid re-index churn on hot clusters. 📄
- **Operating “distributed mode” HNSW at high scale introduces shard-transfer risk** (CPU/memory spikes → latency/errors), so they use “standalone mode” for heavy-update large collections. 📄
- **Quantization + oversampling/rescore can backfire**: recall improves but disk I/O becomes the bottleneck (especially after restart before OS cache warms). 📄🧠

## 1. Prerequisites — concepts you need first

- **Embedding / vector**
  - 🧠 Engineering knowledge: A fixed-length numeric array (e.g., 513 floats) representing content or users so “similar” items are close in vector space.
- **Vector similarity search**
  - 🧠 Engineering knowledge: Given a query vector \(q\), find top-\(k\) vectors \(v_i\) maximizing similarity (cosine / dot product) or minimizing distance (L2).
- **ANN (Approximate Nearest Neighbors)**
  - 🧠 Engineering knowledge: An index that returns *good enough* nearest neighbors much faster than an exact scan.
- **HNSW**
  - 📄 From the source: Quora uses HNSW-based ANN in their older system; Qdrant also uses HNSW.
  - 🧠 Engineering knowledge: A multi-layer navigable graph index with greedy descent; tunable via `m` and `ef` (details below).
- **Shards and replicas**
  - 🧠 Engineering knowledge: Sharding splits data across nodes; replicas duplicate shards for HA/read throughput.
- **Kafka ingestion**
  - 📄 From the source: Quora logs user-activity embedding updates to Kafka; an ingestion service writes into Qdrant.
- **Snapshots**
  - 📄 From the source: Quora bulk-refreshes embeddings by building a snapshot offline and restoring it in prod.
  - 🧠 Engineering knowledge: A point-in-time archive of a collection’s data+config; used for backup/migration/bulk load.

## 2. The problem

- **Context and requirements (functional + non-functional)**
  - 📄 From the source: Embedding search powers (a) recommender candidate retrieval and (b) knowledge retrieval for RAG on Poe (user-uploaded docs chunked → embedded → retrieved into LLM context).
  - 📄 From the source: Requirements for the new system:
    - Low latency (low tens of ms) to retrieve thousands of embeddings
    - Large scale (hundreds of millions of embeddings) → needs horizontal scalability
    - Efficient bulk load (daily model updates may refresh entire embedding sets)
    - Easy operations for a small team

- **Previous architecture and why it broke**
  - 📄 From the source: Two in-house systems:
    - Exhaustive search using C++ Eigen matrix multiplication (supports incremental updates + some filtering) but too slow at scale.
    - HNSW ANN system for large collections, but incremental updates require a global read/write lock → offline rebuilds, delayed updates, poor fit for real-time use cases.
  - 🧠 Engineering knowledge: These are two classic ends of the tradeoff:
    - Exact scan: simple but \(O(Nd)\) per query (or \(O(Nd / \text{SIMD})\)) and memory bandwidth bound.
    - ANN: fast queries, but updates and distributed operations become the real complexity (locking, compaction, replication, rebalancing).

- **Why the new solution is necessary**
  - 📄 From the source: Missing essential features + complexity of maintaining two systems pushed them to overhaul and adopt a dedicated vector database.

## 3. The solution at a glance

```mermaid
flowchart LR
  subgraph Clients["Clients (Python / Go / C++)"]
    C1["Recommender service"]
    C2["RAG service (Poe bots)"]
    C3["Other ML services"]
  end

  P["Qdrant-proxy"]

  subgraph QProd["Qdrant in production"]
    Q1["Qdrant cluster A"]
    Q2["Qdrant cluster B"]
  end

  subgraph Updates["Embedding updates"]
    K["Kafka (activity topics)"]
    I["Ingestion service"]
    S3["S3 (snapshots)"]
    R["Snapshot-restorer"]
    AF["Airflow (snapshot builder)"]
    Qlocal["Local Qdrant (build snapshot)"]
  end

  C1 --> P
  C2 --> P
  C3 --> P
  P --> Q1
  P --> Q2

  K --> I --> QProd
  AF --> Qlocal --> S3 --> R --> QProd
```

- 📄 From the source: A `qdrant-proxy` fronts Qdrant to unify clients, enable centralized monitoring/throttling, route across multiple clusters/collections, and support migration (split traffic between old and new backends).
- 📄 From the source: Two update paths:
  - Kafka ingestion for real-time updates
  - Snapshot restoration for bulk refreshes built offline and restored into prod

## 4. How it works — step by step

### Running example (we’ll trace this throughout)

- 💭 Assumption / hypothetical: We have a content collection `answers_v13_offline` with 100M answer embeddings (dimension \(d=513\)), plus an online delta collection `answers_v13_online` receiving real-time updates.
- 📄 From the source: Quora uses *online + offline sub-collections* for cases that need both real-time ingestion and periodic snapshot refresh.

### 4.1 Query path (embedding search)

1. 🧠 Engineering knowledge: A recommender service computes a user embedding vector \(q \in \mathbb{R}^{513}\).
2. 📄 From the source: The service calls `qdrant-proxy` (instead of direct Qdrant clients in every language).
3. 📄 From the source: The proxy routes the request to the right Qdrant cluster(s) and collection(s).
4. 📄 From the source: For “online+offline” designs, the proxy queries *both* sub-collections (e.g., `*_offline` and `*_online`), then merges results.
5. 🧠 Engineering knowledge: Each Qdrant shard executes ANN (HNSW) search + optional payload filtering, returns top-\(k\) candidates with scores.
6. 🧠 Engineering knowledge: The proxy merges per-collection/per-shard results and returns final top-\(k\).
7. 📄 From the source: Downstream ranking stages consume these candidates (first-stage ranking → second-stage ranking → reranking).

```mermaid
sequenceDiagram
  participant App as Client service
  participant Proxy as Qdrant-proxy
  participant Qoff as Qdrant (offline collection)
  participant Qon as Qdrant (online collection)

  App->>Proxy: Search(q, k=2000, filter=...)
  Proxy->>Qoff: ANN query (offline)
  Proxy->>Qon: ANN query (online delta)
  Qoff-->>Proxy: Top-k candidates + scores
  Qon-->>Proxy: Top-k candidates + scores
  Proxy->>Proxy: Merge + dedupe + rerank-by-score
  Proxy-->>App: Final top-k
```

### 4.2 Real-time update path (Kafka ingestion)

1. 📄 From the source: User activities (e.g., upvotes, follows) generate embedding updates written to Kafka.
2. 📄 From the source: An ingestion service consumes Kafka topics and writes updates into Qdrant.
3. 🧠 Engineering knowledge: “Update” can mean upsert new vectors, delete old vectors, or update payload metadata used for filtering.

### 4.3 Bulk refresh path (snapshot restoration)

📄 From the source: Quora avoids pushing full-refresh embeddings through Kafka, because it would be slow and cause frequent re-indexing that impacts cluster performance. Instead they build snapshots offline and restore.

Pipeline (from the post’s Figure 3 description):

1. 📄 Start an empty local Qdrant instance.
2. 📄 Create a new-version collection (versioned collections).
3. 📄 Ingest all new embeddings into the local collection.
4. 📄 Create a snapshot file via Qdrant API.
5. 📄 Upload snapshot to S3.
6. 📄 A snapshot-restorer watches S3; when it sees a new snapshot, it restores the new-version collection into production.

🧠 Engineering knowledge (tying to Qdrant behavior):
- Qdrant snapshots are tar archives containing collection config + shard data; in distributed deployments you may need per-node snapshots, depending on topology. (See Qdrant docs.)
- Snapshot restore is effectively “bulk load”: you shift the work of indexing/segment building to an offline environment, then import the prebuilt state.

## 5. Deep dive — internals

### 5.1 Similarity search basics (cosine example)

🧠 Engineering knowledge: If embeddings are normalized, cosine similarity is just dot product:

\[
\text{cos\_sim}(q,v) = \frac{q \cdot v}{\|q\|\|v\|} \quad \text{and if } \|q\|=\|v\|=1,\ \text{cos\_sim}(q,v)=q\cdot v
\]

Small worked numbers:
- 💭 Let \(q=[0.6, 0.8]\) and \(v_1=[0.0,1.0]\), \(v_2=[0.8,0.6]\).
- Cosine sims: \(q\cdot v_1=0.8\), \(q\cdot v_2=0.96\) → \(v_2\) is closer.

### 5.2 Why exact scan breaks at “hundreds of millions”

🧠 Engineering knowledge: Exact search compares \(q\) against all \(N\) vectors: \(O(Nd)\) multiply-adds plus memory reads.

- 💭 Example sizing: \(N=100{,}000{,}000\), \(d=513\), float32.
  - Raw vector bytes \(= N \cdot d \cdot 4 \approx 205.2\text{ GB}\) (just the vectors, no IDs/payload/index overhead).
  - Even if CPU FLOPs were free, reading hundreds of GB per query is impossible at low tens-of-ms latency. So you need an index (ANN) and/or a smaller candidate set (filtering, partitioning).

### 5.3 HNSW internals (what Qdrant is doing under the hood)

📄 From the source: Qdrant uses HNSW; Quora’s older ANN system also used HNSW.

🧠 Engineering knowledge (HNSW mental model):
- HNSW builds multiple graph layers:
  - Upper layers: fewer nodes, long-range links (“express lanes”).
  - Lower layers: more nodes, short-range links.
- Search:
  1. Start at an entry point at top layer.
  2. Greedy-walk to a closer neighbor until stuck.
  3. Drop down a layer, continue from the best node found.
  4. At the bottom layer, do a bounded best-first search with `ef` candidates.

Key parameters (from Qdrant docs + HNSW paper):
- 🧠 `m`: max neighbors per node in the graph (higher → better recall, more RAM / build time).
- 🧠 `ef_construct`: candidate list size while building the graph (higher → better graph quality, slower build).
- 🧠 `ef` / `hnsw_ef`: candidate list size at query time (higher → better recall, higher latency/CPU).

### 5.4 Filtering + payload indexes (why “index your filters” matters)

📄 From the source: Quora needs metadata filtering combined with vector search.

🧠 Engineering knowledge (from Qdrant docs):
- A payload index is like a secondary index on a metadata field (keyword/int/geo/datetime/etc.).
- Without payload indexes, filtering may require scanning payloads or poor cardinality estimates.
- Qdrant can build **filter-aware HNSW links** when payload indexes exist *before* building the HNSW graph, improving filtered ANN performance.

Practical implication:
- 🧠 If you add payload indexes after ingesting points, you may need to rebuild the HNSW graph to benefit from filter-aware edges (Qdrant docs).

### 5.5 Two Qdrant cluster “modes” and why shard transfers hurt

📄 From the source:
- Qdrant “distributed mode”: a collection is sharded across nodes with replication.
- “Standalone mode”: each collection has one shard; nodes are replicas and each node holds a copy of every collection in the cluster (as Quora describes it).
- In distributed mode, scaling triggers shard transfers, consuming CPU/memory and impacting latency/errors.

🧠 Engineering knowledge: Why shard transfer is disruptive for ANN indexes
- A shard isn’t just a key-value range; it includes:
  - the vector store (segments),
  - payload indexes,
  - the HNSW graph structure (or per-segment indexes),
  - caches (OS page cache, in-process caches).
- Moving a shard often means large data copy + reindex/rehydration work + cache misses → temporary CPU, memory, and disk spikes.
- If transfers contend with latency-critical query threads, tail latency explodes first (p99/p999), even if p50 looks fine.

### 5.6 Quantization: why “smaller vectors” can create a disk bottleneck

📄 From the source: Quora tried quantization (e.g., float32 → int8) and observed recall drop; they enabled oversampling and reranking, which increased disk I/O since original vectors were read from disk. After restarts, OS disk cache needs warmup; they saw elevated error rates.

🧠 Engineering knowledge (from Qdrant quantization docs):
- Scalar quantization compresses float32 components to int8/uint8 (\(\approx 4\times\) smaller).
- Search runs on quantized vectors; optional **rescore** reads the original vectors for the top oversampled candidates and reranks.
- Oversampling factor \(s\): if `limit=k`, preselect \(k \cdot s\) candidates from quantized index, then rescore and return best \(k\).

Why disk becomes the bottleneck:
- 🧠 If original vectors are on disk (or “cold” memory tier), rescoring forces random reads of original vectors.
- 🧠 Random reads are “cheap” only if the OS page cache is warm and the working set fits; after restart, cache is cold → high tail latency / timeouts.
- 🧠 Cloud block storage (e.g., EBS) adds latency variance and throughput ceilings; the “reads for rescoring” can saturate it quickly under high QPS.

Operational takeaway:
- 📄 From the source: Quora recommends avoiding quantization + oversampling + reranking in high-traffic setups on cloud disks, because of disk I/O pressure.

### 5.7 Online + offline sub-collections (closing the snapshot gap)

📄 From the source:
- Snapshot restoration takes ~30 minutes.
- During restore, real-time updates continue to land in the *previous* version; the new snapshot won’t include those updates.
- Solution: maintain an online delta collection for the new version *immediately* when restore starts; send writes to it; query both offline+online and merge.

🧠 Engineering knowledge: This is essentially a “dual-write + read-repair merge” pattern:
- Offline snapshot is a bulk base layer.
- Online collection is a delta layer that covers the restore gap.
- Proxy merges results across layers at query time (like LSM-tree “base SSTables + memtable”, but applied to vector search).

## 6. Scaling & performance math

### 6.1 Memory footprint sizing (vectors only)

- 📄 From the source: Quora targets “hundreds of millions of embeddings” and uses 513-dim vectors in a benchmark.
- 💭 Hypothetical: \(N=200\text{M}\), \(d=513\), float32.

\[
\text{bytes} = N \cdot d \cdot 4 \approx 200{,}000{,}000 \cdot 513 \cdot 4 \approx 410.4\text{ GB}
\]

That’s *just vector payload bytes*.

🧠 Engineering knowledge: Real memory is higher due to:
- HNSW graph edges + levels
- point IDs, payload fields + payload indexes
- segment metadata
- allocator overhead, fragmentation, caches

### 6.2 Latency drivers for ANN at scale

🧠 Engineering knowledge: p99 latency is dominated by:
- candidate expansions (higher `ef` → more distance computations)
- cache behavior (RAM-resident vs disk-cold segments)
- concurrent background work (shard transfers, compactions, snapshot restores)
- network hops (proxy + Qdrant)

### 6.3 Benchmark interpretation (what the “5–6 ms faster” implies)

📄 From the source:
- They benchmarked top-2000 retrieval on a collection with ~1.16M vectors of dimension 513.
- Qdrant was ~5–6 ms faster than their in-house HNSW system and had lower variance; better on higher dims (e.g., 1024).

🧠 Engineering knowledge: “Lower variance” often indicates:
- better query scheduling / fewer GC pauses (if applicable)
- fewer lock-contention points
- better memory locality and cache usage
- better handling of concurrent updates

## 7. Design decisions & alternatives

### 7.1 Why “vector database” vs “library + build the rest”

- 📄 From the source: Open-source libraries (FAISS, HNSWLib, NGT, etc.) are not “full systems” (sharding, filtering, realtime, ops). Quora wanted to avoid building those parts.
- 🧠 Engineering knowledge: The missing pieces you end up building around a library:
  - sharding + replication + rebalancing
  - admission control / throttling
  - multi-tenancy, auth, quotas
  - rolling upgrades, schema/config management
  - metrics, tracing, SLOs, load shedding
  - bulk load + version management

### 7.2 Alternatives (and when they fit)

| Option | Pros | Cons | When to choose |
|---|---|---|---|
| **Qdrant / Milvus / LanceDB** | Purpose-built ANN + filtering + ops features | Operational and tuning complexity; “distributed mode” pitfalls | When you need a real system, not just an index |
| **Elasticsearch/OpenSearch vectors** | Unified text+vector search; mature ops | Vector ANN capabilities vary; memory/cost can be high | When text search is equally important and you already run ES |
| **Postgres + pgvector** | Simple stack; transactional metadata | Harder to scale ANN to 100M+; tuning needed | When datasets are smaller or you value simplicity + SQL |
| **SaaS (Pinecone, etc.)** | Outsource ops | Cost, lock-in, compliance constraints | When speed-to-market matters more than infra control |
| **DIY (FAISS/HNSWlib)** | Maximum control; can be fastest | You own everything else | When vector search is a core differentiator and you can staff it |

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| **Shard transfer overload (distributed mode)** | Qdrant CPU/mem spikes; p99 latency; errors | Query timeouts; degraded recall/latency | Throttle transfers; move large hot collections to standalone mode | Capacity headroom; isolate background work; run “big update” collections separately 📄 |
| **Kafka ingestion lag** | Consumer lag metrics; update delay | Recommendations stale; missing realtime effects | Scale consumers; backpressure; replay | Partitioning; idempotent upserts; SLOs for freshness 🧠 |
| **Snapshot restore gap causes lost updates** | Mismatch between versions; missing recent updates | Inaccurate retrieval until next refresh | Online/offline sub-collections; dual-write | Automate versioning; proxy merge logic 📄 |
| **Quantization + rescore saturates disk** | Disk read latency/IOPS; elevated error rate after restart | p99 blows up; timeouts | Disable rescore/oversampling; warm caches; move originals to RAM | Avoid quantization in high-traffic + cloud-disk setups; isolate clusters 📄 |
| **Proxy misroutes during migration** | Errors/latency for subset; wrong backend metrics | Wrong results; partial outages | Rollback routing config | Centralized config + canary; strong observability 📄🧠 |

## 9. Critical evaluation

- **Strengths**
  - 📄 Qdrant meets Quora’s requirements: low latency, scale, bulk load, ops ease (vs DIY).
  - 🧠 The proxy is a strong architectural move: it localizes complexity (routing, throttling, merges, migration).
  - 🧠 Snapshot restore is a pragmatic way to decouple expensive index builds from production QoS.

- **Weaknesses / hidden assumptions**
  - 🧠 “Standalone mode” (as described) trades off horizontal scaling per collection for operational stability; you may hit vertical limits sooner.
  - 🧠 Dual-collection querying doubles query fanout and merge work; it’s fine if bounded, but can amplify tail latency during incidents.
  - 🧠 Quantization is not a free win: if rescore reads cold originals from disk, you can lose both latency and availability.

- **Potential improvements (hypothetical)**
  - 💭 Add explicit “background work budgets” (CPU/mem/io) per node so transfers/restores can’t starve queries.
  - 💭 Use staged warmup before admitting full traffic after restart when relying on OS page cache.

## 10. Interview angle (Staff / Principal)

How to present this design:
- **Start with requirements** (low tens-of-ms, 100M+ vectors, realtime + bulk refresh, small ops team).
- **Explain the “two write paths” decision** (Kafka for incremental, snapshot for bulk) and why mixing them harms QoS.
- **Call out the proxy layer** as the leverage point for multi-language clients, migration, routing, and online/offline merge.
- **Discuss operational reality**: shard transfer costs, disk I/O as a hidden bottleneck, and restart cache warmup.

Follow-up questions (with model answers):
- **Q: Why not push bulk refresh through Kafka too?**
  - **A:** 📄 Bulk refresh would create huge ingestion lag and continuous reindexing/compaction load, degrading search latency. Snapshot restore moves that work offline and makes the cutover explicit and controlled.
- **Q: What’s the hardest scaling problem in distributed HNSW?**
  - **A:** 🧠 Not just query compute. It’s background maintenance (rebalancing/shard transfer), cache behavior, and update/indexing contention that shows up in p99 and availability.
- **Q: How do you guarantee “no lost updates” across snapshot restores?**
  - **A:** 📄 Use an online delta collection for the new version starting at restore begin time; dual-write realtime updates; query both delta+base and merge at read time.

Common mistakes:
- **Ignoring p99/p999** (ANN looks “fast” at p50 but dies under background load).
- **Overusing quantization/rescore** without modeling disk I/O and restart warmup.
- **Letting every client implement routing/merge logic** (proxy keeps it centralized and consistent).

## 11. Key insights & reusable patterns

- **Proxy as a control plane** for search traffic: routing, throttling, migration, multi-backend merges.
- **Two-path ingestion**: stream for deltas, snapshot for bases.
- **Base+delta layering** to avoid “bulk refresh loses realtime writes.”
- **Ops reality matters**: background shard transfers and disk I/O dominate tail latency at scale.

## 12. Common misconceptions

- **“Quantization always makes search cheaper.”** 📄🧠 It can reduce RAM, but if you rescore using originals on disk you can create a disk bottleneck.
- **“Distributed sharding is always better.”** 📄 It can increase capacity, but shard transfers can be operationally expensive on huge collections.
- **“ANN is the hard part.”** 🧠 In production, ingestion correctness, freshness, and operational stability are usually harder.

## 13. Revision cheat sheet

- **HNSW knobs**: `m` (graph degree), `ef_construct` (build quality), `hnsw_ef` (query recall/latency).
- **Qdrant payload indexing**: create payload indexes *before* ingest/build for filter-aware HNSW edges.
- **Bulk refresh**: build snapshot offline → restore in prod; don’t flood Kafka.
- **No-lost-updates refresh**: base snapshot + online delta; query both; merge in proxy.
- **Quantization**: watch disk I/O (rescore/oversampling reads originals).

## 14. Self-test questions

<details><summary>Why did Quora add a proxy in front of Qdrant?</summary>
📄 To unify multi-language clients, centralize monitoring/throttling, route across clusters/collections, and support migration logic (split/redirect traffic). It also becomes the place to merge results across online/offline sub-collections.</details>

<details><summary>What makes shard transfer particularly risky for large ANN collections?</summary>
🧠 Shard transfer moves large data + index state and disrupts caches. It consumes CPU/memory/disk/network, contends with query threads, and causes cold-cache behavior—so tail latency and error rates spike even if average latency looks fine.</details>

<details><summary>How does quantization + oversampling + rescoring work, and why can it increase disk I/O?</summary>
🧠 Quantized vectors are searched first (fast). Oversampling retrieves more candidates than \(k\). Rescoring then loads the original vectors for those candidates and reranks. If originals live on disk or are cold, those random reads can saturate storage and blow up p99 latency—especially after restart when page cache is cold.</details>

<details><summary>How do online/offline sub-collections prevent “update loss” during snapshot restores?</summary>
📄 When starting a new snapshot version, create a new online delta collection immediately and send all realtime updates there. When the offline snapshot restore finishes, query both offline+online for that version and merge, ensuring updates during the restore window are not lost.</details>

## References

- Quora Engineering — [Building Embedding Search at Quora](https://quoraengineering.quora.com/Building-Embedding-Search-at-Quora)
- Qdrant docs — [Indexing](https://qdrant.tech/documentation/manage-data/indexing/)
- Qdrant docs — [Snapshots](https://qdrant.tech/documentation/snapshots/)
- Qdrant docs — [Quantization](https://qdrant.tech/documentation/manage-data/quantization/)
- Yu. A. Malkov, D. A. Yashunin — [Efficient and robust approximate nearest neighbor search using Hierarchical Navigable Small World graphs (HNSW)](https://arxiv.org/abs/1603.09320)
