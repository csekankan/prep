# The Data Infra Behind Zillow's 3x Growth in Experiment Volume — Explained

> **Concept:** 06-data-platforms-and-batch-compute
> **Source:** [The Data Infra Behind Zillow's 3x Growth in Experiment Volume](https://www.zillow.com/tech/the-data-infra-behind-zillows-3x-growth-in-experiment-volume/) · Zillow Front Porch · (date not stated in cached source text)
> **Related sources used:** none
> **Access notes:** fetched directly; images not captured, diagrams recreated from text
> **Reading time:** ~45 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: In mid-2020, Zillow formed a new experimentation team and platform effort called **ZEXP**. Zillow already had nearly **200 million monthly unique users**, but wanted a faster “innovation engine” to support product iteration at scale.

📄 From the source: Before ZEXP, teams across Zillow used **nearly a dozen** different experimentation tools (third-party or homegrown). Each tool tended to solve only one piece of “the experimentation stack”.

- 📄 From the source: Some teams could do **assignment at scale** (put users into A/B groups), but Product Managers waited **weeks** for Data Scientists to create scorecards, metrics, statistical tests, visualizations, and custom analysis.
- 📄 From the source: Other teams used bought tools but only tracked **local metrics** (inside the specific experience). That hid cross-business impacts and end-to-end customer goals (the post gives examples like “touring” and “completing a move”).
- 📄 From the source: Some teams had self-service assignment/reporting, but the infrastructure and team capacity didn’t scale beyond one product area or brand.

📄 From the source: The result was that experiments were **costly, unpredictable, and sometimes untrustworthy**. Zillow wanted “paved paths” (standard, reliable, reusable patterns) for running experiments: faster velocity, more trust in results, and more transparency.

📄 From the source: ZEXP’s vision was a **single system** supporting experimentation and feature-flagging across “all of Zillow” (the post uses **Zall** as shorthand). ZEXP chose a hybrid strategy:

- 📄 From the source: **Build** a flexible analysis platform (their Python/PySpark library **ZEXPy**, orchestration/pipeline, and data model).
- 📄 From the source: **Buy** an assignment/exposure solution with **developer-facing SDKs** for Zillow’s languages and platforms.
- 📄 From the source: Build a **self-service web app** (**AB Testing Hub**) where experiment owners can configure experiments, inspect results, govern decisions, and monitor health.
- 📄 From the source: Put “single source of truth” experiment metadata and results behind one API service called **FastAB** (also written “fast-ab” in the post).

📄 From the source: The bought assignment system would deliver **hourly logs** of which entities were exposed to which experiments. ZEXPy would consume those logs to compute experiment metrics.

📄 From the source: The rest of the post is a tour of the underlying data and compute infrastructure Zillow used to make this experimentation platform reliable, observable, and easy to iterate on.

### Infrastructure: distributed compute

📄 From the source: Zillow runs **more than four thousand** “applications” (services, pipelines, streams, tools, and libraries). Historically, thousands of legacy applications ran on shared infrastructure with limited self-service deployment.

📄 From the source: Zillow adopted **Kubernetes-based infrastructure** to improve productivity and velocity. Their internal platform is **ZGCP** (Zillow Group Container Platform), created and supported by their Developer Experience organization.

📄 From the source: ZGCP provides core features teams need for services: **CI/CD**, **observability**, **config & secrets**, **autoscaling**, and **team-level cost attribution**. Zillow also built language “**archetypes**” so teams can launch services quickly (“minutes, not days”).

📄 From the source: Separately, Zillow’s Spark workloads had become operationally painful and expensive. Zillow’s Data/Analytics/AI teams spent **more than 15% of cloud budget** on clusters to run **more than thirteen thousand jobs**. ZEXP on-call engineers spent **about half of their time** dealing with cluster issues (management, scaling, deployment, provisioning).

📄 From the source: Zillow’s Data Infrastructure team built **ZACS** (Zillow Analytics Compute Services) to “transform” scaling Spark workloads:

- 📄 From the source: ZACS fronts large clusters with an **SDK + API** so teams can submit distributed workloads of almost any size.
- 📄 From the source: ZACS uses the **YuniKorn scheduler** to set per-team limits so capacity and cost are predictable.
- 📄 From the source: Zillow built an orchestration plugin so migrating jobs to ZACS was “seamless”: swap an old `spark-submit` plugin for a ZACS version.
- 📄 From the source: Interactive work improved via **JupyterLab** connected to ZACS through **SparkMagic**.

📄 From the source: With ZGCP and ZACS, new bottlenecks appeared: getting **streaming data** into the system reliably enough to support responsive experiences and “cross-enterprise sources of truth”.

### Infrastructure: distributed data (streaming + governance)

📄 From the source: Zillow sees **more than 2B events every day** from customer activity. Zillow needed to ingest, validate, process, and store “each and every event” to support analytics, measurement, experimentation, and machine learning.

📄 From the source: Zillow’s Data Engineering team wanted centrally cataloged, observable, testable, scalable, **schema-validated** pipelines. They also wanted “data contracts” to enable observability, anomaly detection, and alerts when unexpected events occur.

📄 From the source: Zillow’s **Data Streaming Platform (Streamz)** works with a **Data Quality and Governance platform** to increase quality/observability using anomaly detection and contract evaluation as events are produced and delivered.

📄 From the source: Streamz lets a producer create a new **Kafka topic**, companion **data lake table**, and **Flink job** for real-time processing. Teams provision topics/tables/jobs in **Terraform**. Every asset is linked to an owning team for cost attribution and routing alerts.

📄 From the source: Zillow uses schema registry tools where producers associate **Avro schemas** with event IDs, enabling schema validation as events are processed. The post claims that within **a day**, teams can set up new topics, produce events, and enable real-time + batch processing of validated data.

📄 From the source: Zillow’s **Data Portal** is the “control center” for data: schema registry, catalogs, data contracts, anomaly detection config, metrics definition, batch SQL job definition, and ZACS job status/logs — all in one web app.

📄 From the source: Zillow’s **Luminaire contracts** let producers/consumers define tests over streaming and batch data that run on a schedule, with a self-service UI to configure sources, validation rules, cadence, and alerting. Contract results are visible in the UI and retrievable via API, including using contracts as “dependency readiness checks”. Zillow notes that as they develop “certified data products”, contracts become required so producers and consumers share responsibility for quality.

📄 From the source: With ZGCP (services), ZACS (distributed batch compute), and trustworthy data from Streamz + governance, ZEXP could build pipelines that generate trusted experiment analysis.

### ZEXP today: analysis engine + transparency/governance

📄 From the source: ZEXP designed a “next generation experimentation framework and platform” to leverage these capabilities.

📄 From the source: ZEXP built **ZEXPy**, a Python + PySpark analysis library, with 3 goals:

- 📄 From the source: **Flexibility**: onboard assignment/exposure/metric sources across Zillow; join arbitrary sources; define segments; let needs evolve.
- 📄 From the source: **Trustworthy**: observable analysis with granular fault tolerance and checkpointing (by platform and segment); intermediate outputs for debugging; easy to reproduce analysis.
- 📄 From the source: **Batteries included**: easy to operate; automatic backfill; selective reprocessing (even for one platform); encourage scientists to retire long manual SQL in favor of a reusable, extensible tool.

📄 From the source: ZEXPy defines interfaces for data sources and for “daily and aggregated exposure and metrics”. It computes summary statistics and runs statistical tests. “Global metrics” can be computed for any data source with custom aggregation logic and knowledge of the experimental unit. ZEXPy also supports checkpoint interfaces to save/load intermediate data by trial, platform, and segment for debugging, inspection, or reprocessing.

📄 From the source: With ZACS (Spark on Kubernetes), the post claims it is “just as easy” to run analysis locally as in scheduled orchestration, and data scientists can reproduce analysis and inspect intermediate data step-by-step.

📄 From the source: ZEXP also built AB Testing Hub (hosted in Data Portal). Anyone at Zillow (“Zall”) can explore an experiment’s hypothesis, goal metrics, and configuration. Owners can see alerts such as **SRM**, and “deep dive into experiment health by platform”. Stakeholders can see results updated daily and comment.

📄 From the source: When experiments conclude, owners record a decision (summary, decision metrics, linked report). Results become discoverable later and feed business reporting. ZEXP built an **Impact Dashboard** to browse results by metric, platform, channel, segment, owner, and team.

📄 From the source: The AB Testing Hub is powered by **FastAB**, a ZGCP-deployed service that stores experiment metadata and powers the hub’s APIs. FastAB also provides job config and status tracking by “trial” and analysis stage for ZEXPy orchestration. ZEXP uses job-status tooling to reprocess/backfill individual trials, platforms, segments, and analysis days when needed.

📄 From the source: Future work areas mentioned include improving experimentation culture, thinking deeply about **trial duration** in a long customer lifecycle (home search → closing), variance reduction techniques, broader “inner source” adoption for ZEXPy contributions, democratizing metric definition/computation, and doing **meta-analysis** over completed experiments to improve rigor and debugging.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| ZEXP | Zillow’s centralized experimentation team and platform effort, formed mid-2020, aiming to increase experiment velocity, trust, and transparency across Zillow. |
| Zall | Shorthand used in the post for “all of Zillow”, i.e., the broader internal customer base for the experimentation platform. |
| Experimentation stack | The end-to-end chain needed to run A/B tests, including assignment, exposure logging, metric computation, statistical testing, and results visualization/governance. |
| Assignment | The act of deterministically mapping an experimental unit (often `user_id`) into a treatment group (control vs variants), typically using hashing and a randomization unit. |
| Exposure | A logged record that the unit actually encountered the treatment (e.g., the feature rendered), which matters because “assigned” ≠ “saw it”. |
| Metric computation | Turning raw events (clicks, tours, leads, etc.) into experiment metrics aggregated by unit and time window, then comparing groups with stats tests. |
| Scorecard | A standardized experiment report showing key metrics, effects, and significance, ideally computed reproducibly. |
| Feature-flagging | Rolling out code paths behind a switch, often used for gradual rollouts and as a building block for experimentation. |
| ZEXPy | Zillow’s Python + PySpark experimentation analysis library that defines data interfaces, computes metrics/statistics/tests, and supports checkpointing/backfills. |
| Trial | Zillow’s term in this post for an experiment run instance (a unit of analysis/config in ZEXPy/FastAB orchestration). |
| Platform (in analysis) | A dimension ZEXPy checkpoints by (e.g., web vs iOS vs Android), enabling per-platform reprocessing/debugging. |
| Segment | A user slice used in analysis (e.g., new vs returning), which ZEXPy can compute by joining additional data sources. |
| Checkpointing | Persisting intermediate analysis outputs so failures are recoverable and debugging can inspect each stage’s data. |
| Backfill / reprocessing | Recomputing analysis for prior days (or selective subsets like a single platform) when data arrives late or logic changes. |
| ZGCP | Zillow Group Container Platform, an internal Kubernetes platform for deploying/operating services with CI/CD, observability, autoscaling, secrets, and cost attribution. |
| Archetypes | Zillow’s language/framework templates that let teams scaffold deployable services/web apps quickly on ZGCP. |
| ZACS | Zillow Analytics Compute Services, an internal platform that fronts shared clusters and provides an SDK/API to submit Spark workloads with predictable capacity/cost. |
| Spark | A distributed data processing engine used for batch workloads (and sometimes structured streaming), here run via ZACS on Kubernetes. |
| PySpark | Python APIs for Spark, used by ZEXPy to run distributed metric/stat computations. |
| YuniKorn | A resource scheduler used by ZACS to enforce per-team limits and provide predictable shared capacity. |
| Orchestration engine plugin | Zillow’s integration so existing scheduled jobs can migrate to ZACS by swapping a Spark-submit plugin for a ZACS plugin. |
| JupyterLab | An interactive notebook environment, here used for exploratory analysis that can submit Spark work to ZACS. |
| SparkMagic | A notebook integration that connects Jupyter notebooks to a Spark cluster, allowing interactive Spark execution. |
| Streamz | Zillow’s data streaming platform that helps teams provision Kafka topics, Flink jobs, and data lake tables with governance and observability. |
| Kafka topic | A log-structured stream used here as the ingestion buffer for events and experiment logs; producers append events, consumers process them. |
| Flink | A stream processing engine used by Streamz to process Kafka events in real time and write validated outputs downstream. |
| Data lake table | A persisted table (in a lake/warehouse) used for batch queries/joins, here automatically paired with Kafka/Flink assets. |
| Terraform | Infrastructure-as-code tooling used to provision Streamz assets (topics, tables, Flink jobs) and link ownership metadata. |
| Schema registry | A service to manage message schemas; in the post, producers attach Avro schemas to event IDs to validate events in pipelines. |
| Avro | A schema-based serialization format used in many Kafka ecosystems; schemas support evolution and validation. |
| Data Portal | Zillow’s internal “control center” web app for schema registry, catalogs, contracts, anomaly detection config, metric defs, batch SQL jobs, and ZACS job status/logs. |
| Data contract | A set of explicit expectations about a dataset (schema + business rules), enforced and monitored, used for alerts and “dependency readiness”. |
| Luminaire contracts | Zillow’s contract system described in the post, letting teams define scheduled tests over streaming/batch data with UI + API access to results. |
| Anomaly detection | Automated checks to flag unusual shifts (e.g., drop in event volume), used to make pipelines observable and trustworthy. |
| AB Testing Hub | Zillow’s self-service web application for experiment config, results visualization, health monitoring, and decision governance. |
| FastAB (fast-ab) | Zillow’s single source of truth API/service for experiments, powering AB Testing Hub and providing orchestration config/status for ZEXPy. |
| SRM | Sample Ratio Mismatch: when observed traffic split differs from intended assignment ratio, often indicating logging/assignment/instrumentation issues. |
| Impact Dashboard | A UI in AB Testing Hub to browse experiment outcomes from a metric-centric view across platforms/channels/segments/owners. |
| Inner source | An internal open-source-like development model encouraging cross-team contributions to shared libraries (here, contributing to ZEXPy). |
| Meta-analysis | Analyzing results across many experiments to learn global patterns, debug issues, and improve experimentation rigor. |

## TL;DR (5 bullets max)

- **Zillow’s problem**: experimentation was fragmented across ~dozen tools, making results slow to compute, hard to trust, and hard to compare across product lines.
- **The platform bet**: combine a bought assignment/exposure system (hourly exposure logs) with a built analysis engine (**ZEXPy**) and self-service UI (**AB Testing Hub**) backed by a single API (**FastAB**).
- **The enabler**: internal platforms for **Kubernetes services (ZGCP)**, **Spark-on-Kubernetes batch compute (ZACS)**, and **streaming + governance (Streamz, Data Portal, Luminaire contracts)** made pipelines reliable and observable.
- **The key technical trick**: make analysis reproducible and debuggable via **checkpointed stages** (by trial/platform/segment) plus selective reprocessing/backfills.
- **The cultural endgame**: centralize results + decisions so Zillow can learn across experiments (Impact Dashboard, meta-analysis) and improve rigor over time.

## 1. Prerequisites — concepts you need first

### 1.1 Assignment vs exposure: why you need both

In simple terms: **assignment** decides who is in which variant, while **exposure** confirms who actually experienced the treatment. You need both because people can be assigned but never see the feature (cache, app version, rendering bugs, etc.).

Why it matters here: 📄 From the source, ZEXP relies on a bought system to do assignment and deliver **hourly logs of exposure**. ZEXPy then computes metrics by joining exposure to downstream user events. If you confuse assignment with exposure, you can ship “statistically significant” nonsense caused by logging gaps.

Worked example (tiny table):

| user_id | assigned_variant | saw_feature (exposed) | tour_scheduled_event |
|---:|---|---|---|
| 101 | control | yes | no |
| 102 | treatment | no | yes |
| 103 | treatment | yes | yes |

If you analyze by assignment only, user 102 counts “as treated” even though they never saw the change, which dilutes the effect and can even flip signs. If you analyze by exposure only, you might exclude “assigned but not exposed” users and introduce selection bias unless you’re deliberate about intent-to-treat vs treatment-on-treated. 🧠 Engineering knowledge: most mature platforms compute both, then choose per-metric policies.

### 1.2 The experiment metrics pipeline: events → metrics → statistical tests

In simple terms: an experimentation system is a **data pipeline** that turns raw logs into decisions. It collects exposure logs and user action events, computes metrics per unit/time window, aggregates per variant, and then runs statistical tests.

Why it matters here: 📄 From the source, ZEXP’s bottleneck was not only assignment, but the time it took to produce trustworthy scorecards and statistical tests. ZEXPy + ZACS are explicitly built to reduce “weeks” of manual work into repeatable computation.

Minimal pipeline sketch (step-by-step):

1. Log exposure: `(experiment_id, user_id, variant, ts)`.
2. Log actions: `(user_id, event_type, ts, ...)` (clicks, tours, leads).
3. Compute metric per user, per day, e.g. `tours_per_user_day`.
4. Aggregate by variant: mean, variance, n.
5. Run a statistical test (e.g., t-test) and compute confidence interval.

🧠 Engineering knowledge: the hard parts are consistent joins (identity), time windows (late data), and consistent definitions (metric logic that doesn’t drift).

### 1.3 Sample Ratio Mismatch (SRM): a canary for broken experiments

In simple terms: SRM happens when your observed group sizes don’t match your intended split (e.g., you target 50/50 but observe 55/45). That often means assignment, exposure logging, filtering, or bucketing is broken.

Why it matters here: 📄 From the source, AB Testing Hub surfaces SRM as a “critical alert”. That implies Zillow treats SRM like a first-line health signal because the platform integrates many producers and data pipelines across Zall.

Tiny numeric example (50/50 expected):

```text
expected: control=10,000; treatment=10,000
observed: control=10,900; treatment=9,100
delta: +9% / -9%
```

Even if metric effects look good, SRM tells you the experiment may not be randomized as designed. 🧠 Engineering knowledge: SRM can also happen due to multiple testing windows, bot filtering, or identity mismatches, so the platform needs drill-downs by platform/segment (which the post says ZEXPy checkpoints by).

### 1.4 Why “checkpointed stages” make big pipelines trustworthy

In simple terms: checkpointing means saving intermediate outputs between pipeline stages so you can resume after failures and debug by inspecting the data at each step.

Why it matters here: 📄 From the source, ZEXPy’s goal is “trustworthy” analysis with “granular fault tolerance and checkpointing (by platform and segment)”, plus intermediate outputs that can be inspected. This is a direct response to the “untrustworthy” and “costly” experiment process they had before.

Concrete example of staged outputs:

| Stage | Output dataset | Stored keyed by |
|---|---|---|
| A | daily exposures | trial, day, platform |
| B | daily user metrics | trial, day, platform, segment |
| C | aggregated metric summaries | trial, platform, segment |

If stage B fails on iOS-only, you can re-run just that slice instead of recomputing everything. That’s also how “selective reprocessing of a single platform” works in practice.

### 1.5 Spark-on-Kubernetes as a shared compute layer (ZACS)

In simple terms: Spark needs a cluster manager to run distributed jobs. Running Spark “on Kubernetes” means Spark executors become Kubernetes pods, and scheduling/limits can be handled with Kubernetes + an additional scheduler.

Why it matters here: 📄 From the source, Zillow was spending >15% of cloud budget on Spark clusters and running >13k jobs, with ZEXP on-call spending ~half their time on cluster operations. ZACS is Zillow’s answer: an SDK/API layer plus scheduling policy (**YuniKorn limits**) so teams get predictable capacity and costs.

Toy resource example:

```text
Team A quota: 500 vCPU; Team B quota: 300 vCPU
Job needs: 200 executors * 2 vCPU = 400 vCPU
Result: Team A can run it immediately; Team B is queued/throttled.
```

🧠 Engineering knowledge: quotas reduce “noisy neighbor” effects in shared clusters, turning unpredictable delays into explicit policy.

### 1.6 Data contracts for event quality (Luminaire)

In simple terms: a data contract is an agreement on what a dataset looks like (schema) and what must be true about it (business rules). You run checks continuously and alert owners when they fail.

Why it matters here: 📄 From the source, Zillow’s experimentation depends on >2B events/day. If an exposure event stops flowing or a key field becomes null, experiment results silently break. Luminaire contracts + anomaly detection are Zillow’s way to make “trustworthy analytics” possible at scale, and contract results can be used as “dependency readiness checks” before downstream jobs proceed.

Example contract rules (illustrative):

| Rule | Why it exists |
|---|---|
| `event_id` must exist in schema registry | prevents unknown/unvalidated events |
| `user_id` not null | required to join exposures to actions |
| daily volume within ±20% of trailing 7-day median | catches sudden drops/spikes |

🧠 Engineering knowledge: contracts shift quality left to producers while still giving consumers a safety net.

## 2. The problem

📄 From the source: Zillow’s experimentation ecosystem was fragmented: ~dozen tools, each solving only part of the stack. This caused:

- 📄 From the source: **Velocity issues**: experiment owners could assign users, but waited weeks for scientists to build scorecards, custom metrics, statistical tests, and visualizations.
- 📄 From the source: **Measurement blind spots**: bought tools were often instrumented only locally, so teams couldn’t reliably see cross-business impacts or long-term customer goals (touring, moving).
- 📄 From the source: **Scaling limits**: self-service solutions didn’t have the infrastructure or team capacity to expand beyond one product area/brand.
- 📄 From the source: **Trust issues**: without paved paths and governance, experiments were costly, unpredictable, and often untrustworthy.

Non-functional requirements implied by the post:

- 📄 From the source: **Reliability + observability** across a very large app/data estate (4000+ applications, 2B+ events/day).
- 📄 From the source: **Scalability** to increase experiment volume by 3x without linearly scaling ops burden.
- 📄 From the source: **Reproducibility + debuggability** so scientists can trust results and re-run analysis with intermediate visibility.
- 📄 From the source: **Self-service transparency + governance** so experiment config, results, and decisions are discoverable across Zall.

## 3. The solution at a glance

In one sentence: 📄 From the source, ZEXP built a centralized experimentation platform by combining a bought assignment/exposure system with a custom analysis engine (**ZEXPy**) running on shared compute (**ZACS**) and trusted event pipelines (**Streamz + contracts**), exposing everything through a single API (**FastAB**) and a self-service UI (**AB Testing Hub**).

```mermaid
flowchart LR
  subgraph ProductApps["Product apps + services (Zall)"]
    SDK["Assignment + logging SDKs\n(bought solution, per platform)"]
    UX["User experiences\n(web, iOS, Android, etc.)"]
  end

  subgraph Stream["Streaming + governance"]
    K["Kafka topics (Streamz)"]
    F["Flink jobs (Streamz)"]
    DL["Data lake tables\n(validated, cataloged)"]
    C["Luminaire contracts + anomaly detection"]
    DP["Data Portal\n(catalog, schemas, contracts,\nZACS status, metric defs)"]
  end

  subgraph Compute["Distributed compute"]
    ZACS["ZACS\n(Spark on Kubernetes + API/SDK)"]
    ZEXPy["ZEXPy\n(Python + PySpark analysis engine)"]
    CK["Checkpoint storage\n(by trial/platform/segment)"]
  end

  subgraph ExpUX["Experiment UX"]
    FastAB["FastAB service\n(single source of truth API)"]
    Hub["AB Testing Hub\n(scorecards, health, decisions)"]
    Dash["Impact Dashboard\n(browse results)"]
  end

  UX -->|"uses"| SDK
  SDK -->|"exposure + assignment logs\n(hourly per source)"| K
  UX -->|"user action events"| K

  K --> F --> DL
  C --- K
  C --- DL
  DP --- C

  DL -->|"reads exposures + actions"| ZEXPy
  ZEXPy -->|"runs on"| ZACS
  ZEXPy -->|"writes"| CK
  ZEXPy -->|"publishes results + status"| FastAB

  FastAB --> Hub --> Dash
  DP --- Hub
```

## 4. How it works — step by step

Running example (we’ll trace this end-to-end): 💭 Assumption / hypothetical: Zillow wants to test a new “Schedule a tour” call-to-action on listing pages. The experimental unit is `user_id`. Variants are `control` vs `treatment`.

### 4.1 The end-to-end flow (numbered)

1. **Experiment configured**: An owner defines hypothesis and goal metrics in AB Testing Hub. 📄 From the source, this config is stored and served via FastAB.
2. **Assignment in product**: When a user loads a listing, the product app calls the bought SDK to compute assignment and gate the feature (flagging + experimentation). 📄 From the source, onboarding is driven by product teams via SDKs across languages/platforms.
3. **Exposure logged**: When the treatment actually renders, the app logs an exposure event. 📄 From the source, the bought system delivers hourly exposure logs of which entities were exposed to which experiments.
4. **Action events logged**: As the user clicks, schedules tours, etc., those user action events are produced into Zillow’s event pipelines. 📄 From the source, Zillow processes >2B events/day through Streamz + governance.
5. **Ingestion + validation**: Streamz provisions the Kafka topic + Flink job + lake table, with schema validation (Avro + schema registry) and contracts/anomaly detection.
6. **Batch analysis runs**: On a schedule (daily in the post’s descriptions), ZEXPy reads exposure + action tables, computes daily/aggregated metrics, runs statistical tests, and checkpoints intermediate outputs by trial/platform/segment.
7. **Results published**: ZEXPy publishes results and job status back to FastAB; AB Testing Hub renders scorecards and health alerts (e.g., SRM).
8. **Decisions recorded**: When the experiment ends, owners store the decision (summary, decision metrics, linked report) in AB Testing Hub, enabling later discovery in Impact Dashboard.

### 4.2 Sequence diagram (one user, one day)

```mermaid
sequenceDiagram
  participant U as User
  participant A as App or site
  participant S as Assignment SDK
  participant K as Kafka and Streamz
  participant L as Data lake tables
  participant X as ZEXPy on ZACS
  participant F as FastAB
  participant H as AB Testing Hub

  U->>A: Open listing page
  A->>S: Get assignment for (trial, user_id)
  S-->>A: variant=treatment
  A->>A: Render treatment UI
  A->>K: Produce exposure event
  A->>K: Produce user action events
  K->>L: Validate schema + write tables
  X->>L: Read exposures + actions (daily)
  X->>X: Compute metrics + stats, checkpoint stages
  X->>F: Publish results + job status
  H->>F: Fetch scorecard + health (e.g., SRM)
  F-->>H: Results + alerts
```

## 5. Deep dive — internals

### 5.1 Assignment + exposure logging as a product integration problem

In simple terms: assignment has to be easy to integrate everywhere, and exposure logging must be consistent enough that analysis can trust it.

📄 From the source: Zillow explicitly chose a **buy** approach for assignment to optimize for speed and leverage a “trusted and tested-at-scale” solution. They wanted onboarding to happen in parallel and be driven by product engineering teams, with SDKs and docs across languages/platforms.

🧠 Engineering knowledge: for most companies, the key technical constraints are:

- **Determinism**: the same `(trial, unit)` should map to the same variant across devices and time (unless ramping).
- **Identity**: you must decide what key you randomize on (`user_id`, `guest_id`, `household_id`), and how it links across events.
- **Exposure semantics**: define what “exposed” means (feature rendered? user interacted?).

Example exposure record (illustrative schema):

```json
{
  "trial_id": "tour_cta_v1",
  "user_id": 101,
  "variant": "treatment",
  "platform": "ios",
  "exposure_ts": "2026-11-29T10:13:00Z"
}
```

📄 From the source: the bought solution delivers hourly exposure logs of which entities were exposed to which experiments. That implies ZEXPy’s “exposure interface” is built around ingesting and normalizing those logs (including platform identifiers so results can be debugged “by platform”).

### 5.2 Streamz: provisioning streaming pipelines with governance “built in”

In simple terms: Streamz is Zillow’s paved path for event ingestion: it helps teams create Kafka topics and real-time processors, while enforcing schemas, ownership, and observability.

📄 From the source: Streamz allows producers to create a new Kafka topic, companion data lake table, and Flink job, provisioned in Terraform. Every asset is linked to an owning team for cost attribution and alert routing. Producers associate Avro schemas to event IDs using schema registry tools, enabling validation as events are processed.

One way to think about what Streamz is automating (conceptual diagram):

```mermaid
flowchart TD
  P["Event producer\n(product/service)"] -->|"produce"| T["Kafka topic"]
  T --> J["Flink job\n(validate + transform"]
  J --> D["Data lake table\n(batch + ad hoc access)"]
  R["Schema registry (Avro)\n(event_id -> schema)"] --> J
  O["Ownership metadata\n(team, cost center)"] --- T
  O --- D
```

🧠 Engineering knowledge: the reason this matters for experimentation is that exposure and action events are only useful if they are:

- schema-validated (so joins don’t silently drop rows due to missing keys),
- discoverable (catalog),
- attributable (ownership for alerts and costs),
- processed in near-real time (for health monitoring and faster iteration).

### 5.3 Data quality + governance: Luminaire contracts and “dependency readiness”

In simple terms: Zillow uses contracts/anomaly detection to detect when a dataset is “unsafe” to consume, and to notify the right owners quickly.

📄 From the source: Zillow’s Data Quality and Governance platform works with Streamz to evaluate contracts and anomalies as events are produced/delivered. Zillow’s Luminaire contracts define tests over streaming and batch data, executed on a schedule, configured via a self-service UI, with alerts to producers and consumers. Contract results are visible in the UI and retrievable via API, including using them as “dependency readiness checks”.

Example readiness gate (illustrative pseudo-logic):

```text
if contract("exposure_events").status != PASS:
  block downstream experiment analysis for that trial/day
  page owning team + notify consumers
else:
  allow ZEXPy stage A to run
```

🧠 Engineering knowledge: “readiness checks” are especially important when you have many downstream jobs — they prevent garbage-in from turning into trusted dashboards, and they shorten MTTR by routing alerts to the owning team (which Streamz metadata enables).

### 5.4 ZACS: turning Spark cluster operations into an SDK/API product

In simple terms: ZACS tries to make “run Spark” feel like calling a service API, not hand-managing clusters.

📄 From the source: ZACS fronts large clusters with an SDK and API, uses YuniKorn to enforce per-team limits, provides an orchestration plugin so migration is a simple substitution, and enables interactive exploration via JupyterLab + SparkMagic.

Conceptual layers (what ZACS is shielding teams from):

```mermaid
flowchart TB
  subgraph UserLayer["What the data team sees"]
    Submit["Submit job via SDK/API\n(or orchestration plugin)"]
  end

  subgraph ControlPlane["ZACS control plane"]
    Q["Queue + admission control\n(per-team limits via YuniKorn)"]
    R["Runtime config\n(image, deps, Spark conf)"]
  end

  subgraph DataPlane["Spark on Kubernetes"]
    D["Driver pod"]
    E["Executor pods (many)"]
  end

  Submit --> Q --> R --> D
  D --> E
```

🧠 Engineering knowledge: by centralizing admission control and standardizing runtime environments, ZACS reduces “unknown unknowns” (cluster sizing, provisioning races, dependency drift) that otherwise dominate on-call time — aligning with the post’s claim that ZEXP spent ~half of on-call time on cluster ops pre-ZACS.

### 5.5 ZEXPy: a reproducible experiment analysis engine

In simple terms: ZEXPy is Zillow’s library for turning exposure + event tables into metrics, statistics, and experiment scorecards, with checkpointed stages so scientists can reproduce and debug results.

📄 From the source: ZEXPy is a Python and PySpark library maintained by ZEXP but open to contributions. It defines interfaces for data sources, daily and aggregated exposure and metrics, computes summary statistics and statistical tests, supports “global metrics” for arbitrary sources, and checkpoint interfaces saving intermediate data by trial/platform/segment.

One way to picture ZEXPy as a pipeline DAG (conceptual):

```mermaid
flowchart LR
  Ex["Daily exposures\n(from bought logs)"] --> J1["Join with identity + filters"]
  Ev["User action events\n(2B/day ecosystem)"] --> J1
  J1 --> M1["Daily per-unit metrics\n(per user/day)"]
  M1 --> Agg["Aggregate by variant\n(mean, var, n)"]
  Agg --> Stats["Stats tests + CIs\n(scorecard outputs)"]

  J1 -->|"checkpoint"| C1["Stage checkpoint A"]
  M1 -->|"checkpoint"| C2["Stage checkpoint B"]
  Agg -->|"checkpoint"| C3["Stage checkpoint C"]
```

🧠 Engineering knowledge: the interfaces matter because Zillow wants to onboard many exposure and metric sources across “brands and experiences”. If every new product pipeline required bespoke SQL, you’d recreate the old world (“weeks” of manual scorecards). A library that standardizes:

- exposure input shape,
- event-to-metric transforms,
- aggregation logic by experimental unit,
- statistical test selection,

lets teams move faster while preserving consistent definitions.

📄 From the source: ZEXPy also motivates data scientists to retire “lengthy SQL statements” in favor of reusable code. The key enabling property is that running analysis “locally” should mirror scheduled production runs (ZACS makes this feasible by providing a consistent Spark execution environment).

### 5.6 FastAB + AB Testing Hub: single source of truth + governance UX

In simple terms: FastAB stores the authoritative experiment metadata and analysis/job status, while AB Testing Hub is the human interface for configuring experiments, viewing results, tracking health, and recording decisions.

📄 From the source: AB Testing Hub is hosted in Data Portal for discovery. Zall can explore hypotheses, goal metrics, and configuration. Owners can see SRM alerts and inspect health “by platform”. Results update daily, and stakeholders can comment. When concluded, owners record a decision (summary, decision metrics, linked report), and Impact Dashboard enables browsing across completed/ongoing experiments by metric/platform/channel/segment/owner/team.

📄 From the source: FastAB is deployed as a ZGCP service and exposes APIs for AB Testing Hub, plus provides job config and status tracking by trial and analysis stage for ZEXPy orchestration. ZEXP can reprocess/backfill by trial, platform, segment, and day using job-status tools.

A minimal mental model for how the UI stays in sync (conceptual):

| Data | System of record | Consumed by |
|---|---|---|
| Experiment config (hypothesis, metrics, ownership) | FastAB | AB Testing Hub |
| Analysis run status (stage, success/failure) | FastAB | Hub job status + ZEXP ops |
| Metric results + tests | FastAB | Scorecards + Impact Dashboard |
| Data quality status | Data Portal / contracts | Owners + downstream readiness gates |

🧠 Engineering knowledge: centralizing config + results + decisions makes “meta-analysis” possible later, because you can query a coherent historical corpus instead of scraping PDFs and ad-hoc dashboards.

## 6. Scaling & performance math

📄 From the source: Zillow processes **>2B events/day**. Let’s translate that into rough throughput to reason about pipeline pressure.

💭 Assumption / hypothetical:

- 2B events/day averaged uniformly (real traffic is bursty).
- Each event is ~500 bytes after serialization (varies widely).

Compute:

\[
2\text{B events/day} \approx \frac{2 \times 10^9}{86{,}400} \approx 23{,}148 \text{ events/sec (avg)}
\]

Bandwidth:

\[
23{,}148 \times 500 \text{ bytes} \approx 11.6 \text{ MB/s (avg)}
\]

This is only the “average”. Peaks can be several times higher (time-of-day effects, marketing campaigns, app releases). That’s why paved paths (Streamz + schemas + contracts + ownership) matter: they reduce the per-pipeline operational overhead so the organization can sustain many such streams.

📄 From the source: Spark compute was also a major scaling pain: **>13,000 jobs** and **>15% of cloud budget** going to clusters, plus ~50% on-call time spent on cluster ops. The bottleneck wasn’t just raw compute — it was *operational scalability*:

- provisioning capacity,
- tuning job resources,
- managing dependencies/runtime drift,
- isolating teams from noisy neighbors,
- observing failures and re-running subsets safely.

📄 From the source: ZACS addresses this by fronting clusters with an SDK/API and enforcing per-team limits via YuniKorn.

10x / 100x thought experiment (what breaks first):

- **At 10x experiment volume**: the dominant risk is data quality and pipeline correctness — you will multiply the number of joins/metrics and therefore the number of ways schema drift or missing keys can silently skew results. Contracts + anomaly detection become more valuable.
- **At 100x experiment volume**: central UX and governance must be heavily automated (standard metrics, templated scorecards), and compute must support many parallel trials/platforms/segments. ZEXPy’s checkpointed decomposition is the mechanism that makes partial reprocessing feasible instead of recomputing everything.

## 7. Design decisions & alternatives

📄 From the source: ZEXP chose **hybrid build & buy**: buy assignment to move fast, build analysis + governance tailored to Zillow’s needs, and rely on internal infra (ZGCP, ZACS, Streamz).

Comparison table (options for an experimentation platform):

| Choice | Pros | Cons | When it fits |
|---|---|---|---|
| Buy end-to-end platform | Fast to start, fewer components | Often local-metric-only, limited extensibility, harder to integrate deep data/governance | Small org, simple metric needs |
| Build end-to-end in-house | Maximum flexibility, tight integration | Slow, high maintenance burden, hard to scale across many teams | Large org with strong infra teams |
| **Hybrid: buy assignment + build analysis + UI** (Zillow) | Fast integration via SDKs, custom metric pipeline, can leverage internal infra + governance | Integration complexity remains (identity/logging), you still own analysis quality + UI | Large org with strong data/compute platforms |

Why Zillow’s choice is plausible (grounded in the post):

- 📄 From the source: assignment needed speed and proven scale → buy.
- 📄 From the source: analysis needed flexibility across brands + arbitrary joins + custom segments → build a library.
- 📄 From the source: trust needed observability, checkpoints, and intermediate inspectability → build a debuggable pipeline.
- 📄 From the source: transparency required a central hub and a single source of truth API → build FastAB + AB Testing Hub.

## 8. Failure scenarios & operations

Failure modes implied by the architecture, and how Zillow’s described tooling helps:

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Exposure events stop flowing for a platform | 📄 From the source: anomaly detection + contracts, plus SRM/health views by platform | Misleading experiment results, SRM alerts, missing data | Reprocess/backfill once fixed; selectively rerun platform slice | Contracts on volume + non-null keys, ownership-based alerting |
| Schema change breaks joins (e.g., `user_id` missing) | 📄 From the source: schema registry + validation (Avro) | Data silently drops, biased metrics | Roll back schema or update consumers; rerun checkpoints | Schema validation at ingestion + contract rules |
| Spark job failures / capacity contention | 📄 From the source: ZACS job status/logs in Data Portal; per-team limits via YuniKorn | Delayed results, missed daily updates | Retry with corrected resources; partial rerun by stage/platform | Quotas + standardized submission, autoscaling, better defaults |
| Late-arriving events cause metric instability | 📄 From the source: automatic backfill + selective reprocessing | Metrics change after publication | Backfill prior days; publish updated scorecards with versioning | Define lateness windows; use watermarking in streaming (general) |
| Bad randomization or filtering causes SRM | 📄 From the source: SRM alerts in Hub | Invalid statistical inference | Pause experiment; debug assignment/exposure logic; rerun | Standard SDK integration, monitoring SRM early |
| Incorrect metric definition (logic bug) | Debug via 📄 From the source: intermediate checkpoints inspectable by trial/platform/segment | Wrong decisions | Fix code; rerun only impacted slices/days | Code review + shared library patterns; regression tests over known experiments |

Operationally, Zillow’s story is that central platforms (ZGCP, ZACS, Data Portal) give teams visibility and self-service controls so the experimentation team isn’t a bottleneck for every failure.

## 9. Critical evaluation

Strengths (supported by the post’s claims):

- 📄 From the source: **Platform leverage**: by investing in shared compute + data governance (ZACS, Streamz, Data Portal), ZEXP can build higher-level experimentation features faster.
- 📄 From the source: **Reproducibility**: checkpointed stages and intermediate outputs are exactly what you need when results must be trusted and debuggable.
- 📄 From the source: **Org-scale transparency**: central UI + decision logging reduces repeated experiments and enables cross-team learning and meta-analysis.

Potential weaknesses / hidden assumptions:

- 🧠 Engineering knowledge: The system’s correctness depends on consistent identity and event semantics across many producers. “Within a day” provisioning is great, but correctness also requires disciplined instrumentation and contract writing.
- 🧠 Engineering knowledge: SRM is a good canary, but it doesn’t detect all biases (e.g., differential logging by variant). You still need invariant checks and guardrails per metric.
- 🧠 Engineering knowledge: A Python/PySpark library can become a bottleneck if extension points are not carefully versioned and governed; “inner source” helps, but requires strong maintainership and compatibility guarantees.

Improvements that naturally follow:

- 💭 Assumption / hypothetical: Add automated invariant suites per trial (e.g., exposure rate, event completeness), tied into FastAB job gating.
- 💭 Assumption / hypothetical: Version metric definitions (semantic versioning) and pin experiments to versions so historical comparisons are stable.

## 10. Interview angle (Staff / Principal)

How to present this design in an interview:

- Start with the business pain: fragmented tooling meant “weeks” to get results and inconsistent measurement across products.
- Describe experimentation as a data platform: assignment/exposure logging + event ingestion + batch compute + trustworthy governance.
- Emphasize “trust by design”: schema validation + contracts + checkpointed analysis + health signals like SRM.
- Close with org-scale learning: a single source of truth (FastAB) + decision capture enables meta-analysis and reduces repeated work.

Follow-up questions (with model answers):

1. **How do you choose the experimental unit and handle identity?**
   - 🧠 Engineering knowledge: pick the unit based on interference risk (e.g., user vs household). Ensure exposure and action events carry the same join key, and maintain identity mapping for cross-device users. Add contracts to enforce non-null keys and stable distributions.

2. **How would you detect and debug a sudden SRM alert?**
   - 📄 From the source: AB Testing Hub surfaces SRM and health by platform. Then: compare assignment counts vs exposure counts, segment by platform/app version, and check contract/anomaly signals for ingestion drops. Use checkpoints to re-run only affected slices after fixing instrumentation.

3. **Why checkpoint by trial/platform/segment instead of only by day?**
   - 📄 From the source: ZEXPy supports selective reprocessing of a single platform/segment. This reduces compute cost and speeds debugging because you can isolate and re-run the minimal slice that failed.

4. **What’s the main scaling bottleneck at 10x experiment volume?**
   - 📄 From the source + 🧠 Engineering knowledge: correctness and operability, not just compute. More experiments means more metrics and joins; contracts, schema validation, and ownership-based alerting become the gating factor for trust.

5. **How would you design “metric democratization” without breaking trust?**
   - 📄 From the source: Zillow wants more self-service metric definition/computation. A safe approach is a tiered system: certified metrics with strict contracts and reviews, plus sandbox metrics that are clearly labeled. Require metadata, tests, and versioning before promoting to certified.

Common mistakes to avoid:

- Treating assignment as exposure (or ignoring exposure logging entirely).
- Relying only on end dashboards for debugging instead of storing inspectable intermediate datasets.
- Building a UI without a true system of record (you end up with config drift and “tribal knowledge”).

## 11. Key insights & reusable patterns

- **Experimentation is a data platform**: the core work is building reliable pipelines from exposure + events to metrics + decisions.
- **Trust needs multiple layers**: schema validation, contracts/anomalies, and analysis checkpointing each catch different classes of failure.
- **Make partial reprocessing a first-class feature**: it turns “recompute the world” into “rerun one platform/day/segment”.
- **Centralize decisions, not just results**: capturing outcomes enables discovery, prevents repeat work, and unlocks meta-analysis.

## 12. Common misconceptions

- **Misconception**: “If I have assignment, I don’t need exposure.”
  - Reality: you need exposure to know who actually received the treatment and to diagnose logging/rendering failures.

- **Misconception**: “Scaling experiments is mostly about faster statistical tests.”
  - Reality: the hardest scaling problems are operational — data quality, identity consistency, and making pipelines reproducible and debuggable.

- **Misconception**: “A dashboard equals governance.”
  - Reality: governance needs a system of record (FastAB), decision capture, and auditability — not just charts.

## 13. Revision cheat sheet

| Topic | Remember |
|---|---|
| Core pipeline | assignment → exposure logs → action events → metric computation → stats tests → decision |
| Trust levers | schema registry (Avro) + contracts (Luminaire) + checkpoints (ZEXPy) + SRM alerts |
| Compute layer | ZACS = Spark submitted via SDK/API with per-team limits (YuniKorn) |
| Data layer | Streamz = Kafka + Flink + lake table provisioned with ownership + observability |
| UX layer | AB Testing Hub + Impact Dashboard powered by FastAB (single source of truth) |

## 14. Self-test questions

1. Why is exposure logging necessary if assignment is deterministic?
2. What kinds of failures does SRM detect, and what doesn’t it detect?
3. How do data contracts change the producer/consumer responsibility model?
4. Why do checkpointed stages reduce both cost and MTTR?
5. How does a shared Spark platform like ZACS reduce on-call time?
6. What are the risks of democratizing metric definitions, and how do you mitigate them?

<details><summary>Answer</summary>
Exposure tells you who actually experienced the treatment. Deterministic assignment can still be correct while logging/rendering is broken or the feature never ships to a subset of clients.
</details>

<details><summary>Answer</summary>
SRM flags mismatched group sizes (often due to assignment/exposure/instrumentation errors). It doesn’t catch all biases, such as variant-dependent logging loss or measurement differences that preserve group sizes.
</details>

<details><summary>Answer</summary>
Contracts make expectations explicit and monitored. Producers own schema + basic invariants, consumers can gate downstream jobs on contract pass/fail and get routed alerts via ownership metadata.
</details>

<details><summary>Answer</summary>
Checkpoints let you re-run only the failing slice (platform/segment/day) and inspect intermediate datasets to find where logic/data diverged. That reduces compute and speeds debugging.
</details>

<details><summary>Answer</summary>
ZACS hides cluster provisioning and standardizes submission. Per-team limits prevent noisy neighbors, and centralized job status/logs make failures observable and recoverable without ad-hoc cluster heroics.
</details>

<details><summary>Answer</summary>
Risks include metric logic drift and unreviewed joins causing biased results. Mitigate with tiered certification, versioning, required tests/contracts, and reproducible pipelines.
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Title | Data infra behind 3x growth in experiment volume | Title + TL;DR |
| Intro: ZEXP formed mid-2020 | New team to accelerate innovation | 📰 Introduction + §2 |
| 200M monthly unique users | Zillow scale context | 📰 Introduction |
| ZEXP mission statement | Accelerate transition with experimentation culture/platform | 📰 Introduction + Keywords (`ZEXP`) |
| First 2 years: 3x experiments | Platform enabled 3x experiment volume and savings | 📰 Introduction + TL;DR |
| Before ZEXP: ~dozen tools | Fragmented tool landscape | 📰 AB Testing before ZEXP + §2 |
| Assignment existed, analysis slow | PMs wait weeks for scorecards/metrics/stats/viz | 📰 AB Testing before ZEXP + §2 |
| Bought tools were local | Lack cross-LOB goals and impacts | 📰 AB Testing before ZEXP + §2 |
| Self-service didn’t scale | Infra/team capacity limited | 📰 AB Testing before ZEXP + §2 |
| Need paved paths | Experiments costly/unpredictable/untrustworthy | 📰 AB Testing before ZEXP + §2 |
| ZEXP vision: single system | Support A/B across brands/experiences | 📰 ZEXP Vision + §3 |
| Hybrid build & buy | Build analysis + buy assignment | 📰 ZEXP Vision + §7 |
| Build ZEXPy + pipeline | Common library for automated/manual analysis | 📰 ZEXP Vision + §5.5 |
| Build AB Testing Hub | Self-service control + visualization + governance | 📰 ZEXP Vision + §5.6 |
| FastAB single source of truth | API for publishing/retrieving experiment data | 📰 ZEXP Vision + §5.6 |
| Figure 1 | High-level ZEXP architecture | §3 Mermaid architecture diagram |
| Buy assignment for speed | Trusted at scale, SDKs across platforms | 📰 In solving for assignment + §5.1 |
| Hourly exposure logs | Managed service delivers hourly exposure logs | 📰 In solving for assignment + §4/§5 |
| Infra: 4000 applications | Zillow scale and legacy app context | 📰 Distributed Compute |
| Kubernetes backbone | Adopt K8s for managed compute and velocity | 📰 Distributed Compute + Keywords (`ZGCP`) |
| ZGCP described | Platform to create/manage K8s clusters | 📰 Distributed Compute + §5.4 context |
| ZGCP features | CI/CD, observability, secrets, autoscaling, cost attribution | 📰 Distributed Compute + Keywords (`ZGCP`) |
| Archetypes | Launch services in minutes | 📰 Distributed Compute + Keywords (`Archetypes`) |
| Figure 2 | ZGCP enables reliable apps in hours | §3 + discussion in §5.4 |
| Spark costs unsustainable | >15% cloud budget, >13k jobs | 📰 Distributed Compute + §6 |
| On-call burden | ZEXP on-call ~half time on clusters | 📰 Distributed Compute + §5.4 |
| ZACS delivered | Fronts clusters with SDK/API | 📰 Distributed Compute + §5.4 |
| YuniKorn scheduler | Per-team limits for capacity/cost | 📰 Distributed Compute + §5.4 + Keywords |
| Orchestration plugin | Swap spark-submit plugin to migrate | 📰 Distributed Compute + Keywords |
| JupyterLab + SparkMagic | Interactive exploration connected to ZACS | 📰 Distributed Compute + Keywords |
| Figure 3 | ZACS enables distributed apps efficiently | §5.4 diagram + §6 |
| New bottleneck: streaming | Need trivial reliable event logging | 📰 Distributed Compute closing + §3/§5.2 |
| 2B events/day | Scale of customer activity | 📰 Distributed Data + §6 |
| Need trustworthy ingestion | Ingest/validate/process/store each event | 📰 Distributed Data + §5.2/§5.3 |
| Goal: cataloged pipelines | Observable/testable/scalable/schema-validated pipelines | 📰 Distributed Data + §5.2 |
| Data contracts + anomaly detection | Alert on unexpected events | 📰 Distributed Data + §5.3 |
| Streamz described | Create Kafka topic + table + Flink job | 📰 Distributed Data + §5.2 |
| Terraform provisioning | Assets provisioned via Terraform | 📰 Distributed Data + Keywords |
| Ownership links | Attribute costs + alerts downstream | 📰 Distributed Data + §5.2 |
| Schema registry + Avro | Validate events by schema | 📰 Distributed Data + §5.2 |
| Within a day | Set up topics + start processing quickly | 📰 Distributed Data |
| Figure 4 | Streaming & governance + Data Portal | §5.2 diagram + §5.3 |
| Data Portal described | Control center for schema/catalog/contracts/metrics/ZACS status | 📰 Distributed Data + Keywords |
| Luminaire contracts described | Scheduled tests over streaming/batch + UI/API | 📰 Distributed Data + §5.3 |
| Contracts as readiness checks | Use results as dependency gates | 📰 Distributed Data + §5.3 |
| Certified data products | Contracts required for certification | 📰 Distributed Data + §5.3 |
| ZGCP enables FastAB | Build scalable single source of truth service | 📰 Distributed Data closing + §5.6 |
| ZACS enables batch apps | Maintainable distributed data apps | 📰 Distributed Compute closing + §5.4 |
| ZEXP today overview | Use platforms to build next-gen framework | 📰 ZEXP Today + §3 |
| Figure 5 | ZEXP analysis powered by ZEXPy + FastAB, Hub in Data Portal | §3 architecture + §5.6 |
| ZEXPy goals | Flexibility, trustworthy, batteries included | 📰 ZEXPy + §5.5 |
| ZEXPy interfaces | Data sources, exposure/metrics, stats tests | 📰 ZEXPy + §5.5 |
| Global metrics | Custom aggregation + experimental unit context | 📰 ZEXPy + §5.5 |
| Checkpoint interfaces | Save/load intermediate by trial/platform/segment | 📰 ZEXPy + §5.5 + prerequisites |
| ZACS enables reproducibility | Easy local vs scheduled runs | 📰 ZEXPy + §5.5 |
| Reduced effort/cost, higher reliability | ZEXPy lowered costs, increased observability | 📰 ZEXPy + §6 + evaluation |
| Hub in Data Portal | Self-service tool hosted in portal | 📰 AB Testing Hub + §5.6 |
| Explore hypothesis/metrics/config | Zall can view any experiment | 📰 AB Testing Hub + §5.6 |
| SRM alerts | Owners see critical SRM alerts | 📰 AB Testing Hub + prerequisites |
| Daily updated results + comments | Stakeholders view and comment | 📰 AB Testing Hub + §5.6 |
| Decisions recorded | Concluded experiments archived with decision | 📰 AB Testing Hub + §4 |
| Impact Dashboard | Browse results by many dimensions | 📰 AB Testing Hub + §5.6 |
| Figure 6 | Hub scorecard UI | Covered conceptually in §5.6 |
| Figure 7 | Impact Dashboard | Covered in §5.6 + Keywords |
| FastAB powers Hub | APIs for Hub capabilities | 📰 FastAB + §5.6 |
| Job config/status tracking | Tracks by trial and stage for orchestration | 📰 FastAB + §5.6 |
| Reprocess/backfill subsets | Rerun trial/platform/segment/day | 📰 FastAB + §5.6 + prerequisites |
| Figure 8 | Job status UI | Covered conceptually in §5.6 |
| Future work: culture | Optimize coordination and ways of working | 📰 Future work |
| Future work: trial duration | Long customer lifecycle affects metrics | 📰 Future work + interview angle |
| Future work: inner source | Encourage cross-team contributions | 📰 Future work + Keywords |
| Future work: metrics | Democratize metric definition/computation | 📰 Future work + interview angle |
| Future work: meta-analysis | Use centralized results for research/debugging | 📰 Future work + Keywords |
| Acknowledgements | Thanks partner teams and reviewers | 📰 Acknowledgements (mentioned) |

## References

- Zillow Front Porch engineering blog: “The Data Infra Behind Zillow's 3x Growth in Experiment Volume” (cached locally for this note)
