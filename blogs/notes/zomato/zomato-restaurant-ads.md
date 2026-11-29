# Zomato Restaurant Ads (Promoted Listings) — Explained

> **Source:** [Powering restaurant ads on Zomato via Machine Learning](https://www.zomato.com/blog/powering-restaurant-ads-on-zomato/) · Zomato ML Team · August 16, 2022  
> **Related sources used:**  
> - Learn-to-rank background: [From RankNet to LambdaRank to LambdaMART: An Overview (Burges, 2010)](https://www.microsoft.com/en-us/research/wp-content/uploads/2016/02/MSR-TR-2010-82.pdf)  
> - XGBoost ranking: [XGBoost “Learning to Rank” tutorial](https://xgboost.readthedocs.io/en/latest/tutorials/learning_to_rank.html), [XGBoost ranking parameters](https://xgboost.readthedocs.io/en/latest/parameter.html)  
> - Ranking metrics: [Cumulated gain-based evaluation of IR techniques (Järvelin & Kekäläinen, 2002)](https://faculty.cc.gatech.edu/~zha/CS8803WST/dcg.pdf), [Stanford CS276 evaluation handout (MRR)](https://web.stanford.edu/class/cs276/handouts/EvaluationNew-handout-1-per.pdf)  
> - Model registry: [MLflow Model Registry docs](https://mlflow.org/docs/latest/model-registry/)  
> **Access notes:** Fully accessible via the source URL above.  
> **Reading time:** ~55 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

**Who and what.** Zomato’s Machine Learning team explains how they improved **restaurant ads** (promoted listings) ranking. The key goal is to make promoted restaurant recommendations feel relevant to each user/session while still giving promoted restaurants adequate visibility.

**The problem they started with.** Their baseline ranked promoted restaurants using heuristics / a hand-built utility function. That approach struggled because:
- relevance depends on many factors (dish preference, promo-code sensitivity, dietary preference, affordability, meal time, weekday/weekend),
- feature interactions are complex (it’s not realistic to hardcode all combinations),
- user preferences vary significantly, so a global rule set tends to be brittle.

**The key reframing: promoted ranking as “Learning to Rank.”** They treat:
- a user + session context (home feed browsing or dish search) as the **query**,
- candidate promoted restaurants as the **documents**,
- the model’s job as learning the right **ordering** from historical sessions.

**How they build training data from sessions (their labeling).**
1. They pull sessions from the past few weeks. Each session becomes one training instance.
2. For an instance to count, there must be meaningful interaction with restaurant tabs (clicking, browsing menu, ordering).
3. The restaurant the customer actually orders from is labeled **1** (positive).
4. Restaurants shown but not ordered are labeled **0** (negatives).
5. Because there are many negatives per positive, they use a focused negative-sampling strategy: take **\(M\)** negative samples “above” the positive restaurant and **\(N\)** negative samples “below” it in the shown list (they tried random negatives too, but “top-\(M\) and bottom-\(N\)” worked better).

**Which learning-to-rank approach worked best for them.** They compared the three common families:
- **Pointwise** (predict a relevance score per document),
- **Pairwise** (learn relative ordering by minimizing inversions between pairs),
- **Listwise** (optimize over lists, often tied to metrics like NDCG/MAP).

They report that **pairwise** performed best in their tests:
- **Accuracy@5** for the pairwise approach was **14% better than pointwise** and **8% better than listwise**.

**How they evaluate offline (and reduce temporal leakage).**
- They use ranking metrics like **MRR**, **mean rank**, and **Accuracy@N** (they mention \(N \in \{1,5,8\}\)).
- They also use an **out-of-time** split: for example, train on data from the **1st–10th** of a month and test on **11th–15th** of the same month, and only proceed when the model performs adequately on this out-of-time set.

**How they deploy in production.**
1. Their models run behind an in-house ML API gateway called **Butterfly**.
2. The ranking model is deployed on **Kubernetes** behind Butterfly.
3. They use **MLflow** as a central model registry: models are logged to a Zomato MLflow server for deployment.
4. The model itself is built in **Python**, using **LambdaMART** from **XGBoost**, then converted into MLflow format for serving.
5. At request time, `ads-service` calls Butterfly, which fetches features from a **Feature Store / Profile Store**, calls the model server to get scores, then returns scores to `ads-service` for reranking and post-processing.
6. They populate the feature store using **daily and weekly Python jobs** orchestrated by **Airflow**.

**Online experimentation and what they observed.**
- They ran an A/B test across **Pan India** with a **50/50 split** between the proposed model (treatment) and the current algorithm (control).
- They report that more customers started ordering from the listing pages instead of using the search bar (interpreted as customers finding relevant restaurants faster).
- They say **CTR** and **MRR** improved (they do not publish exact deltas).
- They provide a plain-language interpretation: where customers previously found a relevant restaurant in the first **eight** recommendations, they now find it in the first **six or even less**.

**Their “next steps.”** They call out two improvement areas:
- personalization sensitivity differs by page (delivery vs homepage vs dish search), so models might need more granular training (for example, dish-specific relevance like “Dal Makhani”),
- different customer cohorts respond differently, so some cohorts may benefit from more discovery/exploration rather than pure personalization.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| **Zomato** | The consumer app/company; the system described is Zomato’s promoted restaurant ads ranking. |
| **Restaurant ads / promoted listings** | Paid placements where restaurants are promoted inside Zomato surfaces; the blog focuses on ranking them. |
| **Promoted restaurant** | A restaurant eligible to appear as an ad placement; still needs relevance ordering among promoted candidates. |
| **Organic ranking** | The non-paid ordering of restaurants/content; contrasted with promoted listings that must obey ads constraints. |
| **Candidate generation** | The stage that produces the initial set of eligible promoted restaurants for a request. |
| **Reranking** | Scoring and reordering an existing shortlist (here, promoted candidates) using a richer model and features. |
| **Learning to Rank (LTR)** | Supervised ML that learns the correct ordering of items (restaurants) for each query/context. |
| **Query–document framing** | Treating user/session context as a query and restaurants as documents, as in information retrieval. |
| **Session** | A user interaction episode (e.g., dish search or browsing) used as one training instance. |
| **Label** | The target used for training; ordered restaurant is 1, non-ordered restaurants are 0. |
| **Positive sample** | The restaurant the customer ordered from in the session (label 1). |
| **Negative sample** | Restaurants shown but not ordered in the session (label 0). |
| **Top-\(M\) / bottom-\(N\) negative sampling** | Their sampling scheme: choose \(M\) negatives above and \(N\) below the positive in the list, instead of random negatives. |
| **Pointwise LTR** | LTR approach that predicts a relevance score for each restaurant independently. |
| **Pairwise LTR** | LTR approach that learns relative ordering by comparing pairs and minimizing inversions. |
| **Listwise LTR** | LTR approach that optimizes over an entire list, often tied to ranking metrics directly. |
| **Inversion** | A ranking mistake where a less relevant item is ranked above a more relevant one. |
| **Accuracy@N** | Metric: how often the ordered restaurant appears in the top \(N\) recommendations (they use \(N=\{1,5,8\}\)). |
| **MRR (Mean Reciprocal Rank)** | Metric emphasizing early ranks: average of \(1/\text{rank}\) of the ordered restaurant across sessions. |
| **Mean rank** | Average rank position of the ordered restaurant; lower is better. |
| **Out-of-time split** | Training/testing split by time (e.g., train 1–10, test 11–15) to reduce temporal leakage. |
| **Temporal leakage** | When training “sees the future” (directly or indirectly), making offline results overly optimistic. |
| **LambdaMART** | A learn-to-rank algorithm (LambdaRank + boosted trees) used by Zomato for ranking. |
| **XGBoost** | Gradient-boosted trees library providing the LambdaMART implementation they used. |
| **Python** | The language used to implement the model and training pipeline. |
| **Butterfly** | Zomato’s in-house ML API gateway sitting in front of model servers. |
| **ML API gateway** | A service layer that standardizes calling models, fetching features, and routing traffic to model servers. |
| **Kubernetes** | Container orchestration platform where the ranking model is deployed behind Butterfly. |
| **Model server** | The runtime service that loads the trained model and returns relevance scores for candidates. |
| **MLflow** | Open-source platform used as a central model registry/versioning system for deployment. |
| **Model registry** | The system of record for model artifacts and versions; deployments reference models from here. |
| **`ads-service`** | The internal service that owns promoted candidates and calls Butterfly for reranking. |
| **Feature Store** | The serving-time system that provides model input features with consistent definitions. |
| **Profile Store** | A store of user/restaurant profile features used during scoring. |
| **Airflow** | Workflow orchestrator used to run daily/weekly feature-population jobs. |
| **ETL / feature building** | Pipeline step turning raw logs into structured features for training/serving. |
| **A/B testing** | Online experiment methodology used to measure impact on users and business metrics. |
| **Control group / treatment group (CG/TG)** | The baseline vs new-model populations in A/B tests. |
| **Pan India** | They ran the online experiment across India-wide traffic. |
| **50/50 split** | The experiment allocation: half control, half treatment. |
| **CTR (Click Through Rate)** | Fraction of impressions that lead to clicks; used as an online relevance proxy. |
| **Personalization** | Tailoring ranking to a user’s preferences (e.g., veg/non-veg preference, affordability). |
| **Customer cohort** | A segment of users that can respond differently to ranking changes (e.g., explorers vs repeat purchasers). |
| **Discovery / exploration** | Serving novel content/restaurants to broaden options; contrasted with pure personalization based on history. |

## TL;DR (5 bullets max)

- **📄 Zomato reframed “promoted restaurant ranking” as learn-to-rank:** restaurants are “documents,” a user + context is the “query,” and the model learns to score each restaurant for that query from historical sessions.
- **📄 Their labels are order-based:** ordered restaurant is positive (1), non-ordered are negative (0), with a *top-M / bottom-N* negative sampling scheme around the positive.
- **📄 They evaluated offline with ranking metrics:** MRR, mean rank, and Accuracy@N; they also used an “out-of-time” test split to reduce temporal leakage.
- **📄 They deployed LambdaMART (XGBoost) behind an internal ML gateway (“Butterfly”) on Kubernetes:** the gateway fetches features from a feature/profile store, calls the model server, then returns scores to `ads-service`.
- **🧠 The reusable pattern:** **candidate generation → ML reranking → policy/constraints post-processing** + **offline metrics → online A/B** is the standard way to evolve ads/reco ranking safely.

## 1. Prerequisites — concepts you need first

- **Promoted listings vs organic ranking**
  - **🧠 Engineering knowledge:** “Promoted restaurants” are ads inserted into recommendation/search surfaces. In most apps, the final ordering is a blend of (a) organic relevance and (b) monetization constraints (budgets, pacing, targeting, policy). This post focuses on improving *relevance among promoted candidates*.

- **Candidate generation vs reranking**
  - **🧠 Engineering knowledge:** Large-scale ranking is usually 2-stage:
    - **Candidate generation:** quickly produce a shortlist (hundreds) using cheap rules/embeddings.
    - **Reranking:** score and order that shortlist with richer features and a more expensive model.
  - **📄 From the source:** “candidate-promoted restaurants are available with `ads-service` which calls the ML API gateway for reranking.”

- **Learning to Rank (LTR)**
  - **📄 From the source:** LTR is supervised ML where you learn ordering of items (restaurants) for each query (user/context) based on past interactions (click/order).
  - **🧠 Engineering knowledge:** In practice, LTR training data is grouped by query; each group contains documents with labels (binary or graded). Loss functions are designed so *relative order* matters.

- **MRR, mean rank, Accuracy@N**
  - **📄 From the source:** Zomato tracks MRR, mean ordered rank, and Accuracy@N (N ∈ {1,5,8}).
  - **🧠 Engineering knowledge:** These are “position-sensitive” metrics: moving the relevant restaurant from rank 8 → 3 improves MRR/mean-rank even if recall is unchanged. (MRR definition is common in IR evaluation; see Stanford handout.)

- **Feature store / profile store**
  - **📄 From the source:** “The API gateway service fetches features from our Feature Store/ Profile Store.”
  - **🧠 Engineering knowledge:** A feature store is a low-latency key-value or OLAP system that serves consistent feature definitions to training and serving (the “training-serving skew” problem).

- **MLflow Model Registry**
  - **📄 From the source:** Zomato uses MLflow as a central model registry.
  - **📄 From MLflow docs:** the registry provides versioning, aliases, tags, and metadata for models; deployments often reference a stable alias (e.g., `@champion`) rather than a hardcoded version.

## 2. The problem

- **📄 From the source: baseline limitations**
  - Zomato previously ranked promoted restaurants using heuristics / utility functions.
  - That approach missed nuances like: dish preferences, promo-code sensitivity, dietary preference, affordability, meal time, weekdays.

- **📄 From the source: why this is hard**
  - Exhaustively experimenting with combinations of these factors is too time-consuming.
  - Handcrafting a single utility function that captures interactions between all factors is “not possible.”

- **🧠 Engineering knowledge: why heuristics break at scale**
  - Heuristics fail when:
    - **Feature interactions matter** (e.g., “veg-only *and* late-night *and* price-sensitive”).
    - **Data distribution shifts** (weekday vs weekend, seasonal changes).
    - **You need personalization** (per-user preferences are not a global constant).

## 3. The solution at a glance

**📄 From the source:** Treat promoted restaurant ordering as an LTR reranking problem: `ads-service` has promoted candidates and calls an ML gateway, which pulls features and calls a model server, then returns scores for reranking.

```mermaid
flowchart LR
  U["User session (query context)"] --> A["ads-service<br/>promoted candidates"]
  A --> G["ML API gateway<br/>(#quot;Butterfly#quot;)"]
  G --> FS["Feature Store / Profile Store"]
  FS --> G
  G --> MS["Model server<br/>(XGBoost LambdaMART)"]
  MS --> G
  G --> A
  A --> P["Post-processing<br/>(policy/guardrails)"]
  P --> UI["Render promoted restaurants"]

  subgraph Offline["Offline training + deployment"]
    L["Session logs"] --> ETL["ETL + feature building<br/>(Airflow jobs)"]
    ETL --> TR["Train LTR model<br/>(XGBoost)"]
    TR --> MR["MLflow Model Registry"]
    MR --> CD["Deploy to Kubernetes"]
    CD --> MS
  end
```

## 4. How it works — step by step

### Running example: a “pizza” dinner search with promoted candidates

We’ll trace one session end-to-end.

- **💭 Assumption / hypothetical:** A user opens Zomato at 8pm on a weekday and searches “pizza.”
- **📄 From the source:** The “query” is the customer + contextual features; “documents” are restaurants.

#### Example candidate set (promoted restaurants)

**💭 Assumption / hypothetical:** `ads-service` selects 12 promoted candidates after eligibility filters (active campaign, targeting, budget).

| Candidate | Restaurant | Notes |
|---|---|---|
| d1 | “Pizza Corner” | mid-priced, previously ordered |
| d2 | “Gourmet Napoli” | expensive |
| d3 | “Veggie Slice” | veg-only |
| … | … | … |

#### Step-by-step flow

1. **Candidate retrieval**
   - **📄 From the source:** `ads-service` already has “candidate-promoted restaurants.”
   - **🧠 Engineering knowledge:** This typically includes filtering by delivery area, campaign schedule, targeting constraints, and budget/pacing.

2. **Feature fetch**
   - **📄 From the source:** ML gateway fetches features from feature/profile store(s).
   - **💭 Example features** (grouped by query vs document):
     - Query (user/context): `is_veg_user`, `avg_order_value_user`, `coupon_affinity`, `weekday`, `meal_time`, `city`
     - Document (restaurant): `avg_order_value_restaurant`, `cuisine_tags`, `veg_nonveg_mix`, `historical_ctr_for_cohort`
     - Cross features: `user_has_ordered_from_restaurant_before`, `price_match_gap = |user_aov - rest_aov|`

3. **Model scoring**
   - **📄 From the source:** the model returns a relevance score per restaurant.
   - **🧠 Engineering knowledge:** With LTR, the absolute score usually doesn’t matter; **relative ordering within the candidate set** matters.

4. **Reranking**
   - **📄 From the source:** the model “does the re-ranking and returns the relevance scores… ads-service does some post-processing… and renders.”

5. **Post-processing**
   - **🧠 Engineering knowledge:** Post-processing commonly enforces:
     - dedup/diversity rules (“don’t show 5 near-identical outlets”),
     - policy constraints,
     - business constraints (campaign pacing, min delivery SLA, etc.).
   - **💭 Assumption / hypothetical:** Zomato applies at least basic guardrails, but the post doesn’t specify them.

### Sequence diagram: online serving path

```mermaid
sequenceDiagram
  autonumber
  participant App as Client app
  participant Ads as ads-service
  participant G as ML gateway (Butterfly)
  participant FS as Feature/Profile Store
  participant M as Model server (XGBoost)

  App->>Ads: Request listing page / search results
  Ads->>Ads: Build eligible promoted candidates
  Ads->>G: Rerank(candidates, user_context)
  G->>FS: Fetch features (user, context, restaurants)
  FS-->>G: Feature vector(s)
  G->>M: Predict scores
  M-->>G: Scores per candidate
  G-->>Ads: Scores
  Ads->>Ads: Sort + post-process
  Ads-->>App: Render promoted restaurants
```

## 5. Deep dive — internals

### 5.1 Data formulation: queries, documents, and labels

- **📄 From the source:** A dataset is built from past sessions where customers were shown restaurants and interactions were recorded.
- **📄 From the source:** Label the ordered restaurant as **1 (positive)** and non-ordered restaurants as **0 (negative)**.
- **📄 From the source:** Because negatives vastly outnumber positives, they sample **M negatives above the positive** and **N negatives below it** (top-M/bottom-N); random negative sampling performed worse.

**🧠 Engineering knowledge: why “top-M/bottom-N negatives” often helps**

- The negatives **closest to the decision boundary** are the most informative:
  - “Above the positive” are the items you ranked *too high* (model should push them down).
  - “Below the positive” provide contrast for ordering calibration.
- Random negatives can be “too easy” (obvious mismatches), leading to weak learning signals.

**💭 Concrete toy training instance**

- Query group = one session, “pizza search”
- Candidate list (shown order) = 10 restaurants
- Positive (ordered) = rank 4
- Sample negatives = top-M (e.g., 3 above) + bottom-N (e.g., 3 below) ⇒ total 6 negatives + 1 positive for training

### 5.2 Offline evaluation metrics (and what they do/ don’t guarantee)

- **📄 From the source:** Zomato tracks:
  - MRR
  - mean rank (of clicked/ordered item)
  - Accuracy@N for N ∈ {1,5,8}
  - “Out-of-time” dataset split (train on days 1–10, test on 11–15)

**🧠 Engineering knowledge: metric intuition**

- **MRR:** cares about *how early* the first relevant result appears.
  - If the ordered restaurant is at rank 2, RR = 1/2; at rank 5, RR = 1/5.
- **Mean rank:** lower is better; it’s easier to explain operationally (“users pick earlier options”).
- **Accuracy@N:** “is the positive in the top N?” It’s coarse but stable.
- **Out-of-time split:** helps detect time drift and reduces leakage from “future behavior” into training.

**🧠 Important caveat (offline ↔ online gap)**

Offline ranking metrics can improve while business metrics degrade because:
- the labels are biased (only shown items can be ordered),
- promotions have budget/pacing constraints,
- exploration (showing new restaurants) may be intentionally reduced by an overly-personalized model.

### 5.3 LTR approaches: pointwise vs pairwise vs listwise

- **📄 From the source:** They compare:
  - **Pointwise**: regression per item; doesn’t directly optimize ordering.
  - **Pairwise**: learn pair preferences; minimize inversions.
  - **Listwise**: optimize over lists; often aligns with list metrics like NDCG/MAP.

**📄 From the source: their outcome**

- Pairwise performed best for them; Accuracy@5 was **14%** better than pointwise and **8%** better than listwise (relative improvement as stated).

**🧠 Engineering knowledge: where LambdaMART fits**

- LambdaMART is typically described as a “boosted tree ranker” using LambdaRank-style gradients.
  - **📄 From Burges (2010):** LambdaMART is boosted trees + “lambda” gradients that approximate optimizing ranking metrics.
  - **📄 From XGBoost docs:** XGBoost implements LambdaMART-style objectives like `rank:ndcg` and the “original pairwise loss” `rank:pairwise`.

### 5.4 LambdaMART in practice (XGBoost mental model)

**🧠 Engineering knowledge (no company specifics):** Here’s how training looks conceptually:

- Data is grouped by query: \(q\_1, q\_2, …\)
- Each query has documents \(d\_{i,1}…d\_{i,k}\) with labels \(y\_{i,j} \in \{0,1\}\) (Zomato uses binary here).
- The model predicts scores \(s\_{i,j}\), and the loss is based on pairwise comparisons within each query group.

**📄 From XGBoost docs:** LambdaMART training is pairwise: compare document pairs within a query group and compute “lambda” gradients; objective choices include:
- `rank:ndcg` (LambdaMART with NDCG-derived surrogate gradient)
- `rank:pairwise` (RankNet-style pairwise logistic loss without metric scaling)

**💭 Hypothetical XGBoost training pseudocode**

```python
# X: features per (query, restaurant) candidate
# y: 0/1 labels, grouped by query
# qid: query-group ids for each row
ranker = xgb.XGBRanker(
    objective="rank:ndcg",  # or "rank:pairwise"
    lambdarank_pair_method="topk",
    lambdarank_num_pair_per_sample=8,
)
ranker.fit(X, y, qid=qid, eval_metric=["ndcg@8"])
```

### 5.5 Production serving: ML gateway + feature store + K8s + MLflow

- **📄 From the source:** “All our machine learning models run behind an in-house ML API Gateway Service (Butterfly).”
- **📄 From the source:** Model is deployed on Kubernetes behind Butterfly.
- **📄 From the source:** They use MLflow as a central model registry; model is logged to their MLflow server and deployed in MLflow format.
- **📄 From the source:** Features are populated into the feature store using daily/weekly Python jobs running on Airflow.

**🧠 Engineering knowledge: why an ML gateway is useful**

- Centralizes:
  - auth / ACLs,
  - request shaping (batching multiple candidates),
  - model routing (A/B, canary),
  - observability (latency, feature missingness),
  - fallback behavior.

### 5.6 Online experimentation

- **📄 From the source:** A/B test with 50/50 split pan-India.
- **📄 From the source:** Observed “increase in customers ordering from listing pages instead of the search bar,” interpreted as increased relevance.
- **📄 From the source:** They mention improved CTR and MRR (qualitatively).

**🧠 Engineering knowledge: what to watch in A/B for ads ranking**

- Short-term: CTR, conversion rate, time-to-order, scroll depth.
- Long-term: user retention, restaurant ROI, advertiser satisfaction.
- Guardrails: bounce rate, support tickets, latency, “thin market” degradation in low-inventory areas.

## 6. Scaling & performance math

**💭 Assumptions (hypothetical, for back-of-envelope only)**

- Peak listing/search traffic needing promoted reranking: 20k requests/sec (India-wide).
- Each request reranks 50 promoted candidates on average.
- Feature vector size per candidate: 300 floats (dense + one-hot-ish + derived), 4 bytes each ⇒ 1.2 KB/candidate.

### 6.1 Feature fetch bandwidth

- Per request feature payload \(\approx 50 \times 1.2\text{ KB} = 60\text{ KB}\).
- At 20k rps: \(60\text{ KB} \times 20{,}000 \approx 1.2\text{ GB/s}\) of feature throughput.

**🧠 Implication:** you cannot naively fetch everything from a single remote store without:
- aggressive caching (e.g., restaurant static features),
- denormalizing “hot” features,
- batching candidates in one call,
- colocating feature store close to the gateway.

### 6.2 Model compute

**🧠 Engineering knowledge:** Tree-based rankers are popular in low-latency ranking because:
- inference is predictable,
- CPU-only serving is often sufficient,
- features can be sparse/heterogeneous.

**💭 Hypothetical compute:** if scoring one candidate takes 50 µs CPU, then 50 candidates = 2.5 ms CPU per request (plus feature fetch and overhead). This aligns with “p99 budget” patterns where the real bottleneck is usually feature IO, not tree traversal.

## 7. Design decisions & alternatives

| Option | Pros | Cons | When to choose |
|---|---|---|---|
| Heuristic utility function | fast, interpretable | brittle, poor personalization | tiny systems, cold start |
| LTR with boosted trees (LambdaMART) | strong baseline, low latency, handles hetero features | needs careful logging + bias control | most ads/reco rerankers |
| Deep ranker (DNN / transformer tabular) | can model complex interactions | harder to serve/monitor; riskier | when you have massive data + mature MLOps |
| Two-tower retrieval + reranker | scalable candidate gen | more moving pieces | when candidate space is huge |
| Contextual bandits / RL | direct optimization of online reward | exploration risk; hard guardrails | mature ads systems with strong safety infra |

**📄 From the source:** Zomato chose LambdaMART via XGBoost and an LTR formulation.

## 8. Failure scenarios & operations

| Failure | Detection | User impact | Recovery | Prevention |
|---|---|---|---|---|
| Feature store missing/partial features | feature missingness metrics; gateway logs | irrelevant promoted results | fallback to baseline ranker | feature contracts + defaults |
| Model server latency spike | p95/p99 latency alarms | slower page loads | circuit breaker; shed load | caching + batch scoring |
| Data drift (festival season, new cuisines) | offline metric decay; online CTR shift | relevance regression | retrain + re-evaluate | out-of-time validation; drift monitors |
| Biased labels (position bias) | mismatch offline vs online | optimizes wrong objective | debiasing / counterfactual learning | randomized exploration buckets |
| Logging gaps / corrupted sessions | ETL checks; null-rate anomalies | worse training data | block training run | “data quality gates” in pipelines |

## 9. Critical evaluation

- **Strength:** The post shows a clean evolution path: heuristics → LTR → ML gateway + feature store + A/B.
- **Gap:** The post doesn’t discuss **feedback bias** (only shown items can be ordered) or **position bias** (higher-ranked items get more clicks). These are common pitfalls in LTR.
- **Risk:** Optimizing short-term CTR can reduce discovery; their “next steps” hint at this (“index more on discovery and exploration for some cohorts”).
- **Opportunity:** A principled approach is multi-objective ranking: relevance + novelty + advertiser constraints, with explicit guardrails and cohort-specific policies.

## 10. Interview angle (Staff / Principal)

### How to present this design in an interview

- Start from the failure mode: “heuristics can’t represent interactions and personalization.”
- Describe the standard architecture: candidate gen → feature store → reranker → guardrails.
- Emphasize production constraints: latency, availability, bias, experimentation.

### Follow-up questions with model answers

- **Q: Why do you need both offline metrics and A/B tests?**  
  **A:** Offline metrics give fast iteration but are biased by logged exposure; online tests measure the real causal impact under the serving policy, including latency and business constraints.

- **Q: What’s the biggest risk when learning from clicks/orders?**  
  **A:** Feedback bias / position bias. The model learns “what we already show high” unless we correct with debiasing or exploration.

- **Q: How do you keep model latency low?**  
  **A:** Batch candidates, cache static features, colocate feature store/gateway, use tree models, add circuit breakers and fallbacks.

- **Q: How do you prevent a reranker from starving new restaurants?**  
  **A:** Add exploration quotas, novelty features, cohort policies, and monitor long-tail exposure metrics.

### Common mistakes

- Treating the reranker score as a probability without calibration.
- Ignoring training-serving skew and feature freshness.
- Declaring “offline MRR improved” as sufficient proof of success.

## 11. Key insights & reusable patterns

- **Two-stage ranking is the default:** fetch candidates cheaply, then rerank with richer ML.
- **Pairwise ranking often beats pointwise** when the label is inherently about ordering.
- **Feature IO dominates latency**; gateways + caching are as important as the model.
- **Out-of-time validation** is a simple but effective defense against temporal leakage.

## 12. Common misconceptions

- **“If the model is accurate offline, it will win online.”**  
  Offline labels are biased; the serving policy changes what data you collect next.

- **“LTR outputs a meaningful probability.”**  
  LTR often optimizes relative order, not calibrated probability.

- **“Better CTR always means better user experience.”**  
  CTR can increase by showing only familiar items; discovery can suffer.

## 13. Revision cheat sheet

- **Pipeline:** candidates (ads-service) → features (store) → score (XGBoost ranker) → rerank → post-process → render
- **Training unit:** query group = session; docs = restaurants; label = ordered (1) vs not (0)
- **Sampling:** top-M + bottom-N negatives around the positive
- **Offline metrics:** MRR, mean rank, Accuracy@N; out-of-time split
- **Serving:** Kubernetes + gateway + feature store; registry via MLflow

## 14. Self-test questions

<details><summary>Answer</summary>
What’s the difference between candidate generation and reranking?

Candidate generation produces a shortlist quickly using cheap signals; reranking scores that shortlist with richer features/models to produce the final ordering.
</details>

<details><summary>Answer</summary>
Why might “random negative sampling” underperform “top-M/bottom-N” negatives?

Random negatives are often too easy (obvious mismatches), producing weak gradients. Negatives near the positive’s position teach the model what it “almost got wrong.”
</details>

<details><summary>Answer</summary>
What is MRR measuring in a ranking system?

The average reciprocal of the rank position of the first relevant item; it rewards putting the relevant result early.
</details>

<details><summary>Answer</summary>
Name two operational risks of deploying an LTR reranker.

Feature store staleness/missingness and label bias (position bias/feedback loops) are common risks; both can cause offline-online mismatch.
</details>

## References

- Zomato Engineering Blog: [Powering restaurant ads on Zomato via Machine Learning](https://www.zomato.com/blog/powering-restaurant-ads-on-zomato/)  
- Burges (2010): [From RankNet to LambdaRank to LambdaMART: An Overview](https://www.microsoft.com/en-us/research/wp-content/uploads/2016/02/MSR-TR-2010-82.pdf)  
- XGBoost docs: [Learning to Rank](https://xgboost.readthedocs.io/en/latest/tutorials/learning_to_rank.html), [Parameters (ranking objectives)](https://xgboost.readthedocs.io/en/latest/parameter.html)  
- Järvelin & Kekäläinen (2002): [Cumulated Gain-Based Evaluation of IR Techniques](https://faculty.cc.gatech.edu/~zha/CS8803WST/dcg.pdf)  
- Stanford CS276: [Evaluation handout (MRR)](https://web.stanford.edu/class/cs276/handouts/EvaluationNew-handout-1-per.pdf)  
- MLflow docs: [Model Registry](https://mlflow.org/docs/latest/model-registry/)

