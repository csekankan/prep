# Scaling Ads Pacing: from Singleton to Sharded — Explained

> **Source:** [Scaling Ads Pacing: from Singleton to Sharded](https://www.reddit.com/r/RedditEng/comments/1e5mhs3/scaling_ads_pacing_from_singleton_to_sharded/) · Reddit Engineering · (post date shown as “2y ago” in fetch)
> **Related sources used:** [Apache Kafka consumer groups (KafkaConsumer Javadoc)](https://kafka.apache.org/42/javadoc/org/apache/kafka/clients/consumer/KafkaConsumer.html) · [Kubernetes StatefulSets](https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/) · [Bid Optimization by Multivariable Control in Display Advertising (arXiv:1905.10928)](https://arxiv.org/abs/1905.10928) · [Smart Pacing for Effective Online Ad Campaign Optimization (arXiv:1506.05851)](https://arxiv.org/abs/1506.05851)
> **Access notes:** Source was fully accessible via `reddit.com` WebFetch.
> **Reading time:** ~60–75 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

**Who and what.** Reddit’s Ads Experimentation Platform team owns two “plumbing” systems: (1) **Ads pacing infrastructure** (the thing that decides how fast each ad campaign is allowed to spend its budget) and (2) a **marketplace experimentation platform** (the thing that helps teams run controlled experiments on ads changes with good throughput and confidence).

**What “pacing” means here.** Pacing is a feedback loop: for each campaign, the pacing system takes **budget to spend**, **time in the campaign lifespan**, and **past spend**, then computes control signals that change the *rate* of spending in ad serving (they mention knobs like **probability thresholding** and **bid modification**). They note you’ll often see **PID controllers** in pacing literature, but PID itself isn’t the focus of the post.

**The hard requirement that forced a redesign.** They adopted a mandate that **all campaigns’ pacing signals are recalculated at least once per minute**. That translates into a hard **1-minute cap** on the end-to-end “read inputs + compute signals” time across all live campaigns. They also point out that controllers can be data-hungry (example: a time series like **per-minute clicks for the last 12 hours**), so data and compute costs rise quickly as the ads business grows.

**Old architecture (why it didn’t scale).** The original system was a **singleton Spark batch job**:
1. A single Spark **driver** performed all pacing calculations.
2. Spark **executors** fetched and aggregated inputs in batches from:
   - a **campaign management database** stored in **Cassandra**,
   - **unverified tracking events** in **Cassandra** (real-time, but bots/duplicates unfiltered),
   - **verified tracking events** in **S3** (truth, but produced by an **hourly** delayed verification pipeline).
3. The job periodically loaded all live campaigns, computed signals, and pushed them to each ad server pod via **Thrift** API calls.

**Why two tracking-event sources.** Verified spend is the “ultimate truth,” but it arrives with an **hourly delay**. To avoid pacing decisions being an hour behind, they fill the gap with the real-time (but noisy) unverified source.

**What broke.** With more campaigns and more complex controllers, the singleton architecture hit two ceilings:
- the driver pod’s **CPU and memory** grew to a point where scaling a single pod further wasn’t feasible,
- the pacing runtime exceeded the **1-minute cap** because it had to process more campaigns in one batch.

**New architecture (what they built).** They spent **one and a half years** transforming the singleton job into a sharded, partition-friendly system:
1. **Extract budgeting into a separate system.** Budgeting decides the daily budget for each campaign. Previously it lived inside the pacing job; now it’s a standalone **Budgeting System** that runs independently and asynchronously.
2. **Publish budget updates as a partitioned Kafka stream.** The budget update topic is partitioned by **`advertiser_id`** (an advertiser can own multiple campaigns). This makes budget inputs naturally partitioned for downstream pacing.
3. **Turn tracking-event sources into keyed stores.** They move from batch scans to keyed reads:
   - **Redis** for unverified tracking events,
   - **Druid** for the verified source (they link to a separate presentation for details).
4. **Refactor pacing into shards.** The pacer becomes a **Scala stateful application** deployed as a Kubernetes **StatefulSet**, where each shard only consumes a subset of the budget-update partitions and paces only its owned advertisers’ campaigns, reading spend by **campaign id**.
5. **Broadcast signals via Kafka.** Instead of calling ad server pods directly, shards publish pacing signals to a Kafka stream that ad servers consume.

**How shards map to Kafka partitions (their “range sharding”).** Instead of using Kafka’s dynamic partition assignment via a consumer group, they adopt a stable mapping:
- the pacing system runs as a StatefulSet with multiple pods,
- each pod has a stable numeric shard ID,
- the budget-update topic has a fixed **64 partitions**,
- each shard is mapped to a continuous, non-overlapping range of partitions \([0..63]\),
- because partitions are keyed by **`advertiser_id`**, no two shards consume the same advertiser’s budgets.

**Results they report.** They ran the sharded pacing system alongside the singleton job on the same set of campaigns for **4 weeks**. They report a near-linear scaling benefit at their then-current business scale: roughly **\(1/n\)** pacing runtime with \(n\) shards.

**Their migration path (how they avoided disruption).** Because multiple teams were actively changing pacing logic, they migrated gradually: first change data sources and clients into sharding-friendly solutions, then extract budgeting and introduce partitioned budget updates, then turn the Spark job into a StatefulSet shard model with range sharding.

**What’s next.** Budgeting was initially a singleton and is now facing similar scaling challenges; they plan to **partition budgeting** and to introduce **event-based budget updates** when advertisers make changes.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| **Reddit Ads Experimentation Platform team** | The team writing the post, responsible for pacing infrastructure and ads experimentation throughput/quality. |
| **Ads pacing** | The system that controls campaign spend rate over time so delivery matches budget and schedule goals. |
| **Pacing signal** | The output “control knobs” (e.g., throttle probability, bid modifier) that ad serving applies to change spend rate. |
| **Campaign** | A budgeted ads configuration that needs spend tracked and controlled through time. |
| **Advertiser** | The customer entity that owns one or more campaigns; used as the sharding key. |
| **`advertiser_id`** | The key used to partition budget updates so one shard owns all budgets for an advertiser. |
| **`campaign_id`** | The identifier used to read spend from keyed stores and to publish per-campaign pacing controls. |
| **Feedback loop** | A repeated measure→compare→adjust loop (desired spend vs actual spend) that drives pacing decisions. |
| **Probability thresholding** | A pacing tactic: only allow serving/bidding with some probability to slow down spend. |
| **Bid modification** | A pacing tactic: multiply bids up/down to change auction win-rate and spend. |
| **PID controller** | A classic control algorithm often used for pacing; mentioned as background (not detailed in the post). |
| **SLO** | Service-level objective; here, recompute all campaigns’ signals at least once per minute. |
| **1-minute cap** | The hard time budget for the full “read inputs + compute signals” loop across all live campaigns. |
| **Spark** | Batch compute engine used in the old singleton architecture. |
| **Spark driver** | The central Spark process that, in the old design, performed pacing computations for all campaigns. |
| **Spark executors** | Spark worker processes that, in the old design, fetched and aggregated data in batches. |
| **Batch processing** | Periodic “load everything and compute” style that becomes hard to keep under a fixed per-minute deadline at scale. |
| **Campaign management database** | The datastore holding campaign configuration (Cassandra in the old design; PostgreSQL behind Thrift in the new). |
| **Cassandra** | Database used in the old design for campaign data and unverified tracking events. |
| **Tracking events** | Logs of ad delivery/spend used to compute how much has been spent so far. |
| **Unverified tracking events** | Real-time events before bot/duplication filtering; fast but noisy. |
| **Verified tracking events** | Events after verification; treated as truth but delayed. |
| **Hourly verification pipeline** | The process that produces verified events with about an hour of lag. |
| **S3** | Object storage used as the old home of verified tracking events. |
| **Thrift** | RPC framework used to push/pull data between services (old: pacer→ad servers; new: campaign DB behind Thrift). |
| **Budgeting System** | New standalone system that computes daily budgets and publishes budget update events. |
| **Kafka** | Streaming log used both for budget updates (inputs) and pacing signals (outputs). |
| **Kafka topic** | A named stream in Kafka; both budget updates and pacing signals are topics in this design. |
| **Kafka partitions** | Topic subdivisions that enable parallelism; budget updates use 64 partitions in the post’s design. |
| **Consumer group** | Kafka’s standard dynamic partition assignment mechanism; explicitly avoided here for stable shard↔partition mapping. |
| **Range sharding** | Stable mapping of shard IDs to continuous partition ranges, rather than letting Kafka rebalance dynamically. |
| **Redis** | Key-value store used for low-latency unverified spend reads (and for checkpoints in the new architecture). |
| **Druid** | Analytics datastore used for querying verified spend in the new architecture. |
| **Keyed store** | A datastore designed for fast lookups by key (e.g., spend by campaign id) rather than batch scans. |
| **Scala** | The language used for the refactored sharded pacing application. |
| **Kubernetes (K8s)** | The cluster runtime where the new sharded pacer runs. |
| **StatefulSet** | A Kubernetes controller giving pods stable identities, enabling stable shard numbering. |
| **Shard** | One pacer instance responsible for a subset of Kafka partitions/advertisers/campaigns. |
| **Checkpointing** | Persisted progress/state so shards can resume correctly after restarts. |
| **Broadcast via Kafka** | Publishing pacing signals to a stream that ad servers consume, instead of directly calling each pod. |

## TL;DR (5 bullets max)

- **📄 Problem:** A singleton Spark batch job recalculated pacing signals for all live campaigns; growth pushed it past a hard 1‑minute end-to-end cap and a single pod’s CPU/memory limits.
- **📄 Re-architecture:** Convert inputs to **partitioned streams / keyed stores** and run many pacing shards as a **Kubernetes StatefulSet**, each owning a stable subset of Kafka partitions via **range sharding**.
- **📄 Data model:** Budget updates become a Kafka stream partitioned by `advertiser_id`; spend comes from **Redis** (fast, unverified) + **Druid** (verified, slower) keyed by campaign.
- **🧠 Control loop:** Pacing is a feedback controller that compares *desired spend so far* vs *actual spend so far* and emits a control signal (e.g., throttle probability / bid modifier). PID-style controllers are common in ads pacing literature.
- **📄 Result:** Linear scalability: with \(n\) shards, pacing runtime trends toward \(1/n\), while keeping “recalculate at least once per minute” as the SLO.

## 1. Prerequisites — concepts you need first

- **Pacing** (📄): Spreading spend across time so budgets don’t exhaust too early and delivery is balanced.
- **Feedback control loop** (🧠): Repeatedly measure output, compare to a reference (desired), and adjust inputs to reduce error.
- **Kafka partitions + consumer groups** (🧠): Kafka divides a topic into partitions; within a consumer group, each partition is assigned to exactly one consumer at a time (for parallelism + fault tolerance) ([KafkaConsumer Javadoc](https://kafka.apache.org/42/javadoc/org/apache/kafka/clients/consumer/KafkaConsumer.html)).
- **Keyed data store** (📄/🧠): A store where you can read spend by campaign id quickly (Redis, Druid in this design).
- **Kubernetes StatefulSet** (📄/🧠): Pods have stable identities like `pacer-0`, `pacer-1` across restarts, useful when you want “sticky ownership” ([StatefulSets docs](https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/)).

## 2. The problem

### Context and requirements (functional + non-functional)

- **📄** For each campaign, the pacing system takes: budget-to-spend, time left, and past spendings; then computes signals that control spending rate (e.g., probability thresholds, bid modifications).
- **📄** SLO constraint: recompute **all campaigns’ signals at least once per minute** → read + compute across all live campaigns must finish under 1 minute.
- **📄** Inputs include both “ultimate truth” (verified) and “fast loop” (unverified) spend data:
  - verified spend is delayed by an hourly verification pipeline,
  - unverified spend is real-time but noisy (bots/duplication unfiltered).

### Previous architecture and why it broke

**📄 Old design:** A singleton Spark batch job.

- Driver pod computes pacing for all live campaigns.
- Executors fetch/aggregate data in batches from:
  - Campaign management DB (Cassandra table),
  - Unverified tracking events (Cassandra table),
  - Verified tracking events (S3 bucket).
- Driver calls each ad server pod via Thrift with updated signals.

**📄 Bottlenecks:**

- Driver CPU/memory approached a limit where “scale up the pod” stopped working.
- Batch runtime exceeded the 1-minute cap because it processed all campaigns at once.

### Why the new solution is necessary

- **📄** Campaign count and controller complexity grew.
- **📄** The singleton’s “global batch” nature makes it hard to achieve stable <1‑minute runtime as scale increases.

## 3. The solution at a glance

### High-level diagram

```mermaid
flowchart LR
  BS["Budgeting system"] -->|"Kafka: budget updates (partitioned by advertiser_id)"| KBU["Kafka topic: budget_updates"]

  subgraph PACER["Pacing system (StatefulSet shards)"]
    P0["Pacer shard-0"]:::pacer
    P1["Pacer shard-1"]:::pacer
    PN["Pacer shard-(n-1)"]:::pacer
  end

  KBU --> P0
  KBU --> P1
  KBU --> PN

  P0 -->|read spend by campaign_id| RDS["Redis (unverified spend)"]
  P0 -->|read spend by campaign_id| DR["Druid (verified spend)"]
  P0 -->|"Kafka: pacing signals"| KPS["Kafka topic: pacing_signals"]

  KPS --> AS["Ad server pods"]

  classDef pacer fill:#eef,stroke:#88a,stroke-width:1px;
```

### One-paragraph explanation

- **📄** Reddit extracted “budgeting” into its own system that publishes budget updates to a Kafka topic partitioned by `advertiser_id`. The pacing job was refactored from a singleton Spark driver into a sharded Scala StatefulSet where each shard consumes a stable range of Kafka partitions (“range sharding”), reads spend keyed by campaign from Redis (fast/unverified) and Druid (verified), computes per-campaign pacing signals, and broadcasts those signals via Kafka for ad servers to consume.

## 4. How it works — step by step

### Running example

💭 **Hypothetical running example (for intuition):**

- Advertiser `A=42` has 3 campaigns: `c1`, `c2`, `c3`.
- Daily budgets: \(B_{c1}=100\), \(B_{c2}=50\), \(B_{c3}=200\) (currency units).
- The system emits pacing signals once per minute.

### Step-by-step flow (new design)

1. **📄 Budgeting publishes updates**
   - Budgeting System computes the daily budget per campaign and publishes an update event to Kafka, partitioned by `advertiser_id`.
2. **📄 A pacing shard owns the advertiser**
   - Because Kafka partitions are keyed by `advertiser_id`, all updates for advertiser 42 go to one partition → consumed by exactly one shard (by construction).
3. **📄 Shard loads/maintains campaign state**
   - On each tick (or on update), shard identifies campaigns it owns and reads spend:
     - fast-loop spend from Redis (unverified),
     - verified spend from Druid (hourly-delayed but “truth”).
4. **🧠 Shard computes control signals**
   - Compute error between desired spend-so-far and measured spend-so-far; output a control signal such as:
     - throttle probability (serve with probability \(p\)),
     - bid multiplier (multiply bid by \(m\)).
5. **📄 Shard broadcasts signals**
   - Publish updated signals to a Kafka topic; ad servers consume and apply them locally.

### Sequence diagram

```mermaid
sequenceDiagram
  participant BS as Budgeting system
  participant KBU as Kafka: budget_updates
  participant PS as Pacer shard (StatefulSet pod)
  participant R as Redis (unverified)
  participant D as Druid (verified)
  participant KPS as Kafka: pacing_signals
  participant AD as Ad server

  BS->>KBU: Publish budget update (key = advertiser_id)
  KBU->>PS: Consume partition range (stable mapping)
  PS->>R: Get unverified spend (campaign_id)
  PS->>D: Get verified spend (campaign_id)
  PS->>KPS: Publish pacing signals (campaign_id -> controls)
  KPS->>AD: Ad server consumes controls
```

## 5. Deep dive — internals

## 5.1 The “old → new” component-by-component migration

The post includes a concise mapping of which systems were replaced vs introduced. Rewriting it here as an explicit checklist:

| Component | Old architecture | New architecture |
| --- | --- | --- |
| **Campaign Management DB** | 📄 Cassandra table | 📄 PostgreSQL DB + Thrift API |
| **Budgeting system** | 📄 N/A | 📄 Separate budgeting system + Kafka budget updates (partitioned by advertiser_id) |
| **Pacing service** | 📄 Spark batch job | 📄 Sharded Scala app deployed as a Kubernetes StatefulSet |
| **Unverified spend data store** | 📄 Cassandra table | 📄 Redis |
| **Verified spend data store** | 📄 S3 bucket | 📄 Druid |
| **Pacing output** | 📄 Thrift API call from driver to each ad server pod | 📄 Broadcast via Kafka topic |
| **Checkpointing store** | 📄 S3 bucket | 📄 Redis |

🧠 Why this mapping matters: they didn’t “just shard the job.” They changed the *shape* of the system—moving from batch scans and per-adserver RPC fanout to partitioned streams + keyed stores + pub/sub distribution.

## 5.2 Pacing as a feedback controller (the math)

### 5.1.1 What “pacing” is mathematically

🧠 Define a campaign \(c\) over a day:

- Total budget \(B_c\)
- Day length \(T\) (e.g., 24h)
- Current time \(t\) since day start
- Measured cumulative spend \(S_c(t)\)

We also choose a **reference spend curve** \(R_c(t)\) (“how much we *should* have spent by now”). The simplest reference is linear:

\[
R_c(t) = B_c \cdot \frac{t}{T}
\]

Then define error:

\[
e_c(t) = R_c(t) - S_c(t)
\]

If \(e>0\), we are underspending; if \(e<0\), overspending.

### 5.1.2 Discrete-time control loop (1-minute ticks)

🧠 The post’s SLO “recalculate at least once per minute” suggests a discrete controller with step \(\Delta = 60\) seconds. Let \(k\) index minutes:

- \(S_c[k]\) = cumulative spend by minute \(k\)
- \(R_c[k] = B_c \cdot \frac{k\Delta}{T}\)
- \(e_c[k] = R_c[k]-S_c[k]\)

The controller outputs a control \(u_c[k]\) that affects the *next minute’s* expected spend rate (through throttling/bidding).

### 5.1.3 PID-style pacing (industry-common)

📄 The Reddit post mentions PID as common in pacing literature; it doesn’t implement PID details, but it’s a useful mental model.

🧠 A PID controller computes:

\[
u[k] = K_p e[k] + K_i \sum_{i=0}^{k} e[i]\Delta + K_d \frac{e[k]-e[k-1]}{\Delta}
\]

- \(K_p\) reacts to current error.
- \(K_i\) removes steady-state bias (persistent underspend).
- \(K_d\) damps rapid changes.

📄/🧠 For advertising control contexts, see [Yang et al., 2019](https://arxiv.org/abs/1905.10928) and [Zhang et al., 2015](https://arxiv.org/abs/1506.05851) for examples of feedback control applied to bidding/pacing problems.

### 5.1.4 Example: simple proportional throttle

💭 Suppose we map error to a throttle probability \(p \in [0,1]\) using a proportional rule:

\[
p[k] = \mathrm{clip}\Big(p_0 + \alpha \cdot \frac{e[k]}{B}\Big,\, 0,\, 1\Big)
\]

If we are behind schedule (\(e>0\)), increase \(p\) so we bid/serve more; if ahead, decrease \(p\).

This is not “the” Reddit controller—just an illustrative math form.

## 5.2 Why sharding works: partition the *state* and the *input*

**📄** Reddit partitioned the **budget updates input** first:

- budget updates stream on Kafka, partitioned on `advertiser_id`,
- ensures campaigns under an advertiser are handled by exactly one shard (no overlap).

**📄** They also turned tracking event sources into keyed stores:

- Redis (unverified),
- Druid (verified).

🧠 This matters because pacing is stateful: each shard needs local state like last signals, checkpoints, and per-campaign counters. Sharding only “compute” but not “state ownership” leads to duplication and consistency bugs.

## 5.3 Range sharding and stable mapping to Kafka partitions

**📄 From the source:** Instead of letting Kafka dynamically assign partitions via a consumer group, Reddit uses a stable mapping:

- pacing runs as a **StatefulSet**,
- each pod has a numeric shard id,
- topic partition count fixed at 64,
- each shard consumes a continuous range of partitions.

🧠 Why this is valuable:

- **Less churn:** Dynamic rebalances can cause pauses and state movement.
- **Locality:** You can keep per-partition/per-advertiser state close to the shard that owns it.
- **Predictability:** Capacity planning and incident response are easier when ownership is stable.

📄/🧠 Background mechanics:

- In Kafka consumer groups, each partition is assigned to exactly one consumer, and failures trigger rebalancing ([KafkaConsumer Javadoc](https://kafka.apache.org/42/javadoc/org/apache/kafka/clients/consumer/KafkaConsumer.html)).
- A StatefulSet gives pods stable ordinal identities ([StatefulSets docs](https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/)), which fits “range sharding” that maps ordinals → partition ranges.

## 5.4 Consistency of budget/spend counters (what can go wrong)

The post’s design choices imply several consistency goals. The post doesn’t spell out all invariants, so below I separate facts from engineering interpretation.

### 5.4.1 What the source explicitly guarantees

- **📄** Budget updates are partitioned by `advertiser_id` so no two shards consume the same advertiser’s budgets.
- **📄** Verified spend is “truth” but delayed; unverified spend fills the gap.

### 5.4.2 What “consistent pacing” usually requires (engineering knowledge)

🧠 Typical invariants you want:

- **Single-writer for pacing state per campaign:** One shard should decide the signal for a campaign at a time (to avoid flapping).
- **No double counting spend:** If spend events are counted twice, pacing will over-throttle.
- **Monotonic checkpoints:** If a shard restarts, it shouldn’t “rewind” and publish old signals indefinitely.

### 5.4.3 Where inconsistencies can appear

- **🧠 Redis vs Druid mismatch:** Real-time unverified data can overshoot (bots/dupes) while verified lags; if the controller trusts Redis too much, it may underdeliver; if it trusts Druid too much, it may overspend before verification catches up.
- **🧠 Shard crash + ownership change:** If ownership is not stable, a new shard may recompute with incomplete local state (e.g., last-minute spend).
- **🧠 Signal fanout delay:** Broadcasting via Kafka decouples pacer from ad servers; ad servers may apply signals with delay or out of order if not keyed/versioned.

🧠 Common mitigation patterns (not stated in the post; use as a checklist):

- version signals with `(campaign_id, version_ts)`,
- make signal application idempotent (newer wins),
- checkpoint “last processed minute” per campaign/partition,
- bound trust in unverified spend with smoothing or caps.

## 6. Scaling & performance math

### 6.1 The 1-minute cap translated into capacity math

Let:

- \(C\) = number of live campaigns,
- \(\tau\) = average time to read inputs + compute a campaign’s signals,
- \(n\) = number of shards.

If perfectly balanced, each shard handles \(C/n\) campaigns, so per-tick runtime is roughly:

\[
T_{\text{tick}} \approx \frac{C}{n} \cdot \tau
\]

To meet the SLO:

\[
\frac{C}{n}\tau \le 60s
\Rightarrow n \ge \frac{C\tau}{60s}
\]

This is the simplest “why sharding gives linear headroom” argument.

### 6.2 Source-reported scalability result

- **📄** Reddit ran the sharded system alongside the singleton for 4 weeks and observed linear scalability: “\(1/n\) pacing runtime with \(n\) shards.”

### 6.3 Key bottlenecks at 10× / 100× (engineering knowledge)

🧠 As \(C\) grows, the bottleneck often shifts to:

- keyed-store read throughput (Redis/Druid),
- network fanout to data stores,
- GC/heap pressure from per-campaign feature building,
- Kafka throughput for signals and budget updates,
- “hot advertisers” (skew) that put many campaigns under one key → one partition → one shard.

## 7. Design decisions & alternatives

| Decision | Why Reddit’s approach is compelling | Alternatives | Tradeoffs |
| --- | --- | --- | --- |
| **Extract budgeting into its own system** (📄) | Decouples low-frequency budget logic from high-frequency pacing loop | Keep budgeting inside pacer | Tighter coupling, harder to shard independently |
| **Partition by advertiser_id** (📄) | Ensures all campaigns for advertiser land on one shard; avoids multi-writer pacing | Partition by campaign_id | Harder to coordinate advertiser-level constraints |
| **Stable range sharding** (📄) | Predictable ownership; less rebalance churn | Kafka consumer group dynamic assignment | Rebalances can pause processing; state movement complexity |
| **Broadcast signals via Kafka** (📄) | Decouples pacer from ad servers; scalable distribution | Direct RPC to each ad server | High fanout, operational fragility |

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
| --- | --- | --- | --- | --- |
| **Shard falls behind 1-minute loop** | Lag metrics per partition + end-to-end tick time | Stale pacing signals → overspend/underdeliver | Add shards; reduce per-campaign cost | Capacity model + autoscaling on lag |
| **Redis outage / slowdowns** | Redis latency/timeout alerts | Missing fast-loop spend → controller “blind” | Fall back to verified source; degrade to conservative pacing | Multi-AZ Redis; circuit breakers |
| **Druid lag / query failures** | Druid query error/latency | Verified truth missing → drift | Use last good value; widen reconciliation | Backfill pipeline health SLOs |
| **Kafka partition issues** | Consumer errors; under-replicated partitions | Budget updates/signals delayed | Failover; pause serving changes | Replication + monitoring |
| **Advertiser hot partition** | Skew dashboards | One shard overloaded | Repartitioning or key-splitting | Design keys for skew; isolate whales |

## 9. Critical evaluation

- **Strength (📄):** Clear decomposition: partition the input stream and make the compute stateful per shard.
- **Strength (🧠):** Using Kafka for signals decouples producer/consumer scaling and reduces fanout.
- **Risk (🧠):** Partitioning on `advertiser_id` can create hot partitions if some advertisers have vastly more campaigns/traffic; range sharding helps operationally but doesn’t solve key skew.
- **Open question (🧠):** How they reconcile unverified/verified spend without oscillation is a major control detail not covered; this is often the hardest part.

## 10. Interview angle (Staff / Principal)

### How to present this design in an interview

- Start with the hard SLO: “recalculate signals for all campaigns once per minute.”
- Show why singleton batch fails (driver resource ceiling + batch runtime grows with campaign count).
- Explain the new design as **stateful stream processing**:
  - partition budget updates,
  - stable ownership via StatefulSet ordinals,
  - keyed reads from low-latency and truth stores,
  - broadcast outputs.
- Close with validation strategy: 4-week side-by-side run and linear runtime scaling.

### Follow-up questions with model answers

1. **Why not just use a Kafka consumer group for partition assignment?**  
   🧠 You can, but frequent rebalances can pause consumption and complicate state management. Stable mapping plus StatefulSet identities reduces churn and keeps state local/predictable.

2. **How do you prevent overspending given unverified spend is noisy?**  
   🧠 Blend sources: use verified as baseline, add unverified deltas with smoothing/caps, and reconcile when verification arrives. Add guardrails: max spend per minute and emergency kill switches.

3. **What’s the biggest scaling risk at 10×?**  
   🧠 Skew + store bottlenecks: a few hot advertisers or expensive Druid reads can dominate; you need skew-aware partitioning, caching, and possibly multi-level aggregation.

## 11. Key insights & reusable patterns

- **Shard on the natural “ownership key.”** 📄 Here that’s `advertiser_id` so budgets for an advertiser don’t split across shards.
- **Convert batch to incremental.** Move from batch fetch/aggregate to keyed reads per campaign.
- **Stable identity helps stateful systems.** StatefulSet ordinals pair well with explicit partition-range ownership.

## 12. Common misconceptions

- **“Sharding solves everything.”** It solves compute parallelism, but not key skew or downstream store bottlenecks.
- **“Verified data is always enough.”** 📄 Verified spend is delayed; fast-loop pacing needs a real-time estimate too.

## 13. Revision cheat sheet

- **Old:** Singleton Spark batch: Cassandra/S3 inputs → compute all → RPC to ad servers.
- **New:** Budget Kafka stream (keyed by advertiser) + Redis/Druid keyed spend + StatefulSet shards + Kafka broadcast signals.
- **Math mental model:** reference spend curve \(R(t)\), measured spend \(S(t)\), error \(e(t)\), controller outputs signal \(u(t)\).

## 14. Self-test questions

1. Why does partitioning budget updates by `advertiser_id` help correctness?  
<details><summary>Answer</summary>It ensures only one shard owns an advertiser’s budgets/campaign pacing decisions at a time, preventing multi-writer signal conflicts.</details>

2. What does “1-minute cap” mean operationally?  
<details><summary>Answer</summary>All campaigns’ signals must be recomputed within 60 seconds, so per-tick runtime is the critical SLO; lag directly becomes stale controls and spend drift.</details>

3. Why do you need both Redis and Druid spend sources?  
<details><summary>Answer</summary>Redis provides low-latency real-time spend (but noisy/unverified) while Druid provides delayed verified truth; combining them gives both responsiveness and correctness.</details>

## References

- 📄 Reddit Engineering: [Scaling Ads Pacing: from Singleton to Sharded](https://www.reddit.com/r/RedditEng/comments/1e5mhs3/scaling_ads_pacing_from_singleton_to_sharded/)
- 📄/🧠 Apache Kafka: [KafkaConsumer Javadoc](https://kafka.apache.org/42/javadoc/org/apache/kafka/clients/consumer/KafkaConsumer.html)
- 📄/🧠 Kubernetes: [StatefulSets](https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/)
- 📄/🧠 Yang et al. (2019): [Bid Optimization by Multivariable Control in Display Advertising](https://arxiv.org/abs/1905.10928)
- 📄/🧠 Zhang et al. (2015): [Smart Pacing for Effective Online Ad Campaign Optimization](https://arxiv.org/abs/1506.05851)

