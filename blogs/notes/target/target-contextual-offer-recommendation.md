# Contextual Offer Recommendation Engine (CORE) at Target — Explained

> **Source:** [Contextual Offer Recommendations Engine at Target](https://tech.target.com/blog/contextual-offer-recommendation-engine) · Target Tech · 2024-07-11  
> **Related sources used:**  
> - [Nonnegative Matrix Factorization for Signal and Data Analytics (NMF survey)](https://arxiv.org/abs/1803.01257)  
> - [A Contextual-Bandit Approach to Personalized News Article Recommendation (LinUCB)](https://arxiv.org/abs/1003.0146)  
> - [Thompson Sampling for Contextual Bandits with Linear Payoffs](https://arxiv.org/abs/1209.3352)  
> - [A Survey on Contextual Multi-armed Bandits](https://arxiv.org/abs/1508.03326)  
> **Access notes:** Fully accessible via `WebFetch` (no paywall). Some diagrams are images; text was accessible.  
> **Reading time:** ~50 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

**Who and what.** Target Tech’s **Offer Personalization** team (an AI/ML team) describes **CORE** (Contextual Offer Recommendation Engine), which recommends personalized offers for **Target Circle** loyalty members. They say that in **2022** their scope expanded and they were tasked to improve both offer engagement and **incremental revenue**.

**What “offers” mean here (the product).** In Target Circle, members can receive spend-based offers called **Target Circle Bonus (TCB)**. These can be “multi-trip” threshold offers that span multiple shopping trips. The post gives an example offer: **“Make 2 qualifying purchases of $80 or more to earn a $15 reward in Target Circle earnings.”**

**The core challenge: sparse guest–offer feedback.** Most guests only interact with a small number of offers, so the guest–offer interaction data is sparse. That sparsity makes it hard for a model to learn stable preferences and to generalize to offers a guest hasn’t tried.

**Their solution: hybrid of matrix factorization + contextual bandits.**
1. **Offline densification with NNMF.** They build a guest–offer interaction matrix and apply **NNMF (Non-negative Matrix Factorization)** to produce a dense, low-dimensional representation of offers (they refer to latent offer features \(H\)). They also refer to an “approximate interaction matrix” \(I' = W H^\top\) derived from the factorization.
2. **Online decisioning with a contextual multi-armed bandit (CMAB).** They use the latent offer features plus guest context features in an online **contextual bandit** setup, where the system must learn which offer to show given the guest’s context while balancing exploration vs exploitation.

**How they describe the CMAB workflow.**
- **Environment:** provides contextual guest information and offer metadata (including latent offer features \(H\)).
- **Reward estimation:** the agent learns from observed rewards; rewards are computed using the approximate interaction \(I'\).
- **Agent:** selects offers based on state/context and predicted rewards.
- They explicitly call out that CMAB is useful when reward distributions are unknown and must be estimated from observations, and that the algorithm must cope with uncertainty and data sparsity via risk–reward balancing.

**Their agent: neural epsilon-greedy with “two towers + common tower.”** They implement a neural version of **epsilon-greedy** using a deep network that estimates expected reward per action (offer):
- **Guest network** (context tower): processes guest/context features, then feeds into the common network.
- **Offer network** (offer tower): processes per-offer features (including latent offer features), then feeds into the common network.
- **Common tower**: combines outputs from both towers and produces an **estimated reward** used for action selection.

They include a specific layer-sizing diagram (as presented in the post):
- Guest network: 256 → 512 → 256 units  
- Offer network: 256 → 512 → 256 units  
- Common network: 256 → 1024 → 512 → output (estimated reward)

**How epsilon-greedy works in their explanation.**
- With probability **\(\varepsilon\)**: choose a random offer (exploration).
- With probability **\(1-\varepsilon\)**: choose the offer with the highest predicted reward (exploitation).
They emphasize that tuning \(\varepsilon\) is a key tradeoff: too much exploration hurts short-term experience; too little exploration can create an “echo effect” where the system stops learning.

**How they evaluate: A/B testing and metrics.**
- They use a robust A/B experimentation framework using **multi-variate stratified sampling**.
- They split an initial audience list into **Variant** (CORE) vs **Control** (production baseline).
- They keep a **holdout** group separate for incremental sales measurement.
- Primary metric: **opt-in rate** (percent of guests who added/opted-in to the offer out of those who received it).
- Secondary metric: **completion rate** (percent of guests who completed the offer out of those who opted in).

**Results they report.**
- They performed **seven tests** and observed a **statistically significant positive lift** in both engagement metrics in each test.
- They say CORE powered **millions** of recommended offers in **2023**.
- They also mention streamlining data prep and deployment using **PySpark** (data handling) and **TensorFlow** (modeling), with training/scoring orchestration on **Kubeflow**.

**Next steps they point to.** They describe this as a shift from cohort-level personalization to guest-level “hyper-personalization,” and they call out future enhancements like multi-objective models that optimize multiple metrics at once.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| **Target Circle** | Target’s loyalty program; the offers in this system are delivered to Target Circle members. |
| **Offer Personalization** | Target Tech AI/ML team that builds systems to recommend offers to guests. |
| **CORE (Contextual Offer Recommendation Engine)** | The system described in the post for recommending personalized offers to guests. |
| **AI/ML** | Artificial intelligence / machine learning; the team and approach are ML-driven. |
| **Engagement** | Guest interactions with offers (e.g., opting in); one of the main success goals. |
| **Incremental revenue / incremental sales** | Business lift attributable to the offers (beyond what would have happened without them). |
| **Target Circle Bonus (TCB)** | Personalized spend-based offers (threshold + reward) delivered in Target Circle. |
| **Spend-based offer** | An offer defined by a spending threshold and a reward amount. |
| **Multi-trip threshold offer** | An offer requiring multiple trips meeting per-trip thresholds before earning a reward. |
| **Example offer (“2×$80 → $15”)** | The concrete TCB example in the post: 2 qualifying purchases of $80+ earns $15 reward. |
| **Guest** | Target’s term for a customer/member receiving offers. |
| **Context** | Features describing the current guest state (profile, behavior, constraints) used for decisioning. |
| **Offer metadata** | Descriptive features about an offer used for modeling and decisioning. |
| **Guest–offer interaction data** | Historical signals of which guests engaged with which offers. |
| **Sparse matrix** | A matrix with mostly zeros; here, most guests haven’t interacted with most offers. |
| **Interaction matrix \(V\)** | A guest×offer matrix representing observed interactions, used as input to factorization. |
| **NNMF** | Non-negative matrix factorization used to “densify” sparse interaction data. |
| **NMF (non-negative matrix factorization)** | Factorization \(V \approx WH^\top\) with non-negative factors, producing latent representations. |
| **Latent factors / latent features** | Learned low-dimensional features that capture hidden structure (guest “tastes”, offer “types”). |
| **Offer latent features \(H\)** | The per-offer latent vectors produced by NNMF and used as offer features for CORE. |
| **Approximate interaction matrix \(I'\)** | A reconstructed/densified version of interactions (e.g., \(I' = WH^\top\)) used for reward estimation. |
| **CMAB (contextual multi-armed bandit)** | A bandit algorithm that chooses an action/offer given context and learns from observed rewards. |
| **Multi-armed bandit (MAB)** | Online learning setup where you repeatedly choose among actions (“arms”) to maximize reward. |
| **Arm / action** | One selectable choice per decision; here, an offer to recommend. |
| **Reward** | The feedback signal (e.g., opt-in/add, completion) used to learn which offers work for which guests. |
| **Bandit feedback** | You only observe reward for offers you showed, not for offers you didn’t show. |
| **Uncertainty** | The fact that true offer effectiveness is initially unknown and must be learned. |
| **Risk–reward balancing** | The need to trade off exploring uncertain offers vs exploiting known-good offers. |
| **Exploration vs exploitation** | Explore = try uncertain offers to learn; exploit = choose the current best-known offer. |
| **Epsilon-greedy** | Strategy: with probability \(\varepsilon\) pick random (explore), else pick best predicted (exploit). |
| **\(\varepsilon\) (epsilon)** | Hyperparameter controlling exploration rate in epsilon-greedy. |
| **Echo effect** | A failure mode they describe: too little exploration locks the model into its current beliefs. |
| **Bias–variance tradeoff (analogy)** | The post analogizes explore/exploit balancing to bias vs variance balancing. |
| **Neural epsilon-greedy agent** | Epsilon-greedy where a deep neural network estimates expected reward per action in context. |
| **Reinforcement learning (RL)** | The broader category of learning from actions and rewards; the post frames the agent as RL-like. |
| **Two-tower model** | Separate networks for guest features and offer features, combined later for a prediction. |
| **Guest network** | The “guest tower” that encodes guest/context features for prediction. |
| **Offer network** | The “offer tower” that encodes offer features (including latent vectors) for prediction. |
| **Common tower / common network** | The shared network that combines guest and offer representations and outputs estimated reward. |
| **Estimated reward** | The model output used to rank/select offers under epsilon-greedy. |
| **Loss function** | Training objective measuring divergence between predicted and actual values; discussed in the post as stabilizing learning. |
| **Overfitting** | A risk they mention; dense interactions and stable loss help guard against it. |
| **A/B experimentation framework** | The system used to test CORE against baseline in controlled online experiments. |
| **Multi-variate stratified sampling** | The sampling method they mention for splitting audiences while balancing covariates. |
| **Variant / control** | Experiment groups: CORE vs baseline method. |
| **Holdout group** | A separate group used for incremental sales measurement (not directly in variant/control). |
| **Opt-in rate** | Primary metric: percent of guests who add/opt-in to the offer among those who received it. |
| **Completion rate** | Secondary metric: percent of opted-in guests who complete/redeem the offer. |
| **Seven tests** | The count of experiments they report; all showed statistically significant positive lift in engagement metrics. |
| **Statistical significance** | The claim that observed lifts were unlikely to be due to random variation. |
| **PySpark** | Spark’s Python API; used for efficient data preparation in their pipeline. |
| **TensorFlow** | Deep learning framework used for training/serving the neural model. |
| **Kubeflow** | Platform used to orchestrate model training and scoring workflows. |
| **Millions of offers (2023)** | Scale claim: CORE powered millions of recommended offers during 2023. |
| **Hyper-personalization** | Their description of moving from cohort-level to per-guest personalization. |
| **Multi-objective models** | Future direction they mention: optimize multiple metrics simultaneously rather than a single engagement signal. |

## TL;DR (5 bullets max)

- **📄 From the source:** Target’s **CORE** recommends personalized Target Circle Bonus offers using a **contextual multi-armed bandit** with a **two-tower neural network** and **epsilon-greedy exploration**, plus **NNMF** to densify a sparse guest–offer interaction matrix.
- **🧠 Engineering knowledge:** This design is a hybrid of **collaborative filtering (matrix factorization)** + **online learning (bandits)**: MF creates informative per-offer features; the bandit handles exploration under uncertainty.
- **🧠 Engineering knowledge:** The “hard part” is not the model—it’s **reward design**, **delayed/biased feedback**, and **safe exploration** (avoid spamming bad offers while still learning).
- **💭 Assumption / hypothetical:** If you score \(G\) guests against \(A\) offers daily, naive scoring is \(O(G\cdot A)\); you usually need candidate generation + top‑K ranking + caching to keep costs bounded.
- **📄 From the source:** Target reports statistically significant lifts in engagement metrics across seven A/B tests; CORE powered **millions** of recommended offers in 2023.

## 1. Prerequisites — concepts you need first

- **Contextual multi-armed bandit (CMAB)**  
  **🧠** You repeatedly choose one action (“arm”) given some context (features), observe a reward, and update your strategy to maximize long‑run reward. “Contextual” means the best arm depends on the user/situation.

- **Exploration vs exploitation**  
  **🧠** Exploit = pick what currently looks best. Explore = try uncertain options to learn. Bandits formalize the tradeoff.

- **Epsilon-greedy**  
  **🧠** With probability \(\varepsilon\), pick a random action (explore); otherwise pick the current best (exploit). Simple, but can be sample‑inefficient vs UCB/Thompson sampling.

- **Matrix factorization / NNMF (non-negative matrix factorization)**  
  **📄+🧠** Given a non-negative matrix \(V\), NMF finds \(W\ge 0\), \(H\ge 0\) so \(V\approx WH^\top\). This yields low‑dimensional “latent factors” for users and items. ([NMF survey](https://arxiv.org/abs/1803.01257))

- **Two-tower models**  
  **🧠** A “user/guest tower” encodes context features; an “offer/item tower” encodes offer features. A joint “head” predicts a score (e.g., expected reward).

- **A/B testing + holdouts**  
  **📄** The source describes control vs variant, with a separate holdout for incremental sales measurement.

## 2. The problem

- **📄 From the source: Business goal**  
  Increase guest engagement and trips by choosing effective Target Circle Bonus (TCB) offers per guest; improve both engagement and incremental revenue.

- **📄 From the source: Data sparsity**  
  Guest–offer interactions are sparse: most guests only interact with a few offers, making direct learning unstable.

- **🧠 Engineering knowledge: Bandit-specific challenges**
  - **Feedback is biased**: you only observe rewards for offers you showed (“bandit feedback”), not for unshown offers.
  - **Rewards can be delayed**: “add” happens quickly, “redeem/complete” can happen days later.
  - **Exploration has product risk**: bad offers degrade trust; you must explore safely.

## 3. The solution at a glance

```mermaid
flowchart LR
  subgraph Offline["Offline (batch)"]
    A["Historical guest-offer interactions (sparse matrix V)"] --> B["NNMF factorization: V ≈ W·Hᵀ"]
    B --> C["Offer latent vectors H (per-offer features)"]
  end

  subgraph Online["Online (serving)"]
    D["Guest context features (profile + behavior + constraints)"] --> E["Guest tower"]
    C --> F["Offer tower (uses offer features incl. H)"]
    E --> G["Common tower → predicted reward per offer"]
    F --> G
    G --> H["Policy: epsilon-greedy (exploit vs explore)"]
    H --> I["Serve offer(s)"]
    I --> J["Observed outcomes (adds, redemptions, etc.)"]
    J --> K["Training / updates"]
  end

  C -. "published features" .-> Online
  K -. "new interactions" .-> Offline
```

- **📄 From the source:** CORE uses **NNMF** to reduce sparsity, then uses a **CMAB** with a **neural epsilon-greedy agent** (guest tower + offer tower + common tower).
- **🧠 Engineering knowledge:** A practical read is: NNMF gives each offer a dense embedding so the neural policy can generalize; the bandit policy enforces exploration while optimizing engagement.

## 4. How it works — step by step

### Running example (we’ll use throughout)

We’ll use a tiny world:

- Guests: \(g_1=\) “new parent”, \(g_2=\) “college student”
- Offers (arms):  
  \(a_1=\) “2×$80 trips → $15”, \(a_2=\) “1×$40 → $5”, \(a_3=\) “beauty bundle reward”
- Reward signal: \(r \in \{0,1\}\) where \(1\) means “offer added” (opt‑in).  
  **🧠** In production you often use a multi-objective reward (adds, redemptions, margin, long‑term value). We’ll keep one reward for clarity.

### 4.1 Build the interaction matrix

- **📄** Construct sparse matrix \(V\) where rows are guests and columns are offers; entries represent observed interactions.

Example (1 means “added at least once”, 0 otherwise):

\[
V=
\begin{bmatrix}
1 & 0 & 0\\
0 & 1 & 0
\end{bmatrix}
\]

This is obviously too sparse to learn per-guest preferences directly.

### 4.2 Densify via NNMF

- **📄** Factorize \(V \approx W H^\top\). Offer latent features are rows of \(H\). (The source later uses \(I' = W H^\top\) as an “approximate interaction matrix”.)
- **🧠** NMF chooses a small latent dimension \(k \ll \min(|guests|,|offers|)\). It captures shared structure (“latent tastes” and “latent offer types”).

Tiny numeric illustration (choose \(k=2\), hypothetical values):

\[
W=
\begin{bmatrix}
1.0 & 0.2\\
0.1 & 0.9
\end{bmatrix},
\quad
H=
\begin{bmatrix}
0.9 & 0.1\\
0.2 & 0.8\\
0.3 & 0.3
\end{bmatrix}
\]

Then \(I' = W H^\top\) yields a dense “compatibility” estimate for each guest–offer pair.

**💭** The source implies reward estimation uses \(I'\). In most bandit systems, the reward should ultimately come from **real observed outcomes** (adds/redemptions), and \(I'\) is better interpreted as a **feature/initialization** (e.g., candidate scores or priors), not as the ground‑truth reward.

### 4.3 Score offers with a two-tower network

- **📄** CORE has:
  - Guest network (context features)
  - Offer network (offer features, including latent \(H\))
  - Common tower that combines both and outputs estimated reward

**🧠** Conceptually:

- Guest tower outputs vector \(u \in \mathbb{R}^d\)
- Offer tower outputs vector \(v_a \in \mathbb{R}^d\)
- Common head predicts \(\hat{r}(g,a)\) via an MLP on \([u; v_a; u\odot v_a]\) (one common pattern)

### 4.4 Pick offers with epsilon-greedy

- **📄** With probability \(\varepsilon\), pick random offer(s); otherwise pick the best predicted reward.

Sequence diagram (single guest request):

```mermaid
sequenceDiagram
  participant FE as Offer surfaces (app/web/store)
  participant CORE as CORE serving
  participant FS as Feature store
  participant M as Model (two-tower)
  participant L as Logging/metrics

  FE->>CORE: Request offers for guest g (context id)
  CORE->>FS: Fetch guest context + constraints
  FS-->>CORE: Context features
  CORE->>M: Score candidate offers
  M-->>CORE: Predicted rewards per offer
  CORE->>CORE: Epsilon-greedy select
  CORE-->>FE: Top offer(s)
  FE->>L: Log impressions
  FE->>L: Log outcomes (add/redeem) when they happen
```

## 5. Deep dive — internals

### 5.1 What exactly is the “context” for offers?

- **📄** The source says the feature set includes **transactions, promotions, and guest behavior**.
- **🧠** Typical context features for offer bandits:
  - **Guest**: recent spend, category affinity, trip frequency, budget sensitivity
  - **Offer history**: prior adds/redeems, saturation (how many offers shown recently)
  - **Seasonality**: holiday, weekly cycles, local events
  - **Constraints**: legal/privacy choices; eligibility rules; inventory/promo availability

### 5.2 Reward design: adds vs redemptions vs incremental revenue

- **📄** Primary metric mentioned: **opt-in rate** (adds / delivered). Secondary: completion rate.
- **🧠** Common production complication: rewards have different delays and different causal meaning.
  - “Add” is a fast signal but may not correlate with incremental revenue.
  - “Redeem/complete” is closer to business value but delayed and sparser.
  - “Incremental revenue” requires causal measurement (holdouts, diff‑in‑diff, etc.).

**🧠 Practical pattern:** learn a *short-horizon reward* online (bandit), and use **offline evaluation + holdouts** to monitor long-horizon value and prevent gaming.

### 5.3 Where NNMF fits (and where it doesn’t)

- **📄** They use NNMF to reduce sparsity and leverage offer latent features \(H\) as per-arm features.
- **🧠** Think of NNMF as a way to construct **per-offer embeddings** using co-interaction structure. This helps the policy generalize:
  - If a guest likes “family grocery” offers, the model can infer they might like other offers with similar latent factors.

**🧠 Limitations:**
- NMF is usually **static/offline** and can lag behind shifting behavior.
- It struggles with **new offers** (cold start) unless you inject metadata features.

### 5.4 Alternative CMAB policies (worked examples)

CORE uses **neural epsilon-greedy**. Two classic contextual bandit baselines are **LinUCB** and **contextual Thompson sampling**.

#### (A) LinUCB (disjoint model) — worked example

**📄 External reference:** LinUCB selects
\[
a_t=\arg\max_a \left(x_{t,a}^\top \hat{\theta}_a + \alpha \sqrt{x_{t,a}^\top A_a^{-1}x_{t,a}}\right)
\]
with ridge-regression updates. ([Li et al. 2010](https://arxiv.org/abs/1003.0146))

**Running example:** let context features be \(x=[1,\ \text{priceSensitive}]\).

- For guest \(g_1\): \(x_{t,a}=[1, 0.8]\) for all offers (same guest context; disjoint model differs per offer via \(\theta_a\)).
- Initialize for each offer \(a\): \(A_a = I_2\), \(b_a=[0,0]\), \(\hat{\theta}_a=A_a^{-1}b_a=[0,0]\).
- Choose \(\alpha=1\).

Compute UCB for any offer (since all equal at start):
\[
s_a = 0 + 1\cdot\sqrt{x^\top I x} = \sqrt{1^2+0.8^2} \approx 1.28
\]
Tie-break arbitrarily: pick \(a_2\). Observe reward \(r=1\) (guest adds).

Update \(A_{a_2}\leftarrow A_{a_2}+xx^\top\),
\[
xx^\top=\begin{bmatrix}1\\0.8\end{bmatrix}\begin{bmatrix}1&0.8\end{bmatrix}
=\begin{bmatrix}1&0.8\\0.8&0.64\end{bmatrix}
\]
so
\[
A_{a_2}=\begin{bmatrix}2&0.8\\0.8&1.64\end{bmatrix},\quad
b_{a_2}\leftarrow b_{a_2}+xr=\begin{bmatrix}1\\0.8\end{bmatrix}
\]
Now \(a_2\) will tend to look better for similar contexts, and its uncertainty term shrinks as \(A^{-1}\) shrinks.

**🧠 Why this matters here:** this is the “clean” mathematical version of what CORE’s neural model is doing—learn a reward predictor and add exploration pressure via uncertainty. Neural epsilon-greedy doesn’t explicitly compute uncertainty; you usually approximate it via ensembles, dropout, bootstrap, or replace epsilon-greedy with a UCB/TS-style method.

#### (B) Contextual Thompson sampling (linear payoff) — worked example

**📄 External reference:** sample a parameter vector \(\tilde{\mu}\) from a posterior and pick the arm with the highest sampled expected reward. ([Agrawal & Goyal 2012](https://arxiv.org/abs/1209.3352))

**Running example:** treat reward mean as \(x^\top \mu\). Suppose after some history you have:
- \(\hat{\mu}=[0.2,\ 0.4]\)
- \(B = I + \sum xx^\top = \begin{bmatrix}5&1\\1&3\end{bmatrix}\)
- Variance scale \(v^2=1\) (hypothetical).

Sample \(\tilde{\mu}\sim \mathcal{N}(\hat{\mu}, B^{-1})\). One possible sample:
\(\tilde{\mu}=[0.0,\ 0.9]\).

Then predicted reward for guest context \(x=[1,0.8]\) is:
\[
x^\top \tilde{\mu} = 1\cdot 0.0 + 0.8\cdot 0.9 = 0.72
\]
If another offer has a different feature vector (e.g., offer-specific features appended), TS will randomize choices proportional to plausibility, often exploring more efficiently than epsilon-greedy.

### 5.5 Production pipeline: offline + online loops

- **📄** The source mentions **PySpark** for data handling, **TensorFlow** for ML, and orchestration on **Kubeflow**.
- **🧠 Typical setup:**
  - Batch ETL builds training examples from impression logs + outcomes.
  - Train policy/value model (two-tower) + periodically update NNMF.
  - Online serving uses latest model + feature store.
  - Guardrails enforce eligibility/privacy and limit exploration rate.

## 6. Scaling & performance math

### 6.1 Where compute goes (hypothetical, but realistic)

Assume:

- **💭** \(G = 50\) million guests eligible in a campaign
- **💭** \(A = 5{,}000\) candidate offers (arms)
- **💭** You want to serve \(k=3\) offers per guest per week

Naively scoring all offers per guest costs \(G\cdot A = 2.5\times 10^{11}\) scores — too big.

**🧠 How this is usually fixed:**

- **Candidate generation**: narrow to \(C\) offers per guest (e.g., \(C=200\)) using cheap heuristics/MF similarity/rules.
- **Neural ranking**: score only \(C\) candidates, then pick top‑\(k\).

Then online ranking cost is \(G\cdot C = 1\times 10^{10}\) scores/week. Still large, but feasible with batch scoring + caching + incremental updates (and not all guests refresh simultaneously).

### 6.2 NNMF complexity (offline)

- **🧠** If \(V\) is sparse with \(nnz\) nonzeros and rank \(k\), many NMF solvers scale roughly with \(O(nnz\cdot k)\) per iteration (solver-dependent).
- **🧠** This is why NNMF is typically **offline**, not per-request.

### 6.3 Bandit exploration cost

- **🧠** Epsilon-greedy “wastes” \(\varepsilon\) fraction of traffic on random actions.
- **💭** If \(\varepsilon=0.05\) and you have 100M impressions/day, you spend 5M impressions/day exploring. That can be acceptable if you gate exploration to “safe” offers and monitor guardrails.

## 7. Design decisions & alternatives

| Choice | Why it helps | Tradeoffs / risks | Alternative |
|---|---|---|---|
| **NNMF + bandit** | Densifies sparse interactions and enables generalization | Offline staleness; cold start for new offers | Pure content-based model; sequence model; graph embeddings |
| **Neural epsilon-greedy** | Simple exploration knob; easy to explain | Can explore inefficiently; no calibrated uncertainty | LinUCB; Thompson sampling; ensemble‑UCB; bootstrapped TS |
| **Two-tower architecture** | Scales to many offers; decouples guest and offer features | Needs careful negative sampling & logging | Single tower; factorization machines |

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| **Delayed rewards (redemptions arrive days later)** | Data freshness monitors; label-lag dashboards | Policy over-optimizes short-term “adds” | Train multi-head model; add reward shaping | Explicitly model delay; causal holdouts |
| **Exploration hurts UX** | CTR/add drop alerts; complaint signals | Guest trust loss | Reduce \(\varepsilon\); safe-explore subset | Guardrails; per-guest exploration caps |
| **Hot offer / supply constraints** | Inventory/promo constraint checks | Recommend unavailable offers | Fallback to eligible offers | Real-time eligibility filters |
| **Feedback loop / echo chamber** | Diversity metrics drop; entropy drop | Model gets stuck | Inject diversity constraints | Minimum exploration; novelty constraints |
| **Privacy/consent mismatch** | Compliance audits; policy violations | Legal risk | Kill switch; blocklist features | Centralized privacy filtering and feature governance |

## 9. Critical evaluation

- **Strengths**
  - **📄** Explicit exploration mechanism (epsilon-greedy) rather than pure supervised ranking.
  - **📄** NNMF addresses sparsity and produces reusable offer embeddings.

- **Weaknesses / hidden assumptions**
  - **💭** Using \(I'\) as “reward” would be problematic if interpreted literally; rewards should come from actual outcomes.
  - **🧠** Epsilon-greedy exploration is often not the best use of traffic; uncertainty-aware exploration (TS/UCB) tends to be more sample-efficient.
  - **🧠** Offer recommendation has strong **constraints** (eligibility, fairness, budget caps). The blog doesn’t detail constraint handling; in practice it can dominate the system.

- **Improvements (practical)**
  - Replace random exploration with **safe exploration**: explore within a filtered “good enough” set.
  - Add **uncertainty estimation** (ensembles) and move from epsilon-greedy to UCB/TS.
  - Add **off-policy evaluation** to test policy changes before full rollout.

## 10. Interview angle (Staff / Principal)

### How to present this design in an interview

- Start with the constraint: **bandit feedback + sparse interactions + product risk**.
- Explain the hybrid: **matrix factorization for representation**, **bandit policy for exploration**, **A/B + holdouts for causal measurement**.
- Highlight operations: **logging**, **reward lag**, **safety guardrails**, **drift monitoring**, **kill switches**.

### Follow-up questions with model answers

- **Q: Why bandits instead of a supervised ranker?**  
  **A:** **🧠** A supervised ranker learns from historical exposure bias and doesn’t optimize exploration; bandits explicitly trade off learning vs earning under partial feedback.

- **Q: What’s the biggest production risk?**  
  **A:** **🧠** Reward definition + delayed feedback + safe exploration. A small change in reward can cause large behavioral shifts (Goodhart’s law).

- **Q: How do you evaluate before shipping?**  
  **A:** **🧠** Offline replay / off-policy estimators (when possible), then staged A/B with guardrails, plus a persistent holdout for incrementality.

### Common mistakes

- **🧠** Treating “click/add” as the true business value without incrementality measurement.
- **🧠** Exploring uniformly at random over a huge action space.
- **🧠** Ignoring constraints until after model output (should be first-class).

## 11. Key insights & reusable patterns

- **Hybrid representation + online learning**: use offline embeddings to make online learning feasible under sparsity.
- **Separate concerns**: candidate generation vs ranking vs policy/exploration vs constraints.
- **Measure causality**: bandits optimize what you measure; keep holdouts and incrementality discipline.

## 12. Common misconceptions

- **“Epsilon-greedy is enough.”**  
  **🧠** It’s often a baseline; uncertainty-aware policies can learn faster for the same exploration cost.

- **“Matrix factorization solves sparsity.”**  
  **🧠** It helps, but cold start and drift remain; metadata + continual updates matter.

## 13. Revision cheat sheet

- **NNMF:** \(V \approx W H^\top\) → dense latent vectors, especially per-offer \(H\).  
- **Bandit goal:** maximize long-run reward under partial feedback.  
- **Epsilon-greedy:** explore with prob \(\varepsilon\).  
- **LinUCB:** optimistic bonus \(\propto \sqrt{x^\top A^{-1}x}\).  
- **Thompson sampling:** sample parameters → randomized exploration.

## 14. Self-test questions

<details><summary>Answer</summary>
1) **Why does partial feedback matter?**  
Because you only observe outcomes for shown offers; learning is biased by your own policy.  

2) **What does NNMF buy you in a bandit?**  
Dense latent factors so the model can generalize from few interactions and avoid per-guest/per-offer sparsity.  

3) **Why is epsilon-greedy risky in retail?**  
Random exploration can show irrelevant offers, hurting UX and trust; you need guardrails or safer exploration.  
</details>

## References

- Target Tech: [Contextual Offer Recommendations Engine at Target](https://tech.target.com/blog/contextual-offer-recommendation-engine)  
- Gillis (survey): [Nonnegative Matrix Factorization for Signal and Data Analytics](https://arxiv.org/abs/1803.01257)  
- Li et al.: [A Contextual-Bandit Approach to Personalized News Article Recommendation (LinUCB)](https://arxiv.org/abs/1003.0146)  
- Agrawal & Goyal: [Thompson Sampling for Contextual Bandits with Linear Payoffs](https://arxiv.org/abs/1209.3352)  
- Lattimore & Szepesvári (survey): [A Survey on Contextual Multi-armed Bandits](https://arxiv.org/abs/1508.03326)
