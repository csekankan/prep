# Improving Database Reliability: Preventing Hotspotting with Client-Side Request Deduplication — Explained

> **Concept:** 05-databases-storage-and-caching
> **Source:** [Improving Database Reliability: Preventing Hotspotting with Client-Side Request Deduplication](https://product.hubspot.com/blog/preventing-hotspotting-with-deduplication) · HubSpot Engineering (Chris McKenna) · 2022-06-01
> **Related sources used:** none
> **Access notes:** full source accessible
> **Reading time:** ~40 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: HubSpot moved from “each team spins up its own MySQL/HBase tables” to an internal platform they call the **HubSpot Framework**, which wraps common “database-adjacent” features (search, reporting, imports, workflows) behind APIs so teams don’t repeatedly rebuild them. Most Framework data lives in **HBase**, and many entities are represented as **CrmObjects** (contacts, deals, custom objects). Operationally, this concentrates many teams’ workloads into **one HBase table in one cluster**, with “hundreds of web services, background workers, and cron jobs” doing “hundreds of thousands” of reads/writes per second.

📄 From the source: HBase scales horizontally by splitting a table across **RegionServers** (each row is served by exactly one RegionServer). This works when traffic is spread across many row keys, but HubSpot saw pathological “hot key” cases: one client reading the same object “as many as 10,000 times per second.” Because “one object == one row == one RegionServer,” all those reads hit one machine, which overloads and harms performance/reliability for **all** callers sharing that RegionServer (**hotspotting**).

📄 From the source: Two obvious mitigations were rejected. **Caching** would reduce reads but violates CrmObjects’ guarantee that it “never serves stale data” (strong consistency). **Rate limiting** protects the database but can create a bad user experience for the caller being limited.

📄 From the source: HubSpot’s solution is **request deduplication (request coalescing)** inside the CrmObjects service: when many simultaneous identical reads arrive for the same object, CrmObjects waits up to **100ms**, sends **one** HBase read, and then fans that result out to all requests in that 100ms window. This prevents hotspotting without serving stale data, because the value is still fetched freshly from HBase; it’s just shared across concurrent callers.

📄 From the source: A second-order issue showed up at fleet scale. CrmObjects runs “over 100 total instances.” With a 100ms window, each instance can send at most **10 HBase reads/sec per object**, but across 100+ instances that can still be “over **1000 reads/sec**” to the RegionServer hosting the hot row, which can hotspot again (especially for large objects).

📄 From the source: Rather than adding uncommon per-object load-balancing rules (and dealing with multi-object requests), HubSpot proxies hot-object reads through a separate service that runs only **4 instances** and performs the deduplication there. That caps the total HBase load per hot object at **40 reads/sec** (4 × 10), which their RegionServers can handle comfortably. Most non-hot requests still go directly to HBase without delay.

📄 From the source: In a load test reading one object at **10,000 reads/sec**, RegionServer queue time and CPU show degraded performance when dedup is disabled; enabling dedup mid-test makes the RegionServer “completely healthy” as the backend request rate “drops dramatically.” Since enabling the feature in **January 2022**, HubSpot reports they “haven’t seen any HBase hotspotting in this system,” and they frame it as an example of improving lower-layer infrastructure so many upstream product teams benefit.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| HubSpot Framework | HubSpot’s internal platform APIs that provide higher-level data features (search, reporting, imports, workflows) so teams don’t directly provision raw databases. |
| CrmObjects | A HubSpot internal primitive representing CRM entities (contacts, deals, custom objects) stored as rows in an HBase table and accessed via a service API. |
| HBase | A distributed, horizontally scalable database (Bigtable-like) that partitions a table into regions served by RegionServers. |
| HBase table | A logical collection of rows; in this story, many different “object types” live together in one shared table. |
| Row | The unit of storage for one CRM object; all fields for an object live in one row. |
| Row key | The identifier for a row; determines which region owns the row and thus which RegionServer serves it. |
| Region | A contiguous key-range shard of an HBase table served by exactly one RegionServer at a time. |
| RegionServer | The HBase server process/machine that serves reads/writes for a set of regions (and thus the rows within those regions). |
| Horizontal scaling | Adding more servers to handle more data/traffic; in HBase this means adding RegionServers and splitting/moving regions. |
| Uniform traffic | A workload where requests are roughly evenly distributed across row keys/regions so no server becomes a bottleneck. |
| Hot key / hot row | A row key that receives a disproportionate amount of traffic (many reads per second to the same row). |
| Hotspotting | A reliability/performance failure mode where one RegionServer becomes overloaded because too much traffic targets rows it serves. |
| Multi-tenancy | Many teams/workloads sharing the same storage cluster/table, so one team’s traffic spikes can harm others. |
| Upstream caller | The service/job making requests to the CrmObjects API. |
| Strong consistency | Guarantee that reads return the latest committed value (no stale reads), which constrains caching options. |
| Stale data | Out-of-date data returned from a cache or replica that hasn’t seen the latest write. |
| Cache | A copy of data stored closer to the caller to avoid repeated database reads; can violate strong consistency unless carefully designed. |
| Rate limiting | Rejecting/delaying requests when a client exceeds a quota, to protect systems from overload. |
| Request deduplication | Coalescing identical in-flight requests so only one backend call is made and its result is shared. |
| Request coalescing | Another term for request deduplication; the “fan-in” of many identical requests into one backend request. |
| In-flight request | A request that has been issued to a backend but hasn’t completed yet. |
| Deduplication window | A short time period (100ms in the source) where requests for the same object are grouped together. |
| Latency | Time to serve a request; the 100ms window intentionally adds latency for hot-object reads. |
| Throughput | Requests per second served; dedup reduces backend throughput demand while serving the same client QPS. |
| Queue time | Time requests spend waiting in a server queue due to overload; used as a signal of RegionServer health. |
| CPU utilization | CPU load on the RegionServer; another overload indicator. |
| Load test | A controlled experiment generating traffic (10,000 reads/sec in the blog) to evaluate behavior under stress. |
| “Thundering herd” | Many clients simultaneously requesting the same data, amplifying backend load; dedup is a common mitigation. |
| Fan-out | One client request triggering many backend calls; hotspotting can happen even without fan-out if the key is hot. |
| Proxy service | A separate service that receives a subset of requests (hot-object reads) and applies deduplication. |
| Hot-object classification | The mechanism (not detailed in the blog) that decides which object requests should be proxied as “hot.” |
| Instance | One running process/container/pod of a service; the blog cites 100+ CrmObjects instances and 4 proxy instances. |
| Load balancer | Distributes requests across service instances; HubSpot wanted to avoid special per-object routing rules. |
| Backpressure | Slowing or rejecting work when a component is overloaded, to avoid cascading failures; relevant alternative/adjacent strategy. |
| Tail latency | High-percentile latency (p95/p99) often dominated by queueing under overload; hotspotting tends to explode tail latency. |
| Reliability | Ability to meet correctness + latency/availability expectations; hotspotting harms reliability for all callers. |
| “Lower layers of the stack” | Shared platform/infrastructure components whose improvements benefit many products (e.g., CrmObjects). |

## TL;DR (5 bullets max)

- **HubSpot saw HBase hotspotting when a single client read one row up to 10,000 times/sec**, overloading one RegionServer and degrading everyone.
- **Caching was rejected because CrmObjects promises strong consistency (no stale reads)**, and rate limiting was undesirable for user experience.
- **They added in-service request deduplication:** for hot objects, wait up to **100ms**, issue **one** HBase read, and share the result with all identical requests in that window.
- **100+ CrmObjects instances still meant 1000+ reads/sec per hot object to one RegionServer**, so they **proxied hot keys through a 4-instance dedup service** to cap backend reads at **40/sec**.
- **Since Jan 2022, they report no HBase hotspotting in this system**, and load tests show RegionServer queue time/CPU recover immediately when dedup is enabled.

## 1. Prerequisites — concepts you need first

### 1.1 HBase sharding: regions and RegionServers

**What it is (plain words):** HBase splits a table into **regions** (key ranges). Each region is served by exactly one **RegionServer** at a time. A read/write for a particular row key goes to the RegionServer that owns the region containing that key.

**Why it matters here:** HubSpot’s hotspotting happens because *one row lives on one RegionServer*. If one object’s row gets 10,000 reads/sec, that traffic cannot be “spread” across other RegionServers without changing the data model.

**How it works (tiny worked example):**

```text
Row keys (sorted):  ...  "acct:100"  "acct:101"  ...  "acct:999"

Regions (key ranges):
  Region A: ["acct:000", "acct:199"] -> RegionServer 1
  Region B: ["acct:200", "acct:399"] -> RegionServer 2
  Region C: ["acct:400", "acct:599"] -> RegionServer 3
  Region D: ["acct:600", "acct:999"] -> RegionServer 4

Read("acct:101") always hits RegionServer 1.
Read("acct:777") always hits RegionServer 4.
```

If one key is hot (say `"acct:101"`), the load concentrates on RegionServer 1, even if the rest of the keys are quiet.

### 1.2 Hot keys and why “even data distribution” doesn’t prevent hotspots

**What it is (plain words):** “Even distribution” usually means **rows** (or storage) are spread evenly. But load depends on **access frequency**, not just row count.

**Why it matters here:** The blog says HBase keeps the number of CrmObjects roughly even per RegionServer, but a single client can still hammer one object and overload the one server that owns it.

**How it works (tiny worked example):**

```text
Assume each RegionServer stores ~1 million rows.

Traffic:
  - 999,999 rows get 0 reads/sec
  - 1 row gets 10,000 reads/sec

Result:
  - Storage looks balanced
  - CPU/IO load is totally unbalanced (one RegionServer melts)
```

This is why “add more servers” doesn’t help unless the hot key can be split, cached, or otherwise de-amplified.

### 1.3 Strong consistency vs caching (and why the “obvious cache” is tricky)

**What it is (plain words):** **Strong consistency** means when a write completes, subsequent reads see that write (no stale reads). A naive cache can return older values than the database.

**Why it matters here:** HubSpot explicitly rejects caching because CrmObjects “never serves stale data.” They need a mitigation that reduces load **without** returning old values.

**How it works (tiny worked example):**

```text
Timeline:
  t=0ms: value in DB = "Alice"
  t=5ms: write updates value to "Alicia" (commits)
  t=10ms: read arrives

If cache TTL=1s and still holds "Alice",
the read returns stale data for up to 1s -> violates strong consistency.
```

🧠 Engineering knowledge: You *can* build consistent caches (e.g., write-through with invalidation, version checks, read-your-writes), but they add complexity and may still fail open under partitions—so “just cache it” often isn’t acceptable for strict contracts.

### 1.4 Request coalescing (deduplication) as “no-stale caching”

**What it is (plain words):** If multiple callers ask for the same thing at the same time, you run only one backend operation and share the result among all waiting callers.

**Why it matters here:** Deduplication reduces backend reads for a hot key while still returning the latest value, because everyone waits for a fresh HBase read rather than serving stored data.

**How it works (tiny worked example):**

```text
At t=0ms:
  100 requests arrive for object O.

Without dedup:
  send 100 HBase reads -> overload possible.

With dedup:
  keep a map: key=O -> promise/future for in-flight read.
  first request starts the read; others await the same future.
  when read returns, all 100 complete with that one result.
```

The key difference from caching is **the value is not reused across time**, only shared across **concurrency**.

### 1.5 Queueing and overload: why hotspotting hurts everyone

**What it is (plain words):** When a server’s incoming work exceeds what it can process, requests sit in a queue. Queue growth increases latency; eventually timeouts and errors appear.

**Why it matters here:** The blog’s “results” section uses **RegionServer queue time** and **CPU** as health signals, and notes that other callers see degraded performance when one RegionServer is hot.

**How it works (tiny worked example):**

```text
If a RegionServer can process 2,000 reads/sec,
and a hot key drives 10,000 reads/sec:

Backlog grows at 8,000 reads/sec.
Queue time rises rapidly.
Even unrelated reads served by this RegionServer slow down.
```

🧠 Engineering knowledge: This can also spill over via retries (clients time out and retry), creating a positive feedback loop that makes hotspots worse.

### 1.6 Why “route that object to one service instance” is not free

**What it is (plain words):** If you try to route all requests for a key to one application instance, you can reduce backend duplication but you may create a new hotspot at the app layer and complicate routing for multi-key requests.

**Why it matters here:** HubSpot considered this and rejected it for three reasons (instance hotspotting, multi-object requests, non-standard load-balancing rules).

**How it works (tiny worked example):**

```text
Request types:
  - GET /objects?ids=1          (single key)
  - GET /objects?ids=1,2,3      (multi key)

If you "hash by id" to pick an instance:
  single-key is fine.
  multi-key either:
    - goes to 1 instance (but needs fan-out internally), or
    - gets split into multiple subrequests (complex, latency, partial failures).
```

So HubSpot used a proxy service to control instance count *only for hot keys*, while keeping normal load balancing for the general case.

## 2. The problem

📄 From the source: HubSpot’s data platform evolved from many teams independently owning raw MySQL/HBase tables to a shared API platform (HubSpot Framework) that stores most data in HBase and represents many entities as CrmObjects.

### Requirements (functional + non-functional)

- **Functional**
  - **Serve reads for CRM objects** (contacts/deals/custom objects) at high scale.
  - **Return correct, up-to-date data** (no stale reads).

- **Non-functional**
  - **Strong consistency**: CrmObjects “never serves stale data.”
  - **High throughput**: “hundreds of thousands” of reads/writes per second across the platform.
  - **Reliability under multi-tenant load**: one bad actor should not degrade everyone.
  - **Operational simplicity**: avoid uncommon, app-specific load balancing rules.

### Previous architecture and why it broke

📄 From the source: The “previous architecture” is essentially “read-through” to HBase:

```mermaid
flowchart LR
  C[Caller service / worker] --> S["CrmObjects service (100+ instances)"]
  S --> H["HBase (RegionServers)"]
  H --> S
  S --> C
```

This breaks down for a hot object because:
- **One object == one row == one RegionServer**.
- A single caller can read one object up to **10,000 reads/sec**.
- That concentrates load on one RegionServer and causes **hotspotting**.

### Why the new design is necessary

📄 From the source: Hotspotting caused “periods of degraded performance,” and “every couple months” it became severe enough to impact user experience and require manual coordination with the offending team.

So the system needs a mitigation that:
- Protects RegionServers from concentrated hot-key traffic.
- Preserves strong consistency.
- Doesn’t require per-key routing rules across 100+ CrmObjects instances.

## 3. The solution at a glance

📄 From the source: HubSpot implemented request deduplication (coalescing) for hot keys, and to avoid the “100+ instances” amplification problem, they proxy hot-key requests through a separate 4-instance service that does the deduplication.

```mermaid
flowchart LR
  subgraph Callers["Callers (services, workers, cron jobs)"]
    C1["Caller A"]:::c
    C2["Caller B"]:::c
    C3["Caller C"]:::c
  end

  subgraph Crm["CrmObjects service (100+ instances)"]
    S["CrmObjects API"]:::s
  end

  subgraph Dedup["Hot-key dedup service (4 instances)"]
    D["Deduplicate hot-object reads"]:::d
  end

  subgraph HBase["HBase cluster"]
    RS["RegionServer hosting hot row"]:::h
  end

  C1 --> S
  C2 --> S
  C3 --> S

  S -->|"normal objects: direct read"| RS
  S -->|"hot objects: proxy"| D
  D -->|"coalesced reads"| RS

  classDef c fill:#eef,stroke:#99f;
  classDef s fill:#efe,stroke:#6c6;
  classDef d fill:#ffe,stroke:#cc9;
  classDef h fill:#fee,stroke:#f99;
```

One-paragraph explanation:

📄 From the source: For a small minority of “hot” objects, CrmObjects delays reads up to **100ms** to collect identical requests, issues **one** HBase read, and fans the result back to all waiting callers. Because CrmObjects has **100+ instances**, they route hot-object reads through a dedicated **4-instance** service so the total HBase read rate per hot object stays bounded (40 reads/sec) and RegionServers remain healthy.

## 4. How it works — step by step

### Running example (we’ll trace this end to end)

💭 Assumption / hypothetical: Consider a contact object with id `contact:123`. A buggy upstream job reads `contact:123` at **10,000 reads/sec** (this matches the load-test rate in the blog).

We’ll compare four behaviors:
1. No mitigation (baseline).
2. Deduplication inside each CrmObjects instance only.
3. Global dedup via 4-instance proxy.
4. What happens when the object is not hot (fast path).

### 4.1 Baseline: 10,000 identical reads hammer one RegionServer

1. Caller sends 10,000 QPS reads for `contact:123`.
2. Load balancer spreads those reads across the 100+ CrmObjects instances (roughly evenly).
3. Every instance forwards every read to HBase (baseline behavior).
4. All reads target the single RegionServer owning `contact:123`.
5. That RegionServer overloads; queue time rises; CPU spikes; everyone degrades.

### 4.2 Per-instance request deduplication (100ms window)

📄 From the source: For hot objects, CrmObjects waits up to **100ms**, then issues one HBase read and shares it with all requests in that window.

Per CrmObjects instance, the max HBase reads per object becomes:

📄 From the source: \(1 / 0.1s = 10\) reads/sec per instance per object.

But the cluster-wide HBase read rate still multiplies by instance count:

📄 From the source: With “over 100 total instances,” this can exceed **1000 reads/sec** for one object across the fleet.

### 4.3 Proxy-based global dedup (4 instances)

📄 From the source: For hot objects, CrmObjects proxies requests to a separate service that runs only **4 instances** and performs deduplication. Then:

- Each proxy instance sends at most **10 reads/sec** per object (100ms window).
- Across 4 instances, the max is **40 reads/sec** per hot object.
- The RegionServer can “handle that load comfortably.”

### 4.4 Fast path (most requests)

📄 From the source: The “vast majority” of reads are for non-hot objects. Those requests are handled immediately (no 100ms delay) with a direct HBase read from CrmObjects.

### Sequence diagram (hot object via proxy)

```mermaid
sequenceDiagram
  participant U as Upstream caller
  participant C as CrmObjects service
  participant P as Hot-key dedup proxy
  participant R as HBase RegionServer

  U->>C: Read(contact:123)
  note over C: contact:123 classified as hot
  C->>P: Proxy Read(contact:123)
  note over P: Wait up to 100ms to collect duplicates
  P->>R: GetRow(contact:123) (single request)
  R-->>P: Row(contact:123)
  P-->>C: Row(contact:123)
  C-->>U: Row(contact:123)
```

## 5. Deep dive — internals

### 5.1 Where hotspotting comes from: “one row == one RegionServer”

In simple terms: **HBase can scale out only if load is spread across many row keys.** If one row is hot, one RegionServer becomes the bottleneck.

📄 From the source: Each row is “managed by exactly one RegionServer.” Therefore all reads of one object hit the same server.

Here’s the critical bottleneck in one picture:

```mermaid
flowchart LR
  subgraph LB["Load balancer"]
    L["LB"]:::lb
  end
  subgraph App["CrmObjects (many instances)"]
    A1["Instance i1"]:::app
    A2["Instance i2"]:::app
    A3["Instance i3"]:::app
    A4["Instance iN"]:::app
  end
  subgraph H["HBase cluster"]
    RS1["RegionServer 1"]:::h
    RS2["RegionServer 2"]:::h
    RS3["RegionServer 3"]:::h
  end

  L --> A1
  L --> A2
  L --> A3
  L --> A4

  A1 -->|"hot row contact:123"| RS2
  A2 -->|"hot row contact:123"| RS2
  A3 -->|"hot row contact:123"| RS2
  A4 -->|"hot row contact:123"| RS2

  classDef lb fill:#eee,stroke:#999;
  classDef app fill:#efe,stroke:#6c6;
  classDef h fill:#fee,stroke:#f99;
```

Even if RS1 and RS3 are idle, RS2 can melt if one row key is hammered.

### 5.2 Why “cache it” conflicts with the contract

In simple terms: **Caching trades correctness for load reduction unless you engineer a consistent cache.** HubSpot’s contract forbids stale reads, so naive caching is off the table.

📄 From the source: CrmObjects “never serves stale data,” and many clients rely on this. Caching could return stale results.

Table: strategies and why they are (not) acceptable here

| Strategy | Backend load | Staleness risk | Operational complexity | Why HubSpot didn’t pick it |
|---|---:|---:|---:|---|
| Cache with TTL | Low | High | Medium | 📄 From the source: violates “never stale” guarantee. |
| Cache with invalidations | Lower | Medium | High | 🧠 Engineering knowledge: hard under failures, partitions, dropped invalidations. |
| Rate limit hot caller | Medium | Low | Medium | 📄 From the source: harms caller performance, potentially bad UX. |
| Dedup in-flight reads | Lower | Low | Medium | 📄 From the source: chosen, reduces duplicate reads without serving old data. |

### 5.3 Request deduplication inside a service: data structures and concurrency

In simple terms: **Keep a map from object id to an in-flight promise.** All identical requests await the same promise; when it completes, everyone gets the result.

📄 From the source: CrmObjects waits up to 100ms for more identical requests, then issues one HBase request and uses that one result for all waiting callers.

🧠 Engineering knowledge: A typical implementation has these parts:

1. **Keying**: choose a dedup key, e.g. `(objectId, requestedFields, auth/tenant)` so only truly identical requests are coalesced.
2. **In-flight registry**: `Map<dedupKey, InFlightGroup>`.
3. **Timer**: for hot keys only, start a 100ms timer to batch concurrent arrivals.
4. **Single backend call**: when timer fires (or threshold reached), issue one HBase call.
5. **Fan-out completion**: resolve all waiting futures with the single result.

Concrete sketch (pseudocode, simplified):

```text
onRead(request):
  key = (objectId, fieldMask, tenantId)
  group = inflight.getOrCreate(key)

  group.addWaiter(request)

  if group.timer not set:
    group.timer = setTimeout(100ms, () => {
      result = hbase.getRow(objectId, fieldMask)
      group.completeAll(result)
      inflight.remove(key)
    })

  return waiterFuture
```

Why this preserves strong consistency:
- Everyone waits on a **fresh** HBase read.
- The value isn’t reused after the in-flight group completes (unlike a cache).

### 5.4 Choosing the 100ms window: latency vs protection

In simple terms: **Bigger window = fewer backend reads, but higher added latency for early arrivals.** Smaller window = less added latency, but more backend reads and higher hotspot risk.

📄 From the source: 100ms is “somewhat arbitrary,” picked as a “middle ground.”

Worked example (numbers you can reason about):

```text
If window = 100ms:
  max backend reads per instance per object = 10/sec

If window = 20ms:
  max backend reads per instance per object = 50/sec (5x more)

If window = 200ms:
  max backend reads per instance per object = 5/sec (2x fewer)
  but worst-case added waiting ~200ms for hot-object reads
```

🧠 Engineering knowledge: In production you often pick a window by:
- the SLO budget you can “spend” on hot keys,
- the expected burstiness of duplicate requests,
- and the backend’s sustainable QPS for one key.

### 5.5 The “high instance count” amplification problem

In simple terms: **Per-instance deduplication doesn’t cap fleet-wide load.** If you have \(N\) instances, each can still send its own deduped stream of reads.

📄 From the source: With a 100ms window:
- One instance sends at most **10** reads/sec per object.
- But with “over 100 instances,” the fleet sends “over 1000” reads/sec per hot object.

This is a classic “distributed thundering herd” shape:

```text
Callers -> load balancer -> many app instances
Each instance sees some share of the duplicates.
Each instance dedups locally, but duplicates are still split across instances.

Fleet-wide backend load ≈ instances × per-instance cap
```

So dedup must happen at a point in the topology where **instance count is controlled** (or where all requests for the key converge).

### 5.6 The proxy service: controlling dedup fan-in

In simple terms: **Proxy hot keys to a small service pool.** This forces all hot-key reads to “collide” in fewer places, so deduplication becomes effective at the fleet level.

📄 From the source: HubSpot built a separate service running **4 instances** that performs request deduplication for hot objects. The main CrmObjects service forwards only hot-object reads to it.

Key property:

📄 From the source: Fleet-wide cap becomes \(4 \times 10 = 40\) reads/sec per hot object.

This keeps the backend safe without special per-object routing rules at the load balancer.

Visual intuition (why the proxy makes dedup “global”):

```mermaid
flowchart LR
  subgraph Fleet["CrmObjects fleet (100+ instances)"]
    C1["CrmObjects i1"]:::app
    C2["CrmObjects i2"]:::app
    C3["CrmObjects i3"]:::app
    CN["CrmObjects iN"]:::app
  end

  subgraph P["Dedup proxy (4 instances)"]
    P1["Proxy p1"]:::proxy
    P2["Proxy p2"]:::proxy
    P3["Proxy p3"]:::proxy
    P4["Proxy p4"]:::proxy
  end

  H["HBase RegionServer (hot row)"]:::h

  C1 -->|"contact:123"| P
  C2 -->|"contact:123"| P
  C3 -->|"contact:123"| P
  CN -->|"contact:123"| P

  P -->|"<=40 reads/sec total"| H

  classDef app fill:#efe,stroke:#6c6;
  classDef proxy fill:#ffe,stroke:#cc9;
  classDef h fill:#fee,stroke:#f99;
```

### 5.7 Hot-object detection and routing (what’s implied, not specified)

In simple terms: **Something must decide which objects are “hot” and should be proxied.** The blog doesn’t detail how; it’s still crucial to reason about.

📄 From the source: Only a “small minority” of requests are for objects “identified as hot” and are proxied.

💭 Assumption / hypothetical (one plausible design):
- Maintain per-object read-rate counters (approximate) inside CrmObjects.
- If an object exceeds a threshold (e.g., >X reads/sec), mark it as hot for a cooldown period.
- Route hot objects via proxy; route all others directly.

Possible state machine (illustrative):

```mermaid
stateDiagram-v2
  [*] --> Normal
  Normal --> Hot: read_rate > threshold
  Hot --> Cooling: read_rate drops
  Cooling --> Normal: cooldown expires
  Cooling --> Hot: read_rate spikes again
```

🧠 Engineering knowledge: The exact threshold/cooldown matter because misclassification changes both latency (100ms window) and backend load.

### 5.8 Results: why queue time and CPU improve

In simple terms: **Dedup reduces backend request rate for the hot row, so the RegionServer stops queueing work and CPU returns to normal.**

📄 From the source: In a load test at **10,000 reads/sec** for a single object:
- With dedup disabled, the RegionServer shows degraded performance.
- When dedup is enabled halfway through the test, the RegionServer becomes “completely healthy.”
- The reason: the request rate from CrmObjects to that RegionServer “drops dramatically.”

🧠 Engineering knowledge: This matches a queueing model: once arrival rate falls below service rate, queue length drains and latency collapses.

Quick “before vs after” view (conceptual, aligned with the blog’s charts):

| Phase | Backend request rate to hot RegionServer | RegionServer queue time | RegionServer CPU |
|---|---:|---|---|
| Dedup disabled | High (many duplicate reads) | High / degraded | High / degraded |
| Dedup enabled | Dramatically lower (coalesced reads) | Low / healthy | Low / healthy |

## 6. Scaling & performance math

We’ll compute the “hot key load” at each design point using the blog’s numbers, plus a few explicitly-labeled hypotheticals.

### 6.1 Baseline (no dedup): backend sees the full hot QPS

📄 From the source: A client can read one object up to **10,000/sec**.

💭 Assumption / hypothetical: Assume CrmObjects forwards each request to HBase.

Then the RegionServer for that object sees ~10,000 reads/sec for that row, likely enough to overload it (blog says it does).

### 6.2 Per-instance dedup: backend QPS becomes “instances × 10”

📄 From the source:
- Dedup window = **100ms**.
- Per instance cap = \(1/0.1 = 10\) reads/sec per object.
- CrmObjects runs “over 100” instances.

So backend reads/sec for one hot object is approximately:

\[
\text{backend QPS} \approx 100 \times 10 = 1000 \text{ reads/sec}
\]

📄 From the source: They explicitly call out “over 1000 requests per second” as still possible, and for large objects, enough to hotspot.

### 6.3 Proxy dedup: backend QPS becomes “4 × 10 = 40”

📄 From the source: Proxy runs **4 instances**.

Backend reads/sec per hot object becomes:

\[
\text{backend QPS} \approx 4 \times 10 = 40 \text{ reads/sec}
\]

📄 From the source: RegionServers can handle that “comfortably.”

### 6.4 Latency impact: who pays the 100ms cost?

📄 From the source: Only hot objects are delayed; most requests are served immediately.

💭 Assumption / hypothetical: Suppose 0.1% of requests are hot-object reads.
- 99.9% of reads see baseline latency.
- 0.1% of reads pay up to ~100ms extra waiting (plus HBase latency).

This is a common pattern: spend latency budget on pathological keys to protect the fleet.

### 6.5 Bottleneck identification (what the design really fixes)

- **Real bottleneck:** one RegionServer saturating due to hot-key traffic (queueing + CPU).
- **What dedup changes:** it reduces the arrival rate of requests for that key.
- **What proxy changes:** it prevents “instance count amplification,” which is otherwise a multiplier on backend load.

### 6.6 What changes at 10× and 100× scale?

Consider scale-ups:

- **10× more CrmObjects instances (100 → 1000):**
  - Per-instance dedup alone would raise backend cap from 1000 → 10,000 reads/sec per hot key (worse).
  - Proxy dedup stays at 40 reads/sec per hot key (stable).

- **10× more hot callers:** the design still holds as long as hot-key classification catches them and they’re routed through the proxy.

- **100× more keys (more objects overall):**
  - HBase can scale by adding RegionServers if traffic is spread across keys.
  - Hot-key protection remains about the *maximum per-key* load.

## 7. Design decisions & alternatives

### 7.1 Why HubSpot’s approach is appealing

📄 From the source: It prevents hotspotting without sacrificing strong consistency, and it avoids uncommon application-specific load-balancing rules by using a proxy service with a fixed small instance count.

### 7.2 Alternatives (with tradeoffs)

| Option | What it is | Pros | Cons / why not (here) |
|---|---|---|---|
| Serve stale cache | Put a cache in front of reads | Huge load reduction | 📄 From the source: violates “never stale” contract. |
| Strongly consistent cache | Cache with invalidations/version checks | Can keep correctness | 🧠 Engineering knowledge: complex, failure-prone, hard to guarantee under partitions. |
| Rate limit per key | Reject/delay reads for hot objects | Protects backend | 📄 From the source: harms caller UX; may affect end users. |
| Key-salting (sharding one object) | Split one logical object across many row keys | Spreads load across RegionServers | 🧠 Engineering knowledge: makes reads/writes multi-row; complicated consistency and schema. |
| Secondary index / materialization | Precompute derived views to serve some reads elsewhere | Offloads hot reads | 🧠 Engineering knowledge: adds async pipelines; risk of stale derived data. |
| Route by key to a single app instance | “Consistent hash” routing at the LB | Dedup becomes global | 📄 From the source: instance hotspots, multi-object routing ambiguity, uncommon standard. |
| Proxy + dedup (chosen) | Route hot keys to 4 instances and dedup there | Preserves strong consistency; caps backend QPS per key | Adds an extra hop and hot-key classification logic. |

### 7.3 When to choose request deduplication (general rule)

🧠 Engineering knowledge: Deduplication is a good fit when:
- Many requests are identical and concurrent (thundering herd).
- Serving slightly higher latency for hot keys is acceptable.
- You need correctness (fresh reads) and cannot serve cached/stale data.
- The bottleneck is backend QPS for a small subset of keys.

## 8. Failure scenarios & operations

Even though the blog focuses on the happy path, production reliability depends on how this behaves under failures.

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Hot-key detector misses a hot key | RegionServer queue time/CPU spike; elevated p99 | Hotspotting still happens | On-call mitigation, tune thresholds | Auto-detection based on per-key QPS; alarms on per-regionserver skew |
| False positive hot classification | Elevated latency for that key (100ms wait) | User-visible latency regression for some reads | Cooldown expires; override | Hysteresis (threshold + cooldown), sampling-based verification |
| Dedup map memory blowup | RSS growth; GC pressure; OOM kills | Proxy/CrmObjects instability | Restart instances; reduce key cardinality | Cap in-flight groups; evict least-recent; per-tenant limits |
| Backend HBase read becomes slow | Increased waiters; timeouts | Many callers time out together | Circuit breaker; fall back to direct reads | Timeouts per read; bulkhead between hot keys and normal traffic |
| Proxy service overload | Proxy CPU/queue rise | Hot keys get slower; may retry, amplifying load | Autoscale proxy (careful: instance count affects cap) | Keep proxy small but sufficiently provisioned; load shedding |
| Proxy instance count drift | Observed backend QPS per hot key rises (cap increases) | Risk of hotspotting returns | Roll back scaling; enforce max replicas | Policy: hard cap replicas; alert on replica count changes |
| Partial failures (one proxy instance down) | Error rates; uneven traffic | Remaining instances take more load | Replace instance; shift traffic | Health checks; graceful degradation; rate-limit retries |
| Retry storms from callers | Spike in CrmObjects traffic | Multiplies hot-key pressure | Add jitter; exponential backoff | Standard retry budgets; “retry after” responses |
| Mis-dedup (non-identical requests coalesced) | Incorrect results, data leakage | Severe correctness/security issue | Rollback; incident response | Include tenant/auth/field mask in dedup key; strict equality |
| Observability blind spots | Hard to attribute hotspots | Slow incident response | Add dashboards and tracing | Per-key QPS/top hot keys; per-RegionServer skew; proxy hit-rate |

🧠 Engineering knowledge: The “proxy instance count affects backend cap” is a subtle operational hazard. If an autoscaler increases proxy replicas, backend QPS per hot key increases proportionally (unless you also reduce the per-instance cap).

## 9. Critical evaluation

### Strengths

- **Correctness-preserving load reduction:** dedup reduces redundant reads without serving stale data (fits the strong consistency requirement).
- **Targets the real blast radius:** prevents one caller from melting a RegionServer that many tenants depend on.
- **Operationally aligned:** avoids bespoke LB routing rules by using a proxy service pattern.
- **Fleet-scale cap:** moving dedup to a 4-instance service makes the cap stable even as CrmObjects scales up.

### Weaknesses / hidden assumptions

- **Hot-key identification is critical** but unspecified. If detection lags, the RegionServer can still melt before mitigation kicks in.
- **Added latency for hot keys** is explicit and could be user-visible for some workloads (though the blog claims it’s a small minority).
- **Proxy is a new dependency** on the read path for hot keys (extra hop, extra failure mode).
- **Cap depends on replica count** of the proxy and the window size; scaling operations could accidentally reintroduce hotspots.

### Improvements (hypothetical)

💭 Assumption / hypothetical:
- Add “max waiters per key” and a fallback (serve errors quickly) to avoid unbounded fan-in.
- Add adaptive windows (e.g., 50–150ms) based on observed duplicate rate and latency SLOs.
- Consider per-key backpressure: if a key remains hot, return a fast error or “retry after” to the offender rather than delaying everyone.

## 10. Interview angle (Staff / Principal)

### How to present this design in an interview

- Start with the **symptom**: one key causes a single shard/node to overload (queue time + CPU), degrading unrelated tenants.
- Explain why naive solutions fail under constraints (strong consistency, user experience, operational standards).
- Describe the key insight: **share results across concurrent identical reads** (dedup) instead of across time (cache).
- Call out the second-order issue: **fleet-wide amplification** due to 100+ service instances.
- Show the final architecture: **proxy hot keys through a small pool** to make dedup global.
- Close with operations: hot-key detection, guardrails on proxy replica count, observability on per-key skew.

### Follow-up questions (with answers)

1) **How is request dedup different from caching?**
<details><summary>Answer</summary>
Caching reuses a value across time and can serve stale data. Deduplication shares a single fresh backend read across concurrent requests, so it reduces load without reusing old values.
</details>

2) **Why doesn’t per-instance dedup solve the problem at scale?**
<details><summary>Answer</summary>
Because duplicates are spread across many instances by the load balancer. Each instance dedups locally, but backend load becomes roughly \(instances \times per\text{-}instance\ cap\). HubSpot saw 100+ instances leading to 1000+ reads/sec per hot key.
</details>

3) **What are the key correctness requirements for deduplication?**
<details><summary>Answer</summary>
Only coalesce truly identical requests: same object id, same tenant/auth context, same projection/field mask, and same consistency semantics. Otherwise you can return wrong data or leak data across tenants.
</details>

4) **How would you detect hot keys in production?**
<details><summary>Answer</summary>
Keep approximate per-key counters (e.g., top-K heavy hitters) at the service edge, and/or monitor backend metrics for skew (per-RegionServer QPS, queue time, hottest row keys). Trigger hot-key mode when thresholds are exceeded with hysteresis to avoid flapping.
</details>

5) **What operational guardrails would you add around the proxy?**
<details><summary>Answer</summary>
Hard-cap the proxy replica count (because replica count multiplies backend cap), alert on replica changes, measure proxy hit rate and dedup effectiveness, and add bulkheads so proxy issues don’t affect normal reads.
</details>

6) **Why not just shard the hot object itself (key-salting)?**
<details><summary>Answer</summary>
Sharding one logical object into multiple rows spreads reads, but makes reads/writes multi-row operations, complicates consistency, and can increase latency and failure modes. HubSpot likely preferred a mitigation that required fewer semantic changes to the data model.
</details>

### Common mistakes candidates make

- Saying “just add a cache” without addressing strong consistency or failure behavior.
- Ignoring the multiplicative effect of many service instances on backend QPS.
- Forgetting to include tenant/auth context in the dedup key (correctness/security).
- Not discussing how to detect hot keys or what happens when detection is wrong.

## 11. Key insights & reusable patterns

- **Hotspotting is about access skew, not data skew.**
- **Deduplication is a consistency-friendly way to reduce duplicate reads**, because it shares *in-flight* work rather than reusing old results.
- **If dedup happens after a load balancer fans requests out, it’s only locally effective.** Put dedup where requests converge, or constrain instance count.
- **Treat replica count as a control knob on backend QPS caps** when your cap is “per instance”.
- **Fixing reliability at the platform layer pays compounding dividends** for all dependent apps.

## 12. Common misconceptions

- “If HBase distributes rows evenly, hotspots can’t happen.”  
  False: a single row can be read far more than others, overloading its RegionServer.

- “Deduplication is just caching.”  
  False: dedup shares a single fresh read among concurrent requests; caching reuses a possibly stale value across time.

- “If we dedup, the hot key problem is solved regardless of scale.”  
  False: with many instances, per-instance caps multiply unless you centralize/constrain dedup.

- “Rate limiting is always the safest option.”  
  Not always: it can degrade user experience and may break critical internal jobs; you need to balance system protection and UX.

## 13. Revision cheat sheet

| Concept | One-liner to remember |
|---|---|
| Hotspotting | One key overloads one shard/node, hurting everyone sharing it. |
| Strong consistency vs cache | Strict freshness constraints can rule out naive caching. |
| Request dedup | Coalesce identical in-flight requests into one backend call. |
| Dedup window | Trades added latency for fewer backend ops. |
| Instance amplification | Fleet backend load ≈ instances × per-instance cap. |
| Proxy dedup | Constrain the fan-in point (4 instances) to make dedup effective fleet-wide. |
| Operational hazard | Scaling proxy replicas increases backend cap unless guarded. |

## 14. Self-test questions

1) Why does reading the same object 10,000 times/sec hotspot one RegionServer in HBase?
<details><summary>Answer</summary>
Because a row is served by exactly one RegionServer. All reads for that row key go to the same server, so load concentrates rather than spreading across the cluster.
</details>

2) Why is caching a “non-ideal solution” in the blog’s scenario?
<details><summary>Answer</summary>
CrmObjects guarantees it never serves stale data (strong consistency). A cache can return older values than HBase, violating that contract.
</details>

3) In one sentence, what does request deduplication do?
<details><summary>Answer</summary>
It turns many concurrent identical reads into a single backend read and shares the result with all callers.
</details>

4) What is the main tradeoff in choosing the 100ms deduplication window?
<details><summary>Answer</summary>
Longer windows improve dedup effectiveness (fewer backend reads) but add more latency to requests at the start of the window; shorter windows do the opposite.
</details>

5) Why did HubSpot add a separate 4-instance dedup service instead of deduping inside the 100+ instance CrmObjects service?
<details><summary>Answer</summary>
Because with many CrmObjects instances, per-instance dedup still results in a high fleet-wide backend QPS per hot key (100+ × 10/sec ≈ 1000+/sec). Routing hot keys through 4 instances caps that at 40/sec.
</details>

6) What could go wrong if your dedup key ignores tenant/auth context?
<details><summary>Answer</summary>
You could coalesce requests from different tenants/users and return the wrong data or leak data across tenants, creating a severe correctness and security incident.
</details>

7) How can autoscaling the proxy service accidentally reintroduce hotspotting?
<details><summary>Answer</summary>
If the cap is “10 reads/sec per instance per hot key,” increasing the number of proxy instances increases the fleet-wide backend cap proportionally, raising hot-key backend QPS again.
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Title | Prevent hotspotting with client-side request deduplication | 📰 plain English; TL;DR |
| Background | Teams used to spin up their own MySQL/HBase tables | 📰 Background; §2 |
| Background | Teams repeatedly reimplemented the same features (search, reporting, imports, workflows) | 📰 Background; Keywords |
| Background | HubSpot Framework wraps features into APIs | 📰 Background; Keywords; §2 |
| Background | Most data stored in HBase | 📰 Background; §2 |
| Background | CrmObjects are key primitives (contacts/deals/custom objects) | 📰 Background; Keywords |
| Background | Many teams’ data share one table/one cluster | 📰 Background; §2; §5.1 |
| Background | Hundreds of services/workers/cron jobs, hundreds of thousands ops/sec | 📰 Background; §2 requirements |
| HBase Hotspotting | Table split across RegionServers; each row managed by exactly one | 📰 HBase; §1.1; §5.1 |
| HBase Hotspotting | HBase balances data across RegionServers; add RegionServers to scale | 📰 HBase; §1.1–1.2 |
| HBase Hotspotting | Pathological case: single client reads same object up to 10,000/sec | 📰 hotspotting; §4 running example; §6.1 |
| HBase Hotspotting | All callers degrade when one RegionServer is hot | 📰 hotspotting; §1.5 |
| Non-ideal solutions | Caching not viable because CrmObjects never serves stale data | 📰 Non-ideal; §1.3; §5.2 |
| Non-ideal solutions | Rate limiting prevents hotspots but degrades caller UX | 📰 Non-ideal; §7 alternatives |
| Request deduplication | Deduplicate identical requests inside CrmObjects | 📰 Dedup; §4.2; §5.3 |
| Request deduplication | Wait up to 100ms for hot objects | 📰 Dedup; §4.2; §5.4 |
| Request deduplication | Tradeoff: latency vs dedup effectiveness | 📰 Dedup; §5.4 |
| Request deduplication | Vast majority of requests skip delay | 📰 Dedup; §4.4 |
| Problem: High instance count | 100ms window => 10 req/sec per instance per object | 📰 Instance count; §6.2 |
| Problem: High instance count | CrmObjects runs 100+ instances | 📰 Instance count; §6.2 |
| Problem: High instance count | Fleet can still send 1000+ req/sec for one object | 📰 Instance count; §5.5; §6.2 |
| Rejected idea | Route object to one CrmObjects instance has 3 problems | 📰 Rejected idea; §1.6; §4.3 |
| Solution to instance count | Proxy hot objects through a 4-instance service | 📰 Proxy; §3; §4.3; §5.6 |
| Solution to instance count | Cap backend to 40 req/sec (4 × 10) | 📰 Proxy; §6.3 |
| Results | Before: every couple months hotspots severe enough to impact users | 📰 Results; §2; §5.8 |
| Results | Load test reads one object 10,000/sec | 📰 Results; §5.8 |
| Results | With dedup off, RegionServer degraded; with dedup on, healthy | 📰 Results; §5.8 |
| Results | Improvement explained by dramatic drop in backend request rate | 📰 Results; §5.8 |
| Results | Since Jan 2022, no HBase hotspotting in this system | 📰 Results; TL;DR |
| Conclusion | Infrastructure improvements at lower layers benefit many apps | 📰 Conclusion; §11 |

## References

- HubSpot Engineering (Chris McKenna). “Improving Database Reliability: Preventing Hotspotting with Client-Side Request Deduplication.” 2022-06-01. `https://product.hubspot.com/blog/preventing-hotspotting-with-deduplication`
