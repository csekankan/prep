# Swiggy Serviceability Platform — Explained

> **Concept:** 09-scalability-performance-and-reliability
> **Source:** [What Serviceability means at Swiggy?](https://bytes.swiggy.com/what-serviceability-means-at-swiggy-c94c1aad352a) · Swiggy Bytes · 2020-12-16 · [Designing the Serviceability Platform at Swiggy for High Scale — Part 1](https://bytes.swiggy.com/designing-the-serviceability-platform-at-swiggy-for-high-scale-part-1-751a631f0379) · 2021-06-28 · [Designing the Serviceability Platform at Swiggy for High Scale — Part 2](https://bytes.swiggy.com/designing-the-serviceability-platform-at-swiggy-for-high-scale-part-2-ab20365fbc23) · 2021-09-05
> **Related sources used:** none
> **Access notes:** Provided as local cached full-text copies (Part 0 and Part 1 from a Freedium mirror, Part 2 copied from Medium). Original images weren’t captured; diagrams below are recreated from the text.
> **Reading time:** ~55 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

Serviceability is Swiggy’s pre-order “can we safely promise this?” system.
It runs **before** you place an order: on home/listing/search, on restaurant menu, and again on cart/checkout.

The core idea across the series is:
- **Don’t show/accept what you can’t fulfill.**
- Compute a serviceability decision from multiple signals (geo, distance, fleet capacity/stress, ETA predictions, surge), under a strict latency budget.
- Build **fault-tolerant fallbacks at every layer**, because if serviceability fails, the pre-order funnel is effectively down.

### 📰 Post 0 — “What Serviceability means at Swiggy?” (Dec 2020)

📄 From the source: The post frames serviceability using a story: a customer tries to order from a restaurant and sees *“unserviceable from your location”*.
It explains why delivery systems must start in the **pre-order** stage, not only after checkout.

📄 From the source: The system must solve multiple pre-order problems:
- **GeoFiltering**: filter the global set of outlets to those plausibly deliverable to the customer’s location.
- **Distance**: compute *route distance* (not straight-line) from outlet to customer.
- **Demand–supply equilibrium**: prevent overbooking when demand spikes but delivery partner supply cannot scale instantly.
- **Delivery time promise**: predict “time to deliver” and show it up-front.
- **Surge**: optionally raise price to reduce demand during stress.
- **Final decision**: combine these into what gets shown/accepted.

📄 From the source: GeoFiltering is not just “circle radius around the customer.”
A pure radius lacks **directionality** (different roads, traffic, geography). Swiggy uses:
- **Clusters** (geographic regions) and a **point-in-polygon** (PIP) search to locate the customer cluster.
- Then a **directional discovery** of connected pickup clusters, and an eligibility list of outlets in those clusters.

📄 From the source: Distance computation is a major scaling challenge.
A typical customer has **~2000–2500 nearby outlets**. With **100k listing requests/min**, naïvely that’s **~200 million distance calculations/min**.
Swiggy uses OpenStreetMap and Google Directions (mostly OSM), and OSM involves **A* bidirectional search** on a big road graph, which is expensive.

📄 From the source: Stress and graceful degradation is described as a **finite state machine (FSM)** per zone/region.
Under stress, Swiggy gradually tightens serviceability (for example, rejecting long last-miles) until demand and supply return toward equilibrium, then relaxes.

📄 From the source: Delivery time prediction is decomposed into legs:
- assignment delay
- first mile time
- prep time
- rider wait time
- last mile time (including a “last last mile” doorstep component)
Swiggy uses anonymized historical order data + real-time signals to predict these.

📄 From the source: The post states a performance requirement: overall serviceability evaluation should happen in **< 0.1 seconds** for good UX (listing), and extra checks on menu/cart must run in a few ms.
It tees up later posts to explain the high-scale architecture.

### 📰 Post 1 — “Designing the Serviceability Platform… Part 1” (Jun 2021)

📄 From the source: The system evaluates serviceability for many pickup-drop pairs across screens.
If serviceability fails, pre-order flow is “down,” so availability is critical.

📄 From the source: Scale and latency targets are restated:
- ~**200 million evaluations/min** (100k visits/min × 2000 pickups)
- **P99 < 200 ms** end-to-end

📄 From the source: **GeoFiltering at scale**
- Customer and pickup regions are “clusters.”
- Core problem: finding the customer’s cluster (PIP) without checking thousands of polygons every request.
- Solution: build an in-memory **GeoHash index** of clusters.
  - Key: GeoHash at some resolution.
  - Value: list of clusters whose polygon overlaps that GeoHash cell.
- At runtime: compute the customer GeoHash key → fetch candidate clusters → run PIP on that small set.
- Connected pickup clusters are then fetched from a fast in-memory local cache; pickup points are PIP’d into these clusters.
- Horizontal scale: replicate GeoHash index + caches across nodes.

📄 From the source: **GeoFiltering fault tolerance**
- If customer location belongs to no cluster, or if GeoHash index/cache fails, fallback to **radial** filtering (circle of fixed radius).

📄 From the source: **Distance calculations at scale**
- Distance service needs **< 1 ms per origin-destination pair**, at ~200M pairs/min.
- It chooses between **Google Directions** and **OpenStreetMap** based on accuracy vs cost and “signals” like past order patterns.

📄 From the source: **Distance caching with GeoHashes**
- You can’t cache by raw lat/lng (infinite key space).
- Use GeoHash strings as discrete keys.
- GeoHash resolution tradeoff:
  - higher resolution (e.g., level 8) → more accurate but huge key space
  - lower resolution (e.g., level 7) → fewer keys but more approximation error
- Swiggy found **level 8** to have “optimal error” for accuracy, but caching the full L8 × L8 space is impossible (hundreds of billions).
- Mitigations:
  - cache only origin-destination pairs with high order density
  - choose L7 vs L8 per pair based on order patterns

📄 From the source: **Cache operations and safety controls**
- Expiry for size control and third-party caching obligations.
- A **High Water Mark** triggers evictions to stabilize resources.
- A **Stop Write** threshold prevents adding new keys beyond a higher resource limit.
- Partition the cache; replicate partitions for availability; horizontally scale with more nodes.

📄 From the source: **Distance fault tolerance**
- On cache miss: fallback to real-time OSM A* bidirectional search.
- If that fails: fallback to **Haversine** (straight-line) distance.
- For large-scale cache failure: maintain a **logically separate secondary failover cache cluster** and fail over quickly.

### 📰 Post 2 — “Designing the Serviceability Platform… Part 2” (Sep 2021)

📄 From the source: This post covers Stress/Graceful Degradation, Predictions, and Aggregations.

📄 From the source: **Stress calculations + graceful degradation at scale**
- Stress means demand is much more than supply in a locality.
- Goal: don’t immediately “shut off everything,” instead gradually reduce serviceability and then restore it as stress eases.
- Implementation: **FSM per locality** with discrete stress states and transition conditions driven by ingested signals.
- State changes are broadcast to multiple dependent systems via **webhooks**; webhook layer retries failed calls to reduce discrepancies.
- Scaling: thousands of localities, FSM evaluated **every minute**.
  - Partition the set of localities across worker nodes.
  - Workers coordinate so each healthy node runs a disjoint subset.
  - When nodes join/leave, localities are repartitioned and reassigned.

📄 From the source: **Hyperlocal stress**
- Locality-level stress is suboptimal because rider distribution differs around specific pickup points.
- Hyperlocal stress ingests near-real-time delivery partner distribution/availability.
- Scaling: distribute hyperlocal jobs across workers using a **stream**.
  - Workers listen to the stream, compute stress for all pickups in that locality.
  - Publish results to a **pub/sub channel**.
  - Serviceability decision service reads from pub/sub and caches locally.

📄 From the source: **Predictions fault tolerance**
- Predictions component pulls ML model outputs (assignment delay, first mile, prep, wait, last mile; and batching impact).
- Models are served by a scalable/elastic “Data Science Platform” layer.
- Failures: DS platform degraded/down, connectivity issues, model errors for specific requests.
- Fallback: lightweight statistical models (moving day averages + linear regression) computed daily using **past 3 weeks** of locality data.
  - A generator persists parameters to a datastore.
  - Prediction service loads parameters in memory for fast fallback predictions.

📄 From the source: **Efficient + fault-tolerant aggregation**
- Serviceability depends on multiple internal computations and external systems (e.g., customer segments, favourites).
- If called serially, latency is too high; if any step fails, the whole request fails.
- Aggregator executes a dependency graph: start a job when its dependencies are satisfied; run independent jobs concurrently at some concurrency limit.
- Aggregator also implements per-component fallback paths.

📄 From the source: **Top-level fault tolerance**
- Even if aggregator is resilient, it can still degrade.
- A “fallback serviceability service” is a **lightweight, logically separated** implementation with minimal dependencies to survive spikes and failures.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Serviceability | Pre-order decision system that decides which outlets are eligible, and what ETAs/prices can be promised, so Swiggy doesn’t accept orders it can’t fulfill. |
| Pre-order phase | The browsing/search/menu/cart stage before an order is placed, where eligibility and ETA promises are computed. |
| Order fulfillment phase | Post-checkout execution, pickup and delivery. Used here to contrast with pre-order needs. |
| GeoFiltering | Filtering eligible pickup outlets for a customer drop location based on geography and connectivity constraints. |
| Directional GeoFiltering | GeoFiltering using region boundaries and connectivity (not a uniform circle), so serviceability differs by direction due to roads/traffic/geography. |
| Radial GeoFiltering | Fallback approach: select pickups inside an imaginary circle of radius X around customer location. |
| Cluster | Swiggy’s defined geographic region polygon used for routing/eligibility decisions; both pickup and drop are mapped to clusters. |
| Point-in-polygon (PIP) | A geometric test for whether a location point lies inside a cluster polygon. |
| GeoHash | An alphanumeric encoding of a lat/lng into a grid cell at a chosen resolution, used to discretize location space. |
| GeoHash resolution (level 7/8) | GeoHash “precision”: higher means smaller cells (more accurate, more keys). Lower means larger cells (less accurate, fewer keys). |
| In-memory GeoHash index | Map from GeoHash cell → candidate clusters overlapping that cell, stored in memory to avoid scanning all cluster polygons. |
| Route distance | Distance along roads (what a rider travels), not straight-line distance. |
| OpenStreetMap (OSM) | Map/road network dataset used for on-device/first-party routing computations. |
| Google Directions | Third-party routing API used as a distance source in some cases. |
| A* bidirectional search | Shortest path algorithm run simultaneously from source and destination on a road graph to speed search, but still compute-intensive. |
| Distance service | Component that computes/serves shortest route distances for many pickup-drop pairs. |
| Distance cache | Cache of precomputed distances keyed by discretized (GeoHash) origin and destination to reduce expensive routing computations. |
| Cache key explosion | The risk that too-fine discretization creates an impractically large number of cache keys (e.g., L8 origin × L8 destination). |
| Order density | Concentration of historical orders for an origin-destination area pair, used to decide where caching effort pays off. |
| Expiry / TTL | Cache entries expire periodically to bound size and to satisfy third-party caching obligations. |
| High Water Mark | Resource usage threshold beyond which evictions start to keep cache stable/available. |
| Stop Write | Higher threshold where new writes are blocked to prevent cache from destabilizing. |
| Partitioning (cache) | Splitting a huge cache key space across nodes, each responsible for a subset. |
| Replication (cache) | Keeping copies of partitions on multiple nodes so reads continue during node failure. |
| Secondary failover cache | Separate cache cluster used when the primary cache cluster is broadly failing, enabling faster failover. |
| Cache miss | Requested origin-destination key not found in the cache, requiring fallback computation. |
| Haversine distance | Straight-line “as the crow flies” approximation used as a last-resort fallback when routing fails. |
| Stress (delivery fleet) | A measure of how overloaded a locality/zone is when demand exceeds available delivery partner supply. |
| Demand–supply equilibrium | The goal state where accepted order volume matches rider capacity so delivery times remain acceptable. |
| Graceful Degradation | Gradually tightening serviceability constraints under stress (e.g., shorter last-mile acceptance), rather than turning off service abruptly. |
| Finite State Machine (FSM) | Discrete states with transitions, used to model stress levels per locality and drive degradation/relaxation. |
| Locality | A geographic operational unit (smaller than city) where stress and serviceability are computed. |
| Webhook | Subscription callback: downstream systems register endpoints to receive stress/FSM state changes. |
| Retry logic (webhooks) | Retries failed webhook deliveries to reduce divergence between subscribers. |
| FSM worker node | A node responsible for executing FSM evaluations for a subset of localities on a schedule (every minute). |
| Repartitioning | Reassigning localities to workers when nodes join/leave so responsibilities remain disjoint and covered. |
| Hyperlocal stress | Stress computed near specific pickup locations based on rider distribution, more granular than locality-level stress. |
| Stream (job distribution) | Messaging/streaming mechanism used to distribute hyperlocal stress computation tasks across workers. |
| Pub/sub channel | Publish/subscribe channel that broadcasts computed hyperlocal stress values for consumption by decision services. |
| Prediction service | Component that returns ETA-related predictions for serviceability decisions (assignment/first-mile/prep/wait/last-mile). |
| Data Science Platform layer | Swiggy’s scalable model-serving runtime that hosts the main prediction models. |
| GBT model | Gradient-boosted trees model type mentioned as part of “main” prediction models, contrasted with lightweight statistical fallbacks. |
| Moving day average | Simple statistical technique averaging recent days’ outcomes, used for quick ETA fallbacks. |
| Linear regression | Simple model used in fallback predictions; fast, local, minimal dependencies. |
| Statistical model generator | Batch job that recomputes fallback model parameters daily from recent order data and persists them. |
| Dependency graph (DAG) | Graph of component calls where edges represent “needs output of,” used by the aggregator to schedule work. |
| Aggregator | Orchestrator that executes serviceability’s dependency graph with concurrency and per-component fallbacks to minimize latency and failures. |
| Top-level fallback serviceability | A separate lightweight serviceability implementation used when primary aggregation is down/degraded. |
| P99 latency | Tail latency: the 99th percentile request latency target (<200 ms in Part 1). |

## TL;DR (5 bullets max)

- **Serviceability is a pre-order gate**: it decides what outlets to show/accept by combining geo, distance, ETA predictions, and fleet stress.
- **Scale is extreme**: ~2000 pickups per user location and ~100k visits/min implies ~200M evaluations/min, with **P99 < 200 ms**.
- **Geo at speed**: use an in-memory **GeoHash→cluster** index to narrow candidates, then run **point-in-polygon** checks.
- **Distance is cached and fault-tolerant**: GeoHash-keyed caches with L7/L8 tradeoffs, watermarks, partitioning/replication, and fallbacks (OSM A* → Haversine, plus failover cache).
- **Resilience everywhere**: locality FSMs + hyperlocal stress distribution, prediction fallbacks, DAG-based aggregation, and a top-level lightweight fallback service.

## 1. Prerequisites — concepts you need first

### GeoHash (discretizing locations)
**What it is:** A GeoHash encodes a lat/lng into a short string that represents a grid cell.
**Why it matters here:** Swiggy uses GeoHashes to make “infinite” location space cacheable and indexable.
**How it works (tiny example):** Imagine a city split into grid squares. A point at (10.5, 10.5) maps to cell `H7A…` at level 7; at level 8 it maps to a smaller cell `H7A8…`. Level 8 gives less error but creates many more possible keys.

### Point-in-polygon (PIP) (mapping a point to a region)
**What it is:** A geometric test: given a polygon boundary and a point, decide if the point lies inside.
**Why it matters here:** Serviceability starts by mapping the customer location to a cluster polygon.
**How it works (tiny example):** For a polygon with vertices in order, the “ray casting” method draws a horizontal ray from the point and counts edge crossings; odd means inside, even means outside.

### Cache key design for geo pair data
**What it is:** Choosing a discrete representation for continuous values (lat/lng) to avoid infinite keys.
**Why it matters here:** Distances need caching for latency, but raw coordinates make the cache unbounded.
**How it works (tiny example):** Key distances by `(origin_geo_hash, dest_geo_hash)`. Using level 8 creates more unique pairs than level 7, so you selectively choose resolution by business value (order density).

### Finite state machine (FSM) for operational control
**What it is:** A model of discrete states (e.g., NORMAL → STRESSED → SEVERELY_STRESSED) with transitions based on conditions.
**Why it matters here:** Swiggy uses FSMs to drive **graceful degradation** under stress.
**How it works (tiny example):** If “demand/supply ratio > 1.3 for 3 minutes,” transition to `STRESSED` and reduce max allowed last-mile; if ratio drops below 1.1, transition back.

### DAG scheduling for low latency aggregation
**What it is:** Executing a directed acyclic graph of dependent tasks by starting tasks as soon as their prerequisites finish.
**Why it matters here:** Serviceability calls multiple components; serial execution would miss P99 budgets.
**How it works (tiny example):** If `distance` and `stress` are independent, run them in parallel; run `final_decision` only after both are done.

## 2. The problem

- **Context and requirements**
  - 📄 From the source: Serviceability runs in pre-order flows (listing/search/menu/cart) and must remain available; if it fails, Swiggy can’t take new orders.
  - 📄 From the source: The system evaluates **~2000** pickup candidates per typical customer location.
  - 📄 From the source: Peak traffic assumption is **~100k visits/min**, implying **~200M evaluations/min**.
  - 📄 From the source: Latency target is tight: overall P99 **< 200 ms** (Part 1) and “fraction of a second” / “< 0.1s” discussed in Post 0.

- **Why it’s hard**
  - Geo: mapping points to cluster polygons at high QPS.
  - Distance: route distance requires expensive routing or partner APIs.
  - Stress: demand/supply can change minute-by-minute; responses must be coordinated across services.
  - Predictions: main ML model serving can fail; still need plausible ETAs.
  - Aggregation: many dependencies must be orchestrated quickly and safely.

- **Why a new design is necessary**
  - The naïve implementations (scan all polygons; compute routes on the fly; serially call components; single points of failure) can’t meet **both** the throughput and availability requirements.

## 3. The solution at a glance

```mermaid
flowchart TD
  C["Client app"] -->|"listing/search/menu/cart"| A["Serviceability Aggregator (primary)"]

  A --> G["GeoFiltering service"]
  A --> D["Distance service"]
  A --> P["Prediction service"]
  A --> S["Stress + Graceful Degradation"]
  A --> X["Other dependencies (segments, favourites, etc)"]

  G --> GI["GeoHash->cluster index (in-memory)"]
  G --> GC["Cluster connectivity cache (in-memory)"]
  D --> DC["Distance cache (GeoHash pair keyed)"]
  D -->|"miss"| OSM["OSM routing (A* bidirectional)"]
  D -->|"fail"| HAV["Haversine fallback"]
  DC -->|"primary down"| DC2["Secondary failover cache"]

  P --> DSP["Data Science platform (model serving)"]
  P -->|"fallback"| STAT["Local statistical models (MDA + LinReg)"]

  S --> FSM["Locality FSM workers (every minute)"]
  S --> HL["Hyperlocal stress workers (stream)"]
  S --> PUB["Pub/sub channel"]

  A -->|"if primary degraded"| F["Fallback Serviceability (lightweight)"]
```

In simple terms: Swiggy breaks serviceability into specialized components (geo, distance, stress, predictions) and uses an aggregator to run them quickly (parallel where possible) with **multiple layers of fallbacks** so pre-order flows stay up.

## 4. How it works — step by step

**Running example (concrete):** A customer at (lat=12.9716, lng=77.5946) opens the app.
Swiggy needs to decide serviceability for ~2000 nearby outlets.

1. **Map customer location to cluster**
   - Compute customer GeoHash key.
   - Fetch candidate clusters overlapping that key.
   - Run PIP to find the cluster containing the customer.
   - 📄 From the source: If this fails (no cluster / index failure), fallback to radial filtering.

2. **Discover eligible pickup clusters (directional)**
   - From the customer cluster, fetch “connected” pickup clusters from an in-memory cache.

3. **Filter outlets in those clusters**
   - For each outlet, check if its point lies within an eligible pickup cluster.

4. **Compute/cached distances for each outlet**
   - For each remaining outlet, fetch distance from the distance cache using GeoHash-keyed origin-destination.
   - On miss, compute via OSM A*; if that fails, compute Haversine.

5. **Fetch stress signals**
   - Read locality stress/FSM state and hyperlocal pickup stress (from pub/sub + local cache).
   - Use this to apply graceful degradation rules.

6. **Predict ETAs**
   - Query primary prediction models served by DS platform.
   - If degraded/unavailable, use in-memory statistical fallbacks.

7. **Aggregate to a decision**
   - Combine distance, predicted time, stress thresholds, and other inputs to decide whether to show/accept each outlet, and potentially compute surge.

8. **If primary path fails, fail over**
   - If the primary aggregator path is down/degraded, route to a lightweight fallback serviceability implementation with minimal dependencies.

```mermaid
sequenceDiagram
  participant U as User
  participant App as Swiggy App
  participant Agg as Serviceability Aggregator
  participant Geo as GeoFiltering
  participant Dist as Distance Service
  participant Stress as Stress System
  participant Pred as Prediction Service
  participant Fbk as Fallback Serviceability

  U->>App: Open listing for location
  App->>Agg: Evaluate serviceability for ~2000 outlets

  par GeoFiltering
    Agg->>Geo: Customer location
    Geo->>Geo: GeoHash lookup, then PIP on candidates
    Geo-->>Agg: Eligible pickup clusters, outlet candidates
  and Distances
    Agg->>Dist: Distances for outlet->customer pairs
    Dist-->>Agg: Cached distances (with fallbacks)
  and Stress
    Agg->>Stress: Locality state + hyperlocal stress
    Stress-->>Agg: Stress signals
  and Predictions
    Agg->>Pred: ETA legs, batching impact
    Pred-->>Agg: Predictions (or fallback predictions)
  end

  Agg-->>App: Serviceable outlets + ETAs + surge signals

  alt Primary aggregator degraded
    App->>Fbk: Fallback serviceability request
    Fbk-->>App: Minimal decision set
  end
```

## 5. Deep dive — internals

### GeoFiltering with a GeoHash-indexed PIP

In simple terms: Instead of checking “which of thousands of polygons contains this point,” use a GeoHash to fetch a small shortlist of polygons, then run PIP only on that shortlist.

📄 From the source: Swiggy maintains an in-memory GeoHash index of clusters (polygons).
Each cluster is indexed against every GeoHash cell it overlaps.

```mermaid
flowchart LR
  L["Customer lat,lng"] --> H["Compute GeoHash key"]
  H --> IDX["GeoHash->clusters index (in-memory)"]
  IDX --> CANDS["Candidate clusters"]
  CANDS --> PIP["Run PIP to find customer cluster"]
  PIP --> CONN["Fetch connected pickup clusters (cache)"]
  CONN --> OUT["Filter outlets in those clusters"]
```

🧠 Engineering knowledge: This design turns an expensive “scan all polygons” into “lookup + a few PIP checks.”
The index cost is paid offline/periodically; runtime cost stays small and predictable.

📄 From the source: **Fault tolerance** for geofiltering:
- If the customer isn’t in any cluster, or the index/cache fails, fallback to **radial** filtering.

### Scaling route distance with GeoHash-keyed caching

In simple terms: Route planning is expensive, so cache distances for commonly-used origin-destination areas; use GeoHashes (not raw floats) as cache keys.

📄 From the source: Swiggy’s distance sources are OSM and Google Directions, chosen based on accuracy vs cost.

**Why GeoHash levels matter (worked example):**
- 💭 Assumption / hypothetical: Say a level 8 GeoHash cell is ~20m wide; level 7 is ~150m wide.
- Using L7 means “snap origin/destination” to bigger cells, which increases approximation error (different roads within a bigger cell), but drastically reduces key cardinality.

📄 From the source: Swiggy uses **L8** for better accuracy but can’t cover the full key space.
So it reduces key space by:
- caching only high **order density** pairs
- choosing L7 vs L8 per pair based on ordering patterns

📄 From the source: Cache safety and availability controls:
- TTL/expiry
- **High Water Mark** eviction
- **Stop Write** threshold
- partitioning and replication

```mermaid
flowchart TD
  Q["Need distance (origin,dest)"] --> K["Encode to (GeoHash_o, GeoHash_d)"]
  K --> C["Distance cache partition"]
  C -->|"hit"| R1["Return distance"]
  C -->|"miss"| O["OSM A* bidirectional routing"]
  O -->|"success"| W["Write back to cache (if allowed)"]
  O -->|"fail"| H["Haversine fallback"]
  H --> R2["Return approx distance"]

  C -->|"primary cluster down"| FO["Failover cache cluster"]
```

### Stress FSMs and graceful degradation

In simple terms: Each locality runs a small state machine that “tightens” or “relaxes” serviceability based on stress signals, so the system doesn’t collapse under overload.

📄 From the source: Stress is when demand exceeds supply, and the system should avoid accepting long/slow deliveries that worsen stress.
Instead of shutting off, it uses **graceful degradation**.

```mermaid
stateDiagram-v2
  [*] --> NORMAL
  NORMAL --> MILD: demand/supply rises
  MILD --> HIGH: sustained overload
  HIGH --> SEVERE: extreme overload
  SEVERE --> HIGH: conditions ease
  HIGH --> MILD: recovery continues
  MILD --> NORMAL: equilibrium restored
```

📄 From the source: State changes are communicated via **webhooks** with retries so subscribed systems converge.

### Hyperlocal stress workers (stream → pub/sub)

In simple terms: Locality-wide stress is too coarse, so Swiggy computes stress near each pickup location using worker nodes that consume locality tasks from a stream and publish results for fast reads.

📄 From the source: Hyperlocal stress ingests near-real-time rider distribution and computes stress for pickup points.
Workers publish to a pub/sub channel; the final decision service reads and caches.

```mermaid
flowchart LR
  SIG["Rider distribution signals"] --> STRM["Stream of locality jobs"]
  STRM --> W1["Hyperlocal worker node A"]
  STRM --> W2["Hyperlocal worker node B"]
  STRM --> W3["Hyperlocal worker node C"]
  W1 --> PUB["Pub/sub channel"]
  W2 --> PUB
  W3 --> PUB
  PUB --> DEC["Decision service (local cache)"]
```

### Prediction fallbacks (DS platform → statistical models)

In simple terms: Primary ML predictions come from a model-serving platform, but when it’s degraded, serve “good enough” ETAs from in-memory statistical models to keep ordering usable.

📄 From the source: Failure scenarios include DS platform down/degraded, connectivity issues, or model errors.
Fallback uses moving day averages + linear regression, recalculated daily from past **3 weeks** of locality data and loaded in memory.

```mermaid
flowchart TD
  REQ["Prediction request"] --> DSP["DS platform models"]
  DSP -->|"ok"| OUT1["Return ML predictions"]
  DSP -->|"down/degraded/error"| FB["Fallback statistical models (in-memory)"]
  FB --> OUT2["Return fallback predictions"]

  GEN["Daily stats generator\n(3 weeks locality data)"] --> STORE["Parameter store"]
  STORE --> FB
```

### DAG-based aggregator and per-step fallbacks

In simple terms: The aggregator runs many dependent computations in parallel where possible, using a dependency graph, and it applies a fallback for each component so one failure doesn’t kill the whole request.

📄 From the source: Each component has inputs/outputs that depend on others, forming a dependency graph.
The aggregator schedules jobs as soon as dependencies are satisfied, with bounded concurrency.

```mermaid
flowchart LR
  A["GeoFiltering"] --> D["Distances"]
  A --> O["Outlet candidates"]
  S["Stress"] --> F["Final decision"]
  P["Predictions"] --> F
  D --> F
  O --> F

  A -."fallback: radial".-> A2["GeoFiltering fallback"]
  D -."fallback: OSM, Haversine".-> D2["Distance fallbacks"]
  P -."fallback: stats".-> P2["Prediction fallback"]
```

### Top-level fallback serviceability

In simple terms: If the *entire* primary serviceability stack is unhealthy (not just one dependency), route requests to an isolated, lightweight serviceability implementation that can still make conservative decisions.

📄 From the source: The fallback service is logically separated to avoid correlated failures and is designed to handle rapid spikes with minimal resources.

**What this looks like in production (worked example):**
- 💭 Assumption / hypothetical: Listing calls have a 200 ms budget.
- If the primary aggregator exceeds its timeout (say, due to widespread dependency latency), the client/gateway reroutes to the fallback service.
- The fallback service returns a reduced decision set (for example, conservative radial filtering + cached/approx distance + coarse stress gate), prioritizing availability over perfect accuracy.

```mermaid
flowchart TD
  App["Client app"] --> GW["Gateway / router"]
  GW -->|"primary"| Agg["Serviceability Aggregator (primary)"]
  Agg -->|"healthy"| Resp1["Full serviceability result"]

  Agg -->|"timeout/error"| Fail["Primary call failed"]
  Fail -->|"fallback"| Fbk["Fallback serviceability (lightweight)"]
  Fbk --> Resp2["Conservative result"]

  Resp1 --> App
  Resp2 --> App
```

🧠 Engineering knowledge: The key is *isolation*: the fallback path should not share the same fragile dependencies (or overload behaviors) as the primary path, otherwise both fail together.

## 6. Scaling & performance math

📄 From the source: Assume **100k** app visits per minute at peak and **~2000** pickup locations per visit.

- **Serviceability evaluations per minute**: 100,000 × 2,000 = **200,000,000 evaluations/min**.
- **Evaluations per second**: 200,000,000 / 60 ≈ **3.33 million eval/s** (system-wide).

What makes this hard is that each evaluation can involve multiple data fetches and computations (geo, distance, stress, predictions).

📄 From the source: Latency target: **P99 < 200 ms** end-to-end for the serviceability system.

🧠 Engineering knowledge: With a 200 ms tail budget, the architecture must:
- avoid serial dependency chains
- maximize cache hit rates on the expensive paths (routing, remote partner APIs)
- degrade gracefully instead of amplifying failures (timeouts, retries, stampedes)

💭 Assumption / hypothetical: Suppose 80% of distance lookups hit cache.
If 20% miss and require on-the-fly routing, routing must be heavily rate-limited or sampled, otherwise misses can dominate CPU and create cascading latency spikes.
This motivates watermarks, stop-writes, and failover clusters.

At **10× scale** (1M visits/min): ~**2B eval/min**; the same design principles remain, but any “miss path” must be even more tightly controlled.
At **100× scale**: you likely need more aggressive approximation (coarser GeoHash for low-value pairs) and stricter admission control during stress.

## 7. Design decisions & alternatives

| Problem | Chosen approach (from series) | Main alternative | Tradeoff |
|---|---|---|---|
| Map point → region at high QPS | GeoHash index to shortlist clusters, then PIP | Scan all polygons; or use an R-tree / S2 cell library | GeoHash is simple and memory-friendly; spatial indexes can be more precise but more complex to operate. |
| Geo boundaries vs simple radius | Cluster connectivity (directional) with radial fallback | Pure radial everywhere | Directional is more realistic but requires maintaining cluster maps; radial is simpler but less accurate. |
| Route distance at scale | Cache + OSM routing + limited Google calls | Always call partner APIs | Cache reduces cost/latency; partner-only can be too slow/costly and fragile. |
| Cache discretization | GeoHash L7/L8 mix based on order patterns | Single fixed resolution | Mixed resolution balances accuracy with key-space blowup. |
| Stress control | FSM-driven graceful degradation | Hard on/off cutoff | FSM avoids sudden shutdown, improves UX; more operational complexity. |
| Orchestration | DAG aggregator with per-step fallbacks | Serial pipeline | DAG reduces latency and isolates failures, but requires explicit dependency modeling and careful concurrency control. |

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Customer point not in any cluster | PIP returns no cluster | Directional geo path fails for that request | 📄 Radial GeoFiltering fallback | Improve cluster coverage and QA; keep radial path tested. |
| GeoHash index / cache failure | Index miss spike; health checks | GeoFiltering degraded | 📄 Radial GeoFiltering fallback | Replicate in-memory state; warm caches; safe deploys. |
| Distance cache miss | Key not found | Higher latency; more CPU for routing | 📄 Fallback to OSM A*; then Haversine | Precompute hot pairs; tune TTL; protect miss path with limits. |
| Primary cache cluster failure | Elevated errors/timeouts | Many cache lookups fail | 📄 Failover to secondary cache | Keep clusters logically separate; fast cutover; load tests. |
| OSM routing fails | Routing errors/timeouts | No route distance | 📄 Haversine fallback | Resilient routing infra; timeouts; circuit breaking. |
| Stress webhook delivery fails | Non-200 responses / timeouts | Subscribers become inconsistent | 📄 Retry logic | Idempotent webhook handlers; backoff; dead-letter queues. |
| FSM worker node down | Missed heartbeats | Locality evaluations not run | 📄 Repartition localities to healthy nodes | Auto-heal; shard assignment coordination; capacity buffers. |
| Hyperlocal pipeline lag | Stream consumer lag | Stale stress near pickup points | Workers catch up; decision service uses cached last value | Monitor lag; scale consumers; prioritize hot localities. |
| DS platform degraded | Elevated model lat/errors | ETA predictions unavailable | 📄 Statistical fallback models | Isolation, rate limiting, model health checks, graceful fallback triggers. |
| Aggregator dependency fails | Timeouts/errors per dependency | Whole request could fail if unhandled | 📄 Per-step fallback paths | Timeouts, budgets, partial results, bulkheads. |
| Aggregator itself degraded/down | High error rate | Pre-order funnel at risk | 📄 Top-level fallback serviceability | Keep fallback isolated, minimal dependencies, capacity for spikes. |

## 9. Critical evaluation

- **Strong points**
  - 📄 Layered resilience: fallbacks at geo, distance, prediction, aggregation, and a top-level fallback service.
  - 📄 Explicit handling of cache stability (watermarks, stop-writes) reduces cascading failures.
  - 📄 DAG scheduling is the right abstraction for minimizing latency when dependencies exist.

- **Hidden assumptions / risks**
  - 💭 Assumption / hypothetical: The GeoHash index and cluster connectivity cache must be frequently updated; stale boundaries can cause incorrect serviceability.
  - The miss paths (routing, partner calls) can become self-amplifying during incidents if not protected by strict budgets.
  - Webhook-based fanout needs careful idempotency and ordering semantics; retries can create duplicates.

- **Possible improvements (general)**
  - Use consistent “latency budgeting” per component so the aggregator can cut off slow dependencies and return partial-but-safe decisions.
  - Record “reason codes” for unserviceability to debug cluster coverage and stress policies.

## 10. Interview angle (Staff / Principal)

How to present it:
- Start from the product requirement: “pre-order must only promise what we can fulfill.”
- Quantify scale and latency budget.
- Walk through the architecture focusing on **fast path** vs **fallback paths**.
- Emphasize resilience patterns: caching, graceful degradation, bulkheads, dependency graph scheduling.

Follow-up questions (with answers):

1) **Why not compute route distance on the fly for each outlet?**
   <details><summary>Answer</summary>
   📄 The series implies it’s too expensive: you’d need millions of routing computations per second at peak, and routing is compute-heavy (A* on a big graph) or partner-latent/costly. So you need caching and selective precision.
   </details>

2) **How do you choose GeoHash resolution for distance caching?**
   <details><summary>Answer</summary>
   📄 Swiggy uses GeoHash levels (L7 vs L8) to balance accuracy vs key space. Higher resolution improves accuracy but risks cache explosion. They further constrain by order density and per-pair patterns.
   </details>

3) **What does graceful degradation mean operationally?**
   <details><summary>Answer</summary>
   📄 It means tightening constraints (e.g., max last-mile, max ETA) incrementally as stress rises, and relaxing them as equilibrium returns, rather than an all-or-nothing shutdown. Implemented via FSMs per locality.
   </details>

4) **How do you keep downstream systems consistent with stress state changes?**
   <details><summary>Answer</summary>
   📄 Use a webhook subscription model and retry failed deliveries to reduce discrepancies. In practice you’d add idempotency keys and monitoring for drift.
   </details>

5) **Why is a DAG-based aggregator better than a serial pipeline?**
   <details><summary>Answer</summary>
   📄 The dependency graph lets independent calls run concurrently, reducing end-to-end latency. It also enables per-component fallback handling so one dependency doesn’t fail the whole serviceability request.
   </details>

6) **Why have a separate fallback serviceability service?**
   <details><summary>Answer</summary>
   📄 Because the primary system can degrade as a whole. A logically separated, minimal-dependency fallback reduces correlated failures and can be provisioned to absorb sudden spikes during incidents.
   </details>

Common mistakes candidates make:
- Talking only about “microservices” without quantifying the real bottleneck (distance + tail latency).
- Ignoring miss-path amplification (routing/partner calls) during outages.
- Forgetting that pre-order correctness is a promise: conservative fallbacks are better than optimistic ones.

## 11. Key insights & reusable patterns

- **Index to shortlist, then compute precisely** (GeoHash index → PIP).
- **Cache the expensive path; control cache stability** (watermarks, stop-writes, partitioning, replication).
- **Graceful degradation beats hard shutdown** under overload.
- **Run orchestration as a DAG** with bounded concurrency and per-step fallbacks.
- **Keep an isolated last-resort system** for business-critical entry points.

## 12. Common misconceptions

- “Distance” is not straight-line; route distance is what matters for delivery.
- A radius-based geo filter is not enough in real road networks; directionality matters.
- “Fault tolerance” is not only retries; you need alternate computations and isolated fallbacks.

## 13. Revision cheat sheet

- Serviceability = pre-order gate (geo + distance + stress + predictions → decision).
- Geo: GeoHash index → candidate clusters → PIP → connected pickup clusters.
- Distance: GeoHash-pair cache; L7/L8 tradeoff; TTL + watermarks; miss → OSM A* → Haversine; failover cache cluster.
- Stress: locality FSM every minute + webhook fanout; hyperlocal stress via stream workers → pub/sub.
- Predictions: DS platform primary; fallback in-memory stats (MDA + LinReg), daily refresh from 3 weeks.
- Aggregation: execute dependency DAG concurrently; per-step fallbacks; top-level lightweight fallback service.

## 14. Self-test questions

1) Why is serviceability a pre-order system, not just post-order logistics?
<details><summary>Answer</summary>
Because Swiggy must avoid accepting orders it can’t fulfill within promised ETAs. The decision must happen while browsing/checkout, not after payment.
</details>

2) What problem does the GeoHash index solve in GeoFiltering?
<details><summary>Answer</summary>
It avoids running PIP against thousands of clusters by first narrowing to clusters overlapping the customer’s GeoHash cell, then running PIP only on that reduced set.
</details>

3) Why can’t distance caching key directly on floating-point lat/lng?
<details><summary>Answer</summary>
Because there are effectively infinite possible coordinate pairs, leading to an unbounded key space and no stable cache reuse.
</details>

4) What’s the key tradeoff between GeoHash level 7 and level 8?
<details><summary>Answer</summary>
Level 8 is more accurate (smaller cell) but creates many more keys. Level 7 reduces key count but increases approximation error.
</details>

5) What are the distance fallbacks described in Part 1?
<details><summary>Answer</summary>
Cache miss → compute via OSM A* bidirectional search → if that fails → Haversine straight-line distance; and for large cache failures → switch to a secondary failover cache cluster.
</details>

6) How does Swiggy scale running FSMs for thousands of localities?
<details><summary>Answer</summary>
Partition localities across worker nodes so each healthy node runs a disjoint subset; when nodes join/leave, repartition and reassign.
</details>

7) What’s the hyperlocal stress pipeline?
<details><summary>Answer</summary>
Workers consume locality tasks from a stream, compute pickup-level stress from rider distribution, publish to a pub/sub channel, and the decision service reads/caches those values.
</details>

8) Why does the aggregator execute a dependency graph instead of serially calling everything?
<details><summary>Answer</summary>
To minimize tail latency by running independent calls in parallel and to apply per-step fallbacks so one dependency doesn’t fail the whole serviceability request.
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| **Post 0: What Serviceability means at Swiggy?** |  |  |
| Story setup | Customer sees “unserviceable from your location” | 📰 Post 0 intro |
| Pre-order vs post-order | Delivery concerns start at app open, not only after checkout | 📰 Post 0 |
| Pre-order problems list | Geo, distance, equilibrium, delivery time promise | 📰 Post 0 bullets; §2 |
| Serviceability responsibilities list | Geo filter, distance, capacity check, predict time, surge, final decision | 📰 Post 0; §4 flow |
| GeoFiltering: radial drawback | Radius lacks directionality | 📰 Post 0; §12 |
| GeoFiltering: clusters + PIP | PIP to find customer cluster, directional discovery of pickup clusters | 📰 Post 0; §5 GeoFiltering deep dive |
| Distance: route vs crow-fly | Must compute route distance | 📰 Post 0; Keywords; §5 Distance |
| Nearby outlets count | ~2000–2500 outlets in vicinity | 📰 Post 0; §2; §6 |
| Traffic scale math | 100k listing req/min → ~200M distance calcs/min | 📰 Post 0; §6 |
| Distance sources | OSM + Google Directions; mostly OSM | 📰 Post 0; Keywords |
| Routing algorithm | OSM uses A* bidirectional search | 📰 Post 0; Keywords |
| Stress as FSM | Stress system as FSM with discrete levels | 📰 Post 0; §5 Stress FSM |
| Graceful degradation behavior | Tighten under stress, relax when equilibrium returns | 📰 Post 0; §5 Stress FSM |
| Delivery time legs | Assignment, first mile, prep, wait, last mile, “last last mile” | 📰 Post 0; Keywords |
| Prediction approach | Use anonymized historical data + real-time signals | 📰 Post 0; §5 Predictions |
| Surge description | Surge based on stress, time, store, distance; special events | 📰 Post 0; TL;DR; §4 |
| Latency requirement | “< 0.1s” listing; few ms on menu/cart | 📰 Post 0; §2 |
| Series pointer | Next blog covers architecture decisions | 📰 Post 0 closing |
| **Post 1: Designing… Part 1** |  |  |
| Steps enumerated | Geo, distance, predictions, stress, decision/surge | 📰 Post 1; §3 diagram |
| Availability criticality | If serviceability fails, pre-order flow down | 📰 Post 1; §2 |
| Scale + P99 target | ~200M eval/min; P99 < 200ms | 📰 Post 1; §2; §6 |
| GeoFiltering definition | Directional filtering based on clusters connectivity | 📰 Post 1; §5 GeoFiltering deep dive |
| PIP performance challenge | Thousands of clusters, can’t PIP all at runtime | 📰 Post 1; §5 GeoFiltering |
| GeoHash index solution | GeoHash key → candidate clusters → PIP | 📰 Post 1; §5 GeoFiltering |
| Connected clusters cache | Nearby connected pickup clusters from local in-memory cache | 📰 Post 1; §5 GeoFiltering |
| Horizontal scaling | Replicate index + cache across nodes | 📰 Post 1; §5 GeoFiltering |
| GeoFiltering faults | No cluster for customer, or index/cache failure | 📰 Post 1; §5 GeoFiltering; §8 |
| Radial fallback | Circle radius fallback path | 📰 Post 1; §5 GeoFiltering |
| Distance requirements | <1 ms per pair; ~200M pairs/min | 📰 Post 1; §6 |
| Distance sources tradeoff | Google vs OSM chosen based on cost vs accuracy | 📰 Post 1; Keywords |
| Cache key challenge | Can’t use float lat/lng; use GeoHash | 📰 Post 1; §5 Distance |
| L7 vs L8 tradeoff | Accuracy vs cache explosion | 📰 Post 1; §5 Distance |
| L8 “optimal error” | L8 good accuracy but too many keys overall | 📰 Post 1; §5 Distance |
| Reduce key space | Cache dense pairs; choose L7/L8 by patterns | 📰 Post 1; §5 Distance |
| Expiry rationale | Size control + third-party obligations | 📰 Post 1; §5 Distance |
| High Water Mark | Start evictions when usage too high | 📰 Post 1; Keywords; §5 Distance |
| Stop Write | Stop new writes above higher mark | 📰 Post 1; Keywords; §5 Distance |
| Partition + replicate | Partition cache; replicate for HA; horizontal scale | 📰 Post 1; §5 Distance |
| Cache miss fallback | Miss → OSM A* → Haversine | 📰 Post 1; §5 Distance; §8 |
| Large cache failure | Separate secondary failover cache cluster | 📰 Post 1; §5 Distance |
| Series pointer | Part 2 covers stress, predictions, aggregation | 📰 Post 1 closing |
| **Post 2: Designing… Part 2** |  |  |
| Stress motivation | Under stress, far/slow pickups worsen stress; avoid hard shutdown | 📰 Post 2; §5 Stress FSM |
| Graceful degradation mechanism | FSM with discrete stress states per locality | 📰 Post 2; §5 Stress FSM |
| State change fanout | Webhooks to subscribers; retry on failures | 📰 Post 2; §5 Stress FSM |
| Scale of FSMs | Thousands of localities; run every minute | 📰 Post 2; 📰 Post 2; §5 Stress FSM |
| Partition across workers | Workers coordinate disjoint sets; repartition on join/leave | 📰 Post 2; §5 Stress FSM |
| Hyperlocal stress motivation | Locality-level stress too coarse; need pickup-level view | 📰 Post 2; §5 Hyperlocal stress |
| Hyperlocal distribution | Use stream to distribute locality jobs across workers | 📰 Post 2; §5 Hyperlocal stress |
| Publish stress | Publish to pub/sub; decision service reads + caches | 📰 Post 2; §5 Hyperlocal stress |
| Prediction responsibilities | Predict legs + batching impact | 📰 Post 2; Keywords |
| Primary model serving | DS platform layer serves models | 📰 Post 2; §5 Predictions |
| Prediction failures | DS platform down, connectivity issues, model errors | 📰 Post 2; §5 Predictions |
| Prediction fallback | Moving day averages + linear regression | 📰 Post 2; §5 Predictions |
| Recalc cadence + window | Recalculated daily from past 3 weeks locality data | 📰 Post 2; §5 Predictions |
| Persist + load params | Generator persists; prediction service loads in memory | 📰 Post 2; §5 Predictions |
| Aggregator latency problem | Serial calls too slow; any failure kills request | 📰 Post 2; §5 Aggregator |
| Dependency graph | Components form dependency graph; run when deps satisfied, concurrent | 📰 Post 2; §5 Aggregator |
| Per-component fallbacks | Aggregator implements fallback paths per dependency | 📰 Post 2; §5 Aggregator |
| Top-level fallback | If aggregator fails, route to lightweight fallback service | 📰 Post 2; §5 Top-level fallback |
| Conclusion lesson | Always define fault tolerance + fallbacks at each step | 📰 Post 2 closing; §11 |

## References

- Swiggy Bytes (Somsubhra Bairi): “What Serviceability means at Swiggy?” (2020)
- Swiggy Bytes (Somsubhra Bairi): “Designing the Serviceability Platform at Swiggy for High Scale — Part 1” (2021)
- Swiggy Bytes (Somsubhra Bairi): “Designing the Serviceability Platform at Swiggy for High Scale — Part 2” (2021)
