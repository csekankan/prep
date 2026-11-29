# Warden: Real-time Anomaly Detection at Pinterest — Explained

> **Source:** [Warden: Real-time anomaly detection at Pinterest](https://medium.com/pinterest-engineering/warden-real-time-anomaly-detection-at-pinterest-210c122f6afa) · Pinterest Engineering (Medium) · 2019
> **Related sources used:** [EGADS (Yahoo) README](https://github.com/yahoo/egads), [PSI reference (Arize glossary)](https://arize.com/glossary/population-stability-index-psi/), [KL divergence (Wikipedia)](https://en.wikipedia.org/wiki/Kullback%E2%80%93Leibler_divergence), [Jensen–Shannon divergence (Wikipedia)](https://en.wikipedia.org/wiki/Jensen%E2%80%93Shannon_divergence), [Apache Druid docs](https://druid.apache.org/docs/latest/)
> **Access notes:** Medium article was fully accessible via `WebFetch`. EGADS GitHub HTML required using the raw README for full text; accessible. Wikipedia/Druid docs accessible.
> **Reading time:** ~55 min · **Level:** Beginner → Advanced

## TL;DR (5 bullets max)

- **Warden is a modular real-time anomaly detection framework** that lets teams configure: data query → detection algorithm → notification. 📄
- **Two primary use cases in the blog**: (1) ML model drift detection using PSI / distribution shift metrics, and (2) spam/fraud anomaly detection using EGADS time-series methods. 📄
- **The drift detector is intentionally simple and fast**: compare current vs reference distributions with fixed bins, run every ~3–5 minutes, and alert when sustained anomalies occur. 📄🧠
- **The system’s hardest engineering problems are not the math**: it’s data correctness, windowing, noisy alerts, and reliable notification + on-call workflows. 🧠
- **Staff+ takeaway**: treat anomaly detection as a production control system with SLOs, safe defaults, and explainable outputs—not a bag of algorithms. 🧠

## 1. Prerequisites — concepts you need first

- **Time series**
  - 🧠 Engineering knowledge: Values over time (counts, rates, distributions).
- **Anomaly detection**
  - 🧠 Engineering knowledge: Identify points/windows that deviate from “expected” behavior.
- **Drift**
  - 📄 From the source: Warden detects ML drift.
  - 🧠 Engineering knowledge:
    - data drift: feature distribution changes
    - concept drift: label relationship changes
- **PSI (Population Stability Index)**
  - 📄 From the source: Warden uses PSI for drift.
  - 🧠 Engineering knowledge: A binned-distribution distance metric; formula below.
- **EGADS**
  - 📄 From the source: Warden integrates EGADS for anomaly detection models.
  - 🧠 Engineering knowledge: A Java library that separates forecasting (expected value) from anomaly scoring and thresholding.
- **Druid**
  - 📄 From the source: Warden can query datasets stored in Druid.
  - 🧠 Engineering knowledge: A real-time analytics database for time series / OLAP-style queries.

## 2. The problem

### Context and requirements

- 📄 From the source: Pinterest needs real-time anomaly detection for many teams and workflows.
- 📄 From the source: The platform must support:
  - multiple data sources / query mechanisms
  - multiple detection algorithms
  - multiple notification channels
  - different types of users (ML engineers monitoring drift; ops/security detecting spam)

### Previous architecture and why it broke

- 📄 From the source: Teams had to build and operate one-off scripts/pipelines; alert quality and operational rigor varied.
- 🧠 Engineering knowledge: Typical failure modes:
  - alert fatigue (too noisy)
  - silent failures (pipeline down, no alerts)
  - lack of consistent “explainability” (what changed, where, by how much)
  - ad-hoc thresholds that don’t scale across metrics

### Why the new solution is necessary

- 📄 From the source: Warden standardizes the end-to-end workflow and provides a configurable, extensible framework.

## 3. The solution at a glance

```mermaid
flowchart LR
  subgraph Config["Warden configuration"]
    Q["Query config (source + dimensions + windows)"]
    A["Algorithm config (PSI / EGADS / ...)"]
    N["Notification config (email / Slack / ...)"]
  end

  subgraph Runtime["Warden runtime"]
    Scheduler["Scheduler (every 3–5 min)"]
    Query["Query engine (Druid / ... )"]
    Detect["Detector (drift / anomaly)"]
    Explain["Explain + enrich (top contributors)"]
    Notify["Notifier"]
  end

  Q --> Scheduler
  Scheduler --> Query --> Detect --> Explain --> Notify
  A --> Detect
  N --> Notify
```

- 📄 From the source: The system is modular: data source/query, algorithm, notification are pluggable.

## 4. How it works — step by step

### Running example (we’ll trace this throughout)

- 💭 Assumption / hypothetical: We monitor a “checkout conversion rate” feature distribution for a ranking model.
- The feature is “number of recent purchases” bucketed into 10 bins.
- Goal: detect when production traffic distribution shifts compared to a stable reference week.

### 4.1 Drift detection flow (PSI-based)

1. 📄 From the source: Warden runs drift jobs every ~3–5 minutes.
2. 📄 From the source: It compares the **current window** distribution to a **historical/reference** distribution.
3. 📄 From the source: It computes PSI over bins; if PSI exceeds thresholds consistently, it triggers an alert.
4. 🧠 Engineering knowledge: It also needs to enforce minimum sample sizes; otherwise PSI is noisy.

### 4.2 Spam/fraud anomaly flow (EGADS-based)

1. 📄 From the source: Warden can query time series keyed by dimensions like ISP and country.
2. 📄 From the source: It runs EGADS models to detect anomalies in those series.
3. 📄 From the source: It generates alerts to channels (Slack/email), enabling quick response.

```mermaid
sequenceDiagram
  participant W as Warden
  participant D as Druid (or other source)
  participant Algo as Detector (PSI/EGADS)
  participant Slack as Slack/email

  W->>D: Query current window + baseline
  D-->>W: Aggregated counts/time series
  W->>Algo: Compute drift/anomaly scores
  Algo-->>W: Score + explanation (bins/dimensions)
  W->>Slack: Alert (score, top contributors, links)
```

## 5. Deep dive — internals

### 5.1 PSI (Population Stability Index): the math and the gotchas

📄 From the source: PSI is a core metric used for drift detection.

🧠 Engineering knowledge (PSI definition; see Arize reference):
- Split values into bins (fixed edges or quantiles).
- Compute expected proportions \(E_i\) from the baseline/reference sample.
- Compute actual proportions \(A_i\) from the current sample.
- PSI:
\[
\text{PSI} = \sum_i (A_i - E_i)\cdot \ln\left(\frac{A_i}{E_i}\right)
\]

Worked mini-example:
- 💭 Baseline bin proportions \(E=[0.50, 0.30, 0.20]\)
- Current \(A=[0.40, 0.30, 0.30]\)
- PSI contribution per bin:
  - bin1: \((-0.10)\ln(0.4/0.5)=(-0.10)\ln(0.8)\approx (-0.10)(-0.223)=0.0223\)
  - bin2: \(0\)
  - bin3: \(0.10\ln(1.5)\approx 0.10(0.405)=0.0405\)
- Total PSI \(\approx 0.0628\) (small but noticeable shift)

Gotchas:
- 🧠 Zero bins: if \(A_i=0\) or \(E_i=0\), the log term breaks; you need epsilon smoothing (small floor).
- 🧠 Bin choice dominates PSI: too many bins → noisy; too few → misses meaningful shifts.
- 🧠 PSI is not a “probability distance” without binning assumptions; treat thresholds as empirical.

### 5.2 KL divergence / Jensen–Shannon divergence: why they show up here

📄 From the source: The platform also mentions KL divergence.

🧠 Engineering knowledge:
- **KL divergence** \(D_{KL}(P\|Q)=\sum_i P_i\ln(P_i/Q_i)\) is asymmetric (order matters).
- **Jensen–Shannon divergence** is symmetric and bounded; useful for drift scoring when you want stability.
- PSI is similar in spirit to a binned divergence but with a particular symmetric-like term \((A-E)\ln(A/E)\).

Practical guidance:
- 🧠 PSI is popular because it’s easy to explain to stakeholders and works well with fixed bins.
- 🧠 JSD can be more stable; KL can be too sensitive to small baseline probabilities without smoothing.

### 5.3 EGADS internals: forecasting + anomaly scoring separation

📄 From the source: Warden uses EGADS for certain anomaly detection tasks.

📄 From EGADS README:
- EGADS “first builds a time-series model” to compute expected value at time \(t\).
- Then it computes error(s) between expected and actual and determines thresholds automatically.
- Architecture: Time-Series Modeling Module (TMM) + Anomaly Detection Module (ADM).

🧠 Engineering knowledge: This decomposition is a reusable pattern:
- If you can forecast “normal”, anomaly = “large residual”.
- Different series need different models: seasonality, trend, noise.

Examples of model types EGADS includes (from README):
- TMM: moving average, exponential smoothing, regression, Olympic scoring, etc.
- ADM: k-sigma rules, density-based, DBSCAN, threshold models.

### 5.4 Query layer: why “aggregation shape” matters more than you think

📄 From the source: Warden supports multiple query types and dimensions (country, ISP, etc.).

🧠 Engineering knowledge:
- You almost never run anomaly detection on raw events at this layer—you run it on **aggregates** (counts/rates/histograms).
- The correctness hazards:
  - late data / backfill changes historical windows
  - partial windows (e.g., last 3 minutes) are not comparable to complete windows
  - dimension cardinality blowups (millions of ISPs? probably you want top-N + “other”)

Pattern:
- Precompute rollups (e.g., 5-minute buckets) in the source store (Druid is good at this).
- Warden queries rollups and runs detection quickly.

### 5.5 Alert quality: the “control system” view

🧠 Engineering knowledge: A production anomaly detector is a control loop:
- inputs: telemetry distributions
- detection logic: scoring + smoothing
- actuator: notifications + remediation playbooks

Key controls to avoid alert fatigue:
- **debounce** (require K consecutive windows)
- **cooldown** (don’t page repeatedly for same root issue)
- **explainability** (top bins/dimensions; links to dashboards)
- **severity** (page vs ticket vs dashboard-only)

## 6. Scaling & performance math

### 6.1 Why Warden’s design is “cheap enough” to run frequently

📄 From the source: Drift runs every 3–5 minutes.

🧠 Engineering knowledge:
- If each job only pulls aggregated histograms (e.g., 10-bin distributions per slice), compute cost is tiny.
- The scaling limit becomes:
  - number of monitored metrics * number of slices (country×platform×app version)
  - query cost on the analytics store

💭 Hypothetical sizing:
- 1000 monitors
- each monitor queries 200 slices
- each slice returns 10 bins
- data points per run = 1000×200×10 = 2,000,000 values
That’s still small; the real cost is the query fanout + latency.

### 6.2 PSI noise vs sample size (intuition)

🧠 Engineering knowledge:
- With small samples, bin proportions vary due to sampling error, inflating PSI spuriously.
- Rule of thumb: require a minimum count per window before alerting (source implies guardrails; exact thresholds are not stated).

## 7. Design decisions & alternatives

### 7.1 Why a modular framework

- 📄 From the source: Teams need different algorithms, data sources, and notification channels.
- 🧠 Engineering knowledge: Modularity prevents platform teams from becoming a bottleneck and allows safe incremental adoption.

### 7.2 Alternatives to PSI/EGADS approach

| Approach | Pros | Cons | When to use |
|---|---|---|---|
| **PSI/KL/JSD on histograms** | Fast, explainable, low infra | Needs binning; misses temporal patterns inside window | Feature drift monitoring, quick alerts |
| **Forecast residuals (EGADS style)** | Captures seasonality/trend | Model selection/tuning; false positives | Time-series metrics with strong seasonality |
| **Change-point detection (Bayesian/CPD)** | Detects regime shifts | More compute/complexity | When “shift timing” matters |
| **Learned detectors (autoencoders)** | Can model complex patterns | Harder to explain; needs training data | High-value metrics with stable behavior |

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| **Query source outage (Druid down)** | Missing runs, timeouts | Blindness (no alerts) | Fallback store; retry w/backoff | SLOs for query layer; alert on “no data” 🧠 |
| **Late/backfilled data** | Window deltas change after the fact | False alerts or missed incidents | Use watermarking; ignore incomplete windows | Define completeness policy; rerun logic 🧠 |
| **Alert storm** | Spike in notifications | On-call overload | Global rate limiting; dedupe | Debounce/cooldown; severity tiers 🧠 |
| **Detector bug silently suppresses alerts** | “No alerts for too long” metric | Incidents missed | Rollback; canary detectors | Synthetic canaries; unit tests; shadow run 🧠 |
| **Dimension explosion** | High cardinality slices | Slow queries; noisy alerts | Cap top-N; aggregate “other” | Guardrails + quotas on slice config 🧠 |

## 9. Critical evaluation

- **Strengths**
  - 📄 Practical, modular, and easy to onboard teams.
  - 🧠 Simple histogram-based drift is computationally cheap and explainable, which matters for adoption.
  - 🧠 Integrating notification channels is crucial; detection without action is wasted effort.

- **Weaknesses / risks**
  - 🧠 PSI-based drift can miss subtle but important shifts if bins are poorly chosen.
  - 🧠 Without label feedback, you can detect drift but not necessarily performance degradation (concept drift).
  - 🧠 Quality depends on operational controls (debounce, completeness, dedupe) more than on algorithm choice.

## 10. Interview angle (Staff / Principal)

How to present Warden:
- “We built a platform, not a detector”: a standardized pipeline for query→detect→notify with pluggable components.
- Emphasize the **control-system framing**: alert quality, explainability, and operational safety are first-class.
- Show how you’d scale configuration safely: guardrails, quotas, templates.

Follow-up questions (with model answers):
- **Q: Why choose PSI for drift?**
  - **A:** 📄 It’s easy to compute on histograms every few minutes and easy to explain. It provides a fast early-warning signal even without labels.
- **Q: What’s the biggest cause of alert fatigue?**
  - **A:** 🧠 Incomplete windows, noisy small samples, and lack of dedupe/cooldown. Fixing “data semantics” and alert policy often yields more value than swapping algorithms.
- **Q: How would you prevent silent failures?**
  - **A:** 🧠 Add meta-monitoring: alert when jobs stop running, when query returns empty unexpectedly, and run synthetic canary monitors that always fire on injected anomalies.

## 11. Key insights & reusable patterns

- **Pluggable pipeline**: query → algorithm → notification is the right “platform seam”.
- **Histogram-based drift** is cheap enough to run frequently and explainable enough to be adopted.
- **Forecast+residual decomposition** (EGADS pattern) is broadly reusable.
- **Meta-monitoring** is mandatory: monitor the monitor.

## 12. Common misconceptions

- **“Better algorithm fixes alert fatigue.”** 🧠 Most alert fatigue is caused by data/operational issues (missing data, sampling noise, lack of dedupe).
- **“Drift detection means the model is worse.”** 🧠 Drift is a warning signal; performance impact depends on model robustness and where the shift occurs.
- **“Anomaly detection is set-and-forget.”** 🧠 It’s an ongoing product: thresholds, slicing, and notification policies evolve.

## 13. Revision cheat sheet

- **Warden core loop**: query aggregates → compute score (PSI/EGADS) → explain → notify.
- **PSI formula**: \(\sum (A-E)\ln(A/E)\); needs binning + epsilon smoothing.
- **EGADS**: forecasting module + anomaly module; anomalies often = large residuals.
- **Operational controls**: completeness, debounce, cooldown, severity, dedupe, meta-monitoring.

## 14. Self-test questions

<details><summary>What are the three pluggable modules in Warden’s design?</summary>
📄 Query (data source + aggregation), algorithm (drift/anomaly method), and notification (how alerts are delivered).</details>

<details><summary>Why can PSI produce false positives if sample sizes are small?</summary>
🧠 Because bin proportions fluctuate due to sampling noise; the log ratio amplifies differences when baseline proportions are small. Guard with minimum sample sizes and smoothing.</details>

<details><summary>What does EGADS separate into two components, and why is that useful?</summary>
📄 It separates time-series modeling (forecasting expected values) from anomaly detection (scoring residuals and thresholding). This modularity lets you swap forecasting models without rewriting detection logic.</details>

## References

- Pinterest Engineering — [Warden: Real-time anomaly detection at Pinterest](https://medium.com/pinterest-engineering/warden-real-time-anomaly-detection-at-pinterest-210c122f6afa)
- Yahoo EGADS — [EGADS (Extensible Generic Anomaly Detection System)](https://github.com/yahoo/egads)
- Arize — [Population Stability Index (PSI)](https://arize.com/glossary/population-stability-index-psi/)
- Wikipedia — [Kullback–Leibler divergence](https://en.wikipedia.org/wiki/Kullback%E2%80%93Leibler_divergence)
- Wikipedia — [Jensen–Shannon divergence](https://en.wikipedia.org/wiki/Jensen%E2%80%93Shannon_divergence)
- Apache Druid — [Documentation](https://druid.apache.org/docs/latest/)
