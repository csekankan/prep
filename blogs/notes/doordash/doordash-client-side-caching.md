# How DoorDash applied client-side caching to speed up a Redis-backed feature store — Explained

> **Source:** [How We Applied Client-Side Caching to Improve Feature Store Performance by 70%](https://careersatdoordash.com/blog/how-we-applied-client-side-caching/) · DoorDash · May 3, 2022
> **Concept:** 05-databases-storage-and-caching
> **Related sources used:** none
> **Access notes:** Source was provided as a local cached text file (no web access). The post references an earlier feature-store design post, but it was not included in the cache. Original images/graphs were not captured; Figures 1–6 are recreated from the text.
> **Reading time:** ~55 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: DoorDash runs **millions of predictions per second** to power ML-driven product decisions (search, recommendations, logistics, fraud). Predictions are served online (milliseconds) by a Kotlin microservice called **Sibyl Prediction Service (SPS)**, running as Kubernetes pods behind load balancing.

📄 From the source: Most prediction inputs are **features** fetched from a **feature store** backed by **multiple large Redis clusters** (terabytes of RAM). Redis is low-latency but expensive (RAM-heavy) and operationally significant. DoorDash’s platform has strict integrity requirements: using wrong / stale feature values can degrade prediction quality.

📄 From the source: The team suspected that many Redis reads were **repeated** and therefore wasteful. Instead of immediately building a risky, production-side migration, they first validated the idea with **offline simulation** from real production network traffic captured from SPS → Redis.

### What the feature store requests look like today

📄 From the source: Feature values are uploaded to Redis from two pipelines:

- Batch features: periodic (e.g., daily) via **Fabricator** (DoorDash internal integration).
- Real-time features: continuous via **Kafka** queues orchestrated by **Riviera** (DoorDash’s feature engineering framework).

📄 From the source: Features are stored in Redis with an efficiency trick: feature names are long strings, so they’re hashed using **xxHash32** to a 32-bit integer.

📄 From the source: Example:

```
xxHash32(daf_cs_p6m_consumer2vec_emb) = 3842923820
```

📄 From the source: Values are stored per entity (consumer, Dasher, merchant, delivery, etc.) using Redis hash maps:

```
HSET entity_id xxHash32(feature_name) feature_value
```

📄 From the source: During predictions, SPS fetches multiple feature fields in bulk using `HMGET` (usually **10–100** feature names per entity id):

```
HMGET entity_id1 xxHash32(feature_name1) xxHash32(feature_name2) ...
HMGET entity_id2 xxHash32(feature_name3) ...
...
```

📄 From the source: Non-trivial values (like lists) can be long, so they’re serialized with **protocol buffers** and traffic is compressed with **Snappy**.

### Why Redis cost/scaling became a problem

📄 From the source: DoorDash’s feature store is “massive and very costly,” serving **billions of feature retrieval requests per day** and storing **billions of rows**. Predictions often need **hundreds of feature values**.

📄 From the source: Redis is used primarily for low latency, but it requires many large-memory instances for availability and load balancing, driving compute cost.

📄 From the source: DoorDash explored two directions:

- Alternative storage systems that might be slower but cheaper.
- Caching, based on the hypothesis that “most requests are repeated.”

📄 From the source: The hoped-for wins were:

- Latency: faster predictions.
- Reliability: fewer fallbacks to baselines when predictions miss latency budgets.
- Scalability: more cost-effective growth.

📄 From the source: Even if caching doesn’t immediately unlock all gains, it can enable slower (cheaper) backends later by absorbing load.

## How DoorDash validated caching before shipping it

📄 From the source: They captured production traffic SPS → Redis, **without impacting SPS logic**, then simulated caches offline.

📄 From the source: They used **pcap** (packet capture) files recorded via `tcpdump`, reordered streams with **tcpflow**, and extracted Redis commands like:

```
HMGET st_1426727 2496559762 1170383926 3383287760 1479457783 40892719 60829695 2912304797 1843971484
```

📄 From the source: They wrote a custom Python script to parse those `HMGET`s and simulate caching scenarios, including an LRU with a bounded maximum size (illustrated with `functools.lru_cache`).

📄 From the source: Key simulation findings:

- They saw close to **70% cache hit rate** with capacity **1,000,000**.
- Cache got “saturated” after about **15 minutes** of production traffic.

📄 From the source: Their simulation methodology:

1. Run `tcpdump` on production hosts for 15 minutes of outgoing Redis traffic.
2. Parse requests to get the list of keys retrieved.
3. Simulate caching by repeated keys.
4. Plot hit-rate graphs over time.

## How DoorDash implemented pod-local client-side caching in SPS

📄 From the source: Next they implemented an in-memory, **pod-local** cache as a first layer, wrapping the existing feature retrieval logic. The caching rule is simple: return early if the value is in the local cache; otherwise fetch from Redis and populate the cache.

📄 From the source: They can’t cache everything in each pod (billions of distinct feature values), so they need eviction. They chose **LRU** (least recently used).

📄 From the source: SPS is multithreaded and high throughput, so the cache must be **thread-safe** and perform well under concurrency. Many thread-safe caches use locks; locking strategies matter.

📄 From the source: They needed observability (hit rate, latency, cache size, memory usage, request count, correctness). DoorDash logs metrics with **Prometheus**, visualized in **Grafana**.

### Why they chose Caffeine

📄 From the source: They showed how to implement an LRU cache in Kotlin with `LinkedHashMap` and `removeEldestEntry`, wrapped in `Collections.synchronizedMap`.

📄 From the source: But this naive approach is too slow at high concurrency because it locks the whole data structure on each lookup/insert.

📄 From the source: They benchmarked multiple OSS libraries and found **Caffeine** (Java) performed best, beating Java `LinkedHashMap` and **Guava**, consistent with prior benchmarks.

### Correctness: handling feature updates

📄 From the source: Most features don’t change quickly, but some real-time features do. They needed an eviction strategy to maintain integrity.

📄 From the source: For batch features, they mark features in Redis by upload time and SPS polls this periodically. When a feature is uploaded, SPS evicts all cached values for that feature across entities. This can be wasteful but was a good tradeoff for integrity.

### Rollout safety: dry-run, allow lists, and staged traffic

📄 From the source: SPS is business-critical, so rollout focused on not increasing latency and not returning incorrect features.

📄 From the source: They used an **allow list**: only certain features were considered cacheable at first (feature-by-feature rollout).

📄 From the source: They built a “parallel” code path that simulated cache population and retrieval and compared results against the normal Redis request path. This comparison ran asynchronously so it wouldn’t add latency to the critical request path.

📄 From the source: The dry-run surfaced bugs (initially low hit rate), and long-run value comparisons found gaps in feature-refreshing logic.

📄 From the source: Even after enabling serving from cache, they controlled:

- the percentage of requests using the cache
- the max cache size

📄 From the source: Once live, they saw improved latency and reliability. Cache hit-rate matched simulations.

📄 From the source: In a production SPS cluster, steady cache hit-rate was around **78%** (Figure 4). Drops in the graph correspond to deployments (sharp drop) and feature refreshing (smaller drops).

## Further improvements DoorDash planned

📄 From the source: Pod-local caching was only “first step.” They listed several next improvements:

- Cold start: restarts reset the cache; warmup by shadowing traffic to a new pod.
- Deserialization overhead: avoid repeatedly decompressing/deserializing Redis responses by caching deserialized objects (not raw compressed bytes), especially for big embeddings.
- Cache sharding: instead of replicas per pod, shard caches by an application-specific ID to effectively multiply capacity by number of pods (example: shard ETA requests by merchant location).
- Real-time features: track updates by having Riviera write updates to both Redis and a Kafka queue; SPS reads the queue and refreshes cache.

## Conclusion (what they claim worked)

📄 From the source: DoorDash rolled out caching successfully in a gigascale prediction + feature-store setup. Caching is conceptually simple but requires careful domain-specific correctness work and gradual rollout.

📄 From the source: They achieved real-world hit rates consistent with simulation and positioned the system for cheaper storage backends without sacrificing latency.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Sibyl Prediction Service (SPS) | DoorDash’s Kotlin prediction microservice that serves online ML inference and fetches most feature values from the feature store. |
| feature | An input value to a model, such as a numerical statistic, a category id, or a vector embedding used by ML. |
| feature store | A centralized store that serves feature values for online predictions, typically requiring low latency and high availability. |
| Redis hash / hashmap | A Redis data structure storing a mapping from field → value under one key, used here as `entity_id -> {feature_hash -> feature_value}`. |
| `HSET` / `HMGET` | Redis commands used to write one field and read multiple fields from a Redis hash, enabling batching per entity. |
| entity_id | The key in Redis representing an entity like a consumer, Dasher, merchant, or delivery, whose features are stored together. |
| xxHash32 | A fast non-cryptographic hash function used to convert long feature-name strings into 32-bit integers for storage/transfer efficiency. |
| 32-bit feature id | The integer value produced by `xxHash32(feature_name)` used as the Redis hash field for that feature. |
| protocol buffers | A binary serialization format used to encode complex feature values (e.g., lists) compactly before storing/transferring. |
| Snappy | A compression algorithm used to compress traffic between SPS and the feature store to reduce bandwidth and payload size. |
| Fabricator (DoorDash) | DoorDash’s internal integration/orchestration used to upload batch features to the feature store periodically. |
| Riviera (DoorDash) | DoorDash’s feature engineering framework that orchestrates real-time feature generation and uploading via Kafka. |
| DeepRed (DoorDash) | A DoorDash system in last-mile logistics referenced as a major use case that has its own sharded Redis cluster. |
| shard (by use case) | DoorDash partitions Redis clusters by ML use case (e.g. Search vs DeepRed) so each can scale independently. |
| pod-local cache | An in-memory cache stored inside each SPS pod process to avoid repeated Redis reads for the same feature keys. |
| LRU eviction | “Least recently used” eviction policy that removes older, less-recently-used entries when the cache reaches capacity. |
| cache capacity | The maximum number of cached entries (e.g., 1,000,000 keys in simulation) before eviction happens. |
| cache hit rate | Percentage of lookups served from cache rather than Redis, used as the core measure of caching effectiveness. |
| integrity (prediction correctness) | Requirement that SPS uses the correct, up-to-date feature values so model outputs stay accurate and stable. |
| allow list (cacheable features) | A controlled list of features enabled for caching first, so rollout can proceed feature-by-feature safely. |
| pcap | A packet-capture file format containing raw network packets, used to record SPS→Redis traffic for offline analysis. |
| `tcpdump` | A tool used to record packets into pcap files from production hosts. |
| tcpflow | A tool that reconstructs TCP streams from raw packets so Redis commands can be recovered in order. |
| offline cache simulation | A workflow where real traffic traces are replayed through a simulated cache to estimate hit rates and saturation. |
| Kotlin | The JVM language SPS is written in, influencing cache-library choices and integration patterns. |
| Kubernetes pod | The deployment unit hosting an SPS process, meaning an in-process cache is replicated per pod by default. |
| thread-safe cache | A cache implementation safe under concurrent reads/writes from multiple request-handling threads. |
| lock contention | Performance loss when many threads block each other on shared locks, a risk in naive synchronized-map caches. |
| `LinkedHashMap` LRU | A basic way to implement LRU by maintaining access order and evicting the eldest entry; illustrative but slow under contention. |
| Caffeine | A high-performance Java caching library used in SPS for efficient concurrent in-memory caching. |
| Guava cache | Another Java caching implementation used as a benchmark/alternative compared against Caffeine. |
| Prometheus (DoorDash usage) | DoorDash’s metrics collection system used to record cache hit rate, latency, size, memory usage, and correctness signals. |
| Grafana (DoorDash usage) | Dashboarding system used to visualize Prometheus metrics over time, including cache hit-rate graphs. |
| dry-run rollout | A safety technique where the cache is “filled and checked” in parallel but not used to serve responses yet. |
| asynchronous verification thread | Background execution that compares cached vs Redis results without adding latency to the critical request path. |
| feature upload-time polling | Mechanism where SPS periodically polls metadata to learn a batch feature was re-uploaded, triggering eviction. |
| cold start | The period after a pod restart/deploy when the in-memory cache is empty, causing temporary low hit rates. |
| cache warmup via traffic shadowing | Warming a new pod’s cache by sending it a copy of production traffic so it builds hot entries quickly. |
| deserialization overhead | CPU time spent repeatedly decompressing and decoding feature values from Redis responses, especially for large embeddings. |
| cache sharding heuristic | A plan to route related requests to the same pods so their local caches capture more reuse, increasing effective capacity. |
| real-time feature refresh queue | A proposed Kafka stream of updates so SPS can update/evict cached values for frequently changing features. |
| embedding (vector) | A numeric vector representing an item (or other object) used as a model feature; can be large and expensive to decode repeatedly. |

## TL;DR (5 bullets max)

- **DoorDash’s SPS inference service was hammering Redis with repeated `HMGET` reads**, and Redis was a major cost center because it’s in-memory and must be highly available.
- **They proved caching ROI with offline simulation** by capturing SPS→Redis traffic (pcap) and replaying it through an LRU model, seeing ~**70%** hit rate at **1,000,000** entries and saturation after **~15 minutes**.
- **They shipped a pod-local, in-process LRU cache (Caffeine)** integrated around feature retrieval, with metrics for latency, hit rate, size, memory, and correctness.
- **Correctness came from controlled rollout + explicit eviction rules**, including batch-feature “upload-time” polling and feature-by-feature allow lists, plus dry-run verification.
- **Production results matched simulation** with a steady **~78%** hit rate, and they outlined next steps (warmup, cache sharding, caching deserialized objects, real-time refresh via Kafka).

## 1. Prerequisites — concepts you need first

### Feature stores for online inference

In simple terms: a feature store is the service that turns “entity ids + feature names” into “feature values” fast enough for online model inference.

Why it matters here: the whole blog is about reducing the cost and latency of those online feature reads without breaking correctness.

How it works (tiny example): suppose an ETA model needs `avg_prep_time_7d` and `merchant_location_vec`.

- SPS receives `(merchant_id=1426727, features=[avg_prep_time_7d, merchant_location_vec])`.
- The feature store returns the two values in milliseconds.
- If one value is missing, SPS uses a default (fallback) to keep inference moving.

### Redis hash access patterns (`HSET` + `HMGET`)

In simple terms: Redis hashes let you store many related fields under one key and fetch many fields in one round trip.

Why it matters here: SPS reads 10–100 fields per entity; batching them as one `HMGET` per entity reduces network overhead, but it also creates repeated *field lookups* that a client-side cache can exploit.

How it works (tiny example):

- Write two fields:
  - `HSET st_1426727 3842923820 <valueA>`
  - `HSET st_1426727 1170383926 <valueB>`
- Read both fields at once:
  - `HMGET st_1426727 3842923820 1170383926`

If many prediction requests reuse `st_1426727` and those same feature ids, caching can avoid those repeated reads.

### LRU eviction (and why it’s used)

In simple terms: LRU keeps recently used entries and evicts entries that haven’t been accessed for the longest time.

Why it matters here: SPS sees an enormous keyspace (billions of possible feature values). A bounded cache must throw something away; LRU is a strong baseline when “recently used tends to be used again soon.”

How it works (tiny example): capacity = 3 keys.

1. Access `A, B, C` → cache holds `[A, B, C]` (C most recent)
2. Access `A` → now `[B, C, A]`
3. Access `D` → evict least recent (`B`) → `[C, A, D]`

Hit rate depends heavily on request locality (how often keys repeat within the window of “last N keys”).

### In-process caching under high concurrency

In simple terms: an in-process cache is a shared memory map inside your service process, accessed by many request threads.

Why it matters here: SPS is multithreaded. A cache that locks a single global structure on every `get` can destroy throughput.

How it works (tiny example):

- Naive: `Collections.synchronizedMap(...)` means **one lock** guards all reads/writes.
- Better: a library like Caffeine uses concurrent algorithms and segmented structures to reduce contention.

A practical takeaway: for high-QPS services, pick cache implementations based on **contention behavior**, not just API correctness.

### Cache correctness vs feature freshness

In simple terms: caching is only safe if you can bound or detect staleness for values that change.

Why it matters here: the blog emphasizes “strict integrity requirements.” Returning an old feature value can change a model output.

How it works (tiny example):

- Batch feature changes once per day: safe to cache for minutes/hours if you evict when a new upload happens.
- Real-time feature changes continuously: safe caching requires faster refresh signals (short TTLs, invalidation streams, or per-key versioning).

DoorDash’s approach starts with batch features (easier correctness) and proposes a streaming invalidation path for real-time features.

### Offline trace-based cache simulation

In simple terms: you can estimate hit rate by replaying real production key-access traces through a simulated cache.

Why it matters here: it let DoorDash estimate ROI without deploying risky production logic changes.

How it works (tiny example): given a trace of looked-up keys `K1, K2, K1, K3, K2` and cache size 2:

- `K1` miss (store K1)
- `K2` miss (store K2)
- `K1` hit
- `K3` miss (evict LRU among K1/K2)
- `K2` depends on eviction history

This is essentially what DoorDash did, but from decoded `HMGET` packets captured from SPS.

## 2. The problem

📄 From the source: SPS serves online predictions in milliseconds and needs to fetch most features from a Redis-backed feature store.

📄 From the source: Redis is a major cost and maintenance burden because it is in-memory and must be provisioned with many large-memory instances for scale and availability.

📄 From the source: SPS retrieves **tens of millions of key/value pairs per second on average** from Redis. Typical per-entity `HMGET` requests include **10–100** fields.

📄 From the source: Many SPS→Redis requests are repeated, so Redis is doing redundant work. This wastes money and risks latency/reliability (overloaded Redis can cause slow reads, timeouts, and fallback-to-default behaviors).

📄 From the source: The team wants a solution that:

- Preserves integrity (no incorrect feature values)
- Improves scalability (less Redis load)
- Improves latency and reliability
- Is safe to roll out in a business-critical service

## 3. The solution at a glance

In simple terms: add a **client-side cache inside SPS** that stores recent `(entity_id, feature_id) -> feature_value` lookups. Serve hits from memory; fetch misses from Redis and fill the cache. Evict safely when features update.

```mermaid
flowchart LR
  subgraph Upstream[Upstream callers]
    C1["Search service"]
    C2["Logistics service"]
    C3["Fraud service"]
  end

  LB["Load balancer"]

  subgraph K8s["Kubernetes cluster"]
    P1["SPS pod A\n(Kotlin process)"]
    P2["SPS pod B\n(Kotlin process)"]
  end

  subgraph SPSA["Inside one SPS pod"]
    M["Model inference"]
    CF["Feature fetcher"]
    CA["Caffeine cache\n(LRU bounded)"]
  end

  subgraph FS["Feature store"]
    R1["Redis shard: Search"]
    R2["Redis shard: DeepRed"]
  end

  C1 --> LB
  C2 --> LB
  C3 --> LB
  LB --> P1
  LB --> P2

  P1 --> M
  M --> CF
  CF -->|"cache lookup"| CA
  CF -->|"miss: HMGET"| R1
  CF -->|"miss: HMGET"| R2
  R1 --> CF
  R2 --> CF
  CF -->|"fill cache"| CA
```

The key design idea is that SPS is already the “client” of Redis, so it can opportunistically cache responses locally with very low latency, as long as it has a correctness story for updates.

## 4. How it works — step by step

We’ll trace one concrete running example end-to-end.

### Running example

💭 Assumption / hypothetical: One SPS request includes two prediction queries:

- Query A: estimate ETA for delivery `d_9001` and merchant `m_1426727`
- Query B: rank a menu item for consumer `c_555` in market `market_12`

📄 From the source: Some features come directly from upstream context (e.g., search query term). Most must be loaded from Redis.

We’ll focus on one entity id `st_1426727` (using the blog’s style) and two features:

- `feature_name_A = daf_cs_p6m_consumer2vec_emb` (an embedding-like feature name from the blog)
- `feature_name_B = avg_order_size_7d` (hypothetical)

SPS stores/requests them as hashed feature ids:

- `fidA = xxHash32(feature_name_A) = 3842923820` (📄 from the source example)
- `fidB = xxHash32(feature_name_B) = 1170383926` (💭 hypothetical)

### Request flow (numbered)

1. SPS receives a prediction request containing one or more prediction queries.
2. SPS determines which features are already provided by the upstream caller.
3. SPS groups missing features by entity id.
4. For each `(entity_id, feature_id)` pair, SPS checks the pod-local cache.
5. SPS builds Redis `HMGET` calls only for cache misses per entity.
6. Redis returns raw compressed/serialized bytes (📄: Snappy + protobuf for some values).
7. SPS decompresses/deserializes into in-memory feature values.
8. SPS inserts returned values into the cache.
9. SPS completes feature population order:
   - request-provided features
   - Redis-fetched features
   - defaults for missing
10. SPS runs model inference and returns the prediction.

### Sequence diagram (cache hit vs miss)

```mermaid
sequenceDiagram
  participant U as Upstream service
  participant LB as Load balancer
  participant S as SPS pod
  participant C as In-process cache
  participant R as Redis shard

  U->>LB: Prediction request (many queries)
  LB->>S: Routed request
  S->>C: Lookup (st_1426727, fidA)
  alt Cache hit
    C-->>S: feature_value_A
  else Cache miss
    C-->>S: null
    S->>R: HMGET st_1426727 fidA fidB
    R-->>S: Raw values (Snappy, protobuf)
    S->>S: Decompress + deserialize
    S->>C: Put (st_1426727, fidA) and (st_1426727, fidB)
  end
  S-->>U: Prediction response
```

### Figure 1 (recreated): lifecycle of feature retrieval

📄 From the source: SPS populates features in this order:

1. Features passed in from the request
2. Features retrieved from Redis
3. Default feature value if not in Redis

```mermaid
flowchart TD
  Q["Prediction query arrives"] --> P1["Use features provided\nby upstream request"]
  P1 --> P2["Fetch remaining features\nfrom Redis (HMGET)"]
  P2 --> P3["Fill defaults for\nmissing features"]
  P3 --> OUT["Run model\nReturn prediction"]
```

## 5. Deep dive — internals

### Feature storage format in Redis

In simple terms: DoorDash stores many features for one entity under one Redis hash key (`entity_id`) and uses hashed feature names as fields.

📄 From the source: They hash feature names with `xxHash32` to reduce “repetitive storage costs of long strings.” This also shrinks network payloads when requesting many features.

Worked example (small):

| Logical feature name | Hashed id (field) | Stored under key |
|---|---:|---|
| `avg_order_size_7d` | `1170383926` (💭) | `st_1426727` |
| `daf_cs_p6m_consumer2vec_emb` | `3842923820` (📄) | `st_1426727` |

Then:

- Write path: `HSET st_1426727 3842923820 <bytes>`
- Read path: `HMGET st_1426727 3842923820 1170383926 ...`

🧠 Engineering knowledge: This layout optimizes for “many fields per entity” reads. It also aligns naturally with client-side caching because each field read is a stable tuple `(entity_id, field_id)`.

### Sharding by use case

In simple terms: they run multiple Redis clusters (“shards”) split by ML use case so one use case can scale without affecting others.

📄 From the source: Example shards include search and DeepRed.

🧠 Engineering knowledge: This reduces noisy-neighbor risk. It also affects caching: a cache key effectively includes “which shard,” because the same entity id/feature id could exist in different namespaces depending on routing.

### Why trace-based simulation is powerful

In simple terms: a cache is only as good as the real access locality. Simulating from real traffic avoids guessing.

📄 From the source: Their input was real `HMGET` commands reconstructed from packets. Their simulator looked at repeated keys and evaluated different cache sizes.

Worked example (tiny trace replay):

💭 Assumption / hypothetical: cache capacity = 3 entity-field keys.

| Trace event (decoded from packets) | Extracted cache keys | Result |
|---|---|---|
| `HMGET st_1 f1 f2` | `(st_1,f1)`, `(st_1,f2)` | miss, miss (cache now has 2 keys) |
| `HMGET st_2 f9` | `(st_2,f9)` | miss (cache now full) |
| `HMGET st_1 f1` | `(st_1,f1)` | hit (recently used stays) |
| `HMGET st_3 f7` | `(st_3,f7)` | miss, evict LRU key |

The key takeaway is that you can get **partial hits**: even if `HMGET st_1 f1 f2 ...` is new, some of its fields may already be cached.

Recreated key-extraction logic (from the source’s Python snippet):

- For each `HMGET <entity_id> <fid1> <fid2> ...` they treat each field read as a key:
  - `key = ("HMGET", entity_id, fid)`

Why this matters: it means the cache unit is **one entity-field**, not “the whole HMGET.” So a partial cache hit is possible: some fields hit, others miss.

### Figure 2 (recreated): simulated partial hit rate vs cache size

📄 From the source: They plotted simulated hit rate for the last 10,000 requests over five minutes in a single pod for varying LRU sizes.

Since we don’t have the image, here’s an ASCII recreation of the trend described (shape, not exact values):

```
Hit rate (%)
80 |                         ________  (LRU size ~1,000,000)
70 |                   _____/
60 |             _____/
50 |        ____/
40 |   ____/
30 |__/
   +------------------------------------
      time -> (traffic replay)

Smaller LRU sizes plateau lower and earlier.
```

📄 From the source: Their benchmark conclusion was ~70% hit rate at capacity 1,000,000 and saturation after ~15 minutes.

### Pod-local caching: where it sits and what it caches

In simple terms: the cache wraps “feature retrieval,” so the rest of SPS doesn’t need to know where values came from.

📄 From the source: On a miss, SPS requests missing values from Redis and populates the cache before returning to the caller.

Recreated Figure 3: “Redis feature retrieval with caching”

```mermaid
flowchart LR
  Q["Need features for entity_id"] --> K["Build (entity_id, feature_ids)"]
  K --> L["For each (entity_id, feature_id)\nlookup in cache"]
  L -->|"hit"| H["Return cached value"]
  L -->|"miss"| M["Batch misses per entity\nHMGET entity_id f1 f2 ..."]
  M --> R["Redis"]
  R --> B["Receive raw values\n(Snappy, protobuf)"]
  B --> D["Decompress + deserialize"]
  D --> P["Populate cache with misses"]
  P --> O["Return full feature map"]
  H --> O
```

🧠 Engineering knowledge: A subtle performance detail is where you cache:

- Caching *raw bytes* avoids repeated Redis calls but still pays decode costs each time.
- Caching *decoded objects* avoids both network and decode costs, but uses more memory and adds GC pressure.

DoorDash mentions this explicitly as a future optimization.

### Cache eviction and integrity

In simple terms: caching can only be correct if you avoid serving stale values after a feature updates.

📄 From the source: Their initial integrity strategy focused on batch features:

- Mark features uploaded to Redis by upload time.
- SPS polls upload-time metadata.
- When a feature is uploaded, SPS evicts **all cached values for that feature** across entities.

Tradeoff:

- 👍 Correctness is straightforward.
- 👎 Eviction can be wasteful (throws away many still-valid values), but they found it a good integrity tradeoff.

Worked example:

- Suppose `fidB = avg_order_size_7d` is uploaded nightly.
- SPS detects “upload_time changed” for `fidB`.
- SPS evicts every cached key matching `(*, fidB)`.

This turns correctness into a manageable “global invalidation per feature” problem rather than a per-entity invalidation problem.

### Thread safety, contention, and why naive LRU is slow

In simple terms: a cache for SPS must handle many simultaneous `get`s and `put`s without turning into a lock bottleneck.

📄 From the source: They showed a Kotlin LRU via `LinkedHashMap` + `Collections.synchronizedMap` as an example but warned it would not perform well under high concurrency, since the whole internal linked list is locked per lookup/insert.

🧠 Engineering knowledge: The access-order list in `LinkedHashMap` is a shared mutable structure. Even reads mutate it (to move the entry to “most recent”), which makes true read-only concurrency hard.

This explains why high-performance caches often use:

- concurrency-friendly data structures
- “write buffers” or striped locks
- approximate policies or sampling to reduce metadata contention

### Observability: what to measure for a cache rollout

In simple terms: you can’t ship a cache safely unless you can see hit rate and detect incorrect results.

📄 From the source: They tracked cache metrics (latency, hit rate, size, memory usage, request count, correctness) using Prometheus + Grafana.

🧠 Engineering knowledge: For correctness, you typically want at least:

- a sampled “compare cached vs source-of-truth” check
- a counter for mismatches (by feature)
- alerts on mismatch spikes

DoorDash implemented a dry-run verification path exactly for this.

Worked example (a minimal cache dashboard):

| Metric | Type | Why it matters |
|---|---|---|
| `cache_get_total{result="hit"|"miss"}` | counter | Produces hit rate and shows whether changes improve locality. |
| `cache_latency_ms` | histogram | Detects whether cache lookups add overhead or tail latency. |
| `cache_size_entries` | gauge | Confirms capacity and whether the cache is saturated. |
| `cache_evictions_total` | counter | Spikes indicate churn (e.g., refresh storms) and correlate with hit-rate dips. |
| `cache_mismatch_total` | counter | Correctness signal from dry-run comparisons (cached vs Redis). |
| `redis_hmget_latency_ms` | histogram | Lets you see whether caching reduces backend latency/queueing. |

### Safe rollout pattern: allow list + dry-run + ramp

In simple terms: treat caching like a migration, not a code change.

📄 From the source: DoorDash’s rollout stages:

1. Start with an allow list of cacheable features.
2. Add a parallel code path that simulates caching and compares results to the normal Redis path.
3. Run comparisons asynchronously to avoid latency overhead.
4. Fix bugs until hit rates and correctness stabilize.
5. Start serving from cache at a controlled percentage and bounded size.
6. Gradually expand.

Recreated Figure 4: cache hit-rate in production (qualitative)

📄 From the source: steady hit rate around 78%, sharp drops on deploys, smaller drops on feature refresh.

```
Hit rate (%)
90 |
80 |--------------------\___/--------------------  (~78% steady)
70 |                     \__ small drops (refresh)
60 |
50 |          \________ deployment drop
   +--------------------------------------------
     time ->
```

### Future improvement 1: cold start and cache warmup

In simple terms: pod-local caches reset on restarts, so you temporarily lose the hit-rate benefit.

📄 From the source: Their idea is to “shadow” production traffic to a newly started process to warm its cache.

🧠 Engineering knowledge: This is similar to warming CDN edges or JVM JIT warmup:

- You want to prepopulate the hot set before the pod takes full load.
- You must ensure shadow traffic doesn’t double-hit Redis (otherwise you might add load).

Worked example (warmup flow):

📄 From the source: warm by shadowing production traffic to a newly started process.

💭 Assumption / hypothetical: a safe warmup pattern is to **mirror request keys + resolved values** from an active pod into the new pod’s cache, so warmup doesn’t create extra Redis reads.

```mermaid
flowchart LR
  U["Upstream traffic"] --> LB["Load balancer"]
  LB --> A["Active SPS pod\n(serving)"]
  A --> R["Redis"]
  R --> A
  A -->|"serve response"| U

  A -->|"mirror keys+values\nfor warmup"| W["New SPS pod\n(warming cache)"]
  W --> C["In-process cache\n(prepopulated)"]
```

### Future improvement 2: caching deserialized objects

In simple terms: if the cache stores decoded objects instead of raw bytes, you can skip decompression/deserialization on cache hits.

📄 From the source: This matters especially for large embeddings.

Recreated Figure 5: optimized caching workflow

```mermaid
flowchart LR
  A["Redis response bytes"] --> B["Snappy decompress"]
  B --> C["Protobuf deserialize"]
  C --> D["In-memory object"]
  D --> E["Store object in cache"]

  F["Next lookup"] -->|"cache hit"| E
  E --> G["Return object\n(no decompress needed)"]
```

🧠 Engineering knowledge: The cost is memory + GC. Large object graphs can increase pause times, so you often bound by:

- weight-based eviction (bytes) rather than entry count
- storing compact representations

### Future improvement 3: cache sharding to multiply effective capacity

In simple terms: with pod-local caches, you’re replicating entries across pods. If you route related requests to the same pods, each pod’s cache captures a different slice of the hot set.

📄 From the source: Their heuristic example is sharding ETA requests by merchant location.

Recreated concept as a diagram:

```mermaid
flowchart TB
  Q["Incoming ETA requests"] --> R["Router\n(shard by merchant location)"]
  R --> P1["SPS pod group 1\n(cache A)"]
  R --> P2["SPS pod group 2\n(cache B)"]
  R --> P3["SPS pod group 3\n(cache C)"]

  P1 -->|"miss"| RS["Redis shard"]
  P2 -->|"miss"| RS
  P3 -->|"miss"| RS
```

🧠 Engineering knowledge: This trades off load balance vs locality. If one shard becomes hot, you can create a hot partition problem at the router level.

### Future improvement 4: real-time feature updates via Kafka

In simple terms: you need a fast signal that “this feature changed” so you can update or evict cached values quickly.

📄 From the source: Proposed design:

- Riviera writes updated real-time features to Redis.
- Riviera also writes updates to a Kafka queue.
- SPS consumes that queue and updates its cache.

Recreated Figure 6: real-time feature cache refreshing

```mermaid
flowchart LR
  RT["Real-time feature computation\n(Riviera)"] -->|"write"| RD["Redis feature store"]
  RT -->|"publish update"| K["Kafka: feature_updates topic"]

  subgraph SPS["SPS pods"]
    C1["Cache in pod A"]
    C2["Cache in pod B"]
  end

  K -->|"consume updates"| C1
  K -->|"consume updates"| C2
```

🧠 Engineering knowledge: In practice you still need to solve:

- ordering (updates vs reads)
- backpressure (consumer lag)
- idempotency (duplicate messages)

But the core insight stands: **event-driven invalidation** is a scalable way to maintain cache integrity for fast-changing features.

## 6. Scaling & performance math

We’ll do rough back-of-envelope math using only source-provided anchors and clearly labeled assumptions.

### How much Redis load can a ~78% hit rate remove?

📄 From the source: SPS retrieves **tens of millions of key/value pairs per second on average** from Redis.

💭 Assumption / hypothetical: Suppose it’s 20 million key/value pair reads/sec.

- Without cache: Redis serves 20M reads/sec.
- With 78% cache hit rate (📄: steady ~78% in one cluster):
  - Redis serves only the misses: 22% of reads
  - Redis reads/sec 
    
    \[
    20M \times 0.22 \approx 4.4M\ \text{reads/sec}
    \]

That’s a **~4.5× reduction** in read load (and network/CPU overhead around reads).

Even if your actual baseline is different, the proportional reduction holds: Redis load scales with miss rate.

### Why “saturation after ~15 minutes” matters

📄 From the source: cache saturates after ~15 minutes of production traffic.

Interpretation:

- Your hot set over 15 minutes is roughly the size of the cache (at the chosen capacity).
- After saturation, hit rate stabilizes because evictions balance inserts.

💭 Assumption / hypothetical: if the cache capacity is 1,000,000 entries and saturation is 15 minutes, then insert rate is on the order of:

\[
1,000,000 / 900\ \text{s} \approx 1,111\ \text{new keys/sec}
\]

This is *not* the request rate; it’s the rate of distinct entity-field keys entering the hot set.

### Latency impact intuition

📄 From the source: caching was expected to improve latency, reliability, and scalability.

🧠 Engineering knowledge: For a synchronous online prediction, the latency impact of caching comes from:

- eliminating network round trips to Redis on hits
- reducing server-side queueing in Redis by lowering load

A 78% hit rate means most requests avoid at least some Redis lookups, which can cut tail latency if Redis was a tail contributor.

### What changes at 10× and 100× scale

At higher scale, two things tend to get harder:

- The cost of Redis (RAM-heavy) grows roughly with stored data and required throughput.
- A pod-local cache consumes memory per pod; if you add pods, you may add total cache memory linearly.

Caching helps most when:

- locality increases with traffic (more repeats)
- Redis is the bottleneck (network/CPU/queueing)

But caching can hurt if:

- hit rate collapses due to poor locality
- invalidation becomes too expensive (frequent refresh evictions)
- cold start churn becomes constant (frequent deploys, autoscaling)

DoorDash’s proposed warmup + sharding + event-driven refresh are the typical answers to those scale stressors.

## 7. Design decisions & alternatives

### Why “pod-local client-side cache” is a good first layer

📄 From the source: It’s low-friction to implement (wrap feature retrieval), and can be rolled out gradually with dry-run verification.

🧠 Engineering knowledge: It also avoids adding a new network hop (unlike a separate cache service).

### Alternatives (and when you’d choose them)

| Option | What it is | Pros | Cons | When to choose |
|---|---|---|---|---|
| Pod-local in-process cache (DoorDash’s step 1) | Cache inside each SPS process | Fastest hits, simplest rollout, no extra infra | Replicated across pods, cold starts, memory per pod | When you need quick wins and can tolerate per-pod memory |
| Shared distributed cache layer | A cache service between SPS and Redis | Better utilization, less duplication | Adds network hop, new failure modes, needs scaling | When you want higher effective capacity and can run another tier |
| Redis-side caching tweaks | Tune Redis, add replicas, adjust data model | Keeps semantics centralized | Still RAM-expensive; may not cut client overhead | When Redis is not overloaded but needs tuning |
| Change storage backend | Move features to cheaper store | Potential cost savings | Risky migration; may increase latency | When caching headroom is not enough and you need cost step-function |
| TTL-based caching | Cache entries expire after N seconds | Simple correctness bound | Hard to pick TTL, can cause thundering herds | When feature freshness can be approximated by time |
| Event-driven invalidation (DoorDash future) | Consume feature updates and refresh cache | Strong correctness for real-time | Requires streaming infra, ordering/idempotency | When you have frequent updates and strict freshness |

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Cache returns stale value (missing invalidation) | Dry-run mismatch counters, sampled compares, model output drift | Wrong predictions, degraded product decisions | Disable caching for feature, flush cache, fix refresh logic | Event-driven invalidation, versioning, conservative allow list |
| Cache lock contention | High CPU, increased p99 latency, low throughput | Latency regressions, timeouts | Switch implementation (e.g., Caffeine), tune concurrency | Benchmark under load; avoid global locks |
| Cache memory pressure / OOM | Pod restarts, memory metrics, eviction spikes | Instability, cold-start hit-rate loss | Reduce capacity, weight-based eviction | Memory limits, weight-based policies, monitor heap |
| Cold start after deploy | Hit-rate graph drops on deploy | Temporary higher Redis load, latency spikes | Warmup, gradual traffic ramp | Shadow traffic warmup; progressive rollouts |
| Feature refresh storm (batch uploads) | Many evictions, hit-rate dips | Redis load spikes; hit-rate drops | Stagger uploads, adjust eviction batching | Schedule uploads; use per-feature versions to avoid full evict |
| Redis degradation | Upstream timeouts, rising Redis latency | Defaults used more often; model quality drop | Fallback to defaults, circuit breakers | Reduce load via caching; capacity planning |
| Kafka invalidation lag (future design) | Consumer lag metrics | Stale cache for real-time features | Catch up consumers; fall back to TTL | Scale consumers; backpressure handling |

## 9. Critical evaluation

Strengths (why this likely worked):

- 📄 + 🧠: **Trace-based simulation** reduces guesswork and gives a credible hit-rate estimate.
- 📄: **Staged rollout with dry-run correctness checks** is the right pattern for business-critical paths.
- 📄: Choosing **Caffeine** acknowledges real concurrency constraints.
- 📄: Their invalidation strategy is explicit (batch upload-time polling) rather than hand-wavy.

Weaknesses / hidden assumptions:

- 🧠 Engineering knowledge: Pod-local caching assumes strong locality *within each pod*. If load balancing sprays requests randomly across pods, locality can be weaker, lowering hit rate.
- 📄: Batch-feature eviction “evict all values for that feature” can be expensive; depending on feature cardinality, it can cause sharp hit-rate dips.
- 🧠: Caching decoded objects improves CPU but can increase GC and memory fragmentation.

Improvements (aligned with their roadmap):

- Event-driven invalidation for real-time features (Kafka) to preserve freshness without heavy polling.
- Smarter sharding / request routing to increase per-pod locality.
- Warmup strategies to smooth deploy hit-rate cliffs.

## 10. Interview angle (Staff / Principal)

How to present this design:

- Start with constraints: online inference, strict latency + correctness.
- Quantify the pain: Redis is RAM-heavy and a cost center; SPS reads tens of millions of key/value pairs/sec.
- Describe validation: production trace capture → offline LRU simulation → estimated hit rate and saturation.
- Describe safe rollout: allow list + dry-run compare + async verification + ramp.
- Describe integrity story: batch upload-time invalidation + roadmap for real-time invalidation.

Follow-up questions (with model answers):

1) **Q: Why is client-side caching safer than changing the feature store backend first?**

<details><summary>Answer</summary>
It’s reversible and scoped. You can verify correctness by comparing cached vs Redis responses in production without serving from cache. Backend migrations change persistence and serving semantics and are harder to roll back.
</details>

2) **Q: What cache key would you use in SPS?**

<details><summary>Answer</summary>
At minimum `(shard/use_case, entity_id, feature_id)` where `feature_id` is the xxHash32’d field id. The source’s simulator effectively used `(HMGET, entity_id, field)` which maps to the same concept.
</details>

3) **Q: How do you keep correctness when features update?**

<details><summary>Answer</summary>
For batch features, treat “feature upload” as a global version bump and evict all cached values for that feature when the version changes (DoorDash’s polling strategy). For real-time, move to event-driven invalidation via an update stream (their Kafka proposal) or use per-key versions/TTLs.
</details>

4) **Q: What can go wrong with an LRU implemented via `LinkedHashMap` + synchronization?**

<details><summary>Answer</summary>
Contention. `LinkedHashMap` updates access order on reads, so every `get` can mutate shared state. Wrapping it in a global synchronized map serializes cache operations and can tank throughput in a multithreaded service.
</details>

5) **Q: Why can cache hit rate drop on deployments?**

<details><summary>Answer</summary>
Because in-process caches are wiped on restart. New pods start empty, so hit rate temporarily drops until the hot set is rebuilt. DoorDash saw sharp drops on deploys and proposed warmup via shadow traffic.
</details>

6) **Q: How would you decide between “cache raw bytes” vs “cache decoded objects”?**

<details><summary>Answer</summary>
Measure CPU and memory. Caching raw bytes saves network/Redis load but still pays decode cost. Caching objects saves CPU on hits but increases memory and GC pressure. For large embeddings, object caching can be worthwhile if memory budgets allow.
</details>

Common mistakes to avoid in an interview:

- Presenting caching as “easy” without a correctness/invalidation plan.
- Ignoring concurrency and lock contention.
- Not discussing rollout safety (dry-run, allow list, ramp).
- Not acknowledging cold start effects for in-process caches.

## 11. Key insights & reusable patterns

- Validate caching with **production trace replay** before shipping.
- Start with the simplest correct invalidation (batch features) and expand.
- Ship caches with **correctness checks**, not just hit-rate metrics.
- In-process caches must be chosen for **contention behavior**.
- Treat caching as part of a path to cheaper storage backends.

## 12. Common misconceptions

- “High hit rate guarantees correctness.” Incorrect; hit rate says nothing about staleness.
- “An LRU is always optimal.” It’s a baseline; locality patterns can favor other policies.
- “Client-side caching always reduces backend cost.” Only if cache locality is strong and memory per pod is affordable.
- “Compression makes caching unnecessary.” Compression reduces bandwidth, but caching removes backend work and round trips.

## 13. Revision cheat sheet

- **Data model**: `HSET entity_id feature_id value` and `HMGET entity_id feature_id...`.
- **Key trick**: hash feature names with `xxHash32`.
- **Simulation**: capture SPS→Redis traffic (pcap), parse `HMGET`, replay through LRU.
- **Findings**: ~70% hit at 1,000,000 entries; saturation after ~15 minutes; live ~78% steady.
- **Implementation**: in-process LRU cache (Caffeine) around feature retrieval.
- **Correctness**: batch upload-time polling → per-feature eviction; real-time needs streaming invalidation.
- **Operations**: watch hit rate, latency, size, memory, and mismatch metrics; expect deploy cold-start drops.

## 14. Self-test questions

1) Why does hashing feature names help the Redis storage format?

<details><summary>Answer</summary>
It reduces the size of stored/transmitted identifiers (32-bit integers instead of long strings), lowering memory and network overhead when you request many features.
</details>

2) In the DoorDash design, what is the natural cache key?

<details><summary>Answer</summary>
An entity-field lookup: `(entity_id, feature_id)` (and in practice also the shard/use-case namespace).
</details>

3) What does “partial hit rate” mean for an `HMGET` request?

<details><summary>Answer</summary>
Some requested fields are in cache (hits) while others are not (misses), so SPS can batch only the missing fields to Redis.
</details>

4) Why can `Collections.synchronizedMap` hurt performance in SPS?

<details><summary>Answer</summary>
It serializes access on a single lock; at high concurrency, threads block each other on every cache operation, increasing latency and reducing throughput.
</details>

5) Why is evicting all cached values for a feature on batch upload correct but potentially expensive?

<details><summary>Answer</summary>
It guarantees no stale value for that feature remains, but it discards values for every entity at once, temporarily lowering hit rate and increasing Redis load.
</details>

6) What operational signal in Figure 4 indicates deployment vs refresh?

<details><summary>Answer</summary>
A sharp, large hit-rate drop indicates deployments (cache reset). Smaller periodic dips indicate feature refreshing/evictions.
</details>

7) Why does cache sharding increase effective capacity?

<details><summary>Answer</summary>
If each pod sees a different subset of keys (due to routing by an id), caches are less duplicated and collectively cover a larger hot set.
</details>

8) What extra problems appear if SPS refreshes cache from a Kafka updates topic?

<details><summary>Answer</summary>
You must handle ordering, lag/backpressure, duplicates (idempotency), and consistency between updates and reads so you don’t reintroduce staleness.
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Title / claim | Client-side caching improved feature store performance by 70% | 📰 (overall), TL;DR |
| Intro: scale | Millions of predictions/sec; ML across search/reco/logistics/fraud | 📰 first paragraphs; Problem |
| SPS description | SPS is Kotlin microservice in Kubernetes pods behind load balancing | 📰; Keywords (SPS, Kotlin, pod); Architecture diagram |
| Feature examples | numeric, categorical, embedding vectors; images as vectors | 📰; Keywords (feature, embedding) |
| Feature store backend | Feature store powered by large Redis clusters; TBs of memory | 📰; Problem |
| Constraints | Milliseconds + strict integrity requirements | 📰; Problem; Correctness deep dive |
| Motivation | Add microservice-level caching layer to reduce Redis load; repeated requests | 📰; TL;DR; Solution at a glance |
| Optimizations mentioned | encoding/compression/batching exist already | 📰; Deep dive (format, Snappy/protobuf, HMGET) |
| Feature upload pipelines | Batch via Fabricator; real-time via Kafka via Riviera | 📰; Keywords (Fabricator, Riviera, Kafka) |
| Naming + hashing | Feature names hashed by xxHash32; example hash = 3842923820 | 📰; Deep dive (storage format); Running example |
| Redis write format | `HSET entity_id xxHash32(feature_name) feature_value` | 📰; Prereq (Redis hash); Deep dive |
| Redis read format | `HMGET entity_id ...` for multiple entity IDs | 📰; Prereq; Step-by-step |
| Serialization/compression | Long values via protobuf; traffic compressed with Snappy | 📰; Keywords; Deep dive; Figure 5 |
| Earlier post reference | Design principles in earlier feature store post | Access notes (missing); Critical evaluation (limits) |
| Lifecycle of retrieval (Fig 1) | request features → Redis → defaults | Figure 1 recreated; Step-by-step |
| Sharded clusters | Partition by use case; example search and DeepRed | 📰; Deep dive (sharding); Keywords |
| Batch size | 10–100 feature names per entity | 📰; Problem; Prereq |
| Throughput | Tens of millions of key/value pairs/sec on average | Problem; Scaling math |
| Scalability problem | Billions of requests/day, billions of rows; costly in-memory | Problem |
| Goals | Improve latency, reliability, scalability; enable cheaper backends | 📰; Problem; Design decisions |
| Validation approach | Use simulation before prod migration | 📰; Deep dive (simulation) |
| Instrumentation tools | Capture traffic with pcap/tcpdump; reorder with tcpflow | 📰; Keywords; Simulation deep dive |
| Example HMGET | Sample HMGET command with entity id and hashed fields | 📰; Prereq; Sequence diagram |
| Python simulation snippet | Parse HMGET, simulate LRU, compute hit rate | Deep dive (key extraction), Prereq |
| Simulated results | ~70% hit with capacity 1,000,000; saturation after 15 minutes | 📰; TL;DR; Figure 2; Scaling math |
| Methodology list | tcpdump 15 min → parse → simulate → plot | 📰; Deep dive |
| Implementation | In-memory pod-local cache around feature retrieval | 📰; Solution; Figure 3 |
| Need eviction | Can’t store billions of values per pod; choose LRU | 📰; Prereq (LRU); Deep dive |
| Concurrency constraint | SPS multithreaded; cache must be thread-safe; locks matter | 📰; Prereq (concurrency); Deep dive |
| Observability | Use Prometheus/Grafana; log hit rate, latency, size, memory, correctness | 📰; Keywords; Observability deep dive |
| Kotlin cache interface | Base `Cache<K,V>` interface defined | Deep dive (thread safety discussion references design) |
| Naive implementations | Unbounded cache and LinkedHashMap LRU shown; synchronizedMap is slow | 📰; Deep dive (contention) |
| Library choice | Caffeine best; beats LinkedHashMap and Guava | 📰; Keywords; Deep dive |
| Integration | Intercept retrieval, check cache first; fill cache from Redis misses | 📰; Step-by-step; Figure 3 |
| Feature freshness | Some real-time features update frequently; need eviction strategy | 📰; Correctness deep dive |
| Batch eviction | Poll upload-time marking; evict all values for updated feature | Correctness deep dive |
| Rollout safety | Allow list, dry-run parallel path, async compare | 📰; Safe rollout deep dive |
| Dry-run findings | Initially low hit due to bugs; comparisons found refresh gaps | 📰; Safe rollout deep dive |
| Live ramp | Control percent traffic and cache size | 📰; Safe rollout deep dive |
| Live results (Fig 4) | Hit-rate matches simulation; steady ~78%; drops on deploy/refresh | 📰; Figure 4 recreation; Scaling math |
| Future: cold start | Restarts empty cache; warm by shadowing traffic | Deep dive (future 1) |
| Future: deserialization overhead | Cache deserialized objects to avoid repeated decode (Fig 5) | Deep dive (future 2); Figure 5 |
| Future: cache sharding | Shard by app-specific id to improve hit, multiply capacity | Deep dive (future 3) |
| Future: real-time features | Riviera writes updates to Redis + Kafka; SPS consumes to refresh (Fig 6) | Deep dive (future 4); Figure 6 |
| Conclusion | Caching rolled out safely; enables cost-effective storage tiers | 📰 conclusion; Key insights |
| Acknowledgments | Names of contributors | (Omitted from main narrative as non-technical; mention here) |

## References

- DoorDash Engineering Blog: [How We Applied Client-Side Caching to Improve Feature Store Performance by 70%](https://careersatdoordash.com/blog/how-we-applied-client-side-caching/)
