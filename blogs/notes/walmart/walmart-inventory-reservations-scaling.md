# Scaling Walmart’s Inventory Reservations API for peak traffic — Explained

> **Source:** [Scaling the Walmart Inventory Reservations API for Peak Traffic](https://medium.com/walmartglobaltech/scaling-the-walmart-inventory-reservations-api-for-peak-traffic-9ba37833ef9d) · Walmart Global Tech (Medium) · May 3, 2022  
> **Related sources used:**  
> - Istio consistent-hash routing: [Istio DestinationRule reference](https://istio.io/latest/docs/reference/config/networking/destination-rule/)  
> - Cosmos DB partition throughput limit: [Partitioning and horizontal scaling - Azure Cosmos DB](https://learn.microsoft.com/en-us/azure/cosmos-db/partitioning) and [Service quotas - Azure Cosmos DB](https://learn.microsoft.com/en-us/azure/cosmos-db/concepts-limits)  
> - Event sourcing background (context): [Event Sourcing (Martin Fowler)](https://martinfowler.com/eaaDev/EventSourcing.html)  
> **Access notes:** Fully accessible via the source URL.  
> **Reading time:** ~45 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

**What “inventory reservation” means at Walmart.** When a customer places an order on Walmart.com, Walmart calls an **Inventory Reservations API**. Conceptually, this API records “demand” for items in the cart so the site doesn’t oversell.

The blog defines **Available To Sell (ATS)** as:

\[
\text{AvailableToSell} = \text{OnHandInventory} - \text{OrdersInProgress}
\]

- **OnHandInventory** is updated by ingestion feeds (stores, DCs, marketplace).
- **OrdersInProgress** is updated by reservations.

They show a simplified snapshot document (stored in Cosmos DB) like:

```json
{
  "id": "5a3adr7sehfe4y9a8ezb80da8sch6afz",
  "sId": "65CED97DC02248478EAF8242FC808601-ss-1",
  "onHand": 10,
  "ordersInProgress": 4,
  "availableToSell": 6
}
```

The blog comments that `sId` is the **partition key**.

**The initial design (and why it failed at peak).**

- The Reservations API was horizontally scaled.
- Each instance executed a “Reserve command” (event-sourcing terminology: “execute command → write event”).
- Each instance wrote a **reserved event** to a Cosmos DB “events” container.
- A **snapshot service** later applied reserved events to update the inventory snapshot (incrementing `ordersInProgress`).

During peaks (holidays, console drops), many requests targeted the same partition key (`sId`). Multiple pods tried to write events into the **same Cosmos DB partition**, creating **write contention** (conflicts → retries).

**The key architectural change: scatter-gather + sticky routing.**

Walmart split the API into:

- **Main Reservation API:** receives the full reservation request (many line items).
- **Line Reservation API:** handles reservation lines for a specific `sId` (partition key).

Main API groups line items by `sellingId` (the DB partition key) and calls Line API for each group.

Then, crucially, each line call is routed with a custom HTTP header (a “batch-id header”). An **Istio sidecar** uses a **consistent-hash DestinationRule** so requests with the same header value go to the **same Kubernetes pod** (soft “sticky sessions”).

Result: for a given partition key, only one pod processes its requests, reducing cross-pod write contention.

**Second key change: in-pod single-threaded processing via mailbox/actor.**

Even within one pod, you can still have concurrency. Walmart routes the request to the same thread running a **MailBoxProcessor** (actor/mailbox pattern). That ensures a single partition key is processed by a single “actor,” effectively serializing writes and enabling batching.

**New bottleneck: Cosmos DB RU/s limit per partition.**

After removing conflict retries, the next limit was Cosmos DB’s per-partition throughput:

- Cosmos DB allows **up to 10,000 RU/s per (logical/physical) partition**.
- If each reserved event write costs **5 RUs**, max write throughput per partition is:

\[
10{,}000 / 5 = 2{,}000 \text{ orders/sec} \approx 120{,}000 \text{ orders/min}
\]

**Third key change: batch events into a single document.**

Walmart batched multiple reservations into a single **batchReserved** event document (instead of one document per reservation). This increased effective throughput; they report stress testing at **> 5,000 OPS** ( **> 300,000 OPM** ).

**Fourth key change: snapshot caching to reduce read RUs.**

Before executing a reserve command, the service reads the current snapshot for that partition key. Because one pod “owns” a partition key, Walmart added:

- an **in-memory snapshot cache** with a TTL inside that pod
- an async background process that keeps the cache in sync with the DB

This reduces repeated snapshot reads and therefore reduces Cosmos read RU cost.

**Summary of optimizations (blog’s list).**

1. Scatter-gather + sticky sessions so a partition key is always processed by the same instance.
2. In-memory concurrency control using actor/mailbox to restrict a partition key to a single thread and to enable batching.
3. In-memory snapshot caching to reduce reads.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| **Inventory reservation** | Recording demand for items so the platform doesn’t oversell under concurrent orders. |
| **Available To Sell (ATS)** | \(ATS = OnHand - OrdersInProgress\). |
| **OnHand inventory** | Current stock, updated by ingestion feeds. |
| **OrdersInProgress** | Outstanding reserved demand, updated by reservation events. |
| **Reservation request** | The API call containing one or more line items to reserve. |
| **Line item** | One SKU/quantity in a reservation request. |
| **Partition key** | Key used by Cosmos DB to shard data; all items with same key land in one logical partition. |
| **Cosmos DB** | Azure’s distributed NoSQL database; used for events and snapshots in the blog. |
| **Events collection/container** | Cosmos container storing immutable reservation events (event sourcing). |
| **Snapshot** | Materialized current state per partition key, derived by applying events. |
| **Event sourcing** | Pattern where state changes are stored as events, and current state is derived by replaying/applying them. |
| **Write contention** | Multiple writers updating same partition/document causing conflicts and retries. |
| **Scatter-gather** | Split one request into multiple sub-requests grouped by partition key; process in parallel. |
| **Sticky session** | Ensuring requests for a given key land on the same instance/pod. |
| **Consistent hash routing** | Load balancing where a hash of some request attribute determines the backend, giving affinity. |
| **Istio sidecar** | Envoy proxy injected per pod; can enforce routing policies (DestinationRule). |
| **DestinationRule** | Istio resource that defines load balancing policy for a service, including consistentHash. |
| **Actor pattern** | Concurrency model where actors process messages sequentially from a mailbox. |
| **Mailbox / MailBoxProcessor** | Queue of messages processed by one actor/thread, providing serialized processing. |
| **RU/s (Request Units per second)** | Cosmos DB throughput currency; operations consume RUs; partitions have RU/s limits. |
| **Batching** | Combining multiple logical events into one physical write to increase throughput per RU budget. |
| **Snapshot cache** | In-memory cached snapshot state per partition key to avoid repeated database reads. |
| **TTL** | Time-to-live; cache entries expire after a set duration. |

## TL;DR (5 bullets max)

- **📄 Root cause:** peak traffic caused **write contention** when many pods wrote reservation events to the same Cosmos DB partition key.  
- **📄 Fix 1:** split into **Main** + **Line** APIs (scatter-gather by partition key) and route subcalls with **Istio consistent-hash** for sticky affinity per key.  
- **📄 Fix 2:** inside the pod, use an **actor/mailbox** to serialize per-partition processing and enable batching.  
- **📄 Fix 3:** Cosmos per-partition limit (**10k RU/s**) capped throughput, so they wrote **batchReserved** events to reach **>5,000 OPS** in stress tests.  
- **📄 Fix 4:** **in-memory snapshot cache** reduced snapshot reads and RU cost.

## 1. Prerequisites — concepts you need first

- **Partitioned databases and hot partitions**
  - **🧠 Engineering knowledge:** In a partitioned store, all traffic for a “hot key” concentrates on one partition, which has hard throughput limits. Eliminating application-level contention doesn’t remove the database’s per-partition cap.

- **Event sourcing**
  - **🧠:** You append immutable events (`Reserved`, `Released`, …) and build current state by applying them to a snapshot (materialized view).

- **Sticky routing vs shared queues**
  - **🧠:** If all writes for a key hit the same instance, you can serialize them in memory and avoid distributed locking. This is “single-writer per key.”

- **Consistent hashing**
  - **🧠:** Consistent hashing gives “soft affinity”: when backends change, only some keys remap. Istio supports hashing by header/cookie/etc.

## 2. The problem

- **Context and requirements**
  - **📄 From the source:** Reservations spike during sales events; service must handle those peaks without conflicts/timeouts.
  - **🧠 Non-functional:** correctness (no oversell), high write throughput, low error rate under flash traffic.

- **Previous architecture and why it broke**
  - **📄 From the source:** any API instance could write reserved events for any partition key.
  - **📄:** When multiple instances write to the same partition key, Cosmos conflicts force retries (write contention).

- **Why the new solution is necessary**
  - **📄 From the source:** must eliminate cross-instance contention, and then push beyond per-partition RU limits with batching.

## 3. The solution at a glance

```mermaid
flowchart TD
  Client["Checkout / Order placement"] --> Main["Main Reservation API"]

  Main -->|"group by sId (partition key)"| Split["Split lines per partition key"]
  Split -->|"subcalls + batch-id header"| LineSvc["Line Reservation API (Service)"]

  subgraph Pod["Single K8s pod instance"]
    Sidecar["Istio Envoy sidecar\nconsistent-hash on header"] --> Line["Line Reservation handler"]
    Line --> Actor["MailboxProcessor actor\n(one thread per key)"]
    Actor --> Cache["In-memory snapshot cache (TTL)"]
    Actor --> Cosmos["CosmosDB\n(events + snapshot)"]
  end

  LineSvc --> Sidecar
```

**One-paragraph intuition:** This is a “single-writer-per-partition-key” design. Sticky routing (Istio consistent hash) ensures all requests for one `sId` land on one pod. Inside that pod, an actor/mailbox serializes operations and batches writes. Once contention is removed, Cosmos DB RU/s limits become the next bottleneck, so batching increases effective throughput.

## 4. How it works — step by step

### Running example (we’ll trace this end-to-end)

One checkout includes 4 line items with two different partition keys:

- `sId=A`: 3 SKUs
- `sId=B`: 1 SKU

### Step-by-step flow

1. **Main API receives a reservation request**
   - **📄 From the source:** The request can contain multiple “reservation lines.”
2. **Main API groups lines by partition key**
   - **📄:** Group by `sellingId` / partition key (`sId` in their snapshot doc).
3. **Main API scatter-gathers into Line API calls**
   - **📄:** One Line API call per partition group.
4. **Sticky routing sends the same partition group to the same pod**
   - **📄:** Main API sets a custom header; Istio routes based on consistent hashing.
   - **📄 From related source (Istio):** This uses `trafficPolicy.loadBalancer.consistentHash.httpHeaderName` in a `DestinationRule`.
5. **In-pod mailbox serializes per-partition processing**
   - **📄:** Route to the same thread running a MailBoxProcessor (actor mailbox).
6. **Read snapshot state (often from in-memory cache)**
   - **📄:** Maintain in-memory snapshot cache with TTL, kept in sync asynchronously.
7. **Write reservation event(s)**
   - **📄:** Initially one document per reserved event caused RU cap; then they batch into one batchReserved document.
8. **Snapshot service applies event(s)**
   - **📄:** Snapshot service aggregates reserved quantities into `ordersInProgress` on snapshot.

```mermaid
sequenceDiagram
  autonumber
  participant O as Order/Checkout
  participant M as Main Reservation API
  participant I as Istio sidecar (consistent-hash)
  participant L as Line Reservation API pod
  participant A as Mailbox/actor (per sId)
  participant DB as CosmosDB

  O->>M: reserve(lines=[...])
  M->>M: group lines by sId
  par sId=A
    M->>I: POST /lineReserve (header batch-id=A)
    I->>L: route to pod P1 (hash header)
    L->>A: enqueue Reserve(A, linesA)
    A->>DB: read snapshot(A) (cache hit if warm)
    A->>DB: write batchReserved(A, linesA)
  and sId=B
    M->>I: POST /lineReserve (header batch-id=B)
    I->>L: route to pod P2 (hash header)
    L->>A: enqueue Reserve(B, linesB)
    A->>DB: read snapshot(B)
    A->>DB: write reserved/batchReserved(B)
  end
  M-->>O: reservation accepted/confirmed
```

## 5. Deep dive — internals

### 5.1 Why sticky routing fixes write contention

**📄 From the source:** Contention happened because “more than one instance” tried to write events for the same partition key, causing retries with conflicts.

**🧠 Engineering knowledge:** If Cosmos DB uses optimistic concurrency (or if you’re writing a “hot” partition with conflicting updates), multiple writers amplify retries:

- writer A and writer B both read state
- both attempt write
- one succeeds, the other sees conflict or 412/409-like behavior depending on API usage
- retry loops multiply RU usage and latency under peak

Sticky routing gives you a **single writer per key**, eliminating cross-pod conflicts.

### 5.2 How Istio consistent-hash by header works

**📄 From related source (Istio):** In a `DestinationRule`, you can configure:

- `trafficPolicy.loadBalancer.consistentHash.httpHeaderName: <header>`

Requests with the same header value will be routed to the same backend pod (soft affinity).

**🧠 Important nuance:** Consistent hash affinity can be lost when pods are added/removed (ring changes). So you still need correctness mechanisms (idempotency, retries) even if most traffic sticks.

### 5.3 Actor/mailbox: why it’s a good fit

**📄 From the source:** Within a pod, requests go to the same thread running a MailBoxProcessor.

**🧠 Engineering knowledge:** This is the actor pattern:

- A mailbox is an in-memory queue.
- One actor processes messages one at a time.

Benefits:
- Avoids locks on shared in-memory state (snapshot cache).
- Makes batching natural: the actor can accumulate multiple messages before writing.
- Limits parallel writes to a single partition key (avoids RU waste and conflicts).

Tradeoffs:
- If one partition key gets extremely hot, that actor becomes a bottleneck (but this may be acceptable; the database partition is a bottleneck anyway).

### 5.4 Cosmos DB RU math and why batching helps

**📄 From the source:** Cosmos has “10,000 RUs per partition throughput as the upper limit.”

**📄 From related source (Cosmos docs):** Each physical (and thus logical) partition can provide up to **10,000 RU/s**.

If each write costs \(r\) RUs, maximum writes/sec per partition is \(10{,}000 / r\).

**📄 From the source:** If \(r=5\), max is 2,000 OPS, which caps one hot item’s throughput.

**Why batching works (🧠):**
- RU cost is not strictly linear; a single larger document write may cost less than many small writes due to per-request overhead.
- More importantly: batching reduces *request count*, so you spend fewer RUs on request metadata and fewer round trips.

### 5.5 Snapshot caching: why it reduces RU cost

**📄 From the source:** Snapshot was read for every reservation call; with single-instance ownership they keep a TTL cache + async sync.

**🧠 Engineering knowledge:** This is “read-your-writes in-memory” for a single writer:

- The actor applies its own reservations to cached state immediately.
- Future reservations for that key read from cache, not DB.

Correctness requires:
- cache invalidation when external processes update snapshot
- safe handling on pod restart (cold cache falls back to DB)

## 6. Scaling & performance math

### 6.1 RU-limited throughput is a hard ceiling

If one partition key is hot, you cannot exceed 10,000 RU/s for that key.

**📄 From the source:** They addressed this by batching and reached **>5,000 OPS** per partition key in stress tests.

**🧠 Takeaway:** After contention is removed, database partition throughput is the real bottleneck.

### 6.2 Scatter-gather reduces tail latency for multi-line requests

**📄 From the source:** Main API splits reservation lines by partition key and calls Line API per key.

**🧠 Engineering knowledge:** If a checkout has \(g\) partition groups, and each group has latency \(L_i\), then:

- **Sequential processing:** \(L_{total} \approx \sum_{i=1}^{g} L_i\)
- **Parallel scatter-gather:** \(L_{total} \approx \max(L_i) + L_{overhead}\)

Where overhead includes:
- fanout request creation
- extra network hops
- aggregation logic

This is a classic “reduce tail latency by parallelizing independent partitions” tradeoff, at the cost of higher internal QPS.

## 7. Design decisions & alternatives

### 7.1 Why sticky routing is preferable to distributed locking here

| Option | Pros | Cons |
|---|---|---|
| **Sticky routing + single writer per key** (Walmart) | No cross-service locks; natural batching; predictable per-key ordering | Affinity can break on scale events; hot key still bottleneck |
| Distributed lock per key (e.g., Redis lock) | Explicit mutual exclusion | Adds lock service dependency, failure modes, and latency; hard under very high contention |
| Database-side transactions only | Stronger atomicity if supported | Still RU-limited; doesn’t avoid hot-partition throughput ceiling |

### 7.2 Alternative: queue per partition key (log + consumer group)

**🧠 Engineering knowledge:** Another common approach is:

- API enqueues reservation commands to a log (e.g., Kafka topic partitioned by `sId`)
- One consumer per partition processes commands sequentially

This gives strict ordering and isolates spikes with backpressure, but adds queueing latency and operational complexity.

Walmart’s design keeps the API synchronous while still providing single-writer semantics through routing + mailbox.

### 7.3 Alternative: change the partition key

**🧠:** If a single `sId` can become extremely hot (e.g., a console drop), you could introduce a **synthetic partition key** (e.g., `sId#bucket`) to spread load.

Tradeoff: you must reconcile ATS across buckets, which complicates correctness and read paths. The blog instead keeps the natural key and optimizes the write path.

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Pod restart for a hot `sId` | spike in cache misses, latency | actor state and snapshot cache lost | reload snapshot from DB; resume processing | keep cache TTL small, warmup on start |
| Scale up/down changes consistent-hash ring | increased cross-pod routing, errors | affinity breaks, more contention | retry; rebuild actor ownership | minimize churn, controlled scaling events |
| Cosmos throttling (429) for hot partition | 429 metrics, RU utilization | reservation failures or latency | exponential backoff; shed load | batching; monitor “hot keys”; autoscale where possible |
| Mailbox backlog grows without bound | queue length/lag | rising p99 latency for that key | apply backpressure or reject | per-key rate limits; circuit breaker; bulkhead |
| Duplicate reservation requests | idempotency metrics | double-count risk | dedupe by reservation id | require idempotency keys and store outcome per key |
| Snapshot cache staleness | divergence checks | incorrect ATS | invalidate cache; reload | single-writer discipline; TTL; async sync correctness |

**🧠 Ops metrics you’d want:**
- per-partition RU consumption and 429 rate
- mailbox queue length and processing lag
- per-key error rates (hot-key detection)
- p95/p99 end-to-end latency and fanout count per request

## 9. Critical evaluation

- **Strengths**
  - **📄** Removes the main failure mode (cross-pod contention) using routing rather than locks.
  - **📄** Explicitly recognizes Cosmos per-partition RU as a hard ceiling and uses batching to improve effective throughput.
  - **📄** Snapshot cache is safe(ish) because single-writer discipline makes cache coherence tractable.

- **Weaknesses / hidden assumptions**
  - **🧠** The design assumes a stable mapping of partition key → pod “most of the time.” During deployments/scale events, affinity can break.
  - **🧠** Hot keys remain hot: even with perfect software, one partition key is RU-limited.
  - **🧠** Batching changes semantics: if you batch many reservations into one document, failure/retry behavior must be carefully designed to avoid partial application bugs.

- **Potential improvements (generic)**
  - **🧠** Consider a hybrid: synchronous acceptance + asynchronous per-key queue to smooth peaks.
  - **🧠** Add explicit per-key load shedding so one hot item doesn’t starve other keys.

## 10. Interview angle (Staff / Principal)

### How to present this design in an interview

Frame it as a stepwise bottleneck elimination:

1. **Symptom:** peak traffic → write conflicts → retries → latency + RU waste.
2. **Fix:** “single writer per key” via sticky routing + per-key actor.
3. **New bottleneck:** Cosmos per-partition RU ceiling.
4. **Fix:** batching + snapshot caching to reduce RU usage.

### Follow-up questions with model answers

- **Q: Why not just add more pods?**  
  **A:** More pods increase concurrent writers to the same hot partition key, worsening contention. The bottleneck is per-key/per-partition, not global CPU.

- **Q: What’s the role of Istio here?**  
  **A:** It enforces consistent-hash routing by header so all requests for a given key land on the same pod, enabling single-writer semantics without a lock service.

- **Q: What if the pod owning a key dies?**  
  **A:** Requests will rehash to a different pod; the actor rebuilds state from Cosmos snapshot/events. Correctness relies on idempotency and replay safety.

### Common mistakes

- Ignoring per-partition database limits and thinking “contention fixed” means “scales forever.”
- Treating sticky routing as a correctness guarantee (it’s an optimization; affinity is “soft”).
- Not designing idempotency/dedup for retries under peak.

## 11. Key insights & reusable patterns

- **Single-writer per key** is a powerful alternative to distributed locks for hot-key workloads.
- **Routing is part of your concurrency control**: service mesh load balancing can enforce affinity.
- Once contention is eliminated, **database partition throughput** becomes the true ceiling; **batching** and **read caching** are the next levers.

## 12. Common misconceptions

- “If I add pods, I get more throughput.”  
  **🧠** Not for a hot partition key; you often get *more* conflicts and RU waste unless you enforce single-writer semantics.

- “Consistent hash means requests always stick.”  
  **📄/🧠** It’s soft affinity; endpoint churn can remap keys.

## 13. Revision cheat sheet

- **Problem:** hot partition key caused write contention → retries.
- **Core fix:** Main API scatter-gathers by partition key; Istio consistent-hash routes each key to one pod.
- **In-pod control:** actor/mailbox serializes per-key work and enables batching.
- **DB limit:** Cosmos 10k RU/s per partition → batching boosts OPS.
- **Cost fix:** snapshot cache reduces read RUs.

## 14. Self-test questions

Q1: Why does sticky routing help with Cosmos DB conflicts?
<details><summary>Answer</summary>
Because it reduces concurrent writers for the same partition key. With one pod acting as the “single writer,” you avoid cross-pod races that create conflicts and retries.
</details>

Q2: If a Cosmos DB partition has 10,000 RU/s and each write costs 5 RUs, what is the max write rate?
<details><summary>Answer</summary>
\(10{,}000 / 5 = 2{,}000\) writes/sec (about 120k writes/min), assuming the workload is perfectly isolated to that one partition.
</details>

Q3: Why can batching increase throughput even if total data written is similar?
<details><summary>Answer</summary>
Batching reduces the number of requests and per-request overhead (network round trips, request metadata, indexing work), often lowering RU per logical operation and raising effective operations/sec under a fixed RU budget.
</details>

## References

- Walmart Global Tech (Medium): [Scaling the Walmart Inventory Reservations API for Peak Traffic](https://medium.com/walmartglobaltech/scaling-the-walmart-inventory-reservations-api-for-peak-traffic-9ba37833ef9d)  
- Istio: [DestinationRule reference (consistentHash)](https://istio.io/latest/docs/reference/config/networking/destination-rule/)  
- Microsoft Learn: [Partitioning and horizontal scaling - Azure Cosmos DB](https://learn.microsoft.com/en-us/azure/cosmos-db/partitioning)  
- Microsoft Learn: [Service quotas - Azure Cosmos DB](https://learn.microsoft.com/en-us/azure/cosmos-db/concepts-limits)  
- Martin Fowler: [Event Sourcing](https://martinfowler.com/eaaDev/EventSourcing.html)  

