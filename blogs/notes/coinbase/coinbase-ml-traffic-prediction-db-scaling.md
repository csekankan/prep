# How Coinbase Predicts Traffic to Autoscale Databases — Explained

> **Source:** [How Coinbase is Using Machine Learning to Predict Traffic and Scale Databases](https://www.coinbase.com/en-in/blog/how-coinbase-is-using-machine-learning-to-predict) · Coinbase · Aug 26, 2024
> **Concept:** 09-scalability-performance-and-reliability
> **Related sources used:** none
> **Access notes:** Source was read from local cache (`sources/cache/coinbase-ml-traffic-prediction-db-scaling.md`). “Related posts” teaser content at the end was ignored as instructed. The original post’s images were not available locally, so diagrams/charts are recreated from the text (numbers not in the post are marked 💭).
> **Reading time:** ~45 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: Coinbase sees sudden, short-lived spikes in user activity because crypto markets are volatile. During volatile periods, traffic can rise quickly and then drop just as fast.

📄 From the source: Coinbase scales up resources during high traffic and scales down afterward. But scaling **after** traffic is already high is “often too late” for their databases, so they built an **automatic scaling solution** that uses **machine learning (ML)** to predict spikes and trigger scale-up **before** the traffic arrives.

📄 From the source: They show a graph (over two weeks) comparing **actual user traffic** to **scaled-up database levels**. As traffic increased, the scale target rose too, “doubling twice a few hours before peak traffic.” The model then scaled up and down following the daily usage pattern until market volatility decreased.

📄 From the source: They explain why database scaling is hard:
- **Horizontal scaling (add nodes/replicas)** is slow because new instances restore from snapshots and that can take **upwards of two hours**. Also, Coinbase uses a **single-writer per shard** design, so adding nodes does not scale **writes** the same way it can scale reads.
- **Sharding** is used “wherever appropriate,” but you can’t quickly increase shard count in response to a spike because **resharding** is expensive and slow.
- **Vertical scaling** (bigger instance size) causes a temporary capacity drop because nodes are restarted one at a time. But it is comparatively efficient because disk can be detached from the old instance and re-attached to the new, so it’s viable.

📄 From the source: The common approach is reactive: watch “CPU workload” and scale when it crosses a threshold. Coinbase says CPU is a **lagging indicator**: it goes up after load has already increased. So they needed a **predictive** signal that provides enough lead time for the databases to scale and avoid downtime. Predictive scaling also improves efficiency by avoiding being permanently pre-scaled for rare spikes.

📄 From the source: Their modeling goal is to provide a signal with **60 minutes lead time** before a spike.

📄 From the source: Early on they tried a **time-series forecasting** approach: predict the traffic level 60 minutes into the future using real-time indicators of system load and traffic patterns. After “extensive modeling and analysis,” they concluded there wasn’t enough lag in the underlying statistics: by the time systems notice a spike starting, it’s too late.

📄 From the source: They reframed it as a **classification** problem over a longer horizon:
- Inputs include load on the platform **adjusted for periodic and seasonal changes**.
- They also use **external signals** such as **price fluctuations** in major cryptocurrencies (Bitcoin, Ethereum, and others).
- The model answers: will traffic exceed a certain threshold “in the next few hours”?

📄 From the source: Their key insight is: if crypto price volatility is high and current traffic is approaching the target level faster than anticipated, then a spike is more likely.

📄 From the source: They evaluate model accuracy on historical data and discuss two error types:
- **Missing a spike** (no alert) is very costly because it can lead to unavailability.
- **Alerting too often** (false alarms) causes unnecessary scaling and cost.
They tune the model to avoid mistakes of the first kind and minimize the second. They accept this tradeoff because it allows them to run at a lower baseline capacity for day-to-day traffic, scaling up only “some percentage of the time,” improving reliability and efficiency.

📄 From the source: They convert predictions into a single metric called the **scale target**: the level of traffic the infrastructure should handle “at that moment.”

📄 From the source: Scale target update rules:
1. When the classification model predicts a spike **above the current scale target** (which is always higher than current traffic), they **escalate** the scale target up to **2×** its current level.
2. When the model’s predicted level stays **below** the scale target for **six hours**, they **de-escalate** back to a lower scale target.

📄 From the source: An **Auto-Scaler module** monitors the scale target:
- It polls for current traffic info and scale target **every minute**.
- If scale target is higher than current capacity, it scales up databases to match.
- It also scales down clusters when safe, using factors like **last hour traffic volume** and **time of day**.

📄 From the source: They use a separate ML model for capacity planning: estimate how much DB capacity is needed for traffic levels. Weekly, they look at load-testing data from frequent company-wide load tests. The capacity planning job is a **linear regression** on traffic and several DB metrics, with **CPU and IOPS** most important, and it also factors in performance from the previous month.

📄 From the source: They show an example: analyzing linear regression of a “users cluster” and selecting the smallest DB instance that meets CPU and IOPS requirements.

📄 From the source: Conclusion: predictive autoscaling prevents downtime during unpredictable market moves and reduces over-provisioning costs. Next, they plan to apply spike prediction to other infrastructure challenges.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Predictive autoscaling | Scaling decisions based on a forecast/early signal, so DB capacity changes start before load arrives (because DB scaling has long lead time). |
| Reactive autoscaling | Scaling triggered by current system load (for example CPU threshold). Coinbase calls CPU a lagging indicator for traffic spikes. |
| Traffic spike | A rapid, temporary jump in user requests/transactions, driven here by crypto market volatility. |
| Lead time | The advance notice needed so scaling actions finish before the spike peak. Coinbase targets 60 minutes. |
| Horizontal scaling (DB) | Adding nodes/replicas. Coinbase says it can be slow because new instances restore from snapshots (up to ~2 hours). |
| Replica | A copy of DB data used for reads / redundancy; adding replicas may not increase write throughput in single-writer designs. |
| Snapshot restore | Bootstrapping a new DB instance from a snapshot of existing data, which can take a long time for large datasets. |
| Single-writer per shard | A sharded setup where each shard has one primary writer. It limits scaling writes by simply adding more nodes. |
| Sharding | Splitting a dataset across multiple shards (partitions) to scale throughput and storage. |
| Resharding | Changing shard boundaries / shard count, typically requiring data movement and rebalancing, which is slow and operationally risky. |
| Vertical scaling | Moving a DB to a larger instance type (more CPU/RAM/IO). Coinbase highlights disk detach/attach as making this viable. |
| Rolling restart | Restarting nodes one at a time to reduce downtime; Coinbase notes vertical scaling causes temporary capacity drop during restarts. |
| Lagging indicator | A signal that changes after the underlying event has started (CPU rises after traffic hits). |
| Time-series forecasting model | A model that predicts a numeric value at a future time (Coinbase tried predicting traffic 60 minutes ahead). |
| Classification model | A model that predicts a category/label (here: whether traffic will exceed a threshold in the next few hours). |
| Periodic / seasonal adjustment | Normalizing for predictable daily/weekly patterns so “unusual” growth toward capacity stands out. |
| External signal | An input not from internal telemetry; here, crypto price fluctuations used as a predictor for user traffic. |
| Price volatility | Degree of price movement over time; Coinbase’s key insight ties high volatility to higher spike likelihood. |
| Threshold (traffic) | A cut-off traffic level the classifier predicts might be exceeded soon. |
| Scale target | Coinbase’s single metric expressing “traffic level we should be able to handle now,” derived from model predictions. |
| Escalate / de-escalate | Increasing the scale target (up to 2×) vs lowering it after sustained low predictions (six hours). |
| Hysteresis (implicit) | “Sticky” rules (2× jumps up, six-hour delay to go down) that reduce flapping. (Not named in the source, but the behavior matches.) 🧠 |
| Auto-Scaler module | Service that polls traffic + scale target each minute and triggers scale-up/down actions. |
| Polling cadence | Auto-scaler checks metrics every minute, which bounds reaction time to at most ~1 minute after metric updates. |
| Capacity planning model | Separate ML job estimating required DB capacity for a given traffic level, trained from load test outcomes. |
| Load testing | Deliberately generating traffic to measure cluster behavior and capacity limits; Coinbase runs frequent company-wide tests. |
| Linear regression | Simple model fitting a line (or linear function) relating traffic + metrics to capacity needs. |
| Cluster | A group of DB nodes managed together (for example a “users cluster” in Coinbase’s example). |
| IOPS | “Input/Output operations per second,” a measure of storage read/write operations; critical for DB performance. |
| False negative (missed spike) | Model fails to warn before a spike. Coinbase says this is very costly due to potential unavailability. |
| False positive (false alarm) | Model warns when no spike happens, causing unnecessary scale-up and cost. |
| Over-provisioning | Running higher capacity than needed “just in case”; predictive scaling aims to avoid this. |

## TL;DR (5 bullets max)

- **Reactive CPU-threshold scaling is too slow for databases** because DB scaling has long warm-up/provisioning steps (Coinbase cites snapshot restores up to ~2 hours; vertical scaling requires rolling restarts).
- Coinbase uses an **ML classifier with external price-volatility signals** (plus seasonality-adjusted platform load) to predict whether traffic will exceed a threshold in the next few hours, targeting **60 minutes lead time**.
- Predictions are converted into a **scale target** metric; if a predicted spike exceeds the current scale target, Coinbase **bumps scale target to 2×**, then holds/steps down only after **six hours** below target.
- An **auto-scaler polls every minute** and performs scale-up/down actions to match capacity to the current scale target.
- They also run a separate weekly **capacity planning regression** from load tests (CPU + IOPS are key) to map “traffic level” → “required instance size.”

## 1. Prerequisites — concepts you need first

### 1.1 Why databases scale slower than stateless services
**What it is:** Stateless services can add machines quickly because new instances don’t need to copy terabytes of state. Databases *are* state: adding capacity often means copying data, warming caches, or migrating storage.
**Why it matters here:** Coinbase’s whole system exists because scaling during a spike is “often too late.”
**How it works (tiny example):** 💭 Suppose a DB shard stores 2 TB. A new replica created from a snapshot must read and apply that snapshot before serving traffic. Even at a sustained 500 MB/s effective restore rate, 2 TB takes \(\frac{2{,}000{,}000}{500} \approx 4000\) seconds \(\approx 66\) minutes—before accounting for verification, replay, and throttling. Coinbase reports restores “upwards of two hours,” implying even longer end-to-end steps in practice. 📄

### 1.2 Lagging vs leading indicators (CPU thresholds vs predictive signals)
**What it is:** A lagging indicator changes after the thing you care about already started (CPU rises after traffic arrives). A leading indicator changes before it (an early warning).
**Why it matters here:** Coinbase says CPU is lagging, so starting to scale at high CPU is often too late.
**How it works (tiny example):** 💭 If traffic jumps at 12:00, CPU might cross 70% at 12:05 (queues/backlog build first). If vertical scaling takes ~45 minutes end-to-end, reacting at 12:05 finishes at 12:50, after the outage window.

### 1.3 Time-series forecasting vs classification
**What it is:** Forecasting predicts a numeric value at a future time (traffic at \(t+60m\)). Classification predicts a discrete label (will traffic exceed threshold in the next few hours?).
**Why it matters here:** Coinbase tried forecasting 60 minutes ahead and found the traffic time-series didn’t have enough early signal; classification with external signals worked better.
**How it works (tiny example):** If you pick a threshold of 120k requests/min, classification can answer “yes, exceed in next 3 hours,” which is easier than predicting exact 60-minute traffic when spike onset is abrupt.

### 1.4 What “seasonality adjustment” buys you
**What it is:** Removing predictable patterns (daily peaks, weekday/weekend) so models focus on unusual changes.
**Why it matters here:** Coinbase says the model uses load “adjusted for periodic and seasonal changes,” so a normal 9am ramp doesn’t look like a spike.
**How it works (tiny example):** 💭 If Mondays are consistently +20% traffic vs Sundays, you can normalize traffic by the expected Monday baseline; then the model learns that “+20%” is normal, and “+80% in 30 minutes” is not.

### 1.5 IOPS as a capacity limiter (for DBs)
**What it is:** Many DB workloads are bounded by storage operations/sec, not just CPU. Reads/writes hit disks/SSDs; each has finite IOPS.
**Why it matters here:** Coinbase’s capacity planning regression emphasizes CPU and IOPS as most important.
**How it works (tiny example):** 💭 If a shard needs 30k IOPS at peak but your instance/storage sustains 20k, latency grows, then timeouts, then retries, which further increases load (a feedback loop).

## 2. The problem

📄 From the source: Coinbase faces volatile, sudden traffic spikes driven by crypto markets. They need to scale up DB capacity during spikes and scale down afterward.

### Requirements (what the system must do)
- **Reliability:** Avoid downtime/unavailability during spikes. 📄
- **Timeliness:** Provide **~60 minutes** advance warning so scaling completes before peak. 📄
- **Accuracy:** “Should be accurate and not miss any traffic spikes.” 📄
- **Efficiency/cost:** Avoid permanently pre-scaling for rare spikes; scale up only some of the time. 📄
- **Operational safety:** Avoid rapid scale up/down “flapping” that destabilizes DBs. (Implied by their 2× step + 6-hour de-escalation rule.) 🧠

### Previous/typical approach and why it breaks
📄 From the source: A typical setup scales on CPU thresholds. CPU is lagging; it increases after load has already increased. Starting to scale when traffic is already high is often too late.

### Why a new design is necessary (database-specific constraints)
📄 From the source:
- Horizontal scaling can take **upwards of two hours** due to snapshot restore.
- Shard count can’t be increased quickly; resharding is expensive/slow.
- Vertical scaling is viable but still has restart-induced capacity drops, so you must start early.

Bottom line: **reactive scaling often finishes after the spike arrives**, so you need a predictive trigger.

## 3. The solution at a glance

```mermaid
flowchart TD
  A["External signals<br/>(crypto prices: BTC, ETH, others)"] --> B["Traffic-spike classifier<br/>(predicts threshold exceedance<br/>with ~60 min lead time)"]
  C["Platform load<br/>(seasonality-adjusted)"] --> B

  B --> D["Scale target metric<br/>(traffic capacity needed now)"]

  E["Current traffic"] --> F["Auto-Scaler<br/>(polls every minute)"]
  D --> F
  F --> G["DB scaling actions<br/>(primarily vertical scaling)"]

  H["Load test results<br/>(weekly job)"] --> I["Capacity planning model<br/>(linear regression)"]
  I --> J["Mapping:<br/>traffic level -> instance size<br/>(CPU + IOPS constraints)"]
  J --> F
```

📄 From the source: Coinbase uses a classification model that combines seasonality-adjusted platform load with external crypto price fluctuations to predict spikes. That prediction becomes a “scale target” metric. An auto-scaler polls traffic and scale target every minute and scales DB capacity up/down accordingly. A separate weekly regression model maps traffic levels to needed DB capacity using load test data (CPU and IOPS are key).

## 4. How it works — step by step

### Running example: price move → traffic spike → scale decision timeline

💭 Assumption / hypothetical: We’ll use one “users cluster” that normally handles **100k requests/min** comfortably. A traffic spike threshold of **180k requests/min** is considered risky for the current size. (The post does not publish these numbers; they are illustrative.)

#### Timeline (with the blog’s 60-minute lead-time target)
1. **10:00** — Normal day pattern. Traffic is 95k/min (close to baseline). Crypto prices are stable.
2. **10:10** — A sharp price movement begins (volatility rises). External price-fluctuation features change. 📄 (Signals exist; exact features aren’t specified.)
3. **10:15** — Internal traffic starts trending upward slightly (105k/min), but CPU is still fine. This is the “too-early-for-CPU” zone. 📄 (CPU is lagging.)
4. **10:20** — The classifier predicts that traffic will exceed the threshold “in the next few hours.” 📄
5. **10:20** — The classifier’s predicted spike level is above the current **scale target** (which is “always higher than current traffic”). 📄
6. **10:20** — Coinbase escalates scale target **to 2×** its current level. 📄  
   - 💭 Example: scale target goes from “support 120k/min” to “support 240k/min.”
7. **10:21** — Auto-scaler polls (it runs every minute). It sees capacity < scale target and initiates DB scale-up actions. 📄
8. **10:30–11:15** — Vertical scaling progresses via rolling restarts (nodes restarted one at a time). 📄 (Mechanics and duration are not specified; timing here is illustrative.)
9. **11:20** — Traffic peaks at 200k/min. Because scale-up finished earlier, the cluster stays available.
10. **17:30** — Predicted level stays below scale target for six hours, so the system de-escalates to a lower scale target. 📄
11. **Later** — Auto-scaler scales down when safe using last hour traffic and time-of-day heuristics. 📄

### End-to-end flow (numbered)
1. **Collect inputs**: seasonality-adjusted platform load + external crypto price fluctuations. 📄
2. **Classifier inference**: compute probability/label for “exceed threshold in next few hours,” designed to give ~60 min lead time. 📄
3. **Update scale target**: apply escalation (2×) if predicted spike exceeds current scale target; apply de-escalation after six hours below. 📄
4. **Autoscaler loop** (every minute): poll current traffic + scale target; compare scale target vs current capacity. 📄
5. **Scale-up**: if needed, trigger DB scaling to match scale target (primarily vertical scaling in this blog’s framing). 📄
6. **Scale-down**: when safe, reduce capacity based on traffic volume in the last hour and time-of-day patterns. 📄
7. **Capacity mapping**: weekly regression retrains/updates “traffic level → instance size” using load-test and historical performance data. 📄

```mermaid
sequenceDiagram
  participant P as PriceFeed
  participant L as LoadMetrics
  participant M as SpikeClassifier
  participant S as ScaleTarget
  participant A as AutoScaler
  participant C as CapacityPlan
  participant D as DBCluster

  P->>M: External price fluctuations
  L->>M: Seasonality-adjusted platform load
  M->>S: Predicted threshold exceedance
  S->>S: If predicted > target, target = 2x
  A->>S: Poll scale target (every minute)
  A->>L: Poll current traffic (every minute)
  A->>C: Query traffic->capacity mapping
  C->>A: Instance size for scale target
  A->>D: Trigger scale up or down
```

## 5. Deep dive — internals

### 5.1 Why reactive scaling is “often too late” for databases
In simple terms: **databases need time to change capacity**, and reactive metrics (like CPU) rise only after the spike already started.

📄 From the source: Coinbase lists concrete lag sources:
- **Horizontal scaling lag:** snapshot restore for a new node can take **upwards of two hours**.
- **Vertical scaling lag:** nodes are restarted one at a time, temporarily dropping capacity during the operation.
- **Sharding lag:** resharding is expensive and slow, so not a spike-response lever.

Recreated “lead time” chart (illustrative timeline; durations other than snapshot restore are not specified in the post):

```mermaid
flowchart LR
  subgraph T["Why predictive scaling matters (timeline)"]
    A["Traffic spike begins"] --> B["CPU crosses threshold (lagging)"]
    B --> C["Scaling action starts"]
    C --> D["Scaling finishes"]
    A --> E["Outage risk window"]
  end
```

🧠 Engineering knowledge: For DBs, “scaling finishes” may include: provisioning the instance, attaching storage, warming caches, catching up replication, rebalancing connections, and verifying health. These steps make “start early” more valuable than for stateless tiers.

### 5.2 Why their first attempt (60-minute traffic forecasting) failed
In simple terms: the traffic time series didn’t show enough early warning signal, so predicting 60 minutes ahead from internal telemetry alone wasn’t reliable.

📄 From the source: The forecasting model used real-time indicators of system load and traffic patterns to predict traffic 60 minutes into the future, but “there wasn’t enough time lag in the underlying statistics.” They conclude: by the time the system begins to notice the spike start, it’s too late to react.

🧠 Engineering knowledge: Abrupt spikes behave like step functions. If the onset happens within minutes, any model that relies on internal load trending first will always be late unless you have an upstream proxy signal.

Worked example (illustrative): why internal-only forecasting can be late even with a 60-minute horizon

💭 Assumption / hypothetical: A spike begins at 12:00 and reaches overload at 12:30. Internal telemetry (CPU, queue depth) starts to visibly trend only after 12:10, because backlogs must build first.

| Time | True traffic | What internal telemetry “sees” | 60-min-ahead forecast based on internal telemetry | Operational outcome |
|---|---:|---|---|---|
| 11:50 | normal | normal | predicts “normal at 12:50” | no action |
| 12:05 | rising fast | still ~normal (lag) | still near-normal | no action |
| 12:15 | high | now rising | predicts “high at 13:15” | reaction begins too late |
| 12:30 | peak/overload | high | finally obvious | outage risk window already started |

```mermaid
flowchart LR
  A["Spike onset"] --> B["Internal signals rise (lag)"]
  B --> C["Forecast becomes confident"]
  C --> D["Scaling starts"]
  D --> E["Scaling finishes"]
  A --> F["Overload window"]
```

### 5.3 The classification model: what it predicts and what it uses
In simple terms: instead of predicting *exact traffic*, the model predicts whether traffic will cross a threshold soon, using both internal load and external crypto price signals.

📄 From the source: Inputs/signals include:
- Load on the platform, **adjusted for periodic and seasonal changes**.
- **External signals**: price fluctuations in major cryptocurrencies (Bitcoin, Ethereum, and others).

📄 From the source: Prediction target:
- “Whether traffic will exceed a certain threshold level in the next few hours.”
- The overall system goal is a signal with **60 minutes lead time**.

📄 From the source: Key insight:
- If price volatility is high **and** current traffic is approaching the target level faster than anticipated, spike likelihood increases.

What the model does *not* specify (so we won’t invent it):
- Exact features (returns, rolling volatility windows, order-book depth, social signals, etc.) are not described. 💭
- Exact threshold values, model type (trees vs neural nets), and probability calibration are not described. 💭

Worked example (2-signal intuition matrix, derived from the blog’s key insight)

💭 Assumption / hypothetical: The classifier is more likely to predict an upcoming spike when **both** (a) volatility is high and (b) traffic is climbing toward the current target faster than the “normal day” expectation.

| Price volatility | Traffic approaching target | Likely model output |
|---|---|---|
| Low | Slow/normal | “No spike soon” |
| Low | Fast | “Maybe” (internal ramp without market move) |
| High | Slow | “Maybe” (market is moving but users haven’t reacted yet) |
| High | Fast | “Spike likely” (this is the blog’s key insight) 📄 |

### 5.4 Turning predictions into “scale target” (and why 2× + 6 hours helps)
In simple terms: Coinbase turns model outputs into a “desired traffic capacity” number, then applies simple rules to jump capacity up quickly and come down slowly.

📄 From the source: Scale target rules:
- If predicted spike level is above current scale target: **scale target = 2× current**.
- If predicted stays below scale target for **six hours**: de-escalate to a lower target.

🧠 Engineering knowledge: This is effectively **hysteresis**:
- **Fast up:** jump by a multiplicative factor to avoid many tiny increases during a rapid ramp.
- **Slow down:** require sustained evidence before reducing capacity, reducing oscillations when signals are noisy.

Worked example of the rule (numbers illustrative):

| Time | Current traffic | Current scale target | Predicted spike | Rule result |
|---|---:|---:|---:|---|
| 10:00 | 95k | 120k | 110k | no change |
| 10:20 | 105k | 120k | 200k | escalate to 240k (2×) |
| 12:30 | 130k | 240k | 150k | hold (predicted < target but < 6h) |
| 16:30 | 110k | 240k | 120k | now 6h below → de-escalate |

📄 From the source: Coinbase explicitly calls out that scale target is “always higher than current traffic level,” which builds slack into the system even before scaling actions complete.

### 5.5 Auto-Scaler decision loop (every minute)
In simple terms: every minute, a controller compares “what we have” vs “what the model says we’ll need,” then triggers safe DB scaling actions.

📄 From the source: Auto-Scaler module behavior:
- Poll traffic info + scale target metric every minute.
- If scale target > current capacity: scale DBs up to match.
- Scale down when safe based on last hour traffic volume and time of day.

Recreated controller loop sketch:

```mermaid
flowchart TD
  A["Every minute"] --> B["Read current traffic"]
  B --> C["Read scale target"]
  C --> D{"Is capacity < scale target?"}
  D -->|Yes| E["Scale up to match"]
  D -->|No| F{"Is it safe to scale down?"}
  F -->|Yes| G["Scale down (guided by last hour + time of day)"]
  F -->|No| H["Hold steady"]
```

🧠 Engineering knowledge: In production you typically add safeguards like rate limits (“don’t resize more than once per X hours”), health checks (“only proceed if replication lag is low”), and rollback (“revert if error rate spikes”). Coinbase doesn’t enumerate these, so treat them as common patterns rather than claims. 💭

### 5.6 Capacity planning model: regression from load tests (weekly)
In simple terms: the spike model decides *when* and *how much traffic capacity* you need; another model decides *what DB size* corresponds to that traffic capacity.

📄 From the source:
- Separate ML model estimates capacity for different traffic levels.
- Runs weekly using load-testing data.
- “Linear regression on traffic and several database metrics,” with CPU and IOPS most important.
- Also factors in performance from the previous month.

Recreated “choose smallest instance that meets constraints” table (illustrative instance names and numbers; the post only states the selection process):

| Candidate instance | Predicted CPU at target traffic | Predicted IOPS at target traffic | Meets requirements? |
|---|---:|---:|---|
| 💭 db.small | 92% | 35k | No (CPU too high) |
| 💭 db.medium | 68% | 35k | No (IOPS too high) |
| 💭 db.large | 62% | 22k | Yes → pick smallest that passes |

🧠 Engineering knowledge: Linear regression is attractive here because it’s stable, interpretable, and easy to retrain frequently—often better than a complex model when you have systematic load test inputs.

## 6. Scaling & performance math

### 6.1 Why “scale on CPU” is too slow (latency budget view)

Known from the post:
- Snapshot restore for adding nodes can be **upwards of 2 hours**. 📄
- The predictive model aims for **60 minutes lead time**. 📄

💭 Assumption / hypothetical (to illustrate a budget): Vertical scaling a cluster via rolling restarts takes **45 minutes** end-to-end (resize + attach disk + restart + warm-up per node, pipelined).

If you only start scaling when CPU crosses a threshold *after* the spike starts, your completion time is:
\[
T_{\text{finish}} = T_{\text{threshold-cross}} + T_{\text{scale}}
\]
If \(T_{\text{threshold-cross}} = 10\) minutes after spike onset and \(T_{\text{scale}} = 45\) minutes, you finish ~55 minutes after the spike begins—often inside the peak window.

Coinbase’s target is to get the signal **60 minutes before** the spike, so scaling finishes by the time peak load arrives.

### 6.2 False negatives vs false positives: cost tradeoff

📄 From the source: Missing a spike is very costly (can cause unavailability). Alerting too often is also costly (unnecessary scaling). Coinbase tunes to avoid missing spikes first, then minimize false alerts.

We can express the decision objective as:
\[
\text{Expected cost} = P(\text{FN}) \cdot C_{\text{outage}} + P(\text{FP}) \cdot C_{\text{extra-capacity}}
\]
Where:
- \(P(\text{FN})\) is probability of missed spike.
- \(C_{\text{outage}}\) is “service unavailability cost” (revenue + trust + incident cost).
- \(P(\text{FP})\) is probability of false alert.
- \(C_{\text{extra-capacity}}\) is added infra cost from scaling.

📄 From the source: Coinbase explicitly prefers reducing \(P(\text{FN})\) (“mistakes of the first kind”) even if it increases \(P(\text{FP})\), because they want a low baseline capacity most of the time and scale up only some percentage of the time.

### 6.3 What changes at 10× and 100× scale (qualitative)

🧠 Engineering knowledge (not stated by Coinbase): As baseline traffic grows, three things tend to get harder:
- **Restore and resize time grows** because data size and cache footprints grow, increasing warm-up time.
- **Capacity mapping drift increases** because hardware, storage, and workload mix change.
- **Controller safety becomes critical** because a wrong scale-down can be more damaging when the system is already near limits.

To keep the same reliability at 10×:
- You need either more lead time (predict earlier) or faster scaling primitives (faster vertical resize, more read offload, pre-warmed replicas). 💭

## 7. Design decisions & alternatives

### 7.1 Why classification + external signals (vs pure internal forecasting)

📄 From the source: Pure time-series forecasting 60 minutes ahead failed because internal stats didn’t lead enough. Classification over “next few hours” plus external price signals improved accuracy.

Comparison (for this problem shape):

| Approach | Good at | Weak at | When to choose |
|---|---|---|---|
| CPU threshold reactive scaling | Simple, robust, no model | Too late for DB scaling; lagging indicator | When scaling is fast (stateless tiers) |
| Time-series forecasting of traffic | Predict exact levels | Fails if spikes have no early internal signal | When traffic ramps gradually or has leading telemetry |
| Classification of threshold exceedance | Focuses on “will we breach?” | Coarse-grained; needs threshold tuning | When the main goal is “avoid overload” not exact prediction |
| External-signal-augmented model | Earlier warning if signal leads | Correlation can break; drift risk | When external events strongly drive traffic (markets, sports, launches) |

### 7.2 Why “2× up” and “6 hours down”

📄 From the source: Coinbase uses 2× escalation and 6-hour de-escalation.

🧠 Engineering knowledge: These are simple control rules that:
- reduce decision noise (one big step instead of many small ones),
- and reduce instability (slow down step-down).

Alternative control designs (not claimed in the post):
- **Proportional scaling:** set scale target proportional to predicted spike magnitude (more granular).
- **Multi-step ladder:** 1.25×, 1.5×, 2× steps to reduce overshoot. 💭

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Classifier misses a spike (false negative) | Traffic overload symptoms: rising latency, errors, saturation | Potential unavailability (Coinbase says very costly) 📄 | Emergency manual/automatic scale-up, traffic shedding, incident response | Tune to minimize FN (Coinbase does) 📄; add conservative buffers in scale target 💭 |
| Too many false positives | Model triggers frequent 2× target bumps | Higher infra cost; possible operational churn | Tighten thresholds, add “cooldown” timers | Regular backtesting; incorporate volatility + approach rate (Coinbase insight) 📄 |
| Scale target metric delayed/unavailable | Auto-scaler sees stale target | Late scaling or unnecessary scaling | Fail open to safe baseline (scale up) or freeze last known good | Metric redundancy; health checks; graceful degradation 💭 |
| Auto-scaler loop failure | No actions taken despite target | Outage risk during spike | Restart controller; manual override | Controller SLOs; alerting on “target>capacity for N minutes” 💭 |
| Scale-down too aggressive | Reduced capacity before demand truly drops | Latency spikes; oscillation | Roll back to higher instance; raise safe-to-scale-down bar | Use last-hour traffic + time of day (Coinbase does) 📄; add longer hold times 💭 |
| Capacity model drift (regression outdated) | Load test results differ from predictions | Under/over-sizing when scaling | Retrain; update features | Weekly retrain (Coinbase) 📄; incorporate recent month performance (Coinbase) 📄 |
| Vertical scaling disruption | Rolling restarts reduce capacity temporarily | Temporary performance drop | Slow down rollout; pause if errors rise | Careful node-at-a-time restarts (Coinbase mentions) 📄; pre-check health 💭 |

## 9. Critical evaluation

**Strengths (grounded in the post)**
- 📄 Uses a **leading external signal** (crypto price volatility) to get earlier warning than internal CPU/load.
- 📄 Explicitly optimizes the right risk: prioritize avoiding missed spikes (availability) over cost (false alarms).
- 📄 Separates concerns: spike prediction vs capacity mapping, with load tests feeding a regression model.

**Weaknesses / hidden assumptions**
- 💭 Correlation risk: price volatility may stop being a good predictor if user behavior changes (for example more algorithmic trading, different product mix, or regulatory shifts).
- 💭 Coarse scaling policy: “2×” may overshoot small spikes and undershoot extreme spikes; without more steps, you may pay unnecessary cost or still miss the needed capacity.
- 💭 De-escalation after six hours might hold expensive capacity longer than needed if spikes are short but frequent.

**Improvements to consider (not in the post)**
- 💭 Calibrate to probabilities: scale target could map from predicted probability to risk-adjusted capacity rather than binary threshold exceedance.
- 💭 Use multiple lead times: predict 30/60/120 minutes ahead and choose action based on current scaling lag.
- 💭 Add explicit “model confidence” gates before 2× escalation, or incorporate additional external indicators (but only if they truly lead traffic).

## 10. Interview angle (Staff / Principal)

### How to present this design in an interview
Frame it as a **control system** for DB capacity:
- Databases have **slow scaling primitives** (hours for new replicas; rolling restarts for resize).
- Reactive signals are **lagging**, so you need **predictive lead time**.
- Use **external drivers** of demand (market volatility) as leading indicators.
- Convert predictions into an operationally safe control metric (**scale target**) with hysteresis (fast up, slow down).
- Separate “**when and how much traffic**” (classifier) from “**what instance size**” (capacity regression trained on load tests).

### Follow-up questions (with model answers)

1) **Why not just pre-scale permanently for peak?**  
📄 Coinbase’s goal includes efficiency: predictive scaling lets them run a lower baseline and scale up only some percentage of the time, reducing over-provisioning while staying reliable.

2) **Why is CPU a bad trigger for DB scaling here?**  
📄 CPU is a lagging indicator. It increases after load already increased, and DB scaling takes long enough that starting when CPU is high can be too late.

3) **Why did the 60-minute forecasting model fail, but classification work?**  
📄 Coinbase found insufficient lag in internal stats. Classification over a longer horizon + external signals (price volatility) provides earlier predictive power when spikes are abrupt.

4) **How do you choose the “threshold” for classification?**  
📄 The post doesn’t state the numeric threshold, but it does state the tuning objective: avoid missed spikes first, then minimize false alerts. 🧠 Practically, you’d pick thresholds based on overload points (SLO breach) and validate on historical incidents.

5) **What’s the operational purpose of “2× escalate” and “6 hours de-escalate”?**  
📄 Those are the explicit rules. 🧠 They provide hysteresis to avoid flapping: fast step-up for safety, slow step-down for stability.

6) **Why have a separate capacity model instead of hard-coded instance sizes?**  
📄 Coinbase uses load test results to fit a regression that predicts capacity needs using CPU and IOPS. This adapts to performance changes month-to-month and provides a principled mapping from traffic level to instance size.

### Common mistakes candidates make
- Treating DB autoscaling like stateless autoscaling (ignoring snapshot restore / warm-up lags).
- Only talking about model accuracy, not the **cost of errors** and operational safety (flapping, safe scale-down).
- Failing to separate “predict demand” from “translate demand into capacity.”

## 11. Key insights & reusable patterns

- **For slow-to-scale components, prediction is a reliability feature**, not a cost optimization.
- **Use leading external signals** when internal metrics are inherently lagging.
- **Transform regression into classification** when exact forecasting is impossible but threshold breaches are what matter.
- **Convert model outputs into a simple control metric** (“scale target”) that downstream autoscalers can consume.
- **Add hysteresis**: jump up quickly, step down slowly.
- **Capacity mapping needs continuous recalibration** (load tests + recent performance).

## 12. Common misconceptions

- “Autoscaling on CPU is always fine.”  
  Not when scaling has hour-level lead times. CPU can be late by design.

- “Prediction has to be perfectly accurate to be useful.”  
  Coinbase explicitly optimizes asymmetric costs: a few false alarms can be acceptable if they prevent outages.

- “If you can’t predict exact traffic, you can’t scale proactively.”  
  Threshold-based classification can be enough when the decision is “will we exceed safe capacity?”

## 13. Revision cheat sheet

- **Problem:** DBs scale slowly; reactive CPU triggers are late.  
- **Goal:** 60-minute lead time signal to scale before spikes.  
- **Model #1 (spike):** classifier predicts threshold exceedance in next few hours using seasonality-adjusted load + crypto price fluctuations.  
- **Control metric:** scale target; escalate to 2× when predicted spike exceeds target; de-escalate after 6 hours below.  
- **Autoscaler:** polls every minute; scales up to match; scales down when safe (last hour + time of day).  
- **Model #2 (capacity):** weekly linear regression from load tests, CPU + IOPS important, includes last month performance.  
- **Tradeoff:** tune to avoid missed spikes (FN) even if some false alarms (FP) occur.

## 14. Self-test questions

1) Why does Coinbase say reactive CPU scaling is “often too late” for databases?
<details><summary>Answer</summary>
📄 Because CPU is a lagging indicator and DB scaling actions have long lead times (for example snapshot restores up to ~2 hours for horizontal scaling; vertical scaling requires rolling restarts).
</details>

2) What was Coinbase’s explicit lead-time target for the predictive signal?
<details><summary>Answer</summary>
📄 60 minutes.
</details>

3) Why did Coinbase move from time-series forecasting to classification?
<details><summary>Answer</summary>
📄 Forecasting 60 minutes ahead using internal signals didn’t work because there wasn’t enough lag in underlying statistics; the spike onset was detected too late. Classification over a longer horizon, with external signals, worked better.
</details>

4) What two categories of signals does the classifier use?
<details><summary>Answer</summary>
📄 (1) Seasonality-adjusted platform load and (2) external crypto price fluctuations (Bitcoin, Ethereum, and others).
</details>

5) What are the two ways the model can be wrong, and which one is more costly per the blog?
<details><summary>Answer</summary>
📄 False negatives (missing a spike) and false positives (alerting too often). Missing a spike is more costly because it can cause service unavailability.
</details>

6) What is “scale target,” and why does Coinbase use it?
<details><summary>Answer</summary>
📄 Scale target is a single metric indicating the traffic level infrastructure should handle at that moment, derived from the classifier. It lets the autoscaler take simple actions without needing to interpret raw model outputs.
</details>

7) What triggers de-escalation of scale target in Coinbase’s rule?
<details><summary>Answer</summary>
📄 If the model’s predicted level stays below the scale target for six hours.
</details>

8) What does the weekly capacity planning model do, and what metrics matter most?
<details><summary>Answer</summary>
📄 It estimates how much capacity is needed for different traffic levels using a linear regression over traffic and DB metrics, with CPU and IOPS being the most important, trained from load testing data.
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Title + TL;DR | Coinbase built an ML model to predict spikes and autoscale DBs, preventing downtime and improving efficiency | 📰, TL;DR |
| Solving the Challenge of Unpredictable Traffic | Crypto volatility drives sudden spikes; scale up then back down; reactive is too late | 📰; §2 |
| “Scaling up is not an instant process…” | Need predictive ML trigger before traffic arrives | 📰; §2; §5.1 |
| Two-week graph (actual traffic vs scaled DB levels) | Scale target doubled twice a few hours before peak; then followed daily usage until volatility decreased | 📰; §4 running example framing; §5.4 |
| Approaches to Databases Scaling (intro) | Web services can scale horizontally; databases have challenges | 📰; §2 |
| Horizontal scaling bullet | Adding nodes/replicas is slow due to snapshot restore (upwards of 2 hours); single-writer per shard limits scaling writes | 📰; §5.1; Keywords rows |
| Sharding bullet | Used where appropriate; cannot quickly increase shards because resharding is expensive/slow | 📰; §2; Keywords rows |
| Vertical scaling bullet | Rolling restarts cause temp capacity drop; disk detach/attach makes it viable | 📰; §2; §6.1 |
| CPU threshold paragraph | CPU is lagging indicator; need predictive signal to scale with enough lead time | 📰; §1.2; §2; §6.1 |
| Efficiency paragraph | Predictive scaling avoids unnecessary pre-scaling and improves efficiency | 📰; TL;DR; §7 |
| Our Modeling Approach (goal) | Need 60 minutes lead time; model should be accurate and not miss spikes | 📰; §2 requirements; §14 Q2 |
| Early time-series model | Forecasted traffic 60 minutes ahead; used real-time indicators; not viable due to lack of lag | 📰; §5.2; §14 Q3 |
| ML Model (classification reframing) | Classification over longer horizon; uses seasonality-adjusted load + external price fluctuations | 📰; §5.3; Keywords |
| Key insight sentence | High price volatility + traffic approaching target faster increases spike likelihood | 📰; §5.3 |
| Evaluation + error types | Two mistakes: miss spike (very costly) vs alert too often (costly); tuned to avoid misses and minimize false alerts | 📰; §6.2; §8; §14 Q5 |
| Scale target definition | Convert predictions to a “scale target” metric representing traffic capacity needed now | 📰; §4; §5.4; §14 Q6 |
| How it works step 1 | If predicted spike above current scale target, escalate scale target to 2× | 📰; §5.4; TL;DR |
| How it works step 2 | If predicted stays below scale target for six hours, de-escalate lower | 📰; §5.4; §14 Q7 |
| Auto-Scaling section | Auto-scaler polls every minute; scales up if target > capacity; scales down when safe using last hour + time of day | 📰; §5.5; sequence diagram |
| Separate capacity ML model | Weekly model estimates capacity for traffic levels using load test data | 📰; §5.6; TL;DR |
| Regression details | Linear regression on traffic + DB metrics; CPU and IOPS most important; factors previous month performance | 📰; §5.6; Keywords; §14 Q8 |
| “Users cluster” example | Analyze regression and choose smallest instance meeting CPU+IOPS requirements | 📰; §5.6 |
| Conclusion | Predictive scaling improves reliability and efficiency; next apply to other infra challenges | 📰; §11 |

## References

- Coinbase engineering blog: [How Coinbase is Using Machine Learning to Predict Traffic and Scale Databases](https://www.coinbase.com/en-in/blog/how-coinbase-is-using-machine-learning-to-predict)
