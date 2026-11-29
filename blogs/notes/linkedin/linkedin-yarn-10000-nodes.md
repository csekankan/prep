# Scaling LinkedIn's Hadoop YARN cluster beyond 10,000 nodes — Explained

> **Concept:** 06-data-platforms-and-batch-compute
> **Source:** [Scaling LinkedIn's Hadoop YARN cluster beyond 10,000 nodes](https://www.linkedin.com/blog/engineering/open-source/scaling-linkedin-s-hadoop-yarn-cluster-beyond-10-000-nodes) · LinkedIn Engineering · September 8, 2021
> **Related sources used:** none
> **Access notes:** fetched directly; images not captured, diagrams recreated from text
> **Reading time:** ~55 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: LinkedIn runs Hadoop as a backbone for analytics and ML. Their compute demand grew fast (they say they doubled cluster size year over year), and their largest cluster reached **~10,000 nodes**. As they approached that scale, **Hadoop YARN** (the compute resource manager in Hadoop) started showing performance limits.

📄 From the source: The post covers three things:

- Fixes for **cluster slowdowns** observed on the path to 10,000 nodes.
- How they **measured** and **forecasted** YARN scalability (with an open-source tool called **DynoYARN**).
- A long-term approach to go **beyond 10,000 nodes** using an in-house service called **Robin** (a load balancer that spreads jobs across multiple YARN clusters).

### What triggered the incident

📄 From the source: LinkedIn historically had **two Hadoop clusters** in one data center:

- A **primary cluster**: served main traffic, bound by both storage and compute.
- A **secondary cluster**: used for data obfuscation, mostly storage-bound with idle compute.

📄 From the source: To improve utilization, they **merged compute nodes** from the secondary cluster into the primary cluster as a **separate partition** (software partitioning).

📄 From the source: About **two months** after the merge, “things started falling apart.”

### What users saw, and what metrics showed

📄 From the source: After the merge, the combined cluster had **two partitions**: about **~4,000 nodes** and **~2,000 nodes** (“primary” and “secondary”).

📄 From the source: Users saw **hours-long delays** between job submission and scheduling, even when there were abundant resources.

📄 From the source: They inspected a scheduler throughput metric (queue **AggregatedContainerAllocation** / cluster container allocation speed).

- Pre-merge: about **500 containers/s** (primary) and **250 containers/s** (secondary), for **~750 containers/s** total across the two clusters.
- Post-merge: average around **~600 containers/s**, but often dropped to **~50 containers/s** for **multiple hours**.

📄 From the source: Profiling found expensive operations (like **DNS**) inside `@synchronized` blocks, which reduced parallelism. Moving those operations out improved throughput by **~10%**, but did not remove user delays.

### First mitigation: redefine fairness

📄 From the source: Parsing ResourceManager audit logs showed the scheduler often got “trapped” scheduling containers in **one queue** for long periods. Some queues had near-normal throughput; others dropped to almost zero, so users in those queues waited for hours.

📄 From the source: LinkedIn uses YARN **Capacity Scheduler**. It sorts queues by **utilization** and schedules the least-utilized queue first.

📄 From the source: They explain a starvation scenario with two queues:

- Queue A: 10% utilized, has many **short jobs** (high churn).
- Queue B: 20% utilized, has **long jobs** (low churn).

Since A stays less utilized due to churn, the scheduler keeps picking A over B. When scheduling throughput is limited, B can be starved for a long time (appearing like the scheduler is stuck).

📄 From the source: The merge changed the workload mix:

- Primary partition queues: more long-running **Spark** jobs for AI experiments and analysis.
- Secondary partition queues: more fast-churning **MapReduce** jobs.

The lower post-merge scheduling speed made the fairness problem visible.

📄 From the source: Their mitigation was to pick queues **with equal probability** (random queue selection) instead of by utilization. This immediately reduced the “trapped queue” effect. They contributed the patch upstream to Apache Hadoop.

### Root cause: wasted work in partition-aware scheduling

📄 From the source: The fairness mitigation did not fix the root throughput problem. They revisited partition scheduling logic.

📄 From the source: YARN ResourceManager does **synchronous** scheduling on **NodeManager heartbeats**: a node heartbeats, and the scheduler tries to allocate outstanding containers onto that node.

📄 From the source: In their setup, outstanding container requests were tagged to either the primary or secondary partition. If a container’s partition doesn’t match a node’s partition, that container cannot be allocated on that node.

📄 From the source: The inefficiency: when scheduling within a queue, the scheduler iterates applications in **FIFO** order. If a **primary** node heartbeats and the scheduler picks queue A, but the first **100** outstanding applications in that queue ask for **secondary** partition resources, YARN still tries (and fails) to match those requests to the primary node. That is guaranteed failure work repeated on every heartbeat.

📄 From the source: They optimized scheduling so that:

- When a **primary** node heartbeats, the scheduler only considers applications targeting the **primary** partition.
- When a **secondary** node heartbeats, it only considers applications targeting the **secondary** partition.

📄 From the source: After the change:

- Total average throughput returned to **parity** with pre-merge.
- Worst-case throughput improved by **~9×** (from **~50 containers/s** worst case to roughly the pre-merge level when both partitions were busy).

They contributed this optimization upstream as well.

### “What gets measured gets fixed”: monitoring scalability

📄 From the source: At smaller scales, user slowness was usually “logistics” (some queue was out of capacity). But at their current scale, ResourceManager-level scalability issues can cause widespread slowness, so they needed:

- A way to **measure and respond** to RM slowness.
- A way to **forecast future RM performance** as cluster size and workload grow.

📄 From the source: They built alerting around three ResourceManager metrics:

- **Apps pending**: many pending apps implies queues are backed up.
- **Container allocation throughput** (`AggregateContainersAllocated`): sustained low throughput (e.g. **30 minutes**) indicates something is wrong, but must be interpreted carefully (low churn can also mean low throughput even if healthy).
- **NodeManager heartbeat processing rate**: since scheduling happens in the heartbeat code path, this catches regressions. They describe one incident where a feature rollout caused wasteful serialization/deserialization of NM heartbeat container status objects, raising CPU usage and reducing throughput; optimizing that path restored throughput and CPU.

### DynoYARN: forecasting scalability by simulating clusters

📄 From the source: LinkedIn built **DynoYARN**, inspired by their earlier HDFS NameNode scaling tool **Dynamometer**. DynoYARN can spin up simulated YARN clusters of arbitrary size and replay workloads.

📄 From the source: DynoYARN has two YARN applications:

- A **driver** app: spins up a simulated YARN cluster.
- A **workload** app: replays production-like workload onto that simulated cluster.

📄 From the source: The clever trick is “YARN inside YARN.” Example they give:

- To simulate a **1,200 NodeManager** cluster, the driver allocates:
  - 1 container to run the **simulated ResourceManager**
  - additional containers to run **simulated NodeManagers**
- Each “NM container” can run many simulated NMs. In their setup, they run **30 simulated NMs** inside a single **50 GB** container.
- On a **256 GB** host, they run **5 containers × 30 simulated NMs = 150 simulated NMs per real host**.
- Therefore, a 1,200-node simulated cluster needs **\(1200 / 150 = 8\)** real hosts.

📄 From the source: For realistic workload replay, the workload app parses **production audit logs** and extracts:

- containers requested per application
- resource requirements (memory, vcores)
- submission time
- metadata like user (for user limit constraints) and queue

They say the simulation matches production closely because the workload is almost exactly the same.

📄 From the source: To project future growth, they can “multiply” the workload by a factor (e.g., **1.5×** or **2×**) by probabilistically duplicating application submissions while retaining high-level workload mix patterns (Spark proportion, long/short jobs, etc.). Running many multipliers yields a trend of RM performance under growth.

📄 From the source: Their simulation results table:

| Multiplier | Number of Node Managers | Applications Per Day | p95 application delay (minutes) |
| --- | --- | --- | --- |
| 1 | 7152 | 237472 | 4.633 |
| 1.5 | 10728 | 354600 | 8.769 |
| 1.6 | 11443 | 377962 | 10.278 |
| 1.7 | 12158 | 401440 | 19.653 |
| 1.8 | 12873 | 424540 | 22.815 |
| 1.9 | 13588 | 441090 | 43.029 |

📄 From the source: Their SLO target is **p95 application delay ≤ 10 minutes**. Based on the table:

- ~**11,000 nodes** is roughly acceptable (they cite **11,443 nodes → 10.278 min**, slightly above target).
- ~**12,000 nodes** is not acceptable (**12,158 nodes → 19.653 min**).

📄 From the source: They used this to estimate when year-over-year growth would hit the critical point and how much time they had before serious RM scalability issues.

📄 From the source: They used DynoYARN to:

- evaluate large features before production
- ensure performance parity when upgrading Hadoop versions (example: Hadoop **2.7 → 2.10**)
- A/B test RM optimizations

They open sourced DynoYARN on GitHub.

### Beyond 10,000 nodes: Robin (and why not Federation)

📄 From the source: Even after optimizations, a single YARN cluster will hit a limit because of a “fundamental design limitation” of a **single-threaded scheduler**. LinkedIn needed a longer-term solution.

📄 From the source: They evaluated:

- **Global Scheduling**: meant for complex placement (anti-affinity) and adds multi-threaded scheduling using **optimistic concurrency control**. But in DynoYARN simulations on their traces, they did not see noticeable improvement over default scheduling (they hypothesize lock contention or high rejection rates at final commit). They dropped this direction.
- **YARN Federation**: designed to let applications span multiple sub-clusters while presenting a single logical cluster view. It seemed promising, but LinkedIn decided not to adopt it.

📄 From the source: Reasons they avoided YARN Federation:

- The control plane (**Global Policy Generator**) is CLI-driven and manual, not suitable for the dynamic nature of their clusters.
- It adds dependencies (MySQL for policy store, ZooKeeper for YARN registry) and requires features they hadn’t tested/used (YARN Reservation, unmanaged AM, AMRMProxy). They considered the complexity too high for their team size.

📄 From the source: Key simplification insight: most Federation complexity is driven by letting **one application span multiple clusters**. If you can keep each application inside a single cluster boundary, you can avoid much complexity and instead build a domain-specific load balancer (like a canonical L7 load balancer, but for YARN job submissions).

📄 From the source: They assumed a logical Hadoop capacity composed of **sub-clusters of ~5,000 nodes**, so each application fits within one sub-cluster.

📄 From the source: They built **Robin**, a service that returns a target YARN cluster for a job via a **REST API**:

- Before submission, YARN clients ask Robin where to submit.
- The client submits the job to that cluster.
- The job stays in that cluster end-to-end.

They say limiting a job to a single cluster has not been a limitation for their workloads.

📄 From the source: Most workloads are submitted via **Azkaban** (LinkedIn’s workflow orchestrator), which acts as a YARN client. Azkaban historically supported only a single physical cluster, so LinkedIn retrofitted it for dynamic submission and integrated Robin, so end users still see “one logical cluster.”

📄 From the source: Two design topics they highlight:

- High availability: since Azkaban depends on Robin for every job.
  - Robin periodically polls clusters in the background and routes from the latest snapshot, so routing can work even if Robin ↔ YARN connections are intermittently failing.
  - Robin is stateless, horizontally scalable, runs on Kubernetes for self-healing.
- Load balancing policy:
  - They tried multiple policies based on **Dominant Resource Fairness (DRF)** headroom (absolute vs relative) and queue-level headroom.
  - Using DynoYARN traces, they found “**most absolute DRF resources available**” minimized application delays.

📄 From the source: Data locality matters for their workload performance. Deploying Robin required splitting an existing YARN cluster into two equal-sized YARN sub-clusters that share the same HDFS cluster (and share nodes). Each job now sees only ~50% of data “inside” its chosen YARN sub-cluster, harming locality.

📄 From the source: Their mitigation is **rack-striping**: allocate machines evenly between the two sub-clusters on each rack so data is reachable within the rack regardless of which YARN cluster the job runs in. They say this works for their traffic at rack and pod switches.

📄 From the source: Next, they are migrating to Azure and exploring cloud-specific scaling and cost challenges (noisy neighbors, disk-utilization-aware scheduling, job caching), and opportunities (spot instances, autoscaling). They plan to extend Robin across on-prem and cloud and later open source it.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
| --- | --- |
| Hadoop | Big-data ecosystem, here meaning “HDFS + YARN + compute frameworks like Spark/MapReduce.” |
| HDFS | Hadoop Distributed File System, stores data for compute jobs. |
| NameNode | The single HDFS metadata server, mentioned to contrast HDFS scaling vs YARN scaling. |
| YARN | Yet Another Resource Negotiator, Hadoop’s cluster resource manager for running compute workloads. |
| ResourceManager (RM) | YARN’s control-plane service that tracks cluster resources and runs the scheduler. |
| Scheduler (Capacity Scheduler) | The RM component that decides which containers run where and in what order. |
| NodeManager (NM) | YARN agent on each worker node that reports heartbeats and launches/monitors containers. |
| Heartbeat-driven scheduling | Scheduling triggered by NM heartbeats, i.e., a node updates RM and RM tries to place work on that node. |
| Container | YARN’s execution unit: a bundle of resources (memory, vcores) plus a process to run. |
| ApplicationMaster (AM) | Per-application coordinator that negotiates containers with RM and tracks task progress. |
| Queue | Capacity Scheduler concept for grouping workloads, enforcing capacity limits and policies. |
| Queue utilization | Fraction of a queue’s allocated capacity currently in use, used for queue ordering. |
| Container churn | High rate of containers starting/finishing, typical for short jobs and causing many scheduling events. |
| Partition (software partitioning) | Splitting cluster into groups of nodes and restricting some workloads to specific groups. |
| FIFO application ordering | Capacity Scheduler iterating applications in submission order within a queue. |
| Audit logs (RM) | Logs of scheduling decisions and job/container events, used for analysis and replay. |
| AggregatedContainerAllocation | Metric indicating container allocation speed, used here as a throughput proxy. |
| Apps pending | Metric counting queued jobs not yet running, used as user-visible backlog indicator. |
| NM heartbeat processing rate | Metric for the critical RM code path that processes NM heartbeats and triggers scheduling. |
| `@synchronized` bottleneck | Java monitor lock that serializes code; expensive work inside can collapse throughput. |
| DynoYARN | LinkedIn’s open-source YARN scalability simulator that replays production workloads. |
| Driver application (DynoYARN) | Component that spins up a simulated RM and simulated NMs. |
| Workload application (DynoYARN) | Component that parses production audit logs and feeds the simulated cluster. |
| Trace replay | Reproducing behavior by replaying logged events/requests rather than generating synthetic load. |
| Workload multiplier | Technique that scales load by probabilistically duplicating applications while preserving patterns. |
| p95 application delay | 95th percentile submission→start delay, used as the key SLO metric here. |
| Global Scheduling | Upstream Hadoop effort for multi-threaded scheduling and advanced placement (not adopted here). |
| Optimistic concurrency control | Multi-writer approach where concurrent updates may conflict and be retried/rejected at commit. |
| Lock contention | Multiple threads fighting over locks, reducing throughput and scaling of multi-threaded code. |
| YARN Federation | Upstream feature to make multiple sub-clusters look like one logical YARN cluster. |
| Global Policy Generator | Federation control-plane component that generates policies for multi-cluster placement. |
| AMRMProxy | Federation component that proxies AM↔RM communication for multi-cluster behavior. |
| ZooKeeper (YARN registry) | Coordination service Federation may depend on for registry/discovery. |
| MySQL (policy store) | Federation dependency for persisting placement policies. |
| Robin | LinkedIn’s stateless “job submission load balancer” that chooses a target YARN cluster per job. |
| Azkaban | LinkedIn’s workflow orchestrator that submits YARN jobs on behalf of users. |
| Kubernetes (K8s) | Platform Robin runs on for replication and self-healing. |
| Dominant Resource Fairness (DRF) | Multi-resource fairness model used for headroom calculations (CPU, memory, etc.). |
| Data locality | Running compute close to the data blocks it needs, reducing network IO and improving performance. |
| Rack-striping | Evenly distributing nodes from each sub-cluster across racks to preserve rack-local access patterns. |
| Noisy neighbor | In cloud, contention from colocated tenants causing unpredictable performance. |
| Disk-utilization-aware scheduling | Scheduling that avoids nodes with full disks to reduce failures/costs (mentioned as future work). |
| Spot instances | Cloud instances with variable lifetime/cost, promising for autoscaling (mentioned as future work). |

## TL;DR (5 bullets max)

- **At ~10,000 nodes, YARN’s single-threaded heartbeat scheduler can hit sharp throughput cliffs**, causing hours-long job delays even when the cluster has free resources.
- **Two quick fixes mattered**: (1) prevent queue starvation by randomizing queue choice under low scheduler throughput, (2) remove “guaranteed-failure work” by partition-filtering applications on each node heartbeat.
- **Measure RM scalability explicitly** with apps pending, allocation throughput, and NM heartbeat processing rate, because “low throughput” alone can be a healthy low-churn state.
- **DynoYARN forecasts when you’ll fall off the cliff** by replaying production traces on a simulated YARN-in-YARN cluster; LinkedIn’s trace suggested ~11k nodes is near the p95-delay limit, ~12k breaks it.
- **Robin scales horizontally by sharding into ~5k-node sub-clusters** and routing each job to one cluster (no cross-cluster apps), avoiding the operational complexity of full YARN Federation.

## 1. Prerequisites — concepts you need first

### YARN’s core loop: RM, NM, AM, containers

**What it is:** 🧠 Engineering knowledge: YARN splits responsibilities: the **ResourceManager** allocates cluster resources, each worker runs a **NodeManager**, and each application has an **ApplicationMaster** that requests **containers** (resource bundles) to run tasks.

**Why it matters here:** 📄 From the source: LinkedIn’s bottleneck lives in the RM’s **heartbeat-driven scheduling path**, and their scaling strategy (DynoYARN, Robin) depends on what RM and NM actually do.

**How it works (tiny example):** 🧠 Engineering knowledge:

- Suppose you submit a Spark job that needs 20 executors, each needing `8 GiB` + `2 vcores`.
- AM asks RM for 20 containers: `20 × (8 GiB, 2 vcores)`.
- Each NM heartbeats with “I have these free resources.”
- When an NM with ≥ `8 GiB` and ≥ `2 vcores` heartbeats, RM can allocate one executor container to that NM.

### Heartbeat-driven synchronous scheduling

**What it is:** 🧠 Engineering knowledge: In synchronous scheduling, “a node update” triggers a scheduling attempt. The scheduler’s unit of work is “place some outstanding requests onto this specific node.”

**Why it matters here:** 📄 From the source: Their throughput cliff came from wasted work done **per heartbeat**, multiplied by thousands of nodes heartbeating frequently.

**How it works (tiny example):** 🧠 Engineering knowledge:

- If NMs heartbeat every 1s and you have 10,000 NMs, RM sees ~10,000 scheduling triggers per second.
- If each trigger scans 100 apps and does expensive checks, that’s 1,000,000 checks/s, before any placement succeeds.

### Capacity Scheduler, queues, and starvation under churn

**What it is:** 🧠 Engineering knowledge: Capacity Scheduler enforces queue capacities. It chooses which queue to service, then tries to assign containers for applications in that queue.

**Why it matters here:** 📄 From the source: Sorting by utilization can accidentally starve a queue when churn patterns differ and the scheduler is slow.

**How it works (tiny example):** 📄 From the source (adapted):

- Queue A stays at ~10% utilization because its short jobs finish fast.
- Queue B stays at ~20% utilization because it runs long jobs.
- If the scheduler can only do limited work per second, it may keep picking A for a long time, delaying B even though B has demand and the cluster has capacity.

### Partitions (node groups) and “guaranteed mismatch” work

**What it is:** 🧠 Engineering knowledge: Partitioning means nodes are labeled into groups and some workloads are restricted to run only on certain groups.

**Why it matters here:** 📄 From the source: Their root cause was trying to place “secondary-only” requests onto “primary” nodes (and vice versa) on every heartbeat.

**How it works (tiny example):** 🧠 Engineering knowledge:

- Primary node heartbeats.
- Scheduler checks app requests that require Secondary nodes.
- Every attempt fails, but you still pay the cost of checking and trying.
- Filtering by partition turns many failures into “skip immediately.”

### Federation vs load-balancing (two ways to scale out)

**What it is:** 🧠 Engineering knowledge: To exceed a single RM’s limit, you can:

- **Federate** many sub-clusters under one logical control plane (apps can span clusters), or
- **Shard** into multiple independent clusters and **route** each app to exactly one cluster (no spanning).

**Why it matters here:** 📄 From the source: LinkedIn chose sharding + routing (Robin) over Federation, to avoid Federation’s operational/control-plane complexity.

**How it works (tiny example):** 🧠 Engineering knowledge:

- Federation: app A might get 60% of containers from cluster 1 and 40% from cluster 2.
- Robin: app A gets 100% of containers from exactly one cluster (cluster 1 or cluster 2), chosen at submission time.

## 2. The problem

📄 From the source: LinkedIn’s clusters grew **2× year over year**, and their largest reached **~10,000 nodes**. YARN had been “stable and peaceful” for a long time, but the RM’s **single-threaded scheduling mechanism cannot sustain indefinite growth**.

📄 From the source: A specific event exposed the limit: merging compute nodes from a secondary cluster into a primary cluster as a separate partition caused severe scheduling delays.

### Context and requirements

- **Functional:** schedule and run big-data and ML jobs (Spark + MapReduce) on a shared Hadoop environment.
- **Non-functional:** predictable job start latency (they later use **p95 application delay ≤ 10 minutes** as a target), high utilization, transparency to users, and safe growth to 10,000+ nodes.

### Previous architecture and why it broke

📄 From the source: Pre-merge, two clusters each had its own RM, scheduler, and workload profile.

📄 From the source: Post-merge, one RM and scheduler had to handle:

- more nodes (~50% capacity increase in one cluster)
- mixed workload churn patterns across partitions
- more partition-mismatch checks per heartbeat

The result was not just “some slowdown.” It produced **hours-long** submission delays, and throughput collapses from ~600 containers/s to ~50 containers/s for hours.

### Why a new design was needed

📄 From the source: Even after fixing bugs/inefficiencies and upstreaming improvements, the authors concluded that **a single YARN cluster** would soon fail to sustain growth because of the **single-threaded scheduler limit**. They needed:

- short-term: make the RM faster and fairer at current scale
- long-term: a way to grow capacity beyond one RM

## 3. The solution at a glance

```mermaid
flowchart TD
  subgraph Users["Users + frameworks"]
    C["Client (Azkaban, CLI, Spark submit)"]
  end

  subgraph YARN1["YARN cluster 1 (~5k nodes)"]
    RM1["ResourceManager + Capacity Scheduler"]
    NM1["NodeManagers (workers)"]
  end

  subgraph YARN2["YARN cluster 2 (~5k nodes)"]
    RM2["ResourceManager + Capacity Scheduler"]
    NM2["NodeManagers (workers)"]
  end

  R["Robin (stateless REST load balancer)"]
  M["DynoYARN (simulator, trace replay)"]
  L["Metrics & alerting (RM KPIs)"]

  C -->|"ask target cluster"| R
  R -->|"cluster choice"| C
  C -->|"submit job"| RM1
  C -->|"submit job"| RM2
  RM1 -->|"schedule on NM heartbeats"| NM1
  RM2 -->|"schedule on NM heartbeats"| NM2
  L -->|"monitor"| RM1
  L -->|"monitor"| RM2
  M -->|"forecast + A/B tests"| RM1
```

In one sentence: 📄 From the source: LinkedIn pushed the single RM further by removing wasted per-heartbeat work and improving fairness, then measured and forecasted the scaling cliff with DynoYARN, and finally scaled out by splitting into multiple ~5k-node YARN clusters and routing each job to exactly one cluster via Robin.

## 4. How it works — step by step

We’ll trace one concrete running example end-to-end.

💭 Assumption / hypothetical: A daily Azkaban workflow submits a Spark job `user=alice`, `queue=ml-prod`, requesting 200 executor containers of `(8 GiB, 2 vcores)` plus a driver container.

### Step-by-step flow (single cluster case: where the bottleneck lives)

1. **Submit:** Azkaban submits the application to the RM (queue `ml-prod`).
2. **AM starts:** RM allocates an initial container to launch the AM.
3. **AM requests containers:** AM asks RM for 200 executor containers of `(8 GiB, 2 vcores)`.
4. **NM heartbeats:** Each NM periodically heartbeats with free resources and container status.
5. **Scheduler runs:** On each heartbeat, the Capacity Scheduler tries to allocate outstanding requests onto that node.
6. **Placement succeeds or fails:** If the app’s requests match the node (resources + partition constraints), the RM allocates containers; otherwise it tries the next app/request.
7. **If scheduling is slow:** apps pile up pending, p95 “application delay” (submit→start) grows, and some queues may starve.

### What changed with partition-aware optimization

📄 From the source: If the node is in the primary partition, only consider primary-targeted apps on that heartbeat (and similarly for secondary). That removes huge amounts of guaranteed-failure matching attempts.

```mermaid
sequenceDiagram
  participant NMp as NM (primary partition)
  participant RM as ResourceManager
  participant S as Scheduler

  NMp->>RM: Heartbeat (free resources, status)
  RM->>S: scheduleOnNode(node=primary)
  Note over S: Before fix, scan FIFO apps even if they request secondary
  Note over S: After fix, filter apps by target partition=primary
  S->>RM: Allocate containers to primary-only requests
  RM->>NMp: Allocation response
```

### End-to-end flow with Robin (multi-cluster sharding)

📄 From the source: Robin moves the “which cluster?” decision to submission time, so the job stays within one cluster.

```mermaid
sequenceDiagram
  participant A as Azkaban (client)
  participant R as Robin
  participant C1 as YARN Cluster 1 RM
  participant C2 as YARN Cluster 2 RM

  A->>R: GET /route?user=alice&queue=ml-prod&needs=(8GiB,2v)
  R->>A: {cluster: 1}
  A->>C1: Submit application
  Note over A,C1: App runs entirely in cluster 1
  A->>C2: (no-op, not chosen)
```

## 5. Deep dive — internals

### ResourceManager scheduling pipeline (where time goes)

In simple terms: the RM’s scheduler is a tight loop triggered by thousands of NM heartbeats. If each heartbeat does “too much checking,” the RM spends CPU on failed attempts instead of allocations.

🧠 Engineering knowledge: A simplified model of the heartbeat scheduling loop looks like this:

| Stage | Typical work |
| --- | --- |
| Parse heartbeat | Deserialize NM status, update RM in-memory state. |
| Decide queue | Pick which queue(s) to serve based on scheduler policy. |
| Iterate apps | Walk apps in the queue (often FIFO) and test feasibility. |
| Check constraints | Partition/label constraints, user limits, queue limits, resources, locality. |
| Commit allocation | Record container assignment, update in-memory accounting, reply to NM. |

📄 From the source: LinkedIn found “costly operations like DNS” behind `@synchronized`, which reduces parallelism. That indicates some work in or around this path was lock-serialized.

💭 Assumption / hypothetical: If a heartbeat arrives every second per NM, then at 10,000 nodes RM processes ~10,000 scheduling triggers per second. Even an extra 200 microseconds per trigger is 2 seconds of CPU time per second (2 cores) purely from overhead.

### Queue fairness problem under reduced throughput

In simple terms: when scheduling is slow, “always pick the least utilized queue” can lock the scheduler into servicing a high-churn queue while starving another queue.

📄 From the source: Their mitigation was to choose queues at random with equal probability (instead of by utilization), so the scheduler can’t get stuck on one queue’s churn dynamics.

```mermaid
flowchart LR
  U["Queue ordering rule"] --> A["Utilization-based (default)"]
  U --> R["Random choice (LinkedIn mitigation)"]
  A -->|"Risk under low throughput + churn skew"| S["Starvation of some queues"]
  R -->|"Trade utilization optimality for progress"| P["More predictable queue progress"]
```

🧠 Engineering knowledge: This is a common pattern in schedulers: when the system is saturated, a “greedy optimal” policy can behave badly because the objective you optimize (utilization) is not the same as the SLO you care about (tail latency of job start).

### Partition mismatch inefficiency (the actual throughput killer)

In simple terms: the scheduler repeatedly tried to match requests that could never succeed (wrong partition) and paid that cost on every heartbeat.

📄 From the source: The failure mode looked like:

- Node in primary partition heartbeats.
- Scheduler picks a queue.
- The first ~100 apps in FIFO order ask for the secondary partition.
- Scheduler still tries to match them, fails repeatedly, then maybe eventually reaches a primary-targeted app.

📄 From the source: The fix was simple but high leverage: filter apps by partition before attempting matching.

```mermaid
flowchart TD
  HB["NM heartbeat arrives (node partition = primary)"] --> LOOP["Scheduler loop over apps"]
  LOOP --> CHECK["Is app target partition = primary?"]
  CHECK -->|"no"| SKIP["Skip app without deeper checks"]
  CHECK -->|"yes"| TRY["Try allocate container(s) on this node"]
```

📄 From the source: Results they reported:

- Best case pre/post merge: ~600 containers/s vs ~750 containers/s (about **80% parity**) before this fix.
- Worst case pre/post merge: ~50 containers/s vs ~750 containers/s (about **7% parity**).
- After the partition-aware optimization: average returned to parity and worst case improved **~9×**.

### Scalability metrics: how to distinguish “healthy low churn” from “RM is slow”

In simple terms: “allocation throughput is low” can mean either “RM is slow” or “nothing is starting/stopping.” You need multiple signals to diagnose correctly.

📄 From the source: The three metrics they emphasized:

| Metric | What it tells you | What it can’t tell you alone |
| --- | --- | --- |
| Apps pending | User-visible backlog and delays | Whether the cause is RM slowness vs genuine lack of cluster capacity |
| AggregateContainersAllocated | Whether containers are getting allocated | Whether low allocation is due to low churn vs RM bottleneck |
| NM heartbeat processing rate | Speed of the critical RM loop | Whether the backlog is due to queue configs, locality constraints, or cluster overload |

📄 From the source: A real example: a feature rollout increased RM CPU by wasting cycles on serializing/deserializing NM status objects. Heartbeat processing rate exposed it.

🧠 Engineering knowledge: This is a general “control plane health” pattern: watch both demand (pending apps) and control-plane service rate (heartbeat processing), because queueing delay explodes when demand exceeds service rate.

### DynoYARN internals: “YARN inside YARN” trace replay

In simple terms: DynoYARN runs a simulated RM + simulated NMs as a YARN application, then replays real production workload traces against that simulated RM to predict how scheduling performance changes with scale.

📄 From the source: It has two applications: driver and workload.

```mermaid
flowchart TD
  subgraph Real["Real (production) YARN cluster"]
    RMp["Prod RM"]
    LOG["RM audit logs"]
  end

  subgraph SimHost["DynoYARN run (as YARN apps)"]
    D["Driver app"]
    W["Workload app"]
    SRM["Simulated RM (in a container)"]
    SNM["Simulated NMs (many per container)"]
  end

  RMp -->|"writes"| LOG
  LOG -->|"parsed trace: submit times, requests, queue, user"| W
  W -->|"replay events"| D
  D -->|"launches"| SRM
  D -->|"launches"| SNM
  W -->|"drives scheduling load"| SRM
```

📄 From the source: Their resource efficiency example:

- 30 simulated NMs per 50 GB container.
- 5 such containers on a 256 GB host → 150 simulated NMs per real host.
- 1,200 simulated NMs → 8 real hosts.

🧠 Engineering knowledge: Why this works: the simulated NMs/RM do not run real user compute. They mostly execute control-plane logic (heartbeats, scheduler loops). That makes “many simulated nodes per real node” feasible as long as memory is sufficient and CPU can handle the simulated scheduling workload.

### Forecasting the “cliff” with p95 application delay

In simple terms: once the RM becomes the bottleneck, delay grows non-linearly. A small increase in nodes/workload can cause a large jump in p95 delays.

📄 From the source: Their p95-delay table shows a sharp jump:

- 1.6× workload at 11,443 NMs → **10.278 min**
- 1.7× workload at 12,158 NMs → **19.653 min**

Worked example (using just those two rows):

| Scenario | NodeManagers | p95 delay (min) | Change vs 1.6× |
| --- | --- | --- | --- |
| 1.6× | 11,443 | 10.278 | baseline |
| 1.7× | 12,158 | 19.653 | +9.375 min (≈ +91%) on +715 NMs (≈ +6%) |

ASCII “knee” sketch (not to scale, just the shape):

```text
p95 delay (min)
20 |                         *
15 |
10 |            *
 5 |
 0 +------------------------------->
        11.4k NMs        12.2k NMs
```

🧠 Engineering knowledge: This looks like a queueing-system knee: when utilization approaches 1, average and tail latency can blow up quickly. A common mental model is \( \text{delay} \propto \frac{1}{1-\rho} \) as utilization \( \rho \to 1 \) (exact forms depend on distribution and scheduling).

### Global Scheduling vs Federation vs Robin (design space)

In simple terms: you can (a) make one scheduler faster (optimize), (b) make one scheduler multi-threaded (global scheduling), or (c) scale out control planes (federation or sharding).

📄 From the source: LinkedIn’s decision:

- Optimizations: yes (queue fairness mitigation, partition-aware filtering, heartbeat path optimizations).
- Global Scheduling: evaluated, no meaningful gain on their workload traces.
- Federation: evaluated, but too operationally complex for their needs.
- Robin (sharding + routing): yes.

```mermaid
flowchart LR
  P["Need >10k nodes"] --> O["Optimize single RM"]
  P --> G["Global Scheduling (multi-threaded)"]
  P --> F["Federation (apps can span clusters)"]
  P --> R["Robin (route job to one cluster)"]

  O -->|"Works until scheduler limit"| L1["Single-thread ceiling remains"]
  G -->|"Can help if lock contention is manageable"| L2["May not help on real traces"]
  F -->|"Transparent to apps, but complex control plane"| L3["Policies, proxies, extra deps"]
  R -->|"Simple if apps fit in one cluster"| L4["Requires routing + locality work"]
```

### Robin: a YARN job “load balancer”

In simple terms: Robin chooses a target YARN cluster for each job and lets existing YARN stacks run unchanged inside that cluster.

📄 From the source: Architecture (as described):

- Robin offers a REST API that returns a YARN cluster for a job.
- Azkaban calls Robin before job submission, then submits to the chosen cluster.
- Robin is stateless and runs on Kubernetes.

```mermaid
flowchart TD
  U["Users"] --> A["Azkaban (workflow orchestrator)"]
  A -->|"route(job metadata)"| R["Robin (REST)"]
  R -->|"cluster id"| A

  A -->|"submit job"| RM1["RM cluster 1"]
  A -->|"submit job"| RM2["RM cluster 2"]

  RM1 --> NM1["NMs cluster 1"]
  RM2 --> NM2["NMs cluster 2"]

  R -->|"periodic polling"| RM1
  R -->|"periodic polling"| RM2
```

📄 From the source: HA mechanisms they call out:

- Robin bases routing decisions on the “latest snapshot” from background checks, so routing can continue even if the Robin↔YARN connection is intermittently failing.
- Stateless replicas let them scale and rely on Kubernetes self-healing.

### Load balancing policy with DRF headroom

In simple terms: “which cluster should take the next job?” depends on how you define available capacity across multiple resources.

📄 From the source: They evaluated three policies:

1. Most **absolute DRF** resources available (most raw headroom).
2. Most **relative DRF** resources available (highest percent headroom).
3. Queue-level absolute resources available (headroom in the job’s queue, assuming identical queue structures).

📄 From the source: Simulating these in DynoYARN with production traces, they found policy (1) minimized application delays.

🧠 Engineering knowledge (worked micro-example): DRF headroom:

- Cluster A: total 100 TB memory-equivalent, 20 TB free → 20 TB headroom.
- Cluster B: total 200 TB, 30 TB free → 30 TB headroom.
- “Absolute headroom” routes to B (30 > 20). “Relative headroom” routes to A (20% > 15%).

### Data locality and rack-striping when sharding

In simple terms: when you split a logical cluster into sub-clusters, each job sees a smaller slice of data locally, which can increase network reads unless you carefully distribute nodes.

📄 From the source: Their deployment splits a YARN cluster into two YARN sub-clusters that share the same HDFS nodes. Each job can access only ~50% of HDFS data “inside” its chosen YARN cluster, reducing locality.

📄 From the source: Mitigation: **rack-striping**—allocate machines from each sub-cluster evenly across racks, so a job can still access most data from within the same rack regardless of the chosen cluster.

```mermaid
flowchart LR
  subgraph Rack["One rack"]
    A1["Node (cluster 1)"]
    A2["Node (cluster 1)"]
    B1["Node (cluster 2)"]
    B2["Node (cluster 2)"]
  end
  Rack -->|"even mix reduces cross-rack traffic"| Net["Rack/pod switches less stressed"]
```

## 6. Scaling & performance math

### Why per-heartbeat wasted work explodes at 10k nodes

💭 Assumption / hypothetical: Suppose:

- 10,000 NMs
- heartbeat interval = 1 second
- per-heartbeat scheduling loop scans 100 apps before finding a match
- each app “mismatch check” costs 50 microseconds of CPU (just a rough number)

Then wasted CPU per second is:

- \(10{,}000 \text{ heartbeats/s} \times 100 \text{ checks} \times 50\mu s = 50 \text{ seconds of CPU per second}\)

That’s the equivalent of ~50 cores fully busy just on mismatch checks. Even if numbers are off by 10×, the shape is the point: shaving microseconds on the hot path matters massively.

📄 From the source: Their partition-aware filtering is exactly “remove mismatch checks that are guaranteed to fail,” which is why it can produce a 9× worst-case improvement.

### Interpreting the DynoYARN “cliff” as a queueing knee

📄 From the source: Going from 11,443 to 12,158 NMs (about +6%) increased p95 delay from 10.278 to 19.653 minutes (about +91%).

🧠 Engineering knowledge: That kind of curve suggests RM scheduling is near saturation. Under saturation, small increases in arrival rate (jobs/requests) or per-event cost can create large increases in waiting time.

### 10× / 100× thought experiment: what changes

🧠 Engineering knowledge:

- **10× more nodes without architectural change**: heartbeat scheduling triggers scale linearly, but the RM is still single-threaded in the critical scheduler loop, so you quickly become CPU-bound or lock-bound.
- **With sharding (Robin)**: each RM sees ~1/K of the nodes and workload if you have K clusters, so per-RM triggers drop; the new bottleneck moves to routing correctness, locality, and cross-cluster capacity balancing.
- **With Federation**: apps can span clusters, but control-plane complexity and failure modes increase (policy generation, proxies, and cross-cluster state).

## 7. Design decisions & alternatives

| Option | What it gives you | Key costs/risks | When to choose |
| --- | --- | --- | --- |
| Keep one big YARN cluster + optimize | Minimal change, can buy time | Eventually hits single-thread scheduler ceiling | When you’re below the knee and can eliminate clear hot-path waste |
| Global Scheduling (multi-threaded) | Higher theoretical throughput + placement features | Lock contention, commit rejection, hard-to-tune concurrency | When multi-threaded scheduling scales on your workload traces and you need advanced constraints |
| YARN Federation | One logical cluster across many sub-clusters, transparent to apps | Operational complexity, new deps, policy control plane, proxies | When you must allow single apps to exceed one cluster capacity and can staff the ops complexity |
| Robin-style routing (shard + route) | Simple control plane, avoids cross-cluster apps | Requires routing integration in clients, locality work, capacity balancing | When most apps fit within one sub-cluster and you prefer simpler failure modes |

📄 From the source: LinkedIn chose Robin because most Federation complexity comes from cross-cluster applications, and their assumption (“apps fit within ~5,000-node sub-cluster”) made routing viable.

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
| --- | --- | --- | --- | --- |
| RM hot-path regression (e.g., extra serialization on heartbeat) | Drop in NM heartbeat processing rate, RM CPU spike | Apps pending grows, p95 delay rises | Roll back feature, optimize code path | Canary rollouts, DynoYARN pre-prod A/B tests |
| Scheduler wasted work (partition mismatch scanning) | Low throughput despite free resources, profiling shows wasted scans | Allocation throughput collapses (e.g., ~50 containers/s) | Patch scheduler, upstream fix | Partition-aware filtering, trace-driven tests |
| Queue starvation under churn | Some queues have near-zero allocation for long periods | “Unfair” tail delays for some teams | Mitigation: random queue selection under low throughput | Monitor per-queue allocation, simulate churn patterns |
| Robin outage | Azkaban job submissions fail | Cluster becomes “unsubmittable” via standard path | Failover to replica, restore service | Stateless replicas, K8s self-healing, SLOs for Robin |
| Robin routing based on stale snapshots | Mismatch between chosen cluster headroom and reality | More job delay due to poor routing | Re-poll clusters, adjust routing weights | Fast polling, sanity checks, circuit breakers |
| Hot cluster due to poor policy | Metrics show imbalance: higher pending apps/delay on one cluster | Local overload reduces SLOs | Change policy (absolute DRF headroom was best for them) | DynoYARN simulation of policies on traces |
| Data locality degradation after sharding | Network read metrics rise, job runtimes increase | Higher job cost and slower pipelines | Rack-striping changes, rebalancing | Enforce rack-level even distribution, locality-aware routing |
| Cluster split misconfiguration (uneven rack-striping) | Rack/pod switch congestion, skewed data access | Risk of network hotspots and slowdown | Rebalance nodes across racks | Automated rack-striping validation |

## 9. Critical evaluation

### Strengths

- **Trace-driven engineering:** 📄 From the source: DynoYARN replays real audit logs, making forecasts and A/B tests much more credible than synthetic microbenchmarks.
- **High-leverage hot-path fixes:** 📄 From the source: removing guaranteed mismatch work and lock-serialized overhead directly attacks the RM bottleneck.
- **Pragmatic scale-out:** 📄 From the source: Robin avoids Federation complexity by constraining apps to one cluster.

### Weaknesses / hidden assumptions

- 💭 Assumption / hypothetical: Robin relies on “jobs fit within one sub-cluster.” If a workload emerges that needs >5k-node capacity, you either need Federation-like spanning or app-level refactors.
- 💭 Assumption / hypothetical: Splitting into sub-clusters creates more operational surfaces (multiple RMs, multiple sets of queues, more alerting objects). The post focuses on Robin’s simplicity, but you still own K clusters.
- 🧠 Engineering knowledge: “Random queue selection” improves starvation but may reduce strict capacity fairness; it likely needs guardrails (e.g., still enforcing min/max capacities).

### Improvements to consider (beyond the post)

- 🧠 Engineering knowledge: Combine routing with per-queue signals (queue backlog, queue headroom) to avoid routing a job to a cluster where its queue is constrained.
- 🧠 Engineering knowledge: Add “routing observability” as a first-class product: decision logs, explainable routing reasons, and offline replay of routing decisions on traces (like DynoYARN but for Robin).

## 10. Interview angle (Staff / Principal)

### How to present this design in an interview

- Start with the symptom: “hours-long job start delays at 10k nodes despite free resources.”
- Show the bottleneck: single-threaded, heartbeat-triggered scheduler doing wasted work per heartbeat.
- Describe the short-term fixes: fairness mitigation + partition-aware filtering + hot-path optimization.
- Describe the measurement loop: metrics + DynoYARN trace replay to forecast the scaling knee and validate changes.
- Describe the long-term architecture: shard into ~5k-node clusters, route jobs with Robin, preserve locality with rack-striping.

### Follow-up questions (with answers)

**Q1: Why did low container allocation throughput not conclusively prove RM slowness?**  
📄 From the source: Because low churn can produce low throughput even in a healthy cluster. You need demand (apps pending) and service rate (heartbeat processing rate) signals together.

**Q2: Why can partition mismatch checks dominate at large scale?**  
🧠 Engineering knowledge: The checks happen on every heartbeat. At 10k nodes and frequent heartbeats, even microseconds of guaranteed-failure work multiplied by many apps becomes core-saturating.

**Q3: What makes DynoYARN “credible” compared to synthetic testing?**  
📄 From the source: It replays real audit logs (container counts, resource asks, times, queue/user), so it preserves production workload mix and patterns.

**Q4: Why not adopt Federation if it’s designed for this?**  
📄 From the source: LinkedIn found the control plane too manual (CLI policy generator) and the dependency/feature surface too large (MySQL, ZooKeeper, AMRMProxy, unmanaged AM, reservations) for their environment/team.

**Q5: What’s the biggest new risk Robin introduces?**  
🧠 Engineering knowledge: Routing correctness becomes critical-path for every job submission. You need HA, circuit breakers, observability, and policies that avoid pathological imbalance.

**Q6: How would you test a new scheduling feature safely at this scale?**  
📄 From the source: Run it through DynoYARN A/B simulations with production traces, then roll out with metrics focused on heartbeat processing rate, pending apps, and p95 delay.

### Common mistakes

- Treating “containers allocated/sec” as a universal health metric without accounting for churn.
- Scaling by “just adding nodes” without measuring scheduler service rate and tail delays.
- Choosing a multi-cluster solution without a locality plan (rack-striping / data placement awareness).

## 11. Key insights & reusable patterns

- **Hot-path waste is multiplicative at fleet scale.** Remove guaranteed-failure work before trying fancy concurrency.
- **Fairness metrics can lie under tail latency.** A utilization-based policy can starve queues when churn is skewed.
- **Trace replay beats synthetic load** for predicting control-plane behavior on real workload mixes.
- **Sharding can outperform federation** if you can constrain workloads to a shard boundary.
- **Locality must be re-earned** after sharding; rack-aware placement can recover much of it.

## 12. Common misconceptions

- “YARN only tracks a little metadata, so it scales indefinitely.”  
  📄 From the source: Even lightweight metadata doesn’t save you from a single-threaded scheduler that must react to massive heartbeat volume.

- “Low allocation throughput always means the RM is broken.”  
  📄 From the source: Low churn under full utilization can be healthy; you need multiple signals.

- “Federation is always the right answer for 10k+ nodes.”  
  📄 From the source: Federation can be operationally heavy; job-level routing can be simpler if your workloads fit in one cluster.

## 13. Revision cheat sheet

- **Bottleneck surface:** RM scheduler hot path on NM heartbeats (single-threaded).
- **Symptom:** apps pending grows, p95 submit→start delay explodes, throughput dips (e.g., 600→50 containers/s).
- **Fixes:** move expensive work out of locks, prevent queue starvation, filter partition-incompatible apps per heartbeat.
- **Measure:** apps pending, container allocation throughput, NM heartbeat processing rate.
- **Forecast:** DynoYARN trace replay across workload multipliers, watch p95 delay knee.
- **Scale out:** shard into ~5k-node clusters, route per job (Robin), preserve locality via rack-striping.

## 14. Self-test questions

1) Why can a scheduler appear “stuck” on one queue even if other queues need resources?  
<details><summary>Answer</summary>
📄 From the source: With utilization-based queue ordering and high churn skew, the least-utilized queue can stay least-utilized, causing the scheduler to keep picking it. If scheduling throughput is low, other queues can starve for hours.
</details>

2) What is the core inefficiency in partition scheduling that LinkedIn found?  
<details><summary>Answer</summary>
📄 From the source: On each node heartbeat, the scheduler tried to match applications that requested the other partition, which is guaranteed to fail, wasting work and collapsing throughput.
</details>

3) Why does filtering by partition on the heartbeat help so much?  
<details><summary>Answer</summary>
🧠 Engineering knowledge: It converts many expensive feasibility checks into a cheap skip, reducing per-heartbeat CPU time and letting the scheduler spend time on placements that can succeed.
</details>

4) What are the two DynoYARN components and what do they do?  
<details><summary>Answer</summary>
📄 From the source: The driver spins up a simulated YARN cluster (simulated RM + simulated NMs). The workload app parses production audit logs and replays them against the simulated RM.
</details>

5) Why did LinkedIn prefer Robin to YARN Federation?  
<details><summary>Answer</summary>
📄 From the source: Federation’s control plane was too manual and complex, and it introduced new dependencies/features they hadn’t used. Robin avoids cross-cluster apps by routing each job to one cluster.
</details>

6) What does “absolute DRF headroom” mean for routing?  
<details><summary>Answer</summary>
📄 From the source: Route jobs to the cluster with the most raw DRF resources available (most absolute headroom), which minimized application delays in their DynoYARN simulations.
</details>

7) Why does sharding reduce data locality, and how did they mitigate it?  
<details><summary>Answer</summary>
📄 From the source: Each job can use only one YARN sub-cluster, so it sees only ~50% of the data “inside” that sub-cluster. They mitigated by rack-striping so each rack contains an even mix of nodes from both sub-clusters.
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
| --- | --- | --- |
| Intro / motivation | Hadoop backbone, doubling YoY, ~10k nodes, YARN scaling challenge | 📰 intro; §2 |
| Post roadmap | Slowdowns + fixes, monitoring + DynoYARN, Robin beyond 10k | 📰 intro; §3 |
| “When it becomes an issue” | HDFS NameNode vs lightweight RM, invested in HDFS first | 📰 intro; Keywords (NameNode) |
| Cluster history | Primary and secondary clusters, merged compute as partition | 📰 “triggered the incident”; §2 |
| Observations: user impact | Hours-long delays despite free resources | 📰 “What users saw”; §2 |
| Observations: throughput numbers | 500 + 250 pre, 600 avg post, 50 worst for hours | 📰 “metrics showed”; §5 partition section |
| Profiling result | DNS under `@synchronized`, 10% improvement but still bad | 📰 “metrics showed”; §5 RM hot path |
| Fairness issue | Scheduler trapped on one queue, others starve | 📰 “redefine fairness”; §5 fairness |
| Capacity Scheduler policy | Sort queues by utilization (lowest first) | 📰 fairness; §1 prerequisites |
| Two-queue example | A 10%, B 20%, churn skew causes starvation | 📰 fairness; §1 and §5 |
| Workload mix explanation | Primary: long Spark, Secondary: fast MapReduce | 📰 fairness; §2 |
| Mitigation patch | Random queue selection equal probability; upstreamed | 📰 fairness; §5 fairness |
| Root cause section | Synchronous scheduling on NM heartbeat; partition mismatch checks | 📰 root cause; §1 heartbeat + partitions; §5 partition section |
| FIFO app iteration | Scheduler iterates apps FIFO; first 100 may mismatch | 📰 root cause; §5 partition mismatch |
| Optimization | Filter apps by partition per heartbeat | 📰 root cause fix; §4 + §5 diagrams |
| Optimization result | Parity on average, 9× worst-case improvement; upstreamed | 📰 root cause fix; §5 partition mismatch |
| “What gets measured gets fixed” | Need RM-level measurement and forecasting | 📰 measurement intro; §5 metrics |
| Metrics list | Apps pending, AggregateContainersAllocated, heartbeat rate | 📰 metrics; §5 metrics table |
| Metrics nuance | Low throughput can be low churn; 30-minute sustained low is suspicious | 📰 metrics; §5 metrics section |
| Heartbeat incident | Feature rollout caused wasteful serialization, fixed restored throughput/CPU | 📰 metrics incident; §5 metrics |
| DynoYARN intro | Need forecasting; tool to simulate arbitrary size | 📰 DynoYARN; §5 DynoYARN internals |
| DynoYARN components | Driver + workload, both YARN applications | 📰 DynoYARN; §5 DynoYARN diagram |
| “YARN in YARN” example | 1,200 simulated NMs, 30 per 50GB container, 256GB host math | 📰 DynoYARN; §5 DynoYARN; §5 resource efficiency |
| Trace extraction | From audit logs: containers, mem/vcores, time, user, queue | 📰 DynoYARN; §5 DynoYARN |
| Workload multiplier | Probabilistic duplication for 1.5×/2×, preserve patterns | 📰 DynoYARN; §5 forecasting |
| Results table | Multipliers 1–1.9, p95 delays listed | 📰 DynoYARN table; §5 forecasting |
| SLA target | p95 delay ≤ 10 minutes | 📰 scalability results; §2 requirements |
| 11k vs 12k conclusion | ~11k near target, 12k far beyond | 📰 scalability results; §5 forecasting |
| Open sourcing | DynoYARN open sourced on GitHub | 📰 DynoYARN; References |
| Horizontal scaling intro | Single-thread scheduler fundamental limit, need long-term | 📰 “Beyond 10k”; §2 |
| Global Scheduling eval | No noticeable improvement, likely lock contention/rejection | 📰 alternatives; §5 design space; §7 table |
| Federation description | Spans multiple clusters, single view, but not adopted | 📰 federation; §1 federation prerequisite; §5 design space |
| Federation reasons | Manual CLI policy generator, new deps, untested features | 📰 federation reasons; §5 design space; §7 |
| Robin vision | ~5k-node sub-clusters, orchestrate jobs across clusters | 📰 Robin; §3 diagram; §5 Robin |
| Robin API behavior | REST API returns target cluster before submission | 📰 Robin; §4 sequence; §5 Robin |
| Azkaban integration | Retrofit Azkaban to do dynamic submission with Robin | 📰 Robin; Keywords (Azkaban); §5 Robin |
| Robin HA design | Background polling + stateless K8s replicas | 📰 Robin HA; §5 Robin; §8 |
| Load balancing policies | Absolute DRF, relative DRF, queue-level; absolute best | 📰 Robin policy; §5 DRF example |
| Data locality problem | Split cluster into 2 sub-clusters share HDFS, locality loss | 📰 locality; §5 locality; §8 |
| Rack-striping mitigation | Even distribution per rack proved effective | 📰 locality; §5 rack-striping diagram |
| Next steps | Azure migration, noisy neighbors, disk-aware sched, caching, spots, autoscaling, extend Robin | 📰 next steps; Keywords; §9 improvements |
| Acknowledgements | Credits to teams and community | 📰 plain English closing note (implied); References (blog) |

## References

- 📄 Source: Keqiu H. (co-authors: Keqiu Hu, Jonathan Hung, Haibo Chen, Sriram Rao), “Scaling LinkedIn's Hadoop YARN cluster beyond 10,000 nodes,” LinkedIn Engineering, September 8, 2021. (`https://www.linkedin.com/blog/engineering/open-source/scaling-linkedin-s-hadoop-yarn-cluster-beyond-10-000-nodes`)
- 📄 From the source: DynoYARN GitHub repository (linked from the blog): `https://github.com/linkedin/dynoyarn`
