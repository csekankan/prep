# Zomato Food Preparation Time (FPT) Prediction — Explained

> **Source:** [Food preparation time](https://www.zomato.com/blog/food-preparation-time/) · Zomato ML Team · September 25, 2019  
> **Related sources used:**  
> - Dish/item embeddings: [Efficient Estimation of Word Representations in Vector Space (Mikolov et al., 2013)](https://arxiv.org/abs/1301.3781)  
> - Embedding visualization: [Visualizing Data using t‑SNE (van der Maaten & Hinton, 2008)](https://www.jmlr.org/papers/volume9/vandermaaten08a/vandermaaten08a.pdf)  
> - Restaurant/entity embeddings: [Entity Embeddings of Categorical Variables (Guo & Berkhahn, 2016)](https://arxiv.org/abs/1604.06737)  
> - Sequence modeling: [Long Short‑Term Memory (Hochreiter & Schmidhuber, 1997)](https://gwern.net/doc/ai/nn/rnn/1997-hochreiter.pdf)  
> - Boosted trees baseline: [XGBoost documentation](https://xgboost.readthedocs.io/)  
> - Online learning direction: [Reinforcement Learning: An Introduction (Sutton & Barto, 2018)](http://www.incompleteideas.net/book/the-book.html)  
> **Access notes:** Fully accessible via the source URL above.  
> **Reading time:** ~60 min · **Level:** Beginner → Advanced

## TL;DR (5 bullets max)

- **📄 Zomato decomposes delivery time and focuses on predicting Food Preparation Time (FPT):** “how long it takes for a restaurant to prepare an order.”
- **📄 Key modeling challenge: huge categorical spaces:** ~150k restaurants and ~3.5M distinct dishes/items, plus contextual signals (day/time) and operational state (active queue).
- **📄 They use embeddings to compress high-cardinality inputs:** Word2Vec-style item vectors and “entity embeddings” for restaurants/cities/cuisines, then feed these to ML models.
- **📄 They move from static models to sequential modeling:** a stacked LSTM ingests recent restaurant order sequences (ongoing + last completed) and improves accuracy.
- **🧠 Reusable pattern:** for ETA problems, **get the label right**, handle **cold start + drift**, and model **state (queueing)** explicitly—otherwise improvements plateau.

## 1. Prerequisites — concepts you need first

- **What is FPT?**
  - **📄 From the source:** FPT is “how long it takes for a restaurant to prepare an order.”
  - **🧠 Engineering knowledge:** FPT is typically measured from a well-defined event (“restaurant accepts order” or “kitchen starts”) to “food ready for pickup.” The choice of endpoints matters a lot (label quality).

- **MAE vs MSE**
  - **📄 From the source:** they report improvements in MAE and MSE.
  - **🧠 Engineering knowledge:**  
    - MAE: \( \text{MAE}=\frac{1}{n}\sum |y-\hat{y}| \) (robust to outliers)  
    - MSE: \( \text{MSE}=\frac{1}{n}\sum (y-\hat{y})^2 \) (penalizes large errors more)

- **Embeddings**
  - **📄 From the source:** they represent dishes and restaurants with vectors.
  - **📄 From Mikolov et al. (2013):** Word2Vec learns dense vectors such that words appearing in similar contexts have similar embeddings.
  - **📄 From Guo & Berkhahn (2016):** entity embeddings learn a dense vector per categorical value as part of a supervised neural network.

- **LSTM**
  - **📄 From the source:** they use a stacked LSTM to incorporate sequential features.
  - **📄 From Hochreiter & Schmidhuber (1997):** LSTM introduces gating to preserve gradients over long sequences (“constant error flow”) for sequence learning.

- **t‑SNE (for visualization)**
  - **📄 From the source:** they visualize item embeddings with t‑SNE.
  - **📄 From van der Maaten & Hinton (2008):** t‑SNE maps high‑dimensional points into 2D/3D while preserving local neighborhood structure.

## 2. The problem

- **📄 From the source: user experience requirements**
  - Customers want accurate ETAs.
  - Restaurants need predictable pickup times.
  - Delivery partners need to avoid long waits.

- **📄 From the source: why FPT is hard**
  - Restaurants differ hugely (fine dining vs QSR vs cloud kitchen).
  - The same restaurant’s prep time varies by:
    - item mix (dishes),
    - number of ongoing orders (kitchen load),
    - time of day/week,
    - operational issues (staffing, ingredients).

- **🧠 Engineering knowledge: the core difficulty**
  - FPT is not purely a “restaurant constant”; it’s a function of **state** (queue/work-in-progress) and **order composition** (work required).

## 3. The solution at a glance

**📄 From the source:** Zomato builds FPT models that:
- embed menu items to capture preparation similarity,
- embed restaurants/cities/cuisines to capture baseline capability,
- incorporate current and recent order sequences (ongoing + last completed) via LSTM,
- and predict a numeric prep time.

```mermaid
flowchart LR
  subgraph Offline["Offline training"]
    OL["Orders + timestamps + menus"] --> FE["Feature engineering"]
    FE --> IE["Item embeddings<br/>(Word2Vec-style)"]
    FE --> RE["Restaurant/entity embeddings"]
    FE --> SEQ["Sequence tensors<br/>(ongoing + last completed orders)"]
    IE --> TR["Train models<br/>(XGBoost, NN, LSTM)"]
    RE --> TR
    SEQ --> TR
    TR --> DEP["Deploy model"]
  end

  subgraph Online["Online inference"]
    Req["New order (items + restaurant)"] --> F["Fetch features<br/>(context + restaurant state)"]
    F --> M["Predict FPT"]
    M --> ETA["Return ETA components<br/>(FPT + delivery legs)"]
  end
```

## 4. How it works — step by step

### Running example: a 3‑item order during peak load

- **💭 Assumption / hypothetical:** A user orders at 8:15pm from restaurant `R_42`:
  - 1× “Margherita Pizza”
  - 1× “Garlic Bread”
  - 2× “Cola”
- Restaurant currently has 4 ongoing orders; the last 5 completed orders were mostly pizzas.

### Step-by-step inference

1. **Represent items as vectors**
   - **📄 From the source:** they create “food item vectors” using Word2Vec-style embeddings and visualize them with t‑SNE.
   - **🧠 Engineering knowledge:** treat an order as a “sentence” and items as “words”; items that co-occur across many orders become close in embedding space.

2. **Aggregate item vectors into an order vector**
   - **📄 From the source:** for multi-item orders they use a “cost and quantity weighted average” of food item vectors.
   - **💭 Example formula (illustrative):**
     \[
     \mathbf{v}\_{order}=\frac{\sum\_i w\_i \mathbf{v}\_{item_i}}{\sum\_i w\_i}
     \quad\text{where}\quad
     w\_i = (\text{price}_i \times \text{qty}_i)
     \]

3. **Represent the restaurant as an embedding**
   - **📄 From the source:** they build a restaurant representation “through the embedding matrix,” trained via a neural network.
   - **📄 From Guo & Berkhahn:** this is equivalent to learning a dense vector per categorical value end-to-end.

4. **Add context and operational signals**
   - **📄 From the source:** “overall restaurant operations” affect FPT (fine dining vs kitchen, load).
   - **🧠 Engineering knowledge:** typical context features include:
     - hour-of-day, day-of-week, festival flags
     - current backlog, in-progress items, acceptance rate

5. **Sequence modeling (LSTM) for kitchen dynamics**
   - **📄 From the source:** they use stacked LSTMs; input includes:
     - max 5 ongoing orders,
     - max 5 last completed orders,
     - each order represented by item embeddings and some order-level features.

6. **Predict FPT**
   - **📄 From the source:** output is numeric FPT; they track MAE/MSE improvements over earlier approaches.

### Sequence diagram: data dependencies at prediction time

```mermaid
sequenceDiagram
  autonumber
  participant O as Order service
  participant FS as Feature/state store
  participant E as Embedding lookup
  participant M as FPT model server

  O->>FS: Get restaurant state (queue, recent orders)
  FS-->>O: State features
  O->>E: Lookup item vectors + restaurant embedding
  E-->>O: Dense vectors
  O->>M: Predict(order_vec, rest_vec, state_vec)
  M-->>O: FPT minutes
```

## 5. Deep dive — internals

### 5.1 Dish/item embeddings (Word2Vec intuition)

- **📄 From the source:** “3.5 million distinct dishes” makes one-hot infeasible.
- **📄 From Mikolov et al. (2013):** embeddings are learned so tokens with similar contexts have similar vectors.

**🧠 How “items-as-words” works**

- Build sequences like:
  - Order A: `[margherita_pizza, garlic_bread, cola]`
  - Order B: `[paneer_pizza, garlic_bread]`
- Train skip‑gram/CBOW so the model predicts co-occurring items.
- Result: garlic bread becomes close to pizza variants; beverages form their own cluster.

**📄 From the source:** They use t‑SNE to show that similar food items cluster together in 2D.

### 5.2 Restaurant representation with entity embeddings

- **📄 From the source:** they represent ~150k restaurants with vectors from an embedding matrix.
- **📄 From Guo & Berkhahn:** an embedding layer is equivalent to a linear layer over one-hot inputs; similar entities can end up near each other in the embedding space.

**🧠 Why embeddings beat one-hot here**

- Memory: one-hot is huge and sparse.
- Generalization: embeddings can share statistical strength between similar restaurants (e.g., same cuisine/price tier).

### 5.3 Model evolution described in the post

**📄 From the source:** The blog describes multiple iterations:

1. **Simple baseline**: “consider a restaurant’s average FPT.”
2. **Feature-rich XGBoost regressor**: incorporate restaurant and contextual features.
3. **Neural network with embeddings**: embed restaurants and items; feed through dense layers (and/or use embeddings as inputs to XGBoost).
4. **Stacked LSTM**: incorporate sequences of ongoing + recently completed orders.

**🧠 Engineering knowledge: why LSTM helps**

The kitchen behaves like a queueing system:
- An order’s prep time depends on the backlog and the type of work already in progress.
- Static features can’t fully capture “what’s happening right now.”
- Sequence models approximate latent state like “oven busy,” “staff overloaded,” “many pizzas queued.”

### 5.4 Label quality: the “FOR button” insight

- **📄 From the source:** They introduced a “Food On Ready” (FOR) button to improve the ground-truth signal and achieved a “9% improvement in accuracy within 5 minutes.”

**🧠 Why labels are everything in ETA problems**

If you measure the wrong timestamp boundaries, you train the model to predict a mixture of:
- restaurant prep,
- packaging delay,
- delivery partner wait,
- handoff/dispatch policies.

Fixing the label can unlock more gains than model complexity.

### 5.5 Evaluation: interpreting the numbers

- **📄 From the source:** They report:
  - MAE improved from **4.64 → 4.13 minutes**.
  - MSE improved from **32 → 28**.

**🧠 Engineering interpretation**

- MAE ~4 minutes means that, on average, the model is off by ~4 minutes.
- MSE dropping indicates fewer large misses; for ETAs this often correlates with fewer “extremely late” cases that break trust.

## 6. Scaling & performance math

**💭 Assumptions (hypothetical)**

- Peak order placement rate needing FPT predictions: 10k orders/sec.
- Item embedding dim: 64 floats.
- Restaurant embedding dim: 32 floats.
- Float size: 4 bytes.

### 6.1 Embedding memory

- Restaurant embedding table: \(150{,}000 \times 32 \times 4 \approx 19.2\text{ MB}\).
- Item embedding table (3.5M): \(3.5\text{ M} \times 64 \times 4 \approx 896\text{ MB}\).

**🧠 Implication:** item embeddings likely require:
- sharding across servers,
- compression/quantization,
- or restricting to “active” vocabulary (tail handling).

### 6.2 Inference latency

**🧠 Engineering knowledge:** For real-time checkout flows you typically want single-digit milliseconds of model time and tight p99 budgets. LSTM adds compute; batching is limited because requests are user-driven and latency-sensitive.

**💭 Hypothetical:** If the model takes 2 ms and feature fetch takes 5 ms, total 7 ms can still be acceptable—until tail latency spikes. So the system needs timeouts, fallbacks (e.g., per-restaurant averages), and circuit breakers.

## 7. Design decisions & alternatives

| Approach | Pros | Cons | Good fit when |
|---|---|---|---|
| Restaurant average FPT | trivial, stable | ignores items + state | bootstrap / fallback |
| Gradient boosted trees (XGBoost) | strong baseline, fast | limited sequence modeling | many tabular features |
| NN with embeddings | handles high-cardinality | harder to debug | large categorical spaces |
| LSTM / sequence model | captures kitchen dynamics | more compute + complexity | state/history matters |
| Predict quantiles (P50/P90) | better UX | more complex training | want “confidence intervals” |
| Online learning / bandits / RL | adapts quickly | exploration risk | mature infra + guardrails |

**📄 From the source:** Zomato’s trajectory goes from average → XGBoost → embedding-based NN → LSTM; they mention moving towards RL.

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| “FOR” not pressed consistently | sudden label distribution shift | model degrades | retrain with robust labels | UI nudges + audits |
| Cold start (new restaurant/items) | high error for new entities | poor ETA trust | fallback to priors | hierarchical features + smoothing |
| Drift (menu changes, staffing changes) | MAE increases over time | more late deliveries | frequent retraining | drift monitors + retrain cadence |
| Tail item explosion (3.5M) | missing embedding lookups | failures/latency | OOV bucket | vocabulary management |
| Feature/state store outage | timeouts | no predictions | fallback to averages | caching + multi-region |

## 9. Critical evaluation

- **Strength:** The post acknowledges operational state and models it via sequences—this is the right direction for ETAs.
- **Gap:** The blog doesn’t describe:
  - how they prevent leakage (e.g., using future info),
  - how they handle non-stationarity (restaurants change),
  - or how they incorporate uncertainty (P90 ETAs).
- **Improvement idea (🧠):** predict a distribution (quantiles) and optimize for “late penalty” rather than symmetric MAE; late ETAs hurt trust more than early ones.

## 10. Interview angle (Staff / Principal)

### How to present the system

- Define the label precisely (“prep done” timestamp).
- Break down the feature categories: order composition, restaurant baseline, and live state.
- Explain model evolution: start simple, add embeddings for scale, add sequences for state, then improve labels.

### Follow-up questions with model answers

- **Q: What’s the biggest win besides changing models?**  
  **A:** Fixing labels (FOR button) and reducing training-serving skew; garbage labels cap model quality.

- **Q: Why do embeddings help here?**  
  **A:** They compress huge categorical spaces (restaurants/items) into dense vectors that generalize and are fast to serve.

- **Q: What’s the downside of LSTM in production?**  
  **A:** More compute and harder debugging; plus you must ensure the sequence features are available consistently at inference time.

- **Q: How would you handle new dishes?**  
  **A:** Use an OOV embedding, map to menu category embeddings, or learn text-based embeddings from item names; keep a frequent retraining loop.

### Common mistakes

- Measuring FPT with endpoints that include driver wait and calling it “prep time.”
- Training on “future state” features that are unavailable at prediction time.
- Optimizing MAE only and ignoring “late delivery” asymmetry.

## 11. Key insights & reusable patterns

- **High-cardinality categories want embeddings.**
- **State matters:** kitchen load is dynamic; sequence/history features encode it.
- **Label quality can dominate model choice.**
- **Shipping ETAs is an SRE problem too:** fallbacks, timeouts, and drift monitoring are essential.

## 12. Common misconceptions

- **“A restaurant’s average is good enough.”**  
  It fails under peak load and with complex orders; users experience the tails.

- **“More complex models always win.”**  
  Without correct labels and consistent inference features, complexity just overfits noise.

## 13. Revision cheat sheet

- **Target:** predict FPT (prep time), not “everything mixed together”
- **Representation:** item embeddings (Word2Vec-style), restaurant/entity embeddings
- **State:** sequences of ongoing + last completed orders
- **Model:** baseline → XGBoost → embeddings → stacked LSTM
- **Ops:** label instrumentation (FOR), drift monitors, cold-start fallbacks

## 14. Self-test questions

<details><summary>Answer</summary>
Why do Word2Vec-style embeddings make sense for menu items?

Items that are often ordered together or in similar contexts (restaurants/cuisines) will share neighborhoods, letting the embedding capture “similar prep complexity” without one-hot features.
</details>

<details><summary>Answer</summary>
Why does sequence modeling help FPT prediction?

The kitchen’s current load and recent history affect prep time; sequences approximate latent operational state that static features cannot capture.
</details>

<details><summary>Answer</summary>
What’s a common label pitfall in FPT modeling?

Using timestamps that include delivery partner wait/handoff policies; the model then learns a mixture of effects and becomes unstable when ops policies change.
</details>

## References

- Zomato Engineering Blog: [Food preparation time](https://www.zomato.com/blog/food-preparation-time/)  
- Mikolov et al. (2013): [Efficient Estimation of Word Representations in Vector Space](https://arxiv.org/abs/1301.3781)  
- van der Maaten & Hinton (2008): [Visualizing Data using t‑SNE](https://www.jmlr.org/papers/volume9/vandermaaten08a/vandermaaten08a.pdf)  
- Guo & Berkhahn (2016): [Entity Embeddings of Categorical Variables](https://arxiv.org/abs/1604.06737)  
- Hochreiter & Schmidhuber (1997): [Long Short‑Term Memory](https://gwern.net/doc/ai/nn/rnn/1997-hochreiter.pdf)  
- Sutton & Barto (2018): [Reinforcement Learning: An Introduction (book page)](http://www.incompleteideas.net/book/the-book.html)  
- XGBoost docs: [XGBoost documentation](https://xgboost.readthedocs.io/)

