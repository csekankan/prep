# Migrating Uber’s Compute Platform from Mesos to Kubernetes — Explained

> **Source:** [Migrating Uber’s Compute Platform to Kubernetes: A Technical Journey](https://www.uber.com/us/en/blog/migrating-ubers-compute-platform-to-kubernetes-a-technical-journey/) · Uber Engineering · 2025-04-24  
> **Related sources used:** [Kubernetes API Priority and Fairness (APF)](https://kubernetes.io/docs/concepts/cluster-administration/flow-control/) · [Kubernetes API Concepts (Protobuf, chunked encoding)](https://kubernetes.io/docs/reference/using-api/api-concepts/) · [kube-controller-manager flags (`--kube-api-qps`, `--kube-api-burst`)](https://kubernetes.io/docs/reference/command-line-tools-reference/kube-controller-manager/) · [kube-scheduler configuration (`parallelism`, QPS/burst)](https://kubernetes.io/docs/reference/config-api/kube-scheduler-config.v1/) · [Scheduler performance tuning (`percentageOfNodesToScore`)](https://kubernetes.io/docs/concepts/scheduling-eviction/scheduler-perf-tuning/) · [client-go Reflector resync behavior](https://github.com/kubernetes/client-go/blob/master/tools/cache/reflector.go) · [OpenKruise CloneSet (InPlaceIfPossible)](https://openkruise.io/docs/user-manuals/cloneset)
> **Access notes:** Uber blog and Kubernetes / client-go / OpenKruise docs were fully accessible.  
> **Reading time:** ~70 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

**What this post covers.** Uber completed a migration of its **shared stateless container platform** from **Apache Mesos** to **Kubernetes**. This post is the **first in a multi-part series**: this part focuses on stateless services, and it previews future posts about migrating batch workloads (DSW jobs) from Peloton to Kubernetes and other workload categories.

**Who did it.** Uber’s **Container Platform** team runs the stateless orchestration platform and the underlying compute clusters across regions/zones and across on-prem and cloud.

**Their scale (numbers they state).**

- **50+ compute clusters** across multiple regions/zones.
- Each cluster: **~5,000–7,500 hosts**, **~250,000 cores**, **~50,000 pods**.
- Fleet-wide: **~4,000 services** consuming **~3,000,000 cores**.
- Deployment velocity: **~100,000 deployments/day**.
- Pod churn: **~1.5 million pod launches/day**, hitting **~120–130 pods/second** in a single cluster.

They also say these clusters power their service federation layer called **Up**, which developers use for service lifecycle management.

**Why migrate if Mesos was stable.** Their Mesos-based stateless platform had been stable for **3+ years**, but:

- Mesos was deprecated internally at Uber in **2021**.
- Upstream Mesos had low activity, meaning fewer bug fixes and new features.

They wanted to converge on Kubernetes because it’s the industry standard with active community investment, cloud-provider support, operators/ecosystem, and continuous security/compliance updates.

**Principles they set for the migration.**

1. **Seamless upgrades**: run Kubernetes versions aligned with cloud providers and use Kubernetes’ extensibility instead of deep forks.
2. **Reliable upgrades**: build extensive release validation (integration tests + performance tests) to avoid upgrade incidents.
3. **Transparent + automated migration**: make it invisible to service owners, with no workflow changes; services should safely co-exist across Mesos and Kubernetes during the transition.

**The big challenges they call out (and what they did).**

### 1) Scale: they run very large clusters, not many small ones

Industry practice is many smaller clusters (~**1,500–2,000 nodes**) to keep control planes manageable, but Uber prefers **large clusters** (**5,000–7,500 nodes**) to reduce stranded capacity/fragmentation and operational toil.

To prove Kubernetes could work at their size, they built a benchmarking suite and validated clusters at:

- **7,500 nodes**
- **200,000 pods**
- **150 pods scheduled/second**

To get there, they tuned and changed several control-plane paths:

- Tuned **QPS** limits and parallelism in the controller manager and scheduler.
- Used **API Priority and Fairness** to limit/isolate expensive API traffic (like frequent list/get).
- Switched from **JSON** to **Protobuf** encoding for more efficient API payloads.
- Modified the **pod topology spread** scheduler plugin for faster processing.

### 2) Integration: Mesos↔Kubernetes ecosystems are different

They had to rebuild integrations for a consistent developer experience, including:

- CI/CD,
- service discovery,
- security,
- host lifecycle,
- observability.

They describe this as “rebuilding from scratch” due to architectural differences.

### 3) Automation: migration had to be hands-off at 3M-core scale

Manual migration wasn’t feasible. They leveraged **Up** as the automation lever:

- Add a Kubernetes cluster with “swing capacity” alongside the Mesos cluster in every zone.
- Use **cluster selection** to rebalance services away from highly allocated Mesos capacity toward underutilized Kubernetes capacity.
- Keep this transparent: service owners should not notice anything changing.

### 4) Feature parity: keep the safety/UX developers relied on

They highlight several Uber-specific features they had to add/optimize in Kubernetes:

- **Container artifacts retrieval**: on Mesos, developers could retrieve artifacts (core dumps, heap profiles, logs) after container exit. In Kubernetes, local volumes are typically cleaned on pod deletion and the UI doesn’t expose these artifacts. Their solution was a **sidecar** plus a host **artifact uploader daemon** that compresses artifacts and uploads them to a **blob store** when the primary container exits.
- **Gradual scaling**: Kubernetes rolling updates control upgrade pace but not scaling pace. Uber built a custom controller to scale in small batches, waiting for each batch to complete successfully before continuing (to avoid resharding storms, Apache Helix ring churn, and shard worker loss).
- **Faster deployments**: adopted **CloneSet** in-place updates (patch pods instead of replace when possible) plus an **image prefetch daemon** to reduce cold-start latency for large images.
- **Kubernetes UI improvements**: the native UI crashed/non-responsive at their scale, so they added caching and other optimizations to keep it usable.

**Unexpected snags (their “Kubernetes quirks”).**

- **Cluster health monitoring gaps**: they needed better visibility into fragmentation, noisy-neighbor performance issues on nodes, and the impact of frequent pod updates/restarts. They built their own deployment observability tool with detailed metrics.
- **Informer reconciliation lag**: default informer reconciliation replaying events every **8–10 hours** was too slow. During controller leadership changes, deployment events could be missed and deployments delayed by up to **10 hours**. They built a custom reconciliation mechanism that forces reconciliation of high-level objects every **15 minutes**.
- **Faster rollbacks**: progress-deadline-based rollbacks were too slow/implicit and sometimes misleading (disabled health checks, long initial delays). They added explicit heuristics based on container restarts, e.g. if **>10%** of pods restart **5+** times during a rollout, **Up** triggers an automatic rollback.

**Where they landed.** As of **July 2024**, they report being **100% complete** migrating shared stateless services to Kubernetes. They mention “strategic pauses” to consolidate and fix issues discovered at scale; afterward the migration pace accelerated, peaking at roughly **300,000 cores migrated in a single week**.

**Next steps.** They plan to converge more platforms onto Kubernetes (including batch via **Hadoop YARN** and stateful via **Odin**) and to contribute relevant improvements back to the open-source community.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| **Uber** | The company migrating its stateless container orchestration platform from Mesos to Kubernetes at very large scale. |
| **Container Platform team** | Uber team responsible for operating the compute clusters and the stateless container orchestration platform. |
| **Container orchestration** | Scheduling and managing containers (placement, lifecycle, scaling, upgrades) across a cluster of machines. |
| **Apache Mesos** | Uber’s previous stateless orchestration stack foundation; deprecated internally and with reduced upstream momentum. |
| **Kubernetes** | The target orchestration platform, chosen for ecosystem, built-in functionality, and ongoing security/compliance updates. |
| **Cluster** | A set of hosts/nodes running a shared Kubernetes control plane (or Mesos stack), managed as one scheduling domain. |
| **Region / zone** | Deployment topology units across which Uber runs clusters for availability and locality. |
| **On-prem data center** | Uber-owned/private infrastructure (not a public cloud provider). |
| **Oracle Cloud / Google Cloud** | Cloud providers explicitly mentioned as part of Uber’s multi-cloud footprint. |
| **Host / node** | A machine/VM in the cluster; the blog reports 5,000–7,500 hosts per cluster. |
| **Core / CPU core** | CPU capacity unit; the blog reports ~250k cores/cluster and ~3M cores fleet-wide. |
| **Pod** | Kubernetes unit of scheduling (one or more containers); the blog reports ~50k pods/cluster and high pod churn. |
| **Service** | A deployed application component; Uber reports ~4,000 services running on the platform. |
| **Deployment (rollout)** | A change to running services; the blog reports ~100k deployments/day and discusses rollback behavior. |
| **Churn** | Rate of pod creations/updates/restarts; high churn stresses scheduler and control plane. |
| **Up** | Uber’s service federation layer used for service lifecycle management and for automated cluster selection during migration. |
| **Service federation** | Layer that abstracts multiple clusters and presents a unified platform to developers (Up in Uber’s case). |
| **Migration principles** | The stated rules: seamless upgrades, reliable upgrades via validation, and automated/transparent migration. |
| **Benchmarking suite** | Uber’s performance test harness used to validate Kubernetes at 7,500 nodes / 200k pods / 150 pods/sec. |
| **Kubernetes control plane** | API server + etcd + controllers + scheduler, the part that can bottleneck at high scale. |
| **API server load** | Pressure on `kube-apiserver` from list/watch/get/update traffic; a main scaling pain point. |
| **Scheduler** | Component that assigns pods to nodes; must handle high pod churn at Uber scale. |
| **kube-controller-manager** | Control-plane process running controllers that reconcile desired state; tuned for QPS/parallelism at scale. |
| **QPS / burst** | “Queries per second” rate limits for API clients/controllers; tuned to avoid API overload while staying fast. |
| **API Priority and Fairness (APF)** | Kubernetes feature that classifies/isolation-limits API requests to prevent expensive callers from starving others. |
| **FlowSchema / PriorityLevelConfiguration** | APF objects that define request classification and concurrency/queuing behavior. |
| **List / get calls** | Expensive Kubernetes API operations at scale; Uber limited them via APF and other tuning. |
| **JSON vs Protobuf** | Kubernetes API encoding options; Protobuf is more compact/faster, reducing CPU/network overhead at scale. |
| **PodTopologySpread plugin** | Scheduler plugin that spreads pods across topology domains; Uber modified it for faster processing. |
| **Integration rebuild** | Re-implementing CI/CD, service discovery, security, host lifecycle, and observability integrations for Kubernetes. |
| **CI/CD** | Continuous integration and deployment systems integrated into the platform for safe, fast releases. |
| **Service discovery** | How services find each other (DNS, registries); required re-integration during migration. |
| **Observability** | Metrics/logs/traces; Uber highlights gaps and builds tools for cluster health and deployment monitoring. |
| **Swing capacity** | Extra capacity added to allow safe rebalancing of workloads from Mesos to Kubernetes. |
| **Cluster selection** | Up feature that automatically shifts services between clusters based on allocation, enabling hands-off migration. |
| **Feature parity** | Matching Mesos-era platform features (UX/safety) so developers don’t lose capabilities on Kubernetes. |
| **Sidecar container** | Extra container in the pod used to keep artifact access available after the main container exits. |
| **Artifact uploader daemon** | Host-level daemon that compresses and uploads container artifacts to persistent storage on exit. |
| **Core dump / heap profile / logs** | Debug artifacts developers need after crashes/OOMs; explicitly mentioned as being preserved. |
| **Blob store** | Persistent object storage destination for uploaded artifacts (implementation not specified in the blog). |
| **Gradual scaling** | Uber feature: scale in small batches to avoid destabilizing services sensitive to rapid scaling. |
| **Custom resource controller** | Uber-built Kubernetes controller that implements gradual scaling and other behaviors based on service intent. |
| **Service intent configuration** | Desired scaling behavior/config declared by service owners that the custom controller enforces. |
| **Resharding** | Rebalancing partitions/shards across workers; can cause instability if scaling happens too quickly. |
| **Apache Helix** | Cluster management framework mentioned as having convergence spikes under high churn (ring instance changes). |
| **Convergence time** | Time for a distributed system (e.g., Helix-managed ring) to stabilize after membership changes. |
| **Rolling update** | Kubernetes deployment mechanism controlling upgrade pace; insufficient alone for safe large scale operations. |
| **CloneSet** | OpenKruise custom resource enabling in-place updates by patching pods when possible (used for faster updates). |
| **In-place update** | Updating a pod without recreating it, reducing scheduling/IP/volume churn and speeding deployments. |
| **Image prefetch daemon** | Daemon that pre-downloads container images to nodes to reduce cold-start delays during rollouts. |
| **Cold start** | Startup latency due to image pull and initialization, especially painful for large images. |
| **Kubernetes UI** | The default UI didn’t handle large clusters well; Uber added caching/optimizations for responsiveness. |
| **Caching** | Technique used in the UI (and often elsewhere) to reduce repeated expensive API calls. |
| **Resource fragmentation** | Wasted capacity due to bin-packing constraints; a monitoring/placement issue they needed better tooling for. |
| **Informer** | client-go controller cache fed by list/watch; key to controller scalability and correctness. |
| **Informer reconciliation / resync** | Periodic replay/touching of objects by informers; default behavior caused long delays at Uber scale. |
| **Controller leadership change** | When controller leader election changes leaders; event gaps during transitions caused missed deployment events. |
| **Reconciliation mechanism** | The control loop that ensures desired state is applied; Uber forced it every 15 minutes for key objects. |
| **Rollback** | Reverting a bad deployment; Uber implemented faster/explicit rollback signals. |
| **progressDeadlineSeconds** | Kubernetes Deployment timeout signal Uber found too implicit/slow for rollback triggering. |
| **Health checks** | Readiness/liveness probes; disabled or delayed checks made default rollout signals misleading. |
| **Crash-looping** | Pods repeatedly crashing/restarting; used as a stronger signal for “bad deployment.” |
| **Heuristic rollout detection** | Uber’s rule-based detection: e.g., if >10% pods restart 5+ times, trigger rollback. |
| **Strategic pauses** | Periods where migration slowed/stopped to fix reliability issues and tune controllers/operators. |
| **Hadoop YARN** | Batch workload platform mentioned as a future convergence target onto Kubernetes. |
| **Odin** | Uber’s stateful workload platform mentioned as a future convergence target onto Kubernetes. |
| **Open-source community** | Kubernetes ecosystem Uber wants to collaborate with and contribute improvements back to. |

## TL;DR (5 bullets max)

- **Why Uber migrated**: Mesos was effectively deprecated internally (few upstream commits) and Kubernetes is the industry standard with ecosystem + cloud-provider parity; Uber wanted forward-compatibility and security updates. (📄)
- **Scale target**: Uber runs *very large* clusters (5,000–7,500 nodes, ~50k pods/cluster) and high churn (120–130 pods/sec, 1.5M pod launches/day, 100k deploys/day). They tuned the API server and scheduler to hit ~7,500 nodes, 200k pods, and 150 pods/sec in benchmarks. (📄)
- **Key control-plane optimizations**: tune controller-manager/scheduler QPS + parallelism, use **APF** to isolate/limit expensive API traffic, and use **Protobuf** instead of JSON for faster serialization at scale. (📄 + 📄 from K8s docs)
- **Uber-specific platform glue**: artifact retrieval via sidecar + host daemon uploading to blob store; gradual scaling controller; faster deployments via CloneSet in-place updates + image prefetch daemon; UI caching improvements. (📄 + 📄 from OpenKruise docs)
- **Unexpected snag**: controller informer reconciliation lag (8–10h) caused missed deployment events during leader changes; Uber added a custom 15-min forced reconciliation for high-level objects. (📄 + 📄 from client-go/controller-runtime behavior)

## 1. Prerequisites — concepts you need first

- **Mesos vs Kubernetes (very high-level)**
  - 🧠 Mesos is a resource manager + scheduler framework; you often run schedulers “on top” of Mesos (e.g., Marathon/Aurora/custom schedulers).
  - 🧠 Kubernetes is a “batteries included” orchestration system with a declarative API (desired state), controllers (reconcile), and a default scheduler.
- **Kubernetes control plane**
  - 🧠 Core pieces:
    - `kube-apiserver`: HTTP API front door, authn/z, admission, serialization.
    - `etcd`: persistent store for cluster state.
    - `kube-controller-manager`: controllers (ReplicaSet, Node, EndpointSlice, etc.).
    - `kube-scheduler`: assigns pods to nodes.
- **Client-go informers**
  - 🧠 Informers are caches fed by List+Watch; they deliver add/update/delete events to controllers.
  - 📄 `ReflectorOptions.ResyncPeriod` defaults to 0 (no resync). If non-zero, the reflector periodically calls `store.Resync()` to “touch everything” (synthetic update events) — **not necessarily an API re-list**. (📄 from client-go `reflector.go`)
- **API Priority and Fairness (APF)**
  - 📄 APF “classifies and isolates requests” via FlowSchemas and PriorityLevelConfigurations, providing fair queuing and separate concurrency limits. (📄 from Kubernetes docs)
- **Protobuf encoding**
  - 📄 Kubernetes supports Protobuf wire encoding and clients can request it via `Accept: application/vnd.kubernetes.protobuf`; it is “more efficient … for better performance at scale.” (📄 from Kubernetes API concepts)
- **In-place update**
  - 🧠 Updating a running pod without deleting/recreating it (avoids scheduling, IP reassignment, volume remount).
  - 📄 OpenKruise CloneSet supports `updateStrategy.type: InPlaceIfPossible` to update images/metadata in-place when possible, otherwise falling back to recreate. (📄 from OpenKruise docs)

## 2. The problem

### Context and requirements (functional + non-functional)

Uber’s stateless compute platform constraints (📄):

- **>50 clusters** across regions/zones; mix of on-prem + cloud.
- Per cluster: **5,000–7,500 hosts**, **~250k cores**, **~50k pods**.
- Fleet-wide: **~4,000 services**, **~3M cores** consumed.
- Deployment rate: **100k deployments/day**, **1.5M pod launches/day**, **120–130 pods/sec** in a single cluster. (📄)

Non-functional requirements (🧠):

- **Very high churn** without control-plane collapse.
- **Developer transparency**: users shouldn’t need to know (or change anything) whether they land on Mesos or Kubernetes.
- **Safe upgrades**: track upstream/cloud versions, validate releases, avoid custom forks.
- **Feature parity**: keep safety/UX features developers relied on in Mesos.

### Previous architecture and why it broke

- 📄 Uber’s Mesos-based platform was “stable for over 3 years,” but Mesos was deprecated at Uber (2021) and upstream had little activity.
- 📄 Lack of upstream bug fixes/features and ecosystem momentum became a long-term risk. (📄)

### Why the new solution is necessary

- 📄 Kubernetes offers:
  - active community updates,
  - cloud provider support,
  - “rich ecosystem of off-the-shelf operators,”
  - security/compliance improvements. (📄)
- 🧠 Strategic lens (Staff+):
  - A platform that stops receiving upstream investment becomes a liability; migration cost is high, but “not migrating” can be higher (security patches, hiring, tooling drift).

## 3. The solution at a glance

```mermaid
flowchart LR
  Dev["Service owners\n(same workflow)"] --> Up["Up federation layer\n(cluster selection + lifecycle)"]

  subgraph Zone["One zone"]
    M["Mesos cluster\n(existing capacity)"]
    K["Kubernetes cluster\n(new swing capacity)"]
  end

  Up -->|"rebalance placements\nbased on allocation"| M
  Up -->|"rebalance placements\nbased on allocation"| K

  subgraph K8s["Kubernetes control plane"]
    API["kube-apiserver\n(APF + Protobuf)"]
    CM["kube-controller-manager\n(tuned QPS)"]
    SCH["kube-scheduler\n(tuned parallelism)"]
    ETCD["etcd"]
  end

  K --> K8s
  API <--> ETCD
  CM --> API
  SCH --> API
```

- 📄 Uber’s migration approach: **run Mesos and Kubernetes side-by-side per zone**, then use Up’s cluster selection to gradually rebalance services to Kubernetes without service-owner involvement.
- 📄 Uber’s guiding principles:
  - seamless upgrades (stay close to upstream/cloud versions),
  - reliable upgrades (validation and performance tests),
  - transparent/automated migration,
  - safe coexistence across both cluster types. (📄)

## 4. How it works — step by step

### Running example: migrating one service “payments-api”

💭 Hypothetical service:

- `payments-api` has 2,000 pods across zones, scales daily, and produces crash dumps.
- It uses gradual scaling to avoid shard thrash.

We’ll trace how Uber can migrate it with minimal developer involvement.

### 4.1 Side-by-side clusters + Up rebalancing

1. 📄 In each zone, Uber adds a Kubernetes cluster with extra “swing capacity” next to the existing Mesos cluster.
2. 📄 Up’s cluster selection rebalances services away from highly allocated clusters (Mesos) to lower-allocation clusters (Kubernetes).
3. 📄 Developers keep the same workflow and may not notice their pods are now scheduled in Kubernetes. (📄)

### 4.2 Keeping feature parity via platform extensions

Uber replicated key Mesos-era safety/UX features in Kubernetes (📄):

- **Artifacts after exit**: preserve crash dumps, heap profiles, logs.
- **Gradual scaling**: batch scaling changes safely.
- **Faster deployments**: reduce time-to-rollout via in-place updates and image prefetching.
- **UI at scale**: keep cluster UI responsive.

### 4.3 Scaling Kubernetes control plane to Uber’s churn

Uber’s performance plan (📄 + 🧠):

- Benchmark at target scale (7,500 nodes, 200k pods, 150 pods/sec).
- Tune “obvious knobs” first:
  - controller-manager and scheduler client QPS/burst and parallelism. (📄)
- Add isolation mechanisms:
  - APF to protect high-priority control-plane traffic from expensive list/get floods. (📄 + 📄)
- Reduce serialization cost:
  - switch JSON → Protobuf to lower CPU and bandwidth costs. (📄 + 📄)
- Optimize scheduler plugins:
  - speed up PodTopologySpread plugin processing. (📄)

## 5. Deep dive — internals

### 5.1 Large clusters: why API server load dominates

At Uber’s churn, many control-plane actions become “hot loops” (🧠):

- ReplicaSet/Deployment controllers constantly watch and update pods.
- Endpoints/EndpointSlice updates are frequent.
- Scheduler binds pods at high rate.

Two common API server failure patterns at scale (🧠):

- **CPU saturation** from JSON serialization + admission + auth.
- **Memory spikes** from large LIST responses or watch cache behavior.

Uber’s mitigation set is consistent with Kubernetes best practices (📄 + 📄):

- APF for overload behavior and isolation. (📄)
- Protobuf for efficiency. (📄)

### 5.2 Tuning QPS/burst and parallelism (what those knobs actually do)

📄 Uber: “We tuned the QPS settings and parallelism in the controller manager and scheduler.” (📄)

What these knobs mean (📄 + 🧠):

- 📄 `kube-controller-manager` has `--kube-api-qps` (default 20) and `--kube-api-burst` (default 30). (📄)
- 📄 `kube-scheduler` has a `parallelism` setting (defaults to 16) in `KubeSchedulerConfiguration`; client QPS/burst can also be set via config. (📄)

🧠 Interpretation:

- These are **client-side rate limits** for how fast components can call the API server.
- Raising them can reduce backlog and improve pod startup SLOs, but can also overwhelm the API server if done blindly.

Staff-level framing:

- You’re balancing a closed loop:
  - raising QPS reduces queueing in controllers/scheduler,
  - which increases API load,
  - which can increase tail latency and timeouts,
  - which triggers retries/backoff, creating load bursts.

### 5.3 APF: isolating expensive traffic and preventing starvation

📄 Uber: “We used API priority and fairness to limit expensive API calls like list and get.” (📄)

What APF provides (📄 from Kubernetes docs):

- request classification with FlowSchemas,
- priority levels with separate concurrency limits,
- fair queuing so one noisy controller can’t starve others,
- limited queuing to absorb bursts. (📄)

🧠 How to map Uber’s statement to concrete APF tactics:

- Put expensive `LIST`/`GET` from non-critical clients into a limited priority level with a small concurrency share.
- Ensure leader election / core controllers live in higher priority levels.
- Use flow distinguisher (by user/namespace) so one tenant can’t monopolize.

### 5.4 Protobuf vs JSON: why it matters at 150 pods/sec

📄 Uber: “We switched from JSON to Proto encoding for better performance.” (📄)

Kubernetes behavior (📄):

- 📄 Clients can request Protobuf: `Accept: application/vnd.kubernetes.protobuf`.
- 📄 Protobuf is “more efficient … for better performance at scale.” (📄)

🧠 What gets faster:

- serialization/deserialization CPU,
- wire bytes,
- GC pressure (fewer temporary allocations).

### 5.5 Scheduler hot path: PodTopologySpread plugin cost

📄 Uber modified PodTopologySpread plugin for faster processing. (📄)

Why this plugin is expensive (📄 from kube-scheduler source):

- It counts matching pods per topology domain by scanning pods on nodes (`countPodsMatchSelector`) during PreFilter, across constraints and nodes. (📄 from `podtopologyspread/filtering.go`)

🧠 What Uber likely optimized (without inventing specifics):

- reduce repeated selector matching,
- reduce map allocations / label lookups,
- improve caching or data locality,
- parallelize per-node computations.

🧠 This is a known upstream scalability hotspot; multiple upstream issues/PRs discuss profiling hot spots inside this plugin (especially selector matching and label-map access) at thousands of nodes and tens of thousands of pods. (📄)

### 5.6 Uber-specific customizations (feature parity)

#### Container artifacts retrieval (post-exit)

📄 Problem:

- Mesos allowed artifact access after container exit via local volumes + UI endpoint.
- Kubernetes deletes pod local volumes on pod deletion by default; native UI doesn’t expose these artifacts. (📄)

📄 Uber solution:

- add a **sidecar** that stays running after main container exits,
- a host **artifact uploader daemon** is triggered on exit,
- daemon compresses artifacts and uploads to blob store. (📄)

```mermaid
flowchart TD
  Pod["Pod: main container + sidecar"] --> Exit["Main container exits"]
  Exit --> Sidecar["Sidecar stays alive\n(keeps context/metadata)"]
  Exit --> Daemon["Host artifact uploader daemon"]
  Daemon --> Compress["Compress artifacts\n(core dump, heap profile, logs)"]
  Compress --> Blob["Blob store"]
  Blob --> UI["Up UI fetches artifacts"]
```

#### Gradual scaling

📄 Uber implemented a custom controller that breaks one scale operation into small batches and proceeds only after the previous batch completes successfully. (📄)

🧠 Why this matters:

- rapid scale-down can drop all workers for a shard,
- rapid scale-up can trigger resharding / ring convergence storms (e.g., Helix-based systems).

#### Faster deployments: CloneSet + image prefetching

- 📄 Uber adopted CloneSet for in-place updates and added an image prefetch daemon to reduce cold starts. (📄)
- 📄 OpenKruise CloneSet supports `InPlaceIfPossible` which updates images in-place when possible, avoiding pod replacement. (📄)

Key tradeoff (🧠):

- in-place updates speed rollouts but require careful readiness/endpoints handling and clear limits on which fields may change.

#### UI optimizations

- 📄 Native Kubernetes UI crashed/non-responsive at Uber scale; Uber added caching in multiple places to keep it responsive. (📄)

### 5.7 Unexpected snags: informer reconciliation and missed events

📄 Uber observed:

- “default informer reconciliation … replays events every 8–10 hours”
- missed deployment events during controller leadership changes could delay deployments by up to 10 hours. (📄)
- They added a “custom reconciliation mechanism” forcing reconciliation of high-level objects every 15 minutes. (📄)

Connecting to Kubernetes internals (📄 + 🧠):

- 📄 In client-go, a reflector resync period (if set) triggers `store.Resync()` (synthetic “touch all objects”) rather than a fresh list. (📄)
- 📄 controller-runtime’s default “SyncPeriod” is 10 hours (and it forces a full reconcile of cached objects), which matches the 8–10h anecdote. (📄 from controller-runtime issue #521)

🧠 Why “force reconciliation” helps:

- If a controller misses a watch event during leader changes or watch re-establishment, a periodic full reconcile acts as a safety net to converge desired→actual state sooner than waiting hours.

### 5.8 Faster rollbacks: from “progress deadline” to explicit heuristics

📄 Uber found `progressDeadlineSeconds` too implicit/slow; they built heuristics based on container restarts:

- “if more than 10% of pods restart 5+ times during rollout, signal Up to roll back.” (📄)

🧠 Why this is a strong signal:

- crash-looping often happens quickly,
- restart rate captures failures even when readiness checks are disabled or delayed.

## 6. Scaling & performance math

### 6.1 Throughput reality check (Uber numbers)

From the blog (📄):

- 120–130 pods/sec in a single cluster
- 1.5M pod launches/day

💭 If you sustained 125 pods/sec for 24h:

- \(125 \times 86{,}400 \approx 10.8M\) pods/day.

This mismatch is expected (🧠): the pods/sec number is peak in a busy cluster; 1.5M/day is fleet-wide aggregate with diurnal patterns and bursty deploys.

### 6.2 Why Protobuf and APF matter (back-of-envelope)

💭 Suppose each pod launch triggers ~20 API calls across controllers/scheduler (create/update/status/bind/endpoints, etc.).

- At 125 pods/sec, that’s ~2,500 API calls/sec of “pod-churn-related” traffic alone.

At this rate:

- CPU per request (serialization + admission) and overload isolation (APF) become first-order concerns.

### 6.3 Scheduler plugin cost at large node counts

📄 PodTopologySpread walks node/pod data structures in PreFilter, which is O(nodes × pods) per cycle in the worst case. (📄 from scheduler source)

This explains why Uber had to optimize it and why upstream invests in it for 5,000+ node clusters. (📄)

## 7. Design decisions & alternatives

### 7.1 Many small clusters vs fewer large clusters

- 📄 Industry common pattern: many ~1,500–2,000 node clusters.
- 📄 Uber chose the opposite: 5,000–7,500 node clusters to avoid fragmentation and reduce toil. (📄)

Tradeoff table (🧠):

| Approach | Pros | Cons |
|---|---|---|
| Many small clusters | Failure domains smaller; easier control plane | Fragmentation/stranded capacity; more clusters to operate |
| Few large clusters | Better bin packing; fewer control planes | Control-plane scaling becomes hard; upgrades higher risk |

### 7.2 CloneSet in-place update vs vanilla Deployment rolling update

- 📄 Uber chose CloneSet + image prefetch to speed up rollouts. (📄)
- 📄 OpenKruise documents that `InPlaceIfPossible` updates images/metadata in place when supported. (📄)

Tradeoff (🧠):

- faster rollouts vs tighter constraints on what is “safe” to update in place and more platform surface area.

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| **API server overload** | API latency + 429/5xx; APF queue depth | scheduler/controller lag; deploy stalls | APF isolates; lower client QPS; scale control plane | APF config; Protobuf; avoid large LISTs; benchmark (📄 + 📄) |
| **Scheduler bottleneck** | pods/sec drops; scheduler queue depth | pending pods accumulate | Increase scheduler parallelism cautiously; tune plugins | Tune `parallelism`; optimize heavy plugins; tune `percentageOfNodesToScore` (📄) |
| **Informer missed events / leader changes** | deployment stuck; reconcile lag | deployments delayed (hours) | Force periodic reconciliation (Uber: 15 min) (📄) | Robust controller design; shorter sync periods; watch reconnect hardening |
| **Bad rollout not caught by readiness** | restart storms | customer impact | Trigger rollback via restart heuristics (📄) | Strong health checks; explicit SLO-based rollout gating |
| **Artifacts lost on pod deletion** | missing debug artifacts | slower incident resolution | upload to blob store (📄) | sidecar + daemon architecture; retention policies |

## 9. Critical evaluation

- **Strengths**
  - 📄 Migration minimized developer disruption by leveraging Up as an abstraction layer.
  - 🧠 They attacked the real large-cluster pain points: control-plane load, scheduler hot paths, and “operational UX” like artifacts and rollbacks.
  - 📄 Commitment to upstream parity (“run same k8s versions as cloud providers”) reduces long-term fork burden. (📄)
- **Weaknesses / hidden assumptions**
  - 🧠 Large clusters concentrate blast radius; APF helps but doesn’t eliminate correlated failures.
  - 🧠 Custom controllers/operators can become a new source of incidents; Uber describes strategic pauses to fix edge cases (📄).
  - 🧠 In-place updates and prefetching can create subtle consistency issues if not carefully integrated with readiness/endpoints and multi-zone image distribution.
- **Improvements / questions to ask**
  - 🧠 What is the formal SLO for pod launch latency at 120+ pods/sec, and how do they test regressions per Kubernetes release?
  - 🧠 How is APF policy governed to prevent “priority inflation” by tenants?
  - 🧠 How do they isolate multi-tenant UI queries so a single user doesn’t generate huge LIST storms?

## 10. Interview angle (Staff / Principal)

### How to present this migration in an interview

- Start with “why”: ecosystem and long-term maintainability, not just features.
- Explain the migration strategy: side-by-side clusters + federation layer that hides platform details from users.
- Highlight the real engineering work:
  - control-plane scaling (QPS, APF, Protobuf),
  - scheduler plugin optimization,
  - restoring platform features (artifacts, gradual scaling, rollbacks),
  - handling unexpected correctness gaps (informer reconciliation).

### Follow-up questions with model answers

- **Q: How would you keep large-cluster API servers from falling over during a traffic spike?**  
  **A:** Use APF for isolation and fair queuing, ensure critical flows (leader election, core controllers) have priority, and reduce per-request CPU with Protobuf. Tune client QPS/burst conservatively and validate with benchmarks.

- **Q: Why does Protobuf help at scale?**  
  **A:** Kubernetes docs state Protobuf is a more efficient binary encoding; it reduces serialization/deserialization cost and bytes on the wire, which matters when you have thousands of API calls per second.

- **Q: What’s the risk of huge clusters vs many small ones?**  
  **A:** Fewer large clusters reduce fragmentation and toil but increase control-plane scaling difficulty and blast radius; you must invest heavily in benchmarking, isolation (APF), and scheduler performance.

### Common mistakes

- Migrating “platform” without providing feature parity (developers lose critical safety/UX).
- Only tuning QPS upward without overload isolation and serialization improvements.
- Treating informer/watch delivery as perfect; missing-event safety nets matter.

## 11. Key insights & reusable patterns

- **Abstract the substrate** (Mesos vs Kubernetes) behind a federation layer to enable transparent migration.
- **Benchmark first, then tune**: high-churn control planes need measured capacity.
- **Use isolation + efficiency**: APF (isolation) + Protobuf (efficiency) is a powerful combo.
- **Close the loop on rollout safety**: explicit rollback heuristics beat implicit timeouts.

## 12. Common misconceptions

- **“Kubernetes scales by default.”**  
  🧠 It scales well, but very large clusters require deliberate tuning and sometimes upstream/plugin optimizations.

- **“Informer resync fixes missing events.”**  
  📄 client-go resync re-delivers cached objects; it doesn’t necessarily re-list. You still need robust leader-change/watch-reconnect behavior and, sometimes, explicit reconciliation loops.

## 13. Revision cheat sheet

- Uber runs very large clusters (5–7.5k nodes) and high churn (120–130 pods/sec).
- Migration strategy: side-by-side Mesos+K8s per zone; Up cluster selection shifts capacity.
- Control-plane scaling: tune QPS/parallelism, APF, Protobuf; optimize scheduler plugins (PodTopologySpread).
- Feature parity: artifacts uploader, gradual scaling controller, CloneSet + image prefetch, UI caching.
- Unexpected: informer reconciliation lag → 15-min forced reconcile.
- Rollbacks: restart heuristics (10% pods restart 5+ times) triggers rollback.

## 14. Self-test questions

1) Why does APF help in a high-churn cluster?  
<details><summary>Answer</summary>
APF classifies requests into priority levels with separate concurrency limits and fair queuing, so noisy or expensive traffic (like large LIST/GET storms) can’t starve critical control-plane traffic such as controller and leader-election requests.
</details>

2) Why is Protobuf a control-plane optimization?  
<details><summary>Answer</summary>
Because it reduces the CPU and bytes required to serialize/deserialize API objects compared to JSON, which matters when components and users are issuing thousands of API calls per second.
</details>

3) What does informer resync do in client-go?  
<details><summary>Answer</summary>
When enabled, it periodically calls `store.Resync()` and re-delivers cached objects as synthetic update events. It is not necessarily a fresh LIST from the API server.
</details>

## References

- 📄 Uber Engineering: [Migrating Uber’s Compute Platform to Kubernetes: A Technical Journey](https://www.uber.com/us/en/blog/migrating-ubers-compute-platform-to-kubernetes-a-technical-journey/)
- 📄 Kubernetes docs: [API Priority and Fairness](https://kubernetes.io/docs/concepts/cluster-administration/flow-control/)
- 📄 Kubernetes docs: [API Concepts (Protobuf, chunked encoding)](https://kubernetes.io/docs/reference/using-api/api-concepts/)
- 📄 Kubernetes docs: [`kube-controller-manager` flags](https://kubernetes.io/docs/reference/command-line-tools-reference/kube-controller-manager/)
- 📄 Kubernetes docs: [`kube-scheduler` config API](https://kubernetes.io/docs/reference/config-api/kube-scheduler-config.v1/)
- 📄 Kubernetes docs: [Scheduler performance tuning](https://kubernetes.io/docs/concepts/scheduling-eviction/scheduler-perf-tuning/)
- 📄 Kubernetes issue: [PodTopologySpread performance discussion (includes `countPodsMatchSelector` profiling)](https://github.com/kubernetes/kubernetes/issues/128949)
- 📄 Kubernetes PR: [Optimize PodTopologySpread performance](https://github.com/kubernetes/kubernetes/pull/107623)
- 📄 client-go source: [`Reflector` resync behavior](https://github.com/kubernetes/client-go/blob/master/tools/cache/reflector.go)
- 📄 controller-runtime: [Why SyncPeriod default is ~10h](https://github.com/kubernetes-sigs/controller-runtime/issues/521)
- 📄 OpenKruise: [CloneSet](https://openkruise.io/docs/user-manuals/cloneset)

