# Predicting Food Preparation Time (FPT) “optimally” at Zomato — Explained

> **Source:** [Predicting your order's Food Preparation Time](https://www.zomato.com/blog/predicting-fpt-optimally/) · Zomato Data Science Team · June 22, 2022  
> **Related sources used:**  
> - (Prior note for context) `notes/zomato-food-preparation-time.md` (already in this workspace)  
> - [Koenker & Bassett (1978), quantile regression / pinball loss](https://www.maths.usyd.edu.au/u/jchan/GLM/Koenker%26Bassett1978QuantileReg.pdf)  
> - [Caruana (1997), multitask learning](https://www.cs.cornell.edu/~caruana/mlj97.pdf)  
> **Access notes:** The Zomato post was fully accessible via WebFetch.  
> **Reading time:** ~45 min · **Level:** Beginner → Advanced

## TL;DR (5 bullets max)

- **📄 This post is a “v2 improvements” write-up** over Zomato’s earlier FPT model: it focuses on loss functions, multi-task outputs, better order embeddings, and making the model cheaper to train/serve.
- **📄 They move beyond MAE/RMSE** to **quantile loss** (and a modified quantile loss with extra penalties) to **reduce underestimation**, which matters operationally and for customer trust.
- **📄 They switch from many separate models to one multi-output model** that predicts **FPT + rider wait time + handshake time**, reducing retraining/maintenance overhead.
- **📄 They upgrade order encoding** from a weighted item-vector sum to a **bi-directional LSTM order-embedding subnetwork**, yielding more separable order representations.
- **📄 They cut size/latency** by **training categorical embeddings separately** (these were ~95% of parameters) and by **training per-city models**, reporting **+4% in 3-min accuracy** and **−9% in 3-min breaches** over baseline.

## 1. Prerequisites — concepts you need first

- **ETA decomposition**: ETA ≈ (restaurant prep time) + (courier travel time) + (handoff/wait components).
- **Right-skewed distribution**: most orders prep quickly, but a long tail exists (rush hours, staffing).
- **MAE vs RMSE**:
  - MAE penalizes all errors linearly and symmetrically.
  - RMSE penalizes large errors more (squared), still symmetrically.
- **Quantile / pinball loss**: asymmetric absolute loss that targets a chosen quantile of a conditional distribution (Koenker & Bassett, 1978).
- **Multi-task learning**: one shared representation with multiple task-specific heads trained jointly (Caruana, 1997).
- **Bi-directional LSTM (Bi-LSTM)**: sequence model that reads a sequence forward and backward, producing context-aware sequence embeddings.
- **Embeddings for categorical features**: dense vectors for IDs like restaurant_id, city, hour-of-day; huge when cardinalities are large.

## 2. The problem

- **📄 From the source:** ETA depends on many components; prep time (FPT) can dominate and varies widely by dish, restaurant, outlet, and kitchen load.
- **📄 From the source:** Even the same items/quantity can yield different FPT due to “on-ground situation in kitchens” (rush hours, staff, etc.).
- **📄 From the source:** The FPT distribution is right-skewed, with substantial variation (they illustrate with “chole bhature”).
- **📄 From the source:** Training with MAE/RMSE had limitations:
  - MAE weights extreme and minor errors equally.
  - RMSE over-focuses on extreme errors and can ignore minor ones.
- **📄 From the source:** They specifically want “fewer underestimations” for “precise and transparent communication”.

Operationally, underestimation is often worse than overestimation:

- **🧠 Engineering knowledge:** If you underpredict prep time, you create:
  - promised ETA breaches (customer dissatisfaction)
  - idle/inefficient courier dispatching (rider waiting)
  - cascading effects in downstream allocation and batching

## 3. The solution at a glance

```mermaid
flowchart LR
  O["Order context<br/>items, quantities, costs<br/>restaurant, city, hour/day<br/>historic stats"] --> ENC["Shared encoder"]
  ENC --> H["Shared hidden layers"]

  H --> FPT["Head 1: FPT<br/>quantile / modified quantile loss"]
  H --> WAIT["Head 2: rider wait time<br/>task-specific loss"]
  H --> HS["Head 3: handshake time<br/>task-specific loss"]

  subgraph OPT["Production optimizations"]
    E1["Pretrain large categorical embeddings<br/>restaurant_id, city, hour, etc."]
    E2["Per-city models for distribution shift"]
  end
  E1 --> ENC
  E2 --> ENC
```

One-paragraph view:

- **📄 From the source:** Zomato improved their FPT system by (a) using quantile-based losses to better align with “underestimation is expensive”, (b) moving to a single multi-output model that predicts several downstream-relevant time targets, (c) creating richer order-level embeddings via a Bi-LSTM subnetwork, and (d) making training/inference practical by pretraining heavy embedding layers and training city-specific models.

## 4. How it works — step by step

### Running example

User orders **chole bhature** at 7:30pm (dinner rush).

We’ll track:

- **FPT**: how long the restaurant takes to prepare the order.
- **Wait time**: how long the delivery partner waits after arriving.
- **Handshake time**: time to pick up at the counter (queues, entry checks).

### End-to-end flow

1. **Feature construction**
   - **📄 From the source:** inputs include item word2vec features, cost, quantity, and historic FPT statistics (for order embedding).
   - **🧠** plus typical context: restaurant_id, city, hour-of-day, day-of-week, recent load signals (if available).
2. **Order-level embedding**
   - **📄 From the source:** upgrade to a Bi-LSTM-based subnetwork to encode the ordered items + features into an order embedding.
3. **Shared representation**
   - **📄 From the source:** a single model shares “overlapping information” for multiple prediction targets.
4. **Multiple output heads**
   - **📄 From the source:** one model predicts FPT + wait time + handshake time with dedicated fully connected layers per output/loss.
5. **Loss functions tuned to business**
   - **📄 From the source:** use quantile loss (and a modified quantile loss with penalty factors \(m,n\)) to reduce underestimation and optimize business metrics.
6. **City-specific specialization**
   - **📄 From the source:** train separate models per major city to better capture city-level distributions.
7. **Online inference**
   - Output is used to:
     - communicate promised time ranges to customers
     - tell delivery partners when to reach the restaurant
     - improve downstream algorithms (assignment, batching, etc.)

### Sequence diagram (prediction consumption)

```mermaid
sequenceDiagram
  participant C as Customer app
  participant S as Order service
  participant M as FPT model service
  participant D as Dispatch system
  participant R as Restaurant partner

  C->>S: Place order
  S->>M: Predict FPT, wait, handshake (features)
  M-->>S: predictions + optional confidence
  S-->>C: Show ETA range
  S->>D: Publish prep-related times
  D->>R: Send prep timeline / readiness checks
  D-->>C: Courier assignment updated
```

## 5. Deep dive — internals

### 5.1 What this post adds vs `zomato-food-preparation-time.md`

This post is intentionally scoped to “improvements and learnings” over the earlier model. The new/changed parts are:

- **📄 New:** quantile loss framing + modified penalties \(m,n\) to align with underestimation/breach metrics.
- **📄 New:** multi-task / multi-output model to predict multiple operational timings in one network.
- **📄 New:** Bi-LSTM order-level embedding replacing a simpler weighted-sum encoding.
- **📄 New:** model size reduction by separately training categorical embeddings (claimed ~95% of parameters were in embedding layers).
- **📄 New:** per-city models to capture distribution shift.
- **📄 New:** explicit business metrics (X-min accuracy, X-min breach) and reported improvements (+4% accuracy, −9% breaches at X=3 minutes).

Everything else (feature families, overall goal, why FPT is hard) overlaps with the earlier post and is not repeated here.

### 5.2 Quantile loss (pinball loss) and why it helps

- **📄 From the source:** MAE/RMSE were not aligned with “fewer underestimations”.
- **📄 From the source:** quantile loss penalizes positive vs negative errors differently depending on \(q\), and \(q=0.5\) reduces to MAE-like symmetry.

**What quantile loss is (math, with careful sign conventions):**

- **🧠 Engineering knowledge:** Let residual \(u = y - \hat{y}\) (actual minus predicted).
  - \(u > 0\) means **underprediction** (you predicted too low).
  - \(u < 0\) means **overprediction**.
- The pinball loss for quantile \(q \in (0,1)\) is:

\[
\rho_q(u) = u\,(q - \mathbf{1}\{u < 0\}) =
\begin{cases}
q \cdot u & u \ge 0 \\
(q-1)\cdot u & u < 0
\end{cases}
\]

- **🧠** Minimizing expected pinball loss estimates the conditional \(q\)-quantile (Koenker & Bassett, 1978).

**Business interpretation:**

- **🧠** If underestimation is costly, choose a higher quantile \(q\) (commonly \(q>0.5\)) so underpredictions get penalized more, shifting predictions upward.
- **📄** The post describes this “asymmetric penalty” effect (their text mentions a direction for \(q<0.5\) vs \(q>0.5\); the exact direction depends on whether they define residual as \(y-\hat{y}\) or \(\hat{y}-y\)).

**Worked toy example (underestimation penalty)**

- **💭 Assumption:** residual \(u=y-\hat{y}\). Actual prep time is 24 min, predicted is 20 min → \(u=4\).
  - If \(q=0.5\): loss \(=0.5 \cdot 4 = 2\)
  - If \(q=0.8\): loss \(=0.8 \cdot 4 = 3.2\) (more penalty for underprediction)

This encourages the model to avoid systematically predicting too low.

### 5.3 Modified quantile loss with extra penalties \(m,n\)

- **📄 From the source:** They “modify” the quantile loss with penalty factors \(m\) and \(n\) for positive/negative errors and tune them to business metrics.

**What this likely means:**

- **🧠 Engineering knowledge:** You can scale the two sides of the piecewise loss:
  - multiply the underprediction side by \(m\)
  - multiply the overprediction side by \(n\)

- **💭 Assumption / hypothetical:** a simple form is:

\[
L(u) =
\begin{cases}
m \cdot q \cdot u & u \ge 0 \\
n \cdot (q-1) \cdot u & u < 0
\end{cases}
\]

This gives you two dials:

- \(m\) increases pressure to reduce breaches (underestimation).
- \(n\) reduces the incentive to overestimate too much (which can reduce conversion).

### 5.4 Multi-task learning: one model, multiple outputs

- **📄 From the source:** They needed, in addition to FPT:
  - delivery partner wait time
  - handshake time
- **📄 From the source:** Initially they had separate models; each model had ~6M parameters and took up to ~15 hours to train.
- **📄 From the source:** They replaced them with a single model with a “multiple-output layer”, where each output head has FC layers and a dedicated loss.

**Why multi-task helps (beyond engineering convenience):**

- **🧠 Engineering knowledge:** Tasks like FPT, wait time, handshake time share causes (rush, restaurant layout, queueing), so a shared encoder can learn better representations and reduce overfitting (Caruana, 1997).

**What can go wrong:**

- **🧠** If one task dominates gradients or has noisier labels, it can hurt the others (negative transfer). You typically need:
  - per-task loss weights
  - gradient normalization
  - careful evaluation per head

### 5.5 Order-level embeddings with Bi-LSTM

- **📄 From the source:** Old approach: weighted sum of item vectors (word2vec on item names) using quantities and cost.
- **📄 From the source:** New approach: Bi-LSTM subnetwork taking:
  - word2vec features
  - cost, quantity
  - historic FPT statistics
  to produce an order embedding.
- **📄 From the source:** Their PCA visualization shows better separation between orders from restaurant X (multi-cuisine) and restaurant Y (desserts), with some overlap for similar items.

**Why Bi-LSTM can be richer than weighted sums:**

- **🧠 Engineering knowledge:** Weighted sums assume “bag of items” with no interactions. A sequence model can learn patterns like:
  - dessert + main course combos
  - heavy items leading to longer prep
  - restaurant-specific item interactions

**Modeling detail that matters (not stated):**

- **💭 Assumption:** Orders are naturally sets, not sequences. To use an LSTM, you need an order for items (e.g., sorted by category, or by a learned/consistent order). Different choices can affect invariance and quality.

### 5.6 Smaller/faster models via pretrained categorical embeddings

- **📄 From the source:** Categorical embeddings (restaurant IDs, city names, hour/day, etc.) were ~95% of parameters.
- **📄 From the source:** They “decoupled” embedding layers, trained “bigger embeddings” separately, and “replaced the same” in the FPT model.
- **📄 From the source:** This reduced model size to ~1/10 and made predictions quicker.

**What this likely is:**

- **🧠 Engineering knowledge:** A two-stage training approach:
  1. Train embedding tables (or an embedding subnetwork) in a larger model or with auxiliary objectives.
  2. Freeze or distill them into a smaller production model.

- **🧠** This can reduce training time for frequent retrains, but you must version embeddings carefully and handle unseen categories (new restaurants).

### 5.7 City-specific models

- **📄 From the source:** They trained separate models for major cities to capture city-level distributions better.

**Why this helps:**

- **🧠** City is a major source of distribution shift:
  - cuisine mix differs
  - restaurant operational norms differ
  - demand peaks differ (rush hours)

**Tradeoff:**

- **🧠** Many models increase operational load (retraining, serving, monitoring). Typical mitigations:
  - share a global backbone and fine-tune per city
  - hierarchical models (global + city residual)

## 6. Scaling & performance math

The post provides a few concrete numbers; where it doesn’t, this section labels assumptions.

- **📄 From the source:** a single TF model had ~6M parameters and took up to ~15 hours to train.
- **📄 From the source:** embedding layers were ~95% of parameters, and pretraining embeddings reduced model size to ~1/10.

**Serving cost intuition (why size matters):**

- **🧠** If predictions are in the critical path for showing ETA, latency needs to be low and stable. Cutting parameters reduces:
  - memory footprint
  - CPU/GPU inference time
  - cold-start latency (model load)

**City models and retraining throughput:**

- **💭 Assumption:** If you have 10 major cities and retrain daily, you now have 10 jobs/day rather than 1.
  - With multi-task consolidation, you avoid 3× separate models per city, which would have been 30 jobs/day.

## 7. Design decisions & alternatives

### Loss function choice

- **📄** Quantile + modified quantile loss to reduce underestimation.
- **🧠 Alternative:** directly optimize business metrics with differentiable surrogates or bandit/RL tuning.
  - Pros: closer alignment
  - Cons: complex and risky; harder to debug

### Multi-task model vs separate models

- **📄** One model with multiple heads.
- **🧠 Alternative:** shared encoder + separate head-only fine-tunes deployed independently.
  - Pros: isolate risk per target
  - Cons: more deployments, still some duplication

### City-specific models

- **📄** Separate city models.
- **🧠 Alternative:** one global model with city embeddings + calibration layers.
  - Pros: simpler ops
  - Cons: can underfit local regimes, especially for sparse cities

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| **Underestimation spike** | increase in X-min breach | late deliveries, trust loss | roll back loss weights \(m,n\) or quantile \(q\); hotfix thresholds | online monitoring, canary deployments |
| **Overestimation creep** | conversion drops, fewer orders | business impact | recalibrate heads, adjust \(n\) / quantile | add “overestimate” guardrails, monitor funnel |
| **City model drift** | per-city accuracy degrades | localized regressions | retrain city model, fallback to global | drift detection + scheduled retrains |
| **New restaurant cold start** | high error for new IDs | bad ETAs | backoff to city/segment priors | robust “unknown” embeddings + priors |
| **Multi-task negative transfer** | one head improves while another regresses | downstream system instability | adjust loss weights; decouple head | per-head eval gates in CI |

Observability to prioritize:

- **📄 From the source:** track X-min accuracy and X-min breach.
- **🧠** also track:
  - calibration curves (predicted vs actual by decile)
  - per-restaurant and per-time-of-day slices
  - drift in feature distributions (hour/day, item mix)

## 9. Critical evaluation

- **Strengths**
  - **📄** They explicitly align loss functions and evaluation with operational “breach” costs.
  - **📄** Multi-task consolidation is a practical win: less training/serving overhead and consistent representations.
  - **📄** Bi-LSTM order embeddings show improved separability empirically (via PCA visualization).
- **Weaknesses / open questions**
  - **📄** No details on:
    - exact modified quantile loss formula
    - how they weight losses across heads
    - how they choose city splits and handle smaller cities
  - **🧠** City-specific models risk overfitting and create operational burden without careful automation.
- **Improvements I’d consider**
  - **🧠** Add a prediction confidence interval (they mention it as future work) and use it in dispatch decisions.
  - **🧠** Consider set-based encoders (DeepSets/Transformers) for orders to avoid arbitrary sequence ordering.

## 10. Interview angle (Staff / Principal)

How to present it:

- “We improved ETA quality by treating prep-time as a distributional prediction problem: we optimized asymmetric loss to reduce underestimation breaches, consolidated multiple downstream timings into one multi-task model, improved order representations with a Bi-LSTM encoder, and reduced production cost by pretraining heavy embedding tables and splitting by city to capture local distributions.”

Follow-up questions (with model answers):

- **Q: Why not just minimize RMSE?**  
  **A:** RMSE is symmetric and emphasizes extreme errors; it doesn’t reflect the asymmetric business cost where underestimation leads to breaches. Quantile/pinball loss targets specific quantiles and lets us tune under/over penalty.

- **Q: What do X-min accuracy and X-min breach measure?**  
  **A:** Accuracy asks “how often are we within ±X minutes of actual”; breach asks “how often did actual exceed prediction by more than X minutes,” which directly measures broken promises.

- **Q: How do you avoid multi-task negative transfer?**  
  **A:** Monitor per-head metrics, tune per-head loss weights, and consider decoupling the most divergent head or using gradient balancing if needed.

Common mistakes:

- Treating FPT as a point estimate and ignoring asymmetry in cost of errors.
- Shipping per-city models without automation for training, evaluation, and rollback.

## 11. Key insights & reusable patterns

- **Asymmetric loss for asymmetric pain**: pick losses that match operational cost (breaches).
- **Multi-task when targets share causes**: one shared encoder can serve many time predictions.
- **Spend capacity where it matters**: embedding tables often dominate params; decouple/freeze to make retraining feasible.

## 12. Common misconceptions

- “More complex loss always improves metrics.”  
  **No**: you can improve breaches but hurt conversion via overestimation; you must evaluate business metrics jointly.

- “City models always beat global models.”  
  **No**: only if there’s enough data per city and you can handle ops overhead.

## 13. Revision cheat sheet

- **Goal**: fewer underestimation breaches without overestimating too much.
- **Tools**:
  - quantile/pinball loss (\(q\) controls asymmetry)
  - penalty factors \(m,n\) to tune under/over costs
  - multi-task heads for wait/handshake
  - Bi-LSTM order embedding
  - pretrain/freeze categorical embeddings
  - per-city specialization
- **Metrics**: X-min accuracy, X-min breach.

## 14. Self-test questions

<details><summary>Why can quantile loss reduce ETA breaches compared to MAE?</summary>
Because it can penalize underestimation more than overestimation (asymmetric loss), pushing the model toward higher quantiles so actual times are less likely to exceed predicted times by large margins.</details>

<details><summary>What is the engineering benefit of multi-tasking FPT, wait time, and handshake time?</summary>
It reduces the number of models to train/serve, and it can improve generalization because the shared encoder learns representations informed by multiple related signals.</details>

<details><summary>Why are categorical embeddings often the largest parameter contributor?</summary>
High-cardinality categorical features (like restaurant_id) require embedding tables with \(O(\text{num_categories} \times d)\) parameters; with many categories, tables dominate the model size.</details>

## References

- Zomato: [Predicting your order's Food Preparation Time](https://www.zomato.com/blog/predicting-fpt-optimally/)  
- Koenker & Bassett (1978): [Regression Quantiles](https://www.maths.usyd.edu.au/u/jchan/GLM/Koenker%26Bassett1978QuantileReg.pdf)  
- Caruana (1997): [Multitask Learning](https://www.cs.cornell.edu/~caruana/mlj97.pdf)  

