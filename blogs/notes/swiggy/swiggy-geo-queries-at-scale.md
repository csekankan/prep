# Running Geo Queries at Scale (Swiggy) — Explained

> **Source:** [Running Geo Queries At Scale](https://bytes.swiggy.com/running-geo-queries-at-scale-adea70f5af45) · Swiggy Bytes (Tejeshwar Singh) · 2020-09-15
> **Concept:** 05-databases-storage-and-caching
> **Related sources used:** none
> **Access notes:** The original is a Medium-hosted Swiggy Bytes post. This note was written from a locally saved plaintext mirror of the Freedium page (mirror URL appears in the first line of the cached file). Images weren’t captured; any diagrams/tables are recreated from the text. The source text includes “The results were as follows …” but the actual benchmark table/figure is missing in the cached text, so exact performance numbers beyond the stated 1–2 ms goal are **not** available.
> **Reading time:** ~55 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: Swiggy (a hyperlocal delivery company) wanted a platform that could answer “geo questions” at scale—things like “which restaurants are near this user?” or “which customers are in this locality?” They frame the work as part of a broader “Geospatial charter” (multiple geo platforms/services), but this post focuses on one building block: **a platform for running geospatial queries on large datasets**.

📄 From the source: The author breaks the journey into a sequence of “questions”. Each answer constrains the next design decision.

📄 From the source: **Question 1: What business use cases should the platform serve?**
They list concrete use cases and translate them into a small set of query primitives:

- **Customer clustering by residence**: identify customers living in the same residential complex (logistics + consistent experience).
- **Supply visibility**: find all Delivery Partners in a given area (to estimate fulfillment capacity).
- **Serviceability**: check if a customer is in a locality where Swiggy operates (to drive UX and messaging).
- **Nearby restaurants**: filter restaurants by distance from the user.

They translate those into:

1. **Find objects within a polygon** (GeoJSON polygon).
2. **Find which polygon contains an object** (point-in-polygon classification).
3. **Find nearby objects** of a given type near a location (radius/nearest-neighbor).
4. **Check polygon intersection** (do two zones overlap?).

📄 From the source: **Question 2: What kind of data will we deal with?**
They categorize geo entities by whether they change over time/space:

- **Type I**: rarely changes; coordinates stable. Examples: service zones, societies.
- **Type II**: geography stable, but “active” depends on time. Examples: black zones, offer zones.
- **Type III**: shape changes over time. Example: a delivery partner GPS trace.

📄 From the source: **Question 3: Which tools can meet functional requirements?**
They argue that “traditional” RDBMS/NoSQL stores aren’t a great fit because geo data is **2D** and needs specialized indexing. They acknowledge PostGIS exists, but they chose not to use Postgres due to earlier operational experience, specifically that vacuuming wasn’t favorable for them.

They evaluate three candidates:

1. **Google S2**
2. **Uber H3**
3. **Tile38** (open-source)

📄 From the source: Their takeaways:

- S2 and H3 are **indexing libraries**; you would have to build persistence, HA, and failure handling around them.
- Their stack was Go; Go S2 support was WIP at the time.
- Tile38 is a **standalone database** that speaks the **Redis protocol**, and it handles persistence and replication.
- Tile38 also supports **geofencing** out of the box, potentially useful later and helps keep the stack lean.

So they choose **Tile38 as their geo-indexing server**.

📄 From the source: **Question 4: What are non-functional requirements?**

- **Availability vs consistency**: most use cases are Type I and Type II (rare updates), so they prioritize **availability** over consistency.
- **Elasticity**: dataset expected to reach **hundreds of millions of points**, so rebuilding indexes must be considered (and can be slow).
- **Performance**: target latency **1–2 ms**.
- **Durability**: no data loss; must be durable.

📄 From the source: **Question 5: Does Tile38 meet non-functional requirements?** They evaluate each:

📄 From the source: **Elasticity**: Tile38 persists via **AOF (Append Only File)**. On startup it replays the AOF to rebuild in-memory state. With a huge number of objects, this replay is time-consuming. They accept this as a known limitation.

📄 From the source: **Performance**: They create two indexes: one with ~**100M points**, another with **a few million polygons** (each with **~20 points**) over India. They mention benchmark results on a single core, but the cached source text does not include the actual numeric results table/figure. They note results looked promising and they can scale horizontally if needed.

📄 From the source: They reduce client-side latency by shipping Tile38 as a **sidecar** to the querying service (so the query RPC is local).

📄 From the source: **Availability**: They consider multiple HA strategies:

- Leader–follower replication with **Redis Sentinel** as monitor: works but needs separate monitor hardware and the monitor must be highly available.
- **Ringpop**: unmaintained and uses chatty gossip.
- **In-memory data grids** (e.g., Hazelcast): adds another component.
- **Raft solutions** (e.g., etcd): high consistency but lower availability; would require major deployment changes.
- **Kafka-backed masterless clones** (selected): run \(n\) identical Tile38 nodes (slightly modified). A **pre-command hook** publishes a Kafka message **before every write**. All clones consume the topic and apply the same writes, making them **eventually consistent**. If one node goes down, availability remains (queries can hit other nodes). Kafka is already widely used at Swiggy, keeping the stack lean. Downside: slightly higher write latency (acceptable since read-heavy).

📄 From the source: **Durability**: Tile38’s AOF is durable on disk, but in Kubernetes their disk is **ephemeral** across container restarts. They add:

- A **periodic job** (every **30 minutes**) uploading the node’s AOF to **S3**.
- A **pre-startup hook** downloading the latest AOF from S3 before Tile38 starts.

This restores an AOF on startup, but it can be stale by up to 30 minutes. To fix staleness, they:

- Keep Kafka topic retention **> 30 minutes**.
- On startup, set consumers’ offsets to **earliest** so each node replays recent writes from Kafka, ensuring all data is present (at the cost of reprocessing some messages).

📄 From the source: **Question 6: What does the whole platform look like?**
With the decisions above, they built a platform that enables multiple Swiggy systems to make decisions using geo data, meeting functional and non-functional requirements “for now”.

🧠 Engineering knowledge: The core idea is “treat geo queries like an in-memory index problem” (fast reads) and push complexity into **replication + durability + restart/rebuild**. Tile38 gives geo query primitives; Swiggy wraps it with Kafka (fan-out writes) and S3 (cold-start bootstrap).

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Geospatial query | A query over 2D geometry (points/lines/polygons), like radius search or point-in-polygon. |
| Point | A latitude/longitude coordinate, e.g. \((12.9716, 77.5946)\). |
| Polygon | A closed shape defined by vertices; used to represent zones like “serviceable area”. |
| GeoJSON | A JSON spec for representing geometry (Point/Polygon/MultiPolygon) used by many geo systems. |
| Point-in-polygon | Algorithmic problem: decide whether a point lies inside a polygon (zone membership). |
| Polygon intersection | Determine whether two polygons overlap (share any area). |
| Spatial index | Data structure that accelerates geo lookups (e.g., R-tree, S2/H3 cell indexes). |
| Geo indexing library | Library that maps geometry to indexes (cells/keys) but does not provide a database/HA by itself. |
| S2 | Google’s spherical geometry + cell decomposition system for indexing on Earth’s surface. |
| H3 | Uber’s hexagonal hierarchical spatial index; maps lat/lng to a hex cell at a resolution. |
| Tile38 | Redis-protocol, in-memory geo database with persistence/replication and geo query commands. |
| Redis protocol | Text-based request/response protocol (RESP) used by Redis clients; Tile38 is compatible. |
| Geofencing | Triggering events when objects enter/exit a region, often maintained as “live membership” in zones. |
| Availability | Staying up and serving requests even when nodes fail. |
| Consistency (eventual) | Replicas may temporarily diverge, but converge after propagation completes. |
| AOF (append-only file) | Persistence log of write operations appended sequentially; replay rebuilds in-memory state. |
| Replay | Reading the AOF from disk and re-applying operations to reconstruct the in-memory index. |
| Sidecar | A co-located container/pod that runs alongside a service to reduce network latency (here: local geo DB). |
| Leader–follower replication | One leader accepts writes; followers replicate from leader and may be promoted on failure. |
| Redis Sentinel | A monitor/failover tool for Redis-like leader/follower setups (detects failure, promotes replicas). |
| Ringpop | Uber’s library for membership/coordination using gossip (no longer maintained per source). |
| Gossip protocol | Peer-to-peer membership dissemination; “chatty” implies lots of background messages. |
| IMDG | In-memory data grid (e.g., Hazelcast): distributed in-memory store with clustering and HA features. |
| Raft | Consensus algorithm for strongly consistent replicated state machines; trades availability under partitions. |
| etcd | A Raft-based key-value store used for coordination; strong consistency but may reject writes during issues. |
| Masterless replication | No single leader; nodes apply the same stream of writes (here: via Kafka) for eventual consistency. |
| Pre-command hook | A hook executed before a write command is applied; used to publish the write to Kafka first. |
| Kafka topic | Append-only distributed log; here it is the replication channel for writes. |
| Consumer group offset | The position a consumer has read to; setting to earliest forces replay from the beginning/retained start. |
| Retention (Kafka) | How long Kafka keeps messages; must exceed “AOF staleness window” to backfill on startup. |
| Ephemeral disk (Kubernetes) | Pod-local storage that may be lost on restart/reschedule, so state must be externalized. |
| S3 | Object storage used here to store periodic snapshots (AOF files) for crash/redeploy recovery. |
| Elasticity (rebuild cost) | The operational ability to add/remove nodes; constrained by time to rebuild indexes from logs. |

## TL;DR (5 bullets max)

- **Swiggy chose Tile38** to run geo queries (nearby search, point-in-polygon, polygon intersection) over huge datasets with Redis-protocol compatibility and built-in persistence/replication.
- **Reads are fast because the index is in memory**, but cold start can be slow because Tile38 **replays AOF** to rebuild the index.
- **Availability-first replication**: they selected **Kafka-backed masterless clones** (eventual consistency) instead of leader/follower+Sentinel, Ringpop, IMDGs, or Raft-based coordination.
- **Durability in Kubernetes**: because pod disks are ephemeral, they **upload AOF to S3 every 30 minutes** and **download on startup**, then **replay Kafka** from earliest to close the staleness gap.
- **Latency reduction**: run Tile38 as a **sidecar** next to the querying service to avoid network hops.

## 1. Prerequisites — concepts you need first

### 1.1 Spatial indexing (why 2D needs special indexes)
**What it is:** A spatial index maps 2D geometry to an indexable structure so queries don’t scan everything. Common strategies: tree-based (R-tree) or grid/cell-based (S2/H3).
**Why it matters here:** Swiggy expects hundreds of millions of points; “restaurants near me” must be \(O(\log n)\) or “small candidate set”, not \(O(n)\).
**How it works (tiny example):** Imagine a city split into a 4×4 grid cells. Each restaurant point is stored in its cell. A “nearby within radius” query checks the user’s cell plus adjacent cells, not all restaurants.

### 1.2 S2/H3-style cell decomposition (library vs database)
**What it is:** S2/H3 convert lat/lng to a hierarchical cell ID (S2: spherical quadrilateral-ish cells; H3: hexes). Nearby queries become “find items in neighboring cells”.
**Why it matters here:** The source’s evaluation says S2/H3 are libraries; you still must build persistence/HA/replication around them.
**How it works (tiny example):** If resolution 9 produces cell `8928308280fffff`, then all restaurants in that cell share a prefix. A radius query unions that cell + neighbor cell IDs and fetches candidates.

### 1.3 Point-in-polygon (zone membership)
**What it is:** Determine whether a point lies inside a polygon. Classic approach: ray casting (count edge crossings).
**Why it matters here:** “Is this user serviceable?” is a point-in-polygon query against service zones.
**How it works (tiny example):** Draw a ray from the point to the right. If it crosses polygon edges an odd number of times, the point is inside; even means outside. Use a bounding-box prefilter to skip far polygons.

### 1.4 Append-only logs (AOF) and replay-based recovery
**What it is:** Instead of storing only final state, store each write as an append to a log. Recovery rebuilds state by replay.
**Why it matters here:** Tile38’s persistence and rebuild time hinge on AOF size; Swiggy accepts cold-start costs and designs around them.
**How it works (tiny example):** Writes: `SET r1 ...`, `SET r2 ...`, `DEL r1`. On restart, replay in order to reconstruct that only `r2` remains.

### 1.5 Eventual consistency via a replicated write stream (Kafka)
**What it is:** All replicas consume the same ordered stream of writes and apply them locally. If a replica is down, it catches up later.
**Why it matters here:** Swiggy’s “masterless clones” depend on Kafka as the source of truth for write order and catch-up.
**How it works (tiny example):** Topic has offsets 10..20. Node A is at 20, Node B crashed at 15. When B restarts, it resumes at 16 and converges.

### 1.6 Kubernetes ephemeral storage (why S3 bootstrap exists)
**What it is:** Many K8s deployments use container-local disks that don’t persist across pod reschedules.
**Why it matters here:** AOF persistence on local disk isn’t enough if the disk vanishes; you need an external durable store (S3).
**How it works (tiny example):** Every 30 minutes upload `aof-<timestamp>` to S3; on start, download latest AOF, then replay Kafka to catch up.

## 2. The problem

📄 From the source: Swiggy needed a platform to run geo queries at scale for multiple product decisions (logistics, supply visibility, serviceability, nearby restaurants).

- **Functional requirements (what queries)**:
  - **Within polygon**: find all objects in a polygon (e.g., “all delivery partners within this locality polygon”).
  - **Contains point**: find which polygon contains a point (e.g., “which service zone is this user in?”).
  - **Nearby**: find objects near a location (e.g., “restaurants within 3 km”).
  - **Polygon intersects**: check overlap between two polygons (e.g., “do offer zones overlap service zones?”).

- **Data characteristics** (why this is hard):
  - **Type I**: mostly static shapes/points (service zones, societies).
  - **Type II**: static geometry but time-based activation (black/offer zones).
  - **Type III**: geometry changes frequently (GPS traces).

- **Non-functional requirements (what “good” looks like)**:
  - **Availability-first** for Type I/II read-heavy use cases.
  - **Elasticity** with datasets in the **hundreds of millions of points**.
  - **Latency goal**: **1–2 ms**.
  - **Durability**: cannot afford data loss.

🧠 Engineering knowledge: Geo query platforms often fail not on “can I compute the math?”, but on:

- **Index build time** and **cold start** (replay/snapshot).
- **Replication and failover** complexity.
- **Memory footprint** (hundreds of millions of points often means tens of GB+ in memory).
- **Hotspots** (cities have dense points; load is non-uniform).

## 3. The solution at a glance

📄 From the source: Use Tile38 for geo indexing and queries, wrap it with a replication/durability design optimized for availability, and deploy it as a sidecar for low latency.

```mermaid
flowchart TD
  Q["Querying service (Swiggy microservice)"] -->|"local TCP (Redis protocol)"| T1["Tile38 clone (sidecar)"]
  Q -->|"reads only (idempotent)"| T1

  subgraph Replication["Write propagation (eventual consistency)"]
    W["Writer / updater (zone updates, restaurant updates, etc.)"] -->|"write command"| TL["Tile38 leaderless node A"]
    TL -->|"pre-command hook: publish write"| K["Kafka topic: geo_writes"]
    K -->|"consume writes"| T1
    K -->|"consume writes"| T2["Tile38 clone (node B)"]
    K -->|"consume writes"| T3["Tile38 clone (node C)"]
  end

  subgraph Durability["Durability in Kubernetes (ephemeral disks)"]
    T1 -->|"every 30 min: upload AOF"| S3["S3 bucket: tile38-aof"]
    S3 -->|"pre-startup hook: download latest AOF"| T1
  end
```

One-paragraph explanation: Tile38 holds the in-memory spatial indexes and serves geo queries quickly. Writes are broadcast to all nodes via Kafka (masterless replication), so any node can serve reads even if others fail. Because pods can lose their disks, each node periodically uploads its AOF to S3, downloads it on startup, and then replays Kafka from an early offset to catch up on any missing writes.

## 4. How it works — step by step

We’ll trace one running example end-to-end.

💭 Assumption / hypothetical: We have:

- **Restaurants** as points: `rest:123` at \((12.9716, 77.5946)\)
- **Users** as points: `user:999` at \((12.9750, 77.6000)\)
- **Service zones** as polygons: `zone:blr-central` is a polygon around central Bengaluru
- **Offer zones** as polygons: `offer:diwali` polygon overlapping part of the city, active 18:00–23:00

### 4.1 Write path (how data gets into all clones)

1. A producer service (e.g., “zone management”) submits a write like “SET `zone:blr-central` geometry”.
2. The request hits any Tile38 node that accepts writes (in Swiggy’s design, there is no single leader).
3. **Pre-command hook** publishes the write as a message to Kafka **before** applying it locally.
4. The node applies the write to its in-memory index and appends it to its local AOF (Tile38 behavior).
5. All other Tile38 clones consume the Kafka topic and apply the same write, converging eventually.

💭 Assumption / hypothetical: A Kafka message could be shaped like:

```json
{
  "op": "SET",
  "collection": "zones",
  "id": "zone:blr-central",
  "geojson": { "type": "Polygon", "coordinates": [[[77.58,12.96],[77.62,12.96],[77.62,12.99],[77.58,12.99],[77.58,12.96]]] },
  "ts": 1764410000
}
```

### 4.2 Read/query path (nearby + zone membership)

1. User opens the app; backend has user location \((12.9750, 77.6000)\).
2. Querying service talks to its **local Tile38 sidecar** over Redis protocol.
3. It issues:
   - “Find nearest restaurants within 3 km” (nearby query).
   - “Which service zone contains this point?” (point-in-polygon / contains).
4. Tile38 returns IDs + distances (nearby) and/or matching zones (within/contains).
5. The backend uses these results to:
   - filter restaurants by deliverability and distance,
   - decide which message to show for unserviceable locations,
   - compute counts (“how many delivery partners in this polygon?”).

### 4.3 Sequence diagram (serviceability check)

```mermaid
sequenceDiagram
  participant App as App
  participant Svc as QueryingService
  participant T38 as Tile38Sidecar
  App->>Svc: Open app (lat,lng)
  Svc->>T38: Query: which zone contains point?
  T38-->>Svc: zone:blr-central
  Svc-->>App: Response: serviceable=true
```

## 5. Deep dive — internals

### 5.1 Why “2D data” breaks naive databases
In simple terms: A B-tree index works great for 1D ordering, but “nearby in 2D” is not a single sorted order—you need an index that preserves locality.

🧠 Engineering knowledge:
- A B-tree on latitude alone cannot answer “within radius” because longitude matters.
- You can map 2D → 1D (geohash / space-filling curve), but then you must handle boundary cases and multiple ranges.
- Spatial indexes solve “candidate generation” efficiently so exact geometry checks run on a tiny set.

ASCII sketch (why “scan all points” fails):

```
User ● wants restaurants within radius r.
If you store 100M points and scan: O(100M) distance computations.
With spatial index: check only nearby cells / tree nodes.
```

### 5.2 Tile38 mental model (collections, objects, geo queries)
In simple terms: Tile38 stores geo objects (points/polygons) keyed by IDs and supports geo query commands like nearby, within, and intersects.

🧠 Engineering knowledge (high-level commands; exact syntax varies by object type):

- Write a point: `SET restaurants rest:123 POINT 12.9716 77.5946`
- Write a polygon: `SET zones zone:blr-central OBJECT { ...GeoJSON... }`
- Nearby query: `NEARBY restaurants POINT 12.9750 77.6000 3000` (meters)
- Within polygon: `WITHIN restaurants OBJECT { ...polygon... }`
- Intersects: `INTERSECTS zones OBJECT { ...polygon... }`

Worked example (pseudo-RESP interaction):

```
> NEARBY restaurants POINT 12.9750 77.6000 3000 COUNT 3
< [
    {"id":"rest:777","dist_m":450},
    {"id":"rest:123","dist_m":820},
    {"id":"rest:555","dist_m":1200}
  ]
```

### 5.3 Inside a “nearby” query (what work is actually done)
In simple terms: A nearby query is “index lookup → candidate set → exact distance sort/filter”.

🧠 Engineering knowledge (typical steps in spatial query engines):

1. **Index lookup**: find index cells/nodes that overlap the search circle.
2. **Candidate fetch**: retrieve object IDs from those cells/nodes.
3. **Exact math**: compute great-circle distance (or planar approximation) for candidates.
4. **Filter + sort**: keep those within radius, order by distance, apply count/limit.

💭 Assumption / hypothetical: If the circle overlaps 12 cells and each cell has ~200 restaurants, candidate set is ~2400, not 100M.

### 5.4 Point-in-polygon at scale (contains queries)
In simple terms: The expensive part is not one point-in-polygon check—it’s doing it against “many polygons” fast.

🧠 Engineering knowledge:
- Use a spatial index on polygons too (store each polygon’s bounding box/cells).
- For a point query, fetch only polygons whose bounding boxes/cells contain the point.
- Then run exact point-in-polygon on that small candidate list.

Worked example:

| Step | Operation | Result |
|---|---|---|
| 1 | Map point \((12.9750, 77.6000)\) to cells | cell set `{c1,c2}` |
| 2 | Fetch polygons indexed in `{c1,c2}` | `{zone:A, zone:B}` |
| 3 | Exact point-in-polygon | point in `zone:A` only |

### 5.5 AOF persistence and why cold start is slow
In simple terms: With AOF, every write is appended to a log; on restart, you must replay the whole log to rebuild the in-memory indexes.

📄 From the source: Tile38 uses AOF. On startup it replays operations to load data into memory; huge datasets make this time-consuming. Swiggy accepts this limitation.

💭 Assumption / hypothetical (back-of-envelope): If you have 100M points and each AOF entry averages 60 bytes compressed-on-disk (very rough), that’s 6 GB. Replaying 6 GB with parsing + index builds can take minutes to tens of minutes depending on CPU/disk.

ASCII sketch (what “replay” does):

```
        (disk)                           (CPU)                      (RAM)
 AOF file (SET/DEL ops)  -->  parse operations in order  -->  apply + rebuild spatial index
```

Worked example (why deletes/overwrites still cost on restart):

| AOF ops (in order) | Final state after replay |
|---|---|
| `SET rest:1 POINT ...` | `rest:1` exists |
| `SET rest:1 POINT ...` (update) | only latest coordinates matter |
| `DEL rest:1` | `rest:1` removed |
| `SET rest:2 POINT ...` | `rest:2` exists |

Even though the final state is small, replay must still process every op to arrive there.

### 5.6 Why “sidecar Tile38” reduces latency
In simple terms: If your service calls a geo DB over the network, the network round-trip can dominate a 1–2 ms target. Sidecar makes it local.

📄 From the source: They ship Tile38 as a sidecar to the querying service to reduce client-side latency.

🧠 Engineering knowledge:
- On-host TCP loopback is usually much faster and more predictable than cross-node traffic.
- Sidecar also simplifies service discovery: query service always talks to `localhost`.

Mermaid sketch (remote vs sidecar):

```mermaid
flowchart LR
  S["Querying service"] -->|"localhost: Tile38 (sidecar)"| L["Tile38"]
  S -->|"cluster network: Tile38 (remote)"| R["Tile38"]
```

💭 Assumption / hypothetical latency budget breakdown:

| Component | Remote DB (cross-node) | Sidecar (same pod/host) |
|---|---:|---:|
| Network RTT | 0.3–2.0 ms | 0.02–0.2 ms |
| Serialization + syscalls | 0.05–0.3 ms | 0.05–0.3 ms |
| Tile38 compute | 0.2–1.0 ms | 0.2–1.0 ms |
| **Total** | **0.55–3.3 ms** | **0.27–1.5 ms** |

This is why a sidecar can be the difference between “often hits 1–2 ms” and “often misses it”, even if the DB compute is identical.

### 5.7 Availability design space (and why Kafka-backed clones were picked)
In simple terms: You can get “always-on reads” either by having a leader with failover, or by having many identical replicas that all apply the same write log.

📄 From the source: They evaluate and reject/avoid several options:

- **Sentinel**: adds monitor infra and monitor-availability concerns.
- **Ringpop**: unmaintained + chatty gossip.
- **IMDG**: adds another stack component.
- **Raft/etcd**: strong consistency reduces availability; also deployment changes.

📄 From the source: They select **Kafka-backed masterless clones** with a modified Tile38 “pre command hook” publishing to Kafka before each write; all clones consume and update themselves, eventual consistency, high availability.

Mermaid sketch (replication mechanics):

```mermaid
flowchart LR
  C1["Tile38 clone A"] -->|"publish write (pre-hook)"| K["Kafka topic"]
  K -->|"consume and apply"| C1
  K -->|"consume and apply"| C2["Tile38 clone B"]
  K -->|"consume and apply"| C3["Tile38 clone C"]
```

Operational nuance (why “pre” matters):

- If you publish **after** applying locally and crash in-between, other clones may miss the write.
- Publishing **before** applying can still fail (Kafka publish fails) and must be handled (retry/idempotency).

💭 Assumption / hypothetical: A safer pattern is “publish to Kafka with a unique write-id → apply locally only after publish success → clones apply idempotently by write-id”.

### 5.8 Durability in Kubernetes: S3 AOF + Kafka catch-up
In simple terms: S3 provides a “baseline snapshot” (AOF) for bootstrapping; Kafka fills the “recent updates” gap since that snapshot.

📄 From the source:
- Upload AOF to S3 every **30 minutes**.
- Pre-start hook downloads latest AOF before Tile38 starts.
- Kafka retention > 30 minutes and consumers start at **earliest** so nodes reprocess messages to catch up.

Timeline sketch:

```
t0      t0+30m      t0+60m
|--------|-----------|
 AOF upload         AOF upload

Node restarts at t0+58m:
1) downloads AOF from t0+30m (stale by 28m)
2) replays Kafka from earliest retained offset
3) catches up to current state
```

🧠 Engineering knowledge:
- This is similar to “checkpoint + log replay” in databases and stream processors.
- Key correctness condition: Kafka must retain all writes since the last uploaded AOF.

### 5.9 What the missing benchmark table likely implied (and how to reason without it)
In simple terms: The blog claims promising results but the cached text is missing the actual numbers, so you must reason about what’s plausible and what you’d test.

📄 From the source: They expected 1–2 ms latency and tested two indexes (100M points; millions of polygons). They say results were promising on a single core, but exact figures are missing from the cached source.

🧠 Engineering knowledge:
- 1–2 ms per query is plausible for in-memory geo indexes with small candidate sets, especially with sidecar deployment.
- But p99 latency depends on candidate explosion (dense areas), polygon complexity, GC pauses, and CPU contention.

What you’d measure in production:

- Query mix breakdown (NEARBY vs WITHIN vs INTERSECTS).
- p50/p95/p99 latency per query type.
- Candidate set sizes and “cells touched”.
- CPU per query and memory/GC behavior.

Table (what to test, and what it tells you):

| Test / metric | Why it matters for 1–2 ms | Typical “gotcha” |
|---|---|---|
| Candidate count distribution | Predicts compute cost and p99 tails | Dense regions blow up candidates |
| Polygon vertex count | Drives point-in-polygon/intersection cost | Complex boundaries create CPU spikes |
| Per-partition consumer lag (Kafka) | Measures replica staleness window | Lag spikes during deploys/incidents |
| Cold-start restore time | Determines rollout safety and MTTR | AOF grows without compaction |
| RSS / heap / GC pause | In-memory index stability | GC pauses show up as p99 latency |

Worked example (candidate explosion → latency tail):

| Scenario | Cells touched | Candidates | Exact distance checks | Likely effect |
|---|---:|---:|---:|---|
| Sparse suburb | 12 | 2,400 | 2,400 | Fits in 1–2 ms comfortably |
| Dense downtown | 40 | 60,000 | 60,000 | p99 increases unless optimized/sharded |

## 6. Scaling & performance math

All numbers here are 💭 Assumption / hypothetical unless explicitly stated in the source.

### 6.1 Memory sizing for “hundreds of millions of points”

📄 From the source: dataset expected to be **hundreds of millions of points**.

💭 Assumption / hypothetical:
- \(N = 300\,\text{M}\) points (restaurants, users, etc.).
- Per point in an in-memory index: 32–80 bytes (ID pointer + coordinates + index overhead), depending on implementation.

Estimated memory:

- Low: \(300\text{M} \times 32 \approx 9.6\text{ GB}\)
- High: \(300\text{M} \times 80 \approx 24\text{ GB}\)

Takeaway: You’re likely in “large-memory node” territory, and replication multiplies cost by number of clones.

### 6.2 Kafka write throughput requirements

📄 From the source: write latency increases marginally because each write publishes to Kafka; acceptable since read-heavy.

💭 Assumption / hypothetical:
- Write rate \(W = 5{,}000\) writes/sec (zone changes + restaurant updates + DP location updates; real number unknown).
- Message size \(S = 200\) bytes average (compact command representation).

Bandwidth: \(W \times S = 1{,}000{,}000\) bytes/sec ≈ 1 MB/s (easy).

But the hard part is not bandwidth—it’s:
- ordering and partitioning (single partition gives total order but caps throughput),
- consumer lag and catch-up time,
- backpressure when a clone is slow.

### 6.3 Cold start time: AOF replay + Kafka catch-up

📄 From the source: AOF replay is time-consuming at huge scale; they accept this limitation.

💭 Assumption / hypothetical:
- AOF size 10 GB.
- Replay+index build effective throughput 200 MB/s (CPU + parsing + memory writes).

Replay time \(\approx 10\,\text{GB} / 200\,\text{MB/s} = 50\,\text{s}\) (best-case). In practice, could be minutes if CPU-bound or if polygons are heavy.

Kafka catch-up depends on retained write volume since last AOF upload (≤ 30 minutes by design).

### 6.4 What changes at 10× / 100×?

- **10× more points**: memory becomes the first wall; you may need sharding (multiple Tile38 instances by region/cell) rather than just more replicas.
- **100× more writes**: Kafka partitioning and clone apply throughput become bottlenecks; you may need write batching or reduce write frequency (e.g., compress GPS trace updates).
- **More complex polygons**: point-in-polygon and intersects cost rises; you may need polygon simplification or hierarchical zone indexing.

## 7. Design decisions & alternatives

### 7.1 Why Tile38 vs S2/H3 libraries

📄 From the source: S2/H3 are libraries; Tile38 is a database with persistence and replication and Redis-protocol compatibility.

Comparison:

| Option | Pros | Cons | When you’d choose it |
|---|---|---|---|
| Tile38 (DB) | Turnkey geo queries, AOF persistence, replication, Redis clients, fast in-memory reads | Cold start via AOF replay, in-memory cost, operational tuning | When you want “geo DB now” and can accept eventual consistency + memory cost |
| S2/H3 (library) | Very flexible, can embed in services, control over data model | You must build persistence, sharding, HA, failover, tooling | When you already have a strong storage platform and want custom geo indexing |

### 7.2 PostGIS / PostgreSQL (why they avoided it)

📄 From the source: PostGIS exists, but they chose not to use Postgres due to earlier experience; vacuuming was “not very favourable”.

🧠 Engineering knowledge:
- PostGIS can do many geo queries with GiST/SP-GiST indexes.
- Operational complexity comes from autovacuum tuning, bloat, and heavy-update workloads.

### 7.3 Other plausible alternatives (not in source, for completeness)

🧠 Engineering knowledge:

| Alternative | Notes | Tradeoff vs Tile38 |
|---|---|---|
| Elasticsearch `geo_point` / `geo_shape` | Supports distance queries and shapes | Great search stack, but geo_shape performance can vary; operational overhead |
| Redis GEO | Simple radius queries | Limited shapes (no rich polygons/intersects) |
| MongoDB 2dsphere | Built-in geo queries | Latency/scale depends on workload; may not hit 1–2 ms targets |
| Custom sharded geo service (S2/H3 + RocksDB) | Full control | Highest build+ops cost; best for extreme scale and custom needs |

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| One Tile38 clone down | Health checks, query errors | Reduced capacity; reads routed to other clones | Restart pod; bootstrap from S3 AOF + Kafka replay | Run multiple clones; readiness gates until catch-up complete |
| Kafka unavailable | Producer publish errors, consumer lag metrics | Writes stall (if publish is required); replicas stop converging | Restore Kafka; retry publishes; clones resume consuming | Multi-AZ Kafka, retries, alerting on publish failures |
| S3 upload fails for AOF | Missing periodic uploads | Longer recovery time; more Kafka replay needed after restart | Retry upload; keep last-good snapshot | Monitor snapshot age; redundant upload jobs |
| S3 download fails on startup | Startup hook errors | Node can’t rebuild baseline state | Retry; fallback to older AOF; or block readiness | Validate credentials/network; exponential backoff |
| Consumer offset misconfigured | Wrong offsets, missing backfill | Replica starts with stale data | Reset offsets and replay | Automate “earliest on bootstrap” only; then resume committed offsets |
| Hot partition / dense region | Elevated p99 latency | Users in dense areas see slow results | Scale out; shard by region/cell | Track candidate set sizes; adaptive cell resolution |
| AOF corruption | Failed replay | Node fails to start or loads wrong state | Restore from prior snapshot; replay Kafka | Checksums; upload verified snapshots; test restore regularly |
| Divergent replicas (eventual consistency window) | Replica mismatch checks | Inconsistent answers across nodes | Rebuild replica; replay from Kafka | Idempotent writes, deterministic apply order, periodic reconciliation |

## 9. Critical evaluation

Strengths:
- **Lean stack**: Tile38 + Kafka + S3 (all common building blocks).
- **Availability-first**: losing a node doesn’t take the system down.
- **Low latency path** via sidecar and in-memory indexing.

Weaknesses / hidden assumptions:
- **Eventual consistency** may be surprising for “serviceability” if zones change quickly (rare per source, but still).
- **Kafka as replication backbone** means Kafka incidents can become geo-platform incidents.
- **Cold start time** can be painful at very large AOF sizes; operationally, rolling deployments must be planned carefully.
- **Write ordering / partitioning** details matter a lot (not discussed in the source): you need deterministic ordering for updates to the same object.

Improvements you might add:
- A real **snapshot format** (compacted state) instead of only AOF, to shrink restore times.
- **Sharding by geography** (multiple Tile38 instances keyed by S2/H3 region) to limit per-node memory.
- **Exactly-once-ish apply** via write IDs + idempotent consumers, to avoid duplicates when consumers restart from earliest.

## 10. Interview angle (Staff / Principal)

### How to present this design
Start with requirements (geo query primitives + 1–2 ms + hundreds of millions points + availability-first), then describe the chosen building blocks:

- Tile38 for in-memory geo queries.
- Sidecar deployment for latency.
- Kafka-backed replication for availability without a leader.
- S3 AOF snapshots + Kafka replay for durability on ephemeral disks.

### Follow-up questions (with model answers)

1) **Q: Why not strong consistency with Raft?**  
<details><summary>Answer</summary>
📄 From the source: They prioritized availability over consistency because updates are rare for Type I/II. 🧠 Engineering knowledge: Raft will reject writes or reduce availability under partitions and adds operational complexity; eventual consistency is acceptable for read-heavy, rarely-updated zones.
</details>

2) **Q: How do you prevent replicas from applying writes in different orders?**  
<details><summary>Answer</summary>
Use Kafka ordering guarantees: ensure updates for the same key go to the same partition (e.g., partition by object ID). Consumers must apply in offset order. If multiple partitions exist, cross-key order is not guaranteed, but that’s usually fine if keys are independent.
</details>

3) **Q: What happens if a node restarts and replays from earliest—won’t it duplicate writes?**  
<details><summary>Answer</summary>
Yes, duplicates can occur. You design writes to be idempotent (SET overwrites, DEL is safe), and/or attach unique operation IDs and dedupe on apply. The source explicitly accepts reprocessing as low cost.
</details>

4) **Q: What’s the biggest scaling bottleneck?**  
<details><summary>Answer</summary>
Memory and cold-start rebuild time. Hundreds of millions of points implies tens of GB RAM. AOF replay time grows with dataset size. At some scale you must shard by geography and use snapshots/compaction.
</details>

5) **Q: How do you validate correctness in an eventually consistent geo system?**  
<details><summary>Answer</summary>
Run periodic reconciliation: sample queries against multiple clones and compare outputs, track replication lag, and validate that applying the same write stream leads to identical state hashes per shard.
</details>

Common mistakes to call out:
- Treating “eventual consistency” as free without measuring divergence windows.
- Ignoring cold-start time (replay and catch-up) in deployment plans.
- Not thinking through Kafka partitioning and per-key ordering.

## 11. Key insights & reusable patterns

- **Checkpoint + log replay**: S3 AOF acts like a checkpoint; Kafka is the replay log.
- **Availability-first through replication fan-out**: masterless clones keep reads alive through failures.
- **Sidecar for latency**: colocate the latency-critical dependency with the caller.
- **Pick databases for what they give you operationally**, not just their query features (Tile38 vs libraries).

## 12. Common misconceptions

- “Geo queries are just math.”  
They are mostly an **indexing + systems** problem (candidate selection, memory, replication, durability).

- “Eventual consistency is always okay for geo.”  
It depends. If zones change frequently, stale results can break UX or compliance requirements.

- “AOF means durability is solved.”  
Not if your disk is ephemeral; you still need external persistence and restore automation.

## 13. Revision cheat sheet

- **Queries**: within polygon, polygon contains point, nearby radius/NN, polygon intersects.
- **Data types**: Type I (static), Type II (static geo + time active), Type III (shape changes).
- **Tile38**: in-memory geo DB, Redis protocol, AOF persistence, supports geo queries.
- **HA chosen**: Kafka-backed masterless clones (eventual consistency).
- **Durability**: upload AOF to S3 every 30 min; download on startup; replay Kafka from earliest retained offset.
- **Latency trick**: sidecar Tile38 next to querying service.

## 14. Self-test questions

1) Why do geo workloads often need specialized indexes instead of a simple B-tree?
<details><summary>Answer</summary>
Because “nearby in 2D” isn’t a single total order. Spatial indexes preserve locality so queries touch a small candidate set instead of scanning all points.
</details>

2) In the Swiggy design, what are the distinct roles of S3 and Kafka?
<details><summary>Answer</summary>
S3 stores periodic AOF snapshots for bootstrapping after restart. Kafka stores the stream of writes for replication and catch-up after restoring a potentially stale snapshot.
</details>

3) What non-functional requirement drove the choice away from Raft/etcd?
<details><summary>Answer</summary>
Availability-first: Raft optimizes for strong consistency and can sacrifice availability under partitions; Swiggy’s use cases had rare updates and tolerated eventual consistency.
</details>

4) Why does a pre-command hook matter in a masterless replication design?
<details><summary>Answer</summary>
It reduces the risk of “local apply but failed publish” which would diverge replicas. Publishing before apply makes the write stream the primary replication path.
</details>

5) What is the main operational risk of AOF replay at “hundreds of millions of points” scale?
<details><summary>Answer</summary>
Cold start time becomes large (minutes+) and rolling deployments can become slow or risky; you may need snapshots/compaction or sharding.
</details>

6) Give one reason sidecars help meet a 1–2 ms latency budget.
<details><summary>Answer</summary>
They remove cross-node network hops; loopback communication is faster and more predictable, keeping the geo query dependency within the same host/pod boundary.
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Intro / premise | Swiggy needs a geo platform to answer “near me” questions at scale | 📰 + §2 |
| Tech focus list | Platform for geo queries + design decisions + tech eval | 📰 + §§3–7 |
| Q1 use cases | Customers in same complex; DPs in area; serviceability; restaurants near | 📰 + §2 |
| Q1 translated queries | within polygon; polygon contains point; nearby; polygon intersection | 📰 + §2, §4, §13 |
| Q2 data types | Type I static; Type II time-active; Type III shape changes | 📰 + §2, §12 |
| Q3: why not typical DBs | Geo is 2D; PostGIS exists but they avoided Postgres due to vacuum | 📰 + §7.2, §5.1 |
| Candidates | S2, H3, Tile38 | 📰 + §7.1 |
| Takeaway: libs vs DB | S2/H3 are libraries; Tile38 is standalone DB with persistence/replication | 📰 + §7.1 |
| Takeaway: Go S2 WIP | Go version of S2 was WIP; they were on Go stack | 📰 (tool eval) |
| Takeaway: geofencing | Tile38 has geofencing out of the box | 📰 + Keywords |
| Choice | They choose Tile38 | 📰 + TL;DR |
| Q4: availability vs consistency | Updates are rare for Type I/II; prioritize availability | 📰 + §8, §10 |
| Q4: scale | Expect hundreds of millions of points | 📰 + §6.1 |
| Q4: performance target | Expect 1–2 ms latency | 📰 + TL;DR, §6, §5.6 |
| Q4: durability | Cannot afford data loss | 📰 + §5.8 |
| Q5: AOF persistence | Tile38 uses AOF; replay on startup; slow for huge DB; accepted | 📰 + §5.5 |
| Q5: performance experiment setup | Index1 ~100M points; Index2 millions polygons with ~20 points | 📰 + §5.9 |
| Q5: benchmark results | “Results were as follows (single core)” but numbers missing in cached text | Access notes + §5.9 |
| Q5: sidecar optimization | Ship Tile38 as sidecar to reduce client latency | 📰 + §5.6 |
| Q5: HA options | Sentinel, Ringpop, IMDG, Raft/etcd, Kafka masterless clones | 📰 + §5.7 |
| Selected HA | Kafka-backed masterless clones with pre-command hook | 📰 + §5.7 |
| Tradeoff | Higher write latency due to Kafka publish; acceptable for read-heavy | 📰 + §6.2 |
| K8s ephemeral disk problem | Disk ephemeral; state not transferred between restarts | 📰 + §1.6, §5.8 |
| Durability solution | Periodic AOF upload to S3; pre-start download | 📰 + §5.8 |
| Staleness fix | Kafka retention > 30 min; set consumer offset earliest on startup | 📰 + §5.8 |
| Q6 conclusion | Final platform empowers systems; meets requirements “for now” | 📰 + §3 |

## References

- 📄 From the source: Swiggy Bytes — “Running Geo Queries At Scale” (Tejeshwar Singh, 2020-09-15). See `> Source` link above (original Medium-hosted; read via Freedium mirror in cached text).
