# Optimizing payments with machine learning (Dropbox) — Explained

> **Source:** [Optimizing payments with machine learning](https://dropbox.tech/machine-learning/optimizing-payments-with-machine-learning) · Dropbox · 2020-05-27  
> **Related sources used:** [US11915247B2 — Optimized dunning using machine-learned model](https://patents.google.com/patent/US11915247B2)  
> **Access notes:** Fully accessible via WebFetch for the Dropbox post; the Google Patents page was accessible as text (long) and used for additional “dunning optimization” framing.  
> **Reading time:** ~45 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

Dropbox is talking about a payments problem that feels “non-ML” at first: when a subscription renewal charge fails, **when should you retry?** If you get it wrong, customers can get unexpectedly downgraded for non-payment (bad user experience) and Dropbox loses revenue it could have recovered (involuntary churn).

They describe the context first:

- Dropbox has a **Payments Platform** that processes payments for **millions of customers**.
- Subscriptions renew on a cadence (monthly/yearly). If the renewal charge succeeds, renewal is automatic. If it fails, the customer enters **renewal failure**, and Dropbox starts recovery attempts.
- A failed customer is retried for a bounded window; they give a concrete example policy: “retry every **4 days** until success, for a maximum of **28 days**,” and if it still fails, the account is downgraded to a free Basic plan.
- Failures happen for many reasons: insufficient funds, expired card, disabled card (lost/stolen), and transient processing failures. Some resolve naturally; others require customer action.

### Why rules stopped scaling (and why ML helped)

Historically, Dropbox used a static set of about **ten** hand-written retry methods/policies (rules). They improved them via A/B tests, but the loop was heavy:

1. Manually segment users (subscription type, geography, etc.).
2. A/B test the ~10 rule sets for each segment.
3. Store the best policy for that segment.
4. Periodically retest because the “best” policy changes over time.

This proved that **time of charge affects success**, but over time the rules decayed and hit a performance ceiling, and the manual work became complex and time-consuming.

Dropbox partnered Payments Engineering with Applied Machine Learning and framed the problem like a **multi-armed bandit** [choose among alternatives with limited “attempt budget”]. In payments, the “arms” are candidate retry times; the “reward” is “payment succeeds.” They wanted to decide:

- when to retry
- how many times to retry
- sometimes whether to retry at all

They report the concrete improvements they saw from ML:

- removal of manual intervention and complex rule logic (“retry every X days,” “avoid weekends”)
- global optimization of multiple parameters per customer segment
- robustness to customer/market changes
- increased charge success rates and reduced collection time

### How they built the first ML version (ranking retry times)

They focus first on **when** to charge:

- They started with certain segments: Individual customers and teams in North America.
- They built a **gradient boosted ranking model** [a learning-to-rank model] trained with features including:
  - types of payment failures
  - Dropbox usage patterns
  - payment type characteristics
- The model ranks candidate charge attempts by predicted likelihood of success within a charge window.

The “candidate set” trick is central: convert time into a finite list of options.

- Example they give: take an **8-day** retry window and split it into **one-hour chunks**, yielding **192** candidate time chunks to rank.
- They also experimented with **6-day** and **4-day** windows.

### How the system evolved: from “one model for attempt #1” to end-to-end optimization

Their first production design optimized only the next attempt after the first failure:

1. A model recommends the best next charge time after the first failure.
2. If that recommended attempt also fails, they fall back to the old rule-based logic for the rest of the window.

They A/B tested this hybrid approach on a random sample of US individual users. They used an internal feature-gating service called **Stormcrow** to target experiments. The model improved success rates, so they shipped it.

But their long-term goal was end-to-end optimization across multiple attempts. The “separate model per attempt number” pattern would explode complexity (if a user succeeded on the 5th retry, you’d need 5 models). That contradicted their goal of reducing billing-system complexity.

So they switched to a single model that can be called repeatedly:

- after the first failure: ask the model for the best next time
- if that fails: ask the model again for the next best time
- repeat until success or until the maximum window/attempt limit is reached
- if any attempt succeeds, the invoice is approved (regardless of how many attempts were needed); otherwise the customer is downgraded

They say this end-to-end model is being A/B tested in production using Stormcrow to randomly target Dropbox teams, and the results so far are positive.

### Serving predictions: the biggest production engineering lesson

After training, they had to serve predictions during payments processing (so the Payments Platform could actually schedule retries).

Their first approach was to load and run the model inside the Payments Platform. That created two big problems:

- Payments Platform “bloat” from added ML dependencies
- very slow predictions: around **two minutes** average latency

They moved serving to a shared **Predict Service** (run by the ML Platform team):

- This reduced prediction latency from “several minutes” down to **under 300ms for 99%** of predictions.
- It also cleanly separated the systems and made scaling easier.

They describe the serving workflow (Payments components vs ML components) in a 6-step loop:

1. **Payments Platform requests a prediction** for the next best time (using customer id and type).
2. A “predict module” retrieves customer signals (usage + payments signals + previous failure info) from **Edgestore** (Dropbox’s primary metadata store). This data is populated by a daily scheduled **Airflow** job.
3. The predict module calls Predict Service via **gRPC**, encodes signals into a **feature dataframe**, and sends them to the model.
4. The model returns the best ranked time.
5. The predict module logs the prediction and context for troubleshooting/analysis.
6. Payments schedules the next charge attempt and stores the schedule back in Edgestore.

They emphasize that this plug-and-play ML path replaces “sub-optimal hardcoded billing policies developed over **14 years** of A/B testing.”

### ML operations: monitoring, metrics, and on-call reality

Dropbox stresses that shipping the model wasn’t the end; they applied DevOps best practices:

- automated daily data collection jobs and monitoring for failures/delays
- alerting when business or model metrics drop below thresholds

They list their primary metrics:

- **Invoice Approval Rate** (primary business metric): did a renewal succeed (an invoice aggregates all attempts for the renewal)?
- **Attempt Success Rate**: success rate per individual attempt, and how quickly renewals succeed overall.

They also monitor online model metrics:

- **Coverage**: percent of customers receiving model recommendations vs a fixed 4-day interval baseline
- **# predictions**: count of successful recommendations without errors
- **Prediction latency**

And they monitor infrastructure:

- feature freshness / pipeline delays
- Predict Service availability + latency
- Edgestore availability

For dashboards/tools they name: **Grafana** and **Vortex** (model + infra metrics) and **Superset** (business metrics). Responsibilities are split between Payments Engineering and Applied ML, and they built troubleshooting guides and clear escalation paths.

### Next steps

They conclude that ML outperforms the rule-based system, and unlike rules, stays “sharp” through retraining. They say:

- the individual-customer model is deployed in production
- the end-to-end renewal-cycle model is running in A/B testing
- they want to expand optimizations beyond North America to global customers
- they want to try more complex model types (including reinforcement learning) now that they have data and production pipelines

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Dropbox Payments Platform | Dropbox’s internal system that handles purchase flows, subscription payments, and payment recovery for millions of customers. |
| Subscription renewal | Recurring monthly/yearly charge that keeps a subscription active without user action when it succeeds. |
| Renewal failure | Dropbox’s term for when a renewal charge attempt fails and the customer enters a recovery flow. |
| Dunning | The sequence of retry attempts and communications to recover a failed subscription payment. |
| Involuntary churn | Losing paying customers because payments fail (expired card/insufficient funds), not because they chose to cancel. |
| Retry policy / rule set | Handwritten logic for when to retry charges (e.g., “retry every 4 days for up to 28 days”). |
| Retry window (e.g., 28 days) | The maximum period over which Dropbox will attempt to recover payment before downgrading. |
| Downgrade (to Basic) | Converting a paid account to a free plan when recovery attempts fail; bad UX for active users/teams. |
| A/B test | Controlled experiment comparing policies/models on randomly selected users or teams to measure impact. |
| Manual segmentation | Splitting users into groups (geography, plan type, etc.) and choosing different retry rules per group. |
| Machine learning (ML) | Using data-driven models to choose retry timing instead of brittle hand-tuned rules. |
| Multi-armed bandit (MAB) | Analogy used in the post: choose among multiple retry times (“arms”) with limited attempts to maximize success. |
| Candidate generation | Creating a discrete set of retry-time options by dividing the window into buckets. |
| Learning-to-rank / ranking model | Model family that orders candidates (retry times) by predicted success likelihood and picks the best. |
| Gradient boosted ranking model / GBDT LTR | The specific model type Dropbox describes: a gradient-boosted decision-tree ranker. |
| Time bucket / time chunk | A discrete retry-time option (e.g., one-hour chunks). |
| 8-day window → 192 buckets | Dropbox’s concrete example: 8 days split into 1-hour chunks gives 192 candidates to rank. |
| Failure type | Reason a payment failed (insufficient funds, expired card, disabled card, transient processor issues), used as model input. |
| Usage signals | Dropbox product/activity signals used as model features (e.g., whether a user/team is active). |
| Payment type characteristics | Payment-method metadata used as features (e.g., card vs other rails), subject to privacy/compliance constraints. |
| End-to-end renewal cycle optimization | Using one model repeatedly across multiple attempts (not one model per attempt number). |
| Stormcrow | Dropbox’s internal feature-gating/targeting system used to randomly select cohorts for A/B tests. |
| Serving (model serving) | Making trained models available during live payments processing so retry decisions can be computed on demand. |
| Predict Service | Dropbox’s managed ML serving infrastructure that runs models and returns predictions at scale. |
| Payments Platform bloat | Operational cost of embedding ML dependencies into the payments system (slower builds, larger runtime surface). |
| Prediction latency | Time to return a recommendation; improved from minutes (~2 min avg early) to <300ms for 99% via Predict Service. |
| Predict module | Service/module that assembles features and calls Predict Service, acting as glue between payments and ML systems. |
| Edgestore | Dropbox’s primary metadata storage system used to store features/signals and scheduled next-charge times. |
| Airflow | Workflow scheduler used to run daily jobs that populate feature/signals data into Edgestore. |
| gRPC | RPC framework used for the call from the predict module to Predict Service. |
| Feature dataframe | Structured feature representation built from signals and sent to the model for scoring. |
| Invoice Approval Rate | Primary business metric: whether the overall renewal “invoice” succeeded across all attempts. |
| Attempt Success Rate | Business metric tracking success rates per individual payment attempt and speed of recovery. |
| Coverage | Online metric: percent of customers for whom the model produced a recommendation vs a baseline rule. |
| Feature freshness | Whether feature pipelines are up-to-date; stale features can degrade recommendations. |
| DevOps best practices | Automation + monitoring + alerting applied to ML data pipelines and serving infrastructure. |
| Grafana | Dashboard tool Dropbox uses for live monitoring of model and infrastructure metrics. |
| Vortex | Dropbox’s monitoring/alerting system mentioned for tracking model + infrastructure metrics. |
| Superset | BI/dashboard tool Dropbox uses for business metrics like invoice approval rate. |
| On-call / troubleshooting guides | Operational processes so engineers can debug ML and payments issues and escalate correctly. |
| Reinforcement learning (RL) | Future model class Dropbox mentions experimenting with once data/pipelines are mature. |
| Selection bias / policy bias | Risk (noted in the explainer) that historical retry policies determine what data the model sees, biasing learning. |

## TL;DR (5 bullets max)

- **Dropbox framed retry timing as a “which arm to pull?” problem**: given a renewal failure, choose *when* to retry charging to maximize success and minimize time-to-collection. 📄
- **They productionized a gradient-boosted learning-to-rank model** that ranks candidate charge times inside a charge window (e.g., 192 one-hour buckets across 8 days) using features like failure types, product usage, and payment characteristics. 📄
- **Their key system trick is turning “time” into a discrete candidate set**, then choosing the best candidate and re-evaluating after each failure. 📄/🧠
- **ML replaced brittle rule sets and manual segment-by-segment tuning**, improving charge success and reducing operator effort; it also made the system more robust to changing markets. 📄
- **The real production risks are: label delays, selection bias, drift, and safety** (don’t optimize short-term collections at the expense of long-term churn/trust). 🧠

## 1. Prerequisites — concepts you need first

- **Subscription renewal + dunning**
  - Subscription renewals charge on a cadence (monthly/yearly). If the renewal charge fails, “dunning” is the sequence of retries + communications to recover payment.
- **Involuntary churn**
  - Users churn because payments fail (expired card, insufficient funds), not because they wanted to cancel.
- **Candidate generation vs ranking**
  - Generate possible retry times → rank/select one.
- **Learning-to-rank**
  - Train a model to order candidates (times) by likelihood of success.
- **Multi-armed bandit (MAB) intuition**
  - Choose among multiple options to maximize reward. In payments, options are “retry at time \(t\)”; reward is “payment succeeds”. 📄/🧠

## 2. The problem

### Context and requirements (functional + non-functional)

📄 From the source: Customers pay monthly/yearly. If a charge succeeds, subscription renews automatically. If it fails, Dropbox runs recovery attempts to avoid disruption/downgrade.

Functional requirements:

- Decide:
  - **when** to retry
  - **how many** retries
  - sometimes **whether** to retry at all 📄
- Operate within a retry window (e.g., up to 28 days; if still failing, account is downgraded). 📄

Non-functional requirements:

- **Maximize recovery** (reduce involuntary churn)
- **Minimize time-to-collection** (get paid sooner)
- **Be robust** to changing customer behavior and payment ecosystem changes
- **Be maintainable** (avoid exploding rule logic) 📄

### Previous architecture and why it broke

📄 From the source: historically they used ~10 hardcoded retry policies (rules), such as “retry every 4 days up to 28 days”. They A/B tested rule sets per segment:

- manually segmented populations by features (subscription type, geography, etc.)
- periodically retested because “best policy” drifted

Problems:

- manual effort + complexity
- rules decay over time
- performance ceiling as the system scales and segments proliferate 📄

### Why the new solution is necessary

📄 From the source: ML can learn complex interactions and continuously optimize without manual segmentation and rule maintenance, improving success rates and reducing collection time.

## 3. The solution at a glance

### One high-level diagram

```mermaid
flowchart LR
  Fail["Renewal charge failed"] --> Cand["Generate candidate retry times (window buckets)"]
  Cand --> Feat["Assemble features (user, payment, failure, time)"]
  Feat --> Rank["Ranking model (GBDT LTR)"]
  Rank --> Pick["Pick top-ranked retry time"]
  Pick --> Charge["Attempt charge at chosen time"]
  Charge -->|success| Done["Recovered renewal"]
  Charge -->|failure| Loop["Update state + re-rank remaining candidates"]
  Loop --> Cand
```

### One-paragraph explanation

📄 From the source: Dropbox discretizes the retry window into candidate charge times (e.g., hourly buckets across multiple days), then trains a gradient-boosted ranking model that orders these candidate times by predicted likelihood of success for each user and situation. When a renewal fails, the system ranks candidate times, selects the best, retries, and if it fails again, it continues re-evaluating until success or window expiration—replacing many brittle rule sets with a single ML-driven decision function.

## 4. How it works — step by step

### Running example introduced here

Customer “Mina” has a monthly plan. On renewal day, Dropbox tries to charge her card:

- Attempt #1 at 09:00 fails (“insufficient funds”) 💭
- Mina typically gets paid on Fridays 💭

Goal: choose the next retry time that maximizes success probability while avoiding too many attempts.

### Numbered flow

1. **Detect renewal failure** and open a recovery window (e.g., 8–28 days depending on policy). 📄
2. **Generate candidate retry times** by chunking the window into discrete “arms” (e.g., 1-hour buckets). 📄
3. **For each candidate time**, compute features:
   - payment failure type(s)
   - subscription type, geography
   - Dropbox usage patterns
   - payment method characteristics
   - time features (hour-of-day, day-of-week) 📄/🧠
4. **Rank candidates** with a gradient boosted ranking model and pick the top time. 📄
5. **Execute retry**. If success: close recovery. If failure: record the failure and go back to step (2) with updated state. 📄/🧠
6. **Log exposures and outcomes** to retrain the model and monitor performance. 🧠

### Sequence diagram (platform view)

```mermaid
sequenceDiagram
  participant Pay as Payments platform
  participant ML as Retry-time ranker
  participant Proc as Payment processor
  participant Log as Logging/warehouse
  participant Train as Training pipeline

  Pay->>Proc: Charge attempt
  Proc-->>Pay: Failure response
  Pay->>ML: Rank candidate retry times (context)
  ML-->>Pay: Best next retry time
  Note over Pay: Scheduler enqueues retry job
  Pay->>Proc: Retry at chosen time
  Proc-->>Pay: Success or failure
  Pay->>Log: Outcome + features + decision
  Log-->>Train: Training dataset (delayed)
  Train-->>ML: Updated model
```

## 5. Deep dive — internals

### 5.1 Turning retry timing into a ranking problem

📄 From the source: They built a gradient boosted ranking model that ranks charge attempts by predicted likelihood of success for each charge window.

🧠 Engineering knowledge: why “ranking” fits better than “classification”

- A naive classifier predicts “will succeed at time \(t\)?” for each \(t\).
- A ranker directly optimizes: “order the candidates so the best time is first”.
- In practice, you can train with pairwise/listwise ranking losses and then pick argmax.

### 5.2 Candidate set design: discretizing the time window

📄 From the source: example: chunk an 8-day window into 192 one-hour segments and rank each.

Why this is powerful:

- It bounds the action space to a fixed size per decision.
- It makes serving easy: score 192 candidates, pick max.

Tradeoffs (engineering knowledge):

- Smaller buckets (hourly) → more precision, more scoring cost.
- Larger buckets (daily) → cheaper but may miss high-success times (payday patterns).

### 5.3 Feature engineering: what likely matters

📄 From the source: training features include:

- types of payment failures
- Dropbox account usage patterns
- payment type characteristics

🧠 Engineering knowledge: concrete feature examples

- **Failure type**: insufficient funds vs expired card vs processor error (very different retry dynamics)
- **Time features**: hour-of-day, day-of-week, holidays
- **User behavior**: recent product usage (active users are more likely to update payment methods)
- **Payment method metadata**: card network, issuing country (careful with privacy/compliance)

### 5.4 MAB framing vs deployed implementation

📄 From the source: the author notes similarity to a multi-armed bandit (allocate limited retry attempts among alternatives).

🧠 Engineering knowledge: subtlety

- A “full” contextual bandit system explicitly explores different arms to learn.
- A supervised learning-to-rank system can be deployed without exploration by learning from historical outcomes.
- In payments, exploration must be conservative: “try a worse time on purpose” has direct revenue/customer impact.

So a practical approach is:

- minimal exploration (tiny traffic) + strong guardrails, or
- rely primarily on observational data + policy iteration (what Dropbox appears to do in this post).

### 5.5 Operationalization: safety rails and fallbacks

📄 From the source: before ML, they had stable hardcoded rule sets. ML replaces them, but you still need safe fallback behavior.

🧠 Engineering knowledge: common fallback patterns

- If ML service is down: fall back to a simple schedule (“retry every 4 days”).
- If features are missing: fall back to a coarse segment model or default policy.
- Bound retries: max attempts, minimum spacing, quiet hours.

### 5.6 What the patent adds (dunning optimization framing)

📄 From the related patent: it describes optimized dunning/retry schedules using a machine-learned model to select retry intervals to maximize successful processing while minimizing time between retries (high-level). ([US11915247B2](https://patents.google.com/patent/US11915247B2))

🧠 Engineering knowledge: caution

- Patents are broad; treat them as conceptual references, not proof of Dropbox’s exact system.

## 6. Scaling & performance math

💭 Assumption / hypothetical: Suppose:

- 20M paying subscribers
- 5% experience a renewal failure per billing cycle ⇒ 1M failures/month

If each failure triggers ranking over 192 candidates:

- Scoring ops/month = \(1\text{M} \times 192 = 192\text{M}\) candidate-scores/month
- Average candidate-scores/sec (month) \(\approx 192\text{M} / (30 \times 86400) \approx 74\) candidate-scores/sec

This is cheap at average load. Real systems need headroom for spikes (renewal peaks) and multi-step retries.

### Latency budget

Retry scheduling is usually not user-interactive; p99 latency can be higher than search. But high throughput matters, and you still want predictable behavior and robust fallbacks.

## 7. Design decisions & alternatives

| Approach | Pros | Cons |
| --- | --- | --- |
| **Static rules** | Simple, predictable | Brittle, decays, manual segment tuning 📄 |
| **Rules + manual segmentation** | More tailored | Complexity grows; slow iteration 📄 |
| **Supervised LTR (Dropbox)** | Learns interactions; single model; easier maintenance | Needs good logging; can inherit bias |
| **Contextual bandit** | Can explore and adapt quickly | Risky exploration; operational complexity |
| **Reinforcement learning** | Optimizes long-term objectives | Hard to deploy safely; needs careful reward design |

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
| --- | --- | --- | --- | --- |
| **Model serves bad times (regression)** | A/B + monitoring; lower success rate | More downgrades/involuntary churn | Roll back to prior model/rules | Canary deploys; guardrails |
| **Label delay/attribution bugs** | Data quality checks | Training corruption | Pause training; backfill fixes | Strong schemas; unit tests on joins |
| **Feature drift** | Monitoring on distributions | Degraded model | Retrain; feature fixes | Feature freshness SLAs; drift alerts |
| **Payment ecosystem shift** | Sudden changes in decline reasons | Lower success | Fast retraining; fallback policies | Online monitoring; robust features |
| **Over-optimization harms trust** | Higher charge frequency complaints | Higher voluntary churn | Tighten caps; add quiet hours | Explicit constraints + UX review |
| **ML service outage** | Error rates | Missed retries | Fallback to rules | Multi-region serving; circuit breakers |

## 9. Critical evaluation

- **Strengths**
  - 📄 Converts a manual, decaying rule system into an ML-driven optimizer.
  - 📄 Uses a tractable candidate set (time buckets) for stable serving.
  - 🧠 Ranking is a good fit: you only need the best time, not a calibrated probability.

- **Weaknesses / risks**
  - 🧠 Observational bias: your historical policy influences the data you learn from.
  - 🧠 Objective mismatch: maximizing immediate success might increase long-term churn if retries feel aggressive.
  - 🧠 Compliance/privacy constraints on payment-related features.

- **Improvements**
  - 🧠 Multi-objective utility: balance success probability with user experience signals.
  - 🧠 Add conservative exploration for underrepresented cohorts (with guardrails).
  - 🧠 Explicit “do-not-charge” windows and customer-local time awareness.

## 10. Interview angle (Staff / Principal)

### How to present this design in an interview

- **Problem**: renewal failure causes involuntary churn; rules don’t scale and decay.
- **Modeling approach**: discretize time window → learning-to-rank over candidate retry times.
- **System approach**: integrate into payments scheduler with logging, monitoring, and safe fallback policies.
- **Tradeoffs**: exploration risk vs adaptation speed; short-term collection vs long-term retention.

### Follow-up questions with model answers

- **Q: Why discretize into time buckets?**  
  **A:** It turns an unbounded continuous optimization into a bounded candidate set, making ranking and serving simple and stable while capturing patterns like payday and day-of-week. 📄/🧠

- **Q: Is this really a bandit?**  
  **A:** The problem resembles a contextual bandit, but a production-safe implementation often looks like supervised learning-to-rank with limited or no exploration because exploration has direct customer/revenue cost. 📄/🧠

- **Q: What are your guardrails?**  
  **A:** Caps on retries, minimum spacing, quiet hours, opt-outs, and a rule-based fallback if ML fails. 🧠

### Common mistakes

- Ignoring selection bias from historical policies.
- Optimizing collections without measuring churn/complaints.
- Shipping ML without fallbacks and monitoring.

## 11. Key insights & reusable patterns

- **Discretize a continuous decision** into a manageable action set.
- **Rank candidates instead of predicting absolute probabilities** when the argmax is what matters.
- **Keep a stable fallback** when ML is unavailable or uncertain.

## 12. Common misconceptions

- **“Payments ML is just fraud.”**  
  This is about *recovery scheduling* (dunning), not fraud detection. 📄/🧠

- **“More retries is always better.”**  
  Too many retries can annoy customers and hurt trust; pacing constraints matter. 🧠

## 13. Revision cheat sheet

- **Inputs**: renewal failure context.
- **Action space**: candidate retry times (buckets).
- **Model**: gradient boosted ranking model.
- **Loop**: rank → schedule → retry → log outcome → retrain.
- **Ops**: guardrails + fallback rules + monitoring.

## 14. Self-test questions

<details><summary>Why did Dropbox move away from rule-based retry policies?</summary>
Because maintaining many hand-tuned rule sets per segment was complex and decayed over time; ML could learn interactions and adapt more robustly, reducing manual intervention and improving success rates. 📄
</details>

<details><summary>How does “chunking an 8-day window into 192 one-hour segments” help?</summary>
It creates a fixed candidate set of retry times that the ranker can score and order, enabling a simple “pick the best time” serving strategy while capturing time-of-day/day-of-week effects. 📄/🧠
</details>

<details><summary>Name three features that could plausibly help predict charge success at a given time.</summary>
Failure type (insufficient funds vs expired card), time-of-week/hour-of-day, and recent Dropbox usage/activity (proxy for likelihood to update payment method). 📄/🧠
</details>

<details><summary>What’s one major risk of learning from historical retry outcomes?</summary>
Selection bias: the historical policy determined which retry times were attempted, so the training data may not cover other potentially good times; careful evaluation and limited exploration can help. 🧠
</details>

## References

- Dropbox — [Optimizing payments with machine learning](https://dropbox.tech/machine-learning/optimizing-payments-with-machine-learning)
- Google Patents — [US11915247B2 — Optimized dunning using machine-learned model](https://patents.google.com/patent/US11915247B2)
