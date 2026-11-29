# Odin: Uber’s Stateful Platform — Explained
> **Source:** [Odin: Uber’s Stateful Platform](https://www.uber.com/en-IN/blog/odin-stateful-platform/) · [The Accounter: Scaling Operational Throughput on Uber’s Stateful Platform](https://www.uber.com/blog/the-accounter/) · Uber · July 18, 2024 · November 21, 2024
> **Concept:** 08-cloud-kubernetes-and-cost
> **Related sources used:** none
> **Access notes:** No web tools were used. Both posts were read from local cached copies: `sources/cache/uber-odin-stateful-platform.md` (Part 1) and `sources/cache/uber-odin-accounter.md` (Part 2). Images were not captured; diagrams were recreated from the text. If the Odin series has additional posts beyond these two, they were not available locally and are not covered here.
> **Reading time:** ~55 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

### Part 1 — Odin: Uber’s Stateful Platform (overview + early challenges)

📄 From the source: Uber runs a large internal platform for **stateful systems** (databases and storage services) across many technologies: open-source (Kafka, Cassandra, MySQL) and internal systems.

📄 From the source: Around 2014, Uber’s storage footprint started scaling fast. Teams managed provisioning and maintenance with **runbooks** (manual step-by-step procedures). That model created a lot of operational toil as demand grew.

📄 From the source: Uber built **Odin**, a technology-agnostic management platform, to automate operations and let teams manage “thousands of databases effortlessly.”

📄 From the source: Odin’s scope is “all aspects” of managing stateful workloads: host lifecycle, scheduling, cluster management, monitoring, state propagation, UI, alerting, autoscaling, and automation. It’s designed to manage deployments consistently across global/regional/zonal setups.

📄 From the source: A key goal is **co-location** (running many different stateful workloads on the same machines) to improve hardware efficiency. To make this work, Odin requires that stateful workloads be **fully containerized**—a controversial idea when it was introduced.

📄 From the source: This post is the first of a series. This part covers Odin’s origin, fundamental principles, and early challenges. The next post will focus on scaling operational throughput for large fleet-wide operations and turning runbooks into workflows.

### The scale Odin operates at

📄 From the source: Since 2014, Uber’s storage/data infrastructure grew from a few hundred hosts to **100,000+ hosts**.

📄 From the source: Those hosts run **300,000 workloads** across storage clusters. A workload is like a Kubernetes pod: a collection of containers.

📄 From the source: Odin manages **3.8 million containers**.

📄 From the source: The fleet has “multiple exbibytes” of storage and “millions of compute cores.”

📄 From the source: Odin supports **23 technologies**, including online databases (MySQL, Cassandra) and data platforms (HDFS, Presto, Kafka). It even integrates scheduling frameworks like Yarn and Buildkite because Odin provides strong capacity management and scaling.

📄 From the source: Uber uses **locally attached drives** for all stateful workloads (for performance). That creates a scheduling problem: the scheduler must keep utilization high across **CPU, memory, and disk**, and disk is often the bottleneck.

📄 From the source: Odin achieves **>95% allocation** on the bottlenecked resource, and some hosts run **100+ databases**.

📄 From the source: Odin is technology-agnostic and cloud-agnostic via Uber’s cloud abstraction; it runs on **OCI**, **GCP**, and on-prem.

### The core platform idea: declarative, intent-based, self-healing

📄 From the source: Odin is **declarative and intent-based**. Operators (or automation) declare a **goal state** (desired state). Odin continuously compares it with **actual state** and converges actual → goal.

📄 From the source: Odin does this with many small, autonomous **remediation loops**. Each loop repeatedly: (1) inspects goal state, (2) collects actual state, (3) computes the diff, (4) executes actions to close the gap.

📄 From the source: Actions are performed through **Cadence workflows** (Uber’s workflow engine) rather than ad-hoc scripts. The authors point out that this is similar to Kubernetes controllers—except Kubernetes controllers directly manipulate state via the APIServer.

📄 From the source: Odin’s loops are modular and loosely coupled, so they can scale horizontally and each can be implemented as an independent microservice.

📄 From the source: Odin makes loops easier to build by providing an up-to-date global view of state through a data integration platform called **Grail**. Grail provides a unified data model across technologies: goal state, actual state, and even some technology-specific internal state. It can be queried globally across all regions/data centers. The authors compare it to the Kubernetes APIServer resource model “on steroids.”

📄 From the source: Odin’s control plane focuses on high-level decisions: scheduling workloads and managing cluster topology.

📄 From the source: The API for manipulating goal state is: **start a workflow**. Both remediation loops and human operators start workflows.

📄 From the source: Workflows are valuable because they keep context: a goal-state change step plus a “wait for convergence” step. When convergence fails, it’s obvious what didn’t converge and why the operation was attempted.

📄 From the source: Because convergence is not immediate, Odin must prevent remediation loops from repeatedly starting workflows trying to fix the same issue.

### Managing storage clusters generically (plugins)

📄 From the source: Odin is built around a technology-agnostic **cluster model** that provides generic operations like add/remove workloads and upgrade container images.

📄 From the source: Each technology extends Odin using **plugins** to tailor cluster management to its needs (e.g., what “healthy” means, how topology should change, how to interpret internal state).

### Two host-level agents (Odin’s “kubelet”) 

📄 From the source: Odin’s control plane is split into global + host-local components.

📄 From the source: On each host, there are two agents that together resemble the kubelet:
- A technology-agnostic **odin-agent** shared by all workloads on the host.
- A technology-specific **worker** that runs containerized as part of each workload (a supervisor side container).

📄 From the source: The host agent reports goal and actual state to the global control plane and manages host-level resource allocation: assigning cores, creating/managing disk volumes and cgroups, and bootstrapping workloads.

📄 From the source: The worker ensures running containers align with goal state, starts/stops containers, and collects health/actual-state signals. Teams can customize workers to implement technology-specific logic. Example: a MySQL worker ensures masters/replicas keep their roles and reports state to the global control plane.

📄 From the source: The platform rule for robustness: **write goal state to disk before mutating running workloads**. This supports bootstrapping without an active control plane and makes clusters resilient during control-plane degradations.

📄 From the source: Separating host-local and global components reduces blast radius: a worker change can be rolled out per workload, and even individual containers can be upgraded in-place.

### Workload identity and “replace” (make-before-break)

📄 From the source: Moving workloads between hosts is extremely common because Uber continuously optimizes efficiency and modernizes its fleet. Uber reschedules up to **60% of stateful workloads per month**.

📄 From the source: Stateful workloads need a stable **identity** across rescheduling (e.g., “this workload serves shard X”). Kubernetes StatefulSets provide stable identity by deleting a pod and creating a new one with the same identity.

📄 From the source: That delete-then-create model doesn’t fit Uber well because Uber uses **local disks**. Before terminating a workload, its data must be replicated elsewhere. If you shut down first, the cluster is under-provisioned until the replacement is ready. The authors state the median delay is **~1 hour**, which increases risk (data loss / availability issues) and reduces capacity.

📄 From the source: Odin’s key operation is therefore **replace**: migrating a workload from one host to another with **make-before-break** semantics. Odin creates the replacement workload first, lets it carry the identity and data of the old one, and shuts down the old one only after the new one is ready—where possible.

📄 From the source: Technology integrations can choose which goal-state parts propagate between workloads.

📄 From the source: Odin’s goal-state model makes the two workloads explicitly aware of each other, so their workers can coordinate replication/cutover.

📄 From the source: In rare cases where make-before-break is impossible (e.g., failed host), Odin deletes the old workload while creating the replacement.

📄 From the source: Make-before-break improves efficiency: without it, clusters would need to be overprovisioned permanently; Odin only overprovisions temporarily when required.

### “Growing pains”: automation needs global coordination

📄 From the source: Odin’s first iteration was a big step forward, but it was still human-centered. Humans initiated most changes and vouched for safety. Remediation loops were limited to small-scope operations (like a single replace workflow).

📄 From the source: As Uber scaled, fleet-wide operations across technologies became impractical for humans. Examples that require moving workloads:
- Resiliency placement optimization against rack/zone failures
- Bin-packing to improve cost efficiency
- Fleet-wide host upgrades (kernels, firmware, LVM/cgroupv2)
- Bringing up new data centers / decommissioning old ones

📄 From the source: With many databases per host, host failures are especially daunting.

📄 From the source: This drove Uber to “double down on automation” by adding broader-scope remediation loops.

📄 From the source: Broader automation introduces coordination risk. Example: in a 3-node consensus-based cluster, one loop takes a node down for a container upgrade while another loop tries to move a different node. If both happen, the cluster loses quorum, and writes become unavailable.

📄 From the source: They first tried internal concurrency control inside loops: e.g., an upgrade loop blocks overlapping upgrades. But this doesn’t prevent conflicts between different loop types.

📄 From the source: Technologies vary in safe-operation constraints. Some care which specific workloads are down; others only require “at least N available.” So Odin needs technology-specific cluster management strategies.

📄 From the source: Odin needs **global, cross-type coordination** to preserve availability using technology-specific limits derived from current health and disruption budget. It also must protect against mistakes and overload via platform-wide concurrency and rate limits.

📄 From the source: The post ends by summarizing these ideas and previewing the next post: centralizing coordination to significantly improve fleet operations at scale.

📄 From the source: The cover photo was generated with OpenAI’s ChatGPT Enterprise and edited with Pixlr.


### Part 2 — The Accounter: Scaling Operational Throughput (global operation coordination)

📄 From the source: This second post picks up where Part 1 ended: Odin’s many independent remediation loops can unintentionally overlap disruptive operations on the same quorum-based cluster, causing availability or durability issues. The post introduces **The Accounter**, a global coordination service, as the fix.

📄 From the source: On Odin, operators and automation operate clusters through **Cadence workflows**. In this post, the authors call these workflows **operations**. An operation includes both actions (state changes) and waiting periods (waiting for convergence). Operations can take **seconds** (e.g., upgrading container images) or **hours** (e.g., migrating workloads between hosts) because Uber uses locally attached disks.

📄 From the source: The core question they needed to answer is: **given current circumstances, is it safe to proceed with this operation on this cluster?**

📄 From the source: Design requirements for the solution:
- **Independent remediation loops**: loops should remain unaware of each other, so they don’t hard-code safety rules.
- **Technology-specific policies**: each stateful technology has unique safety tolerances.
- **Platform-wide limits**: enforce global limits across technologies and operations.

📄 From the source: The chosen solution is **The Accounter**, a global component that provides “operation coordination as-a-service.” A mental model is “an advanced disruption budget” or “a fuzzy semaphore.”

📄 From the source: Before an operation starts, it must request permission from The Accounter by **taking a claim**. The claim covers the entire operation (which may involve multiple system-state changes).

📄 From the source: Whether a claim is granted is decided by a **technology-specific policy** using two inputs:
- **Cluster health**: current health state stored in **Grail**.
- **Ongoing operations**: the set of operations currently in progress, tracked and stored in **etcd**.

#### Cluster health (what The Accounter checks)

📄 From the source: A storage cluster consists of one or more **workloads** (cluster nodes for Raft, Cassandra, etc.). Each workload includes:
- a **worker** container,
- a **primary database** container,
- and possibly multiple **sidecar** containers.

📄 From the source: The worker continuously monitors status and communicates with the control plane; the latest workload state is stored in **Grail**.

📄 From the source: “Cluster health” can’t be derived only from per-workload signals. Examples of additional cluster-level health signals:
- under-replicated data,
- stress from excessive data shuffling,
- increased client load.

📄 From the source: Storage teams collect/maintain such cluster-level health signals, and Odin provides ways to ingest that status into Grail.

📄 From the source: Different technologies tolerate unhealthy workloads differently; this is captured in **technology-specific health policies**.

#### Ongoing operations: operations + groups

📄 From the source: The Accounter models ongoing work using **operation objects** and **group objects**.

📄 From the source: An **operation object** stores details like:
- targeted workload,
- type of operation (e.g., drain or downtime),
- and its potential disruption to the cluster.

📄 From the source: Each operation is associated with **one or more groups**.

📄 From the source: A **group** tracks:
- how many operations are linked to it,
- and metadata such as the most recently started and completed operations.

📄 From the source: This metadata supports time-based rate limiting (e.g., “wait at least X time between claims”).

📄 From the source: Groups are broadly of two types:
- **Platform-wide groups** (failure domains like regions, zones, racks) plus a **global group** tracking all ongoing operations.
- **Technology-specific groups** (individual clusters and workloads).

📄 From the source: Platform-wide groups enforce global concurrency limits (protecting Odin and infrastructure from overload). Technology-specific policies use cluster/workload groups to protect availability and durability.

📄 From the source: Different technologies allow different concurrency patterns. Some allow only one workload operation at a time; others allow a percentage of the cluster. The Accounter can also create specialized dynamic groups for subsets (like roles), enabling nuanced policies.

#### Safety policies: health policy + limit policy

📄 From the source: A **safety policy** is a codified disruption budget that defines how operations may overlap.

📄 From the source: Safety policies have two parts:
- **Health policy**: uses the latest cluster health information to decide whether operations are allowed (e.g., block if client load spikes).
- **Limit policy**: enforces concurrency limits, grace periods between operations, and exclusivity rules (e.g., “only operate one rack at a time”).

📄 From the source: The Accounter provides helpers for policy implementers, including:
- gauging workload/cluster health,
- `CheckMaxOperations(group, max)`,
- `CheckElapsedFromLastClaim(group, duration)`,
- `CheckElapsedFromLastUnclaim(group, duration)`.

📄 From the source: Health evaluations are point-in-time checks and can’t give hard guarantees (because distributed health data has latency). **Limit policy checks do provide hard guarantees** because they are conditionally committed via an **etcd transaction**.

#### Architecture: claim granting with etcd transactions + caching

📄 From the source: The Accounter persists operations and groups in **etcd** (a key-value store).

📄 From the source: Claim flow (numbers match the blog’s steps):
- (1) The workflow calls The Accounter with target workload + purpose of operation.
- (2) The Accounter reads cluster health from Grail.
- (3) The Accounter reads current operations state from etcd.
- (4) The Accounter evaluates platform-wide concurrency and rate limits.
- (5) The Accounter evaluates technology-specific health and limit policies.
- If policies fail, the claim is rejected immediately (no transaction).
- (6) If criteria pass, The Accounter builds one transaction and commits it to etcd.
- (7) The claim is accepted or rejected depending on whether the etcd transaction succeeds.
- (8) If accepted, the operation proceeds. After the operation, the workflow releases the claim.

📄 From the source: etcd changes are transactional and use **optimistic locking** to verify assumptions (e.g., operation counts in groups) before committing. A transaction builder library hides this complexity for policy developers. The authors say it’s similar to etcd’s **STM (Software Transactional Memory)** library, but optimized for throughput.

📄 From the source: If a transaction is rejected due to optimistic concurrency conflicts, it is retried internally a few times.

📄 From the source: If a claim is rejected, the operation retries while it remains relevant. If rejection is due to a group rate limit, The Accounter provides a meaningful **backoff time**.

📄 From the source: To avoid every claim fetching state from etcd, The Accounter keeps a continuously updated **in-memory snapshot**. Claims are first evaluated against cached state; if they violate policies, they are rejected immediately without even attempting the etcd transaction.

📄 From the source: This caching is essential because the system must scale to **3,000–4,000 claim attempts per second**.

📄 From the source: Most of that traffic comes from platform **auditing** workloads’ ability to move, using **dry-run claim attempts**.

#### Claim life cycle: hierarchical operations + stale claim cleanup

📄 From the source: Operations are often hierarchical. The Accounter supports passing claims from parent operations to child operations. Passed-down claims are **reentrant**: when a child operation tries to claim, it becomes a no-op.

📄 From the source: Operations should release claims when done. Rarely, operations can terminate or fail unexpectedly or have bugs. Stale claims can block throughput, so The Accounter can trace claims back to operations in the data model, detect inactive operations, and safely release stale claims.

#### Auditing: preventing policies from stalling the platform

📄 From the source: Allowing technology teams to write safety policies risks overly conservative policies that block fleet-wide operations.

📄 From the source: Uber heavily colocates workloads of different technologies. Hosts can run **hundreds of workloads**. When draining a host, all workloads must be drained (moved). Restrictive policies increase the chance that a host can only be partially drained.

📄 From the source: To address this, Uber built an auditing system that continuously evaluates **claimability** (which operations are currently possible). This snapshot is published to Grail and used by remediation loops as a pre-filter.

📄 From the source: The Odin team also uses it to identify workloads whose operations are blocked for extended periods and alert the responsible technology teams.

#### Alternative approaches (and why they didn’t fit)

📄 From the source: The authors discuss distributed lock managers and Kubernetes disruption budgets as alternative coordination patterns.

📄 From the source: Locking an entire cluster for a single workload operation is impractical at Uber because operating a workload can take a long time (local disk migrations can take hours).

📄 From the source: A semaphore-like model (tokens) is closer, but Kubernetes disruption budgets set a fixed number upfront. The Accounter instead focuses on counting operations and leaves the limit logic to a policy layer, enabling more flexible rules.

📄 From the source: Example flexibility: allow only a limited number of “efficiency optimization moves,” but always grant emergency moves after a host failure, and then have policy block further efficiency moves until remediation completes.

#### Scale + results

📄 From the source: Current scale numbers for The Accounter:
- Traffic: **>300,000 claim evaluations per hour**
- Traffic: **>7 million dry-run claim evaluations per hour**
- Active state: **>2,000 active operations**
- Active state: **>700,000 distinct groups**

📄 From the source: Reported results include safer high-throughput operations, enabling small teams to manage thousands of clusters, and preserving team independence by separating concerns (loops decide what to do; The Accounter decides if it’s safe).

📄 From the source: Example: encryption-at-rest adoption was run as a centralized program. Automation moved workloads onto hosts with encryption-at-rest while The Accounter ensured safety. The effort migrated **2.1 million vCores** and **1.6 EiB** of locally attached disks. Previously this would have required multi-year planning and execution; with The Accounter it became “a no-op.”

📄 From the source: Future work includes supporting operation prioritization (polling-based claiming creates traffic and can let low-priority efficiency work block high-priority human work) and moving circuit breakers into The Accounter (today loops implement them).

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Odin | Uber’s internal platform for operating stateful workloads (databases/storage) in a technology-agnostic way. |
| Stateful workload | A service that owns persistent state (data) and can’t be trivially restarted/moved without coordinating data and identity. |
| Workload | Odin’s scheduling unit, similar to a Kubernetes pod, a bundle of containers treated as one unit. |
| Container | OS-level isolation unit used to package and run software; Odin requires stateful workloads to be fully containerized. |
| Co-location | Running multiple different workloads on the same host to improve hardware utilization and reduce cost. |
| Host | A physical or virtual machine that runs workloads, with local CPU/memory/disk resources. |
| Local disks / locally attached drives | Storage attached to a host (NVMe/SSD/HDD). Great performance, but makes moving state harder. |
| Goal state | The declared desired configuration and intent for the system, persisted and used as the target for reconciliation. |
| Actual state | What is truly running right now: container health, roles (leader/replica), placements, etc. |
| Declarative / intent-based | You specify *what you want* (goal) not the steps; the platform computes and performs steps to converge. |
| Self-healing | The platform continuously repairs drift so actual state returns toward goal state automatically. |
| Remediation loop | A continuously running control loop that detects drift (goal vs actual) and initiates corrective action. |
| Reconciliation | The general control-theory pattern of repeatedly comparing desired vs observed state and applying actions. |
| Cadence workflow | Uber’s workflow engine used to execute multi-step operations with retries, state, and observability. |
| Workflow convergence | The property that after an operation, actual state eventually matches the updated goal state. |
| Control plane | The “brains” that decide placement/topology and coordinate operations. |
| Host-local control plane | Odin components on each host that enforce goal state locally and manage host resources. |
| odin-agent | The technology-agnostic host agent shared by all workloads, similar to part of the kubelet. |
| Worker | A technology-specific sidecar/supervisor container per workload that translates goal state into runtime actions and reports health/state. |
| Sidecar | A companion container in a workload that adds management functionality without changing the main container image. |
| Plugin | Technology-specific extension points allowing each storage technology to customize cluster management behavior. |
| Cluster model | Odin’s generic abstraction representing a group of workloads forming one storage cluster, with generic operations. |
| Scheduler | The component that chooses which host runs which workload, optimizing CPU/memory/disk utilization. |
| Topology | The shape of a cluster: number of nodes, roles, rack/zone distribution, etc. |
| Grail | Uber’s data integration platform giving a global unified view of goal and actual state across technologies/regions. |
| Global queries | Queries over state across all data centers/regions, used to drive remediation decisions. |
| Kubernetes (mental model) | A widely used container orchestrator; the blog compares Odin’s loops and workloads to controllers and pods. |
| APIServer | Kubernetes’ central state store + API surface, which controllers use to read/write desired/observed state. |
| Kubelet | Kubernetes’ per-node agent that starts/stops pods and reports node/pod status. |
| StatefulSet | Kubernetes object giving stable identity to pods, usually via delete-and-recreate semantics. |
| Identity (stable identity) | A persistent logical name for a workload, like “serves shard 17,” preserved across rescheduling. |
| Shard | A partition of data/work (e.g., user range) assigned to a specific workload identity. |
| Replace (operation) | Odin’s make-before-break migration: create replacement first, move identity/data, then retire old. |
| Make-before-break | Safer cutover strategy: bring new capacity up before taking old down, when possible. |
| Overprovisioning | Running more capacity than needed to tolerate maintenance/moves without losing availability. |
| Quorum | The minimum number of nodes that must be alive/agree for writes/decisions in consensus/quorum systems. |
| Disruption budget | A limit on how many workloads can be disrupted at once while keeping a cluster available/safe. |
| Concurrency control | Preventing unsafe overlap of operations (upgrades, moves, reschedules) on the same cluster. |
| Rate limits | System-wide limits preventing too many operations at once, protecting platform and clusters. |
| Bin-packing | Scheduling that fills hosts efficiently to reduce wasted capacity and cost. |
| OCI / GCP / on-prem | Environments Odin runs in: Oracle Cloud Infrastructure, Google Cloud Platform, and Uber’s own fleet. |
| LVM / cgroupv2 | Examples of host-level changes (storage + Linux resource control) that trigger fleet-wide upgrades. |
| The Accounter | Uber’s global coordination service that gates operations via claims, acting like an advanced disruption budget or fuzzy semaphore. |
| Operation (Accounter meaning) | A Cadence workflow execution that performs state changes and waits for convergence, treated as a coordinated unit. |
| Claim | A permission grant from The Accounter that covers the entire operation, required before the operation begins. |
| Claim attempt | A request to take a claim, which can be granted, denied, or retried with backoff. |
| Dry-run claim | A non-executing claim attempt used by auditing to evaluate whether an operation *would* be claimable right now. |
| Operation object | The Accounter’s record of an in-flight operation, including target workload, operation type (e.g., drain), and disruption characteristics. |
| Group | A counter + metadata bucket that operations attach to, used to enforce concurrency and rate limits at different scopes. |
| Platform-wide group | A group representing a failure domain or global scope (region/zone/rack/global) for platform-wide limits. |
| Technology-specific group | A group representing a particular cluster, workload, or subset of workloads used by a technology’s safety policy. |
| Global group | A special platform-wide group tracking all ongoing operations, enabling global limits. |
| Safety policy | Technology-provided logic that decides whether claims can be granted safely, combining health and limit checks. |
| Health policy | The part of safety policy that interprets cluster/workload health signals (from Grail) to decide if operations are allowed. |
| Limit policy | The part of safety policy that enforces hard concurrency/rate/exclusivity limits using etcd transactions. |
| `CheckMaxOperations` | A policy helper that ensures a group has at most N active operations before granting a claim. |
| `CheckElapsedFromLastClaim` | A policy helper enforcing a minimum time since the last claim affecting a group (rate limiting). |
| `CheckElapsedFromLastUnclaim` | A policy helper enforcing a minimum time since the last claim was released from a group. |
| etcd | A strongly consistent key-value store used to persist operations/groups and to transactionally enforce limit policies. |
| etcd transaction | An atomic multi-key update used to take a claim while verifying group counts and constraints. |
| Optimistic locking | Concurrency control that checks “assumptions still hold” at commit time, retrying when conflicts occur. |
| STM (Software Transactional Memory) | An etcd library style for writing transactions as if working in memory; the blog references it as a comparison point. |
| In-memory snapshot | A continuously updated cache of operations/groups used to quickly reject clearly invalid claims without hitting etcd. |
| Backoff time | A delay returned by The Accounter (notably on rate-limit violations) to guide operation retry behavior. |
| Hierarchical operations | Operations composed of parent/child workflows; claims can be passed down to keep coordination correct. |
| Reentrant claim | A passed-down claim that makes child claim attempts no-ops, simplifying nested workflow logic. |
| Stale claim | A claim left behind by a failed/terminated/buggy operation, which must be detected and released to restore throughput. |
| Auditing (claimability) | Continuous evaluation of whether workloads are claimable, published to Grail for loops to pre-filter feasible operations. |
| Distributed lock manager | An alternative approach (lock the cluster) that’s too coarse for long-running operations at Uber’s scale. |
| Kubernetes PodDisruptionBudget | A related concept (token-like disruption budget) that is less flexible than Accounter’s policy-based model. |
| vCore | A unit of virtual CPU capacity used in the blog’s migration example (2.1 million vCores). |
| EiB (exbibyte) | A binary storage unit; the blog reports migrating 1.6 EiB of locally attached disks. |
| Encryption-at-rest | Disk encryption program used as an example of large-scale fleet movement coordinated safely by The Accounter. |

## TL;DR (5 bullets max)

- **Odin is Uber’s technology-agnostic platform for operating stateful systems** (databases/storage) at huge scale: 100k+ hosts, 300k workloads, 3.8M containers.
- **It’s declarative and self-healing**: many small remediation loops reconcile actual state toward a stored goal state.
- **Workflows are the operational primitive**: operations are Cadence workflows that change goal state and wait for convergence.
- **Local disks force make-before-break mobility**: Odin’s core move primitive is **replace**, preserving identity+data without long under-provisioning gaps (median ~1 hour).
- **The Accounter scales safety + throughput**: every operation takes a **claim** first, enforcing tech-specific disruption policies + platform-wide limits at **3,000–4,000 claim attempts/sec**.

## 1. Prerequisites — concepts you need first

### Declarative desired state vs imperative runbooks
**What it is:** Declarative systems store a desired end-state (goal) and let controllers compute steps. Imperative runbooks list the exact steps humans must execute.
**Why it matters here:** Odin replaces “humans running runbooks” with “platform converges goal → actual.”
**How it works (tiny example):** Instead of “ssh host, stop service, rsync data…”, you write `replicas=3` and `version=v2`; remediation loops keep taking actions until 3 healthy v2 replicas exist.

### Reconciliation loops (controllers)
**What it is:** A loop that repeatedly observes state, compares with desired state, and applies actions to reduce the diff.
**Why it matters here:** Odin is explicitly “many small remediation loops.”
**How it works (tiny example):** If goal says `workload W on host H2` but actual shows it missing, the loop starts a workflow to schedule and start it, then checks again.

### Stateful identity and why local disks complicate moves
**What it is:** Stateful systems need stable logical identity (shard/node name) plus durable data.
**Why it matters here:** Uber uses local disks for performance; data is attached to a host, so moving identity requires safe replication/cutover.
**How it works (tiny example):** If shard 17’s data is on host A’s SSD, “move shard 17” means create shard-17 on host B, replicate, then switch traffic and retire A.

### Quorum, consensus, and disruption budgets
**What it is:** Many storage systems require a minimum number of nodes alive to accept writes. A disruption budget limits simultaneous maintenance disruptions.
**Why it matters here:** Uncoordinated upgrades + moves can drop quorum and cause write outages.
**How it works (tiny example):** In a 3-node quorum system, you typically can disrupt only 1 node at a time. Two overlapping operations can break writes.

### Containerization + node agents (kubelet pattern)
**What it is:** Per-node agents start/stop containers and report health; a global control plane decides placements.
**Why it matters here:** Odin splits responsibilities between `odin-agent` and per-workload `worker`, like a customized kubelet.
**How it works (tiny example):** Global says “run workload W on host H”; host agent allocates CPU/mem/disk, worker starts containers and reports health.

### Workflow engines for operations (Cadence)
**What it is:** A durable orchestrator for multi-step ops with retries, timeouts, and visibility.
**Why it matters here:** In Odin, “start a workflow” is the API for mutating goal state, and workflows also wait for convergence.
**How it works (tiny example):** A replace workflow can: update goal state, start new workload, wait for replication, cut over, then clean up—while recording what happened.

## 2. The problem

📄 From the source: In 2014, Uber’s storage growth made manual provisioning/maintenance via runbooks too slow and error-prone.

The hard requirements that fall out of the post:
- **Scale** (📄): Operate 100k+ hosts and hundreds of thousands of workloads across 23 technologies.
- **Consistency** (📄): Same operational experience for global/regional/zonal deployments and across cloud/on-prem.
- **Efficiency** (📄): High allocation across CPU/memory/disk with heavy co-location and local disks, achieving >95% on the bottleneck resource.
- **Safety** (📄): Avoid availability loss when many independent automation loops run concurrently.
- **Resilience to control-plane issues** (📄): Workloads must keep running even if the global control plane degrades; must bootstrap from local persisted goal state.

Why the old way breaks:
- **Runbooks don’t scale** (🧠): humans become the bottleneck; “fleet-wide” operations become infeasible.
- **Manual safety checks don’t scale** (📄): humans vouching for safety works at small scale but not for continuous automated operations.

Why a new design is needed:
- **Common operations became extremely frequent** (📄): up to 60% of workloads are rescheduled monthly.
- **Local-disk state makes migration slow** (📄): median ~1 hour to replicate and become ready, so naive delete/recreate reduces availability/capacity for long windows.
- **Independent automation can conflict** (📄): two safe operations individually can together drop quorum.

## 3. The solution at a glance

```mermaid
flowchart TD
  subgraph UsersAndAutomation[Actors]
    Ops["Operators (UI)"]
    Loops["Remediation loops (microservices)"]
  end

  subgraph GlobalCP[Global control plane]
    Workflows["Cadence workflows (API for goal changes)"]
    Scheduler["Scheduler + cluster topology decisions"]
    Grail["Grail (global unified state: goal + actual + tech-specific)"]
  end

  subgraph Host["One host (data plane + host-local control)"]
    DiskGoal["Goal state persisted on disk"]
    Agent["odin-agent (host agent)"]
    Worker["worker (tech-specific sidecar)"]
    DB["DB containers (workload)"]
  end

  Ops -->|"start workflow"| Workflows
  Loops -->|"start workflow"| Workflows

  Workflows -->|"update goal state"| Grail
  Scheduler -->|"placement decisions"| Grail
  Grail -->|"state view"| Loops

  Workflows -->|"assign workload"| Agent
  Agent -->|"write goal to disk"| DiskGoal
  Agent -->|"allocate CPU/mem/disk,cgroups"| DB
  Worker -->|"start/stop,health,roles"| DB
  Worker -->|"report actual state"| Grail
  Agent -->|"report host/workload state"| Grail
```

One-paragraph explanation:

📄 From the source: Odin stores a **goal state**, observes **actual state**, and uses many independent remediation loops to reconcile. Actions are performed via **Cadence workflows**, which also wait for convergence and preserve “why” context. Odin’s per-host agents (`odin-agent` + per-workload `worker`) make sure workloads follow goal state and report health/state. A global state layer (**Grail**) provides a unified view across technologies and regions, enabling tech-agnostic automation with tech-specific plugins.

## 4. How it works — step by step

We’ll trace one end-to-end **running example** based on the blog’s core operation:

💭 Assumption / hypothetical: A 3-node quorum-based storage cluster named `rides-catalog` runs as three Odin workloads: `rc-0`, `rc-1`, `rc-2`. Each workload has local disk data and a tech-specific worker that knows how to replicate data and coordinate role/health.

### Step-by-step: Replace `rc-1` from `host-A` to `host-B` (make-before-break)

1. **A trigger happens**
   - 📄 From the source: Triggers can be a human operator (via UI) or a remediation loop.
   - Example trigger (💭): host upgrades require draining `host-A`.

2. **Start a workflow (the API)**
   - 📄 From the source: “The API for manipulating the goal state is the execution of a workflow.”
   - The workflow records intent: “replace `rc-1` to improve fleet efficiency / host upgrades.”

3. **Update goal state to express the replace relationship**
   - 📄 From the source: Odin’s goal-state model makes old and new workloads aware of each other.
   - Goal state now includes `rc-1` → `rc-1-repl` linkage (💭 naming).

4. **Scheduler picks a destination host**
   - 📄 From the source: Global control plane makes high-level scheduling decisions.
   - Constraints include CPU/memory/disk, co-location, and (likely) rack/zone placement (📄 examples mention rack/zone resiliency).

5. **Host-local enforcement writes goal state to disk first**
   - 📄 From the source: Both agents follow the rule “goal state must first be written to disk before any changes.”
   - This ensures that if the global control plane goes down mid-operation, the host can continue from local persisted intent.

6. **Spin up replacement workload containers**
   - 📄 From the source: `odin-agent` allocates cores and disk volumes/cgroups and bootstraps workloads.
   - 📄 From the source: The worker starts containers and ensures alignment with goal state.

7. **Workers coordinate data movement**
   - 📄 From the source: Replace exists so workers can coordinate replication, since local disk data must follow identity.
   - 📄 From the source: Median time for readiness can be ~1 hour in the naive “shutdown first” model.

8. **Cut over identity safely**
   - 📄 From the source: The replacement takes on the identity and data of the old workload; only then is the old shut down.

9. **Workflow waits for convergence and finishes**
   - 📄 From the source: Workflows monitor actual state until it converges to the goal state.
   - If convergence stalls, the workflow has a clear record of the step that didn’t converge and the context of why it ran.

### Sequence diagram: replace via workflow + convergence

```mermaid
sequenceDiagram
  participant Op as Operator or remediation loop
  participant Wf as Cadence workflow
  participant Grail as Grail (goal+actual)
  participant AgentA as odin-agent (host-A)
  participant AgentB as odin-agent (host-B)
  participant WorkerOld as worker (old workload)
  participant WorkerNew as worker (replacement)

  Op->>Wf: Start Replace(rc-1, host-A -> host-B)
  Wf->>Grail: Write goal state, declare replace relationship
  Wf->>AgentB: Assign replacement workload to host-B
  AgentB->>AgentB: Persist goal state to disk
  AgentB->>WorkerNew: Start containers per goal state
  WorkerNew->>Grail: Report health and actual state
  Wf->>WorkerOld: Coordinate replication and readiness checks
  WorkerOld->>WorkerNew: Replicate data, coordinate cutover
  WorkerNew->>Grail: Report ready to assume identity
  Wf->>Grail: Update goal state, identity cutover complete
  Wf->>AgentA: Decommission old workload
  AgentA->>AgentA: Persist goal state to disk
  WorkerOld->>Grail: Report terminated
  Wf->>Grail: Wait until actual matches goal, then complete
```

## 5. Deep dive — internals

### Odin’s remediation loop anatomy (controller pattern)

In simple terms: A remediation loop is a small service that continuously checks “what we want” vs “what we have,” and starts a workflow to correct drift.

```mermaid
flowchart LR
  Goal["Goal state (desired)"] --> Loop["Remediation loop"]
  Actual["Actual state (observed)"] --> Loop
  Loop --> Diff["Compute drift (diff)"]
  Diff -->|"needs change"| Wf["Start Cadence workflow"]
  Wf --> Act["Change system (schedule, replace, upgrade)"]
  Act --> Actual
  Actual --> Loop
```

📄 From the source: The blog explicitly describes this as: inspect goal, collect actual, identify discrepancies, and use Cadence workflows to adjust system state.

🧠 Engineering knowledge: This pattern is why declarative systems scale operationally: you can add new “controllers” without rewriting the entire platform, and failures naturally retry until convergence.

### Grail: a unified global state model “on steroids”

In simple terms: Grail is Odin’s “source of truth view” that makes it easy for automation to see state across all technologies and all regions.

What the blog claims (📄):
- Grail provides a unified data model spanning technologies.
- It includes goal and actual state for hosts/containers, plus tech-specific internal state.
- It supports global queries across data centers/regions.

Why this is critical (🧠):
- Remediation loops need a **consistent read interface**. Without it, each loop would need to query dozens of systems.
- Global queries enable fleet-wide operations like “find all workloads on kernel version X” or “find all replicas with degraded health in region Y.”

Tiny worked example (💭):

| Query you want | Why it matters |
|---|---|
| “List all workloads on `host-A` with disk usage > 90%” | Drive safe bin-packing and avoid disk-full incidents. |
| “Find all clusters where 2 nodes are already unhealthy” | Tighten disruption budgets and block maintenance actions. |

### Workflows as the control-plane API (and why “wait for convergence” matters)

In simple terms: Odin doesn’t let loops mutate state directly; instead they start workflows that both *change* the goal and *observe* until the system actually reaches it.

📄 From the source: A goal-state update workflow typically does:
1) Update goal state.
2) Monitor actual state until it converges.

Why this is powerful (🧠):
- The workflow is an audit trail: “who/what did what and why.”
- The platform can reason about in-flight operations and avoid duplicate/competing attempts.

ASCII sketch of the idea:

```
Workflow: Replace rc-1
  Step 1: Write goal: rc-1 should be replaced by rc-1'
  Step 2: Observe actual until rc-1' is ready and rc-1 is retired
  If stuck: you know which step didn't converge + reason metadata
```

📄 From the source: Because convergence takes time, Odin must avoid remediation loops repeatedly starting workflows for the same issue.

### Global control plane vs host-local control (why split it)

In simple terms: The global layer decides “where should things run,” while host-local agents reliably enforce and report “what is running here,” even when the global layer is degraded.

📄 From the source: The split reduces blast radius and solves bootstrap: goal state is persisted locally before mutating workloads.

```mermaid
flowchart TD
  subgraph Global[Global]
    Sched["Scheduler and topology"]
    Wf["Workflows"]
    State["Grail"]
  end

  subgraph HostLocal[Host-local]
    Disk["Goal state on disk"]
    Agent["odin-agent"]
    Worker["worker (per workload)"]
    C["containers"]
  end

  Sched --> State
  Wf --> State
  State --> Agent
  Agent --> Disk
  Agent --> C
  Worker --> C
  Worker --> State
```

🧠 Engineering knowledge: Persisting intent on the host before action is a classic way to survive control-plane outages. It means a host can rehydrate desired configuration after a restart without contacting a central service.

### Two agents on the host: `odin-agent` and `worker`

In simple terms: `odin-agent` handles generic host mechanics, while `worker` handles technology-specific “what does healthy mean and how do I apply this goal safely.”

📄 From the source: Their responsibilities split roughly like this:

| Component | Generic or tech-specific | Main responsibilities |
|---|---|---|
| `odin-agent` | Generic | Resource allocation (CPU/mem/disk), cgroups/volumes, workload bootstrap, report state. |
| `worker` | Tech-specific | Start/stop containers, collect health, translate goal state into tech actions, report internal roles/state. |

Concrete example from the blog (📄): a MySQL worker ensures masters/replicas maintain their roles and reports state so workflows can operate safely.

### Generic cluster model + plugins

In simple terms: Odin offers standard “cluster operations” (add/remove nodes, upgrade images), but each technology plugs in the rules for safety and correctness.

📄 From the source: The cluster model provides generic operations; technologies extend Odin via plugins.

Why plugins are necessary (📄 + 🧠):
- The blog notes widely varying “safe operation” tolerances across technologies.
- Some systems care *which* node is down (leader vs follower), others only care “at least N available.”

Worked example (💭): disruption budget rules differ:

| Technology style | Safe to disrupt if… |
|---|---|
| Leader/follower system | Not the leader, and enough followers remain healthy. |
| Symmetric quorum system | No more than 1 of 3 nodes down at a time. |
| Erasure-coded storage | Maintain k-of-n data fragments available. |

### Workload identity and why Kubernetes StatefulSets are insufficient here

In simple terms: StatefulSets keep a stable name, but the typical delete/recreate approach can’t hide long local-disk replication times, so Odin needs “make-before-break.”

📄 From the source: With local disks, shutting down first makes the cluster under-provisioned for a median of ~1 hour.

Small timeline illustration:

```
Delete-then-create (bad for local disk):
  t0: stop old node
  t0..t0+1h: cluster runs with reduced capacity and higher risk
  t0+1h: replacement becomes ready

Make-before-break (Odin replace):
  t0: start replacement
  t0..t0+1h: temporarily overprovision (both exist)
  t0+1h: cut over identity, then stop old node
```

📄 From the source: Odin only overprovisions temporarily, avoiding permanent overprovisioning costs.

### Replace: making old and new workloads explicitly aware

In simple terms: Replace is a first-class operation that lets the old and new workers coordinate replication and cutover safely.

📄 From the source: Replace creates the new workload first, can propagate parts of goal state, and encodes mutual awareness so workers can coordinate.

A simple data model sketch (💭):

| Workload | Fields |
|---|---|
| `rc-1` (old) | `identity=rc-1`, `replacingWith=rc-1b` |
| `rc-1b` (new) | `identity=pending`, `replaces=rc-1` |

The key is the explicit linkage; it gives both workers the context they need to avoid ambiguous “who is the shard now?” states.

### Growing pains: why local loop-level concurrency control fails

In simple terms: If each loop only prevents conflicts within itself (upgrade blocks upgrade), two different loops can still overlap on the same cluster and break availability.

📄 From the source: They observed conflicts like “upgrade takes one node down” plus “placement optimization moves another node,” which together can drop quorum.

Recreated from the blog’s Figure 4 idea:

```mermaid
flowchart TD
  subgraph Cluster["One 3-node cluster"]
    N0["Node 0"]
    N1["Node 1"]
    N2["Node 2"]
  end

  subgraph LoopA["Upgrade loop"]
    A1["Takes Node 0 down for upgrade"]
  end

  subgraph LoopB["Placement loop"]
    B1["Moves Node 1 to new host"]
  end

  A1 --> N0
  B1 --> N1
  Note["Result: 2 nodes disrupted, quorum lost, writes unavailable"]
  N0 --> Note
  N1 --> Note
```

📄 From the source: Internal concurrency control inside a loop doesn’t protect against conflicts between different remediation loops.

### The coordination requirement (previewed problem statement)

In simple terms: Odin needs a centralized coordination mechanism that knows per-technology “how much disruption is safe right now,” and it must enforce global concurrency and rate limits.

📄 From the source: The coordination system must:
- Preserve availability using tech-specific limits based on current health + disruption budget.
- Protect against mistakes.
- Protect the platform itself via global concurrency and rate limits.

Recreated (from the text) as an admission-control flow:

```mermaid
flowchart LR
  Req["Workflow requests a disruptive op"] --> Coord["Coordinator / admission control"]
  Coord --> Budget["Tech plugin computes disruption budget from health"]
  Coord --> Limits["Platform global concurrency and rate limits"]
  Budget --> Allow["Approve, grant lease"]
  Limits --> Allow
  Budget --> Deny["Deny or queue"]
  Limits --> Deny
```

Tiny worked example (numbers):
- 💭 Assumption / hypothetical: A 3-node quorum cluster currently has 1 node unhealthy.
- The plugin sets disruption budget to 0 (no further disruptions allowed).
- Result: an upgrade or replace request is denied or queued until health recovers.

🧠 Engineering knowledge: This usually implies a single “admission control” point for operations (or a shared lock/lease system) that every workflow must pass through before disrupting workloads.


### The Accounter: coordination-as-a-service

In simple terms: The Accounter is a centralized “admission control” service that decides whether an operation is allowed to start right now, based on health (Grail) and in-flight operations (etcd).

```mermaid
flowchart LR
  Actor["Actor (operator or remediation loop)"] --> Op["Operation (Cadence workflow)"]
  Op -->|"take claim"| Acc["The Accounter"]
  Acc --> Grail["Grail (cluster health)"]
  Acc --> Etcd["etcd (operations + groups)"]
  Acc -->|"grant or deny"| Op
```

📄 From the source: The Accounter is described as an advanced disruption budget / fuzzy semaphore that tracks ongoing operations and gates new ones.

### Claims: the gating primitive (granted/denied example)

In simple terms: A claim is a lease-like permission that covers the full operation. If you don’t have the claim, you don’t start the disruptive work.

Worked example (numbers):
- 💭 Assumption / hypothetical: A 3-node quorum cluster currently has 1 node down.
- 📄 From the source: A technology’s policy can encode its tolerance for unhealthy workloads.
- Policy outcome: disruption budget becomes 0, so a new disruptive operation claim is **denied** until health improves.

| Input | Value | Policy result |
|---|---:|---|
| Cluster health | 1/3 unhealthy | deny disruptive claims |
| Ongoing operations (group counts) | 0 | still deny (health gate) |

### Operations + groups (Accounter’s data model)

In simple terms: Each operation is recorded once, then “accounted for” in multiple groups (cluster, rack, zone, global) so policies can enforce limits at the right scope.

```mermaid
flowchart TD
  OpObj["Operation object
(target workload + type + disruption)"]
  OpObj --> G1["Group: cluster rides-catalog"]
  OpObj --> G2["Group: workload rc-1"]
  OpObj --> G3["Group: zone Z1"]
  OpObj --> G4["Group: rack R7"]
  OpObj --> G5["Group: global"]

  G1 --> Meta1["Metadata: last start/complete"]
  G3 --> Meta2["Metadata: last start/complete"]
```

📄 From the source: Groups track operation counts and metadata like most recently started/completed operations, enabling concurrency caps and time-based rate limits.

### Safety policies: health checks vs hard limit guarantees

In simple terms: health checks are “best-effort” (because health is delayed), but limit checks are “hard” because they commit atomically in etcd.

| Policy part | Data source | Guarantee type | Example rule |
|---|---|---|---|
| Health policy | Grail (health signals) | Point-in-time, no hard guarantee | “block operations if cluster under-replicated or under high client load” |
| Limit policy | etcd (ops + groups) | Hard guarantee via transaction | “max 1 disruptive op per cluster” or “wait 10 min between claims” |

📄 From the source: Limit policy checks are conditionally committed through an etcd transaction.

### etcd transactions + optimistic locking (why it scales)

In simple terms: The Accounter builds a single etcd transaction that both verifies constraints (like group counts) and records the new operation, retrying on conflicts.

```mermaid
sequenceDiagram
  participant Op as Operation (workflow)
  participant Acc as The Accounter
  participant Etcd as etcd

  Op->>Acc: takeClaim(target, type)
  Acc->>Etcd: read current groups and versions
  Acc->>Acc: evaluate policies
  Acc->>Etcd: txn(commit if versions unchanged)
  alt commit succeeds
    Etcd-->>Acc: OK
    Acc-->>Op: claim granted
  else optimistic conflict
    Etcd-->>Acc: conflict
    Acc->>Acc: retry a few times
    Acc-->>Op: granted or denied
  end
```

📄 From the source: The blog calls out optimistic locking and a transaction-builder abstraction (similar to etcd STM) optimized for throughput.

### Cache + dry-run auditing (where the QPS comes from)

In simple terms: Most claim attempts never reach etcd. The Accounter rejects obviously invalid claims using a continuously updated in-memory snapshot, and auditing generates huge dry-run traffic.

📄 From the source: The system must handle **3,000–4,000 claim attempts per second**, and most traffic comes from **dry-run claim attempts** used by auditing.

Quick sanity math (📄 numbers, 🧠 arithmetic):
- >300,000 claim evaluations/hour ≈ >83/sec
- >7,000,000 dry-run evaluations/hour ≈ >1,944/sec
- Combined >2,027/sec on averages alone, which is consistent with needing headroom to reach 3,000–4,000/sec peaks.

A concrete decision table (what gets rejected fast):

| Check stage | Data used | etdc write? | Result if it fails |
|---|---|---|---|
| Cached pre-check | In-memory snapshot (ops + groups) | No | Immediate reject, no etcd transaction |
| Policy evaluation | Grail health + cached ops/groups | No | Immediate reject if health/limits already violated |
| Commit check | etcd transaction with optimistic locking | Yes | Reject if conflicts or limits violated at commit time |


### Claim lifecycle: reentrancy + stale claim cleanup

In simple terms: nested workflows can safely “take claim” multiple times (it becomes a no-op), and the system can later detect and clean up claims from crashed/buggy operations.

```mermaid
flowchart TD
  Parent["Parent operation takes claim"] --> Child["Child operation attempts claim"]
  Child --> Noop["No-op (reentrant claim)"]

  Stale["Operation crashed, claim not released"] --> Detect["Accounter traces claim -> operation"]
  Detect --> Release["Safely release stale claim"]
```

📄 From the source: Claims can be passed from parent to child (reentrant). The Accounter can identify inactive operations and release stale claims to restore throughput.

### Auditing pipeline (claimability as a platform signal)

In simple terms: auditing continuously asks “could we move this workload right now?” and publishes the answer so remediation loops don’t waste time proposing impossible operations.

```mermaid
flowchart LR
  Auditor["Auditing system"] --> Dry["Dry-run claim attempts"]
  Dry --> Acc["The Accounter"]
  Acc --> Res["Claimable? + backoff"]
  Res --> Grail["Publish claimability to Grail"]
  Grail --> Loops["Remediation loops pre-filter candidates"]
```

📄 From the source: Uber uses auditing to detect workloads blocked for long periods and to avoid overly conservative policies stalling fleet-wide host drains.

## 6. Scaling & performance math

We can quantify why automation and coordination are mandatory using only numbers the blog gives.


### Accounter throughput math (Part 2)

📄 From the source: The Accounter evaluates claims at very high volume:
- **>300,000 claim evaluations per hour**
- **>7 million dry-run claim evaluations per hour**

Converted to per-second rates (🧠 arithmetic):
- 300,000/hour ≈ 83/sec
- 7,000,000/hour ≈ 1,944/sec

📄 From the source: The system is designed to scale to **3,000–4,000 claim attempts per second**, largely driven by auditing dry-run traffic.


### How many workload moves does “60% rescheduled per month” imply?

📄 From the source: Odin runs **300,000 workloads**.

📄 From the source: Up to **60% of stateful workloads are rescheduled per month**.

💭 Assumption / hypothetical: Treat the 300,000 workloads as the move population (the post implies these are workloads on Odin; rescheduling applies to stateful workloads on the platform).

Math:
- Moves/month ≈ 300,000 × 0.60 = **180,000 moves/month**
- Moves/day ≈ 180,000 / 30 = **6,000 moves/day**
- Moves/hour ≈ 6,000 / 24 = **250 moves/hour** (~4.2 moves/min)

Interpretation (🧠):
- Even if moves are uneven, this is “continuous operations.” Humans cannot safely execute or supervise this with runbooks.
- Any coordination bug scales into large blast radius quickly.

### Why make-before-break affects capacity cost

📄 From the source: Median readiness delay if you shut down first is **~1 hour**.

Consider a simplified cluster of 3 nodes:
- If you do delete-then-create, you run at 2/3 capacity for ~1 hour.
- If your SLO needs 3/3 for peak traffic, you’d have to **permanently** add extra nodes (overprovision) so maintenance doesn’t drop capacity.

🧠 Engineering knowledge: Make-before-break turns “permanent overprovision” into “temporary overprovision during maintenance,” which is usually far cheaper.

### Colocation + local disk makes scheduling multi-dimensional

📄 From the source: The scheduler optimizes CPU, memory, and disk utilization; Odin achieves **>95% allocation on the bottleneck resource**.

💭 Assumption / hypothetical: If disk is the bottleneck and you maintain 95% allocation, you have only 5% headroom for spikes, reschedules, and repairs. That headroom must be protected by strict rate limits (otherwise repairs themselves cause contention).

### 3.8 million containers implies control-plane efficiency requirements

📄 From the source: Odin manages **3.8 million containers**.

🧠 Engineering knowledge: Even if each container emits just 1 small health update per minute, that’s millions of state updates per minute. This is why Odin emphasizes:
- many small autonomous loops (horizontal scaling)
- a unified state platform (Grail) to avoid N×M integrations
- workflow-driven operations to reduce duplicate work

## 7. Design decisions & alternatives

### Odin-style stateful platform vs “just use Kubernetes”

📄 From the source: Odin and Kubernetes share many similarities and Kubernetes is a helpful mental model.

But Odin has distinct requirements emphasized by the blog: local disks + make-before-break replace, technology-specific workers, and heavy co-location.

| Choice | Pros | Cons | When it fits |
|---|---|---|---|
| Odin-style platform (custom) | Deep integration with local disks, replace semantics, unified ops model across 23 techs, cloud-agnostic abstraction, can evolve with Uber’s fleet constraints. | Significant platform engineering investment, risk of reinventing ecosystem features, requires strong governance and correctness proofs. | Very large fleet, many heterogeneous stateful techs, local-disk performance mandates, continuous fleet-wide ops. |
| Kubernetes StatefulSets + operators | Leverages massive ecosystem, standard APIs, common tooling, community best practices. | Default delete/recreate identity model is a poor fit for long replication windows with local disks; may need substantial customization and custom controllers. | Smaller fleets, network-attached storage, or workloads with fast recovery; teams that prefer standardization over bespoke constraints. |

### Local disks vs network-attached storage

📄 From the source: Uber uses local disks for performance.

| Storage model | Benefits | Costs | Implication for orchestration |
|---|---|---|---|
| Local disks | High performance, good cost-efficiency per IO, predictable latency. | Moves are hard: data tied to host, replication needed before decommission. | Must support make-before-break, explicit replace, and careful disruption budgets. |
| Network-attached storage | Easier rescheduling: data not tied to host. | Potential latency/throughput penalties, different failure modes, may cost more. | Orchestrator can do simpler identity semantics (delete/recreate). |

### Microservice remediation loops vs monolithic controller

📄 From the source: loops are modular and loosely coupled to ease scaling and development.

🧠 Engineering knowledge: Microservice loops reduce coupling and allow independent evolution, but they increase the need for coordination primitives (locks, admission control, shared budgets) to prevent unsafe conflicts.

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Global control plane outage | Missing control-plane heartbeats, workflows can’t start | New operations stall; risk if hosts can’t fetch new goal | Host-local agents continue from persisted goal; resume workflows when CP returns | 📄 Persist goal state to disk before mutations; design for degraded mode |
| Grail state staleness/inconsistency | Divergence between host reports and Grail queries | Loops may act on wrong assumptions | Pause high-risk ops, re-sync state, re-run convergence checks | Strong data freshness SLOs, backpressure, idempotent workflows |
| etcd outage or high latency | etcd errors/latency, claim failures, rising retries | Operations can’t take claims, throughput collapses or stalls | Degrade to read-only decisions, restore etcd, retry operations with backoff | Highly available etcd, tight SLOs, protect etcd with caching and rate limits |
| Accounter bug grants unsafe claim | Quorum loss alerts, correlation with recent claim grants | Availability/durability incidents | Emergency circuit breakers, rollback policy/code, abort in-flight ops | Defense-in-depth: per-tech policies, global limits, canaries, auditing signals |
| Stale claims accumulate | Many claims denied despite healthy clusters, long claim age metrics | Throughput blocked, host drains stall | Identify inactive operations and release stale claims | 📄 Trace claim->operation, watchdogs, automatic cleanup |
| Buggy worker rollout | Increased error rate for a technology, health checks fail | Affects one workload (small blast radius) but can cascade if auto-remediation loops amplify | Roll back worker per workload; isolate affected clusters | 📄 Per-workload rollout; canary; guardrails in admission control |
| Host failure with many DBs | Host alerts, missing agent reports | Many workloads impacted at once; possible data loss risk | Use replace without make-before-break (📄 rare case), restore from replicas | Improve host reliability, reduce correlated failures, rack/zone placement |
| Overlapping operations drop quorum | Cluster write failures, quorum alarms | Write unavailability / outage | Central coordinator stops new disruptive ops; roll back one operation | 📄 Tech-specific disruption budgets + global rate limits |
| Replace workflow stuck (never converges) | Workflow timeout, repeated non-convergence events | Prolonged overprovisioning or blocked maintenance | Operator intervention using workflow context, abort and retry | Timeouts, staged retries, clear convergence conditions |
| Disk full on host | Disk usage metrics, write errors | DB performance issues or outages | Trigger rebalancing, replace to hosts with free disk | Bin-packing with disk headroom, proactive cleanup |
| Scheduler hotspot (bad placement) | Imbalanced resource utilization, high latency | Cost inefficiency and risk of correlated failures | Rebalance via replace workflows | Better placement heuristics, anti-affinity rules |

## 9. Critical evaluation

Strengths (📄 + 🧠):
- **Correct mental model:** The blog frames Odin as declarative reconciliation, which is a proven scalability pattern.
- **Local persistence for resilience:** Writing goal state to disk before mutation is a strong design for degraded control planes.
- **Replace semantics:** Make-before-break is a direct response to local disk realities and long replication windows.
- **Plugin architecture:** Acknowledges technology diversity rather than forcing one-size-fits-all safety rules.

Weaknesses / hidden risks (🧠):
- **Coordination complexity grows nonlinearly:** Many independent remediation loops mean more possible conflicts; centralized coordination becomes a critical dependency.
- **State model correctness is hard:** A unified global model (Grail) must be correct, fresh, and explainable; otherwise automation will “do the wrong thing fast.”
- **Workflow explosion risk:** If every reconciliation leads to workflows, a thundering herd of workflows can overload the platform unless deduplication and rate limits are strong.

Improvements to look for in the next post (💭):
- A formal “operation admission control” system (locks, budgets, health-aware gating)
- Explicit idempotency and deduplication for workflows started by loops
- Observability for cross-loop conflicts and budget consumption

## 10. Interview angle (Staff / Principal)

### How to present this design

Tell the story in three layers:
- **Problem:** heterogeneous stateful tech at huge scale, local disks, continuous moves, humans can’t run runbooks.
- **Core architecture:** declarative goal state + many remediation loops + workflows as the API + unified state (Grail) + host agents.
- **Hard part:** safe automation at scale needs centralized coordination with tech-specific disruption budgets.

### Follow-up questions (with model answers)

1) **Why are workflows the API instead of direct state mutations?**
<details><summary>Answer</summary>
Workflows provide durable multi-step execution (retries/timeouts), an audit trail, and a built-in “wait for convergence” phase. That makes it easier to understand failures and to prevent duplicate/conflicting operations when convergence is slow.
</details>

2) **Why doesn’t Kubernetes StatefulSet identity solve Uber’s problem?**
<details><summary>Answer</summary>
Because local disks tie data to a host. If you delete first, you run under-provisioned until a new pod replicates data elsewhere, and the blog reports the median gap is ~1 hour. Odin’s replace is make-before-break, avoiding long capacity/availability gaps.
</details>

3) **What is the blast-radius control mechanism in Odin’s host design?**
<details><summary>Answer</summary>
The worker is tech-specific and can be deployed per workload, so a bad change impacts the smallest unit. Also, goal state is persisted locally before changes, letting workloads survive global control-plane degradation.
</details>

4) **What’s the primary coordination risk with many remediation loops?**
<details><summary>Answer</summary>
Different loops can each perform “safe” operations in isolation, but overlapping disruptions across different operation types can violate quorum/disruption budgets and cause outages. Therefore, coordination must be global and health-aware.
</details>

5) **How does co-location change scheduling for stateful workloads?**
<details><summary>Answer</summary>
It becomes multi-dimensional (CPU, memory, and disk) and must keep utilization high without causing hotspots or running out of headroom for repairs. With local disks, disk can be the bottleneck and constrains placement flexibility.
</details>

Common mistakes candidates make:
- Treating stateful orchestration as “just like stateless pods.”
- Ignoring local disk constraints and replication time.
- Proposing loop-local locks without addressing cross-loop conflicts.

## 11. Key insights & reusable patterns

- **Declarative + reconciliation scales operations**: add controllers/loops instead of hand-written runbooks.
- **Persist intent before action**: host-local persisted goal state enables degraded-mode survival.
- **Make-before-break for stateful moves**: especially when data movement is slow.
- **Plugins for heterogeneous correctness**: safety rules depend on technology semantics.
- **Central admission control for safe automation**: loops can be independent only if disruption budgets are enforced centrally.

## 12. Common misconceptions

- **“Self-healing means no incidents.”** Self-healing reduces toil but can also amplify mistakes if state is wrong or coordination is missing.
- **“High utilization is always good.”** At 95% allocation on a bottleneck resource, you must protect headroom for failures and maintenance.
- **“A single loop’s concurrency control is enough.”** It prevents same-type overlap but not conflicts across different types of operations.

## 13. Revision cheat sheet

- **Goal vs actual:** goal is desired intent, actual is observed reality.
- **Remediation loop:** reads goal+actual, computes diff, starts workflow.
- **Workflow:** updates goal and waits for convergence with context.
- **Grail:** unified global state view for loops and operators.
- **Host agents:** `odin-agent` (generic resources) + `worker` (tech-specific supervisor).
- **Replace:** make-before-break migration for local-disk state + stable identity.
- **Coordination:** tech-specific disruption budgets + global concurrency and rate limits.

## 14. Self-test questions

1) Why does local disk storage push you toward make-before-break migration?
<details><summary>Answer</summary>
Because data is tied to the host. If you shut down first, you lose capacity until replication finishes. The blog reports a median ~1 hour delay, which increases risk and reduces throughput.
</details>

2) What makes workflows valuable beyond “just executing steps”?
<details><summary>Answer</summary>
They include the convergence wait, preserve intent context, and provide a durable audit trail so you can see which step did not converge and why the operation was triggered.
</details>

3) Why is a unified global state system like Grail important for many remediation loops?
<details><summary>Answer</summary>
It provides a consistent data model across technologies and regions, enabling loops to make decisions without bespoke integrations. It also supports fleet-wide queries necessary for global operations.
</details>

4) Give an example of a cross-loop conflict.
<details><summary>Answer</summary>
An upgrade loop disrupts one node while a placement optimization loop moves another node in the same 3-node cluster. Two disruptions can drop quorum and cause write unavailability.
</details>

5) What is the purpose of the two-agent model on the host?
<details><summary>Answer</summary>
Split generic host concerns (resource allocation, cgroups/volumes) from technology-specific concerns (roles, replication, health semantics). It also reduces blast radius by allowing per-workload worker rollouts.
</details>

6) What does “technology-agnostic cluster model + plugins” buy you?
<details><summary>Answer</summary>
A shared operational interface (add/remove/upgrade) while still letting each technology define what “safe” and “healthy” mean, which varies widely across systems.
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Title + date | Odin: Uber’s Stateful Platform, July 18, 2024 | Header (`> **Source**`) + 📰 intro |
| Introduction: mixed storage tech | Uber uses Kafka/Cassandra/MySQL + internal | 📰 intro; Keywords table |
| 2014 scaling + runbooks | Manual runbooks caused toil | 📰 intro; §2 |
| Odin scope | Host lifecycle, scheduling, monitoring, UI, autoscaling, automation | 📰 intro; §3 diagram; Keywords |
| Colocation + containerization | Co-location for cost, fully containerized stateful workloads | 📰 intro; §6; §7 |
| Series note | First post, next post about scaling throughput/workflows | Access notes; 📰; §9 improvements |
| Scale numbers | 100k+ hosts, 300k workloads, 3.8M containers, exbibytes, millions of cores | 📰 scale; §6 math |
| 23 technologies list | MySQL, Cassandra, HDFS, Presto, Kafka, plus Yarn/Buildkite | 📰 scale; Keywords |
| Local disks + scheduler constraints | Optimize CPU/mem/disk, >95% allocation, 100+ DBs/host | 📰 scale; §6; §7 |
| Cloud-agnostic | Runs on OCI, GCP, on-prem | 📰 scale; Keywords |
| Declarative intent-based | Goal state drives convergence | 📰 self-healing; §1 prereqs |
| Remediation loops | Inspect goal, read actual, diff, run workflows | 📰 + §5 remediation loop diagram |
| Modularity | Loops as independent microservices | 📰; §7 microservice discussion |
| Grail | Unified global model with tech-specific internal state | 📰; §5 Grail deep dive |
| Control plane focus | High-level scheduling and topology | 📰; §3 diagram; §5 global vs host-local |
| API is workflows | Humans and loops start workflows | 📰; §4 sequence; §5 workflows |
| Workflow value | Update goal then monitor convergence, avoid repeated workflows | 📰; §5 workflows |
| Generic cluster model + plugins | Tech-agnostic ops, tech-specific plugins | 📰; §5 plugins section |
| Two host agents | `odin-agent` + `worker` like kubelet | 📰; §5 two-agent section |
| odin-agent responsibilities | Resource allocation, cgroups/volumes, bootstrapping | 📰; §5 two-agent table |
| worker responsibilities | Enforce goal state, start/stop, collect health | 📰; §5 two-agent section |
| MySQL worker example | Maintain master/replica roles and report state | 📰; Keywords; §5 |
| Robustness rule | Persist goal state to disk before changes | 📰; §5 split design |
| Per-workload blast radius | Worker changes per workload; in-place container upgrades | 📰; §10 Q3 |
| 60% reschedules | Up to 60% workloads rescheduled per month | 📰 identity; §6 math |
| StatefulSet mismatch | Delete/create causes under-provisioning | 📰 identity; §5 StatefulSet section |
| Median 1 hour delay | Replication readiness delay is non-negligible | 📰 identity; §6; §14 Q1 |
| Replace operation | Make-before-break, propagate goal state, mutual awareness | 📰 replace; §4 running example; §5 replace section |
| Failed host exception | Sometimes delete old while creating new | 📰 replace; §8 failure table |
| Efficiency benefit | Temporary vs permanent overprovisioning | 📰 replace; §6; §7 |
| Growing pains | Human-centered model doesn’t scale to fleet-wide ops | 📰 growing pains; §2 |
| Fleet-wide ops list | Resiliency placement, bin-packing, upgrades, DC bring up/down | 📰; Keywords; §8 |
| Coordination example | Upgrade + move can drop quorum and harm writes | 📰 coordination; §5 conflict diagram |
| Loop-local concurrency control fails | Doesn’t prevent cross-loop conflicts | 📰; §5 concurrency section |
| Tech variability | Different safe-operation tolerances | 📰; §5 plugins; §7 tables |
| Need centralized coordination | Health-aware budgets + global rate limits | 📰; §5 coordination requirement; §8 |
| Summary + next post preview | Centralized coordination improves fleet operations | 📰 summary; Access notes |
| Acknowledgments + cover photo | Many contributors; cover photo generated with ChatGPT Enterprise, edited in Pixlr | 📰 end |
| Part 2: Title + date | The Accounter, Nov 21, 2024 | 📰 Part 2; Header (`> **Source**`) |
| Part 2: Intro + problem statement | Uncoordinated operations can compromise quorum clusters | 📰 Part 2 intro; §5 coordination/Accounter deep dive |
| Part 2: Figure 1 | Conflicting operations cause availability loss | 📰 Part 2 intro; §5 (existing conflict diagram) |
| Part 2: Operations definition | Cadence workflows are operations, seconds to hours | 📰 Part 2; Keywords |
| Part 2: Requirements list | Independent loops, tech-specific policies, platform-wide limits | 📰 Part 2; §5 Accounter overview |
| Part 2: Accounter concept | Advanced disruption budget / fuzzy semaphore | 📰 Part 2; §5 Accounter overview |
| Part 2: Claim concept | Operations must take a claim before proceeding | 📰 Part 2; §5 Claims subsection |
| Part 2: Inputs | Health from Grail + ongoing ops from etcd | 📰 Part 2; §5 Accounter overview |
| Part 2: Cluster Health section | Workload anatomy (worker, DB, sidecars), cluster-level signals ingested into Grail | 📰 Part 2 cluster health; Keywords |
| Part 2: Figure 2 | Overview of cluster health collection | 📰 Part 2 cluster health; §5 policies table |
| Part 2: Ongoing Operations section | Operation objects + groups, group categories, time-based rate limits | 📰 Part 2 ongoing ops; §5 Operations+groups diagram |
| Part 2: Figure 3 | Operation object linked to multiple groups | §5 Operations+groups diagram; Keywords |
| Part 2: Safety Policies section | Health policy + limit policy, helper methods | 📰 Part 2 safety policies; §5 policies table |
| Part 2: Health vs limit guarantees | Health is point-in-time, limit is transactional | 📰 Part 2 safety policies; §5 policies table |
| Part 2: Architecture section | etcd KV store, claim granting process steps (1)-(8) | 📰 Part 2 architecture; §5 etcd transactions sequence |
| Part 2: Figure 4 | Accounter architecture and claim granting process | 📰 Part 2 architecture; §5 Accounter overview |
| Part 2: Optimistic locking + txn builder | Conditional commits, STM-like library optimized for throughput | 📰 Part 2 architecture; §5 etcd transactions |
| Part 2: Retries + backoff | Retry a few times on conflicts, backoff on rate limits | 📰 Part 2 architecture; Keywords |
| Part 2: Caching | In-memory snapshot rejects without etcd | 📰 Part 2 architecture; §5 cache subsection |
| Part 2: 3,000–4,000 claim attempts/sec | Scaling requirement driven by auditing | 📰 Part 2 architecture; §5 cache math; §6 Accounter throughput |
| Part 2: Claim Life Cycle | Hierarchical ops, passed-down claims reentrant, stale claim cleanup | 📰 Part 2 claim lifecycle; §5 lifecycle diagram |
| Part 2: Auditing | Evaluate claimability continuously, publish to Grail, pre-filter loops | 📰 Part 2 auditing; §5 auditing pipeline |
| Part 2: Alternative Approaches | Locks vs PDBs vs Accounter flexibility | 📰 Part 2 alternatives; §7 alternatives |
| Part 2: Scale numbers | >300k eval/hr, >7M dry-run/hr, >2k active ops, >700k groups | 📰 Part 2 scale; §6 Accounter throughput |
| Part 2: Results | Improved efficiency, separation of concerns | 📰 Part 2 results; §11 patterns |
| Part 2: Encryption-at-rest example | Migrated 2.1M vCores + 1.6 EiB, now “no-op” | 📰 Part 2 results; Keywords |
| Part 2: Figure 5 | Timeline of encryption-at-rest transition | 📰 Part 2 results; (mentioned under results) |
| Part 2: Future Work | Prioritization and circuit breakers | 📰 Part 2 future work; §9 improvements |

## References

- Uber Engineering Blog: [Odin: Uber’s Stateful Platform](https://www.uber.com/en-IN/blog/odin-stateful-platform/)
- Kubernetes documentation (background): [StatefulSets](https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/)
- Cadence (background): [Cadence Workflow](https://cadenceworkflow.io/)
