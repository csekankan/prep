# How Uber ensures Apache Cassandra®’s tolerance for single-zone failure — Explained

> **Concept:** 05-databases-storage-and-caching
> **Source:** [How Uber ensures Apache Cassandra®’s tolerance for single-zone failure](https://www.uber.com/in/en/blog/single-zone-failure-tolerance/) · Uber Engineering · 2024-06-20
> **Related sources used:** [`notes/uber/uber-cassandra-operations.md`](uber-cassandra-operations.md)
> **Access notes:** Source text was provided from a local cache (first line contains the URL). Original images weren’t captured, so diagrams are recreated from the text.
> **Reading time:** ~60 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: Uber has run Apache Cassandra as a managed database service for **6+ years**, supporting **mission-critical OLTP** workloads at **millions of queries per second** and **petabytes of data**. Their clusters span **multiple zones per region** (and multiple regions). High availability is essential, so they want Cassandra to stay available even if **an entire zone goes down**.

📄 From the source: They call this property **SZFT**: *Single Zone Failure Tolerant*. The key idea is simple: Cassandra uses **multiple replicas** (copies) of each data record. If a minority of copies is unavailable, the majority can still serve requests. But you only get this benefit if replica copies aren’t accidentally concentrated in the same zone.

📄 From the source (Figure 1): With **replication factor RF=3**, a data record is available when a **majority** of its replicas are available. If **zone 1 fails**:

- **Record 1 becomes unavailable** when it loses **two** of its three replicas (both were in the failed zone).
- **Record 2 stays available** when it loses only **one** replica (replicas were more evenly spread).

📄 From the source: The goal is to make *every* record look like “Record 2”: place replicas **evenly across zones** so any single-zone outage removes only a **minority** of replicas.

📄 From the source: Cassandra already has a built-in mechanism to separate replicas by “groups” using **`dc`** and **`rack`** (configured in `cassandra-rackdc.properties`). When you use `NetworkTopologyStrategy`, Cassandra tries to place replicas across **as many racks as possible** within a datacenter.

📄 From the source (Figure 2): The “desired setup” for SZFT is to group nodes by **zone**, so each zone acts like a distinct **rack**. With **RF=3** across three zones, each record’s replicas can be spread so that losing any one zone still leaves **two healthy replicas**.

📄 From the source (Figure 3): Uber’s older setup did *not* use rack awareness. All nodes in a region had the same default rack value, so Cassandra saw **only one rack**. That meant two (or even all three) replicas for some records could end up in the **same zone**, making a single zone outage able to break majority availability.

📄 From the source: Fixing this, at a high level, means migrating from:

- A **single-rack** setup (everything in rack=default), to
- A **multi-rack** setup where **rack = zone**.

📄 From the source: The migration was not trivial, and Uber highlights two main challenges.

### Challenge 1 (core): in-place transition wasn’t an option

📄 From the source (Figure 4): Changing rack assignments in-place is impractical because introducing the **first node** with a new rack value into a single-rack cluster creates an immediate **hotspot**.

📄 From the source: Why? Because Cassandra’s replica placement tries to place replicas on **as many unique racks as possible**. The moment a second rack exists, *every* data record will try to place a replica on that rack. If that rack has only **one node**, that node becomes “a replica for everything.”

📄 From the source: Given that constraint, Uber’s only viable option was a **parallel-ring migration** in each region:

1. Create a **new ring** (or a new “dc” entry under `NetworkTopologyStrategy`) within the same region, configured as multi-rack (rack=zone) to satisfy SZFT.
2. **Rebuild** the new ring from the old ring.
3. **Swap traffic** from old ring to new ring.
4. **Remove** the old ring.

📄 From the source: Uber set principles for the whole migration:

- **Zero customer involvement** (no customer code/routing changes required)
- **High availability** (no downtime)
- **Maintain existing performance SLOs** (e.g., latency)
- **Rollback capability** (switch back and forth in emergencies)

📄 From the source: They then detail a rebuild procedure with phases:

- Phase 1: Provision new “offline” multi-rack nodes (native transport disabled)
- Phase 2: Include the new ring in keyspace replication so it receives **live writes** (cross-dc replication)
- Phase 3: Run `nodetool rebuild` to sync **historical data**
- Phase 4: Flip traffic by enabling native transport on the new ring and disabling it on the old ring
- Phase 5: Remove old ring from replication and decommission old nodes
- Phase 6: Repeat region-by-region

### Cassandra client enhancement (how traffic switches with “no client actions”)

📄 From the source: Uber achieved “no client-side actions” because their internal forks of GoCQL and Java drivers can **dynamically switch** without restarts. The client expectations were:

1. Clients get initial **contact points** from the same region.
2. Clients choose **coordinator nodes** from the same region.
3. Clients automatically connect to the new ring after the Phase 4 native-transport flip.

📄 From the source: To meet (1), they built a microservice that returns the local-region node list for a cluster name (integrated with their Cassandra control plane). To meet (2), they added a host filter that excludes remote-region coordinators. To meet (3), they standardized load balancing to **TokenAware + RoundRobin** and removed `DCAwarePolicy` because it “pins coordinator selection to the old ring.”

📄 From the source: They also point out that open-source clients already react to native-transport enable/disable by dropping connections and connecting to newly enabled nodes, as long as client policies don’t artificially lock onto the old ring.

📄 From the source: Finally, they note an important protection in multi-region clusters: region-based coordinator selection plus `LOCAL_QUORUM` reads/writes ensures that rebuilding one region doesn’t impact clients in other regions.

### Challenge 2 (mentioned, not detailed): uneven spare capacity across zones

📄 From the source: The zone=rack approach requires **enough zones** (
number of zones  replication factor). It also requires spare capacity to be **uniform** across zones so each rack can scale evenly.

📄 From the source: In practice, capacity can be uneven. When urgent horizontal scaling conflicts with SZFT, Uber says they must prioritize immediate performance needs. Once capacity arrives in other zones, they want automation that can **relocate** nodes to restore SZFT with minimal replacements. They don’t expand on this, but they claim they’re prepared via automation from their Stateful Platform team.

### Highlights and conclusion

📄 From the source: Uber reports the project’s success as:

1. Rollout completed on the **vast majority** of their Cassandra fleet.
2. For **months after rollout**, no issues were seen.
3. During rollout, **no major incident** occurred.
4. Migration was entirely **transparent** to stakeholders.
5. They ran tests “virtually” bringing down an entire production zone, and stakeholders were **unaffected**.

📄 From the source: The conclusion reiterates what they showed: why SZFT matters, why their previous rack configuration wasn’t SZFT, the parallel-ring approach to migrate safely, and the client-side enhancements that made traffic switching possible without customer involvement.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| SZFT | Single Zone Failure Tolerant, meaning a Cassandra deployment remains available when any single availability zone fails. |
| Apache Cassandra | A distributed, replicated wide-column database. Here it is run as a managed service for OLTP workloads. |
| OLTP | Online transaction processing, many small reads/writes that need low latency and high availability. |
| Region | A geographic area containing multiple availability zones. Uber operates Cassandra across regions. |
| Availability zone (AZ) | A correlated failure domain (power/network). A zone outage can take down many nodes at once. |
| Replica | One stored copy of a partition’s data on a node. Cassandra keeps multiple replicas for availability. |
| Replication factor (RF) | Number of replicas per partition within a replication scope (here, per region/datacenter). |
| Majority / quorum | “More than half” of replicas. With RF=3, a majority is 2 replicas. |
| Replica placement | The algorithm that chooses which nodes store replicas for each token range/partition. |
| Failure domain | A grouping where failures are correlated (zone is the failure domain Uber is modeling). |
| `NetworkTopologyStrategy` | Cassandra replication strategy that knows about datacenters and racks and tries to spread replicas across racks. |
| Datacenter (`dc`) | Cassandra topology label used by `NetworkTopologyStrategy`. Uber effectively uses “region” as a datacenter label, and creates a second dc during migration. |
| Rack (`rack`) | Cassandra topology label used to separate replicas within a dc. Uber maps rack values to zones. |
| `cassandra-rackdc.properties` | Per-node file that sets `dc` and `rack` labels used for topology-aware replica placement. |
| Multi-rack setup | A configuration where a dc has multiple rack values, enabling rack-aware placement across zones. |
| Single-rack setup | A configuration where all nodes share one rack value, so rack-aware placement can’t spread replicas by zone. |
| Ring | Cassandra’s logical structure for partitioning/token ranges. The blog uses “new ring” to mean a parallel set of nodes in the same region. |
| Cross-dc replication | Cassandra’s ability to replicate writes across multiple datacenters under `NetworkTopologyStrategy`. |
| Keyspace replication settings | The keyspace-level configuration that defines RF per dc (e.g., `region1:3`, `region1_new:3`). |
| Live writes | New writes happening during migration that must reach both old and new rings. |
| Historical data | Data written before the new ring existed, which must be streamed over to complete migration. |
| `nodetool rebuild` | A Cassandra operation to stream data from an existing datacenter into another, used to backfill historical data. |
| Streaming | Bulk transfer of partitions/SSTables between nodes to build replicas, used in rebuild/backfill. |
| Native transport | Cassandra’s CQL wire protocol endpoint. Disabling it makes nodes “non-connectable” by clients for queries. |
| CQL | Cassandra Query Language, the client protocol used for application reads/writes (over native transport). |
| Contact points | Initial node addresses a driver uses to discover cluster topology and connect. |
| Coordinator node | The Cassandra node that coordinates a given client operation (forwards to replicas and gathers responses). |
| Host filter | Driver logic to exclude certain nodes from being chosen (Uber adds “exclude remote regions”). |
| Token-aware load balancing | Driver strategy that routes requests to replicas for the partition token to reduce hops. |
| Round-robin load balancing | Driver strategy that distributes requests across eligible nodes evenly. |
| `DCAwarePolicy` | A driver policy that pins coordinator selection to a configured dc, which can prevent switching to a new ring. |
| `LOCAL_QUORUM` | A consistency level that requires quorum acknowledgements only within the local datacenter/region. |
| Hotspot | A node that receives disproportionate load/streaming because placement makes it a replica for too much data. |
| Control plane | Uber’s management system for Cassandra topology and automation (referenced indirectly via the contact-info service integration). |
| Stateful Platform team | Uber team mentioned as owning capacity/control-plane automation for storage platforms. |

## TL;DR (5 bullets max)

- **📄 Replica placement is the root cause:** RF=3 isn’t SZFT if replicas can concentrate in one zone.
- **📄 Fix is topology-aware placement:** Set `rack = zone` so `NetworkTopologyStrategy` spreads replicas across zones.
- **📄 In-place migration creates hotspots:** the first node in a new rack becomes a replica for too much data.
- **📄 Migration pattern:** build a parallel ring (new dc), sync live writes + rebuild historical data, flip native transport, then decommission old ring.
- **📄 Client changes make it transparent:** local contact points + local coordinator selection + avoid `DCAwarePolicy` so drivers naturally switch on native-transport flip.

## 1. Prerequisites — concepts you need first

### 1.1 Correlated failures and “failure domains” (zone vs region)

**What it is:** A failure domain is a group where failures happen together. A zone outage might take out many nodes at once.

**Why it matters here:** SZFT isn’t about “one node down.” It’s about “an entire zone down.” Replica placement must ensure any single zone contains only a minority of replicas for every partition.

**How it works (tiny example):**

- 💭 Assumption / hypothetical: You have 3 zones (A/B/C) and RF=3.
- Bad placement: key `trip_id=99` has replicas in A, A, B.
- Zone A outage removes 2 replicas at once, leaving only 1.

### 1.2 Partitions, tokens, and why Cassandra has “replicas per key”

**What it is:** Cassandra partitions data by a partition key and assigns partitions to token ranges, with multiple replicas for each range.

**Why it matters here:** “SZFT” is really “for every partition key, replicas are spread across zones.” It’s not enough that nodes are in different zones on average.

**How it works (tiny example):**

- 💭 Assumption / hypothetical: `rides(trip_id PRIMARY KEY, rider_id, ...)`.
- Partition key `trip_id=123` maps to a token range.
- With RF=3, that partition is stored on 3 nodes chosen by placement rules.

### 1.3 RF and quorum math (why RF=3 is special)

**What it is:** With replication factor RF, a quorum is a majority: 
\(\text{QUORUM} = \lfloor RF/2 \rfloor + 1\).

**Why it matters here:** Uber’s key claim in Figure 1 relies on majority availability: losing 2 of 3 replicas breaks quorum.

**How it works (tiny example):**

- If RF=3, quorum is 2.
- If a zone outage removes 1 replica, you can still get 2 acks.
- If a zone outage removes 2 replicas, you cannot.

### 1.4 `dc` and `rack` labels (how Cassandra encodes topology)

**What it is:** Cassandra nodes have a datacenter (`dc`) and rack (`rack`) label.

**Why it matters here:** Uber uses `rack` to represent zones, so the placement algorithm can avoid putting multiple replicas in the same zone.

**How it works (tiny example):**

- 💭 Assumption / hypothetical `cassandra-rackdc.properties` on a node in zone B:

```properties
# illustrative

dc=region1
rack=zone-b
```

### 1.5 `NetworkTopologyStrategy` (how rack awareness becomes a guarantee)

**What it is:** A replication strategy that assigns a per-datacenter RF and tries to spread replicas across racks.

**Why it matters here:** With racks=zones and racks ≥ RF, it becomes possible for every partition’s replicas to be split across zones (the SZFT property Uber wants).

**How it works (tiny example):**

- 💭 Assume 3 racks (zone-a/b/c) and RF=3 in that dc.
- Placement can choose 1 replica per rack.

### 1.6 Native transport and why “disable CQL” creates an “offline ring”

**What it is:** Native transport is Cassandra’s CQL endpoint. Disabling it prevents applications from querying a node.

**Why it matters here:** Uber provisions the new ring with native transport disabled so it can receive replicated writes/streams without accidentally taking production traffic before it is ready.

**How it works (tiny example):**

- New ring nodes join and replicate data.
- Clients cannot connect to them until native transport is enabled.

## 2. The problem

### Context and requirements

📄 From the source: Uber’s Cassandra service runs at **millions of QPS** and **petabytes** of data across zones and regions. High availability is required.

📄 From the source: They want Cassandra availability to be unaffected when **a single zone goes down**.

### What broke in the previous architecture

📄 From the source (Figure 3): Uber had effectively a **single-rack** configuration because all nodes used the same rack value. Replica placement could not separate replicas by zone.

📄 From the source (Figure 1): As a result, some records could lose a **majority** of replicas when one zone fails.

### Why a new design was necessary

📄 From the source: They needed to convert a large fleet to SZFT **in real time**, with:

- zero customer involvement,
- zero downtime,
- preserved performance SLOs,
- rollback capability.

## 3. The solution at a glance

**📄 From the source:** Map zones to Cassandra racks and migrate using a parallel ring within each region.

```mermaid
flowchart LR
  subgraph R1["Region 1"]
    subgraph Z1["Zone A (rack=zone-a)"]
      O1["Old ring nodes"]
      N1["New ring nodes"]
    end
    subgraph Z2["Zone B (rack=zone-b)"]
      O2["Old ring nodes"]
      N2["New ring nodes"]
    end
    subgraph Z3["Zone C (rack=zone-c)"]
      O3["Old ring nodes"]
      N3["New ring nodes"]
    end
  end

  App["App in region 1"] -->|"CQL via drivers"| OldCQL["Old ring (native transport ON)"]
  App -->|"CQL after flip"| NewCQL["New ring (native transport ON later)"]

  OldCQL <-->|"replication + streaming"| NewCQL
```

**One-paragraph explanation:** Uber wants “every partition has ≤1 replica per zone.” Cassandra can do that if nodes have distinct rack values per zone. But you can’t safely introduce rack diversity into a single-rack ring without hotspots, so they create a new ring (new dc), keep it offline, sync it up, flip client connectivity by toggling native transport, then remove the old ring.

## 4. How it works — step by step

### Running example: migrate one region without downtime

We’ll track one cluster with three zones in **region1**.

- 💭 Assumption / hypothetical keyspace: `rides`
- 📄 From the source: replication factor is illustrated as **RF=3**

#### Step 0: Old state (not SZFT)

📄 From the source: all nodes effectively have the same rack value, so racks don’t map to zones.

```mermaid
flowchart TB
  subgraph Old["Old ring in region1 (single rack)"]
    Z1["Zone A"] --> R["rack=default"]
    Z2["Zone B"] --> R
    Z3["Zone C"] --> R
  end

  P["One partition"] -->|"replicas can cluster"| Bad["2 replicas might land in Zone A"]
```

#### Step 1: Provision a new offline ring (Phase 1)

📄 From the source: create a new ring in the same region with nodes evenly spread across zones, with rack assignments based on zone, and with **native transport disabled**.

```mermaid
flowchart LR
  subgraph New["New ring region1_new (native transport OFF)"]
    A["rack=zone-a"]
    B["rack=zone-b"]
    C["rack=zone-c"]
  end

  App["Applications"] -. "cannot connect" .-> New
```

#### Step 2: Replicate live writes to the new ring (Phase 2)

📄 From the source: change keyspace replication so the new ring receives live writes via cross-dc replication.

💭 Assumption / hypothetical CQL (illustrative):

```sql
ALTER KEYSPACE rides WITH replication = {
  'class': 'NetworkTopologyStrategy',
  'region1': 3,
  'region1_new': 3
};
```

#### Step 3: Backfill historical data (Phase 3)

📄 From the source: run `nodetool rebuild` on every node in `region1_new` so it streams historical data from the old ring.

💭 Assumption / hypothetical command (exact flags vary by Cassandra version):

```bash
nodetool rebuild region1
```

#### Step 4: Switch traffic (Phase 4)

📄 From the source: enable native transport on the new ring nodes, then disable native transport on the old ring nodes.

📄 From the source: drivers can discover the change and connect to the newly enabled nodes, if not pinned to the old ring by policy.

#### Step 5: Remove the old ring (Phase 5)

📄 From the source: alter keyspaces so the old ring is no longer in replication, then decommission old nodes.

#### Step 6: Repeat per region (Phase 6)

📄 From the source: after one region is SZFT, repeat for other regions.

### Sequence diagram: the full “parallel ring” migration

```mermaid
sequenceDiagram
  autonumber
  participant Ops as Ops / automation
  participant Old as Old ring (region1)
  participant New as New ring (region1_new)
  participant Client as Cassandra client driver

  Ops->>New: Phase 1, provision multi-rack nodes\n(native transport OFF)
  Ops->>Old: Phase 2, include region1_new in keyspace replication
  Old-->>New: Live writes replicate cross-dc
  Ops->>New: Phase 3, nodetool rebuild (historical backfill)
  Ops->>New: Phase 4, enable native transport
  Ops->>Old: Phase 4, disable native transport
  Client->>New: Discover endpoints and connect\n(no restart)
  Ops->>Old: Phase 5, remove from replication and decommission
```

## 5. Deep dive — internals

### 5.1 Rack-aware placement and what SZFT really requires

In simple terms: **SZFT means “each partition has at most 1 replica per zone.”** You only get that if Cassandra’s placement logic knows zones.

📄 From the source: Cassandra groups nodes using `dc` and `rack`. With `NetworkTopologyStrategy`, it places replicas across as many racks as possible.

Worked example: RF=3 across 3 zones

| Placement for one partition | Zone outage impact | SZFT? |
|---|---|---|
| A, A, B | Lose zone A  remaining replicas = 1 | No |
| A, B, C | Lose any zone  remaining replicas = 2 | Yes |

Recreated diagram (Figure 1 concept)

```mermaid
flowchart LR
  subgraph Z1["Zone 1"]
    R1a["Replica"]
    R1b["Replica"]
  end
  subgraph Z2["Zone 2"]
    R2["Replica"]
  end
  subgraph Z3["Zone 3"]
    None["(no replica)"]
  end

  Rec1["Record 1"] --> R1a
  Rec1 --> R1b
  Rec1 --> R2

  ZDown["Zone 1 down"] -.-> R1a
  ZDown -.-> R1b

  Note1["After outage: only 1 replica alive\n(quorum fails for RF=3)"]
```

### 5.2 Why Uber’s old setup wasn’t SZFT (single rack)

In simple terms: **If every node has the same rack value, Cassandra can’t separate replicas by zone.**

📄 From the source: Uber used a single unique rack (default) for all nodes, so racks didn’t represent zones.

Recreated diagram (Figure 3 concept)

```mermaid
flowchart TB
  subgraph Region["One region with 3 zones"]
    ZA["Zone A"] --> R["rack=default"]
    ZB["Zone B"] --> R
    ZC["Zone C"] --> R
  end

  P["Partition"] -->|"replica placement\ncan't avoid zones"| Risk["2/3 replicas might land in same zone"]
```

### 5.3 Why in-place migration creates hotspots

In simple terms: **the first node in a new rack becomes a replica target for too much data, too fast.**

📄 From the source: when a new rack appears, Cassandra tries to put a replica on that rack for every data record. With only one node in that rack, it becomes overloaded.

Recreated diagram (Figure 4 concept)

```mermaid
flowchart LR
  subgraph Old["Old ring: only rack=default"]
    D1["Many nodes"]
  end
  subgraph NewRack["New rack appears (rack=zone-b)"]
    X["Single new node"]
  end

  Many["Many partitions"] -->|"need a replica\n in new rack"| X
  Note["Result: hotspot\n(streaming + load concentrates)"] --> X
```

### 5.4 The rebuild procedure (Phases 1–6)

In simple terms: **build a parallel ring, keep it offline, sync it, flip traffic, then delete the old ring.**

📄 From the source: Uber’s phases are designed to maintain availability, SLOs, and rollback.

Recreated “phases” diagram (Figures 5–9 concept)

```mermaid
flowchart TB
  P1["Phase 1\nProvision new ring\n(native transport OFF)"] --> P2["Phase 2\nAdd new ring to replication\n(receive live writes)"]
  P2 --> P3["Phase 3\nBackfill historical\n(nodetool rebuild)"]
  P3 --> P4["Phase 4\nTraffic switch\n(enable new, disable old)"]
  P4 --> P5["Phase 5\nRemove old ring\n(decommission)"]
  P5 --> P6["Phase 6\nRepeat other regions"]
```

Operational “why” behind each phase (explained, not implied)

- Phase 1: You want the new nodes present and labeled correctly (rack=zone), but you don’t want clients to connect yet.
- Phase 2: You need dual-write replication so new writes aren’t lost during the backfill.
- Phase 3: You must transfer old data so the new ring is complete.
- Phase 4: You need a clean traffic cutover point that doesn’t require client restarts.
- Phase 5: You stop paying for maintaining two rings.
- Phase 6: You keep blast radius smaller by doing it region by region.

### 5.5 Separating “live write sync” from “historical backfill”

In simple terms: **live writes keep arriving during migration, so you need two pipelines: ongoing replication + one-time backfill.**

📄 From the source: Uber uses cross-dc replication (by adding the new ring to keyspace replication) for live writes, and `nodetool rebuild` for historical data.

Worked example timeline

| Time | Old ring | New ring |
|---|---|---|
| Before Phase 2 | serves all traffic | empty / offline |
| After Phase 2 | serves traffic, emits replicated writes | receives new writes (still missing old data) |
| After Phase 3 | serves traffic | has old + new data |
| After Phase 4 | native transport OFF | native transport ON and serves traffic |

### 5.6 Traffic switching mechanics and driver requirements

In simple terms: **Uber flips which ring is connectable by toggling native transport, and relies on drivers + policies to follow the connectable nodes.**

📄 From the source: clients must (1) start with local-region contact points, (2) choose local-region coordinators, (3) reconnect to the new ring after the flip.

Recreated “client view” diagram

```mermaid
flowchart LR
  Client["Client (in region1)"] -->|"ask: cluster name"| Svc["Contact-info microservice"]
  Svc -->|"returns: nodes in region1"| Client

  Client -->|"connect to native transport"| Ring["Whichever ring has native transport enabled"]
  Client -->|"host filter"| LocalOnly["exclude remote regions"]
```

📄 From the source: Uber removed `DCAwarePolicy` because it pins selection to the old ring, and used TokenAware + RoundRobin so switching is possible.

### 5.7 Challenge 2: capacity non-uniformity across zones (what it implies)

In simple terms: **rack=zone only works if each zone has enough capacity to hold its share of replicas.**

📄 From the source: you need (a) zones ≥ RF, and (b) uniform spare capacity. If urgent scaling conflicts with SZFT, Uber prioritizes performance, then later relocates nodes to restore SZFT using automation.

A practical decision table (generic)

| Situation | What you optimize first | Why |
|---|---|---|
| Sudden latency/regression, zone capacity uneven | Performance | Unavailable service is worse than temporarily weakened SZFT |
| Capacity becomes available in all zones | Restore SZFT | Return to intended fault tolerance |

## 6. Scaling & performance math

### 6.1 Capacity constraint: zones must be at least RF

📄 From the source: For zone=rack SZFT, **number of zones ≥ RF**.

🧠 Engineering knowledge: If zones < RF, placement must reuse zones for multiple replicas, so a zone outage can remove a majority for some partitions.

### 6.2 Streaming/backfill cost (why SLO preservation is non-trivial)

💭 Assumption / hypothetical: A region contains \(D=1\,\text{PB}\) of data that must be rebuilt into the new ring over \(T=10\) days.

Required average aggregate throughput:

\[
\frac{1\times 10^{15}}{10\times 24\times 3600} \approx 1.16\times 10^9\,\text{bytes/s} \approx 1.16\,\text{GB/s}
\]

Interpretation:

- That throughput competes with foreground OLTP traffic.
- So “zero downtime” doesn’t mean “zero risk.” It means careful throttling, monitoring, and rollback.

### 6.3 Why the hotspot is catastrophic (back-of-envelope intuition)

💭 Assumption / hypothetical: If you accidentally make one node the designated replica for even 20% of partitions (because it’s the only node in a new rack), it will see:

- massive streaming to acquire those ranges,
- elevated read/write load as requests target its replicas,
- cascading timeouts that can spread load to other nodes.

This is why Uber treats in-place rack introduction as “not an option.” (📄)

## 7. Design decisions & alternatives

### 7.1 Why “rack=zone” is the direct fix

📄 From the source: Cassandra already has topology-aware placement using rack groups. Uber wasn’t using it (single rack), so enabling it is the simplest mechanism-level fix.

### 7.2 Alternatives and tradeoffs (generic, not Uber-specific)

| Option | What it changes | Pros | Cons |
|---|---|---|---|
| **rack=zone + NTS** | Placement respects zones | Directly enforces SZFT for RF=3 with 3 zones | Requires correct automation for `dc/rack`; migration complexity |
| **Higher RF (e.g., 5)** | More replicas | Can tolerate more replica loss | Higher storage + write cost; still not guaranteed if replicas still cluster |
| **Multi-region failover** | Serve from another region | Handles regional outages | Latency and operational complexity; different client routing |
| **Application-level caching / fallbacks** | Reduce DB dependency | Can reduce impact | Doesn’t fix correctness/availability at the storage layer |

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Zone outage | Zone health + node down alerts | SZFT: quorum still possible, non-SZFT: partial unavailability | Serve from surviving zones; repair when zone returns | Ensure rack=zone + racks ≥ RF; regularly test zone failure (📄) |
| Misconfigured `rack` values | Topology audits; imbalance dashboards | Replica clustering defeats SZFT | Correct config; may require streaming/rebuild | Strong config management + validation in control plane |
| Hotspot if racks introduced in-place | Node CPU/disk/net metrics | Latency spikes, instability | Abort change; move to parallel-ring plan | Never introduce a rack with 1 node into single-rack ring (📄) |
| Backfill overload | Streaming/compaction/disk metrics | SLO regression | Throttle rebuild; schedule in waves | Capacity planning + pacing + canaries |
| Traffic flip fails (drivers pinned) | Client error rate during flip | Outage or partial brownout | Re-enable old ring native transport; roll back | Driver policies: avoid pinning, ensure host discovery |
| Zones < RF | Topology constraints check | SZFT impossible by construction | Increase zones or adjust RF/strategy | Enforce “zones ≥ RF” guardrail (📄) |

## 9. Critical evaluation

- **Strengths (why this is robust)**
  - 📄 Makes zone failure tolerance a placement invariant (“rack=zone”).
  - 📄 Migration keeps rollback: two rings exist during cutover.
  - 📄 Client improvements remove stakeholder involvement, which is crucial at fleet scale.

- **Weaknesses / hidden assumptions**
  - 🧠 Assumes a “zone outage” is the primary failure. Region-wide failures still exist.
  - 🧠 The approach relies on strict correctness of topology metadata and automation.
  - 📄 Challenge 2 hints at a real constraint: capacity asymmetry can force temporary SZFT violations.

- **Improvements (generic suggestions)**
  - 🧠 Add continuous verification: “for each keyspace, racks ≥ RF and rack distribution is within tolerance.”
  - 🧠 Make the control plane block changes that would violate SZFT unless explicitly overridden.

## 10. Interview angle (Staff / Principal)

### How to present this design

Tell it as: “We made failure domains first-class, and used a safe migration pattern when in-place change was unsafe.”

- Problem: RF=3 across zones but not zone-aware, so zone outage can break quorum.
- Mechanism: Use rack awareness by mapping rack to zone.
- Constraint: Adding a new rack node into a single-rack ring creates hotspots.
- Solution: Parallel ring migration + backfill + native-transport flip.
- Customer impact: No downtime, no client involvement, rollback available.

### Follow-up questions (with model answers)

- **Q: Why isn’t ‘RF=3 across 3 zones’ automatically SZFT?**
  <details><summary>Answer</summary>
  RF=3 only says “3 replicas,” not “3 zones.” If placement doesn’t enforce zone separation, two replicas can land in one zone, and a single zone outage can remove a majority for some partitions. (📄 Figure 1)
  </details>

- **Q: What is the smallest configuration that can be SZFT for RF=3?**
  <details><summary>Answer</summary>
  You need at least 3 zones (racks), and you need placement that spreads replicas across racks so each partition has at most 1 replica per zone. (📄)
  </details>

- **Q: Why does introducing the first node in a new rack create a hotspot?**
  <details><summary>Answer</summary>
  Cassandra tries to place replicas across as many racks as possible. When only one node exists in the new rack, that node becomes the only candidate for “the replica in that rack” for many partitions, concentrating streaming and load. (📄 Figure 4)
  </details>

- **Q: Why disable native transport on the new ring at first?**
  <details><summary>Answer</summary>
  Because you want the new nodes to exist and receive replicated data, but you don’t want applications to query them until they are fully synced and ready. Disabling native transport makes them effectively offline to CQL clients. (📄 Phase 1)
  </details>

- **Q: How can traffic switch with no customer involvement?**
  <details><summary>Answer</summary>
  Uber standardizes driver behavior: local contact points, local coordinator selection, and policies that allow switching when native transport flips. Drivers then drop connections to disabled nodes and connect to newly enabled nodes without restarts. (📄)
  </details>

### Common mistakes

- Treating “zones” as a deployment detail instead of a placement constraint.
- Attempting an in-place rack migration and creating hotspots.
- Forgetting that driver policies can pin traffic to a topology you’re trying to remove.

## 11. Key insights & reusable patterns

- **Replica placement is part of correctness.** You can’t “RF your way out” of correlated failures.
- **Encode failure domains into topology metadata** (rack=zone), then let placement enforce it.
- **When an in-place change is unsafe, use parallel infrastructure + sync + flip + delete.** This pattern generalizes beyond Cassandra.

## 12. Common misconceptions

- “If my nodes are spread across zones, replicas are spread across zones.”
  - Not unless rack/zone is part of placement.

- “Clients will automatically follow topology changes.”
  - They might, but driver policies can prevent it (e.g., pinning to old ring). Uber explicitly changed this. (📄)

## 13. Revision cheat sheet

- **SZFT target:** for every partition with RF=3, replicas should be 1 per zone.
- **Mechanism:** set `rack` values to zones; use `NetworkTopologyStrategy`.
- **Key constraint:** never introduce a second rack into a single-rack ring by adding a single node (hotspot).
- **Migration:** new offline ring  replicate live writes  rebuild historical  flip native transport  decommission old ring.
- **Client requirements:** local contact points, local coordinator selection, avoid pinning policies.

## 14. Self-test questions

1) In Figure 1, why does “record 1” become unavailable when zone 1 fails?
<details><summary>Answer</summary>
Because record 1 had a majority of its replicas (2 of 3) in zone 1. When that zone fails, only 1 replica remains, which is below quorum for RF=3.
</details>

2) What configuration change enables SZFT in Uber’s design?
<details><summary>Answer</summary>
Mapping Cassandra `rack` values to availability zones (multi-rack) so `NetworkTopologyStrategy` spreads replicas across zones.
</details>

3) Why do you need both Phase 2 and Phase 3?
<details><summary>Answer</summary>
Phase 2 ensures new writes are replicated to the new ring during migration. Phase 3 backfills historical data written before the new ring existed.
</details>

4) Why is “zones ≥ RF” required for SZFT when rack=zone?
<details><summary>Answer</summary>
If there are fewer zones than RF, Cassandra must place multiple replicas in the same zone. Then a single zone outage can remove multiple replicas for a partition and break quorum.
</details>

5) What is the role of native transport toggling in the traffic switch?
<details><summary>Answer</summary>
Uber uses it as the cutover mechanism: enabling native transport on the new ring makes it connectable, and disabling it on the old ring forces drivers to drop old connections and connect to the new endpoints.
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Title | Uber ensures Cassandra tolerance for single-zone failure | 📰 intro; TL;DR |
| Date | June 20, 2024 | Header |
| Authors | Gabriele Di Bernardo, Jaydeepkumar Chovatia | Header (source line) |
| Introduction | 6+ years, millions QPS, PBs; want zone outage to not affect availability; zero-downtime fleet conversion | 📰 intro; §2 |
| Terminology | SZFT = Single Zone Failure Tolerant | 📰; Keywords |
| Background (replicas) | Multiple copies allow high availability if minority unavailable | 📰; §1.3 |
| Figure 1 | Example: RF=3, majority availability; record1 unavailable if 2 replicas in failed zone; record2 ok | 📰; §5.1; Self-test Q1 |
| Background (goal) | Want replicas evenly spread so any one zone holds only a minority | 📰; §2; §5.1 |
| Rack/DC feature | Cassandra groups nodes using `cassandra-rackdc.properties` and separates replicas by groups | 📰; Keywords; §1.4 |
| dc/rack properties | Each node has `dc` and `rack` | 📰; Keywords |
| NTS behavior | With `NetworkTopologyStrategy`, replica placement uses as many racks as possible | 📰; Keywords; §1.5 |
| Figure 2 | Desired setup: grouping nodes by zone, RF=3 gives SZFT | 📰; §3; §4; §5.1 |
| Why not SZFT | Uber didn’t use rack property; all nodes had same default rack | 📰; §2; §5.2 |
| Figure 3 | Old setup: single unique rack, replicas can cluster in a zone | 📰; §5.2 |
| Transition goal | Move from single-rack (Fig 3) to multi-rack zone-based (Fig 2) | 📰; §3 |
| Challenge 1 | In-place transition not an option due to hotspot when introducing new rack | 📰 Challenge 1; §5.3 |
| Figure 4 | Hotspot issue with a new rack node in single-rack setup | 📰; §5.3 |
| Migration outline (1) | Create new ring/new dc in same region, multi-rack for SZFT | 📰; §4 |
| Migration outline (2) | Rebuild new ring from old live ring | 📰; §4 Step 3; §5.4 |
| Migration outline (3) | Swap customer traffic old  new | 📰; §4 Step 4; §5.6 |
| Migration outline (4) | Remove old ring | 📰; §4 Step 5; §5.4 |
| Migration principles | zero customer involvement, high availability, keep SLOs, rollback capability | 📰; §2 |
| Rebuild procedure: Phase 1 | Provision offline multi-rack nodes with same resources; spread across zones; configure rack=zone; disable native transport | 📰 Phase 1; §4 Step 1; §1.6; §5.4 |
| Figure 5 | Phase 1 diagram | §5.4 phases diagram; §4 Step 1 |
| Phase 2 | Add new ring to keyspace replication so it receives live writes via cross-dc replication | 📰 Phase 2; §4 Step 2; §5.5 |
| Figure 6 | Phase 2 diagram | §5.4 phases diagram; §4 Step 2 |
| Phase 3 | Run `nodetool rebuild` on every new node to stream historical data | 📰 Phase 3; §4 Step 3; §5.5 |
| Figure 7 | Phase 3 diagram | §5.4 phases diagram |
| Phase 4 | Traffic switch by enabling native transport on new ring and disabling on old ring | 📰 Phase 4; §4 Step 4; §5.6 |
| Figure 8 | Phase 4 diagram | §5.4 phases diagram; §4 sequence diagram |
| Phase 5 | Remove old ring from replication; decommission old nodes | 📰 Phase 5; §4 Step 5 |
| Figure 9 | Phase 5 diagram | §5.4 phases diagram |
| Phase 6 | Repeat for other regions | 📰 Phase 6; §4 Step 6 |
| Client enhancement intro | Uber forked GoCQL/Java drivers; dynamic ring switch without restart | 📰 client enhancement; §5.6 |
| Client requirement (1) | Provide initial contact points from same region | 📰; §5.6 diagram |
| Contact-info microservice | New microservice returns same-region node endpoints for cluster name | 📰; §5.6 |
| Client requirement (2) | Choose coordinator nodes from same region; host filter excludes remote | 📰; Keywords; §5.6 |
| Client requirement (3) | Auto-connect to new ring after native transport flip | 📰; §5.6 |
| LB policy change | Use TokenAware + RoundRobin; eliminate `DCAwarePolicy` pinning to old ring | 📰; Keywords; §5.6 |
| Open-source driver behavior | Clients can drop disabled nodes and connect to enabled nodes automatically | 📰; §5.6 |
| Standard config outcome | Enhancements decouple users from IP/port/dc; enables Phase 4 | 📰; §5.6 |
| Multi-region protection | Local coordinator selection + `LOCAL_QUORUM` prevents impact to other regions during rebuild | 📰; Keywords; §5.6 |
| Challenge 2 title | Lack of uniform spare capacity across zones | 📰 Challenge 2; §5.7 |
| Zones ≥ RF | Need enough zones for multi-rack setup | 📰 Challenge 2; §6.1 |
| Uneven capacity risk | Urgent scaling may sacrifice SZFT temporarily | 📰; §5.7 |
| Relocation need | Later relocate nodes to desired zones with minimal replacements; requires automation | 📰; §5.7 |
| Not expanded | Blog says it won’t expand on capacity management | 📰 Challenge 2 |
| Highlights (1) | Vast majority of fleet completed; months with no issue | 📰 Highlights |
| Highlights (2) | No major incident during rollout | 📰 Highlights |
| Highlights (3) | Transparent to stakeholders | 📰 Highlights |
| Highlights (4) | Tests: brought down production zone virtually; stakeholders unaffected | 📰 Highlights; Failure table |
| Conclusion | Showed deployment, challenges, and solutions | 📰 conclusion |

## References

- 📄 Uber Engineering (source): [How Uber ensures Apache Cassandra®’s tolerance for single-zone failure](https://www.uber.com/in/en/blog/single-zone-failure-tolerance/)
- Related (companion note): [`notes/uber/uber-cassandra-operations.md`](uber-cassandra-operations.md)
