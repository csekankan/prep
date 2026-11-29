# Slack’s Migration to a Cellular Architecture — Explained
> **Source:** [Slack’s Migration to a Cellular Architecture](https://slack.engineering/slacks-migration-to-a-cellular-architecture/) · Slack Engineering · 2023-08-22
> **Concept:** 09-scalability-performance-and-reliability
> **Related sources used:** [Slack's Migration to a Cellular Architecture (InfoQ talk transcript, 2025-05-02)](https://www.infoq.com/presentations/slack-cellular-architecture/)  
> **Access notes:** Source fetched successfully. The blog’s diagrams are images, so they’re recreated here as Mermaid/ASCII based on surrounding text.
> **Reading time:** ~55 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)
📄 From the source: Slack spent ~**1.5 years** migrating “the most critical user-facing services” from a **monolithic** deployment model to a **cell-based (cellular)** architecture.

📄 From the source: The change was triggered by an incident on **2021-06-30** in Slack’s main compute region (**us-east-1**), where a cloud-provider network link caused an **Availability Zone (AZ)** to become intermittently unreachable from the others.

📄 From the source: The incident timeline (excerpted from Slack’s internal report) looked like this:
- **11:45am PDT**: a network disruption started in one AZ, causing slowness and degraded connections between Slack servers.
- **12:33pm PDT**: the provider automatically removed the bad link from service; Slack recovered. After checks, the link re-entered service.
- **5:22pm PDT**: the same link faulted again.
- **5:31pm PDT**: the provider permanently removed the link; Slack recovered.

📄 From the source: At first, it looked like “hardware failed, errors happened, hardware was removed, errors stopped.” The deeper question Slack asked in the incident review was: **Why was a single-AZ network failure user-visible at all**, given that AZs are supposed to be isolated failure domains you can “build availability out of”?

📄 From the source: Slack’s answer is that **failure detection in distributed systems is hard**. A single user request (example: “load messages in a channel”) can fan out into **hundreds of RPCs** (remote procedure calls) to backend services. Frontends try to detect and avoid broken backends, but they must first observe failures, and in “gray” situations the observations are inconsistent.

📄 From the source: Slack classifies this as a **gray failure**: different components have different views of what is up/down.
- In the impacted AZ, systems could talk to local backends, but not reliably to backends in other AZs.
- In the unimpacted AZs, systems saw the impacted AZ as unavailable.
- Even clients in the same AZ could see different reachability depending on which network paths crossed the bad equipment.

📄 From the source: This gray failure was made worse by strongly consistent datastores (Slack calls out **Vitess** as its “main datastore”). Strong consistency (in practice: a single “primary”/leader for writes per shard) means **writes fail** if the frontend can’t reach the shard’s primary, until failover promotes a replica.

📄 From the source: Slack decided *not* to fully automate gray-failure remediation. Instead, they wanted to make the system simpler to operate by letting humans apply judgment quickly during incidents.

📄 From the source: During that outage, engineers could clearly see that “one AZ is bad” by looking at graphs aggregated by target AZ. Slack’s conclusion: they needed a **button** that tells the platform: “This AZ is bad; avoid it.”

📄 From the source: Slack’s “AZ drain button” had explicit goals:
- **Speed**: remove “as much traffic as possible” from an AZ within **5 minutes** (because Slack’s **99.99% availability SLA** implies **< 1 hour/year** total unavailability).
- **Safety**: draining must not cause **user-visible errors** (so it can be used as a generic mitigation even before root cause is known).
- **Incrementality**: draining and undraining must be **gradual**, down to **1%** traffic to “test recovery.”
- **Independence**: the mechanism must not rely on resources *inside* the AZ being drained (so it works even if the AZ is fully offline).

📄 From the source: A naive approach—teaching every RPC client to avoid a target AZ—was too messy at Slack because:
- Services use multiple languages (**Hack, Go, Java, C++**).
- There are multiple service discovery interfaces (**Envoy xDS**, **Consul API**, and **DNS**), and DNS can’t express “AZ” or “drain 30%.”
- Some critical systems are open-source (like Vitess), where code-level changes would imply maintaining forks or upstreaming changes.

📄 From the source: Slack’s chosen strategy is **siloing**: make each service in an AZ talk only to other services in the same AZ. That makes every service look like \(N\) “virtual services,” one per AZ. Then, if you can route **user requests away from an AZ**, the entire AZ’s internal service graph naturally quiesces (no new user work arrives).

📄 From the source: With siloing, Slack could focus traffic shifting into a single place: the edge systems that route user queries into the core compute region. Slack had already been migrating from **HAProxy** to **Envoy** with the **xDS** control-plane ecosystem. Their edge load balancers run Envoy and receive configuration from **Rotor** (Slack’s in-house xDS control plane).

📄 From the source: Slack implemented draining using two Envoy features:
- **Weighted clusters** (choose among upstream clusters based on weights).
- **Dynamic weight assignment via RTDS** (Runtime Discovery Service) so weights can be adjusted quickly.

📄 From the source: Operationally, draining is “just” changing the per-AZ weights sent through Rotor to edge Envoys. If an AZ weight goes to **0**, Envoy keeps handling **in-flight** requests but sends all **new** requests to other AZs. Undraining means ramping back up from **1%** to full.

📄 From the source: Slack says propagation through their control plane is on the order of **seconds**, and the weight granularity supports **1% steps**. Edge load balancers live in other regions, and the control plane is replicated regionally, so the drain mechanism is resilient to “any single AZ” failing.

📄 From the source: They show a graph of per-AZ bandwidth during a gradual drain; the sharp “knees” indicate fast propagation and fine-grained control.

📄 From the source: This post is Part 1 of a series; the next post will go deeper on how siloing is implemented, which services can’t be siloed, and how Slack changed operations and engineering practices to ship these changes.

## 📖 Keywords used in this note
| Term | Gist (what it means here) |
|---|---|
| Availability Zone (AZ) | A physically isolated datacenter unit inside a cloud region. Slack treats each AZ as a “cell” to contain failures. |
| Region | A geographic cloud region (e.g., `us-east-1`) containing multiple AZs with low-latency links. |
| Edge network | Slack’s globally distributed layer that terminates client connections close to users and forwards traffic to core compute. |
| Core region | The region where Slack’s “most important work” happens (in the source: mainly `us-east-1`). |
| Blast radius | How much of the system is affected when a component fails. Cellular designs aim to shrink blast radius. |
| Cellular architecture | A topology where the service is split into semi-independent “cells” that can be removed from service as a unit. |
| Cell | In this blog: an AZ treated as an operational unit you can drain. |
| Drain / draining | Shifting new traffic away from a cell (AZ), ideally without dropping in-flight requests. |
| Undrain | Gradually reintroducing traffic to a drained cell (e.g., 1%, then 10%, etc.). |
| Gray failure | A partial failure where different clients/servers disagree about which components are reachable. |
| Fanout | A single request triggering many downstream calls. Fanout multiplies the chance that “some dependency is flaky.” |
| RPC | A request from one service to another (HTTP/gRPC/custom protocols). Slack’s request path can involve hundreds. |
| Frontend / backend | Frontends terminate user requests and call backend services; backends provide data and computation. |
| Strong consistency | Semantics where reads/writes behave as if there’s a single authoritative order, usually requiring a single leader for writes. |
| Vitess | A sharding/coordination layer for MySQL. In the blog it’s a key strongly-consistent datastore. |
| Shard | A partition of data. Each shard typically has a primary for writes plus replicas. |
| Primary / leader | The node that accepts writes for a shard. If it’s unreachable, writes fail until failover. |
| Failover / promotion | Promoting a replica to become the new primary when the current primary is down/unreachable. |
| Load balancer | A proxy that distributes incoming requests across multiple upstream servers/clusters. |
| HAProxy | A popular L4/L7 load balancer. Slack migrated from HAProxy to Envoy in their edge. |
| Envoy | A high-performance proxy used for edge/load-balancing/service-mesh scenarios. |
| xDS | Envoy’s APIs for dynamic configuration (clusters, listeners, routes, endpoints). |
| Control plane | A system that computes and pushes config to proxies; separated from data-plane request handling. |
| Rotor | Slack’s in-house xDS control plane that configures their edge Envoys (per the blog). |
| Weighted clusters | An Envoy routing feature to split traffic across upstream clusters by weight. |
| RTDS | Envoy’s Runtime Discovery Service: dynamically supplies runtime “knobs,” used here to change weights quickly. |
| Service discovery | How clients find where a service instance lives (DNS, Consul API, xDS endpoints, etc.). |
| Consul | A service-discovery and KV system; the blog cites Consul API as one interface they support. |
| DNS | A naming system that maps names to IP addresses; difficult to represent AZ-aware draining with vanilla DNS. |
| Siloing | Ensuring services only receive traffic from within their AZ and only call upstreams within their AZ. |
| Quiesce | To become idle: when no new user requests arrive, internal work drains naturally. |
| Lame ducking | A server intentionally removing itself from load balancing (common during overload/maintenance). |
| SLA / SLO | Availability targets. Slack mentions 99.99% availability (four nines) and its downtime budget. |
| Retransmits | TCP retransmissions; a networking symptom used in the incident graph to spot AZ-local issues. |
| Propagation time | How fast configuration updates (like new weights) reach all Envoys. Slack claims “seconds.” |
| Granularity (1%) | The smallest step size for traffic adjustments when draining/undraining. |
| Cascading failure | A failure where one component’s degradation causes others to fail, spreading impact. |
| Consistent hashing | A technique used by caches (e.g., Memcache) to map keys to nodes; failures/partitions can reshuffle mappings. |
| (Related) Memcache | Mentioned in the InfoQ transcript as a system whose cross-AZ behavior can amplify issues during gray failures. |

## TL;DR (5 bullets max)
- **Slack turned each AZ into a “cell”** and made most user-path services **AZ-siloed** so failures stay local and an AZ can be drained cleanly.
- **The trigger was an AZ gray failure** (2021-06-30) where partial network reachability plus high RPC fanout made user impact unavoidable.
- **Draining is done at the edge**: edge Envoys get per-AZ weights from Slack’s xDS control plane (`Rotor`), and setting an AZ’s weight to **0** drains new traffic while allowing in-flight requests to finish.
- **Operational requirements drove the design**: drain within **5 minutes**, no added errors, **1% incremental** undrain, and no reliance on the failing AZ.
- **Key tradeoff**: siloing simplifies failure containment, but stateful/strongly-consistent systems (e.g., Vitess) require special handling beyond simple silo rules.

## 1. Prerequisites — concepts you need first

### 1.1 Availability Zones and failure domains
**What it is:** A failure domain is a boundary within which things can fail together. In AWS-like clouds, an **AZ** is intended to be a strong failure domain boundary.
**Why it matters here:** Slack assumed “if one AZ is weird, the other AZs keep serving,” but the 2021 incident proved that cross-AZ dependencies can defeat that assumption.
**How it works (tiny example):**  
💭 Assumption / hypothetical: You run 3 AZs, each can serve 50k QPS. You normally use 30k QPS/AZ (60% utilized). If AZ-1 becomes unreachable, you must shift its 30k QPS into AZ-2 and AZ-3 (15k each), bringing them to 45k QPS (90% utilized). That’s survivable only if you planned headroom.

### 1.2 What “gray failure” means in practice
**What it is:** A gray failure is not “up” or “down.” It is “sometimes reachable depending on who you are and which path you take.”
**Why it matters here:** If half your clients can still reach a backend and half cannot, automatic health checks and failover logic can thrash, and different parts of the system make contradictory decisions.
**How it works (tiny example):**  
💭 Assumption / hypothetical: Client A sees backend B fail 20% of the time, client C sees it succeed 99% of the time. If both use “eject after 5 failures,” A ejects quickly, C never ejects. Now load shifts unpredictably, and you get inconsistent behavior across the fleet.

### 1.3 Fanout and error amplification
**What it is:** Fanout is when one request triggers many downstream calls. If any required call fails, the request can fail.
**Why it matters here:** Slack says a single request can do **hundreds of RPCs**. Even tiny per-RPC failure rates become large end-to-end failure rates.
**How it works (tiny example):**  
💭 Assumption / hypothetical: A request needs 100 independent RPCs to succeed. If each has 99.9% success, request success is \(0.999^{100} \approx 0.905\) → **9.5% request failure**. You either need retries (adds latency/load) or you reduce the number of “flaky cross-AZ hops” dramatically.

### 1.4 Strong consistency implies a single write authority
**What it is:** Strong consistency usually means for each data partition/shard there is a single place to serialize writes (a **primary/leader**).
**Why it matters here:** Slack calls out that if a shard primary is unreachable, **writes fail** until failover happens. During a gray failure, “unreachable” depends on which AZ you’re in.
**How it works (tiny example):**  
💭 Assumption / hypothetical: Shard `S7` primary is in AZ-1; replicas in AZ-2/AZ-3. If AZ-1 is partitioned, frontends in AZ-2 cannot write to `S7` until `S7` fails over to AZ-2 or AZ-3. That failover is a *separate operation* from routing user traffic.

### 1.5 Control plane vs data plane
**What it is:** The **data plane** handles live requests. The **control plane** computes and ships configuration (routes, endpoints, weights).
**Why it matters here:** Slack needed a drain mechanism that **does not depend on resources inside the failing AZ**. That’s easier if the “drain knob” lives in a replicated control plane and is consumed by edge proxies outside the AZ.
**How it works (tiny example):**  
If the control plane is multi-region and the data-plane proxies are outside the failing AZ, you can still push “AZ-1 weight = 0” even if AZ-1 is fully offline.

### 1.6 What “siloing” changes in a service graph
**What it is:** Siloing means “calls stay inside the AZ” for most services: local frontends call local backends, which call local databases/caches (or AZ-aware layers).
**Why it matters here:** If your service graph crosses AZs heavily, a single-AZ fault can poison all AZs via cross-AZ RPCs.
**How it works (tiny example):**
```
Before (cross-AZ calls common):
  Webapp(AZ-2) -> Search(AZ-1) -> Cache(AZ-3)

After (siloed):
  Webapp(AZ-2) -> Search(AZ-2) -> Cache(AZ-2)
```

## 2. The problem
📄 From the source: Slack’s core compute is mostly in **multiple AZs within one region (`us-east-1`)**. They already have a global edge network, but the “core computational infrastructure” resides in that region.

📄 From the source: The failure mode Slack wanted to defeat is: **one AZ becomes partially unreachable** (or fully unreachable) and yet users see errors because the service is entangled across AZs.

### Requirements (what Slack needed)
📄 From the source:
- **Functional**: shift traffic away from an AZ quickly, reversibly, and incrementally.
- **Non-functional**:
  - **< 5 minutes** to remove as much traffic as possible.
  - **No new user-visible errors** caused by draining itself.
  - **1% granularity** for undraining experiments.
  - Must not rely on systems located *in the drained AZ*.

### Why the previous approach broke
📄 From the source: Frontends tried to “detect and exclude failed backends,” but they must first record failures.

📄 From the source: Under gray failure, different nodes see different failures, so “automatic” exclusion is inconsistent and late.

🧠 Engineering knowledge: The common outcome is a bad feedback loop:
- Retries increase request volume and tail latency.
- Slow requests hold resources longer (thread pools, connection pools), reducing capacity.
- Health checks and outlier detection can oscillate when failures are partial.
- A strongly-consistent write path can hard-fail even if reads are mostly fine.

### Why a new design was necessary
📄 From the source: Slack decided to “make the computers’ job easier” by providing a human-operated drain tool: “This AZ is bad; avoid it.”

🧠 Engineering knowledge: This is a reliability pattern:
- **Don’t fight gray failures with only automation.**
- Build a topology where “avoid this failure domain” is a simple, safe action that the platform can execute quickly.

## 3. The solution at a glance

```mermaid
flowchart LR
  U["Users"] --> E["Edge regions (Envoy LBs)"]
  E -->|weighted routing| C1["Cell: us-east-1 AZ-a<br/>(full service stack)"]
  E -->|weighted routing| C2["Cell: us-east-1 AZ-b<br/>(full service stack)"]
  E -->|weighted routing| C3["Cell: us-east-1 AZ-c<br/>(full service stack)"]

  subgraph Control["Control plane (outside any single AZ)"]
    R["Rotor (xDS control plane)"]
  end

  R -->|"xDS config<br/>(per-AZ cluster weights)"| E

  subgraph Cell1["AZ-a (siloed)"]
    W1[Web/API frontends] --> S1[Backend services]
    S1 --> D1[(Datastores)]
  end
  subgraph Cell2["AZ-b (siloed)"]
    W2[Web/API frontends] --> S2[Backend services]
    S2 --> D2[(Datastores)]
  end
  subgraph Cell3["AZ-c (siloed)"]
    W3[Web/API frontends] --> S3[Backend services]
    S3 --> D3[(Datastores)]
  end
```

📄 From the source: Slack’s key move is **siloing** plus **edge traffic shifting**:
- Siloing makes each AZ largely self-contained for request processing.
- Edge Envoys pick an AZ (cell) using **weights**.
- Draining is setting the weight of one AZ to **0** (or ramping it down).

## 4. How it works — step by step

### Running example (concrete)
💭 Assumption / hypothetical: A user loads the last 50 messages from channel `C123` in workspace `T456`.

Example request:
```json
{
  "user_id": "U111",
  "team_id": "T456",
  "channel_id": "C123",
  "limit": 50,
  "cursor": "2026-11-29T10:30:00Z"
}
```

### Step-by-step flow (normal)
1. **User → edge**: the client hits Slack’s nearest edge region (TLS terminates at the edge).
2. **Edge chooses an AZ**: Envoy selects one “cell” (AZ-a, AZ-b, AZ-c) based on configured weights (often roughly equal).
3. **Enter the cell**: the request arrives at web/API frontends in that AZ.
4. **Fanout stays inside the cell**: frontends call backends (search, permissions, message storage, cache) **within the same AZ** (siloing).
5. **Datastore access**: reads/writes hit local copies where possible. Strongly-consistent writes still must reach the current primary for the shard.
6. **Response**: aggregate results, return to edge, then to user.

### Step-by-step flow (drain AZ-a)
📄 From the source: A drain is activated by sending new weights through Rotor to edge Envoys.

1. **Operator decides**: “AZ-a is bad” (based on telemetry aggregated by target AZ).
2. **Set weight to 0**: control plane updates weights so AZ-a receives 0% of new requests.
3. **Edge stops sending new traffic to AZ-a**: in-flight requests already sent to AZ-a keep running; new ones go to AZ-b/AZ-c.
4. **Siloed services in AZ-a quiesce**: since no new user requests enter AZ-a, internal workloads drop naturally.
5. **Undrain safely**: once the AZ looks healthy, weights are restored gradually (e.g., 1% → 10% → 33%).

```mermaid
sequenceDiagram
  participant User as User
  participant Edge as Edge Envoy
  participant Rotor as Rotor xDS
  participant Aza as Cell AZ-a
  participant Azb as Cell AZ-b

  Note over User,Edge: Normal operation
  User->>Edge: HTTPS request, load channel messages
  Edge->>Aza: Forward request (weight 33%)
  Aza->>Aza: Fanout RPCs stay in AZ-a
  Aza-->>Edge: Response
  Edge-->>User: Response

  Note over Rotor,Edge: Incident: drain AZ-a
  Rotor->>Edge: xDS update, set AZ-a weight = 0
  User->>Edge: Next request
  Edge->>Azb: Forward request (AZ-b gets traffic)
  Azb->>Azb: Fanout RPCs stay in AZ-b
  Azb-->>Edge: Response
  Edge-->>User: Response
```

## 5. Deep dive — internals

### 5.1 Why “siloing” beats “teach every client about drains”
In simple terms: **siloing turns an AZ drain into “just route elsewhere”**, instead of adding drain logic into every service client library in every language.

📄 From the source: Slack explicitly rejected “plumb a drain signal into each RPC client” because:
- Multi-language stack: Hack, Go, Java, C++.
- Multiple discovery mechanisms: xDS, Consul API, DNS.
- Forking/upstreaming constraints for open-source systems (example: Vitess).

🧠 Engineering knowledge: Siloing changes the dependency graph from “mesh-like” to “mostly vertical stacks per AZ.”

ASCII sketch (conceptual):
```
Before:
  AZ-a webapp -> AZ-b cache
  AZ-b webapp -> AZ-a search
  AZ-c webapp -> AZ-a pubsub
  (Cross-AZ edges everywhere)

After siloing:
  AZ-a webapp -> AZ-a cache/search/pubsub
  AZ-b webapp -> AZ-b cache/search/pubsub
  AZ-c webapp -> AZ-c cache/search/pubsub
  (Cross-AZ edges minimized and intentional)
```

### 5.2 Weighted routing at the edge (what Envoy is doing)
In simple terms: edge Envoy keeps a list of “upstream clusters,” one per AZ, and picks among them using weights.

📄 From the source: Slack’s edge load balancers run **Envoy**, configured via **Rotor** (xDS control plane). Draining is implemented using:
- weighted clusters
- RTDS-driven dynamic weights

🧠 Engineering knowledge: At a high level, Envoy’s decision is:
- compute which upstream clusters are eligible
- pick one based on weights
- establish/borrow an upstream connection
- forward the request

💭 Assumption / hypothetical: Here is the “shape” of the policy Slack describes:
```yaml
clusters:
  - name: use1_az_a
  - name: use1_az_b
  - name: use1_az_c

route:
  weighted_clusters:
    clusters:
      - name: use1_az_a
        weight: 33
      - name: use1_az_b
        weight: 33
      - name: use1_az_c
        weight: 34
```

📄 From the source: When an AZ is drained, its weight becomes **0**. Envoy then sends **new** requests elsewhere, but keeps serving **in-flight** requests (no abrupt cancellation by the load balancer).

### 5.3 Why RTDS (runtime updates) matters for “5 minutes”
In simple terms: Slack needed drains that apply **in seconds**, so they used a control-plane mechanism that updates proxies quickly without restarting them.

📄 From the source: Slack claims:
- “Propagation through the control plane is on the order of **seconds**.”
- Weights update “immediately” at Envoys once propagated.
- Operators can change weights in **1% increments**.

🧠 Engineering knowledge: Why this is hard without runtime updates:
- If changes require deploys/restarts, you can’t reliably fit inside a 5-minute response window.
- If changes are not consistent across the edge fleet, you can create uneven routing and overload a subset of AZs.

Worked example (simple math):
- 📄 From the source: target is “as much traffic as possible” moved in **≤ 5 minutes**.
- 💭 Assumption / hypothetical: if you have 1,000 edge Envoys and each takes 30 seconds to receive + apply config (p95), you can drain in under a minute. If it takes 10 minutes, you’ve already lost much of the four-nines downtime budget for that incident.

### 5.4 What “drain must not rely on the drained AZ” implies
In simple terms: the “drain knob” must live somewhere that stays reachable even if the AZ is fully broken.

📄 From the source: Slack says:
- Edge load balancers are “located in different regions entirely.”
- The control plane is “replicated regionally and resilient against the failure of any single AZ.”

🧠 Engineering knowledge: This rules out drain strategies like:
- SSH into servers in the bad AZ to flip a setting.
- Rely on a per-AZ service to publish “I am draining myself.”

Mermaid sketch (control plane separation):
```mermaid
flowchart TD
  subgraph use1["us-east-1"]
    A["AZ-a (maybe broken)"]
    B["AZ-b"]
    C["AZ-c"]
  end
  subgraph edge["Edge regions (outside us-east-1)"]
    Envoys[Envoy edge fleet]
  end
  CP[Replicated control plane] --> Envoys
  Envoys --> A
  Envoys --> B
  Envoys --> C
  Note1["Drain still works even if AZ-a is unreachable"] -.-> CP
```

### 5.5 Siloing as “availability by construction”
In simple terms: you avoid cross-AZ gray-failure complexity by designing the normal request path to not depend on cross-AZ reachability.

📄 From the source: Slack’s intuition is: *instead of making each RPC client smarter about gray failures, make the topology simpler so clients don’t need to be that smart*.

🧠 Engineering knowledge: Siloing provides:
- **fault containment**: a failure in AZ-a is less likely to affect AZ-b/AZ-c
- **operational leverage**: “drain AZ-a” is a single action with broad impact
- **predictability**: fewer cross-AZ edges means fewer partial partitions to reason about

Worked example (one request stays within one cell):
```mermaid
flowchart LR
  subgraph CellB["Cell: us-east-1 AZ-b"]
    FE["Web/API frontend"] --> Perm[Permissions service]
    FE --> Msg[Messages service]
    FE --> Srch[Search service]
    Srch --> Cache[(Cache)]
    Msg --> Store[(Datastore)]
  end
```

But it also introduces costs (discussed later): duplicated infrastructure, per-AZ capacity planning, and “hard cases” for globally consistent state.

### 5.6 The hard part: strong consistency and “can’t just silo”
In simple terms: anything that needs a single write leader per shard can’t always be made purely local to each AZ.

📄 From the source: The blog states:
- Vitess provides “strongly consistent semantics.”
- A shard primary must be reachable for writes, or writes fail until promotion.

📄 From the related source (InfoQ transcript): the speaker expands: you “can’t just stop sending Vitess traffic in one zone” if that zone holds shard primaries; you need a Vitess operation to reparent/promote primaries.

🧠 Engineering knowledge: This gives you two coupled procedures during a drain:
- **Traffic drain**: stop new user requests entering the cell.
- **State drain**: migrate write leadership away from that cell for any partitions whose primaries live there.

💭 Assumption / hypothetical: A safe drain runbook for a strongly-consistent shard system often looks like:
1. Drain user traffic away from AZ-a (edge weights → 0).
2. Fail over shard primaries out of AZ-a (parallelize by shard where possible).
3. Validate: no writes still targeting AZ-a primaries; replication catches up.
4. Keep AZ-a drained until it is stable, then reverse gradually.

### 5.7 Why the bandwidth “knees” matter
In simple terms: sharp knees in the per-AZ traffic graph mean **operators get immediate feedback** and can “walk the weights” confidently.

📄 From the source: Slack says the drain graph’s “knees” reflect:
- low propagation time
- high granularity

🧠 Engineering knowledge: In incident response, feedback speed matters:
- if you change a knob and wait 10 minutes to see effect, you lose time and confidence
- fast feedback lets you do controlled experiments (e.g., drain 20%, observe, drain 50%)

## 6. Scaling & performance math

### 6.1 Four nines and the 5-minute requirement
📄 From the source: Slack cites a **99.99% availability SLA** and says it “allows us less than 1 hour per year of total unavailability.”

🧠 Engineering knowledge: The downtime budget for 99.99% is:
\[
365 \times 24 \times 60 \times (1 - 0.9999) \approx 52.56 \text{ minutes/year}
\]
So “< 1 hour/year” is correct.

Why 5 minutes matters:
- If a single incident costs 20 minutes of elevated error rate, that’s already a huge chunk of the annual budget.
- A drain mechanism that consistently works within 5 minutes helps cap damage for “single-AZ” incidents.

### 6.2 Capacity headroom when you can lose one AZ
🧠 Engineering knowledge: Siloing + drain implicitly means: “the site should keep working if you remove one AZ worth of capacity.”

💭 Assumption / hypothetical:
- 3 AZs.
- Normal traffic split: 33/33/34.
- You must survive draining any one AZ without overload.

If total demand is \(D\), and you run at utilization \(u\) per AZ during normal operation, then:
- normal per-AZ load ≈ \(D/3\)
- after draining one AZ, remaining two AZs each get ≈ \(D/2\)

To keep post-drain utilization ≤ 100%:
\[
\frac{D}{2} \le \text{capacity per AZ}
\]
But normal utilization is:
\[
u = \frac{D/3}{\text{capacity per AZ}} = \frac{D}{3C}
\]
Combining gives: \(D \le 2C\) ⇒ \(u \le \frac{2C}{3C} = 0.66\).

So with 3 AZs, “N-1 AZ” survivability implies you can’t normally run hotter than **~66%** utilization per AZ (roughly).

📄 From the related source (InfoQ transcript): the speaker mentions they did regular (weekly) drains partly to build confidence in capacity planning.

### 6.3 Fanout, retries, and why siloing can reduce tail latency
🧠 Engineering knowledge: Cross-AZ calls are usually:
- a bit slower (extra hops, longer paths)
- more failure-prone during network events
- susceptible to correlated drops during partial partitions

Siloing reduces:
- the number of cross-AZ RPCs per request
- the need for retries and hedging
- the variance in latency (tail) from partition-y behavior

💭 Assumption / hypothetical: If a request does 100 RPCs and you eliminate 70 cross-AZ edges, you may remove most “gray” induced retries even if median latency barely changes.

### 6.4 Cost side effect: cross-AZ bandwidth
📄 From the related source (InfoQ transcript): they observed some savings by reducing cross-AZ data transfer.

🧠 Engineering knowledge: In many clouds, cross-AZ data transfer is billed and also adds complexity (more links to fail). Siloing often improves both reliability and cost, but it can increase intra-AZ duplication of caches.

## 7. Design decisions & alternatives

### 7.1 Why this design (table)
| Choice | What Slack chose | Why it helps | Tradeoffs |
|---|---|---|---|
| Cell boundary | 📄 AZs are the cells | Easy mapping to a real failure domain | Doesn’t address region-wide failures |
| Primary mitigation | 📄 Drain an AZ from the edge | Simple, fast, human-driven | Requires capacity headroom |
| Internal topology | 📄 Siloing (in-AZ only) | Contains blast radius, simplifies drain | Hard for global/consistent systems |
| Mechanism | 📄 Envoy + xDS + Rotor + weights | Seconds-level propagation, 1% increments | Control plane correctness becomes critical |
| Avoid per-client changes | 📄 Yes | Multi-language + DNS makes client logic expensive | Some non-siloable services need special plans |

### 7.2 Alternatives (and when you’d pick them)
| Alternative | When it’s better | Why Slack likely didn’t pick it (based on source constraints) |
|---|---|---|
| Per-client AZ ejection logic | Single language stack, single discovery mechanism | Slack has many languages + DNS + open-source systems |
| Anycast + network-layer steering | If you can steer at L3/L4 reliably and observe health well | Gray failures make “health” ambiguous; still leaves cross-AZ dependencies |
| Active-active multi-region cells | If you need region DR and can tolerate replication complexity | Much larger scope than “single region, multi-AZ” |
| Full independent “cells” with strict boundaries | If you can afford a big cutover and dual-run | Related source says dual-topology rollout was too costly and non-incremental |

## 8. Failure scenarios & operations
| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Gray failure between AZs | AZ-sliced TCP retransmits, cross-AZ error rates | Elevated errors and timeouts | Drain the suspected AZ via edge weights | Silo internal traffic so gray failures stay local |
| Wrong AZ drained | Traffic drops in “healthy” AZ metrics | Reduced capacity, possible overload elsewhere | Undrain quickly (weights back) | Clear runbooks, guardrails, fast feedback graphs |
| Control plane partial outage | Stale weights on subset of Envoys | Uneven routing, hotspots | Fail over control plane replicas; re-push config | Multi-region / multi-AZ control plane, config convergence checks |
| Weight change too fast | QPS spikes in remaining AZs | Overload, cascading failures | Ramp weights gradually, monitor | Enforce max step size, rate-limit operator actions |
| Non-siloed dependency remains | Cross-AZ call failures visible in all AZs | Drain may not help enough | Identify and fix “leaky” edges | Automated detection of cross-AZ traffic, policy linting |
| Strongly-consistent primary stuck in drained AZ | Write failures persist despite traffic drain | Partial functionality loss | Promote/failover primaries out of AZ | Automate failover, shard-parallelism, regular drills |

## 9. Critical evaluation

### Strengths
- **Fast, human-legible control**: “AZ-a weight = 0” is easy to reason about in an incident.
- **Blast-radius containment**: siloing makes many failures “stay inside the cell.”
- **Incremental recovery**: 1% undrains support safe experiments.
- **Separation of concerns**: edge routing handles draining, instead of modifying every client library.

### Weaknesses / hidden assumptions
- **Capacity headroom is mandatory**: if you run too hot, draining can trigger overload.
- **Control plane correctness is now safety-critical**: bad weights or bad targeting can create incidents.
- **Stateful systems complicate the story**: draining traffic doesn’t automatically move write leaders.
- **Not all services can be siloed**: any remaining cross-AZ dependencies can reintroduce the gray-failure blast radius.

### Improvements you might consider
🧠 Engineering knowledge (general ideas):
- Add “dry-run drains” that compute predicted load shifts before applying weights.
- Add automated “cross-AZ dependency maps” per request type to find remaining leaky edges.
- Combine human drain with automated suggestions (e.g., “AZ-a likely culprit” based on telemetry), while keeping the final action manual.

## 10. Interview angle (Staff / Principal)

### How to present this in an interview
- Start with the **incident** and define the failure mode (AZ gray failure + RPC fanout).
- State the key insight: **topology can eliminate whole classes of gray failures**.
- Explain the two-part solution:
  - **silo** most services per AZ so the request path is self-contained
  - **drain** at the edge using weighted routing controlled by a resilient control plane
- Close with tradeoffs: capacity headroom, stateful services, and operational practices.

### Follow-up questions (with answers)

**Q1: Why not just rely on health checks and outlier detection to avoid the bad AZ automatically?**  
**A:** 📄 From the source: you must observe failures before ejecting, and in gray failures observations differ across clients. 🧠 Engineering knowledge: automation can thrash, and with high fanout you amplify small failure rates. A manual drain is fast, safe, and legible.

**Q2: What does “drain must not cause user-visible errors” imply for the load balancer?**  
**A:** 📄 From the source: Envoy keeps handling in-flight requests and only shifts new requests. 🧠 Engineering knowledge: the LB must not abruptly reset streams; it should apply new weights for new selections while letting existing connections complete.

**Q3: What’s the hardest class of systems to cellularize?**  
**A:** 📄 From the source: strongly consistent datastores (Vitess) require a single write backend. 🧠 Engineering knowledge: any CP system with a leader per shard needs explicit failover during drains.

**Q4: How does siloing reduce the blast radius of a bad deploy?**  
**A:** 🧠 Engineering knowledge: If a deploy in AZ-a makes Service X overload Service Y, siloing confines those calls to AZ-a. Other AZs keep using their own instances, so the outage stays localized and draining AZ-a is an escape hatch.

**Q5: What’s the main capacity planning implication of “N AZs, survive losing one”?**  
**A:** 🧠 Engineering knowledge: you need enough headroom that remaining AZs can absorb load, roughly meaning ≤ ~66% normal utilization for 3 AZs, and lower if load isn’t perfectly balanced or if some services aren’t fully siloed.

**Q6: How would you validate that siloing is “real” and there are no cross-AZ calls left?**  
**A:** 🧠 Engineering knowledge: measure cross-AZ RPC edges (client AZ → server AZ), fail builds/configs that violate policy, and run controlled drains while watching which services still receive traffic in the drained AZ.

### Common mistakes
- Treating “cell = AZ” as free, without doing capacity planning for N-1 AZ operation.
- Thinking edge draining alone fixes strongly-consistent write paths.
- Leaving hidden cross-AZ dependencies (service discovery defaults, shared caches) that defeat siloing.

## 11. Key insights & reusable patterns
- **Make incident actions simple**: a single “drain AZ” knob beats hundreds of per-client behaviors.
- **Topology is a reliability feature**: fewer cross-failure-domain edges means fewer correlated failures.
- **Human-in-the-loop can be correct engineering**: in gray failures, humans can detect patterns faster than brittle automation.
- **Incrementality is a feature**: 1% undrains turn recovery into safe experiments.

## 12. Common misconceptions
- “Cells require separate regions.”  
  Not necessarily. 📄 From the source: Slack uses AZs as cells within one region.
- “Draining an AZ is the same as killing servers.”  
  📄 From the source: draining is graceful and should not abandon in-flight requests.
- “If you have multiple AZs, you automatically get multi-AZ availability.”  
  📄 From the source: cross-AZ dependencies and gray failures can still create user-visible impact.
- “Siloing is only an ops trick.”  
  It’s an architectural constraint that reshapes service discovery, dependency graphs, and sometimes data models.

## 13. Revision cheat sheet
- **Problem**: gray failure + fanout + strong consistency → one AZ issue impacts all users.
- **Goal**: drain traffic from an AZ within **5 min**, safely, incrementally (**1%**), without relying on that AZ.
- **Key mechanism**: **silo services per AZ** + **edge Envoy weighted routing** controlled by **Rotor (xDS)**.
- **Drain action**: set AZ weight to **0**; in-flight continues, new requests avoid AZ.
- **Main tradeoff**: capacity headroom + special handling for strongly consistent systems (e.g., Vitess).

## 14. Self-test questions

1. Why can high fanout turn tiny RPC failure rates into large user-visible error rates?
<details><summary>Answer</summary>
Because the request succeeds only if many dependent calls succeed. With \(N\) required calls and per-call success \(p\), request success is roughly \(p^N\), which drops quickly as \(N\) grows.
</details>

2. What makes gray failures hard to remediate automatically?
<details><summary>Answer</summary>
Different components observe different failures at the same time, so automated ejection/health logic can be inconsistent and oscillatory. You may also need to record failures before acting, which is too slow during incidents.
</details>

3. In Slack’s design, why does siloing make an edge drain effective?
<details><summary>Answer</summary>
If services only talk within their AZ, then stopping new user requests from entering an AZ causes the internal service graph in that AZ to naturally go idle, without needing every internal client to implement drain logic.
</details>

4. Why does strong consistency (leader per shard) complicate draining?
<details><summary>Answer</summary>
Even if you stop new traffic to an AZ, writes for shards whose leaders are in that AZ can still fail unless leadership is moved (failover/promotion) to another AZ.
</details>

5. What does “drain must not rely on the drained AZ” rule out?
<details><summary>Answer</summary>
Any approach that requires contacting servers inside the failing AZ (e.g., SSHing to flip health checks, or relying on an AZ-local controller) because those resources may be unreachable during the incident.
</details>

6. What’s a key capacity implication of being able to drain one AZ in a 3-AZ region?
<details><summary>Answer</summary>
You need enough headroom so the remaining two AZs can absorb all traffic. Roughly, you can’t run much above ~66% utilization per AZ in steady state if you want to survive losing one AZ without overload.
</details>

## ✅ Source coverage map
| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Summary | Migrated critical services to cellular over ~1.5 years, goals: redundancy + blast radius | 📰 plain English; TL;DR |
| Summary | Series will cover reasons, topology tradeoffs, strategies for shipping changes | 📰 plain English (end); Critical evaluation & Interview angle |
| Background: incident | 2021-06-30 outage in us-east-1 AZ link | 📰 plain English; §2 |
| Background: incident timeline | 11:45 start, 12:33 removed, 5:22 repeats, 5:31 removed permanently | 📰 plain English |
| Multi-regional edge, single-region core | Global edge, but core compute in multi-AZ us-east-1 | 📰 plain English; §2 |
| Question | Why did single AZ failure cause user-visible errors? | 📰 plain English; §2 |
| Fanout | One API request may fan out into hundreds of RPCs | 📰 plain English; §1.3; §2 |
| Failure detection difficulty | Must record failures before excluding backends | 📰 plain English; §2 |
| Strong consistency example | Vitess requires single backend for write | 📰 plain English; §1.4; §5.6 |
| Gray failure definition | Different components have different views of availability | 📰 plain English; §1.2 |
| Gray failure details | Impacted AZ sees local OK, remote bad; vice versa; even same AZ differs by network path | 📰 plain English; §1.2 |
| Human judgment motivation | Operators could see “avoid this AZ” from AZ-sliced graphs | 📰 plain English; §2 |
| Goal 1 | Drain as much traffic as possible within 5 minutes | 📰 plain English; §6.1 |
| Goal 2 | Drains must not create user-visible errors | 📰 plain English; §8; §10 Q2 |
| Goal 3 | Drains/undrains incremental, down to 1% | 📰 plain English; §4; §5.3 |
| Goal 4 | Drain must not rely on resources in drained AZ | 📰 plain English; §5.4; Self-test Q5 |
| Naive client approach | Too hard due to many languages | 📰 plain English; §5.1 |
| Discovery complexity | xDS, Consul API, DNS; DNS can’t express AZ draining | 📰 plain English; §5.1 |
| OSS constraint | Vitess changes would imply forks/upstreaming | 📰 plain English; §5.1 |
| Strategy: siloing | Services only receive/send within their AZ | 📰 plain English; §1.6; §5.1 |
| Effect of siloing | Each service appears as N virtual services; drain by routing user requests away | 📰 plain English; §4 |
| Architecture diagrams | Original cross-AZ vs siloed architecture | §5.1 ASCII; §3 Mermaid |
| Edge focus | With siloing, traffic-shifting only needs to happen at the user entry point | §3; §4 |
| Migration HAProxy → Envoy | Invested in Envoy/xDS ecosystem for edge LBs | 📰 plain English; Keywords; §5.2 |
| Rotor | In-house xDS control plane configures edge Envoys | 📰 plain English; §3; §5.2 |
| Envoy features | Weighted clusters + RTDS for dynamic weights | 📰 plain English; §5.2–§5.3 |
| Drain behavior | Weight 0 drains new requests, in-flight continue | 📰 plain English; §4; §10 Q2 |
| Why goals satisfied | Seconds propagation, graceful, 1% granularity, control plane resilient | 📰 plain English; §5.3–§5.4 |
| Drain graph knees | Knees show low propagation time + high granularity | §5.7 |
| Next post teaser | Will dive into siloing details, non-siloable services, ops changes | 📰 plain English (end); Critical evaluation |

## References
- Slack Engineering: [Slack’s Migration to a Cellular Architecture](https://slack.engineering/slacks-migration-to-a-cellular-architecture/)
- InfoQ: [Slack's Migration to a Cellular Architecture (talk transcript)](https://www.infoq.com/presentations/slack-cellular-architecture/)
