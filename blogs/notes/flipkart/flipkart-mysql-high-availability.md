# MySQL High Availability (Altair at Flipkart) — Explained

> **Source:** [MySQL High Availability](https://blog.flipkart.tech/mysql-high-availability-5f71838f19e1) · Flipkart Tech · Sep 27, 2023
> **Concept:** 05-databases-storage-and-caching
> **Related sources used:** none
> **Access notes:** direct fetch was blocked (403), so the text was read in a browser from the live page; images not captured, diagrams recreated from text. The “Stats as of Sept’23” image is referenced by the post but its numbers are not present in the cached text, so this note cannot repeat those stats.
> **Reading time:** ~45 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: Flipkart runs thousands of microservices across domains like order management, supply chain, logistics, and seller systems. Many logistics and supply-chain data models are relational and transactional, so MySQL is heavily used for durability and transactional guarantees.

📄 From the source: As Flipkart moved from on-prem data centers → private cloud → hybrid cloud, teams initially ran their own MySQL clusters. Operational work (maintenance, tuning, security/auditing/compliance, and reliability best practices) varied widely by team skill and bandwidth. This becomes especially painful during traffic spikes like Flipkart’s Big Billion Days (BBD) and festival sales.

📄 From the source: Flipkart built **Altair**, a homegrown “Managed MySQL as a Service”, so developers spend less time on database operations and more time on product work. This article focuses specifically on Altair’s **High Availability (HA)** solution: keeping MySQL clusters reliable with minimal downtime.

📄 From the source: The post defines HA as the ability to operate continuously without failing for a specific period, meeting agreed SLAs. Since 100% uptime is hard, many organizations aim for “five nines” (99.999%) availability.

📄 From the source: Why it matters: if a critical service like a warehouse service goes down during a sale, order management can’t trust inventory counts, warehouse resources get misused, dispatch gets delayed, deliveries slip, and business impact can be large.

📄 From the source: In Altair, most MySQL clusters use a **primary–replica** setup:
- The **primary** accepts writes (and can also serve reads).
- **Replicas** serve reads and **asynchronously replicate** from the primary.

📄 From the source: The primary must stay highly available for the cluster to accept writes. When the primary fails (hardware, power, network, or planned maintenance like OS upgrades/patching), Altair should:
- Detect the failure
- Avoid false positives (don’t fail over due to a transient blip)
- Promote a replica to primary (**failover**)
- Ensure clients find the new primary (**service discovery**)
- **Fence** the old primary (stop it from accepting writes again)
- Mitigate **split brain** (two primaries accepting writes)

📄 From the source: The post breaks failover into steps:
- Failure Detection
- Detecting false positives
- The fail-over
- Service Discovery
- Fencing the old primary

📄 From the source: Failure detection uses three components:
- **Agent**: a daemon that runs alongside the MySQL process, collects instance health metrics (MySQL process state, disk usage, replication status/lag), and sends health updates to a monitor every 10 seconds.
- **Monitor**: a Go microservice that acts as a gateway to ZooKeeper. Each monitor oversees a subset of MySQL nodes. It writes health events (from agents) into ZooKeeper every ~10 seconds, compares new vs previous health, detects failures/breaches (disk usage, replication lag, etc.), and notifies the orchestrator.
- **Orchestrator**: checks for false positives and triggers recovery when failure is “guaranteed”.

📄 From the source: False positives matter because MySQL async replication failover can cause downtime and data loss. A naive “ping primary once (or N times)” approach either triggers wrong failovers (intermittent network issues, restarts) or delays real recovery.

📄 From the source: Altair’s orchestrator performs “deep health checks” such as:
- State of the underlying VM
- Whether a replica can connect to the primary
- Whether the MySQL primary is reachable

📄 From the source: Their rule of thumb (from the diagram caption): MySQL is considered **up** if the orchestrator can connect to the primary **or** if a replica can connect to the primary.

📄 From the source: Failover itself is implemented as a recovery workflow where each step is an individual executable task. On detecting primary failure, orchestrator executes a failover job with steps:
- Pause monitoring (avoid conflicting signals during recovery)
- Replica lag catch-up (wait for SQL thread to apply logs)
- Update `read_only` on the primary for planned failovers (skip if the primary is unreachable)
- Stop the primary (to avoid split brain; details later)
- Promote the replica (new primary)
- Update DNS to point the “primary” hostname to the promoted replica’s IP

📄 From the source: Service discovery in Altair is DNS-based. Clients find the primary via DNS resolving to an IP. After failover, Altair updates DNS so clients can redirect writes to the new primary (the post notes clients don’t need to restart in the normal case).

📄 From the source: The “split brain problem” is when two nodes accept writes (two primaries). It happens when failover can’t cordon off the old primary before promoting a replica. Split brain often involves network partitions across fault domains.

📄 From the source: When a network partition causes split brain, you can’t have both consistency and availability (CAP theorem). With async replication, MySQL can’t guarantee consistency during network failure. If you choose availability, you may promote a new primary to keep writes available, accepting the risk of inconsistent data.

📄 From the source: Why prevent split brain: in e-commerce, writes might split between two databases, so a user could place an order but not fetch it later; reconciliation becomes hard. The post cites GitHub’s Oct 21, 2018 incident: connectivity was restored in 43 seconds, but reconciling split writes took 24 hours and 11 minutes.

📄 From the source: Altair’s mitigation: the failover job tries to stop the old primary before promotion. If it can’t stop it, it proceeds to promote the replica anyway (to restore availability).

📄 From the source: For partitions where the primary’s state is **indeterminate**, Altair pauses the failover job automatically and **notifies clients to stop their applications**. Then the job is resumed to promote the replica and update DNS. Clients restart apps so connections point to the newly promoted primary.

📄 From the source: The post then walks through failure scenarios:
- **Node failure**: node dies; monitor misses three consecutive agent updates; monitor marks unhealthy after 30s; monitor notifies orchestrator; orchestrator validates and triggers recovery.
- **MySQL failure**: MySQL process fails; agent reports MySQL state; monitor sees node up but MySQL down; monitor notifies orchestrator; orchestrator validates and triggers recovery.
- **Network partition primary ↔ replicas**: not a candidate for triggering failover.
- **Network partition control plane ↔ primary**: multiple sub-cases:
  - Orchestrator partitioned from primary (monitor still gets agent updates): orchestrator’s ping checks fail; it may promote a replica (if not partitioned from orchestrator) and ensures old primary is fenced before promoting.
  - Monitor partitioned from primary: monitor misses agent updates and notifies orchestrator; orchestrator sees node and MySQL healthy and treats it as a false positive.
  - Orchestrator and monitor partitioned from primary: monitor misses updates and triggers; similar to orchestrator-partitioned case.

📄 From the source: Highlights:
- Prevent split brain by ensuring cordoning off dead primary before promotion.
- Scale monitoring horizontally as clusters grow.

📄 From the source: Altair has detected and recovered from **500+ primary failovers**. They note a limitation: preventing split brain currently requires coordination with applications to cordon off the “dead” primary; more work is in progress to fully control it from the platform.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Altair | Flipkart’s homegrown managed MySQL service (“MySQL as a Service”) that operates clusters and automates HA workflows. |
| High Availability (HA) | Keeping the MySQL write path available with minimal downtime, measured against an SLA. |
| SLA / SLO | Reliability target (e.g., uptime) the system is expected to meet; the blog uses SLA language for HA. |
| Five nines (99.999%) | Availability target commonly used for critical systems, equivalent to ~5.26 minutes downtime/year. |
| MySQL primary | The node that accepts writes (and can also serve reads) in a primary–replica setup. |
| MySQL replica | A node that replays changes from the primary and typically serves read traffic. |
| Asynchronous replication | Replication where the primary commits without waiting for replicas to acknowledge, enabling data loss on failover. |
| Binary log (binlog) | MySQL’s append-only log of changes; replicas pull and replay it to replicate primary writes. |
| Replication lag | Delay between the primary committing a write and a replica applying it; affects data loss on failover. |
| SQL thread | Replica component that applies replicated events; Altair waits for it to catch up during failover. |
| Failover | Promoting a replica to primary after primary failure so the cluster accepts writes again. |
| Promotion | The act of turning a replica into the primary (writeable) node. |
| `read_only` | MySQL setting that prevents most writes; Altair uses it during planned failovers when the primary is reachable. |
| Planned failover | Failover done during maintenance where the primary is reachable and can be gracefully made read-only. |
| Unplanned failover | Failover due to crashes/partitions where the primary may be unreachable, so graceful steps can be skipped. |
| Health signal | Periodic status information (process state, disk, replication lag) used to decide if a node is healthy. |
| Agent (Altair) | Daemon on the MySQL node that collects and reports health metrics every 10 seconds. |
| Monitor (Altair) | Go microservice that receives agent updates, writes to ZooKeeper, detects breaches, and alerts orchestrator. |
| Orchestrator (Altair) | Control-plane service that validates failures (deep checks) and runs the failover workflow tasks. |
| ZooKeeper | Coordination/metadata store used as the monitor’s backend for health events (gateway pattern in the blog). |
| Service discovery (DNS-based) | Clients find the primary by resolving a hostname; Altair updates DNS to redirect writes after failover. |
| DNS TTL | How long clients/caches keep a DNS answer; affects how quickly traffic moves to the new primary. |
| Connection pool | Long-lived client connections that might keep talking to the old primary even after DNS changes. |
| Fault domain | A boundary (rack/zone/DC) within which failures correlate; partitions across domains can cause split brain. |
| Network partition | Loss of network connectivity between components (primary/replicas/control-plane), creating partial views. |
| Split brain | Cluster state where two nodes accept writes (two primaries), causing diverging histories. |
| Fencing | Preventing the old primary from accepting writes (e.g., stopping mysqld, revoking network access). |
| CAP theorem | Under partition, you must trade off between consistency and availability; the blog frames split brain with CAP. |
| False positive | Mistakenly concluding the primary is failed when it’s not (e.g., intermittent network issues). |
| Control plane | Altair services (monitor/orchestrator) that manage the cluster, distinct from the MySQL data plane. |
| Big Billion Days (BBD) | Flipkart’s major sale event with heavy traffic, increasing the cost of downtime. |
| Cordon off | Operationally isolate a node/service so it cannot serve writes, used in the blog for split-brain prevention. |

## TL;DR (5 bullets max)

- **Altair** is Flipkart’s managed MySQL platform; this post explains how it automates HA for primary–replica MySQL clusters.
- **Failure detection** is agent-based (10s health pings) feeding monitors (Go) and ZooKeeper; the **orchestrator** validates failures to avoid false positives.
- **Failover** is a task-based workflow: pause monitoring, catch up replica, (optionally) set old primary read-only, stop old primary, promote replica, update DNS.
- **Split brain** is the hard part under network partitions; Altair tries to stop/fence the old primary, and in indeterminate partitions it pauses and coordinates with apps.
- With this architecture, Altair reports **500+ primary failovers** handled; remaining work is reducing reliance on app coordination for fencing.

## 1. Prerequisites — concepts you need first

### 1.1 MySQL primary–replica replication (and what “async” really means)

**What it is:** One MySQL node (primary) accepts writes and records them in a log; replicas copy that log and replay it to stay (eventually) consistent.

**Why it matters here:** Altair’s HA story is fundamentally “detect primary failure, pick the best replica, promote it”. The catch is: replicas can be behind.

**How it works (tiny worked example):**
- 💭 Assumption / hypothetical: Primary commits transaction `T100` at binlog position 8,000, then `T101` at 8,200.
- Replica `R1` has fetched both events but has applied only up to 8,000 because its SQL thread is slower.
- If primary dies now and you promote `R1`, the cluster loses `T101` (data loss) unless `R1` catches up first.

🧠 Engineering knowledge: In classic MySQL replication, replicas use an I/O thread to fetch binlog events into a relay log and an SQL thread to apply them. Async means the primary’s commit does not wait for replicas to apply (or even receive) the event.

### 1.2 Failover vs switchover (planned vs unplanned) and why `read_only` shows up

**What it is:** A planned switchover happens when the old primary is reachable; an unplanned failover happens when it’s not.

**Why it matters here:** The blog says Altair sets `read_only` on the primary only for planned failovers, but skips it when the primary is unreachable.

**How it works (tiny worked example):**
- Planned: set old primary `read_only=ON` → no new writes arrive → replicas can catch up → promote a replica safely.
- Unplanned: can’t reach old primary → you can’t stop new writes at the source → you must prioritize restoring write availability by promoting a replica, then fence later (if possible).

🧠 Engineering knowledge: `read_only` blocks most writes but not all (e.g., users with SUPER privileges in older MySQL versions). Platforms often combine it with network-level controls for stronger fencing.

### 1.3 Replication lag and “catch-up” during failover

**What it is:** Replication lag is the gap between “latest primary commit” and “latest replica apply”.

**Why it matters here:** The Altair workflow explicitly has a “replica lag catchup” step before promotion.

**How it works (tiny worked example):**
- 💭 Assumption / hypothetical: Replica is 2 seconds behind and has 200 events queued.
- Catch-up means waiting for the replica’s SQL thread to apply those 200 events so the promoted primary is as fresh as possible.
- Tradeoff: waiting reduces data loss but increases downtime.

### 1.4 DNS-based service discovery (and the TTL gotcha)

**What it is:** Clients connect to `primary.<cluster>.internal` and rely on DNS to map it to a node’s IP.

**Why it matters here:** Altair’s cutover mechanism is “update DNS to new primary IP”.

**How it works (tiny worked example):**
- 💭 Assumption / hypothetical: DNS TTL is 30 seconds.
- At `t=0`, DNS points to old primary `10.0.0.10`.
- At `t=5s`, failover updates DNS to new primary `10.0.0.11`.
- Some clients still use the old IP until their cache/TTL expires or they reconnect.

🧠 Engineering knowledge: Many client stacks cache DNS longer than the record TTL, and connection pools keep TCP connections open, bypassing DNS refresh. This is why “clients don’t need restarts” is only true if clients retry/connect often enough, or if the platform forces connection churn.

### 1.5 Network partitions and split brain (CAP in one paragraph)

**What it is:** A partition is when parts of the system can’t talk. Split brain is a specific bad outcome where both old and new “primaries” accept writes, creating divergent histories.

**Why it matters here:** The blog’s core HA challenge is fencing the old primary before/while promoting the new one, even under partitions.

**How it works (tiny worked example):**
- Partition separates old primary from the control plane and/or replicas.
- Control plane can’t tell if old primary is dead or just unreachable.
- If you promote a replica to keep availability, you risk the old primary still accepting writes for some clients → split brain.

### 1.6 Fencing (what it means operationally)

**What it is:** A guarantee (or best-effort) that the old primary cannot accept writes anymore.

**Why it matters here:** Without fencing, promoting a replica can create split brain.

**How it works (tiny worked example):**
- Best-effort: stop `mysqld` on old primary via SSH/service manager.
- Stronger: cut network access to MySQL port from the app subnets, or power off the VM (“STONITH”: Shoot The Other Node In The Head).
- The blog’s workflow includes “Stopping primary” as its fencing step.

## 2. The problem

📄 From the source: Flipkart teams historically managed their own MySQL clusters. That created inconsistent operational quality (tuning, security/audit/compliance, best practices) and a large time cost.

📄 From the source: Under peak load events (BBD, festival season), downtime has larger business blast radius.

📄 From the source: Altair needs an HA solution for primary–replica MySQL clusters that:
- Detects true primary failures quickly
- Avoids false positives
- Performs reliable failover (promotion + catch-up)
- Provides service discovery so writers can find the new primary
- Fences the old primary to avoid split brain
- Handles network partitions and fault-domain failures
- Can be automated (manual vs automatic depends on SLA requirements)

🧠 Engineering knowledge: In async replication, the “perfect” HA solution is impossible: you must choose between faster recovery and lower data loss, and you must decide how strong fencing must be (best-effort vs hard guarantee).

## 3. The solution at a glance

```mermaid
flowchart TD
  subgraph DataPlane["MySQL cluster (data plane)"]
    P["Primary MySQL node (writes + reads)"]
    R1["Replica 1 (reads)"]
    R2["Replica 2 (reads)"]
    P -->|"async replication (binlog)"| R1
    P -->|"async replication (binlog)"| R2
  end

  subgraph HostAgents["Node-local agents"]
    A1["Agent on primary"]
    A2["Agent on replica 1"]
    A3["Agent on replica 2"]
  end

  subgraph ControlPlane["Altair control plane"]
    M["Monitor (Go)"]
    ZK["ZooKeeper (health state)"]
    O["Orchestrator (recovery)"]
    DNS["DNS (service discovery)"]
  end

  A1 -->|"health update every 10s"| M
  A2 -->|"health update every 10s"| M
  A3 -->|"health update every 10s"| M
  M -->|"write/compare health events"| ZK
  M -->|"failure notification"| O
  O -->|"run failover tasks"| P
  O -->|"promote replica"| R1
  O -->|"update primary hostname → new IP"| DNS
```

In one sentence: 📄 From the source: Altair uses per-node agents to feed health into monitors and ZooKeeper; an orchestrator validates failures (deep checks) and runs a task workflow to catch up and promote a replica, then updates DNS so writers reach the new primary—while trying to fence the old primary to prevent split brain.

## 4. How it works — step by step

We’ll trace one concrete running example end-to-end.

### Running example: `orders-db` cluster

💭 Assumption / hypothetical (names/IPs for explanation):
- Cluster name: `orders-db`
- Primary hostname clients write to: `orders-db-primary.mysql.altair.internal`
- Old primary `P1` IP: `10.0.0.10`
- Replicas: `R1 (10.0.0.11)`, `R2 (10.0.0.12)`
- Agent period: 10s (📄 from the source)

### 4.1 Normal operation

1. App resolves `orders-db-primary.mysql.altair.internal` → `10.0.0.10` (P1).
2. App writes `INSERT order_id=123` to P1.
3. P1 commits and emits binlog events.
4. R1/R2 asynchronously fetch and apply the events.
5. Each node’s agent reports health every 10 seconds to a monitor (process up/down, disk usage, replication lag, etc.).
6. Monitor writes/updates health state in ZooKeeper and watches for state changes.

### 4.2 Detecting a primary failure (node failure case)

📄 From the source: The monitor marks a node unhealthy after missing three consecutive agent updates (~30s).

1. At `t=0`, P1 node dies.
2. At `t=10s`, `t=20s`, `t=30s`, monitor misses health updates from P1’s agent.
3. Monitor marks P1 unhealthy and notifies orchestrator.
4. Orchestrator performs deep checks to reduce false positives (VM state, reachability, replica-to-primary connectivity).
5. If failure is “guaranteed”, orchestrator triggers the failover workflow.

### 4.3 Failover workflow: promote R1 and update DNS

📄 From the source: Altair executes a failover job composed of individual tasks.

1. **Pause monitoring** for the affected node so “during-recovery” states don’t retrigger alarms.
2. **Replica lag catch-up**: wait for chosen replica’s SQL thread to apply logs.
3. **Planned failover only**: set old primary `read_only=ON` (skip if old primary unreachable).
4. **Stop old primary**: attempt to stop P1 (fencing best-effort).
5. **Promote replica**: promote R1 as new primary (make it writable).
6. **Update DNS**: change `orders-db-primary.mysql.altair.internal` to resolve to `10.0.0.11`.

### 4.4 Client traffic switches to the new primary

📄 From the source: Clients use DNS for service discovery; after DNS update, they don’t need to restart in the normal case.

1. New connections resolve the primary hostname to `10.0.0.11` and write to R1 (now primary).
2. Existing connections to P1 are expected to fail (if P1 is actually down), pushing clients to reconnect and pick up new DNS.

🧠 Engineering knowledge: If P1 is not actually down (partition), existing connections might still work, which is where split brain risk enters.

### 4.5 Indeterminate partition: failover pauses and coordinates with apps

📄 From the source: If the primary’s state is indeterminate (common in partitions), Altair pauses the failover job and notifies clients to stop apps; then resumes promotion + DNS update; clients restart so all connections point to the new primary.

Interpretation in our running example:
1. Control plane cannot reliably confirm whether P1 can still serve some writers.
2. Altair pauses automation, alerts the owning application teams.
3. Teams stop writes (stop apps) to prevent further divergence.
4. Altair promotes R1 and updates DNS.
5. Teams restart apps so they reconnect and pick up the new primary.

### Sequence diagram: normal failure → automated failover

```mermaid
sequenceDiagram
  participant App as App writers
  participant DNS as DNS
  participant A as Agent (on primary)
  participant M as Monitor
  participant Z as ZooKeeper
  participant O as Orchestrator
  participant P as Old primary (P1)
  participant R as Replica (R1)

  App->>DNS: Resolve primary hostname
  DNS-->>App: IP(P1)
  loop Every 10s
    A->>M: Health update
    M->>Z: Write health state
  end
  Note over A,M: Node failure or MySQL failure happens
  M->>O: Notify suspected failure
  O->>P: Deep checks (reachability)
  O->>O: Decide true failure vs false positive
  O->>M: Pause monitoring
  O->>R: Wait for replica lag catch-up
  O->>P: Stop primary if reachable
  O->>R: Promote replica to primary
  O->>DNS: Update primary hostname → IP(R1)
  App->>DNS: Resolve primary hostname (next connect)
  DNS-->>App: IP(R1)
```

## 5. Deep dive — internals

### 5.1 Primary–replica async replication: where data loss comes from

In simple terms: the primary commits first, replicas learn about it later—so if the primary disappears, the newest commits may never reach the promoted replica.

🧠 Engineering knowledge: The data-loss window is roughly “how far behind the chosen replica is” (plus any events not yet transferred). That window grows under load (slow IO, long transactions, replica CPU contention).

Worked example (small numbers):
- 💭 Assumption / hypothetical: Primary has committed up to binlog position 10,000.
- Replica `R1` has applied only up to 9,600 (400 “bytes” worth of events behind, conceptually).
- If the primary fails now and you promote `R1` immediately, any transactions in (9,600, 10,000] are missing on the new primary.
- Altair’s “replica lag catchup” step tries to shrink that gap, trading recovery time for less data loss.

### 5.2 Failure detection pipeline (Agent → Monitor → ZooKeeper → Orchestrator)

In simple terms: a tiny program on each MySQL node reports health; monitors aggregate and persist that health; orchestrator decides whether to fail over and runs the recovery job.

📄 From the source: The agent runs as a daemon alongside MySQL and sends health updates every 10 seconds.

📄 From the source: The monitor is a Go microservice, acts as a gateway to ZooKeeper, and each monitor is allocated a subset of MySQL nodes.

📄 From the source: The monitor compares previous vs latest health and notifies orchestrator on failure/breaches.

Here’s the “state machine” you can infer from the text (simplified):

```mermaid
flowchart LR
  H0["Healthy (agent updates arriving)"]
  H1["Suspect (missed update(s))"]
  H2["Unhealthy (missed 3 updates ≈ 30s)"]
  H3["Recovering (monitor paused)"]
  H4["Healthy (new primary)"]

  H0 -->|"miss 1 update"| H1
  H1 -->|"miss 2nd update"| H1
  H1 -->|"miss 3rd update"| H2
  H2 -->|"orchestrator starts job"| H3
  H3 -->|"promotion + DNS update complete"| H4
```

🧠 Engineering knowledge: ZooKeeper is often used here as a shared “source of truth” for current health and ownership, because it provides consistent reads/writes and watch notifications. The blog doesn’t claim ZooKeeper makes failover “safe”; it’s used for state propagation and coordination.

### 5.3 False positives: “deep health checks” as a ruleset

In simple terms: before making a replica the new primary, Altair tries to prove the primary is really unavailable—not just temporarily unreachable from one vantage point.

📄 From the source: The orchestrator checks:
- VM state
- Whether a replica can connect to the primary
- Whether the orchestrator can connect to the primary

📄 From the source: MySQL is considered up if orchestrator can connect to primary OR a replica can connect to primary.

A compact rules table (from the text + that stated rule):

| Orchestrator can connect to primary? | A replica can connect to primary? | Treat primary as “up”? | Action |
|---|---:|---:|---|
| Yes | (don’t care) | Yes | Don’t fail over |
| No | Yes | Yes | Likely false positive, don’t fail over |
| No | No | No | Proceed to recovery workflow |

🧠 Engineering knowledge: This is a “multi-vantage” check: you don’t trust one network path. It reduces false positives when the control plane is partitioned from the primary but replicas are not (or vice versa).

### 5.4 Failover as a task workflow: why each step exists

In simple terms: failover is not one action; it’s a sequence of small actions designed to minimize data loss and avoid having two writers.

📄 From the source: Steps include pause monitoring, catch up lag, set `read_only` (planned), stop old primary, promote replica, update DNS.

Below is what each step buys you:

| Step | What it prevents / enables |
|---|---|
| Pause monitoring | Prevents “recovery noise” from triggering additional failover attempts or alerts loops. |
| Replica lag catch-up | Reduces data loss by applying as many primary events as possible before promotion. |
| Set `read_only` on old primary (planned only) | Stops new writes from arriving on old primary, making replicas’ view converge before promotion. |
| Stop old primary | Fencing attempt to prevent split brain if old primary is still reachable/serving. |
| Promote replica | Restores write availability by creating a new primary. |
| Update DNS | Redirects clients’ write traffic to the new primary without requiring application redeploys in the normal case. |

🧠 Engineering knowledge: In MySQL, promotion often involves ensuring the chosen replica has applied all relay logs, is not configured as read-only, and is treated as authoritative. If GTIDs are used, they can simplify selecting the most advanced replica; the blog does not mention GTIDs, so treat this as general knowledge.

### 5.5 DNS-based service discovery: fast, but not instantaneous

In simple terms: updating DNS is simple and scalable, but clients move over only when they re-resolve or reconnect.

📄 From the source: Altair updates DNS with the IP of the promoted replica so clients can redirect writes.

Production nuance:
- 🧠 Engineering knowledge: DNS TTL + caching + connection pools can delay cutover.
- 🧠 Engineering knowledge: Some systems add an extra “proxy” layer (a virtual IP, a TCP proxy, or a sidecar) so failover doesn’t depend on DNS caching behavior. Altair chose DNS (at least as described in this post).

Worked example (DNS cutover timeline with TTL + pooling):

| Time | DNS answer for `orders-db-primary...` | Client C1 (reconnects often) | Client C2 (long-lived pool) |
|---:|---|---|---|
| \(t=0\) | `10.0.0.10` (old primary P1) | Resolves and connects to P1 | Resolves and connects to P1 |
| \(t=5s\) | DNS updated to `10.0.0.11` (new primary R1) | Next reconnect resolves to R1 | Keeps existing TCP connections to P1 |
| \(t=5s → 35s\) | TTL window (💭 30s) | Writes go to R1 | If P1 is truly down, connections fail and C2 reconnects to R1; if P1 is partitioned but still reachable, C2 might keep writing to P1 (split brain risk) |

### 5.6 Split brain: why fencing is hard, and what Altair does

In simple terms: if you can’t guarantee the old primary stops taking writes, you can end up with two histories that must be reconciled later.

📄 From the source: Split brain occurs when failover can’t cordon off the primary before promoting a replica.

One partition scenario (recreated from the text description):

```mermaid
flowchart LR
  subgraph DomainA["Fault domain A"]
    P["Old primary P1"]
  end
  subgraph DomainB["Fault domain B"]
    R["Replica R1 (candidate new primary)"]
  end
  CP["Control plane (monitor/orchestrator)"]
  AppsA["Apps close to P1"]
  AppsB["Apps close to R1"]

  AppsA -->|"writes"| P
  AppsB -->|"writes (after promotion)"| R
  CP -. "partition" .- P
  CP -->|"healthy link"| R
```

What Altair’s workflow does, per the blog:
- 📄 From the source: Try to stop old primary before promotion.
- 📄 From the source: If the node cannot be stopped, continue to promote (favor availability).
- 📄 From the source: If primary state is indeterminate, pause automation and coordinate with apps to stop writes, then resume promotion and update DNS, then apps restart.

🧠 Engineering knowledge: The “pause + app stop” is a form of manual fencing, using the application layer to ensure only one writer remains. It’s effective, but it increases operational load and recovery time in those scenarios.

## 6. Scaling & performance math

All numbers in this section are 💭 Assumption / hypothetical unless stated otherwise.

### 6.1 Monitoring traffic scale

📄 From the source: Agents send updates every 10 seconds.

Let:
- \(N\) = total MySQL nodes (primaries + replicas)
- Update period = 10s → per-node rate \(= 0.1\) updates/s
- Average update payload size = 1 KB (hypothetical)

Then:
- Updates per second into the monitor fleet \(= N \times 0.1\)
- Ingress bandwidth \(= N \times 0.1 \times 1\text{ KB/s}\)

Example:
- If \(N = 20{,}000\) nodes → \(2{,}000\) updates/s → ~2 MB/s total ingress.

Why this matters:
- You can scale monitors horizontally by sharding node ownership (📄 from the source).
- ZooKeeper write rate also scales with \(N\), so you must ensure ZooKeeper can handle the event write load (or batch/aggregate updates).

### 6.2 Failure detection latency

📄 From the source: Missing three consecutive agent health updates → unhealthy after ~30s.

So detection latency is roughly:
- ~30 seconds (missed updates) + deep-check time + failover workflow time + DNS propagation + client reconnection time.

Tradeoff:
- Faster detection (shorter period, fewer misses) increases false positives.
- Slower detection reduces false positives but increases downtime.

### 6.3 Failover time vs data loss

The “replica lag catchup” step trades time for freshness.

Worked tradeoff example:
- 💭 Assumption / hypothetical: Replica lag = 2s under steady load.
- If you wait 2s to catch up, you may reduce data loss close to zero (if replication can catch up) but add 2s downtime.
- Under heavy load, lag can be tens of seconds; waiting that long may violate SLA, so you accept data loss.

### 6.4 10x / 100x growth considerations

At 10x nodes:
- Monitoring write load increases 10x; you must increase monitor instances and likely ZooKeeper capacity.
- Orchestrator concurrency must increase because multiple clusters can fail during correlated events (e.g., network issues).

At 100x nodes:
- A single shared ZooKeeper ensemble may become a bottleneck; you might need to partition ZooKeeper by region/tenant or move to a different health-state pipeline (streaming + durable store).
- DNS update volume still scales with failover rate, not node count, but client behavior (connection churn) becomes a bigger operational variable.

## 7. Design decisions & alternatives

### 7.1 Service discovery: DNS vs proxy/VIP

| Option | Pros | Cons | When to choose |
|---|---|---|---|
| DNS update (Altair’s approach, 📄) | Simple, scales well, no extra hop | TTL/caching + connection pools can delay cutover; partition cases can cause dual-writer risk | When clients reconnect frequently and TTL behavior is acceptable |
| Virtual IP / Load balancer | Can shift traffic quickly without DNS caching issues | LB becomes critical infra; may not solve split brain alone | When you want fast cutover and centralized traffic control |
| TCP proxy / sidecar | Can force connection re-dial and policy | Adds latency/hop; operational complexity | When you need fine-grained fencing and consistent client behavior |

### 7.2 Replication mode: async vs semi-sync

| Mode | Pros | Cons | Relevance here |
|---|---|---|---|
| Async (Altair’s baseline, 📄) | Best write latency, simpler | Data loss possible on failover | Drives need for catch-up + careful failover |
| Semi-sync (🧠) | Less data loss (primary waits for at least one replica ack) | Higher commit latency; still not “zero loss” in all failures | Useful if SLAs prioritize correctness over latency |

### 7.3 Fencing strategy: best-effort stop vs hard fencing

| Strategy | Pros | Cons |
|---|---|---|
| Stop `mysqld` (Altair task, 📄) | Simple, fast if reachable | Doesn’t work if node unreachable or partitioned; may fail to execute |
| Network-level ACL cut | Stronger: blocks writes even if mysqld runs | Requires network control plane and careful scoping |
| Power-off / STONITH | Hardest fence if infra supports it | Risk of false positives causing unnecessary outage; needs strong safety checks |

## 8. Failure scenarios & operations

📄 From the source: Different failure scenarios and their handling are explicitly discussed. The table below consolidates them into an operator-ready view.

| Failure | Detection (📄) | Impact | Recovery (📄) | Prevention / mitigation |
|---|---|---|---|---|
| Node failure (primary host dies) | Monitor misses 3 agent updates → unhealthy after 30s | Writes unavailable until failover | Orchestrator validates, runs failover workflow | Tune health rules; redundancy across fault domains |
| MySQL process failure (mysqld down) | Agent reports MySQL process state; monitor sees node up but MySQL down | Writes unavailable | Orchestrator validates, runs failover | Process supervision; config hardening; disk monitoring |
| Primary ↔ replicas partition | Not a candidate for triggering failover | Replication stops, replicas lag | No failover triggered (per blog) | Improve network; alert on lag; avoid promoting stale replicas |
| Control plane ↔ primary partition (orchestrator partitioned, monitor not) | Monitor still gets agent updates; orchestrator deep checks fail | Risk of false failover if not careful | Promote replica only if safe; ensure fencing before promotion | Multi-vantage checks; strong fencing mechanisms |
| Control plane ↔ primary partition (monitor partitioned, orchestrator not) | Monitor misses agent updates; orchestrator sees primary healthy → false positive | Potential noisy alerts | Orchestrator treats as false positive | Ensure monitor placement/redundancy; better network paths |
| Control plane ↔ primary partition (both monitor and orchestrator partitioned) | Monitor triggers; orchestrator acts similar to orchestrator-partitioned case | Split brain risk under uncertainty | Guardrails: fence if possible; pause + coordinate with apps in indeterminate state | Stronger fencing; clearer “uncertain” state handling |

Operational notes:
- 📄 From the source: In indeterminate partitions, Altair pauses failover and asks clients to stop apps; then resumes and apps restart.
- 🧠 Engineering knowledge: This implies runbooks, paging, and well-defined ownership between platform and service teams.

## 9. Critical evaluation

Strengths (grounded in the post):
- 📄 From the source: **Horizontally scalable monitoring** (monitors own subsets of nodes).
- 📄 From the source: **False-positive reduction** via deep health checks with multiple signals.
- 📄 From the source: **Explicit split-brain guardrails** (try to stop primary; pause + coordinate when uncertain).
- 📄 From the source: Evidence of operational maturity: **500+ primary failovers** handled.

Risks / hidden assumptions:
- 🧠 Engineering knowledge: DNS-based cutover assumes clients re-resolve/reconnect quickly; long-lived pools can delay switching.
- 🧠 Engineering knowledge: Best-effort “stop primary” is not a hard fence under network partitions; split brain is still possible without stronger infrastructure-level fencing.
- 📄 From the source: The system sometimes **depends on application coordination** (stop/restart apps), which increases MTTR in the hardest failure mode.

Potential improvements (not claimed by Flipkart; proposals only):
- 💭 Assumption / hypothetical: Introduce network-level fencing (ACLs) or infrastructure STONITH where safe.
- 🧠 Engineering knowledge: Consider semi-sync replication for clusters that need lower RPO (less data loss).
- 🧠 Engineering knowledge: Add a proxy layer for primary routing where DNS caching is problematic, but weigh cost/complexity.

## 10. Interview angle (Staff / Principal)

How to present it (2-minute structure):
- Start with requirements: write availability, bounded downtime, acceptable data loss, split-brain safety.
- Explain detection pipeline: agents → monitors → ZooKeeper → orchestrator.
- Explain decisioning: deep health checks to avoid false positives.
- Walk failover workflow: catch up replica, fence old primary, promote, update DNS.
- Call out the hardest failure: partitions and split brain, plus fencing strategy and tradeoffs.

Follow-up questions (with model answers):

1) **What’s the RPO/RTO tradeoff in async replication failover?**
<details><summary>Answer</summary>
RPO (data loss) is bounded by replication lag and unreplicated binlog events. RTO (downtime) is detection time + promotion workflow + client cutover. Waiting for replica catch-up reduces RPO but increases RTO, so you need policy based on SLAs and current lag.
</details>

2) **Why do deep health checks reduce false positives?**
<details><summary>Answer</summary>
They use multiple vantage points: if the orchestrator can’t reach the primary but replicas can, the primary may still be healthy and serving. Using replica-to-primary connectivity plus VM/process state avoids failing over due to one broken network path.
</details>

3) **How does split brain happen in this design, and how do you mitigate it?**
<details><summary>Answer</summary>
Under partitions, some clients may still reach the old primary while the control plane promotes a new one. Mitigation is fencing: stop the old primary if possible; if state is indeterminate, pause automation and coordinate with apps to stop writes, then resume promotion and force reconnect to the new primary.
</details>

4) **What are the weaknesses of DNS-based service discovery for failover?**
<details><summary>Answer</summary>
DNS caches and connection pools can cause slow traffic migration. Even with low TTL, client resolvers may cache longer. A proxy/VIP can shift faster, but adds cost and becomes critical infrastructure.
</details>

5) **If you had to remove “app coordination” from fencing, what would you add?**
<details><summary>Answer</summary>
Add stronger platform-controlled fencing: network ACLs to block MySQL writes to the old primary, or infra-level power-off (STONITH), gated by robust false-positive checks and possibly a quorum/lease mechanism to ensure only one primary holds the “write lease”.
</details>

Common mistakes candidates make:
- Treating async replication as “no data loss”.
- Ignoring connection pools/DNS caching in failover design.
- Proposing “always auto-failover” without discussing partitions and fencing.
- Focusing only on detection speed, not false positives.

## 11. Key insights & reusable patterns

- **Multi-signal failure detection** beats naive ping checks (agent metrics + replica connectivity + VM state).
- **Failover is a workflow**, not a single switch: pause monitoring, catch up, fence, promote, redirect traffic.
- **Split brain is primarily a fencing problem**; promotion is easy compared to proving the old writer is gone.
- **Design for uncertainty**: explicitly represent “indeterminate primary state” and have a safe operational path (pause + coordinate).
- **Horizontal sharding of monitors** is a common pattern for large fleets.

## 12. Common misconceptions

- “If we update DNS, everyone immediately uses the new primary.” (Not true with TTL caching and long-lived connections.)
- “Stopping MySQL is always possible during failures.” (Partitions make it impossible from some viewpoints.)
- “Failover correctness is guaranteed if you detect failure faster.” (Fast but wrong failovers can be worse than slow ones.)
- “Async replication clusters can always be consistent.” (Under partitions, you must choose tradeoffs.)

## 13. Revision cheat sheet

- **Detection (📄)**: agent → monitor (Go) → ZooKeeper; monitor marks unhealthy after 3 missed updates (~30s); orchestrator validates.
- **False positives (📄)**: primary is “up” if orchestrator can connect OR a replica can connect.
- **Failover tasks (📄)**: pause monitoring → catch up lag → set `read_only` (planned) → stop old primary → promote replica → update DNS.
- **Split brain (📄)**: two primaries accept writes; mitigated by fencing and sometimes pausing + coordinating with apps.
- **Main tradeoff (🧠)**: faster recovery vs less data loss; best-effort vs hard fencing.

## 14. Self-test questions

1) What does “async replication” imply about data loss during failover?
<details><summary>Answer</summary>
The primary can commit without replicas receiving/applying the change, so a promoted replica may be missing the latest commits (RPO > 0).
</details>

2) Why does Altair use replica connectivity as part of failure validation?
<details><summary>Answer</summary>
If replicas can connect to the primary while orchestrator cannot, the issue may be a control-plane partition, not a primary failure—avoiding false positives.
</details>

3) Why pause monitoring during recovery?
<details><summary>Answer</summary>
To avoid recovery steps producing transient “bad health” signals that trigger repeated failover attempts or alert storms.
</details>

4) Why is stopping the old primary included before promoting a replica?
<details><summary>Answer</summary>
It’s a fencing attempt to prevent the old primary from continuing to accept writes, which would create split brain.
</details>

5) Why can DNS-based service discovery still lead to clients writing to the old primary?
<details><summary>Answer</summary>
Clients may cache DNS, keep existing TCP connections, or have long-lived pools; they may not re-resolve immediately after DNS updates.
</details>

6) What is the “indeterminate” primary state and how does Altair handle it?
<details><summary>Answer</summary>
It’s when the control plane cannot reliably tell whether the old primary might still accept writes (often under partitions). Altair pauses failover, asks clients to stop apps, then resumes promotion and DNS update, and clients restart to reconnect to the new primary.
</details>

7) Why is primary↔replica partition not a failover trigger in the blog?
<details><summary>Answer</summary>
Because promoting during that partition risks choosing a stale replica or causing split brain; the blog explicitly says it is not a candidate for failover.
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Flipkart microservices context | Thousands of services; relational/transactional domains use MySQL heavily | 📰 plain English (intro), §2 |
| Infra evolution | On-prem → private cloud → hybrid cloud | 📰 plain English (intro) |
| Team-owned clusters pain | Operational overhead and inconsistent practices across teams | 📰 plain English, §2 |
| Peak events pressure | BBD/festival seasons increase operational pain | 📰 plain English, Keywords, §2 |
| Altair intro | Managed MySQL service to offload ops | 📰 plain English, Keywords |
| “Stats as of Sept’23” image | Stats referenced but only present in image | Access notes (top), disclosed as unavailable |
| HA definition | HA = continuous operation for a period, meet SLA | 📰 plain English, Keywords |
| Five nines | 99.999% availability target | 📰 plain English, Keywords |
| Why HA matters example | Warehouse outage impacts order mgmt, dispatch, delivery, business | 📰 plain English |
| Primary–replica config | Primary does writes/reads, replicas async replicate + serve reads | 📰 plain English, Prereq §1.1 |
| Importance of primary HA | Primary failure stops writes; must fail over | 📰 plain English, §2 |
| Failover requirement questions | Data loss tolerance, detection reliability, partitions, fencing, split brain, manual/auto | 📰 plain English, §2, §9 |
| Failover steps list | Failure detection, false positives, failover, discovery, fencing | 📰 plain English |
| Failure detection: agent | Daemon, collects metrics, sends every 10s | 📰 plain English, §5.2 |
| Failure detection: monitor | Go microservice, gateway to ZooKeeper, owns subset, compares health, notifies orchestrator | 📰 plain English, §5.2 |
| Failure detection: orchestrator | Checks false positives and triggers recovery workflow | 📰 plain English, §5.3 |
| Naive probes problem | Susceptible to false positives or delays | 📰 plain English, §5.3 |
| Deep checks bullets | VM state, replica connectivity, primary reachability | 📰 plain English, §5.3 |
| Rule for “MySQL up” | Up if orchestrator can connect OR replica can connect | 📰 plain English, §5.3 table |
| Recovery workflow tasks | Pause monitoring; lag catchup; set read_only planned; stop primary; promote; update DNS | 📰 plain English, §4.3, §5.4 |
| Service discovery | DNS-based; update DNS to new primary IP; clients normally don’t restart | 📰 plain English, §1.4, §5.5 |
| Split brain definition | Two nodes accept writes due to failure to cordon old primary | 📰 plain English, Keywords, §5.6 |
| Split brain cause | Network partitions across fault domains | 📰 plain English, §5.6 diagram |
| CAP framing | Under partition, can’t ensure both consistency and availability | 📰 plain English, Prereq §1.5 |
| Why prevent split brain | Orders split; UX + reconciliation; GitHub 2018: 43s restore, 24h11m reconcile | 📰 plain English, Keywords, §5.6 |
| Split brain prevention workflow | Stop primary before promotion; if cannot stop, still promote | 📰 plain English, §5.6 |
| Indeterminate primary state handling | Pause job; notify clients to stop apps; resume promotion + DNS; clients restart | 📰 plain English, §4.5, §5.6 |
| Failure scenario: node failure | Miss 3 updates → unhealthy after 30s → recovery | 📰 plain English, §4.2, §8 |
| Failure scenario: MySQL failure | Agent reports MySQL down; monitor notifies; orchestrator validates; recovery | 📰 plain English, §8 |
| Failure scenario: primary↔replicas partition | Not a failover candidate | 📰 plain English, §8, Self-test Q7 |
| Failure scenario: orchestrator↔primary partition | Orchestrator ping fails; can promote replica if safe; fence old primary | 📰 plain English, §8 |
| Failure scenario: monitor↔primary partition | Monitor misses updates; orchestrator sees node healthy → false positive | 📰 plain English, §8 |
| Failure scenario: orchestrator+monitor partitioned | Similar to orchestrator partitioned case | 📰 plain English, §8 |
| Highlights bullets | Prevent split brain; scale monitor horizontally | 📰 plain English, §11 |
| Wrap-up | Summarizes steps and architecture | 📰 plain English, §11 |
| 500+ primary failovers | Altair detected and recovered from 500+ primary failovers | 📰 plain English, TL;DR, §9 |
| Limitation + future work | Needs app coordination today; working to control fully from platform | 📰 plain English, §9 |

## References

- Flipkart Tech (Animesh Agarwal). “MySQL High Availability.” Sep 27, 2023. (Source link at top.)
