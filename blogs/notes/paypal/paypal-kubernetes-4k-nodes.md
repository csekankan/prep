# Scaling Kubernetes to Over 4k Nodes and 200k Pods — Explained

> **Source:** [Scaling Kubernetes to Over 4k Nodes and 200k Pods](https://medium.com/paypal-tech/scaling-kubernetes-to-over-4k-nodes-and-200k-pods-29988fad6ed) · PayPal · Jan 20, 2022
> **Concept:** 08-cloud-kubernetes-and-cost
> **Related sources used:** none
> **Access notes:** Source text was provided via a local cached copy. Medium’s inline images/charts were not available, so diagrams below are recreated from the text (conceptual, not pixel-identical).
> **Reading time:** ~45 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: PayPal is exploring Kubernetes while most workloads still run on Apache Mesos. Mesos can scale to ~10,000 nodes out of the box. Kubernetes scaling is harder because it’s not just nodes and pods: it’s also object counts, containers per pod, service count, and deployment throughput.

📄 From the source: They ran scalability tests on Kubernetes clusters with a PayPal-specific control plane and looked for bottlenecks + tuning opportunities.

📄 From the source: Test topology was 3 master nodes plus an external 3-node `etcd` cluster on GCP. The control plane sat behind a load balancer. Workers were in the same zone as the control plane.

📄 From the source: They used `k-bench` (open source) modified for their needs. They created simple Pods and Deployments, both in batches and sequentially with varying batch sizes and pauses.

📄 From the source: Early sizing assumptions were 4 CPU cores per worker and ~40 pods max per node. The benchmark app was a stateless service requesting 100 millicores (100m) with Guaranteed QoS.

📄 From the source: Their scale steps were: 2,000 pods on 1,000 nodes → 16,000 pods → 32,000 pods → jump to 150,000 pods on ~4,100 nodes → 200,000 pods. They had to increase cores per node to fit more pods at the largest scale.

📄 From the source: The API server became a bottleneck. Under ramp-ups they saw 504 gateway timeouts plus client-side throttling (exponential backoff). Their log snippet shows throttling delays growing from ~1.0s to ~31.6s on pod-creation POSTs.

📄 From the source: They increased the API server’s inflight queue capacity using `--max-mutating-requests-inflight` and `--max-requests-inflight`. They tie this to API Priority and Fairness (APF, Beta in 1.20): some traffic (leader election) must be prioritized over bulk pod creation, with fairness queues underneath. They note future tuning via `PriorityLevelConfiguration` and `FlowSchema`.

📄 From the source: Controller manager throughput was limited when many Deployments (and thus ReplicaSets) existed. They tuned `--kube-api-qps`, `--kube-api-burst`, and `--concurrent-deployment-syncs`.

📄 From the source: Scheduler tests showed ~1,000 pods/sec in isolation, but real cluster throughput dropped. A slow `etcd` increased binding latency, growing the pending queue into the thousands of pods. Their goal during test runs was to keep the pending queue under 100 to avoid startup latency blow-ups. They also tuned leader election to avoid spurious restarts during brief partitions/congestion.

📄 From the source: `etcd` was the most critical scaling limiter. During ramp-ups many Raft proposals failed. Investigation showed GCP PD-SSD throughput was throttled to ~100 MiB/s for a 100G disk. GCP increases throughput only by increasing disk size. They tried 1TB PD-SSD, but it still bottlenecked when all ~4k nodes joined at once.

📄 From the source: They moved to local SSD for higher throughput (with increased data-loss risk since it’s not persistent). Surprisingly, `etcd` benchmarks for “concurrent all member writes” were initially worse on local SSD than PD-SSD:
- Local SSD: total 8.1841s, avg 0.0815s, 12,218.8374 req/s
- PD-SSD: total 4.6773s, avg 0.0464s, 21,379.7235 req/s

📄 From the source: Root cause was ext4 write barrier cache commits. Because `etcd` uses a WAL and calls `fsync` on each Raft log commit, they disabled write barriers (accepting the tradeoff, backed by filesystem- and application-level DR backups). After the change, local SSD improved:
- Local SSD (after): total 4.1823s, avg 0.0416s, 23,910.3658 req/s

📄 From the source: This reduced WAL sync duration and backend commit latencies by >90% around their “15:55” mark in metrics.

📄 From the source: They increased the `etcd` MVCC DB size from the default 2GB to up to 8GB after out-of-space alarms. At ~60% DB utilization they could scale to 200k stateless pods.

📄 From the source: Even with stability improvements, they were still behind on API latency SLIs. Occasional `etcd` restarts could spoil benchmarks, especially P99. They found a liveness probe bug in `etcd` YAML for v1.20 and worked around it by increasing the failure threshold.

📄 From the source: They then found `etcd` performance was strongly impacted by range queries. In one test run, they counted range queries by grepping logs: events 130,830; pods 107,737; configmaps 86,274; deployments 6,755; leases 4,853 (nodes count was cut off in the cached text). Range-query load increased backend latency; writes to the Raft log suffered.

📄 From the source: After sharding `etcd` on the events resource, they saw improved stability under high contention. They note future work could shard pods too, and API server can be configured to talk to the right `etcd` for a sharded resource.

📄 From the source: Results: For a workload of 150k pods total with 250 replicas per deployment and 10 concurrent workers, they improved latencies to meet SLOs. They cite Kubernetes SLOs as P99 pod startup ≤ 5s. At 200k pods they achieved ~5s P99 pod startup latency, and API call latencies “well within SLOs”. They also state their pod deployment rate was higher than what Kubernetes “5k nodes” tests claim at 3,000 pods/min.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Kubernetes (K8s) | Control plane + workers system; the post is about scaling the control plane under extreme object churn. |
| Apache Mesos | PayPal’s prior orchestrator; cited as scaling to ~10,000 nodes out of the box. |
| Control plane | `kube-apiserver`, controller manager, scheduler, plus `etcd`. Most bottlenecks were here. |
| Worker node | Runs kubelet + containers; scaled to ~4,100 nodes in the post. |
| Pod | Smallest unit scheduled; scaled to 200k pods. |
| Deployment | Higher-level workload that fans out to ReplicaSets and Pods; used heavily in the benchmark. |
| ReplicaSet | Ensures N pods exist; created/managed by Deployments. |
| `k-bench` | Workload generator used (and modified) to create Pods/Deployments at scale. |
| `kube-apiserver` | REST API front door; rate-limits/queues requests and persists state to `etcd`. |
| 504 gateway timeout | Error observed when API server (or its backend) couldn’t respond in time under load. |
| Client-side throttling | Kubernetes client delays requests when throttled, causing “throttling took Xs” logs. |
| Exponential backoff | Retry strategy that increases wait times as failures/throttles continue. |
| `--max-mutating-requests-inflight` | API server cap for concurrent mutating requests (POST/PUT/DELETE). |
| `--max-requests-inflight` | API server cap for concurrent non-mutating requests (GET/LIST/WATCH). |
| API Priority and Fairness (APF) | Classifies/queues API traffic so critical requests (leader election) aren’t starved. |
| `PriorityLevelConfiguration` | APF object defining priority levels; mentioned as future tuning. |
| `FlowSchema` | APF object mapping requests to priority levels/queues; mentioned as future tuning. |
| `kube-controller-manager` | Runs controllers (deployments/replicasets/namespaces); tuning affects API pressure and rollout speed. |
| `--kube-api-qps` | Client QPS limit for controller manager API calls. |
| `--kube-api-burst` | Extra burst capacity above QPS for controller manager. |
| `--concurrent-deployment-syncs` | Controller-manager parallelism for deployment sync loops. |
| `kube-scheduler` | Assigns pods to nodes; the bind step becomes an `etcd`-gated write. |
| Binding latency | Delay to persist scheduler’s bind decision; increased when `etcd` slowed. |
| Pending queue | Scheduler backlog; blog wanted it < 100 but saw thousands when `etcd` was slow. |
| Leader election | HA mechanism storing/renewing leases via API server/`etcd`; must stay responsive. |
| `etcd` | Strongly consistent KV store for all cluster state; the dominant scaling limiter in the post. |
| Raft | Consensus protocol `etcd` uses; slow storage can cause proposal failures. |
| Raft proposal | Proposed replicated update; “proposal failures” indicate `etcd` can’t keep up. |
| WAL | Write-ahead log; `etcd` fsyncs it on commit for durability. |
| `fsync` | Forces buffered writes to durable media; makes disk + filesystem behavior visible. |
| MVCC | Multi-version storage model in `etcd`; increases DB size under churn. |
| MVCC DB size | `etcd` backend size cap (default 2GB; increased to 8GB in the post). |
| Range query | Scan over a key prefix/range; too many increased `etcd` backend latency. |
| `events` resource | High-churn Kubernetes objects; sharded to separate `etcd` to reduce contention. |
| Sharding `etcd` | Running multiple `etcd` clusters and routing resources to reduce contention. |
| GCP | Cloud provider used; PD-SSD throughput throttling was a key constraint. |
| PD-SSD | GCP persistent SSD disk; throughput tied to disk size (100G → ~100 MiB/s). |
| Local SSD | High-throughput but non-persistent disk; chosen for `etcd` with DR tradeoffs. |
| ext4 write barrier | Filesystem durability feature; caused overhead for fsync-heavy `etcd` writes. |
| QoS (Guaranteed) | Pod QoS class when requests=limits; used for the benchmark’s 100m CPU pods. |
| P99 latency | 99th percentile latency; the success metric for pod startup and API calls. |
| SLO / SLI | Target (SLO) and measured indicator (SLI) for latency, used to judge success. |
| pods/min | Throughput unit; blog compares to a “3,000 pods/min at 5k nodes” claim. |

## TL;DR (5 bullets max)

- **The control-plane bottleneck was `etcd`**: disk throughput, ext4 barriers, and range-query contention cascaded into API throttling and scheduler backlog.
- **API server protections matter at scale**: tuning inflight limits and using APF concepts prevents leader election and other critical traffic from being starved.
- **Scheduler throughput is storage-gated**: “1,000 pods/sec” only holds if bind writes commit quickly in `etcd`.
- **Local SSD helped, but required tradeoffs**: better throughput, higher failure risk, and careful durability choices (barriers, backups, probes).
- **Sharding hot resources (events) is a practical escape hatch** when vertical scaling no longer works.

## 1. Prerequisites — concepts you need first

### 1.1 The Kubernetes control plane as a write-heavy database front end

**What it is:** Most “cluster actions” (create a pod, bind a pod, update status) become API writes persisted in `etcd`.

**Why it matters here:** The blog’s latency and stability symptoms all trace back to how fast the system can durably commit those writes.

**How it works (tiny example):** Create 1 Deployment with 250 replicas → 1 ReplicaSet + ~250 Pod objects + many Events + many status writes.

### 1.2 Raft + WAL + `fsync`: the durable commit path

**What it is:** `etcd` replicates changes with Raft and persists them via WAL; it calls `fsync` frequently.

**Why it matters here:** PD-SSD throughput caps and ext4 barrier behavior made `fsync` time dominate the control plane.

**How it works (tiny example):** append to WAL → `fsync()` → replicate/commit → apply to backend DB.

### 1.3 API server queueing: inflight limits and APF

**What it is:** API server caps concurrent in-flight requests and can prioritize critical traffic (APF).

**Why it matters here:** Without it, a pod-creation storm produces throttling delays and 504s.

**How it works (tiny example):** if mutating inflight is 200 but 2,000 POSTs arrive, 1,800 wait in queues and clients back off.

### 1.4 Controllers: reconciliation loops are “hidden load generators”

**What it is:** Controllers are background control loops that watch the API for changes (LIST/WATCH) and then write updates until reality matches desired state. They also write status updates, emit Events, and perform leader election.

**Why it matters here:** The blog’s benchmark uses Deployments, which *fan out* into ReplicaSets and Pods. That fan-out is implemented by controllers, so controller traffic becomes a large fraction of total API/`etcd` load during ramp-ups.

**How it works (tiny example):**
- Create 1 Deployment with 250 replicas.
- Controllers create 1 ReplicaSet, then create ~250 Pod objects, then repeatedly update status as pods transition Pending → Running.
- Each of those steps is more API writes, and every write must be persisted to `etcd` (Raft + WAL + fsync).

### 1.5 Scheduler bind latency: compute vs commit

**What it is:** Scheduling has two phases: (1) pick a node (compute), then (2) record that decision by updating the Pod object’s `spec.nodeName` (the bind). Phase (2) is a mutating API call that must commit to `etcd`.

**Why it matters here:** The blog saw scheduler throughput drop in a real cluster because `etcd` was slow. When bind commits are slow, the scheduler can *decide* quickly but cannot *finalize* decisions fast enough, so the pending queue grows and pod startup P99 worsens.

**How it works (tiny example):**
- 1,000 pods arrive to be scheduled.
- 💭 Assumption / hypothetical: average bind commit time is 50ms and you can sustain ~20 concurrent binds.
- Sustainable bind rate ≈ 20 / 0.05s = 400 binds/sec.
- If pods arrive faster than that (or commit time spikes), the backlog grows into the “thousands” the blog reports.

### 1.6 Range queries and why `events` become “noisy neighbors”

**What it is:** Many Kubernetes components do LIST/WATCH. A LIST often becomes an `etcd` range query (scan a key prefix, e.g., all events in a namespace), and a WATCH keeps a stream open that still relies on backend reads and MVCC versions.

**Why it matters here:** The blog shows `events` and `pods` have extremely high range-query counts. Those scans increase `etcd` backend latency, and that backend work competes with committing writes (Raft log + WAL fsync). When backend latency rises, even unrelated writes (like pod binds) slow down.

**How it works (tiny example):**
- 💭 Assumption / hypothetical: 50 clients list events once per second, each list touches thousands of keys.
- That creates constant prefix scans over `/registry/events/...`.
- Under load, those scans can dominate backend time, so commit latency rises and the whole control plane feels slower.

## 2. The problem

📄 From the source: PayPal needed confidence that Kubernetes could scale to ~4,100 nodes and 200k pods, while meeting SLOs like P99 pod startup ≤ 5s.

📄 From the source: The main challenge was not raw node CPU capacity but **control-plane throughput and latency** under huge object churn. Symptoms included API 504s and throttling, controller-manager sync limits, scheduler queue explosions, and `etcd` proposal failures/restarts.

## 3. The solution at a glance

```mermaid
flowchart TD
  GEN["k-bench (10 workers)"] --> LB["Load balancer"] --> API["API servers (3 masters)"]
  CM["Controller manager"] --> API
  SCH["Scheduler"] --> API
  API -->|"most resources"| ET1["etcd-main (3 nodes)"]
  API -->|"events"| ET2["etcd-events shard (3 nodes)"]
  API --> W["~4,100 worker nodes"]
```

One paragraph: They iteratively removed bottlenecks across API server admission/queueing, controller-manager throughput, scheduler bind latency, and (most importantly) `etcd` storage/consensus. Key wins came from understanding how cloud disk limits and filesystem durability semantics impact `etcd`’s WAL fsync path, and from sharding high-churn resources like events.

## 4. How it works — step by step

Running example: Deploy “checkout” as Deployments, 250 replicas each, 100m Guaranteed QoS. Ramp 32k → 150k → 200k pods on ~4,100 nodes.

### 4.1 Numbered flow

1. `k-bench` creates Deployments/Pods (mutating API traffic).
2. API server validates then persists objects to `etcd` (Raft + WAL + fsync).
3. Controllers expand Deployments into ReplicaSets and Pods (more writes).
4. Scheduler assigns nodes and binds pods (write-heavy; commit latency matters).
5. Kubelets watch assigned pods, start containers, and update status + emit Events.
6. Range queries (LIST/WATCH) + event churn compete with writes in `etcd`.

### 4.2 Sequence diagram

```mermaid
sequenceDiagram
  participant KB as k-bench
  participant API as kube-apiserver
  participant ET1 as etcd main
  participant ET2 as etcd events
  participant CM as controller-manager
  participant SC as scheduler
  participant KL as kubelet

  KB->>API: POST Deployment/Pods (storm)
  API->>ET1: Persist objects (Raft + WAL fsync)
  CM->>API: Create ReplicaSets/Pods
  SC->>ET1: Bind pods (write)
  KL->>API: Update status + Events
  API->>ET2: Persist Events
```

## 5. Deep dive — internals

### 5.1 Topology and workload shape

In simple terms: the test is a classic “HA control plane + external etcd” setup, stressed by deployment fan-out and bursts.

📄 From the source: 3 masters behind LB; external 3-node etcd; same-zone workers; `k-bench` creates Pods/Deployments in batches and sequential modes.

```mermaid
flowchart LR
  KB["k-bench"] --> LB["LB"] --> API["API"] --> ET["external etcd"]
  API --> W["workers"]
```

### 5.2 API server: inflight limits and APF

In simple terms: the API server must keep serving cluster-critical traffic while also ingesting a huge number of pod/deployment creates.

📄 From the source: Symptoms were 504s and throttling delays rising to ~31.6s. Tuning was via `--max-mutating-requests-inflight` and `--max-requests-inflight`, with APF concepts (leader election priority; future FlowSchema/PriorityLevelConfiguration tuning).

| Knob | Why it matters at 200k pods |
|---|---|
| Mutating inflight | Controls how many creates/updates compete for `etcd` commit capacity. |
| Non-mutating inflight | Prevents read/watch traffic from consuming all worker capacity. |

```mermaid
flowchart TD
  R["Requests"] --> C["APF classify"] --> HP["high priority"] --> Q1["queue"]
  C --> NP["normal priority"] --> Q2["queue"]
  Q1 --> W1["workers"] --> ET["etcd"]
  Q2 --> W2["workers"] --> ET
```

### 5.3 Controller manager: QPS, burst, and sync concurrency

In simple terms: controllers are API clients; their QPS and parallelism decide how fast the system can converge (and how much load they add).

📄 From the source: Under many Deployments/ReplicaSets they tuned `--kube-api-qps`, `--kube-api-burst`, `--concurrent-deployment-syncs`.

Worked example (tiny): If a controller needs ~5 API calls per pod, creating 50k pods can require ~250k calls. QPS that’s too low stretches rollout time; QPS that’s too high overloads `etcd`.

### 5.4 Scheduler: bind latency, pending queue, and leader election

In simple terms: scheduling is only “fast” if the bind write commits quickly.

📄 From the source: In isolation the scheduler hit ~1,000 pods/sec, but in-cluster throughput dropped because slow `etcd` increased bind latency and the pending queue reached thousands. They targeted pending queue < 100. They tuned leader election for resilience to brief partitions/congestion.

```mermaid
flowchart LR
  Q["Pending pods"] --> SC["Scheduler compute"] --> B["Bind write"] --> API["API server"] --> ET["etcd commit"]
  ET -."slow".-> Q
```

### 5.5 `etcd` storage path: cloud disk limits + ext4 barriers

In simple terms: when `etcd`’s durable commit slows down, the whole cluster slows down.

📄 From the source: PD-SSD at 100G was throttled to ~100 MiB/s; throughput increases only with disk size. Even 1TB PD-SSD bottlenecked when ~4k nodes joined at once. They moved to local SSD (non-persistent risk).

📄 From the source: Local SSD initially benchmarked worse than PD-SSD for concurrent all-member writes, traced to ext4 write barrier cache commits. Disabling barriers improved local SSD to ~23,910 req/s and reduced WAL sync and backend commit latencies by >90%.

| Storage | Requests/sec (from source) | Note |
|---|---:|---|
| Local SSD (before) | 12,218.8374 | Barrier overhead dominated |
| PD-SSD | 21,379.7235 | Better baseline under their config |
| Local SSD (after) | 23,910.3658 | After disabling barriers |

```mermaid
flowchart LR
  API["API server"] --> WAL["etcd WAL append"] --> FS["fsync"] --> DISK["disk + filesystem"] --> RAFT["Raft commit"]
  DISK -."throttled / barriers".-> S["slow commits"] -.-> T["API throttling + 504s"]
```

### 5.6 `etcd` correctness and tail latency: MVCC size + probes + restarts

In simple terms: even if average throughput is good, `etcd` restarts and DB-size limits can dominate P99 and stability.

📄 From the source: MVCC DB default is 2GB; they increased to 8GB after out-of-space alarms and ran at ~60% utilization at 200k stateless pods. They also hit occasional `etcd` restarts, found a v1.20 liveness probe bug, and increased failure threshold as a workaround.

Worked MVCC example (why DB grows):

| Write # | Key | Versions retained |
|---:|---|---|
| 1 | /pods/p1 | v1 |
| 2 | /pods/p1 | v1, v2 |
| 3 | /pods/p1 | v1, v2, v3 |

ASCII timeline (why one restart ruins P99):

```
steady requests mostly fast
  -> transient stall
  -> probe fails -> restart -> leader churn
  -> a few requests take seconds
P99 jumps to seconds even if most are fine
```

### 5.7 Range queries and sharding by resource

In simple terms: many range queries can slow `etcd`’s backend so much that writes suffer; sharding isolates the noisiest resource.

📄 From the source: They observed heavy range-query load (events 130,830; pods 107,737; configmaps 86,274; deployments 6,755; leases 4,853; nodes count missing in cached text). They sharded `etcd` on events and saw improved stability; future work could shard pods too.

```mermaid
flowchart LR
  API["kube-apiserver"] -->|"events"| E2["etcd-events"]
  API -->|"everything else"| E1["etcd-main"]
  E2 -."hot range queries".-> OK["isolated" ]
  E1 -."less contention".-> FAST["faster commits" ]
```

## 6. Scaling & performance math

📄 From the source: Early worker sizing was 40 pods/node and ~4,100 nodes.

Capacity check: 40 × 4,100 ≈ 164,000 pods, below their 200,000 pod run.

📄 From the source: They increased cores per node to accommodate more pods.

Throughput sanity check:
- 1,000 pods/sec ≈ 60,000 pods/min (scheduler microbenchmark)
- Blog comparison point: 3,000 pods/min at 5k nodes

🧠 Engineering knowledge: Full-system throughput is usually gated by `etcd` commit latency and API server queueing, not by scheduler compute.

## 7. Design decisions & alternatives

| Decision (from source) | Why it helped | Main tradeoff |
|---|---|---|
| Raise API server inflight caps | More concurrent request processing; less throttling/504s | Can overload `etcd` if set too high |
| Tune controller QPS/burst/concurrency | Better convergence when many Deployments exist | Too aggressive settings increase contention |
| Move `etcd` to local SSD | More throughput vs PD-SSD throttling | Not persistent, higher failure risk |
| Disable ext4 barriers | Reduced fsync overhead for WAL-heavy `etcd` | Durability semantics trade; needs strong DR |
| Shard events `etcd` | Isolates high-churn resource and range queries | Operational complexity (more `etcd` clusters) |

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| API 504s / throttling | LB + client logs | Rollouts stall; tail latency spikes | Reduce concurrency; adjust inflight/APF | Load tests; tuned APF policies |
| Slow `etcd` commits | WAL/commit latency metrics | Scheduler binds slow; queues explode | Fix storage, reduce churn | Disk sizing + fs tuning |
| `etcd` restart / probe bugs | Restarts + probe failures | P99 spoiled; instability | Increase failure threshold; patch configs | Probe tuning; chaos drills |
| Range-query storm | Backend latency up, high query counts | Writes suffer; API latency SLIs miss | Shard hot resources | Reduce event load; isolate tenants |
| Local SSD failure | Node loss alerts | Potential data loss / quorum loss | Restore from snapshots/backup | Quorum-aware automation; DR posture |

## 9. Critical evaluation

- **Strong:** 📄 From the source: clear bottleneck-driven methodology (measure → tune → scale again).
- **Strong:** 📄 From the source: recognizes `etcd` as the hidden governor of scheduler/controller/API latency.
- **Risk:** 🧠 Engineering knowledge: local SSD + barrier changes require well-practiced recovery (snapshots, member replacement, drills).
- **Risk:** 🧠 Engineering knowledge: single-zone testing improves performance but doesn’t cover zonal failure behavior.
- **Likely next step:** 🧠 Engineering knowledge: reduce event churn/retention and enforce rollout pacing + APF per-tenant, so the system is stable under real multi-tenant load.

## 10. Interview angle (Staff / Principal)

How to pitch it: “We scaled Kubernetes by treating the control plane like a storage pipeline. We protected critical API traffic, raised convergence throughput, and removed `etcd` commit bottlenecks (disk + filesystem + sharding). The success metric was P99 pod startup ≤ 5s at 200k pods.”

Follow-up questions (with answers):

1) **Why does `etcd` dominate large-cluster performance?**

📄 From the source: slow `etcd` increased bind latency and caused scheduler queues in the thousands.

🧠 Engineering knowledge: almost every control-plane action is an `etcd` read/write, so commit latency becomes the shared bottleneck.

2) **Why do inflight limits help, and when do they hurt?**

📄 From the source: increasing inflight reduced throttling/504s.

🧠 Engineering knowledge: they help until `etcd` saturates; beyond that they increase tail latency by deepening queues.

3) **Why shard events first?**

📄 From the source: events had very high range-query volume; sharding improved stability.

🧠 Engineering knowledge: events are high churn and often low value; isolating them protects core writes.

4) **What’s the durability risk in disabling ext4 barriers?**

📄 From the source: they relied on WAL durability properties plus filesystem/app-level DR backups.

🧠 Engineering knowledge: you must assume more failure modes and prove recovery works (RPO/RTO, automation, drills).

Common mistakes:
- Treating scheduler compute as the limiter.
- Ignoring range-query load and event churn.
- Changing storage durability knobs without an explicit recovery plan.

## 11. Key insights & reusable patterns

- **Measure the pipeline, not just a component.** Scheduler throughput is bounded by `etcd` commit time.
- **Protect liveness traffic.** Leader election must survive pod storms.
- **Validate storage with real app IO.** `etcd` benchmarks can disagree with raw disk benchmarks.
- **When vertical scaling is done, isolate contention.** Sharding hot resources is one of the few levers left.

## 12. Common misconceptions

- “More nodes = easier scaling.” Control plane load can grow faster than node count.
- “Fast disks always fix `etcd`.” Filesystem barriers and range queries can dominate.
- “P99 is just noise.” Restarts and stalls are exactly what P99 is meant to capture.

## 13. Revision cheat sheet

- **Bottleneck chain:** API inflight/APF → `etcd` WAL fsync/commit → controller/scheduler throughput → pod startup P99.
- **Source numbers to remember:** ~4,100 nodes; 150k → 200k pods; 100m Guaranteed QoS; PD-SSD ~100 MiB/s at 100G; local SSD improved to ~23,910 req/s; MVCC DB 2GB → 8GB; events range queries 130,830.

## 14. Self-test questions

1) What two API server flags did PayPal tune to increase inflight capacity?

<details><summary>Answer</summary>
`--max-mutating-requests-inflight` and `--max-requests-inflight`.
</details>

2) Why can scheduler “pods/sec” collapse in a real cluster even if scheduler CPU is fine?

<details><summary>Answer</summary>
Because binding is an `etcd`-backed write; slow commits increase bind latency and build queue backlog.
</details>

3) What caused local SSD to benchmark worse than PD-SSD initially?

<details><summary>Answer</summary>
ext4 write barrier cache commits, which added overhead for `etcd`’s fsync-heavy WAL path.
</details>

4) Why did sharding events help stability?

<details><summary>Answer</summary>
It isolated heavy event range queries and churn away from core resources, reducing contention in the main `etcd`.
</details>

5) Why are `etcd` restarts disproportionately harmful to P99 latency benchmarks?

<details><summary>Answer</summary>
A small number of requests stall for seconds during restart/leader churn, which dominates P99 even if most requests remain fast.
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Motivation | PayPal exploring K8s; most workloads on Mesos | 📰; §2 |
| Mesos baseline | Mesos scales to ~10,000 nodes out of box | 📰; Keywords |
| Scaling dimensions | Nodes/pods plus resources, containers/pod, services, throughput | 📰; §1.1 |
| Cluster topology | 3 masters + external 3-node etcd; GCP; LB; same zone | 📰; §5.1 |
| Workload generator | Modified k-bench; pods + deployments; batch + sequential | 📰; §5.1 |
| Worker sizing | 4 cores/node; 40 pods/node cap | 📰; §6 |
| Benchmark app | Stateless; 100m Guaranteed QoS | 📰; Running example; Keywords |
| Scale steps | 2k/1k nodes → 16k → 32k → 150k@4100 nodes → 200k | 📰 |
| API server symptom | 504s and client throttling increasing during ramp-up | 📰; §5.2 |
| Throttling log | Delays rise ~1s to ~31.6s on pod POSTs | 📰; §5.2 |
| API server tuning | Increase inflight via two flags | 📰; §5.2 |
| APF mention | Priority/fairness Beta 1.20; leader election priority; FlowSchema/PLC | 📰; Keywords; §5.2 |
| Controller bottleneck | Controller manager sync limited at many deployments | 📰; §5.3 |
| Controller knobs | kube-api-qps, kube-api-burst, concurrent-deployment-syncs | 📰; Keywords |
| Scheduler benchmark | Scheduler supports ~1,000 pods/s independently | 📰; §6 |
| Scheduler in-cluster | Slow etcd increases bind latency; queue 1000s; target <100 | 📰; §5.4 |
| Leader election tuning | Tune for spurious restarts on partitions/congestion | 📰; §5.4 |
| etcd importance | etcd is single most critical part | 📰; §5.5 |
| Raft proposal failures | Many proposals fail during ramp-up | 📰; §5.5 |
| PD-SSD throttle | ~100 MiB/s at 100G; only disk size increases throughput | 📰; §5.5 |
| 1TB disk attempt | 1TB PD-SSD still bottlenecks at 4k node join | 📰; §5.5 |
| Local SSD move | Use local SSD, higher data-loss risk | 📰; §5.5 |
| Benchmark numbers | Local vs PD req/s; local improves after barrier change | 📰; §5.5 |
| WAL/commit improvement | >90% reduction after barrier change | 📰; §5.5 |
| MVCC DB size | 2GB default increased to 8GB; ~60% utilization at 200k pods | 📰; §5.6 |
| SLIs still behind | Stable at scale but behind API latency SLIs | 📰 |
| Restarts + probe bug | etcd restarts spoil P99; v1.20 liveness bug; increase threshold | 📰; §5.6 |
| Range query issue | Many range queries hurt etcd; writes suffer | 📰; §5.7 |
| Range query counts | events 130,830; pods 107,737; configmaps 86,274; etc | 📰; §5.7 |
| Shard events | Shard events resource improves stability; future shard pods; API routes | 📰; §5.7 |
| Results setup | 150k pods; 250 replicas/deploy; 10 concurrent workers | 📰 |
| K8s SLO | P99 pod startup within 5s | 📰; §2 |
| 200k result | ~5s P99 pod startup at 200k; API latencies within SLO | 📰 |
| Pods/min comparison | Higher rate than 3,000 pods/min claim | 📰 |
| Conclusion | Deep control plane understanding needed; continue optimizing | 📰 |

## References

- PayPal Tech: [Scaling Kubernetes to Over 4k Nodes and 200k Pods](https://medium.com/paypal-tech/scaling-kubernetes-to-over-4k-nodes-and-200k-pods-29988fad6ed)
