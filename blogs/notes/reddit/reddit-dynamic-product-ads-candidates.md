# Product Candidate Generation for Reddit Dynamic Product Ads — Explained

> **Source:** [Product Candidate Generation for Reddit Dynamic Product Ads](https://www.reddit.com/r/RedditEng/comments/1gug4x9/product_candidate_generation_for_reddit_dynamic/) · Reddit Engineering · (post date shown as “2y ago” in fetch)
> **Related sources used:** [FAISS “Guidelines to choose an index”](https://github.com/facebookresearch/faiss/wiki/Guidelines-to-choose-an-index/) · [Evolving Reddit’s ML Model Deployment and Serving Architecture (Gazette)](https://www.reddit.com/r/RedditEng/comments/q14tsw/evolving_reddits_ml_model_deployment_and_serving/) · [Post: “Two Towers, One Index” (two-tower + ANN co-design)](https://sugeerth.github.io/blog/two-tower-retrieval/) · (FAISS background is used as 🧠; non-Reddit blog posts are treated as 🧠 unless directly quoting)
> **Access notes:** Source was fully accessible via `reddit.com` WebFetch.
> **Reading time:** ~70–90 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

**Who and what.** Reddit’s Shopping Ads team describes how **Dynamic Product Ads (DPA)** works, focusing specifically on the “product candidate generation” step — the part that decides which products (from an advertiser’s catalog) are even worth considering for a given ad request.

**The business context.** Advertisers upload a **product catalog**. Instead of picking one static creative ahead of time, DPA lets an advertiser define an **ad group** and then lets Reddit’s ML pick the best product to show at request time — so the ad can match what the user is doing right now.

**A concrete example from the post.** A beauty advertiser uploads a catalog covering skin care, hair care, and makeup. When someone views a Reddit post about “frizzy hair,” DPA should dynamically pick products like hair serum / hair oil rather than random catalog items.

**The funnel (where candidate generation fits).** They describe DPA as a multi-stage funnel:
1. **Targeting**: decide which users are eligible based on demographics, device, location, etc.
2. **Product candidate generation**: cheaply find a broad set of potentially relevant products.
3. **Product selection**: do a light ranking/filtering of candidates.
4. **Auction**: decide what actually shows, using bids and relevance.

**The core problem.** Candidate generation exists because the candidate pool can be **hundreds of millions of products**, and you cannot do an “extensive search” over that entire pool per request at ad-serving latency. So they use multiple “candidate selectors” — each one is a fast retriever that proposes products likely to be good later in the ranking stage.

**How their selectors are organized.** They categorize selectors two ways:
- **By modeling approach**
  - **Rule-based**: popular / trending products (not personalized, but high coverage and good for cold start).
  - **Contextual-based**: match products to the Reddit context (subreddit, post text) using things like embeddings search or keyword matching.
  - **Behavioral-based**: personalized matching using user-product engagement history.
- **By serving strategy**
  - **Offline**: precompute matches and store them for fast lookup (fast at request time, but can be stale and storage-heavy).
  - **Online**: do real-time matching (fresh, can use real-time context, but infra/latency-constrained).

**Their “classic” online behavioral candidate generator.** They zoom in on one common pattern: **two-tower embeddings + online ANN search**.
1. A **two-tower model** has a user tower and a product tower. Each produces an embedding (vector) in the same space.
2. At request time, compute the **user embedding** and then retrieve the nearest **product embeddings** using **ANN (Approximate Nearest Neighbor)** search.
3. ANN is the trick that makes “search in embedding space” fast enough: you get close-enough neighbors without scanning every product.

**Model training and deployment details they explicitly mention.**
- They train on **conversion events** and use **in-batch negative sampling**.
- Their training pipeline uses an in-house engine called **TTSN (Two Tower Sparse Network)**.
- The model is **retrained daily** on **Ray**.
- The **user tower** and **product tower** are deployed separately to dedicated model servers (they refer readers to their earlier “Gazette” post for serving workflow context).

**Serving architecture (the step-by-step flow they describe).**
1. **User embedding (online, real-time):**
   - The **Ad Selector** asks an **Embedding Service** for a user embedding.
   - Embedding Service calls an inference server (user tower) and uses a feature store.
   - If the user was scored recently (within **24 hours**), return a cached embedding instead.
   - The user embedding flows downstream (Ad Selector → Shopping Shard → Product Ad Shard).
2. **Product embeddings (async batch):**
   - A **Product Metadata Delivery** service pulls live products from campaign/catalog systems.
   - On a schedule, it sends batch embedding requests.
   - Embedding Service runs the product tower and returns product embeddings.
   - Product metadata + embeddings are published to **Kafka**, and the Product Ad Shard consumes updates.
3. **ANN index (local to the serving pod):**
   - They built an **ANN sidecar** that holds the ANN index (implemented with **FAISS**).
   - The sidecar is colocated in the same pod as the Product Ad Shard, and it refreshes the index about every **30 seconds** to add/modify/delete product embeddings.
4. **Candidate union + light ranking:**
   - Product Ad Shard calls multiple selectors, unions the results, then applies a light ranking stage.
   - They highlight a key correctness requirement: make sure the **embedding version matches** between the user embedding and the product-embedding index.

**Why they chose FAISS.** After exploration/evaluation, they chose **FAISS (Facebook AI Similarity Search)** because it provides many index options to balance **index build time**, **memory**, **search latency**, and **recall**.

**Results they report.** They say the DPA modeling + infra work has been growing rapidly and that cumulative improvements yielded **more than doubled ROAS** and **tripled user reach** (and they state there’s more to come).

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| **Reddit Shopping Ads** | The product area building shopping-style ads experiences on Reddit. |
| **Dynamic Product Ads (DPA)** | Ads where Reddit selects which product from an advertiser catalog to show at request time, instead of a fixed creative. |
| **Product catalog** | The set of products an advertiser uploads (titles, descriptions, price, etc.) that DPA can choose from. |
| **Ad group** | A configuration grouping within an ad campaign that defines which products are eligible and how they should be advertised. |
| **DPA funnel** | The multi-stage serving pipeline described: targeting → candidate generation → product selection → auction. |
| **Targeting** | The stage that determines which users/requests are eligible to see an ad based on criteria like demographics/device/location. |
| **Candidate generation / retrieval** | The “cheap but broad” stage that proposes a manageable set of plausible products from a huge pool. |
| **Candidate selector** | One retrieval method (rule/context/behavior) that proposes products using a specific signal set. |
| **Product selection** | The light ranking/filtering step after candidate generation, before auction. |
| **Auction** | The final selection mechanism that considers bids and relevance to decide what shows. |
| **Rule-based selector** | Retrieval based on heuristics like popular/trending products, useful for coverage and cold start. |
| **Contextual-based selector** | Retrieval based on the current Reddit context (post/subreddit text), via embeddings or keyword matching. |
| **Behavioral-based selector** | Retrieval based on user-product interaction history to personalize candidates. |
| **Cold start** | When a user/product/post has little history, making behavioral personalization hard; rule-based/contextual help. |
| **Offline candidate generation** | Precompute product matches ahead of time and store them for fast lookup; can be stale and storage-heavy. |
| **Online candidate generation** | Compute matches at request time; fresher but must fit tight latency/infra budgets. |
| **Two-tower model** | A model with a user tower and an item/product tower that embeds both into the same vector space for matching. |
| **User tower / product tower** | The two separate neural networks producing user embeddings and product embeddings, respectively. |
| **Embedding / embedding vector** | A learned numeric vector where closeness corresponds to relevance/similarity for matching. |
| **Embedding space** | The vector space in which user and product embeddings are compared (e.g., via dot product distance). |
| **Conversion event** | A training signal indicating a user purchased/converted on a product; used as positive labels. |
| **In-batch negative sampling** | Training trick where other items in the mini-batch are treated as negative examples for each user. |
| **TTSN (Two Tower Sparse Network)** | Reddit’s in-house training/serving engine mentioned for building two-tower retrieval models. |
| **Ray** | Distributed compute framework used to run the daily retraining jobs. |
| **Daily retraining** | Retraining the model once per day so embeddings reflect new products and new behavior. |
| **Model server** | A service that hosts a trained model for inference (separately for the user tower and product tower). |
| **Gazette** | Reddit’s internal ML deployment/serving architecture discussed in an earlier Reddit Engineering post. |
| **ANN (Approximate Nearest Neighbor) search** | Fast nearest-neighbor search that trades exactness for latency/memory efficiency. |
| **FAISS** | The ANN library they chose for production, providing multiple index types and tuning knobs. |
| **Index build time / recall / latency** | The core ANN tradeoffs: how fast to build, how accurate neighbors are, and how fast queries run. |
| **Sidecar** | A separate container in the same pod providing a local API; used here to keep ANN search low-latency. |
| **ANN sidecar** | The sidecar container that owns the FAISS index and serves nearest-neighbor queries locally. |
| **Product Ad Shard** | A serving component that runs candidate selectors, unions results, and does light ranking for shopping ads. |
| **Shopping Shard** | An upstream component referenced in the request path that passes context to Product Ad Shard. |
| **Ad Selector** | The front service that receives ad requests, calls embedding generation, and orchestrates downstream selection. |
| **Embedding Service** | The service that generates user embeddings (online) and product embeddings (batch) using tower models. |
| **Inference server** | The runtime service that executes model inference (e.g., user tower) and returns embeddings. |
| **Feature store** | A store of precomputed/user features used as model inputs during inference. |
| **24-hour cache** | The optimization where user embeddings are reused if scored within the last 24 hours. |
| **Product Metadata Delivery (PMD)** | The batch pipeline component that gathers live products and requests product embeddings in bulk. |
| **Kafka** | The streaming system used to deliver product embedding updates into serving. |
| **Index refresh (~30s)** | The cadence mentioned for updating the ANN index with adds/modifies/deletes of product embeddings. |
| **Light ranking** | A cheaper ranking pass after retrieving candidates to choose a final set before the upstream auction. |
| **Embedding versioning** | The requirement that user embeddings and the product-embedding index must come from compatible model versions. |
| **Version skew** | A failure mode where towers/indexes are out of sync, making embedding similarity meaningless. |
| **Recall tuning** | Adjusting ANN index parameters so you retrieve “good enough” neighbors without blowing latency/memory. |
| **`nprobe` / HNSW params** | Example ANN tuning knobs referenced in the note’s failure scenarios for recall/latency control. |
| **ROAS** | Return on ad spend; a business metric they report improved by more than 2× from cumulative work. |
| **User reach** | How many users can be served relevant shopping ads; they report tripling reach. |

## TL;DR (5 bullets max)

- **📄 Where this fits:** Dynamic Product Ads (DPA) is a multi-stage funnel; candidate generation is the “cheap but broad” retrieval step before ranking and auction.
- **📄 Why it exists:** You can’t score hundreds of millions of products per request at low latency; you must narrow the search space with multiple selectors.
- **📄 What Reddit built:** A mix of **rule-based**, **contextual**, and **behavioral** candidate selectors; online retrieval uses a two-tower embedding model + **FAISS ANN** served via a **sidecar** colocated with the Product Ad Shard.
- **📄 Serving architecture:** User embeddings are computed online (with 24h cache); product embeddings are computed in async batches and streamed via Kafka; the ANN index refreshes every ~30s.
- **📄 Reported impact:** The post states the behavioral candidate generator more than doubled ROAS, tripled user reach, and helped scale DPA ad spend.
- **🧠 Key production risks:** embedding version skew, stale/partial indexes, hot keys, and recall/latency tuning of ANN indexes; you need strong observability and fallbacks.

## 1. Prerequisites — concepts you need first

- **Candidate generation (retrieval)** (📄/🧠): Fast step that returns hundreds/thousands of plausible items. Must be cheap and high-recall.
- **Ranking** (📄/🧠): Slower model(s) that evaluate a smaller set deeply, optimizing for click/purchase and constraints.
- **Two-tower model** (📄): Separate neural networks encode a user and a product into the same embedding space.
- **Embedding** (🧠): A vector (e.g., 128 floats) where semantic similarity ≈ geometric closeness.
- **ANN (Approximate Nearest Neighbor) search** (📄): Fast “good-enough” nearest neighbor search; trades exactness for latency/memory.
- **FAISS** (📄): Library used to build/search ANN indexes; it offers multiple index families with different tradeoffs ([FAISS wiki](https://github.com/facebookresearch/faiss/wiki/Guidelines-to-choose-an-index/)).
- **Sidecar** (📄/🧠): A second container in the same pod that provides a local API (low latency, shared lifecycle).

## 2. The problem

### Context and requirements (functional + non-functional)

- **📄** DPA lets advertisers upload a product catalog and define an ad group; Reddit dynamically chooses which product to show per request.
- **📄** The candidate pool can be “hundreds of millions of products.”
- **📄** Serving must be low-latency at scale; you can’t “extensively search the vast pool” for each request.

### Previous architecture and why it broke

- **📄** The post frames this as a fundamental scaling challenge of DPA vs static ads:
  - static ads choose among a small set of creatives,
  - DPA must choose among a huge catalog with personalization + context.

### Why the new solution is necessary

- **📄** Without candidate generation, the ranking stage would be forced to evaluate too many products, blowing latency and compute budgets.
- **📄** You also need multiple “views” of relevance: user behavior, post/subreddit context, and safe fallbacks for cold start.

## 3. The solution at a glance

### High-level diagram

```mermaid
flowchart LR
  AR["Ad request (user, post, subreddit)"] --> SEL["Ad selector"]
  SEL --> PAS["Product Ad Shard"]

  subgraph CG["Candidate selectors"]
    RB["Rule-based"]:::sel
    CTX["Contextual-based"]:::sel
    BEH["Behavioral-based (two-tower + ANN)"]:::sel
  end

  PAS --> RB
  PAS --> CTX
  PAS --> BEH

  BEH --> ANN["ANN sidecar (FAISS index)"]
  PAS --> LR["Light ranking"]
  LR --> UP["Upstream services (auction)"]

  classDef sel fill:#eef,stroke:#88a,stroke-width:1px;
```

### One-paragraph explanation

- **📄** Reddit’s DPA candidate generation uses multiple candidate selectors (rule-based, contextual, behavioral) that each retrieve products via different signals. The “online behavioral selector” uses a two-tower embedding model: a user embedding is produced online at request time, then an ANN sidecar (FAISS) in the same pod as the Product Ad Shard retrieves the nearest product embeddings. Product embeddings are generated asynchronously in batches and streamed via Kafka into the shard, where the sidecar refreshes its index every ~30 seconds.

## 4. How it works — step by step

### Running example

📄 Example from the post: an advertiser sells beauty products. A user reads a post about “frizzy hair.” DPA should pick products like hair serum/oil.

We’ll trace one request:

- user `U123` browsing Home feed
- post context mentions hair care
- DPA eligible catalogs include millions of products; only a few are relevant

### End-to-end retrieval workflow (from the post)

#### Real-time user embedding generation

1. **📄** Ad Selector sends a user embedding request to the Embedding Service.
2. **📄** Embedding Service calls the inference server (user tower), uses a feature store, and returns the user embedding.
3. **📄** If the user was scored recently (within 24h), return from cache instead.
4. **📄** Ad selector passes the user embedding to Shopping Shard → Product Ad Shard.

#### Async batch product embedding generation

1. **📄** Product Metadata Delivery (PMD) service pulls live products from campaign/catalog systems.
2. **📄** At a schedule, PMD sends batch product embedding requests to Embedding Service.
3. **📄** Embedding Service scores via product tower and returns product embeddings.
4. **📄** PMD publishes product metadata + embeddings to Kafka; Product Ad Shard consumes.

#### ANN index building / refresh

1. **📄** The ANN index is stored in an ANN sidecar within the Product Ad Shard pod.
2. **📄** Sidecar initializes from all live product embeddings and refreshes every ~30s to add/modify/delete embeddings.

#### Candidate generation + light ranking

1. **📄** Product Ad Shard calls multiple selectors (rule/context/behavioral) and unions candidates.
2. **📄** Behavioral selector queries the local ANN sidecar for nearest products given the user embedding.
3. **📄** Ensure embedding version match between user embedding and product index.
4. **📄** Unioned candidates go through light ranking, then upstream constructs DPAs and runs final auction.

### Sequence diagram (condensed)

```mermaid
sequenceDiagram
  participant AS as Ad Selector
  participant ES as Embedding Service
  participant UINF as User-tower inference
  participant PMD as Product Metadata Delivery
  participant PINF as Product-tower inference
  participant K as Kafka (product embeddings)
  participant PAS as Product Ad Shard
  participant ANN as ANN sidecar (FAISS)

  AS->>ES: Get user embedding (U123 + context)
  ES->>UINF: Inference (user tower)
  UINF-->>ES: user_vec
  ES-->>AS: user_vec (or cache hit)

  PMD->>ES: Batch product embeddings (live products)
  ES->>PINF: Inference (product tower)
  PINF-->>ES: product_vecs
  ES-->>PMD: product_vecs
  PMD->>K: Publish (product_id, product_vec, metadata)
  K->>PAS: Consume updates
  PAS->>ANN: Refresh index (every ~30s)

  AS->>PAS: Request with user_vec
  PAS->>ANN: ANN search(user_vec, topK)
  ANN-->>PAS: candidate product_ids
  PAS-->>AS: candidates after light rank
```

## 5. Deep dive — internals

## 5.1 Why multiple selectors, not one “best” model?

**📄** Reddit categorizes selectors by what they model:

- **Rule-based:** popular/trending.
- **Contextual-based:** match products to post/subreddit content (embeddings or keywords).
- **Behavioral-based:** user-product interaction history for personalization.

**📄** And by how they serve:

- **Offline:** precompute matches and store in DBs.
- **Online:** compute matches at request time (ANN search).

🧠 This “portfolio” approach exists because each selector fails differently:

- rule-based handles cold start (new user/new post),
- contextual handles “what I’m doing right now,”
- behavioral handles “what I generally like,”
- offline gives predictable latency but can be stale,
- online gives freshness but must fit tight latency/infra budgets.

## 5.2 Two-tower retrieval: what it learns and why it’s fast

**📄 From the post:**

- user tower produces a user embedding from user features,
- product tower produces a product embedding from product features,
- train on conversion events,
- uses in-batch negative sampling,
- training pipeline uses an in-house “TTSN (Two Tower Sparse Network)” engine,
- model retrained daily on Ray,
- user tower and product tower deployed separately to dedicated model servers,
- the post references “Gazette” for model serving workflow context.

📄 Related background on “Gazette” model serving: [Evolving Reddit’s ML Model Deployment and Serving Architecture](https://www.reddit.com/r/RedditEng/comments/q14tsw/evolving_reddits_ml_model_deployment_and_serving/).

🧠 Two-tower objective (simplified)

Let:

- \(u \in \mathbb{R}^d\) = user embedding
- \(v \in \mathbb{R}^d\) = product embedding
- score \(s(u,v)=u^\top v\) (inner product)

For a positive pair \((u, v^+)\), we want \(s(u,v^+)\) higher than negatives.

🧠 In-batch negatives: if a training batch has \(B\) positive pairs, each \(u_i\) treats the other \(B-1\) products in the batch as negatives “for free.” This is why large batches are popular for retrieval training.

🧠 Sampling bias note: in-batch negatives can penalize popular items (they appear as negatives frequently). Techniques like logQ correction exist (see discussion in [Two Towers, One Index](https://sugeerth.github.io/blog/two-tower-retrieval/)). The Reddit post doesn’t mention using it; treat this as optional engineering context.

## 5.3 ANN with FAISS: the index trade space you must tune

**📄 From the post:** Reddit picked **FAISS** after evaluating options, to balance:

- index build time,
- memory,
- search latency,
- recall.

🧠 From FAISS docs: you choose an index family based on memory/latency needs. The FAISS wiki frames common choices:

- **Exact search:** `IndexFlatIP` / `IndexFlatL2` (exact but expensive).
- **Graph-based:** HNSW (fast and accurate but uses more RAM; doesn’t support some mutations well).
- **IVF/PQ:** cluster + probe a subset of centroids; compress vectors to reduce RAM but lose accuracy; often used with re-ranking ([FAISS wiki](https://github.com/facebookresearch/faiss/wiki/Guidelines-to-choose-an-index/)).

🧠 Why the “sidecar” matters

- If the ANN query is remote, network overhead adds jitter to every ad request.
- A colocated sidecar keeps ANN lookup local (same node/pod), improving p99 latency.

## 5.4 Data freshness: keeping the product index up to date

**📄** The sidecar refreshes every ~30 seconds and supports add/modify/delete of product embeddings.

🧠 Production implication: you need a clear contract for “live products”:

- what counts as live (campaign active + catalog item in stock),
- how deletions are represented (tombstones),
- how to avoid serving removed products during propagation delay.

## 5.5 Embedding versioning (critical correctness detail)

**📄** The post calls out version alignment: user embedding and product embedding index must match.

🧠 Why this is non-negotiable:

- If you deploy a new user tower and old product tower, the two embeddings may not be comparable → ANN returns garbage neighbors.

🧠 Common mitigation patterns (general, not stated):

- include `model_version` in both embeddings,
- build separate indexes per version,
- canary new versions and dual-query for a subset of traffic,
- hard-fail or fall back to non-ANN selectors on version mismatch.

## 6. Scaling & performance math

### 6.1 Why you need retrieval at all (order-of-magnitude)

💭 Suppose:

- total products \(P = 200{,}000{,}000\)
- embedding dimension \(d=128\)
- scoring is a dot product (\(128\) mul-adds)

Exact brute force per request costs \(O(P\cdot d)\) ≈ 25.6 billion mul-adds per request—before ranking models, business rules, or auctions. That’s impossible at ad-serving latencies.

Candidate generation turns this into:

- compute \(u\) once,
- ANN probes a small fraction of vectors and returns top \(K\) (e.g., 200–2000),
- ranking operates on \(K\), not \(P\).

### 6.2 Memory sizing for product embeddings

💭 If you store float32 embeddings:

- per vector: \(d \cdot 4\) bytes = \(128 \cdot 4 = 512\) bytes
- for \(P=200M\): ~102.4 GB just for raw vectors (not counting index overhead)

This motivates:

- indexing only **live** products (subset),
- compression (PQ) or lower precision (float16/int8),
- sharding indexes by campaign/category,
- careful index choice (FAISS).

All numbers above are hypothetical for intuition; Reddit’s real counts are not published in the post.

## 7. Design decisions & alternatives

| Decision | Why it works | Alternatives | Tradeoffs |
| --- | --- | --- | --- |
| **Multiple selectors** (📄) | Complementary coverage; cold-start safety | Single unified model | Higher risk; harder to debug failures |
| **Sidecar ANN index** (📄) | Local low-latency retrieval | Central ANN service | Adds network jitter, larger blast radius |
| **Async product embeddings + Kafka** (📄) | Decouples ingestion from serving | Build index directly from DB | Tighter coupling; slower updates |
| **Daily retrain on Ray** (📄) | Frequent refresh of user/product towers | Continuous training | Much more ops complexity |

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
| --- | --- | --- | --- | --- |
| **Embedding version mismatch** | Explicit version checks (📄 requirement) | Wrong candidates → revenue/ROAS hit | Fall back to rule/context selectors | Versioned indexes; staged rollouts |
| **Sidecar index stale** | Lag from Kafka offsets; “index age” metric | Reduced freshness; serving removed items | Force rebuild; slow traffic | Incremental updates + periodic full rebuild |
| **Kafka ingestion gaps** | Missing offsets; consumer errors | Missing products in index | Replay topic; backfill | Idempotent consumers; at-least-once tolerant updates |
| **ANN recall/latency regression** | Online eval dashboards | CTR/CVR drop or p99 spike | Tune `nprobe`/HNSW params | Offline benchmarks; canary index params |
| **Cold start (new user/new product)** | Coverage metrics | No relevant candidates | Use rule-based fallbacks (📄) | Exploration + cold-start models |

## 9. Critical evaluation

- **Strength (📄):** The architecture acknowledges the “retrieval vs ranking” split and builds retrieval as a first-class system with freshness and locality.
- **Strength (🧠):** Sidecar pattern is excellent for tail latency.
- **Risk (🧠):** Operating ANN indexes is a tuning-heavy discipline; changes can silently reduce recall or increase memory.
- **Open gap (📄):** The post doesn’t detail online evaluation methodology; in practice you need A/B tests and counterfactual logging to validate candidate changes.

## 10. Interview angle (Staff / Principal)

### How to present this design in an interview

- Start from the impossibility result: “can’t score hundreds of millions of items at request time.”
- Describe the funnel: retrieval → light rank → auction.
- Explain “portfolio selectors” and why each exists.
- Dive into the online behavioral selector:
  - two-tower embeddings,
  - sidecar ANN via FAISS,
  - async product embedding pipeline + Kafka,
  - embedding versioning.
- Finish with ops: freshness, fallbacks, and evaluation.

### Follow-up questions with model answers

1. **Why a sidecar instead of a separate ANN microservice?**  
   🧠 Latency and reliability. Sidecar avoids a network hop per request and isolates failures to a pod/shard; a central service can become a p99 bottleneck and large blast radius.

2. **How do you handle embedding versioning safely?**  
   🧠 Include versions in embeddings, build indexes per version, canary new models with dual retrieval, and fall back if versions don’t match.

3. **How do you pick a FAISS index?**  
   🧠 Start with constraints (RAM, latency), then benchmark candidates (Flat vs HNSW vs IVF/PQ). Tune parameters on the recall/latency frontier (FAISS wiki is a good starting point).

## 11. Key insights & reusable patterns

- **Retrieval is a system, not a model.** It needs ingestion, freshness, versioning, and observability.
- **Multiple weak retrievers > one fragile retriever.**
- **Colocation wins p99.** Sidecars are underrated for high-QPS latency-sensitive retrieval.

## 12. Common misconceptions

- **“ANN means inaccurate, so it’s bad.”** You tune for a recall/latency point that is good enough; ranking then corrects within the retrieved set.
- **“Just increase K.”** Larger candidate sets increase ranking cost and can hurt p99; you need end-to-end optimization.

## 13. Revision cheat sheet

- **Inputs:** user context + catalog/campaign live products.
- **Outputs:** manageable candidate set for ranking/auction.
- **Online path:** user embedding → local FAISS ANN search → union selectors → light rank.
- **Offline/async path:** live products → product embeddings → Kafka → sidecar refresh.

## 14. Self-test questions

1. What is the main job of candidate generation in DPA?  
<details><summary>Answer</summary>Reduce a huge catalog (hundreds of millions of products) to a manageable set of plausible products under strict latency, so ranking can run deeper models only on that small set.</details>

2. Why is embedding versioning critical?  
<details><summary>Answer</summary>User and product embeddings must be in the same learned space; mixing versions can make similarity meaningless, producing bad candidates.</details>

3. What does the sidecar buy you?  
<details><summary>Answer</summary>Local, low-jitter ANN queries without a network hop; better p99 latency and reduced dependency blast radius.</details>

## References

- 📄 Reddit Engineering: [Product Candidate Generation for Reddit Dynamic Product Ads](https://www.reddit.com/r/RedditEng/comments/1gug4x9/product_candidate_generation_for_reddit_dynamic/)
- 📄 FAISS: [Guidelines to choose an index](https://github.com/facebookresearch/faiss/wiki/Guidelines-to-choose-an-index/)
- 📄 Reddit Engineering: [Evolving Reddit’s ML Model Deployment and Serving Architecture (Gazette)](https://www.reddit.com/r/RedditEng/comments/q14tsw/evolving_reddits_ml_model_deployment_and_serving/)
- 🧠 Retrieval training discussion: [Two Towers, One Index](https://sugeerth.github.io/blog/two-tower-retrieval/)

