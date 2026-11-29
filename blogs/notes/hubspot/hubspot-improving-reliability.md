# Improving Reliability: Building a Vitess Balancer to Minimize MySQL Downtime — Explained

> **Source:** [Improving Reliability: Building a Vitess Balancer to Minimize MySQL Downtime](https://product.hubspot.com/blog/improving-reliability) · HubSpot Engineering · Jan 13, 2022
> **Concept:** 09-scalability-performance-and-reliability
> **Related sources used:** none
> **Access notes:** Fetched directly from local cache; images not captured, diagrams recreated from text. The cached text contains both sections `Balancer Part 1: The Model` and `Balancer Part 2: The Operator` as part of this single post (no separate part URLs were needed).
> **Reading time:** ~55 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: HubSpot runs a large fleet of Vitess-sharded MySQL in Kubernetes: **750+ Vitess shards per datacenter** (US and EU), where **each shard is a 3‑instance MySQL cluster**, and Vitess serves **~1M queries/sec steady-state**.

📄 From the source: Kubernetes helped HubSpot “commodify” infrastructure, but it also creates a reliability tradeoff: **many MySQL instances share the same Kubernetes node** (the same physical machine). When that machine has a hardware failure, **failovers can trigger across several, sometimes 10+ MySQL clusters at once**.

📄 From the source: A 3-instance MySQL cluster has **1 primary + 2 replicas**. HubSpot sends *all* app traffic (reads and writes) through the **primary**. Replicas exist mainly for durability (HubSpot uses **semi-synchronous replication**) and for promotion during failover / rolling restarts.

📄 From the source: Because the primary is the only serving instance, losing a **primary** is urgent and customer-visible if automation doesn’t recover quickly. Losing a **replica** usually isn’t customer-visible (it reduces fault tolerance, but doesn’t break traffic unless there’s another failure).

📄 From the source: The main reliability problem is **concentrated risk**: even if MySQL instances are evenly spread across nodes and availability zones, the *primaries* can still end up skewed. If many primaries share the same node or the same availability zone, a single node/zone failure forces many clusters into high-severity failover at once.

📄 From the source: HubSpot shows a toy deployment of 4 clusters across 3 availability zones and 6 nodes:
- **Physically** it looks evenly distributed (each node/zone has the same number of MySQL instances).
- **Logically** it can still be dangerous if primaries are packed onto a small set of nodes or a single zone.

📄 From the source: HubSpot’s solution is the **Vitess Balancer**, made of two parts:
- **Balancer Part 1 (Model)**: a *constraint-solving* model (built with Google’s **OR-Tools**) that computes a plan for which instances should be primaries vs replicas, so that primaries are evenly distributed across nodes and availability zones (and later, more constraints).
- **Balancer Part 2 (Operator)**: extensions to HubSpot’s **Vitess operator** so it can safely execute those plans by performing **reparent** operations (Vitess’s primary promotion / role swap mechanism).

📄 From the source: The model turns “balance primaries” into optimization objectives:
- Minimize the maximum number of primaries on any **Kubernetes node**
- Minimize the maximum number of primaries in any **availability zone**

📄 From the source: The model’s core decision variables are simple. For each MySQL instance, create an integer variable \(x \in \{0,1\}\) where **0 = replica** and **1 = primary**. Add a key correctness constraint: within each 3-instance cluster, the sum of those three variables must equal 1. That encodes “exactly one primary per cluster.”

📄 From the source: To express “minimize the worst loaded node,” the model groups instance variables by node, sums them to count primaries per node, then creates a variable for the max across nodes. Minimizing that max pushes the solver toward evenness.

📄 From the source: HubSpot notes OR-Tools can find solutions quickly (in “a few seconds”) because the solution space is not huge.

📄 From the source: As the model matured, HubSpot added more goals:
- Spread primaries of “**critical clusters**” (HubSpot-internal designation: clusters whose failure has extra-wide product impact) so they don’t share the same node.
- Minimize the number of **reparent operations** needed to reach the target state, and especially avoid reparenting critical clusters unless necessary (reparents can occasionally fail).
- Do not allow a primary to be in the same availability zone as one of its replicas (to reduce risk of lost writes during zone outages).

📄 From the source: To execute plans, HubSpot created a new Kubernetes **CustomResourceDefinition** (CRD) called **OperatorAction**. It’s a generic wrapper for async operations to apply to a Vitess cluster. HubSpot extended the Vitess operator to watch and execute these OperatorActions.

📄 From the source: They also built a **daemon** (HubSpot-internal component: a long-running service) that periodically reruns the OR-Tools model, compares the desired state vs current state, and if different, creates an OperatorAction containing the list of clusters to reparent. For visibility, it posts to **Slack** whenever it computes a plan that differs from reality.

📄 From the source: The operator acts as the safety gate:
- If the operator is idle and everything is healthy, it executes reparent operations until the plan is complete.
- If it’s already busy, the cluster is unhealthy, or the plan is out-of-date, it discards the plan and waits for a new one.

📄 From the source: Results were “near-perfect”:
- In a dramatic case, some nodes had **15 primaries** and one availability zone had **7× more primaries than another**. After running, the Balancer achieved **perfect balance across zones** and reduced max primaries per node to **5** (a **3× reduction** in primaries that can fail at once).
- The “dramatic” scenario required **155 reparent operations** to fix.
- More typically, it makes small adjustments: a recent run reduced max primaries per node **from 5 to 4**, and reduced zone skew **from 9 to 2**, executing **5 reparent operations**.
- Across most datacenters, it **halved** worst-case primaries-per-node from **~10 to ~5**.

📄 From the source: HubSpot discovered an additional operational use case: **evacuating an availability zone** during extended networking issues by constraining the model to block primaries from that zone, running the plan, then later re-allowing the zone so primaries redistribute back.

📄 From the source: The Balancer had been running for **~18 months**, needed “almost no maintenance since the first month,” and quietly reduces the chance of high-severity outages.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| HubSpot SQL team / data infra team | HubSpot’s internal teams responsible for operating the SQL data layer (Vitess + MySQL) and its reliability/automation. |
| Vitess | A sharding + proxy layer for MySQL, with a control plane that manages topology and can orchestrate primary promotions. |
| Shard | One horizontal partition of data in Vitess; in this post each shard corresponds to a 3-instance MySQL cluster. |
| Datacenter (US / EU) | HubSpot’s two regions mentioned in the post; each has hundreds of shards. |
| Kubernetes | The cluster manager where HubSpot runs all Vitess and MySQL instances. |
| Kubernetes node | A worker machine (physical/virtual) in the Kubernetes cluster; multiple MySQL pods may share one node. |
| Availability zone (AZ) | A failure domain inside a region/datacenter; the post assumes AZ-level outages are plausible and impactful. |
| StatefulSet | Kubernetes workload type used for stateful pods; Kubernetes can spread replicas across zones. |
| MySQL cluster topology | The 3-instance layout: 1 primary + 2 replicas, with replication between them. |
| Primary | The single MySQL instance that serves all reads+writes for a cluster in HubSpot’s setup. |
| Replica | A MySQL instance replicating from the primary, used for durability and as a failover promotion candidate (not serving traffic here). |
| Semisync replication | MySQL replication mode that waits for at least one replica to acknowledge receipt before committing, improving durability at some latency cost. |
| Failover | Automated recovery when a serving instance fails, typically promoting a replica. |
| Reparent operation | Vitess’s role-swap / promotion action that changes which instance is primary for a cluster. |
| Concentrated risk | Many “high-impact” roles (primaries) collocated on a node/zone, making a single failure cause many urgent failovers at once. |
| Vitess control plane | The part of Vitess that tracks topology and can coordinate reparenting and other cluster operations. |
| Vitess operator | HubSpot’s Kubernetes operator (controller) that manages Vitess-related resources and automations. |
| Kubernetes operator pattern | A controller loop that watches Kubernetes resources and reconciles the actual state toward the desired state. |
| OR-Tools | Google’s optimization library used to solve constraint/optimization problems. |
| Constraint solver | Software that searches for variable assignments that satisfy constraints and optimize objectives. |
| Integer variable (IntVar) | An OR-Tools decision variable; here it encodes whether an instance is primary (1) or replica (0). |
| Constraint | A rule the solver must satisfy, such as “exactly one primary per cluster.” |
| Objective function | A numeric expression to minimize/maximize, such as the maximum primaries on any node. |
| addEquality / sum | OR-Tools constructs to constrain a variable to equal a sum expression. |
| addMaxEquality | OR-Tools construct to define a variable as the maximum of other variables. |
| Critical cluster | HubSpot-internal label for clusters whose primary outage would have extra-wide impact, so their primaries should be separated. |
| OperatorAction | HubSpot-internal Kubernetes CRD representing an async action plan for the Vitess operator to execute. |
| CustomResourceDefinition (CRD) | Kubernetes mechanism to define new resource types (like `OperatorAction`). |
| Daemon | HubSpot’s service that periodically computes balance plans and emits OperatorActions. |
| Slack notification | Operational visibility: the daemon posts when it proposes a plan different from current state. |
| Plan staleness | A plan may become invalid if topology/health changes; the operator discards out-of-date plans. |
| Rolling restart automation | HubSpot’s automation for restarts; the post observes it can introduce zone skew. |
| Availability zone evacuation | Using the Balancer with additional constraints to move primaries out of a problematic zone. |

## TL;DR (5 bullets max)

- **HubSpot’s outage risk came from where primaries landed**, not from where MySQL pods landed: primaries could skew onto a few nodes/zones, turning one failure into 10+ urgent failovers.
- **They modeled “who is primary” as a constraint-solver problem** (binary variable per instance, exactly-one-primary constraint per cluster, then minimize the max primaries per node/zone).
- **They executed plans safely via a Kubernetes operator**, by emitting an `OperatorAction` CRD and letting the operator gate execution based on cluster health and staleness.
- **Measured improvement was large**: e.g. max primaries per node **15 → 5**, zone skew **7× → perfectly balanced**, with **155** reparents in one scenario; typical runs are small (e.g. **5** reparents).
- **Bonus capability**: the same mechanism can evacuate a zone by temporarily forbidding primaries there.

## 1. Prerequisites — concepts you need first

### Vitess and “reparent”
**What it is:** Vitess is a layer in front of MySQL that helps run many MySQL clusters as one logical database, and it includes control-plane automation. A “reparent” is the operation that changes which MySQL instance is the primary.

**Why it matters here:** The Balancer doesn’t move data. It mostly changes *roles* (which instance is primary) via reparent operations, so understanding reparenting is understanding the “actuator” of the system.

**How it works (tiny example):** If cluster `c7` has instances `i1,i2,i3` and `i1` is primary, a reparent to `i2` means: update Vitess topology to mark `i2` as primary, ensure replication positions are safe, then route traffic to `i2`.

### Primary vs replica risk (and why balance matters)
**What it is:** In this post, primaries serve all traffic; replicas are for durability and promotion candidates.

**Why it matters here:** “Concentrated primaries” means “concentrated customer-visible failure,” because only primaries are on the serving path.

**How it works (tiny example):** If one node hosts 10 primaries and that node dies, you trigger 10 urgent failovers at once. If primaries are spread so the node hosts only 3 primaries, the same failure triggers 3 urgent failovers.

### Kubernetes nodes and availability zones as failure domains
**What it is:** A Kubernetes node is a single machine; an availability zone is a broader failure domain (power/network) that can affect many nodes.

**Why it matters here:** HubSpot optimizes the placement of primaries across *both* domains to reduce the blast radius of either type of failure.

**How it works (tiny example):** Imagine 3 zones (A,B,C). If all primaries are in zone A, a zone A outage forces “failover everywhere.” If primaries are 1/3 per zone, a zone outage forces failover for ~1/3 of clusters.

### Constraint solving (OR-Tools) in one mental model
**What it is:** You define variables (unknowns), constraints (must be true), and objectives (what to minimize/maximize). The solver searches for assignments.

**Why it matters here:** The Balancer’s “brain” is an optimization model. Understanding the variable/constraint/objective pattern makes the code snippets in the post obvious.

**How it works (tiny example):** For one cluster with three instances, set variables \(x_1,x_2,x_3 \in \{0,1\}\) and constrain \(x_1+x_2+x_3=1\). Minimizing a max expression over many such clusters encourages even distribution.

### Kubernetes operators and CRDs
**What it is:** A CRD adds a new resource type to Kubernetes. An operator watches resources and runs a reconciliation loop to make reality match intent.

**Why it matters here:** HubSpot runs the Balancer through an operator gate to avoid unsafe actions when the database is already unhealthy or busy.

**How it works (tiny example):** The daemon writes an `OperatorAction` object listing requested reparents. The operator sees it, checks health, then executes or discards it.

### Minimizing change (why “fewest reparents” is a constraint, not a nicety)
**What it is:** Changing primaries requires reparent operations, which are operationally meaningful events that can fail.

**Why it matters here:** A plan that is “perfectly balanced” but requires thousands of reparents may be riskier than a near-optimal plan with few changes, especially for critical clusters.

**How it works (tiny example):** If you can reduce max primaries-per-node from 6 to 5 with 20 reparents, but from 6 to 4 with 400 reparents, you may prefer the first plan in steady state.

## 2. The problem

📄 From the source: HubSpot runs Vitess+MySQL in Kubernetes, and multiple MySQL instances share a Kubernetes node. Hardware failures happen, and a node failure can trigger **several (sometimes 10+) failovers** at once.

### Requirements (inferred from the post)
🧠 Engineering knowledge: This kind of balancing system implicitly needs:
- **Correctness**: each cluster must always have exactly one primary.
- **Safety**: do not trigger mass reparenting when the fleet is already unstable.
- **Low toil**: it should run continuously without on-call babysitting.
- **Fast enough**: compute plans in seconds/minutes, not hours.

### Previous “architecture” and why it broke
📄 From the source: Kubernetes already spreads *pods* evenly across nodes and zones (StatefulSets, scheduler). That prevents “all instances on one node,” but it does **not** prevent “all primaries on one node.”

📄 From the source: Primaries are a *logical assignment* managed by Vitess’s control plane, and that assignment can drift and skew over time (HubSpot even observed their rolling restart automation tends to introduce zone skew).

### Why a new design is needed
📄 From the source: If primaries cluster in one zone or on a handful of nodes, then a single zone/node failure causes many urgent failovers at once. That increases the chance automation falls behind and customers see downtime, and it spreads on-call engineers thin.

## 3. The solution at a glance

```mermaid
flowchart LR
  D["Balancer daemon (HubSpot)"] -->|"periodically compute plan"| M["OR-Tools model"]
  M -->|"desired primary/replica assignments"| P["Plan (diff vs current)"]
  P -->|"emit"| OA["OperatorAction CRD"]
  D -->|"notify on diff"| S["Slack (visibility)"]

  OA -->|"watched by"| VO["Vitess operator (HubSpot)"]
  VO -->|"health & staleness gate"| G["Safety checks"]
  G -->|"execute if safe"| VC["Vitess control plane"]
  VC -->|"reparent operations"| C["MySQL clusters (3 instances each)"]
  G -->|"discard if unsafe"| X["Wait for next plan"]
```

📄 From the source: The Balancer is intentionally split into **planner** (constraint solver) and **executor** (operator). The planner can be aggressive mathematically, while the executor enforces operational safety (health, idleness, freshness).

## 4. How it works — step by step

### Running example (concrete)
💭 Assumption / hypothetical: We have **4 MySQL clusters** (`c1..c4`), each with **3 instances** spread across **3 zones** (A,B,C). There are **6 nodes** (`n1..n6`), two per zone.

Physical placement (instances are evenly spread):

```
Zone A: n1: c1a c2a   n2: c3a c4a
Zone B: n3: c1b c2b   n4: c3b c4b
Zone C: n5: c1c c2c   n6: c3c c4c
```

Bad logical assignment (concentrated primaries):

```
Primaries: c1a on n1, c2a on n1, c3a on n2, c4a on n2  (all primaries in Zone A)
```

Better logical assignment (balanced primaries):

```
Primaries: c1a (Zone A), c2b (Zone B), c3c (Zone C), c4b (Zone B)
```

### Numbered flow
1. 📄 From the source: The daemon reads current topology (which instance is primary for each cluster, plus node + zone for each instance).
2. 📄 From the source: It builds OR-Tools variables \(x_{cluster,instance} \in \{0,1\}\) and constraints \( \sum_{instances\in cluster} x = 1\).
3. 📄 From the source: It groups variables by node and zone to compute “primaries per node/zone,” then defines max variables and sets objectives to minimize them.
4. 📄 From the source: The solver returns an optimal assignment (which instances should be primary).
5. 🧠 Engineering knowledge: The daemon diffs “current primaries” vs “desired primaries” and converts that diff into a list of reparent actions.
6. 📄 From the source: It writes an `OperatorAction` CRD listing the reparents to perform, and posts to Slack if the plan differs from current state.
7. 📄 From the source: The Vitess operator sees the `OperatorAction` and decides whether to execute based on cluster health, whether it is busy, and whether the plan is out-of-date.
8. 📄 From the source: If safe, it performs reparent operations until the plan is complete; otherwise it discards and waits for a newer plan.

```mermaid
sequenceDiagram
  participant Daemon as BalancerDaemon
  participant Slack as Slack
  participant API as K8sAPI
  participant Op as VitessOperator
  participant VC as VitessControlPlane
  participant MySQL as MySQLCluster

  Daemon->>API: Read current primary + node + zone
  Daemon->>Daemon: Solve OR-Tools model
  Daemon->>Slack: Post plan if differs
  Daemon->>API: Create OperatorAction(reparents)
  Op->>API: Watch OperatorAction
  Op->>Op: Check health, busy, staleness
  alt Safe to run
    Op->>VC: Request reparent(cluster, targetInstance)
    VC->>MySQL: Promote replica, update topology
    Op->>API: Mark progress in OperatorAction status
  else Unsafe or stale
    Op->>API: Discard or ignore OperatorAction
  end
```

## 5. Deep dive — internals

### The topology model: what’s being balanced
In simple terms: HubSpot is balancing *roles*, not *pods*. The pods are already evenly spread; it’s the primary role assignment that can skew and amplify outages.

📄 From the source: HubSpot’s cluster is 3 instances: 1 primary, 2 replicas, with all traffic flowing through the primary.

Recreated Fig. 1 (cluster topology):

```mermaid
flowchart LR
  App["Applications"] -->|"reads+writes"| P["MySQL primary"]
  P -->|"replication"| R1["MySQL replica 1"]
  P -->|"replication"| R2["MySQL replica 2"]
  R1 -->|"promotion candidate"| P
  R2 -->|"promotion candidate"| P
```

Key reliability asymmetry:

| Event | Customer-visible? | Why |
|---|---|---|
| Primary outage | Often yes unless failover is fast | Primary is on the serving path. |
| Replica outage | Usually no | Replicas aren’t serving traffic here; you mainly lose redundancy temporarily. |

### The constraint-solver core (Part 1): variables and the “exactly one primary” constraint
In simple terms: each MySQL instance gets a 0/1 variable meaning “replica or primary,” and a single equation per cluster enforces “exactly one primary.”

📄 From the source: HubSpot creates a variable per instance:
- \(x_{c,i}=1\) means instance \(i\) is primary for cluster \(c\)
- \(x_{c,i}=0\) means replica

📄 From the source: The key correctness constraint for each cluster \(c\) is:
\[
\sum_{i \in instances(c)} x_{c,i} = 1
\]

Worked micro-example (one cluster):

| Instance | Variable | Meaning |
|---|---:|---|
| `c7:i1` | \(x_{7,1}\) | 1 if primary |
| `c7:i2` | \(x_{7,2}\) | 1 if primary |
| `c7:i3` | \(x_{7,3}\) | 1 if primary |

Valid assignments are only permutations of (1,0,0). The solver will reject (0,0,0) and (1,1,0).

### The node-balance objective: “minimize the worst node”
In simple terms: count primaries per node, take the maximum across nodes, and minimize that maximum.

📄 From the source: HubSpot groups instance assignment variables by Kubernetes node, then defines:
- \(p_n = \sum x_{c,i}\) for all instances on node \(n\)
- \(P_{max} = \max_n(p_n)\)
- minimize \(P_{max}\)

Worked micro-example (two nodes):

💭 Assumption / hypothetical: Node `n1` hosts `c1a,c2a,c3a` and node `n2` hosts `c4a,c5a,c6a` as candidates.

| Node | Candidate primaries | Primaries count expression |
|---|---|---|
| `n1` | `x(c1a)+x(c2a)+x(c3a)` | \(p_{n1}\) |
| `n2` | `x(c4a)+x(c5a)+x(c6a)` | \(p_{n2}\) |

If the solver chooses primaries such that \(p_{n1}=5, p_{n2}=1\), then \(P_{max}=5\). It will search for assignments that reduce that maximum, ideally to 3/3.

### The zone-balance objective: same trick, different grouping
In simple terms: zone balance is identical to node balance, except you group candidate primaries by availability zone instead of node.

📄 From the source: HubSpot says the implementation for zone balancing is virtually identical to node balancing, so the post doesn’t repeat the code.

Recreated objective structure:

```
group by zone -> sum primaries per zone -> take max -> minimize max
```

### Adding “real world” rules: critical clusters, minimal change, and AZ separation
In simple terms: once you can optimize balance, you can add constraints/objectives that express operational safety and blast-radius concerns beyond “evenness.”

📄 From the source: HubSpot adds ideas such as:
- Limit how many “critical clusters” share the same node.
- Minimize total reparent operations, and avoid reparenting critical clusters unless necessary.
- Keep a primary’s replicas out of the same zone as the primary.

How these tend to look in solver terms (illustrative):

| Goal | Solver encoding sketch |
|---|---|
| “At most K critical primaries per node” | Add constraint \( \sum_{critical\ clusters\ on\ node} x \le K\) |
| “Minimize number of changes” | Add cost for \(x_{c,i} \ne currentPrimary(c)\) and minimize total |
| “Primary not colocated with replicas in same AZ” | Add constraints linking chosen primary instance zone to replica zones |

🧠 Engineering knowledge: This is the key solver advantage: new rules are often “just more constraints/objectives,” instead of redesigning a bespoke heuristic every time.

### The execution system (Part 2): OperatorAction + Vitess operator
In simple terms: the planner proposes a set of reparents, but the operator decides when it’s safe to run them.

📄 From the source: HubSpot created:
- `OperatorAction` (a CRD) as the “plan envelope”
- Vitess operator logic to watch and execute `OperatorAction`s

Recreated Fig. 5 (planner/executor split):

```mermaid
flowchart TB
  subgraph Planner["Planner"]
    D["Daemon"] --> M["OR-Tools model"]
    M --> OA["OperatorAction CRD"]
  end
  subgraph Executor["Executor"]
    VO["Vitess operator"] -->|"executes"| RP["Reparent operations"]
  end
  OA --> VO
  RP --> DB["MySQL clusters"]
```

📄 From the source: Execution gating rules:
- Execute only if operator is idle and clusters are healthy
- Discard if busy, unhealthy, or plan is out-of-date

🧠 Engineering knowledge: That gate prevents “rebalancing” from compounding an ongoing incident (where extra reparents would add noise and risk).

### Staleness, idempotency, and safe discards
In simple terms: plans are made against a snapshot. If the world changes, the safest move is often to throw the plan away and recompute.

📄 From the source: HubSpot explicitly discards a plan if it’s out of date.

Operationally, this implies two design patterns:
- **Idempotency** (🧠): an OperatorAction should be safe to retry or partially execute without corrupting state.
- **Monotonic progress** (🧠): the operator should record which clusters were already reparented so it can resume safely, or decide to abandon if too stale.

Minimal “status” table you’d typically want (illustrative):

| Field | Purpose |
|---|---|
| `spec.actions[]` | The requested reparents (cluster, target instance). |
| `status.completed[]` | Which actions succeeded. |
| `status.failed[]` | Which actions failed and why. |
| `status.planVersion` | A topology snapshot version or timestamp for staleness checks. |

### Observability: why Slack messages matter
In simple terms: “autonomous” systems still need human visibility when they propose change, especially when that change is rare but high impact.

📄 From the source: HubSpot posts to Slack whenever the daemon computes a plan that differs from current reality.

🧠 Engineering knowledge: This is a low-cost audit log:
- operators can spot “thrash” (frequent rebalancing) quickly
- teams can correlate planned reparent bursts with incidents
- it provides an on-ramp to add approvals later (if needed)

Concrete “what you’d log” (worked example):

| Signal | Example payload (human-readable) | Operational question it answers |
|---|---|---|
| Proposed plan summary | `plan_id=2022-01-13T10:05Z, reparents=5, max_primaries_per_node: 5→4, zone_skew: 9→2` | “Is this a small steady-state tune-up or a risky mass move?” |
| Reason / trigger | `trigger=periodic_recompute, drift_source=suspected_rolling_restart` | “Why did drift happen, and is it self-inflicted?” |
| Safety decision | `operator_decision=discarded, reason=cluster_unhealthy` | “Did the operator protect us from making changes during an incident?” |

### Zone evacuation: using the same mechanism for incident mitigation
In simple terms: if a zone is unhealthy, tell the solver “don’t put primaries there,” and let it generate a safe migration plan.

📄 From the source: HubSpot added a feature: block primary assignments to a problematic zone, execute the plan (reparent away), then reinclude the zone once healthy so the Balancer redistributes primaries back over time.

Example (conceptual):

| Zone | Allowed to host primaries? |
|---|---|
| A | yes |
| B | no (temporary) |
| C | yes |

This turns “evacuate zone B” into a constraint, not a separate tool or one-off script.

## 6. Scaling & performance math

### Fleet size math (from the post’s numbers)
📄 From the source: **750+ shards per datacenter**, **3 MySQL instances per shard**.

So per datacenter:
\[
instances \approx 750 \times 3 = 2250 \text{ MySQL instances (minimum, since it says 750+)}
\]

Across 2 datacenters (US + EU) mentioned:
\[
instances \gtrsim 4500 \text{ MySQL instances}
\]

### Why “max primaries per node” is the right bottleneck metric
🧠 Engineering knowledge: If each cluster has exactly one primary, then the number of primaries on a node approximates:
- the number of “serving-path” databases that will require urgent failover when that node dies
- the size of the reparent burst (and therefore the load on automation and humans)

### Blast-radius reduction (using the post’s reported example)
📄 From the source: In one scenario, max primaries on a node was **15**; after balancing it became **5**.

That’s a:
\[
\frac{15}{5} = 3\times
\]
reduction in worst-case urgent failovers triggered by a single node failure (assuming those primaries were actually on the failed node).

📄 From the source: HubSpot also reports they halved worst-case primaries-per-node from **~10 to ~5** in most datacenters.

### Solver runtime and operational cadence
📄 From the source: OR-Tools finds solutions in “a few seconds.”

🧠 Engineering knowledge: This suggests you can run the daemon frequently (e.g., every few minutes) without heavy compute cost, as long as you guard against churn with “minimize changes” objectives and health gates.

### What changes at 10× / 100× scale?
💭 Assumption / hypothetical:
- 10× shards: ~7500 shards/DC → ~22,500 instances/DC.

Main scaling pressures likely become:
- **Model size**: more variables (one per instance) and more grouping constraints.
- **Execution time**: more potential reparents to achieve balance (but you can cap per run).
- **Control-plane throughput**: Vitess/operator must handle more concurrent or queued reparent operations safely.

Mitigations consistent with the post’s approach (engineering reasoning):
- Solve on a subset (per keyspace / per cell) rather than globally.
- Add an objective/constraint “at most N reparents per run.”
- Prioritize critical clusters first (weighted objective).

## 7. Design decisions & alternatives

### Why constraint solving?
📄 From the source: HubSpot chose OR-Tools based on prior success balancing Kafka partitions.

🧠 Engineering knowledge: Constraint solving is a strong fit when:
- you have **hard invariants** (exactly one primary)
- you have multiple **competing objectives** (node balance, zone balance, minimal change, special treatment for critical clusters)
- you expect requirements to evolve (new constraints later)

### Alternatives (and tradeoffs)

| Approach | Pros | Cons | When it wins |
|---|---|---|---|
| Heuristic / greedy rebalancer | Simple, fast, easy to implement | Hard to extend with many constraints, can get stuck in local optima | Small fleets, few constraints, “good enough” balance |
| Randomized search (hill climbing / simulated annealing) | Can handle complex objectives without strict solver modeling | Harder to guarantee feasibility and correctness constraints | When constraints are “soft” and you can tolerate approximation |
| Manual playbooks / scripts | Low initial work | High toil, error-prone under stress, not continuous | Rare events only (early stage) |
| Constraint solver (HubSpot) | Explicit feasibility, extensible constraints, often optimal/near-optimal | Requires modeling skill, can be mind-bending | Many constraints, need provable invariants, desire for automation |

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Node failure with many primaries | Node health alerts, MySQL down, Vitess topology changes | Burst of urgent failovers; possible downtime | Automated failover + reparent; reduce primaries/node via Balancer | Balance primaries; spread critical primaries |
| AZ networking outage | Cross-zone latency/packet loss, cluster health degradation | Many clusters impaired if primaries in the zone | Use AZ evacuation constraints; reparent primaries out | Keep primaries balanced across zones |
| Reparent operation fails | Operator logs, action status, MySQL/Vitess errors | Some clusters not moved; potential serving impact if promotion broken | Retry with backoff, discard stale plans, manual intervention for critical | Minimize total reparents; avoid reparenting critical unnecessarily |
| Balancer thrash (frequent flips) | Slack spam, many small plans | Added operational risk and control-plane load | Add “minimize change” objective; increase cooldown | Penalize change; cap reparents/run |
| Plan becomes stale mid-run | Topology changes during execution | Executing wrong moves could worsen state | Operator discards out-of-date plan and waits | Staleness checks; health gating |
| Bad constraint config (evacuate wrong zone) | Slack plan review, config review | Moves primaries unnecessarily | Roll back config; recompute plan | Guardrails, validation, approvals for risky modes |

## 9. Critical evaluation

### Strengths
- **Planner/executor split** (📄): lets the model be ambitious while the operator enforces safety.
- **Clear invariants** (📄): “exactly one primary per cluster” is encoded directly.
- **Evolvability** (📄 + 🧠): new constraints (critical clusters, minimal reparenting, AZ evacuation) fit naturally.

### Weaknesses / hidden assumptions
- 🧠 Engineering knowledge: The post optimizes *count of primaries*, which is a strong proxy for blast radius, but it doesn’t directly optimize:
  - workload intensity per primary (QPS variance)
  - correlated software failures (e.g., same kernel version)
  - downstream dependencies (a “critical” label helps, but is coarse)
- 💭 Assumption / hypothetical: If some clusters are much hotter, “balanced primaries” might still leave a hot node overloaded unless combined with resource-aware scheduling.

### Improvements you could consider
- Add a weighted objective by cluster criticality or observed traffic.
- Add constraints for “don’t move primaries during peak hours.”
- Add per-run limits and gradual convergence guarantees (reduce risk).

## 10. Interview angle (Staff / Principal)

### How to present this design
Explain it as a reliability blast-radius problem with a clean control loop:
- **Measure**: current primary placement across failure domains (nodes, zones).
- **Plan**: compute an optimal assignment under hard correctness constraints.
- **Act**: apply changes via a safe operator gate.
- **Learn**: observe skew sources (like rolling restarts) and add constraints.

### Follow-up questions (with model answers)

**Q1: Why minimize the maximum primaries per node instead of minimizing variance?**  
Answer: The max captures the worst-case blast radius of a node failure. Variance can look good while still leaving a single “bad” node with a huge number of primaries.

**Q2: What makes this safe to run continuously?**  
Answer: The operator gates execution based on health, idleness, and plan staleness. The daemon can compute frequently, but the operator only acts when it is safe.

**Q3: How would you prevent the Balancer from oscillating (thrashing)?**  
Answer: Add an objective to minimize changes vs current state, add cooldown windows, and cap reparents per run. Also discard stale plans so you don’t chase transient states.

**Q4: What’s the failure mode if a reparent fails halfway through a plan?**  
Answer: You need durable progress reporting (OperatorAction status), retries for transient failures, and a rule to stop and recompute if the world diverges (staleness/health checks).

**Q5: How would you extend this to evacuate a zone during an incident?**  
Answer: Add a constraint “zone B cannot host primaries,” recompute the plan, and let the operator execute reparent operations. Later remove the constraint to rebalance back.

**Q6: Where would you add observability and SLOs?**  
Answer: Metrics on primaries-per-node max, primaries-per-zone skew, number of reparents per day, plan compute time, reparent success rate, and time-to-converge after drift.

### Common mistakes
- Treating “pods evenly spread” as equivalent to “primaries evenly spread.”
- Automating reparenting without a safety gate (health + staleness).
- Optimizing for perfect balance without minimizing change (risking mass reparenting).

## 11. Key insights & reusable patterns

- **Balance the risky role, not the replicas**: the “primary” role is the high-impact component, so balance it explicitly.
- **Minimize the max** when the failure cost is dominated by the worst case.
- **Constraint solvers are great reliability tools** when you can encode invariants and evolve constraints.
- **Planner/executor split** is a standard pattern for safe automation in production systems.
- **Turn incident playbooks into constraints** (AZ evacuation) so you reuse the same safe machinery.

## 12. Common misconceptions

- “If instances are evenly distributed, we’re safe.”  
  Not if the serving primaries are skewed.

- “Constraint solvers are only for academics.”  
  This post shows they can solve concrete production reliability problems quickly.

- “Perfect balance is always best.”  
  The safest system often prefers near-optimal balance with fewer operational actions.

## 13. Revision cheat sheet

- **Problem**: primaries skew onto nodes/zones → one failure triggers many urgent failovers.
- **Decision variable**: \(x_{c,i}\in\{0,1\}\) (instance is primary or replica).
- **Hard constraint**: for each cluster \(c\), \(\sum_i x_{c,i}=1\).
- **Objective**: minimize max primaries per node; also per zone; add “minimize changes.”
- **Execution**: daemon emits `OperatorAction`; operator gates health/staleness and reparents.
- **Results**: 15→5 max primaries per node, 7× zone skew → perfect, typical small daily adjustments.

## 14. Self-test questions

1) Why does balancing primaries improve reliability more than balancing instances?  
<details><summary>Answer</summary>Because only primaries serve traffic in this setup, so a node/zone failure that hits many primaries causes many urgent failovers and customer-visible risk, even if total instances are evenly spread.</details>

2) What does the constraint \(\sum x = 1\) per cluster guarantee?  
<details><summary>Answer</summary>Exactly one primary per cluster: it rules out “no primary” (sum 0) and “multiple primaries” (sum > 1).</details>

3) Why minimize the maximum primaries per node rather than the average?  
<details><summary>Answer</summary>The max corresponds to the worst-case blast radius of a node failure, which dominates incident severity.</details>

4) What is the key safety role of the operator in HubSpot’s design?  
<details><summary>Answer</summary>It decides whether to execute a plan based on current health, whether it is busy, and whether the plan is stale, discarding unsafe plans.</details>

5) Why add an objective to minimize the number of reparents?  
<details><summary>Answer</summary>Reparenting is operationally risky and can fail. Minimizing changes reduces the chance the balancing process causes incidents.</details>

6) How does “AZ evacuation” work using the Balancer?  
<details><summary>Answer</summary>Add a constraint that forbids primaries in the unhealthy zone, compute a plan, execute reparents away from that zone, then remove the constraint later to rebalance back.</details>

7) What is “plan staleness” and why discard stale plans?  
<details><summary>Answer</summary>A plan is computed from a snapshot; if topology/health changes, executing the old plan may be wrong. Discarding avoids making changes based on outdated assumptions.</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Title / framing | Build a Vitess Balancer to minimize MySQL downtime via better primary placement | 📰 plain English; TL;DR; §2 |
| Fleet scale numbers | 750+ shards per DC (US/EU), 3 MySQL per shard, ~1M QPS | 📰; §6 (fleet math) |
| Kubernetes tradeoff | Many instances share nodes; one node failure can trigger 10+ failovers | 📰; §2; §8 |
| Problem statement | Concentrated risk from skewed primary assignments | 📰; §2 |
| Fig. 1 | 3-instance cluster topology: 1 primary, 2 replicas, traffic through primary | §5 “topology model” diagram |
| Replica usage | Replicas not serving traffic; used for semisync durability + promotion | 📰; Keywords; §5 |
| Primary vs replica failure modes | Primary loss urgent/customer-visible; replica loss usually hidden | 📰; §5 table |
| Physical distribution | Scheduler spreads instances evenly across nodes and zones; StatefulSet spreads across AZs | 📰; Keywords; §2 |
| Fig. 2 | Example 4-cluster deployment evenly spread across zones/nodes | §4 running example (physical placement) |
| Skew risk | Primaries can still be uneven across nodes/zones | 📰; §2 |
| Fig. 3 | Poor distribution: primaries packed into two nodes in same AZ | §4 “bad logical assignment” example |
| Fig. 4 | Better distribution by flipping primary/replica roles | §4 “better logical assignment” example |
| Solution overview | Constraint solver model + Vitess operator executor = Vitess Balancer | 📰; §3 diagram |
| Part 1 goals | Even primaries across nodes and AZs; revised as minimizing max primaries/node and /zone | 📰; §5 solver sections |
| OR-Tools choice | Use OR-Tools; prior experience balancing Kafka partitions | 📰; §7 |
| Modeling explanation | Variables + constraints + solver yields feasible assignment | 📰; §1 constraint-solving prerequisite |
| Decision variables | 0/1 IntVar per instance indicates replica/primary | 📰; Keywords; §5 constraint section |
| Key invariant constraint | Sum of instance vars in a cluster equals 1 | 📰; §5 equation + example |
| Group by node | Group instance vars by node during build | 📰; §5 node objective |
| Primaries per node var | Create var equal to sum of assignment vars per node | 📰; §5 node objective |
| Max primaries var | Create var equal to max of node vars | 📰; §5 node objective |
| Minimize max | Model minimizes the max primaries-per-node | 📰; §5 node objective |
| Zone balancing | Same approach by grouping by zone | 📰; §5 zone objective |
| Solver speed | Solution space not huge; solves in a few seconds | 📰; §6 runtime |
| Extra goals list | Critical separation; minimize reparents; avoid critical reparents; AZ separation | 📰; §5 “real world rules” |
| Part 2 intro | Need to execute plans; build OperatorAction CRD; extend operator | 📰; Keywords; §5 execution system |
| Daemon behavior | Periodically recompute plan; emit OperatorAction with clusters to reparent | 📰; §4 flow; §5 execution |
| Slack visibility | Daemon posts Slack when plan differs from current | 📰; §5 observability |
| Operator gating | Execute only if idle and healthy; discard if busy/unhealthy/stale | 📰; §4 sequence; §5 execution |
| Fig. 5 | Balancer diagram: model creates plan and operator executes | §5 “planner/executor split” diagram |
| Results overview | Near-perfect zone balance and reduced node imbalance | 📰; TL;DR |
| Dramatic scenario numbers | 15 primaries/node; one zone 7× another; after: zone perfect, max/node 5 | 📰; §6 blast-radius math |
| Rolling restart insight | Restart automation tends to introduce skew by depleting one zone | 📰; Keywords; §2 |
| Fig. 6 | Zone primaries before/after; dramatic scenario; 155 reparents | 📰 (155); §6 (effect) |
| Fig. 7 | Node primaries before/after for same scenario | 📰; §6 |
| Typical run numbers | Max/node 5→4; zone skew 9→2; 5 reparents | 📰; TL;DR |
| Overall improvement | Halved worst-case primaries/node from ~10 to ~5 in most DCs | 📰; §6 |
| AZ evacuation use case | Block primary assignment to a zone to evacuate it, then reinclude later | 📰; §5 zone evacuation; §8 |
| Closing + longevity | Balancer has run ~18 months, little maintenance, reduces outage risk | 📰; §11 |

## References

- HubSpot Engineering — “Improving Reliability: Building a Vitess Balancer to Minimize MySQL Downtime” (Jan 13, 2022): `https://product.hubspot.com/blog/improving-reliability`
