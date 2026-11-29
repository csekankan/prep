# How Zomato clusters “unique addresses” with embeddings — Explained

> **Source:** [How we use embeddings to identify and cluster unique addresses](https://www.zomato.com/blog/unique-addresses/) · Zomato Data Science Team · July 8, 2022  
> **Related sources used:**  
> - [Attention Is All You Need (Vaswani et al., 2017)](https://arxiv.org/abs/1706.03762)  
> - [BERT (Devlin et al., 2018)](https://arxiv.org/abs/1810.04805)  
> - [Sentence-BERT (Reimers & Gurevych, 2019)](https://arxiv.org/abs/1908.10084)  
> - [DBSCAN (Ester et al., 1996)](https://cdn.aaai.org/KDD/1996/KDD96-037.pdf)  
> - [Simpson diversity / concentration (Simpson, 1949)](https://doi.org/10.1038/163688a0)  
> **Access notes:** The Zomato post was fully accessible via WebFetch.  
> **Reading time:** ~35 min · **Level:** Beginner → Advanced

## TL;DR (5 bullets max)

- **📄 Zomato’s goal is to detect “same drop location” from messy address strings**, so they can improve ETA/serviceability and address reliability.
- **📄 Word embeddings alone weren’t enough**; they needed **sequence-aware sentence embeddings**, so they used **SBERT** on address strings.
- **📄 They cluster SBERT embeddings using DBSCAN**, which naturally supports “clusters + noise” (useful for gibberish/fraud).
- **📄 They use Simpson diversity index** to group addresses into **private/public/fraudulent** buckets based on diversity.
- **🧠 Key production challenge is scaling clustering**: naive all-pairs similarity is \(O(N^2)\), so real systems use blocking/ANN + incremental updates.

## 1. Prerequisites — concepts you need first

- **Sentence embedding**: a fixed-length vector representing the meaning of a whole string (address) so “similar addresses” have high cosine similarity.
- **Transformer**: a neural architecture built around attention (Vaswani et al., 2017).
- **BERT**: a Transformer encoder pretrained on text, producing contextual token vectors (Devlin et al., 2018).
- **SBERT**: a modification/fine-tuning approach that makes BERT produce usable *sentence* vectors efficiently (Reimers & Gurevych, 2019).
- **Siamese network**: tied-weight twin networks trained so similar inputs produce nearby vectors (SBERT uses this idea).
- **DBSCAN**: a density-based clustering algorithm that groups points with enough neighbors in an \(\varepsilon\) radius, and labels outliers as noise (Ester et al., 1996).
- **Simpson diversity index**: a measure of how diverse a set is; in one form \(D = 1 - \sum_i p_i^2\), which is the probability two random draws are from different categories (Simpson, 1949).

## 2. The problem

- **📄 From the source:** Correct drop location affects ETA, serviceability, and more.
- **📄 From the source:** Two strings can look different but refer to the same physical place, e.g.:
  - “A-4, XYZ Apartments”
  - “A/4, First Floor, XYZ Apartments”
- **📄 From the source:** Word order/permutations and small syntactic differences make string matching hard.
- **📄 From the source:** They want to:
  - differentiate **public addresses** (stations/hotels/hospitals) vs **private** (homes)
  - evaluate address **reliability** (via success rates)
  - detect **gibberish/fraudulent** addresses
  - improve/canonicalize existing address strings

Why naive approaches fail:

- **🧠 Engineering knowledge:** Pure string distance (edit distance, Jaccard tokens) is brittle with:
  - abbreviations (“apt” vs “apartment”)
  - reordered segments (“XYZ Apartments, A-4” vs “A-4 XYZ Apartments”)
  - language mixing and local conventions
- **🧠** Pure word embeddings ignore ordering and compositional meaning at the sentence level.

## 3. The solution at a glance

```mermaid
flowchart TD
  A["Raw address string"] --> P["Preprocess<br/>normalize case, whitespace, punctuation<br/>optional: expand abbreviations"]
  P --> E["SBERT encoder<br/>sentence embedding vector"]
  E --> C["Clustering (DBSCAN)<br/>clusters + noise"]
  C --> K["Cluster post-processing<br/>canonical text, risk tags"]
  C --> S["Diversity scoring<br/>Simpson index per cluster"]
  S --> T["Public vs private vs fraud groups"]
  K --> OUT["Downstream use<br/>ETA, serviceability, reliability, UX fixes"]
  T --> OUT
```

One-paragraph view:

- **📄 From the source:** Zomato encodes each address string into an SBERT sentence embedding, then clusters embeddings with DBSCAN to group “same place” variants together, while letting outliers fall into “noise”. They then apply Simpson diversity index over groups to identify private/public/fraud patterns.

## 4. How it works — step by step

### Running example

We’ll trace three users entering the same building in different ways:

1. `A-4, XYZ Apartments`
2. `A/4, First Floor, XYZ Apartments`
3. `XYZ Apts, Flat A4`

Goal: treat all three as the **same address cluster**.

### Step-by-step flow

1. **Normalize the string**
   - **📄 From the source:** Not detailed, but they emphasize syntactic variation.
   - **🧠 Engineering knowledge:** Typical normalizations:
     - lowercasing
     - stripping punctuation
     - collapsing whitespace
     - standardizing separators (`A-4` vs `A/4`)
2. **Compute sentence embeddings**
   - **📄 From the source:** Use SBERT on address strings to “identify similar address texts”.
   - **🧠** SBERT produces a vector \(x \in \mathbb{R}^d\) per string; similarity often uses cosine similarity.
3. **Cluster embeddings**
   - **📄 From the source:** Use DBSCAN for clustering.
   - **🧠** DBSCAN finds dense regions: points within distance \(\varepsilon\) and at least `minPts` neighbors become a cluster; others can be “noise”.
4. **Post-process clusters**
   - **📄 From the source:** They use clustering output to improve existing strings and detect gibberish/fraud.
   - **🧠** Typical cluster post-processing:
     - choose canonical address text (most common / highest quality)
     - attach cluster ID to all variants
     - surface suggestions to users (“Did you mean XYZ Apartments?”)
5. **Compute “public/private/fraud” indicators**
   - **📄 From the source:** Use Simpson diversity index to calculate diversity and group addresses.
   - **🧠** Diversity can be computed over:
     - unique customers delivering there
     - unique restaurants ordering to there
     - unique GPS “pin” buckets
     - time-of-day patterns
   - **💭 Assumption:** They likely compute diversity over “who uses this address” because that separates homes vs public places.

### Sequence diagram (batch + online hybrid)

```mermaid
sequenceDiagram
  participant U as User
  participant APP as App
  participant API as Address service
  participant EMB as SBERT embedding service
  participant CL as Clustering store
  participant ETA as ETA/ops systems

  U->>APP: Enter address string
  APP->>API: Submit address + location context
  API->>EMB: Encode address -> vector
  EMB-->>API: embedding vector
  API->>CL: Assign cluster (nearest / DBSCAN neighborhood)
  CL-->>API: cluster_id + risk tags
  API-->>APP: Canonical suggestion + warnings
  API->>ETA: Publish normalized drop_id for downstream
```

## 5. Deep dive — internals

### 5.1 Why word embeddings were insufficient

- **📄 From the source:** “Word embeddings alone would not solve the problem, developing an understanding of the sequence of words was equally critical.”

**What that means in practice:**

- **🧠** If you only embed tokens independently (“XYZ”, “Apartments”, “A-4”), you miss:
  - compositional structure (flat vs building vs locality)
  - which numbers belong to what (flat A4 vs sector 4)
  - reordering effects (addresses are naturally reorderable)

### 5.2 Transformer / BERT / SBERT: what’s actually happening

- **📄 From the source:** They explain:
  - RNN encoder/decoder + attention pre-2017
  - Transformers from “Attention Is All You Need”
  - BERT as an encoder transformer
  - Cross-encoders are accurate but not scalable
  - Mean pooling token embeddings is a common trick but “not accurate”
  - SBERT fine-tunes sentence pairs with Siamese architecture

**Key distinction: cross-encoder vs bi-encoder (SBERT)**

- **🧠 Engineering knowledge:**
  - **Cross-encoder**: feed (sentenceA, sentenceB) together; accuracy high; compute \(O(N^2)\) comparisons for clustering/search.
  - **Bi-encoder / SBERT**: encode each sentence once to a vector; compute similarities cheaply; enables clustering and nearest-neighbor search.

**SBERT training objective (high-level)**

- **📄 From the source:** “weights … are optimised to reduce the difference between two vector embeddings” for similar pairs.
- **🧠** In SBERT (Reimers & Gurevych, 2019), fine-tuning can use classification, regression, or triplet losses; the effect is that semantically similar sentences map to nearby vectors.

### 5.3 DBSCAN for address clustering

- **📄 From the source:** “We use DBSCAN … for clustering.”

DBSCAN basics (Ester et al., 1996):

- A point is a **core point** if it has at least `minPts` neighbors within radius \(\varepsilon\).
- Clusters are formed by density reachability; points not reachable are **noise**.

**Why DBSCAN is a good fit here:**

- **🧠** You often want:
  - clusters of varying shape/size
  - no need to pre-specify number of clusters \(k\)
  - an explicit “noise” label (gibberish/fraud candidates)

**Worked toy clustering example**

- **💭 Assumption:** we embed each address into 2D just for illustration (real systems use \(d=384\) or \(768+\)).

| Address | Embedding (toy) |
|---|---|
| “A-4, XYZ Apartments” | (0.10, 0.20) |
| “A/4, First Floor, XYZ Apartments” | (0.12, 0.18) |
| “XYZ Apts, Flat A4” | (0.09, 0.22) |
| “asdf qwer zxcv” (gibberish) | (0.90, 0.05) |

- With \(\varepsilon = 0.05\), `minPts=2`:
  - the first 3 points form one cluster (dense neighborhood)
  - the gibberish point becomes noise

**Distance metric detail (important but not specified):**

- **💭 Assumption:** Many embedding systems use cosine distance \(1 - \cos(\theta)\) rather than Euclidean distance; DBSCAN can run with either depending on implementation.

### 5.4 Simpson diversity index to separate public/private/fraud

- **📄 From the source:** “we deployed the Simpson diversity index to calculate diversity on the basis of which we grouped addresses.”

Simpson’s original concentration:

- **📄 From the paper (Simpson, 1949):** \(\lambda = \sum_i p_i^2\), interpretable as the probability two independent draws fall in the same group.
- A common “diversity” form is \(D = 1 - \lambda = 1 - \sum_i p_i^2\).

**How to adapt to addresses (one plausible mapping)**

- **💭 Assumption:** treat each *unique customer_id* that uses an address cluster as a “species”.
  - private home: mostly one customer → low diversity
  - public place: many customers → high diversity

Worked toy calculation:

- Cluster “XYZ Apartments” used by:
  - customer A: 50 orders
  - customer B: 45 orders
  - customer C: 5 orders  
  Total \(N=100\). Proportions \(p = (0.5, 0.45, 0.05)\).

\[
\lambda = 0.5^2 + 0.45^2 + 0.05^2 = 0.25 + 0.2025 + 0.0025 = 0.455
\]
\[
D = 1 - \lambda = 0.545
\]

Now compare a railway station cluster used by 100 different customers once:

- \(p_i = 0.01\) for 100 customers → \(\lambda = 100 \times 0.01^2 = 0.01\) → \(D = 0.99\) (very diverse).

**Fraud angle (why diversity helps):**

- **🧠** Fraudulent/gibberish addresses may show abnormal patterns:
  - many different users but *low delivery success*
  - repeated edits + frequent corrections
  - high churn of variants that never stabilize into a cluster

## 6. Scaling & performance math

The post doesn’t provide volumes, so this section uses **hypothetical** numbers.

- **💭 Assumption:** \(N = 50\) million distinct address strings historically.
- Naive all-pairs similarity is \(O(N^2)\) \(\approx 2.5 \times 10^{15}\) comparisons → impossible.

What real systems do:

- **🧠 Blocking / candidate pruning:** only compare within a small bucket, e.g.:
  - same city/locality
  - same geohash cell
  - same normalized building token set
- **🧠 Approximate nearest neighbors (ANN):** build an index (e.g., HNSW/IVF) on embeddings to find near neighbors without scanning all vectors.
- **🧠 Incremental clustering:** run DBSCAN in a local neighborhood or periodically batch recompute clusters.

Compute cost intuition:

- **🧠 Embedding inference** dominates: SBERT encoding is a transformer forward pass.
- **🧠 DBSCAN** complexity depends on neighbor queries; with a good index, you can avoid quadratic behavior.

## 7. Design decisions & alternatives

| Approach | Pros | Cons | When it wins |
|---|---|---|---|
| **Rules + normalization** | cheap, explainable | fails on semantics, long tail | small scale, constrained format |
| **Edit-distance fuzzy matching** | good for typos | breaks on reordering + abbreviations | single-token or short strings |
| **Cross-encoder BERT similarity** | high accuracy | too slow for clustering/search at scale | reranking after retrieval |
| **SBERT (bi-encoder) + clustering** | scalable semantic similarity | needs training data/monitoring, drift | large-scale clustering & dedupe |
| **Graph clustering (kNN graph + connected components)** | flexible | parameter tuning + graph maintenance | massive-scale dedupe with ANN |

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| **Over-merge** (two different buildings clustered) | increase in “wrong drop” complaints | bad deliveries/ETAs | split cluster + retrain thresholds | add geo constraints, stricter eps, human review |
| **Under-merge** (same building in multiple clusters) | duplicate clusters with high mutual similarity | lost reliability gains | lower eps, add synonym dictionary | better normalization + training pairs |
| **Embedding drift** (model update changes vector space) | cluster churn, sudden changes in sizes | instability | dual-run + gradual migration | version embeddings, backfill plan |
| **Adversarial gibberish** | spikes in “noise” rate, low success | fraud | tighter rate limits + flags | fraud models + UI constraints |

Observability to add:

- **🧠** cluster assignment confidence, merge/split rates per release
- **🧠** delivery success correlated with cluster_id and diversity score
- **🧠** dashboard for “top churn clusters” after embedding model updates

## 9. Critical evaluation

- **Strengths**
  - **📄** Uses SBERT specifically because cross-encoders don’t scale and word embeddings don’t capture sequence meaning.
  - **📄** DBSCAN yields a natural “noise” bucket that maps to gibberish/fraud detection.
  - **📄** Simpson diversity index is a clever feature to distinguish homes vs public places.
- **Weaknesses / missing details**
  - **📄** No details on how they choose DBSCAN parameters (\(\varepsilon\), `minPts`) or which distance metric.
  - **🧠** Address semantics depend strongly on *location context*; pure text similarity can be ambiguous (e.g., “Green Park” exists in many cities).
  - **🧠** Clustering quality needs labeled evaluation sets and continuous monitoring.

## 10. Interview angle (Staff / Principal)

How to pitch it:

- “We created a canonical drop location identity by embedding address strings with SBERT, clustering them with DBSCAN to dedupe variants and isolate noise, and then using diversity signals to tag clusters as private/public/fraud — which improves ETA and serviceability decisions.”

Follow-up questions (with model answers):

- **Q: Why not just use edit distance + normalization?**  
  **A:** It fails on reordering, abbreviations, and semantics. Sentence embeddings capture meaning and composition; we still use normalization as a cheap first stage.

- **Q: Why DBSCAN instead of k-means?**  
  **A:** DBSCAN doesn’t require specifying \(k\), supports irregular cluster shapes, and gives a noise label — all valuable for messy user-generated strings.

- **Q: How do you scale clustering to tens of millions of addresses?**  
  **A:** You don’t do all-pairs. Use blocking (geo/locality buckets), ANN neighbor search, and incremental clustering updates. Keep embedding versions stable and backfill carefully.

Common mistakes:

- Clustering without geo constraints, causing “name collisions” across cities.
- Updating embedding models without a migration/backfill plan, causing cluster churn.

## 11. Key insights & reusable patterns

- **Bi-encoder embeddings** enable scalable semantic dedupe; cross-encoders are best reserved for reranking.
- **Density-based clustering + noise** is a strong pattern for messy user strings.
- **Diversity indices** can transform “string clustering” into “entity type inference” (home vs public).

## 12. Common misconceptions

- “If embeddings are good, clustering is easy.”  
  **No**: clustering quality is mostly about parameter selection, constraints (geo), and monitoring drift.

- “Public vs private is a pure text problem.”  
  **No**: it’s behavioral (who uses it, success rates, time patterns) more than semantics.

## 13. Revision cheat sheet

- **Goal**: identify when “different strings” mean the same drop location.
- **Pipeline**: normalize → SBERT embed → DBSCAN cluster → compute diversity → tag clusters.
- **DBSCAN knobs**: \(\varepsilon\), `minPts`, distance metric.
- **Simpson**: \(\lambda=\sum p_i^2\), diversity \(D=1-\lambda\).
- **Scaling**: blocking + ANN + incremental clustering, not \(O(N^2)\).

## 14. Self-test questions

<details><summary>Why is SBERT more scalable than a BERT cross-encoder for clustering addresses?</summary>
Because SBERT encodes each address once to a vector; similarity is then a cheap vector operation. A cross-encoder must run the full transformer on every pair (addressA, addressB), which becomes \(O(N^2)\) forward passes for clustering.</details>

<details><summary>What DBSCAN property makes it attractive for fraud/gibberish detection?</summary>
DBSCAN explicitly labels points that don’t belong to any dense region as “noise”. Those outliers are natural candidates for gibberish, low-quality, or adversarial address strings.</details>

<details><summary>How can Simpson diversity help separate a home from a railway station?</summary>
A home address cluster is typically used by a small number of customers (low diversity), while a railway station is used by many distinct customers (high diversity). Simpson diversity quantifies that concentration vs spread.</details>

## References

- Zomato: [How we use embeddings to identify and cluster unique addresses](https://www.zomato.com/blog/unique-addresses/)  
- Vaswani et al. (2017): [Attention Is All You Need](https://arxiv.org/abs/1706.03762)  
- Devlin et al. (2018): [BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding](https://arxiv.org/abs/1810.04805)  
- Reimers & Gurevych (2019): [Sentence-BERT: Sentence Embeddings using Siamese BERT-Networks](https://arxiv.org/abs/1908.10084)  
- Ester et al. (1996): [DBSCAN](https://cdn.aaai.org/KDD/1996/KDD96-037.pdf)  
- Simpson (1949): [Measurement of Diversity](https://doi.org/10.1038/163688a0)  

