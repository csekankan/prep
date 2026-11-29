# How Uber Serves Over 40 Million Reads Per Second Using an Integrated Cache (CacheFront) — Explained
> **Source:** [How Uber Serves Over 40 Million Reads Per Second from Online Storage Using an Integrated Cache](https://www.uber.com/en-IN/blog/how-uber-serves-over-40-million-reads-per-second-using-an-integrated-cache/) · Uber · 2024-02-15
> **Concept:** 05-databases-storage-and-caching
> **Related sources used:** none
> **Access notes:** none
> **Reading time:** ~55 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)
📄 From the source: Uber’s Docstore (built on **MySQL**) stores **tens of PB** and serves **tens of millions of requests/sec**. It has a stateless **query engine** (routing/sharding, parsing/validation, schema, AuthN/AuthZ) and a stateful **storage engine** (transactions, replication, **Raft**), with partitions typically **1 leader + 2 followers**.

📄 From the source: The issue is extreme read scale with low-latency expectations. Disk-backed reads have a ceiling, vertical/horizontal DB scaling is expensive and slow, hot keys/shards still hurt, and cost multiplies across replicas and regions (they cite **6×** for 3 stateful nodes across 2 regions).

📄 From the source: Teams commonly use Redis caches per service, but that leads to duplicated Redis provisioning/on-call, duplicated invalidation logic, and painful failovers (cold caches unless you replicate caches cross-region).

📄 From the source: Uber built **CacheFront**, an integrated cache for Docstore, implemented in the query engine. Cache is **opt-in** and configurable per database/table/request, with bypass for correctness-critical flows.

📄 From the source: They started with the most common and cache-friendly query: **ReadRows** point reads (no filters), which are **>50%** of Docstore queries.

📄 From the source: Reads use cache-aside with streaming: read Redis, stream hits, fetch misses from storage, and asynchronously populate Redis.

📄 From the source: Invalidation is the hard part. TTL-only is too stale (default TTL **5 minutes**). Conditional updates can’t be invalidated from the query engine because affected row keys are only known after execution.

📄 From the source: CacheFront uses **Flux** (CDC). Flux tails MySQL **binlogs** and emits per-row change events; a CacheFront consumer invalidates/upserts Redis rows. This converges within **seconds** and avoids caching uncommitted data.

📄 From the source: To prevent races between read-path fills and CDC upserts, CacheFront versions rows with a MySQL **timestamp** and enforces “only write newer” atomically via Redis **Lua EVAL**. For point-write paths needing stronger semantics, clients can explicitly invalidate cached rows after writes complete.

📄 From the source: Production features include compare-cache validation (**99.99%** consistency reported), key-only multi-region cache warming for active-active regions, negative caching, sharding across Redis clusters (by **partition key**), circuit breakers, and adaptive timeouts.

📄 From the source: Reported impact: **P75 -75%**, **P99.9 -67%+**, a workload at **>6M RPS** with **99%** hit rate and successful failover, and overall **>40M requests/sec** served by CacheFront. They estimate **~60K DB CPU cores** would be needed to serve 6M RPS directly from storage, versus **3K Redis cores** for ~99.9% hits.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Docstore | Uber’s in-house distributed database built on MySQL, with a query engine and a storage engine layer. |
| MySQL | The underlying storage engine technology Docstore builds on, including binlogs for CDC. |
| Query engine | Stateless tier that parses/validates requests, routes to shards, and (for CacheFront) talks to Redis. |
| Storage engine | Stateful tier that replicates data, executes transactions, and persists on disk-backed MySQL nodes. |
| Raft | A consensus protocol used by Docstore storage engine to replicate state across leader/followers. |
| Cache | Memory-backed storage used to reduce latency and offload reads from disk-backed storage. |
| Redis | Distributed in-memory key/value store used as CacheFront’s caching backend. |
| CacheFront | Uber’s integrated caching layer for Docstore, implemented inside the query engine. |
| Cache-aside | Pattern where reads check cache first and fall back to DB on miss, then populate cache asynchronously. |
| TTL | Time-to-live expiration for cache entries, default 5 minutes in CacheFront. |
| Cache hit rate | Fraction of reads served from cache (e.g., 99% for a large workload in the blog). |
| Cache invalidation | Mechanism to remove or update cached entries when DB data changes. |
| Conditional update | Write that updates rows matching a filter, where affected row keys may be unknown until execution. |
| CDC | Change Data Capture, a stream of DB changes derived from logs and delivered to consumers. |
| Binlog | MySQL’s binary log of data changes, tailed by Flux to produce CDC events. |
| Flux | Docstore’s CDC/streaming service that tails binlogs and feeds consumers for replication and other features. |
| Upsert | “Update or insert” behavior, used to write new versions of rows into the cache based on CDC events. |
| Read-your-own-writes | Guarantee that after your write completes, your subsequent reads reflect it (CacheFront supports via explicit invalidation for point writes). |
| Point read | Read by primary key with no filter, typically a single row (Docstore’s ReadRows). |
| Partition key | Prefix of the primary key that decides which shard stores a row. |
| Primary key (row key) | Unique identifier for a row, possibly composed of multiple columns. |
| Codec | Encoding used to map structured rows into Redis string keys and values, while isolating per-database data. |
| Version timestamp | The MySQL row timestamp used as a version to prevent stale cache overwrites. |
| Deduplication | Logic that prevents older values from overwriting newer values in cache. |
| Lua script | Server-side Redis code executed atomically to implement timestamp-based dedup writes. |
| EVAL | Redis command to execute a Lua script atomically. |
| Compare cache | Mode that shadows reads and compares cache results vs DB results, emitting metrics on mismatch. |
| Active-active | Two-region deployment where either region can serve traffic, with writes replicated across regions. |
| Region failover | Redirecting traffic from a failed region to the other region, which must have warm cache to avoid DB overload. |
| Cache warming | Keeping the remote-region cache hot by replicating keys and forcing local cache population on misses. |
| Negative caching | Caching “not found” results to avoid repeated DB hits for missing rows. |
| Circuit breaker | Mechanism to stop calling a failing dependency (Redis node) to avoid wasted latency. |
| Sliding window | Time-based aggregation (buckets across a window) used to decide breaker behavior. |
| Adaptive timeout | Dynamically adjusting timeouts based on observed latency distribution to cut tails without over-bypassing cache. |
| P50 / P75 / P99 / P99.9 / P99.99 | Latency percentiles used to talk about typical vs tail latency. |

## TL;DR (5 bullets max)

- **CacheFront integrates Redis caching into Docstore’s query engine**, replacing many app-managed caches and simplifying invalidation and operations.
- **Reads use cache-aside with streaming**: serve hits immediately, fetch misses from storage, then async populate cache.
- **Correctness hinges on CDC**: Flux tails MySQL binlogs and invalidates/upserts cache so it converges within seconds and reaches **99.99% consistency** in their measurements.
- **Resiliency is a first-class feature**: key-based cross-region cache warming, negative caching, sharding by partition key, circuit breakers, and adaptive timeouts.
- **Impact is large at Uber scale**: P75 down **75%**, P99.9 down **>67%**, **>40M cache reads/sec** in production, and a 6M RPS workload shifting from ~**60K DB CPU cores** to **3K Redis cores** for ~99.9% hits.

## 1. Prerequisites — concepts you need first

### Cache-aside vs write-through caching
**What it is:** Cache-aside means the app (here: query engine) checks cache first, falls back to DB on miss, then fills cache. Write-through means writes always synchronously update cache and DB together.
**Why it matters here:** CacheFront’s read path is cache-aside and is intentionally async on cache fills, so invalidation and races become the core challenge.
**How it works (tiny example):** Suppose keys `k1,k2` are requested. Redis has `k1`, misses `k2`. CacheFront returns `k1` immediately, reads `k2` from DB, returns it, then writes `k2` into Redis later.

### Latency percentiles and “tail latency”
**What it is:** P99 is the latency below which 99% of requests fall. Tail latency refers to the slowest few percent.
**Why it matters here:** CacheFront optimizations (adaptive timeouts, circuit breakers) are specifically about preventing cache dependency tails from dominating user-visible P99.9/P99.99.
**How it works (tiny example):** If Redis is usually 2 ms but 0.1% of calls take 200 ms, then a static 250 ms timeout preserves correctness but explodes P99.9. Cutting off at 10 ms might slightly reduce hit rate but massively improves tail latency.

### Consistency: strong DB, weaker cache
**What it is:** A strongly consistent database makes reads reflect a single, well-defined order of writes. A cache can observe stale data if invalidation lags.
**Why it matters here:** Docstore is strongly consistent, but CacheFront is opt-in because it can only provide eventual consistency by default.
**How it works (tiny example):** If DB row `menu_v=7` is updated to `menu_v=8`, cache might still serve `7` for a second until CDC invalidation arrives, unless the caller bypasses cache.

### MySQL binlog + CDC pipelines
**What it is:** Binlogs record DB changes in order. CDC tails binlogs and turns them into events consumed by other systems.
**Why it matters here:** CacheFront uses Flux (CDC) so conditional updates can invalidate cache without the query engine guessing affected keys.
**How it works (tiny example):** DB updates 1,000 rows matching a filter. CDC emits 1,000 row-change events. CacheFront’s consumer uses those events to delete or update cache entries for those row keys.

### Sharding with partition keys
**What it is:** A partition key maps each row to a shard/partition, distributing load and data.
**Why it matters here:** CacheFront shards Redis clusters by partition key (not necessarily matching DB shards) to avoid correlated failures and hot-spotting during partial cache outages.
**How it works (tiny example):** If partition key is `cust_id`, then all `cust_id=42` orders map to the same logical group. CacheFront can route those keys to a specific Redis shard, but choose a different mapping than Docstore’s storage layout.

### Redis Lua scripts for atomic check-and-set
**What it is:** Redis can execute Lua scripts atomically, reading existing values and writing new ones as one operation.
**Why it matters here:** CacheFront uses EVAL to deduplicate writes based on row timestamps, preventing stale overwrites.
**How it works (tiny example):** Script reads current cached version `ts=200`, compares to incoming `ts=150`, and refuses to overwrite. If incoming is `ts=250`, it overwrites.

## 2. The problem

📄 From the source: Docstore serves huge traffic and storage, but some workloads became so read-heavy that serving them directly from storage engine would require expensive scaling.

### Requirements (functional + non-functional)

- 📄 From the source: **Functional**
  - Serve point reads (ReadRows) with much lower latency than disk-backed storage.
  - Keep cache and DB reasonably consistent, including for conditional updates.
  - Keep the same client API (transparent integration).
  - Allow opt-in / per-request bypass for stronger consistency flows.
- 📄 From the source: **Non-functional**
  - Handle microbursts and avoid latency spikes at high QPS.
  - Scale horizontally and independently from DB storage.
  - Be resilient to zone/region failures and Redis failures.
  - Reduce cost vs scaling DB (which multiplies across replicas and regions).

### Previous architecture and why it broke

- 📄 From the source: Teams used per-service Redis caches with bespoke invalidation and operations.
- 📄 From the source: This didn’t scale organizationally (many caches, duplicated effort).
- 📄 From the source: It complicated failover (cold caches, or cross-region replication with tricky correctness).

### Why the new design is needed

🧠 Engineering knowledge: At Uber scale, “just add Redis in every service” becomes a platform problem: correctness bugs, duplicated on-call, inconsistent patterns, and hard-to-improve tail behavior. Integrating caching at the database boundary lets you:
- standardize invalidation, timeouts, and circuit breaking
- keep a single source of truth for keys and row encoding
- hide implementation evolution behind stable APIs

## 3. The solution at a glance

```mermaid
flowchart LR
  C["Microservice client<br/>Docstore client library"] --> QE["Docstore Query Engine<br/>(stateless)"]
  QE -->|"cache hit (Redis GET)"| R["Redis clusters<br/>(CacheFront)"]
  QE -->|"cache miss (read)"| SE["Docstore Storage Engine<br/>(MySQL on NVMe)"]
  SE -->|"binlog events"| F["Flux (CDC)"]
  F -->|"invalidate/upsert"| R
```

📄 From the source: CacheFront lives in the query engine. Reads are cache-aside. Writes/updates trigger CDC events through Flux, which invalidates or upserts cache entries so cache stays close to DB state. Extra features (compare cache, warming, sharding, circuit breakers, adaptive timeouts) make it safe at scale.

## 4. How it works — step by step

### Running example (we’ll trace this end-to-end)

💭 Assumption / hypothetical: A Docstore table `restaurant_menu` stores menu blobs.

Example schema (conceptual):
- Primary key: (`restaurant_id`, `menu_id`)
- Partition key: (`restaurant_id`) (prefix of primary key)
- Columns: `menu_blob`, `updated_ts_ms`

We’ll read 3 menus:
- (`restaurant_id=7`, `menu_id=10`)
- (`restaurant_id=7`, `menu_id=11`)
- (`restaurant_id=9`, `menu_id=44`)

### Read path (cache-aside + streaming)

📄 From the source: CacheFront streams cached hits immediately and fills the cache asynchronously for misses.

Numbered flow:
1. Client sends `ReadRows` for 3 row keys.
2. Query engine determines caching is enabled for this table/request.
3. Query engine does Redis GETs for those keys.
4. Two keys hit, one misses.
5. Query engine streams the two hit rows to the client immediately.
6. Query engine fetches the missing row from storage engine.
7. Query engine streams the missing row to client.
8. Query engine asynchronously writes the missing row to Redis (with version timestamp).

### Write + invalidation path (Flux CDC)

📄 From the source: Conditional updates can’t be invalidated purely in the query engine, so Flux CDC drives invalidation/upsert.

Concrete idea (expanded in §5): a conditional update changes many rows, MySQL emits binlog entries for each changed row, Flux turns them into row-change events, and a CacheFront consumer invalidates/upserts the corresponding Redis keys so cache converges within seconds.

## 5. Deep dive — internals

### Docstore baseline architecture (Figure 1)
In simple terms: Docstore splits “brains” (routing/query logic) from “state” (durable replicated storage), so it can scale and isolate responsibilities.
```mermaid
flowchart TB
  subgraph QE["Docstore Query Engine (stateless)"]
    RP["Request parsing + validation"]
    RT["Routing + sharding"]
    SM["Schema mgmt + health"]
    AA["AuthN/AuthZ"]
  end

  subgraph SE["Docstore Storage Engine (stateful)"]
    RA["Raft consensus"]
    TX["Transactions + concurrency control"]
    LM["Load management"]
    MY["MySQL nodes on NVMe"]
  end

  QE --> SE
  SE --> MY
```
📄 From the source: A partition is typically one leader + two followers (Raft replicated).

### Docstore query patterns and why CacheFront starts with ReadRows

In simple terms: It’s easiest to cache requests where you already know exact row keys, and where the response doesn’t depend on a filter.

📄 From the source: They categorize query patterns into “Rows” and “Partitions”, with or without filters. The simplest and most common is `ReadRows` (point reads without filters), and it represents **>50%** of Docstore queries.

Worked example: `ReadRows` fetches known row keys, while filtered queries (like `QueryRows`) return dynamic result sets and are much harder to cache correctly.

### CacheFront high-level design (Figure 2)
In simple terms: CacheFront adds Redis next to the query engine, so every read can optionally check cache before hitting storage.
```mermaid
flowchart LR
  CL["Clients (microservices)"] --> QE["Query Engine"]
  QE -->|"optional Redis GET/SET"| RE["Redis (CacheFront)"]
  QE -->|"read/write"| SE["Storage Engine"]
```
📄 From the source: Cache usage is opt-in and can be configured per database/table/request, with a bypass option for stronger-consistency flows.

### Cached reads with streaming (Figure 3)
In simple terms: CacheFront returns what it can from cache immediately, then fetches remaining rows from DB, and fills cache in the background.
Table sketch for the running example:
| Requested key | In Redis? | Action | Client sees |
|---|---:|---|---|
| (7,10) | yes | stream cached row | immediate |
| (7,11) | yes | stream cached row | immediate |
| (9,44) | no | read from storage | later, but still same request |

### Cache invalidation basics and the TTL problem
In simple terms: TTL-only caching is “eventually correct”, but too slow for many products, and lowering TTL hurts hit rate.

📄 From the source: CacheFront’s default TTL is **5 minutes**. Relying only on TTL means updates can take minutes to reflect.

💭 Assumption / hypothetical: If a menu updates every 30 seconds but TTL is 5 minutes, users can see stale menus for minutes unless invalidation is faster than TTL.

Tiny timeline sketch (single key):
```text
t=0s    DB write commits (menu_v=8)
t=0-?s  Cache may still serve menu_v=7 (until invalidation arrives)
t=0-300s If TTL-only, cache might serve menu_v=7 for up to 5 min
t=+few s With Flux invalidation, cache converges within seconds (as reported)
```

Tradeoff table (why “just lower TTL” isn’t a fix):
| TTL setting | What improves | What gets worse |
|---|---|---|
| Higher TTL (minutes) | Hit rate, cache efficiency | Staleness window |
| Lower TTL (seconds) | Staleness window | Hit rate, DB load, cache churn |

### Conditional updates: why query-engine invalidation can’t work
In simple terms: if a write changes “all rows matching a condition”, you can’t know which cached keys to invalidate until after the DB actually evaluates the condition.

📄 From the source: Because filter results can change and only actual updated rows are known after execution, query engine cannot precompute affected keys for conditional updates.

Concrete example: even if you try to precompute affected keys for `... where region='west'`, concurrent writes can change the matching set between “compute” and “execute,” so CDC events are the reliable source of truth.
### Leveraging Flux CDC for invalidation (Figure 4)
In simple terms: let the database tell you exactly which rows changed, then invalidate those keys.
```mermaid
flowchart LR
  QE["Query Engine"] -->|"writes"| SE["Storage Engine (MySQL)"]
  SE -->|"binlog"| FX["Flux tails binlog"]
  FX -->|"row-change events"| CC["CacheFront CDC consumer"]
  CC -->|"invalidate or upsert"| RE["Redis"]
  QE -->|"reads (cache-aside)"| RE
  QE -->|"reads (miss)"| SE
```
📄 From the source: With Flux invalidation, cache becomes consistent within **seconds**, and avoids uncommitted transaction pollution.

### Deduplicating cache writes between read-path fills and Flux (Figure 4 detail)
In simple terms: two independent writers can race, so CacheFront adds a “only write newer versions” rule.

📄 From the source: Both async read-path cache fills and CDC-driven upserts can write the same key. A stale write must not overwrite a fresher value.

Worked example with timestamps: if cache already has `updated_ts_ms=200`, then an async fill writing `150` must be rejected, while a CDC upsert writing `250` must win.

📄 From the source: CacheFront uses MySQL row timestamp as version and implements atomic compare-and-set with a Redis Lua script via EVAL.
Pseudo-logic (conceptual, not Uber code):
```text
if existing_ts == null or incoming_ts > existing_ts:
  set(key, incoming_value)
else:
  keep existing
```

### Stronger consistency for point writes
In simple terms: if you must read your own write, you can explicitly invalidate affected cache entries after the write commits.

📄 From the source: Flux-based invalidation gives eventual consistency. CacheFront adds an explicit API so users can invalidate cached rows after point writes complete to get stronger guarantees for those paths.
Worked request flow (point write + read-your-own-writes):
```mermaid
sequenceDiagram
  participant CL as Client
  participant QE as QueryEngine
  participant SE as StorageEngine
  participant RE as Redis

  CL->>QE: PointWrite(k1,newValue)
  QE->>SE: Commit write for k1
  SE-->>QE: Commit OK
  CL->>QE: InvalidateCache(k1)
  QE->>RE: DEL k1
  CL->>QE: ReadRows(k1) with cache enabled
  QE->>RE: GET k1
  RE-->>QE: miss
  QE->>SE: ReadRows(k1)
  SE-->>QE: newest row(k1)
  QE-->>CL: newest row(k1)
```

### Table schemas, primary keys, and partition keys (Figure 5)
In simple terms: cache keys are naturally based on primary keys, while routing and distribution is based on partition keys.

📄 From the source: Partition key is a prefix of primary key.
Worked examples (from the blog’s description):
- `person` table: `person_id` is both primary and partition key.
- `orders` table: (`cust_id`, `order_id`) is the primary key, and `cust_id` is the partition key.

Prefix sketch (what “partition key is a prefix” means):

```text
Primary key columns:    [ cust_id | order_id ]
Partition key columns:  [ cust_id ]
                           ^ prefix
```

Why CacheFront cares:
- **cache key uniqueness** comes from primary key
- **distribution/routing** can use partition key for sharding Redis clusters and spreading failures

### Redis codec: how rows become Redis keys/values (Figure 6)

In simple terms: CacheFront must encode “which DB, which table, which row” into a Redis key, and encode row bytes + version into a Redis value.

📄 From the source: Their codec allows sharing cache resources across databases while maintaining isolation.

💭 Assumption / hypothetical (a plausible shape consistent with the blog’s intent):
- Redis key includes `{db_id}:{table_id}:{primary_key_bytes}`
- Redis value includes `{updated_ts_ms}:{row_payload_bytes}`

Concrete example:
- Row key: `(restaurant_id=7, menu_id=10)` → `pk_bytes="7#10"`
- Version: `updated_ts_ms=200`
- Payload: `menu_blob=...`

Redis:
- `key = "docstore:dbA:restaurant_menu:7#10"`
- `value = "200|<encoded_row_bytes>"`

This supports fast dedup (read timestamp from value) and isolation across DBs/tables even if primary keys overlap.

### Compare cache: measuring correctness (Figure 7)
In simple terms: you can’t manage what you can’t measure, so CacheFront checks cache vs DB on real traffic.
📄 From the source: Compare cache shadows read requests to the cache, compares cache and DB data, logs mismatches, and emits metrics. With Flux invalidation, cache is **99.99% consistent**.
```mermaid
flowchart LR
  QE["Query Engine"] -->|"normal read"| RE["Redis"]
  QE -->|"shadow read"| SE["Storage Engine"]
  QE --> CMP["Compare"]
  RE --> CMP
  SE --> CMP
  CMP -->|"mismatch metrics + logs"| OBS["Observability"]
```
Mini table (how to interpret mismatches):
| Mismatch type | Concrete meaning | Typical cause |
|---|---|---|
| Stale row | Cache version < DB version | CDC lag, missed invalidation, race |
| Phantom row | Cache has row, DB doesn’t | delete not invalidated, negative caching bug |

### Cache warming across regions (Figure 8)
In simple terms: replicate the cache working set without directly replicating values, so each region’s cache stays consistent with that region’s DB.
📄 From the source: Docstore is active-active across two regions. Cold cache after failover would spike DB load and prevent scaling down storage capacity.
📄 From the source: They avoid direct cross-region Redis value replication to prevent two independent replication systems causing cache/storage inconsistency.
```mermaid
flowchart LR
  subgraph R1["Region A"]
    QE1["Query Engine A"] --> RE1["Redis A"]
    QE1 --> SE1["Storage A"]
  end

  subgraph R2["Region B"]
    QE2["Query Engine B"] --> RE2["Redis B"]
    QE2 --> SE2["Storage B"]
  end

  RE1 -->|"replicate keys only"| RE2
  RE2 -->|"miss triggers read fill"| QE2
```
📄 From the source: In the remote region, they issue read requests to the query engine on cache miss, discard responses, and only populate local cache when needed. This keeps the same working set warm and limits cross-region bandwidth.

### Negative caching
In simple terms: cache “not found” so repeated reads of missing rows don’t hammer the DB.
📄 From the source: CacheFront writes a special flag for non-existent rows. Future reads seeing the flag avoid querying DB and return no data for that row.
Worked example: key `(9,44)` is missing, cache stores a short-lived negative marker (conceptually), and later reads skip the DB.

### Sharding Redis and failure blast radius (Figure 9)
In simple terms: spread cache load across multiple clusters and choose a sharding scheme that avoids turning a cache outage into a DB hotspot.
📄 From the source: A single Docstore instance may map to multiple Redis clusters. They shard Redis by partition key (not Docstore’s sharding scheme) so that when one Redis shard fails, resulting DB misses spread across many DB shards.
```mermaid
flowchart TB
  QE["Query Engine"]
  QE -->|"partition-key hash range 0-33%"| R1["Redis shard 1"]
  QE -->|"partition-key hash range 34-66%"| R2["Redis shard 2"]
  QE -->|"partition-key hash range 67-100%"| R3["Redis shard 3"]

  R2 -. "shard failure" .- QE
  QE -->|"misses spread across"| SE["Storage Engine shards (many)"]
```

### Circuit breakers with sliding windows (Figure 10)
In simple terms: if a Redis node is failing, stop sending it traffic quickly, and recover automatically when it becomes healthy.
📄 From the source: CacheFront uses a sliding window circuit breaker. It counts errors per node per time bucket and sums errors across a window. It can short-circuit a fraction of requests proportional to error count, and fully trip after a max error threshold.
Worked example (conceptual): in a 10s window split into buckets, rising errors can short-circuit 50% of calls, and a max threshold can short-circuit 100% until the window clears.

### Adaptive timeouts (Figure 11)
In simple terms: choose timeouts based on observed Redis latency so you don’t either (a) fail too fast and overload DB or (b) wait too long and destroy tail latency.
📄 From the source: CacheFront dynamically adjusts Redis get/set timeouts, targeting a high percentile (they describe using P99.99) while respecting a configured maximum and the caller’s request timeout. This reduces manual tuning and cuts long tails.
Worked example (numbers are illustrative, not from Uber):
| Observed Redis latency | Value |
|---|---:|
| P50 | 0.6 ms |
| P99 | 3.0 ms |
| P99.9 | 7.0 ms |
| P99.99 | 10.0 ms |

💭 Assumption / hypothetical: If CacheFront sets timeout ≈ 10 ms, then:
- ~99.99% of Redis calls succeed quickly
- the slowest ~0.01% are cut off and served from DB, protecting P99.9+ end-to-end latency

### Latency improvements and overall scale (Figures 12 and 13)

In simple terms: once the cache hit rate is high, the storage engine stops being the bottleneck for read-heavy workloads.
📄 From the source: Reported improvements and scale:
```text
P75 latency: -75%
P99.9 latency: >-67%
Overall traffic: >40M req/s
```

## 6. Scaling & performance math

### Back-of-envelope: shifting 6M RPS off storage

📄 From the source: A large use case drives **>6M RPS** at **99% cache hit rate**.

Compute the storage-engine read QPS after caching:
- Requests: \(6{,}000{,}000\) RPS
- Miss rate: \(1\%\)
- Storage reads from misses: \(6{,}000{,}000 \times 0.01 = 60{,}000\) RPS

So the storage engine is now serving ~60K reads/sec instead of 6M reads/sec for that workload.

### CPU capacity comparison (from the blog)

📄 From the source: Serving 6M RPS directly from storage would require ~**60K CPU cores**.
📄 From the source: With CacheFront they serve ~**99.9% cache hits** with **3K Redis cores**.

Interpretation (careful):
- 📄 From the source: The 60K cores figure is for storage engine only (for that workload).
- 📄 From the source: The 3K cores figure is for Redis cache layer (for that workload) at very high hit rate.

🧠 Engineering knowledge: These are not “apples-to-apples” cores, because DB cores do more (transactions, replication) than a cache GET. But they still illustrate why moving reads to cache can be a step-function cost win.

## 7. Design decisions & alternatives

### Why integrated caching (CacheFront) instead of app-managed Redis

| Option | Pros | Cons | Best when |
|---|---|---|---|
| Integrated cache in DB layer (CacheFront) | Centralized invalidation + observability, consistent semantics, transparent to clients, shared platform features (warming, breakers, timeouts) | Platform team must build/operate it, must be opt-in due to consistency tradeoffs | Many services need similar caching, and platform can amortize effort |
| Per-service cache-aside | Simple for one team, tailored logic possible | Duplicated effort, inconsistent correctness, hard failover, many Redis clusters to operate | Few services, unique needs, or cache is core to the service |

📄 From the source: A key goal is to move Redis ownership and on-call from feature teams to the Docstore team and remove custom caching logic.

### Alternatives for invalidation

| Invalidation approach | How it works | Why CacheFront chose differently |
|---|---|---|
| TTL-only | Wait for expiration | 📄 From the source: Too stale (default 5 minutes), lowering TTL hurts hit rate |
| Synchronous write-through | Update cache in write path | Hard for conditional updates, increases write latency and coupling |
| CDC-driven invalidation (Flux) | Tail binlogs, emit row-change events, invalidate/upsert | 📄 From the source: Works for conditional updates and converges within seconds |

### Cross-region strategy options

| Strategy | Risk | CacheFront approach |
|---|---|---|
| Replicate Redis values cross-region | Two independent replication systems can diverge (Docstore vs Redis) | 📄 From the source: replicate keys only, populate values via local DB reads on misses |
| Cold cache after failover | DB overload and inability to scale storage down | 📄 From the source: cache warming keeps both regions hot |

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Flux CDC consumer lag | Metrics on consumer lag, compare-cache mismatch rates | Cache stays stale longer, more inconsistency | Scale consumers, backpressure, reprocess events | Capacity planning for CDC throughput |
| Redis node failures | Error counts per node, breaker state | Cache hits drop, tail latency spikes | Circuit breaker bypasses failing nodes, fall back to DB | Shard Redis, reduce blast radius |
| Cache stampede on miss | Elevated DB QPS, increased misses | DB overload during bursts | Rate limiting, request coalescing (not described), adaptive timeouts | Warm cache, tune TTLs and timeouts |
| Region failover | Traffic shift + cache hit rate drop | Cold-cache misses overload DB | Cache warming keeps remote hot | Keys-only replication mode |
| Stale overwrite race | Compare-cache mismatches | Incorrect cached values | Timestamp-based dedup writes | Atomic Lua EVAL compare-and-set |
| Negative cache poisoning | Compare-cache logs, anomaly detection | Persistent “not found” when row exists | Short TTL for negatives, explicit invalidation | Separate negative TTL, validate with compare-cache |
| Hot partition in Redis | Skew metrics, per-shard CPU, latency | Cache shard overloaded | Rebalance shard ranges, add shards | Shard by partition key, monitor skew |
| Bad static timeout config | Elevated bypass to DB or tail latency | Either DB overload or bad P99.9 | Adaptive timeouts adjust | Set max timeout + use adaptive timeouts |

🧠 Engineering knowledge: A production rollout also needs safe toggles:
- enable per table/request
- ability to bypass cache on critical paths
- gradual rollout with compare-cache first to prove correctness

## 9. Critical evaluation

### Strengths

- 📄 From the source: CDC-based invalidation makes cache converge in seconds and supports conditional updates.
- 📄 From the source: Built-in compare-cache gives measurable correctness (99.99% reported).
- 📄 From the source: Multi-region warming design avoids “two replication systems” inconsistency by replicating keys only.
- 🧠 Engineering knowledge: Putting caching in the query engine standardizes timeout and circuit breaker behavior across all clients.

### Weaknesses / hidden assumptions

- 📄 From the source: CacheFront is opt-in, acknowledging it can’t always preserve DB strong consistency semantics.
- 🧠 Engineering knowledge: CDC correctness depends on “exactly once-ish” processing. Duplicates are fine for invalidation, but reordering plus dedup/versioning must be correct.
- 🧠 Engineering knowledge: Key-only warming assumes local DB reads on misses can keep up when warming is active, especially during failover.
- 💭 Assumption / hypothetical: Very large value sizes (big blobs) may stress Redis memory and network, even if keys-only replication helps cross-region bandwidth.

### Improvements you might consider (not claimed by Uber)

💭 Assumption / hypothetical:
- Request coalescing for thundering-herd misses (singleflight per key)
- Per-key hotness tracking to prioritize warming and avoid warming cold data
- Formal SLOs for cache-consistency lag (CDC end-to-end latency)

## 10. Interview angle (Staff / Principal)

### How to present this design in an interview

Explain it as: “A DB-integrated cache that offloads read-heavy workloads, with correctness anchored by CDC and operational safety anchored by multi-region warming and dependency controls.”

Structure:
- Start with the pain: extreme read QPS makes storage scaling expensive and hard.
- Show the architecture and correctness: query engine + Redis + storage engine + Flux CDC + versioned writes.
- Close with operations and impact: warming, sharding, breakers/timeouts, and the reported latency/cost numbers.

### Follow-up questions (with answers)

**Q1: Why is cache-aside used instead of write-through?**  
<details><summary>Answer</summary>
📄 From the source: CacheFront reads are cache-aside and fills are async to keep read latency low and avoid coupling writes to cache availability. Conditional updates also make synchronous cache update hard. CDC invalidation provides a robust write signal without requiring the query engine to compute affected keys.
</details>

**Q2: How do you invalidate cache for conditional updates without scanning keys?**  
<details><summary>Answer</summary>
📄 From the source: Use CDC. Flux tails MySQL binlogs, emits per-row change events, and a consumer invalidates/upserts the corresponding Redis keys. This makes cache consistent within seconds and works even when the affected key set is only known after executing the update.
</details>

## 11. Key insights & reusable patterns

- **CDC as the invalidation oracle:** if you can tail authoritative change logs, you can invalidate cache for complex writes safely.
- **Versioned cache writes:** when multiple writers exist, enforce monotonicity with versions.
- **Key-only warming:** replicate the working set without replicating potentially inconsistent values.
- **Dependency controls matter:** circuit breakers + adaptive timeouts are cache correctness’s operational cousin.
- **Opt-in semantics:** make caching configurable because not every workload can accept eventual consistency.

## 12. Common misconceptions

- “Redis makes things strongly consistent.”  
  It doesn’t. CacheFront is opt-in because caching can serve stale data when invalidation lags.

- “Conditional updates are just like point writes for invalidation.”  
  They aren’t. You often only learn the affected keys after the DB executes the update.

## 13. Revision cheat sheet

- CacheFront location: **Docstore query engine**
- Read strategy: **cache-aside**, stream hits, fetch misses, async populate
- Default TTL: **5 minutes**
- Invalidation: **Flux CDC tails MySQL binlog**
- Consistency tool: **compare cache**, **99.99%** consistency reported
- Write race fix: **timestamp-based version + Lua EVAL dedup**
- Multi-region: **active-active**, **key-only warming**
- Extra features: negative caching, Redis sharding, circuit breakers, adaptive timeouts
- Reported impact: **P75 -75%**, **P99.9 -67%**, **>40M RPS**, **6M RPS @ 99% hits**, **60K DB cores vs 3K Redis cores**

## 14. Self-test questions
**1) Why is CacheFront integrated into the query engine rather than implemented in each microservice?**  
<details><summary>Answer</summary>
📄 From the source: Integration makes caching transparent to users via existing Docstore clients, centralizes invalidation/operations, and improves developer productivity. It also lets Uber swap caching tech behind the API.
</details>

**2) What problem does Flux solve for cache invalidation?**  
<details><summary>Answer</summary>
📄 From the source: Flux turns MySQL binlogs into row-change events, so cache invalidation can target exactly the rows actually changed, including for conditional updates where affected keys can’t be determined ahead of time.
</details>

**3) Why can’t TTL-only caching deliver the consistency most services expect?**  
<details><summary>Answer</summary>
📄 From the source: TTL (default 5 minutes) means updates may not appear for minutes, which is too long. Lowering TTL reduces hit rate without providing strong guarantees.
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Introduction | Docstore is Uber’s MySQL-based distributed DB serving tens of PB and tens of millions of req/s | 📰, §2 |
| Challenges list (1–5) | Disk ceiling, vertical/horizontal scaling limits, hot keys, read/write imbalance, 6× cost across nodes+regions | 📰, §2 |
| Docstore architecture + Figure 1 | Query engine vs storage engine responsibilities, Raft leader+2 followers | 📰, §5 Docstore baseline architecture |
| Why caching | Disk-based DB struggles for low-latency reads at huge scale | 📰, §2 |
| Redis drawbacks for per-team caches | Provisioning, decentral invalidation, cold cache after failover | 📰, §2 |
| CacheFront goals (1–9) | Latency, cost, productivity, transparency, decouple cache from sharding, scale independently | 📰, §2 |
| Query patterns table | ReadRows vs partition reads and filtered queries | 📰, §5 Query patterns |
| >50% ReadRows | Most traffic is point reads, simplest to integrate first | 📰, §5 Query patterns |
| High-level architecture + Figure 2 | Integrate cache in query engine, Redis interface + invalidation | 📰, §3 and §5 High-level design |
| Opt-in + per-request bypass | Strong consistency not always acceptable, bypass for carts vs menus | 📰, §3 and §5 High-level design |
| Cached reads steps + Figure 3 | Cache-aside streaming hits, fetch misses, async populate | 📰, §4 Read path, §5 Cached reads |
| TTL default 5 minutes | TTL-only isn’t enough, lowering TTL hurts hit rate | 📰, §5 TTL problem |
| Conditional update issue | Can’t know affected rows in query engine write path | 📰, §5 Conditional updates |
| Flux CDC + Figure 4 | Tail binlogs, invalidate/upsert cache, consistent within seconds, no uncommitted pollution | 📰, §4 Write+invalidation, §5 Flux invalidation |
| Dedup between writers | Timestamp-based versioning + Lua EVAL atomic dedup | 📰, §5 Dedup section |
| Stronger consistency for point writes | Dedicated API to invalidate after write for read-your-own-writes | 📰, §5 Stronger consistency |
| Table schemas + Figure 5 | Primary key vs partition key, partition key is prefix | 📰, §5 Schemas |
| Redis codec + Figure 6 | Encode rows to Redis keys/values, isolation across DBs | 📰, §5 Codec |
| Features list | Compare cache, warming, tolerating failures | 📰, §5 Features intro |
| Compare cache + Figure 7 | Shadow reads, compare DB vs cache, metrics, 99.99% consistent | 📰, §5 Compare cache |
| Cache warming + Figure 8 | Active-active 2 regions, key-only replication + local fill, discard responses | 📰, §5 Cache warming |
| Negative caching | Cache non-existent rows with special flag | 📰, §5 Negative caching |
| Sharding + Figure 9 | Map to multiple Redis clusters, shard by partition key, avoid DB hot shard on cache outage | 📰, §5 Sharding |
| Circuit breakers + Figure 10 | Sliding window, proportional short-circuiting, trip after max | 📰, §5 Circuit breakers |
| Adaptive timeouts + Figure 11 | Dynamically adjust to reduce tail latency and manual tuning | 📰, §5 Adaptive timeouts |
| Results + Figure 12 | P75 -75%, P99.9 -67%, fewer spikes | 📰, §5 Latency improvements |
| 6M RPS @ 99% hit + failover | Large use case and successful regional failover | 📰, §6 and §5 Latency improvements |
| 60K DB cores vs 3K Redis cores | Cost/capacity reduction for 6M RPS workload | 📰, §6 CPU comparison |
| 40M RPS total + Figure 13 | CacheFront now serves >40M req/s | 📰, §5 Overall scale |
| Conclusion | CacheFront enables onboarding huge read workloads, reduces storage load and cost, improves productivity | 📰, §11 |

## References

- [How Uber Serves Over 40 Million Reads Per Second from Online Storage Using an Integrated Cache](https://www.uber.com/en-IN/blog/how-uber-serves-over-40-million-reads-per-second-using-an-integrated-cache/) (Uber Engineering Blog, 2024-02-15)

