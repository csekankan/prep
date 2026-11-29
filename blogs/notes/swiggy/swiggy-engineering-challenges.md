# Engineering Challenges at Swiggy — Explained

> **Source:** [A brief introduction to Engineering challenges at Swiggy](https://bytes.swiggy.com/engineering-challenges-at-swiggy-430dea6c86a3) · Swiggy Bytes · 2021-03-15  
> **Related sources used:** [What Serviceability means at Swiggy?](https://bytes.swiggy.com/what-serviceability-means-at-swiggy-c94c1aad352a) · [The Swiggy Delivery Challenge (Part One)](https://bytes.swiggy.com/the-swiggy-delivery-challenge-part-one-6a2abb4f82f6) · [Re-Architecting Swiggy’s logistics systems](https://bytes.swiggy.com/re-architecting-swiggys-logistics-systems-ddf301a29fa0) · [Designing Resilient Microservices — Part 1](https://bytes.swiggy.com/designing-resilient-microservices-part-1-6a72fe964759)  
> **Access notes:** `bytes.swiggy.com` pages repeatedly failed to load via `WebFetch` (timeouts/5xx). I used `WebSearch` cached excerpts for the source and related Swiggy Bytes posts; some diagrams/images in the originals may be missing from the cached text.  
> **Reading time:** ~45 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

Access note: I could not fetch the full Swiggy Bytes page via WebFetch (repeated timeouts/5xx). This retelling is reconstructed from WebSearch cached excerpts of the original post plus the content already captured in this note.

Swiggy’s post (Vijay Seshadri, Mar 15, 2021) is an “introductory map” for a blog series. It explains why a food delivery app’s backend is not “just CRUD,” and organizes Swiggy’s scale challenges into a few big buckets so later posts can deep-dive each one.

### Where Swiggy was at (who/what)
- Over ~6 years, Swiggy grew from serving a small neighborhood in **Bangalore** into a nationwide “**convenience-as-a-service**” platform that “millions of customers” depend on. (📄 via cached excerpt)
- The post’s goal is to outline backend requirements and technical challenges, and then follow up with deeper posts on each area. (📄 via cached excerpt)

### Theme 1: computational complexity at scale (home page is a real-time decision system)
When a customer opens the app, Swiggy must compute (before any order is placed): (📄 via cached excerpt)
1. **Serviceable restaurants** (orderable choices) for the user’s location/time.
2. **ETA** for each restaurant shown.
3. **Personalized promotions**, **ranking**, and **collections** relevant to that user/location/time slot.

Why it’s hard:
- “Nearby” is not a simple radius. They must account for road accessibility, traffic, and travel time, plus delivery capacity around the restaurant. (📄 via cached excerpt)
- Scale turns this into combinatorics:
  - In a dense city like Bangalore, they say there can be **>1,000 serviceable restaurants** from a location.
  - If **1,000 customers** open the app at the same time (e.g., dinner peak), that can imply **>1,000,000 computations/sec**.
  - This must still complete within **a few hundred milliseconds** because it blocks the home page load. (📄 via cached excerpt)

They also highlight why capacity planning is non-trivial:
- A storefront service’s daily pattern can scale from about **100K rpm → 300K rpm** for lunch.
- Dinner can reach around **500K rpm**.
- Weekly pattern is a “camel hump,” with slightly higher weekend traffic.
- They note the platform sees **~4–6 hours of peak traffic** and **~6–8 hours of very low traffic**, so they need **autoscaling** of compute and storage to track demand and avoid paying for peak capacity all day. (📄 via cached excerpt)

### Theme 2: availability and fault tolerance (high fanout microservices)
They describe operating a microservices architecture where: (📄 via cached excerpt)
- **hundreds of services** participate in order fulfillment,
- services call dependencies in parallel to reduce latency, which increases **fanout**,
- and high fanout means failures can cascade unless you explicitly limit blast radius.

Their emphasis is “localize failures”:
- design for **brownouts** (partial failure or “too slow”) and **blackouts** (complete failure),
- avoid **retry storms**,
- use systematic controls (timeouts, circuit breakers, bulkheads, graceful degradation) so a single degraded dependency doesn’t turn into a platform outage. (📄 via cached excerpt, expanded with note content)

### Theme 3: platform evolution across multiple business lines
The note (based on cached material across the Swiggy Bytes series) summarizes a third theme: the platform must evolve to support multiple service lines (e.g., food plus other convenience verticals) while keeping the “pre-order” decision system fast and the delivery/logistics platform extensible. (📄 via this note + related posts list)

The post’s lesson is that at scale, “opening the app” is already a hard systems problem: strict latency budgets, spiky load, and probabilistic failure amplification through dependency graphs—all before the user places an order.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Swiggy | An Indian convenience/delivery platform; the note focuses on backend scaling and reliability challenges. |
| Swiggy Bytes | Swiggy’s engineering blog where the source post and series live. |
| Convenience-as-a-service | Swiggy’s framing for expanding beyond food delivery into multiple “convenience” offerings. |
| Bangalore | Example dense city used in the source to illustrate scale (1,000+ serviceable restaurants). |
| Serviceability | Deciding whether a restaurant/store can be shown as orderable for a user location/time given travel time and fleet capacity constraints. |
| ETA | Estimated time of arrival, the delivery-time promise shown per restaurant, computed on the critical path. |
| Promotions | Personalized offers/discount logic that must be computed alongside serviceability and ranking. |
| Ranking | Ordering restaurants based on multiple criteria (relevance, ETA, conversion likelihood, etc.) under latency constraints. |
| Collections | Curated groupings of restaurants relevant to user/location/time, computed as part of home feed. |
| Pre-order compute | The home-page decision workload that happens before an order is placed (serviceability + ETA + ranking + promos). |
| Latency budget | The maximum time allowed for the homepage computation to finish (e.g., “few hundred ms”). |
| SLO / SLA | Service-level objectives/agreements, e.g., “P99 < 300 ms” for user-facing latency. |
| P99 / P999 | Tail latency percentiles; controlling these is crucial under fanout because the slowest dependency dominates. |
| RPM | Requests per minute; used in the source to describe lunch/dinner load spikes (100K→300K, ~500K). |
| Autoscaling | Dynamically adding/removing capacity to follow the daily “camel hump” demand curve cost-effectively. |
| Peak traffic window | The source’s observation that only ~4–6 hours/day are peak; infra must scale down for the remaining low-traffic hours. |
| Microservices | An architecture with many independently deployed services participating in a single user request path. |
| Fanout | One request triggering many downstream calls; increases tail latency and failure probability. |
| Dependency graph / call graph | The graph of service-to-service calls (often a DAG) that determines latency and failure amplification. |
| Diamond dependency | A pattern where a service calls two services in parallel that both call a shared downstream (S5), creating shared failure hotspots. |
| S1/S2/S3/S5 (diagram labels) | Generic service labels used in the note’s sequence diagram to illustrate fanout and shared dependencies. |
| Brownout | Swiggy’s term for partial failure or “too slow,” including latency SLA breaches, not just hard errors. |
| Blackout | Swiggy’s term for complete dependency failure (e.g., a network partition or total outage). |
| Blast radius | How far a failure propagates through the system; minimizing this is a core reliability goal. |
| Circuit breaker | A pattern that stops calling a failing dependency (fail fast) to prevent overload and allow recovery. |
| Bulkhead | A concurrency/isolation limit that prevents one dependency from consuming all resources and collapsing the caller. |
| Retry storm | A situation where retries multiply load during a failure, turning a brownout into a broader outage. |
| Backoff + jitter | Retry best practice: delay retries and add randomness to avoid synchronized retry spikes. |
| Graceful degradation | Returning a reduced-quality but acceptable response instead of failing the entire request when dependencies degrade. |
| Deadlines / timeouts | Cutting off work after a fixed time to keep tail latency bounded and preserve the overall latency budget. |
| Load shedding | Intentionally dropping low-priority work/requests when overloaded to protect core functionality. |
| QPS | Queries/requests per second; the note uses it when discussing how retries and fanout inflate load. |
| RPC | Remote procedure call (service-to-service request); per-restaurant RPC fanout can explode compute cost. |
| CPU budget | Translating “computations/sec” into required CPU cores (e.g., 1M comps/sec × 50–500 µs each). |
| µs (microseconds) | The unit used in the note’s back-of-envelope CPU math for “cost per computation.” |
| Cache hits / caching | A key scaling technique: make most computations cheap by reusing results instead of recomputing per request. |
| Vectorized/batched compute | Doing work in bulk (SIMD/batching) rather than per-item loops, used here as a performance strategy. |
| Delivery monolith | The legacy logistics system mentioned in related Swiggy posts: vertically scaled, hard to extend/test/scale. |
| MySQL / Redis | Example datastore technologies mentioned as part of the legacy logistics architecture in the note. |
| Task / Job / Job_leg / Trip | Swiggy logistics domain entities (from related posts) used to model delivery workflows and assignments. |
| Central delivery equation | Swiggy’s phrase (in the series) for decomposing delivery time into components like travel + prep + assignment. |
| First mile / last mile | Parts of delivery travel time: pickup-side travel vs drop-off to the customer. |
| Geohash / S2 cells | Geospatial indexing schemes referenced in the note for fast “nearby” filtering before expensive ETA modeling. |
| Point-in-polygon | A geospatial test to determine whether a location lies inside a service zone/cluster polygon. |

## TL;DR (5 bullets max)

- **📄 Swiggy frames its backend challenges in three themes**: (1) computational complexity at scale (serviceability/ETA/promos/ranking within a few hundred ms), (2) availability + fault tolerance in high-fanout microservices, and (3) platform evolution to support multiple service lines (food, Instamart, Genie) at scale.
- **📄 The home page is a “combinatorial explosion” problem**: in dense areas, ~1,000 serviceable restaurants × ~1,000 concurrent app opens can imply **~1,000,000 computations/sec**, all within hundreds of ms.
- **📄 Peak traffic is spiky (“camel hump”)**: example storefront services scale from ~100K rpm to ~300K rpm at lunch and ~500K rpm at dinner, so autoscaling and cost-aware capacity planning matter.
- **📄 Swiggy emphasizes blast-radius control**: detect brownouts/blackouts, avoid retry storms, use circuit breakers, bulkheads, and graceful degradation.
- **🧠 The reusable lesson**: treat “pre-order” (serviceability + ETA promise) as a real-time decision system with latency budgets, and treat microservices resiliency as a product feature, not an afterthought.

## 1. Prerequisites — concepts you need first

- **Serviceability**: deciding whether a store/restaurant should be shown as orderable from a user’s location, given ETA and delivery capacity constraints (📄).
- **Latency budget**: total time allowed for a user-facing request, usually with SLOs like “P99 < 300 ms”.
- **Fanout**: one request triggers many downstream calls (parallel or sequential). High fanout increases failure probability and tail latency.
- **Brownout vs blackout (Swiggy definitions, 📄)**:
  - **Blackout**: 100% dependency failure (e.g., network partition).
  - **Brownout**: partial availability (some failures) or “success but too slow” (latency SLA breach).
- **Circuit breaker**: fail fast to stop hammering a broken dependency.
- **Bulkhead**: limit concurrency to protect a dependency (prevent resource exhaustion / queue buildup).
- **Retry storm**: misconfigured retries amplify load and can turn a brownout into a blackout (📄).

## 2. The problem

### Context and requirements (functional + non-functional)

When a customer opens the Swiggy app, Swiggy must quickly decide what to show:

- **📄 Which restaurants/stores are serviceable** for that user and time.
- **📄 ETA per restaurant/store** (a promise to the user).
- **📄 Personalized promotions + ranking + collections**.

All of this happens **before the user even places an order**, so it sits on the critical path of page load (📄).

Non-functional requirements:

- **📄 Latency**: “few hundred ms” for the home page computations.
- **📄 Throughput**: handle sharp lunch/dinner peaks and weekly weekend bumps.
- **📄 Reliability**: prevent cascading failures across “hundreds of microservices” with high fanout.
- **📄 Cost**: scale down outside peaks (4–6 peak hours, 6–8 low traffic hours, 📄).

### Previous architecture and why it broke

Swiggy’s posts describe two “previous architectures” depending on the theme:

- **Pre-order compute**: naive approaches (e.g., brute-force distance computations, too many per-restaurant calculations) don’t fit the latency budget at peak concurrency (📄).
- **Delivery/logistics**: **📄 a legacy “Delivery monolith”** backed by vertically scaled MySQL/Redis and low test coverage, hard to extend to new delivery models and hard to scale horizontally ([logistics re-architecture post](https://bytes.swiggy.com/re-architecting-swiggys-logistics-systems-ddf301a29fa0)).

### Why the new solution is necessary

- Swiggy’s product evolved into “convenience-as-a-service” across multiple service lines (📄), and:
  - The **pre-order system must stay fast** even as computations increase.
  - The **platform must remain reliable** even when individual services are degraded.
  - The **logistics platform must be extensible** beyond simple pickup/drop models.

## 3. The solution at a glance

This is a synthesized architecture consistent with the themes in the posts (📄 + 🧠). It’s intentionally simplified to highlight where complexity comes from.

```mermaid
flowchart LR
  U["User opens app (location, time)"] --> FE["Home feed service"]

  FE --> SVC["Serviceability decision"]
  FE --> ETA["ETA prediction"]
  FE --> RANK["Ranking + personalization"]
  FE --> PROMO["Promotions/fees"]

  SVC --> GEO["Geo filtering (clusters/polygons)"]
  SVC --> CAP["Fleet capacity / stress signals"]
  ETA --> MAP["Travel-time models (first/last mile)"]
  ETA --> REST["Restaurant prep-time model"]

  FE -->|parallel fanout| DEP["Many downstream microservices"]
  DEP -->|timeouts/circuit breakers| FE
```

One paragraph: Swiggy’s challenge is that a “simple” homepage is actually a **real-time decision system**. You must combine geography, routing/travel-time prediction, fleet capacity/stress, personalization, and pricing under strict latency budgets. At the same time, the microservices call graph has high fanout, so reliability comes from systematic blast-radius control (timeouts, retries, circuit breakers, bulkheads, graceful degradation) and from evolving core platforms (like logistics) into multi-tenant, extensible systems.

## 4. How it works — step by step

### Running example introduced here

It’s **Friday 7:30pm in Bangalore** (peak dinner). A user opens Swiggy at location \(L_u\). Swiggy must return a ranked list of restaurants with ETAs in <300ms P99 (💭 example budget), while traffic ramps toward the **📄 ~500K rpm dinner peak** for a storefront service.

### Step-by-step “homepage decision” flow (numbered)

1. **📄 Start from the user location** and identify nearby restaurants/stores that could possibly be served.
2. **📄 Apply serviceability**: don’t show options that would lead to “bad orders” (too slow deliveries), and maintain demand–supply equilibrium of the delivery fleet.
3. **📄 For each candidate restaurant**, compute an ETA and show it upfront.
4. **📄 Compute personalization/promotions/ranking** for the filtered candidates.
5. Return the homepage response within “few hundred ms” (📄).

### Worked example: ETA via the “central delivery equation” (📄)

From “The Swiggy Delivery Challenge (Part One)” (📄), Swiggy describes:

\[
\text{Delivery Time} = \max(\text{Assignment Delay} + \text{First Mile Time},\ \text{Prep Time}) + \text{Last Mile Time}
\]

Small numeric example (💭):

- Assignment delay = 4 min (finding a delivery partner)
- First mile = 6 min (partner reaches restaurant)
- Prep time = 12 min (restaurant cooks)
- Last mile = 14 min (restaurant → user + “last last mile”)

\[
\max(4+6,\ 12) + 14 = \max(10,\ 12) + 14 = 26\ \text{min}
\]

**Interpretation (🧠)**: assignment+first-mile can happen “in parallel” with prep. The max captures the critical path.

### Sequence diagram: fanout + resilience controls (Swiggy theme #2)

```mermaid
sequenceDiagram
  participant FE as Home feed service (S1)
  participant S2 as Dependency (S2)
  participant S3 as Dependency (S3)
  participant S5 as Shared dependency (S5)

  FE->>S2: Request (timeout + circuit breaker)
  FE->>S3: Request (timeout + circuit breaker)
  par S2 path
    S2->>S5: Request (bulkhead-limited)
    S5-->>S2: Response / error
  and S3 path
    S3->>S5: Request (bulkhead-limited)
    S5-->>S3: Response / error
  end
  alt Brownout/blackout detected
    FE-->>FE: Graceful degradation / fallback response
  else Healthy
    FE-->>FE: Aggregate results and respond
  end
```

## 5. Deep dive — internals

### 5.1 Theme 1: computational complexity at scale (📄)

Swiggy calls out the “combinatorial” nature of the problem:

- **📄 In dense Bangalore areas, >1,000 restaurants may be serviceable** from a location.
- **📄 If 1,000 customers open the app simultaneously**, Swiggy may need **>1 million computations per second**, while staying within “few hundred ms”.
- **📄 Daily load pattern** example: scale from ~100K rpm to ~300K rpm at lunch; elevated ~500K rpm at dinner.
- **📄 Resulting constraint**: you must autoscale compute/storage close to the demand graph; scaling for peak all day is too costly.

**🧠 What “1 million computations/sec” usually implies architecturally**

You can’t do expensive per-(user, restaurant) work. Systems typically rely on:

- **Hierarchical filtering**: cheap geo filters first, expensive ETA models later.
- **Precomputation**: cache geo clusters, hot routes, and restaurant features.
- **Vectorization / batching**: compute ETAs for many restaurants in one model call or one batch query.
- **Approximation**: “good enough to rank candidates” first, then refine for the top K.

### 5.2 Serviceability: more than distance (📄)

From “Engineering Challenges” and “What Serviceability means” (📄):

- **📄 Serviceability is not just radial distance**; it depends on road accessibility, traffic, travel time, and delivery capacity around the restaurant.
- **📄 Serviceability responsibilities include**:
  - deciding whether to show a restaurant/store
  - surge pricing decisions under fleet stress
  - ETA prediction and promise
  - capacity checks and graceful degradation to maintain demand–supply equilibrium
  - route distance calculation (restaurant → customer)
  - geo filtering of eligible stores/restaurants

**🧠 Implementation building blocks you’d expect**

- **Geospatial indexing**: geohash/S2 cells, point-in-polygon for zone/cluster membership, and neighborhood expansion.
- **Real-time signals**: delivery partner supply, order inflow, weather/traffic proxies, current kitchen load.
- **Controls**: “serviceability degradation” (reduce radius / reduce eligible set) to avoid overbooking under stress.

### 5.3 Theme 2: availability and fault tolerance in high-fanout microservices (📄)

Swiggy explicitly frames the reliability problem:

- **📄 Hundreds of services participate** in order fulfillment; operations are parallelized to reduce latency → high fanout.
- In this environment, **📄 failures must be localized** and blast radius limited.

From “Designing Resilient Microservices — Part 1” (📄):

- **📄 Define blackout vs brownout** (100% failure vs partial/slow).
- **📄 Detect with circuit breakers**.
- **📄 Prefer graceful degradation** where possible (approximate/fallback response).
- **📄 Retries are dangerous**: misconfigured retries can amplify load and cause cascading failures.
- **📄 Bulkheads / concurrency limits** help prevent resource exhaustion.
- **📄 Enforce an overall latency SLA** (example given: P99 100ms) and “clean up the call graph” when the deadline expires.

**🧠 Practical recipe for “blast-radius control”**

- **Deadlines everywhere**: one top-level deadline propagated to all downstream calls.
- **Retry budgets**: cap total retry attempts per request; exponential backoff + jitter.
- **Circuit breaker states**: closed → open → half-open with guarded probes.
- **Bulkheads**: per-dependency concurrency caps; fail fast when full.
- **Fallbacks**: cached results, approximate ranking, partial responses, “show fewer restaurants” mode.

### 5.4 Theme 3: platform evolution — logistics as a multi-tenant, multi-service-line platform (📄)

From “Re-Architecting Swiggy’s logistics systems” (📄):

- **📄 Legacy “Delivery monolith” problems**
  - Extensibility: built for hyperlocal food delivery; hard to add new capabilities or multi-leg deliveries.
  - Scaling: MySQL/Redis vertically scaled; hard to partition horizontally.
  - Maintainability: low test coverage → high QA time and regression risk.
- **📄 Vision**: a **multi-tenant, multi-service-line logistics platform** supporting Food, Stores, Genie, etc.
- **📄 Paradigm shift in modeling**
  - `Task`: unbreakable work entity (pickup, drop, click photo, etc.)
  - `Job`: client request for a sequence of tasks
  - `Job_leg`: component of a job executed by one delivery executive
  - `Trip`: sequence of tasks assigned to a delivery executive

**🧠 Why this modeling change matters**

It’s the difference between “one order = one pickup+drop” and “deliveries are workflows”:

- Multi-leg/hub-and-spoke deliveries become possible.
- Complex tasks (shopping, substitutions, payments) can be represented as explicit state transitions.
- Multi-tenant platform boundaries become clearer (service lines share primitives but isolate policies).

## 6. Scaling & performance math

### 6.1 From “1M computations/sec” to CPU budget (📄 + 💭)

- **📄** 1,000 restaurants × 1,000 concurrent app opens ⇒ **~1,000,000 computations/sec**.
- 💭 If each “computation” were just 50 µs of CPU (very optimistic), CPU required is:

\[
10^6 \times 50\ \mu s = 50\ \text{CPU-seconds per second} \Rightarrow \text{~50 cores continuously}
\]

If it’s 500 µs (more realistic once you include allocations, cache misses, RPC overhead):

\[
10^6 \times 500\ \mu s = 500\ \text{CPU-seconds per second} \Rightarrow \text{~500 cores}
\]

**🧠 Takeaway**: the only way this works is to ensure most “computations” are cheap (cached, batched, vectorized) and you avoid per-restaurant RPC fanout.

### 6.2 RPM peaks → autoscaling pressure (📄)

Swiggy’s storefront example: **~100K rpm → ~300K rpm (lunch) → ~500K rpm (dinner)** with long troughs.

**🧠 Autoscaling pitfalls**

- Cold starts and slow scale-up during sharp ramps.
- Cache warmup and thundering herds on downstream dependencies.
- DB connection storms when many pods start together.

Mitigations (🧠): predictive scaling (time-of-day), staggered rollouts, warm pools, connection pooling, and serving “degraded mode” pages when dependencies are stressed.

## 7. Design decisions & alternatives

| Problem | Swiggy-described direction | Alternatives | Tradeoffs |
| --- | --- | --- | --- |
| **Homepage compute under strict latency** | Early filtering + serviceability + fast ETA promise (📄) | Precompute everything; show fewer choices | Precompute can go stale; fewer choices can reduce conversion |
| **Microservice reliability under fanout** | Circuit breakers, controlled retries, graceful degradation (📄) | “Always retry”, or “fail the whole request” | Always retry causes storms; failing whole request harms UX |
| **Logistics extensibility** | Platform model: jobs/legs/tasks/trips (📄) | Keep monolith; or per-service-line systems | Monolith slows iteration; per-service-line duplicates work |

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
| --- | --- | --- | --- | --- |
| **Dependency brownout (slow)** | Latency SLO breach, error-rate rise (📄) | Tail latency spike; page load failure | Circuit breaker opens; fallback | Timeouts, bulkheads, load shedding |
| **Retry storm** | Increased QPS + failures on dependency | Cascading outage | Disable retries; open breakers | Retry budgets, backoff+jitter (📄) |
| **Fleet stress (demand > supply)** | Stress metrics (orders/partner availability) | Late deliveries, “bad orders” | Graceful degradation of serviceability (📄) | Demand shaping, dynamic radii, surge pricing |
| **Autoscaling lag at peak** | Saturated CPU, queueing | Elevated home page latency | Add capacity; degrade features | Predictive autoscaling, warm pools |
| **Logistics model mismatch** | High exception rate in workflows | Ops toil, user issues | Hotfix workflow; manual ops | Task/job modeling + test coverage (📄) |

## 9. Critical evaluation

- **Strengths**
  - **📄 Treats pre-order as first-class**: serviceability/ETA promise begins when the app opens.
  - **📄 Explicitly calls out retry storms and blast radius**: mature reliability thinking.
  - **📄 Logistics platform shift** enables new business models without constant rewrites.
- **Weaknesses / hidden assumptions**
  - Many details are deferred to deeper posts; this intro doesn’t specify data structures, caches, or model details.
  - “Graceful degradation” requires product alignment: you must define what partial correctness is acceptable.
- **Improvements (💭)**
  - Invest heavily in “degraded-mode UX contracts” so engineering fallbacks stay user-acceptable.
  - Build system-wide “latency budget tooling” to make fanout cost visible in PRs.

## 10. Interview angle (Staff / Principal)

### How to present this design in an interview

Tell the story as two intertwined systems:

- **A real-time decision system** (serviceability + ETA + ranking) with strict latency budgets.
- **A microservices reliability system** (timeouts, retries, breakers, bulkheads, graceful degradation) that keeps the first system available at peak.

### Follow-up questions with model answers

- **Q: Why is serviceability not just “distance < R”? (📄)**  
  **A:** Because feasibility depends on travel time (traffic/roads), fleet capacity/stress, and promised ETA constraints. A constant radius doesn’t match different city geographies and congestion patterns.

- **Q: How do you prevent a single slow dependency from causing a platform-wide outage? (📄 + 🧠)**  
  **A:** Use deadlines/timeouts, circuit breakers to fail fast, bulkheads to cap concurrency, and controlled retries with backoff. Add graceful degradation so user-facing flows can still return partial results.

- **Q: What’s the key modeling change in re-architecting logistics? (📄)**  
  **A:** Move from “one delivery order = pickup+drop” to “jobs composed of tasks/legs/trips,” enabling multi-leg workflows and new service lines.

### Common mistakes

- Over-fanning out RPCs per restaurant/store, blowing the latency budget.
- Retrying aggressively without budgets, causing retry storms.
- Treating “platform modeling” as only an internal refactor instead of an enabler for new business workflows.

## 11. Key insights & reusable patterns

- **Pre-order is delivery**: ETA and serviceability are part of fulfillment, not just “UI”.
- **Throughput spikes demand elasticity**: predictive autoscaling + degraded modes beat permanent peak provisioning.
- **Resilience must be systematic**: brownout/blackout detection + blast-radius controls are table stakes at 400+ microservices.
- **Platform modeling unlocks product**: jobs/legs/tasks are a general pattern for workflow-heavy logistics systems.

## 12. Common misconceptions

- **“ETA is just a map API call.”** At scale it’s a learned + rules system, and map APIs can be too slow/expensive (📄 Delivery Challenge).
- **“Retries increase reliability.”** Uncontrolled retries can reduce reliability by amplifying load (📄).
- **“Monolith vs microservices is the main issue.”** The real issue is meeting latency + reliability under peak spikes, whichever architecture you choose.

## 13. Revision cheat sheet

- **Theme 1 (compute)**: serviceability + ETA + promos + ranking under hundreds of ms; ~1M computations/sec at peak (📄).
- **Theme 2 (reliability)**: high fanout; brownout/blackout; circuit breaker + bulkhead + retry budgets + graceful degradation (📄).
- **Theme 3 (platform)**: logistics monolith → multi-tenant platform; jobs/legs/tasks/trips (📄).

## 14. Self-test questions

<details><summary>Why does high fanout make reliability harder even if each dependency is “99.9% available”?</summary>
Because overall success is the product of success probabilities across dependencies, and tail latency grows with the slowest dependency. With parallel fanout, one slow or failing dependency can dominate P99/P999 behavior unless you use strict deadlines and graceful degradation.</details>

<details><summary>What’s a “retry storm” and why is it dangerous (📄)?</summary>
When many callers retry aggressively during a dependency brownout, they amplify load on the already-stressed dependency, potentially turning partial failure into full failure and causing cascading outages.</details>

<details><summary>Explain the delivery time equation and why it uses max().</summary>
Delivery time is max(assignment+first-mile, prep-time) + last-mile. Assignment+first-mile can overlap with food prep, so the critical path is whichever finishes later, plus last-mile delivery to the customer.</details>

## References

- [A brief introduction to Engineering challenges at Swiggy](https://bytes.swiggy.com/engineering-challenges-at-swiggy-430dea6c86a3)
- [What Serviceability means at Swiggy?](https://bytes.swiggy.com/what-serviceability-means-at-swiggy-c94c1aad352a)
- [The Swiggy Delivery Challenge (Part One)](https://bytes.swiggy.com/the-swiggy-delivery-challenge-part-one-6a2abb4f82f6)
- [Re-Architecting Swiggy’s logistics systems](https://bytes.swiggy.com/re-architecting-swiggys-logistics-systems-ddf301a29fa0)
- [Designing Resilient Microservices — Part 1](https://bytes.swiggy.com/designing-resilient-microservices-part-1-6a72fe964759)
