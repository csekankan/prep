# MySQL at Uber (Control Plane + MGR HA) — Explained

> **Source:** [MySQL At Uber](https://www.uber.com/in/en/blog/mysql-at-uber/) · Uber · Jan 30, 2025; [Improving MySQL® Cluster Uptime (Part 1)](https://www.uber.com/us/en/blog/improving-mysql-cluster-uptime-part1/) · Uber · Dec 2, 2025; [Improving MySQL® Cluster Uptime (Part 2)](https://www.uber.com/us/en/blog/improving-mysql-cluster-uptime-part2/) · Uber · Dec 4, 2025
> **Concept:** 05-databases-storage-and-caching
> **Related sources used:** none
> **Access notes:** Sources were provided as local full-text caches (first line contains the URL). The HA follow-ups are published as their own two-part series (Part 1 + Part 2) and are treated here as the “high availability” continuation of the “MySQL At Uber” series. Images weren’t captured in the caches, so diagrams are recreated from text.
> **Reading time:** ~90 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

### 📰 Post 1 — “MySQL At Uber” (Jan 2025): the fleet and the control plane

📄 From the source: Uber runs a very large MySQL fleet: **2,300+ independent clusters** (Jan 2025 post) that sit behind many critical product flows. Managing this at scale requires a “database-as-a-service” style **control plane** that can provision clusters, replace nodes, perform failovers, run schema changes, and keep the platform secure and observable — ideally with **zero downtime and no data loss**.

📄 From the source: Over “the last couple of years” Uber pushed MySQL fleet availability from **99.9% to 99.99%** via optimizations and a re-architecture of the control plane. This post is explicitly described as **the first** in a multi-part series; later posts will cover how Uber operates MySQL for high availability and throughput (the two MGR posts below are that HA continuation, but published as their own two-part mini-series).

📄 From the source: Uber splits the system into two big flows:
- **Data flow**: application services connect to their MySQL cluster.
- **Control flow**: automation manages the lifecycle of clusters and nodes.

📄 From the source: In the data flow, Uber runs stateless services on **Kubernetes**. Services talk to “their” MySQL cluster through a **standard client** using **JDBC**. Each MySQL server has a **reverse proxy** that holds role-based routing mappings (primary / replica / batch), so the client can connect to the right role for the query.

📄 From the source: The overall platform is described in planes/components (Figure 1 in the post):
- **Control plane**
- **Data plane**
- **Discovery plane**
- **Observability**
- **Change data capture (CDC) + data warehouse ingestion**
- **Backup/restore**

📄 From the source: The **control plane** is “state-based”. At the center is a **technology manager** that orchestrates other components. A key job is publishing the cluster’s **goal state** (desired state) to **Odin**, Uber’s in-house technology-agnostic management platform for stateful technologies (and placement). The goal state includes resource profiles, node counts, roles, sidecar containers, and MySQL server settings (like binlog format and SQL mode). The control plane continually ensures the real cluster converges to the desired state.

📄 From the source: The second key job of the manager is running **workflows**: long-running, fault-tolerant processes powered by **Cadence**. Examples include: adding nodes, performing primary failover, applying MySQL variables, changing a replica’s replication master, etc. The manager also signals Odin’s placement engine to keep node placement balanced across geographies for resilience against hardware failures and data center outages.

📄 From the source: Before the redesign, the MySQL control plane was tightly coupled to underlying infrastructure placement processes. As the fleet grew, infra placement operations got blocked by MySQL failures, and Uber’s MySQL team spent significant time debugging. This coupling impacted operational reliability of **60+ workflows** (including failover and node replacement). Also, MySQL cluster state was stored in a **Git-based config storage** system, which wasn’t optimized for this use case — contributing to reliability and scalability issues.

📄 From the source: The redesign introduced a new component: a **controller**. The controller acts as an external observer for all clusters, collecting signals from databases and other control plane components. It has a rule evaluator to take action when rules are violated. One key role: monitor primary health and automatically trigger failover if the primary has issues. It also helps keep clusters balanced when they’re part of a **consensus group** (group replication setup).

📄 From the source: Uber models almost all critical interactions as workflows (Figure 2 is a “typical workflow”; its caption calls it a “Graceful primary failover workflow”). The post then outlines several critical flows:

📄 From the source (Primary Failover): Uber typically uses a **single-primary / multiple-replica** topology. Writes go to the primary; replicas receive changes via standard MySQL binlog replication.
- **Graceful failover**: used for planned maintenance when the primary is reachable and healthy. Steps: set primary read-only, shut down traffic on old primary, pick a new primary candidate (prefer same DC; consider replication lag and pick most advanced binlog position), wait for transactions to apply on candidate, then enable writes on new primary. (The post notes a group replication deployment step exists but is out of scope there.)
- **Emergency failover**: used when primary isn’t available (zone failure, network isolation). Similar steps, except it can’t rely on the current primary to replicate all data to the new primary because the primary is assumed unreachable.

📄 From the source: Uber states it guarantees **99.99% availability** to downstream services, and primary failover is a critical mitigation process for meeting that SLA.

📄 From the source (Node Replacement): Node replacement means moving a MySQL node (and data) to a different host without affecting database users. Uber’s infra spans multiple cloud providers and on-prem data centers with “hundreds of thousands of machines”, so replacement is a constant maintenance activity. Uber calls out nuances:
- hardware profile parity (CPU, disk, memory, ports)
- co-location / same fault tolerance level to preserve latency expectations
- handle replication topology dependencies (children pointing to the replaced node)
- if replacing the **primary**, do a graceful promotion first

📄 From the source: Replacement is implemented as two independent operations: **node addition** (placement + data provisioning) and **node deletion** (dependency-aware graceful removal). Node addition supports adding multiple nodes in parallel (useful for disaster recovery).

📄 From the source (Schema Changes): Schema changes are automated through a self-serve workflow. Uber uses:
- MySQL **instant alter** (when applicable)
- Percona **pt-online-schema-change** (`ptosc`) for online changes like datatype changes
The workflow can do a **dry-run** on an isolated replica first. Schema changes integrate with CI/CD: developers commit schema changes in a schema file with code; after review/merge, CI triggers the schema change workflow.

📄 From the source (Data Plane): A MySQL “node” is multiple containers on one host (Figure 4): a DB container running `mysqld` with **InnoDB** (or other engines like **Meta RocksDB**), plus sidecars: worker container (converge goal state, integrate with Odin), metrics container, health prober (emits primary health signals consumed by controller), and an ephemeral backup container that uploads backups to object storage.

📄 From the source (Discovery Plane): The routing/discovery plane abstracts hardware churn behind a static endpoint (VIP). It has a reverse proxy, a pooling service that updates proxy config, and a standard client. As part of the control plane re-architecture, Uber moved routing topology storage to a strongly consistent **etcd** store. The manager records topology changes (new node, failover), etcd watches propagate them to the pooling service, which adjusts proxy config to route writes to the current primary and load-balance reads across replicas with region affinity.

📄 From the source (Observability, CDC, Backup/restore): Uber collects metrics/logs, runs probers that simulate data flow, alerts on write unavailability/replication lag/high CPU/abnormal connections. CDC uses “Storagetapper” to read binlog events → stream to Kafka → ingest into Hive with schema/format handling. Backup/restore uses Percona XtraBackup with **4-hour RPO** and **RTO ranging from minutes to hours** depending on data size.

### 📰 Post 2 — “Improving MySQL Cluster Uptime (Part 1)” (Dec 2025): move failover into the database using MGR + Paxos

📄 From the source: Uber engineers rely on MySQL for relational, ACID, SQL use cases. This post cites **2,600+ MySQL clusters** (Dec 2025) and describes the default Uber topology: single primary with multiple replicas, **asynchronous replication** by default (replicas poll binlogs), reads served from replicas round-robin with region affinity, replicas count depends on read volume.

📄 From the source: The motivation is downtime from slow or unreliable primary failure detection + mitigation. In 2020–2023, Uber’s systems “failed to detect and mitigate numerous incidents” reported in a Slack support channel within the promised timeframe, leading to minutes of unnecessary downtime and lost revenue.

📄 From the source: Old mitigation used external systems:
- **HC (Health Controller)** and
- **MEPA (MySQL Emergency Promotion Automation)**
to detect issues and promote a new primary (Figure 2 in the post). Limitations called out:
- **High downtime**: mean time to detect/resolve was too long; SLA “around **120 seconds** (2 minutes)”.
- **Reliance on external systems**: a chain of components; if any fail, failover can be delayed or not happen.
- **Lack of reliability/self-sufficiency**: required operational oversight; missed mitigations within promised timeframe.

📄 From the source: The new design adopts **MySQL Group Replication (MGR)**: a MySQL plugin that lets a group of servers behave as one fault-tolerant system. It uses a consensus protocol called **Paxos** to keep members consistent. That enables the cluster to “make its own decisions”: on primary failure, remaining members can quickly elect a new primary without external systems.

📄 From the source: Uber’s new architecture uses a **three-node consensus group** inside each cluster (Figure 3) where:
- one node is primary (accepts writes),
- two nodes are “secondaries” (don’t accept direct writes but participate in consensus),
- N read replicas replicate from **any secondary** for horizontal read scaling.
This design improves availability by failing over writes quickly to a secondary in the consensus group.

📄 From the source: Benefits Uber highlights:
- **Faster failover** via automatic election inside the group.
- **No errant GTIDs post-primary failure** because replicas do not read directly from the primary; uncommitted transactions on a crashed primary don’t “leak” outside the group.
- **In-built flow control** in MGR to prevent the primary from overwhelming secondaries; it monitors incoming transaction queues on secondaries and signals primary to pause/slow if queues grow.
- Increased availability and scalable reads.

📄 From the source: MGR uses a Paxos-based protocol (Single-Decree Paxos / Multi-Paxos variant). MGR has two prominent modes:
- **single-primary** (simpler; no conflict potential because only one writer), and
- **multi-primary** (more complex; conflicts; limitations such as around cascading operations with foreign keys).
Uber chose **single-primary**, also the default MGR setup.

📄 From the source (Benchmarks): Uber uses **YCSB** to compare async, semi-sync, and HA (MGR consensus) under insert-only, update-only, read-only, and mixed workloads. They report latency overheads:
- Inserts: median latency async 1.938 ms; semi-sync 2.384 ms; HA 2.436 ms. P95: 3.831 / 5.503 / 4.159 ms. P99: 10.983 / 13.631 / 13.999 ms.
- Updates: median 1.432 / 1.625 / 1.771 ms. P95: 2.065 / 2.693 / 2.359 ms. P99: 6.131 / 7.899 / 8.791 ms.
- Reads: median 0.821 / 0.82 / 0.85 ms. P95: 1.01 / 1.02 / 1.04 ms. P99: 1.34 / 1.35 / 1.37 ms.
The post also states “about a **500 nanosecond** increase” for the new HA setup’s insert latency; the table’s median difference (2.436 − 1.938 ms) is **~0.498 ms = 498 μs**, so treat the narrative “nanosecond” as a likely unit typo.

📄 From the source: Primary promotion (emergency) is much faster with MGR:
- MGR elects a primary in **≤ 5 seconds**
- routing plane updates primary in **≤ 5 seconds**
- total write unavailability **≤ 10 seconds**

### 📰 Post 3 — “Improving MySQL Cluster Uptime (Part 2)” (Dec 2025): make MGR viable at scale with workflows, timeouts, and strict consistency

📄 From the source: This post is the second blog in a two-part series on adopting MGR. It focuses on making MGR scalable and operationally safe: automation workflows, node handling, failover behavior, and consistency guarantees.

📄 From the source: Uber built a control plane to orchestrate MGR operations:

📄 From the source (Onboarding): Onboarding an existing cluster into HA consensus is a multi-step “one-click” workflow aligned with the standard MGR setup guide:
1. Choose a single healthy node as the **bootstrap node**.
2. Add two more nodes; they sync from the bootstrap node and reach ONLINE.
3. Once all three are ONLINE, disable the original replication and make the new setup the source of truth.
The three-node group runs in single-primary mode with configs:
- `group_replication_paxos_single_leader = ON` (single-primary)
- `group_replication_member_expel_timeout = 0` (how soon suspected member is kicked out)
- `group_replication_unreachable_majority_timeout = 1 second` (minority partition leaves after 1s to prevent split brain)

📄 From the source (Offboarding): Offboarding reverses onboarding:
1. Remove nodes from the group one by one, starting with secondaries.
2. Reconfigure them back to standard async replication.

📄 From the source (Rebalancing): Uber implemented a “Rebalance HA Cluster” workflow (Figure 2) that continuously ensures the consensus group is steady and replica topology is correct:
1. Analyze current consensus ONLINE membership count.
2. Determine state:
   - steady: exactly 3 ONLINE → do nothing
   - excess: more than 3 ONLINE → offboard a secondary
   - insufficient: fewer than 3 ONLINE → onboard a suitable candidate
3. Correct replica topology:
   - only secondaries replicate directly from the primary inside the consensus group
   - read replicas are balanced across the two secondaries
4. Trigger conditions are repeatedly evaluated in a “Technology Controller loop”.

📄 From the source: Uber added special handling for lifecycle operations involving consensus nodes:
- **Deletion of a consensus node**: introduce an offboard-from-consensus step before deletion; repoint downstream replicas to the consensus primary; stop consensus on the node (turn it into a replica), then delete like a standard replica.
- **Graceful replacement** (add then delete): new node initially comes up as a normal read replica (post-add hook change). When old node is deleted, consensus group temporarily drops to two ONLINE nodes, triggering rebalance to onboard a new participant and return to three ONLINE nodes.
- **Ungraceful replacement** (delete then add): deletion again drops to two nodes; rebalance onboards a replacement consensus participant; post-add hook ensures new node starts as a normal read replica.

📄 From the source: MGR handles leader election. Nodes exchange heartbeats, detect missing heartbeats, and run an election protocol with phases:
- prepare (promise)
- voting
- leader announcement

📄 From the source (Consistency during failover): In a single-primary group, after a secondary is promoted, you can either:
- allow access immediately (fastest, but sacrifices strict external consistency for reads on primary), or
- block access until backlog is applied (slower, but preserves strict external consistency).
This is controlled by `group_replication_consistency` (default EVENTUAL). Uber sets it to `BEFORE_ON_PRIMARY_FAILOVER`, which blocks new operations on the primary until backlog applies, to achieve strict external consistency on the primary. Flow control reduces the chance of extended availability loss if tuned.

📄 From the source (Key learnings): MGR increases memory utilization because it buffers state/transactions in memory before apply. Uber monitors memory via `performance_schema` instruments `memory/group_replication`.

📄 From the source (Bootstrap safety): `SET GLOBAL group_replication_bootstrap_group = ON` is powerful but dangerous; using it incorrectly can create split brain. Uber’s workflow uses a two-step decision:
1. confirm it is truly the first node (not part of an existing group),
2. have the routing layer confirm this is the intended primary.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| MySQL fleet | Uber’s DBaaS-style managed MySQL clusters (2,300+ in Jan 2025; 2,600+ in Dec 2025). |
| Cluster | One logical MySQL deployment unit (a primary plus replicas, plus routing + automation). |
| Primary / leader | The single node serving writes in Uber’s single-primary setups. |
| Replica | A read-only follower that receives changes from another node; used for read scaling. |
| Binlog | MySQL’s binary log, the change stream that replicas read/apply (also used for CDC). |
| Replication lag | How far behind a replica is relative to its source (critical for safe promotions). |
| Goal state (desired state) | A declarative spec for a cluster/node (resources, roles, configs, sidecars) that the control plane tries to converge to. |
| Convergence / reconciliation | Control-plane loop that makes actual state match goal state (Kubernetes-style). |
| Control plane | Uber services/stores that orchestrate cluster lifecycle and workflows. |
| Data plane | The per-node runtime: `mysqld` plus sidecars (worker, metrics, health prober, backup). |
| Discovery plane | VIP + reverse proxy + pooling service + topology store; hides infra churn from clients. |
| VIP (virtual IP) | Stable endpoint clients connect to; proxy routes to the current primary/replicas. |
| Reverse proxy | Routing hop near MySQL nodes that routes by role (primary/replica/batch). |
| Pooling service | Component that updates proxy configuration as topology changes (failover, replacement). |
| Topology store | Source of truth for “who is primary/replica” used to drive routing updates. |
| etcd | Strongly consistent key-value store used for Uber’s routing topology (watch-based propagation). |
| Watch | Subscription mechanism: pooling service gets topology changes as a stream from etcd. |
| Odin | Uber’s in-house stateful tech management + placement platform; receives goal state. |
| Technology manager | Control-plane component that publishes goal state and runs workflows. |
| Workflow | Durable, long-running automation that does multi-step ops (failover, replace node, schema change). |
| Cadence | Workflow engine Uber uses to make workflows fault-tolerant and durable. |
| Controller | External observer that collects signals, evaluates rules, triggers mitigations (like failover). |
| Health prober | Sidecar that emits primary health signals (consumed by controller). |
| Graceful failover | Planned promotion where old primary is reachable, so you can drain + ensure catch-up. |
| Emergency failover | Unplanned promotion when the old primary is unreachable (zone/network failure). |
| Node replacement | Maintenance workflow: add new node (placement + data provisioning) then delete old node. |
| Instant alter | MySQL schema change method that can apply certain changes without table rebuild/locking. |
| pt-online-schema-change (ptosc) | Percona tool for online schema changes by copying + trigger-based change capture. |
| CDC (change data capture) | Streaming database changes (binlog) into an event stream + warehouse ingestion. |
| Storagetapper | Uber’s CDC system reading binlogs and streaming to Kafka, then Hive ingestion. |
| Kafka | Event stream used as a CDC transport layer in Uber’s described pipeline. |
| Hive | Data warehouse/storage layer described as CDC sink in the Jan 2025 post. |
| XtraBackup | Percona backup tool used for physical MySQL backups (RPO 4 hours per the post). |
| RPO / RTO | Recovery point/time objectives (4-hour RPO; RTO minutes→hours depending on size). |
| MGR (MySQL Group Replication) | MySQL plugin implementing group membership + consensus-based replication. |
| Consensus group | Uber’s three-node HA core inside a cluster (primary + two secondaries). |
| Paxos | Consensus algorithm family used by MGR to agree on a single ordered history of writes. |
| Multi-Paxos | Optimization of Paxos for a stream of decisions (transactions), not one-off decisions. |
| Single-primary mode | MGR setup where exactly one node proposes writes at a time (Uber’s choice). |
| Multi-primary mode | MGR setup where multiple nodes can accept writes, requiring conflict handling. |
| Errant GTID | A transaction ID that exists on some nodes but not others, complicating failover/rejoin. |
| Flow control (MGR) | Backpressure that slows the primary when secondaries’ apply queues grow. |
| YCSB | Benchmark tool used by Uber to measure latency under insert/update/read/mixed workloads. |
| P95 / P99 | Tail latency percentiles reported in the benchmark tables. |
| `group_replication_member_expel_timeout` | MGR knob controlling how quickly a suspected member is expelled. |
| `group_replication_unreachable_majority_timeout` | MGR knob to make minority partitions leave after a timeout to avoid split brain. |
| `group_replication_consistency` | Consistency knob; Uber sets `BEFORE_ON_PRIMARY_FAILOVER` for strict external consistency on primary. |
| `group_replication_bootstrap_group` | Bootstrap knob; dangerous if used incorrectly (can create split brain). |
| `performance_schema` memory instruments | MySQL internal instrumentation used to observe MGR memory usage (`memory/group_replication`). |
| HC / MEPA | Uber’s older external failure-detection/mitigation systems (Health Controller, Emergency Promotion Automation). |

## TL;DR (5 bullets max)

- **📄 Fleet reality:** Uber runs **2,300+ (Jan 2025) to 2,600+ (Dec 2025)** MySQL clusters; scaling ops requires a **workflow-driven, state-based control plane** plus a **fast, consistent routing/discovery plane**.
- **📄 Control plane pattern:** publish **goal state** to Odin and use **Cadence workflows** for durable ops; add a separate **controller** to observe health and trigger mitigations.
- **📄 Routing correctness:** store primary/replica topology in **strongly consistent etcd** and push changes via watches to update reverse-proxy routing behind a stable VIP.
- **📄 HA shift:** replace external “detect then promote” systems (HC/MEPA, ~**120s** SLA) with **MGR**: a 3-node **Paxos** consensus group in **single-primary** mode that elects within **≤5s**, keeping total write unavailability **≤10s**.
- **📄 Making it operable:** productionize MGR with onboarding/offboarding/rebalance workflows, strict failover consistency (`BEFORE_ON_PRIMARY_FAILOVER`), and partition-safety knobs (unreachable-majority timeout, bootstrap safeguards).

## 1. Prerequisites — concepts you need first

### 1.1 Goal state + reconciliation (control plane as a state machine)

**What it is:** A way to manage systems by declaring *what you want* (goal state) and running a loop that continuously makes reality match it (reconciliation).

**Why it matters here:** Uber’s “technology manager” publishes a cluster’s desired configuration (node count, roles, sidecars, MySQL settings). The worker sidecars converge nodes to match, and workflows safely change that desired state over time.

**How it works (tiny example):**
- 💭 Assumption / hypothetical: Goal state says “cluster X has 1 primary + 2 replicas, `binlog_format=ROW`”.
- Actual state: one replica is missing the metrics sidecar and has `binlog_format=MIXED`.
- Reconciler actions: start metrics container; apply config to set ROW; keep retrying until actual == goal.

### 1.2 Replication lag and “safe promotion” intuition

**What it is:** Replication lag is the distance between a replica’s applied changes and its source. A “promotion” moves write responsibility to a new node.

**Why it matters here:** Uber’s graceful failover explicitly prefers the replica with “most advanced binlog position”; MGR’s safety relies on the consensus group members being caught up (or gating access until they are).

**How it works (tiny example):**
- 💭 Assumption / hypothetical: Primary has applied transactions 1..100.
- Replica A has applied 1..100 (lag 0).
- Replica B has applied 1..98 (lag 2).
If you promote B, transactions 99..100 can disappear from the new primary’s history. So promotion logic must wait for catch-up or choose A.

### 1.3 Quorum and why “3 nodes” is the magic number

**What it is:** In a quorum system, decisions require a majority of members. With \(N=3\), the majority is 2.

**Why it matters here:** Uber’s HA design uses a 3-node consensus group. This tolerates one failure while still allowing a majority to elect a leader and make progress.

**How it works (tiny example):**
- Members: {A, B, C}
- If A fails, {B, C} is still 2/3 → majority → can elect a leader.
- If the network splits 1 vs 2, the group of 2 can continue; the singleton must not keep serving writes (split-brain risk).

### 1.4 Split brain (and why timeouts matter)

**What it is:** Split brain happens when two sides of a partition both believe they’re primary and accept writes, creating divergent histories.

**Why it matters here:** Uber explicitly configures MGR with `group_replication_unreachable_majority_timeout=1s` so a minority partition leaves quickly, preventing it from forming a separate group and serving writes.

**How it works (tiny example):**
- 3-node group partitions: {A} can’t reach {B, C}.
- If A stays “active”, you could get two primaries: A and (B or C).
- With “unreachable-majority timeout”, A steps down/leaves after 1s because it can’t reach a majority.

### 1.5 Strongly consistent topology store + watches (routing is a correctness layer)

**What it is:** A single source of truth for “who is primary now”, updated atomically and streamed to proxies via watches.

**Why it matters here:** Uber’s discovery plane must flip traffic fast after failover. If different proxies disagree about the primary, clients see write errors or dual-writer windows.

**How it works (tiny example):**
- Manager writes `clusters/X/primary = hostR` to etcd.
- Pooling service gets the watch event immediately.
- Pooling updates reverse proxies to route writes to hostR (and drain old hostP).

## 2. The problem

📄 From the source: Uber’s MySQL fleet is huge (2,300+ to 2,600+ clusters), and **availability** is a product requirement: Uber talks about **99.99% availability** and explicitly calls out “zero downtime and no data loss” as a control-plane challenge.

### 2.1 Requirements (functional + non-functional)

- **Functional requirements**
  - 📄 Provision, maintain, and decommission clusters and nodes.
  - 📄 Run failovers (planned + emergency).
  - 📄 Replace nodes transparently to clients.
  - 📄 Run schema changes safely at scale (self-serve + CI/CD integrated).
  - 📄 Provide discovery/routing so services can always reach the right primary/replica.
  - 📄 Provide observability, CDC, and backup/restore.

- **Non-functional requirements**
  - 📄 High availability targets: improve from **99.9% → 99.99%**; write downtime SLAs as low as **≤10s** with MGR.
  - 📄 Scale: thousands of clusters, 60+ workflow types, multi-cloud + on-prem.
  - 📄 Safety: avoid split brain and “errant GTIDs” issues; predictable consistency during failover.

### 2.2 What broke in the previous design(s)

- **Control plane coupling and state storage**
  - 📄 Old control plane was tightly coupled to infra placement; MySQL failures blocked placement operations; debugging time was high.
  - 📄 Git-based config storage for cluster state wasn’t optimized for this operational workload.

- **HA mitigation being external and slow**
  - 📄 Old HA mitigation relied on external systems (HC, MEPA). The chain was fragile.
  - 📄 Failover mitigation SLAs were ~**120s** and were missed in real incidents (2020–2023), causing minutes of avoidable downtime.

## 3. The solution at a glance

📄 From the source: Uber’s solution is “control plane + discovery plane + data plane” for operating fleets, and (for HA) a move from external mitigation to **in-database consensus** with MGR.

```mermaid
flowchart LR
  subgraph K8s["Kubernetes (stateless services)"]
    App["Service (standard client, JDBC)"]
  end

  subgraph Disc["Discovery plane (stable endpoint + fast updates)"]
    VIP["VIP (one stable endpoint)"]
    Px["Reverse proxy (routes by role)"]
    Pool["Pooling service (pushes proxy config)"]
    Topo["Topology store (etcd, strongly consistent)"]
  end

  subgraph Cluster["One MySQL cluster (two variants)"]
    direction TB

    subgraph Async["Default: single primary + replicas (async)"]
      P0["Primary P0 (writes)"]
      R0a["Replica R0a (reads)"]
      R0b["Replica R0b (reads)"]
    end

    subgraph HA["HA: 3-node MGR consensus + read replicas"]
      direction TB
      subgraph MGR["Consensus group (MGR, single-primary)"]
        P1["Primary P1 (writes)"]
        S1["Secondary S1 (consensus)"]
        S2["Secondary S2 (consensus)"]
      end
      R1a["Read replica R1a (reads)"]
      R1b["Read replica R1b (reads)"]
    end
  end

  subgraph Ctrl["Control plane (goal state + workflows)"]
    Mgr["Technology manager (Cadence workflows, goal state publisher)"]
    Ctl["Controller (signals + rule evaluator)"]
    Odin["Odin (placement + stateful management)"]
  end

  App --> VIP --> Px
  Px -->|"writes"| P0
  Px -->|"reads"| R0a
  Px -->|"writes (HA clusters)"| P1
  Px -->|"reads (HA clusters)"| R1a

  Topo --> Pool --> Px
  Mgr --> Topo
  Mgr --> Odin
  Ctl --> Mgr
```

One-paragraph explanation: Uber makes MySQL operations reliable by (1) treating cluster config as a **goal state** and using durable **Cadence workflows** to safely change that state, (2) keeping client routing stable behind a **VIP + reverse proxy** whose config is driven by a strongly consistent **etcd topology store**, and (3) for the most critical write-availability problem, moving failover decisions “into the database” by running a **3-node MGR/Paxos consensus group** that can elect a new primary quickly.

## 4. How it works — step by step

### Running example: a payments cluster moves to HA and survives a primary failure

We’ll trace one cluster `payments-db`:
- It starts as the default topology: `P0` primary + read replicas.
- We onboard it into HA consensus: `P1` + `S1` + `S2` (MGR).
- Clients always talk to the same VIP; only proxy routing changes.

#### Step A — Onboarding a cluster into MGR consensus (one-click workflow)

📄 From the source (Part 2): Onboarding is automated:
1. Pick one healthy node as **bootstrap**.
2. Add two nodes; they sync and become ONLINE.
3. Turn off old replication and make the consensus group the source of truth.

Concrete trace (💭 Assumption / hypothetical):
1. Manager workflow selects node `n1` as bootstrap (after checks).
2. It configures `n1` to bootstrap the group (carefully; see split-brain safeguards later).
3. It adds `n2` and `n3`; they state-transfer and become ONLINE.
4. Manager updates topology in etcd: `payments-db/primary = n1`.
5. Pooling service watches etcd and pushes new proxy config.

#### Step B — Normal write path in HA mode

📄 From the source (Part 1): Only the consensus primary takes writes; secondaries participate in consensus; read replicas scale reads by replicating from secondaries.

Concrete trace (💭):
1. App sends `UPDATE balances SET ...` to VIP.
2. Reverse proxy routes write to current primary `P1`.
3. `P1` proposes the transaction; `S1` and `S2` participate so the group agrees on commit order.
4. Read replicas `R1a/R1b` replicate from secondaries.

#### Step C — Emergency primary failure and fast mitigation

📄 From the source (Part 2): nodes exchange heartbeats; missing heartbeats triggers election with prepare → voting → announcement phases.

📄 From the source (Part 1): Uber targets:
- election ≤ 5s
- routing update ≤ 5s
- total write unavailability ≤ 10s

Concrete trace (💭):
1. `P1` stops responding.
2. `S1` and `S2` detect missed heartbeats and run election.
3. One secondary becomes new primary (say `S1`).
4. The control/discovery plane updates routing (or observes MGR role change and updates topology) so VIP routes writes to `S1`.
5. Writes resume within the 10s budget.

### Sequence diagram: detect → elect → update routing

```mermaid
sequenceDiagram
  autonumber
  participant Px as Reverse proxy (VIP)
  participant App as Client
  participant P as MGR primary
  participant S as MGR secondary
  participant T as Topology store (etcd)
  participant Pool as Pooling service
  participant C as Controller
  participant M as Manager (workflow)

  App->>Px: Write request
  Px->>P: Route write to current primary
  Note over P,S: Heartbeats exchanged inside MGR group

  P--xS: Heartbeats stop
  S-->>S: Detect missed heartbeats
  S-->>S: Paxos election (prepare, vote, announce)
  Note over S: S becomes new primary

  C-->>M: Signal: primary role changed or primary unhealthy
  M->>T: Update topology mapping to new primary
  T-->>Pool: Watch event: topology changed
  Pool->>Px: Push new proxy config
  App->>Px: Retry write
  Px->>S: Route write to new primary
```

## 5. Deep dive — internals

### 5.1 Control plane components (manager, controller, Odin)

In simple terms: Uber runs a DBaaS control plane that declares desired cluster state and uses durable workflows to safely make it true.

📄 From the source (Post 1): The **technology manager** publishes goal state to **Odin** (placement + stateful orchestration) and runs Cadence workflows for long-running operations (failover, node replacement, schema changes).

📄 From the source (Post 1): The **controller** is an external observer that evaluates rules based on signals and triggers actions (like failover). It also helps keep consensus groups balanced.

```mermaid
flowchart TD
  Goal["Goal state (desired cluster config)"] -->|"published"| Odin["Odin (placement + orchestration)"]
  Odin --> Worker["Worker sidecar (converge actual -> goal)"]
  Signals["Signals (health, metrics, topology)"] --> Ctrl["Controller (rule evaluator)"]
  Ctrl -->|"triggers"| WF["Cadence workflow"]
  WF -->|"mutates"| Goal
```

### 5.2 Why Uber replaced Git config state with an operational store

In simple terms: a Git repo is great for code review, but it’s a poor “database” for fast, concurrent, state-machine updates.

📄 From the source (Post 1): Uber’s old system used Git-based config storage for cluster state and hit reliability/scalability limits.

🧠 Engineering knowledge: Control-plane state changes (failover, node add/remove) are frequent, concurrent, time-sensitive, and need watch/notify semantics. Git introduces merge conflicts, slow propagation, and awkward watch behavior. A strongly consistent KV store (or DB) is a better operational primitive.

Worked example (💭): why “merge-based state” hurts failovers

- Suppose two workflows run near-simultaneously:
  - Workflow A: promote `host-21` to primary
  - Workflow B: drain `host-17` for maintenance
- In Git-backed state, both workflows modify the same file/section (cluster topology). If they land as separate commits, you now need:
  - merge semantics (which commit “wins”?),
  - conflict resolution,
  - and a way to notify proxies immediately after merge.

An operational store + watches gives you simpler semantics:
- an atomic write (“set primary=host-21”),
- a linearized ordering of updates,
- and a streaming notification path to routing.

Quick comparison (🧠):

| Property | Git-backed config | Strongly consistent KV store (e.g., etcd) |
|---|---|---|
| Update model | commits + merges | atomic writes |
| Concurrency | merge conflicts are common | last-writer-wins / CAS options |
| Propagation | polling / webhooks | watches (stream) |
| Fit for “who is primary now?” | awkward | natural |

### 5.3 Discovery plane internals (VIP, proxies, pooling service, etcd watches)

In simple terms: the VIP never changes, but the proxies behind it do — and they reconfigure quickly when etcd says the primary changed.

📄 From the source (Post 1): Uber’s discovery plane has:
- reverse proxy (routes to DB hosts),
- pooling service (updates proxy configs on topology change),
- standard client (connect helpers, timeouts, metrics).

📄 From the source (Post 1): Topology changes are written by the manager to **etcd**, propagated via **watches**, and pushed to proxies. Proxies route writes to the primary, reads to replicas with region affinity, and can disable traffic to a node for debugging.

Worked example (💭): etcd keys might look like:

| Key | Value |
|---|---|
| `clusters/payments-db/primary` | `host-17` |
| `clusters/payments-db/replicas` | `host-21,host-22` |
| `clusters/payments-db/drain` | `host-17` |

When failover changes `primary` to `host-21`, pooling service pushes proxy config changes immediately.

### 5.4 Data plane internals (one MySQL node is many containers)

In simple terms: Uber packages MySQL as a small “pod-like” bundle of containers on one host, where each sidecar has a single job.

📄 From the source (Post 1, Figure 4): A node includes:
- DB container running `mysqld` (InnoDB, optionally Meta RocksDB),
- worker container (converges goal state; integrates with Odin),
- metrics container,
- health prober (emits primary-health signals),
- ephemeral backup container uploading to object store.

```mermaid
flowchart LR
  subgraph Host["One physical/virtual host"]
    DB["DB container\nmysqld (InnoDB)"]
    Worker["Worker sidecar\n(reconcile goal state)"]
    Metrics["Metrics sidecar\n(QPS, locks, connections)"]
    Prober["Health prober\n(primary health signals)"]
    Backup["Ephemeral backup\n(XtraBackup -> object store)"]
  end

  Worker --> DB
  Metrics --> DB
  Prober --> DB
```

### 5.5 Primary failover workflow (graceful vs emergency)

In simple terms: graceful failover is a carefully choreographed handoff; emergency failover is “promote quickly” when the old primary is unreachable.

📄 From the source (Post 1): Uber runs single-primary + multiple replicas, and distinguishes:
- **Graceful promotions** (planned maintenance; primary healthy) with steps: read-only → drain → pick candidate (same DC preferred; replication lag + most advanced binlog) → wait apply → enable writes.
- **Emergency failover** (primary unreachable) with similar flow but cannot depend on the old primary.

Worked micro-example (💭): selecting a candidate by “most advanced binlog position”

| Replica | Applied position (relative) | Candidate? |
|---|---:|---|
| R1 | 100 | best |
| R2 | 98 | risky (missing 2 txns) |
| R3 | 95 | very risky |

Graceful failover can wait until R2/R3 catch up; emergency may pick R1 immediately.

### 5.6 Node replacement workflow (add + delete, with topology dependencies)

In simple terms: replacement is “create a twin, sync it, then remove the old node,” while ensuring replicas keep replicating and clients keep routing correctly.

📄 From the source (Post 1): Uber breaks replacement into:
- node addition (placement + data provisioning; parallelizable),
- node deletion (graceful removal after dependency handling).
Nuances include hardware profile parity, co-location constraints, replication dependency rewiring, and triggering graceful promotion before replacing a primary.

```mermaid
sequenceDiagram
  autonumber
  participant M as Manager workflow
  participant Odin as Odin placement
  participant Old as Old node
  participant New as New node
  participant T as etcd topology
  participant Pool as Pooling service
  participant Px as Reverse proxy

  M->>Odin: Place new node with same profile/zone
  Odin-->>New: Provision host and start containers
  M->>New: Seed data from existing node (prefer primary)
  M->>T: Add New as replica in topology
  T-->>Pool: Watch event
  Pool->>Px: Update routing/read pools
  M->>T: Drain Old from reads/writes (if needed)
  M->>Old: Decommission after dependencies handled
```

### 5.7 Schema change automation (instant alter vs ptosc + dry-run + CI)

In simple terms: the control plane chooses the safest online schema mechanism for the change, tests it on a replica, then rolls it out via a workflow triggered from CI.

📄 From the source (Post 1): Uber’s schema change workflow:
- selects **instant alter** vs **ptosc** based on change type + data size,
- supports dry-run on an isolated replica,
- integrates with CI/CD so schema changes are reviewed as code and automatically applied after merge.

Worked example (💭): picking a schema-change strategy

| Change | Typical risk | Likely strategy |
|---|---|---|
| Add a nullable column | often metadata-only | instant alter |
| Add an index to a big table | may need rebuild | ptosc (online) |
| Change column type | may rewrite rows | ptosc (online) |

One possible workflow sketch (🧠, consistent with the post’s description):

```mermaid
flowchart TD
  PR["Dev submits schema change PR"] --> Review["Code review + merge"]
  Review --> CI["CI triggers schema workflow"]
  CI --> Decide["Decide: instant alter vs ptosc"]
  Decide --> Dry["Dry-run on isolated replica"]
  Dry --> Gate{"Dry-run OK?"}
  Gate -->|No| Stop["Abort + report"]
  Gate -->|Yes| Roll["Roll out via workflow"]
  Roll --> Verify["Verify health + lag"]
```

### 5.8 HA architecture with MGR: why it reduces downtime

In simple terms: with MGR, the “core” 3 nodes can elect a new writer themselves, so failover is faster and less dependent on a fragile chain of external systems.

📄 From the source (Part 1): Old system was external (HC/MEPA) and had ~120s mitigation SLA; new system makes the cluster self-sufficient using MGR + Paxos.

📄 From the source (Part 1): The architecture is:
- 3-node consensus group (primary + 2 secondaries)
- N read replicas replicating from secondaries

Why “replicate read replicas from secondaries” matters (📄): it avoids errant GTIDs leaking outside the consensus group after a primary crash.

Recreated topology diagram (📄 from the post’s Figure 3, redrawn from text):

```mermaid
flowchart LR
  subgraph MGR["MGR consensus group (3 nodes, single-primary)"]
    P["Primary (writes)"]
    S1["Secondary 1 (consensus)"]
    S2["Secondary 2 (consensus)"]
  end

  P <--> S1
  P <--> S2
  S1 <--> S2

  RR1["Read replica A (reads)"] -->|"replicate"| S1
  RR2["Read replica B (reads)"] -->|"replicate"| S1
  RR3["Read replica C (reads)"] -->|"replicate"| S2
  RR4["Read replica D (reads)"] -->|"replicate"| S2
```

Worked example (💭): why this reduces downtime vs external mitigations

- External system path (old): detect failure outside DB → coordinate promotion → update routing.
- MGR path (new): detect failure inside the group (heartbeats) → elect new primary (≤5s, per the blog) → update routing (≤5s).

The key is eliminating “external chain fragility” from the critical path: even if some outer controller logic is slow, the group can still converge on a single writer quickly.

### 5.9 Paxos election in the MGR group (prepare, vote, announce)

In simple terms: when the leader fails, the remaining nodes run a majority vote to choose a new leader, then the new leader starts accepting writes.

📄 From the source (Part 2): Uber describes the election protocol phases:
- prepare phase (promises),
- voting phase,
- leader announcement.

Worked example (💭): with nodes {A, B, C}, if A fails:
1. B sends prepare(term=7) to C.
2. C promises term 7 if it hasn’t promised a higher term already.
3. B receives majority (B + C), becomes leader, announces to C.

Key property (🧠): only a node with majority support can lead, which prevents split brain (as long as minority nodes step down/leave).

### 5.10 Operational workflows for MGR (onboard, offboard, rebalance)

In simple terms: HA isn’t “turn on MGR”; it’s the automation around it — joining/leaving the group, keeping exactly 3 members, and keeping replica topology correct.

📄 From the source (Part 2): Uber implemented:
- onboarding workflow,
- offboarding workflow,
- Rebalance HA Cluster workflow that runs continuously in a controller loop.

Rebalance logic (📄) as a decision table:

| ONLINE consensus members | Interpretation | Action |
|---:|---|---|
| 3 | steady | do nothing |
| >3 | excess | offboard a secondary |
| <3 | insufficient | onboard a suitable candidate |

Replica topology correction rules (📄):
- only secondaries replicate directly from the consensus primary,
- read replicas balanced across the two secondaries.

### 5.11 Partition and failure safety knobs (timeouts and bootstrap safeguards)

In simple terms: the dangerous failures are “wrong membership” and “wrong leader”; Uber uses strict timeouts and careful bootstrapping to reduce those risks.

📄 From the source (Part 2): Uber sets:
- `group_replication_paxos_single_leader=ON` (single-primary),
- `group_replication_member_expel_timeout=0` (kick suspected nodes quickly),
- `group_replication_unreachable_majority_timeout=1 second` (minority leaves quickly).

📄 From the source (Part 2): Uber treats `group_replication_bootstrap_group` as dangerous and gates it with:
1. “is this truly the first node?” check, and
2. “routing layer confirms intended primary” check.

🧠 Engineering knowledge: These checks are a form of **fencing**: making it hard for a stale or partitioned node to claim leadership.

### 5.12 Consistency during failover: availability vs strictness (`group_replication_consistency`)

In simple terms: you can fail over fast, or you can ensure the new primary is fully caught up before serving, but you usually can’t maximize both at the same time.

📄 From the source (Part 2): Uber discusses two approaches:
- allow access immediately (fast failover, weaker consistency),
- block access until backlog applies (slightly slower, strict external consistency on primary).

📄 From the source (Part 2): This is controlled by `group_replication_consistency` (default EVENTUAL). Uber sets `BEFORE_ON_PRIMARY_FAILOVER`, which blocks new ops on the primary until backlog applies.

Mini worked example (💭):
- Old primary had committed transactions 1..100.
- New primary has applied 1..98 at promotion time.
- With EVENTUAL, it can serve reads/writes immediately and later apply 99..100, so a read right after failover might observe “missing” data.
- With BEFORE_ON_PRIMARY_FAILOVER, it waits to apply 99..100 before serving, preserving “reads on primary observe committed history”.

### 5.13 Benchmarks: quantifying the cost of HA

In simple terms: consensus adds a small write-latency tax, but Uber argues it buys a large reduction in downtime.

📄 From the source (Part 1): Uber’s YCSB results show:
- writes: slightly higher median and tail latency in HA vs async,
- reads: near-identical across async and HA (reads don’t require consensus in their described serving model).

Reproduced table (📄):

| Workload | Metric | Async | Semi-sync | HA (MGR) |
|---|---|---:|---:|---:|
| Insert | Median | 1.938 ms | 2.384 ms | 2.436 ms |
| Insert | P95 | 3.831 ms | 5.503 ms | 4.159 ms |
| Insert | P99 | 10.983 ms | 13.631 ms | 13.999 ms |
| Update | Median | 1.432 ms | 1.625 ms | 1.771 ms |
| Update | P95 | 2.065 ms | 2.693 ms | 2.359 ms |
| Update | P99 | 6.131 ms | 7.899 ms | 8.791 ms |
| Read | Median | 0.821 ms | 0.820 ms | 0.850 ms |
| Read | P95 | 1.010 ms | 1.020 ms | 1.040 ms |
| Read | P99 | 1.340 ms | 1.350 ms | 1.370 ms |

## 6. Scaling & performance math

### 6.1 “3 consensus nodes per cluster” multiplies fleet size

📄 From the source: Uber has 2,300+ to 2,600+ clusters. HA architecture uses 3 consensus nodes per HA cluster.

💭 Assumption / hypothetical: If you enabled MGR consensus on all 2,600 clusters:
- consensus-group nodes = \(2600 \times 3 = 7800\) MySQL nodes
- plus N read replicas per cluster on top

This shows why onboarding/offboarding/rebalance automation is mandatory: even rare per-node issues become continuous at this scale.

### 6.2 Failover SLA budget: where the 10 seconds goes

📄 From the source (Part 1): Uber’s target:
- election ≤ 5 seconds
- routing update ≤ 5 seconds
- total write unavailability ≤ 10 seconds

Back-of-envelope decomposition (💭):
- 3s: failure detection (missed heartbeats)
- 2s: leader election + announcement
- 3s: control plane observes role and writes new topology to etcd
- 2s: pooling pushes proxy config to enough proxies to restore writes

At this budget, the routing plane has to be “streaming updates” (watches) rather than periodic polling.

### 6.3 Write-latency overhead vs downtime reduction trade

📄 From the source (Part 1): HA adds a small overhead to median write latency (e.g., insert median 1.938 → 2.436 ms).

💭 Assumption / hypothetical: Suppose a business-critical cluster sees 10 failovers/year.
- Old design: 120s SLA per failover → up to 1,200 seconds/year of write downtime.
- New design: 10s per failover → 100 seconds/year.
Even if the average write is 0.5 ms slower, the downtime reduction can dominate user experience for critical services.

## 7. Design decisions & alternatives

### 7.1 External failover systems vs in-database consensus (HC/MEPA vs MGR)

In simple terms: external orchestration can be flexible but fragile; embedding consensus inside the database reduces dependency chains and speeds up failover.

| Dimension | External mitigation (HC/MEPA) | In-database consensus (MGR) |
|---|---|---|
| Failure detection | outside the DB | inside the group (heartbeats) |
| Promotion decision | outside | inside (Paxos election) |
| Typical risk | chain breaks, delayed mitigations | correctness/config complexity (split brain if misconfigured) |
| Reported outcome | 📄 SLA ~120s, missed mitigations | 📄 election ≤5s, total ≤10s |

When to choose what (🧠):
- Choose external systems when you can’t modify DB internals or need heterogeneous engines.
- Choose in-database consensus when you need extremely fast, self-sufficient failover and can absorb operational complexity.

### 7.2 Single-primary vs multi-primary MGR

📄 From the source (Part 1): Uber chose single-primary due to simplicity and conflict avoidance.

| Mode | Pros | Cons |
|---|---|---|
| Single-primary | simpler routing + conflict model | write throughput limited by one leader |
| Multi-primary | higher write availability in some failures | conflicts + limitations (e.g., cascades with foreign keys) |

### 7.3 Two secondaries + read replicas: why this topology

📄 From the source (Part 1): read replicas replicate from secondaries (not primary). Benefits include avoiding errant GTIDs and allowing fast failover within the consensus group.

🧠 Engineering knowledge: This also reduces the fanout load on the primary (fewer replication clients) and narrows the “who depends on the primary” blast radius.

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Primary performance degradation | 📄 Health probers + metrics + controller rules | write latency/errors | 📄 graceful failover workflow | capacity, query controls, automatic mitigation |
| Primary unreachable (zone/network) | 📄 missed heartbeats; routing failures | write unavailability window | 📄 election ≤5s + routing update ≤5s | 📄 majority-timeout to avoid split brain; robust routing watches |
| Minority partition keeps serving | can’t reach majority | split brain risk | 📄 minority leaves after `unreachable_majority_timeout` | tune timeouts; fencing checks |
| Wrong bootstrap of a new group | workflow/operator error | catastrophic split brain | incident response, disable automation | 📄 2-step bootstrap gating (first node check + routing confirmation) |
| Consensus member flaps | membership churn | more elections; tail latency | rebalance workflow | tune thresholds; revisit expel timeout |
| Replacement deletes consensus node | topology drops to 2 ONLINE | reduced fault tolerance | 📄 rebalance onboards new participant | special-case hooks; automate rebalance |
| Read replicas attached to wrong source | topology drift | uneven load; failover complications | 📄 replica topology correction | controller loop evaluation |
| MGR memory pressure | `performance_schema` memory instruments | risk of OOM/degradation | resize nodes; reduce load | monitor `memory/group_replication` |
| Backup restore fails | restore drills/alerts | RPO/RTO missed | fix pipeline; rebuild backups | continuous restore testing |

## 9. Critical evaluation

### Strengths

- **📄 Plane separation is clear:** data plane runs MySQL + sidecars; discovery plane shields apps from infra churn; control plane codifies operations.
- **📄 Workflows reduce human toil:** node replacement, schema changes, and failovers become repeatable and fault-tolerant.
- **📄 HA design targets a concrete SLA:** election and routing update budgets are explicit and small (≤10s total).

### Weaknesses / hidden assumptions

- **🧠 Operational complexity shifts, it doesn’t disappear:** MGR requires careful config, membership management, and tooling; mis-bootstrapping is dangerous (Uber calls this out).
- **🧠 Routing update path is part of the availability budget:** if etcd watch propagation or proxy reloads are slow, the 10s target fails even if election is fast.
- **🧠 “Strict external consistency on primary” trades availability:** `BEFORE_ON_PRIMARY_FAILOVER` blocks new ops until backlog applies; in pathological lag scenarios, this extends downtime.

### Improvements to consider (💭 Assumption / hypothetical)

- Add explicit “fencing tokens” for primary writes in the routing layer (epoch-based checks) so stale primaries cannot accept writes even if still reachable by some clients.
- Continuously test failover end-to-end per cluster class (chaos drills) to ensure election + routing budget holds under load.

## 10. Interview angle (Staff / Principal)

### How to present this design in an interview

Tell the story in three layers:
- **Fleet ops layer:** goal-state control plane + durable workflows (Cadence) + separation of observe (controller) vs act (workflows).
- **Request-routing layer:** VIP + proxy + strongly consistent topology + watch-based fast propagation.
- **HA layer:** move failover into the database using MGR/Paxos, then make it operable with workflows + timeouts + consistency knobs.

### Follow-up questions with model answers

- **Q1: Why does Uber need both a controller and workflows?**  
  **A:** 📄 The controller continuously evaluates health signals and rules, while workflows are durable long-running processes that safely execute multi-step operations. Separating “detect/decide” from “act” improves reliability and makes actions retryable.

- **Q2: Why use a strongly consistent topology store for routing?**  
  **A:** 📄 After failover, every proxy must converge quickly on “who is primary” to avoid write routing to the wrong host. Strong consistency + watches reduces stale routing windows.

- **Q3: Why does a 3-node consensus group improve availability?**  
  **A:** A majority of 2 is enough to elect a leader and continue after 1 failure, while the 1-node minority cannot form a valid majority (split brain protection when combined with timeouts).

- **Q4: What’s the key tradeoff in `group_replication_consistency=BEFORE_ON_PRIMARY_FAILOVER`?**  
  **A:** 📄 It improves consistency by blocking operations until backlog is applied on the promoted primary, but it can increase promotion downtime if backlog is large.

- **Q5: Why does Uber replicate read replicas from secondaries, not the primary?**  
  **A:** 📄 It helps avoid errant GTIDs leaking outside the consensus group after a primary crash, and it keeps the consensus core as the only place that directly depends on the primary’s write stream.

### Common mistakes

- Claiming “consensus means no downtime” (it only reduces failover time; routing and backlog gates still matter).
- Treating routing as an implementation detail (it is part of correctness and the 10s SLA).
- Ignoring bootstrap safety and partition behavior (Uber explicitly calls out split-brain risks).

## 11. Key insights & reusable patterns

- **Workflow-driven ops beats runbooks:** treat DB operations as code (durable workflows) with retries and observability.
- **Separation of concerns:** detect/decide (controller) vs act (workflow), and data vs discovery vs control planes.
- **Availability budgets are end-to-end:** election + routing update + backlog gates must all fit in the SLA.
- **Consensus needs operations:** onboarding/offboarding/rebalance is as important as the consensus algorithm.

## 12. Common misconceptions

- “If I store topology in etcd, I can’t have split brain.”  
  🧠 Wrong: etcd gives you a consistent mapping, but you still need fencing so old primaries cannot accept writes if they become isolated.

- “MGR means reads and writes are always strongly consistent.”  
  📄 Uber points out consistency during failover is configurable and involves tradeoffs (EVENTUAL vs BEFORE_ON_PRIMARY_FAILOVER).

- “The hard part is implementing Paxos.”  
  🧠 The hard part in production is automation, operational safety, and failure handling: timeouts, bootstrap gating, rebalancing, and routing integration.

## 13. Revision cheat sheet

- **Planes:** control (goal state + workflows), discovery (VIP/proxy + etcd), data (mysqld + sidecars).
- **Critical workflows:** failover, node replacement (add+delete), schema change (instant alter/ptosc), HA onboarding/offboarding/rebalance.
- **MGR knobs:** single leader, expel timeout, unreachable-majority timeout, consistency mode, bootstrap gating.
- **Performance:** small write latency overhead vs large downtime reduction (120s → 10s mitigation target).

## 14. Self-test questions

1) Why does “goal state + reconciliation” scale better than imperative scripts?
<details><summary>Answer</summary>
Because you can retry idempotently until actual state matches desired state, survive process crashes, and let multiple workflows converge safely as long as desired state is the single source of truth.
</details>

2) In Uber’s discovery plane, why does a watch-based update path matter?
<details><summary>Answer</summary>
Because the failover SLA includes routing updates, so you want topology changes to stream immediately to the pooling service and proxies rather than waiting for polling intervals.
</details>

3) Why does a 3-node consensus group tolerate 1 failure but not 2?
<details><summary>Answer</summary>
With 3 nodes, majority is 2. After one failure you still have 2 nodes, which is a majority; after two failures you only have 1 node, which is not a majority, so you cannot safely elect/commit.
</details>

4) What problem does `group_replication_unreachable_majority_timeout` address?
<details><summary>Answer</summary>
It makes minority partitions leave quickly so they cannot form a separate group and accept writes, reducing split-brain risk during network partitions.
</details>

5) What’s the availability vs consistency tradeoff in Uber’s `BEFORE_ON_PRIMARY_FAILOVER` choice?
<details><summary>Answer</summary>
It blocks operations on the promoted primary until backlog applies, improving external consistency on primary reads but potentially increasing downtime if backlog is large.
</details>

6) Why do Uber’s workflows special-case node deletion/replacement when the node is in the consensus group?
<details><summary>Answer</summary>
Because deleting a consensus node changes group membership and temporarily reduces redundancy. Uber offboards consensus before deletion and relies on the rebalance workflow to restore three ONLINE members quickly during replacement.
</details>

7) From the benchmark tables, what is the rough median insert overhead of HA vs async?
<details><summary>Answer</summary>
Async insert median is 1.938 ms and HA is 2.436 ms, so the difference is about 0.498 ms (498 μs).
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| (Post 1) Intro | 2,300+ clusters; improve availability 99.9→99.99; first in series | 📰 Post 1; TL;DR; §2 |
| (Post 1) Architecture | Two flows (data vs control) | 📰 Post 1; §3 |
| (Post 1) Data flow | K8s stateless services; JDBC client; reverse proxy routes by role | 📰 Post 1; §3; §5.3 |
| (Post 1) Figure 1 | Anatomy: control/data/discovery/observability/CDC/backup | 📰 Post 1; §3 diagram |
| (Post 1) Control plane overview | State-based system; manager publishes goal state to Odin | 📰 Post 1; §1.1; §5.1 |
| (Post 1) Goal state contents | resource profile, node counts, roles, sidecars, binlog format, SQL mode | 📰 Post 1; §5.1 |
| (Post 1) Workflows | Cadence workflows; examples listed | 📰 Post 1; Keywords; §5.1 |
| (Post 1) Manager responsibilities list | cluster mgmt, failover, node lifecycle, balanced placement, db ops | 📰 Post 1; §5.1 |
| (Post 1) Problem statement | Coupling to infra placement caused blocked ops; 60+ workflows impacted | 📰 Post 1; §2.2 |
| (Post 1) Git config state | Git-based config storage not optimized; reliability/scalability issues | 📰 Post 1; §2.2; §5.2 |
| (Post 1) Controller intro | Controller observes; triggers failover; balances consensus clusters | 📰 Post 1; Keywords; §5.1; §5.10 |
| (Post 1) Orchestration section | Workflows are async/event-driven; Cadence provides durability | 📰 Post 1; §5.1 |
| (Post 1) Figure 2 | Typical workflow / graceful failover workflow | §5.5; sequence diagrams in §4/§5.6 |
| (Post 1) Primary failover | Single primary-multi replica; graceful vs emergency; steps listed | 📰 Post 1; §4; §5.5 |
| (Post 1) Graceful selection criteria | Prefer same DC; consider lag; most advanced binlog position | 📰 Post 1; §5.5 |
| (Post 1) Emergency failover | Primary unreachable, can’t rely on it to replicate | 📰 Post 1; §5.5 |
| (Post 1) SLA claim | 99.99% availability; failover critical | 📰 Post 1; §2; TL;DR |
| (Post 1) Node replacement intro | Move node+data across hosts transparently; huge hardware fleet | 📰 Post 1; §5.6 |
| (Post 1) Node replacement nuances | hardware parity, co-location, dependencies, primary promotion | 📰 Post 1; §5.6 |
| (Post 1) Node replacement mechanics | replacement = addition + deletion; addition has placement + data sync; parallel add | 📰 Post 1; §5.6 |
| (Post 1) Schema changes | instant alter or ptosc; dry-run; CI/CD triggers | 📰 Post 1; §5.7 |
| (Post 1) Data plane | multi-container node; worker/metrics/prober/backup roles | 📰 Post 1; §5.4 |
| (Post 1) Figure 4 | Anatomy of a MySQL node | §5.4 diagram |
| (Post 1) Discovery plane | VIP abstraction; reverse proxy, pooling service, standard client | 📰 Post 1; Keywords; §5.3 |
| (Post 1) Figure 5 | Discovery plane architecture | §5.3 + §3 diagram |
| (Post 1) etcd topology store | Strongly consistent etcd; watches propagate changes | 📰 Post 1; §1.5; §5.3 |
| (Post 1) Proxy routing | writes to primary; reads load-balanced with region affinity | 📰 Post 1; §5.3 |
| (Post 1) Disable traffic | disable traffic to nodes for debugging; can be automated | 📰 Post 1; §5.3 |
| (Post 1) Observability | probers + alerts on write unavailability, lag, CPU, connections | 📰 Post 1; §8 |
| (Post 1) CDC | Storagetapper reads binlog → Kafka → Hive | 📰 Post 1; Keywords |
| (Post 1) Backup/restore | XtraBackup; 4-hour RPO; RTO minutes→hours | 📰 Post 1; Keywords; §8 |
| (Post 1) Conclusion | control plane abstracts ops; future blogs on HA/throughput | transition to Posts 2/3 |
| (Part 1) Intro + fleet size | 2,600+ clusters; single primary + replicas; async default; read routing | 📰 Post 2 |
| (Part 1) Motivation | 2020–2023 missed mitigations; downtime; Slack channel reports | 📰 Post 2 |
| (Part 1) Old mitigation | HC + MEPA architecture | 📰 Post 2; Keywords; §7.1 |
| (Part 1) Limitations list | high downtime; external chain; lack reliability; SLA ~120s | 📰 Post 2; TL;DR; §2.2 |
| (Part 1) New approach | adopt MGR; decentralized; Paxos; internal election | 📰 Post 2; §5.8 |
| (Part 1) Consensus group | 3-node group; one primary + 2 secondaries | 📰 Post 2; §1.3; §5.8 |
| (Part 1) Read replicas | N replicas replicate from secondaries | 📰 Post 2; §5.8 |
| (Part 1) Benefits list | faster failover; no errant GTIDs; flow control | 📰 Post 2; §5.8 |
| (Part 1) Paxos section | MGR uses Multi-Paxos; single vs multi-primary discussion | 📰 Post 2; §7.2 |
| (Part 1) Choice | Uber deploys single-primary | 📰 Post 2; §7.2 |
| (Part 1) Benchmarks | YCSB workloads and reported tables | 📰 Post 2; §5.13 |
| (Part 1) SLA bullets | election ≤5s; routing ≤5s; total ≤10s | 📰 Post 2; §6.2 |
| (Part 2) Series framing | second blog in 2-part series; focus on ops/scalability | 📰 Post 3 intro |
| (Part 2) Onboarding workflow | bootstrap, add nodes, ONLINE, disable old repl | 📰 Post 3; §4 Step A |
| (Part 2) Config knobs | single leader ON; expel timeout 0; unreachable majority 1s | 📰 Post 3; §5.11 |
| (Part 2) Offboarding workflow | remove nodes; revert to async | 📰 Post 3; §5.10 |
| (Part 2) Rebalance workflow | steady/excess/insufficient + topology correction | 📰 Post 3; §5.10 |
| (Part 2) Deletion/replacement | offboard before delete; hooks; rebalance after node loss | 📰 Post 3; §5.10 |
| (Part 2) Election phases | heartbeats; prepare/vote/announce | 📰 Post 3; §4 Step C; §5.9 |
| (Part 2) Consistency | EVENTUAL vs BEFORE_ON_PRIMARY_FAILOVER | 📰 Post 3; §5.12 |
| (Part 2) Memory learning | MGR memory overhead; monitor memory/group_replication | 📰 Post 3; §8 |
| (Part 2) Bootstrap caution | bootstrap_group ON is dangerous; 2-step gating | 📰 Post 3; §5.11 |

## References

- Uber Engineering: [MySQL At Uber](https://www.uber.com/in/en/blog/mysql-at-uber/)
- Uber Engineering: [Improving MySQL® Cluster Uptime: Designing Advanced Detection, Mitigation, and Consensus with Group Replication (Part 1)](https://www.uber.com/us/en/blog/improving-mysql-cluster-uptime-part1/)
- Uber Engineering: [Improving MySQL® Cluster Uptime: Making MGR Viable at Scale (Part 2)](https://www.uber.com/us/en/blog/improving-mysql-cluster-uptime-part2/)
