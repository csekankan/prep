# Scaling our Apache Flink powered real-time ad event validation pipeline — Explained

> **Source:** [Scaling our Apache Flink powered real-time ad event validation pipeline](https://www.reddit.com/r/RedditEng/comments/1ijcfge/scaling_our_apache_flink_powered_realtime_ad/) · Reddit · (date not captured in local source, post shows “2y ago”)
> **Concept:** 04-streaming-cdc-and-queues
> **Related sources used:** none
> **Access notes:** Used locally cached text at `sources/cache/reddit-flink-realtime-ads.md`. Original images/graphs were not captured, diagrams below are recreated from the text.
> **Reading time:** ~45 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: Reddit receives **thousands of ad engagement events per second** (clicks, views, etc). Before these events are propagated to downstream systems, they must be **validated and enriched**. Validation includes applying a **standard look-back window** (match engagements to the earlier “ad served” event for some time window) and filtering out **suspected invalid traffic**.

📄 From the source: Reddit runs both:
- A **near real-time pipeline**, so budget/spend signals reach ad serving quickly (reducing **overdelivery**) and advertisers see near real-time results in dashboards.
- A **batch pipeline** that performs the same validation.

📄 From the source: The real-time component is called **Ad Events Validator (AEV)**. It is built on **Apache Flink**. Conceptually, AEV:
- Consumes **ad served events** (from the ad server).
- Consumes **engagement events** (from users).
- **Joins** an engagement with its corresponding served ad within the look-back window.
- Outputs a **validated engagement event** (fields combined from both events).
- Writes validated events to a **Kafka topic** for downstream consumers.

📄 From the source: The post is organized as a set of challenges they hit in production and the mitigations they implemented.

### Challenge 1: High state size (multi‑TB)

📄 From the source: AEV needs to match engagement events that can arrive any time inside the look-back window. That means AEV must keep the **ad served event** available for that entire window.

📄 From the source: In Flink, keeping “things you need later” is done with **state**. AEV stores ad served events in Flink state so later engagements can be joined.

📄 From the source: Over time, upstream payloads grew:
- As Reddit ads teams shipped features, **new fields** were added to ad served payloads.
- That increased the bytes stored per served event.
- Combined with traffic growth, AEV’s state grew to **multi‑terabytes**.

📄 From the source: They first tried to scale Flink state “the standard way”:
- Moved from `HashMapStateBackend` to `EmbeddedRocksDBStateBackend`.
- Put RocksDB’s storage on a **memory-backed volume**.
- Tuned some RocksDB settings.

📄 From the source: Eventually they hit a plateau, and the huge state size caused multiple problems:
- **Slow checkpointing** and **checkpoint timeouts**.
  - AEV had a checkpoint timeout of **15 minutes**.
  - When checkpoints timed out, the app needed to backtrack far enough that it **breached SLAs**.
- **Slow recovery** on restarts.
  - Recovering task managers took **several minutes** to read/load large state snapshots from **S3**.
- **Scalability limits**.
  - Horizontal scaling hit a limit, and they increasingly relied on bigger task managers.
  - The gap between max processing speed and peak volume shrank.
- **High cost**.
  - The job needed **several hundred CPUs** and **tens of TB of memory**.

📄 From the source: To address this, they pursued two approaches:
1) **Field filtering** to shrink event payloads (and therefore state/checkpoint bytes).
2) **Tiered state storage** to keep less data inside Flink’s local state.

#### Approach A: Field filtering (allowlist, targeted)

📄 From the source: AEV’s original charter was to match the batch pipeline:
- Same filtering rules.
- Same look-back window.
- Same output fields.

📄 From the source: After AEV had run in production for a while, use cases and downstream consumers stabilized. They analyzed real usage and found most fields were **not consumed** downstream, including some of the largest fields.

📄 From the source: They documented their findings and had downstream consumers review the list and add any fields they still needed.

📄 From the source: The key design choice was:
- **Allowlist vs denylist** for which fields survive filtering.
- Support only **top-level fields** vs **targeted sub-field filtering** (nested selection).

📄 From the source: They chose the option with the most savings:
- **Targeted filtering** (sub-field granularity).
- An **allowlist**.

📄 From the source: Why allowlist?
- Prevents sudden payload growth when upstream adds new fields (new fields are dropped unless explicitly added).
- Forces careful evaluation of each field added.

📄 From the source: Tradeoff:
- Adding a new field requires a **code change + deployment**.
- In practice, field additions were relatively infrequent, and the smaller state meant deployments were faster and less disruptive than before.

📄 From the source: Impact:
- **Bytes-out reduction: 90%**.
- Enabled resource allocation reductions of **25% CPU** and **>60% memory**.

#### Approach B: Tiered state storage (offload “older” state to Cassandra)

📄 From the source: In parallel (and earlier than field filtering), they explored tiered state storage because keeping multi‑TB state inside Flink was getting too costly.

📄 From the source: They analyzed engagement timing and found:
- The vast majority of engagements happen **shortly after** an ad is served.
- Only a small portion of valid events arrive later in the rest of the look-back window.

📄 From the source: That suggested a “hot/cold” split:
- Keep served events in **local Flink state** for the early part of the window (“hot”).
- After that, rely on an **external storage** (“cold”) for the remainder of the look-back window.

📄 From the source: The expected behavior:
- Most joins hit local state (fast).
- A small fraction pay the cost of an external read.

📄 From the source: Implementing tiered state required two decisions:
- How to implement the **custom state lifecycle**.
- Which external storage to use and how to populate it.

##### Custom state lifecycle in Flink

📄 From the source: The original implementation could be expressed as an **interval join**: join engagement events to served events within the look-back window. Interval join implies “keep the served event in state for the full window”.

📄 From the source: Tiering requires “keep in local state only for the beginning of the window”, so interval join no longer fit.

📄 From the source: They implemented the join using **`KeyedCoProcessFunction`**:
- It joins two keyed streams (served, engagement).
- It manually manages state lifecycle using **event-time timers**.

📄 From the source: When a served event arrives, AEV:
- Stores it in state.
- Stores another state variable indicating availability.
- Creates **two timers**:
  - One timer for when the served event should **expire from local state**.
  - One timer for the **end of the look-back window**.

📄 From the source: When an engagement arrives:
- If the served event is available in local state, both events continue through the pipeline.
- If the served event is still considered “available” but is no longer in local state, they pass just the engagement downstream; the next operator retrieves the served event from external storage using **Flink Async I/O**.

##### Integrating external storage

📄 From the source: For reads, they quickly settled on **Async I/O** for retrieval.

📄 From the source: For writes (populating external storage), they considered:
- An external app that consumes Kafka and writes to storage.
- Writing to storage from inside the Flink job.

📄 From the source: External writer seems simple, but synchronization is hard:
- If the external writer lags or fails, AEV could process ahead and then drop valid engagements because the served event isn’t in external storage when local state expires.

📄 From the source: Because AEV already consumes served events, they chose to **write to external storage within Flink**:
- It may reduce throughput (extra writes inside the job).
- It eliminates “two apps must stay in sync” complexity.
- Any storage slowdowns propagate naturally via Flink **backpressure**.

##### Choosing the storage system (Redis vs Cassandra)

📄 From the source: Access pattern for served events is by ID, so the external system is effectively a **key-value store**:
- Write-heavy: every served event must be written.
- Read-light: only a small subset will be read (those engagements arriving “late”).

📄 From the source: They first considered **Redis** (fast in-memory KV, lots of in-house expertise), but running a **multi‑TB Redis cluster** was too expensive.

📄 From the source: They chose **Apache Cassandra** instead, then built a prototype using the Cassandra Java Driver and worked with the storage team to productionize it.

##### Cassandra configuration choices

📄 From the source: Workload characteristics:
- Reads fetch a single served event **in full**; all fields are needed.
- Events expire based on event time; events around the same time expire around the same time.

📄 From the source: Schema:
- `id` (bigint, primary key)
- `ad_served_event` (blob)

📄 From the source: They store the entire served event serialized into a `blob`:
- Avoids schema changes as upstream payload evolves.

📄 From the source: Expiration:
- Set a **TTL** that is “well beyond” the look-back window to tolerate processing delays.
- Set `gc_grace_seconds = 0` (instead of default 10 days) to remove expired data promptly and reduce disk.
- Use **TimeWindowCompactionStrategy** (TWCS) because data is time-series-like: no updates, chronological arrival.

##### Reducing network cost: availability-zone aware retries and routing

📄 From the source: Infra layout:
- AEV runs in a Reddit-managed **Kubernetes** cluster (AWS).
- Cassandra runs on dedicated **EC2** instances (AWS).
- Cassandra is deployed across **three availability zones**, with each zone containing a full copy of the dataset.

📄 From the source: Out of the box, the system performed well with:
- Flink Async I/O **capacity** to cap in-flight async requests.
- Cassandra Java Driver **concurrency-based throttling**.
- Retries: Cassandra driver per-request retries + Async I/O overall retry behavior.

📄 From the source: Main improvement area was **networking cost**.
- The driver would contact a correct replica, but not always a replica in the same AZ as the task manager.
- Cross-AZ traffic cost was non-trivial.

📄 From the source: They built a custom retry/routing policy with goals:
- Prefer nodes in the same availability zone.
- Send the request to a different node on each attempt.
- Exponential backoff after each attempt.
- Retry metrics tracking.

📄 From the source: Neither Async I/O alone nor the driver alone could meet all goals:
- Async I/O supports exponential backoff but doesn’t expose attempt count (needed for metrics and node rotation).
- Driver retry policies didn’t include exponential backoff.

📄 From the source: Their custom solution:
- Determine the task manager AZ via **Instance Metadata Service**.
- In the driver, mark nodes in the same AZ as “local” using a custom **NodeDistanceEvaluator**.
- Implement a custom **LoadBalancingPolicy** (based on `DefaultLoadBalancingPolicy`) to produce an ordered list of nodes, preferring local replicas.
- Implement exponential backoff in the Cassandra client by iterating through the node list across retries.

📄 From the source: Result:
- Reduced network cost.
- Improved **P99 write latency by >50%**.

##### Testing and production results

📄 From the source: They stood up a production-sized staging cluster and fed it production-level simulated traffic:
- Verified resource utilization and key metrics like checkpoint sizes/durations compared favorably to the existing cluster.

📄 From the source: Performance test:
- Took a **savepoint**.
- Suspended the cluster.
- Restored from the savepoint after **two hours** (simulating extreme failure).
- Measured time to recover and message/bytes processed rates.
- Goal: **2× peak traffic** processing speed.
- Final implementation **comfortably met** the goal.

📄 From the source: Deployment results:
- Tiered state storage had been running in production for **nearly a year**.
- No major issues attributable to the feature.
- Cassandra was “rock solid” with two minor issues due to AWS hardware (short performance degradation until node swap).
- On launch, they reduced AEV memory allocation by **over a third**.
- Cost savings nearly offset the cost of the Cassandra cluster.

📄 From the source: After reducing state size and cost, they shifted focus to operational issues.

### Challenge 2: Sensitivity to infra maintenance (Kubernetes disruptions)

📄 From the source: AEV runs on Kubernetes using the official **Apache Flink Kubernetes Operator**.

📄 From the source: When a task manager pod is terminated, Flink must do work to maintain delivery guarantees:
- Stop/cancel ongoing checkpoints and pause the application.
- Provision a new task manager pod.
- Restore from the most recent completed checkpoint by pulling state from **S3**.

📄 From the source: Restore time depends on job size and state size; for larger jobs it can take **minutes**.

📄 From the source: Rolling Kubernetes maintenance (e.g., version upgrades) caused **large latency spikes** for AEV.

📄 From the source: First improvements:
- Flink config `slotmanager.redundant-taskmanager-num` to provision extra task managers (so recovery doesn’t wait on pod startup).
- Flink config `state.backend.local-recovery` to let pods read duplicated local state files instead of pulling full state from S3.
- Introduced a **PodDisruptionBudget (PDB)** for task pods.

📄 From the source: These helped for small numbers of lost pods, but larger interruptions still caused increasing latency.

📄 From the source: They investigated deeper and found two key observations:
- If a task pod receives **SIGTERM** while a checkpoint is in progress, that checkpoint is immediately cancelled.
  - This hurts AEV because checkpoints are big; on average they took **near a minute** to complete.
- Kubernetes marked pods “ready” immediately on startup, even if the task manager hadn’t registered with the Flink job manager.

📄 From the source: The second observation caused a subtle failure mode:
- Flink’s job manager metric showed fewer registered task managers (job not healthy).
- Kubernetes considered many pods “ready”.
- The PDB was still respected, so terminations continued even though Flink didn’t have enough task managers to run AEV properly.

📄 From the source: Their fix was to plug into the Kubernetes pod lifecycle using:
- **PreStop hook**: a script that blocks termination until there is **no ongoing checkpoint**, using the job manager API.
- **Startup probe**: delays pod readiness until:
  - it registers with the job manager, and
  - it participates in at least one successful checkpoint.

📄 From the source: With these changes (and PDB), AEV could withstand full cluster restarts much better:
- They observed one AEV restart (a larger spike), but they stayed within their **15-minute target** for the duration of maintenance.

### Conclusion

📄 From the source: AEV is now in a good place for future growth, with knobs to tune. Roadmap ideas include:
- Better autoscaling to reduce cost.
- Upgrading to newer Flink versions.

📄 From the source: This was cross-functional across Ads Measurement, Ads Data Platform, and Infra Storage, with help tuning Cassandra performance.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Apache Flink | A stream processing engine that runs long-lived jobs, maintains state, and provides checkpoint-based recovery. |
| Ad Events Validator (AEV) | Reddit’s Flink job that validates/enriches ad engagement events by joining them to earlier served-ad events. |
| Ad served event | An event emitted when an ad is shown, used as the “left side” of joins for later engagements. |
| Engagement event | A user action (click, view, etc.) that must be validated by matching it to a served-ad event. |
| Look-back window | The time interval after an ad is served during which engagements can still match and be considered valid. |
| Enrichment | Adding fields from the served-ad event to the engagement event to form a validated engagement event. |
| Invalid traffic | Suspected fraudulent/bot traffic that should be filtered out during validation. |
| Kafka topic | A durable log stream used here as the ingestion and output mechanism for events. |
| Join (stream join) | Combining two event streams by a shared key (e.g., ad ID) and time constraints. |
| Flink state | Per-key data stored by Flink operators so future events can be processed with historical context. |
| State backend | Flink’s storage layer for operator state (in-memory, RocksDB, etc.), impacting performance and cost. |
| `HashMapStateBackend` | A Flink state backend that stores state in the JVM heap (fast but memory-expensive at scale). |
| `EmbeddedRocksDBStateBackend` | A Flink backend that stores keyed state in embedded RocksDB (reduces heap use, supports large state). |
| RocksDB | An embedded LSM-tree key-value store used by Flink to persist large keyed state locally. |
| Memory-backed volume | A storage volume backed by memory (or memory-optimized storage) to speed up RocksDB access. |
| Checkpoint | A consistent snapshot of Flink state that enables recovery after failure. |
| Checkpoint timeout | The maximum allowed duration for a checkpoint attempt before it’s considered failed (15 minutes in AEV). |
| SLA | A service-level target, here impacted when failures/timeouts cause the pipeline to backtrack too far. |
| Task manager | Flink’s worker process (runs tasks/operators) and the unit that is scaled and restarted on Kubernetes. |
| Job manager | Flink’s coordinator process that manages scheduling, checkpoints, and task manager registration. |
| S3 | Object storage used to store completed checkpoint state snapshots for recovery. |
| Backpressure | A flow-control mechanism where a slow downstream operator/storage causes upstream operators to slow down. |
| Interval join | A Flink operator that joins streams within a time interval, implying state retention for the interval. |
| `KeyedCoProcessFunction` | A Flink function that processes two keyed streams and lets you manage state and timers manually. |
| Event time | Time embedded in the event payload, used for correctness with out-of-order arrivals (vs processing time). |
| Event-time timer | A timer that triggers when the event-time clock for a key passes a timestamp, used to expire state. |
| Async I/O | Flink’s pattern for issuing non-blocking external requests (e.g., DB reads) without stalling operators. |
| Async I/O capacity | A limit on how many async requests can be in-flight, used to protect external systems. |
| Tiered state storage | Keeping “hot” state locally in Flink, while “colder” state is stored externally and fetched on demand. |
| Apache Cassandra | A distributed database used here as an external key-value store for served-ad events. |
| Partition (Cassandra) | A unit of data distribution identified by a partition key; here one served-ad event per partition. |
| Primary key | The unique identifier used to read/write served events; `id` in their schema. |
| `blob` column | A Cassandra column storing serialized bytes; used to store the full served-event payload without schema churn. |
| TTL | Per-row expiration time; Cassandra automatically expires served events after a configured time. |
| `gc_grace_seconds` | Cassandra setting controlling how long tombstones are kept before compaction can purge them; set to 0 here. |
| TimeWindowCompactionStrategy (TWCS) | Cassandra compaction policy optimized for time-series-like data and TTL expiration. |
| Cassandra Java Driver | Client library used by AEV to write/read served events from Cassandra. |
| Concurrency-based throttling | Driver feature that caps outstanding requests to avoid overloading the cluster. |
| Availability zone (AZ) | An AWS fault domain; cross-AZ traffic can be costly and adds latency. |
| Instance Metadata Service (IMDS) | AWS metadata endpoint used here to discover the AZ the task manager is running in. |
| NodeDistanceEvaluator | Driver hook used to classify nodes as “local” vs “remote” based on distance (here, AZ). |
| LoadBalancingPolicy | Driver policy that selects which Cassandra nodes to query, and in what order. |
| Exponential backoff | Retry strategy where each retry waits longer than the last (to reduce load during problems). |
| P99 latency | The 99th percentile latency, used to quantify tail performance; improved >50% for writes. |
| Savepoint | A manually triggered Flink state snapshot used for controlled stop/resume and migration testing. |
| Apache Flink Kubernetes Operator | The Kubernetes operator that manages Flink deployments, scaling, and restarts. |
| PodDisruptionBudget (PDB) | Kubernetes policy limiting how many pods can be voluntarily disrupted at once. |
| SIGTERM | Termination signal sent to a container; can interrupt checkpoints and trigger recovery. |
| PreStop hook | Kubernetes hook run before a pod terminates; used here to delay termination until checkpoints finish. |
| Startup probe | Kubernetes probe that gates readiness; used here to avoid marking task managers ready too early. |
| `slotmanager.redundant-taskmanager-num` | Flink config to pre-provision extra task managers for faster recovery. |
| `state.backend.local-recovery` | Flink config to recover from local copies of state when possible instead of remote S3. |

## TL;DR (5 bullets max)

- **AEV is a Flink job** that joins ad served events with later engagement events inside a look-back window, emits validated engagement events, and feeds Kafka downstream.
- **Multi‑TB state** caused checkpoint timeouts (15 min), slow restarts (minutes pulling from S3), scaling limits, and high cost (hundreds of CPUs, tens of TB RAM).
- Reddit got big wins by **shrinking payloads (90% bytes-out)** via targeted allowlist field filtering, enabling **-25% CPU** and **> -60% memory**.
- They further reduced Flink state with **tiered state storage**: keep “hot” served events in Flink briefly, then offload to **Cassandra** and fetch via **Async I/O** for late engagements.
- Operationally, they reduced maintenance pain by integrating with **Kubernetes lifecycle** (PreStop + startup probes) so checkpoints aren’t cancelled mid-flight and pods aren’t marked ready prematurely.

## 1. Prerequisites — concepts you need first

### Event time, out-of-order data, and why timers exist

**What it is:** Event time is the timestamp inside the event (when the click happened), not when Flink happens to receive it. Timers let you run code “when event time passes X”.

**Why it matters here:** AEV’s look-back matching is defined relative to when the ad was served and when engagement happened. Using event time prevents “late arriving” Kafka messages from being treated incorrectly.

**How it works (tiny example):** If a served event has `served_at=10:00:00` and the look-back is 60 minutes, then any engagement with `event_time ∈ [10:00:00, 11:00:00]` should match, even if it arrives at 11:05 due to delays. An **event-time timer** can fire at 11:00 to say “after this, stop accepting matches”.

### Flink state, keyed state, and why it gets huge

**What it is:** Flink state is data kept across events. **Keyed state** means “state per key”, like “per ad ID”.

**Why it matters here:** To match engagements to served ads, AEV needs to remember served events until engagements arrive, which means storing a served-event payload per ad ID for the look-back window.

**How it works (tiny example):** If AEV keys by `ad_id`, then for `ad_id=42` it stores `served_event(42)` in state. When a click for `ad_id=42` arrives later, it reads that state to enrich the click.

### Checkpoints and why large state hurts recovery and latency

**What it is:** Flink uses checkpoints to save consistent snapshots of state so it can restart without losing exactly-once processing progress (depending on configuration).

**Why it matters here:** Multi‑TB state makes checkpoints slow. During Kubernetes disruptions, cancelled or slow checkpoints force the job to restore from older checkpoints, increasing latency and risking SLA breaches.

**How it works (tiny example):** If a checkpoint takes 60 seconds on average and a pod is terminated at second 55, that checkpoint is cancelled, and recovery uses the previous checkpoint (maybe 2–3 minutes old). That “rewind” increases end-to-end processing latency.

### Interval join vs `KeyedCoProcessFunction` (and why you’d switch)

**What it is:** Interval join is a built-in join with a time window. `KeyedCoProcessFunction` is “manual mode”: you process both streams and control state + timers yourself.

**Why it matters here:** Interval join implies keeping served events in Flink state for the full look-back window. Tiered storage requires keeping them locally only for the first part of the window, so you need manual lifecycle control.

**How it works (tiny example):** In a `KeyedCoProcessFunction`, on served event you `state.put(served)` and register a timer for `served_at + local_hot_window` to evict local state, and a second timer for `served_at + full_lookback` to mark the join as expired.

### Async I/O and backpressure when calling external storage

**What it is:** Async I/O lets a Flink operator issue non-blocking external calls (like Cassandra reads) while still processing other events, up to a configured in-flight limit.

**Why it matters here:** Tiered storage depends on fetching served events from Cassandra for a minority of “late” engagements. If Cassandra slows down, Async I/O limits protect Cassandra and naturally propagate backpressure upstream.

**How it works (tiny example):** If Async I/O capacity is 1000 and Cassandra gets slow, those 1000 slots fill, the operator stops accepting new events, and upstream operators slow down instead of exploding Cassandra with unbounded parallel calls.

### Cassandra TTL and compaction (why expiration isn’t “delete”)

**What it is:** Cassandra TTL makes a row expire automatically, but cleanup is actually performed during compaction. Compaction strategy matters when most data ages out.

**Why it matters here:** Served events should disappear after the look-back window. Using TTL and a time-window compaction strategy reduces disk churn and avoids explicit deletes.

**How it works (tiny example):** If TTL is set to 2 hours, Cassandra marks the row expired after 2 hours. TWCS groups SSTables by time windows so old windows can be compacted and dropped efficiently.

### Kubernetes readiness vs “actually ready” for Flink

**What it is:** Kubernetes readiness is a generic signal (“can this pod accept traffic?”). Flink readiness is “has this task manager registered and successfully participated in checkpoints?”

**Why it matters here:** If Kubernetes marks task manager pods ready too early, PDBs allow further disruptions even when Flink doesn’t have enough registered workers, increasing downtime and latency.

**How it works (tiny example):** A startup probe can block readiness until the pod both registers with the job manager and completes a checkpoint, preventing rolling disruptions from outrunning Flink’s recovery capacity.

## 2. The problem

📄 From the source: AEV’s requirements look roughly like this:
- **Functional**
  - Validate and enrich engagement events by joining them to served-ad events.
  - Apply a standardized look-back window.
  - Filter suspected invalid traffic.
  - Write validated engagements to Kafka for downstream use.
- **Non-functional**
  - Near real-time output to reduce ad overdelivery and power real-time dashboards.
  - Meet SLAs even during failures and maintenance.
  - Scale with traffic and payload growth at reasonable cost.

📄 From the source: The previous architecture (Flink-only state for the full look-back, with growing payloads) broke down because:
- State grew to **multi‑TB**, making checkpoints and recovery too slow.
- Checkpoint timeouts caused too much backtracking (SLA breaches).
- Horizontal scaling hit limits; it became expensive to keep up (hundreds of CPUs, tens of TB RAM).
- Kubernetes maintenance amplified these issues because pod terminations triggered checkpoint cancellation and slow restore cycles.

📄 From the source: So they needed a design that:
- Reduces the bytes in state (field filtering).
- Reduces how much state must live inside Flink (tiering).
- Makes restarts and maintenance less disruptive (lifecycle hooks, recovery tuning).

## 3. The solution at a glance

```mermaid
flowchart LR
  subgraph Kafka
    S["ad_served_events topic"] --> AEV
    E["engagement_events topic"] --> AEV
    AEV --> V["validated_engagement_events topic"]
  end

  subgraph Flink["Flink job: Ad Events Validator (AEV)"]
    AEV["Sources + operators"]
    FF["Field filtering (allowlist)"]
    W["Write served event to Cassandra (tiered state)"]
    J["KeyedCoProcessFunction join, hot local state + timers"]
    L["Async I/O lookup from Cassandra (cold state)"]
    F["Invalid traffic filtering + enrichment"]
  end

  subgraph Cassandra["External state (Cassandra)"]
    C["Table: id -> ad_served_event blob (TTL)"]
  end

  S --> FF --> W --> J --> F --> V
  E --> J
  W --> C
  L --> C
  J --> L
```

In simple terms: Reddit shrank what they store (field filtering) and changed *where* they store it (hot state in Flink, cold state in Cassandra). Late engagements fetch the served event asynchronously. Operationally, they tuned Flink recovery and used Kubernetes hooks so maintenance doesn’t constantly cancel checkpoints or mark pods ready too early.

## 4. How it works — step by step

We’ll use one running example all the way through.

💭 Assumption / hypothetical: Look-back window is **60 minutes**. Hot-local window is **5 minutes** (the post does not state a number; the mechanism works for any split).

**Running example data**

💭 Assumption / hypothetical: Served event (keyed by `ad_id=42`):
- `ad_id=42`
- `served_at=10:00:00`
- `campaign_id=7`
- `creative_id=99`
- `user_id=abc`
- `big_fields=...` (large nested fields, mostly filtered out)

💭 Assumption / hypothetical: Engagement events:
- `click(ad_id=42, event_time=10:02:30)` (early)
- `view(ad_id=42, event_time=10:40:00)` (late but still within look-back)
- `click(ad_id=42, event_time=11:10:00)` (too late, should not validate)

### End-to-end flow (numbered)

1. **Ingest**: AEV consumes served events and engagement events from Kafka.
2. **Filter fields** (served stream): AEV applies an allowlist that keeps only fields that downstream consumers actually use.
3. **Write to external store** (served stream): AEV writes the filtered served event to Cassandra with a TTL long enough to cover the look-back and delays.
4. **Hot join path** (served + engagement):
   - When the served event arrives, AEV stores it in local Flink state and sets timers:
     - `t_hot_evict = served_at + 5m`
     - `t_lookback_end = served_at + 60m`
5. **Process engagement**:
   - If engagement arrives before `t_hot_evict`, join from local Flink state (fast).
   - If engagement arrives after `t_hot_evict` but before `t_lookback_end`, pass engagement to the async lookup operator.
6. **Cold join path**:
   - Async operator queries Cassandra by `ad_id`.
   - If found, it enriches/joins and emits a validated engagement event.
7. **Invalid traffic and remaining validation**:
   - Apply suspected-invalid-traffic filtering and remaining business rules.
8. **Output**: Write validated engagement events to an output Kafka topic.
9. **Expiration**:
   - After `t_hot_evict`, local Flink state is cleared to keep local state size bounded.
   - After `t_lookback_end`, the pipeline stops considering engagements for that served event valid.
   - Cassandra TTL expires the served event later (and compaction removes the data).

### Sequence diagram for early vs late engagement

```mermaid
sequenceDiagram
  participant K as Kafka
  participant F as Flink AEV
  participant S as Hot state (Flink)
  participant C as Cassandra

  K->>F: served_event(ad_id=42, served_at=10:00)
  F->>F: field_filter_allowlist()
  F->>C: write(id=42, blob, TTL)
  F->>S: put state[42]=served_event
  F->>F: register timer hot_evict=10:05
  F->>F: register timer lookback_end=11:00

  K->>F: engagement(click, ad_id=42, t=10:02)
  F->>S: get state[42]
  S-->>F: served_event
  F->>F: validate + enrich
  F-->>K: emit validated_engagement

  K->>F: engagement(view, ad_id=42, t=10:40)
  F->>S: get state[42]
  S-->>F: none (evicted)
  F->>C: async_read(id=42)
  C-->>F: served_event blob
  F->>F: validate + enrich
  F-->>K: emit validated_engagement
```

## 5. Deep dive — internals

### Field filtering with a targeted allowlist

In simple terms: They stopped carrying “everything the upstream event contains” and instead carried “only what downstream actually uses”, down to nested sub-fields.

📄 From the source: They found most fields weren’t used by consumers, including some of the largest fields, and chose targeted allowlist filtering.

**Why sub-field (targeted) filtering matters**

If the payload has a large nested object but consumers need only one field, top-level allowlisting still retains the whole nested object. Targeted filtering lets you keep just what you need.

💭 Assumption / hypothetical: Suppose a served event has this shape (simplified):

| Field | Size |
|---|---:|
| `ad_id` | 8 B |
| `served_at` | 8 B |
| `campaign` object | 200 B |
| `debug_context` object | 50 KB |
| `targeting_snapshot` object | 150 KB |

If consumers only need `campaign.id` and `creative.id`, a targeted allowlist can drop the 200 KB of `debug_context` + `targeting_snapshot`. That is the “bytes out” win the blog reports.

**Implementation sketch (conceptual)**

💭 Assumption / hypothetical: Allowlist as “field paths”:

| Allowlisted path | Example |
|---|---|
| `ad_id` | keep |
| `served_at` | keep |
| `campaign.id` | keep |
| `creative.id` | keep |

Then the filter is “project the original JSON/Avro/protobuf down to these paths and re-serialize”.

📄 From the source: They accepted that allowlist means new fields require a deploy, but field additions were infrequent and smaller state made deployments less disruptive.

### Tiered state storage: hot in Flink, cold in Cassandra

In simple terms: Keep served events locally only for the “early” slice where most engagements arrive. For the “late” slice, fetch the served event from Cassandra only when needed.

📄 From the source: This was motivated by the timing distribution: most engagements happen shortly after serve.

#### Recreated architecture diagram: original vs tiered

```mermaid
flowchart TD
  subgraph Original["Original AEV (all state in Flink for full look-back)"]
    OS["Served events source"] --> OJ["Interval join (look-back window)"]
    OE["Engagement events source"] --> OJ
    OJ --> OUT1["Validated engagements -> Kafka"]
    OJ ---|"multi-TB keyed state"| OST["Flink state backend (RocksDB)"]
  end

  subgraph Tiered["Tiered AEV (hot local + cold external)"]
    TS["Served events source"] --> TF["Field filtering"]
    TF --> TW["Write served event to Cassandra (TTL)"]
    TE["Engagement events source"] --> TJ["KeyedCoProcessFunction join + timers"]
    TW --> TJ
    TJ -->|"hot path"| THS["Hot keyed state (short retention)"]
    TJ -->|"cold path"| AL["Async I/O lookup (Cassandra read)"]
    AL --> OUT2["Validated engagements -> Kafka"]
    TW --> CASS["Cassandra: id -> blob (TTL, TWCS)"]
    AL --> CASS
  end
```

#### Why `KeyedCoProcessFunction` fits the tiered design

In simple terms: Interval join gives you a fixed “keep state until window ends” lifecycle. The tiered design needs two lifecycles: keep locally until hot window ends, but treat it as “still valid” until the look-back ends.

📄 From the source: Their approach uses:
- One state value for the served event (local copy).
- One state value for “availability” (so you know the key is still in window even if local copy is evicted).
- Two event-time timers:
  - Hot eviction timer.
  - Look-back end timer.

**Worked pseudo-state machine (per `ad_id`)**

💭 Assumption / hypothetical:
- `served` state: either “present” (hot) or “absent”.
- `available_until` state: timestamp `served_at + lookback`.

Per `ad_id`:
- On served event:
  - `served = payload`
  - `available_until = served_at + lookback`
  - register `timer_hot_evict = served_at + hot_window`
  - register `timer_lookback_end = served_at + lookback`
- On hot eviction timer:
  - clear `served` (shrink local state)
- On engagement event at time `t`:
  - if `t > available_until`: drop / mark invalid
  - else if `served` present: hot join
  - else: async lookup in Cassandra and then join

This matches what the blog describes in words.

### Populating external state inside Flink vs an external writer

In simple terms: Writing from Flink avoids a hard-to-operate “two pipelines must be perfectly synchronized” problem.

📄 From the source: If an external writer lags, AEV could expire local state and then be unable to find the served event in Cassandra, dropping valid engagements.

```mermaid
flowchart LR
  subgraph A["Option A: external writer (sync risk)"]
    AKS["Kafka served events"] --> AEXT["External writer"]
    AEXT --> ACAS["Cassandra"]
    AKE["Kafka engagement events"] --> AAEV["AEV join + timers"]
    AKS --> AAEV
    AAEV -->|"late engagement needs served event"| ACAS
    AEXT -. "writer lag or outage, served missing" .-> AAEV
  end

  subgraph B["Option B: write inside AEV (backpressure couples correctness)"]
    BKS["Kafka served events"] --> BWRITE["AEV write operator"]
    BWRITE --> BCAS["Cassandra"]
    BKE["Kafka engagement events"] --> BJOIN["AEV join + timers"]
    BKS --> BJOIN
    BWRITE -->|"shared pipeline backpressure"| BJOIN
    BJOIN -->|"late engagement lookup"| BCAS
  end
```

**Why “in-Flink write” composes well with backpressure**

If Cassandra gets slow:
- The write operator slows.
- That slows the whole pipeline.
- Engagement processing won’t run far ahead of served events being persisted externally.

That automatic coupling is precisely what you want to avoid silent correctness loss.

### Cassandra schema and expiration mechanics

In simple terms: One row per served event, keyed by ID, with the whole payload stored as bytes and a TTL so it expires automatically.

📄 From the source: Schema:
- `id` bigint primary key
- `ad_served_event` blob

**Worked example: one row and its lifecycle**

💭 Assumption / hypothetical: Suppose:
- Look-back window = 60 minutes
- TTL in Cassandra = 120 minutes (i.e., “well beyond” look-back)

Then a served event for `id=42` might look like:

| Column | Value (example) |
|---|---|
| `id` | `42` |
| `ad_served_event` | `0x…` (serialized bytes of the served payload) |
| TTL | 120 minutes |

And its time lifecycle is:

```
served_at=10:00
  |-- hot window (local Flink state) --|------------- cold window (Cassandra fetch) -------------|
  10:00                             10:05                                                11:00
  |----------------------------------- look-back valid ----------------------------------------|
  |---------------------------------------------- TTL ----------------------------------------------|
                                                                                               12:00
```

**Why store the payload as `blob`**

📄 From the source: It avoids schema changes as upstream payload evolves.

🧠 Engineering knowledge: The tradeoff is that Cassandra can’t filter/project sub-fields server-side, but AEV doesn’t need that here (reads fetch the full served event).

**TTL + TWCS + `gc_grace_seconds=0`**

📄 From the source: They set:
- TTL “well beyond” the look-back window.
- TWCS compaction.
- `gc_grace_seconds=0`.

🧠 Engineering knowledge: With TTL, Cassandra creates tombstones when data expires. Compaction later drops fully expired data. Setting `gc_grace_seconds=0` can reduce disk usage and speed reclaim, but it requires careful operational discipline (e.g., repairs and consistency model considerations) because tombstones are also part of how Cassandra resolves deletes across replicas. The blog doesn’t detail those tradeoffs; it only states the configuration choice.

### Async I/O reads: controlling load and tail latency

In simple terms: Late engagements trigger external reads, so you must cap and throttle those reads to protect Cassandra and keep tail latency predictable.

📄 From the source: They used:
- Async I/O **capacity** to prevent overloading Cassandra.
- Cassandra Java Driver **concurrency throttling**.
- Driver retries + Async I/O overall retry behavior.

**Capacity tradeoff table (intuition)**

💭 Assumption / hypothetical:

| Async I/O capacity | What happens when Cassandra slows | Typical failure mode |
|---:|---|---|
| 10 | Backpressure kicks in quickly, protecting Cassandra | Pipeline throughput drops sharply |
| 100 | More buffering of short hiccups, still bounded | Tail latency can rise before backpressure dominates |
| 1000 | Acts like a big “queue” of in-flight calls | Cassandra can be stressed, retries amplify load |

**A small “capacity” calculation**

💭 Assumption / hypothetical:
- Peak engagements = 5,000 events/s.
- Late fraction = 2% (most are early).
- Late lookups = 100 lookups/s.
- P99 Cassandra read latency = 50 ms.

Then expected in-flight reads at steady state are roughly:
\[
100 \text{ req/s} \times 0.05 \text{ s} = 5 \text{ in-flight}
\]

So an Async I/O capacity of, say, 100 would provide headroom for bursts while still keeping a hard cap.

### Availability-zone aware retry and routing policy

In simple terms: If you always talk to the “nearest” replica (same AZ), you reduce cross-AZ network cost and often improve tail latency.

📄 From the source: Their problem was that the driver didn’t reliably pick same-AZ replicas, creating significant network cost.

#### Recreated “policy stack” diagram

```mermaid
flowchart LR
  TM["Task manager pod (AZ=A)"] --> IMDS["IMDS: discover AZ"]
  IMDS --> ND["NodeDistanceEvaluator: local vs remote"]
  ND --> LBP["LoadBalancingPolicy: ordered nodes (prefer local)"]
  LBP --> CL["Cassandra client retry loop"]
  CL -->|"attempt 1: local node"| N1["Cassandra node (AZ=A)"]
  CL -->|"attempt 2: next node"| N2["Cassandra node (AZ=B)"]
  CL -->|"attempt 3: next node"| N3["Cassandra node (AZ=C)"]
```

#### Why neither built-in retry layer was enough

📄 From the source:
- Async I/O supports exponential backoff but doesn’t expose attempt count (hurting metrics and per-attempt node selection).
- Driver retry policies lacked exponential backoff.

So they combined:
- Driver’s node selection facilities (distance + load balancing policy).
- Their own retry loop with exponential backoff and node rotation.

📄 From the source: Result was **>50% P99 write latency reduction** plus lower network cost.

### Testing: extreme recovery simulation

In simple terms: They rehearsed a “bad day” by stopping for hours and restoring, and required the system to catch up at 2× peak traffic.

📄 From the source: Their test:
- Take a savepoint.
- Suspend.
- Restore 2 hours later.
- Measure catch-up speed.
- Target: 2× peak processing.
- Outcome: comfortably met.

**Recreated test plan as a checklist**

| Step | Action | What you measure | Pass condition (from source) |
|---|---|---|---|
| 1 | Take a savepoint | Savepoint success + size | Savepoint completes |
| 2 | Suspend cluster | Downtime duration | 2 hours suspension simulated |
| 3 | Restore from savepoint | Restore time | Restore succeeds reliably |
| 4 | Run with backlog | Message + bytes processed rate | Processing speed \(\ge 2\times\) peak traffic |
| 5 | Observe stability | Checkpoint sizes/durations, resource utilization | Metrics compare favorably to existing cluster |

🧠 Engineering knowledge: This kind of test is valuable because it checks not only correctness, but also whether recovery throughput is sufficient to avoid an ever-growing backlog after an outage.

### Ops hardening for Kubernetes maintenance

In simple terms: Make Kubernetes disruptions “checkpoint-aware” and “Flink-ready-aware”.

📄 From the source: They used:
- `slotmanager.redundant-taskmanager-num` to have spare workers ready.
- `state.backend.local-recovery` to avoid pulling all state from S3.
- PDB to limit disruptions.
- PreStop hook to avoid killing pods during checkpoints.
- Startup probe to avoid marking pods ready before they register and checkpoint successfully.

#### Recreated mismatch diagram (conceptual)

```mermaid
flowchart TD
  subgraph K8S["Kubernetes view"]
    KR["Pods Ready = high"] 
    PDB["PDB allows more evictions"]
  end
  subgraph FlinkView["Flink view"]
    FR["Registered task managers = low"]
    H["Job unhealthy, can't run at full parallelism"]
  end
  KR --> PDB -->|"more terminations"| FR --> H
```

#### Why PreStop and startup probes help

📄 From the source:
- PreStop waits until there is **no ongoing checkpoint**, so you avoid cancelling a nearly-complete expensive checkpoint.
- Startup probe waits until the task manager registers and participates in a successful checkpoint, so Kubernetes disruptions don’t outrun Flink recovery.

## 6. Scaling & performance math

We’ll quantify the two big levers: payload size and state retention location.

### State size grows as: rate × retention × bytes per key

💭 Assumption / hypothetical:
- Served events rate \(r = 3{,}000\) events/s.
- Look-back \(w = 60\) minutes \(= 3{,}600\) s.
- Average served payload size \(b = 10\) KB (before filtering).

Then rough “raw bytes held” is:
\[
r \times w \times b = 3{,}000 \times 3{,}600 \times 10\text{KB} \approx 108\text{TB}
\]

🧠 Engineering knowledge: This back-of-envelope often overshoots or undershoots because real systems include compaction, key overhead, compression, and only a fraction of events are concurrently “in window” depending on key distribution. But it shows why multi‑TB state is plausible and why checkpoints become painful.

### Effect of field filtering

📄 From the source: Bytes-out reduced by **90%**.

If bytes scale roughly with payload size, then \(b\) shrinks by ~10×. In the rough equation above, that pushes 108 TB toward 10.8 TB. That magnitude reduction aligns with the source reporting **>60% memory** and **25% CPU** reductions (not 90% memory, because memory and CPU include overheads unrelated to payload bytes).

### Effect of tiered state storage

💭 Assumption / hypothetical: Hot-local window is 5 minutes out of a 60 minute look-back. Then the fraction of the window kept in Flink local state is:
\[
\frac{5}{60} \approx 8.3\%
\]

So even if total served data volume remains the same, local Flink state (and therefore checkpoint size and local recovery cost) can drop substantially by moving “cold” portions to Cassandra.

### Identify the real bottleneck

📄 From the source: The system bottlenecks were:
- Checkpoint duration/timeouts (15-minute timeout; near-minute average checkpoint duration mentioned later).
- Restart recovery time (minutes reading from S3).
- Cost of task manager CPU/RAM.

🧠 Engineering knowledge: These are all downstream of “state bytes”. Field filtering attacks bytes directly; tiering reduces bytes stored in Flink; and k8s lifecycle hooks reduce the cost of disruptions by avoiding checkpoint cancellation and ensuring readiness aligns with Flink health.

### What changes at 10× / 100× scale

- **10× event rate**
  - Field filtering continues to scale linearly with volume: the per-event bytes saved remain a fixed fraction.
  - Tiered storage becomes more valuable because local state growth is bounded by hot window, not full look-back.
  - Cassandra write throughput must scale with served events (write-heavy), but reads should remain small if “late fraction” stays small.
- **100× event rate**
  - You must validate Cassandra capacity and cost. The design shifts from “Flink-only expensive” to “Cassandra + Flink more balanced”, but Cassandra can become the dominant cost if sized for writes.
  - Tail latency becomes the limiting factor: async read/write backpressure and retry behavior dominates P99/P999.
  - Operational discipline (repairs, compaction, node swaps) becomes critical because TTL workloads can create heavy compaction and tombstone pressure.

## 7. Design decisions & alternatives

### Comparison table

| Decision point | Options | Why Reddit chose what they chose (from source) | Key tradeoffs |
|---|---|---|---|
| Shrink payload fields | Allowlist vs denylist | 📄 Allowlist prevents sudden payload growth from upstream changes. | Allowlist requires deploys to add fields; denylist is operationally easier but risks state blow-ups. |
| Filter granularity | Top-level vs sub-field | 📄 Targeted sub-field filtering delivered most savings. | More engineering complexity: must project nested structures safely. |
| Keep state in Flink | All in Flink vs tiered | 📄 Multi‑TB state made checkpoints/restarts/cost painful. | Tiering adds external dependency and operational surface area. |
| External state store | Redis vs Cassandra | 📄 Redis multi‑TB cluster was too expensive; Cassandra fit write-heavy KV. | Redis simpler/faster for reads but costly at TB scale; Cassandra needs careful tuning (TTL/compaction). |
| Populate external store | External writer vs in-Flink write | 📄 External writer introduces sync risk; in-Flink write leverages backpressure. | In-Flink write adds load to the Flink job and may reduce throughput. |
| Join operator | Interval join vs `KeyedCoProcessFunction` | 📄 Interval join couldn’t express hot eviction + full look-back validity. | `KeyedCoProcessFunction` is more complex and easier to get wrong without good tests. |
| Cross-AZ routing | Default driver vs AZ-aware policy | 📄 Default routing caused network cost; custom policy reduced cost and improved P99 by >50%. | Custom code must be maintained and validated during driver upgrades. |

### When you’d choose a different approach

- If your look-back window is tiny and state remains small, **plain Flink state + interval join** might be simplest.
- If “late fraction” is high (many engagements arrive late), tiering reads could dominate and you might need:
  - larger hot window, or
  - caching, or
  - a different external store strategy.
- If you already operate an affordable low-latency in-memory store, **Redis** can simplify reads, but multi‑TB retention can be costly.
- If you can tolerate eventual consistency and slightly stale joins, a different architecture (e.g., “serve + engagement both written to external store; join externally”) might reduce Flink complexity, but changes correctness and latency characteristics.

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Checkpoint timeouts | Flink checkpoint metrics, timeout alerts | Backtracking, SLA breaches | Tune state size, increase checkpoint resources, tier/field-filter | Reduce bytes (filtering), reduce local state (tiering), avoid cancelling checkpoints mid-flight |
| Task manager pod terminated during checkpoint | Pod events + checkpoint cancellations | More rollback than necessary, latency spike | Restart from last completed checkpoint | 📄 PreStop hook to wait for checkpoint completion |
| Kubernetes marks pod ready before Flink registration | K8s readiness vs Flink registered TM metrics mismatch | PDB allows more evictions, job unhealthy | Delay further disruptions until registered | 📄 Startup probe gating readiness on registration + successful checkpoint |
| Cassandra node hardware issue | Cassandra node alerts, increased latency/errors | Slower reads/writes, backpressure | Swap node, rebalance | Multi-AZ replicas, throttling, retries |
| Cassandra slowdowns / overload | Increased request latency, throttling metrics | Async I/O fills, pipeline slows | Backpressure, retries, scale Cassandra | Async I/O capacity limit, driver throttling, staged load testing |
| Cross-AZ traffic cost spike | Cloud network cost monitoring, increased latency | Higher cost, worse tail latency | Route to local replicas, adjust policies | 📄 AZ-aware routing/retry policy |
| Missing allowlisted field requested by consumer | Consumer errors, schema mismatch reports | Downstream breakage | Add field + deploy | Consumer review process, change management |
| Timer / event-time skew bugs | “Late” events unexpectedly dropped, counters | Data loss or overcount | Fix timer logic, replay from Kafka | Clear event-time semantics, tests with out-of-order events |
| Cassandra TTL mis-sized | Reads miss served event, or disk grows | Data loss (if TTL too small) or high cost (too big) | Adjust TTL, re-test | “Well beyond” look-back TTL, validate with delay distributions |

## 9. Critical evaluation

- **Strength: bytes-first thinking.** 📄 The 90% bytes-out reduction is a textbook “attack the root cause” fix for state-heavy stream processing.
- **Strength: correctness-aware tiering.** 📄 Writing external state from inside Flink avoids a hard distributed synchronization problem.
- **Strength: ops maturity.** 📄 PreStop + startup probes show they treated Kubernetes as part of the distributed system, not just a deployment substrate.

- **Risk: blob payloads limit observability and evolution.** 🧠 Storing whole payloads as blobs makes it harder to debug or partially project fields later. It’s fine for “fetch whole thing by id”, but it can make ad-hoc investigations harder.
- **Risk: `gc_grace_seconds=0` requires discipline.** 🧠 This choice can be safe in specific TTL-heavy patterns, but it can also be dangerous if you rely on repair semantics or if there are unexpected write patterns. The blog doesn’t detail the guardrails.
- **Risk: custom driver policies can rot.** 🧠 Custom load-balancing/retry logic is powerful but must be maintained across driver and infrastructure changes, with careful metrics to ensure it still behaves as intended.

**Potential improvements (hypothetical)**

💭 Assumption / hypothetical:
- Add a small cache for “recently cold” served events (e.g., tiny local cache keyed by id) to reduce Cassandra reads if late events cluster.
- Use adaptive hot window sizing based on observed engagement timing distribution (increase hot window if late fraction increases).
- Formalize “data-loss budget” with end-to-end counters comparing served→validated rates across hot/cold paths.

## 10. Interview angle (Staff / Principal)

### How to present this design

Explain it as a three-part story:
- **State bytes are the enemy**: big payloads × big windows → multi‑TB state → slow checkpoints and expensive recovery.
- **Two levers**: (1) shrink payload bytes (allowlist filtering), (2) reduce what lives in Flink by tiering state.
- **Operational excellence**: make Kubernetes disruptions checkpoint-aware and readiness aligned with Flink health.

### Follow-up questions (with model answers)

**Q1: Why not just scale up Flink resources?**
<details><summary>Answer</summary>
📄 From the source: They already scaled to several hundred CPUs and tens of TB RAM and hit a plateau (checkpointing, recovery, cost). 🧠 Scaling doesn’t fix that checkpoint and recovery costs grow with state bytes; you need to reduce bytes or change the architecture.
</details>

**Q2: What correctness risks does tiered state storage introduce?**
<details><summary>Answer</summary>
The key risk is “engagement arrives after hot eviction but before the served event is present externally”. 📄 From the source: they avoided this by writing to external storage inside Flink, so backpressure couples the two. You must also choose TTL safely “well beyond” the look-back to handle delays.
</details>

**Q3: Why did interval join stop working, and what did `KeyedCoProcessFunction` enable?**
<details><summary>Answer</summary>
Interval join retains state for the whole window. Tiering needs two lifetimes: short local retention and longer logical availability. `KeyedCoProcessFunction` gives manual state + event-time timers so you can evict locally while still accepting late engagements via an external lookup.
</details>

**Q4: How do you protect Cassandra from a thundering herd of lookups?**
<details><summary>Answer</summary>
📄 From the source: Use Flink Async I/O capacity limits plus Cassandra driver throttling and retries. 🧠 Also add metrics on in-flight requests, timeouts, and backpressure to detect overload early.
</details>

**Q5: Why does Kubernetes readiness mismatch matter for Flink?**
<details><summary>Answer</summary>
📄 From the source: Kubernetes can mark task manager pods ready before they register with the job manager. That makes the cluster appear healthy to PDB logic while Flink is still unhealthy, allowing more terminations and amplifying downtime. Startup probes that gate readiness on registration + checkpoint participation fix that mismatch.
</details>

**Q6: What’s the tradeoff of setting `gc_grace_seconds` to 0 with TTL data?**
<details><summary>Answer</summary>
🧠 It accelerates removal of expired data and reduces disk, but it can interact with replica repair and delete/tombstone semantics. You need to ensure operational procedures match the risk profile. The blog states the setting but doesn’t describe the full trade space, so in an interview you’d call out the need for careful validation.
</details>

### Common mistakes to watch for

- Treating state growth as “just add more memory” instead of reducing bytes and checkpoint cost.
- Implementing an external writer without strong sync guarantees, leading to correctness bugs.
- Letting async external calls be unbounded, which can take down the external store.
- Relying on Kubernetes readiness signals without aligning them to Flink’s actual health.

## 11. Key insights & reusable patterns

- **State bytes drive everything** in streaming systems: checkpoint size, restart time, cost, and operational fragility.
- **Allowlists are a safety valve** against upstream schema growth, at the cost of controlled deploys.
- **Tiering state works when access is skewed** (most hits are “hot”), and when you can accept a slower cold path.
- **Write external state where backpressure applies** (inside the same stream job) to avoid correctness drift.
- **Integrate with orchestrator lifecycle** (Kubernetes hooks) when stateful jobs meet frequent disruptions.

## 12. Common misconceptions

- “RocksDB state backend solves big state.”  
  RocksDB helps move state off heap, but checkpointing and recovery still scale with bytes.

- “Async I/O means external calls don’t affect throughput.”  
  Async I/O still hits limits (capacity, throttling). When external storage is slow, backpressure is expected and desired.

- “A PDB guarantees stability.”  
  A PDB only controls eviction rates according to Kubernetes’ view. If readiness is wrong, the PDB can still allow harmful disruption patterns.

## 13. Revision cheat sheet

- **Problem**: Multi‑TB Flink state → slow checkpoints, 15-min timeouts, minutes-long recovery from S3, expensive compute.
- **Fix 1**: Field filtering (targeted allowlist) → 📄 90% bytes-out reduction, 📄 -25% CPU, 📄 >-60% memory.
- **Fix 2**: Tiered state (hot in Flink, cold in Cassandra) → smaller local state and faster ops, cold path via Async I/O.
- **Cassandra**: `id -> blob`, TTL, TWCS, `gc_grace_seconds=0`, AZ-aware routing/retries → 📄 >50% P99 write latency improvement.
- **Kubernetes ops**: redundant task managers, local recovery, PDB + PreStop (don’t kill during checkpoint) + startup probe (don’t mark ready too early).

## 14. Self-test questions

**Q1: Why does a look-back join force you to keep served events in state?**
<details><summary>Answer</summary>
Because engagement events can arrive later, and the join needs served-event fields for enrichment. Without storing served events, you can’t validate/enrich late engagements.
</details>

**Q2: What makes checkpointing slow when state is huge?**
<details><summary>Answer</summary>
Checkpointing must snapshot state consistently. Large state means more bytes to write and coordinate, increasing duration and the chance of timeout and cancellation during disruptions.
</details>

**Q3: What two timers did Reddit create per served event in their tiered design?**
<details><summary>Answer</summary>
📄 From the source: One timer for when the served event expires from local state (hot eviction) and one for when the overall look-back window ends (logical expiry).
</details>

**Q4: Why is writing to Cassandra from inside Flink safer than an external writer?**
<details><summary>Answer</summary>
📄 From the source: It avoids synchronization drift. Backpressure couples the write path and the join path, preventing the join from processing ahead of external persistence and dropping valid late engagements.
</details>

**Q5: What does AZ-aware routing improve, and what did Reddit report?**
<details><summary>Answer</summary>
It reduces cross-AZ network cost and can improve latency by preferring local replicas. 📄 From the source: it reduced network cost and improved P99 write latency by over 50%.
</details>

**Q6: What was the readiness mismatch during maintenance, and how did they fix it?**
<details><summary>Answer</summary>
📄 From the source: Kubernetes marked pods ready before task managers registered with Flink, so evictions continued under the PDB while Flink was unhealthy. They added a startup probe waiting for registration and a successful checkpoint, plus a PreStop hook to avoid terminating during checkpoints.
</details>

**Q7: What was their recovery performance goal in testing, and did they meet it?**
<details><summary>Answer</summary>
📄 From the source: Goal was 2× peak traffic processing speed after restore from a savepoint following a two-hour suspension. They reported the final implementation comfortably met this goal.
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Title | Scaling Flink-powered real-time ad event validation | 📰 intro, overall note title |
| Authors | Written by Tommy May and Geoffrey Wing | 📰 intro (implicit in source retell); Keywords omit (not a technical term) |
| Background: volume | Thousands of ad engagement events/sec | 📰 Background; TL;DR bullet 1 |
| Background: validation | Validate/enrich with look-back window + invalid traffic filtering | 📰 Background; §2 requirements |
| Background: why real-time | Reduce overdelivery; real-time dashboards | 📰 Background; §2 |
| Background: AEV design | Flink joins served + engagement; output to Kafka | 📰 Background; §3 diagram; §4 flow |
| “Overview” diagram | Overview of the system | §3 Mermaid architecture diagram |
| Challenge 1 framing | Pain points and mitigations | 📰 Challenge 1 section |
| Look-back window implies state | Engagements can occur any time; keep served event in state | 📰 Challenge 1; §1 state prerequisite |
| “Original architecture” diagram | Original AEV stores served events in Flink state | §5 Tiered architecture diagram (Original subgraph) |
| Payload growth | New fields increased payload size and state size | 📰 Challenge 1; §2 |
| Optimizations attempted | HashMap → RocksDB backend; memory-backed volume; tuning | 📰 Challenge 1 (High state size) |
| Plateau reached | Multi-terabyte state caused issues | 📰 Challenge 1 summary |
| Issue: slow checkpointing | Checkpointing slow, timeouts | 📰 Challenge 1; §1 checkpoints prerequisite |
| 15-minute timeout | Checkpoint timeouts of 15 minutes breached SLAs | 📰 Challenge 1; §8 failure table |
| Issue: slow recovery | Minutes to read/load snapshots from S3 | 📰 Challenge 1; §2; Keywords: S3 |
| Issue: scalability limits | Horizontal scaling limit; increased TM resources | 📰 Challenge 1; §2; §6 bottleneck |
| Issue: expensive | Several hundred CPUs; tens of TB memory | 📰 Challenge 1; §6; §13 cheat sheet |
| Two approaches | Field filtering + tiered state storage | 📰 Challenge 1; §6 math |
| Field filtering: motivation | Many fields not consumed | 📰 Field filtering section; §5 field filtering deep dive |
| Field filtering: consumer review | Doc + downstream review | 📰 Field filtering section |
| Field filtering: design choices | Top-level vs targeted; allowlist vs denylist | 📰 Field filtering; §7 table |
| Field filtering: final choice | Targeted allowlist | 📰 Field filtering; §5 deep dive |
| Field filtering tradeoff | Add field requires code change + deploy | 📰 Field filtering; §7 table |
| Field filtering results | 90% bytes-out reduction; -25% CPU; >-60% memory | 📰 Field filtering results; TL;DR; §6; §13 |
| Tiered storage: motivation | Offload state to external storage | 📰 Tiered state storage section; §5 deep dive |
| Timing analysis | Most engagements shortly after serve; few late | 📰 Tiered state storage; §5 |
| Tiered design | Hot local, cold external | 📰 Tiered section; §3; §5 diagram |
| Custom lifecycle needed | Interval join no longer fits | 📰 Custom lifecycle; §1 prerequisite; §5 |
| Use `KeyedCoProcessFunction` | Join streams and manage timers/state | 📰 Custom lifecycle; §5 state machine |
| Two timers | One for local expiry, one for look-back end | 📰 Custom lifecycle; §5 pseudo-state machine; §14 Q3 |
| Engagement handling | Hot path uses local state; cold path uses Async I/O | 📰 Custom lifecycle; §4 sequence; §5 Async I/O |
| Read path choice | Use Async I/O for external reads | 📰 Integrating external storage; §1 Async I/O prerequisite |
| Populate store choice | External process vs in-Flink operator | 📰 Integrating storage; §5 in-Flink write section |
| Sync risk | External process lag risks dropping valid events | 📰 Integrating storage; §10 Q2/Q4 |
| Storage selection | Redis considered; Cassandra chosen due to Redis cost | 📰 Storage choice; §7 table |
| Cassandra schema | id primary key; blob payload | 📰 Cassandra configuration; §5 schema deep dive |
| TTL | TTL set beyond look-back | 📰 Cassandra configuration; §8 failure table |
| `gc_grace_seconds=0` | Set to 0 to remove expired events promptly | 📰 Cassandra configuration; §5 schema section; §10 Q6 |
| TWCS | Use TimeWindowCompactionStrategy | 📰 Cassandra configuration; §1 Cassandra prerequisite |
| Infra layout | Flink on k8s; Cassandra on EC2; 3 AZs with full copy | 📰 AZ-aware routing; §5 policy diagram |
| Throttling controls | Async I/O capacity + driver throttling | 📰 AZ-aware section; §5 Async I/O deep dive |
| Retry layers gap | Async I/O lacks attempt count; driver lacks backoff | 📰 AZ-aware section; §5 explanation |
| Custom policy steps | IMDS AZ detection; NodeDistanceEvaluator; LoadBalancingPolicy; client backoff | 📰 AZ-aware policy deep dive; diagram |
| AZ-aware results | Reduced network cost; >50% P99 write latency reduction | 📰 AZ-aware results; TL;DR; §14 Q5 |
| Staging test | Production-sized staging w simulated production volume | 📰 Testing section |
| Recovery simulation | Savepoint, suspend, restore after 2 hours | 📰 Testing; §5 testing; §14 Q7 |
| Perf goal | 2× peak processing speed | 📰 Testing; §14 Q7 |
| Production results | Nearly a year running; no major issues; 2 minor AWS hardware issues | 📰 Production results; §8 failure table |
| Memory reduction | Reduced memory allocation by >1/3; savings nearly offset Cassandra | 📰 Production results; §6; §13 |
| Challenge 2 framing | After cost fixes, focus on ops | 📰 Transition to Challenge 2 |
| Flink on k8s operator | Deployed using Apache Flink K8s Operator | 📰 Challenge 2; Keywords |
| Termination behavior | Cancels checkpoints, pauses, provisions new pods, restores from S3 | 📰 Challenge 2; §5 ops hardening |
| Restore time | Minutes for large jobs | 📰 Challenge 2 |
| Maintenance impact graph (before) | Maintenance increased latency | 📰 Challenge 2 description; diagrams recreated conceptually |
| Flink config knobs | redundant task managers; local recovery | 📰 Challenge 2; Keywords; §5 ops hardening |
| PDB | Added PDB | 📰 Challenge 2; Keywords |
| Still not enough | Latency still increased on large interruptions | 📰 Challenge 2 |
| Observation 1 | SIGTERM during checkpoint cancels it; checkpoint near a minute | 📰 Challenge 2; §1 checkpoints; §5 ops hardening |
| Observation 2 | K8s readiness too early vs Flink registration | 📰 Challenge 2; mismatch diagram |
| Mismatch graph | Green vs yellow lines mismatch | 📰 Challenge 2; §5 mismatch diagram |
| PreStop hook | Wait for no ongoing checkpoints via job manager API | 📰 Challenge 2; §5 ops hardening |
| Startup probe | Wait for registration and 1 successful checkpoint | 📰 Challenge 2; §5 ops hardening |
| Maintenance graph (after) | Stayed within 15-minute target, one restart spike | 📰 Challenge 2 results; §8 failures |
| Conclusion roadmap | Autoscaling + newer Flink | 📰 Conclusion |
| Cross-functional | Multiple teams; shoutout storage tuning | 📰 Conclusion |

## References

- [Scaling our Apache Flink powered real-time ad event validation pipeline](https://www.reddit.com/r/RedditEng/comments/1ijcfge/scaling_our_apache_flink_powered_realtime_ad/)
