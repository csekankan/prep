# The infrastructure behind AI search in Figma — Explained

> **Source:** [The infrastructure behind AI search in Figma](https://www.figma.com/blog/the-infrastructure-behind-ai-search-in-figma/) · Figma (Isaac Goldberg, Maggie Zhou) · 2024-10-15  
> **Related sources used:** [CLIP paper (OpenAI, 2021)](https://arxiv.org/abs/2103.00020) · [OpenSearch Search API (`took`, `phase_took`)](https://docs.opensearch.org/latest/api-reference/search-apis/search/) · [Figma server-side sandboxing (containers + seccomp)](https://www.figma.com/blog/server-side-sandboxing-containers-and-seccomp/)  
> **Access notes:** Fully accessible via WebFetch. (Images omitted by extractor; all technical text was accessible.)  
> **Reading time:** ~60–85 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

**Who wrote it and why.** This post is by **Isaac Goldberg** and **Maggie Zhou** (Figma engineers). They explain the infrastructure they built to ship **AI-powered search** in Figma, announced at **Config 2024**. The core user problem: in big orgs and design systems, people often can’t find “that design” or “that component” because they don’t remember exact file names or the exact keyword the author used.

**What the feature does (two search flows).**

1. **Search for designs (net-new flow)**: Figma indexes **frames** across all files so you can search for similar designs:
   - by **text** (“a pricing table with three columns”), and/or
   - by **image** (a screenshot) or a **selection** of layers (Figma renders a screenshot of your selection).
2. **Search for components (Assets panel)**: previously component search was strict text matching. Now it uses semantic understanding so a 😀 component can be found via “smiley”, “happy”, “face”, “grin”, etc. It also supports visual search (screenshot/selection).

**The key ML primitive: embeddings.** Their search is “embedding search”:

- Convert each indexable thing (frame/component) into an **embedding** (a vector of numbers).
- Convert the user query (text or image) into an embedding.
- Use **nearest-neighbor vector search** to retrieve items whose embeddings are closest to the query embedding.

They explicitly say Figma uses open-source **CLIP** (a **multimodal** embedding model where text and images land in the same vector space). They also share:

- The embedding models were **not trained on private Figma files or customer data**.
- Fine-tuning used **public, free Community files** (UI images).
- Early on they tried generating embeddings from a text serialization of a selection (e.g., JSON), but **image-based embeddings worked better** and let screenshot-search and selection-search share code paths.

**Why the “hard part” is not the kNN query.** The biggest engineering challenge was building a **pipeline** that can:

- find all frames inside `.fig` files that should be searchable,
- render thumbnails,
- generate embeddings,
- and index everything… at a scale of **billions of embeddings**, and with acceptable cost.

### How they populate the vector index (their pipeline, step by step)

They break the indexing pipeline into discrete async jobs for better batching and retry behavior.

1. **Identify indexable frames**
   - Unpublished frames are “not readily enumerable”.
   - They run a **headless server-side version of the C++ Figma editor** inside an asynchronous job to enumerate frames and render screenshots.
2. **Persist metadata + thumbnails**
   - Frame metadata goes into **DynamoDB** (they explicitly choose it because they mostly need high-throughput key-value reads/writes; no transactions/foreign keys).
   - Thumbnails are uploaded to **S3**.
3. **Generate embeddings**
   - The embedding model is deployed on **AWS SageMaker**.
   - They send embedding requests in **batches** to parallelize inference.
   - They found they must also parallelize **image download** and **image resizing/normalization**.
   - They tuned batch size empirically: after some point, latency grew **linearly** with batch size instead of giving a “sublinear batching win”.
4. **Index into OpenSearch**
   - They store embeddings + metadata into an **OpenSearch** index, because OpenSearch is already widely used at Figma.
   - They include metadata like frame name, file id/name, and project/team/org so they can support **faceted search (filters)** alongside vector kNN.

### Component search: combine lexical + semantic safely

For components, they run a similar asynchronous embedding pipeline when a library is published. To roll out safely and keep lexical matches:

1. They query **both** the lexical index (fuzzy string matching) and the embedding index.
2. Because scores from different indices aren’t comparable, they **min-max normalize** scores and **boost exact lexical matches**.
3. They **interleave** results based on these normalized scores.

### The big scaling/cost problems (and the optimizations)

They call out a rollout paradox: to give a single user the “real” experience, **their whole team’s data must be indexed**. Even a small % of onboarded users quickly implies indexing most teams (because there are many small teams). So cost-efficient backfill/freshness is crucial.

They discovered the major compute cost driver wasn’t embedding inference — it was **identifying and thumbnailing frames**.

Their big wins:

- **Ruby → C++**: initial approach serialized full files as JSON and parsed in Ruby (slow, memory heavy). Rewriting in C++ and removing intermediate serialization was a huge speed/memory win.
- **Software rendering change**: moved thumbnailing from GPU rendering on an older instance type to **CPU rendering via `llvmpipe`** on a newer instance type (cheaper machines + faster throughput).
- **Debounce freshness**: they stopped indexing on every change. By debouncing to at most **every 4 hours**, they only had to process **12%** of the data.
- **Autoscaling**: usage is heavily **diurnal**, so scaling clusters down during low traffic reduced cost.

### OpenSearch scaling: shrink the index, then compress vectors

They identify OpenSearch as another major cost because keeping massive indexes “in memory” requires a big cluster.

1. **Cut what’s indexable**: remove draft files, duplicate designs within files, and copied files without new changes — this cut the index size **in half** (and improved UX by reducing duplicate results).
2. **Vector quantization**: OpenSearch’s kNN stores embeddings as **4-byte floats** by default; quantization compresses embeddings to save memory with a small accuracy hit.

### OpenSearch quirks/bugs they hit in production

They share two concrete “gotchas”:

1. **Replica nondeterminism**: queries routed to replicas sometimes returned different results than primaries, and hit an error: `Reader cannot be cast to class SegmentReader`. They worked with AWS/OpenSearch; the bug was tied to the delete path affecting replicas on clusters using **segment replication**, and a fix was shipped.
2. **`_source` update semantics**: they removed embedding vectors from `_source` to save space/latency (vectors are large). But OpenSearch uses `_source` to compute updates (diff then rewrite). When embeddings weren’t present in `_source`, updates (like file-name changes) could accidentally **wipe the embedding field**. Their fix: on updates, **re-fetch embeddings from DynamoDB** and include them in the updated document so embeddings aren’t lost.

**Where they leave it.** The features were in early beta and rolling out gradually; they highlight that the infra foundation (pipeline + OpenSearch integration + cost work) is what made AI search viable at their scale.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Figma | The design tool and company building AI-powered search over designs and components. |
| Config 2024 | Figma’s conference where these AI search features were announced. |
| AI search | Embedding-based semantic/visual search features for finding designs/components beyond exact text matching. |
| Search for designs | A new flow that indexes frames across files and supports text and image (screenshot/selection) queries. |
| Search for components | Assets-panel search improved with semantic understanding and visual search, alongside lexical search. |
| Assets panel | The UI in Figma where users browse/search published components. |
| Frame | A design container in a Figma file; treated as an indexable “design” unit for AI search. |
| `.fig` file | Figma’s internal document representation stored in S3; described as a tree of nodes. |
| Node (Fig file tree) | A unit in the `.fig` document tree representing objects like frames, vectors, or text with properties. |
| Thumbnail | A rendered screenshot for a frame/selection/component, used as input to embedding generation and visual search. |
| Screenshot query | Searching by providing an image; the system embeds the image and does vector kNN. |
| Selection query | Searching by selecting layers; Figma renders a screenshot of the selection and embeds that image. |
| Text query | Searching with a text description; CLIP can embed text into the same space as images. |
| Embedding | A numeric vector representation of an image/text used for nearest-neighbor similarity search. |
| Multimodal embedding | A model that embeds different modalities (text and images) into a shared vector space. |
| CLIP | The open-source multimodal model Figma uses so text and images can be compared in one embedding space. |
| Vector space | The geometric space where embeddings live; “near” typically means “semantically similar.” |
| Nearest neighbor search | Given a query vector, find the indexed vectors closest to it under a similarity/distance metric. |
| Vector index | The stored set of embeddings (plus metadata) that the system searches over. |
| Indexing pipeline | The multi-stage async process to enumerate frames, render thumbnails, generate embeddings, and index them. |
| Headless editor | A server-side run of the Figma C++ editor without a UI, used to enumerate frames and render thumbnails. |
| Server-side C++ editor | The C++ implementation of the Figma editor, run on the server to process files for indexing. |
| Async job | Background work unit; Figma splits pipeline steps into separate jobs for control of batching/retries. |
| Batching | Grouping many items into one inference/indexing request to improve throughput and cost efficiency. |
| Retry behavior | How failed jobs are reattempted; splitting into stages allows more targeted retries. |
| DynamoDB | AWS key-value database used here to store frame metadata and embeddings for high-throughput reads/writes. |
| RDS | Mentioned as an existing Figma database cluster; AI search chose DynamoDB because needs are key-value. |
| S3 | AWS object storage used here to store thumbnails and snapshot-like artifacts of the pipeline. |
| SageMaker | AWS managed ML service; hosts the embedding model endpoint used for batched inference. |
| Inference | Running the embedding model to transform an input (thumbnail URL/text) into a vector embedding. |
| Normalization (image preprocessing) | Resizing and normalizing images before embedding inference; parallelized for throughput. |
| OpenSearch | Search engine used at Figma for both lexical search and vector kNN search. |
| kNN plugin | OpenSearch feature that supports nearest-neighbor vector queries over stored embeddings. |
| Search index | An OpenSearch index storing embeddings and metadata; queried during AI search. |
| Faceted search | Filtering results by metadata (team/project/org, file, etc.) alongside vector similarity. |
| Lexical search | Traditional text matching over names/descriptions (e.g., fuzzy string match) run alongside semantic search. |
| Fuzzy string matching | Lexical matching tolerant to typos/variants; used for component search before AI search. |
| Min-max normalization | Rescales scores from different indices onto a comparable range so results can be merged/interleaved. |
| Interleaving | Mixing results from lexical and embedding indices into one ranked list after score normalization/boosts. |
| Exact lexical boost | A boost given to exact text matches when combining lexical and embedding results. |
| Scale: “billions” | The post’s stated magnitude of embeddings/entries Figma needs to generate and index. |
| Backfill | Initial large indexing run over existing content needed before users can use AI search. |
| Freshness | How up-to-date the index is relative to the latest edits; traded off against cost. |
| Debounce (≤ every 4 hours) | Limiting indexing frequency so rapid edits don’t trigger constant reprocessing; cut processed data to 12%. |
| Ruby → C++ rewrite | Optimization where they removed JSON serialization/parsing in Ruby by rewriting in C++ for speed/memory. |
| JSON serialization | Converting a `.fig` file to JSON for processing; rejected due to speed/memory cost at scale. |
| Software rendering | Rendering thumbnails without a GPU; used to reduce cost. |
| `llvmpipe` | CPU-based software renderer used to render thumbnails cheaply on newer instance types. |
| GPU vs CPU rendering | Tradeoff: GPUs can be faster per render but may be costlier; they moved to CPU software rendering. |
| Autoscaling | Scaling clusters up/down automatically to match traffic; used because usage is diurnal. |
| Diurnal usage | Traffic pattern that follows daily cycles; enables cost savings by scaling down off-peak. |
| Indexable content | The subset of content they choose to index; they cut index size by removing drafts/duplicates/copies. |
| Draft files | Content excluded from indexing to cut size/cost and reduce duplicate/noisy results. |
| Duplicate designs | Repeated designs within a file excluded to cut index size and improve UX. |
| Vector quantization | Compressing vectors (OpenSearch stores float vectors by default) to reduce memory/index size with small accuracy loss. |
| 4-byte float | OpenSearch default embedding element representation; motivates quantization due to memory footprint. |
| `_source` | OpenSearch field storing original document body; used in update/diff semantics and can be large. |
| Update semantics | OpenSearch behavior where updates rely on `_source` to rewrite docs; can wipe missing fields if not handled. |
| Segment replication | OpenSearch replication mechanism implicated in their replica nondeterminism bug. |
| Replica vs primary | OpenSearch shard copies; they observed nondeterministic results and errors when queries hit replicas. |
| `SegmentReader` error | The concrete OpenSearch error (`Reader cannot be cast to class SegmentReader`) they debugged with AWS/OpenSearch. |

## TL;DR (5 bullets max)

- 📄 Figma’s AI search uses **multimodal embeddings** (open source **CLIP**) so users can search with **text** or **images** (screenshot / selection rendered to an image).  
- 📄 The hard infrastructure problem wasn’t just “vector search”; it was **enumerating frames inside `.fig` files**, rendering thumbnails, and doing it cheaply enough to index **billions** of items.  
- 📄 Their indexing pipeline is staged: headless C++ editor job identifies indexable frames → thumbnails to S3 + metadata to DynamoDB → embeddings generated in **SageMaker batches** → embeddings + metadata indexed into OpenSearch k-NN.  
- 📄 Big cost wins came from: Ruby→C++ rewrite, switching thumbnailing to CPU `llvmpipe`, debouncing indexing to **≤ every 4 hours** (process **12%** of data), and autoscaling for diurnal usage.  
- 📄 They reduced OpenSearch cost by halving what’s considered indexable and using **vector quantization**, and worked through k-NN quirks (replica nondeterminism + `_source` update semantics that could wipe embeddings).

## 1. Prerequisites — concepts you need first

### What an “embedding” is
📄 An embedding model converts an input (text or image) into an array of numbers. Items that are semantically similar land near each other in this vector space. (From the source)

### Multimodal embeddings (why CLIP matters)
📄 Figma uses open source **CLIP**, a multimodal model that can embed text and images into the **same** vector space; “cat” (text) and a picture of a cat (image) end up near each other. (From the source; background: [CLIP paper](https://arxiv.org/abs/2103.00020))

### Vector nearest-neighbor search
🧠 Once you have:
- a query vector \(q\), and
- a set of indexed vectors \(x_i\),
you want the nearest \(x_i\) to \(q\) under a distance metric (often cosine distance or L2).

### Why “indexing” is often harder than “querying”
🧠 For production embedding search, most cost is usually in:
- enumerating and rendering content to embed,
- generating embeddings at scale (GPU/CPU inference),
- storing and updating embeddings and metadata,
- and keeping the index fresh enough.

Figma’s post is a very explicit example of this.

## 2. The problem

### Context and requirements
📄 Figma introduced AI-powered search for:
- **designs** (frames across all your files), and
- **components** (Assets panel search with semantic understanding). (From the source)

📄 The UX requirement is broad:
- search by screenshot or selection (image query),
- search by text description (text query),
- and “just work” across teams/orgs (not just a small subset). (From the source)

### What makes it hard at Figma’s scale
📄 They needed to generate embeddings for and index **billions of entries**—time-consuming and expensive. (From the source)

📄 A rollout constraint: for a user to experience the feature “as intended,” all of their team’s data must be indexed. Even onboarding a small percentage of users tends to require indexing most teams. (From the source)

### The hidden hard part: “find indexable frames”
📄 Unpublished frames in a `.fig` file are “not readily enumerable.” Figma runs a **headless server-side version of the C++ editor** in an async job to enumerate frames, render thumbnails, and drive indexing. (From the source)

## 3. The solution at a glance

```mermaid
flowchart LR
  subgraph Indexing["Offline indexing pipeline (asynchronous jobs)"]
    A["Job 1: Identify indexable frames (headless C++ editor)"] --> B["Persist frame metadata to DynamoDB"]
    A --> C["Render thumbnails"] --> S3["S3 (thumbnails)"]
    B --> D["Job 2: Generate embeddings (SageMaker)"]
    S3 --> D
    D --> B2["Persist embeddings to DynamoDB"]
    B2 --> E["Job 3: Index into OpenSearch (k-NN + metadata)"]
  end

  subgraph Querying["Online querying (user request)"]
    U["User query (text / screenshot / selection)"] --> Q1["Create query embedding (image or text)"]
    Q1 --> KNN["OpenSearch k-NN search"]
    U --> Lex["Lexical search (names/descriptions)"]
    KNN --> Blend["Normalize + interleave results"]
    Lex --> Blend --> UI["UI results (facets + hits)"]
  end
```

## 4. How it works — step by step

### Running example
💭 You’re in a large org. You want “that settings modal with the blue toggle,” but it’s buried inside a file with dozens of pages and unlabeled frames.

You:
- paste a screenshot, or
- select a set of layers (Figma renders a screenshot of your selection), or
- type “settings modal with toggle”.

### 4.1 Query-time: generating a query embedding
📄 For screenshot/text searches, Figma generates an embedding on the fly from that input. (From the source)

📄 For layer selection searches, Figma renders a new screenshot of the selection and feeds the image to the model (they tried a JSON textual representation earlier, but image embeddings worked better and shared code paths with screenshot search). (From the source)

### 4.2 Offline indexing: designs (frames)

1. 📄 **Identify frames**: run headless server-side C++ editor in an async job to enumerate indexable frames. (From the source)  
   - 🧠 This is a classic “trusted rendering/extraction binary” processing potentially untrusted user content; sandboxing matters (Figma’s background: [containers + seccomp](https://www.figma.com/blog/server-side-sandboxing-containers-and-seccomp/)).
2. 📄 **Persist metadata**: write frame metadata to **DynamoDB** (key-value is enough; high throughput; no transactions/foreign keys needed). (From the source)
3. 📄 **Thumbnail**: render frame thumbnails and upload to S3. (From the source)
4. 📄 **Generate embeddings**: send batched requests to a **SageMaker** endpoint:
   - input: thumbnail URLs,
   - output: embeddings per image. (From the source)
5. 📄 **Index to OpenSearch**: write embeddings + metadata (frame name, file/project/team/org IDs) into an OpenSearch index to support k-NN and facets. (From the source)

📄 They deliberately separate pipeline steps into discrete jobs to get better batching and retry control. (From the source)

### 4.3 Offline indexing: components
📄 When a library is published, an async job computes embeddings for each component thumbnail. Figma uses a similar model fine-tuned on public Community UI kits. The model was not trained on private customer data. (From the source)

### 4.4 Query-time blending: lexical + embedding results
📄 Component search performs both:
- lexical fuzzy matching over component names/descriptions, and
- embedding k-NN search. (From the source)

📄 Scores from independent indexes aren’t comparable, so they apply **min-max normalization**, boost exact lexical matches, then interleave by updated scores. (From the source)

🧠 Min-max normalization (small worked example)
Suppose top 3 lexical scores are \([2.0, 1.2, 0.8]\) and embedding scores are \([0.62, 0.60, 0.55]\) (these numbers are not comparable).

Normalize each list separately:
- lexical: min=0.8, max=2.0 ⇒ normalized \([1.0, 0.33, 0.0]\)
- embedding: min=0.55, max=0.62 ⇒ normalized \([1.0, 0.71, 0.0]\)

Then you can interleave by normalized score while still applying business boosts (e.g., exact lexical match boost).

## 5. Deep dive — internals

### 5.1 Why DynamoDB sits in the middle
📄 Figma uses DynamoDB to store frame metadata and embeddings: they need a simple key-value store at high throughput, without transactions or relationships. (From the source)

🧠 This is a pipeline pattern:
- DynamoDB becomes the durable “source of truth” for embeddings and metadata.
- OpenSearch becomes a query-serving index that can be rebuilt from DynamoDB if needed.

### 5.2 SageMaker batching: why it’s trickier than it sounds
📄 Embedding requests go to SageMaker in batches to get parallel inference. They found a batch-size threshold after which latency grows linearly (i.e., batching stops helping). They also had to parallelize downloading images and image preprocessing (resize/normalize). (From the source)

🧠 Interpretation:
- You want batches big enough to amortize per-request overheads (network, framework setup).
- But too-large batches can become memory-bound or serialization-bound (copying, preprocessing) and stop scaling.

### 5.3 The real cost driver: frame identification + thumbnailing
📄 They found major compute cost came more from **identifying and thumbnailing meaningful designs** than from embedding generation. (From the source)

📄 Their biggest compute optimizations:
- **Ruby → C++**: avoid serializing the entire file to JSON and parsing in Ruby; rewrite in C++ and eliminate intermediate serialization → huge runtime + memory improvements. (From the source)
- **Software rendering**: move thumbnailing from GPU rendering on older instances to CPU `llvmpipe` on newer (cheaper + faster overall). (From the source)
- **Reduce freshness**: debounce indexing to at most every **4 hours** → only process **12%** of the data. (From the source)
- **Autoscaling**: usage is diurnal; scale down during low traffic. (From the source)

### 5.4 Search-cluster scaling: index size dominates memory
📄 OpenSearch cluster cost is driven by keeping massive indexes in memory. (From the source)

📄 They reduced index size by:
- removing draft files,
- duplicate designs within files,
- files that were copies without new changes, cutting index size in half. (From the source)

📄 Then they used **vector quantization** because OpenSearch k-NN stores embedding elements as 4-byte floats by default, and quantization compresses embeddings to reduce memory at some accuracy cost. (From the source)

🧠 Back-of-envelope memory math (hypothetical)
Let:
- \(N\) = number of indexed items (“billions” per source),
- \(d\) = embedding dimension (💭 CLIP commonly uses 512 dims; verify per deployed model),
- float32 storage = \(4\) bytes/element.

Raw vector storage \( \approx N \cdot d \cdot 4 \) bytes.

💭 Example: if \(N = 1{,}000{,}000{,}000\) and \(d = 512\), vectors alone are \(\approx 2.048 \text{ TB}\) before index overheads/replicas. That’s why compression and “what’s indexable” decisions are existential, not micro-optimizations.

### 5.5 OpenSearch k-NN quirks (real production papercuts)
📄 Replica nondeterminism: queries routed to replicas returned nondeterministic results vs primaries, with an error (`Reader cannot be cast to class SegmentReader`) in the delete path affecting replicas when using segment replication. They worked with AWS/OpenSearch team; a fix shipped. (From the source)

📄 `_source` update semantics: they removed embeddings from `_source` to save storage and reduce response size, but on document updates OpenSearch uses `_source` to diff/write the updated doc; this wiped embeddings because they weren’t in `_source`. Fix: refetch embeddings from DynamoDB on updates while retaining `_source` optimization. (From the source)

🧠 The reusable lesson:
- Search systems have “convenience” features (`_source`, replica routing) that become sharp edges at scale—especially with large vector fields.

## 6. Scaling & performance math

### 6.1 Why “debounce to 4 hours” is enormous
📄 Debouncing indexing to at most every four hours reduced processing to **12% of the data**. (From the source)

🧠 Interpretation:
- Most “changes” are clustered in edit sessions.
- Triggering heavy extraction per change is wasteful.

### 6.2 The rollout paradox
📄 Even with a small percentage of users onboarded, you quickly converge to indexing almost all teams because users need their team’s whole corpus indexed. (From the source)

🧠 This is a product-driven scaling constraint:
- You can’t cheaply “pilot” with partial data if UX expectations assume corpus completeness.

## 7. Design decisions & alternatives

| Choice | Why it’s good | Tradeoffs |
| --- | --- | --- |
| 📄 CLIP multimodal embeddings | One model covers text and images; shared space | Model quality limits; drift; cost |
| 📄 Render selection to image | Better results than JSON text; unified pipeline | Requires accurate rendering; security risk |
| 📄 DynamoDB as embedding store | High throughput K/V; rebuildable index | Operational cost; schema/versioning |
| 📄 OpenSearch k-NN | Reuse existing search stack; facets | k-NN quirks; memory cost; tuning |
| 📄 Debounced indexing | Massive compute savings | Reduced freshness |
| Vector quantization | Reduced memory; smaller cluster | Some retrieval accuracy loss |

Alternatives (hypothetical):
- Dedicated vector DB (Faiss service, Milvus, etc.) for embeddings, separate from lexical search.
- Store vectors in object storage and use ANN service; keep OpenSearch purely for metadata + filters.
- Use smaller embeddings / distillation for lower storage.

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
| --- | --- | --- | --- | --- |
| Headless editor job crash (bad file) | Job error rate; file ID hotspots | Missing frames in index | Retry; quarantine; backfill | Sandbox hardening; fuzz tests |
| Thumbnail rendering regression | Cost spike; latency spike | Slow indexing; stale results | Roll back instance type/flags | Perf budgets; canaries |
| SageMaker endpoint saturation | Queueing; batch latency | Slow backfills; stale semantic search | Autoscale; reduce batch size | Capacity planning; multi-endpoint |
| DynamoDB throttling | Throttle metrics; retries | Pipeline stalls; missing updates | Backoff; increase capacity | Adaptive capacity; hot-key mitigation |
| OpenSearch replica bug | Replica/primary divergence tests | Nondeterministic results | Upgrade/fix; route to primaries | End-to-end determinism tests |
| `_source` wipes embeddings on update | Missing vector fields | Semantic results degrade | Rehydrate from DynamoDB | Explicit update paths; invariants |

## 9. Critical evaluation

### Strengths
- 📄 Clear separation into pipeline stages with explicit retry/batching control. (From the source)
- 📄 They found and fixed the real cost driver (frame enumeration + thumbnailing) rather than over-optimizing embedding inference. (From the source)
- 📄 They used product/data analysis to justify freshness reduction (4h debounce → 12%). (From the source)

### Weaknesses / risks
🧠
- “Headless editor” is a large, complex binary; it’s expensive and risky (security + perf).
- OpenSearch k-NN is powerful but has many sharp edges; operational expertise becomes mandatory.
- Embedding versioning and reindexing strategy is not described; in practice you must plan for model upgrades.

### Improvements (hypothetical)
💭
- Build explicit embedding versioning: store `(model_version, embedding)` and support dual-index queries during migrations.
- Use `phase_took=true` + profiling in OpenSearch to continuously attribute query latency. ([OpenSearch docs](https://docs.opensearch.org/latest/api-reference/search-apis/search/))

## 10. Interview angle (Staff / Principal)

### How to present this design
Tell the story as “indexing at scale”:
- UX requires multimodal semantic retrieval.
- The dominant cost is **content enumeration + rendering**.
- Use staged jobs + durable store (DynamoDB) + query index (OpenSearch).
- Control cost with freshness bounds, autoscaling, and index-size reduction.

### Follow-up questions with model answers

1) **Why not generate embeddings directly from selection JSON?**  
📄 They tried it, but image embeddings worked better and shared code paths with screenshot search. (From the source)

2) **Why DynamoDB + OpenSearch instead of only OpenSearch?**  
📄 They needed a high-throughput key-value store for metadata/embeddings. (From the source)  
🧠 It also supports rebuilding the search index and fixing `_source` update pitfalls by rehydrating vectors.

3) **What was the biggest compute cost driver?**  
📄 Identifying and thumbnailing meaningful designs, not embedding generation. (From the source)

### Common mistakes
- Focusing only on ANN query latency and ignoring the indexing pipeline cost.
- Assuming vector storage is “just another field” (it dominates memory and affects update semantics).
- Rolling out to a small subset of users without realizing “team completeness” constraints.

## 11. Key insights & reusable patterns

- At scale, “vector search” is a pipeline + storage + ops problem, not just an algorithm.
- Debounce/aggregate triggers when edits are bursty; it can yield order-of-magnitude savings.
- Separate **durable embedding store** from **search-serving index**.

## 12. Common misconceptions

- “Embeddings are the expensive part.”  
📄 For Figma, frame identification + thumbnailing drove most compute cost. (From the source)

- “You can remove vectors from `_source` safely.”  
📄 Not always; update semantics can rely on `_source` and wipe fields. (From the source)

## 13. Revision cheat sheet

- **Model**: 📄 CLIP multimodal embeddings; not trained on private files; fine-tuned on public Community files.  
- **Design indexing pipeline**: headless C++ editor enumerates frames → thumbnails to S3 + metadata to DynamoDB → SageMaker batched embeddings → OpenSearch k-NN.  
- **Component search**: lexical + embeddings; min-max normalize + boost exact matches + interleave.  
- **Cost**: Ruby→C++, CPU `llvmpipe`, debounce 4h (12% data), autoscale diurnal, shrink index, quantize vectors.  
- **Quirks**: replica nondeterminism bug; `_source` updates wiping embeddings fixed via DynamoDB re-fetch.

## 14. Self-test questions

1) Why does Figma need a headless editor job to populate the index?  
<details><summary>Answer</summary>
Because unpublished frames inside `.fig` files aren’t readily enumerable; they run a headless server-side C++ editor to enumerate frames and render thumbnails.
</details>

2) What optimization reduced indexing work to 12%?  
<details><summary>Answer</summary>
Debouncing indexing so a file is processed at most every four hours.
</details>

3) Why did removing vectors from `_source` cause embeddings to disappear on updates?  
<details><summary>Answer</summary>
Because OpenSearch uses `_source` to reconstruct/diff documents during updates; if vectors aren’t in `_source`, the reconstructed document can overwrite the indexed vector fields unless you rehydrate them from another store.
</details>

## References

- Figma: [The infrastructure behind AI search in Figma](https://www.figma.com/blog/the-infrastructure-behind-ai-search-in-figma/)  
- OpenAI: [CLIP paper (arXiv)](https://arxiv.org/abs/2103.00020)  
- OpenSearch: [Search API (`took`, `phase_took`)](https://docs.opensearch.org/latest/api-reference/search-apis/search/)  
- Figma: [Server-side sandboxing: Containers and seccomp](https://www.figma.com/blog/server-side-sandboxing-containers-and-seccomp/)
