# Improving Instagram notification management with machine learning and causal inference — Explained

> **Source:** [Improving Instagram notification management with machine learning and causal inference](https://engineering.fb.com/2022/10/31/ml-applications/instagram-notification-management-machine-learning/) · Meta Engineering · October 31, 2022
> **Concept:** 13-notifications
> **Related sources used:** none
> **Access notes:** fetched directly from local cache; images not captured, diagrams recreated from text
> **Reading time:** ~45 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: Instagram uses notifications to help people discover and consume content efficiently.
As Instagram added more notification types, some people started receiving **too many** notifications or notifications that aren’t important to them.

📄 From the source: The blog focuses on **daily digest push notifications about stories**.
These notifications contain a “digest” (a list) of Stories that are ready to watch.

📄 From the source: A common industry solution is a **CTR (click-through rate) model** that predicts how likely a person is to click a notification.
Instagram used CTR predictions as a proxy for “notification quality”.
If predicted CTR is low, the notification is dropped mid-flight and not sent.

📄 From the source: CTR-based filtering improved the average click rate vs not using a model.
But it also meant a large portion of digests were being sent to **highly active** Instagram users.
For those users, even without the digest, they would likely see the same Stories **organically** (by opening the app and browsing).

📄 From the source: That observation creates an opportunity: send fewer notifications to highly active users (less spam), but keep engagement healthy.
The hard part is picking the right users to reduce sending for.
If you reduce notifications to users because they are active (while receiving notifications), you might cause them to become less active.
So naive “send less to active people” could backfire by reducing engagement.

📄 From the source: Meta reframes this as a **user selection** and **budget allocation** problem.
Assume there is a (fixed) computational cost to send each digest and a total budget.
You want to allocate sends to the users where sending creates the most incremental value.

📄 From the source: They define an incremental value per user \(u_i\) as:
\[
u_i = \Pr_i(\text{active} \mid do(\text{send notification})) - \Pr_i(\text{active} \mid do(\text{drop notification}))
\]
This is “how much more active the user becomes because you sent this digest”.
Some users would be active even if you did not send, so their incremental value is small.
Sending to them is inefficient and may spam them.

📄 From the source: If you could estimate \(u_i\) for all eligible notifications, the solution is straightforward:
sort by incremental value descending, then send the top items until you hit your volume budget.

📄 From the source: The challenge is estimating incremental value **before** deciding to send or drop, because for each eligible notification you only observe one world: sent or dropped.
That’s a causal inference problem.
They use **uplift modeling** by designing a randomized experiment.

📄 From the source: In their experiment, each eligible digest notification is randomly sent or dropped with 50% probability (Figure 1).
This generates data with both treated (sent) and control (dropped) outcomes, allowing estimation of incremental impact.

📄 From the source: Based on the experiment data, they built a **neural network-based uplift model** that predicts the incremental impact of sending vs not sending at the user level.

📄 From the source: In practice notifications are generated and scored **online**, so you cannot precompute incremental impact for “all candidates” ahead of time.
They need an online decision rule.

📄 From the source: A simple online approach is a threshold rule:
if the uplift score is above a threshold, send; otherwise drop.
This is intended to maintain a fixed sending rate \(r\) (where \(0 < r < 1\)).

📄 From the source: In online testing they saw sending rate fluctuations because model scores shift over time (distribution shift, model updates, traffic mix changes, etc.).

📄 From the source: To stabilize the sending rate, they use an **online quantile computation service** to transform raw uplift estimates into a standard uniform distribution \(Z \sim U(0,1)\) while preserving rank order (Figure 2).
Then, to achieve a send rate \(r\), they send if \(Z \ge 1 - r\), because \(\Pr(Z \ge 1-r) = r\).

📄 From the source: Using this approach (targeting users + notifications with high incremental impact), they reduced sending volume substantially compared to CTR filtering and saw no decline in user engagement.
They also highlight two benefits: improved user experience and reduced resource usage.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Notification | A message delivered to a device/app surface to prompt a user action or awareness. |
| Push notification | A notification delivered via the mobile OS push channel, shown outside the app. |
| Daily digest notification | A bundled notification summarizing multiple items (here, a digest of Stories). |
| Instagram Stories | Short-lived content units; the notification lists Stories that are ready to view. |
| Organic view | User consumes content without being prompted by a specific notification (e.g., opens app normally). |
| Notification quality | A proxy goal for “this notification is useful, not spammy” (often approximated with engagement metrics). |
| Click-through rate (CTR) | Probability the user clicks the notification; often used as a relevance proxy. |
| CTR model | ML model that predicts CTR for each notification; used here as a filter to drop low-quality items. |
| Filtering | Dropping notifications that are predicted to be low value, before sending. |
| Ranking | Ordering candidates by a score (e.g., CTR, uplift) to choose what to send first under a budget. |
| Volume / sending volume | How many notifications you send over a time window; can be constrained for UX and cost reasons. |
| Sending budget | A constraint on total volume or compute cost allocated to notifications. |
| User cohort | A segment of users grouped by behavior/attributes, used to target decisions. |
| User activeness | Whether a user is “active” in a time window (the blog’s example outcome). |
| Incremental value | The extra outcome caused by sending vs not sending (causal effect). |
| Causal inference | Methods to estimate cause→effect, not just correlation. |
| Counterfactual | The unobserved “what would have happened if we made the opposite decision”. |
| \(do(\cdot)\) operator | Notation from causal inference indicating an intervention (sending or dropping), not an observed correlation. |
| Randomized experiment | A/B test style setup where assignment (send/drop) is random to identify causal effects. |
| Treatment / control | Two groups in an experiment: treated gets the intervention (send), control does not (drop). |
| Uplift modeling | Modeling the difference in outcome between treatment and control, often per user/item. |
| Uplift score | The model’s estimate of incremental impact for a user/notification. |
| Neural network uplift model | A neural network trained to predict uplift from features, using randomized data. |
| Online scoring | Computing a score in real time at request time (as notifications are generated). |
| Thresholding | Sending if score ≥ threshold; a simple policy for budget control. |
| Sending rate \(r\) | Fraction of eligible notifications that you send (targeted). |
| Score distribution shift | When the distribution of model outputs changes over time due to data/model/environment changes. |
| Quantile | The value below which a given fraction of scores falls; used for percentile mapping. |
| Quantile computation service | A system that estimates score percentiles online to support transformations/control. |
| Order-preserving transform | A transformation that keeps ranking the same (monotonic mapping). |
| Uniformization | Mapping scores to \(U(0,1)\) so thresholds correspond to stable rates. |
| Calibration (supporting) | Adjusting scores to match probabilities; distinct from the rank-preserving quantile mapping used here. |
| Exploration vs exploitation (supporting) | Trading off learning (randomization) vs optimizing (sending to best predicted). |
| Engagement | A broad set of user activity metrics; here, the blog mentions “no decline in user engagement.” |
| Resource usage | Compute/infra cost; fewer sends typically means fewer downstream computations and deliveries. |
| Notification management | Policies and systems controlling what to send, when, and to whom. |

## TL;DR (5 bullets max)

- **CTR filtering improves clicks but can over-send to highly active users** who would view Stories organically anyway.
- **Model the goal as incremental impact (uplift), not just click probability**: send when it causally increases activeness.
- **Estimate uplift using a randomized send/drop experiment**, then train a neural uplift model from treated vs control outcomes.
- **Control online volume with a rank-preserving quantile transform** so “send rate \(r\)” stays stable even if raw scores drift.
- **Online experiments trade off learning vs UX/cost**: you need randomization to measure causal effects, but it changes what users see.

## 1. Prerequisites — concepts you need first

### 1.1 Correlation vs causation (why CTR isn’t “incremental”)

**What it is:** Correlation says “users who click notifications are active.” Causation asks “did the notification make them active?”

**Why it matters here:** The blog’s goal is to reduce spam without harming engagement. That requires knowing the **incremental** effect of sending.

**How it works (tiny example):**  
💭 Assumption / hypothetical: Two users both have 80% probability of being active tomorrow.  
- User A: 80% whether you send or not → uplift \(=0\).  
- User B: 20% if dropped, 80% if sent → uplift \(=0.6\).  
CTR might be high for both, but only B “needs” the notification.

### 1.2 The counterfactual problem (why you need experiments)

**What it is:** For a specific candidate notification, you cannot observe “sent outcome” and “dropped outcome” at the same time.

**Why it matters here:** The blog explicitly says you can’t observe both scenarios for the same notification, so uplift estimation is a causal inference problem.

**How it works (tiny example):**  
If you sent Alice a digest and she became active, you still don’t know if she’d have been active anyway (organic use). Randomization creates a comparable group where you drop similar notifications and observe their activeness.

### 1.3 Randomized experiments: treatment vs control

**What it is:** Randomly assign eligible candidates to treatment (send) or control (drop) to identify causal effects.

**Why it matters here:** The blog’s Figure 1 is exactly this: drop with 50% probability for uplift modeling data.

**How it works (tiny example):**  
💭 Assumption / hypothetical: For 10,000 eligible users, send to 5,000 and drop for 5,000 (random). Compare activeness rates. If treated is 42% active and control is 40%, average uplift is 2 percentage points for that population.

### 1.4 Uplift modeling (CATE-style thinking)

**What it is:** Predict how treatment changes outcomes for each user (or user+notification), not just the outcome itself.

**Why it matters here:** The blog’s incremental value \(u_i\) is exactly an uplift quantity.

**How it works (tiny example):**  
💭 Assumption / hypothetical: A model outputs \(u_i\) for two users: Alice 0.01, Bob 0.20. Under a budget, you send to Bob first because he’s predicted to gain more from the notification.

### 1.5 Quantiles and rate control (why uniformization stabilizes volume)

**What it is:** Quantiles (percentiles) tell you where a score sits in its distribution.
Mapping a score to its percentile gives a \(0..1\) value that is comparable over time if the mapping is recomputed online.

**Why it matters here:** The blog uses an online quantile service to map uplift scores to a uniform \(Z\) so a fixed threshold yields a stable send rate \(r\).

**How it works (tiny example):**  
💭 Assumption / hypothetical: You target \(r=0.2\).  
If \(Z \sim U(0,1)\), sending when \(Z \ge 0.8\) sends ~20% of candidates regardless of how “wide” the raw scores are today.

### 1.6 Training vs inference (two different jobs)

**What it is:** Training learns model parameters from historical labeled data; inference applies the trained model to score new candidates online.

**Why it matters here:** The blog describes collecting randomized experiment data (training) and then making online send/drop decisions (inference).

**How it works (tiny example):**  
- **Training:** use past features + randomized send/drop + observed activeness to learn \(f_\theta(x) \approx \hat u\).  
- **Inference:** for a new candidate with features \(x\), compute \(\hat u=f_\theta(x)\), transform to \(Z\), then decide send/drop.

## 2. The problem

- **Context:** Daily digest push notifications about Stories help people discover content efficiently.
- **What changed:** As notification types increased, users risk receiving excess notifications or low-importance ones.
- **Previous approach:** Use a CTR model to predict click probability and drop low-CTR digests.
- **Why it broke (for this goal):**
  - 📄 From the source: CTR filtering improved average click rate.
  - 📄 From the source: But it over-targeted relatively active users who would view Stories organically anyway.
  - 🧠 Engineering knowledge: CTR optimizes for “clicked” conditional on sending, but doesn’t directly optimize for “send only when it changes the user outcome” (incrementality).
- **Requirement implied by the blog:** Reduce notification volume (less spam + less cost) **without decreasing engagement**.
- **Core risk called out:** If you reduce sends for the wrong users, you might reduce their activeness (engagement decline).

## 3. The solution at a glance

```mermaid
flowchart LR
  subgraph Offline["Offline: experiment + training"]
    A["Eligible digest candidates"] --> B["Randomized assignment<br/>send vs drop (50%)"]
    B --> C["Observe outcomes<br/>user activeness, engagement"]
    C --> D["Train uplift model<br/>NN predicts incremental impact u_hat"]
  end

  subgraph Online["Online: scoring + rate control"]
    E["New eligible digest candidate"] --> F["Compute features<br/>(user, digest, context)"]
    F --> G["Uplift model inference<br/>u_hat = f(x)"]
    G --> H["Quantile transform service<br/>Z = Q(u_hat) ~ U(0,1)"]
    H --> I["Policy: send if Z ≥ 1 - r"]
    I --> J["Send push"] 
    I --> K["Drop notification"]
  end

  D --> G
```

One paragraph:
Instead of predicting whether a user will click a digest (CTR), Meta estimates the **incremental impact** of sending it.
They collect causal training data via randomized send/drop, train an uplift model, and then in production score each candidate online.
To keep volume stable even when scores drift, they map raw uplift scores to a uniform percentile \(Z\) using an online quantile service and send the top \(r\) fraction.

## 4. How it works — step by step

We’ll trace one concrete running example: **one user, one “digest window,” and multiple candidate notifications** competing for limited volume.

### Running example: one user’s candidate digests

💭 Assumption / hypothetical: In one day, user `U123` is eligible for **three** digest pushes about Stories (e.g., different story sets, or different times), plus other notification types.
We’ll focus only on story digests because that’s what the blog describes.

| Candidate | Short description | What happens if sent? | What happens if dropped? |
|---|---|---|---|
| N1 | “Stories from close friends” digest | User might click, might become active | User might open IG anyway and see stories organically |
| N2 | “Popular stories” digest | Might not change behavior | Might not change behavior |
| N3 | “Missed stories” digest | Could bring user back | If dropped, user might not open |

The system’s job is to decide, online, which of N1/N2/N3 to send given a target send rate \(r\) (or budget).

### Step-by-step flow (training vs inference called out)

1. **(Training data collection)** For each eligible digest candidate, randomly assign: **send** (treatment) or **drop** (control).  
   📄 From the source: Figure 1 drops with 50% probability.
2. **(Training labels)** Observe outcomes in a measurement window (example outcome: user activeness).  
   📄 From the source: incremental value is defined using activeness probability.
3. **(Training)** Train a neural uplift model to predict \(\hat u\) (incremental impact) from features.  
   📄 From the source: neural network-based uplift model.
4. **(Inference, online)** For a new candidate digest for `U123`, compute features and run model inference: \(\hat u = f(x)\).
5. **(Inference, online)** Transform \(\hat u\) to an order-preserving percentile \(Z \in (0,1)\) via an online quantile computation service.  
   📄 From the source: Figure 2, \(Z \sim U(0,1)\) while preserving order.
6. **(Inference, online)** Apply policy: send if \(Z \ge 1-r\), else drop.  
   📄 From the source: \(\Pr(Z \ge 1-r)=r\).
7. **(Outcome)** The selected digests are delivered; volume is controlled; engagement is monitored for regression.  
   📄 From the source: reduced volume with no decline in engagement.

### Sequence diagram (online decision)

```mermaid
sequenceDiagram
  participant App as Notification generator
  participant Feat as Feature service
  participant Model as Uplift model
  participant Quant as Quantile service
  participant Gate as Send-rate gate
  participant Push as Push delivery

  App->>Feat: Request features for user+digest
  Feat-->>App: Feature vector x
  App->>Model: Score uplift u_hat = f(x)
  Model-->>App: Raw uplift score u_hat
  App->>Quant: Transform to percentile Z
  Quant-->>App: Z in (0,1), order-preserving
  App->>Gate: Decide with r, send if Z ≥ 1 - r
  alt Send
    Gate->>Push: Send notification
  else Drop
    Gate-->>App: Drop candidate
  end
```

## 5. Deep dive — internals

### 5.1 Notification volume optimization as a budget allocation problem

In simple terms: you have more eligible notifications than you want to send, so you spend your limited “send budget” on the candidates that create the most incremental value.

📄 From the source: The blog assumes a fixed computational cost per notification and a total budget.

**Budgeted optimization (conceptual):**
💭 Assumption / hypothetical: Suppose you can send at most 1 of `U123`’s three story digests today.
Your uplift model predicts:

| Candidate | \(\hat u\) (predicted incremental activeness) |
|---|---|
| N1 | 0.01 |
| N2 | 0.00 |
| N3 | 0.08 |

Then the budget allocator would pick **N3**.
This is “volume optimization”: you reduce sends (N1, N2 dropped) while preserving (or improving) the causal impact of the sends you keep.

**Key point:** CTR could still be high for N1 (active user clicks lots), but uplift for N1 can be low because the user would be active anyway.

### 5.2 Why CTR filtering and uplift targeting behave differently

In simple terms: CTR models answer “will they click if we send?” uplift models answer “what changes if we send?”

📄 From the source: CTR filtering improved click rates but sent many digests to highly active users.

**Worked example (same CTR, different uplift):**
💭 Assumption / hypothetical:

| User | Predicted CTR | \(\Pr(active \mid do(send))\) | \(\Pr(active \mid do(drop))\) | Uplift \(u\) |
|---|---:|---:|---:|---:|
| Active user | 0.6 | 0.90 | 0.89 | 0.01 |
| Infrequent user | 0.2 | 0.40 | 0.20 | 0.20 |

If you optimize CTR, you send to the active user.
If you optimize uplift under a volume budget, you send to the infrequent user.

### 5.3 The randomized send/drop experiment (Figure 1) and what it buys you

In simple terms: randomization makes “sent” and “dropped” groups comparable, so differences in outcomes can be attributed to sending.

📄 From the source: Each eligible notification is dropped randomly with 50% probability.

```mermaid
flowchart TD
  A["Eligible story digest candidate"] --> B{"Random coin flip"}
  B -->|"50%"| C["Send (treatment)"]
  B -->|"50%"| D["Drop (control)"]
  C --> E["Observe activeness/engagement"]
  D --> E
```

🧠 Engineering knowledge: This experiment has a product trade-off:
you are intentionally dropping notifications you might have sent, which can reduce short-term engagement for some users.
But you gain unbiased data to estimate causal effects and improve long-term policy.

### 5.4 What an “uplift model” looks like operationally

In simple terms: you train a model to estimate “difference between treatment and control outcomes” as a function of features.

📄 From the source: Meta trained a neural network-based uplift model.

🧠 Engineering knowledge: There are multiple uplift modeling patterns; one common approach is “two-model” (predict outcomes under treat and control separately) or “single-model with treatment indicator + interaction”.
The blog doesn’t specify which; what matters is the output is an incremental estimate \(\hat u\).

**Minimal pseudocode (conceptual):**

```text
Inputs per training example:
  x = features(user, digest, context)
  t = 1 if sent else 0  (randomized)
  y = 1 if user active in window else 0

Train NN to predict y from (x, t) and derive uplift u_hat(x) = y_hat(x, t=1) - y_hat(x, t=0)
```

**Training vs inference callout:**
- **Training** uses \((x, t, y)\) where \(t\) is randomized.
- **Inference** uses only \(x\), then evaluates both \(t=1\) and \(t=0\) (conceptually) to compute uplift.

### 5.5 Online scoring constraints (why you can’t precompute everything)

In simple terms: notifications are generated in real time, so you must decide send/drop while the pipeline is running.

📄 From the source: Notifications are generated and scored online, so you cannot have incremental impact estimates ready for all candidates in advance.

🧠 Engineering knowledge: “Online” constraints typically include:
- latency budgets (you must decide fast enough to not delay delivery),
- freshness (features depend on recent user actions),
- compute budgets (model inference cost),
- and coupled decisions (many candidates compete for limited volume).

**Worked example: what “online” forces you to do**

💭 Assumption / hypothetical: `U123` opens Instagram at 09:00, triggering a near-real-time eligibility check for a story digest.
At that moment:
- you do **not** know how many other candidates will be generated later today (so you can’t globally sort “all candidates”),
- you do **not** want to block the send pipeline waiting for heavy batch jobs,
- and you must decide quickly enough that the notification (if sent) is still timely.

So the pipeline becomes a streaming decision:

```mermaid
flowchart LR
  A["Candidate appears now<br/>(user U123, digest N3)"] --> B["Compute/lookup features<br/>(recent activity, story set, context)"]
  B --> C["Model inference<br/>u_hat = f(x)"]
  C --> D["Quantile transform<br/>Z = Q(u_hat)"]
  D --> E{"Send now?"}
  E -->|"yes"| F["Enqueue push send"]
  E -->|"no"| G["Drop and log decision"]
```

This is why the blog’s online policy is threshold-based (after quantile mapping): each candidate is judged as it arrives, without needing the full day’s candidate set up front.

### 5.6 Stabilizing send rate with an order-preserving quantile transform (Figure 2)

In simple terms: if model scores drift, a fixed raw-score threshold sends too many or too few notifications; converting scores to percentiles fixes the rate.

📄 From the source: They transform uplift estimates to a standard uniform \(Z \sim U(0,1)\) while preserving order, then send when \(Z \ge 1-r\).

**Why a fixed threshold fails (intuition):**
💭 Assumption / hypothetical:
- Day 1: uplift scores are mostly between 0 and 0.1; threshold 0.05 sends ~30%.
- Day 2: scores compress to 0 and 0.02; the same threshold 0.05 sends ~0%.

So volume swings even if user behavior did not change much.

**Quantile mapping mechanism (worked example):**
💭 Assumption / hypothetical: In the last minute, the quantile service sees 5 raw uplift scores:

| Raw uplift \(\hat u\) | Rank (low→high) | Quantile \(Z\) |
|---:|---:|---:|
| 0.01 | 1/5 | 0.2 |
| 0.02 | 2/5 | 0.4 |
| 0.05 | 3/5 | 0.6 |
| 0.08 | 4/5 | 0.8 |
| 0.20 | 5/5 | 1.0 |

If you target \(r=0.2\), you send when \(Z \ge 0.8\).
So you send the top 20% by rank (here, scores at \(Z=0.8\) and \(1.0\), depending on tie/definition).

**Important nuance:** This is rank-based control, not probability calibration.
It preserves ordering (who is higher uplift than whom), then selects the top fraction.

## 6. Scaling & performance math

📄 From the source: The blog assumes there is a fixed compute cost per send and a total budget.
It does not publish concrete Meta numbers.

💭 Assumption / hypothetical (clearly labeled): Suppose
- eligible story-digest candidates per day: \(N\)
- cost per send (downstream compute + delivery): \(c\)
- daily budget: \(B\)

Then the feasible send volume is:
\[
N_{\text{send}} \le \frac{B}{c}
\]

**What is the real bottleneck?**  
🧠 Engineering knowledge: For notification systems, bottlenecks commonly include:
- delivery throughput limits (push gateways, downstream fanout),
- compute to generate/rank candidates,
- and user-experience constraints (too many sends increases opt-outs / annoyance).

This design addresses the bottleneck by:
- **Reducing volume** (send fewer notifications overall).
- **Keeping outcome stable** (target incremental impact to avoid engagement decline).
- **Keeping volume stable over time** (quantile transform keeps send rate \(r\) stable despite score drift).

**At 10x / 100x scale (qualitative):**
- 10x candidates: rank-based thresholding still sends fraction \(r\), but quantile computation must scale (streaming quantiles, sharded aggregations).
- 100x candidates: model inference cost dominates; you may need cheaper models, batching, caching features, and early exits.

## 7. Design decisions & alternatives

### Why uplift instead of CTR?

| Approach | Optimizes | Pros | Cons | When it fits |
|---|---|---|---|---|
| CTR filtering | “Click if sent” | Simple; aligns with clicks | Can over-send to already-active users; not incremental | When clicks are the product goal and volume is not the limiting factor |
| Uplift targeting | “Incremental impact of sending” | Supports volume reduction without losing engagement | Harder: needs experiments; causal modeling complexity | When you must reduce sends/cost and avoid spamming users |

### Alternative ways to control volume online

| Method | Idea | Tradeoffs |
|---|---|---|
| Fixed raw-score threshold | Send if \(\hat u \ge \tau\) | Simple but unstable if scores drift |
| Quantile-based threshold (blog) | Map to percentile \(Z\), send top \(r\) fraction | Needs quantile service; sensitive to percentile estimation quality |
| Per-user quotas | Cap notifications per user/day | Great for UX but may waste budget on low-impact sends if combined poorly |
| Constrained optimization / knapsack | Solve per-window with explicit budgets and values | Can be expensive online; needs good value estimates |

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Quantile service lag/outage | SLO alerts, timeouts, missing percentiles | Send-rate control breaks; volume may spike or collapse | Fallback to raw threshold or last-known quantiles | Redundant deployments, caching, circuit breakers |
| Model score drift | Monitoring of score distributions and send rate | Volume instability, UX regression | Recompute quantiles more frequently; retrain model | Drift dashboards, feature validation |
| Biased experiment data | A/A checks, imbalance tests, randomization audit | Uplift estimates wrong; policy harms engagement | Pause rollout; fix assignment; re-run experiment | Centralized randomization, logging, audits |
| Feature pipeline issues | Feature null-rate, freshness metrics | Bad scores; wrong send/drop | Default features, degrade gracefully | Feature contracts, canaries |
| Feedback loops | Long-term engagement shifts without obvious causes | Model learns wrong incentives | Add holdout groups; periodic re-experiment | Causal evaluation cadence, guardrails |

## 9. Critical evaluation

- **Strength:** The blog targets the right objective for “send less without harm”: incremental impact, not just CTR.
- **Strength:** The quantile transform is a practical production trick to keep send rate stable under score shift.
- **Weakness / hidden assumption:** Activeness is a proxy outcome; it may not fully represent user satisfaction. (You can be “active” but annoyed.)
- **Weakness / risk:** Randomly dropping 50% of candidates (for training data) can have nontrivial UX impact unless carefully limited and monitored.
- **Open question (not answered in the blog):** How do they choose the outcome window and define “active”? Different definitions change uplift.
- **Improvement idea (general):** Combine uplift with explicit user-level caps, opt-out signals, and multi-objective optimization (engagement + annoyance metrics), evaluated causally.

## 10. Interview angle (Staff / Principal)

### How to present this design

Explain it as “**incrementality-based notification sending**”:
1) CTR is about relevance when sent, 2) uplift is about causal impact, 3) online percentile gating keeps volume stable, 4) randomized experiments enable causal labels, 5) guardrails prevent engagement regressions.

### Follow-up questions (with model answers)

**Q1: Why isn’t CTR enough for notification management?**  
Answer: CTR predicts clicks conditional on sending. If users would be active anyway (organic consumption), CTR can be high but incremental value low. For volume reduction, you need uplift.

**Q2: What problem does randomization solve?**  
Answer: It breaks confounding and enables estimating counterfactual differences. Without randomization, “sent” users differ systematically from “dropped” users, biasing uplift.

**Q3: Why does quantile mapping stabilize send rate?**  
Answer: It converts scores to percentiles so a threshold corresponds to a fixed fraction of candidates, even if the raw score distribution shifts.

**Q4: What online risks does this system have?**  
Answer: Quantile service dependency, drift, feature outages, and feedback loops where the sending policy changes user behavior and thus the data distribution.

**Q5: How do you validate that reducing notifications didn’t hurt engagement?**  
Answer: Online experiments with holdouts, measuring engagement metrics and long-term outcomes; monitor opt-outs and negative feedback as secondary metrics.

**Q6: What’s the trade-off in experimentation for notifications?**  
Answer: You need randomization to learn causal effects, but randomization means some users get fewer notifications than before, which can temporarily change engagement and UX. You mitigate with gradual rollout, guardrails, and segment-specific designs.

### Common mistakes

- Using CTR as a stand-in for incremental value and assuming “clicked” implies “needed”.
- Ignoring send-rate stability, leading to volume spikes when model outputs drift.
- Training uplift without a trustworthy randomized assignment or with logging gaps.

## 11. Key insights & reusable patterns

- **Optimize for incrementality when your resource is scarce** (volume/cost/attention), not just for observed engagement conditional on action.
- **Randomized data is a feature, not a bug** for causal systems: it unlocks trustworthy training labels.
- **Percentile-based gating** is a robust production pattern to meet a quota under score drift.
- **Separate training vs inference narratives** when explaining ML systems: “how you learn” and “how you decide” are different flows.

## 12. Common misconceptions

- “If CTR is high, the notification must be valuable.” (Not necessarily; it may be redundant.)
- “A model with good offline metrics will keep online volume stable.” (Not if score distributions drift.)
- “Quantile mapping calibrates uplift probabilities.” (It doesn’t; it normalizes rank for rate control.)
- “Causal inference means you don’t need experiments.” (In many product settings, experiments are the clearest path.)

## 13. Revision cheat sheet

- **Goal:** send fewer notifications without decreasing engagement.  
- **Old metric:** CTR = click probability if sent.  
- **New metric:** uplift \(u = \Pr(active \mid do(send)) - \Pr(active \mid do(drop))\).  
- **Data:** randomized send/drop experiment (50% drop).  
- **Model:** neural uplift model predicts \(\hat u\).  
- **Online control:** map \(\hat u \rightarrow Z \sim U(0,1)\) via quantiles; send if \(Z \ge 1-r\).  
- **Why quantiles:** stable send fraction \(r\) even under score drift.  

## 14. Self-test questions

<details><summary>Q1: Why can CTR be misleading for deciding who should receive a digest?</summary>
Answer: CTR is conditional on sending. Highly active users may click but would have been active regardless, so sending doesn’t add incremental value and can be spammy.
</details>

<details><summary>Q2: What does the \(do(\cdot)\) operator mean in the blog’s uplift definition?</summary>
Answer: It denotes an intervention (force send or force drop). This distinguishes causal effects from correlations observed in logged data.
</details>

<details><summary>Q3: Why can’t we directly compute uplift for an individual notification without experiments?</summary>
Answer: You can only observe one outcome per instance (sent or dropped). The unobserved counterfactual requires randomization or strong assumptions.
</details>

<details><summary>Q4: How does mapping to \(Z \sim U(0,1)\) help maintain a fixed sending rate \(r\)?</summary>
Answer: If \(Z\) is uniform, then the fraction with \(Z \ge 1-r\) is exactly \(r\). So you send the top \(r\) percentile regardless of score scale.
</details>

<details><summary>Q5: What’s a key operational risk when deploying this design?</summary>
Answer: Dependency on the quantile service and feature/model drift. Either can cause volume changes or bad targeting if not monitored with guardrails.
</details>

<details><summary>Q6: In what way is a quantile transform different from probability calibration?</summary>
Answer: Quantile transforms preserve rank and enforce rate control; calibration aims for accurate probabilities. A model can be well-ranked but poorly calibrated, and quantile mapping doesn’t fix calibration.
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Intro bullets | Uses statistics + ML for notification personalization, example: daily digest push notifications | 📰, TL;DR, §2 |
| Intro bullets | Reduced notifications while improving UX by identifying active users who view organically | 📰, §2, §5.2 |
| Intro: notification growth | More notification types → need personalization to avoid excess/irrelevant notifications | 📰, §2 |
| “Moving beyond CTR models” | Daily digest push about stories lists digest of stories ready to view | 📰, §2 |
| “Moving beyond CTR models” | CTR model predicts click; drop low predicted CTR mid sending flow | 📰, Keywords, §5.2 |
| “Moving beyond CTR models” | CTR filtering increases average click rate vs no model | 📰, §2 |
| “Moving beyond CTR models” | CTR sends many digests to active users who would view stories organically | 📰, §5.2 |
| “Moving beyond CTR models” | Opportunity: send fewer to active users, but must not reduce activity | 📰, §2 |
| “Causal inference and ML” | Formulate as user selection and budget allocation with fixed cost and total budget | 📰, §5.1, §6 |
| “Causal inference and ML” | Define incremental value \(u_i\) using do(send) vs do(drop) activeness probabilities | 📰, §5.2, Cheat sheet |
| “Causal inference and ML” | Select top notifications by incremental value under budget | 📰, §5.1 |
| “Causal inference and ML” | Counterfactual: cannot observe both send and drop outcomes | 📰, §1.2 |
| Figure 1 | Randomized experiment: drop with 50% probability | 📰, §1.3, §5.3 (diagram) |
| “Causal inference and ML” | Train neural network uplift model to predict incremental impact | 📰, §5.4 |
| “Causal inference and ML” | Online scoring requires online approach (scores not ready in advance) | 📰, §5.5 |
| “Causal inference and ML” | Thresholding to maintain sending rate \(r\) | 📰, §4, §7 |
| “Causal inference and ML” | Send-rate fluctuates because uplift estimates shift | 📰, §5.6 |
| Figure 2 | Quantile transform to uniform \(Z\) preserving order | 📰, §1.5, §5.6 (worked example) |
| “Causal inference and ML” | Decision rule: send if \(Z \ge 1-r\) because \(\Pr(Z \ge 1-r)=r\) | 📰, §4, §5.6, Cheat sheet |
| “Better notifications…” | Reduced sending volume substantially vs CTR and no decline in engagement | 📰, TL;DR, §2 |
| Conclusion | Benefits: improved UX and reduced resource usage | 📰, TL;DR, §6 |

## References

- 📄 From the source: Meta Engineering blog post in the Source line above (local cache: `sources/cache/meta-instagram-notification-ml.md`).
