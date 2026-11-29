# Cache made consistent — Explained

> **Source:** [Cache made consistent](https://engineering.fb.com/2022/06/08/core-infra/cache-made-consistent/) · Meta · 2022-06-08
> **Concept:** 05-databases-storage-and-caching
> **Related sources used:** [TAO: The power of the graph](https://engineering.fb.com/2013/06/25/core-infra/tao-the-power-of-the-graph/) · [Scaling memcache at Facebook](https://engineering.fb.com/2013/04/15/core-infra/scaling-memcache-at-facebook/)
> **Access notes:** Source and related sources fetched successfully (no paywall).
> **Reading time:** ~60 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: Caches are everywhere (browser, phone, DNS, CDNs). They reduce latency, scale read-heavy workloads, and save cost.

📄 From the source: Many caches use **invalidation** (when the database changes, something tells the cache to delete/update a key). Phil Karlton’s joke about “cache invalidation” being hard is real: if you mishandle invalidations, the cache can hold the wrong value **indefinitely**.

📄 From the source: Meta runs huge caches (including TAO and Memcache). Over years, they improved TAO cache consistency (by one measure) from **99.9999% (6 nines)** to **99.99999999% (10 nines)**.

📄 From the source: The blog claims a practical methodology that “bridges theory and practice” for cache invalidation consistency, broadly applicable (examples they give: caching Postgres in Redis, or “disaggregated materialization”).

### What cache invalidation means, and where inconsistency comes from

📄 From the source: A cache is not the source of truth (the database is). Cache invalidation is the process of actively removing stale cache entries when the source of truth mutates.

📄 From the source: TTL-only caches (no invalidations, just “expire after X”) are out of scope. This post is about caches that receive invalidation events.

📄 From the source: A “simple” race can break consistency forever:

- A cache miss triggers a **fill** from DB. The DB reply is “x=42”.
- Before “x=42” arrives at the cache host, someone writes x=43 to DB.
- The invalidation event “x=43” reaches the cache host first and sets x=43.
- Later the delayed fill reply “x=42” arrives and overwrites the cache back to 42.

Now DB has x=43, cache has x=42 indefinitely.

📄 From the source: Versioning can help (“newer should not be overwritten by older”), but version info can be evicted. If “x=43 @version=2” is evicted before “x=42” arrives, the cache host loses knowledge of the newer write.

📄 From the source: Designing a consistent cache protocol is different from operating a consistent cache in production. They compare it to Paxos: the protocol is one thing, making it work at scale with real failures is another.

### Why cache inconsistency matters

📄 From the source: For users, cache inconsistency can look like data loss.

📄 From the source: They give a split-brain example from messaging routing:

- A mapping “user → primary message storage region” is stored in TAO.
- Meta reshuffles users between regions frequently so the user’s primary store is near where they access Meta.
- After Alice is moved from region 2 → region 1, two people message Alice.
- Bob queries a nearby TAO replica that is consistent and routes to region 1.
- Mary queries a nearby TAO replica that is inconsistent and routes to region 2.

Result: messages for Alice land in different regions, and neither region has a complete copy.

### A mental model: why invalidation is uniquely hard

📄 From the source: Think of a cache as a **stateful service** (a state machine). The key question: what causes state transitions?

📄 From the source: In a database, mutations happen primarily on writes (and replication). We often log writes, so anomalies can be debugged.

📄 From the source: In a dynamic cache (e.g., TAO/Memcache), mutations happen on both:

- **Read path**: cache fills mutate cache state.
- **Write path**: invalidations mutate cache state.

This creates “race conditions beyond your wildest imagination”.

📄 From the source: Cache state is not durable. Important metadata (like versions) can be evicted.

📄 From the source: Logging every cache state change is usually impractical at Meta scale:

- TAO serves **more than one quadrillion queries/day**.
- Even at **99% hit rate**, that implies **>10 trillion cache fills/day** (because 1% misses on 1 quadrillion is 10 trillion).
- Logging/tracing all fills would turn the cache into a write-heavy workload for the logging system.

### The Meta methodology: measure precisely, then trace the “interesting window”

📄 From the source: Step 1 is measurement. The measurement must have **no false positives** (people ignore noisy alerts).

📄 From the source: They built a service called **Polaris** for “consistency observability”.

📄 From the source: Polaris measures **violations of client-observable invariants** while assuming **no knowledge of internal implementation**, making it generic (Meta has “dozens” of integrations).

📄 From the source: For caches, a typical invariant is “cache should eventually be consistent with the database” even with async invalidations. Polaris pretends to be a cache server to receive invalidations, then queries all cache replicas as a client to verify.

📄 From the source: Polaris uses **multiple timescales** (e.g., 1 min / 5 min / 10 min). If a sample is inconsistent at 1 minute, it is requeued and checked later; if it’s still inconsistent at 1 minute, it counts as inconsistent for that timescale.

📄 From the source: The multi-timescale design also supports efficient retries/backoff and reduces false positives.

📄 From the source: Polaris sometimes sees “key missing” on a cache host after receiving an invalidation “x=4 @v4”. That might be a true inconsistency (cache should have x@v4) or it might be that a later write deleted x (e.g., version 5 delete), so Polaris is just seeing a newer view than the invalidation event.

📄 From the source: To disambiguate, Polaris can bypass cache and query the database, but those are expensive and risky for DB load. Polaris reduces how often it does this by delaying DB-bypass queries until a sample crosses a reporting timescale boundary, because true “permanent” inconsistencies are rare, while races on the same key often resolve by retrying.

📄 From the source: Polaris adds a special flag to cache queries so the cache reply includes whether that cache server has **seen and processed** the invalidation event. That lets Polaris distinguish:

- transient inconsistency (e.g., invalidation lag), vs
- “permanent” inconsistency (stale value remains after processing latest invalidation).

📄 From the source: Polaris produces metrics like: “**N nines** of cache writes are consistent in **M minutes**.”

📄 From the source: The “6 nines → 10 nines” improvement cited earlier is Polaris’ **5-minute** metric: **99.99999999%** of cache writes are consistent within **five minutes**, meaning **< 1 out of 10 billion** cache writes are inconsistent after five minutes.

📄 From the source: Polaris is deployed as a separate service that can scale independently. To measure more nines, increase Polaris throughput or aggregate over a longer time window.

📄 From the source: Measurement alone doesn’t fix bugs, so they built **consistency tracing**.

📄 From the source: Real cache architectures are far more complex than a single “cache box”: multiple upstreams, cross-region fills, promotions, shard moves, failure recovery, network partitions, hardware failures, etc., can all surface cache inconsistency.

📄 From the source: Full logging is impractical, but they asked: can we log only cache mutations “where and when inconsistencies can be introduced”?

📄 From the source: Their approach focuses on a single cache server’s perspective. For an inconsistency to matter, it must materialize at some cache host. From that host’s perspective, the key questions are:

- Did it receive the invalidate?
- Did it process the invalidate correctly?
- Did the item become inconsistent afterwards?

📄 From the source: In a space-time diagram, after a write there is a “purple window” where invalidations and fills can race; later, in quiescence, it behaves like a static cache (read-only, no writes), which is less interesting for inconsistency.

📄 From the source: They built a **stateful tracing library** embedded into major cache services and “throughout the invalidation pipeline”. It logs cache mutations in that small race window; it covers cache evictions; and “the absence of the log” can indicate an invalidation never arrived.

📄 From the source: The library buffers an index of “recently modified data” to decide if subsequent state changes should be logged. It supports code tracing, so engineers can see the exact code path for traced queries.

📄 From the source: This helped them find and fix many flaws and provides a systemic, scalable debugging method.

### A real bug they found and fixed

📄 From the source: In one system, data is versioned. They observed:

- Cache contained: “metadata=0 @version 4”
- Database contained: “metadata=1 @version 4”

The cache stayed inconsistent indefinitely. This “should have been impossible”.

📄 From the source: Consistency tracing reconstructed a complete timeline. A rare operation updates two DB tables transactionally: a **metadata table** and a **version table**.

📄 From the source: The traced sequence (simplified) was:

1. Cache tried to fill metadata with version.
2. First round: cache filled old metadata.
3. A write transaction updated both metadata and version atomically.
4. Second round: cache filled new version data; the fill interleaved with the transaction (rare because window is tiny). This is not “the bug” by itself; invalidation should converge the cache.
5. Later, cache invalidation ran while attempting to update cache entry to both new metadata and new version. Usually works; this time didn’t.
6. Cache invalidation hit a rare transient error on the cache host, triggering error handling.
7. Error handler executed:

```none
drop_cache(key, version);
```

📄 From the source: Intended behavior: drop the cached item if its version is **less than** specified. But the inconsistent cache item had the **latest version**, so the drop did nothing, leaving stale metadata indefinitely.

📄 From the source: The real bug was even more intricate (they mention DB replication and cross-region communication), and triggered only when these steps occur in this exact sequence.

📄 From the source: Many years ago, finding such a bug might take weeks (if ever). In this case:

- Polaris detected the anomaly and fired an alarm immediately.
- With consistency tracing, on-call engineers located the bug in **<30 minutes**.

### Future work

📄 From the source: They want cache consistency “as close to 100% as physically possible”.

📄 From the source: Future directions:

- Consistency for **disaggregated secondary indices**.
- Measuring and improving cache consistency at **read time** (not just write time).
- Building a high-level “consistency API for distributed systems” like C++ `std::memory_order`, but for distributed systems.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Cache | An in-memory (or faster) copy of data used to reduce latency and offload a slower “source of truth” store. |
| Source of truth | The authoritative store for the data, typically a database. Cache values are derived from it. |
| Cache invalidation | The act of removing/updating cached entries when the source-of-truth changes, usually via explicit events. |
| TTL (time to live) | Expiration time after which cache entries are discarded automatically. TTL-only caches are out of scope for this post. |
| Dynamic cache | A cache whose state changes on both reads (fills) and writes (invalidations), creating race conditions. |
| Cache fill | A cache mutation on a read miss: fetch from upstream (DB/leader cache) and store into cache. |
| Cache hit rate | The fraction of reads served from cache without needing a fill. High hit rate still can mean huge fill volume at massive scale. |
| Stale value | A cached value that no longer matches the source of truth. |
| Inconsistency | Any cache state where the cache value diverges from the source of truth in a client-observable way. |
| Race condition | A bug caused by non-deterministic ordering/interleaving of concurrent events (fill vs invalidation). |
| Reordering | The cache observing events in a different order than “real time”, e.g., invalidation arrives before a delayed fill reply. |
| Version field | Metadata attached to a value so that “newer wins” decisions can be made during races. |
| Conflict resolution | Logic to decide which write should win when multiple versions/values contend. |
| Eviction | Removal of a cache entry (e.g., for capacity), which can drop essential ordering/version context. |
| Durable vs non-durable | Durable storage survives process restart/disk failure (DB); cache memory does not. |
| State machine | A model where a system’s correctness depends on correct state transitions triggered by events. |
| Client-observable invariant | A property that matters only if some client can observe its violation (Polaris focuses on these). |
| Polaris | Meta’s service for precise, low-false-positive observability of consistency anomalies in stateful services. |
| Cache replica | One instance/host/shard of a distributed cache deployment serving a subset of keys. |
| Asynchronous invalidation | Invalidation events delivered later than the database commit, so temporary inconsistency is expected. |
| Replication / invalidation lag | Time delay between a write and all caches/replicas observing the invalidation; can cause transient inconsistency. |
| Timescale (1m/5m/10m) | Polaris’ notion of reporting windows, enabling retry/backoff and avoiding false positives. |
| Backoff and retry | Re-checking later instead of declaring failure immediately, to avoid flagging transient states as permanent problems. |
| Cache-bypass query | A Polaris query that goes to the database (not cache) to disambiguate “missing key” cases; expensive and risky. |
| “Seen and processed invalidate” flag | A special bit Polaris asks the cache to report, to separate lag from permanent staleness. |
| “N nines in M minutes” | Polaris’ metric: fraction of writes that become consistent within a time bound, expressed in nines. |
| Consistency tracing | Targeted logging/tracing in the specific time window where fill/invalidate races can introduce inconsistency. |
| Invalidation pipeline | The end-to-end mechanism delivering invalidation events from the writer/database to cache hosts. |
| Quiescent state | A period with no relevant writes for a key; from a consistency perspective the cache behaves like static read-only state. |
| TAO | Meta’s distributed graph storage system with a multi-tier caching hierarchy; mentioned as an example cache deployment. |
| Memcache / memcached | A general-purpose distributed in-memory key-value store used as a cache; Meta runs it at massive scale. |
| Split-brain (routing) | A failure mode where different replicas disagree, causing writes to be routed to different “primaries” (user-visible inconsistency). |
| Shuffling (messaging example) | Moving a user’s “primary” storage region to reduce latency, which requires consistent routing metadata. |
| Disaggregated secondary index | An index computed/stored outside the primary DB, often asynchronously; consistency becomes tricky. |
| Disaggregated materialization | A derived view/materialized result stored separately from the primary data; similar consistency issues as caches/indices. |
| Transient error | A temporary failure (network glitch, overload) that triggers error-handling code paths. |
| Error handler | Code intended to recover from transient failures; often less tested and can hide correctness bugs. |
| drop_cache(key, version) | The blog’s pseudocode for removing a cache entry conditionally by version; it misfired in their bug. |
| Eventual consistency | A model where replicas converge over time; temporary inconsistency is allowed, but must resolve. |
| Read-time consistency | Whether a read returns a “correct” view at the moment of read, not just whether writes eventually propagate. |
| Consistency API (memory_order-like) | A proposed abstraction to express required ordering/visibility guarantees across distributed systems. |

## TL;DR (5 bullets max)

- **Cache invalidation is hard because reads write too**: cache fills mutate cache state just like invalidations do, creating subtle races.
- **Meta’s approach is “measure precisely, then trace surgically”**: Polaris detects real client-visible anomalies with low false positives; consistency tracing reconstructs causal timelines.
- **Multi-timescale checking is the trick to avoid noise**: retry/backoff turns most “looks wrong right now” cases into “resolved” without expensive DB-bypass checks.
- **The scary bugs hide in rare windows and error paths**: a single transient error + a version-conditional drop left stale metadata in cache indefinitely.
- **Their north star is “nines within minutes”**: e.g., \(99.99999999\%\) of TAO cache writes consistent within 5 minutes (their example metric).

## 1. Prerequisites — concepts you need first

### Cache-aside vs write-through (and where invalidation fits)

In simple terms: “Who updates the cache, and when?” determines the failure modes you must handle.

🧠 Engineering knowledge: Two common patterns:

- **Cache-aside (look-aside)**: App reads cache; on miss, reads DB and then populates cache. On write, app writes DB and then invalidates (often by deleting cache key). This is the pattern assumed by many invalidation systems.
- **Write-through**: Writes go through cache layer first; cache synchronously writes to DB and updates cache. This reduces “miss refill” races but increases write path latency/availability coupling.

Tiny worked example (cache-aside with invalidation):

- Read x: miss → DB returns 42 → cache set(x, 42)
- Write x=43: DB commit → send delete(x) (or “invalidate x”) → next read refills

Why it matters here: the blog’s core race happens because **fill replies** and **invalidations** can arrive in different orders at a cache host.

### The “stale set” race (fill vs invalidate) with versions

In simple terms: a cache can accidentally “time travel” and store an old value last.

🧠 Engineering knowledge: Model a key’s timeline like this:

1. Cache miss starts a fill request.
2. A newer write commits.
3. The invalidation for the newer write arrives.
4. The older fill response arrives late.

Worked example with version numbers:

- DB timeline: \(v1: x=42\), \(v2: x=43\)
- Cache host receives: invalidate(x, v2, 43) then later fillReply(x, v1, 42)
- If the cache blindly applies “last write wins by arrival time”, it ends at (42, v1) even though DB is at v2.

Why it matters here: the blog explains why adding versions helps, but eviction can erase the “I have seen v2” knowledge.

### Eviction destroys ordering context

In simple terms: caches forget things on purpose; consistency mechanisms must survive forgetting.

🧠 Engineering knowledge: If your conflict resolution requires “remember the latest version seen for x”, eviction can remove that memory. Then when an older message arrives later, the cache can’t reject it.

Worked example:

- Cache sees invalidate(x, v2).
- Before fillReply(x, v1) arrives, the entry is evicted (capacity pressure).
- Now cache no longer remembers v2, so it accepts v1 and becomes permanently stale until the next write.

Why it matters here: this is exactly why “just add a version field” isn’t sufficient operationally.

### Client-observable invariants (the key idea behind Polaris)

In simple terms: an anomaly “matters” only if a client can see it.

🧠 Engineering knowledge: Instead of reasoning about internal states (which are huge and unlogged), define invariants like:

- “After invalidation for version v, the cache must not serve version < v after some grace period.”

Worked example:

- Polaris receives invalidate(x, v4).
- It queries a cache host after 5 minutes.
- If host returns (x, v3), that violates the invariant “eventual convergence within 5 minutes”.

Why it matters here: this is how Polaris achieves generic measurement without knowing cache internals.

### Backoff/retry and multi-timescale reporting

In simple terms: avoid calling every transient glitch a bug.

🧠 Engineering knowledge: Many distributed-system “inconsistencies” are just lag. If you immediately alarm, you get false positives. If you retry with increasing delays, you can separate:

- transient lag (resolves on retry), from
- permanent staleness (doesn’t resolve).

Worked example:

- At T+10s: cache host still hasn’t applied invalidate → don’t alarm.
- At T+60s: still stale → count for “1 minute” metric.
- At T+300s: still stale → count for “5 minute” metric, likely permanent bug.

Why it matters here: the blog’s “multi timescale queues” are central to achieving “10 nines” measurement without noise.

### “N nines” as an SLO-style metric

In simple terms: nines turn “rare” into a measurable target.

🧠 Engineering knowledge: \(99.9999\%\) (“six nines”) means 1 in 1,000,000 is bad. \(99.99999999\%\) (“ten nines”) means 1 in 10,000,000,000 is bad.

Worked example:

- If you process 10 billion invalidations/day, “ten nines within 5 minutes” still allows ~1 bad case/day.

Why it matters here: the blog’s Polaris metric is literally expressed in nines.

## 2. The problem

📄 From the source: Caches that rely on invalidation can become **permanently** inconsistent due to races between fills and invalidation events.

### Context and requirements

📄 From the source: Meta operates enormous cache deployments (TAO and Memcache). These caches exist to:

- reduce latency,
- scale read-heavy workloads,
- protect databases from load.

📄 From the source: Operating requirements for a production cache consistency system include:

- **Detect inconsistencies** with high precision (no false positives).
- **Explain root causes** even without logging every cache mutation.
- **Scale** to “nines” levels (e.g., 10 nines in 5 minutes).

🧠 Engineering knowledge: Implied non-functional requirements:

- Measurement must not overload databases (avoid too many cache-bypass reads).
- Diagnostics must be cheap enough to run continuously.
- Instrumentation must work across many different cache services (generic approach).

### Previous approach and why it breaks

📄 From the source: “Just add versions” isn’t enough, because cache state isn’t durable and version knowledge can be evicted.

📄 From the source: “Just log everything” isn’t feasible: TAO’s scale makes full tracing prohibitively expensive (10+ trillion fills/day at 99% hit rate).

### Why a new approach is needed

📄 From the source: The core problem is both **correctness** (race windows exist) and **operability** (you need observability and debugging tools that work at massive scale).

## 3. The solution at a glance

📄 From the source: Meta’s approach is two-part:

- **Polaris**: precise, low-false-positive measurement of client-observable consistency violations.
- **Consistency tracing**: targeted tracing limited to the small time window where races can introduce inconsistency, plus coverage of evictions and “missing invalidation” cases.

```mermaid
flowchart LR
  subgraph App["Application / clients"]
    W["Writer (updates DB)"]
    R["Readers (read through cache)"]
  end

  subgraph DB["Source of truth (DB)"]
    D[(Database)]
  end

  subgraph Inv["Invalidation pipeline"]
    E["Invalidation event stream\n(key, value?, version)"]
  end

  subgraph Cache["Distributed cache service"]
    C1["Cache host A"]
    C2["Cache host B"]
    C3["Cache host C"]
  end

  subgraph Obs["Consistency observability"]
    P["Polaris\n(client-observable invariant checker)"]
    T["Consistency tracing\n(targeted mutation timeline)"]
  end

  W -->|"write"| D
  D -->|"emit invalidate"| E
  E -->|"deliver async"| C1
  E -->|"deliver async"| C2
  E -->|"deliver async"| C3

  R -->|"read (hit/miss)"| C1
  C1 -->|"fill on miss"| D

  P -->|"receive invalidations\n(pretend cache server)"| E
  P -->|"probe replicas\n+ special flag"| C1
  P -->|"probe replicas\n+ special flag"| C2
  P -->|"probe replicas\n+ special flag"| C3
  P -->|"rare bypass read"| D

  T -.->|"trace in race window"| C1
  T -.->|"trace in race window"| E
```

One-paragraph explanation:

📄 From the source: Polaris measures “eventual consistency within M minutes” by sampling invalidations and probing cache replicas, using retries across timescales to avoid false positives and to reduce expensive database-bypass checks. When Polaris finds a “permanent” inconsistency, consistency tracing provides a minimal-but-sufficient timeline of cache mutations around the write/fill race window so engineers can debug quickly.

## 4. How it works — step by step

We’ll use one running example throughout:

💭 Assumption / hypothetical: There is a single logical key `x` in the database. Writes increment a per-key version: v1, v2, v3...

### Step-by-step flow (what races with what)

📄 From the source: Cache inconsistency comes from the interaction of two cache mutation sources:

- cache fills (read path),
- invalidations (write path).

Numbered timeline (single cache host):

1. Reader calls `GET x` on cache host. It’s a miss.
2. Cache host issues a fill request upstream (DB or upstream cache tier).
3. Writer commits `x=43 @v2` to DB.
4. Invalidation event “x=43 @v2” is delivered to the cache host and applied.
5. Delayed fill reply “x=42 @v1” arrives later.
6. Buggy cache host applies fill reply last and overwrites x back to 42.
7. Without another write to x, the cache stays wrong indefinitely.

### The “good” behavior (version-aware conflict resolution)

🧠 Engineering knowledge: With version-aware conflict resolution, step 6 would do:

- compare versions: incoming v1 vs cached v2
- reject v1 because \(1 < 2\)

But:

📄 From the source: If the v2 entry is evicted between steps 4 and 5, the cache host loses the knowledge needed to reject v1.

### How Polaris detects a permanent inconsistency

📄 From the source: Polaris receives invalidations (it “pretends to be a cache server”), then probes cache replicas as a client.

Numbered flow:

1. Polaris receives invalidation event: “x=43 @v2”.
2. Polaris queries cache host A for x, with a special flag so the reply says whether host A has processed this invalidation.
3. If host A replies “x=42 @v1” and also says “I have processed v2”, Polaris flags this as a permanent inconsistency candidate.
4. Polaris requeues this sample and rechecks at multiple timescales (1m, 5m, 10m).
5. Only if it persists at a reporting timescale does it count toward the metric, and only then does Polaris do expensive DB-bypass checks in ambiguous “missing key” cases.

### Sequence diagram: race + Polaris confirmation

```mermaid
sequenceDiagram
  participant R as Reader
  participant C as CacheHost
  participant D as Database
  participant W as Writer
  participant E as InvalidationStream
  participant P as Polaris

  R->>C: GET x
  C->>D: fill request for x
  W->>D: write x=43 (v2)
  D->>E: emit invalidate x v2
  E->>C: invalidate x=43 (v2)
  Note over C: Cache now has x=43 (v2)
  D-->>C: fill reply x=42 (v1)
  Note over C: Bug: fill overwrites newer value

  E->>P: (Polaris receives) invalidate x v2
  P->>C: probe x (include processed-invalidate flag)
  C-->>P: returns x=42 (v1) + processed(v2)=true
  Note over P: Requeue and recheck at 1m/5m/10m
```

## 5. Deep dive — internals

### The “two writers” model: fills and invalidations

In simple terms: caches break because they have two independent streams writing the same key, and those streams can reorder.

📄 From the source: In dynamic caches, state mutates on reads (fills) and writes (invalidations). This makes races possible that don’t exist in systems where only one stream mutates state.

🧠 Engineering knowledge: A useful abstraction is:

- Stream A: **fills** (triggered by misses, retry logic, cross-region promotions)
- Stream B: **invalidations** (triggered by database writes via some pipeline)

If you don’t enforce an ordering rule that both streams agree on, you’ll eventually see anomalies at scale.

Worked example: “arrival time ordering” is wrong.

| Arrival order at cache | Actual DB order | Outcome |
|---|---|---|
| invalidate(v2) then fill(v1) | v1 then v2 | stale set (ends at v1) |

The fix is not “process arrivals in order” but “process by a causality marker” (version, timestamp, epoch, etc.).

### Versioning: necessary but not sufficient

In simple terms: versions help you reject older data, but only if you still remember the latest version you’ve seen.

📄 From the source: A version field allows conflict resolution (“older should never overwrite newer”), but eviction can remove version knowledge, reintroducing the race.

🧠 Engineering knowledge: When eviction is possible, you need one of these strategies:

- **Don’t allow eviction to remove the version fence** (keep a tiny “tombstone” / “version-only” record).
- **Make invalidations idempotent and monotonic** so that replays reestablish ordering.
- **Ensure fills are derived from a source that can never be older than the latest invalidation you processed** (hard in multi-tier/cross-region cases).

💭 Assumption / hypothetical: A minimal version-fence record could be something like `(key=x, min_version=2, no_value)` stored in a small side structure even if the full value is evicted. Then a late fill with v1 can be rejected.

Worked example: keeping a “version fence” even when the value is evicted

| Moment | Value store (evictable) | Fence store (tiny, non-evictable) | Should accept fillReply(v1)? |
|---|---|---|---|
| After invalidate(v2) | `x=(43,v2)` | `x.min_version=2` | No |
| After eviction pressure | `x=∅` | `x.min_version=2` | Still **No** |
| Late fillReply arrives | (would set `x=(42,v1)` if naive) | `x.min_version=2` | Reject, because \(v1 < 2\) |

This is the core point: you can’t rely on versioning if eviction can erase the information needed to reject older data.

Tradeoff: Keeping fences increases metadata overhead and introduces complexity around deletion, memory pressure, and compaction.

### Why full logging is infeasible (and what “tracing the purple window” means)

In simple terms: you cannot record everything, so you must record the small slice that can explain almost everything.

📄 From the source: TAO’s scale implies huge fill volume even at 99% hit rate, so logging every fill would overwhelm logging infrastructure.

📄 From the source: They instead trace only the “purple window” around writes when fills and invalidations can race.

🧠 Engineering knowledge: This resembles a classic production debugging principle:

- “Always-on, low-cost telemetry” for detection,
- “high-fidelity tracing” only for the few operations likely to be related to anomalies.

ASCII sketch of the window concept:

```text
time →

Writer:     |--- commit write v2 ---|
Inv stream:       \----- deliver invalidate(v2) -----/
Fill path:   \-------- fill reply(v1) --------/

Cache host:  [interesting window: write ± propagation delay]
             trace mutations here (invalidate, fill, eviction, errors)
             ignore steady-state high-volume fills outside this window
```

If you can attribute most permanent inconsistencies to events in that window (missing invalidate, mishandled invalidate, late fill overwrite, eviction of version context), you can debug without full history.

### Polaris: measuring client-observable invariants without internals

In simple terms: Polaris acts like a “black-box tester” for your cache and produces a trustworthy metric.

📄 From the source: Polaris interacts with services as a client and assumes no knowledge of internals, making it generic.

📄 From the source: For caches, Polaris pretends to be a cache server to receive invalidations; then it probes cache replicas and checks “eventual consistency with the database.”

Key design choices from the post (why they matter operationally):

- 📄 From the source: **No false positives** requirement → multi-timescale retries and expensive DB checks only after persistence.
- 📄 From the source: **“Key missing” ambiguity** → delay DB-bypass checks; most cases resolve on retry.
- 📄 From the source: **Processed-invalidation flag** → distinguishes lag from permanent staleness.

Worked example: interpreting “missing key”

- Invalidation says x@v4.
- Cache host returns “missing”.
- Two plausible realities:
  - case A (bug): cache never stored x@v4 and now serves miss incorrectly.
  - case B (newer delete): x was deleted at v5, so missing is correct and Polaris just saw a newer world.

Polaris reduces expensive DB reads by:

📄 From the source: retrying until a timescale boundary; only then performing DB-bypass queries if still inconsistent.

### Polaris’ metric: “N nines of cache writes are consistent in M minutes”

In simple terms: you measure “how often do we converge within a deadline?” instead of “are we consistent at all times?”

📄 From the source: Polaris reports metrics like “N nines in M minutes,” and the post’s headline number is for **5 minutes**: \(99.99999999\%\) within five minutes.

🧠 Engineering knowledge: This is similar to an SLO:

- Objective: “Consistency convergence latency \( \le M \) for \(p\%\) of writes”.
- Expressed in nines because \(p\%\) is extremely close to 100%.

Worked example: what “nines” means in concrete counts

| Target | Equivalent probability of being bad after deadline | Expected bad per 1 billion writes |
|---|---:|---:|
| 6 nines (\(99.9999\%\)) | \(10^{-6}\) | \(10^{9} \times 10^{-6} = 10^{3}\) |
| 9 nines (\(99.9999999\%\)) | \(10^{-9}\) | \(10^{9} \times 10^{-9} = 1\) |
| 10 nines (\(99.99999999\%\)) | \(10^{-10}\) | \(10^{9} \times 10^{-10} = 0.1\) |

Back-of-envelope translation:

💭 Assumption / hypothetical: Suppose there are \(W\) invalidating writes/day. The allowed inconsistent-after-5-min count/day is:

\[
W \times (1 - 0.9999999999) = W \times 10^{-10}
\]

So:

- If \(W = 10^{10}\) writes/day, you can tolerate ~1 “permanent inconsistency after 5 minutes” per day at “10 nines”.

This is why measurement must be nearly noise-free: at this rarity, a small false-positive rate would dominate the signal.

### Consistency tracing: reconstructing the timeline that creates the bug

In simple terms: consistency tracing gives you the minimal timeline needed to answer “what happened on this cache host around the write?”

📄 From the source: The tracing library logs mutations in the race window, covers evictions, and even “absence of logs” can indicate the invalidation never arrived.

🧠 Engineering knowledge: A practical design for such tracing typically needs:

- a **recently-modified index** (as the post says) so you can decide “should we trace this key now?”
- bounded buffers (so tracing can’t OOM the cache host),
- stable correlation IDs (so you can stitch events across invalidation pipeline components),
- code-path attribution (the post says it supports code tracing).

💭 Assumption / hypothetical: A trace record for a key might look like:

```text
key=x
window=[t0, t0+Δ]
events:
  t1: invalidation(v2) received
  t2: invalidation(v2) applied, state=(43,v2)
  t3: fillReply(v1) arrived
  t4: fillReply(v1) applied (BUG), state=(42,v1)
  t5: eviction (optional)
```

This is the “complete timeline” the post emphasizes.

### The real bug: why error handling is a correctness surface

In simple terms: the paths you run only during failures can decide correctness, because failures happen at scale.

📄 From the source: The bug only triggered with a tiny racing window plus a transient cache-host error that activated error-handling code. The handler called `drop_cache(key, version)` which only drops if the cached version is less than specified, but the inconsistent item had the latest version, so it was not dropped.

🧠 Engineering knowledge: This is a classic pattern:

- Correctness logic is in the “happy path”.
- Rare failure handling tries to be conservative (don’t drop newer version), but interacts badly with partial updates (new version + old metadata).

Worked example (why “new version, old value” can exist):

💭 Assumption / hypothetical: Imagine the cache stores a composite record:

- metadata payload
- version payload

If updates are not atomic at the cache host (or are applied in multiple steps), you can end up with:

- version component updated to v4,
- metadata component left at old value,

Then a version-conditional drop that checks “cached_version < v4” will refuse to drop (cached_version == v4), leaving the stale metadata stuck.

📄 From the source: The post says the actual bug was even more intricate with replication and cross-region communication, but the simplified example captures the core failure shape: partial update + error path + conditional drop.

### How TAO and Memcache context relates (why the article mentions them)

In simple terms: “cache invalidation is hard” is not about a single cache server; it’s about the whole distributed architecture.

📄 From the source (Cache made consistent): TAO and Memcache are examples of massive cache deployments at Meta.

📄 From the related source (TAO): TAO uses a multi-tier caching hierarchy (“followers” and “leaders”), a write-through cache design for the TAO service layer, and explicitly maintains cache consistency among TAO clusters.

📄 From the related source (TAO): TAO serves a read-dominated workload that is hard to partition; it uses sharding (hundreds of thousands of shards), and writes propagate through a primary region per shard with replication to secondaries.

📄 From the related source (Scaling memcache): Meta’s cache infrastructure serves billions of requests per second and is a major part of scaling the social graph workload.

Worked example: why “cache consistency” looks different in TAO vs a general KV cache

| System | What’s being cached | Typical cache mutation sources | Where inconsistency sneaks in |
|---|---|---|---|
| TAO (graph store) | Objects + association lists (graph edges) | follower/leaders fills, cross-region replication/invalidation | shard moves, promotions, region failover, ordering across tiers |
| Memcache (KV cache) | Flat key-value pairs derived from DB queries | cache-aside fills + delete invalidations | fill-vs-delete reorder, client retries, hot-key storms, partial failures |

🧠 Engineering knowledge: In these architectures, “invalidation pipeline” usually includes multiple hops (writers, DB, CDC/binlog readers, pub/sub buses, fanout, per-region delivery). Each hop can reorder, drop, or delay events, so observability/tracing across the pipeline is crucial.

## 6. Scaling & performance math

### Why “99% hit rate” can still mean enormous write volume

📄 From the source: TAO serves **> 1 quadrillion queries/day**. With **99% hit rate**, you do **> 10 trillion fills/day**.

Let’s sanity-check the arithmetic:

- \(1\ \text{quadrillion} = 10^{15}\)
- \(1\% \text{ of } 10^{15} = 10^{13}\)
- \(10^{13} = 10\ \text{trillion}\)

So even “only 1% misses” is still **10 trillion** fill-induced cache mutations per day.

Why this matters:

🧠 Engineering knowledge: Any per-mutation logging/tracing that costs even ~100 bytes would generate:

💭 Assumption / hypothetical:

\[
10^{13} \times 100\ \text{bytes} = 10^{15}\ \text{bytes} \approx 1\ \text{PB/day}
\]

That’s before indexing, replication, query costs, and operational overhead. The blog’s conclusion (“logging everything is impractical”) follows.

### Why “10 nines in 5 minutes” demands extreme precision

📄 From the source: Polaris measures up to “more than 10 nines of consistency”.

If your false positive rate is even \(10^{-8}\), it would swamp a true inconsistency rate of \(10^{-10}\).

🧠 Engineering knowledge: This is why Polaris’ multi-timescale retry design matters: it reduces false positives by allowing transient lag to resolve before counting something as inconsistent.

### How Polaris scales without crushing the database

📄 From the source: Cache-bypass DB queries are expensive and risky; Polaris delays them until a sample crosses a reporting boundary.

Intuition:

- Most “weird” results are transient (lag, racing writes).
- Permanent inconsistencies are rare.
- So you should spend DB reads only on “persistently weird” samples.

💭 Assumption / hypothetical:

If only 1 in 10,000 flagged samples persists after retries, you reduce DB-bypass load by ~10,000× compared to “always bypass immediately”.

### 10× and 100× scale thought experiment (what breaks first)

🧠 Engineering knowledge: At higher QPS and more regions, the first things that get worse are:

- **Propagation delay variance**: longer tails → more transient inconsistencies.
- **Queue backlogs** in invalidation pipelines (pub/sub, fanout, per-region delivery).
- **Eviction pressure**: larger working set → more evictions → more loss of version context.
- **Operational complexity**: more components where the bug can hide.

Why the blog’s methodology helps at scale:

- Polaris’ measurement scales independently (separate service).
- Consistency tracing limits expensive tracing to the high-signal race windows.

## 7. Design decisions & alternatives

### The core design choices in the post

📄 From the source: Measure client-observable invariants precisely (Polaris), then trace only the mutation window where inconsistencies can be introduced (consistency tracing).

### Alternatives and tradeoffs

| Approach | What it is | Pros | Cons / when it fails |
|---|---|---|---|
| TTL-only caching | Don’t invalidate, just expire | Simple; no invalidation races | Out of scope for the post; can be stale for TTL duration; hard for correctness-sensitive routing data |
| Cache-aside with deletes | App writes DB then deletes cache keys | Deletes are idempotent; common pattern | The fill-vs-invalidate race still exists; delete can arrive before fill reply |
| Write-through cache | Writes go through cache; cache updates DB | Avoids some miss refill races; can enforce ordering | Couples cache availability to writes; higher write latency; still must handle replication/regions |
| Versioned values with fences | Store version; reject older versions; keep a minimal “version fence” even after eviction | Makes stale overwrite harder | Metadata overhead; must define deletion semantics; still need pipeline correctness |
| Leases / tokens (CAS-like) | Cache issues a token on miss; only token holder may set (prevents stale sets) | Good against thundering herds + stale sets | Requires protocol support; doesn’t solve all multi-hop invalidation failures |
| Read-repair | On read, compare with DB and repair cache | Stronger read-time correctness | Expensive; defeats purpose of cache; risky for DB load |
| CDC-driven materialization | Use DB logs to update derived cache/index | Can be near-real-time and ordered | CDC pipelines can lag/reorder; need exactly-once-ish semantics and strong observability |
| “Measure + trace” (this post) | Detect anomalies with Polaris, debug via targeted tracing | Operationally scalable; low false positives; speeds root cause | Doesn’t itself guarantee correctness—still need fixes; focuses first on write-time convergence, not perfect read-time |

When to choose what:

- If your data can tolerate staleness and simplicity wins, TTL-only is fine.
- If you need fast reads with eventual convergence, cache-aside + invalidation is common, but you must handle ordering/eviction.
- If correctness matters deeply (routing metadata, permissions), you need both a stronger protocol (versions/leasing/fences) and a production-grade observability+debugging loop like Polaris + tracing.

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Invalidation lost | Polaris sees stale value long after “processed invalidate” should be true; tracing shows “absence of invalidate log” | Permanent stale cache entries | Replay invalidation stream; invalidate whole shard/keyspace in worst case | Durable delivery (at-least-once), checksums, end-to-end acking, tracing across pipeline |
| Invalidation delayed (lag) | Polaris sees inconsistencies only at short timescales; processed flag false | Transient stale reads; SLO hit | Let it catch up; autoscale consumers | Backpressure-aware pipelines; per-region capacity planning; multi-timescale alerting thresholds |
| Fill reply arrives after invalidate | Polaris flags; tracing shows fill overwrote newer version | Permanent staleness until next write | Fix conflict resolution; flush affected keys | Version-aware apply; leases/tokens; keep version fences across eviction |
| Version fence evicted | Polaris sees older version reappear after eviction; tracing shows eviction in window | Permanent staleness | Increase cache; reduce eviction; add version-only tombstones | Separate small metadata structure for fences; admission/eviction policies tuned for hot keys |
| Partial update + transient error path bug | Polaris flags; tracing shows error handler path | Permanent inconsistency with “impossible” state (new version, old metadata) | Patch error handling; backfill invalidations | Chaos/fault injection tests; validate invariants in failure paths |
| Polaris overload | Polaris misses anomalies or delays checks | Loss of trust in metric | Autoscale Polaris; reduce sampling | Independent scaling (as the post says); rate limits; multi-tenant fairness |
| Polaris false positives | Humans ignore alerts | Operational failure | Tighten invariants; improve “processed” signals; extend retries | Strict multi-timescale design; DB-bypass confirmation only when persistent |
| Database overload from bypass reads | DB latency spike, incident | Cascading failures | Disable bypass; throttle Polaris | Delay bypass until persistence (post’s design); hard budgets on bypass QPS |

Operational takeaways:

- 📄 From the source: treat consistency as an SLO with real measurement, not a vague hope.
- 📄 From the source: make sure measurements are trusted (no false positives), or they’ll be ignored.

## 9. Critical evaluation

Strengths:

- **Clear separation of concerns**: detection (Polaris) vs explanation (tracing).
- **Black-box invariants** make Polaris broadly reusable across services.
- **Multi-timescale retries** are a pragmatic solution to lag vs bug ambiguity.
- **Targets the real operational constraint**: you can’t log everything at cache scale.

Weaknesses / hidden assumptions:

- 📄 From the source: The headline metric is about “writes consistent within 5 minutes.” That’s not the same as “every read is consistent now.”
- 🧠 Engineering knowledge: The approach assumes you can define invariants that correlate well with user impact. For some workloads (permissions, money movement), even short-lived inconsistency can be unacceptable.
- 🧠 Engineering knowledge: Tracing the “purple window” assumes most permanent inconsistencies originate near writes. If your cache can get corrupted by other mechanisms (buggy compaction, memory corruption, bad deserialization), you’ll need additional coverage.

Potential improvements (consistent with the post’s future work):

- **Read-time consistency metrics**: measure “probability of serving stale reads” directly, not only eventual convergence.
- **Standardized consistency contracts**: a “memory_order-like” API could make it easier for engineers to pick the minimum consistency needed per data type.

## 10. Interview angle (Staff / Principal)

### How to present this design in an interview

Explain it as a production loop:

- **Define correctness as client-observable invariants** (what users can notice).
- **Measure with near-zero noise** (multi-timescale, processed flags, minimal DB bypass).
- **Debug by capturing minimal causal traces** only in the high-signal window (write/fill race).
- **Use metrics in nines** to reason about ultra-rare failures at massive scale.

### Follow-up questions (with model answers)

1) How would you measure cache consistency without reading cache internals?

<details><summary>Answer</summary>
Measure a client-observable invariant: when you observe an invalidation (key, version), probe cache replicas as a normal client and check if any returns a version older than that. Add a “processed invalidation” indicator so you can separate lag from permanent staleness. Use retries across timescales to avoid false positives.</details>

2) Why can “add a version field” still fail in practice?

<details><summary>Answer</summary>
Because caches evict state. If the cache forgets that it has seen version v2, it cannot reject a late-arriving v1 fill reply. Versions work only if you preserve the ordering context across eviction (e.g., version fences/tombstones) or prevent stale writes via a protocol (leases/tokens).</details>

3) Why is “no false positives” a hard requirement at “10 nines”?

<details><summary>Answer</summary>
At \(10^{-10}\) error rates, even a tiny false positive rate like \(10^{-8}\) produces 100× more alarms than real bugs. Engineers stop trusting the metric and ignore it, making the system operationally useless.</details>

4) What’s the purpose of multi-timescale reporting?

<details><summary>Answer</summary>
It implements structured retry/backoff and yields multiple SLO-like views (1m, 5m, 10m). It reduces noise by allowing transient lag or racing writes to settle before counting an inconsistency. It also amortizes expensive confirmation (DB bypass) to only the persistently inconsistent samples.</details>

5) Where do you put tracing to debug cache inconsistencies at scale?

<details><summary>Answer</summary>
Trace the smallest window where inconsistencies can be introduced: right around writes/invalidations and the fill-vs-invalidate race window on cache hosts. Include evictions. Make “missing traces” meaningful (e.g., invalidate never arrived). Avoid tracing steady-state fills because volume is too high.</details>

6) What’s an example of a real “gotcha” bug in cache consistency?

<details><summary>Answer</summary>
Error handling. A transient error can trigger a rarely executed path that drops/keeps entries based on version logic. If the cached record can be partially updated (new version but old metadata), a “drop if version < v” function might refuse to drop because version is already v, leaving stale fields indefinitely.</details>

Common mistakes to call out:

- Treating “eventual consistency” as an excuse not to measure.
- Using a single-point-in-time check that flags lag as bugs (noisy alerts).
- Logging everything and then being surprised by the cost at scale.
- Forgetting eviction when designing version-based conflict resolution.

## 11. Key insights & reusable patterns

- **Define correctness in externally observable terms** (invariants).
- **Make metrics trusted** by engineering teams (no false positives at the relevant scale).
- **Separate detection from diagnosis**: cheap always-on checks + targeted high-fidelity traces.
- **Design for eviction**: any metadata needed for correctness must survive cache forgetfulness.
- **Assume rare interleavings will happen** at scale; the bug is often in the “rare path” (error handling).

## 12. Common misconceptions

- **“High cache hit rate means few cache writes.”** False at massive scale; 1% misses of 1 quadrillion reads is 10 trillion fills/day.
- **“If we attach versions, we’re done.”** Versions don’t help if eviction removes the ability to compare/reject older data.
- **“We can just alarm whenever cache != DB.”** Without timescale and processed flags, you’ll page on lag (false positives) and lose trust.
- **“Consistency bugs are in the main protocol.”** Often the bug is in error handling, retries, rare operations, or partial updates.

## 13. Revision cheat sheet

- **Hard part**: two mutation streams (fill + invalidate) + reordering + eviction.
- **Key race**: invalidate(v2) arrives before fillReply(v1) → stale set.
- **Measurement**: Polaris checks client-visible invariants, retries across timescales, uses processed-invalidate flag.
- **Diagnosis**: trace only the “purple window” around writes, include evictions and missing invalidations.
- **Metric**: “N nines consistent within M minutes” (e.g., 10 nines in 5 minutes).

## 14. Self-test questions

1) Why does a cache with invalidations have more race conditions than a database?

<details><summary>Answer</summary>
Because cache state changes on reads (fills) and on writes (invalidations). A database’s primary state changes mainly on writes, so there are fewer independent mutation streams that can reorder.</details>

2) Recreate the “x=42 then x=43” race that causes permanent inconsistency.

<details><summary>Answer</summary>
A miss triggers a fill for x=42. Before the fill reply returns, x is updated to 43 and an invalidation arrives, setting cache to 43. Then the delayed fill reply arrives and overwrites cache back to 42, leaving it wrong indefinitely.</details>

3) Why is “key missing” after an invalidation ambiguous for Polaris?

<details><summary>Answer</summary>
Because missing could mean the cache failed to apply the invalidation (bug), or it could mean a newer write deleted the key and the cache is correctly reflecting a later version than the invalidation sample.</details>

4) How does Polaris reduce expensive DB-bypass queries?

<details><summary>Answer</summary>
By retrying checks across multiple timescales and only performing bypass queries after a sample persists long enough to be reportable, since most transient anomalies resolve.</details>

5) What does the “processed invalidation” flag enable?

<details><summary>Answer</summary>
It lets Polaris distinguish transient inconsistency due to lag (not yet processed) from permanent staleness after the latest invalidation has been processed.</details>

6) Why is tracing “everything” in the cache a bad idea at TAO scale?

<details><summary>Answer</summary>
Even with a 99% hit rate, TAO would do over 10 trillion fills/day. Logging each mutation would generate enormous data volume and turn the system into a write-heavy workload for logging infrastructure.</details>

7) In the bug example, why didn’t `drop_cache(key, version)` fix the inconsistency?

<details><summary>Answer</summary>
Because it only drops the cache item if its version is less than the specified version. The inconsistent item already had the latest version, so it was not dropped, leaving stale metadata indefinitely.</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Intro: caches everywhere | Caches reduce latency/scale/cost; exist in browsers/phones/CDNs/DNS | Plain English intro; §2 context |
| Karlton quote | Cache invalidation is famously hard | Plain English intro |
| Meta scale + improvement | TAO consistency improved from 6 nines to 10 nines (one measure) | Plain English intro; §5 Polaris metric |
| “Applies broadly” claim | Methodology applies to most cache services at scale | Plain English intro; §7 alternatives |
| Defining invalidation | Cache isn’t source of truth; invalidation updates cache on DB mutations | Plain English “Defining”; Keywords |
| TTL out of scope | TTL-only caches not discussed | Plain English “Defining”; §7 table |
| Race example x=42/x=43 | Fill reply can overwrite newer invalidation | Plain English; §4 running example; §1 stale set |
| Versioning caveat | Version helps, but eviction can remove knowledge | Plain English; §1 eviction; §5 versioning |
| Why consistency matters | Inconsistency can be like data loss | Plain English; §2 problem |
| Messaging split-brain example | Wrong TAO routing after reshuffle splits messages across regions | Plain English “Why care”; Keywords |
| Mental model | Cache is stateful; ask what changes state | Plain English “mental model”; §5 two-writers model |
| Dynamic cache properties | Cache mutates on read fills + write invalidations; non-durable | Plain English; §5 two-writers; Keywords |
| Logging impractical numbers | TAO 1 quadrillion queries/day; 99% hit ⇒ 10T fills/day | Plain English; §6 math |
| “Reliable observability” need | Must measure with no false positives, up to 10 nines | Plain English; §5 Polaris; §6 precision |
| Polaris principle | Measure client-observable invariants, black-box generic | Plain English Polaris; §5 Polaris internals |
| Polaris cache workflow | Pretend cache server; receive invalidations; probe replicas | Plain English Polaris; §4 flow; diagram |
| Multi-timescale retries | 1/5/10 minute queues enable backoff and avoid false positives | Plain English Polaris; §1 backoff; §5 design |
| Missing-key ambiguity | Missing might be inconsistency or a later delete | Plain English Polaris; §5 worked example |
| DB-bypass risk | Bypassing cache is compute-intensive and risky; delay it | Plain English; §5; §6 DB load |
| Processed-invalidate flag | Polaris queries include flag to know if host processed invalidation | Plain English Polaris; §4 flow; §8 failures |
| “N nines in M minutes” metric | Polaris reports in nines; headline is 5-minute timescale | Plain English; §5 metric; §6 math |
| Polaris scalability | Separate service; increase throughput/aggregation to measure more nines | Plain English Polaris; §6 scale |
| Consistency tracing need | Real caches are complex; can’t trace everything | Plain English tracing; §5 tracing window |
| “Cache host perspective” | Focus on did it receive/process invalidate and later become inconsistent | Plain English tracing; §5 tracing internals |
| Purple window concept | Interesting window after writes where fill/invalidate races occur | Plain English tracing; §5 ASCII sketch |
| Tracing library features | Embedded in caches + invalidation pipeline; traces evictions; missing logs matter; code paths | Plain English tracing; §5 tracing design |
| Real bug “impossible” state | Cache metadata=0@v4 while DB metadata=1@v4, indefinitely | Plain English bug section; §5 error-handling |
| Bug: two-table transaction | Rare operation updates metadata + version tables atomically | Plain English bug timeline |
| Bug steps 1–7 | Exact interleaving plus transient error triggers bad drop logic | Plain English timeline; §5 analysis |
| Pseudocode drop_cache | Error handler called drop_cache(key, version) | Plain English timeline; Keywords |
| Root cause | Drop only if cached version < specified; but cached had latest version | Plain English bug explanation; §5 worked example |
| Impact on debugging | Polaris alarmed; tracing enabled <30 min root cause | Plain English bug wrap-up |
| Future work: indices | Disaggregated secondary indices consistency is hard | Plain English future work; Keywords |
| Future work: read-time | Measuring/improving read-time consistency | Plain English; §9 improvements |
| Future work: consistency API | Memory-order-like API for distributed systems | Plain English; Keywords; §9 improvements |

## References

- Meta Engineering. “[Cache made consistent](https://engineering.fb.com/2022/06/08/core-infra/cache-made-consistent/).” Lu Pan, 2022-06-08.
- Meta Engineering. “[TAO: The power of the graph](https://engineering.fb.com/2013/06/25/core-infra/tao-the-power-of-the-graph/).” Mark Marchukov, 2013-06-25.
- Meta Engineering. “[Scaling memcache at Facebook](https://engineering.fb.com/2013/04/15/core-infra/scaling-memcache-at-facebook/).” Venkat Venkataramani, Rajesh Nishtala, 2013-04-15.
