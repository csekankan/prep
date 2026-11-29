# Scaling the Instagram Explore Recommendations System — Explained

> **Source:** [Scaling the Instagram Explore recommendations system](https://engineering.fb.com/2023/08/09/ml-applications/scaling-instagram-explore-recommendations-system/) · Engineering at Meta · Aug 9, 2023  
> **Related sources used:**  
> - [Word2Vec: Efficient Estimation of Word Representations in Vector Space](https://arxiv.org/abs/1301.3781)  
> - [Distilling the Knowledge in a Neural Network](https://arxiv.org/abs/1503.02531)  
> **Access notes:** Source was fully accessible via WebFetch. Several diagrams are images; I describe the structure and flows in text and Mermaid.  
> **Reading time:** ~55–80 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

**Who and what.** Meta’s Instagram engineering team explains how they scale **Explore**, one of Instagram’s largest recommendation surfaces. They say **hundreds of millions** of people visit Explore daily, and Explore must recommend interesting content in real time from **billions** of possible items.

**The core problem.** If compute were free, they could score every piece of content with one big model. In reality, latency and compute budgets force a design where:
- you can’t evaluate a heavy model on billions of candidates,
- you must keep recommendations fresh (trends change quickly),
- you must enforce integrity/safety and business constraints.

**Their solution at a glance: a multi-stage funnel.** Explore uses a cascade that narrows the candidate set stage by stage:
1. **Retrieval**: many “sources” each fetch **hundreds** of candidates from a pool of billions.
2. **First-stage ranking**: a lightweight model scores a few thousand candidates and keeps the best few thousand.
3. **Second-stage ranking**: a heavier model scores only the **100 best candidates** from first-stage.
4. **Final reranking**: apply integrity filtering/downranking and diversity/business rules to produce the final Explore slate.

**Retrieval: multiple sources, mixed together.** They emphasize that retrieval is not a single method:
- A retrieval **source** is any candidate generator with its own objective.
- Sources can be **heuristic** (like “locally popular” media) or **ML-based**.
- Sources can be **real-time** or **pre-generated** offline.
- They combine sources with tunable weights, then pass the union to ranking.
- They point out that pre-generated sources can be computed offline during off-peak hours, which helps scalability.

**Why Two-Tower models show up repeatedly.** They highlight Two-Tower neural networks as a scaling enabler:
- The **user tower** produces a user embedding online from the freshest user features.
- The **item tower** produces item embeddings offline (they mention daily generation in the context of cacheability).
- Because embeddings are cacheable, you can store item embeddings in an **ANN** service (they mention **FAISS** and **HNSW**) and retrieve similar items without scanning every item.
- They also highlight a key limitation: if you include rich **user–item interaction features** in the model, you break cacheability (you can’t precompute item embeddings independent of the user).

**Ranking: two stages because load is high.** They describe ranking as multiple stages that reduce candidates from a few thousand down to a few hundred shown to the user. Concretely:
1. **First-stage ranker (lightweight):** less precise but cheap; recalls thousands.
2. **Second-stage ranker (heavy):** more precise and compute-intensive; runs only on the top **100** candidates from the first stage.

**Why neural networks and why “every hour.”** They say they prefer neural networks partly because Explore needs to adapt quickly to changing user trends. They describe “continual online training,” meaning they can **fine-tune models every hour** as soon as new data arrives. They also note many important features are **categorical**, and NNs handle that naturally by learning embeddings.

**First-stage ranking: distill the second-stage’s choices.** A key twist they share is that first-stage ranking is trained to align with the heavy model:
- They define a label called **`PSelect`**: whether an item would be in the **top-\(K\)** results chosen by the heavy second-stage model.
- They train the first-stage Two-Tower model to predict `PSelect`, which they describe as a form of **distillation** (teach a cheaper model to mimic the heavy one’s selections).

**Second-stage ranking: MTML with richer features.** They describe the heavy model as an **MTML (multi-task multi-label)** neural network that predicts probabilities for multiple engagement events (click, like, “see less,” etc.). Because it runs on a small candidate set, it can afford richer (including interaction) features.

**Handling peak load: precompute for some users.** They note that running a very heavy MTML model for everyone during peak hours can be difficult. Their mitigation is to **precompute recommendations for some users during off-peak hours**, which helps keep Explore recommendations available during peaks (at the cost of some freshness).

**Value model: turning many probabilities into one score.** They describe a **value model (VM)** that combines multiple predicted event probabilities into a single expected-value score using weights, for example:
- \(EV = W_\text{click}\cdot P(click) + W_\text{like}\cdot P(like) - W_\text{see\_less}\cdot P(see\_less) + \dots\)

**Parameter tuning: BO vs offline.** They say there are “literally **hundreds**” of tunable parameters (VM weights, number of items per source, how many items to rank, etc.). They describe two tuning approaches:
- **Bayesian optimization (BO)**: online tuning where you specify parameters, a goal metric, and regression thresholds; BO explores configurations. Downside: it can take a long time to converge — sometimes **more than a month**.
- **Offline tuning**: faster iteration (they say **hours instead of weeks**) but requires offline metrics to correlate strongly with online outcomes; BO techniques can help offline efficiency too.

**Their overall lesson.** The post’s central message is that scaling recommendations is mostly about system design: caching and precomputation, careful funnel stage boundaries, and disciplined tuning/constraint enforcement — not just “a better model.”

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| **Instagram Explore** | A major Instagram surface where users discover new content; the system being scaled in the blog. |
| **Recommendation surface** | A UI place (like Explore) where a recommender system chooses content to show users. |
| **Recommender system** | A system that selects and orders items (posts/media) predicted to be relevant/engaging for a user. |
| **Multi-stage funnel / cascade** | A sequence of retrieval/ranking stages that progressively narrows candidates to fit compute/latency limits. |
| **Retrieval** | The first stage that cheaply fetches candidate items from a huge pool (billions) with high recall. |
| **Candidate** | A potential piece of content that might be recommended; candidates are narrowed at each stage. |
| **Retrieval source (“source”)** | A distinct candidate generator (heuristic or ML, real-time or offline) that returns hundreds of items. |
| **Heuristic source** | A rule-based source (e.g., “locally popular media”) that doesn’t require heavy ML inference. |
| **Pre-generated source** | A source whose candidates are computed offline (often off-peak) and served from storage later. |
| **Off-peak hours** | Lower-traffic periods used to run heavy computations like pre-generation or precomputed recs. |
| **Mixing weights** | Tunable weights controlling how many candidates each source contributes to the combined pool. |
| **Ranking** | Scoring and ordering retrieved items so the best ones are shown to the user. |
| **First-stage ranker** | A lightweight ranking model that can score thousands of candidates cheaply. |
| **Second-stage ranker** | A heavy model that scores only a small candidate set (here, the top 100) for higher precision. |
| **Top-\(K\)** | The best \(K\) items by model score; used for defining `PSelect` and for passing candidates between stages. |
| **Two-Tower model** | A model with separate user and item neural networks that output embeddings used for similarity search/scoring. |
| **User tower** | The part of Two-Tower that produces a user embedding from user/context features (computed online). |
| **Item tower** | The part of Two-Tower that produces an item embedding from item features (often computed offline). |
| **Embedding** | A learned numeric vector representation of a user or item; closeness implies relevance. |
| **ID embeddings / Word2Vec-style embeddings** | The idea (referenced via Word2Vec) that IDs can be mapped to vectors learned from co-occurrence/engagement data. |
| **Word2Vec** | A classic embedding method referenced as background for learning representations; extended by Two-Tower with richer features. |
| **Cacheability** | Whether model outputs can be reused (cached) across requests; central to Two-Tower scaling. |
| **ANN (approximate nearest neighbors)** | Fast “good enough” similarity search that avoids scanning all items to find nearest embeddings. |
| **ANN service** | A serving system that stores item embeddings and answers nearest-neighbor queries for a given user embedding. |
| **FAISS** | An ANN library mentioned as an example backend for approximate nearest-neighbor search. |
| **HNSW** | An ANN index type mentioned as an example; a graph-based approach for fast approximate search. |
| **User–item interaction features** | Features describing the specific (user, item) pair; powerful but break embedding cacheability. |
| **Continual online training** | Updating/fine-tuning models frequently using fresh data; used to adapt quickly to trends. |
| **Fine-tuning every hour** | The cadence stated in the blog for updating ranking models when new data arrives. |
| **Categorical feature** | A non-numeric feature like an ID/category; NNs handle these by learning embeddings. |
| **Distillation** | Training a smaller/faster model to mimic a larger/heavier model’s outputs or decisions. |
| **`PSelect`** | A label defined in the blog: whether an item would be chosen into the top-\(K\) set by the heavy second-stage model. |
| **MTML (multi-task multi-label)** | A model that predicts multiple event probabilities at once (click, like, “see less,” etc.). |
| **Engagement events** | User actions (click, like, etc.) the model predicts and optimizes for. |
| **Negative signal (“see less”)** | A user action indicating dissatisfaction; used as a penalty term in scoring. |
| **Precomputed recommendations** | Recommendations computed ahead of time for some users to handle peak-hour compute constraints. |
| **Peak load / peak hours** | High-traffic periods where compute/latency constraints are most stressed. |
| **Value model (VM)** | A weighted formula combining multiple predicted event probabilities into one score for ordering items. |
| **VM weights (\(W\_*\))** | Tunable coefficients determining tradeoffs between objectives (clicks vs likes vs negative signals, etc.). |
| **Integrity filtering / integrity** | Filtering/downranking rules to reduce harmful/low-quality content regardless of engagement score. |
| **Diversity rules** | Constraints ensuring the slate isn’t monotonous (e.g., avoiding many consecutive posts from one author). |
| **Business rules** | Non-ML constraints applied in final reranking (product decisions, policy constraints). |
| **Parameter tuning** | The process of adjusting many system knobs (source weights, candidate counts, VM weights, etc.). |
| **Bayesian optimization (BO)** | An online or offline technique for searching parameter settings using an adaptive strategy. |
| **Goal metric** | The primary metric BO tries to optimize (e.g., engagement, satisfaction proxy). |
| **Regression thresholds** | Guardrails specifying unacceptable drops in secondary metrics during tuning. |
| **Convergence (BO)** | The point when BO stops finding better configs; the blog notes this can take more than a month. |
| **Offline tuning** | Parameter tuning using offline evaluation to iterate faster (hours vs weeks) when offline metrics correlate. |
| **Offline/online metric correlation** | The requirement that offline evaluation predicts online outcomes well enough to be trusted. |
| **DSL (domain-specific language)** | A task-specific internal “language”/abstraction mentioned as part of scaling ranking systems at Meta. |

## TL;DR (5 bullets max)

- **📄 Explore uses a multi-stage funnel**: **retrieval → first-stage ranking → second-stage ranking → final reranking**, narrowing from thousands of candidates down to the final slate.
- **📄 Retrieval is multi-source** (heuristics + ML, real-time + pre-generated) and uses **Two-Tower neural networks** so user/item embeddings can be cached and searched with ANN.
- **📄 The first-stage ranker is a Two-Tower model trained by distillation** to predict whether an item will be selected into the top-\(K\) set by the heavier second-stage model (`PSelect`).
- **📄 The second-stage ranker is a heavier MTML network** that can use powerful user–item interaction features; Meta also **precomputes recommendations off-peak** for some users to handle peak load.
- **📄 Final reranking** applies **integrity filters** and **diversity/business rules**, and overall system behavior is tuned via **value-model weights** and broader parameter tuning (BO + offline).

## 1. Prerequisites — concepts you need first

- **Multi-stage ranking funnel**
  - **🧠 Engineering knowledge:** A cascade of models/stages where early stages are cheap and wide (high recall), later stages are expensive and narrow (high precision).
- **Two-tower model**
  - **📄 From the source:** Two separate NNs (user tower + item tower) output embeddings; similarity predicts engagement; embeddings are cacheable and can be used for retrieval and ranking.
- **Embedding similarity**
  - **🧠 Engineering knowledge:** Commonly dot product \(u^\top v\) or cosine similarity (dot product on normalized vectors).
- **ANN (approximate nearest neighbors)**
  - **📄 From the source:** Use an ANN service (e.g., FAISS, HNSW) so you don’t scan all items.
- **MTML (multi-task multi-label)**
  - **📄 From the source:** A heavier NN that predicts probabilities of multiple engagement events (click, like, etc.).
- **Distillation**
  - **📄 From the related source:** Distillation trains a smaller “student” to match outputs of a larger “teacher” (Hinton et al.).

## 2. The problem

### Context and requirements

- **📄 From the source:** Hundreds of millions of people visit Explore daily; Explore must recommend relevant content in real time out of **billions** of options.
- **📄 From the source:** Goal: show “most interesting and relevant” content while meeting latency/compute constraints.

### Why a single heavy model doesn’t work

- **📄 From the source:** With infinite compute we could rank all content; in reality we need a funnel (thousands → hundreds).
- **🧠 Engineering knowledge:** “Rank everything” fails due to:
  - **compute**: heavy models per item × billions is impossible
  - **latency**: Explore needs near-interactive response
  - **freshness**: models must react to trend changes quickly
  - **integrity**: must filter harmful content while keeping relevance

### Why caching / precomputation becomes a leitmotif

- **📄 From the source:** The post emphasizes caching and pre-computation so heavier models can be used at each stage and heuristics reduced.
- **🧠 Engineering knowledge:** Cacheability determines whether you can:
  - precompute item embeddings daily
  - compute user embeddings on the fly
  - reuse embeddings across stages (retrieval + 1st-stage ranking)

## 3. The solution at a glance

### One high-level diagram

```mermaid
flowchart TB
  U["User opens Explore"] --> R0["Retrieval\n(multi-source)"]
  R0 --> R1["First-stage ranking\n(Two-Tower, distilled PSelect)"]
  R1 --> R2["Second-stage ranking\n(heavy MTML + interaction features)"]
  R2 --> R3["Final reranking\n(integrity + diversity + business rules)"]
  R3 --> Out["Final Explore slate"]

  subgraph Cache["Caching / precompute hooks"]
    IE["Offline item embeddings (daily)\n→ ANN index"]
    PR["Off-peak precomputed recs\n(for some users)"]
  end
  IE --> R0
  PR --> R2
```

### One-paragraph explanation

- **📄 From the source:** Explore ranks content via a multi-stage funnel. Retrieval uses multiple candidate sources (heuristics and ML, real-time and offline) and heavily relies on cacheable Two-Tower embeddings + ANN to fetch candidates. First-stage ranking uses a Two-Tower model trained by distillation to approximate the heavier second-stage selection (`PSelect`). Second-stage ranking uses a heavy MTML model with interaction features to predict engagement probabilities, which are combined via a weighted “value model.” Final reranking enforces integrity constraints and diversity/business rules. The system is tuned through many parameters using Bayesian optimization and offline tuning.

## 4. How it works — step by step

### Running example (we trace through the funnel)

User \(u\) recently:

- liked several “street food” videos
- saved a “quick ramen recipe”
- clicked “See less” on a few “gym supplement ads”

Now they open Explore. The system should retrieve diverse food + cooking content, avoid stuff they’ve disliked, and do it quickly.

### Step-by-step flow

1. **Retrieve candidates from multiple sources**
   - **📄 From the source:** Retrieval uses multiple “sources” (heuristics + ML; real-time + pre-generated) that each select hundreds of items from billions; sources are mixed with tunable weights.
2. **(Key technique) Use Two-Tower retrieval with ANN**
   - **📄 From the source:** User tower produces a user embedding online using freshest user features; item tower produces item embeddings offline daily; ANN finds nearest items to user embedding.
3. **Rank with a first-stage model to keep thousands**
   - **📄 From the source:** First-stage ranker is lightweight and recalls thousands; they use Two-Tower again because it’s cacheable.
4. **Rank with a heavy second-stage MTML model to keep ~100**
   - **📄 From the source:** Second-stage ranker predicts probabilities for multiple engagement events (click, like, see less, etc.) via MTML, and operates on the top 100 candidates from first-stage.
   - **📄 From the source:** They continually fine-tune models every hour as soon as new data arrives.
   - **📄 From the source:** They precompute recommendations for some users off-peak to handle peak-hour compute constraints.
5. **Compute a single “value model” score**
   - **📄 From the source:** Combine probabilities into an expected value score:
     - \(EV = W_\text{click}\cdot P(click) + W_\text{like}\cdot P(like) - W_\text{see\_less}\cdot P(see\_less) + \dots\)
6. **Final reranking**
   - **📄 From the source:** Apply integrity-related filtering/downranking and diversity/business rules (e.g., avoid consecutive posts from the same author).

### Sequence diagram (simplified)

```mermaid
sequenceDiagram
  participant UI as Explore UI
  participant Or as Explore orchestrator
  participant Src as Candidate sources
  participant ANN as ANN service
  participant R1 as First-stage Two-Tower
  participant R2 as Second-stage MTML
  participant RR as Final reranker

  UI->>Or: Open Explore
  par Retrieval from sources
    Or->>Src: Fetch heuristic + ML candidates
    Or->>ANN: kNN(user_embedding) from item embeddings
  end
  Src-->>Or: Candidates (hundreds each)
  ANN-->>Or: Candidates (hundreds)
  Or->>R1: Score thousands (cacheable)
  R1-->>Or: Top-N (thousands)
  Or->>R2: Score top 100 (heavy MTML)
  R2-->>Or: Per-item probabilities
  Or->>RR: Apply integrity + diversity rules
  RR-->>UI: Final Explore slate
```

## 5. Deep dive — internals

## 5.1 Retrieval sources: why “multiple sources” matters

- **📄 From the source:** Retrieval typically has multiple sources; sources can be heuristic (trending) or ML; sources can be real-time or pre-generated offline; sources are mixed with tunable weights.

**🧠 Engineering knowledge: what a “source” really is**

- A source is a *candidate generator with its own objective*.
- Examples (not all listed in the source; general pattern):
  - “trending in your locale” source (exploration)
  - “similar to your recent likes” source (exploitation)
  - “fresh content” source (freshness)
  - “creator diversity” source (business/integrity)

**Why mixing sources is scalable**

- **🧠 Engineering knowledge:** Each source returns only hundreds of candidates; you can parallelize sources and bound cost.

## 5.2 Two-Tower retrieval: why it scales

- **📄 From the source:** Two Towers extends Word2Vec-style ID embeddings by enabling arbitrary user/item features and learning from multiple tasks for multi-objective retrieval.
- **📄 From the source:** Item tower embeddings can be generated offline daily; user tower embeddings are generated online from freshest user-side features.
- **📄 From the source:** ANN (FAISS/HNSW etc.) avoids scanning all items.
- **📄 From the source:** Two-Tower can’t use user–item interaction features, otherwise embeddings stop being cacheable.

### Worked example: dot product retrieval with a tiny embedding

- **💭 Assumption / hypothetical:** 3D embeddings for intuition.
  - User embedding (street-food interest): \(u = (0.9, 0.1, 0.3)\)
  - Item A (ramen recipe): \(v_A = (0.8, 0.1, 0.4)\)
  - Item B (gym supplement ad): \(v_B = (0.1, 0.8, 0.2)\)
  - Item C (tacos street vendor): \(v_C = (0.85, 0.05, 0.35)\)
- Dot products:
  - \(u\cdot v_A = 0.9\cdot0.8 + 0.1\cdot0.1 + 0.3\cdot0.4 = 0.72 + 0.01 + 0.12 = 0.85\)
  - \(u\cdot v_B = 0.09 + 0.08 + 0.06 = 0.23\)
  - \(u\cdot v_C = 0.765 + 0.005 + 0.105 = 0.875\)
- Retrieval keeps C and A; B is far.

### What training looks like (conceptually)

- **📄 From the source:** Learning objective predicts engagement events as similarity between user and item embeddings.
- **🧠 Engineering knowledge:** This is often implemented as:
  - positives: (user, item) pairs with engagements
  - negatives: sampled non-engaged items
  - loss: softmax / logistic over dot products.

## 5.3 First-stage ranking: “distill PSelect” into a cacheable Two-Tower

- **📄 From the source:** First-stage ranker uses Two-Tower; objective differs from retrieval.
- **📄 From the source:** They train first-stage to predict:
  - `PSelect = {media in top K results ranked by the second stage}`
- **📄 From the source:** They view it as distilling knowledge from heavy second-stage into a lightweight first-stage model.

**🧠 Engineering knowledge: why distillation here is clever**

- The second-stage MTML can use expensive interaction features; the first-stage cannot (must be cacheable).
- Distillation turns “what the heavy model would choose” into a label the fast model can learn to approximate.
- This reduces total heavy-model evaluations while preserving quality.

**Related reference**

- **📄 From the related source:** Distillation can transfer knowledge by training a student to match teacher outputs (Hinton et al.).

## 5.4 Second-stage ranking: MTML with interaction features

- **📄 From the source:** Second-stage ranker predicts probabilities of engagement events (click, like, etc.) using an MTML neural network; it can consume user–item interaction features.
- **📄 From the source:** It runs on the 100 best candidates from first-stage.
- **📄 From the source:** Continual online training: fine-tune models every hour as soon as new data is available.

**🧠 Engineering knowledge: why MTML helps**

- Shared representation learns correlations between tasks (clicks correlate with likes, but not always).
- You can explicitly trade off “positive” engagements vs “negative” signals (see less, reports).

## 5.5 Precomputation for peak load: what it buys you

- **📄 From the source:** Applying heavy MTML during peak hours can be tricky; they precompute recommendations for some users off-peak, improving availability.
- **🧠 Engineering knowledge:** This is basically:
  - compute-shifting (use spare capacity overnight),
  - plus a reliability hedge (if online MTML is overloaded, you still have something).
- **Tradeoff:** precomputed results are less fresh; you need blending with real-time retrieval/ranking.

## 5.6 Value model (VM): collapsing many probabilities into one ordering score

- **📄 From the source:** Expected value formula:
  - \(EV = W_\text{click} \cdot P(click) + W_\text{like}\cdot P(like) - W_\text{see\_less}\cdot P(see\_less) + \dots\)
- **🧠 Engineering knowledge:** VM weights are a product decision as much as an ML decision:
  - “optimize clicks” can harm satisfaction and integrity
  - “optimize likes” may bias toward certain content types
  - negative-signal penalties are necessary to avoid regret.

## 5.7 Final reranking: integrity and diversity are not optional

- **📄 From the source:** Final reranking can filter/downrank based on integrity; and apply diversity/business rules (e.g., avoid same authors in a sequence).
- **🧠 Engineering knowledge:** If integrity is only applied after ranking, you risk:
  - wasting compute scoring items you will discard,
  - and destabilizing the slate when many top items get filtered late (you need backfill logic).

## 6. Scaling & performance math

The Meta post doesn’t provide exact candidate counts or latencies, but it does provide the structure needed to reason about cost.

### Why “billions → thousands → hundreds” matters

- **📄 From the source:** Retrieval selects hundreds per source from billions; ranking reduces thousands → hundreds; second stage operates on 100 candidates.

**💭 Assumption / hypothetical back-of-envelope**

- Suppose:
  - 10 retrieval sources × 300 candidates/source ⇒ 3,000 candidates
  - first-stage ranks 3,000
  - second-stage ranks 100
- If MTML inference cost is 50× the Two-Tower cost (illustrative), then:
  - scoring 3,000 with MTML is 30× more MTML work than scoring 100
  - which is why the funnel is essential.

### Cacheability constraint: why interaction features can’t be in retrieval

- **📄 From the source:** Two-Tower retrieval can’t consume user–item interaction features or it loses cacheability.
- **🧠 Engineering knowledge:** If a model consumes (user,item) interaction features:
  - you can’t precompute item embeddings independent of user,
  - and you can’t do ANN over item vectors,
  - so retrieval becomes “score everything,” which doesn’t scale.

## 7. Design decisions & alternatives

### Two-Tower vs single-tower rank-all

- **Two-Tower**
  - **Pros:** cacheable embeddings; ANN retrieval; cheap online compute
  - **Cons:** can’t use interaction features; may be less expressive
- **Single-tower (feature-crossing) model**
  - **Pros:** best accuracy; uses interactions
  - **Cons:** expensive; only works on small candidate sets (late-stage ranking)

### Parameter tuning: online BO vs offline tuning

- **📄 From the source:** Two tuning approaches:
  - Bayesian optimization (online): slow convergence (can take >1 month) but direct
  - Offline tuning: faster (hours) but needs strong correlation between offline and online metrics

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| **ANN service degraded** | retrieval latency/timeout; recall monitors | fewer candidates; quality drop | fallback sources; reduce k | multi-replica ANN; index warmups |
| **Feature freshness failures** | feature lag metrics | user embedding stale; irrelevant feed | use cached older features; degrade gracefully | streaming pipelines + alerts |
| **Hourly continual training regression** | canary online metrics; offline eval | sudden quality drop | rollback model; freeze updates | shadow eval + guardrails |
| **Precompute staleness** | freshness metrics | user sees outdated interests | blend with real-time sources | TTLs; mix weights dynamic |
| **Integrity filter mismatch** | integrity incident metrics | harmful content exposure | emergency rules | multi-layer integrity defenses |
| **Feedback loops** | diversity collapse metrics; creator concentration | homogenization | exploration injection | counterfactual eval; caps |

## 9. Critical evaluation

### Strengths

- **📄 From the source:** Clear funnel separation and caching-first design allow heavier models overall.
- **🧠 Engineering knowledge:** Distilling `PSelect` is a strong way to align early stages with late-stage objectives.

### Risks / hidden assumptions

- **🧠 Engineering knowledge:** Distillation assumes the teacher is stable and “correct”:
  - if the second-stage model encodes biases, the first-stage will learn them too.
- **💭 Assumption / hypothetical:** The post doesn’t discuss how they handle debiasing (position bias, feedback loops); it’s a common recommender challenge.

## 10. Interview angle (Staff / Principal)

### How to present this system

- Start with the constraint: billions of items + latency → must use a funnel.
- Explain retrieval sources + Two-Tower cacheability + ANN.
- Explain why first-stage ranking is also Two-Tower (cacheable) but trained on `PSelect` (distillation).
- Explain MTML second stage + value model weights.
- Finish with integrity + diversity reranking and parameter tuning strategy (BO vs offline).

### Follow-up questions with model answers

1. **Why can’t the retrieval model use user–item interaction features?**  
   - **📄 From the source:** It would lose cacheability (can’t precompute embeddings).  
   - **🧠 Engineering knowledge:** And then you can’t do ANN; compute explodes.
2. **What does distilling `PSelect` buy you?**  
   - **📄 From the source:** It approximates heavy second-stage selection.  
   - **🧠 Engineering knowledge:** It aligns the early stage with the actual objective of later ranking while keeping inference cheap.
3. **How do you tune VM weights safely?**  
   - **📄 From the source:** Use BO and offline tuning.  
   - **🧠 Engineering knowledge:** Add regression constraints, run canaries, and measure multi-metric tradeoffs (satisfaction, integrity, long-term retention).

### Common mistakes

- Optimizing only one metric (clicks) without negative signals and integrity.
- Treating retrieval as “just ANN” instead of a multi-source product decision.
- Ignoring cacheability constraints and accidentally building a non-scalable model.

## 11. Key insights & reusable patterns

- **Cacheability is an architectural constraint**: it shapes which features can be used at which stage.
- **Distill late-stage choices into early stages** to reduce compute while preserving alignment.
- **Multi-source retrieval** is how you balance exploration vs exploitation at scale.
- **Value models** make product goals explicit; tuning is part ML, part policy.

## 12. Common misconceptions

- “Two-Tower retrieval is only for retrieval, not ranking.”  
  - **📄 From the source:** Explore uses Two-Tower again for first-stage ranking because cacheability is valuable there too.
- “Final reranking is just a minor tweak.”  
  - **🧠 Engineering knowledge:** It’s essential for integrity and diversity; without it, the top-ranked slate can be unsafe or repetitive.

## 13. Revision cheat sheet

- **Funnel:** retrieval → first-stage → second-stage → final rerank.
- **Two-Tower:** cacheable user/item embeddings; ANN retrieval.
- **`PSelect`:** label for distilling first-stage ranker from second-stage choices.
- **MTML:** heavy model with interaction features; predicts multiple engagement probabilities.
- **VM:** \(EV = \sum w_i \cdot P(event_i)\) (with negative signals subtracted).
- **Tuning:** online BO (slow) vs offline tuning (fast, needs correlation).

## 14. Self-test questions

1. Why does Explore use multiple retrieval sources instead of only one Two-Tower ANN source?  
<details><summary>Answer</summary>
Because different sources capture different objectives (freshness, trends, long-term interests, exploration). Mixing sources with tunable weights improves coverage and lets the system adapt across user types and intent.
</details>

2. What is `PSelect` and why is it a useful label for first-stage ranking?  
<details><summary>Answer</summary>
`PSelect` indicates whether an item would land in the top-K results of the heavy second-stage model. Training the first-stage to predict it distills second-stage behavior into a cheaper model, improving alignment and reducing compute.
</details>

3. Why do VM weights matter, and why is tuning them hard?  
<details><summary>Answer</summary>
VM weights encode product tradeoffs (e.g., clicks vs likes vs see-less). Tuning is hard because effects are multi-metric and can be low-sensitivity; online BO is slow, while offline tuning requires strong offline↔online correlation.
</details>

## References

- Meta Engineering. [Scaling the Instagram Explore recommendations system](https://engineering.fb.com/2023/08/09/ml-applications/scaling-instagram-explore-recommendations-system/). Aug 9, 2023.  
- Mikolov et al. [Efficient Estimation of Word Representations in Vector Space (Word2Vec)](https://arxiv.org/abs/1301.3781). 2013.  
- Hinton et al. [Distilling the Knowledge in a Neural Network](https://arxiv.org/abs/1503.02531). 2015.

