# Kubernetes Infrastructure at Medium — Explained

> **Source:** [Kubernetes Infrastructure At Medium](https://medium.engineering/kubernetes-infrastructure-at-medium-d9e2444932ef) · Medium Engineering (Eduardo Barth) · Feb 14, 2023
> **Concept:** 08-cloud-kubernetes-and-cost
> **Related sources used:** none
> **Access notes:** medium.engineering blocked direct fetches, so the text came from the r.jina.ai reader proxy; the post's opening intro (if any, before 'How Are We Using Kubernetes?') may be missing; chart images not captured (their captions are in the text).
> **Reading time:** ~45 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: Medium runs production in **four availability zones (AZs)**, and they choose to run **one Kubernetes cluster per AZ** (so: **four distinct production clusters**).

📄 From the source: Kubernetes has newer features to express topology inside a single cluster (they point to “service topology”), but Medium hasn’t explored that yet.

📄 From the source: Over time, Medium found big benefits to the “4 clusters across 4 AZs” approach, including:

- 📄 From the source: **Traffic shifting across AZs via in-house tooling**. This is especially useful when a single zone has problems, whether because the cloud provider is having issues, or because some dependency in that zone is broken.
- 📄 From the source: **Gradual rollout of infrastructure changes** across production. If they want to test a Kubernetes add-on or a cluster-level configuration change, they can move most production traffic to three clusters while validating the change on the fourth (and only do this if they can’t already validate it on staging).

📄 From the source: Medium uses **Istio** as their service mesh. They manage **ingress and egress gateways** using multiple in-house controllers that keep configuration correct over time (“smooth configuration & reconciliation”) for flows from their CDN into all four clusters. They don’t go deeper on that in the post.

📄 From the source: For **configuration & management**, Medium uses **Terraform** plus in-house tooling. When they started, Terraform didn’t have many tools to streamline managing many Kubernetes clusters. So they wrote and maintain an internal app to **template**, **render**, and **apply** configurations consistently across clusters (production and internal staging).

📄 From the source: A major scaling goal has been to **right-size application resource requests** based on real utilization. This improved “bin-packing” (fitting pods onto nodes efficiently) and helped smooth scaling, but they still needed additional tuning and tools.

📄 From the source: One key tool they call out is the **cluster-overprovisioner** pattern (they link a Helm chart). Their simplified description:

- you define a number of replicas and how many resources each replica requests,
- you pick those values based on the “shape” of your scaling events.

📄 From the source: They describe a service they call **`backend-A`** that scales the most with traffic and needs “a good number of resources”.

📄 From the source: Medium sees frequent bursts where `backend-A` needs about **200 additional pods across all four clusters** to start absorbing requests. If those pods don’t scale quickly, Medium sees a sharp increase in **5xx errors**.

📄 From the source: Medium configures cluster-overprovisioner **in each cluster** to:

- request **slightly higher CPU & memory** than `backend-A` pods,
- run with a replica count of **50** (per cluster),
- rely on **Pod Priority / Preemption** plus the **cluster-autoscaler**.

📄 From the source: With those pieces configured, they get three benefits:

- cluster-overprovisioner keeps **~200 `backend-A`-pods-worth of resources** available “at any given time” for scale-up events (because 50 placeholder pods per cluster × 4 clusters = 200 placeholder pods total).
- when `backend-A` pods need to schedule, the placeholder pods get **preempted (evicted)** so the real pods can land immediately.
- after eviction, placeholder pods still want to run, so they try to reschedule, which **triggers node scale-up** via cluster-autoscaler.

📄 From the source: Put differently, cluster-overprovisioner “absorbs” the delay of node scale-up events while production pods scale smoothly.

📄 From the source: They show the impact on node-count graphs (across all 4 clusters):

- **Before** overprovisioning & right-sizing: total nodes regularly bursting over **800–900**.
- **After** overprovisioning + right-sizing: node-count peaks drop to closer to **~400** nodes typically, with peaks barely breaking **600**.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Availability zone (AZ) | A physically separate location inside one cloud region. Medium runs one production Kubernetes cluster per AZ so a single-zone issue doesn’t take out everything. |
| Kubernetes cluster | A control plane plus a set of worker nodes that run pods. Medium runs four production clusters (one per AZ). |
| Node | A VM/host that runs pods. The blog’s charts report total node counts across all clusters (800–900 before; ~400 typical after; peaks barely over 600 after). |
| Pod | The unit Kubernetes schedules (one or more containers). Medium scales services by adding pods (“200 additional pods across all four clusters”). |
| Replica / replicas | A count of identical pods (usually via a Deployment). The overprovisioner runs 50 placeholder replicas per cluster. |
| Scheduler (kube-scheduler) | The component that chooses a node for each pending pod. It uses resource requests, priorities, constraints, and available capacity to place pods. |
| Resource requests | The CPU/memory a pod declares it needs. Scheduler uses requests (not actual usage) to bin-pack pods onto nodes. |
| Right-sizing | Adjusting requests closer to real usage so the scheduler can pack pods more efficiently (less wasted “reserved” space). |
| Bin-packing | Fitting pods onto nodes like items into bins, based on requests and constraints. Better requests → fewer nodes for the same workload. |
| Burst scaling event | A sudden traffic increase that requires adding many pods quickly. Medium’s `backend-A` needs ~200 extra pods across production during bursts. |
| 5xx errors | Server-side HTTP errors that spike when `backend-A` can’t scale fast enough to absorb load. |
| Cluster-autoscaler | A Kubernetes component that adds/removes nodes based on unschedulable pods (or wasted nodes). Medium uses it so evicted placeholder pods trigger node scale-up. |
| Pod Priority | A numeric rank assigned via `PriorityClass`. Higher-priority pods can evict lower-priority ones when the cluster is full. |
| Preemption | Scheduler-driven eviction of lower-priority pods so higher-priority pods can schedule. Medium uses it to evict placeholder pods in favor of `backend-A`. |
| Eviction | Terminating a pod so it stops consuming resources. In this note, eviction happens via priority preemption (not voluntary disruption budgets). |
| cluster-overprovisioner | A pattern/tool that runs low-priority placeholder pods to keep “warm” schedulable capacity, then gets out of the way via preemption during bursts. |
| Placeholder pod | A low-priority pod whose main purpose is to reserve capacity so the cluster can react faster to bursts. |
| Service mesh | Infrastructure that manages service-to-service traffic (routing, telemetry, mTLS) via sidecars/gateways. Medium’s mesh of choice is Istio. |
| Istio | A service mesh implementation. Medium uses Istio ingress/egress gateways and in-house controllers to reconcile configuration. |
| Ingress gateway | The entry point into the mesh/cluster for inbound traffic (e.g., from a CDN). Medium manages ingress across four clusters. |
| Egress gateway | A controlled exit point from the mesh/cluster for outbound traffic (to dependencies). Medium manages egress via controllers. |
| Controller / reconciliation | A Kubernetes pattern: a control loop that continuously makes real state match desired state. Medium mentions in-house controllers for gateways. |
| CDN | A front door for user traffic. Medium routes CDN traffic into four clusters. |
| Terraform | Infrastructure-as-code tool used to declare and apply cluster configuration. Supporting term in this note. |
| Templating (in-house tooling) | Medium’s internal app that templates/renders/applies Terraform/static configs to keep a consistent source of truth across clusters. Supporting term in this note. |
| “One cluster per AZ” topology | A multi-cluster design where each cluster maps to one availability zone, enabling per-zone traffic shifting and safer infra rollouts. |

## TL;DR (5 bullets max)

- **Medium runs production as 4 Kubernetes clusters across 4 AZs**, which enables AZ-level traffic shifting and safer infrastructure rollouts. (📄)
- **They use Istio** and in-house gateway controllers to manage ingress/egress consistently across clusters. (📄)
- **They reduced node-count volatility** by right-sizing resource requests and adopting the cluster-overprovisioner pattern. (📄)
- **The overprovisioner keeps 200 pods worth of capacity warm** (50 placeholder pods × 4 clusters), then yields to `backend-A` via **priority preemption** and triggers **cluster-autoscaler** scale-ups. (📄 + 🧠)
- **Node counts improved** from regular bursts over **800–900** nodes to ~**400** typical with peaks barely over **600** (across all 4 clusters). (📄)

## 1. Prerequisites — concepts you need first

### 1.1 Availability zones, and why “one cluster per AZ” is a real design choice

**What it is (plain words):** An AZ is a fault domain. Putting each AZ behind its own Kubernetes cluster turns “zone trouble” into “one cluster degraded” instead of “the whole cluster degraded.”

**Why it matters here:** Medium explicitly uses four clusters so they can **shift traffic away from a bad AZ**, and do cluster-level changes gradually.

**How it works (tiny worked example):** Imagine traffic is normally split evenly:
- Cluster-AZ1: 25% of requests
- Cluster-AZ2: 25%
- Cluster-AZ3: 25%
- Cluster-AZ4: 25%

If AZ2 has packet loss, Medium’s in-house tooling can shift weights to:
- AZ1: 34%, AZ2: 0%, AZ3: 33%, AZ4: 33%

🧠 Engineering knowledge: This “traffic shifting” usually lives at or above the L7 load balancer / CDN layer (or via global traffic management) and must be paired with careful state design (sessions, caches, databases) so shifting doesn’t break correctness.

### 1.2 Pods, nodes, and the scheduler’s “bin packing” model

**What it is:** Kubernetes schedules **pods** onto **nodes**. The scheduler uses declared **resource requests** to decide if a pod fits on a node.

**Why it matters here:** Medium’s cost and stability improvements depend on right-sizing requests so packing is efficient and predictable.

**How it works (tiny worked example):** Suppose a node has **8 CPU** and **32 GiB RAM** allocatable.
- Pod X requests 2 CPU / 8 GiB
- Pod Y requests 2 CPU / 8 GiB
- Pod Z requests 2 CPU / 8 GiB
- Pod W requests 2 CPU / 8 GiB

These 4 pods fit exactly (8 CPU, 32 GiB). If each pod *actually* uses 0.8 CPU / 3 GiB but still **requests** 2 CPU / 8 GiB, the scheduler must reserve the larger numbers anyway → fewer pods per node → more nodes.

### 1.3 Resource requests vs limits, and what “right-sizing” really changes

**What it is:** Requests influence **scheduling**; limits influence **runtime enforcement** (CPU throttling / memory OOM kill).

**Why it matters here:** Medium’s improvement is about **requests**: right-sized requests let the scheduler pack pods better and reduce node count volatility.

**How it works (tiny worked example):**
- 💭 Assumption / hypothetical: `backend-A` pod requests 2 CPU / 4 GiB but typically uses 1 CPU / 2 GiB.
- If you reduce requests to 1 CPU / 2 GiB (after measurement), each node can host ~2× as many pods (in the CPU dimension), cutting needed node count for the same replicas.

🧠 Engineering knowledge: Right-sizing is safest when paired with alerting and gradual rollout, because under-requesting can cause noisy-neighbor CPU contention and memory pressure.

### 1.4 Cluster-autoscaler: scaling nodes from “unschedulable pods”

**What it is:** Cluster-autoscaler (CA) adds nodes when pods can’t be scheduled because the cluster is out of capacity, and removes nodes when they’re underutilized.

**Why it matters here:** Medium relies on CA to turn “placeholder pods trying to come back” into a **node scale-up**.

**How it works (tiny worked example):**
- You create 10 pods that each request 2 CPU, but your cluster only has room for 8.
- The remaining 2 pods stay **Pending** with a reason like “Insufficient cpu.”
- CA observes these pending pods and asks the underlying node group to add more nodes, until they can schedule.

### 1.5 Pod priority, preemption, and why it can make bursts feel “instant”

**What it is:** Pod priority lets the scheduler evict lower-priority pods to make room for higher-priority pods.

**Why it matters here:** Medium’s cluster-overprovisioner depends on placeholder pods being evictable so `backend-A` can schedule immediately during bursts.

**How it works (tiny worked example):**
- A node is full based on requests.
- A high-priority `backend-A` pod arrives, can’t fit anywhere.
- Scheduler selects one or more lower-priority placeholder pods as victims, evicts them, and then places `backend-A` immediately.

🧠 Engineering knowledge: Preemption is powerful but risky if priorities are misconfigured (you can evict important workloads). It also interacts with disruption budgets, termination grace periods, and startup time.

### 1.6 The cluster-overprovisioner pattern: “pay a little to buy time”

**What it is:** Run low-priority placeholder pods that reserve capacity (CPU/memory). During a burst, real pods preempt them and schedule immediately; the placeholders then trigger node scale-up so the reserved capacity is rebuilt.

**Why it matters here:** This is the core of Medium’s “smooth scaling without disruption” story for `backend-A`.

**How it works (tiny worked example):**
- You want room for 200 extra `backend-A` pods across production without waiting for new nodes.
- You run 200 placeholder pods total, at lower priority, that request a bit more than `backend-A`.
- When `backend-A` needs to grow, it takes that space instantly; CA later adds nodes so placeholders can come back.

## 2. The problem

📄 From the source: Medium’s production is spread across **four AZs**, and they run **four clusters** to match.

📄 From the source: Some services (their example `backend-A`) see **frequent bursts** and must add around **200 pods across all clusters** to start absorbing requests.

📄 From the source: If those pods don’t scale fast enough, they see a sharp increase in **5xx errors**.

🧠 Engineering knowledge: In many Kubernetes setups, the long pole during bursts is not “creating pod objects” (fast), but:
- waiting for **nodes** to be created and join the cluster (slow),
- pulling images and starting containers (can be slow),
- and “capacity fragmentation” from inaccurate requests (causes pods to remain Pending).

📄 From the source: Medium invested in right-sizing requests to improve bin packing and reduce wasted capacity, but still needed additional tuning/tools to smooth bursts and node-count churn.

## 3. The solution at a glance

```mermaid
flowchart LR
  U[Users] --> C[CDN]

  subgraph AZ1["AZ1 cluster"]
    IG1["Istio ingress gateway"]
    S1["Services (pods)"]
    OG1["Istio egress gateway"]
  end

  subgraph AZ2["AZ2 cluster"]
    IG2["Istio ingress gateway"]
    S2["Services (pods)"]
    OG2["Istio egress gateway"]
  end

  subgraph AZ3["AZ3 cluster"]
    IG3["Istio ingress gateway"]
    S3["Services (pods)"]
    OG3["Istio egress gateway"]
  end

  subgraph AZ4["AZ4 cluster"]
    IG4["Istio ingress gateway"]
    S4["Services (pods)"]
    OG4["Istio egress gateway"]
  end

  C -->|"Traffic shifting weights"| IG1
  C -->|"Traffic shifting weights"| IG2
  C -->|"Traffic shifting weights"| IG3
  C -->|"Traffic shifting weights"| IG4

  IG1 --> S1 --> OG1
  IG2 --> S2 --> OG2
  IG3 --> S3 --> OG3
  IG4 --> S4 --> OG4
```

In one sentence: 📄 Medium runs **four independent production clusters** (one per AZ) and routes traffic across them, then smooths burst scaling by combining **right-sized requests** with a **cluster-overprovisioner + priority preemption + cluster-autoscaler** setup so `backend-A` can add pods immediately without waiting for nodes.

## 4. How it works — step by step

### Running example (we’ll trace this end-to-end)

📄 From the source: During traffic bursts, `backend-A` needs about **200 additional pods across all four clusters**. Medium configures cluster-overprovisioner with **50 placeholder replicas per cluster** (4 clusters → 200 placeholders total), each requesting slightly more CPU/memory than a `backend-A` pod.

💭 Assumption / hypothetical (to make the mechanics concrete): assume:
- each `backend-A` pod requests **2 CPU, 4 GiB**
- each placeholder pod requests **2.2 CPU, 4.4 GiB**
- each node has **16 CPU, 64 GiB** allocatable

This makes placeholders “just a bit bigger,” ensuring that if a placeholder fits, a `backend-A` pod fits too (and preempting one placeholder yields enough space for one `backend-A` pod).

### Numbered flow (a burst happens)

1. 📄 A burst arrives at the CDN.
2. 📄 CDN routes requests across the 4 clusters based on Medium’s traffic-shifting weights.
3. 🧠 Per cluster, autoscaling logic (often HPA or custom scaling) increases desired replicas for `backend-A`, creating many pending pods.
4. 🧠 Scheduler tries to place the new `backend-A` pods, but nodes are already mostly “full” because placeholder pods are reserving headroom.
5. 📄 Because `backend-A` pods are higher priority, scheduler **preempts/evicts** placeholder pods to make room.
6. 🧠 The evicted placeholder pods become Pending and repeatedly fail to schedule (“Insufficient cpu/memory”).
7. 📄 Cluster-autoscaler notices these unschedulable placeholder pods and scales the node pool up.
8. 🧠 New nodes join; placeholders reschedule; the reserved headroom is restored for the next burst.
9. 📄 Result: `backend-A` scales quickly (fewer 5xx spikes), and node-count graphs become smoother. Medium reports moving from regular bursts over **800–900** nodes to ~**400** typical with peaks barely over **600** nodes (across all clusters).

### Sequence diagram (zoomed in on one cluster)

```mermaid
sequenceDiagram
  participant CDN as CDN
  participant IG as IstioIngressGateway
  participant AS as BackendAutoscaler
  participant S as KubeScheduler
  participant OP as OverprovisionerPods
  participant CA as ClusterAutoscaler
  participant NG as NodeGroup

  CDN->>IG: Burst traffic increases
  IG->>AS: Higher load observed
  AS->>S: Create higher-priority backend-A pods
  S->>OP: Preempt low-priority placeholders
  S->>S: Schedule backend-A onto freed slots
  OP->>CA: Placeholders pending, no room
  CA->>NG: Request more nodes
  NG->>CA: New nodes registered
  CA->>S: Capacity increased
  S->>OP: Reschedule placeholders
```

## 5. Deep dive — internals

### 5.1 One cluster per AZ (4 clusters) and AZ traffic shifting

In simple terms: 📄 Medium runs **four production clusters**, one per AZ, so they can **move traffic away** from a troubled zone and canary cluster-level changes safely.

#### What “traffic shifting” implies operationally

📄 From the source: Medium has “in-house tooling” to shift traffic across AZs.

🧠 Engineering knowledge: To make this safe, you typically need:
- **Health signals per cluster/AZ** (error rate, latency, saturation) to decide when to drain traffic.
- **Fast rollback** (flip weights back) if the shift causes secondary overload.
- **State-aware design**:
  - If sessions are sticky, you need a plan for session loss or cross-AZ session stores.
  - If caches are local to each AZ, shifting can cause cache misses and load spikes.

#### A concrete “shift away from a bad AZ” playbook (worked example)

💭 Assumption / hypothetical: Suppose AZ3 has a broken dependency (e.g., can’t reach an external auth provider).

You might execute:
1. Set CDN weights from 25/25/25/25 to 34/33/0/33 over a few minutes.
2. Watch error rate in AZ1/AZ2/AZ4 rise (expected), ensure it stays within SLO.
3. Keep AZ3 cluster up but drained to run diagnostics.

Tradeoff: You temporarily run the remaining clusters hotter, which increases the importance of predictable bin packing and rapid burst handling (exactly what the rest of the post addresses).

### 5.2 Istio ingress/egress gateways in a 4-cluster world

In simple terms: 📄 Medium uses Istio and manages **ingress/egress gateways** with in-house controllers so traffic from the CDN enters each cluster consistently, and outbound traffic exits in controlled ways.

#### What ingress vs egress gateways do (and why you’d want both)

🧠 Engineering knowledge:
- An **ingress gateway** is the “front door” into the mesh/cluster. It can terminate TLS, apply routing rules, and enforce policies before traffic reaches services.
- An **egress gateway** is a “choke point” for outbound traffic. It’s useful for policy (allowed destinations), identity, and observability for calls to external dependencies.

#### Why controllers matter (reconciliation)

📄 From the source: Medium mentions “in-house controllers” that ensure smooth configuration & reconciliation.

🧠 Engineering knowledge: In Kubernetes, a controller continuously:
1. reads desired state (custom resources, config, templates),
2. observes current state,
3. applies changes until current matches desired.

In a 4-cluster setup, controllers are often the difference between:
- “we updated routing in one cluster and forgot the other three,” and
- “we have a single source of truth that gets applied everywhere.”

#### Diagram: CDN to 4 clusters through gateways

```mermaid
flowchart TD
  CDN["CDN"] -->|"per-AZ weights"| LBR["Edge routing policy"]
  LBR --> IG1["AZ1 Istio ingress gateway"]
  LBR --> IG2["AZ2 Istio ingress gateway"]
  LBR --> IG3["AZ3 Istio ingress gateway"]
  LBR --> IG4["AZ4 Istio ingress gateway"]

  IG1 --> SVC1["backend-A and other services"]
  IG2 --> SVC2["backend-A and other services"]
  IG3 --> SVC3["backend-A and other services"]
  IG4 --> SVC4["backend-A and other services"]

  SVC1 --> EG1["AZ1 Istio egress gateway"]
  SVC2 --> EG2["AZ2 Istio egress gateway"]
  SVC3 --> EG3["AZ3 Istio egress gateway"]
  SVC4 --> EG4["AZ4 Istio egress gateway"]
```

### 5.3 Resource requests, bin-packing, and “right-sizing”

In simple terms: 📄 Medium reduced wasted capacity by aligning **resource requests** with real usage, so the scheduler can pack pods better and node counts smooth out.

#### Why wrong requests cause “phantom full clusters”

🧠 Engineering knowledge: Scheduler capacity is based on **sum of requests**, not sum of usage. So a cluster can look “full” while CPUs are idle, if requests are too high.

Worked example (small numbers):
- Node allocatable: 8 CPU
- Pod requests: 2 CPU each
- You can schedule 4 pods.
- If actual usage is 0.7 CPU each, the node uses 2.8 CPU but cannot schedule a 5th pod due to requests.

Right-sizing reduces this gap, which can reduce:
- the number of nodes you need (cost),
- the number of “unschedulable pod” events (stability),
- and autoscaler churn (operational load).

#### How right-sizing interacts with bursty workloads

🧠 Engineering knowledge: Burst handling depends on both:
- having enough replicas quickly (pod scaling), and
- having enough *schedulable* headroom (node capacity).

Right-sizing helps the second part by making headroom estimation more accurate. Medium then adds the overprovisioner pattern to handle the remaining “node scale-up delay” problem.

### 5.4 Pod priority and preemption (what actually happens)

In simple terms: A high-priority pod can cause Kubernetes to **evict** lower-priority pods so it can schedule immediately.

📄 From the source: Medium uses Kubernetes Pod Priority/Preemption so `backend-A` can preempt placeholder pods.

#### The mental model: priorities turn the scheduler into a “resource auction”

🧠 Engineering knowledge:
- Every pending pod has a priority number.
- When a high-priority pod can’t fit anywhere, the scheduler searches for victim pods with lower priority to evict.
- Eviction frees “requested resources” on a node, letting the high-priority pod schedule.

Worked example:
- Node: 8 CPU allocatable
- Placeholders: four pods, each requests 2 CPU, low priority → node is full
- A `backend-A` pod (2 CPU, higher priority) arrives
- Scheduler evicts one placeholder (2 CPU freed), then schedules `backend-A` in its place

#### What you must get right (operational caveats)

🧠 Engineering knowledge:
- Placeholder pods must be explicitly lower priority than real workloads.
- Termination grace periods should be short for placeholders so eviction frees space quickly.
- You must ensure critical system components (DNS, CNI, gateways) are *not* preempted.

### 5.5 Cluster-autoscaler (CA) and why placeholder pods can drive node scale-up

In simple terms: CA adds nodes when it sees pods stuck Pending due to insufficient capacity.

📄 From the source: Medium relies on CA so evicted overprovisioner pods trigger node scale-up.

#### The “delayed refill” loop (worked example with Medium’s numbers)

📄 From the source: Medium configures 50 placeholder replicas per cluster.

Consider one cluster during a burst:
1. `backend-A` needs +50 pods in this cluster (because +200 across 4 clusters).
2. Scheduler preempts ~50 placeholder pods to make room.
3. Those 50 placeholders become Pending.
4. CA sees 50 pending pods that cannot schedule.
5. CA scales the node group until those 50 placeholders can fit again.

🧠 Engineering knowledge: This works because CA uses pending pods as a signal for capacity shortfall. Placeholders are essentially a controlled way to “keep pressure” on the system to maintain headroom.

### 5.6 The cluster-overprovisioner pattern at Medium (the `backend-A` example)

In simple terms: 📄 Medium runs 200 low-priority placeholder pods across production to keep 200 pods worth of capacity warm, then uses preemption + autoscaling to refill that buffer after bursts.

#### Reconstructing the blog’s exact configuration

📄 From the source:
- Need: around **200 additional `backend-A` pods across all four clusters** during bursts.
- Configuration: cluster-overprovisioner in each cluster with **50** replicas.
- Placeholder requests: **slightly higher CPU & memory than `backend-A`**.
- Mechanisms: **priority preemption** + **cluster-autoscaler**.

That’s the whole pattern in three lines of math:
- 4 clusters × 50 placeholder pods/cluster = **200 placeholders total**
- those 200 placeholders reserve **~200 `backend-A` pods worth** of capacity
- during bursts, `backend-A` steals that capacity immediately

#### Diagram: overprovisioner as a “capacity capacitor”

```mermaid
flowchart LR
  subgraph Cluster["One production cluster (one AZ)"]
    OP["Overprovisioner (50 low-priority pods)"]
    BA["backend-A (high-priority pods)"]
    SCH["Scheduler"]
    CA["Cluster-autoscaler"]
  end

  BA -->|"needs burst capacity"| SCH
  SCH -->|"preempts"| OP
  OP -->|"becomes Pending"| CA
  CA -->|"adds nodes"| Cluster
  CA -->|"refills headroom"| OP
```

#### Why “slightly higher requests” is a subtle but important detail

📄 From the source: Placeholders request slightly higher CPU & memory than `backend-A`.

🧠 Engineering knowledge: This is defensive engineering:
- If placeholders are bigger, then evicting 1 placeholder is *guaranteed* to free enough resources for 1 `backend-A` pod (assuming similar constraints).
- It also avoids “fragmentation traps” where you free space that is technically enough in total, but not enough on any single node to fit a new pod.

### 5.7 Configuration & management: Terraform plus in-house templating (supporting term)

In simple terms: 📄 Medium uses Terraform plus an internal templating tool to keep a single source of truth and apply consistent cluster config across multiple clusters.

📄 From the source: Their in-house app helps templatize, render, and apply configs across production and staging clusters.

🧠 Engineering knowledge: This is a classic “multi-cluster drift” problem. Templates reduce copy/paste and make it possible to roll out config changes gradually (cluster by cluster), which ties back to Medium’s “gradual rollout of infrastructure changes” benefit.

#### Diagram: “render once, apply everywhere (safely)”

```mermaid
flowchart LR
  Repo["Config repo (templates + static config)"] --> Render["In-house render tool"]

  Render --> TF1["Terraform plan/apply (AZ1 cluster)"]
  Render --> TF2["Terraform plan/apply (AZ2 cluster)"]
  Render --> TF3["Terraform plan/apply (AZ3 cluster)"]
  Render --> TF4["Terraform plan/apply (AZ4 cluster)"]

  TF1 --> C1["Cluster state (AZ1)"]
  TF2 --> C2["Cluster state (AZ2)"]
  TF3 --> C3["Cluster state (AZ3)"]
  TF4 --> C4["Cluster state (AZ4)"]
```

Worked example (what this prevents): 💭 Assume you need to change an Istio gateway policy across all clusters. Without templates, you might hand-edit four near-identical Terraform modules and accidentally skip AZ3. With a render/apply pipeline, the change is expressed once and rolled out cluster-by-cluster (and you can shift traffic away from the cluster you’re updating).

## 6. Scaling & performance math

### 6.1 What the blog’s numbers imply

📄 From the source:
- Burst need: ~**200** additional `backend-A` pods across 4 clusters.
- Warm buffer: **50** placeholders per cluster (so 200 placeholders total).
- Node counts: regular bursts over **800–900** nodes before; ~**400** typical after with peaks barely over **600**.

### 6.2 How much “warm capacity” is that, approximately?

💭 Assumption / hypothetical (because the blog does not give CPU/memory numbers): assume each `backend-A` pod requests 2 CPU / 4 GiB.

Then 200 pods correspond to:
- CPU: 200 × 2 = **400 vCPU** of warm schedulable capacity
- Memory: 200 × 4 = **800 GiB** of warm schedulable capacity

🧠 Engineering knowledge: Whether this is “expensive” depends on:
- node sizes,
- how much of that headroom would otherwise be idle,
- and the cost of 5xx errors and degraded user experience during bursts.

### 6.3 Where the real latency comes from during bursts

🧠 Engineering knowledge: The burst timeline often looks like:
- Seconds: scaler increases desired replicas; pods are created.
- Seconds to minutes: scheduler tries to place pods, but cluster is full.
- Minutes: cluster-autoscaler provisions nodes, cloud boots instances, nodes join.

Medium’s pattern shifts the critical path:
- `backend-A` pods schedule in seconds by taking over reserved space,
- node provisioning happens “in the background” while the service is already absorbing load.

### 6.4 What changes at 10× and 100× (conceptually)

💭 Assumption / hypothetical: If bursts become 10× larger (need 2000 additional pods), a fixed buffer of 200 placeholders is no longer enough.

At higher scale, you likely need some combination of:
- multiple tiers of buffers (small fast buffer + slower predictive scaling),
- per-service buffers (not one-size-fits-all),
- and/or faster node provisioning tooling (e.g., a different autoscaler approach).

📄 From the source: Medium does not discuss these; they describe a design sized to their observed burst “shape.”

## 7. Design decisions & alternatives

### 7.1 “4 clusters across 4 AZs” vs “1 cluster with topology-aware routing”

| Choice | Pros | Cons | When to choose |
|---|---|---|---|
| Four clusters (one per AZ) | 📄 Easy AZ traffic shifting, strong blast-radius boundaries, safer cluster-level rollouts | More operational overhead (configs, upgrades, observability) and potential consistency/drift challenges | When you value blast radius and operational safety, and can afford multi-cluster tooling |
| One cluster with topology features | Less duplication (one control plane), simpler “single cluster” mental model | AZ failures can still cascade if not carefully isolated; rolling infra changes are riskier | When your topology and tooling is mature and you want to minimize multi-cluster complexity |

📄 From the source: Medium acknowledges Kubernetes has topology mechanisms but hasn’t explored them yet.

### 7.2 Handling bursts: overprovisioner vs alternatives

| Approach | What it does | Tradeoffs |
|---|---|---|
| Cluster-overprovisioner (Medium’s choice) | Keeps placeholder pods reserving headroom; uses preemption + CA to refill | Costs extra headroom; requires careful priority configuration; can evict placeholders frequently |
| Bigger steady-state node pool | Keep more nodes always running | Simple, but potentially much higher cost; still may be inefficient if requests are wrong |
| Faster node provisioning | Optimize autoscaler and node bootstrap time | Great when possible, but often limited by cloud boot time, images, and networking |
| Predictive scaling | Scale ahead of expected bursts | Needs good forecasting; wrong predictions waste cost or miss bursts |

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| One AZ has a cloud/provider issue | AZ-level error rate/latency, dropped packets | User errors/timeouts if traffic stays in bad AZ | 📄 Shift traffic to other clusters via tooling | Practice runbooks, automated health-based weight changes, capacity headroom elsewhere |
| Traffic shift overloads remaining clusters | CPU/memory saturation, p99 latency, 5xx | Secondary outage in “healthy” AZs | Gradually shift, cap weights, roll back quickly | Load testing, per-cluster SLOs, ensure bin packing and burst buffers are adequate |
| Priorities misconfigured (placeholders too high) | Pods Pending, preemption not happening | `backend-A` can’t schedule fast → 5xx spikes | Fix `PriorityClass`, redeploy | Policy checks, staging validation, alerts on preemption outcomes |
| Priorities misconfigured (real workloads too low) | Unexpected evictions of important pods | Outage due to evicting gateways/system pods | Disable preemption temporarily, raise priorities | Reserve system resources, separate node pools, protect critical components |
| Cluster-autoscaler misconfigured or broken | Pending pods accumulate, no new nodes | Buffer can’t be refilled; later bursts fail | Fix CA, scale nodes manually | CA health checks, autoscaler metrics/alerts, safe defaults for node groups |
| Right-sizing goes too far (requests too small) | CPU throttling, OOM kills, p99 rises | Reduced stability, cascading retries | Roll back requests, increase limits/requests | Gradual rollout, per-service SLO guardrails, VPA recommendations with human review |
| Overprovisioner too large | Higher steady-state cost | Wastes nodes and budget | Reduce replicas or requests | Periodic tuning based on observed burst shapes, cost dashboards |

## 9. Critical evaluation

**Strengths (why this is good engineering):**
- 📄 Clear blast radius and operational control with 4 clusters and traffic shifting.
- 📄 The overprovisioner pattern directly targets a real pain point: node provisioning delay during bursts.
- 🧠 Combining right-sizing + overprovisioning is synergistic: better requests make the buffer more predictable and less wasteful.

**Weaknesses / hidden assumptions:**
- 🧠 Preemption assumes evictions are quick and safe; long termination grace periods or stateful placeholders can blunt the benefit.
- 🧠 Multi-cluster complexity is real: config drift, uneven capacity, and different failure modes per cluster.
- 💭 Assumption / hypothetical: The “50 placeholders per cluster” is tuned to current burst shape; traffic pattern changes may require retuning.

**Improvements you might consider (general ideas, not Medium-specific):**
- 🧠 Make the buffer adaptive: scale placeholder replicas based on time-of-day patterns or recent burst rate.
- 🧠 Separate node pools: keep placeholders on a dedicated cheaper pool if your workload allows, reducing interference with critical pods.
- 🧠 Measure the actual time saved: track “time to schedulable capacity” for `backend-A` before/after.

## 10. Interview angle (Staff / Principal)

### How to present this design in an interview

Start with the requirements: “We have multi-AZ production, frequent bursty traffic for a heavy service, and 5xx spikes when capacity can’t appear quickly enough. We need a design that reduces blast radius and improves burst response while controlling cost.”

Then present the core insight: “In Kubernetes, scaling pods is fast, scaling nodes is slow. So we pre-reserve schedulable capacity with low-priority placeholders and use preemption + cluster-autoscaler to refill.”

### Follow-up questions (with model answers)

**Q1: Why not just run a single cluster across AZs?**  
**A:** 📄 Medium’s stated benefits are AZ-level traffic shifting and safer infra rollouts. 🧠 A single cluster can do topology-aware routing, but you lose some blast-radius boundaries and might make cluster-level changes riskier.

**Q2: Why do placeholders request slightly more resources than `backend-A`?**  
**A:** 📄 That’s in the post. 🧠 It ensures that evicting one placeholder reliably frees enough space for one real pod, reducing fragmentation risks.

**Q3: What’s the biggest operational risk of using preemption?**  
**A:** 🧠 Misconfigured priorities can evict important workloads or fail to evict placeholders. You need careful `PriorityClass` design, protections for critical system pods, and monitoring around preemption events.

**Q4: How does cluster-autoscaler know to add nodes in this design?**  
**A:** 📄 The post says evicted placeholders still need to be rescheduled and trigger scale-up. 🧠 Concretely, they become pending/unschedulable, which CA treats as demand for more nodes.

**Q5: How would you tune the buffer size (50 per cluster)?**  
**A:** 📄 Medium says they understood the “shape” of scaling events. 🧠 You’d use historical burst sizes, acceptable error budgets, and cost tradeoffs; then adjust based on observed 5xx during bursts and node-churn metrics.

**Q6: What metrics would you watch to prove this worked?**  
**A:** 📄 Medium shows node-count smoothing and implies reduced 5xx during bursts. 🧠 I’d track time-to-capacity for `backend-A`, preemption counts, pending pod durations, CA scale-up latency, and node count volatility (plus cost).

### Common mistakes candidates make

- Treating “add pods” as the whole scaling story, ignoring node provisioning delay.
- Talking about requests/limits but not connecting them to scheduler bin packing.
- Proposing preemption without explaining the safety guardrails and failure modes.

## 11. Key insights & reusable patterns

- 📄 **Multi-cluster per AZ** can buy operational safety (traffic shifting, safer rollouts) at the cost of more tooling.
- 🧠 **Right-sizing requests** is one of the highest-leverage cost/perf improvements in Kubernetes because requests drive scheduling and node count.
- 📄 + 🧠 **Cluster-overprovisioner + preemption + cluster-autoscaler** turns slow node provisioning into a background task during bursts.
- 🧠 Think in timelines: “pods scale fast, nodes scale slow” is often the core scaling bottleneck.

## 12. Common misconceptions

- **“If CPU usage is low, the cluster isn’t full.”** False: it can be full in terms of requests.
- **“Cluster-autoscaler makes bursts instant.”** Not by itself; node provisioning can still take minutes.
- **“Preemption is always bad.”** It’s dangerous if misused, but it can be the right tool when you intentionally create low-priority, safely-evictable placeholders.

## 13. Revision cheat sheet

- **4 clusters / 4 AZs**: operational control, traffic shifting, safe rollouts (📄)
- **Right-size requests**: better bin packing, fewer nodes, smoother scaling (📄)
- **Overprovisioner**: 50 placeholders per cluster → 200 total warm buffer (📄)
- **Preemption**: `backend-A` evicts placeholders to schedule immediately (📄)
- **Cluster-autoscaler**: pending placeholders trigger node scale-up to refill buffer (📄)
- **Node-count result**: 800–900 bursting before → ~400 typical with peaks barely over 600 after (📄)

## 14. Self-test questions

1) Why do inaccurate resource requests increase node counts even if utilization is low?  
<details><summary>Answer</summary>
Because the scheduler reserves capacity based on requests. If requests are too large, pods “don’t fit” on nodes even when actual usage would. This reduces bin packing efficiency and forces more nodes.
</details>

2) In Medium’s setup, how many placeholder pods exist across production, and why?  
<details><summary>Answer</summary>
200 placeholders total: 50 per cluster × 4 clusters. The goal is to keep ~200 `backend-A` pods worth of resources warm for bursts.
</details>

3) What problem does the cluster-overprovisioner primarily solve: pod creation time or node provisioning time?  
<details><summary>Answer</summary>
Node provisioning time. It reserves schedulable capacity so real pods can land immediately while nodes scale up later to refill the buffer.
</details>

4) What triggers node scale-up in Medium’s described pattern?  
<details><summary>Answer</summary>
Evicted placeholder pods become pending/unschedulable and cluster-autoscaler reacts by adding nodes so those pods can be scheduled again.
</details>

5) What’s a key risk of using preemption, and how do you mitigate it?  
<details><summary>Answer</summary>
Risk: evicting important workloads or failing to evict placeholders due to wrong priorities. Mitigate with careful `PriorityClass` design, protections for critical system components, and monitoring for preemption outcomes.
</details>

6) The blog reports smoother node graphs after right-sizing + overprovisioning. What exact node-count numbers did they cite?  
<details><summary>Answer</summary>
Before: regularly bursting over 800–900 nodes across all 4 clusters. After: peaks drop to closer to ~400 nodes typically, with peaks barely breaking 600 nodes.
</details>

7) Why is it helpful that placeholder pods request slightly more CPU/memory than `backend-A`?  
<details><summary>Answer</summary>
It helps ensure that evicting one placeholder frees enough resources for one `backend-A` pod and reduces fragmentation edge cases.
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Title | “Kubernetes Infrastructure At Medium” | Title; 📰 section |
| How Are We Using Kubernetes? | Production spans four AZs and four unique clusters | 📰; §1.1; §5.1 |
| Kubernetes topology mechanisms | Kubernetes has newer “service topology” features, not explored | 📰; §7.1 |
| Benefit: traffic shifting | Can shift traffic across AZs with in-house tooling | 📰; §1.1; §5.1 |
| Traffic shifting usefulness | Helpful when one zone has a problem (cloud provider or dependency) | 📰; §5.1 worked playbook; §8 table |
| Benefit: gradual rollouts | Shift traffic to other three clusters to validate infra changes | 📰; §5.1; §5.7 |
| Istio choice | Service mesh is Istio | 📰; Keywords; §5.2 |
| Gateways | Manage ingress & egress gateways | 📰; Keywords; §5.2 diagrams |
| In-house controllers | Controllers reconcile gateway configs for CDN→clusters flows | 📰; Keywords; §5.2 (reconciliation explanation) |
| Configuration & Management heading | Terraform + in-house tooling | 📰; Keywords; §5.7 |
| Tool motivation | Few tools existed to streamline Terraform at the time | 📰; §5.7 |
| Internal app | Templatize, render, apply configs across clusters (prod + staging) | 📰; §5.7 |
| Source of truth | Templates+static config provide source of truth + process | 📰; §5.7 |
| Tuning for Scaling heading | Focus on bursts and right-sizing requests | 📰; §2; §5.3 |
| Right-sized requests | Requests tuned to true utilization | 📰; §5.3 |
| Bin-packing | Better bin packing and making most of nodes | 📰; §1.2; §5.3 |
| Smoothing scaling | Right-sizing smoothed scaling but needed more tooling | 📰; §2 |
| Cluster Over-Provisioner & Pod Preemption heading | Introduces the pattern/tool | 📰; §1.6; §5.6 |
| Tool description | Define replicas and their resources | 📰; §1.6; §5.6 |
| Workload selection | `backend-A` scales most and needs resources | 📰; Running example; §4; §5.6 |
| Burst size | Needs ~200 additional pods across 4 clusters for bursts | 📰; §2; §4; §5.6 |
| Failure symptom | If pods don’t scale quickly, 5xx errors spike | 📰; §2; Keywords |
| Placeholder sizing | Placeholders request slightly higher CPU & memory than `backend-A` | 📰; §4; §5.6 (why it matters) |
| Placeholder count | Replica count of 50 per cluster | 📰; §4; §5.5; §5.6; Self-test Q2 |
| Priority preemption | Uses Pod Priority/Preemption | 📰; §1.5; §5.4 |
| Cluster-autoscaler | Uses cluster-autoscaler | 📰; §1.4; §5.5 |
| Benefit 1 | Keeps ~200 backend-A-pods-worth of resources ready | 📰; §4; §5.6 |
| Benefit 2 | Placeholders get preempted in favor of backend-A | 📰; §4; §5.4; §5.6 |
| Benefit 3 | Evicted placeholders trigger node scale-up via CA | 📰; §4 sequence diagram; §5.5 |
| Summary claim | Overprovisioner absorbs node scale-up delay, enabling smooth scale | 📰; §4; §6.3 |
| Chart caption (before) | Nodes regularly bursting over 800–900 before | 📰; TL;DR; §6; Cheat sheet; Self-test Q6 |
| Chart caption (after) | Closer to ~400 nodes with peaks barely breaking 600 after | 📰; TL;DR; §6; Cheat sheet; Self-test Q6 |

## References

- Medium Engineering (Eduardo Barth). “Kubernetes Infrastructure At Medium.” `https://medium.engineering/kubernetes-infrastructure-at-medium-d9e2444932ef`
- Cached text used for this note: `https://r.jina.ai/https://medium.engineering/kubernetes-infrastructure-at-medium-d9e2444932ef`
- cluster-overprovisioner Helm chart (linked by the post): `https://github.com/deliveryhero/helm-charts/tree/master/stable/cluster-overprovisioner`
- Kubernetes Pod Priority and Preemption docs (linked by the post): `https://kubernetes.io/docs/concepts/scheduling-eviction/pod-priority-preemption/`
- Kubernetes cluster-autoscaler repo (linked by the post): `https://github.com/kubernetes/autoscaler/tree/master/cluster-autoscaler`
- Istio (linked by the post): `https://istio.io/`
