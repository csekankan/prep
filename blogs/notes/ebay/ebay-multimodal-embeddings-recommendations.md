# Beyond Words: How Multimodal Embeddings Elevate eBay’s Product Recommendations — Explained
> **Source:** [Beyond Words: How Multimodal Embeddings Elevate eBay's Product Recommendations](https://innovation.ebayinc.com/stories/beyond-words-how-multimodal-embeddings-elevate-ebays-product-recommendations/) · eBay Innovation · Sep 13, 2023
> **Concept:** 03-recommendations-ranking-and-ads
> **Related sources used:**
> - [BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding](https://arxiv.org/abs/1810.04805)
> - [Deep Residual Learning for Image Recognition (ResNet)](https://arxiv.org/pdf/1512.03385.pdf)
> - [Knowledge Graph Embedding by Translating on Hyperplanes (TransH)](https://doi.org/10.1609/aaai.v28i1.8870)
> - [FaceNet: A Unified Embedding for Face Recognition and Clustering (triplet loss)](https://openaccess.thecvf.com/content_cvpr_2015/papers/Schroff_FaceNet_A_Unified_2015_CVPR_paper.pdf)
> **Access notes:** The full article text was available locally (cached). Figures and Tables in the original post are images; exact numeric values inside Table 1 and Table 2 were not present in the cached text, so this note recreates the *structure and intent* of those visuals but does not invent missing numbers.
> **Reading time:** ~60 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: The post is written by **Shibo Song, Lili Weng, and Shawn Zhou**. It describes an upgrade to eBay’s recommendation system: improving the **recall module** (the stage that fetches candidate items) with **multimodal item embeddings** that combine *listing title text* and *listing cover image* signals.

📄 From the source: eBay highlights two practical challenges in an open marketplace:

- Listings are user-generated, so **image quality varies**, and sometimes a listing’s title and image can be inconsistent.
- eBay’s text embeddings and image embeddings were stored in **separate embedding spaces**, making it difficult for one deep learning recall model to use both efficiently and produce one consistent “similarity” notion.

📄 From the source (Figure 1): As a result, **text-only recall** can return low-quality candidates: their titles look similar to the seed listing (the current item you’re viewing), but the images can be irrelevant, misleading, or low quality. This matters because recall constrains everything downstream: rankers can’t rank what recall never retrieved.

📄 From the source: To fix this, eBay built a **Multimodal Item Embedding** solution for contextual recommendations. Their key idea is: start from good **pretrained unimodal embeddings**, then train a lightweight multimodal model to produce **one unified embedding space**, and add an explicit **title–image mismatch** signal that can filter/downrank low-quality items.

📄 From the source: The system pieces are:

- **Pretrained title embeddings** using **BERT** as the base model.
- **Pretrained image embeddings** using **ResNet-50** as the base model.
- A **Siamese two-tower model** (two identical towers, shared weights), trained to predict the **co-click probability** of an item pair. Each tower encodes one listing from the concatenation of its pretrained text+image embeddings.
- **Triplet loss with a TransH-inspired hyperplane projection** to align modalities in the same embedding space, so “distance” comparisons become consistent.
- A **mismatch detection module** that uses the discrepancy between (projected) title and image embeddings to predict a “no-click probability” target (used as mismatch severity proxy).

📄 From the source (Figure 3): They conceptually compare “Title Similarity” (text-only) vs a unified “Embedding Distance” score (multimodal), arguing that the unified score is more accurate because it accounts for both title and image similarity.

📄 From the source (Triplet Loss with TransH + Tables 1 & 2): They report that adding:

- an embedding-space alignment objective (triplet loss with TransH projection), and
- an image–text mismatch loss

improves offline training metrics (exact numeric table values were not present in the cached text).

📄 From the source (Figures 6–8): They show an example search term (“Sony headphone”) where some candidate listings have titles and images that do not match. They found such discrepancies correlate with worse engagement; their mismatch module produces a mismatch severity score derived from the discrepancy between title and image embeddings in the projected space.

📄 From the source (Online results): They deployed multimodal embedding-based recall on multiple pages (View Item Page, add-to-cart page, order detail page, watch page). Online A/B tests showed up to **+15.9% CTR** (click-through rate) and **+31.5% PTR** (purchase-through rate). They also claim the approach “drives about a **15% increase in buyer engagement**” and mention it has been serving traffic since **February 2023**.

📄 From the source (Summary + next step): They conclude multimodal embeddings recall more relevant items than any single modality alone and can identify mismatched listings. Next, they plan an **NRT (near-real-time) pipeline** and mention integrating user-specific information and an “LLM prompt module” to enhance personalization and relevance.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| eBay | Marketplace and system owner described in the post. |
| Listing | The unit being embedded and recommended (title + cover image, at minimum). |
| View Item Page (VIP) | Listing page context where recommendations are shown and the seed item is known. |
| Recall module | First recommendation stage, retrieving a large candidate set quickly. |
| Ranking | Later stages that refine recall candidates using heavier models and more features. |
| Modality | Input type; here “text modality” (title) and “image modality” (cover image). |
| Unimodal | Using only one modality (only text or only image). |
| Multimodal | Combining multiple modalities (text + image) to improve retrieval relevance. |
| Embedding | A vector representation of a listing used for similarity and kNN retrieval. |
| Embedding space | Geometric space where embeddings live; closeness corresponds to similarity. |
| Unified embedding space | Single space where the system can compare items using one distance/similarity. |
| BERT | Base model used for title text embeddings (source explicitly mentions BERT). |
| ResNet-50 | Base model used for listing image embeddings (source explicitly mentions Resnet-50). |
| Pretrained embedding | A vector produced by a model trained earlier, reused here as input features. |
| Siamese model | Two identical subnetworks with shared weights, encoding two inputs for comparison. |
| Two-tower model | Each tower encodes one listing into an embedding; dot product/cosine predicts affinity. |
| Co-click probability | Training target: likelihood two listings are clicked together (proxy for relatedness). |
| Affinity score | Similarity score derived from the two towers’ outputs. |
| Triplet loss | Loss ensuring an anchor is closer to a positive than a negative by a margin. |
| Margin (triplet) | Required separation between positive and negative distances in triplet loss. |
| TransH | Knowledge graph embedding method that projects onto a hyperplane; adapted here as projection idea. |
| Hyperplane projection | Operation removing the component along a normal vector, projecting into a shared subspace. |
| Mismatch detection module | Component predicting title–image mismatch severity from embedding discrepancies. |
| “No-click probability” target | The mismatch module’s target in the blog: probability an item won’t be clicked. |
| CTR | Click-through rate; improved up to +15.9% in reported A/B tests. |
| PTR | Purchase-through rate; improved up to +31.5% in reported A/B tests. |
| A/B test | Online experiment comparing treatment vs control, reporting metric lifts. |
| NRT pipeline | Near-real-time pipeline mentioned as future work for freshness. |
| LLM prompt module | Mentioned future direction to enhance personalization/relevance; details not provided. |
| ANN index | Approximate nearest neighbor data structure enabling fast kNN retrieval at scale (supporting term). |
| kNN search | “Find the K nearest items” to a seed embedding; typical recall serving operation. |

## TL;DR (5 bullets max)

- **📄 eBay upgraded recommendation recall** by learning **multimodal item embeddings** that unify title + image signals and add an explicit **title–image mismatch** penalty.
- **📄 Core model: Siamese two-tower**, trained to predict **co-click probability** between listings, starting from pretrained **BERT** (text) and **ResNet-50** (image) embeddings.
- **📄 Alignment trick:** **triplet loss + TransH-style hyperplane projection** to make text and image representations comparable in the same embedding space.
- **📄 Online impact reported:** up to **+15.9% CTR** and **+31.5% PTR**, serving traffic since **Feb 2023**.
- **🧠 Practical lesson:** recall-stage improvements compound downstream, but objectives like “co-click” and “no-click” need careful bias awareness.

## 1. Prerequisites — concepts you need first

### Embedding

**What it is:** 🧠 Engineering knowledge: An embedding is a vector (e.g., typically 128–1024 floats) that maps an object (listing) into a space where distance means similarity.

**Why it matters here:** 📄 From the source: eBay wants one “embedding distance” that reflects both title and image similarity, so recall can do kNN retrieval.

**How it works (tiny example):** Suppose we embed 3 listings into 3D vectors and use Euclidean distance:

- Seed \(u_A=(1,0,0)\)
- Good candidate \(u_B=(0.9,0.1,0)\)
- Bad candidate \(u_C=(0,1,0)\)

Compute distances:

- \(d(A,B)=\sqrt{(0.1)^2+(0.1)^2}=0.141\)
- \(d(A,C)=\sqrt{(1)^2+(1)^2}=1.414\)

Nearest neighbor retrieval returns \(B\) first.

### Modality (text vs image)

**What it is:** 🧠 Engineering knowledge: A modality is a type of input signal. Here, “text modality” is the title; “image modality” is the cover image.

**Why it matters here:** 📄 From the source: text-only recall can confuse cases where titles overlap but visual intent differs.

**How it works (tiny example):** Imagine two signals for a listing:

- Title says “Sony headphone”
- Image shows a phone

A multimodal system can detect the discrepancy and downrank the item for headphone intent.

### Recall vs ranking

**What it is:** 🧠 Engineering knowledge: recommender systems often use a funnel:

- **Recall**: fast retrieval of \(K\) candidates (e.g. \(K=2000\)).
- **Ranking**: slower models reduce to top \(N\) (e.g. \(N=50\)) and order them.

**Why it matters here:** 📄 From the source: this work changes recall; better candidates improve what rankers can do.

**How it works (tiny example):** If ranking can only score 2000 items and recall misses the best 10, ranking cannot “recover” them. Multimodal recall aims to pull good items into the 2000.

### Two-tower / Siamese model

**What it is:** 🧠 Engineering knowledge: Two encoders map two inputs into vectors \(u_i, u_j\). Similarity (dot product/cosine) predicts a label like “co-click”.

**Why it matters here:** 📄 From the source: eBay uses a Siamese two-tower model where each tower represents a listing and outputs an item embedding.

**How it works (tiny example):** If \(u_i=(0.6,0.8)\) and \(u_j=(0.65,0.76)\), dot product is \(0.6\cdot0.65+0.8\cdot0.76=0.998\) (high affinity).

### Triplet loss (with margin)

**What it is:** 🧠 Engineering knowledge: Triplet loss enforces \(d(a,p)+\alpha \le d(a,n)\) (anchor closer to positive than negative by margin \(\alpha\)).

**Why it matters here:** 📄 From the source: eBay uses triplet loss to help ensure multimodal signals land in a comparable space.

**How it works (hand-computable example, margin 0.2):** Let squared distances be:

- \(d^2(a,p)=0.30\)
- \(d^2(a,n)=0.40\)
- margin \(\alpha=0.20\)

Then:

\[
L=\max(0, d^2(a,p)-d^2(a,n)+\alpha)=\max(0, 0.30-0.40+0.20)=0.10
\]

The model is penalized because the negative is not far enough away.

### TransH hyperplane projection

**What it is:** 📄 From the TransH paper: project a vector \(x\) onto a hyperplane with unit normal \(w\) using \(x_\perp = x - w(x\cdot w)\).

**Why it matters here:** 📄 From the source: eBay borrows the TransH projection idea to unify image and text representations.

**How it works (2D example):** Let \(x=(3,4)\) and \(w=(0,1)\) (unit).

- \(x\cdot w = 4\)
- \(w(x\cdot w)=(0,4)\)
- \(x_\perp=(3,4)-(0,4)=(3,0)\)

Interpreting the projection: we removed the component along \(w\).

## 2. The problem

- **📄 From the source (context):** eBay wants high-quality recommendations on listing-centric surfaces (View Item Page, add-to-cart, order detail, watch page).
- **📄 From the source (data reality):** Listings are user-generated, so both images and text can be low quality.
- **📄 From the source (technical mismatch):** text and image embeddings were stored in **separate spaces**, making it difficult to combine them and difficult for deep learning models to process both.

📄 From the source (Figure 1): unimodal recall (especially text-only) can return items with high title similarity but poor image relevance/quality.

🧠 Engineering knowledge: the recall module has to hit a “triangle”:

- **Speed** (tight latency budget)
- **Coverage** (don’t miss good candidates)
- **Quality controls** (avoid spam and mismatch)

The post’s claim is that multimodal embeddings improve coverage and quality by learning a unified distance that uses more signals.

## 3. The solution at a glance

```mermaid
flowchart LR
  subgraph Offline["Offline training and embedding generation"]
    Logs["Click and co-click logs"] --> DS["Pair and triplet dataset"]
    Txt["Pretrained text embedding\n(BERT-based)"] --> Join["Concat or fuse\n(text + image)"]
    Img["Pretrained image embedding\n(ResNet-50-based)"] --> Join
    Join --> Towers["Siamese two-tower model\n(shared weights)"]
    Towers --> Losses["Losses:\nco-click + triplet (TransH) + mismatch"]
    Towers --> Export["Export item embeddings\nfor ANN indexing"]
  end

  subgraph Online["Online recall serving"]
    Seed["Seed listing on page"] --> Fetch["Fetch pretrained\ntext + image embeddings"]
    Fetch --> Encode["Encode to unified\nitem vector u"]
    Encode --> Ann["kNN search in ANN index"]
    Ann --> Filter["Downrank or filter\nvia mismatch score"]
    Filter --> Candidates["Recall candidates\n→ rankers"]
  end

  Export --> Ann
```

📄 From the source: The “new system” is: multimodal item embedding + mismatch detection integrated into recall, trained with co-click supervision, enhanced with triplet loss + TransH projection.

## 4. How it works — step by step

We’ll keep one running example end-to-end.

### Running example

Seed listing \(A\):

- Title: “Lamborghini Aventador model car 1:18 diecast”
- Image: toy car photo

Candidate \(B\) (good): toy car (title + image consistent)  
Candidate \(C\) (bad): real car (title overlaps, image intent different)

### What training does vs what serving does

- **Training (offline):** learn parameters so co-clicked items become close, and mismatched title–image pairs get a penalty.
- **Serving (online):** encode seed into a vector and do kNN search in an ANN index, then filter/downrank by mismatch.

### A hand-computable “multimodal fusion” toy example

💭 Assumption / hypothetical: pretend we already have tiny 3D unimodal embeddings.

- Text embedding for item \(A\): \(t_A=(0.2,-0.1,0.4)\)
- Image embedding for item \(A\): \(v_A=(0.0,0.5,0.1)\)

The blog says the model concatenates embeddings and feeds them to a tower. For a tiny worked example (not claiming this is eBay’s exact function), we’ll use a simple fusion:

1. Concatenate: \(x_A=[t_A;v_A]=(0.2,-0.1,0.4,0.0,0.5,0.1)\)
2. Apply a linear layer to get a unified 3D vector: \(u_A = Wx_A\)

Let:

\[
W=
\begin{bmatrix}
1 & 0 & 0 & 1 & 0 & 0 \\
0 & 1 & 0 & 0 & 1 & 0 \\
0 & 0 & 1 & 0 & 0 & 1
\end{bmatrix}
\]

Then \(u_A=(0.2+0.0,\; -0.1+0.5,\; 0.4+0.1)=(0.2,0.4,0.5)\). This illustrates how a model can combine modalities into one vector used for distance computations.

### Sequence diagram (online serving)

```mermaid
sequenceDiagram
  participant UI as Listing page UI
  participant Rec as Recall service
  participant Store as Embedding store
  participant Enc as Two-tower encoder
  participant Index as ANN index
  participant Mis as Mismatch scorer
  participant Rank as Rankers

  UI->>Rec: Get recommendations for seed item A
  Rec->>Store: Fetch pretrained (text, image) for A
  Store-->>Rec: t_A, v_A
  Rec->>Enc: Encode (t_A, v_A) -> u_A
  Enc-->>Rec: u_A
  Rec->>Index: kNN(u_A, K)
  Index-->>Rec: candidate item ids + distances
  Rec->>Mis: Score title-image mismatch per candidate
  Mis-->>Rec: mismatch scores
  Rec->>Rank: candidates + embedding distance + mismatch
  Rank-->>Rec: ranked results
  Rec-->>UI: recommended listings
```

## 5. Deep dive — internals

### 5.1 Pretrained unimodal embeddings (BERT + ResNet-50)

In simple terms: eBay starts with two strong “raw signals” (text and image vectors) and teaches a smaller recall model how to combine them into one distance that works for retrieval.

📄 From the source: Text embeddings are BERT-based; image embeddings are ResNet-50-based.

**What runs where (training vs serving):**

- 🧠 Engineering knowledge: Pretrained encoders typically run in a batch pipeline to compute and store vectors, or in a service if you need frequent updates.
- 📄 From the source: These pretrained vectors are used as inputs to the multimodal item embedding model.

**Input contract table (structure, not exact eBay numbers):**

| Input | Symbol | Typical shape | Stored where? | Used in |
|---|---:|---:|---|---|
| Title embedding | \(t\) | \(\mathbb{R}^{d_t}\) | embedding store | training + serving |
| Image embedding | \(v\) | \(\mathbb{R}^{d_v}\) | embedding store | training + serving |

💭 Assumption / hypothetical: a common choice is \(d_t=d_v\in\{128,256\}\), but the blog does not state dimensions.

### 5.2 Siamese two-tower architecture (Figure 2 & Figure 4)

In simple terms: the same neural network encodes two listings into vectors, then compares those vectors to predict whether the pair is likely co-clicked.

📄 From the source: Each tower represents a listing; inputs are concatenated pretrained text and image embeddings; towers share weights.

**Recreated diagram (conceptual):**

```mermaid
flowchart LR
  subgraph Left["Tower (listing i)"]
    Ti["Text emb t_i"] --> Ci["Concat [t_i; v_i]"]
    Vi["Image emb v_i"] --> Ci
    Ci --> Ei["Encoder MLP g(.)"]
    Ei --> Ui["Unified vector u_i"]
  end

  subgraph Right["Tower (listing j)"]
    Tj["Text emb t_j"] --> Cj["Concat [t_j; v_j]"]
    Vj["Image emb v_j"] --> Cj
    Cj --> Ej["Encoder MLP g(.)"]
    Ej --> Uj["Unified vector u_j"]
  end

  Ui --> Sim["Similarity or distance"]
  Uj --> Sim
  Sim --> Pred["Predict co-click probability"]
```

### 5.3 Co-click affinity objective (what it trains the embedding to do)

In simple terms: training uses user behavior (“items clicked together”) to shape the embedding space so related items are close.

📄 From the source: The two-tower model is trained to predict co-click probability of two items.

**One concrete loss you can compute by hand (pairwise logistic):**

🧠 Engineering knowledge: a common approach is:

- score \(s = u_i \cdot u_j\)
- probability \(p=\sigma(s)=\frac{1}{1+e^{-s}}\)
- loss for label \(y \in \{0,1\}\): \(L= -y\log p -(1-y)\log(1-p)\)

Hand-computable example:

- Let \(u_i=(1,0)\), \(u_j=(1,0)\) so \(s=1\)
- Then \(p=\sigma(1)=0.731\)
- For a positive pair (\(y=1\)), \(L=-\log(0.731)=0.313\)

If instead \(u_j=(-1,0)\), \(s=-1\), \(p=0.269\), and positive-pair loss becomes \(-\log(0.269)=1.313\), pushing the model to move the vectors closer.

### 5.4 Triplet loss (Figure 5 intuition) with a full numeric example

In simple terms: triplet loss makes sure a “good” item is closer to the seed than a “bad” item by at least a margin, which matches how kNN retrieval is used in serving.

📄 From the source: eBay uses triplet loss in the multimodal embedding solution.

**Numeric example (margin 0.2, using squared distances):**

Let:

- anchor \(u_A=(0,0,0)\)
- positive \(u_B=(0.3,0,0)\) so \(d^2(A,B)=0.3^2=0.09\)
- negative \(u_C=(0.4,0,0)\) so \(d^2(A,C)=0.4^2=0.16\)
- margin \(\alpha=0.2\)

Compute:

\[
L=\max(0, d^2(A,B)-d^2(A,C)+\alpha)=\max(0, 0.09-0.16+0.2)=0.13
\]

So the model is penalized: the negative isn’t far enough beyond the positive plus margin.

### 5.5 TransH-style hyperplane projection (what it does, and a projection you can compute)

In simple terms: projection removes a direction in the embedding so comparisons happen in a shared subspace, which can help align modalities.

📄 From the source: They “borrowed the TransH idea” to project DNN-encoded embeddings onto a hyperplane so text and image embeddings represent the same listing.

📄 From the TransH paper (related source): projection is \(x_\perp = x - w(x \cdot w)\), where \(w\) is a unit normal.

**ASCII sketch of projection geometry (2D):**

```
          ^
          |   x=(3,4)
          |  *
          |  |
hyperplane|--*---------->   (here, hyperplane is the x-axis)
          |
          +---------------->
```

**Hand-computable example:**

- Take \(x=(3,4)\)
- Choose \(w=(0,1)\) (unit)
- \(x\cdot w=4\)
- \(x_\perp=(3,4)-(0,4)=(3,0)\)

💭 Assumption / hypothetical (explicit): The blog does not specify whether the hyperplane is global, learned per category, or learned per “relation” (as in original TransH). This note uses the projection operation as the stable, cited idea.

### 5.6 Title–image mismatch detection module (Figures 6–8)

In simple terms: the model computes “how different does the title embedding look from the image embedding” and uses that as a signal to downrank likely-bad listings.

📄 From the source: The mismatch module uses the discrepancy between image and title embeddings (mapped into the TransH hyperplane) as input, and predicts probability of not receiving a click.

**Recreated diagram (conceptual):**

```mermaid
flowchart TD
  T["Title embedding t"] --> P1["Project onto hyperplane\n(t_perp)"]
  I["Image embedding v"] --> P2["Project onto hyperplane\n(v_perp)"]
  P1 --> D["Discrepancy features\n(delta = t_perp - v_perp)"]
  P2 --> D
  D --> M["Mismatch model"]
  M --> Y["Predict no-click probability\n(higher => more mismatch)"]
```

**Worked micro-example (3D discrepancy):**

💭 Assumption / hypothetical: Suppose projected vectors are:

- \(t_\perp=(0.2, 0.1, 0.0)\)
- \(v_\perp=(0.2,-0.4, 0.0)\)

Then \(\Delta=t_\perp-v_\perp=(0,0.5,0)\) and \(\|\Delta\|=0.5\). A mismatch model can learn that bigger \(\|\Delta\|\) correlates with “no click” for mismatch-like cases.

🧠 Engineering knowledge: “No click” is confounded (position, price, availability). The blog does not describe calibration details; treat this as a proxy label.

### 5.7 How recall uses the embeddings in production (and how it differs from training)

In simple terms: training learns an embedding space; serving performs nearest-neighbor lookup in that space and applies simple filters.

📄 From the source: This multimodal embedding solution is part of the recall module and is deployed on multiple eBay pages.

**Where it sits in the funnel:**

```mermaid
flowchart LR
  Seed["Seed listing"] --> Recall["Recall (multimodal kNN)\nfast, high coverage"]
  Recall --> Rank1["Ranking (heavier models)\nhigher precision"]
  Rank1 --> Rerank["Rerank and constraints\n(diversity, policies)"]
  Rerank --> UI["Final slate"]
```

**Training vs serving responsibilities:**

| Phase | Inputs | Core computation | Output | Latency sensitivity |
|---|---|---|---|---|
| Offline training | co-click logs + pretrained embeddings | optimize losses (co-click + triplet + mismatch) | model weights | throughput-bound |
| Online serving | seed item id | encode seed + ANN kNN + mismatch filters | candidate set | latency-bound |

## 6. Scaling & performance math

The blog doesn’t provide embedding dimensions, listing counts, or QPS. This section shows how to reason about costs without inventing eBay’s exact numbers.

### Storage for embeddings (generic math)

💭 Assumption / hypothetical:

- \(N\) items
- unified embedding dimension \(d\)
- float32 (4 bytes)

Storage \(\approx N \cdot d \cdot 4\) bytes.

Example: if \(N=200\text{M}\) and \(d=128\), storage is \(200\cdot10^6 \cdot 128 \cdot 4 \approx 102.4\text{ GB}\). Quantization (int8) could reduce this ~4× at some quality cost.

### Online latency: what dominates in recall

🧠 Engineering knowledge: For embedding-based recall, the real latency drivers are typically:

- embedding fetch/cache hit rate
- ANN index traversal (memory bandwidth and cache locality)
- network hops

Multimodal recall adds a mismatch step; if mismatch is a small MLP it is often cheaper than ANN and data fetch.

### 10× / 100× scale thinking

🧠 Engineering knowledge:

- 10× items: ANN memory footprint and build time become bottlenecks; you’ll want sharding + compression.
- 10× traffic: tail latency becomes the risk; you’ll want caching, replication, and fallbacks (e.g., degrade to text-only recall when multimodal features are unavailable).

## 7. Design decisions & alternatives

### Why “pretrained unimodal + multimodal fusion” is a sensible trade

📄 From the source: they reuse embeddings from specialized internal teams and train a separate multimodal recall model.

🧠 Engineering knowledge: This is practical because:

- you don’t have to run large encoders online for every request,
- you can update text and image encoders independently (versioned vectors),
- you can scale training on co-click pairs efficiently.

### Alternatives (comparison)

| Approach | Pros | Cons | When it wins |
|---|---|---|---|
| Text-only recall | cheapest, simplest | fooled by keyword stuffing, misses visual intent | images missing/low-quality often |
| Image-only recall | strong for visually-defined categories | misses spec nuance, weak for model numbers | categories dominated by visuals |
| Late fusion (blend scores) | easy to ship | calibration headaches, brittle | when iteration speed matters |
| Joint multimodal model (CLIP-like) | rich cross-modal grounding | expensive to train/serve at scale | when you can afford it and need deeper grounding |

💭 Assumption / hypothetical: The blog does not claim CLIP-like models; it describes two-tower on pretrained vectors.

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Embedding store outage or high latency | elevated recall latency, error rate | fewer recs or stale fallback | degrade to text-only/image-only | multi-region replicas, caching |
| Stale ANN index / stale vectors | offline-online mismatch, freshness metrics | missed new listings, wrong neighbors | rebuild / incrementally update index | NRT pipeline (source mentions as next step) |
| Mismatch model over-penalizes | CTR/PTR divergence, coverage drop | fewer candidates, long-tail harm | relax thresholds, segment thresholds | per-category calibration, guardrails |
| Distribution shift in listings | drift metrics, OOD alarms | degraded relevance | retrain, rollback vector versions | shadow evaluation, versioning |
| Feedback loops via co-click data | homogenization, popularity bias | less diversity, worse discovery | reweight, add exploration | counterfactual evaluation, audits |

## 9. Critical evaluation

### Strengths

- 📄 From the source: It directly addresses separate embedding spaces and adds a mismatch detector.
- 🧠 Engineering knowledge: Two-tower + ANN is a proven pattern for scaling retrieval.

### Weaknesses / hidden assumptions

- 🧠 Engineering knowledge: Co-click is not pure relevance (position/popularity bias).
- 🧠 Engineering knowledge: No-click probability is confounded; mismatch is only a proxy.
- 📄 From the source: Table 1 and Table 2 numeric values are not available in cached text, so the magnitude of offline gains cannot be restated here.

### Improvements you might explore (generic, not claimed by eBay)

- 🧠 Engineering knowledge: Debias co-click labels (at least in evaluation).
- 🧠 Engineering knowledge: Segment mismatch thresholds by category.
- 🧠 Engineering knowledge: Add explicit coverage guardrails so mismatch filtering can’t shrink recall too much.

## 10. Interview angle (Staff / Principal)

### How to present this design

- Start with the funnel: recall must be fast and broad; ranking is slower and precise.
- State the core problem: text-only is ambiguous, and separate embedding spaces prevent unified scoring.
- Present the solution: pretrained unimodal vectors → Siamese two-tower → unified embedding → ANN recall + mismatch filtering.
- Close with risks: label bias, confounding, over-filtering, and freshness.

### Follow-up questions (with model answers)

1. How do you generate negatives for co-click training?  
<details><summary>Answer</summary>
🧠 Engineering knowledge: Mix random negatives (cheap) with harder negatives (same category or high title similarity but not co-clicked). Watch for false negatives.
</details>

2. Why add triplet loss if you already predict co-click?  
<details><summary>Answer</summary>
🧠 Engineering knowledge: Triplet loss directly optimizes neighborhood ordering (positive closer than negative by a margin), matching kNN retrieval used at serving.
</details>

3. What’s the operational failure mode of mismatch filtering?  
<details><summary>Answer</summary>
🧠 Engineering knowledge: If mismatch is too aggressive, recall coverage drops and long-tail discovery suffers. Use guardrails (minimum recall size) and segment thresholds.
</details>

4. How do you tell “model improved” from “the experiment changed exposure”?  
<details><summary>Answer</summary>
🧠 Engineering knowledge: Use stable traffic splits, check multiple metrics (CTR, PTR), and measure distributional changes (diversity, seller mix), not just a single headline metric.
</details>

### Common mistakes

- Treating co-click as ground truth without bias analysis.
- Adding mismatch penalties without recall-size guardrails.
- Optimizing CTR without checking conversion metrics (PTR) and long-term effects.

## 11. Key insights & reusable patterns

- Unifying modalities at recall fixes ambiguity that rankers can’t fix if the right candidates never appear.
- Triplet loss is retrieval-native: it matches kNN serving behavior.
- Quality-control signals (mismatch) are valuable early to save ranking compute and reduce bad results.

## 12. Common misconceptions

- “Multimodal embeddings require end-to-end multimodal transformers.”  
  - 🧠 Engineering knowledge: Often, strong pretrained unimodal vectors + fusion is enough at scale.
- “A mismatch model trained on no-click is automatically a mismatch detector.”  
  - 🧠 Engineering knowledge: No-click is confounded; treat it as a proxy and guardrail it.

## 13. Revision cheat sheet

- **Recall vs ranking:** recall retrieves candidates fast, ranking refines them.
- **Two-tower:** encode two items separately, compare embeddings for affinity.
- **Triplet loss:** \(L=\max(0,d(a,p)-d(a,n)+\alpha)\).
- **TransH projection:** \(x_\perp=x-w(x\cdot w)\).
- **Mismatch:** embed title and image, compare, downrank high discrepancy.

## 14. Self-test questions

1. Why is “separate embedding spaces” a problem for multimodal recall?  
<details><summary>Answer</summary>
Because you can’t compute one consistent kNN distance that respects both modalities if text distances and image distances live in unrelated coordinate systems, so you’re forced into brittle score blending.
</details>

2. What makes two-tower models good for retrieval?  
<details><summary>Answer</summary>
You can precompute item embeddings, store them, and do ANN kNN lookup at serving time with low latency.
</details>

3. Compute the triplet loss with \(d^2(a,p)=0.09\), \(d^2(a,n)=0.16\), \(\alpha=0.2\).  
<details><summary>Answer</summary>
\(L=\max(0,0.09-0.16+0.2)=0.13\).
</details>

4. Project \(x=(3,4)\) onto hyperplane with unit normal \(w=(0,1)\).  
<details><summary>Answer</summary>
\(x_\perp=x-w(x\cdot w)=(3,4)-(0,4)=(3,0)\).
</details>

5. Name one confounder when training mismatch on “no click”.  
<details><summary>Answer</summary>
Price, position bias, availability, shipping costs, or popularity.
</details>

6. In serving, what are two likely latency bottlenecks for embedding recall?  
<details><summary>Answer</summary>
Fetching embeddings (cache/network) and ANN traversal (memory bandwidth/index size).
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Title + date + authors | Beyond Words…; Sep 13, 2023; Shibo Song, Lili Weng, Shawn Zhou | 📰 plain English (opening) |
| Intro: goal | Integrate modalities (titles + images) to improve recommendations | 📰; §§2–4 |
| Intro: problem (UGC) | Image quality varies, can disappoint buyers | 📰; §2 |
| Intro: separate spaces | Text and image embeddings stored in separate spaces | 📰; §2; Self-test Q1 |
| Intro: solution components | mismatch detection + triplet loss with TransH in recall | 📰; §3; §5.4–5.6 |
| Intro: engagement | About 15% increase in buyer engagement | 📰; TL;DR |
| Recall module description | Recall retrieves relevant items for a seed listing | §2; §5.7 |
| Unimodal limitation | Single modality misses signals, fails on complex cases | §1 (Modality); §2 |
| Figure 1 | Text-only recall can include low-quality/irrelevant image items | 📰; §2 |
| Multimodal solution claim | Combined modalities improve results and filter mismatches | 📰; §3 |
| Inputs | Text=BERT base; Image=Resnet-50 base | 📰; §5.1 |
| Two-tower model | Siamese two-tower trained for co-click probability | 📰; §5.2; §5.3 |
| Figure 2 | Overall model structure | §5.2 Mermaid |
| Figure 3 | Title similarity vs embedding distance concept | 📰; §3 |
| Figure 4 | Two-tower with pretrained embeddings | §5.2 Mermaid |
| Triplet loss | Adds alignment pressure for embedding space | §1 (Triplet); §5.4 |
| TransH projection | Project embeddings onto hyperplane for alignment | §1 (TransH); §5.5 |
| Figure 5 | Hyperplane/projection concept | §5.5 ASCII + math |
| Table 1 | Offline training metrics comparing TransH/E strategies | 📰 (notes missing numbers); Access notes |
| Mismatch module motivation | Title–image discrepancies correlate with engagement | 📰; §5.6 |
| Figure 6 | Example mismatched title vs image (Sony headphone) | 📰; §1 (Modality); §5.6 |
| Figure 7 | Mismatch module target/prediction | §5.6 diagram |
| Figure 8 | Mismatch severity score behavior | §5.6 micro-example |
| Table 2 | Offline metrics with mismatch + triplet loss | 📰 (notes missing numbers); Access notes |
| Online results | Deployed on multiple pages | 📰; §5.7 |
| A/B metrics | Up to +15.9% CTR, +31.5% PTR | 📰; TL;DR |
| Deployment time | Serving since Feb 2023 | 📰; TL;DR |
| Figure 9 | Coverage higher than any single modality | 📰; §11 |
| Next steps | NRT pipeline + user info + LLM prompt module | 📰; Keywords; §8 |

## References

- eBay Innovation. [Beyond Words: How Multimodal Embeddings Elevate eBay's Product Recommendations](https://innovation.ebayinc.com/stories/beyond-words-how-multimodal-embeddings-elevate-ebays-product-recommendations/). Sep 13, 2023.
- Devlin et al. [BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding](https://arxiv.org/abs/1810.04805). 2018.
- He et al. [Deep Residual Learning for Image Recognition (ResNet)](https://arxiv.org/pdf/1512.03385.pdf). 2015.
- Wang et al. [Knowledge Graph Embedding by Translating on Hyperplanes (TransH)](https://doi.org/10.1609/aaai.v28i1.8870). AAAI 2014.
- Schroff et al. [FaceNet: A Unified Embedding for Face Recognition and Clustering](https://openaccess.thecvf.com/content_cvpr_2015/papers/Schroff_FaceNet_A_Unified_2015_CVPR_paper.pdf). CVPR 2015.
