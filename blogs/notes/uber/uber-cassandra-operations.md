# How Uber Optimized Cassandra Operations at Scale — Explained

> **Concept:** 05-databases-storage-and-caching
> **Source:** [How Uber Optimized Cassandra Operations At Scale](https://www.uber.com/us/en/blog/how-uber-optimized-cassandra-operations-at-scale/) · Uber Engineering · 2023-07-20  
> **Related sources used:** [Related note: How Uber ensures Apache Cassandra®’s tolerance for single-zone failure](uber-single-zone-failure-tolerance.md) · [Apache Cassandra docs: Hints](https://cassandra.apache.org/doc/latest/cassandra/managing/operating/hints.html) · [Apache Cassandra docs: `cassandra.yaml` (hint + decommission settings)](https://cassandra.apache.org/doc/latest/cassandra/managing/configuration/cass_yaml_file.html) · [Apache Cassandra docs: topology changes (replace node / bootstrap)](https://cassandra.apache.org/doc/latest/cassandra/managing/operating/topo_changes.html) · [Apache Cassandra docs: Auto Repair](https://cassandra.apache.org/doc/latest/cassandra/managing/operating/auto_repair.html) · [CASSANDRA-16815: orphan hints cleanup](https://issues.apache.org/jira/browse/CASSANDRA-16815)  
> **Access notes:** The post announces a next part, but it is not linked from this post.  
> **Reading time:** ~60 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 Uber has run Apache Cassandra® “as a service” since 2016. The workload is OLTP (lots of small reads/writes that must be low-latency). At Uber’s scale, they report **millions of queries per second**, **petabytes of data**, and **tens of thousands of Cassandra nodes** across **hundreds of clusters** (6–450 nodes per cluster), spanning multiple regions.

📄 The Cassandra team is on the hook for “managed database” responsibilities: shipping Cassandra features/bugfixes (and contributing upstream), integrating with Uber’s internal platform (control plane, config management, observability/alerts), and providing **99.99% availability** with **24/7 support**.

📄 The post is structured in two halves:

1. **Architecture summary** of Uber’s Cassandra deployment.
2. **Production challenges** that only show up when you operate Cassandra continuously at fleet scale, plus the incremental fixes that “compound” into big reliability gains.

📄 Uber’s high-level architecture:

- **Control plane:** Their in-house stateful management system **“Odin”** is used to orchestrate clusters.
- **“Cassandra framework”:** An Odin-powered layer that automates lifecycle operations like seed selection, rolling restart, capacity adjustments, node replacement, decommission, start/stop, and `nodetool` actions.
- **Clients:** They fork both Go and Java Cassandra clients and integrate them with service discovery (so apps don’t hardcode endpoints) plus extra observability (for example, query fingerprints and DDL/DML feature mapping).
- **Service discovery:** Nodes are discovered in real time. When node state changes (Up/Down/Decommission), the framework notifies discovery; clients use discovery as their first contact point.
- **Workloads:** Uber says there isn’t one “typical” access pattern, but many workloads use Cassandra’s **TTL** feature.

📄 Then they walk through three “ops at scale” problems and the fixes.

### Unreliable node replacement (and why “small failure rates” are huge)

📄 Uber replaces nodes daily (hardware failures + fleet optimization). Even if replacements fail “rarely,” the fleet impact is enormous:

- A **95%** success rate means **5 failures per 100** replacements.
- At **500 replacements/day**, that’s **25 manual recoveries/day**, which the authors equate to **~2 engineers** doing recovery work full time.

📄 What made replacement unreliable:

- **Orphan hints:** Cassandra did not clean up hint files for “orphan” nodes (no longer in the ring). When a node decommissions, it transfers hints (including orphan hints) to its successor; over time this created **terabytes** of “garbage” hint files.
- **Decommission rate limiter:** The hint-transfer limiter is **inversely proportional to the number of nodes**, so in very large clusters transferring terabytes of hints can take **multiple days**.

📄 Fixes Uber made:

- Proactively purge hint files that belong to orphan nodes.
- Dynamically adjust the hint-transfer limiter (`hinted_handoff_throttle_in_k`) so large backlogs complete in **hours** rather than days.

📄 They then hit a second-order failure mode: decommission/bootstrap can intermittently error out (often due to parallel activity such as rolling restarts), but Cassandra exposed no JMX signal to tell the control plane whether the workflow was *progressing* or *wedged*. Uber improved Cassandra’s bootstrap/decommission code paths to **expose state via JMX**, enabling Odin to make decisions instead of “blocking forever.”

📄 Reported outcome: node replacement became **99.99% reliable**, median replacement time dropped significantly, and their automation can replace **tens of thousands of nodes in a few weeks**.

### LWT error spikes (and why the root cause wasn’t “LWT is unreliable”)

📄 Some Uber business use cases rely heavily on Cassandra **LWT (Lightweight Transactions)**. They saw elevated error rates “every other week.” The common belief was that LWT itself was unreliable.

📄 What the authors found:

- The error can occur when Cassandra sees **more than one pending range** (a topology/range movement state).
- After exhausting their own control-plane scenarios, they found that **only one node** believed there were **two** token range movements; the majority believed there was only one.
- They added a metric + alerting and caught a **gossip exception** on the culprit node caused by **DNS resolution failure**.
- Root cause: during replacement, the new node `N2` is launched with `cassandra.replace_address_first_boot=N1`. Even after `N2` joins the ring, its gossip code path continues resolving `N1`’s IP. Eventually DNS fails, leaving caches out of sync with other nodes; restarting `N2` was the only immediate fix.

📄 Uber improved error handling in the gossip protocol. Reported outcome: LWT became robust, and the recurring incident was not seen again for **~12 months**.

### “Repair is like compaction” (make it in-process and continuous)

📄 Stakeholders complained about **data resurrection** / inconsistency due to sluggish **anti-entropy repair**. External repair orchestrators exist, but Uber wanted to rely less on a control-plane-driven solution.

📄 Uber’s direction: push repair orchestration inside Cassandra itself:

- A **repair scheduler thread pool** inside Cassandra.
- A new **replicated table** in the `system_distributed` keyspace to track repair history (when nodes were repaired, etc.).
- An algorithm that selects nodes, repairs token ranges (splitting into subranges), supports concurrency, and retries transient failures.
- Reliability got high enough that repair runs automatically “as soon as we start a Cassandra cluster,” similar to compaction.

📄 Reported outcome: this reduced control-plane dependency and operational overhead, and improved **p99 repair duration** from **tens of days** to **under a single-digit number of days**.

📄 In conclusion, the authors argue that a series of smaller incremental changes to Cassandra + ecosystem (observability, automation hooks, fixing pathological edge cases) can deliver compounding reliability at fleet scale. They announce a next part focused on “taking Cassandra reliability to the next level,” but it is not linked from this post.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Apache Cassandra / Cassandra | A distributed, masterless wide-column database. In this post it’s run “as a service” and the focus is operational workflows (replace/decommission/repair) at fleet scale. |
| Cassandra as a managed service | A central team owns operating Cassandra for many internal application teams, including automation, upgrades, and support. |
| OLTP | Online Transaction Processing: lots of small, latency-sensitive queries (reads/writes) rather than big analytic scans. |
| QPS | Queries per second, a throughput measure. Uber reports millions of QPS. |
| Control plane | The system that decides “what should happen” (desired state) and orchestrates changes (workflows), distinct from the data plane. |
| Odin | Uber’s in-house stateful management/control plane used to orchestrate Cassandra clusters and operations. |
| Cassandra framework | Uber’s Odin-powered automation layer for Cassandra lifecycle operations (replacement, decommission, restarts, etc.). |
| Cluster | A Cassandra deployment (a “ring”) made of many nodes. Uber runs hundreds of clusters. |
| Node | One Cassandra server instance in a cluster. |
| Seed node | A Cassandra node used as an initial contact point for joining nodes (bootstrapping gossip); not a leader. |
| Rolling restart | Restarting nodes one at a time to avoid cluster-wide downtime. |
| Service discovery | A system that lets clients find live node endpoints dynamically instead of hardcoding addresses. |
| Cassandra client | The driver/library applications use to talk to Cassandra. Uber mentions forking Go + Java clients and adding observability. |
| TTL | Time-to-live: per-row expiration. Uber says many workloads use TTL heavily. |
| `nodetool` | Cassandra CLI used for admin operations (decommission, repair, netstats, etc.). |
| Bootstrap | Adding a node and streaming data to it so it can serve its token ranges. |
| Decommission | Removing a node and streaming its token ranges away, then leaving the ring. |
| Replace node | Operationally swapping a dead node with a new node that takes over its token ranges (via `replace_address_first_boot`). |
| JMX | Java Management Extensions, used to expose operational state/metrics that a control plane can poll. |
| Hint / hinted handoff | A mechanism where a coordinator stores a write locally when a replica is down, then replays it later to help convergence. |
| Orphan hint files | Hint files that target nodes no longer in the ring (e.g., replaced nodes), which can accumulate and consume disk and time. |
| Rate limiter / throttle | A configurable cap on transfer or dispatch rate. In the post, the hint-transfer limiter can make decommission take days. |
| `hinted_handoff_throttle_in_k` | Cassandra config that controls hinted handoff throughput (KiB/s). Uber dynamically adjusts it for large backlogs. |
| Gossip protocol | Cassandra’s membership/state dissemination mechanism. Uber’s LWT issue involved a gossip DNS resolution exception. |
| DNS resolution | Mapping a hostname to an IP address. Here, failures during replacement caused gossip exceptions and inconsistent caches. |
| Token / token range | The partitioning space Cassandra uses to assign data ranges to nodes. |
| Pending range / range movement | A transient topology state while token ownership is changing (e.g., during replacement). Multiple pending ranges can break LWT assumptions. |
| LWT | Lightweight Transactions: Cassandra’s conditional updates (`IF ...`) implemented using Paxos for a single partition key. |
| Paxos | A consensus protocol used by Cassandra LWT to agree on an update among replicas for a partition. |
| Anti-entropy repair | Background process that reconciles replicas to fix inconsistencies and prevent “resurrected” data. |
| Compaction | Cassandra’s continuous background merge/cleanup process for SSTables; used as an analogy for how repair should run. |
| Repair scheduler | In-process component Uber describes: a Cassandra thread pool + logic to orchestrate repair continuously. |
| `system_distributed` | Cassandra keyspace for replicated system tables. Uber uses it to store replicated repair history. |
| p99 latency/duration | The 99th percentile. Uber reports p99 repair duration improvements (tens of days → under single-digit days). |

## TL;DR (5 bullets max)

- **Uber runs Cassandra as a managed service** with tens of thousands of nodes and millions of QPS; the hard part is not “running Cassandra,” it’s making *operations* (replace, decommission, repair) reliable at fleet scale. (📄)
- **Hints became an ops time-bomb**: orphan hint files (leftover from replaced nodes) weren’t cleaned up; decommission transfers hints under a throttle that scales down with cluster size, turning node replacement into multi-day stuck workflows. (📄 + 📄 from Cassandra docs)
- **Key fix pattern**: add missing observability + explicit state so the control plane can tell “stuck vs progressing” (JMX state for bootstrap/decommission), then automate recovery instead of human babysitting. (📄)
- **LWT (Paxos) reliability** wasn’t inherently “bad”; an operational edge-case (DNS resolution failure in gossip while still resolving the replaced node) led to inconsistent ring metadata and LWT errors; improved error handling removed recurring incidents. (📄 + 🧠)
- **Repair should be like compaction**: Uber pushed toward repair orchestration inside Cassandra itself (auto repair scheduler + replicated repair history) rather than external tooling, cutting p99 repair from “tens of days” to “single-digit days”. (📄)

## 1. Prerequisites — concepts you need first

### Partitioning + replication factor (RF) on a token ring

🧠 **What it is:** Cassandra maps each partition key to a **token** (via hashing). Tokens are laid out on a ring; nodes own token **ranges**. **RF** means each partition is stored on multiple nodes (replicas).

🧠 **Why it matters here:** Every operational workflow in the blog (replace, decommission, LWT, repair) is ultimately moving, agreeing on, or reconciling **token ownership and replicas**.

🧠 **How it works (tiny worked example):**

💭 Hypothetical ring with token space 0–99:

| Node | Owns token range |
|---|---|
| `A` | 0–32 |
| `B` | 33–65 |
| `C` | 66–99 |

If key `user:42` hashes to token 40, then:

- **Primary owner:** `B` (because 40 ∈ 33–65)
- With **RF=2**, you might store it on `B` + the next node on the ring, `C` (exact placement depends on the replication strategy).

### Coordinator + replicas (the request fan-out)

🧠 **What it is:** The node that receives the client request is the **coordinator** for that request. It forwards reads/writes to the partition’s replica nodes and collects responses.

🧠 **Why it matters here:** Hints are stored by the coordinator when it cannot reach a replica; LWT (Paxos) is driven by a coordinator contacting all Paxos participants (replicas).

🧠 **How it works (tiny worked example):**

💭 Client sends `INSERT (pk=user:42, ...)` to node `A`.

1. `A` becomes the **coordinator**.
2. `A` computes token(user:42)=40 → replicas are `B` and `C` (RF=2 example).
3. `A` forwards the write to `B` and `C` and waits for the required acknowledgements (based on consistency level).

### Hints / hinted handoff (best-effort backlog)

📄 **What it is (from docs):** If a replica is down/unreachable during a write, the coordinator can store a **hint** (the mutation blob) locally and replay it later to that replica.

🧠 **Why it matters here:** Uber’s “decommission stuck forever” problem was driven by huge backlogs of **orphan hint files** plus a throttle that makes hint transfer very slow in large clusters.

🧠 **How it works (tiny worked example):**

💭 Same write as above, but replica `C` is down:

1. Coordinator `A` sends the write to replicas `B` and `C`.
2. `B` acks, `C` times out.
3. `A` writes a hint locally, conceptually like:

```text
hint(target=C, mutation="INSERT user:42 ...", created_at=...)
```

4. When `C` returns, `A` (or another node holding hints for `C`) replays the stored hints.

### Bootstrap, decommission, replace (topology-changing workflows)

🧠 **What they are:**

- **Bootstrap:** add a new node and stream the data it should own.
- **Decommission:** remove a node and stream its data away.
- **Replace:** swap a dead node with a new node that takes over its tokens.

📄 **Why they matter here:** Uber’s biggest pain came from replacement workflows getting stuck due to hints transfer + missing state visibility. The post also points out replacement uses `cassandra.replace_address_first_boot`.

🧠 **How they work (tiny worked example):**

💭 Node `C` (tokens 66–99) dies permanently.

- **Replace path:** start `C'` and tell it to replace `C` (in the blog: `cassandra.replace_address_first_boot=N1` style; in docs you may also see `replace_address_first_boot=<ip>` depending on version/config). `C'` bootstraps the token ranges that used to be on `C`.
- **Decommission path:** if `C` is alive, you can `nodetool decommission` to stream its ranges away gracefully.

### Gossip (membership + shared cluster view)

🧠 **What it is:** Cassandra nodes continuously exchange cluster state (who’s up/down, what tokens they own, DC/rack info, etc.) via **gossip**.

🧠 **Why it matters here:** Uber’s LWT issue was ultimately an inconsistent view of token range movements (pending ranges) on one node, triggered by a gossip/DNS exception during replacement.

🧠 **How it works (tiny worked example):**

Every ~second-ish (implementation dependent), nodes exchange digests of state. If node `X` believes “two range movements are happening” while everyone else believes “one movement,” higher-level operations (like LWT) can break even if most nodes are healthy.

### LWT (Lightweight Transactions) and Paxos rounds

🧠 **What it is:** Cassandra’s conditional updates (for example `UPDATE ... IF ...`) use **Paxos** to provide linearizable semantics for a **single partition key**.

🧠 **Why it matters here:** The blog’s LWT errors were not “random.” They were caused by topology disagreement (“pending ranges”) that made Paxos participant selection inconsistent.

🧠 **How it works (tiny worked example):**

💭 For partition key `user:42`, the coordinator runs a Paxos round among the replicas:

1. **Prepare:** “Do you promise not to accept proposals < ballot X?”
2. **Propose:** “Accept this value if condition holds.”
3. **Commit:** “Commit the accepted value.”

If one node has a different view of which replicas are responsible for `user:42`, the coordinator can see errors/timeouts.

### Anti-entropy repair (Merkle-tree reconciliation)

🧠 **What it is:** Repair reconciles replicas by comparing Merkle trees over token subranges and streaming differences.

🧠 **Why it matters here:** Uber’s “data resurrection” complaint was tied to slow repairs; their fix was to make repair continuous and in-process (“like compaction”) with history tracked in `system_distributed`.

🧠 **How it works (tiny worked example):**

Replica `B` and `C` build hashes for subranges of 33–65. If subrange 50–57 has mismatched hashes, Cassandra streams the missing partitions in that subrange to converge replicas.

## 2. The problem

### Context and requirements (functional + non-functional)

- 📄 Uber runs Cassandra “as a service” since 2016 to power mission-critical OLTP, with:
  - **millions of queries/sec**, **petabytes of data**,
  - **tens of thousands of nodes**,
  - **hundreds of clusters** spanning multiple regions. (📄)
- 📄 Service responsibilities include 99.99% availability, 24/7 support, automation for lifecycle operations, and integrating into Uber’s control plane (“Odin”). (📄)

Non-functional requirements that dominate at this scale (🧠):

- **Automation must be near-perfect**: even a 1–5% failure rate explodes into constant human toil.
- **Operations must be observable and safe to retry**: you need to distinguish “slow” from “stuck” and automate recovery steps.
- **Concurrency is the default**: upgrades, restarts, replacements, and repairs happen continuously across many clusters.

### Previous architecture and why it broke

- 📄 Uber’s “Cassandra framework” automates operations (seed selection, rolling restarts, capacity adjustments, node replacement, decommission, nodetool commands), integrated into Odin. (📄)
- 📄 Despite automation, Uber saw:
  - decommission stuck “forever”,
  - node addition intermittently failing,
  - data inconsistency,
  - elevated LWT error rates every other week,
  - repairs taking “tens of days”. (📄)

### Why the new solution is necessary

- 📄 At Uber’s node replacement volume (hundreds/day in the blog’s example), even “rare” bugs block the entire fleet and force pausing automation.
- 🧠 Reliability work here is less about one huge change and more about a pipeline of small fixes that turn ops into a closed-loop system:
  - detect,
  - classify,
  - recover,
  - prevent recurrence.

## 3. The solution at a glance

```mermaid
flowchart TD
  subgraph CP["Uber control plane (Odin + Cassandra framework)"]
    Orchestrator["Orchestrator\n(node replace / decommission / repair)"]
    SD["Service discovery\n(cluster + node endpoints)"]
    Obs["Observability + alerts\n(metrics/logs)"]
  end

  subgraph C["Cassandra cluster"]
    N1["Node (seed/non-seed)"]
    N2["Node"]
    N3["Node"]
    SysD["system_distributed\n(replicated tables)"]
  end

  Orchestrator <--> |JMX state + nodetool| C
  Orchestrator <--> SD
  Obs <--> C
  C --> SysD
```

- 📄 Uber’s improvements fall into three buckets:
  - **Node replacement reliability** (hints cleanup + throttle tuning + expose state via JMX).
  - **LWT error elimination** (root-cause: gossip/DNS in replacement path; improved error handling).
  - **Repair overhaul** (move orchestration into Cassandra: repair scheduler + `system_distributed` history).  

## 4. How it works — step by step

### Running example

💭 Hypothetical cluster:

- RF=3, 6 nodes: `A B C D E F`
- Node `C` dies permanently; we replace it with new node `C'`.
- The fleet is doing rolling restarts concurrently.

We’ll trace three operational workflows Uber focused on:

1. **Replace node** (decommission + bootstrap + replace semantics)
2. **LWT behavior during topology churn**
3. **Repair as a continuous background system**

### 4.1 Node replacement: where hints and throttles bite

1. 🧠 When `C` is down, coordinators for partitions that include `C` as a replica will store **hints** targeting `C`. (📄: hints are stored locally and replayed later)
2. 📄 **Orphan hints**: when you replace nodes over time, hint files can remain on peers for “host IDs” that no longer exist (or were replaced). Cassandra historically didn’t clean these automatically. (📄)
3. 📄 During `nodetool decommission`, Cassandra transfers hints to a successor node; with huge orphan hint backlogs, this can involve terabytes of data. (📄)
4. 📄 Cassandra’s hinted handoff throttle is reduced proportionally to cluster size (default 1024 KiB/s per delivery thread). So large clusters decommission more slowly. (📄 from `cassandra.yaml` docs)
5. 📄 Result: decommission can take days and appear “stuck forever,” blocking automation. (📄)

Uber’s fixes:

- 📄 Proactively purge orphan hints, and dynamically adjust the hint transfer throttle so huge backlogs finish in hours instead of days. (📄)
- 📄 Add missing state observability: expose bootstrap/decommission state through JMX so the control plane can poll and decide whether to wait, retry, or take recovery actions. (📄)

### 4.2 Replacement and LWT: why “pending ranges” matter

What LWT needs (🧠):

- Paxos participants must agree on the replica set / ranges for the partition. If nodes disagree about topology changes (“pending ranges”), a coordinator may see conflicting information and error out.

What Uber observed (📄):

- Higher LWT error rates periodically.
- Suspected cause: multiple node replacements at the same time leading to “more than one pending range”.

Root cause they found (📄):

- Only one node believed there were *two* token range movements; others believed there was one.
- On the replacement node `N2`, gossip continued resolving the leaving node `N1` hostname long after `N2` joined.
- When `N1`’s DNS resolution failed, it left caches out of sync, and restarting `N2` was the only immediate fix. Uber improved error handling in gossip, and the recurring issue disappeared. (📄)

🧠 How to connect this to Cassandra’s replacement mechanics:

- 📄 Cassandra replacement uses `-Dcassandra.replace_address_first_boot=<dead_node_ip>` and bootstraps while the cluster sees it down, then marks it up. (📄)
- 🧠 During this time, gossip and token metadata are in flux; any bug that causes one node’s view to diverge can manifest as:
  - wrong set of Paxos participants,
  - multiple competing “pending range movements”,
  - LWT timeouts / failures.

### 4.3 Repair as a continuous system (“like compaction”)

Baseline (🧠):

- Repair is traditionally run via `nodetool repair` (often orchestrated externally), which is operationally hard at fleet scale (scheduling, retries, load control).
- Repair uses Merkle trees per replica to find differences and streams missing data.

Uber’s direction (📄):

- Bring repair orchestration *inside Cassandra*:
  - a dedicated repair scheduler thread pool,
  - a replicated history table in `system_distributed` to track progress and repair history,
  - split token ranges into subranges, retry transient failures, run concurrently on multiple nodes, start automatically “as soon as the cluster starts.” (📄)

This aligns with Cassandra’s official “Auto Repair” documentation (📄):

- 📄 Auto Repair maintains `system_distributed.auto_repair_history`, selects nodes, splits ranges, retries, and supports multiple repair types. (📄)

## 5. Deep dive — internals

### 5.1 Hints: what they are, why they accumulate, and why decommission gets stuck

In simple terms: **hints are “write IOUs” stored on disk**. If you never clean up hints that will never be delivered (orphan hints), then decommission/replacement can get stuck spending days transferring garbage under a throttle that gets slower as the cluster gets bigger.

```mermaid
flowchart LR
  Client["Client"] --> Coord["Coordinator node"]
  Coord -->|Write to replicas| Replicas["Replica set"]
  Coord -->|If a replica is down| HintDisk["Hints on disk\n(local filesystem)"]
  HintDisk -->|Later replay| ReplicaBack["Recovered replica"]

  HintDisk -->|If target node is gone| Orphan["Orphan hints\n(never dispatch)"]
  Decom["nodetool decommission"] -->|Transfers hints| Succ["Successor node"]
  Orphan -->|Transferred too| Succ
  Throttle["Throttle\n(hinted_handoff_throttle_in_k)\nscales down with cluster size"] --> Decom
```

What hints are (📄 + 🧠):

- 📄 A hint is the serialized mutation blob that couldn’t be delivered to a down replica, stored on the coordinator’s local filesystem, later replayed to the target node. (📄 from hints docs)
- 📄 Hints are “best effort” and don’t guarantee eventual consistency like repair does. (📄)

Why orphan hints happen (📄 + 🧠):

- 📄 Cassandra historically didn’t clean up hint files for “orphan nodes” (nodes no longer in the ring). (📄)
- 📄 CASSANDRA-16815 describes how host replacement can create orphan hint files for host IDs that no longer exist; these are never dispatched and consume disk. (📄)

Why large clusters make it worse (📄):

- 📄 `hinted_handoff_throttle` is reduced proportionally to the number of nodes in the cluster. Default 1024 KiB/s per delivery thread. (📄 from `cassandra.yaml` docs)
- 📄 `transfer_hints_on_decommission` is enabled by default and can delay decommission when coupled with strict throttle. (📄 from `cassandra.yaml` docs)

Ops takeaway (🧠):

- If you run large fleets, “hints are small” is a dangerous assumption. Hint backlogs can become *multi-terabyte* if automation runs continuously and never cleans orphan state.

Tiny worked example (💭): how “days” can happen

Assume a decommission needs to transfer **2 TiB** of hints (mostly orphan) under an effective transfer rate of **5 MiB/s** (after cluster-size scaling and operational overhead):

- \(2 \text{ TiB} \approx 2{,}097{,}152 \text{ MiB}\)
- \(2{,}097{,}152 / 5 \approx 419{,}430 \text{ s} \approx 116 \text{ hours} \approx 4.8 \text{ days}\)

That’s the “stuck forever” feeling Uber described (📄), even though the system is technically still making progress.

### 5.2 Decommission / bootstrap observability: why “expose state” is a force multiplier

In simple terms: **if Cassandra doesn’t expose a “phase + progress” signal, your control plane can’t safely automate**. It can’t tell the difference between “slow but healthy” and “wedged forever,” so automation pauses and humans babysit.

```mermaid
flowchart TD
  Start["Start operation\n(decommission or bootstrap)"] --> Phase["Phase progresses"]
  Phase -->|"Streaming ranges"| Streaming["STREAMING"]
  Phase -->|"Transferring hints"| Hints["TRANSFER_HINTS"]
  Phase -->|"Finalizing metadata"| Finalize["FINALIZE"]
  Streaming --> Done["DONE"]
  Hints --> Done
  Finalize --> Done

  Streaming -->|"intermittent error\n(e.g., concurrent rolling restart)"| Error["ERROR"]
  Hints -->|"intermittent error"| Error
  Finalize -->|"intermittent error"| Error

  Error -->|"Control plane needs:\nstate + progress + error code"| Decide["Retry / rollback /\nrestart node /\nalert human"]
```

Uber’s control-plane problem (📄):

- Decommission/bootstrap may error out intermittently (e.g., collisions with rolling restarts).
- Without explicit state exposure (JMX), the control plane can’t tell whether Cassandra is progressing or wedged, so it blocks “forever.” (📄)

🧠 A general pattern:

- Any long-running state machine (bootstrap, decommission, streaming) needs:
  - **observable phase/state**
  - **monotonic progress metric**
  - **timeout + retry semantics**
  - **idempotent recovery actions**

Uber implemented the first part by exposing state via JMX (📄), enabling the rest in the orchestrator.

### 5.3 LWT internals (Paxos) and why topology churn breaks it

In simple terms: **LWT is “Paxos among the replicas for this partition.”** If one node has a different view of token ownership/pending ranges during replacement, the coordinator can pick the “wrong” participants or see contradictory responses—showing up as LWT errors even though most nodes are fine.

```mermaid
sequenceDiagram
  participant App as App
  participant C as Coordinator
  participant R1 as Replica 1
  participant R2 as Replica 2
  participant R3 as Replica 3

  App->>C: UPDATE ... IF ... (pk=user:42)
  Note over C: Coordinator must know correct replica set
  C->>R1: Prepare(ballot=7)
  C->>R2: Prepare(ballot=7)
  C->>R3: Prepare(ballot=7)
  R1-->>C: Promise
  R2-->>C: Promise
  R3-->>C: Promise
  C->>R1: Propose(value=v)
  C->>R2: Propose(value=v)
  C->>R3: Propose(value=v)
  R1-->>C: Accept
  R2-->>C: Accept
  R3-->>C: Accept
  C->>R1: Commit
  C->>R2: Commit
  C->>R3: Commit
  C-->>App: Success
```

🧠 How Cassandra LWT works (high-level):

- For a single partition key, replicas run a Paxos round to agree on the update if condition holds.
- Each LWT touches multiple replicas; it depends on consistent replica membership/range metadata.

What goes wrong under inconsistent topology (🧠, tied to Uber’s story):

- If one node thinks there are two pending range movements and others think there is one (📄), different nodes might disagree on:
  - who owns the range now,
  - who should participate in Paxos,
  - which endpoints are “pending” vs “current”.
- Gossip DNS failure on the replacement node can poison its view of cluster state (📄), creating exactly that divergence.

Tiny worked example (💭): “one node sees two movements”

During a replacement, suppose the cluster is moving token range `t=40` ownership from leaving node `N1` to replacement node `N2`.

| Node | View of pending range movements for token 40 |
|---|---|
| `X` (culprit) | **2** movements pending (inconsistent) |
| `Y, Z, ...` (majority) | **1** movement pending (expected) |

📄 Uber reports they saw this exact shape (only one node believed there were two movements) and traced it to a gossip exception caused by DNS resolution failure while `N2` kept resolving `N1` long after joining.

### 5.4 Repair internals: Merkle trees and why “repair is like compaction”

🧠 Repair algorithm (conceptual):

1. Each replica builds a Merkle tree over token subranges for a table.
2. Compare hashes; if mismatch, descend until you isolate differing ranges.
3. Stream missing partitions/rows.

Small worked example (💭):

- Token range split into 4 subranges: `r0..r3`.
- Replica A hashes: `[h0,h1,h2,h3]`, replica B: `[h0,h1,hX,h3]` ⇒ only `r2` differs ⇒ stream `r2`.

Why “like compaction” (📄 + 🧠):

- 📄 Uber’s claim: repair should be integral and continuous, like compaction, not a human-run periodic batch job.
- 🧠 Compaction is a background, always-on maintenance loop with its own scheduling, history, and load control. Repair fits the same operational shape:
  - continuous, incremental work,
  - rate limited,
  - aware of topology changes,
  - resilient to transient failures.

Auto Repair evidence (📄):

- 📄 Cassandra’s Auto Repair orchestrates repair in-process, tracks progress in `system_distributed.auto_repair_history`, splits ranges, retries, and starts automatically. (📄)

## 6. Scaling & performance math

### 6.1 Why small failure rates become huge toil

📄 Uber’s blog gives a concrete example:

- If node replacement succeeds 95% of the time, that’s 5 failures per 100.
- If 500 nodes are replaced per day, that’s 25 manual interventions/day (roughly “2 engineers dedicated”). (📄)

🧠 Generalizing:

- Manual toil/day = replacements/day × (1 − success rate)
- At fleet scale, the only acceptable steady-state is “almost zero” failure rate with automatic recovery.

### 6.2 Hints backlog time under throttle (hypothetical)

💭 Suppose a decommission must transfer 2 TB of (mostly orphan) hints.

- If effective throttle is 5 MiB/s (after scaling down with cluster size and per-thread limits), time is:
  - \(2 \text{ TB} \approx 2{,}048{,}000 \text{ MiB}\)
  - \(2{,}048{,}000 / 5 \approx 409{,}600 \text{ s} \approx 114 \text{ hours} \approx 4.7 \text{ days}\)

This matches the “multiple days” stuck behavior Uber described (📄) and motivates dynamic throttle + cleanup.

## 7. Design decisions & alternatives

### 7.1 Purge orphan hints vs disable hints transfer on decommission

- 📄 Cassandra exposes `transfer_hints_on_decommission` (default true). (📄)
- 🧠 Disabling transfer may speed decommission but increases inconsistency risk for writes that only exist as hints (especially if repair is also slow).
- 📄 Uber chose to purge orphan hints and tune throttle rather than turning hints off. (📄)

### 7.2 External repair orchestration vs in-database orchestration

| Approach | Pros | Cons |
|---|---|---|
| **External repair tool** | Can be independent and centralized | Becomes another control plane to run; failure modes at scale; needs cluster metadata + auth everywhere |
| **In-Cassandra scheduler (Auto Repair)** | 📄 Lower operational overhead; uses replicated tables for history; starts automatically | Still needs careful tuning; bugs affect the DB itself; upgrade complexity |

Uber’s direction aligns with the in-database scheduler approach (📄).

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| **Decommission stuck transferring hints** | Decommission phase metrics + hint dir size | Node replacement blocks; capacity planning impacted | Purge orphan hints; increase hinted-handoff throttle; retry decommission | Enable automatic hints cleanup where available (📄: `auto_hints_cleanup_enabled` exists); monitor hints backlog |
| **Bootstrap/decommission “stuck forever” due to hidden errors** | JMX-exposed bootstrap/decommission state (Uber added) (📄) | Automation deadlocks | Control plane can decide to retry/rollback/restart | Always expose explicit state machines, not just logs |
| **LWT error spikes during replacement** | LWT error metrics; alert on “pending range” anomalies | Business impact for conditional updates | Restart culprit node; fix gossip error handling (📄) | Avoid concurrent replacements; improve gossip robustness; validate DNS assumptions |
| **Repair too slow → data resurrection/inconsistency** | Repair duration SLOs; inconsistency signals | Stale/deleted data returns; correctness issues | Auto repair scheduler; split ranges; retries (📄) | Treat repair like compaction: continuous, rate-limited, tracked |

## 9. Critical evaluation

- **Strengths**
  - 📄 Uber’s improvements are “boringly correct”: fix the real operational mechanics (hints, state visibility, repair scheduling) rather than adding more control-plane complexity.
  - 🧠 They identify scale effects (throttle ∝ 1/cluster_size) that don’t show up in small clusters.
- **Weaknesses / open questions**
  - 🧠 Uber mentions improving Cassandra and “ecosystem” but doesn’t detail upstreaming status; when you carry patches, upgrade burden becomes a risk.
  - 🧠 Purging orphan hints is correct, but you must ensure you never delete hints still needed for consistency (requires precise “orphan” definition).
  - 🧠 LWT issues rooted in gossip + DNS highlight a general hazard: control-plane dependencies (DNS, service discovery) can break correctness, not just availability.

## 10. Interview angle (Staff / Principal)

### How to present this design in an interview

- Frame “operating Cassandra at scale” as a **systems reliability engineering** problem.
- Use the three pillars from the blog:
  - **replace** (hints + throttle + state visibility),
  - **LWT** (topology consistency + gossip),
  - **repair** (continuous scheduler + history tables).
- Emphasize the engineering pattern: *make long-running workflows observable and idempotent, then automate recovery*.

### Follow-up questions with model answers

- **Q: Why do hints cause decommission to stall?**  
  **A:** 📄 Hints are stored as files; orphan hints can accumulate to terabytes. Decommission transfers hints and is throttled (`hinted_handoff_throttle` scales down with cluster size), so large backlogs can take days.

- **Q: Why does repair matter if we have hints?**  
  **A:** 📄 Cassandra docs state hints are best-effort and do not guarantee eventual consistency; repair is the anti-entropy mechanism that reconciles replicas reliably.

- **Q: How can a DNS issue break LWT?**  
  **A:** 📄 Uber saw gossip exceptions from DNS resolution failure while the replacement node kept resolving the leaving node. 🧠 If that causes one node’s topology/range metadata to diverge, Paxos participants may not agree, producing LWT errors.

- **Q: What’s the “Staff-level” insight here?**  
  **A:** The system’s limiting factor is *operational correctness at scale*: missing visibility and non-idempotent workflows create runaway toil. Fixing those unlocks compounding reliability.

### Common mistakes

- Treating ops bugs as “edge cases” and not prioritizing them; at fleet scale they become the primary workload.
- Running repair as an ad-hoc human-run job instead of a schedulable, observable maintenance loop.
- Ignoring how “cluster size” changes the meaning of defaults (like throttles).

## 11. Key insights & reusable patterns

- **Scale turns “rare” into “constant.”** Design ops for near-perfect automation.
- **Expose state, not just logs.** Control planes need explicit phases and progress.
- **Maintenance loops belong inside the database** when external orchestration becomes the reliability bottleneck (repair-as-compaction).

## 12. Common misconceptions

- **“Hints guarantee eventual consistency.”**  
  📄 Cassandra docs explicitly say hints are best-effort; anti-entropy repair is the eventual-consistency mechanism.

- **“LWT is unreliable by nature.”**  
  📄 Uber’s experience shows operational/topology edge cases can cause LWT error spikes; fixing the underlying cause removed recurring incidents.

## 13. Revision cheat sheet

- Hints: coordinator stores mutation blobs when replica is down; throttle defaults to 1024 KiB/s and scales down with cluster size.
- Orphan hints + decommission transfer can turn node replacement into multi-day workflows.
- Replacement uses `-Dcassandra.replace_address_first_boot`; topology churn + gossip divergence can break LWT.
- Repair: anti-entropy; treat it like compaction with in-Cassandra scheduler + replicated history tables.

## 14. Self-test questions

1) Why do orphan hints disproportionately hurt large clusters?  
<details><summary>Answer</summary>
Because the hinted-handoff throttle is reduced proportionally to the number of nodes in the cluster (per Cassandra docs). Large clusters therefore transfer hints more slowly, so multi-terabyte orphan hint backlogs can take days during decommission.
</details>

2) What does `-Dcassandra.replace_address_first_boot` do?  
<details><summary>Answer</summary>
It tells a new node to replace a dead node’s address on first boot; Cassandra starts it in a “hibernate” state, bootstraps data, and then marks it up. Progress can be monitored via `nodetool netstats`.
</details>

3) Why can topology inconsistency surface as LWT errors?  
<details><summary>Answer</summary>
LWT uses Paxos and depends on a consistent view of which replicas own the partition’s range. If one node’s gossip/range metadata diverges (e.g., due to DNS/gossip bugs during replacement), Paxos participants may disagree, leading to errors/timeouts.
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Title + date | “How Uber Optimized Cassandra Operations At Scale” (Jul 20, 2023). | Header `Source`; throughout. |
| Introduction | Uber runs Cassandra as a service for low-latency DB interactions; scale is millions QPS + PBs. | `📰 The blog in plain English` (intro paragraphs); `2. The problem` (context). |
| Introduction (incremental changes) | Small incremental changes compound into reliability at scale. | `📰 The blog in plain English` (structure + conclusion); `11. Key insights & reusable patterns`. |
| Summary (two halves) | Blog split: (1) architecture summary, (2) production challenges + fixes. | `📰 The blog in plain English` (blog structure); section flow `2–8`. |
| A Managed Service (responsibility #1) | Implement new Cassandra features and contribute back. | `📰 The blog in plain English` (managed service responsibilities); `9. Critical evaluation` (upstreaming risk). |
| A Managed Service (responsibility #2) | Integrate with control plane, config management, observability, alerts. | `📰 The blog in plain English` (architecture summary); `5.2` (JMX/state visibility). |
| A Managed Service (responsibility #3) | Critical bug fixes + community contributions. | `📰 The blog in plain English` (responsibilities); `4.2` + `5.3` (gossip fix). |
| A Managed Service (responsibility #4) | One-stop shop managed Cassandra for app teams. | `📰 The blog in plain English` (managed service framing); `2. The problem` (service responsibilities). |
| A Managed Service (responsibility #5) | 99.99% availability + 24/7 support. | `📰 The blog in plain English`; `2. The problem` (requirements). |
| A Managed Service (responsibility #6) | Data modeling guidance for partner teams. | `📰 The blog in plain English` (responsibilities list). |
| A Managed Service (responsibility #7) | Best practices guidance for Cassandra use. | `📰 The blog in plain English` (responsibilities list). |
| Scale (bullet: tens of millions QPS) | Throughput at “tens of millions of queries/sec.” | `📰 The blog in plain English` (scale bullets); `2. The problem` (context). |
| Scale (bullet: PBs) | Petabytes of data. | `📰 The blog in plain English` (scale bullets); `2. The problem`. |
| Scale (bullet: tens of thousands nodes) | Tens of thousands of Cassandra nodes. | `📰 The blog in plain English`; `2. The problem`. |
| Scale (bullet: thousands of keyspaces) | Thousands of unique keyspaces. | `📰 The blog in plain English` (scale recap). |
| Scale (bullet: hundreds of clusters, 6–450 nodes) | Hundreds of clusters ranging 6–450 nodes. | `📰 The blog in plain English` (scale bullets). |
| Scale (bullet: multi-region) | Spans across multiple regions. | `📰 The blog in plain English` (architecture summary); `2. The problem`. |
| Architecture (high level) | Multi-region cluster with replicated data; orchestration via Odin. | `📰 The blog in plain English` (architecture summary); `3. The solution at a glance` (diagram). |
| Cassandra Framework | Odin-powered in-house framework for one-click lifecycle ops (seed selection, rolling restart, replacement, decommission, nodetool, etc.). | `📰 The blog in plain English` (architecture bullets); `2. The problem` (previous architecture). |
| Cassandra Client | Forked Go/Java clients; service discovery contact points; extra observability like query fingerprints and DDL/DML mapping. | `📰 The blog in plain English` (clients + observability). |
| Service Discovery | Framework notifies discovery on node state changes; apps use discovery first. | `📰 The blog in plain English` (service discovery bullets); `3. The solution at a glance` (SD node). |
| Workloads | Workloads vary; commonality is heavy use of TTL. | `📰 The blog in plain English` (workloads + TTL); `📖 Keywords` (TTL). |
| Challenges at Scale (overview) | Growing service hit significant reliability challenges. | `2. The problem`; `4. How it works — step by step`. |
| Unreliable Node Replacement (reasons) | Node replacement due to hardware failures, fleet optimization, sometimes topology/DR changes. | `📰 The blog in plain English` (node replacement section); `2. The problem`. |
| Unreliable Node Replacement (symptoms) | Decommission stuck forever; add-node intermittent failure; data inconsistency. | `2. The problem` (symptoms list); `4.1` + `5.1–5.2`. |
| Replacement math example | 95% success + 500/day ⇒ 25 manual ops/day (~2 engineers). | `6.1 Why small failure rates become huge toil`; also retold in `📰 The blog in plain English`. |
| Issues Due to Cassandra Hints | Cassandra didn’t purge orphan hints; decommission transfers them; can grow to TBs; throttle inversely proportional to nodes ⇒ days. | `4.1 Node replacement`; `5.1 Hints`; `6.2` (math). |
| Hints fixes | Purge orphan hints; dynamically adjust `hinted_handoff_throttle_in_k` to finish in hours. | `📰 The blog in plain English` (node replacement fixes); `4.1` + `5.1`. |
| Missing visibility (JMX) | Control plane can’t probe decommission/bootstrap state; improved code path to expose state via JMX. | `📰 The blog in plain English` (JMX change); `4.1` + `5.2`. |
| Replacement outcome | Replacement became 99.99% reliable, median time reduced, can replace tens of thousands of nodes in weeks. | `📰 The blog in plain English` (outcome); `2. The problem` (why necessary). |
| LWT error rate section | Higher LWT errors every other week; belief LWT unreliable. | `📰 The blog in plain English` (LWT story); `4.2` + `12. Common misconceptions`. |
| LWT suspected cause | More than one pending range, possibly concurrent replacements. | `4.2 Replacement and LWT`; `5.3` (why pending ranges matter). |
| LWT finding | Only one node saw two token range movements; added metric/alert to capture culprit logs. | `📰 The blog in plain English` (finding); `4.2` (what Uber observed). |
| Gossip DNS exception + root cause | Replacement node keeps resolving leaving node hostname; DNS failure leaves caches out of sync; restart is only immediate solution. | `📰 The blog in plain English` (root cause); `4.2` + `5.3` (mechanics + example). |
| Gossip fix outcome | Improved gossip error handling; issue not seen for ~12 months. | `📰 The blog in plain English`; `4.2`. |
| Repair is Like Compaction (motivation) | Data inconsistency / resurrection due to sluggish repairs. | `📰 The blog in plain English` (repair story); `4.3`. |
| Repair design | Repair scheduler thread pool; replicated table under `system_distributed`; orchestrates, splits ranges, retries, concurrent repairs, auto-runs. | `📰 The blog in plain English`; `4.3`; `5.4 Repair internals`. |
| Repair outcome | Reduced control-plane dependency; p99 repair duration: tens of days → under single-digit days. | `📰 The blog in plain English`; `TL;DR`; `4.3`. |
| Conclusion | Incremental changes stabilize the fleet; next part will cover taking reliability further. | `📰 The blog in plain English` (conclusion); `Access notes` (next part not linked). |
| Header image attribution | Header image has CC BY 2.0 attribution. | Not operationally relevant; source acknowledged via `Source` link and `References`. |

## References

- 📄 Uber Engineering: [How Uber Optimized Cassandra Operations At Scale](https://www.uber.com/us/en/blog/how-uber-optimized-cassandra-operations-at-scale/)
- 📄 Apache Cassandra docs: [Hints](https://cassandra.apache.org/doc/latest/cassandra/managing/operating/hints.html)
- 📄 Apache Cassandra docs: [`cassandra.yaml` configuration](https://cassandra.apache.org/doc/latest/cassandra/managing/configuration/cass_yaml_file.html)
- 📄 Apache Cassandra docs: [Topology changes (add/replace/remove)](https://cassandra.apache.org/doc/latest/cassandra/managing/operating/topo_changes.html)
- 📄 Apache Cassandra docs: [Auto Repair](https://cassandra.apache.org/doc/latest/cassandra/managing/operating/auto_repair.html)
- 📄 ASF Jira: [CASSANDRA-16815 orphan hints cleanup](https://issues.apache.org/jira/browse/CASSANDRA-16815)

