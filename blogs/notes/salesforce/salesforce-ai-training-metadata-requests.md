# Scaling Salesforce AI Systems (MVS, Orchestration, AIMS, Model Store) — Explained

> **Source:** [Scaling AI Systems: Secrets for Managing 100,000 Training and Metadata Requests Per Minute](https://engineering.salesforce.com/scaling-ai-systems-secrets-for-managing-100000-training-and-metadata-requests-per-minute/) · Salesforce Engineering Blog · Dec 17, 2024  
> **Related sources used:**  
> - Salesforce: [How Salesforce delivers reliable low-latency AI inference](https://engineering.salesforce.com/how-salesforce-delivers-reliable-low-latency-ai-inference/)  
> - Metaflow: [Technical overview](https://docs.metaflow.org/internals/technical-overview) (for workflow/orchestration concepts)  
> **Access notes:** Fully accessible via the source URL. No public documentation found for “AIMS” internals beyond what’s stated in the post; details below are labeled 🧠/💭 where inferred.  
> **Reading time:** ~45 min · **Level:** Beginner → Advanced

## TL;DR (5 bullets max)

- **📄 The problem Salesforce highlights:** AI platforms hit **database bottlenecks** and coordination complexity when they must support **large customer rollouts (140k orgs)**, **10k training workflows/min (500ms SLA)**, and **90k metadata queries/min**.
- **📄 The core platform pieces:** **ML Versioning Service (MVS)** for rollout/version control, an **Orchestration engine** for workflows, **AIMS** for low-latency metadata at runtime, and a **Model Store** bridging training ↔ inference.
- **🧠 The real scaling trick:** Treat “AI platform requests” as a **control-plane** problem (metadata/versioning/workflow state) and push heavy work into **data-plane executors** (compute gateway / training infra), with caching + batching + backpressure.
- **🧠 The reliability trick:** Make platform actions **idempotent** and **auditable** (immutable versions, run IDs, state machines), then guard the boundaries (schema validation, RBAC, encryption, deletion workflows).
- **💭 If you’re designing this:** Most failures won’t be “model training failed”; they’ll be **thundering herds on metadata**, **workflow fan-out overload**, and **rollout DB hotspots**.

## 1. Prerequisites — concepts you need first

- **Control plane vs data plane**
  - **🧠 Engineering knowledge:** Control plane services coordinate *what* should happen (versions, metadata, workflow state). Data plane services do the heavy work (training jobs, GPU/CPU execution). Scaling is easier when you keep the control plane lightweight.

- **Workflow orchestration**
  - **🧠 Engineering knowledge:** A workflow engine executes a DAG/state machine of steps, persists state, retries failed steps, and enforces concurrency limits. (Metaflow provides one example of workflow concepts and metadata tracking.)

- **Model registry / model store**
  - **🧠 Engineering knowledge:** A system of record for model artifacts + metadata (version, lineage, owners, approvals, policies), usually backed by object storage plus a metadata database.

- **Caching and cache coherency**
  - **🧠 Engineering knowledge:** Caching lowers latency and DB load, but introduces freshness/invalidations. The hardest part is defining **who invalidates what, when**, under failures.

- **Idempotency**
  - **🧠 Engineering knowledge:** If requests can be retried, operations should be safe to run multiple times (e.g., “set version to X” vs “increment version”).

- **RBAC + encryption**
  - **🧠 Engineering knowledge:** RBAC controls *who can access what*; encryption protects data at rest/in transit. Together they reduce blast radius for multi-tenant systems.

## 2. The problem

- **📄 From the source: context**
  - Salesforce runs “thousands of models deployed across Salesforce organizations” and wants to “eliminate inefficiencies in the AI lifecycle.”

- **📄 From the source: functional requirements**
  - **Roll out AI application versions** across large customer loads (MVS).
  - **Run ML training workflows** at high concurrency (Orchestration + compute gateway).
  - **Serve metadata for runtime model invocation** with low latency and high throughput (AIMS).
  - **Store model artifacts safely** while enforcing privacy/security policies (Model Store).

- **📄 From the source: non-functional requirements (implied by numbers + discussion)**
  - **Scale**: “up to 10,000 training workflows per minute” and “90,000 queries per minute” for metadata.
  - **Latency**: “SLA of 500 milliseconds” for training workflow handling.
  - **Reliability**: avoid DB bottlenecks; prevent regressions across many interconnected services.
  - **Trust & compliance**: prevent PII in stored models, GDPR deletion, audits/pen tests.

- **🧠 Why this becomes hard at scale**
  - **Rollouts become DB-heavy.** A “version rollout” often touches many rows: org→version mapping, eligibility, gating, audit logs, retries, and status aggregation.
  - **Workflows fan out.** A “training workflow” expands into tasks (data prep, training, evaluation, registration). Fan-out *multiplies* control-plane load.
  - **Metadata becomes a latency dependency.** If inference calls must fetch metadata synchronously, metadata services sit in the latency critical path and become a common-cause outage.

## 3. The solution at a glance

```mermaid
flowchart LR
  subgraph CP["Control plane (low latency APIs)"]
    MVS["ML Versioning Service (MVS)"]
    ORCH["Orchestration engine"]
    AIMS["AI Metadata Service (AIMS)"]
    MS["Model Store (metadata)"]
  end

  subgraph DP["Data plane (heavy compute)"]
    CG["Compute gateway"]
    EXEC["Training executors (Kubernetes/Spark/GPU pools)"]
    OBJ["Object storage (model artifacts)"]
  end

  DB["Relational DB (control-plane state)"]
  CACHE["Cache (hot metadata)"]

  CLIENT["Callers (training systems, inference systems, Agentforce)"]

  CLIENT --> MVS
  CLIENT --> ORCH
  CLIENT --> AIMS
  CLIENT --> MS

  MVS <--> DB
  ORCH <--> DB
  MS <--> DB

  AIMS <--> CACHE
  AIMS <--> DB

  ORCH --> CG --> EXEC
  MS --> OBJ
  EXEC --> MS
```

**📄 From the source:** Salesforce names these roles explicitly: **MVS**, **Orchestration engine**, **AIMS**, **Compute gateway**, and **Model Store**.  
**🧠 Engineering knowledge:** The clean boundary is “control-plane state in DB + caches” while compute is delegated to executors.

## 4. How it works — step by step

### Running example: rolling out a new model-backed capability to 140k customers

We’ll trace one change: “enable v2 of a model-backed feature for all eligible orgs.”

- **📄 From the source:** MVS reduced deployment time for workloads “as large as 140,000 customers from several days to just a few hours.”
- **💭 Assumption / hypothetical:** A rollout is stored as `rollout_id`, targets a `version_id`, and applies to a set of `org_id`s.

### 4.1 Version rollout (MVS) — numbered flow

1. **Create a version**
   - **📄 From the source:** MVS provides “lifecycle management” and “version control & deployment.”
   - **🧠 Engineering knowledge:** Version records should be immutable once “released” (immutability helps auditability and reproducibility).

2. **Compute rollout targets**
   - **🧠 Engineering knowledge:** Evaluate eligibility rules (edition, region, feature flags, allow/deny lists). This can be precomputed + cached because recomputing for 140k orgs on each request is expensive.

3. **Stagger deployment**
   - **📄 From the source:** Salesforce “introduced staggered deployment strategies.”
   - **🧠 Engineering knowledge:** Staggering reduces load spikes: you move from “one massive transaction storm” to “controlled batches” with feedback.

4. **Persist org→version mappings**
   - **📄 From the source:** Their issue was “database bottlenecks” and they “tuned our database and optimized the queries.”
   - **🧠 Engineering knowledge:** This is where indexes, partitioning, query shapes, and write amplification dominate.

5. **Observe + repair**
   - **📄 From the source:** They monitor SLAs; they run regression tests.
   - **🧠 Engineering knowledge:** Rollouts need retries, dead-letter tracking, and “stuck org” repair tooling.

### 4.2 Training workflow (Orchestration + compute gateway) — numbered flow

1. **Submit workflow**
   - **📄 From the source:** Orchestration “enables definition and execution of ML training flows.”

2. **Validate request + plan fan-out**
   - **🧠 Engineering knowledge:** Validate inputs early; precompute task DAG; estimate cost; apply concurrency limits.

3. **Persist workflow state**
   - **🧠 Engineering knowledge:** Store state transitions (e.g., `PENDING → RUNNING → SUCCEEDED/FAILED`) in a DB; store task-level state separately to avoid single-row contention.

4. **Delegate execution**
   - **📄 From the source:** It “delegat[es] tasks to dedicated services, such as the compute gateway, which handles the execution of training workloads.”

5. **Parallel task execution**
   - **📄 From the source:** Through “parallel task execution and optimized resource management,” they handled “up to 10,000 training workflows per minute with an SLA of 500 milliseconds.”
   - **🧠 Engineering knowledge:** The 500ms SLA is almost certainly for **workflow API handling / scheduling** (control plane), not model training itself (data plane).

### 4.3 Runtime metadata read (AIMS) — sequence diagram

```mermaid
sequenceDiagram
  autonumber
  participant I as Inference system ("Agentforce")
  participant A as AIMS ("AI Metadata Service")
  participant C as Cache ("hot metadata")
  participant D as DB ("metadata store")

  I->>A: Get metadata ("model provider + credentials + routing")
  A->>C: Lookup ("metadata key")
  alt Cache hit
    C-->>A: Metadata value
    A-->>I: Response (low latency)
  else Cache miss
    A->>D: Query metadata
    D-->>A: Metadata rows
    A->>C: Populate cache (TTL / version)
    A-->>I: Response
  end
```

**📄 From the source:** AIMS uses caching “to minimize latency for real-time inference requests” and sustained “90,000 queries per minute.”  
**🧠 Engineering knowledge:** Cache keys must include a **version** or **ETag** (or you’ll return stale metadata after updates).

## 5. Deep dive — internals

### 5.1 MVS (ML Versioning Service): why DB bottlenecks happen

- **📄 From the source:** MVS hit “database bottlenecks” during large rollouts; fixes included “staggered deployment strategies,” “tuned our database,” and “optimized the queries.”

- **🧠 Engineering knowledge: typical hot spots**
  - **Hot partitions / hot indexes:** `org_id`-keyed tables can concentrate writes if org IDs aren’t well distributed across shards/partitions.
  - **Wide transactions:** “update many orgs” operations cause lock contention and WAL/redo pressure.
  - **N+1 query patterns:** If each org requires multiple dependent reads, latency explodes and DB QPS spikes.

- **🧠 Common design pattern: rollout as an append-only plan**
  - Store a rollout plan as immutable batches:
    - `rollout_batches(batch_id, rollout_id, org_range, status, created_at)`
  - Then have workers claim batches and write outcomes:
    - `rollout_outcomes(org_id, rollout_id, version_id, status, error_code, updated_at)`
  - This reduces single-row contention and supports resumability.

- **💭 Assumption / hypothetical: “staggering” could mean**
  - Time-based waves (e.g., 1% → 5% → 25% → 100%)
  - Partition-based waves (by tenant shard / region)
  - Backpressure-based waves (pause if DB p95 > threshold)

### 5.2 Orchestration engine: controlling fan-out

- **📄 From the source:** Orchestration focuses on “concurrent execution of workflows across thousands of nodes” and minimizes resource consumption by delegating tasks to dedicated services.

- **🧠 Engineering knowledge: the state machine model**
  - A workflow is a state machine plus a DAG of tasks.
  - You need:
    - **Durable state** (DB)
    - **Work queue** (often implicit: “tasks in state=PENDING”)
    - **Leases** (to avoid double execution)
    - **Idempotency keys** (to handle retries)

- **🧠 Why the 500ms SLA matters**
  - If the workflow API must respond in 500ms at 10k/min, the orchestrator cannot synchronously:
    - allocate compute
    - run training
    - block on long DB transactions
  - It must mostly do **validation + enqueue + persist**.

### 5.3 AIMS: metadata correctness vs latency

- **📄 From the source:** AIMS provides “dedicated APIs,” adds caching for latency, and uses “schema validation tools” before metadata is consumed by inference systems like Agentforce.

- **🧠 Engineering knowledge: schema validation is a compatibility contract**
  - In distributed systems, “metadata shape” breaks consumers more often than “data value.”
  - The safest approach is:
    - strict schema versions
    - forward/backward compatibility rules
    - pre-submit validation + canary consumers

- **💭 Likely design (because it’s common in high-QPS metadata services)**
  - **Write path:** validate → write DB → publish invalidation event
  - **Read path:** serve cache → fall back to DB → cache with version
  - **Invalidation:** event-driven (preferred) + TTL as a safety net

### 5.4 Model Store: trust, privacy, and deletion

- **📄 From the source:** Policies to prevent PII in stored models; strict deletion policies for GDPR; RBAC; encryption; audits and pen tests.

- **🧠 Engineering knowledge: “PII in models” is real**
  - Models can memorize rare strings or embed PII in:
    - checkpoints
    - logs
    - feature dictionaries
    - training datasets packaged alongside artifacts
  - Enforcement usually needs:
    - artifact scanning (signatures, entropy checks, allowlists)
    - lineage tracking (which datasets/fields were used)
    - policy gates during registration

- **🧠 GDPR deletion in a model store**
  - Deleting a model artifact is easy.
  - Proving that a person’s data is “no longer used” can require:
    - dataset deletion / tombstoning
    - retraining policies
    - access log retention controls
  - This is often a socio-technical contract: define what “deletion” means for ML.

## 6. Scaling & performance math

### 6.1 Convert the post’s numbers into system load

- **📄 From the source:** sustained peak metadata query load is **90,000 queries/min**.
  - \(90{,}000 / 60 \approx 1{,}500\) queries/sec (**1.5k QPS**).

- **📄 From the source:** Orchestration handled **10,000 training workflows/min** with a **500ms SLA**.
  - \(10{,}000 / 60 \approx 167\) workflows/sec (**167 QPS** for workflow submissions / scheduling).

### 6.2 Why caching is non-optional for AIMS

Assume:
- **💭 Assumption / hypothetical:** DB can safely serve ~5k QPS at your p95 target if queries are optimized.
- **📄 From the source:** AIMS must serve ~1.5k QPS sustained peak.

If cache hit rate is 95%:
- DB QPS \(\approx 1{,}500 \times (1-0.95) = 75\) QPS.
- That is the difference between “metadata service is fine” and “metadata service melts the DB every time Agentforce traffic spikes.”

**🧠 Engineering knowledge:** The *real* risk is not steady-state QPS; it’s **cache stampede** on invalidation or cold start.

### 6.3 Rollouts: why “staggering” collapses wall-clock time

- **📄 From the source:** Rollouts for “140,000 customers” dropped from “several days” to “a few hours.”

**🧠 Engineering knowledge:** If DB contention forces you to run serially (small batches with long waits), you lose time. With staggered waves you can:
- cap concurrency to keep DB stable
- maximize throughput at that concurrency ceiling
- avoid retries that waste throughput

## 7. Design decisions & alternatives

| Problem | Salesforce approach (📄) | Alternatives (🧠) | Tradeoffs (🧠) |
| --- | --- | --- | --- |
| Rollouts at massive tenant scale | MVS + DB tuning + staggered deployments | Feature-flag service; progressive delivery (canary); event-sourced rollout log | Flags reduce DB writes but add runtime checks; event sourcing improves auditability but adds complexity |
| High-concurrency workflows | Orchestration engine + compute gateway | Temporal; Argo Workflows; AWS Step Functions; Metaflow | Managed services reduce ops but can be limiting; Temporal strong for durable workflows but heavier to adopt |
| Runtime metadata latency | AIMS + caching + schema validation | Embed metadata into inference config snapshots; edge caches; config push model | Push model reduces read QPS but increases complexity of invalidation and rollout |
| Model storage + compliance | Model store with RBAC, encryption, deletion policies | MLflow registry; artifact registry (OCI) + policy engine | External tools accelerate delivery but may not match multi-tenant governance needs |

## 8. Failure scenarios & operations

| Failure | Detection (signals) | Impact | Recovery | Prevention |
| --- | --- | --- | --- | --- |
| Cache stampede in AIMS | p95 latency spike; DB QPS spike; cache miss % jumps | Inference latency increases; broad incident | Enable request coalescing; add circuit breaker; temporarily increase TTL | Warm caches; singleflight locks; invalidation events + jittered TTL |
| Rollout DB hotspot | DB lock waits; slow queries; write latency | Rollout stalls; “days-long” deploys | Reduce batch size; pause waves; reroute to healthy shard | Partitioning; staggered waves; query/index tuning; async writes |
| Orchestrator queue backlog | Task pending count rises; scheduler lag | Training delays; SLA misses | Increase scheduler/workers; shed load; prioritize | Concurrency limits; admission control; separate control/data plane |
| Compute gateway overload | Gateway CPU/mem saturation; executor start latency | Training start delays | Autoscale; spill to secondary clusters | Queueing + backpressure; per-tenant quotas |
| Stale/incorrect metadata | Schema validation failures; mismatch alerts | Wrong model invoked; auth failures | Roll back metadata version; invalidate caches | Versioned schemas; canary consumers; explicit invalidation |
| Model store policy breach (PII) | Scanning alerts; audit findings | Compliance incident | Quarantine artifacts; rotate credentials; notify | Pre-registration gates; RBAC; encryption; periodic audits |

## 9. Critical evaluation

- **Strengths (📄 + 🧠):**
  - **📄 Clear separation of responsibilities** (versioning, orchestration, metadata, storage).
  - **🧠 Scaling strategy aligns with control/data plane separation**, which is how you keep low-latency APIs stable while compute scales independently.

- **Weaknesses / risks (🧠):**
  - **Metadata as a single-point dependency:** If all runtime inference depends on AIMS, it becomes a common-cause outage unless you add snapshots/fallbacks.
  - **DB as a chokepoint:** “tuned DB + optimized queries” is good, but long-term you may need architectural changes (sharding, event sourcing, denormalization).
  - **Policy enforcement is hard:** “Prevent PII in stored models” is not a one-time check; it needs continuous governance and strong lineage.

- **Improvements (💭):**
  - Add **immutable metadata snapshots** attached to a version rollout, so inference can proceed for a period even if AIMS is degraded.
  - Add **formal SLOs** per dependency edge (AIMS→DB, ORCH→DB, etc.) and failure-mode tests (chaos drills).

## 10. Interview angle (Staff / Principal)

### How to present this design

Explain it as a platform split into four “platform primitives”:
- **Versioning** (MVS) controls “what is deployed to whom.”
- **Orchestration** controls “what should run and when.”
- **Metadata** controls “how runtime systems bind to models safely.”
- **Model store** controls “where artifacts live and how compliance is enforced.”

Then emphasize the two Staff-level insights:
- **Control plane must be cheap and reliable**; never let training compute bleed into your scheduling path.
- **Metadata correctness is a product feature**; schema validation and versioning are first-class.

### Follow-up questions with model answers

- **Q:** Why not store all metadata in the inference service to avoid AIMS?
  - **A:** You can store **snapshots** to reduce dependency, but you still need a **source of truth** and safe rollout/invalidations. AIMS provides governance + consistency; snapshots provide resiliency.

- **Q:** How would you hit 1.5k QPS for metadata with low latency?
  - **A:** Cache hot keys, coalesce misses, use versioned keys, keep DB queries index-only, and design invalidation carefully to avoid stampedes.

- **Q:** Where do you enforce idempotency?
  - **A:** At every boundary: rollout updates (org/version mapping), workflow submissions (run IDs), task execution (task IDs), and artifact registration (content-addressed hashes).

### Common mistakes

- Treating “workflow throughput” as training throughput (mixing control plane and data plane).
- Adding caching without invalidation strategy or miss coalescing.
- Assuming DB tuning alone fixes rollout hot spots at 140k tenants.

## 11. Key insights & reusable patterns

- **Separate control plane and data plane.**
- **Stagger big fan-out operations** (rollouts) with backpressure.
- **Cache metadata, but version it** and coalesce misses.
- **Make workflows durable and idempotent** (state machine + leases).
- **Treat compliance as a pipeline** (gates, scanning, audits), not a doc.

## 12. Common misconceptions

- **“10k workflows/min means training completes in 500ms.”**
  - **📄 + 🧠:** The SLA is for orchestration responsiveness; training runs async on compute.

- **“Caching is just adding Redis.”**
  - **🧠:** The hardest part is coherency: invalidations, stampedes, and correctness under partial failure.

## 13. Revision cheat sheet

- **MVS:** version records + rollout waves + DB hotspots.
- **Orchestration:** state machine + fan-out + delegation to compute gateway.
- **AIMS:** low-latency runtime metadata via cache + schema validation.
- **Model store:** artifacts + RBAC + encryption + deletion + scanning.
- **Numbers:** 90k/min ≈ 1.5k QPS; 10k/min ≈ 167 QPS.

## 14. Self-test questions

<details><summary>Why do rollouts cause database bottlenecks?</summary>
Rollouts fan out one logical operation into many tenant-scoped writes/reads (org→version mapping, eligibility, audit logs). If done as one huge wave, it creates lock contention, WAL pressure, and hot indexes. Staggering + batching keeps concurrency below the DB’s stable throughput.</details>

<details><summary>What are the three most important safeguards for a cached metadata service?</summary>
(1) Versioned keys / ETags so you can reason about freshness, (2) miss coalescing (singleflight) to prevent stampedes, and (3) safe invalidation (event-driven if possible) plus TTL jitter as a fallback.</details>

<details><summary>How would you design the workflow engine to avoid double execution?</summary>
Persist task state durably, use leases with expirations, include idempotency keys per task execution, and make task handlers idempotent (e.g., “write result for task_id if not present”). Retries should be safe.</details>

## References

- Salesforce Engineering Blog — [Scaling AI Systems: Secrets for Managing 100,000 Training and Metadata Requests Per Minute](https://engineering.salesforce.com/scaling-ai-systems-secrets-for-managing-100000-training-and-metadata-requests-per-minute/)  
- Salesforce Engineering Blog — [How Salesforce delivers reliable low-latency AI inference](https://engineering.salesforce.com/how-salesforce-delivers-reliable-low-latency-ai-inference/)  
- Metaflow docs — [Technical overview](https://docs.metaflow.org/internals/technical-overview)
