# The Culture of Cost Optimization — Reducing Kubernetes cost by $300,000 — Explained
> **Source:** [The Culture of Cost Optimization — Reducing Kubernetes cost by $300,000](https://engineering.razorpay.com/the-culture-of-cost-optimization-reducing-kubernetes-cost-by-300-000-32611cdd19d9) · Razorpay Engineering · Nov 17, 2023
> **Concept:** 08-cloud-kubernetes-and-cost
> **Related sources used:** none
> **Access notes:** Full text obtained via **browser copy** of the original post and cached locally at `sources/cache/razorpay-kubernetes-cost-300k.md` (direct fetching returns Cloudflare **403**). The cached copy did **not** include the post’s images/screenshots, so diagrams below are **recreated from the article’s text**. The post says this is **part 3** of a series and references part 1 and part 2, but those parts were not present in the local cache, so this note covers **only part 3**.
> **Reading time:** ~55 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: This post is **part 3** of a planned series on **cost optimization**. The authors are **Kanishk Soni, Simon Rajan and Soji Antony**. They mention part 2 was about **Graviton adoption** for better performance at lower compute cost, and point readers to part 1 and part 2.

📄 From the source: Razorpay is moving from a **monolith** to a **microservices architecture**, and now runs **thousands of microservices across multiple Kubernetes clusters**. They found **EC2 compute spend** is the major cost contributor inside those Kubernetes clusters.

📄 From the source: They saw overprovisioning by looking at “request and usage metrics” in **Grafana**. They define **overprovisioning** as provisioning more resources than the application actually uses. Their thesis: fine-tuning **CPU/memory requests** reduces waste and optimizes consumption.

📄 From the source: They organize the story into three parts:
- **The Manual Way**
- **Searching for an Automation**
- **In-house tool Orchestrator for optimal CPU/Memory Requests**

### The Manual Way

📄 From the source: The blockers were:
- they operate **1000s of microservices** across multiple clusters,
- owners of microservices weren’t clear,
- they needed to map CPU/memory “efficiency” trends and communicate them widely.

📄 From the source: They broke remediation into three components:
- **Visualization**: dashboards that drill down CPU/memory efficiency at **namespace**, **deployment**, and **container** level to show whether a microservice is overprovisioned (and by how much).
- **Ownership mapping**: a consolidated list of namespaces/services mapped to owner teams and managers who can decide on optimization.
- **Utilization tracking**: a **cron** that tracks overprovisioned services and outputs usage data to an **Excel sheet** for owners to review and act on.

📄 From the source: They quote “Just Because You Can’t See It Doesn’t Mean It’s Not There.” (attributed to **Myron Golden**) to emphasize visibility.

📄 From the source: This manual process took **about a month** to get the first optimizations live. After multiple follow-ups and calls, they achieved gains of about **$250,000 annually**, but found it tedious and too manual. They decided the ideal baseline is **usage + 30% buffer**, with exceptions, and looked for automation.

### Searching for an Automation

📄 From the source: They tried a third-party product that claims to cut infra cost and improve app performance via “Autonomous Continuous Workload Optimization” with **0 code changes**. It installs an agent as a **DaemonSet** on nodes and works in three phases: learning → optimizing → cost saving (reducing CPU/memory/**HPA** requests at deployment level).

📄 From the source: They dropped the POC because the SaaS access/permission model was intrusive and results in staging weren’t attractive. They say a primary reason for poor results was that many compute-heavy workloads weren’t applicable due to “language barriers” (examples: **Java, PHP, native code**). The on-premise option also lacked SaaS features.

📄 From the source: They evaluated open source:
- **VPA (Vertical Pod Autoscaler)**: helped inspire the architecture (**recommender, updater, webhook**) but didn’t satisfy their needs.
- **Goldilocks**: a UI on VPA in recommendation mode; recommendations only, manual apply.

📄 From the source: They concluded VPA didn’t fit because it optimizes at **pod level** (not deployment level), applying changes needs pod restarts (risking downtime if done at peak), it lacked control over eviction timing, and it missed features they needed (buffer, exclusions, API support, cooldown). “Most importantly”, VPA could not be used with **HPA**, which they use extensively.

### In-house tool: Orchestrator

📄 From the source: They built an in-house Python tool called **Orchestrator** with three main components: **recommender**, **updater**, and **mutating webhook**, plus a UI.

📄 From the source: **Recommender** computes deployment/pod/container-level CPU/memory recommendations using metrics + **recording rules** (precomputed time series). Functional requirements include:
- a lookback eligibility threshold of **14 days**,
- a default **30% buffer** on top of usage,
- four recommendation types: **Max, p99, p95, p90**,
- exclusions (exclude deployments),
- change management (reanalyze after changes),
- blue-green consistency across clusters,
- global per-service config.

📄 From the source: Recommender runs as a **cron every 5 minutes** per cluster, fetches data from recording rules, and writes to an **RDS database**, exposing recommendations as an API and Grafana metrics.

📄 From the source: **Updater** reads from the database, checks enabled + eligible services, compares with currently deployed values, and patches deployments if different. Requirements include:
- control over when changes deploy (default **12 midnight**) because patches cause **pod restarts**,
- change logs to logging infrastructure and **Slack notifications**,
- namespace exclusions as an extra control layer.

📄 From the source: **Mutating webhook** exists because CI/code can drift from optimized requests; later deployments (image/config updates) could revert optimized values. The webhook intercepts cluster changes and uses hashes:
- master hash (requests in code),
- recommender hash (recommended requests),
- incoming request hash (requests in the patch),
to decide whether to mutate requests back to optimized values.

📄 From the source: **UI** is tabular, searchable, shows available recommendations, and shows optimizations already applied.

📄 From the source: Results: manual + Orchestrator reduced Kubernetes expenditure by about **$300,000 annually**. They also note other drivers of overprovisioning beyond request sizing: **antiAffinities** and cases where they must keep a minimum number of nodes up regardless of usage.

📄 From the source: Limitations/future scope: orchestration is limited to Kubernetes; HPA must be configured with utilization percentages to rebalance on request changes; automation currently supports only **single-container** deployments; they want to extend to multi-container, and to optimize other kinds (CronJobs, DaemonSets, StatefulSets, etc.), and to open source the application.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Cost optimization | Ongoing effort to reduce infra spend without breaking reliability. |
| Kubernetes (k8s) | The platform running thousands of microservices; the target of rightsizing. |
| AWS | Cloud context used in the post (EC2 nodes). |
| EC2 compute spend | The main billed component the authors identify for Kubernetes clusters. |
| Monolith | The architecture they’re moving away from. |
| Microservices | The architecture driving scale and cost visibility problems. |
| Grafana | Where they inspected request vs usage metrics and built dashboards. |
| Metric | Time-series CPU/memory measurements used for efficiency and recommendations. |
| CPU / Memory | The two resources being optimized. |
| Resource request | The declared CPU/memory value compared against usage. |
| Resource usage | Actual consumption observed via metrics. |
| Overprovisioning | Defined as provisioning more resources than actual utilization. |
| Namespace | Dashboard drill-down dimension; also used for ownership mapping/exclusions. |
| Deployment | Optimization target; Updater patches deployments. |
| Container | Lowest drill-down level in dashboards and recommendations. |
| Pod | VPA optimizes at pod level, which didn’t fit their need. |
| Cron | Scheduling mechanism used in both manual tracking and Orchestrator components. |
| Excel sheet | Manual workflow artifact listing overprovisioned services for owners. |
| Ownership mapping | Mapping services/namespaces to accountable teams/managers. |
| DaemonSet | Pattern used by the third-party optimizer agent (one per node). |
| SaaS / on-premise | Hosting models compared in the third-party POC. |
| VPA | Vertical Pod Autoscaler evaluated; inspired recommender/updater/webhook. |
| HPA | Horizontal Pod Autoscaler used extensively; key incompatibility with VPA in their infra. |
| Goldilocks | UI on top of VPA recommendations; still manual apply. |
| Orchestrator | Razorpay’s in-house optimization tool (Python). |
| Recommender | Computes CPU/memory recommendations. |
| Recording rules | Precomputed series used as inputs for efficient queries. |
| Lookback period | Observation window; eligibility threshold is 14 days. |
| Buffer | Extra headroom; default 30%. |
| Percentiles (p90/p95/p99) | Recommendation types summarizing “near-peak” usage. |
| RDS database | Store for recommendation state and metadata. |
| Updater | Applies recommendations by patching deployments (nightly). |
| Mutating webhook | Prevents optimized requests from being reverted by later deploys. |
| Hash | Comparison mechanism (master/recommender/incoming) for webhook decisions. |
| Blue-green deployment | Deployment strategy referenced; needs consistent recs across clusters. |
| antiAffinity | Scheduling constraint noted as another contributor to overprovisioning. |

## TL;DR (5 bullets max)

- 📄 From the source: At Razorpay’s scale (thousands of microservices), Kubernetes cost optimization required **visibility + ownership + automation**.
- 📄 From the source: Manual tuning (dashboards + ownership mapping + Excel + follow-ups) took **~1 month** but delivered about **$250,000 annually** in gains and was too tedious.
- 📄 From the source: They built **Orchestrator** (Python): **recommender** (every 5 min) → **updater** (nightly, default midnight) → **mutating webhook** (prevents regressions) + UI.
- 📄 From the source: Recommendations are based on a **14-day** lookback threshold, a **30%** buffer, and a choice of **Max/p99/p95/p90**.
- 📄 From the source: Even with right-sized requests, other cost drivers remain (notably **antiAffinity** and fixed “nodes must stay up” requirements).

## 1. Prerequisites — concepts you need first

### Requests vs usage (why “request > usage” wastes money)

**What it is:** Requests are the CPU/memory values a workload declares; usage is what it actually consumes.

**Why it matters here:** 📄 The post’s core detection method is comparing request vs usage in Grafana.

**How it works (tiny example):** 💭 A deployment has 20 pods that each request 500m CPU but use 150m CPU most of the time. Total requested CPU is 10 cores, but used is ~3 cores. Lowering requests (safely) can pack more pods per node and reduce EC2 nodes.

### Percentiles (p90/p95/p99) as “choose your risk”

**What it is:** A percentile is a value below which a given percentage of samples fall.

**Why it matters here:** 📄 Recommender offers p90/p95/p99 and Max; the choice depends on service criticality.

**How it works (tiny example):** 💭 CPU samples over time: `[100, 120, 150, 180, 500]` (millicores). Max is 500. p90 is closer to typical peaks. You can then add a buffer.

### Buffer (explicit headroom)

**What it is:** Multiply a recommended usage statistic by \(1 + \text{buffer}\).

**Why it matters here:** 📄 Their “ideal scenario” is usage + 30% buffer; Orchestrator defaults buffer to 30%.

**How it works (tiny example):** 💭 If p95 memory usage is 1.0 GiB, with 30% buffer the request becomes 1.3 GiB. If you instead used a 0% buffer, you’d run closer to the observed p95 line and be more sensitive to unseen spikes; with a 50% buffer, you’d be safer but reclaim less cost. 📄 The post treats buffer as configurable “based on use case” and implements it as a per-service knob (with 30% as the default).

### Recording rules (fast repeated queries)

**What it is:** Precompute expensive metric queries into new time series.

**Why it matters here:** 📄 Recommender relies on recording rules to compute recommendations across thousands of services.

**How it works (tiny example):** 💭 Instead of repeatedly querying raw samples like “CPU usage per container for the last 14 days” (which can be slow and heavy), you record a derived series at a fixed cadence (e.g., “per-container CPU usage rate over 5 minutes”), and then compute percentiles over that recorded series. 🧠 Engineering knowledge: recording rules reduce the work Prometheus must do per query because the expensive part is computed once and stored, and downstream consumers (like Orchestrator’s recommender) can fetch simpler series quickly and consistently.

### Why request patches are operational changes

**What it is:** Changing Deployment resource requests usually triggers a rollout (pods restart).

**Why it matters here:** 📄 Updater defaults to midnight because patches can cause downtime if done at peak.

**How it works (tiny example):** 💭 Patch requests → new ReplicaSet → rolling restart. You want a controlled maintenance window and visibility.

### HPA and request changes (why “rebalance” is called out)

**What it is:** HPA scales replicas based on utilization; utilization is typically measured relative to requests.

**Why it matters here:** 📄 The post explicitly says HPA must be configured for utilization % to rebalance when requests change.

**How it works (tiny example):** 💭 If requests drop, the same absolute CPU usage becomes a higher % of request, which can trigger HPA scale-out unless targets are tuned.

### Mutating webhook (keeping optimizations from reverting)

**What it is:** A webhook can rewrite incoming Kubernetes API objects before they’re persisted.

**Why it matters here:** 📄 The post uses it so a deploy that changes an image doesn’t accidentally revert optimized request values.

**How it works (tiny example):** 💭 If a patch doesn’t intentionally change requests, the webhook overwrites request fields back to recommended values.

## 2. The problem

📄 From the source: Razorpay’s Kubernetes compute cost was dominated by **EC2 spend** and they observed overprovisioning via Grafana request vs usage metrics. Their scale and org structure made manual tuning hard: many microservices, unclear owners, and difficulty communicating efficiency trends.

📄 From the source: The manual process worked but was slow and high-touch (month-long first rollout, many follow-ups) despite large savings. They needed a sustainable, policy-like target (usage + 30% buffer) with exceptions, plus automation that is safe (timed rollouts, visibility, exclusions) and durable (no regression on redeploys).

## 3. The solution at a glance

📄 From the source: Orchestrator is an in-house tool with three components and a UI.

```mermaid
flowchart TD
  subgraph C["Kubernetes cluster"]
    PR["Prometheus recording rules"]
    GF["Grafana dashboards"]
    DEP["Deployments (services)"]
    MW["Mutating webhook"]
  end

  REC["Recommender cron<br/>(every 5 minutes)"] -->|"reads"| PR
  REC -->|"writes"| DB["RDS database"]
  UPD["Updater cron<br/>(nightly, default midnight)"] --> DB
  UPD -->|"patch requests"| DEP
  CI["CI/CD deployment patch"] --> MW
  MW -->|"mutate requests<br/>when needed"| DEP
  UI["Orchestrator UI"] -->|"Recommendation API"| DB
  GF --> PR
```

In one sentence: compute recommended CPU/memory requests from usage metrics (with lookback + buffer + percentile choices), apply them safely on a schedule, and enforce them at admission time so they don’t get undone.

## 4. How it works — step by step

### Running example: one deployment, two changes

💭 Assumption / hypothetical: `checkout-api` currently requests 2000m CPU and 4Gi memory. Over 14 days, recorded usage shows p95 CPU is 600m and p95 memory is 1.5Gi.

With a 30% buffer:
- CPU recommendation (p95): \(600m \times 1.3 = 780m\)
- Memory recommendation (p95): \(1.5Gi \times 1.3 = 1.95Gi\)

This illustrates the post’s logic: pick percentile, apply buffer, then patch requests.

### Numbered flow (matching the post)

1. 📄 Build dashboards (namespace → deployment → container) to spot overprovisioning.
2. 📄 Map each namespace/service to owners so someone can approve changes.
3. 📄 Recommender runs every 5 minutes, computes Max/p99/p95/p90 + buffer after eligibility (min 14 days), stores in RDS, and exposes API/Grafana metrics.
4. 📄 Updater runs nightly (default midnight), patches deployments where enabled + eligible and current requests differ; logs + Slack notify; respects namespace exclusions.
5. 📄 Mutating webhook intercepts deployment changes and uses hash comparisons to decide whether to preserve optimized requests (avoid regression) or allow intentional request edits.
6. 📄 UI provides searchable, tabular visibility into recommendations and applied optimizations.

```mermaid
sequenceDiagram
  participant Rec as Recommender
  participant DB as RDS
  participant Up as Updater
  participant API as Kubernetes API
  participant Web as Mutating webhook
  participant Dev as CI/CD

  Rec->>DB: Write recommendations
  Up->>DB: Fetch eligible services
  Up->>API: Patch Deployment requests (midnight window)
  Dev->>API: Patch Deployment (image/config)
  API->>Web: Admission review
  Web-->>API: Mutate or pass-through requests (hash decision)
```

## 5. Deep dive — internals

### 5.1 Manual pipeline: make waste visible and owned

In simple terms: before automation, they needed a repeatable way to find waste and route it to the right owner.

📄 From the source: They used dashboards + ownership mapping + cron-to-Excel.

```mermaid
flowchart LR
  G["Grafana dashboards<br/>(request vs usage)"] --> L["List: overprovisioned services"]
  L --> O["Ownership mapping<br/>(namespace/service -> owner)"]
  O --> X["Cron export -> Excel"]
  X --> A["Owners adjust requests"]
```

### 5.2 Third-party optimizer POC: why “0 code changes” wasn’t enough

In simple terms: the tool’s deployment model and workload fit didn’t work for them.

📄 From the source: It ran as a DaemonSet and followed learning → optimizing → cost saving phases.

```mermaid
flowchart TD
  DS["DaemonSet agent"] --> L["Learning"]
  L --> O["Optimizing"]
  O --> S["Cost saving<br/>(reduce CPU/memory/HPA requests)"]
```

📄 From the source: They dropped it due to intrusive permissions, poor staging results, and low applicability for compute-heavy language stacks (Java, PHP, native), plus on-prem feature gaps.

### 5.3 Open-source evaluation: VPA and Goldilocks

In simple terms: OSS gave them a blueprint, but they needed different control knobs and deployment-level behavior.

📄 From the source: VPA inspired recommender/updater/webhook; Goldilocks was recommendations-only.

| Requirement (from the post) | VPA / Goldilocks (as described) | Orchestrator (their answer) |
|---|---|---|
| Deployment-level optimization | No (pod-level) | Yes (patch deployments) |
| Safe rollout timing control | Insufficient (restarts/eviction control issues) | Yes (nightly, default midnight) |
| Buffer and exclusions | Missing | Implemented (30% default, exclusions) |
| API / UI | Missing or limited | Recommendation API + UI |
| Cooldown / change management | Missing | Implemented (reanalyze after change) |
| HPA fit | Not usable with HPA (per post) | Designed around their HPA-heavy setup (with explicit HPA rebalance note) |

### 5.4 Recommender: turning usage into safe recommendations

In simple terms: compute multiple “risk profiles” (Max/p99/p95/p90) over a lookback window, add buffer, and publish the results.

📄 From the source: 14-day eligibility threshold, 30% default buffer, and recommendation choice by service criticality.

```mermaid
flowchart TD
  U["Usage metrics"] --> RR["Recording rules"]
  RR --> R["Recommender cron<br/>(every 5 min)"]
  R --> C["Compute Max/p99/p95/p90 + buffer"]
  C --> DB["RDS"]
  DB --> A["API + Grafana metrics"]
```

Worked micro-example (buffer math):
- 💭 p99 CPU = 500m → with 30% buffer: 650m
- 💭 max CPU = 800m → with 30% buffer: 1040m

This shows why “recommendation choice” is a cost/risk knob.

### 5.5 Updater: apply changes safely and visibly

In simple terms: only patch when eligible + enabled, do it at a safe time, and leave an audit trail (logs + Slack).

📄 From the source: nightly cron, default midnight, Slack notifications, namespace exclusion.

```mermaid
flowchart LR
  DB["RDS recommendations"] --> Up["Updater (nightly)"]
  Up --> F["Filter: enabled + eligible + not excluded"]
  F --> P["Patch Deployment if differs"]
  P --> N["Log + Slack notify"]
```

### 5.6 Mutating webhook: make optimization “sticky” across deploys

In simple terms: if a deploy didn’t intentionally change requests, the webhook restores the optimized requests so they aren’t reverted.

📄 From the source: They use master/recommender/incoming request hashes to decide mutation.

```mermaid
flowchart TD
  In["Incoming deployment patch"] --> HIn["Incoming request hash"]
  Code["Requests in code"] --> HM["Master hash"]
  Rec["Recommended requests"] --> HR["Recommender hash"]
  HIn --> D["Decision"]
  HM --> D
  D -->|"incoming == master"| Mut["Mutate to recommended"]
  D -->|"incoming != master"| Pass["Allow request change"]
```

Decision table (aligned to the post’s intent):

| Scenario | Incoming vs master | Action |
|---|---|---|
| Image/config change only | same | mutate requests to recommended |
| Engineer intentionally edited requests in code | different | deploy the new requests |

### 5.7 UI: make recommendations discoverable

In simple terms: adoption improves when owners can search for their service and see “what would change” and “what changed”.

📄 From the source: UI is tabular with search, shows all recommendation types and applied optimizations.

| UI row field | Why it matters |
|---|---|
| Current requests | Baseline to compare against |
| Max/p99/p95/p90 recommendations | Choice by criticality |
| Buffer + lookback | Explainability |
| Last applied | Change tracking |

### 5.8 Limits and future scope

In simple terms: Orchestrator solves “deployment request drift” for single-container deployments, but other workload types and scheduling constraints still drive cost.

📄 From the source: They call out antiAffinity and fixed node baselines as other overprovisioning drivers, and list CronJobs/DaemonSets/StatefulSets as future scope.

| Constraint / limitation (from the post) | What it blocks | Direction (from the post) |
|---|---|---|
| Single-container only | Misses common multi-container patterns | Extend to multi-container |
| Deployment-only optimization | Other controllers still wasteful | Add CronJobs/DaemonSets/StatefulSets, etc. |
| HPA interaction | Scaling may shift after request changes | Configure HPA utilization % to rebalance |
| antiAffinity / fixed nodes | Node count may not shrink even after rightsizing | Treat as separate optimization target |
| Kubernetes-only scope | Doesn’t reduce non-Kubernetes costs | Acknowledge scope boundary |

## 6. Scaling & performance math

📄 From the source: Reported annual outcomes are ~$250k (manual) and ~$300k (manual + Orchestrator).

Everything below is 💭 assumption / hypothetical math to connect request tuning to annual dollars (not Razorpay’s internal numbers).

💭 If eliminating one always-on EC2 node saves \(\$0.25/hr \times 24 \times 365 \approx \$2{,}190/yr\), then eliminating ~100 nodes across many clusters would be on the order of \(\$219k/yr\). This shows why “thousands of services across multiple clusters” can plausibly produce six-figure wins from rightsizing.

At 10× scale (🧠 engineering knowledge), manual workflows break. That matches the post’s shift from Excel/follow-ups to an automated loop with a webhook to prevent regressions.

## 7. Design decisions & alternatives

| Approach | Pros | Cons (in this post’s context) | When to choose |
|---|---|---|---|
| Manual dashboards + Excel | Fast start; builds awareness | Tedious at scale; needs constant follow-ups | Small fleets, bootstrap stage |
| Third-party optimizer agent | Minimal code changes | Intrusive access; poor staging results; workload fit issues | If access model and workload fit are acceptable |
| VPA / Goldilocks | OSS; strong baseline tooling | Missing knobs; pod-level; HPA fit issue; timing control gaps | When VPA fits your rollout and autoscaling constraints |
| In-house Orchestrator | Tailored to constraints; durable via webhook | Build/maintenance burden | When scale/requirements demand custom control |

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Too-aggressive recommendation | OOMKills, latency/errors | Incident | Roll back, pick more conservative recommendation | Buffer, percentile choice by criticality, staged rollout |
| Updater at wrong time | Peak-hour restarts | Downtime risk | Pause updater | Default midnight window, configurable schedule |
| Missing ownership | No action on recommendations | Savings stall | Escalate ownership mapping | Maintain namespace/service owner registry |
| Webhook mis-mutates | Unexpected requests in prod | Trust loss | Disable for service/namespace | Robust tests + logging + audit trails |
| antiAffinity dominates | Node count doesn’t drop | Limited savings | Adjust scheduling policy | Separate antiAffinity optimization workstream |

📄 From the source: Their operational requirements explicitly include a safe update window (midnight), logging + Slack notifications, namespace exclusions, and not breaking CI/CD flow.

## 9. Critical evaluation

Strengths (📄 grounded in the post):
- closes the loop: recommend → apply → prevent regression,
- makes the policy explicit (lookback, buffer, percentiles),
- bakes in operations (timing, logs, Slack, exclusions),
- supports adoption via UI and Grafana exposure.

Risks and gaps:
- 🧠 If node scale-down is blocked (e.g., by constraints like antiAffinity), request tuning may not fully translate into EC2 savings.
- 🧠 Hash logic must align with engineering workflows or it will fight legitimate request edits.
- 🧠 A fixed 14-day lookback may lag fast-changing workloads (trade-off: safety vs responsiveness).

## 10. Interview angle (Staff / Principal)

How to present it:
- Start with the pain: thousands of services, unclear ownership, manual tuning doesn’t scale.
- Present the control loop and the safety controls (14 days, 30% buffer, midnight window, logs/Slack, exclusions, webhook).
- Call out non-obvious drift prevention: the webhook is what makes savings persist.

Follow-up questions (with answers):

1) Why is ownership mapping critical?  
<details><summary>Answer</summary>
Because someone must approve risk-bearing request changes. The post lists unclear ownership as a primary blocker and explicitly adds ownership mapping as remediation.
</details>

2) Why offer multiple recommendation types (Max/p99/p95/p90)?  
<details><summary>Answer</summary>
Different services have different risk tolerance. The post says recommendations can be chosen based on service criticality and nature.
</details>

3) Why patch at midnight?  
<details><summary>Answer</summary>
Because patches trigger pod restarts and can cause downtime if done at peak. The post sets midnight as the default safe window.
</details>

4) Why a mutating webhook instead of “just update code”?  
<details><summary>Answer</summary>
Because normal deployments (image/config) can revert optimized request values. The post explicitly cites CI/code vs optimized request syncing as the motivation.
</details>

5) What else can drive overprovisioning besides requests?  
<details><summary>Answer</summary>
The post mentions antiAffinities and use cases where a fixed number of nodes must stay up regardless of usage.
</details>

Common mistakes:
- doing one-off tuning without a system to prevent regression,
- automating request changes without a safe rollout window and change visibility,
- ignoring autoscaling side effects (HPA rebalance note in the post).

## 11. Key insights & reusable patterns

- 📄 Visibility + ownership turns “waste” into “action”.
- 📄 Automation must include safety and auditability, not just math.
- 📄 Regression prevention (webhook) is essential at scale.
- 🧠 Reusable pattern: **recommender → actuator → admission guardrail → UI**.

## 12. Common misconceptions

- “VPA recommendations are enough.”  
  📄 In this post’s context they were missing key knobs (buffer, exclusions, timing, API, cooldown) and didn’t fit with HPA.

- “Right-sizing requests always reduces node cost.”  
  📄 The authors mention antiAffinity and fixed node requirements that can keep nodes up regardless of request tuning.

- “Automation means no human process.”  
  📄 The post still relies on ownership mapping and visibility.

## 13. Revision cheat sheet

- 📄 Manual wins: dashboards + owner mapping + cron-to-Excel → ~$250k/yr, but too tedious.
- 📄 Target policy: usage + 30% buffer (exceptions allowed).
- 📄 Orchestrator:
  - Recommender: 14-day eligibility, Max/p99/p95/p90 + 30% buffer, every 5 min, stores to RDS, exposes API/Grafana.
  - Updater: nightly (default midnight), patches deployments, logs + Slack, namespace exclusions.
  - Mutating webhook: hash-based decisions to prevent reverts on redeploy.
  - UI: searchable table with recommendation and applied-history visibility.
- 📄 Reported outcome: ~$300k/yr savings (manual + automation).

## 14. Self-test questions

1) 📄 What metrics did Razorpay use to detect overprovisioning?  
<details><summary>Answer</summary>
Request and usage metrics observed in Grafana.
</details>

2) 📄 Name the three blockers to manual optimization.  
<details><summary>Answer</summary>
Thousands of microservices across clusters, unclear owners, and difficulty mapping/presenting CPU/memory efficiency trends widely.
</details>

3) 📄 What are the recommender’s default buffer and eligibility threshold?  
<details><summary>Answer</summary>
30% buffer and a 14-day minimum lookback threshold.
</details>

4) 📄 Why does updater run at midnight by default?  
<details><summary>Answer</summary>
Because request patches trigger pod restarts and must be done at a safe time to avoid downtime.
</details>

5) 📄 What problem does the mutating webhook prevent?  
<details><summary>Answer</summary>
It prevents optimized requests from being reverted by future deployments that change other fields like image/config.
</details>

6) 📄 What non-request factors did the authors call out as contributors to overprovisioning?  
<details><summary>Answer</summary>
antiAffinities and custom cases where a certain number of nodes must stay up irrespective of usage.
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Series context | Part 3; part 2 was Graviton adoption; refer to part 1/2 | 📰 opening; Access notes |
| Scale context | Thousands of microservices across multiple clusters | 📰 opening; §2 |
| Cost driver | EC2 compute spend major contributor | 📰 opening; §2 |
| Approach | Compare request vs usage in Grafana | 📰 Manual Way; §1; §5.1 |
| Definition | Overprovisioning definition | 📰; Keywords |
| Blockers | 1000s services, unclear owners, trend mapping | 📰 Manual Way; §2; Self-test |
| Remediation components | Visualization, ownership mapping, utilization tracking | 📰 Manual Way; §5.1 |
| Drill-down levels | Namespace, deployment, container | 📰 Manual Way; §5.1 |
| Utilization tracking | Cron export to Excel | 📰 Manual Way; §5.1 |
| Quote | “Just Because You Can’t See It…” (Myron Golden) | 📰 Manual Way |
| Manual outcome | ~1 month; ~$250k annually; too tedious | 📰; TL;DR; §2; §6 |
| Ideal baseline | Usage + 30% buffer | 📰; §1 Buffer; TL;DR |
| Third-party POC | DaemonSet agent; learning/optimizing/cost saving | 📰 Automation; §5.2 |
| POC rejection | Intrusive perms; poor staging; language barriers; on-prem gaps | 📰 Automation; §5.2 |
| OSS explored | VPA + Goldilocks | 📰 Automation; §5.3 |
| VPA mismatch | Pod-level; restarts/downtime; eviction control; missing knobs; HPA issue | 📰 Automation; §5.3 |
| Orchestrator built | Python; recommender/updater/mutating webhook + UI | 📰 Orchestrator; §3 |
| Recommender reqs | 14 days; 30% buffer; Max/p99/p95/p90; exclusions; change mgmt; blue-green; global config | 📰 Orchestrator; TL;DR; §5.4 |
| Recommender cadence/store | Every 5 min; writes to RDS; exposes API/Grafana | 📰 Orchestrator; §3; §5.4 |
| Updater reqs | Midnight; logs + Slack; namespace exclusion | 📰 Orchestrator; §5.5 |
| Webhook purpose | Prevent CI/CD reverts; hash-based decision | 📰 Orchestrator; §4; §5.6 |
| UI reqs | Searchable table; show recs + applied optimizations | 📰 Orchestrator; §5.7 |
| Final result | ~$300k annually saved (manual + automation) | 📰 Results; TL;DR; §6 |
| Other cost drivers | antiAffinity, fixed nodes up | 📰 Results; §5.8; misconceptions |
| Limitations/future | Kubernetes-only; HPA rebalance; single-container; extend to other controllers; open source | 📰 Results; §5.8 |

## References

- [Vertical Pod Autoscaler (VPA)](https://github.com/kubernetes/autoscaler/tree/master/vertical-pod-autoscaler) (mentioned in the article)
- [Goldilocks](https://github.com/FairwindsOps/goldilocks) (mentioned in the article)
