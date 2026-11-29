# Evolving Recommendations: A Personalized User-Based Ranking Model — Explained

> **Source:** [Evolving Recommendations: A Personalized User-Based Ranking Model](https://innovation.ebayinc.com/stories/evolving-recommendations-a-personalized-user-based-ranking-model/) · eBay · Oct 3, 2023  
> **Concept:** 03-recommendations-ranking-and-ads  
> **Related sources used:** none  
> **Access notes:** Source text was available locally, but **Figure images, Table 1/2 numeric cells, and the rendered loss-function equations were not present** in the cached markdown. This note recreates diagrams from the text and explains the pairwise loss using standard formulations, clearly labelled.  
> **Reading time:** ~55 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

**What this post is about.**  
📄 From the source: eBay describes how they built a **personalized ranking model** (a “ranker”) that takes **a user’s context** plus **candidate items** and sorts the candidates so users see the most relevant items first. The model is intended for places where **there is no single “seed item”** to drive contextual recommendations, like the **Home page**, a **standalone feed**, or a module driven by a user’s **shopping behavior**.

**Where it fits in the recommender pipeline.**  
📄 From the source: the overall process is “retrieve candidates → rank candidates.” First, the system retrieves candidate items (the post points to earlier eBay posts for retrieval). Then, the ranker orders those candidates according to a business objective like predicted **click-through** or **purchase-through**.

**Privacy constraint.**  
📄 From the source: eBay emphasizes user privacy and says users can **opt out of personalized recommendations** via **AdChoice** (eBay’s global ads opt-out tool).

**Contextual vs personalized recommendations.**  
📄 From the source: they contrast:
- contextual, item-based recommendations (input context is an **item**), and
- personalized, user-based recommendations (input context is the **user’s recent activity**, like recently viewed items).

**What they built: a deep-learning ranker with a wide-and-deep shape.**  
📄 From the source: they trained a **deep-learning** ranker using a **wide & deep** architecture that uses both **user** and **item** features. The motivation is that in a *user-based* setting, **user features matter a lot**.

📄 From the source: the post describes:
- a **deep** component (a multi-layer perceptron over numeric + embedding features),
- a **wide** component, but **not** the typical “wide linear model.” Instead, they use a **shallow network** because memorizing user/item IDs doesn’t help much in eBay’s setting (many single-quantity items; users vary in visit frequency), and because deep generalization can weaken some strong sequence features.

**How features enter the model.**  
📄 From the source: before training, raw inputs are transformed into numeric or embedding features. Some continuous features are **bucketed** (projected into categorical bins).

📄 From the source: the deep model’s features include:
- **numeric features** that “calculate the relationship” between the user’s historical behavior (views, searches, watches) and the candidate item, and
- **embedding-based features** that come from sparse/categorical features projected into dense vectors.

**Two feature-engineering improvements they call out.**  
📄 From the source: they improved performance by designing:
- **Pretrained embedding features**: they reuse a previously built **two-tower personalized recall** model to compute a **user embedding** from the user’s latest activities and an **item embedding** for each candidate, then join these embeddings into the ranking training set by `user_id` and `item_id`. These are fed directly into the deep network as dense features.
- **Derived features**: they add explainable features like **freshness** derived from recently viewed items (to model interest decay), and they also incorporate additional engagement events such as **transactions** and **add-to-cart** to enrich training data.

**Why they used a pairwise loss (and what it optimizes).**  
📄 From the source: instead of a pointwise loss (predicting a label per item), they use a **pairwise loss** so the model learns the *relative* ordering of items for the same user, and so they can “optimize click and purchase probability at the same time.”

📄 From the source: they give an example with a single user where:
- item A is not clicked,
- item B is clicked,
- item C is purchased,
and the ideal order is \(C > B > A\). They argue that optimizing only for click can confuse B vs C, and optimizing only for purchase may fail to learn that B is better than A.

📄 From the source: they explain pairwise learning as minimizing **inversions** (wrong relative order vs ground truth), and they provide an intuition for why pairwise is better than pointwise when user choice is **contextual** (e.g., a price-sensitive user chooses between items differently depending on what else is shown).

**Offline evaluation results.**  
📄 From the source: before production deployment, they evaluated offline using ranking metrics including **NDCG**, using training data generated from **implicit feedback** (user interactions with previous recommender outputs).

📄 From the source: they ran iterative experiments:
- **Baseline**: previous heuristic blending strategy.
- **V1**: deep part only + common item/user features.
- **V2**: feature engineering improvements (novel user features) but **no wide network**.
- **V3**: feature improvements + upgraded model structure (wide + deep with shallow wide network).

📄 From the source: they report **NDCG@12** lift over baseline:
- V1: **+1%**
- V2: **+1.86%**
- V3: **+2.56%**

**How they serve it online.**  
📄 From the source: they describe an offline-to-online pipeline:
1) Train on eBay’s GPU cluster called **Krylov**, orchestrated by **Airflow**.  
2) Export a **TorchScript** artifact.  
3) Deploy the artifact to a **GPU inferencing platform**.  
4) At request time, eBay’s recommendations backend (Spring Boot / Java / Scala) generates candidates and features, encodes them, and calls the GPU inference service.  
5) The backend ranks the candidates by model scores.  
6) Ranked personalized recommendations are returned to the user.

**Online experiment results (what we can and cannot see here).**  
📄 From the source: they ran A/B tests on modules on several pages (including **Listing** and **Home** pages) and state they saw **statistically significant lift** in key operational metrics and an increase in **ads revenue**.

📄 From the source: the post says **Table 2** contains CTR/PTR results for V1 on Home Page and View Item Page; however, the cached text does not include the numeric cells, so this note cannot restate the exact lifts.

**Where they’re going next.**  
📄 From the source: future directions include:
- adding more engagement labels (beyond click and purchase),
- upgrading pairwise loss to a **listwise** loss.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Ranker / ranking model | ML model that orders a set of candidate recommendation items for a user, producing the final display order. |
| Candidate generation / retrieval | Earlier stage that fetches a few hundred (or more) plausible items before ranking; the post focuses on ranking, not retrieval. |
| Contextual recommendations | Recommendations conditioned on an input item (seed); the user-based ranker is for cases where only user context exists. |
| Personalized recommendations | Recommendations conditioned on a user’s profile and recent behavior, not on a seed item. |
| User context | Signals describing the user’s current session and history (views, searches, watches, etc.) used to score candidates. |
| Implicit feedback | Labels derived from observed behavior (click, purchase, add-to-cart) rather than explicit ratings. |
| Click label | Training signal indicating user clicked an item after being shown it. |
| Purchase label | Training signal indicating user purchased an item after being shown it. |
| Add-to-cart event | Engagement event used as additional user behavior signal (mentioned as training-data enrichment). |
| Transaction event | Engagement event indicating a completed purchase; used to enrich user signals. |
| Wide & deep model | Architecture combining a “memorization-ish” part (“wide”) with a nonlinear “generalization” part (“deep”). |
| Deep neural network (DNN) | Here, a fully connected network (MLP) that consumes numeric + embedding features to produce a score. |
| Shallow network (wide part) | eBay’s replacement for the typical wide linear model, used to preserve some strong user-sequence effects. |
| Memorization (in models) | Learning frequent co-occurrence patterns (e.g., specific IDs together) rather than general patterns; may help when IDs repeat. |
| Generalization (in models) | Learning patterns that apply across items/users; deep networks often generalize but can smooth away specific signals. |
| ID features (`user_id`, `item_id`) | Sparse identifiers that can be “memorized”; eBay says memorizing IDs helped less because of single-quantity items and varying visit frequency. |
| Feature bucketing | Turning a continuous feature into categorical bins (e.g., price bucket), often followed by an embedding lookup. |
| Numeric features | Dense scalar features; in the post they capture relationships between user behavior and a candidate item. |
| Embedding features | Dense vectors representing sparse/categorical inputs; also includes pretrained user/item embeddings. |
| Pretrained embedding features | User and item embeddings generated by a separate previously trained model, then used as input features to the ranker. |
| Two-tower (personalized recall model) | Model with a “user tower” and “item tower” producing embeddings used to retrieve candidates; eBay reuses its embeddings as ranking features. |
| User embedding | Dense vector representation of the user’s recent browsing activity from the user tower. |
| Item embedding | Dense vector representation of a candidate item from the item tower. |
| Freshness feature | Feature derived from recent views to model how a user’s interest decays over time for a candidate item. |
| Multi-task learning | Training one model to optimize multiple related objectives (here: click and purchase) with shared feature layers. |
| RNN (Recurrent Neural Network) | Model family for sequential data; the post notes deep models can process sequential events via RNN-based networks. |
| Pairwise loss | Ranking loss that trains on item pairs to learn the correct ordering (minimize inversions), rather than predicting a label per item. |
| Pointwise loss | Per-item classification/regression loss (e.g., click probability) that does not directly optimize relative ordering within a slate. |
| Inversion (in ranking) | A pair of items ordered incorrectly relative to the ground truth preference ordering. |
| NDCG@12 | Normalized Discounted Cumulative Gain at rank 12, a common offline ranking metric; eBay reports lift vs baseline. |
| Offline evaluation | Testing model variants on historical data with metrics like NDCG before online launch. |
| Heuristic blending strategy | The pre-ML baseline that blended candidates via rules/heuristics; used as baseline in offline comparisons. |
| Krylov | eBay’s internal GPU cluster mentioned as the training environment. |
| Airflow | Workflow scheduler used to orchestrate model training jobs. |
| TorchScript | PyTorch model export format used for deployment (compiled/serialized model artifact). |
| GPU inferencing platform | Serving platform hosting the TorchScript model to score candidates with GPU acceleration. |
| Spring Boot / Java / Scala recs backend | Backend application that builds candidate sets + features, calls GPU inference, and returns ranked recommendations. |
| CTR | Click-through rate; Table 2 is said to report CTR lift (numeric values not present in cached text). |
| PTR | Purchase-through rate; Table 2 is said to report PTR lift (numeric values not present in cached text). |
| AdChoice opt-out | eBay mechanism that lets users opt out of personalized recommendations. |
| Listwise loss | Ranking loss that optimizes the ordering of an entire list/slate directly; mentioned as future work. |

## TL;DR (5 bullets max)

- **📄 eBay built a personalized user-based ranker** to sort candidate recommendations on pages where only user context exists (Home/feed/modules).  
- **📄 The model is a wide-and-deep DNN**, but with a **shallow “wide” network** (not a linear wide part) to balance memorization vs generalization for eBay’s data characteristics.  
- **📄 They improved ranking using richer user signals**, including **pretrained user/item embeddings** from a two-tower recall model and **derived freshness features** plus extra engagement events (transactions, add-to-cart).  
- **📄 They train with a pairwise loss** to jointly optimize click and purchase ordering, aiming to reduce ranking inversions.  
- **📄 Offline NDCG@12 lift vs baseline** improved from **+1% (V1)** to **+2.56% (V3)**; they also report statistically significant online metric lifts (exact Table 2 numbers not present in cached text).  

## 1. Prerequisites — concepts you need first

### 1.1 Retrieval vs ranking in recommenders

- **What it is:** Retrieval gets “a lot of plausible items” cheaply; ranking sorts those candidates with a heavier model.  
- **Why it matters here:** 📄 From the source: the post assumes candidates already exist and focuses on ranking them using user context.  
- **How it works (tiny example):**  
  💭 Assumption / hypothetical: Suppose retrieval returns 300 items. Ranking computes a score per item and sorts:
  - candidates: \([i_1,i_2,i_3]\)
  - scores: \([0.12,0.85,0.40]\)
  - shown order: \(i_2 > i_3 > i_1\)

### 1.2 What “personalization” means in a ranker

- **What it is:** Same item can score differently for different users because user features influence the score.  
- **Why it matters here:** 📄 From the source: this is a **user-based** ranker, so user features are central.  
- **How it works (tiny example):**  
  💭 Assumption / hypothetical: Two users see the same candidate item “dress X”.
  - User A (price-sensitive) gets score 0.20.
  - User B (brand-loyal) gets score 0.65.
  Same item, different rank position.

### 1.3 Wide & deep: memorization vs generalization

- **What it is:** A “deep” network learns nonlinear interactions (general patterns). A “wide” part captures simpler patterns that may be rare but important (memorization-ish).  
- **Why it matters here:** 📄 From the source: eBay uses wide & deep, but tweaks the wide side to a shallow network.  
- **How it works (tiny example):**  
  💭 Assumption / hypothetical: Suppose “user watched category=Sneakers” and “item category=Sneakers” together is very predictive.  
  - A deep MLP might learn the interaction through hidden layers.  
  - A shallow/wide part might learn a near-direct shortcut for this co-occurrence so it doesn’t get washed out.

### 1.4 Pairwise ranking loss (why it matches “ordering”)

- **What it is:** Train on preferences between two items for the same user, e.g., item C should rank above item B.  
- **Why it matters here:** 📄 From the source: they prefer pairwise to jointly learn click + purchase ordering and reduce inversions.  
- **How it works (tiny example):**  
  💭 Assumption / hypothetical: If the ground truth says \(C > B\), and the model scores \(f(C)=0.3\), \(f(B)=0.8\), that’s an inversion. Pairwise loss adds penalty encouraging \(f(C) > f(B)\).

### 1.5 NDCG@k (offline metric for ranked lists)

- **What it is:** NDCG rewards placing relevant items higher, with a logarithmic discount by rank; “@12” means only top 12 positions matter.  
- **Why it matters here:** 📄 From the source: they evaluate offline with NDCG and report NDCG@12 lifts across V1/V2/V3.  
- **How it works (tiny example):**  
  💭 Assumption / hypothetical: Suppose top-3 relevance grades are \([3,2,0]\) (purchase=3, click=2, none=0). Putting the “3” first yields higher DCG than putting it third; NDCG normalizes by the ideal ordering.

### 1.6 Implicit-feedback labels are biased (position + exposure)

- **What it is:** Clicks/purchases depend on what was shown and where, not only relevance.  
- **Why it matters here:** 📄 From the source: training data is generated from implicit feedback from prior recommender results, which implies exposure bias.  
- **How it works (tiny example):**  
  💭 Assumption / hypothetical: If item X is always shown at position 1, it gets more clicks than the same item at position 10, even if intrinsic relevance is equal. Ranking models must handle this carefully (sampling, weighting, or counterfactual techniques).

## 2. The problem

### Context and requirements

- **📄 From the source:** eBay needs personalized recommendations in user-context-only settings: Home page, standalone feed, modules driven by user shopping behavior.  
- **📄 From the source:** The system should rank **hundreds of candidates** while considering user shopping experience and platform objectives.  
- **📄 From the source:** The ranker should optimize for engagement and conversions (click and purchase signals).  
- **📄 From the source:** Privacy matters; users can opt out via AdChoice.

### Previous approach and why it broke

- **📄 From the source:** The baseline was a **heuristic blending strategy** (non-ML).  
- **🧠 Engineering knowledge:** Heuristics struggle because:
  - they can’t model high-order interactions (user × item × context),
  - they don’t adapt quickly to shifts in user taste,
  - they can’t trade off multiple objectives (click vs purchase) cleanly.

### Why the new solution is necessary

- **📄 From the source:** Deep models can better leverage user sequential behavior, reuse pretrained embeddings, and support multi-task optimization of multiple engagement signals.  
- **🧠 Engineering knowledge:** Ranking is ultimately about **relative ordering** within a slate; the learning objective should reflect that (hence pairwise).

## 3. The solution at a glance

```mermaid
flowchart LR
  subgraph Funnel["Personalized recommendations funnel"]
    U["User context\n(recent views/searches/watches)\n(+ opt-out check)"] --> Cand["Candidate generation\n(recall)"]
    Cand --> Feat["Feature builder\n(user + item + cross features)"]
    Feat --> Ranker["Wide + deep ranker\n(pairwise-trained)"]
    Ranker --> Sort["Sort by score\n(top-N shown)"]
  end
```

📄 From the source: eBay’s solution is a **wide & deep** ranker that uses richer user features (including pretrained embeddings and explainable derived features) and is trained with a **pairwise loss** so it can learn the correct ordering for click and purchase at the same time.

## 4. How it works — step by step

### Running example (one user, three candidate items)

We’ll use the blog’s “price sensitivity” intuition and make it concrete.

💭 Assumption / hypothetical: A user has recently viewed several **dresses** around \(\$50\)–\(\$70\), and tends to click cheaper items when other similar items are present.

We need to rank three candidates:

- **Item D**: dress, price \(\$60\)  
- **Item E**: dress, price \(\$80\)  
- **Item F**: dress, price \(\$45\)

We’ll show how the **same item** can move in the ranking when we add **personalized user features**.

### Step-by-step: training vs serving (what happens where)

1. **(Offline, training) Build training examples from logs**  
   📄 From the source: training data is generated using **implicit feedback** from previous recommender results.  
   🧠 Engineering knowledge: each impression produces:
   - user context snapshot,
   - candidate item features,
   - labels such as clicked / purchased.

2. **(Offline) Transform raw inputs into model features**  
   📄 From the source: continuous features may be bucketed; features are numeric or embeddings.  

3. **(Offline) Train a wide+deep model with pairwise loss**  
   📄 From the source: deep part (MLP) + shallow wide network; concatenate outputs; compute final score \(f(x)\); train with pairwise loss.

4. **(Offline) Export model for serving**  
   📄 From the source: training runs on **Krylov** with **Airflow**, then exports **TorchScript**.

5. **(Online, serving) Generate candidates + features per request**  
   📄 From the source: the recommendations backend generates candidates and features, encodes them, and sends them to the GPU inference platform.

6. **(Online) Score and sort**  
   📄 From the source: the backend ranks items by the model’s scores and returns them.

### Recreated Figure 3 (offline training ↔ online inferencing dataflow)

```mermaid
flowchart TB
  subgraph Offline["Offline training"]
    Logs["Recommendation impressions + user actions\n(implicit feedback labels)"] --> ETL["Training data builder\n(join user context, item features,\npretrained embeddings)"]
    ETL --> Train["Train wide+deep ranker\n(pairwise loss, multi-task signals)"]
    Train --> TS["Export TorchScript model"]
  end

  subgraph Online["Online inferencing"]
    UI["eBay page request\n(user context)"] --> Backend["Recs backend\n(Spring Boot / Java / Scala)"]
    Backend --> Feat2["Candidate gen + feature build\n(encode batch)"]
    Feat2 --> GPU["GPU inferencing platform\n(TorchScript ranker)"]
    GPU --> Backend
    Backend --> UI
  end

  TS --> GPU
```

### Sequence diagram (one request)

```mermaid
sequenceDiagram
  participant Page as eBay page
  participant BE as Recs backend
  participant GP as GPU inference

  Page->>BE: Request personalized module (user context)
  BE->>BE: Retrieve candidates + build features (batch)
  BE->>GP: Score candidates with ranker
  GP-->>BE: Scores f(x) per candidate
  BE->>BE: Sort candidates by score
  BE-->>Page: Return ranked items
```

### Worked example: scores before vs after personalization

We’ll use a simple scoring model to illustrate the **directional effect** of personalization.

#### Step A — “non-personalized” scoring (item-only)

💭 Assumption / hypothetical: a simplistic item-only score might reward “higher price” as a proxy for perceived quality:

\[
f_\text{item}(x) = 0.01 \cdot \text{price}
\]

Compute:

| Item | Price | \(f_\text{item}\) | Rank (item-only) |
|---|---:|---:|---:|
| E | 80 | 0.80 | 1 |
| D | 60 | 0.60 | 2 |
| F | 45 | 0.45 | 3 |

#### Step B — Personalized scoring (user × item interaction)

📄 From the source: the model uses user behavior (views/searches/watches; plus transactions/add-to-cart) to score items, and pairwise training helps learn preferences like price sensitivity.

💭 Assumption / hypothetical: add a user feature “price sensitivity” \(s_u\in[0,1]\) and penalize deviation from the user’s preferred price \(p_u\):

\[
f_\text{pers}(u,i) = 0.50 + 0.01\cdot \text{price}_i - 0.02 \cdot s_u \cdot |\text{price}_i - p_u|
\]

Let user has \(p_u = 55\) and \(s_u = 1.0\). Then:

Compute:

| Item | Price | \(|price - 55|\) | \(f_\text{pers}\) |
|---|---:|---:|---:|
| D | 60 | 5 | \(0.50 + 0.60 - 0.10 = 1.00\) |
| E | 80 | 25 | \(0.50 + 0.80 - 0.50 = 0.80\) |
| F | 45 | 10 | \(0.50 + 0.45 - 0.20 = 0.75\) |

Final personalized ranking (higher score first):

| Item | \(f_\text{pers}\) | Rank (personalized) |
|---|---:|---:|
| D (\$60) | 1.00 | 1 |
| E (\$80) | 0.80 | 2 |
| F (\$45) | 0.75 | 3 |

Now apply the blog’s key intuition: “D vs E depends on whether F is present.” Pairwise training sees comparisons among items shown together, not just item labels in isolation.

💭 Assumption / hypothetical: Add a *relative* “cheapest-on-page” feature:
- `is_cheapest_in_slate(i)` = 1 if item \(i\) is cheapest among \(\{D,E,F\}\), else 0.

And modify:
\[
f_\text{pers2}(u,i) = f_\text{pers}(u,i) + 0.30 \cdot s_u \cdot is\_cheapest\_in\_slate(i)
\]

Then:

| Item | Cheapest? | \(f_\text{pers2}\) | Rank |
|---|---:|---:|---:|
| F (\$45) | 1 | \(0.75 + 0.30 = 1.05\) | 1 |
| D (\$60) | 0 | 1.00 | 2 |
| E (\$80) | 0 | 0.80 | 3 |

**Takeaway:** 💭 Assumption / hypothetical: personalization can change ordering because the score depends on user-specific features and sometimes slate context features; pairwise objectives are designed to learn these relative preferences from what the user chose *given what else was shown*.

## 5. Deep dive — internals

### 5.1 Training data: what’s a “row” for a ranker?

In simple terms: **a training example is “user context + candidate item + label,” often grouped into slates so you can create preference pairs.**

📄 From the source: training data is generated using implicit feedback from prior recommender results (clicks/purchases etc.).

🧠 Engineering knowledge: a practical data model looks like:

| Field | Example | Type |
|---|---|---|
| `request_id` | `r123` | group key for one impression event |
| `user_id` | `u42` | user identifier |
| `candidates` | `[{item_id, features, label}, ...]` | list/slate |
| `label_clicked` | 0/1 | implicit feedback |
| `label_purchased` | 0/1 | implicit feedback |
| `position` | 1..N | where it was shown (bias!) |

**How pairwise training uses this.**  
🧠 Engineering knowledge: for one request/slate, you create pairs:
- purchased vs clicked, purchased vs not-clicked, clicked vs not-clicked
so “purchase > click > none” becomes multiple pair constraints.

### 5.2 Feature transformation: numeric + embeddings (and bucketing)

In simple terms: **you take raw categorical/continuous signals and turn them into tensors the model can consume: dense numbers and dense vectors.**

📄 From the source: inputs are transformed; continuous features may be bucketed into categorical features; deep model consumes numeric + embedding features.

Example transformation (tiny):

| Raw feature | Example | Transform | Model input |
|---|---:|---|---|
| price | 63.20 | bucketize into bins | embedding lookup `price_bucket_emb` |
| days since last view of category | 2.5 | keep numeric | float `freshness_days` |
| category_id | 123 | embedding lookup | vector `category_emb` |

### 5.3 Recreated Figure 2: wide + deep ranker (with shallow wide)

In simple terms: **two sub-networks compute representations from the same features, then their outputs are concatenated to produce the final ranking score.**

📄 From the source: deep part is fully connected; wide part is a shallow network; outputs are concatenated and transformed to final score \(f(x)\).

```mermaid
flowchart TD
  X["Transformed features\n- numeric cross features\n- embedding features\n- pretrained user/item embeddings\n- derived freshness features"] --> DeepIn["Deep inputs"]
  X --> WideIn["Wide inputs"]

  DeepIn --> DNN["Deep network (MLP)\nmultiple hidden layers + nonlinearity"]
  WideIn --> SNN["Shallow network\n(wide replacement)"]

  DNN --> Cat["Concatenate\n[deep_out ; wide_out]"]
  SNN --> Cat
  Cat --> Score["Final scoring layer\nf(x)"]
```

### 5.4 Deep structure: modeling user–item interactions

In simple terms: **the deep network learns nonlinear combinations like “user recently viewed X” AND “candidate is like X” AND “price fits the user.”**

📄 From the source: numeric features represent relationships between user historical behaviors and the candidate item; embedding-based features come from sparse/categorical features; they are concatenated and passed through hidden layers.

🧠 Engineering knowledge: typical deep features for user-based ranking include:
- similarity between candidate and recently viewed items (embedding similarities),
- category overlap counts,
- price difference vs user’s historical price distribution,
- recency features (time since last similar interaction),
- session intent features (recent search terms).

**Worked micro-example: one hidden layer combining features**  
💭 Assumption / hypothetical: define three numeric features for one user–item pair:

| Feature | Meaning | Value |
|---|---|---:|
| \(x_1\) | user–item embedding dot product | 0.60 |
| \(x_2\) | price difference (user pref − item price), normalized | -0.20 |
| \(x_3\) | freshness (days since user viewed similar), normalized | 0.30 |

Let a tiny MLP be:
\[
h = ReLU(Wx + b), \quad f(x)= w^\top h
\]
with:
\[
W=
\begin{bmatrix}
2 & 1 & -1 \\
-1 & 0 & 1
\end{bmatrix},
\quad
b=
\begin{bmatrix}
0 \\
0.1
\end{bmatrix},
\quad
w=
\begin{bmatrix}
1 \\
0.5
\end{bmatrix}
\]

Compute:
- \(Wx+b = [(2)(0.60)+(1)(-0.20)+(-1)(0.30),\; (-1)(0.60)+(0)(-0.20)+(1)(0.30)+0.1]\)  
  \(= [0.70,\; -0.20]\)
- \(h = ReLU([0.70,-0.20]) = [0.70, 0]\)
- \(f(x)= 1\cdot 0.70 + 0.5\cdot 0 = 0.70\)

**Interpretation:** the model learned a nonlinear interaction where embedding affinity (\(x_1\)) can dominate, while price/freshness can change pre-activations and therefore the final score.

### 5.5 Wide structure: why a shallow network (not linear)

In simple terms: **eBay wanted some memorization-like behavior without relying on huge sparse ID cross features, so they used a small shallow net to preserve strong signals.**

📄 From the source: memorization is useful for ID co-occurrence, but eBay’s setting has many single-quantity items and variable user visit frequency, so memorizing IDs helped less; deep generalization can weaken strong sequence features; adding a shallow network improved performance.

🧠 Engineering knowledge: a shallow network can act as:
- a “less-smoothing” path (fewer nonlinear layers),
- a way to keep certain features closer to the output,
- a compromise between linear wide (very sparse, huge) and deep MLP (may overgeneralize).

**Worked micro-example: “direct path” for a strong sequence signal**  
💭 Assumption / hypothetical: imagine one binary feature:
- \(z=1\) if the user viewed the candidate’s category in the last 10 minutes, else 0.

Suppose:
- deep path (after many layers) ends up contributing only \(+0.05\cdot z\) (signal got diluted),
- shallow wide path contributes \(+0.40\cdot z\) (signal stays strong).

Then for two candidates that are otherwise equal:

| Candidate | \(z\) | Deep contribution | Shallow-wide contribution | Total delta |
|---|---:|---:|---:|---:|
| item with very recent category view | 1 | +0.05 | +0.40 | +0.45 |
| item without recent category view | 0 | 0 | 0 | 0 |

**Interpretation:** a shallow “wide” path can make high-precision recency/sequence features survive to the final score, matching the source’s motivation.

### 5.6 Pretrained embedding features: joining two-tower recall embeddings

In simple terms: **another model has already learned a good “user vector” and “item vector”; the ranker reuses them as high-signal dense features.**

📄 From the source: they use a previously developed two-tower personalized recall model to generate user/item embeddings as ranking features:
1) user tower consumes latest browsing activities (views/clicks and search events, limited to those types),  
2) item tower produces candidate item embedding,  
3) join embeddings into training data by `user_id` and `item_id`.

Worked example (tiny, illustrative):

💭 Assumption / hypothetical: user embedding \(e_u \in \mathbb{R}^3\), item embedding \(e_i \in \mathbb{R}^3\).

| Entity | Embedding |
|---|---|
| user \(u\) | \(e_u=(0.2,0.7,0.1)\) |
| item D | \(e_D=(0.1,0.8,0.0)\) |
| item E | \(e_E=(0.9,0.1,0.1)\) |
| item F | \(e_F=(0.2,0.6,0.2)\) |

Then a simple interaction feature could be a dot product (or cosine):
- \(e_u\cdot e_D = 0.58\) (high)  
- \(e_u\cdot e_E = 0.26\) (lower)  
- \(e_u\cdot e_F = 0.48\)

🧠 Engineering knowledge: even if the ranker’s final scoring network is complex, feeding \(e_u\) and \(e_i\) gives it a strong “prior” about user–item affinity learned from large-scale retrieval training.

### 5.7 Derived features: freshness and richer behavior signals

In simple terms: **add interpretable features that capture “how recently the user cared about something like this,” and include more event types so the model sees stronger intent.**

📄 From the source: they added freshness features from recently viewed items to measure decay of interest in the candidate; they also used transactions and add-to-cart to enrich user information.

Concrete derived feature examples:

| Derived feature | Meaning |
|---|---|
| `min_days_since_view_same_category` | interest recency in category |
| `count_views_similar_items_7d` | intensity of recent interest |
| `has_transaction_in_category_30d` | stronger signal than a view |
| `has_add_to_cart_similar_7d` | strong mid-funnel intent |

### 5.8 Pairwise loss: what it is and how it uses click + purchase together

In simple terms: **the model learns “item C should score higher than item B” (purchase > click), not just “item B is clicked.”**

📄 From the source: they use pairwise loss to optimize click and purchase at the same time; goal is to minimize inversions.

#### What the blog shows vs what we can reconstruct

- 📄 From the source: they define a loss function and a “predicted pairwise score,” and refer to \(f(x)\) as the model prediction score per item.  
- 📄 From the source: the rendered equations are missing in the cached text, so the exact formula as written in the blog cannot be quoted here.  
- 🧠 Engineering knowledge: a standard pairwise setup consistent with their narrative is **logistic pairwise loss on score differences**.

#### A standard pairwise logistic loss (compatible with their description)

💭 Assumption / hypothetical (formula, not eBay-specific): for a user \(u\) and two candidate items \(i\) and \(j\),
- model score for an item: \(f(x_{u,i})\)  
- pairwise score difference: \(\Delta_{ij} = f(x_{u,i}) - f(x_{u,j})\)  
- preference label: \(y_{ij}=1\) if \(i\) should rank above \(j\), else 0

Then:
\[
L_{ij} = - y_{ij}\log \sigma(\Delta_{ij}) - (1-y_{ij})\log(1-\sigma(\Delta_{ij}))
\]
where \(\sigma(z)=\frac{1}{1+e^{-z}}\).

**How this encodes “purchase > click > none.”**  
📄 From the source: if C purchased, B clicked, A not clicked, create constraints:
- \(C>B\), \(C>A\), \(B>A\)  
and sum \(L_{CB}+L_{CA}+L_{BA}\).

**Worked micro-example: computing one pairwise loss term**  
💭 Assumption / hypothetical: suppose for one user we have a ground-truth preference \(i>j\) (so \(y_{ij}=1\)):
- \(f(x_{u,i}) = 0.20\)
- \(f(x_{u,j}) = 0.60\)

Then \(\Delta_{ij} = 0.20-0.60=-0.40\), \(\sigma(\Delta_{ij}) \approx 0.401\).  
Loss:
\[
L_{ij} = -\log(\sigma(\Delta_{ij})) \approx -\log(0.401)\approx 0.915
\]

If the model fixes the inversion so \(f(x_{u,i})=0.80\), \(f(x_{u,j})=0.60\), then \(\Delta_{ij}=+0.20\), \(\sigma(\Delta_{ij})\approx 0.550\), and:
\[
L_{ij}\approx -\log(0.550)\approx 0.598
\]

**Interpretation:** increasing the preferred item’s score reduces loss, which operationalizes the “minimize inversions” story from the source.

### 5.9 Offline iterations: what changed in V1 vs V2 vs V3

In simple terms: **they iterated from a heuristic baseline to deep-only, then added better user features, then added the shallow-wide path.**

📄 From the source: baseline is heuristic blending; V1 deep-only; V2 adds novel features but no wide; V3 adds both optimized features and upgraded model structure.

Recreated summary table (numbers are from the text we have):

| Version | What changed | Offline result reported |
|---|---|---|
| Baseline | heuristic blending | baseline |
| V1 | deep-only + common features | 📄 NDCG@12 **+1%** vs baseline |
| V2 | adds novel features (pretrained embeddings + derived features) but no wide | 📄 NDCG@12 **+1.86%** vs baseline |
| V3 | V2 features + shallow-wide + deep | 📄 NDCG@12 **+2.56%** vs baseline |

### 5.10 Online inferencing: what runs where (CPU vs GPU)

In simple terms: **the backend builds a batch of candidate feature vectors, GPUs score them, CPUs sort and return results.**

📄 From the source: model trained on Krylov via Airflow, exported to TorchScript, deployed to GPU inferencing; requests go to Spring Boot/Java/Scala backend; backend encodes candidates+features; sends to GPU platform; sorts by scores; returns results.

🧠 Engineering knowledge: the division of labor is typically:
- CPU backend: candidate retrieval, feature joins, batching, request orchestration
- GPU inference: dense model forward pass for a batch of candidates
- CPU backend: sorting, business rules, formatting response

```mermaid
flowchart LR
  Req["Page request\n(user context)"] --> BE["Recs backend\nCPU"]
  BE --> Cand["Candidate gen\nCPU"]
  Cand --> Feat["Feature joins + encoding\nCPU"]
  Feat --> Inf["TorchScript ranker inference\nGPU service"]
  Inf --> BE
  BE --> Sort["Sort / post-process\nCPU"]
  Sort --> Resp["Ranked items\nresponse"]
```

**Concrete “what runs where” table**

| Step | Component | Typical runtime |
|---|---|---|
| Candidate generation | backend service | CPU |
| Feature lookups / joins | backend + feature stores | CPU + network |
| Model forward pass | GPU inferencing platform | GPU |
| Sorting / final formatting | backend service | CPU |

## 6. Scaling & performance math

The post does not provide QPS, candidate counts, feature dimensions, or GPU specs for this ranker. This section shows how you would reason about it, with assumptions clearly marked.

### Batch size and GPU utilization

💭 Assumption / hypothetical: per request you rank \(N=300\) candidates. If the model forward pass costs ~\(t=0.02\) ms per candidate on GPU when batched, then GPU compute per request is roughly:
\[
300 \times 0.02\text{ ms} = 6\text{ ms}
\]

🧠 Engineering knowledge: ranking is often dominated by:
- feature fetch / joins (cache + RPC),
- serialization/encoding,
- network hops to GPU service,
- and tail latency across microservices.

### Why “user feature richness” can be the bottleneck

💭 Assumption / hypothetical: if you need to compute “similarity to last 50 viewed items” for each candidate, that’s \(300 \times 50 = 15{,}000\) comparisons per request.

🧠 Engineering knowledge: the real bottleneck often becomes **feature computation and joins**, not the model forward pass. That’s why:
- you cache user embeddings,
- you precompute item embeddings/features,
- you batch candidates into one inference call.

### What changes at 10× / 100×

🧠 Engineering knowledge:
- At 10× traffic, the GPU inference service can scale horizontally if models are stateless, but **feature stores** and **backend CPU** may become the constraint.  
- At 100×, you usually need:
  - stricter caching,  
  - smaller candidate sets or staged ranking (light model → heavy model),  
  - and careful backpressure/timeouts to protect tail latency.

## 7. Design decisions & alternatives

### Pairwise vs pointwise vs listwise (tradeoffs)

| Objective type | Optimizes | Pros | Cons | When to choose |
|---|---|---|---|---|
| Pointwise | per-item click/purchase probability | simple; easy labels | may not reflect ordering; sensitive to slate context | when you truly need calibrated probabilities |
| Pairwise | relative order for item pairs | matches ranking; reduces inversions | needs pair construction; can amplify bias | when “ordering” is the product requirement |
| Listwise | whole slate ordering | closest to ranked output | harder to train; more compute | when you have enough data and need best ranking quality |

📄 From the source: eBay picked **pairwise** now, and mentions **listwise** as future improvement.

### “Shallow wide network” vs classic wide linear model

| Choice | Why it might help | Why it might not |
|---|---|---|
| Wide linear | memorizes sparse crosses (e.g., user_id × item_id) | requires frequent IDs; huge feature space |
| Shallow net (eBay’s choice) | keeps strong features close to output without massive sparse crosses | still needs good feature design; may overfit without care |

📄 From the source: eBay states memorizing ID co-occurrence helped less due to many single-quantity items and varying user visit frequency; shallow wide improved performance.

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| User opts out (AdChoice) | opt-out flag / consent service | must not personalize | serve non-personalized ranking or default module | strict privacy gating + audits |
| Training/serving skew (feature mismatch) | offline vs online metric drift; feature sanity checks | degraded relevance | roll back model; fix feature pipeline | version features; schema checks |
| Feedback-loop bias | offline eval inconsistent; popularity concentration | homogenized recs | reweight sampling; add exploration | counterfactual eval; debiasing |
| GPU inference saturation | queueing latency; GPU utilization | high tail latency | autoscale; shed load | batching; circuit breakers |
| Feature store latency | p95/p99 in feature calls | slow modules | fall back to cached/default features | caching; precompute user embeddings |
| Cold-start user | missing history | weak personalization | use popular / contextual defaults | hybrid strategy (contextual + user-based) |

## 9. Critical evaluation

### Strengths

- **📄 From the source:** The design explicitly targets **user-based** ranking, reusing pretrained embeddings and adding explainable derived features.  
- **📄 From the source:** Pairwise objective aligns with ranking and supports learning a preference ordering that includes both click and purchase signals.  

### Weaknesses / hidden assumptions (not stated in the post)

- **🧠 Engineering knowledge:** Implicit feedback from prior recommenders is biased by exposure and position; pairwise losses can inherit this bias unless mitigated.  
- **🧠 Engineering knowledge:** Using user/item embeddings from a separate two-tower model can create coupling: if the recall embedding distribution shifts, the ranker’s feature distribution shifts too.  
- **📄 From the source:** They mention RNN-based sequence modeling as a capability of deep models, but do not specify whether an RNN is actually used; be cautious inferring exact architecture details beyond “wide & deep DNN.”

### Potential improvements (consistent with their direction)

- **📄 From the source:** extend to additional engagement labels and consider listwise losses.  
- **🧠 Engineering knowledge:** Also consider:
  - calibrated multi-objective optimization (click vs purchase vs long-term value),
  - explicit position-bias correction in training/evaluation,
  - guardrails for diversity and freshness.

## 10. Interview angle (Staff / Principal)

### How to present this design in an interview

- Start with the **funnel**: candidate generation retrieves items; ranking sorts hundreds using user context.  
- Call out the core technique choices: **wide+deep**, **pretrained embedding features**, **pairwise loss** for ordering.  
- Distinguish **training vs serving** clearly (offline logs → trained TorchScript; online backend → GPU inference → sorting).  
- Mention privacy: **opt-out must be enforced**.

### Follow-up questions (with model answers)

1) **How do you create pairwise training pairs when you have click and purchase labels?**  
<details><summary>Answer</summary>
📄 From the source: the intent is purchase > click > none.  
🧠 Engineering knowledge: within each slate/request (or session window), create ordered preferences like purchased > clicked, purchased > unclicked, clicked > unclicked, then apply a pairwise loss over score differences.  
</details>

2) **Why might pairwise outperform pointwise for ranking?**  
<details><summary>Answer</summary>
📄 From the source: because user interaction is contextual and the goal is correct relative ordering, not label prediction.  
🧠 Engineering knowledge: pointwise labels are confounded by what else was shown and position; pairwise focuses on the ordering signal and directly penalizes inversions.  
</details>

3) **What’s the operational advantage of exporting TorchScript?**  
<details><summary>Answer</summary>
📄 From the source: they export TorchScript for deployment to the GPU inferencing platform.  
🧠 Engineering knowledge: TorchScript enables a stable, language-agnostic-ish artifact for high-performance serving, with fewer Python dependencies in production.  
</details>

4) **Where does latency come from in online ranking?**  
<details><summary>Answer</summary>
📄 From the source: backend builds features, calls GPU inference, sorts results.  
🧠 Engineering knowledge: feature computation + joins, network hop to inference, GPU queueing, and backend sorting/formatting. Batching candidates into one GPU call is critical.  
</details>

5) **How do pretrained user/item embeddings help the ranker?**  
<details><summary>Answer</summary>
📄 From the source: the recall model learns implicit representations of users and items, and provides knowledge to ranking.  
🧠 Engineering knowledge: they act as dense “priors” capturing long-range behavior patterns, improving generalization and reducing the need for the ranker to relearn everything from scratch.  
</details>

### Common mistakes

- Confusing **retrieval** with **ranking** (and trying to solve everything with one stage).  
- Treating implicit feedback labels as unbiased truth without addressing exposure/position bias.  
- Forgetting to describe **serving details** (batching, GPU queueing, feature caching) and focusing only on model architecture.  

## 11. Key insights & reusable patterns

- **Pairwise objectives match ranking problems** because the product output is an ordering.  
- **Reuse pretrained embeddings as features** to inject rich behavioral knowledge into downstream rankers.  
- **Architect training/serving boundaries explicitly** (Airflow → TorchScript → GPU inference), so iteration and rollback are operationally safe.  
- **Feature engineering still matters** even with deep models; derived, explainable features can move metrics materially.  

## 12. Common misconceptions

- “If you predict click probability accurately, ranking will be optimal.”  
  - 🧠 Engineering knowledge: not necessarily, because ranking depends on *relative* order within a slate and user choice is contextual.  
- “Wide & deep always means a sparse linear wide part.”  
  - 📄 From the source: eBay used a **shallow network** instead of a wide linear model due to their data characteristics.  
- “Personalization is just adding `user_id`.”  
  - 📄 From the source: eBay emphasizes sequential behavioral features, pretrained user embeddings, and derived freshness features—not just IDs.  

## 13. Revision cheat sheet

- **Pipeline**: retrieval → feature building → wide+deep ranker → sort → show.  
- **Core features**: user behavior sequence signals + pretrained user/item embeddings + derived freshness features.  
- **Objective**: pairwise loss to reduce inversions and learn purchase > click > none ordering.  
- **Offline metric**: NDCG@12 lift (V1 +1%, V2 +1.86%, V3 +2.56% vs baseline).  
- **Serving**: Krylov/Airflow training → TorchScript → GPU inference; backend batches candidates and sorts scores.  

## 14. Self-test questions

1) Why does a user-based ranker matter on a homepage/feed?  
<details><summary>Answer</summary>
📄 From the source: there may be no input item context, so the system must rely on user context (recent views, searches, watches) to pick and order items.  
</details>

2) What is the key difference between pointwise and pairwise training?  
<details><summary>Answer</summary>
Pointwise predicts a label per item. Pairwise learns relative order by comparing two items for the same user and penalizing inversions (often via a loss on score differences).  
</details>

3) How can one model “optimize click and purchase at the same time”?  
<details><summary>Answer</summary>
📄 From the source: encode a preference ordering like purchase > click > none and train pairwise comparisons across these levels. Multi-task architectures can also share bottom layers while predicting multiple signals.  
</details>

4) Why might memorizing user_id × item_id not help much at eBay?  
<details><summary>Answer</summary>
📄 From the source: many items are single-quantity and users have varying visit frequency, so repeated co-occurrences needed for memorization are rarer; they found limited gains from ID memorization.  
</details>

5) What is one operational risk when using pretrained embeddings as ranker features?  
<details><summary>Answer</summary>
🧠 Engineering knowledge: distribution shift/version mismatch—if the recall embedding model changes, the ranker sees different feature distributions and quality can regress unless versions are coordinated and monitored.  
</details>

6) What does NDCG@12 measure that plain accuracy does not?  
<details><summary>Answer</summary>
NDCG@12 evaluates the quality of the *top of a ranked list*, rewarding placing highly relevant items earlier and discounting lower ranks; it’s designed for ranking evaluation rather than per-item classification accuracy.  
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Title + authors + date | Personalized user-based ranking model, authors Yingji Pan, Bing Zhou, Yuri M. Brovman (Oct 3, 2023) | 📰 intro; header |
| Motivation | Rankers sort candidates to improve engagement/loyalty | 📰 “What this post is about” |
| Shift to personalization | Industry shift from contextual to personalized; user-only contexts exist | 📰 “Where it fits”; §2 |
| Pipeline | Retrieve candidates then rank by predicted click/purchase | 📰 “Where it fits”; §3; §4 |
| Privacy note | Users can opt out via AdChoice | 📰 “Privacy constraint”; §8 |
| Figure 1 | Contextual vs user-based personalization example | 📰 contextual vs personalized; Keywords |
| Model structure intro | Wide & deep network; user features important; can use RNN; share bottom for multi-task; leverage pretrained embeddings | 📰 “What they built”; §5.3–5.6 |
| Feature transformation | Raw inputs to numeric/embedding; bucketing | 📰 “How features enter”; §5.2 |
| Deep structure | Numeric + embedding features concatenated; hidden layers | 📰 “How features enter”; §5.4 |
| Wide structure motivation | Memorization via IDs less useful; deep generalization may weaken some user sequence features; shallow network improves | 📰 “What they built”; §5.5; §7 |
| Join deep+wide outputs | Concatenate outputs and transform to final score \(f(x)\) | §5.3 diagram + text |
| Feature engineering overview | Two special types: pretrained embeddings + derived features | 📰 “Two feature-engineering improvements”; §5.6–5.7 |
| Pretrained embeddings steps | Use two-tower recall model to generate user/item embeddings; join by user_id/item_id | §5.6 |
| Derived features example | Freshness features for interest decay | 📰 “Derived features”; §5.7 |
| Add more user events | Add transactions and add-to-cart to enrich training data | 📰 “Derived features”; §5.7 |
| Loss function motivation | Pairwise > pointwise; optimize click + purchase; example C>B>A | 📰 “Why pairwise”; §5.8 |
| Inversions explanation | Pairwise tries to minimize inversions | 📰 “Why pairwise”; §5.8 |
| Price sensitivity example | User picks $60 over $80, but might pick $45 over $60 depending on slate | §4 worked example (personalization) |
| Loss formula | Loss function + predicted pairwise score definition (equations in blog) | §5.8 (notes about missing equation + standard form) |
| Offline eval setup | Offline ranking metrics incl. NDCG; implicit feedback training data | 📰 “Offline evaluation”; §5.1; §1.6 |
| Table 1 experiments | Baseline heuristic; V1 deep; V2 features no wide; V3 features+wide | 📰 “Offline evaluation”; §5.9 |
| NDCG@12 lifts | V1 +1%, V2 +1.86%, V3 +2.56% vs baseline | 📰 “Offline evaluation”; §5.9; §13 |
| Online inferencing figure | Offline training + online serving dataflow | §4 “Recreated Figure 3” |
| Online steps 1–6 | Krylov + Airflow training; export TorchScript; deploy GPU inference; backend request flow; scoring + ranking | 📰 “How they serve online”; §4; §5.10 |
| A/B tests | Statistically significant lift + increased ads revenue; tested on Listing + Home; launched after results | 📰 “Online experiment results”; §5.10 |
| Table 2 | CTR and PTR results for V1 on Home and View Item pages | 📰 “Online experiment results” (numbers missing); Keywords (CTR/PTR) |
| Summary | Adopted deep+wide; optimize click+purchases; improved via features; launched on View Item + Home | 📰 “Summary”; TL;DR |
| Future work | More labels; upgrade pairwise to listwise | 📰 “Where they’re going next”; §7; §9 |
| Acknowledgements | List of contributors thanked | Mentioned implicitly here (non-technical); end of 📰 |

## References

- eBay Innovation. [Evolving Recommendations: A Personalized User-Based Ranking Model](https://innovation.ebayinc.com/stories/evolving-recommendations-a-personalized-user-based-ranking-model/). Oct 3, 2023.  
