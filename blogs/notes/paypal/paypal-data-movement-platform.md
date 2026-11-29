# Next-Gen Data Movement Platform at PayPal — Explained

> **Source:** [Next-Gen Data Movement Platform at PayPal](https://medium.com/paypal-tech/next-gen-data-movement-platform-at-paypal-100f70a7a6b) · PayPal Tech · Feb 4, 2021
> **Concept:** 06-data-platforms-and-batch-compute
> **Related sources used:** none
> **Access notes:** Source text was read from a local cached markdown copy (first line includes the URL). Medium-hosted diagrams were not available in-text (only “click to view image” placeholders), so diagrams below are recreated from the article’s descriptions; any inferred specifics are marked 💭.
> **Reading time:** ~45 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: As PayPal grows beyond **300M users**, it generates lots of data across **online (site)** systems and **offline (analytics)** systems. Moving data among those systems is critical for many business use cases.

📄 From the source: PayPal runs a large analytics installation (Hadoop and other systems) holding **hundreds of petabytes** of data.

📄 From the source: PayPal uses almost every major storage type: traditional RDBMS like **MySQL**, analytics platforms like **Hadoop**, and specialized systems like **Aerospike**, **Elasticsearch**, and **Kafka**. That variety makes data movement hard.

📄 From the source: They frame the motivation with a quote: **“Data that moves is alive and valuable. At rest, data is dead.”** The idea is that data is most valuable when it is being processed and made usable by downstream consumers.

📄 From the source: Producers and consumers are often in different orgs. Producers optimize to write. Consumers optimize to read. Data starts “tiny yet critical,” but becomes a “big data” problem when it’s time to analyze at scale. Data movement platforms bridge this gap.

📄 From the source: A decade ago, data movement at PayPal was treated as an operations problem. Admins or platform providers built tools/utilities to move data in and out of systems.

📄 From the source: Over time, due to many legacies and one-off (“pointed”) solutions, PayPal ended up with a **complex and unmanageable ecosystem**. This increased **RTB (run-the-business) cost**, and supporting new sources and targets became expensive and slow.

📄 From the source: They also needed a movement platform that is **much faster (throughput-wise)**, **efficient**, and **reliable**, as consumers demanded more **real-time experiences**.

📄 From the source: They note there were “no product roadmap plans” to create a mess of point solutions, but it happened inevitably with growth.

📄 From the source: They chose a difficult proving ground: **RADD** (Risk Analytical Dynamic Datasets). It’s described as one of the most challenging, business-critical pipelines that enable the risk platform to make decisions on payment transactions.

📄 From the source: PayPal prefers building on open source: “don’t reinvent the wheel” and “contribute back to the community.” After evaluating OSS frameworks and proof-of-concepts, they chose **Apache Gobblin** (a data integration framework open-sourced by LinkedIn) as the best fit.

📄 From the source: Their next-gen data movement platform uses **Apache Airflow** as scheduler/orchestrator and **Apache Gobblin** as the core data mover. They built additional enterprise components around these:
- **Onboarding Service**: REST APIs (built using PayPal’s internal Java Spring framework “Raptor”) to create and manage pipelines end-to-end.
- **DAG Service**: generates Airflow DAGs from templates/config because Airflow doesn’t expose stable APIs for DAG management.
- **Airflow**: executes the DAG; can embed handshaking and processing steps; simplifies operations.
- **Gobblin**: performs the actual movement (batch and streaming) under Airflow control.

📄 From the source: To make Gobblin “enterprise-ready,” PayPal added: a job server to start/stop jobs from Airflow, CRUD APIs to manage jobs, job metadata persistence in MySQL, and SignalFX integration. They mention plans to contribute improvements back (references “Gobblin Improvement Proposal 4”).

📄 From the source: Security is a top priority: all platform components communicate over **HTTPS (TLS 1.x)**, and data is **encrypted at rest**.

📄 From the source: They used a clear set of architectural guidelines:
1) components are microservices with REST APIs, 2) latest config at runtime, 3) strict boundaries (Airflow orchestrates, Gobblin moves), 4) centralized metadata, 5) metrics store integration (InfluxDB), 6) rolling deployments for zero downtime.

📄 From the source: They call the journey **#OnePlatform4PYPL** and mention “next” is supporting PayPal’s cloud journey.

📄 From the source: Team credits are listed for the data movement platform engineering team and supporting leadership (names in §11).

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Data movement | Moving datasets/events between heterogeneous systems with reliability and operations. |
| Data movement platform | Shared services + metadata + connectors that standardize movement across teams. |
| RTB cost | Ongoing “keep it running” cost caused by many bespoke pipelines. |
| Online vs offline storage | Operational (site) systems vs analytics systems used for large scans. |
| Hadoop | Analytics platform at PayPal storing hundreds of petabytes (per the post). |
| MySQL | Example RDBMS at PayPal and also a store for job metadata. |
| Kafka | Distributed event log mentioned as part of PayPal’s storage ecosystem. |
| Aerospike | Specialized datastore mentioned as another storage type in the ecosystem. |
| Elasticsearch | Specialized datastore mentioned as another storage type in the ecosystem. |
| Real-time experiences | Low-latency data freshness demands from downstream consumers. |
| RADD | Risk Analytical Dynamic Datasets, a critical risk pipeline use case. |
| Apache Airflow | Workflow scheduler/orchestrator used to run movement DAGs. |
| DAG | Directed acyclic graph of tasks; Airflow’s unit of workflow definition. |
| Onboarding | Creating a pipeline by API rather than bespoke scripts. |
| Onboarding Service | REST microservice that orchestrates pipeline creation and lifecycle. |
| Raptor | PayPal’s internal Java Spring framework used for the onboarding APIs. |
| Swagger/OpenAPI | API spec format referenced via “swagger spec.” |
| DAG Service | Service that generates/deploys DAGs because Airflow lacks stable DAG mgmt APIs. |
| Apache Gobblin | Distributed data integration framework used as the core data mover. |
| Batch vs streaming | Periodic chunk movement vs continuous event movement. |
| Handshake trigger | Upstream signal that data is ready, used to trigger a DAG run. |
| Cron trigger | Time-based schedule used to trigger runs at intervals. |
| Ad-hoc run | Manual/on-demand pipeline run. |
| Allowed deviation | Dataset-specific tolerance baked into DAG logic (mentioned in the post). |
| Rollback movement | A movement mode mentioned in the post for repair/backout behaviors. |
| CRUD APIs | Job lifecycle APIs for create/read/update/delete of mover jobs. |
| Job server | Gobblin-side integration to start/stop jobs from Airflow. |
| Job metadata | Persisted state used for management, checkpoints, and recovery. |
| InfluxDB | Metrics store named in the platform principles. |
| SignalFX | Monitoring integration mentioned as part of Gobblin enterprise additions. |
| Centralized metadata | Single shared config/metadata visible to all components. |
| HTTPS / TLS 1.x | Encrypted service-to-service communication requirement. |
| Encryption at rest | Storage encryption requirement for persisted data. |
| Rolling deployments | Zero-downtime deployment requirement for platform services. |
| Microservice | Independently deployable component with a narrow responsibility boundary. |

## TL;DR (5 bullets max)

- **PayPal’s data movement devolved into expensive one-offs** across many storage systems, raising RTB cost and slowing change.
- **They built a platform around Airflow + Gobblin** plus onboarding/DAG-generation services and centralized metadata.
- **Separation of responsibilities is the core design rule**: Airflow orchestrates, Gobblin moves data, other services manage metadata/lifecycle.
- **Enterprise hardening is first-class**: HTTPS/TLS, encryption at rest, persistent job metadata, and consistent metrics (InfluxDB/SignalFX).
- **They proved the approach on RADD**, a hard, business-critical risk pipeline, and framed the effort as #OnePlatform4PYPL.

## 1. Prerequisites — concepts you need first

### 1.1 DAG-based orchestration (Airflow)
**What it is:** A DAG is a graph of tasks with dependencies. An orchestrator schedules and retries tasks and provides operational visibility.

**Why it matters here:** 📄 From the source: PayPal uses Airflow to define/execute pipeline DAGs and provide end-to-end orchestration.

**How it works (tiny example):**

```text
fetch_latest_metadata -> start_gobblin_job -> validate -> publish_signal
```
If `start_gobblin_job` fails, Airflow retries it; downstream tasks don’t run until it succeeds.

### 1.2 Batch vs streaming movement
**What it is:** Batch moves partitions/files periodically. Streaming moves events continuously with offset checkpoints.

**Why it matters here:** 📄 From the source: Gobblin supports both streaming and batch, so one platform can cover diverse needs.

**How it works (tiny example):** A streaming job consumes Kafka offsets 1000..2000, checkpoints at 2000, and resumes from 2000 after restart.

### 1.3 Checkpoints and idempotent commits
**What it is:** A **checkpoint** is the durable “bookmark” that says how far a pipeline has progressed (Kafka offsets, processed partitions, last watermark time). An **idempotent commit** means a retry produces the same final state as a single successful run.

**Why it matters here:** Data movement is inherently failure-prone: network hiccups, source throttling, worker crashes, and timeouts. Without checkpoints + idempotent commits, Airflow retries can create **duplicates** (double-counting) or **corruption** (half-written partitions that look complete).

**How it works (tiny example):** Suppose we copy one hour of events.
- Read offsets **[1000, 2000)** from Kafka.
- Write to a temp location: `/hdfs/radd/txn_events/_tmp/dt=2026-11-29/hour=10/`.
- When fully written, **atomically publish** by renaming/moving temp → final path: `/hdfs/radd/txn_events/dt=2026-11-29/hour=10/`.
- Persist checkpoint `lastOffset=2000` in the job metadata DB.

If a retry happens after writing 60%, the job can safely delete/rewrite the temp path and re-publish, producing one clean final partition.

### 1.4 Metadata-driven pipelines
**What it is:** Pipelines are described by centrally stored metadata. Components read “latest config” at runtime.

**Why it matters here:** 📄 From the source: centralized metadata + operate on latest configuration are explicit principles.

**How it works (tiny example):** A run starts by reading config `{trigger, source, target, deviation}`; updates apply next run without code changes.

### 1.5 Security basics: TLS + encryption at rest
**What it is:** **TLS** (used via HTTPS) encrypts data *in transit* and authenticates endpoints so a client knows it is really talking to the intended service. **Encryption at rest** encrypts bytes *when stored* (disks, HDFS blocks, object storage) so stolen media/snapshots do not reveal plaintext.

**Why it matters here:** 📄 From the source: PayPal treats security as a top priority, requiring all platform components to communicate via HTTPS (TLS 1.x) and to keep data encrypted at rest. A movement platform touches many systems and frequently crosses boundaries, so it becomes a high-value target.

**How it works (tiny example):**
- Onboarding Service calls DAG Service over HTTPS. During the TLS handshake, certificates are validated and a session key is established.
- Airflow triggers a mover job, and the mover writes output files that are encrypted by the storage layer (often via a key management system, 💭).

A practical rule of thumb: if you can safely retry and replay data, you must also be able to safely **audit who moved what data where**, and enforce encryption in both transit and storage.

## 2. The problem

📄 From the source: PayPal’s storage diversity and growth increased the need to move and process data. Their legacy approach produced many one-off pipelines.

The core pain (what “complex and unmanageable ecosystem” means operationally):
- Too many bespoke pipelines to build and maintain.
- Inconsistent semantics (different retry/commit behaviors).
- Inconsistent observability.
- Slow/expensive onboarding of new sources/targets.

📄 From the source: As downstream use cases demanded more real-time experiences, PayPal needed a much faster (throughput-wise), efficient, reliable movement platform.

## 3. The solution at a glance

📄 From the source: PayPal built an end-to-end platform with multiple cooperating components, centered on Airflow + Gobblin.

```mermaid
flowchart LR
  Team["Data team"] -->|"onboard pipeline"| Onb["Onboarding Service (Raptor REST)"]
  Onb --> Meta["Centralized metadata"]
  Onb --> Sch["Schema registry"]
  Onb --> Dag["DAG Service"]
  Dag --> Air["Airflow"]
  Air -->|"start/stop"| Job["Gobblin job server"]
  Job --> Gob["Gobblin mover"]
  Gob --> Src["Source systems"]
  Gob --> Tgt["Target systems"]
  Gob --> Db["Job metadata (MySQL)"]
  Air --> Met["Metrics (InfluxDB)"]
  Gob --> Met
  Gob --> Mon["SignalFX"]
```

One paragraph: The onboarding API creates a pipeline and generates an Airflow DAG (via a dedicated DAG service). Each DAG run reads the latest metadata, then asks Gobblin (via a job server) to move data between systems. Jobs persist metadata for management and recovery. All components emit metrics, and all communication is secured via HTTPS/TLS with encryption at rest.

## 4. How it works — step by step

### Running example (one concrete dataset)

📄 From the source: RADD is a critical pipeline enabling risk decisions. The post references a RADD data flow diagram but the cached text does not include its contents.

💭 Assumption / hypothetical (concrete running example for this note):
- Source: Kafka topic `txn_risk_events`
- Target: Hadoop/HDFS `/hdfs/radd/txn_events/` partitioned by hour
- Trigger: upstream handshake when upstream processing finishes

Example event:

```json
{"eventId":"evt_01J...","txnId":"T123","userId":"U456","amountUsd":73.42,"country":"US","ts":"2026-11-29T10:03:12Z"}
```

💭 Recreated “RADD flow path” diagram (minimal, consistent with text):

```mermaid
flowchart LR
  A["Online systems (payments/risk)"] --> B["Kafka events"]
  B --> C["Movement platform (Airflow + Gobblin)"]
  C --> D["Analytics (Hadoop)"]
  D --> E["Risk analytics models/features"]
```

### Step-by-step flow

1. **Onboard**: team calls Onboarding Service REST API with source/target/trigger.
2. **Register**: Onboarding stores metadata and consults schema registry.
3. **Generate**: DAG Service creates an Airflow DAG from templates + config.
4. **Deploy**: DAG/config are deployed so Airflow can schedule them.
5. **Trigger**: Airflow runs via handshake, cron, or ad-hoc.
6. **Fetch latest config**: DAG run reads the latest metadata to determine behavior.
7. **Move data**: Airflow asks Gobblin (job server) to execute the move.
8. **Persist + observe**: Gobblin writes checkpoints/job metadata to MySQL and emits metrics.

```mermaid
sequenceDiagram
  participant Team as Data team
  participant Onb as Onboarding Service
  participant Meta as Metadata store
  participant Dag as DAG Service
  participant Air as Airflow
  participant Job as Gobblin job server
  participant Gob as Gobblin
  participant Src as Source
  participant Tgt as Target
  participant Db as MySQL

  Team->>Onb: POST /pipelines
  Onb->>Meta: Store pipeline metadata
  Onb->>Dag: Create DAG from templates
  Dag->>Air: Deploy DAG

  Air->>Meta: Fetch latest config
  Air->>Job: Start job
  Job->>Gob: Execute job
  Gob->>Src: Read data
  Gob->>Tgt: Write and commit
  Gob->>Db: Persist checkpoints
```

## 5. Deep dive — internals

### 5.1 The “legacy ecosystem” trap

In simple terms: With many storage systems, point solutions multiply. Operations costs explode and onboarding slows.

💭 Recreated “what we ended up with” diagram (spaghetti of one-offs):

```mermaid
flowchart LR
  P["Many producers"] --> S1["Script A"] --> H["Hadoop"]
  P --> S2["Cron+SSH"] --> E["Elasticsearch"]
  P --> S3["Spark job"] --> H
  K["Kafka"] --> S4["Custom connector"] --> H
  M["MySQL"] --> S5["Vendor tool"] --> H
```

### 5.2 Onboarding Service

In simple terms: A single API-driven “front door” turns intent into a managed pipeline (metadata + DAG + lifecycle).

📄 From the source: Onboarding is REST APIs (Raptor) that orchestrate schema registry, Gobblin, and Airflow APIs. An onboarding call results in a DAG and configs deployed for execution. Triggers include handshake, cron, and ad-hoc. Each run fetches metadata for latest changes.

Worked example request (💭):

```json
{
  "pipelineId":"radd_txn_events_to_hdfs",
  "source":{"type":"kafka","topic":"txn_risk_events"},
  "target":{"type":"hdfs","path":"/hdfs/radd/txn_events","partition":"hour"},
  "trigger":{"type":"handshake"}
}
```

### 5.3 DAG Service

In simple terms: It generates and deploys Airflow DAGs from templates in a controlled, API-driven way.

📄 From the source: DAG Service exists because Airflow does not provide stable APIs for managing DAGs. DAGs encode dataset-specific logic such as allowed deviation and movement type (ad-hoc, rollback).

Template expansion sketch:

```text
DAG template: fetch_metadata -> move -> validate -> notify
Expanded: validate(allowedDeviation=0.5%, mode=ad-hoc)
```

### 5.4 Airflow (orchestration only)

In simple terms: Airflow schedules and runs tasks, handles retries, and coordinates the run, but does not implement data copying.

📄 From the source: Airflow defines and executes the pipeline DAG and provides runtime orchestration. Principle: Airflow makes no data-movement-specific decisions.

Visual: a typical “thin DAG” for one dataset

```mermaid
flowchart TD
  A["Trigger (handshake/cron/ad-hoc)"] --> B["Fetch latest metadata"]
  B --> C["Start Gobblin job"]
  C --> D["Validate (counts/deviation)"]
  D --> E["Publish success/failure"]
```

### 5.5 Gobblin (the mover)

In simple terms: Gobblin is the engine that reads from sources and writes to targets at scale, with support for batch and streaming.

📄 From the source: PayPal uses Gobblin as the core mover and extended it with enterprise integrations: job server, CRUD APIs, MySQL job metadata, SignalFX integration, and planned upstream contributions.

Worked example: why “commit semantics” matter (generic)

| Step | Action | Goal |
|---|---|---|
| 1 | Read a bounded slice (partition or offsets) | Define work for the run |
| 2 | Write to temp location | Avoid partial visibility |
| 3 | Commit atomically | Make retries idempotent |
| 4 | Persist checkpoint | Resume safely |

### 5.6 Centralized metadata + latest-config-at-runtime

In simple terms: Centralized metadata lets every component see the same truth, and “latest config at runtime” lets the platform adapt without redeploys.

📄 From the source: Both “centralized metadata” and “latest configuration at runtime” are explicit guidelines.

Visual: pinning a config snapshot at run start (💭 best practice)

```text
Metadata store:
  pipelineId -> configVersion
  radd_txn_events_to_hdfs -> v17

At run start:
  Airflow reads v17 and writes run record: (runId, pipelineId, v17)
During run:
  all tasks use v17, even if v18 is published later
```

### 5.7 Observability (InfluxDB + SignalFX)

In simple terms: A movement platform needs consistent metrics so operators can answer “Is it fresh, is it stuck, and why?”

📄 From the source: All components integrate with a metrics store (InfluxDB). Gobblin also integrates with SignalFX.

Example metric set (compact):

| Metric | Why it matters |
|---|---|
| `pipeline_lag_seconds` | Freshness and SLA compliance |
| `bytes_moved_per_sec` | Throughput bottlenecks |
| `records_failed_total` | Data loss / correctness signals |
| `task_retry_count` | Stability and flakiness |
| `checkpoint_age_seconds` | Whether progress is stuck |

### 5.8 Security (HTTPS/TLS + encryption at rest)

In simple terms: Move data safely across services and storage, even inside the company network.

📄 From the source: Components communicate over HTTPS (TLS 1.x) and keep data encrypted at rest.

Security checklist view:

| Surface | Control | What breaks if missing |
|---|---|---|
| Service-to-service calls | HTTPS/TLS | Credentials/data exposed in transit |
| Target storage | Encryption at rest | Data exposed if disks/snapshots leak |
| Job metadata DB | Access control + encryption (💭) | Attackers learn pipeline state/paths |

### 5.9 Rolling deployments + strict boundaries

In simple terms: Platform services must be upgraded without downtime, and each component should have a clear contract.

📄 From the source: They require rolling deployments for zero downtime, and strict boundaries: Airflow orchestrates, Gobblin moves.

Visual: safe rolling deploy pattern (generic)

```text
1) Deploy v2 alongside v1
2) Route small % traffic (canary)
3) Compare metrics (error rate, lag)
4) Gradually shift traffic to v2
5) Roll back instantly if metrics regress
```

## 6. Scaling & performance math

📄 From the source: PayPal stores hundreds of PB and needed higher throughput and reliability.

💭 Assumption / hypothetical (one pipeline): If a dataset is **2 TB/day**, average throughput is about **23 MB/s**.

\[
2\,\text{TB/day} \approx \frac{2\times 10^{12}}{86400}\,\text{B/s} \approx 23\,\text{MB/s}
\]

If a 1-hour outage creates an ~83 GB backlog, catching up in 10 minutes needs ~138 MB/s sustained (about 6× headroom).

**Likely bottlenecks (🧠):** connector CPU (serialization), commit/checkpoint overhead, small files, skewed partitions, and cross-zone bandwidth.

**Why the architecture helps (tie to blog):** Gobblin scales horizontally; Airflow provides retries/orchestration; centralized metadata lets you adjust behavior quickly.

## 7. Design decisions & alternatives

📄 From the source: They chose OSS and selected Gobblin via requirements + proof-of-concept results.

| Approach | Pros | Cons |
|---|---|---|
| Airflow + Gobblin (this post) | Separation of concerns, supports batch+streaming, strong extensibility | Requires careful ops; Airflow overhead for very high-frequency workflows |
| Stream processors (Flink/Streams) | Great for low-latency streaming + transforms | Doesn’t automatically solve batch/backfill + onboarding/governance |
| Managed ETL/iPaaS | Less infrastructure to run, many connectors | Less control, cost, and may not fit security zones |
| Fully custom in-house | Perfect fit for constraints | Reinvents ecosystem and raises long-term maintenance |

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Source throttling | Read latency and lag metrics rise | Stale data | Reduce parallelism, retry/backoff | Per-source quotas, backpressure |
| Partial target writes | Validation/count mismatch | Bad downstream data | Rerun with atomic commit | Temp writes + atomic publish |
| Duplicates after retry | Count anomalies | Inflated analytics | Recompute partition, dedupe | Idempotent commit + checkpoints |
| Scheduler outage | Missed runs | No movement | Backfill runs | HA scheduler + runbooks |
| Bad config change | Sudden errors post-change | Pipeline failures | Roll back config | Versioned config + validation (💭) |
| TLS/cert issues | Handshake failures | Platform-wide outage | Rotate/restore certs | Pre-expiry alerts, automation |

## 9. Critical evaluation

**Strengths:** clean responsibilities (Airflow vs Gobblin), metadata-driven operation, enterprise integrations (security, metrics, lifecycle APIs), and starting with a hardest-case pipeline (RADD).

**Risks (💭):** central metadata needs strong governance; connector quality dominates correctness; near-real-time demands can pressure Airflow scheduling unless designed with appropriate granularity.

## 10. Interview angle (Staff / Principal)

How to tell the story: “We consolidated one-offs into a platform by splitting control plane (onboarding/metadata/DAG generation) from data plane (movement engine), with strict boundaries and enterprise-grade ops/security.”

Follow-up questions:

**Q1: Why keep Airflow from making movement decisions?**
<details><summary>Answer</summary>
Because mixing orchestration and movement logic creates a hard-to-debug monolith. Airflow should schedule and coordinate. The mover should own IO semantics (checkpoints, commits).
</details>

**Q2: What does “latest config at runtime” buy you?**
<details><summary>Answer</summary>
Fast changes without redeploying. The risk is run reproducibility; a common mitigation is pinning a config version per run.
</details>

**Q3: What’s the key to safe retries in data movement?**
<details><summary>Answer</summary>
Idempotent commits plus durable checkpoints. Without those, retries cause duplicates or corruption.
</details>

**Q4: What platform metrics do you require?**
<details><summary>Answer</summary>
Lag/freshness, throughput, error rates by class, retries, and checkpoint progress.
</details>

Common mistakes: treating movement as “just copy bytes,” ignoring security/ops, and allowing every pipeline to invent its own semantics.

## 11. Key insights & reusable patterns

- Platform consolidation lowers RTB by standardizing semantics and operations.
- Split **control plane** (onboarding, metadata, DAG mgmt) from **data plane** (movement execution).
- Enforce strict boundaries: orchestrator schedules; mover moves.
- Centralize metadata and metrics for consistent behavior and visibility.

### Team credits (from the source)

Data Movement Platform Engineering Team: Jay Senjaliya, Radha Ramasubramanian, Sathish Srinivasan, Anisha Nainani, Chirag Todarka, Rahul Kalita, Anand Mehrotra, Jyothsna Kullatira, Sanjiv Prabhunandan, Afroz K. (PM)

Hadoop Platforms Team: Raghu Agani, Elliott Brown, William Wang

Enterprise Data Platforms Leadership: Sudhir Rao, Zhenyin Yang, Michael Zeltser, Prasanna Krishna, Toby Yu

## 12. Common misconceptions

- “Airflow is the mover.” Airflow orchestrates; Gobblin moves.
- “Real-time always means streaming.” Many systems meet real-time SLAs with micro-batch + strong throughput.
- “A mover is only connectors.” Enterprise movement also needs onboarding, lifecycle, security, and observability.

## 13. Revision cheat sheet

- **Problem:** too many one-offs across many storage systems → high RTB, slow onboarding.
- **Core stack:** Onboarding Service + DAG Service + Airflow + Gobblin.
- **Principles:** latest config at runtime, centralized metadata, strict boundaries, metrics (InfluxDB), rolling deployments, security.

## 14. Self-test questions

**1) Name the control-plane components vs the data-plane components in this design.**
<details><summary>Answer</summary>
Control plane: onboarding service, DAG service, metadata store, schema registry. Data plane: Gobblin execution (invoked by Airflow) plus job metadata persistence.
</details>

**2) Why does the blog insist on strict boundaries between Airflow and Gobblin?**
<details><summary>Answer</summary>
It reduces complexity. Airflow schedules and coordinates. Gobblin owns movement semantics and connector execution.
</details>

**3) What are three valid triggers for DAG execution in the post?**
<details><summary>Answer</summary>
Upstream handshake, cron-based interval, and ad-hoc.
</details>

**4) What’s a minimal metric you’d watch to ensure “real-time experiences”?**
<details><summary>Answer</summary>
Lag/freshness in seconds or minutes per pipeline, compared to SLA.
</details>

**5) Why store job metadata in MySQL?**
<details><summary>Answer</summary>
To persist checkpoints and job state for management, stop/start, and recovery across failures.
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Title | Next-gen data movement platform at PayPal | Title + TL;DR |
| Scale | Hadoop and analytics hold hundreds of petabytes | 📰 + §6 |
| Storage diversity | PayPal uses MySQL, Hadoop, Aerospike, Elasticsearch, Kafka | 📰 + Keywords |
| Quote | “Data that moves is alive…” | 📰 |
| Producer/consumer mismatch | Different orgs and read/write optimization tension | 📰 + Keywords |
| Legacy view | Used to be an operations problem | 📰 + §2 |
| Legacy outcome | One-offs created complex ecosystem and RTB cost | 📰 + §2 + §5.1 |
| No roadmap | No roadmap but mess happened with growth | 📰 |
| New need | Faster throughput, efficiency, reliability, more real-time | 📰 + §6 |
| RADD | Business-critical risk datasets pipeline | 📰 + §4 |
| RADD requirements diagram | Data flow requirements image referenced | §4 (diagram recreated, marked 💭) |
| OSS stance | Don’t reinvent wheel, contribute back | 📰 + §7 |
| Gobblin choice | Chosen via requirements + PoCs | 📰 + §7 |
| Platform diagram | End-to-end component interaction | §3 diagram |
| Onboarding service | REST APIs, orchestration, triggers, runtime metadata fetch | 📰 + §5.2 |
| DAG service | Generated DAGs due to unstable Airflow APIs | 📰 + §5.3 |
| Airflow role | Orchestrates DAG execution, embeds processing/handshake | 📰 + §5.4 |
| Gobblin role | Core mover, controlled by Airflow, batch+streaming | 📰 + §5.5 |
| Enterprise additions | Job server, CRUD APIs, MySQL metadata, SignalFX integration | 📰 + §5.5 |
| Security | HTTPS/TLS and encryption at rest | 📰 + §5.8 |
| Principles | Microservices, latest config, boundaries, centralized metadata, InfluxDB, rolling deploy | 📰 + §5.6–§5.9 |
| Closing | #OnePlatform4PYPL and cloud journey next | 📰 + TL;DR |
| Credits | Team and leadership names | §11 Team credits |

## References

- [Next-Gen Data Movement Platform at PayPal](https://medium.com/paypal-tech/next-gen-data-movement-platform-at-paypal-100f70a7a6b)
