# Inside Salesforce’s Scalable Time Series Forecasting AI Platform — Explained

> **Source:** [Inside Salesforce’s Scalable Time Series Forecasting AI Platform](https://engineering.salesforce.com/inside-salesforces-scalable-time-series-forecasting-ai-platform/) · Salesforce Engineering Blog · Sep 16, 2024  
> **Related sources used:**  
> - Metaflow: [Technical overview](https://docs.metaflow.org/internals/technical-overview)  
> - Salesforce AI Research: [Moirai 2.0 paper](https://arxiv.org/abs/2505.04033) and [code/repo](https://github.com/SalesforceAIResearch/uni2ts)  
> - Google Research: [TimesFM paper](https://arxiv.org/abs/2310.10688) and [TimesFM-3 blog post](https://research.google/blog/timesfm-3-a-zero-shot-foundation-model-for-multivariate-forecasting/)  
> - statsmodels: [ARIMA docs](https://www.statsmodels.org/stable/generated/statsmodels.tsa.arima.model.ARIMA.html)  
> - Forecasting: Principles and Practice (Hyndman): [Hierarchical forecasting / reconciliation](https://otexts.com/fpp3/hierarchical.html)  
> **Access notes:** Fully accessible via the source URL. The post is high-level; internals (reconciliation math, drift, TS foundation model mechanics) are explained using the references above and clearly labeled.  
> **Reading time:** ~55 min · **Level:** Beginner → Advanced

## TL;DR (5 bullets max)

- **📄 Salesforce’s InfraDS scaled forecasting** from ~5 critical services to **70+ use cases**, generating **millions of forecasts daily** by standardizing the “boring parts” behind a **configuration-driven platform**.
- **📄 Key abstraction:** a **YAML interface** that specifies data ingest (SQL + Jinja), algorithm choice (TimesFM/Moirai/ARIMA/Prophet/XGBoost), post-processing, evaluation, and orchestration—so data scientists iterate quickly without rewriting infra.
- **🧠 Platform insight:** treat forecasting models as **cattle, not pets**—the unit of management is a config + reproducible environment, not a hand-crafted notebook pipeline.
- **🧠 Correctness insight:** in config-at-scale systems, safety is mostly **schema/type safety + validation + guardrails** (Pydantic + Mypy are cited), because one engine change affects dozens of configs.
- **💭 The hardest scaling issues:** hierarchical coherence, drift, and compute elasticity are not “model problems”; they’re **system design problems** (data contracts, orchestration, isolation, SLOs).

## 1. Prerequisites — concepts you need first

- **Time series forecasting**
  - **🧠 Engineering knowledge:** Predict future values of a sequence \(y_{t}\) given history. Forecasts can be point estimates or probabilistic (quantiles / distributions).

- **Local vs global models**
  - **🧠 Engineering knowledge:** “Local” models fit per-series (common for ARIMA/Prophet). “Global” models train once across many series; foundation models try to generalize broadly.

- **Backtesting**
  - **🧠 Engineering knowledge:** Evaluate a model by training on earlier data and forecasting held-out windows, repeating across time splits to estimate accuracy and stability.

- **Concept drift**
  - **🧠 Engineering knowledge:** When the data generating process changes (deploys, traffic shifts, pricing changes), a previously good model degrades.

- **Hierarchical coherence**
  - **🧠 Engineering knowledge:** Forecasts across a hierarchy must add up (e.g., per-AZ → region → global). Reconciliation forces forecasts to be consistent.

- **Configuration-as-code**
  - **📄 From the source:** The platform “hid[es] engineering tooling behind a YAML interface” to standardize infrastructure while keeping modeling flexible.

- **Workflow/orchestration**
  - **🧠 Engineering knowledge:** Scheduling, dependency management, retries, resource allocation, and concurrency limits for recurring jobs.

## 2. The problem

- **📄 From the source: context**
  - Salesforce runs global data centers; forecasting demand is critical to avoid “customer-impacting incidents” (underprovisioning) or “budget overruns” (overprovisioning).

- **📄 From the source: scaling problem**
  - In early 2023, InfraDS needed to forecast for “all 100+ services” instead of only five.
  - “Drastically scaling the number of data scientists was clearly not the right answer.”

- **📄 From the source: constraints**
  - There’s “no universal modeling approach.”
  - Need to balance accuracy, hierarchical coherence, drift awareness, and resilience.
  - ML tooling is fragmented; the old path is notebooks → rewrite for prod → many bespoke codebases (Python/R) → slow iteration (“weeks or months”).

- **🧠 System-design restatement**
  - They needed a platform that:
    - standardizes data ingest, orchestration, evaluation, deployment, monitoring
    - allows multiple model families (from simple to foundation models)
    - scales compute from “10 time series on a laptop” to “millions daily”
    - keeps production safe when one shared engine serves many configs

## 3. The solution at a glance

```mermaid
flowchart LR
  GIT["Config repo (YAML)"] --> VALID["Validation + type checks"]
  VALID --> ORCH["Scheduler / Orchestrator"]

  subgraph DATA["Data layer"]
    SQL["SQL + Jinja templates"] --> FEAT["Feature tables / metrics store"]
  end

  ORCH --> ING["Ingest job"]
  ING --> FEAT

  ORCH --> TRAIN["Train / fit job"]
  TRAIN --> BACKEND["Compute backend (Kubernetes/Spark)"]

  TRAIN --> MODEL["Model artifact + metadata"]
  ORCH --> PRED["Predict job"]
  PRED --> OUT["Forecast outputs (DB/table)"]

  ORCH --> EVAL["Backtest + evaluation"]
  EVAL --> METRICS["Quality metrics + SLO dashboards"]
```

**📄 From the source:** Platform is configuration-driven; data via SQL + Jinja; algorithms are pluggable; compute backends include Spark and Kubernetes; safety via tooling like Mypy + Pydantic.

## 4. How it works — step by step

### Running example: forecasting CPU saturation risk for a service

We’ll forecast “service `search-gateway` CPU utilization” for the next 90 days and alert if the 90th percentile forecast crosses 80%.

**💭 Assumption / hypothetical:** The platform stores metrics in a table like `infra_metrics(service, ts, cpu_pct, region, az, ...)`.

### Example YAML (illustrative)

**💭 Assumption / hypothetical:** This shows the style of config the post describes (not copied from Salesforce).

```yaml
name: "search-gateway-cpu-forecast"
owner: "infra_ds_team"
data:
  query_template: |
    SELECT ts, cpu_pct
    FROM infra_metrics
    WHERE service = '{{ service_name }}'
      AND region = '{{ region }}'
      AND ts >= '{{ start_ts }}' AND ts < '{{ end_ts }}'
  jinja_params:
    service_name: "search-gateway"
    region: "us-east"
model:
  algorithm: "timesfm"
  horizon: "90d"
post_processing:
  alert_thresholds:
    cpu_pct_p90: 80.0
evaluation:
  backtest_windows: 6
  metrics: ["mae", "mape"]
compute:
  backend: "kubernetes"
  resources:
    cpu: "8"
    memory: "32Gi"
```

### Numbered execution flow

1. **Config change is proposed**
   - **📄 From the source:** Users make “isolated changes to the config file,” like algorithm selection and horizon.

2. **Config is validated**
   - **📄 From the source:** Guardrails/validations for YAML; “once a YAML file was accepted, the process became seamless.”
   - **🧠 Engineering knowledge:** Validation should fail fast on:
     - schema issues (missing fields)
     - unsafe SQL templates
     - invalid horizons / frequencies
     - algorithm interface mismatch

3. **Orchestrator schedules runs**
   - **📄 From the source:** Orchestration manages “scheduling dependencies and compute resources efficiently.”

4. **Ingest job runs SQL + Jinja**
   - **📄 From the source:** Data ingest uses “SQL queries with Jinja templating.”

5. **Training (if needed) + prediction**
   - **📄 From the source:** System supports foundation models (Moirai, TimesFM) and also ARIMA/Prophet/XGBoost.
   - **🧠 Engineering knowledge:** Foundation models might run zero-shot; “training” can be:
     - true retraining (fit)
     - lightweight calibration / fine-tuning
     - or none (pure inference)

6. **Post-processing produces alerts**
   - **📄 From the source:** Post-processing example is “predicting a breach of 80% CPU usage within three months.”

7. **Evaluation metrics update SLO dashboards**
   - **📄 From the source:** “Track accuracy and forecast quality metrics for continuous SLO monitoring.”

### Sequence diagram: config → forecasts

```mermaid
sequenceDiagram
  autonumber
  participant DS as Data scientist
  participant R as Repo ("YAML configs")
  participant V as Validator ("schema/type")
  participant O as Orchestrator
  participant D as Data store ("metrics DB")
  participant C as Compute ("K8s/Spark")
  participant F as Forecast DB ("outputs")
  participant M as Metrics ("dashboards")

  DS->>R: Commit config change
  R->>V: Trigger validation
  alt Validation fails
    V-->>DS: Errors (schema, types, guardrails)
  else Validation passes
    V->>O: Register/update pipeline
    O->>D: Run SQL+Jinja ingest
    D-->>O: Time series data
    O->>C: Run model (fit/predict)
    C-->>O: Forecasts + artifacts
    O->>F: Store forecasts
    O->>M: Publish eval + drift signals
  end
```

## 5. Deep dive — internals

### 5.1 Why “config-at-scale” needs strong safety guarantees

- **📄 From the source:** A single production code change can impact “over 70 different configurations.” They used “modern Python tooling like Mypy and Pydantic” and guardrails so accepted YAML works smoothly.

- **🧠 Engineering knowledge: what can go wrong without safety**
  - Hidden breaking changes in shared libraries (data schema, preprocessing behavior).
  - Config fields that are “optional” but actually required for a model.
  - Runtime-only failures: missing feature columns, wrong timestamp frequency, timezone mismatch.

- **🧠 Practical pattern**
  - **Schema validation:** Pydantic models for config with strict types and custom validators.
  - **Type safety:** Mypy + typed interfaces for model plugins.
  - **Static + dynamic checks:** lint SQL templates; dry-run queries; enforce resource limits.

### 5.2 Extensible model selection: the `fit/predict` contract

- **📄 From the source:** External algorithms can be integrated if they adhere to a “`sklearn`-like `model.fit()` and `model.predict()` interface.”

- **🧠 Engineering knowledge: why this contract scales**
  - A stable interface decouples:
    - platform lifecycle (scheduling, logging, outputs)
    - from modeling code (ARIMA vs foundation model)
  - It also enables “swap model A for B” in config changes.

- **📄 From the source:** Simpler models remain essential for interpretability/low overhead: ARIMA, Prophet, XGBoost.
  - **Reference (ARIMA):** statsmodels documents `ARIMA(endog, order=(p,d,q), seasonal_order=...)` and `.fit()` / `.get_forecast()` APIs.

### 5.3 Foundation models for forecasting: what “zero-shot” implies

- **📄 From the source:** Foundational models like “Moirai and TimesFM offer flexible, zero-shot frameworks.”

- **📄 From TimesFM paper:** TimesFM is a “decoder-only” attention model with input patching, pretrained on large time-series corpora; it aims for strong zero-shot performance across domains.
- **📄 From Moirai 2.0 paper:** Moirai 2.0 is a decoder-only time-series foundation model trained on a large corpus; it uses quantile forecasting and multi-token prediction to improve probabilistic accuracy and inference efficiency.

- **🧠 Engineering knowledge: operational tradeoffs**
  - **Pros:** no per-dataset training; consistent deployment; often decent accuracy out of the box.
  - **Cons:** uncertain calibration; long-horizon degradation; harder explainability; dependency on model versioning and evaluation.

### 5.4 Hierarchical coherence + reconciliation (the math you actually need)

- **📄 From the source:** They explicitly call out “hierarchical coherence.”

**Problem (simple example):**
- You forecast CPU for two availability zones:
  - \(\hat{y}^{AZ1}=60\%\), \(\hat{y}^{AZ2}=50\%\)
- You also forecast region total:
  - \(\hat{y}^{REG}=130\%\)
- But coherence requires \(\hat{y}^{REG} = \hat{y}^{AZ1} + \hat{y}^{AZ2} = 110\%\).

**Reconciliation idea (🧠 Engineering knowledge, standard approach):**
- Stack forecasts into a vector \(\hat{\mathbf{y}}\).
- Use a summing matrix \(S\) describing the hierarchy.
- Choose reconciled forecasts \(\tilde{\mathbf{y}}\) that satisfy coherence, often by projecting onto the coherent subspace while minimizing error.

**📄 From Hyndman (FPP3):** Hierarchical forecasting and reconciliation are standard techniques; MinT is a common approach for optimal reconciliation under a covariance model.

**💭 Assumption / hypothetical:** In practice, the platform would:
- generate base forecasts at multiple levels
- estimate forecast error covariance from backtests
- reconcile before publishing outputs

### 5.5 Drift awareness + resilience

- **📄 From the source:** They mention “concept drift” and “resilience.”

- **🧠 Engineering knowledge: minimum viable drift stack**
  - **Data drift:** distribution changes in inputs (mean, variance, seasonality strength).
  - **Performance drift:** metrics degrade on backtests / rolling evaluation.
  - **Action:** alert, retrain, switch model, or fall back to simpler baseline.

## 6. Scaling & performance math

The post says “millions of forecasts daily” without the exact count, so we’ll do back-of-envelope math with explicit assumptions.

### 6.1 Throughput sizing (hypothetical)

- **💭 Assumption / hypothetical:** 5 million forecasts/day across all configs.
  - That’s \(5{,}000{,}000 / 86{,}400 \approx 58\) forecasts/sec.

- **💭 Assumption / hypothetical:** Each forecast predicts a horizon of 90 days at hourly resolution:
  - \(90 \times 24 = 2{,}160\) points per series forecast.
  - Output volume per day \(\approx 5{,}000{,}000 \times 2{,}160 \approx 10.8 \times 10^{9}\) points/day.

**🧠 Bottleneck intuition:** The bottleneck is rarely “writing 10.8B floats.” It’s typically:
- data extraction (SQL scans)
- model inference cost (foundation models)
- orchestration overhead (scheduling millions of tasks)

### 6.2 Why multiple compute backends matters

- **📄 From the source:** Spark + Kubernetes are supported.

**🧠 Engineering knowledge:**
- **Kubernetes** is great for many small-ish jobs (elasticity, isolation).
- **Spark** is great for distributed data processing and “wide” operations (joins, large feature generation).

The platform avoids forcing one tool for all workloads.

## 7. Design decisions & alternatives

| Dimension | Salesforce approach (📄) | Alternatives (🧠) | When to choose |
| --- | --- | --- | --- |
| Interface | YAML config hides infra | Python SDK (imperative); notebooks-to-prod pipelines | YAML is great when you want safe, standardized pipelines; SDK is better for highly custom workflows |
| Orchestration | Platform-managed scheduling + resources | Airflow; Argo; Temporal; managed ML platforms | Use general orchestrators if you already have them; custom platform if you need domain-specific abstractions and safety |
| Model support | Mix of foundation + simple models | “Foundation only” or “simple only” | Mix is pragmatic: use foundation models for coverage, simple models for interpretability/low cost |
| Safety | Type safety + validation guardrails | Runtime-only checks | Static + dynamic checks catch failures earlier and reduce incidents in config-at-scale systems |

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
| --- | --- | --- | --- | --- |
| Bad config accepted | Post-deploy errors; missing outputs | Many pipelines fail at once | Roll back config; quarantine pipeline | Strict schema validation; staged rollout; canary config runs |
| SQL query regression | Query latency spikes | Missed forecast windows | Throttle; reroute compute; cache features | Query linting + cost guards; materialized features |
| Foundation model version change | Metric shift; calibration drift | Silent accuracy regression | Pin model versions; revert | A/B evaluation; model registry with approvals |
| Drift event (traffic change) | Drift alerts; SLO breach | Under/over-provision decisions wrong | Retrain/switch model; increase uncertainty bands | Drift monitoring; fallback baselines |
| Reconciliation bug | Coherence checks fail | Invalid aggregate decisions | Disable reconciliation; publish base forecasts | Invariant tests: sums must match; property-based tests |
| Compute backend outage | Job queue backlog | Missed forecasts | Fail over to alternate backend | Multi-backend support; quotas; retries with jitter |

## 9. Critical evaluation

- **Strengths (📄 + 🧠):**
  - **📄 Clear separation of concerns**: infra hidden behind config; DS focuses on modeling.
  - **🧠 The “cattle not pets” framing is correct** for scaled ML operations: reproducible environments + standard lifecycle beats bespoke pipelines.

- **Risks (🧠):**
  - YAML can become a “mini programming language” with poor debuggability if it grows too expressive.
  - Foundation models can create *false confidence* if calibration and drift aren’t treated as first-class.
  - One shared engine raises blast radius; safety guarantees are mandatory, not “nice to have.”

- **Improvements (💭):**
  - Add explicit “config rollout waves” (canary configs first).
  - Make reconciliation a separately versioned component with golden tests.

## 10. Interview angle (Staff / Principal)

### How to pitch this in an interview

Frame it as a platform that turns forecasting into a **productized pipeline**:
- inputs (SQL + features)
- model plug-ins (simple + foundation)
- evaluation + drift + SLOs
- orchestration + compute elasticity
- outputs + alerts

Then emphasize why this is a Staff-level project:
- cross-team enablement
- blast-radius control
- repeatable abstractions + guardrails

### Follow-up questions with model answers

- **Q:** Why keep ARIMA/Prophet if you have foundation models?
  - **A:** Interpretability, low compute, and “fast, stable baselines.” They’re also strong fallbacks during drift or outages of heavier inference stacks.

- **Q:** How do you keep 70+ configs safe when the core engine changes?
  - **A:** Typed config schema, strict validation, golden integration tests per config class, canary rollouts, and backward compatibility contracts for model interfaces.

- **Q:** How do you ensure hierarchical coherence?
  - **A:** Reconciliation as a post-processing stage; enforce invariants (sums match) and validate via backtests. Use standard methods (e.g., MinT) where appropriate.

### Common mistakes

- Treating forecasting as “just a model,” ignoring data contracts, evaluation, and orchestration.
- Shipping foundation models without calibration/drift monitoring.
- Letting YAML become untyped and unvalidated (runtime failures explode at scale).

## 11. Key insights & reusable patterns

- **Config-as-code** is an organizational scaling tool.
- **Stable plugin interfaces** let you mix model families safely.
- **Guardrails beat heroics** when one change affects dozens of pipelines.
- **Coherence, drift, and compute are systems problems**, not notebook problems.

## 12. Common misconceptions

- **“If we standardize, data scientists lose flexibility.”**
  - **📄 + 🧠:** The platform standardizes infra, not algorithms; model selection remains pluggable.

- **“Foundation models replace classical models.”**
  - **📄 + 🧠:** The post explicitly argues simpler models remain essential.

## 13. Revision cheat sheet

- **Inputs:** SQL + Jinja templates.
- **Core abstraction:** YAML config per use case.
- **Models:** TimesFM/Moirai (foundation), ARIMA/Prophet/XGBoost (classical/ML).
- **Safety:** Pydantic schema validation + Mypy type safety + guardrails.
- **Scale:** 70+ use cases; millions of forecasts/day (exact number unspecified).
- **Hard bits:** drift + hierarchical coherence + compute elasticity.

## 14. Self-test questions

<details><summary>Why does configuration-as-code help you scale forecasting to 100+ services?</summary>
It standardizes ingestion, orchestration, evaluation, deployment, and monitoring so adding a new use case is mostly “write a config,” not “build a new pipeline.” That reduces time-to-production and maintenance burden.</details>

<details><summary>What’s the difference between hierarchical coherence and reconciliation?</summary>
Coherence is the requirement that forecasts across a hierarchy add up consistently. Reconciliation is the algorithmic step that adjusts base forecasts to satisfy coherence, typically by projecting forecasts onto the coherent subspace while minimizing error.</details>

<details><summary>Why do you still want ARIMA/Prophet in a modern platform?</summary>
They provide low-cost, interpretable baselines and strong fallbacks. They also often work well when you only have one series per dataset, or when compute/latency budgets are tight.</details>

## References

- Salesforce Engineering Blog — [Inside Salesforce’s Scalable Time Series Forecasting AI Platform](https://engineering.salesforce.com/inside-salesforces-scalable-time-series-forecasting-ai-platform/)  
- Metaflow docs — [Technical overview](https://docs.metaflow.org/internals/technical-overview)  
- Salesforce AI Research — [Moirai 2.0 paper](https://arxiv.org/abs/2505.04033), [uni2ts repo](https://github.com/SalesforceAIResearch/uni2ts)  
- Google Research — [TimesFM paper](https://arxiv.org/abs/2310.10688), [TimesFM-3 blog](https://research.google/blog/timesfm-3-a-zero-shot-foundation-model-for-multivariate-forecasting/)  
- statsmodels — [ARIMA docs](https://www.statsmodels.org/stable/generated/statsmodels.tsa.arima.model.ARIMA.html)  
- Hyndman — [Hierarchical forecasting / reconciliation](https://otexts.com/fpp3/hierarchical.html)
