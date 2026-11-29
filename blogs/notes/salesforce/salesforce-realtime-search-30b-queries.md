# Scaling Real-Time Search to 30B Queries (Sub-Second, Zero Downtime) — Explained

> **Source:** [Scaling Real-Time Search to 30 Billion Queries with Sub-Second Latency and 0 Downtime](https://engineering.salesforce.com/scaling-real-time-search-to-30-billion-queries-with-sub-second-latency-and-0-downtime/) · Salesforce Engineering · Apr 08, 2025 (as shown on the page)  
> **Related sources used:**  
> - Overload control / load shedding patterns: [Load Shedding in Distributed Systems: Overload Protection](https://seeitflow.com/core-concepts/core-patterns/load-shedding)  
> - Priority-based admission with sigmoid shaping: [Load shedding reference guide (Quarkus)](https://quarkus.io/guides/load-shedding-reference/)  
> - Distributed search architecture background: [Partitioned, Replicated Search Services](https://dl.acm.org/doi/pdf/10.1145/2038916.2038943)  
> - Real-time indexing/search background: [Earlybird: Real-Time Search at Twitter](https://cs.uwaterloo.ca/~jimmylin/publications/Busch_etal_ICDE2012.pdf)  
> **Access notes:** The primary post is **partially accessible** via WebFetch (content appears truncated mid-article). I supplemented with **WebSearch excerpts** from the same URL plus the related references above.  
> **Reading time:** ~55 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

This Salesforce Engineering post is a Q&A with **Sunil Kumar Konduru Subramanyam** (Search Platform team) about how Salesforce keeps **structured-data search** fast and reliable at extreme scale. The emphasis isn’t on a single algorithm; it’s on **overload protection**: deciding what work to do *when the system is under stress* so user-facing searches stay within SLA.

What their team does (as described in the post):

1. **Their mission and scale (numbers the post reports).**
   - They power structured-data search across Salesforce (so users can find **leads, accounts, cases, knowledge**, etc.).  
   - The system indexes **~6.9 petabytes** of data.  
   - It serves **900,000+ monthly active organizations** (up **36% YoY**).  
   - It handles about **30 billion searches per month**. They also mention growth from **22B → 29.4B monthly queries** (**+34%**) from **Jan 2024 to Jan 2025**.

2. **Why it’s hard: demand is bursty and externally driven.**  
   They highlight that query traffic spikes are often not “Salesforce events,” but things like:
   - health insurance open enrollment,
   - major televised events that spike food-delivery usage,
   - regional holidays that spike retail usage in Asia.  
   The problem is that worst-case capacity planning across all orgs would be prohibitively expensive, so they need **real-time adaptation**.

3. **The “incident-class” scenario: a migration created cascading load (numbers).**  
   A platform-driven migration scheduled roughly **9,000 orgs**. Each migration triggered heavy **indexing** activity. As the event progressed, CPU utilization surged to about **500%** in the affected search cluster because **indexing, query serving, and internal replication** all contended for the same compute resources.

4. **How they detected overload: error rate as the primary stress signal.**  
   Their load-shedding framework uses **increasing error rates from search server responses** as the key indicator that the system is under stress (they describe this as “black-box monitoring”).

5. **What they did under stress: priority-based load shedding.**  
   Every request is assigned a **priority score from 0 to 100**:
   - **Priority 0**: live user queries from interactive UIs that need real-time answers. These are *never* dropped.  
   - **Priority 100**: background/batch work such as replication jobs and low-urgency indexing.  
   A **dynamic threshold engine** monitors system health; when error rate rises, it lowers the threshold and starts dropping (shedding) work above that threshold (i.e., lower-priority work). They also mention smoothing functions to avoid oscillation.

6. **What happened during the migration spike (numbers).**
   - The system stayed up without extra hardware and without downtime.  
   - End-user queries continued to meet SLA, with **sub-300 ms latency**, even while CPU load increased roughly **5×**.  
   - Deferred work was retried later using backoff: they mention **~30 minutes** for initial failures, with **longer intervals** for subsequent retries. They emphasize this happened automatically without developer intervention.

7. **The lessons they want you to take away.**
   - **Prioritize instead of scaling first**: shedding low-priority work can be more efficient than overprovisioning.  
   - **Use simple, robust “black-box” signals** (like error rate) to trigger protective behavior.  
   - **Avoid oscillation** with smooth response curves (they cite sigmoid-style scaling and EMA-like calculations).  
   - A numeric priority system (0–100) gives fine-grained control compared to coarse tiers.

8. **What they’re building next.**  
   They’re expanding beyond binary accept/reject into more nuanced **rate limiting** and throttling across layers, plus **decoupled autoscaling and rebalancing** (shedding reacts instantly; autoscaling adds capacity later if needed). They also plan “multi-metric” health signals beyond error rate, including **latency**, **queue depth**, and **garbage-collection pressure**.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Salesforce | The company operating the multi-tenant search platform described. |
| Salesforce Search Platform | Internal platform that powers structured-data search across Salesforce products (“Clouds”). |
| Structured-data search | Search over structured CRM records (entities/fields) rather than unstructured documents only. |
| CRM | Customer relationship management data model (accounts, leads, cases, etc.) that users search over. |
| Sales Cloud / Service Cloud | Salesforce product suites that depend on fast search over CRM entities. |
| Data Cloud | A Salesforce data product mentioned as a newer integration surface for search workflows. |
| Organization (org) | A Salesforce tenant/customer environment; the platform serves many orgs at once. |
| Monthly active orgs | Count of orgs actively using Salesforce in a month; used as a scale indicator. |
| Indexed data (petabytes) | Size of the search index corpus; here reported as ~6.9 PB. |
| Query volume (billions/month) | Total number of searches served per month (30B; plus growth numbers). |
| Latency | End-to-end response time for user queries; the post highlights sub-300 ms as a goal/result. |
| SLA / SLO | Latency/reliability targets the platform must meet for user-facing search. |
| Traffic spike | A burst of incoming requests driven by external events or platform operations. |
| Capacity planning | Provisioning enough compute for expected load; insufficient alone for volatile spikes. |
| Migration event | Platform-driven change where many orgs move/upgrade, triggering extra indexing work. |
| Indexing | Work that ingests/updates data into the search index; CPU/IO heavy. |
| Replication | Internal work that copies index/state to replicas for availability and scale. |
| Search cluster | Fleet of servers/pods that execute indexing, querying, and replication workloads. |
| Contention | Multiple workloads competing for the same CPU/IO resources, causing latency and errors. |
| Cascading overload | Failure mode where queueing/timeouts/errors amplify load and can destabilize the system. |
| Overload control | Techniques to keep a system stable when demand temporarily exceeds capacity. |
| Load shedding | Deliberately rejecting/deferring lower-priority work to protect critical traffic. |
| Admission control | Gate that decides whether a request is allowed to execute given current system health. |
| Priority score (0–100) | Numeric score used to rank urgency/importance of work; lower is higher priority. |
| Priority 0 | Highest priority class, described as live UI queries that are never dropped. |
| Background tasks | Non-user-facing work (batch jobs, indexing backfills, replication) that can be deferred. |
| Dynamic threshold engine | Controller that adjusts the accept/drop cutoff based on observed stress signals. |
| Error rate | Fraction of requests failing; used as a “black-box” signal indicating overload. |
| Black-box monitoring | Using externally visible symptoms (like error rate) instead of detailed internal metrics. |
| Smoothing | Preventing rapid oscillations by dampening noisy signals and gradual control changes. |
| EMA (exponentially weighted moving average) | A common smoothing method; the note uses it to explain “EMA-like calculations.” |
| Sigmoid shaping | A smooth, non-linear response curve for throttling/shedding to avoid abrupt changes. |
| Oscillation | Thrash where shedding toggles on/off repeatedly; smoothing/hysteresis mitigate this. |
| Exponential backoff | Retry strategy that waits longer after repeated failures; used for deferred background work. |
| Retry window (30 minutes, etc.) | Concrete backoff timing mentioned in the post for deferred tasks. |
| Rate limiting | Enforcing request-rate caps; mentioned as a future enhancement beyond binary shedding. |
| Throttling | Slowing some classes of work instead of dropping them outright. |
| Autoscaling | Adding/removing capacity automatically; described as complementary to instant shedding. |
| Rebalancing / cross-cell distribution | Moving load across cells/regions to stabilize longer-term hot spots. |
| Queue depth | Count of pending work; mentioned as a future health signal beyond error rate. |
| GC pressure | Garbage-collector overhead; mentioned as a future health signal for deciding when to shed. |
| Fairness / starvation protection | Design concerns when shedding work: avoid permanently starving some orgs/work types. |
| Salesforce Knowledge | Salesforce’s help-article base that support agents search; used as the hypothetical running example in §4.1. |
| Hysteresis | Using two trigger points (e.g. start shedding above 3%, stop below 1.5%) so the system doesn’t flip on/off around one value. |
| Ramp limit | Cap on how fast the threshold may rise during recovery (e.g. +5 per tick), so shed work returns gradually. |
| HTTP 503 / 429 / Retry-After | 503 = server overloaded, 429 = client sending too much, Retry-After = header telling the caller when to retry. The blog names no code; 503 is a typical choice for shedding. |
| Jitter | Random extra delay added to retries so many failed jobs don’t all retry at the same instant. |
| Thundering herd | Many clients retrying at the same moment, creating a new spike. |
| Bulkhead | Splitting resources into separate capped pools per workload so one workload can’t exhaust shared capacity (named after ship compartments). |
| Semaphore | Counter that allows at most N concurrent holders; used as an in-process concurrency cap per pool. |
| Bounded queue | Wait line with a maximum length; when full, new work is rejected instead of piling up in memory. |
| Little’s law | In-flight requests = arrival rate × time in system; used to size concurrency slots. |
| cgroups v2 (`cpu.max`, `cpu.weight`, `io.max`) | Linux kernel feature for capping or weighting CPU and disk IO per process group. Kubernetes CPU limits/requests map onto it. |
| Work-conserving | Scheduling that lets a workload use idle capacity from others (weights) instead of a fixed hard cap. |
| Node pool / tier separation | Running indexing and query serving on different machines for the strongest isolation. |
| Elasticsearch thread pools | Per-node `search` and `write` pools with bounded queues; a full queue returns HTTP 429. |
| Page cache | OS memory holding recently read file pages; heavy indexing can evict pages hot queries need. |
| CPU pinning (`cpuset`) | Restricting a process to specific cores to avoid cache and core contention. |

## TL;DR (5 bullets max)

- **📄 From the source:** Salesforce’s Search Platform serves **~30B searches/month** over **~6.9 PB indexed** for **~900k monthly active orgs**, targeting **sub-300 ms** query latency under normal conditions.  
- **📄 From the source:** During a migration event (about **9,000 orgs**) CPU spiked to **~500%** in a cluster because **indexing + query serving + replication** contended for compute.  
- **📄 From the source:** They protected end-user queries with **priority-based load shedding**: requests get a **0–100** score; a **dynamic threshold** drops low-priority work as **error rate** increases; **priority 0** (live UI queries) is never dropped.  
- **🧠 Engineering knowledge:** This is a classic **overload control** loop: pick a “stress signal” (error rate), smooth it (EMA), and shed lower-priority work with a stable response curve (sigmoid + hysteresis) to avoid oscillation.  
- **🧠 Engineering knowledge:** The real design challenge isn’t computing a score — it’s ensuring **fairness, starvation protection, recovery behavior, and correctness** when you defer indexing/replication.

## 1. Prerequisites — concepts you need first

- **Distributed search 101**
  - **🧠 Engineering knowledge:** A search service typically builds an **index** (often an inverted index) over records. Queries hit **search nodes** that consult local index shards and return ranked matches.
  - **📄 From related sources:** Large systems scale search by **partitioning** indexes into shards and **replicating** them for throughput and availability.

- **Indexing vs querying vs replication**
  - **🧠 Engineering knowledge:** Search platforms run multiple concurrent workloads:
    - **Query serving**: latency-sensitive, user-facing.
    - **Indexing**: CPU/IO heavy (parsing, tokenization, segment creation).
    - **Replication**: moving index data to replicas; also CPU/IO heavy.

- **Overload control / load shedding**
  - **🧠 Engineering knowledge:** When offered load > capacity, you must reduce work; otherwise queues build, timeouts increase, and you can spiral into cascading failure.
  - **📄 From related sources:** Stable load shedding uses **smoothing** (EMA), **hysteresis** (enter/exit thresholds), and **gradual recovery** to avoid oscillations.

- **EMA (exponentially weighted moving average)**
  - **🧠 Engineering knowledge:** EMA smooths a noisy signal:
    \[
    \text{ema}_t = \alpha \cdot x_t + (1-\alpha)\cdot \text{ema}_{t-1}
    \]
    where \(x_t\) is the latest measurement (e.g., error rate), and \(\alpha\) controls how quickly you react.

## 2. The problem

### Context and requirements

- **📄 From the source:** Salesforce Search Platform powers structured data search across Salesforce Clouds and must deliver fast results for end users (support agents, sales reps).
- **📄 From the source:** Traffic is volatile and driven by external events (industry spikes, holidays, etc.). Planning for worst-case across all orgs would be too expensive.

### Incident-class scenario: migration-triggered cascading load

- **📄 From the source:** ~9,000 org migrations triggered significant indexing; CPU surged to ~500% in the affected cluster.
- **📄 From the source:** Indexing, query serving, and internal replication competed for the same compute.
- **📄 From the source:** Stress was detected via rising **error rates from search server responses** (a “black-box” signal).

### Why “just add capacity” is not the best first response

- **📄 From the source:** The platform stabilized without additional hardware or downtime.
- **🧠 Engineering knowledge:** Overprovisioning for rare spikes is wasteful; it can also fail to prevent overload if the spike exceeds even the extra headroom. Overload control is often the cheapest and most reliable defense.

## 3. The solution at a glance

```mermaid
flowchart LR
  Q["Incoming work<br/>(queries, indexing, replication)"] --> S["Priority scoring<br/>(0..100)"]
  S --> A["Admission controller<br/>(dynamic threshold)"]
  A -->|admit| W["Work executes<br/>(search cluster)"]
  A -->|shed| D["Deferred / retried later<br/>(backoff)"]
  W --> M["Black-box health<br/>(error rate, latency)"]
  M --> C["Controller update<br/>(EMA + smoothing)"]
  C --> A
```

**📄 From the source:** Salesforce assigns each request a **priority score** and uses a **dynamic threshold engine** that lowers the threshold when error rates rise, dropping requests “above the threshold” (lower priority), while guaranteeing that top-priority interactive queries are never dropped.

## 4. How it works — step by step

### Running example (consistent through the note)

**💭 Assumption / hypothetical:** A single search cluster is simultaneously handling:
- **UI search queries** (priority 0): end users typing in the UI.
- **Indexing jobs** (priority 90–100): backfills, migration-triggered indexing.
- **Replication sync** (priority 70–90): keeping replicas caught up.

Now a migration wave starts and indexing load spikes.

### Step-by-step execution flow

1. **Classify each inbound request**
   - **📄 From the source:** Every request gets a score **0..100** based on business impact/urgency.
   - **📄 From the source:** Priority 0 represents live UI queries; priority 100 represents background tasks (batch, replication jobs, low-urgency indexing).

2. **Measure system stress using a black-box signal**
   - **📄 From the source:** Their primary stress indicator is **error rate from search server responses**.
   - **🧠 Engineering knowledge:** Black-box signals are valuable because they capture emergent stress even if you mis-measure CPU saturation, queue depth, or GC.

3. **Smooth the stress signal**
   - **📄 From the source:** They use “EMA-like calculations” and “smoothing functions” to prevent oscillation.
   - **🧠 Engineering knowledge:** Without smoothing, a single burst of timeouts can trigger aggressive shedding and immediate recovery, causing a sawtooth pattern of instability.

4. **Adjust the admission threshold**
   - **📄 From the source:** If error rate increases, the threshold is lowered, dropping more low-priority work.
   - **🧠 Engineering knowledge:** You typically implement:
     - an **enter** threshold (start shedding),
     - an **exit** threshold (stop shedding), and
     - a **ramp** (gradual re-admission).

5. **Shed lower-priority work first**
   - **📄 From the source:** Low-priority operations like background indexing and replication can be suppressed/deferred; end-user queries continue to meet SLA.
   - **📄 From the source:** Deferred tasks use **exponential backoff** and are retried off-peak.

6. **Guarantee “never drop” classes**
   - **📄 From the source:** Priority 0 user-facing queries are never dropped.
   - **🧠 Engineering knowledge:** This guarantee requires reserving headroom: you must ensure lower-priority traffic can’t saturate all worker slots.

### Sequence diagram (admission + shedding)

```mermaid
sequenceDiagram
  autonumber
  participant Client as Client
  participant GW as Search gateway
  participant AC as Admission controller
  participant Cluster as Search cluster
  participant Metrics as Health metrics
  participant BG as Background scheduler

  Client->>GW: Request (type, org, ...)
  GW->>AC: Score request (0..100)
  AC->>Metrics: Read smoothed error rate (EMA)
  AC-->>GW: Admit or Shed (threshold-based)
  alt Admitted
    GW->>Cluster: Execute
    Cluster-->>GW: Response
    GW-->>Client: Response
    Cluster-->>Metrics: Emit success/error
  else Shed
    GW-->>Client: Fast reject, no server-side queue
    Client->>BG: Schedule own retry later (backoff)
  end
```

## 4.1 Timeline walkthrough: Knowledge search, normal traffic → spike → recovery

**In simple terms:** We follow one cluster minute by minute. Traffic is normal, a spike hits, the controller sheds background work, and then it slowly lets that work back in.

**What is real vs made up here:**
- **📄 From the source:** priority 0 = live UI queries, never dropped. Background indexing and replication have high scores and get shed first. The stress signal is error rate, smoothed "EMA-like". Sigmoid-style scaling. Shed work retries after ~30 min, then longer. UI queries stayed under 300 ms.
- **💭 Assumption / hypothetical:** every number below (QPS, error rates, \(\alpha\), curve constants, the 1.5% / 3% hysteresis points, the ramp limit, the HTTP status code). The blog does not publish its formula.

### The setup

**💭 Assumption / hypothetical:** A support org, "Acme Health", uses Salesforce **Knowledge** (the help-article base that support agents search while on a call). Its search cluster handles three kinds of work:

| Work | Example | Priority | Normal rate |
|---|---|---|---|
| Agent searches Knowledge | `"reset portal password"` | **0** | 2,000 req/s |
| Replication sync | copy new index segments to replica | **80** | 200 req/s |
| Article re-indexing | re-index edited articles | **95** | 300 req/s |

**Controller settings (💭 hypothetical):**
- **Measure:** raw error rate every 10 s.
- **Smooth:** \(\text{ema}_t = 0.3 \cdot x_t + 0.7 \cdot \text{ema}_{t-1}\)
- **Hysteresis:** start shedding when EMA > **3%**. Stop shedding only when EMA < **1.5%**.
- **Sigmoid curve** (EMA in %, threshold from 0 to 100):
  \[
  \text{threshold}(e) = \frac{100}{1 + e^{\,0.6\,(e - 8)}}
  \]
  At EMA 8% the threshold is 50. Lower EMA pushes it toward 100, higher EMA toward 0.
- **Ramp limit:** while recovering, the threshold may rise at most **+5 per tick**. It may fall as fast as needed.
- **Rule:** admit a request if `priority <= threshold`. Priority 0 is always admitted.

### The phases at a glance

```mermaid
flowchart LR
  H["Healthy<br/>threshold 100<br/>admit all"] -->|"EMA above 3%"| S["Shedding<br/>threshold follows sigmoid<br/>reject priority above it"]
  S -->|"errors fall"| R["Recovering<br/>threshold rises max +5 per tick"]
  R -->|"EMA rises again"| S
  R -->|"EMA below 1.5%"| H
  H -->|"30 min later"| B["Retry wave<br/>deferred jobs come back"]
  B -->|"healthy"| H
  B -->|"overloads again"| S
```

### Tick-by-tick trace (10 s per tick)

**💭 Assumption / hypothetical numbers; the math is real.**

| Tick | What's happening | Raw error | EMA | Threshold | Re-index (95) | Replication (80) | Agent search (0) |
|---|---|---|---|---|---|---|---|
| t0 | Normal morning | 0.5% | 0.5% | 100 | ✅ admitted | ✅ | ✅ ~120 ms |
| t1 | Migration fires a **bulk re-index of 50,000 articles**. Open-enrollment calls spike agent searches too | 4% | 0.3·4 + 0.7·0.5 = **1.6%** | 100 | ✅ | ✅ | ✅ |
| t2 | CPU climbs, timeouts start | 9% | 0.3·9 + 0.7·1.6 = **3.8%** → crosses 3%, **shedding ON** | **92** | ❌ rejected | ✅ | ✅ |
| t3 | Still overloaded | 12% | **6.3%** | **74** | ❌ | ❌ rejected | ✅ |
| t4 | Shedding starts to help | 7% | **6.5%** | **71** | ❌ | ❌ | ✅ |
| t5 | CPU drops | 3% | **5.4%** | curve says 82, ramp allows **76** | ❌ | ❌ | ✅ |
| t6 | Calm | 1% | **4.1%** | curve 91, ramp **81** | ❌ | ✅ back in | ✅ |
| t7 | Calm | 1% | **3.2%** | curve 95, ramp **86** | ❌ | ✅ | ✅ |
| t8 | Calm | 1% | **2.5%** (still above 1.5%) | curve 96, ramp **91** | ❌ | ✅ | ✅ |
| t9 | Calm | 1% | **2.1%** | curve 97, ramp **96** | ✅ new re-index admitted | ✅ | ✅ |
| t10–t11 | Calm | 1% | 1.7% → 1.5% (not yet below) | **98** | ✅ | ✅ | ✅ |
| t12 | Calm | 1% | **1.4%** → below 1.5%, **shedding OFF** | 100 | ✅ | ✅ | ✅ |
| +30 min | **Retry wave:** batches rejected at t2–t8 come back | 2–3% | stays under 3% | 100 | ✅ catches up | ✅ | ✅ |

### What each step teaches

1. **t1, the EMA ignores the first jump.** Raw errors hit 4%, but the EMA is only 1.6%. The controller doesn't panic on one bad reading.
2. **t2, sustained stress gets through.** A second bad reading lifts the EMA over 3%. The threshold drops to 92, so only priority 93–100 (bulk re-index) is cut. This is the smallest cut that helps.
3. **t3, it cuts deeper only if needed.** Errors are still high, so the threshold falls to 74 and replication (80) is shed too. Agent searches are never touched.
4. **t4–t5, falling is fast and rising is slow.** The curve wants 82 at t5, but the ramp limit allows only 76. Letting everything back at once would bring the errors back. That's the oscillation the blog warns about.
5. **t6, work returns in priority order.** Replication (80) comes back before re-index (95). Recovery is the reverse of shedding.
6. **t8, hysteresis holds.** The EMA is 2.5%, below the 3% start point, but shedding mode stays on until it falls under 1.5%. One trigger point would let the system flip on and off around 3%.
7. **+30 min, the retry wave goes through the same gate.** If the returning jobs push errors up again, the loop sheds them again. That's why the system needs no humans. 📄 *The blog stresses this happened "without developer intervention."*

### One request of each type at the peak (t3)

```mermaid
sequenceDiagram
  autonumber
  participant Agent as Support agent UI
  participant Job as Re-index job runner
  participant GW as Search gateway
  participant AC as Admission controller
  participant Cluster as Search cluster

  Note over AC: EMA 6.3 percent, threshold 74
  Agent->>GW: search reset portal password (priority 0)
  GW->>AC: priority 0 vs threshold 74
  AC-->>GW: admit (0 is never shed)
  GW->>Cluster: execute query
  Cluster-->>GW: top 10 articles
  GW-->>Agent: results in about 280 ms

  Job->>GW: index batch 4127, 500 articles (priority 95)
  GW->>AC: priority 95 vs threshold 74
  AC-->>GW: shed
  GW-->>Job: fast reject, e.g. 503 + Retry-After, under 1 ms of work
  Note over Job: mark batch 4127 failed, retry at +30 min
  Job->>Job: wait 30 min plus random jitter
  Job->>GW: retry batch 4127 (threshold now 100)
  GW-->>Job: admitted and indexed
```

**What the caller sees (💭 hypothetical status code):**

```http
HTTP/1.1 503 Service Unavailable
Retry-After: 1800
X-Shed-Reason: priority 95 above threshold 74
```

The job runner keeps the failed batch in its own job store, not in the search server. It retries after ~30 min 📄. If that fails too, it waits longer 📄 (e.g. 60, then 120 min 💭).

### The controller loop as code

**💭 Assumption / hypothetical** sketch matching the trace above:

```python
import math

ALPHA, ENTER, EXIT, RAMP = 0.3, 3.0, 1.5, 5

ema, threshold, shedding = 0.5, 100.0, False

def curve(e):                      # e = EMA error rate in %
    return 100 / (1 + math.exp(0.6 * (e - 8)))

def tick(raw_error_pct):           # runs every 10 s
    global ema, threshold, shedding
    ema = ALPHA * raw_error_pct + (1 - ALPHA) * ema
    if not shedding and ema > ENTER:
        shedding = True
    elif shedding and ema < EXIT:
        shedding = False
    target = curve(ema) if shedding else 100
    if target < threshold:
        threshold = target                     # cut instantly
    else:
        threshold = min(target, threshold + RAMP)  # recover slowly

def admit(priority):               # runs per request, O(1)
    return priority == 0 or priority <= threshold
```

The `admit` check is just one comparison per request, so rejecting is nearly free. The heavier work happens in `tick`, once every 10 s and not per request.

### What would go wrong without each piece

| Remove this | What you'd see in the trace |
|---|---|
| EMA (use raw errors) | t1 alone triggers shedding. At t5 raw is 3%, so shedding stops too early and flaps |
| Hysteresis | Around EMA ≈ 3%, shedding turns on and off every tick |
| Ramp limit | At t5 the threshold jumps to 82, re-index floods back, and errors spike again at t6 |
| Priority 0 exemption | When EMA is very high, the curve drives the threshold near 0. Without the exemption, agent searches could be shed too |
| Retry jitter | All 50,000 batches return at exactly +30 min and cause a second spike (a thundering herd) |

## 5. Deep dive — internals

## 5.1 A plausible search platform architecture (generic)

**📄 From the source:** The platform runs query serving, indexing, and replication concurrently and contends for CPU during spikes.

**🧠 Engineering knowledge:** A typical architecture looks like:

```mermaid
flowchart TD
  subgraph Ingest["Ingestion + indexing"]
    C1["Change stream<br/>(CRM updates)"] --> IDX["Index builders"]
    IDX --> SH["Index shards"]
  end

  subgraph Serve["Query serving"]
    UI["UI queries"] --> GW["Search gateway"]
    GW --> QN["Query nodes"]
    QN --> SH
  end

  subgraph Rep["Replication"]
    SH --> RPL["Replication pipeline"]
    RPL --> SH2["Replica shards"]
  end
```

**📄 From related sources:** At large scale, sharding and replication are standard for throughput/availability; the hard part is coordinating updates while keeping query latency low.

## 5.2 Priority scoring: what should go into the 0–100 number?

**📄 From the source:** Score reflects urgency/business impact; examples:
- score 0: live UI queries
- score 100: background batch, replication, low-urgency indexing

**🧠 Engineering knowledge: robust scoring dimensions**
- **User impact**: interactive vs async.
- **Staleness tolerance**: can it be delayed minutes/hours?
- **Cost to retry**: does retry amplify load? (write amplification)
- **Tenant fairness**: one org shouldn’t starve others.
- **Dependency criticality**: replication might be needed for failover readiness; you may cap how long you can suppress it.

## 5.3 Admission controller design: thresholds, hysteresis, and sigmoid curves

**📄 From the source:** Threshold engine lowers threshold as error rate increases; uses smoothing; “sigmoid scaling.”

**📄 From related sources (Quarkus):** A sigmoid curve can map overload depth to rejection probability smoothly, shedding low-priority traffic aggressively just past the limit, but avoiding harsh discontinuities.

**🧠 Engineering knowledge: why sigmoid helps**
- Step functions (drop everything above a hard threshold) can oscillate.
- Sigmoid-like curves produce **graceful degradation** and are easier to tune.

**💭 Assumption / hypothetical: controller sketch**

Let:
- \(e\) = EMA-smoothed error rate (0..1)
- \(T\) = “start shedding” threshold
- \(k\) = curve steepness

Compute “shedding intensity”:
\[
p = \frac{1}{1 + e^{-k(e - T)}}
\]

Then, for a request with score \(s\in[0,100]\), admit if:
- \(s \le \text{currentThreshold}\), or
- \(s > \text{currentThreshold}\) but random() > \(p\) (probabilistic shedding), depending on design.

**🧠 Engineering knowledge:** Salesforce’s description reads closer to deterministic dropping “above threshold,” but sigmoid shaping can still be used to move the threshold smoothly.

## 5.4 Why “error rate” is a strong stress signal

**📄 From the source:** They treat increasing search-server error rate as the primary indicator.

**🧠 Engineering knowledge:** Under overload:
- queues grow,
- timeouts rise,
- downstream dependencies fail,
- error rate rises.

Error rate is also hard to “game” and captures internal pathologies that CPU% might not (lock contention, GC pauses, thread pool starvation).

## 5.5 Deferring indexing/replication: correctness implications

**📄 From the source:** Low-priority tasks like indexing and replication were deferred with exponential backoff and retried later.

**🧠 Engineering knowledge: what can go wrong**
- **Stale results:** delaying indexing means users won’t find newly created/updated records.
- **Replica lag:** delaying replication increases RPO/RTO risk (failover may serve stale data).
- **Backlog bursts:** when you re-enable deferred work, you risk a thundering herd.

**🧠 Engineering knowledge: mitigations**
- Put **hard bounds** on how long you can defer replication or critical indexing.
- Use **token buckets** for backlog replay (rate-limited recovery).
- Separate resource pools (or at least concurrency limits) for:
  - UI queries (reserved capacity),
  - indexing,
  - replication.
  §5.6 designs these pools in detail.

## 5.6 Bulkhead isolation: so migration load can’t starve query serving

**In simple terms:** A ship is split into sealed compartments (bulkheads), so one leak floods one compartment, not the whole ship. Do the same with compute: give queries, indexing, and replication **separate, capped pools**. A migration can then fill only its own pool, never the query pool.

**What is real vs proposed:**
- **📄 From the source:** indexing, query serving, and replication **competed for the same compute** during the 9,000-org migration. CPU hit ~500%. Their fix was priority shedding, and they plan "decoupled autoscaling and rebalancing."
- **💭 Proposed design:** the blog does **not** say Salesforce uses bulkheads. Everything below is a proposed improvement with hypothetical numbers.

### Why shedding alone is not enough

**In simple terms:** Shedding is a smoke alarm, because it reacts after errors appear. A bulkhead is a firewall, because it stops the fire from spreading in the first place.

| | Priority shedding (what the blog describes) | Bulkhead (proposed) |
|---|---|---|
| When it acts | **After** the smoothed error rate rises (t2 in the §4.1 trace) | **Before**, through a fixed cap that is always on |
| Who pays first | Some agent queries already failed or slowed in t1–t2 | Nobody. Migration just runs slower |
| In-flight work | Already-admitted heavy index batches keep burning CPU | Can never exceed the pool size |
| Depends on | A good stress signal plus tuning (α, curve) | A static or slowly tuned capacity split |
| Bug in scoring | A bulk job mislabeled as priority 0 bypasses shedding | Still capped, because the pool is chosen by workload type |

**🧠 Engineering knowledge:** Use both. Bulkheads stop one workload from starving another. Shedding decides who loses when a single pool, or the whole cluster, is overloaded.

### The layers of a bulkhead

**In simple terms:** You can isolate at several depths. Deeper layers isolate better but cost more.

```mermaid
flowchart TD
  GW["Search gateway<br/>(classify by workload type)"] --> QP["Query pool<br/>reserved: 10 cores, 40 slots"]
  GW --> IP["Indexing pool<br/>cap: 4 cores, 4 slots, queue 20"]
  GW --> RP["Replication pool<br/>cap: 2 cores, 2 slots"]
  QP --> QN["Query nodes / threads"]
  IP --> IN["Indexer nodes / threads"]
  RP --> RN["Replication workers"]
  IP -.->|"pool full"| REJ["Fast reject, caller backs off"]
  RP -.->|"pool full"| REJ
```

| Layer | Mechanism | What it isolates | What still leaks |
|---|---|---|---|
| 1. In-process | Separate **thread pools / semaphores** per workload, each with a **bounded queue** | Concurrency slots | CPU cores, heap memory, disk IO, page cache |
| 2. OS / container | **cgroups v2** `cpu.max` (hard cap) and `cpu.weight` (share). Kubernetes CPU limits map to these | CPU time | Memory bandwidth, disk IO (unless `io.max` is set), shared index files |
| 3. Separate pods / node pools | Indexers and query servers run on **different machines**. Indexers build segments and ship them to searchers | Nearly everything on the node | Network, the shared object store or segment copy path |
| 4. Per-tenant (per-org) | Per-org caps **inside** each pool | One huge org’s migration starving other orgs’ indexing | Nothing extra, but adds bookkeeping |
| 5. Cell | Different cell/cluster per group of orgs | Blast radius of a whole cluster failure | Cost: more idle capacity |

**🧠 Engineering knowledge, a real example of layer 1:** Elasticsearch/OpenSearch nodes already run separate `search` and `write` thread pools, each with a fixed size and a bounded queue. When the `write` queue is full, the node rejects with **HTTP 429** (`es_rejected_execution_exception`) instead of borrowing search threads. Layer 3 is the idea behind newer **indexing/search tier separation** (separating writer nodes from reader nodes) in search engines.

### Sizing it on the running example

**In simple terms:** Size the query pool for its **peak**. Cap the migration to what's left over. The migration then just takes longer.

**💭 Assumptions (one 16-core query node, Knowledge example from §4.1):**
- Agent search: **250 QPS** per node at peak, **20 ms CPU** each (parsing, permission filtering, scoring), **120 ms** wall-clock latency (the rest is IO and fan-out waits).
- Re-index: **20 ms CPU per article**.
- Replication: needs ~**1 core** in steady state.

**1. CPU for queries:**
\[
250 \text{ req/s} \times 0.020 \text{ s CPU} = 5 \text{ core-seconds per second} = 5 \text{ cores}
\]
Plan for 2× bursts and GC: **reserve 10 cores.** (Real query costs vary a lot. Measure, don't guess.)

**2. Concurrency slots for queries (Little’s law):** in-flight requests = arrival rate × time in system.
\[
250 \times 0.12 \text{ s} = 30 \text{ in flight} \Rightarrow \text{query semaphore} \approx 40 \text{ (headroom)}
\]

**3. What the migration wants versus what it gets:**
- Uncapped, the bulk re-index pushes as fast as it can, say **2,000 articles/s per node**:
  \[
  2{,}000 \times 0.020 = 40 \text{ cores wanted on a 16-core box}
  \]
  That's the "500% CPU" situation: indexing takes every core and queries queue behind it.
- With a **4-core cap**:
  \[
  4 \text{ cores} / 0.020 \text{ s} = 200 \text{ articles/s} \Rightarrow 50{,}000 \text{ articles in } 250 \text{ s} \approx 4 \text{ min}
  \]
  The migration takes 4 minutes instead of 25 seconds, and the agents notice nothing.

**4. The split (16 cores):**

| Pool | Cores | Slots | Queue | When full |
|---|---|---|---|---|
| Query (priority 0) | **10 reserved** | 40 | small (10) | Priority shedding among queries. Priority 0 last |
| Indexing (85–100) | **4 max** | 4 | 20 | Fast 429/503, job backs off ~30 min |
| Replication (70–90) | **2 max, 1 guaranteed** | 2 | 10 | Fast reject, short retry, with a **max lag** alarm |

### Strict caps vs borrowing idle capacity

**In simple terms:** Strict caps waste cores when queries are quiet at night. Borrowing uses them, but the borrowed cores must come back instantly when queries return.

| Mode | How | Pro | Con |
|---|---|---|---|
| **Strict** (non-work-conserving) | `cpu.max = 4 cores` for indexing, always | Simplest, fully predictable | Idle query cores sit unused at 3 a.m. |
| **Weighted** (work-conserving) | `cpu.weight` query:indexing = 10:1. Indexing may use idle cores, but the kernel favours queries under contention | No waste | Brief latency hit while the scheduler takes cores back. Doesn’t protect memory or IO |
| **Borrow with ceiling** | Weighted share plus a hard `cpu.max` of 8 cores for indexing | Uses idle capacity, worst case still bounded | Two knobs to tune |

**💭 Recommendation:** use **borrow with ceiling** on shared nodes. For the strongest guarantee, run indexing on **separate nodes** (layer 3).

### Code: a semaphore bulkhead with a bounded queue

**💭 Hypothetical** sketch of layer 1 (in-process):

```python
import asyncio

class Bulkhead:
    def __init__(self, slots, max_waiting):
        self.sem = asyncio.Semaphore(slots)   # max running at once
        self.waiting = 0
        self.max_waiting = max_waiting        # bounded queue, never unbounded

    async def run(self, work):
        if self.sem.locked() and self.waiting >= self.max_waiting:
            raise Rejected(retry_after_s=1800)   # fast fail, caller backs off
        self.waiting += 1
        try:
            await self.sem.acquire()          # wait for a slot
        finally:
            self.waiting -= 1
        try:
            return await work()
        finally:
            self.sem.release()

POOLS = {
    "query":       Bulkhead(slots=40, max_waiting=10),
    "indexing":    Bulkhead(slots=4,  max_waiting=20),
    "replication": Bulkhead(slots=2,  max_waiting=10),
}

async def handle(req):
    pool = POOLS[req.workload_type]           # chosen by TYPE, not by priority score
    return await pool.run(lambda: execute(req))
```

What actually happens:
1. A re-index batch arrives. It goes to the `indexing` pool because of its **type**, so a wrong priority score can't move it into the query pool.
2. If all 4 slots are busy and 20 are already waiting, it's rejected in microseconds. No CPU is spent on it.
3. Agent queries use the separate 40-slot pool. They never wait behind index batches.
4. Pair this with layer 2 (cgroups) so the 4 indexing threads also can't use more than 4 cores' worth of CPU.

### Re-running the §4.1 spike with bulkheads

**In simple terms:** The same migration hits the cluster, but now it fills only its own compartment.

| Tick | Without bulkheads (§4.1) | With bulkheads (💭) |
|---|---|---|
| t1 | Bulk re-index floods all cores. Raw errors 4% | Re-index fills its 4 slots. Extra batches get 429. Query errors stay ~0.5% |
| t2 | EMA 3.8%, shedding turns on. Some agents already saw slow or failed searches | Indexing pool rejections climb (expected). Query EMA unchanged, so **cluster-wide shedding never fires** |
| t3 | Threshold drops to 74, replication shed too | Replication keeps its guaranteed core. No replica lag spike |
| +4 min | Recovery ramp still in progress | The 50,000 articles finish at 200/s. Rejected batches retry with backoff and jitter |

**What changes:** the error signal that drives shedding now reflects **real query overload**, such as an open-enrollment surge of agent searches. Self-inflicted migration load no longer triggers it. Shedding becomes the backup, not the first line of defense.

### What still leaks through, and how to plug it

**In simple terms:** Thread pools split slots, cgroups split CPU, but some resources are shared underneath.

| Shared resource | How migration still hurts queries | Fix |
|---|---|---|
| Disk IO | Segment writes and merges saturate the SSD, so query reads stall | `io.max` / `io.weight` cgroups, merge throttling, or separate nodes |
| Page cache / memory | Indexing evicts hot index pages from memory, so queries hit disk | Heap and buffer caps for indexing, or separate nodes |
| Memory bandwidth / CPU caches | Heavy indexing pollutes caches on shared cores | CPU pinning (`cpuset`) or separate nodes |
| JVM garbage collection | Indexing allocations trigger GC pauses for the whole process | Separate processes or pods per workload |
| Same shard / segment | New segments force query-side refresh and warm-up work | Batch refreshes and control the refresh interval during migrations |

**🧠 Engineering knowledge:** this is why large search systems eventually move to **physically separate indexing and search tiers**. In-process bulkheads can't fully isolate shared hardware.

### Failure modes of the bulkhead itself

| Failure | Detection | Impact | Fix / prevention |
|---|---|---|---|
| Indexing pool too small | Indexing backlog and index lag keep growing | Stale search results for hours | Guaranteed minimum plus borrow-with-ceiling, autoscale indexers |
| Query pool too small | Query-pool rejections or queue time while CPU is idle | Self-inflicted query failures | Size from measured peak QPS × latency (Little’s law) |
| Wrong pool (misclassification) | Per-pool request mix dashboards | Bulk work in the query pool reopens the starvation path | Classify by endpoint or job type, not a caller-supplied flag |
| One org floods the indexing pool | Per-org slot usage | Other orgs’ indexing starves | Per-org sub-caps (layer 4), fair queuing |
| Retry herd after rejections | Spike in indexing arrivals at +30 min | The pool saturates again | Jitter plus a token bucket for backlog replay (§5.5) |

**Metrics to watch per pool:** slots in use, queue depth, rejections/s, CPU throttled time (`cpu.stat` `throttled_usec`), and query p99 latency. The key alarm: **query p99 rises while the query pool is not full** means something underneath is leaking.

## 6. Scaling & performance math

### 6.1 Convert 30B/month to QPS

**📄 From the source:** ~30 billion searches per month.

**🧠 Engineering knowledge (math):**
- A 30-day month has \(30 \cdot 24 \cdot 3600 \approx 2.592\) million seconds.
- Average QPS:
  \[
  \frac{30 \times 10^9}{2.592 \times 10^6} \approx 11{,}574 \text{ QPS}
  \]

**💭 Assumption / hypothetical:** Peaks are commonly 5–20× average in consumer systems. If peak is 10×, that’s ~115k QPS — consistent with needing strict overload controls.

### 6.2 Why 500% CPU is scary

**📄 From the source:** CPU surged to ~500% across the affected cluster.

**🧠 Engineering knowledge:** “500% CPU” often means “5 cores fully utilized” (depending on how you measure). At that point:
- latency curves become steep,
- context switching increases,
- queues and timeouts accelerate.

### 6.3 10× / 100× scaling considerations

- **10× traffic spikes**
  - Shed low-priority traffic earlier; keep guaranteed headroom for interactive queries.
  - Increase reliance on black-box signals + smoothing to avoid oscillation.

- **100× more background workload during migrations**
  - Schedule migrations with traffic forecasts.
  - Throttle indexing concurrency per org / per shard.
  - Build “bulkhead” isolation so migration load can’t starve query serving. See §5.6 for the pool design, sizing math, and leak points.

## 7. Design decisions & alternatives

| Approach | Pros | Cons |
|---|---|---|
| Priority-based shedding (Salesforce) | Protects what matters most; no new hardware needed | Requires careful policy tuning; risk of starving background work |
| Add capacity | Simple to reason about | Expensive; still can fail; doesn’t address pathological contention |
| Per-tenant rate limiting only | Prevents single-tenant overload | Doesn’t help when a platform event triggers correlated load |
| Queue everything | Avoid drops | Under overload, latency explodes; timeouts cascade |

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Shedding oscillation (“flapping”) | threshold changes rapidly; p95 spikes | unstable UX | add hysteresis + smoothing | EMA + enter/exit thresholds |
| Dropping the wrong traffic | high-priority gets dropped | incident | adjust scoring | verify scoring invariants (“priority 0 never dropped”) |
| Background starvation | indexing backlog grows without bound | staleness; replica lag | guaranteed minimum capacity for background | separate pools; backlog SLOs |
| Backlog replay overload | recovery triggers another overload | repeated incidents | slow ramp up | token bucket replay + progressive recovery |
| False positives in stress signal | error rate rises due to a bug, not overload | unnecessary shedding | investigate + override | multi-signal corroboration; alerts |

**📄 From related sources:** Hysteresis and gradual recovery are common best practices to avoid oscillation and unfair recovery behavior.

## 9. Critical evaluation

- **Strengths**
  - **📄:** Clear prioritization policy with a “never drop interactive queries” guarantee.
  - **📄:** Black-box monitoring (error rate) simplifies control logic and speeds reaction.
  - **🧠:** Separating “protect critical traffic” from “make everything fast” is the right SRE mindset.

- **Weaknesses / missing details (not in the post)**
  - **📄:** The post doesn’t specify exact indexing/replication mechanics, isolation strategy, or how backlog is managed.
  - **🧠:** Without strong backlog controls, deferring background work can create debt that later becomes an outage.

- **Improvements (generic)**
  - **🧠:** Publish explicit “deferred-work SLOs” (max indexing lag, max replication lag) and enforce minimum service to those classes even during overload.

## 10. Interview angle (Staff / Principal)

### How to present this design in an interview

- Define the core problem: **overload causes cascading latency + failure**.
- Present the solution as a control loop:
  - choose stress signal (error rate),
  - smooth it (EMA),
  - admission control by priority (threshold + sigmoid),
  - protect critical traffic and degrade gracefully.
- Call out “game day” insight: defensive features must be production-ready before crises.

### Follow-up questions with model answers

- **Q: Why use error rate instead of CPU as the main stress signal?**  
  **A:** Error rate captures emergent overload across queues, dependencies, and contention. CPU alone can be misleading and may lag.

- **Q: How do you prevent starvation of indexing/replication?**  
  **A:** Reserve minimal capacity (bulkheads), cap deferral duration, and rate-limit backlog replay with progressive recovery.

- **Q: What’s the hardest part to tune?**  
  **A:** Recovery. If you re-admit too fast you re-overload; too slow and you accumulate backlogs and staleness debt.

### Common mistakes

- “Drop everything” policies with no hysteresis → oscillation.
- No fairness across tenants → one noisy org causes others to starve.
- No plan for backlog replay → recovery becomes the next incident.

## 11. Key insights & reusable patterns

- Overload control is cheaper than overprovisioning for rare spikes.
- Prioritize by business impact; guarantee critical flows with reserved capacity.
- Use stable control curves (EMA + sigmoid + hysteresis) to prevent oscillation.

## 12. Common misconceptions

- “Load shedding reduces capacity.”  
  **🧠:** It increases *effective* capacity for high-value work by preventing overload collapse.

- “Dropping background work is free.”  
  **🧠:** It creates debt (index lag, replica lag) that must be repaid safely.

## 13. Revision cheat sheet

- **Mechanism:** score 0..100 → dynamic threshold drops low-priority work as stress rises.
- **Stress signal:** error rate (black-box), smoothed (EMA-like).
- **Stability:** sigmoid scaling + smoothing + hysteresis.
- **Ops:** ensure recovery doesn’t replay backlog too aggressively.

## 14. Self-test questions

Q1: Why can overload control improve user latency even though you’re “doing less work”?
<details><summary>Answer</summary>
Because under overload, queues grow and timeouts cascade. Dropping low-value work keeps the system within sustainable concurrency so high-priority requests complete quickly.
</details>

Q2: What is the main risk of deferring indexing and replication?
<details><summary>Answer</summary>
You accumulate backlog and staleness (search results lag updates; replicas fall behind), and backlog replay can trigger a second overload incident if not rate-limited.
</details>

Q3: Why does smoothing (EMA) matter in threshold-based shedding?
<details><summary>Answer</summary>
Raw signals are noisy; without smoothing and hysteresis, the system can flap between shedding and not shedding, causing instability and unfair recovery.
</details>

Q4: If “priority 0 is never dropped,” what must be true operationally?
<details><summary>Answer</summary>
Lower-priority work must not be able to consume all resources; you need reserved capacity or strict caps so priority-0 requests always have headroom.
</details>

## References

- Salesforce Engineering: [Scaling Real-Time Search to 30 Billion Queries with Sub-Second Latency and 0 Downtime](https://engineering.salesforce.com/scaling-real-time-search-to-30-billion-queries-with-sub-second-latency-and-0-downtime/)  
- See It Flow: [Load Shedding in Distributed Systems: Overload Protection](https://seeitflow.com/core-concepts/core-patterns/load-shedding)  
- Quarkus: [Load shedding reference guide](https://quarkus.io/guides/load-shedding-reference/)  
- ACM: [Partitioned, Replicated Search Services](https://dl.acm.org/doi/pdf/10.1145/2038916.2038943)  
- ICDE’12: [Earlybird: Real-Time Search at Twitter](https://cs.uwaterloo.ca/~jimmylin/publications/Busch_etal_ICDE2012.pdf)
