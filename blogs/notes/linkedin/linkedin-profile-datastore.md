# Upscaling LinkedIn's Profile Datastore While Reducing Costs — Explained

> **Source:** [Upscaling LinkedIn's Profile Datastore While Reducing Costs](https://www.linkedin.com/blog/engineering/data-management/upscaling-profile-datastore-while-reducing-costs) · LinkedIn · Estella Pham, Guanlin Lu · May 9, 2023
> **Concept:** 05-databases-storage-and-caching
> **Related sources used:** none
> **Access notes:** fetched directly (local cache); images not captured, diagrams recreated from text
> **Reading time:** ~45 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: At peak, LinkedIn serves **over 4.8 million member profiles per second**, and the number of requests to storage infrastructure **doubles every year**. Historically, LinkedIn solved latency/throughput/cost issues by migrating the profile datastore from **Oracle** to **Espresso** (LinkedIn’s “open-source document platform”, per the post) and by **adding more nodes** as demand grew.

📄 From the source: That “scale by adding nodes” strategy eventually hit limits. Some shared components in Espresso became bottlenecks, and increasing their capacity would require “substantial engineering investment”. LinkedIn needed a way to **keep scaling reads** without re-engineering Espresso’s core.

📄 From the source: Profile traffic is extremely read-heavy: **>99% reads** and **<1% writes**. That made caching an obvious candidate. LinkedIn had previously tried a centralized **memcached** read cache between the Profile application and the database, but it “did not work well” due to:
- Performance degradation during cache expansion
- Node replacement pain
- Cache warmup problems
- Challenging maintenance

📄 From the source: After migrating to Espresso (in **2014**), LinkedIn removed the read cache because Espresso’s built-in scalability/latency was good enough. They scaled the Espresso-backed profile datastore to support **>1.4 million QPS** at peak by expanding the Espresso cluster and the Profile backend application together.

📄 From the source: But profile reads still had two expensive steps:
- **Fetching** the profile document from Espresso storage nodes.
- **Deserializing** it from **Avro binary** into a document.

📄 From the source: Profiles are stored in Espresso in **Avro binary format**, and the document schema **evolves** over time. Every update increments a **schema version**. Reads and writes flow through several components:
- On **update**, the Profile backend serializes changes to Avro binary and persists to Espresso.
- On **view**, the Profile frontend calls the Profile backend, which fetches from Espresso and deserializes Avro to return to the frontend.

📄 From the source: Espresso has **routers** and **storage nodes**. A router acts like a proxy: it uses the record’s unique identifier to determine which partition holds the profile and forwards the request to the right storage node. Each router has a local **off-heap cache (OHC)** with a **Window Tiny-LFU** eviction policy.

📄 From the source: OHC is good for “hot keys”, but for profile reads it had **low hit rate** for two reasons:
- It is **local** to a router, so each router only sees the subset of traffic routed to it.
- Profile requests use **projection** (request only some fields), which creates many “shapes” of the same profile and reduces reuse.

📄 From the source: LinkedIn already uses **Couchbase** internally as a distributed key-value cache. They chose it over memcached because (as the post describes) Couchbase provides:
- Data persistence across server restarts
- Replication, so a node can fail and documents remain available
- Dynamic scalability (add/remove nodes with no downtime)

📄 From the source: LinkedIn introduced **Couchbase as a centralized storage-tier cache** to scale reads. This produced:
- **>99% cache hit rate**
- **>60% reduction** in tail latency
- **~10% annual** reduction in cost to serve

📄 From the source: The big constraint: for “upscaling”, the cache must work **independently** from the source of truth (SOT) and must **not fall back** to the SOT when the cache fails. That is unusual: many caches rely on the database as a fallback. LinkedIn enforced this by following three design principles:
1. Guaranteed resilience against any Couchbase failures
2. All-time cached data availability
3. A strict SLO on data divergence between Espresso (SOT) and Couchbase (cache)

📄 From the source: To achieve resilience (principle 1), they added guardrails:
- **Router-side health monitor**: every Espresso router tracks exception rate per Couchbase bucket. If a bucket becomes unhealthy (exception rate exceeds threshold), the router stops dispatching new requests to that bucket. This prevents requests piling up in the router heap, causing timeouts and taking routers down.
- **3 replicas + leader-then-follower reads**: for profile data in Couchbase, they keep **3 replicas** (a leader replica + 2 follower replicas). Requests are fulfilled by the leader; if it fails, the router fetches from a follower.
- **Retry eligible failures on a different router**: failures are categorized as (a) router issue, (b) networking issue, (c) Couchbase server-side issue. For (a) and (b), the router retries on a different router, assuming localized/transient issues.

📄 From the source: For all-time availability (principle 2), they chose to cache the **entire profile dataset in every data center**, so that a datacenter traffic failover still has warm cache locally. This was feasible because profiles are small: **P95 < 24 KB**.

📄 From the source: They did **not** use infinite TTL. An infinite TTL makes it easy to “have everything everywhere forever”, but it can cause permanent divergence. Example given: **missing deletes** (a delete happens in Espresso but the delete event is lost before reaching Couchbase). They call out a plausible cause: a **Kafka** outage causes some events to fall off the retention window before being consumed by the cache updater.

📄 From the source: Instead, they set a **finite TTL** for cached records so stale/incorrect entries eventually expire and get purged. To prevent the cache from going cold or drifting too far, they periodically **bootstrap** Couchbase. The bootstrapping period is set to be **within the TTL**, guaranteeing that records that exist in Espresso won’t expire in Couchbase before the next bootstrap refresh.

📄 From the source: For divergence prevention (principle 3), they focused on races between multiple writers to the same Couchbase key: Espresso routers, the bootstrapper, and the updater. They prevent stale overwrites by ordering updates using a logical timestamp called **System Change Number (SCN)**:
- Espresso storage engine produces an SCN per committed database row.
- It persists SCNs to the **binlog**.
- SCNs reflect commit order *within* a data center/cluster/database/partition.

📄 From the source: All Couchbase updates follow **Last-Writer-Wins (LWW)** by SCN: for a given key, the record with the **largest SCN** replaces the existing record. Deletes are represented by **tombstones** (upsert a special record that contains only SCN) rather than hard deletes. Tombstones are purged by the same TTL policy as normal records.

📄 From the source: The system also compares SCNs when reads miss: if a router reads from Espresso storage node and sees SCN \(\ge\) the cache record’s SCN, it updates Couchbase with the storage node’s response. The post says this helps handle:
- Cache misses due to expired TTL
- Reads requesting higher document schema versions

📄 From the source: They use Couchbase **Compare-And-Swap (CAS)** for concurrent modifications. CAS detects if a record changed since it was read; if so, they retry the update. CAS is described as representing the current record state and changing on every modification.

📄 From the source: They ended with a **hybrid cache strategy**: keep router-local OHC for hot keys, and use Couchbase for reads not satisfied by OHC. Espresso router owns the decision of where to serve the read: OHC vs Couchbase vs storage node. Applications control caching through an HTTP header called the **staleness bound header**:
- Apps can enable/disable cache.
- Apps can set staleness tolerance per request.

📄 From the source: Importantly, the cached item in Couchbase is a **full HTTP response** containing the Espresso response with the profile in **Avro/binary** form.

📄 From the source: When they moved to caching full profiles (not projections), they had to relocate two features:
- **Projection**: Instead of caching every projected variant (too many permutations), they cache the **full profile** and apply projection later.
- **Schema upconversion**: Previously, Espresso storage nodes performed schema upconversion. After introducing Couchbase, Espresso returns the document “as written”, so the Profile backend became responsible for upconversion.

📄 From the source: The Profile backend changes included:
- **Schema upconversion moved to the app**: before, the Profile backend sent an Espresso read with HTTP `accept-type` set to the latest schema version (e.g., 55) so Espresso returned that version. After, Profile backend sets `accept-type` to **0** to tell Espresso to return data as written, then upgrades it itself (example: from version 55 to 70).
- **Projection moved to the app**: Profile backend applies projection on the full binary before deserializing and returning to the client.
- **Dynamic schema fetching**: previously schemas were cached statically on startup and didn’t change at runtime. Now, due to canary deployments where some instances write newer schemas (e.g., 70) while others run older code (latest configured schema 69), the backend must fetch missing schemas from the schema registry on demand.
- **Pegasus datum reader optimization**: they introduced a new datum reader that converts Avro/binary directly into a **DataMap**, bypassing an intermediate **GenericRecord** step. This offset performance costs added by moving upconversion/projection to the backend.

📄 From the source: Performance results:
- Tail latencies improved significantly. For “multi get” requests (dominant), **P99** latency dropped **60.73%** (31.6 ms → 12.41 ms) and **P99.9** dropped **63.66%** (66.87 ms → 24.3 ms). For “single get”, improvements were smaller (P99 4.184 ms → 3.984 ms, P99.9 25.64 ms → 15.15 ms).
- Couchbase cache hit rate reached **~99%** (figure).
- Pegasus datum reader reduced per-record deserialization time; e.g., P95 dropped **34.1%** (477.05 µs → 314.4 µs) and P99 dropped **37.4%** (729.25 µs → 456.25 µs). (The post also reports P99.9 1080 µs → 777.15 µs, a 28.0% reduction.)

📄 From the source: Cost results:
- With the hybrid cache tier, they reduced Espresso storage nodes by **90%**.
- They added costs for Couchbase clusters, Samza bootstrapper/updater jobs, and extra Profile backend compute (they mention setting a max **30% buffer**).
- Conservatively, they estimate **~10% annual savings** on costs to serve profile requests.

📄 From the source: The project took “over 1.5 years” and involved multiple teams (Espresso dev/SRE, Couchbase team, Identity Platform, Samza, Identity SRE). They conclude the design met the goals: support a growing member base, upscale the datastore, lower cost, and avoid negative performance/member impact.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
| --- | --- |
| Espresso | 📄 From the source: LinkedIn’s “open-source document platform” used as the profile datastore; it has routers and storage nodes and stores profile docs in Avro binary. |
| Profile frontend / backend | 📄 From the source: Applications in the profile request path, frontend calls backend, backend reads/writes to Espresso and returns responses. |
| Router | 📄 From the source: Espresso proxy that routes requests to the right partition/storage node and hosts a local off-heap cache plus Couchbase client logic. |
| Storage node | 📄 From the source: Espresso node that stores profile partitions and serves reads/writes; it used to perform schema upconversion. |
| Off-heap cache (OHC) | 📄 From the source: A per-router cache stored outside the Java heap, used as a hot-key cache with Window Tiny-LFU eviction. |
| Window Tiny-LFU | 📄 From the source: An eviction policy used by OHC to retain frequently accessed keys; effective for hot keys but limited by router-local view. |
| Projection | 📄 From the source: Requesting only selected profile fields instead of the full document; increases “variants” and reduces cache reuse. |
| Couchbase | 📄 From the source: A distributed key-value store used at LinkedIn as a cache tier; chosen for persistence, replication, and online scaling. |
| Bucket | 📄 From the source: A Couchbase data container that routers monitor for health; routers stop sending traffic to unhealthy buckets. |
| Centralized storage-tier cache | 📄 From the source: Couchbase sits “in the storage layer”, abstracting caching internals away from application owners. |
| Source of truth (SOT) | 📄 From the source: Espresso is the authoritative datastore; Couchbase is a cache that must not rely on fallback reads to Espresso on cache failures. |
| SLO on divergence | 📄 From the source: A strict bound on how far cache state may diverge from Espresso state, enforced via TTL, bootstrap, and ordered updates. |
| TTL (Time-To-Live) | 📄 From the source: Finite expiration time on cached records to prevent permanent divergence (e.g., missing deletes). |
| Bootstrapper | 📄 From the source: A Samza job that periodically loads a snapshot (“bootstrap stream”) into Couchbase to refresh/repair cache state. |
| Updater | 📄 From the source: A Samza job that consumes nearline change events (“change capture stream”) and upserts them into Couchbase. |
| Samza | 📄 From the source: A stream processing framework used for the updater and bootstrapper jobs. |
| Brooklin | 📄 From the source: A change capture and bootstrap streaming system that provides Espresso change events and periodic snapshots to Samza jobs. |
| Nearline | 📄 From the source: Change propagation that is not strictly synchronous; leads to eventual consistency between Espresso and Couchbase. |
| Eventual consistency | 🧠 Engineering knowledge: A replication model where readers may observe stale data temporarily; the system converges given time and no new writes. |
| SCN (System Change Number) | 📄 From the source: A logical timestamp produced by Espresso storage engine per committed row and persisted in binlog; used to order cache updates. |
| Binlog | 📄 From the source: A log where Espresso persists committed row changes and SCNs, used as a source for change capture. |
| Last-Writer-Wins (LWW) | 📄 From the source: Conflict resolution policy where the update with the largest SCN replaces earlier cache state for the same key. |
| Tombstone | 📄 From the source: A delete marker upserted into Couchbase containing only SCN, used instead of hard deletes; TTL purges it eventually. |
| Compare-And-Swap (CAS) | 📄 From the source: Couchbase concurrency control token that changes on modifications; used to detect concurrent writes and retry safely. |
| Leader + followers replicas | 📄 From the source: 3 Couchbase replicas per key, served via leader-first reads with follower fallback on leader failure. |
| Health monitor | 📄 From the source: Router component that tracks bucket exception rate and disables routing to unhealthy buckets to avoid router overload. |
| Staleness bound header | 📄 From the source: An HTTP header that defines cache usage and allowed staleness for each request; Espresso uses it to pick OHC vs Couchbase vs storage. |
| Avro binary | 📄 From the source: Compact binary serialization format used to store profile docs; requires schemas to deserialize and handle evolution. |
| Writer schema / reader schema | 📄 From the source: The schema used when data was written vs the schema used by the application reading now; both are needed to deserialize across evolution. |
| Schema upconversion | 📄 From the source: Converting an older schema version record to the latest schema version; moved from Espresso storage nodes to Profile backend. |
| `accept-type` header | 📄 From the source: HTTP header used by Profile backend to tell Espresso which schema version to return (pre-Couchbase) or “as written” (set to 0). |
| Schema registry | 📄 From the source: Service where Avro schemas are registered; Profile backend fetches schemas dynamically during canary rollouts. |
| Canary | 📄 From the source: Small subset of backend instances running a new version first; can write a newer schema than other instances have cached. |
| Datum reader | 📄 From the source: Component used to deserialize Avro binary; switched to a more direct implementation for performance. |
| GenericRecord | 📄 From the source: Intermediate representation used by the older datum reader; removed in the Pegasus reader path. |
| DataMap | 📄 From the source: Map-like representation used to build a Profile document; the Pegasus reader converts Avro directly into it. |
| Pegasus datum reader | 📄 From the source: New datum reader that deserializes Avro/binary directly to DataMap, improving deserialization latency. |
| Multi get / single get | 📄 From the source: Reads with multiple keys vs one key; multi-get dominates and saw large tail-latency reductions. |
| Tail latency (P99/P99.9) | 🧠 Engineering knowledge: High-percentile latency measuring “slowest” requests; sensitive to queuing, outliers, and fanout. |

## TL;DR (5 bullets max)

- **LinkedIn scaled profile reads by inserting a Couchbase cache tier inside Espresso**, achieving **~99% hit rate**, **>60% tail-latency reduction**, and **~10% annual cost savings**.
- **The cache is “upscaling-grade”: it cannot fall back to Espresso on failures**, so routers enforce health guardrails and replicate cache data (leader + followers).
- **They prevent long-lived cache divergence with finite TTL + periodic bootstrap**, and prevent stale overwrites using **SCN-ordered LWW** plus **CAS** retries.
- **They cache full profiles (not projected variants)** and move projection + schema upconversion to the Profile backend, with a faster **Pegasus datum reader** to compensate.
- **Outcome:** Espresso storage nodes reduced by **90%** while keeping profile experience fast, even as traffic doubles yearly.

## 1. Prerequisites — concepts you need first

### Cache tiers, hit rate, and why \(99\%\) matters
**What it is:** A cache tier serves repeated reads from faster/cheaper storage than the source of truth. A **cache hit rate** is the fraction of reads served by cache.
**Why it matters here:** LinkedIn uses Couchbase to reduce load on Espresso storage nodes; with “no fallback”, high hit rate is critical.
**How it works (tiny example):** If Espresso would otherwise handle 1,000,000 reads/s and cache hit rate is 99%, Espresso only sees 10,000 reads/s. If hit rate drops to 95%, Espresso sees 50,000 reads/s (5× more). The difference is what makes “upscaling” feasible.

### Tail latency percentiles (P99, P99.9) in fanout-heavy reads
**What it is:** P99 is the latency under which 99% of requests finish. P99.9 is stricter (only 0.1% can be slower).
**Why it matters here:** The blog reports large improvements at P99/P99.9 for multi-get reads, which dominate profile traffic.
**How it works (tiny example):** If a multi-get asks for 20 profiles, the overall latency often tracks the slowest sub-read. Cutting the number of slow storage-node reads via caching reduces those outliers, which is why tail latency drops more than median.

### Schema evolution and upconversion (writer vs reader schema)
**What it is:** Data is written with a **writer schema** (the schema version at the time). A future reader uses a **reader schema** (the version the app expects). **Upconversion** transforms older records to the newer view.
**Why it matters here:** Once Couchbase caches Avro “as written”, the Profile backend must upconvert before returning to clients.
**How it works (tiny example):** Suppose v55 wrote `{headline}` and v70 adds `{pronouns}`. Upconversion fills missing v70 fields with defaults while preserving existing data.

### TTL and tombstones for “eventually correct” deletions
**What it is:** TTL expires cache entries automatically. A **tombstone** is a delete marker stored like any other record.
**Why it matters here:** The post explicitly worries about missing deletes due to streaming outages; TTL + tombstones ensure the cache heals over time.
**How it works (tiny example):** If key `member:123` is deleted in Espresso but the delete event is lost, Couchbase might still serve it. With TTL=7 days (💭 example), the stale record disappears within a week even without seeing the delete.

### Logical timestamps (SCN) and Last-Writer-Wins ordering
**What it is:** A logical timestamp orders updates without relying on wall clocks. LWW picks the update with the greatest timestamp.
**Why it matters here:** Routers, bootstrapper, and updater all write to the same key; ordering prevents stale overwrites.
**How it works (tiny example):** Update A has SCN=100, update B has SCN=105. If A arrives late, LWW rejects it because 100 < 105.

### Optimistic concurrency with Compare-And-Swap (CAS)
**What it is:** CAS lets you say “write this update only if the record hasn’t changed since I last read it.”
**Why it matters here:** Multiple writers updating Couchbase concurrently would otherwise lose updates even with SCN ordering.
**How it works (tiny example):** Read record with CAS=7, compute new value, try write-if-CAS=7. If someone else updated it (CAS now 8), write fails and you retry with the new state.

### Leader + follower replicas and failover reads
**What it is:** Store multiple copies of data. Serve reads from a leader replica; fall back to a follower on leader failure.
**Why it matters here:** With “no fallback to SOT”, cache replicas must keep data available during failures.
**How it works (tiny example):** If leader node goes down, router retries the same key from follower replica and continues serving reads while the cluster heals.

## 2. The problem

- **Traffic growth and constraints**
  - 📄 From the source: LinkedIn serves **>4.8M profiles/s** at peak.
  - 📄 From the source: Storage request volume **doubles yearly**.
  - 📄 From the source: Profile access is **>99% reads**, so the bottleneck is read scaling.

- **Previous scaling strategy**
  - 📄 From the source: Migrate off Oracle → Espresso (2014) and scale by adding more Espresso nodes + backend instances.
  - 📄 From the source: Reached **>1.4M QPS** at peak in this model.

- **Why the old strategy broke**
  - 📄 From the source: Espresso has “shared components” that became strained; scaling them further would be a major engineering effort.
  - 📄 From the source: Router-local OHC was efficient for hot keys but had low hit rate due to routing locality and projection permutations.

- **Hard requirement (what makes this non-standard)**
  - 📄 From the source: For “upscaling”, the cache must operate **independently** and must **not fall back** to Espresso on failures.
  - 🧠 Engineering knowledge: This turns “cache failures” into “serving failures” unless the cache tier itself is made highly available and self-healing.

## 3. The solution at a glance

```mermaid
flowchart LR
  PF["Profile frontend"] --> PB["Profile backend"]
  PB --> R["Espresso router"]

  subgraph Router["Espresso router (per request)"]
    OHC["OHC (router-local)"]
    HM["Couchbase health monitor"]
  end

  R --> OHC
  R --> HM

  R -->|cache miss or too stale| CB["Couchbase cache tier<br/>(3 replicas: leader + 2 followers)"]
  R -->|cache miss| SN["Espresso storage nodes (SOT)"]

  SN --> R
  CB --> R
  R --> PB
  PB --> PF

  CC["Brooklin change capture stream"] --> SU["Samza cache updater"]
  BS["Brooklin bootstrap stream"] --> SB["Samza cache bootstrapper"]
  SU --> CB
  SB --> CB
```

📄 From the source: Espresso routers now implement a **hybrid cache**: they first try router-local OHC, then Couchbase, and only then hit Espresso storage nodes. Samza jobs continuously (nearline) update Couchbase from Espresso change streams and periodically refresh it via bootstrap, while SCN ordering + CAS prevent divergence from out-of-order or concurrent writes.

## 4. How it works — step by step

### Running example: member 123, schema v55 written, v70 expected

💭 Assumption / hypothetical: Member `123` updated their headline when schema was version **55**, producing SCN=**1001**. A newer backend expects schema **70** and the client asks for projection `{headline, positions}` with staleness bound “≤ 5 seconds”.

### Read flow (hybrid cache)

1. **Profile frontend → Profile backend:** request for member `123` with projection.
2. **Profile backend → Espresso router:** read request includes:
   - 📄 From the source: **staleness bound header** (enables cache + sets staleness tolerance).
   - 📄 From the source: `accept-type: 0` to request “as written” data from Espresso if needed.
3. **Router checks OHC:** if key exists and is not “too stale”, serve from OHC.
4. **Otherwise router queries Couchbase leader replica:** router first checks bucket health; if unhealthy, it stops dispatching to that bucket (guardrail).
5. **If Couchbase hit:** router returns the cached full HTTP response (Avro binary + SCN).
6. **If Couchbase miss:** router fetches from Espresso storage node (SOT), returns to backend, and **asynchronously upserts** that response into Couchbase (and potentially OHC) with SCN ordering + CAS.
7. **Profile backend applies projection + upconversion:**
   - Apply projection on the full binary response (per the post).
   - Fetch required schemas from schema registry if missing (canary scenario).
   - Upconvert v55 → v70 and return to client.

```mermaid
sequenceDiagram
  participant PF as Profile frontend
  participant PB as Profile backend
  participant ER as Espresso router
  participant OHC as OHC
  participant CB as Couchbase
  participant SN as Espresso storage node
  participant SR as Schema registry

  PF->>PB: GET /profile/123?projection=headline,positions
  PB->>ER: Read key=123, stalenessBound=5s, accept-type=0
  ER->>OHC: Lookup 123
  alt OHC hit and fresh
    OHC-->>ER: Avro bytes, SCN
  else OHC miss or stale
    ER->>CB: Get 123 from leader (if bucket healthy)
    alt Couchbase hit
      CB-->>ER: Cached HTTP response (Avro bytes, SCN)
    else Couchbase miss
      ER->>SN: Read 123 from SOT
      SN-->>ER: Avro bytes, SCN=1001
      ER-->>CB: Async upsert (LWW by SCN + CAS)
    end
  end
  ER-->>PB: Full Avro bytes (as written)
  PB->>SR: Fetch schema v55 and v70 if needed
  SR-->>PB: Schemas
  PB-->>PF: Project + upconvert response
```

### Write flow (Espresso → Couchbase nearline)

1. **Profile backend writes to Espresso:** serialize to Avro binary; Espresso commits and generates SCN.
2. **Espresso emits change events:** SCN is persisted in binlog and fed into Brooklin change capture.
3. **Samza updater consumes change capture:** upserts record into Couchbase (LWW ordering by SCN + CAS).
4. **Periodic Samza bootstrapper consumes snapshots:** refreshes/repairs the Couchbase dataset within TTL.

```mermaid
sequenceDiagram
  participant PB as Profile backend
  participant ER as Espresso router
  participant SN as Espresso storage node
  participant BC as Brooklin change capture
  participant BB as Brooklin bootstrap
  participant SU as Samza updater
  participant SB as Samza bootstrapper
  participant CB as Couchbase

  PB->>ER: Write key=123 (Avro)
  ER->>SN: Persist write
  SN-->>ER: Commit OK, SCN
  ER-->>PB: Success
  SN-->>BC: Emit change event with SCN
  SU->>BC: Consume nearline changes
  SU->>CB: Upsert with SCN (LWW + CAS)
  SB->>BB: Consume periodic snapshot
  SB->>CB: Bulk refresh within TTL window
```

## 5. Deep dive — internals

### Espresso request routing + router-local OHC

In simple terms: Espresso routers decide which storage node owns a profile key, and they keep a small router-local cache (OHC) for very hot keys.

📄 From the source: The router is a proxy that routes by unique identifier to the owning partition. Each router has an OHC with **Window Tiny-LFU** eviction.

Why OHC wasn’t enough for profiles (per the post):
- Router-local caching only sees a fraction of requests.
- Projection creates many variants of a response.

```mermaid
flowchart LR
  PB["Profile backend"] --> ER["Espresso router"]
  ER --> OHC["OHC (router-local)"]
  ER --> SN["Storage node (partition owner)"]
  SN --> ER --> PB
```

🧠 Engineering knowledge: “Off-heap” typically means the cache avoids GC pressure in the JVM. This helps latency, but capacity is still limited and locality hurts hit rate when traffic is spread across many routers.

### Couchbase as an “upscaling cache” (no fallback allowed)

In simple terms: Couchbase is not a convenience cache here; it is a required read tier, so routers must treat Couchbase failures as a first-class reliability problem.

📄 From the source: For upscaling, the cache must be independent and must not fall back to Espresso.

Implication:
- If Couchbase is down and there is no fallback, **reads fail** unless the cache tier stays available through failures.

The blog’s guardrails (all from the source):

| Guardrail | What it prevents |
| --- | --- |
| Router health monitor per bucket | Router heap overload and cascading router failures when Couchbase becomes unhealthy |
| 3 replicas, leader-then-follower reads | Data unavailability when a Couchbase node (leader) fails |
| Retry router/network failures on a different router | Localized/transient failures from taking down availability |

```mermaid
flowchart TD
  ER["Espresso router"] --> HM["Health monitor<br/>(exception rate threshold)"]
  HM -->|"bucket unhealthy"| STOP["Stop dispatching to bucket"]
  HM -->|"bucket healthy"| CB["Couchbase bucket"]
```

### All-time cached data availability across data centers

In simple terms: LinkedIn caches the entire profile dataset in each data center so failover doesn’t create a cold-cache event.

📄 From the source: They cache the full profile dataset in every data center. This is feasible because payloads are small: **P95 < 24 KB**.

Key design choices (from the post):
- Do **not** use infinite TTL (risk permanent divergence).
- Use finite TTL and periodic bootstrap inside the TTL window.

```mermaid
flowchart LR
  subgraph DC1["Data center A"]
    CB1["Couchbase (full dataset, TTL)"]
  end
  subgraph DC2["Data center B"]
    CB2["Couchbase (full dataset, TTL)"]
  end
  CB1 <-->|"independent full cache"| CB2
```

🧠 Engineering knowledge: This resembles “active-active caching” where each region/DC maintains its own complete cache, trading storage cost for predictable failover latency.

### Divergence control: SCN ordering + LWW + tombstones

In simple terms: Every cache write carries a logical timestamp (SCN), and Couchbase keeps only the newest SCN per key, including deletes represented as tombstones.

📄 From the source: SCN is produced per committed row and persisted in binlog. SCN ordering reflects commit order within a partition. Updates follow LWW by SCN. Deletes are tombstones (SCN-only payload).

Worked example (SCN ordering with races):
- Writer A (bootstrap) writes `profile:123` with SCN=1000.
- Writer B (updater) writes a newer state with SCN=1005.
- A arrives late. LWW rejects it because 1000 < 1005.

```mermaid
flowchart TD
  W1["Writer: router/bootstrap/updater"] -->|"upsert (key, payload, SCN)"| CMP["Compare SCN vs existing"]
  CMP -->|"SCN is larger"| APPLY["Replace record (LWW)"]
  CMP -->|"SCN is smaller"| DROP["Drop stale write"]
```

📄 From the source: They also compare the SCN returned by a storage node read with the cache record’s SCN and refresh Couchbase if storage’s SCN is equal or greater (helps TTL expirations and schema-version-related misses).

### Concurrent writers: CAS-based retries

In simple terms: Even with SCN ordering, concurrent writers can step on each other, so the system uses CAS to detect “someone changed it” and retries safely.

📄 From the source: Couchbase CAS value represents current record state and changes on every modification; they use CAS to detect concurrent updates and retry.

Worked example (CAS collision):
1. Updater reads record with CAS=7, SCN=1005.
2. Router concurrently writes SCN=1006, CAS becomes 8.
3. Updater tries write-if-CAS=7 → fails → retries, now sees SCN=1006 and stops or updates accordingly.

| Step | Read/Write | Expected CAS | Result |
| --- | --- | --- | --- |
| 1 | read | 7 | got record |
| 2 | concurrent write | 7 | record CAS → 8 |
| 3 | conditional write | 7 | fails, retry |

### Hybrid cache routing contract: staleness bound header

In simple terms: Applications tell Espresso how much staleness they can tolerate, and Espresso decides if a request can be served from OHC, Couchbase, or storage nodes.

📄 From the source: The “cache contract” is an HTTP header called the staleness bound header. Applications enable/disable cache and set staleness tolerance per request using it.

Concrete decision logic (derived from the text):

| Condition | Serve from |
| --- | --- |
| OHC has key and is not too stale | OHC |
| Otherwise, Couchbase bucket healthy | Couchbase (leader, then follower on leader failure) |
| Couchbase miss (or stale entry) | Espresso storage node + async upsert to cache |

🧠 Engineering knowledge: Putting this logic in routers centralizes cache policy and keeps app code simple, but it couples router correctness and cache correctness tightly.

### Caching full documents (not projections)

In simple terms: LinkedIn caches the full profile payload, because caching all projection variants would explode the keyspace and destroy cache efficiency.

📄 From the source: Projection permutations are “immense”, and most profiles are small, so they cache full profiles. Projection is still supported, but moved to Profile backend.

Worked example (why projection caching explodes):

💭 Assumption / hypothetical: A profile has 8 optional field groups a client might request (headline, positions, education, skills, etc.). If you cache each distinct projection as a separate cache key, the number of possible non-empty projections is \(2^8 - 1 = 255\) variants for the *same* member key.

| What you cache | Cache keys per member | Cache reuse across clients |
| --- | --- | --- |
| Full profile document | 1 | High (everyone hits the same key) |
| Projected responses | Up to \(2^n - 1\) | Low (each client shape fragments hits) |

Tradeoff (made explicit):
- **Pro:** Much higher cache reuse (one key per member instead of many variants).
- **Con:** Profile backend must do more work per request (projection + later upconversion), increasing CPU.

### Profile backend changes: schema upconversion moved out of Espresso

In simple terms: Espresso now returns data as written (schema version at last update), so the application must upgrade it to the schema it serves today.

📄 From the source: Before, Profile backend read with `accept-type` set to latest schema version (example: 55) so Espresso returned version 55. After, Profile backend sends `accept-type: 0` to get “as written” data and performs upconversion (example: 55 → 70).

```mermaid
flowchart LR
  ER["Espresso router"] -->|"Avro bytes (written schema v55)"| PB["Profile backend"]
  PB -->|"Fetch schemas if needed"| SR["Schema registry"]
  SR --> PB
  PB -->|"Upconvert v55 -> v70"| OUT["Projected response for client"]
```

### Profile backend changes: projection before deserialization

In simple terms: The backend applies projection to the full binary payload first, then deserializes only what it needs to return.

📄 From the source: Because routers return full binaries, the Profile backend applies projection (based on query parameter) before deserializing and returning.

💭 Assumption / hypothetical: If a client only needs 5% of fields, projecting early reduces the amount of work in the deserializer and reduces object allocations.

Worked example (projection plan on full bytes):

💭 Assumption / hypothetical: The full profile contains `{headline, positions, skills, education}` but the client requests only `{headline, positions}`.

| Stage | Data handled by backend |
| --- | --- |
| Receive from router | Full Avro/binary payload (as written) |
| Apply projection | Keep only bytes needed for `{headline, positions}` |
| Deserialize | Build in-memory objects only for requested fields |

### Profile backend changes: dynamic schema fetching for canary rollouts

In simple terms: When a canary instance writes a record using a newer schema, other instances must be able to read that record immediately by fetching the missing schema version at runtime.

📄 From the source: Previously, schemas were cached at startup and never changed. Now, because canaries may write schema v70 while other instances only know v69, instances must fetch v70 from schema registry on demand.

```mermaid
sequenceDiagram
  participant C as Canary backend
  participant O as Older backend
  participant SR as Schema registry
  participant ER as Espresso router

  C->>ER: Write schema v70
  ER-->>O: Later read returns "as written" v70 bytes
  O->>SR: Fetch schema v70 dynamically
  SR-->>O: Schema v70
  O-->>O: Deserialize + upconvert to serving schema
```

### Pegasus datum reader optimization

In simple terms: LinkedIn replaced a two-step Avro decode (Avro → GenericRecord → DataMap) with a direct Avro → DataMap conversion to reduce per-record deserialization latency.

📄 From the source: The older datum reader produced a GenericRecord that then translated to a DataMap. The Pegasus datum reader bypasses GenericRecord and converts directly to DataMap. They report performance improvements in Table 2.

```mermaid
flowchart LR
  AV["Avro/binary"] -->|"old"| GR["GenericRecord"] --> DM["DataMap"] --> DOC["Profile document"]
  AV -->|"Pegasus"| DM
```

## 6. Scaling & performance math

### How caching changes the load profile

📄 From the source: Peak traffic is **>4.8 million profiles per second**. Cache hit rate is **~99%**.

💭 Assumption / hypothetical: Treat “profiles per second” as “profile reads per second” for a rough estimate (real traffic includes writes and different request types).

- If 4.8M reads/s hit cache at 99%, then only \(4.8M \times 0.01 = 48,000\) reads/s reach Espresso storage nodes.
- Without the cache tier, Espresso would need to serve close to the full 4.8M reads/s (minus router OHC hits).

This scale reduction aligns with the post’s reported **90% reduction in Espresso storage nodes** (note: node reduction is not purely linear with QPS, but the direction matches).

### Why tail latency dropped so much for multi-get

📄 From the source: Multi-get P99 went from **31.6 ms → 12.41 ms** (−60.73%), and P99.9 from **66.87 ms → 24.3 ms** (−63.66%).

🧠 Engineering knowledge: Multi-get usually fans out to multiple sub-reads. If each sub-read has a small chance of being slow, the chance that at least one is slow grows with fanout. Serving most sub-reads from a low-latency cache sharply reduces “one slow shard” events.

### CPU shift to Profile backend (projection + upconversion)

📄 From the source: LinkedIn increased Profile backend compute and set a maximum **30% buffer** to handle the added work.

💭 Assumption / hypothetical: If upconversion adds 0.2 ms CPU and projection adds 0.1 ms CPU per request on average, a 30% buffer is plausible insurance against p99 CPU spikes during deployments or schema changes. The post does not give these CPU numbers; only the buffer is a sourced fact.

### Pegasus datum reader offsets the moved work

📄 From the source: Pegasus datum reader P95 improved **34.1%** (477.05 µs → 314.4 µs), P99 improved **37.4%** (729.25 µs → 456.25 µs), P99.9 improved **28.0%** (1080 µs → 777.15 µs).

🧠 Engineering knowledge: When you move compute from storage nodes to app servers, you often need micro-optimizations in parsing/serialization to stay within latency budgets. Eliminating intermediate representations (GenericRecord) is a classic way to reduce allocations and CPU.

## 7. Design decisions & alternatives

### Why Couchbase vs memcached (as described in the post)

| Option | Pros | Cons / why not chosen (per source) |
| --- | --- | --- |
| memcached | Simple, widely used | 📄 From the source: had performance degradation during expansion, node replacement, and warmup; maintenance was challenging. |
| Couchbase | 📄 From the source: persistence across restarts, replication, and online scaling | Adds operational complexity vs a simple cache; requires strong guardrails because no fallback. |

### Why “cache in the storage tier” (router-owned) vs “app-owned cache”

📄 From the source: Placing Couchbase in the storage layer “affords application owners the benefit of not having to deal with caching internals.”

| Choice | When it’s good | Tradeoff |
| --- | --- | --- |
| Storage-tier cache (Espresso-integrated) | Many apps share the datastore and want a consistent caching contract | More responsibility and complexity in routers (health, ordering, retries) |
| App-owned cache | App can tune keys/TTL precisely to product needs | Every app re-implements caching; hard to keep consistent and safe |

### Full document caching vs caching projected variants

| Strategy | Good for | Why LinkedIn picked / avoided |
| --- | --- | --- |
| Cache projections | Large documents with many consumers needing different slices | 📄 From the source: projection permutations are immense; caching them would be inefficient. |
| Cache full docs | Small documents with many repeated accesses | 📄 From the source: most profiles are small; they cache full profiles and move projection to backend. |

### Finite TTL + bootstrap vs infinite TTL

| Strategy | Failure it addresses | Cost |
| --- | --- | --- |
| Infinite TTL | None (records never expire) | 📄 From the source: can cause permanent divergence (missing deletes). |
| Finite TTL + bootstrap within TTL | Heals missed events and purges stale records | Requires bootstrapping job, careful TTL/period tuning |

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
| --- | --- | --- | --- | --- |
| Couchbase bucket becomes unhealthy | 📄 From the source: router health monitor tracks exception rate vs threshold | Without guardrails, routers can heap up pending requests and time out | 📄 From the source: router stops dispatching new requests to unhealthy bucket | Tune thresholds, capacity plan, and limit in-flight requests |
| Couchbase leader replica failure | Router errors/timeouts to leader | Read availability risk (no fallback to SOT) | 📄 From the source: leader-then-follower interface, fetch from follower | 📄 From the source: 3 replicas (leader + 2 followers) |
| Transient router or network failure talking to Couchbase | Error category indicates router/network | Increased error rate or latency | 📄 From the source: retry on a different router | Keep retry budgets bounded; isolate unhealthy routers |
| Missing delete event (e.g., Kafka retention window overrun) | Divergence audits / stale read reports | Deleted profiles may remain in cache | 📄 From the source: finite TTL purges eventually; bootstrap refresh repairs | Ensure bootstrap period < TTL, monitor stream lag and retention |
| Bootstrap schedule falls behind TTL | Monitoring TTL expirations vs refresh | Cache entries expire before refresh, raising miss rate | Run bootstrap more frequently, scale job | Alerting on bootstrap duration and age |
| Out-of-order updates (bootstrap vs updater vs router) | Divergence detection via SCN comparisons | Stale data overwrites newer cache | 📄 From the source: SCN ordering + LWW | Test race scenarios; verify SCN semantics per partition |
| Concurrent updates to same key | CAS mismatch rates | Lost updates or retries | 📄 From the source: CAS detect + retry | Backoff/jitter; reduce hot-key contention |
| Schema registry unavailable during canary schema skew | Schema fetch failures | Backend cannot deserialize new schema records | Fallback behavior depends on implementation (not specified) | Cache schemas, retry, and keep registry highly available |

## 9. Critical evaluation

- **Strength: “no fallback” forces real resilience engineering**
  - 📄 From the source: Routers implement health-based routing stops, replica reads, and retry logic.
  - 🧠 Engineering knowledge: This is closer to designing a distributed datastore tier than a typical cache.

- **Risk: consistency semantics are subtle**
  - 📄 From the source: Streams are nearline (eventual consistency), TTL can cause misses, and multiple writers require SCN + CAS.
  - 🧠 Engineering knowledge: You need strong monitoring for divergence, stream lag, bootstrap freshness, and “stale served” rates.

- **Cost/perf trade: shifting work to application tier**
  - 📄 From the source: Projection + upconversion moved to Profile backend, requiring extra compute buffer (30%).
  - 🧠 Engineering knowledge: This can be a good trade when app compute is cheaper/easier to scale than stateful storage nodes, but it increases CPU variability during schema churn.

- **Operational complexity: more moving parts**
  - 📄 From the source: Adds Couchbase cluster plus two Samza jobs and Brooklin streams.
  - 🧠 Engineering knowledge: Each part needs SLOs and runbooks; otherwise the “no fallback” contract can turn partial failures into outages.

## 10. Interview angle (Staff / Principal)

### How to present this design in an interview

Explain it as: “We turned caching into a first-class storage tier to scale read-dominated traffic, but imposed a hard ‘no fallback’ constraint. That forced us to design availability, divergence bounds, and ordering rules as if the cache were part of the datastore.”

### Follow-up questions (with model answers)

**Q1: Why is ‘no fallback to SOT’ such a big deal?**  
📄 From the source: It’s required for upscaling.  
🧠 Engineering knowledge: It changes the failure mode. Instead of “cache miss → DB read”, a cache outage can become an outage. So you must design the cache tier with redundancy, safe routing, and self-healing (TTL + bootstrap).

**Q2: How do you prevent stale data when multiple writers can update the cache?**  
📄 From the source: Use SCN ordering with LWW; keep tombstones for deletes; use CAS to detect concurrent modifications and retry.

**Q3: Why cache full documents rather than projected responses?**  
📄 From the source: Projection permutations are immense, and profiles are small (P95 < 24 KB). Caching full docs increases reuse; projection can happen later in the backend.

**Q4: What operational signals would you monitor?**  
🧠 Engineering knowledge (derived from components named in the post): cache hit rate, bucket exception rate per router, follower failover rate, stream lag for Brooklin → Samza, bootstrap freshness vs TTL, CAS retry rate, divergence metrics (SCN mismatches), and tail latency percentiles split by single-get vs multi-get.

**Q5: What’s the bottleneck at 10× traffic?**  
🧠 Engineering knowledge: If hit rate stays high, the main bottlenecks shift to Couchbase capacity (network + CPU), router fanout limits, and backend CPU for projection/upconversion. If hit rate drops, Espresso storage nodes become the bottleneck quickly because they’re sized assuming 99% hits.

**Q6: What’s a safer alternative if you can’t accept ‘no fallback’?**  
🧠 Engineering knowledge: A traditional read-through cache with SOT fallback, or adding read replicas / sharding to the SOT. But those may not meet cost/latency goals under extreme read growth.

### Common mistakes candidates make

- Treating this as “just add a cache” and ignoring the “no fallback” reliability constraint.
- Not addressing deletes (tombstones + TTL) and how missing events cause permanent divergence.
- Not distinguishing “ordering” (SCN, LWW) from “concurrency safety” (CAS retries).
- Ignoring deployment/canary schema skew and dynamic schema fetching requirements.

## 11. Key insights & reusable patterns

- **When reads dominate, scaling by caching can beat scaling the datastore**, but only if hit rate stays high.
- **If the cache cannot fall back, treat it like a storage tier**: health-based routing, replication, and strict divergence control.
- **Bound divergence with two tools:** (1) nearline updates for freshness, (2) periodic bootstrap + TTL for healing missed events.
- **Order writes with a monotonic logical timestamp (SCN)** and use CAS to safely handle concurrent writers.
- **Cache full payloads when variants explode** (projection permutations), then move slicing/projection closer to the client/app layer.

## 12. Common misconceptions

- **“A cache is always safe because you can fall back to the database.”**  
Not in this design. 📄 From the source: fallback is explicitly disallowed.

- **“Replication solves divergence.”**  
Replication keeps data available, but divergence is about *correctness vs SOT*. 📄 From the source: divergence is controlled by SCN ordering, tombstones, TTL, and bootstrap.

- **“Infinite TTL is best because it avoids misses.”**  
📄 From the source: Infinite TTL can cause permanent divergence due to missed deletes.

- **“Schema evolution is free if you use Avro.”**  
Avro supports evolution, but someone must perform upconversion and manage schema distribution. 📄 From the source: that work moved to Profile backend with dynamic schema fetching.

## 13. Revision cheat sheet

- **Goal:** upscale profile datastore reads without re-engineering Espresso shared components.
- **Key idea:** Espresso-integrated **hybrid cache** = OHC (hot keys) + Couchbase (central tier), no fallback allowed.
- **Availability guardrails:** router health monitor per bucket, 3 replicas with leader-then-follower reads, retry router/network failures on different router.
- **Divergence controls:** SCN ordering + LWW, tombstones for deletes, finite TTL + periodic bootstrap within TTL, SCN compare on storage-node responses.
- **App changes:** cache full docs, move projection + schema upconversion to Profile backend, fetch schemas dynamically, speed deserialization via Pegasus datum reader.
- **Reported results:** ~99% hit rate, multi-get P99 −60.73%, multi-get P99.9 −63.66%, Espresso storage nodes −90%, ~10% annual cost savings.

## 14. Self-test questions

1) Why did router-local OHC have low hit rate for profiles?  
<details><summary>Answer</summary>📄 From the source: OHC is local to a router and only sees a subset of reads, and projection creates many response variants, reducing reuse.</details>

2) What does “no fallback to SOT” change about cache design?  
<details><summary>Answer</summary>🧠 Engineering knowledge: It changes cache failures into potential serving failures. So the cache tier needs high availability (replicas, failover reads) and routers need protective guardrails (health-based routing stops, bounded retries).</details>

3) How do TTL and bootstrap work together to reduce divergence?  
<details><summary>Answer</summary>📄 From the source: TTL ensures old records eventually purge (including those that missed delete events). Periodic bootstrap refreshes the cache within the TTL window so correct records don’t expire before being refreshed.</details>

4) Why do you need SCN ordering if you also have CAS?  
<details><summary>Answer</summary>🧠 Engineering knowledge: CAS prevents lost updates due to concurrent writes, but it doesn’t decide which version should win. SCN ordering (LWW) defines correctness under reordering and races, then CAS enforces safe application of that policy.</details>

5) Why did LinkedIn cache full profiles instead of projected results?  
<details><summary>Answer</summary>📄 From the source: Projection permutations are immense and would be inefficient to cache; profiles are small (P95 < 24 KB), so caching full docs maximizes reuse.</details>

6) What change to `accept-type` header did LinkedIn make and why?  
<details><summary>Answer</summary>📄 From the source: Before, Profile backend set `accept-type` to the latest schema version so Espresso returned upconverted data. After Couchbase, backend sets `accept-type: 0` to get data as written and performs upconversion itself.</details>

7) Which reported metric best demonstrates end-to-end user impact?  
<details><summary>Answer</summary>📄 From the source: Tail latency reductions for multi-get reads, e.g., P99 31.6 ms → 12.41 ms (−60.73%) and P99.9 66.87 ms → 24.3 ms (−63.66%).</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
| --- | --- | --- |
| Intro | Peak >4.8M profiles/s, traffic doubles yearly | 📰 plain English; §2; §6 |
| Intro | Migrated Oracle → Espresso; scaling by adding nodes no longer works | 📰 plain English; §2 |
| Intro | Couchbase cache achieved >99% hit, >60% tail-lat reduction, ~10% annual cost trim | 📰 plain English; TL;DR; §6 |
| Background | Profile reads dominate; old memcached cache had expansion/replacement/warmup issues | 📰 plain English; §2; §7 |
| Background | Espresso migration in 2014; scaled to >1.4M QPS by expanding cluster | 📰 plain English; §2 |
| Background | Profiles stored in Avro binary; schema evolves; version increments per update | 📰 plain English; Keywords; Prereq “Schema evolution” |
| Background | Figure 1: data flow via profile apps, Espresso router + storage | §5 “Espresso request routing + OHC” diagram |
| Background | Router partitions by unique identifier; OHC exists on every router | 📰 plain English; §5 first deep dive |
| Background | OHC uses Window Tiny-LFU; low hit due to locality + projection | 📰 plain English; Keywords; §2 |
| Background | Couchbase chosen over memcached: persistence, replication, online scaling | 📰 plain English; Keywords; §7 table |
| Profile upscale solution | >99% reads made caching a candidate; adding hardware no longer option | 📰 plain English; §2 |
| Profile upscale solution | Cache must be independent + no fallback to SOT | 📰 plain English; §5 “no fallback” |
| Cache design principles | 3 principles: resilience, availability, divergence SLO | 📰 plain English; §2 |
| Resilience | Router health monitor per bucket, exception-rate threshold, stop dispatching | 📰 plain English; §5 “Couchbase upscaling cache” |
| Resilience | 3 replicas, leader-then-follower interface | 📰 plain English; §5 “Couchbase upscaling cache”; §8 |
| Resilience | Retry router/network failures on different router; categorize failures into 3 groups | 📰 plain English; §8 failure table |
| All-time availability | Cache full dataset in every DC; P95 payload <24KB | 📰 plain English; §5 “All-time cached availability” |
| All-time availability | Infinite TTL would cause permanent divergence; missing deletes example; Kafka outage + retention | 📰 plain English; Prereq TTL/tombstones; §8 |
| All-time availability | Finite TTL + periodic bootstrap within TTL | 📰 plain English; §5 “All-time cached availability” |
| Divergence prevention | Races between router/bootstrapper/updater; order updates by SCN | 📰 plain English; Keywords; §5 “SCN ordering” |
| Divergence prevention | SCN described as logical timestamp produced per commit, persisted in binlog | 📰 plain English; Keywords; §5 “SCN ordering” |
| Divergence prevention | LWW by SCN; tombstones upserted for deletes | 📰 plain English; §5 “SCN ordering” |
| Divergence prevention | Compare SCN from storage node vs cache record; refresh if storage SCN >= cache SCN | 📰 plain English; §5 “SCN ordering” |
| Divergence prevention | Use CAS for concurrent modifications and retry | 📰 plain English; Prereq CAS; §5 “CAS” |
| Hybrid cache strategy | Figure 2: components router, updater, bootstrapper, Couchbase; cache record is full HTTP response with Avro/binary | 📰 plain English; §3 diagram; §4 read flow |
| Hybrid cache strategy | Hybrid: OHC for hot keys + Couchbase for other reads | 📰 plain English; §3; §4 |
| Hybrid cache strategy | Staleness bound header defines cache contract | 📰 plain English; Keywords; §5 “staleness bound header” |
| Read path | Router decides cacheable; OHC lookup; Couchbase on miss/stale; storage node on miss; async upsert | §4 read flow + sequence diagram |
| Write path | Updater + bootstrapper are Samza jobs consuming Brooklin streams and upserting to Couchbase | §4 write flow + sequence diagram; Keywords |
| Full document | Cache full profiles; move projection to Profile backend | 📰 plain English; §5 “Caching full documents” |
| Profile backend changes | Espresso now returns as written; Profile backend does upconversion | 📰 plain English; §5 “schema upconversion” |
| Schema upconversion | Pre: accept-type=latest (e.g., 55), Espresso upconverts; Post: accept-type=0, backend upconverts (55→70) | 📰 plain English; §5 upconversion diagram; Self-test Q6 |
| Projection | Backend applies projection before deserializing | 📰 plain English; §5 “projection before deserialization” |
| Registered schemas | Pre: static cache on startup; Post: dynamic fetch from schema registry for canary schema skew | 📰 plain English; §5 “dynamic schema fetching”; sequence diagram |
| Figure 4 | Deployment queue/canary example motivates dynamic schema fetch | §5 “dynamic schema fetching”; Keywords “canary” |
| Pegasus datum reader | New reader converts Avro/binary → DataMap directly; performance boost | 📰 plain English; §5 “Pegasus datum reader” |
| Performance analysis | Table 1: single-get and multi-get P99/P99.9 improvements | 📰 plain English; §6; Self-test Q7 |
| Cache effectiveness | Figure 5: ~99% cache hit rate | 📰 plain English; TL;DR; §6 |
| Table 2 | Pegasus reader microsecond latency improvements across percentiles | 📰 plain English; §6 |
| Cost savings | Reduce Espresso storage nodes by 90%; add Couchbase + Samza jobs + backend compute (30% buffer); estimate ~10% annual savings | 📰 plain English; §6; §7 |
| Conclusion | Achieved scalability + lower cost without impacting member experience | 📰 plain English; TL;DR |
| Acknowledgments | Multi-team effort over 1.5 years; named teams | 📰 plain English (last paragraph) |

## References

- [Upscaling LinkedIn's Profile Datastore While Reducing Costs](https://www.linkedin.com/blog/engineering/data-management/upscaling-profile-datastore-while-reducing-costs)

