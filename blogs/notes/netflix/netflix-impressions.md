# Introducing Impressions at Netflix — Explained

> **Concept:** 04-streaming-cdc-and-queues
> **Source:** [Introducing Impressions at Netflix — Part 1: Creating the Source of Truth for Impressions](https://netflixtechblog.com/introducing-impressions-at-netflix-e2b67c88c9fb) · Netflix TechBlog · Feb 15, 2025
> **Related sources used:** [Netflix's Scalable Page Construction with Real-Time Impression History (P99Conf slides)](https://www.slideshare.net/slideshow/netflix-s-scalable-page-construction-with-real-time-impression-history-by-saurabh-jaluka-tulika-bhatt/283815090) · Saurabh Jaluka & Tulika Bhatt · 2025 (slides)
> **Access notes:** This post explicitly promises additional parts (“Stay tuned for the next part”), but I could not find any published “Part 2+” on Netflix TechBlog as of 2026-11-29. Where the note discusses the Impression History Service, it is based on the related P99Conf slides (clearly labeled).
> **Reading time:** ~55 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

### 📰 Part 1 (blog): Creating the Source of Truth for Impressions

📄 From the source: Netflix calls the images you see while browsing (movie/series box art, banners, etc.) **“impressions”** (an exposure of an image asset to a member profile). Netflix treats each impression as a critical data point for personalization and analytics.

📄 From the source: The problem is not just capturing impressions, but **turning client-side events into a reliable “impression history”** (what each profile has already been shown), and doing it at Netflix scale with a detailed, queryable history.

📄 From the source: The post motivates “impression history” with four concrete use cases:

- 📄 From the source: **Enhanced personalization**: knowing what a user already saw (but didn’t click/play) helps avoid repeating stale content and helps surface fresh candidates.
- 📄 From the source: **Frequency capping**: limiting repeated exposure to the same content to reduce frustration/disengagement.
- 📄 From the source: **Highlighting new releases**: measuring early exposure and adjusting placements/merchandising strategies.
- 📄 From the source: **Analytical insights**: answering analytics questions like “how well is a specific homepage row working” or “how effective is a merchandising strategy”.

📄 From the source: Netflix’s “first pivotal step” is creating a **Source-of-Truth (SOT) dataset** for impressions, because many downstream workflows and product use cases will depend on it.

📄 From the source: The pipeline begins on the client: member interactions with the UI generate a **large stream of raw events**. Clients send these raw events to Netflix servers, where they enter a **centralized event processing queue** so Netflix can consistently capture raw events globally.

📄 From the source: A **custom event extractor** processes the raw-event stream to identify and extract only impression events. Extracted impression events are routed down two paths:

- 📄 From the source: **Apache Kafka** for low-latency streaming / “immediate processing needs”.
- 📄 From the source: **Apache Iceberg** tables for long-term retention and historical analysis (a large-scale, immutable dataset representation with snapshot/metadata management).

📄 From the source: Next, a **stateless Apache Flink job** processes queued raw impression events:

- 📄 From the source: **Filter** invalid entries.
- 📄 From the source: **Enrich** valid entries with metadata like title details, and where the impression was shown (page + row location).
- 📄 From the source: Emit the refined output as an **Avro schema**, which Netflix positions as the definitive SOT for impressions.
- 📄 From the source: Make the enriched stream available both in real time (Kafka) and historically (Iceberg).

📄 From the source: Netflix emphasizes “high quality impressions”. They gather **column-level metrics** (data quality checks such as identifier validation and “essential columns properly filled”). These metrics feed:

- 📄 From the source: A **quality dashboard**.
- 📄 From the source: A **tiered threshold-based alerting system** to notify them of regressions.
- 📄 From the source: Additional “agreement checks” across columns and “in-place corrections wherever possible” while enriching.

📄 From the source: The scale and configuration numbers the post gives are specific:

- 📄 From the source: **1 to 1.5 million impression events globally per second**, each event about **1.2 KB**.
- 📄 From the source: They use **Apache Flink** for low-latency processing and because it supports both stream processing and batch/backfill (to keep real-time and historical data consistent).
- 📄 From the source: Flink configuration (per region): **8 task managers**, each with **8 CPU cores** and **32 GB memory**, and **parallelism 48**.
- 📄 From the source: The Flink job uses a sink with a **data mesh connector** that produces two outputs: **Kafka and Iceberg**.
- 📄 From the source: They deploy with the **“island model”**: each region has its own deployment including dependencies; one region degrading should not take down others, and traffic can shift between regions.

📄 From the source: The “future work” section flags what’s still hard:

- 📄 From the source: **Unschematized raw events** in the centralized queue provide flexibility, but make it hard to tell whether missing data is intentional or a logging bug. They are investigating schema management that preserves flexibility while adding clarity.
- 📄 From the source: **Performance tuning is manual** today; they want to integrate **autoscalers** to dynamically adjust resources based on workload.
- 📄 From the source: **Data quality alerts** are driven by many business rules, producing false positives and requiring manual judgment. They also call out inadequate data lineage for tracking regressions. They are investing in a more comprehensive data quality platform (anomaly detection, lineage/governance, producer notifications).

📄 From the source: The post concludes that creating a reliable impression SOT is complex but essential for personalization and discovery. It teases the next part: using the SOT dataset to build a microservice that provides impression histories.

### 📰 Follow-on work (not published as “Part 2”): Impression History Service (from related slides)

📄 From the related slides: Netflix’s page construction is **dynamic, assembled on-demand** across many device types and pages. They enforce a **3-second hard timeout** for page loads and use resilience/fallbacks (serve cached content if personalization is slow). They also use “fragmented construction” and claim **2.1-second P99 latency** for page construction (slides).

📄 From the related slides: The slides position **Impression History** as one of the real-time data providers for personalization (the “slowest data source” can bottleneck the whole page build).

📄 From the related slides: The **Impression History Service** is a gRPC microservice that evolved over iterations:

- 📄 From the related slides: (1) A library.
- 📄 From the related slides: (2) A gRPC service backed by a database.
- 📄 From the related slides: (3) Added gRPC request/response caching.
- 📄 From the related slides: (4) “Needed another longer term fix ??“ (future iteration).

📄 From the related slides: They give scale/latency numbers for this service:

- 📄 From the related slides: **Read path**: **200K+ RPS** at peak, **P99 ~ 120 ms**.
- 📄 From the related slides: **Write path**: **1.5K RPS globally**, **end-to-end P90 latency ~ 10 s**, and another **P90 latency ~ 300 ms** number (slides list both; context is not fully clear).

📄 From the related slides: Their cache design goals include reducing read cost, supporting silent migration, configurability, improving latency without caching too much data, and reducing Cassandra load (Cassandra is explicitly named in the slides).

📄 From the related slides: The caching approach described is a **raw impression cache** storing **time- and size-bounded data** with **1-day lag time**. Rollout used a small test **EVCache** cluster and “shadow testing” with 1% of profiles then gradual dial-up.

📄 From the related slides: Reported improvements from caching:

- 📄 From the related slides: **P90 latency dropped by more than 50%**.
- 📄 From the related slides: **P50 latency improved to ~10 ms**.
- 📄 From the related slides: **50% reduction in Cassandra read throughput**.
- 📄 From the related slides: **50% decrease in Cassandra CPU utilization**.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Impression | An exposure of an image asset (box art/banner) to a Netflix member profile while browsing. |
| Impression history | Per-profile record of what content/asset placements were shown, used for personalization, frequency capping, and analytics. |
| Personalization engine | Systems/models choosing what to show to each profile; depends on fast, fresh behavioral data inputs. |
| Frequency capping | Policy limiting repeated exposure to the same item to reduce fatigue and improve perceived variety. |
| Merchandising | Deciding what to promote and where, often via experiments, to drive engagement. |
| Source of truth (SOT) | A canonical, trusted dataset and schema other systems treat as authoritative. |
| Raw events | Client-generated telemetry events before filtering/enrichment; may be noisy or missing fields. |
| Centralized event processing queue | A shared ingestion buffer/queue receiving raw events from global clients before downstream processing. |
| Event extractor | A job that parses raw events and selects/derives impression-specific events. |
| Stream processing | Continuous processing of events as they arrive, typically with low latency and backpressure handling. |
| Apache Kafka | Distributed log used here for low-latency fanout of impression events to real-time consumers. |
| Kafka topic | A named append-only stream in Kafka; producers write events and consumers read them. |
| Partition (Kafka) | A shard of a topic that provides ordering within the shard and enables parallel consumption. |
| Consumer lag | How far behind consumers are from the head of the Kafka log; signals backpressure or outages. |
| Apache Flink | Stream processing engine used here to filter/enrich events with low latency and to support backfills. |
| Stateless Flink job | Processing without durable keyed state (e.g., simple validation/enrichment), simplifying scaling and recovery. |
| Task manager (Flink) | Flink worker process hosting task slots/threads that run parallel subtasks. |
| Parallelism (Flink) | Number of parallel subtasks running for an operator/job; increases throughput by splitting work. |
| Backfill | Reprocessing historical data to correct errors or populate new derived fields consistently with real-time. |
| Enrichment | Joining/adding metadata (like title, page, row position) to raw impression events. |
| Metadata | Additional context fields that make an event more useful for downstream systems and queries. |
| Avro | Binary schema format used to define and serialize the SOT impression record with evolution rules. |
| Schema evolution | Controlled changes to event fields over time so producers/consumers can roll forward safely. |
| Unschematized events | Ingestion where events may not conform to a strict schema at first, trading flexibility for ambiguity. |
| Data mesh connector | Netflix’s platform connector that writes the enriched stream to both Kafka (realtime) and Iceberg (history). |
| Apache Iceberg | Table format for data lakes that supports large-scale analytics with snapshots/metadata and schema evolution. |
| Iceberg table | Logical table storing impression records for long-term retention and historical queries. |
| Long-term retention | Keeping data over long windows for analysis, training, debugging, or audits. |
| Column-level metrics | Per-field quality checks (null rates, mismatches, invalid IDs) used to detect regressions quickly. |
| Quality dashboard | Visualization for monitoring data quality metrics and mismatch counts over time. |
| Threshold-based alerting | Alert rules that page humans when metrics cross defined levels; prone to false positives if rules are crude. |
| Data lineage | Metadata showing where data came from and how it transformed, used to debug regressions and governance. |
| Data governance | Policies and tooling around ownership, access, retention, and correctness of datasets. |
| Island model (deployment) | Per-region isolated deployments so one region’s degradation doesn’t break others; enables traffic shifting. |
| Autoscaler | System that adjusts compute resources automatically based on load signals (e.g., lag, CPU). |
| Backpressure | When downstream sinks/consumers slow down, forcing upstream processing to throttle to avoid overload. |
| Page construction | Server-driven assembly of a Netflix page response by calling multiple microservices. |
| P99 latency | 99th percentile response time; a “tail latency” metric reflecting worst-case user experience. |
| Hard timeout | A strict deadline (e.g., 3 seconds) after which the system returns a fallback instead of waiting. |
| Fragmented construction | Building/serving a page in pieces so initial content loads fast and later parts load on demand. |
| Impression History Service | A gRPC microservice (from slides) serving per-profile impression history to page construction/personalization. |
| gRPC | RPC framework used for microservice APIs; supports efficient binary transport and deadlines. |
| Cache | Fast storage layer used to reduce latency and backend reads for repeated queries. |
| Request/response caching | Caching full API responses keyed by request parameters to reduce repeated backend computation/reads. |
| EVCache | Netflix caching system (memcached-based) used in the slides for impression history caching experiments. |
| Cassandra | Distributed NoSQL database named in the slides as a backend impacted by read load; caching reduced its CPU/throughput. |
| Read amplification | When a single user request causes many underlying reads due to data layout or query patterns. |
| Deduplication key | Identifier used to treat multiple raw observations as the “same” impression for a given policy (slides mention it). |

## TL;DR (5 bullets max)

- **Netflix defines “impressions” as UI image exposures and needs impression history to drive personalization, frequency capping, merchandising experiments, and analytics.**
- **Part 1 builds a canonical “impression Source-of-Truth” stream/table by extracting impression events, enriching them in Flink, and writing to Kafka (realtime) + Iceberg (history).**
- **They operate at ~1–1.5M events/sec globally (~1.2KB each) and deploy Flink per region (8 task managers, 8 cores/32GB each, parallelism 48) using an “island model”.**
- **They treat data quality as first-class via column-level metrics, dashboards, and tiered alerting, and call out future work on schema management, autoscaling, and smarter quality alerts/lineage.**
- **A follow-on Impression History gRPC service (from related slides) serves 200K+ RPS reads and uses caching (EVCache) to cut latency and Cassandra load by ~50%.**

## 1. Prerequisites — concepts you need first

### Kafka as a distributed commit log (topics, partitions, consumer groups)

**What it is:** 🧠 Engineering knowledge: Kafka is an append-only log split into **partitions**. Producers append records, and consumers read them in order per partition.

**Why it matters here:** 📄 From the source: Netflix uses Kafka for low-latency streaming of impressions. If you don’t understand partitions and lag, you can’t reason about throughput, ordering, or backpressure.

**How it works (tiny example):** 🧠 Engineering knowledge: Suppose topic `impressions_sot` has 6 partitions. If you key by `profileId`, all impressions for a profile go to one partition (ordering preserved for that profile), and you can run 6 consumer tasks in parallel:

- `profileId=P123` → partition 2 → events stay ordered for that profile
- `profileId=P999` → partition 5 → processed independently

If the producer writes 600k events/s and consumers can read 550k events/s, **lag grows by 50k events/s** until you scale consumers or fix a bottleneck.

### Stream processing and backpressure (why Flink)

**What it is:** 🧠 Engineering knowledge: Stream processors consume events continuously and apply transformations (filter/map/join), handling variable load by applying **backpressure** when downstream is slower.

**Why it matters here:** 📄 From the source: Netflix filters/enriches impressions in a Flink job and must keep up with 1–1.5M events/s without falling behind.

**How it works (tiny example):** 🧠 Engineering knowledge: If an enrichment step calls an external metadata service and that service slows down, the operator’s output rate drops. Flink propagates backpressure upstream, slowing consumption, which shows up as Kafka consumer lag. Monitoring lag is how you detect this.

### Stateless vs stateful streaming (and why “stateless” is a big deal)

**What it is:** 🧠 Engineering knowledge: A job is **stateless** if each event is processed independently (no keyed state like “count impressions per profile over 30 days”). A job is **stateful** if it maintains durable per-key state.

**Why it matters here:** 📄 From the source: The SOT Flink job is described as stateless, which usually makes scaling and failure recovery simpler and reduces state-store complexity.

**How it works (tiny example):** 🧠 Engineering knowledge: Validating that `entityId` and `videoId` match and adding `rowName` from the event payload can be done statelessly. But “deduplicate impressions per profile per title per 10 minutes” would require state (a per-key “seen set” with TTL).

### Avro schemas and evolution (why “SOT” needs a schema)

**What it is:** 🧠 Engineering knowledge: Avro serializes records using a schema. With schema evolution, old and new versions can coexist if changes are compatible (e.g., adding an optional field with a default).

**Why it matters here:** 📄 From the source: Netflix makes Avro the “definitive” structure for the impression SOT; downstream teams rely on stable field meaning over time.

**How it works (tiny example):** 🧠 Engineering knowledge: Start with:

- v1: `{profileId, videoId, ts, page, row}`

Later you add a new field:

- v2: `{profileId, videoId, ts, page, row, artworkId = "unknown"}`

If `artworkId` has a default, old producers can still write v1 while new consumers read v2 (getting the default).

### Iceberg tables (why a streaming system also writes to a “lake”)

**What it is:** 🧠 Engineering knowledge: Iceberg is a table format on object storage that tracks files via metadata, enabling ACID-ish commits, snapshots, and schema changes at scale.

**Why it matters here:** 📄 From the source: Netflix writes impressions to Iceberg for long-term retention and historical analysis, not just real-time streaming.

**How it works (tiny example):** 🧠 Engineering knowledge: A Flink sink might write hourly files partitioned by date. Iceberg commits a new snapshot referencing those files. Analysts can query “last 30 days impressions for row X” without touching Kafka.

### Data quality metrics (why correctness is a production feature)

**What it is:** 🧠 Engineering knowledge: Data quality checks are measurable signals (null rates, mismatch counts, invalid IDs) computed continuously and used to alert.

**Why it matters here:** 📄 From the source: Netflix explicitly monitors column-level metrics and has tiered alerts, because a “quiet” logging bug can poison personalization inputs.

**How it works (tiny example):** 🧠 Engineering knowledge: If `videoId` is null in 0.1% of events normally but jumps to 20% after a client release, you alert. A tiered system might page at 10% and create a ticket at 2%.

### Caching to reduce backend load (why the impression history service needs it)

**What it is:** 🧠 Engineering knowledge: Caches store recent/frequent results to reduce repeated reads against the database and to improve latency.

**Why it matters here:** 📄 From the related slides: Impression History reads can exceed 200K RPS, and caching reduces Cassandra CPU and throughput by ~50%.

**How it works (tiny example):** 🧠 Engineering knowledge: If many page builds ask “impressions for profile P123 in last 7 days” repeatedly within minutes, caching that response prevents hammering Cassandra for the same data.

## 2. The problem

📄 From the source: Netflix wants to treat UI exposures (“impressions”) as first-class signals for personalization, frequency capping, release promotion feedback loops, and analytics.

The hard requirements implied by the post look like this:

- 📄 From the source: **Ingest at extreme scale**: 1–1.5M impression events/s globally, ~1.2KB each.
- 📄 From the source: **Low latency for real-time consumers**: send to Kafka for “immediate processing needs”.
- 📄 From the source: **Long retention + historical queries**: store in Iceberg for analysis/backfills.
- 📄 From the source: **High quality**: invalid/missing/mismatched fields must be detected (and sometimes corrected) quickly, with dashboards and alerts.
- 📄 From the source: **Multi-region reliability**: one region can degrade without taking down the whole system (“island model”).

Why this is challenging (the missing details you should assume exist in any real implementation):

- 🧠 Engineering knowledge: **Client telemetry is messy**. Different devices log differently, clocks skew, fields are optional, and releases roll out gradually.
- 🧠 Engineering knowledge: **You need stable identifiers**. “Title details” enrichment often means joining against content metadata services/datasets with their own consistency and evolution issues.
- 🧠 Engineering knowledge: **Downstream dependence is unforgiving**. If a field’s meaning subtly changes (e.g., what counts as “seen”), models and product logic silently degrade.

## 3. The solution at a glance

```mermaid
flowchart LR
  C["Netflix client apps<br/>(TV, mobile, web)"] -->|"raw UI events"| S["Netflix servers"]
  S --> Q["Centralized event processing queue"]

  Q --> X["Custom event extractor<br/>(select impression events)"]
  X -->|"stream"| K1["Kafka topic<br/>raw_impressions"]
  X -->|"bulk retention"| I1["Iceberg table<br/>raw_impressions"]

  K1 --> F["Apache Flink job (stateless)<br/>filter + enrich + validate"]
  F -->|"Avro SOT stream"| K2["Kafka topic<br/>impressions_sot"]
  F -->|"Avro SOT table"| I2["Iceberg table<br/>impressions_sot"]

  F --> M["Column-level metrics"]
  M --> D["Quality dashboard"]
  M --> A["Tiered alerting"]

  subgraph Region["Per-region deployment (island model)"]
    Q
    X
    K1
    F
  end
```

📄 From the source: Netflix’s core design is a **dual-path pipeline**: extract impression events from raw telemetry, then run a **stateless Flink enrichment/quality job** to produce an Avro-defined SOT, emitted both to **Kafka** (real-time) and **Iceberg** (historical). They deploy it per region so failures are isolated.

## 4. How it works — step by step

We’ll trace one concrete running example end to end.

💭 Assumption / hypothetical: A profile `P123` opens Netflix Home, scrolls to the row `"Romantic Comedy Movies"` and sees the title `"Set It Up"` with artwork `"A-777"`.

### 4.1 The event and the SOT record

💭 Assumption / hypothetical: The client emits a raw event like:

```json
{
  "eventType": "ui.render",
  "ts": "2025-02-15T10:00:00.123Z",
  "profileId": "P123",
  "page": "home",
  "rowId": "row-42",
  "rowName": "Romantic Comedy Movies",
  "entityId": "video-9981",
  "videoId": "9981",
  "artworkId": "A-777",
  "exposure": { "percentVisible": 65, "durationMs": 900 }
}
```

📄 From the source: A centralized queue receives this along with lots of other events.

📄 From the source: The custom extractor selects only the impression-relevant events and forwards them to Kafka and Iceberg (raw-impression form).

📄 From the source: The Flink job filters invalid events and enriches valid ones, then emits an Avro SOT record. A cleaned-up SOT record might look like:

```json
{
  "impressionTsMs": 1739613600123,
  "profileId": "P123",
  "videoId": "9981",
  "entityId": "video-9981",
  "titleName": "Set It Up",
  "page": "home",
  "rowName": "Romantic Comedy Movies",
  "rowPosition": 4,
  "artworkId": "A-777",
  "deviceType": "tv",
  "validations": { "entityIdMatchesVideoId": true }
}
```

💭 Assumption / hypothetical: Notice that the SOT record adds `titleName`, `rowPosition`, and a validation result. The exact fields are not listed in the post; the point is the **shape**: “raw → validated + enriched → canonical”.

### 4.2 Numbered flow (write path)

1. 📄 From the source: Client UI interaction generates a raw event.
2. 📄 From the source: The event is sent to Netflix servers and lands in a centralized queue.
3. 📄 From the source: The extractor identifies impression events and writes them to Kafka (low latency) and Iceberg (retention).
4. 📄 From the source: Flink consumes the impression stream, filters invalid records, enriches valid ones, and emits an Avro-defined SOT.
5. 📄 From the source: The SOT is published to Kafka for real-time consumers and written to Iceberg for historical analysis.
6. 📄 From the source: Column-level metrics are computed and sent to dashboards + tiered alerts.

### 4.3 Sequence diagram (write path)

```mermaid
sequenceDiagram
  participant Client as NetflixClient
  participant Ingest as ServerIngestion
  participant Queue as CentralQueue
  participant Extract as EventExtractor
  participant Kafka as Kafka
  participant Flink as FlinkJob
  participant Ice as Iceberg
  participant DQ as DataQuality

  Client->>Ingest: Send raw UI event
  Ingest->>Queue: Enqueue raw event
  Queue->>Extract: Stream raw events
  Extract->>Kafka: Publish raw impression event
  Extract->>Ice: Append raw impression record
  Kafka->>Flink: Consume raw impression stream
  Flink->>DQ: Emit column metrics
  Flink->>Kafka: Publish Avro SOT impression
  Flink->>Ice: Write Avro SOT records
```

### 4.4 Where impression history fits (read path, from related slides)

📄 From the related slides: Page construction needs fast “real-time” signals, and impression history is one such input. The read path looks like:

```mermaid
sequenceDiagram
  participant PC as PageConstruction
  participant IHS as ImpressionHistoryService
  participant Cache as EVCache
  participant DB as Cassandra

  PC->>IHS: gRPC getImpressions(profileId, window)
  IHS->>Cache: Lookup cached raw impression history
  Cache-->>IHS: Hit or miss
  alt cache hit
    IHS-->>PC: Return history (fast)
  else cache miss
    IHS->>DB: Query impression history
    DB-->>IHS: Return rows
    IHS->>Cache: Populate cache (time/size bounded)
    IHS-->>PC: Return history
  end
```

📄 From the related slides: This caching reduced Cassandra read throughput and CPU by ~50% while improving tail latency.

## 5. Deep dive — internals

### 5.1 Defining “impression” precisely

In simple terms: **An impression is not a click; it’s an exposure**. You’re tracking what was shown, not what was chosen.

📄 From the source: Netflix frames impressions as “each movie poster or promotional banner” competing for attention.

📄 From the related slides: An impression can depend on heuristics like “certain % of boxart being seen” and scroll movement. They also mention “cached impressions vs new request impressions” and a “deduplication key + filters depends on use case”.

🧠 Engineering knowledge: This matters because the definition changes everything downstream:

- If “impression” means “rendered in DOM”, you may overcount content below the fold.
- If it means “≥ X% visible for ≥ Y ms”, you reduce noise but risk missing quick scroll exposures.
- If you deduplicate aggressively, you might undercount repeated exposures needed for frequency capping.

Here’s a compact “definition menu” to make the tradeoffs concrete:

| Impression definition | Tiny rule | What it’s good for | What can go wrong |
|---|---|---|---|
| Rendered | “component created” | Easy to implement; high volume | Counts things never actually seen |
| Visible threshold | “≥ 50% visible for ≥ 500ms” | Higher signal quality | Misses fast scrolls; device differences |
| Interaction-based | “hover/focus occurred” | Strong intent proxy | Excludes TV remotes; UI differences |
| Deduped exposure | “one per title per session” | Helps frequency capping | Can hide repeated exposures that matter |

💭 Assumption / hypothetical (worked example): If a member scrolls past the same title 3 times in 10 minutes, then:

- Without dedup: 3 impressions (helps measure fatigue / repeated exposure)
- With a dedup key of `(profileId, videoId, sessionId)`: 1 impression (helps reduce noise, but changes semantics)

### 5.2 Ingestion: why a centralized queue is useful

In simple terms: **Centralization makes raw telemetry “everyone’s problem in one place”**, which enables consistent extraction, reprocessing, and governance.

📄 From the source: Raw events land in a centralized processing queue before extraction.

🧠 Engineering knowledge: Practically, this gives you:

- A single place to enforce basic validation (e.g., drop obviously malformed payloads).
- Replay capability for backfills (if the queue is durable or mirrored into storage).
- A stable interface between fast-evolving clients and downstream data consumers.

ASCII sketch of the “choke point” the queue creates:

```
Clients -> Servers -> [Central queue] -> Extractor -> Kafka (raw impressions) -> Flink -> Kafka (SOT)
                                   \-> Iceberg (raw)                     \-> Iceberg (SOT)
```

💭 Assumption / hypothetical: If the queue is something like Kafka/Pulsar internally, you can store raw events for a short retention (hours/days). If it’s not durable, you must rely on the Iceberg raw table for reprocessing.

### 5.3 Extractor: selecting impression events from noisy telemetry

In simple terms: **The extractor turns “everything the client logs” into “the impression subset we care about”.**

📄 From the source: A custom event extractor identifies and extracts impression events.

🧠 Engineering knowledge: Extractors usually do three things:

- **Parse** heterogeneous event types and versions (mobile vs TV vs web).
- **Normalize** field names/encodings.
- **Route** the derived event into a dedicated stream/table so downstream jobs don’t re-implement parsing.

💭 Assumption / hypothetical (routing pattern): The extractor often writes to Kafka with a key like `profileId` or `profileId+deviceType` to spread load while preserving per-profile ordering if needed for consumers.

💭 Assumption / hypothetical (worked example): from three raw events, extract one impression event.

| Raw eventType | Has `videoId`? | Has exposure fields? | Extracted as impression? |
|---|---:|---:|---:|
| `ui.render` | ✅ | ✅ | ✅ |
| `playback.start` | ✅ | ❌ | ❌ |
| `heartbeat` | ❌ | ❌ | ❌ |

Pseudocode shape (not from the source, but typical):

```text
if eventType in {"ui.render", "ui.visible"} and videoId != null and exposure.percentVisible >= 1:
  emit ImpressionRaw(profileId, videoId, page, rowId, ts, exposure...)
```

### 5.4 Flink job: filter + enrich + validate at scale

In simple terms: **Flink is the “assembly line” that cleans and annotates each impression** and produces the canonical Avro record.

📄 From the source: The Flink job is stateless, filters invalid entries, enriches valid ones, and ensures column agreement with corrections “wherever possible”.

Here’s a worked example of “agreement checks”:

💭 Assumption / hypothetical: Suppose `entityId` is a string like `"video-9981"` and `videoId` is `"9981"`. A mismatch counter might be:

- `entityId="video-9981"` and `videoId="9981"` → OK
- `entityId="video-1234"` and `videoId="9981"` → mismatch → increment metric → optionally fix `entityId` if one field is authoritative

📄 From the source: They show a dashboard example tracking mismatch counts between `entityId` and `videoId`.

🧠 Engineering knowledge: “Stateless” doesn’t mean “simple”. You still need to manage:

- Serialization costs (Avro encoding).
- External metadata lookups (enrichment), which can become the bottleneck.
- Sink throughput (Kafka producers + Iceberg writers).

### 5.5 Dual sinks: Kafka for speed, Iceberg for history

In simple terms: **Kafka is for “now”, Iceberg is for “forever”.**

📄 From the source: Enriched SOT data is available for real-time apps via Kafka and for historical analysis via Iceberg.

🧠 Engineering knowledge: The big architectural win is avoiding the false choice:

- If you only keep Kafka, retention is limited and analytics are awkward/expensive.
- If you only keep a lake table, you lose low-latency streaming for online decisions.

The tradeoff you inherit is **keeping the two outputs consistent**.

📄 From the source: Netflix explicitly calls out backfilling as a use case Flink helps with, to ensure consistency between real-time and historical analysis.

🧠 Engineering knowledge (worked example): a simple operational check is to compare per-window counts between sinks and alert on large deltas.

| 5-minute window | Kafka SOT count | Iceberg SOT count | Delta | What it might mean |
|---|---:|---:|---:|---|
| 10:00–10:05 | 2,100,000 | 2,090,000 | 10,000 | Iceberg sink lagging or small commit delay |
| 10:05–10:10 | 2,050,000 | 2,050,000 | 0 | Sinks aligned |
| 10:10–10:15 | 2,120,000 | 2,000,000 | 120,000 | Iceberg write failure, backpressure, or partition issue |

### 5.6 Data quality: metrics, dashboards, and alerting

In simple terms: **You can’t “unit test” a global telemetry stream, so you instrument it like a production service.**

📄 From the source: Netflix collects column-level metrics and uses a tiered threshold-based alerting system.

🧠 Engineering knowledge: Typical column metrics for an event schema look like:

| Metric | Example meaning |
|---|---|
| `null_rate(videoId)` | Fraction of impressions missing `videoId` |
| `invalid_rate(profileId)` | Fraction failing validation (bad format, unknown) |
| `mismatch_rate(entityId, videoId)` | Fraction where fields disagree |
| `unknown_enum_rate(page)` | Fraction of page values not recognized |

📄 From the source: They acknowledge current alert logic has many business rules and causes false positives, motivating a richer platform with better lineage/governance and anomaly detection.

### 5.7 Regional “island model” deployment

In simple terms: **Each region runs its own pipeline so failures don’t cascade globally.**

📄 From the source: The island model packages dependencies per region and allows traffic shifting if one region degrades.

🧠 Engineering knowledge: This pattern usually implies:

- Separate Kafka clusters per region, or at least separate capacity domains.
- Separate Flink clusters per region, sized for that region’s traffic.
- Clear failover behavior: when traffic shifts, the destination region’s pipeline must handle the increased ingestion rate.

```mermaid
flowchart LR
  Users["Members"] --> Router["Traffic routing"]

  Router -->|"normal"| R1["Region A<br/>queue + extractor + Flink"]
  Router -->|"normal"| R2["Region B<br/>queue + extractor + Flink"]

  Router -.->|"shift on A degradation"| R2
```

### 5.8 Impression History Service (from related slides): why caching matters

In simple terms: **Online page assembly can’t wait for slow databases, so you cache the histories you read constantly.**

📄 From the related slides: Page construction has a 3-second hard timeout. Impression history is a dependency, so tail latency and backend load matter.

📄 From the related slides: With caching enabled, they report:

- P50 ~10ms (median) latency for impression history reads.
- P90 latency reduced by >50%.
- 50% reduction in Cassandra read throughput and CPU utilization.

🧠 Engineering knowledge: Two subtle cache design points hinted by the slides are important:

- **Time-bounded + size-bounded**: prevents one heavy profile from blowing up cache memory.
- **1-day lag**: implies they intentionally avoid caching “freshest possible” data in exchange for operational simplicity or correctness constraints (for example, to avoid cache stampedes or to cache only “stable” deduplicated histories).

## 6. Scaling & performance math

We’ll do back-of-envelope calculations using the blog’s reported numbers and clearly mark assumptions.

### 6.1 Network and ingestion throughput

📄 From the source: 1–1.5M events/s globally, ~1.2KB each.

Compute the raw ingress bandwidth:

- At 1.0M/s: \(1.0\times 10^6 \times 1.2\text{ KB} \approx 1.2\text{ GB/s}\)
- At 1.5M/s: \(1.5\times 10^6 \times 1.2\text{ KB} \approx 1.8\text{ GB/s}\)

That’s ~9.6–14.4 Gbps of payload, before protocol overhead, replication, and compression.

🧠 Engineering knowledge: With Kafka replication (say RF=3) and overhead, internal network traffic can be multiple times higher. This is why per-region isolation and careful sink tuning matter.

### 6.2 Storage per day (raw, uncompressed)

💭 Assumption / hypothetical: Use 1.0M events/s sustained average for a day.

- Events/day: \(1.0\times 10^6 \times 86{,}400 \approx 86.4\text{ billion}\)
- Bytes/day: \(86.4\text{B} \times 1.2\text{ KB} \approx 103.7\text{ TB/day}\)

💭 Assumption / hypothetical: Compression + columnar storage can reduce this substantially in Iceberg (often multiple×), but the raw scale explains why retention policies and table partitioning are critical.

### 6.3 Flink parallelism sanity check

📄 From the source: 8 task managers per region × 8 cores each, parallelism 48.

💭 Assumption / hypothetical: Suppose one region handles 25% of global traffic at peak 1.5M/s → 375k/s in that region.

Events per parallel subtask: \(375{,}000 / 48 \approx 7{,}800\) events/s.

Payload per subtask: \(7{,}800 \times 1.2\text{ KB} \approx 9.4\text{ MB/s}\).

🧠 Engineering knowledge: That’s plausible for a stateless filter/enrich job if enrichment is local (e.g., cached metadata) and sinks are well-partitioned. If enrichment requires remote calls, that becomes the true bottleneck.

### 6.4 The real bottlenecks to watch

🧠 Engineering knowledge: In pipelines like this, the bottleneck is rarely “CPU for filtering”. It is usually one of:

- **Serialization + GC pressure** (Avro encode/decode, object churn)
- **Enrichment joins** (metadata lookups, cache misses)
- **Sink throughput** (Kafka producer batching/acks, Iceberg commit coordination)
- **Backpressure cascades** (one slow sink stalls the whole job)

📄 From the source: Netflix explicitly calls out manual tuning today and plans to integrate autoscalers, which is a strong signal that workload variability makes bottlenecks move around.

### 6.5 What changes at 10× / 100×?

💭 Assumption / hypothetical: If you scaled from 1.5M/s to 15M/s, you likely can’t “just add 10× task managers” because:

- Kafka partitions must scale too (and consumer group management overhead rises).
- Iceberg file sizing and commit rates become tricky (too many small files → query pain).
- Data quality metric computation can become expensive if it involves high-cardinality dimensions.

At 100×, you almost certainly need additional strategies:

- Sampling for some analytics-only metrics.
- Separating “gold SOT” from “debug raw firehose” retention tiers.
- More aggressive on-client filtering to reduce raw event volume.

## 7. Design decisions & alternatives

### 7.1 Why Kafka + Iceberg instead of just one system?

| Choice | Pros | Cons | When to choose |
|---|---|---|---|
| Kafka only | Lowest latency streaming, simple online fanout | Limited retention, hard ad-hoc analytics | Online-only signals with short windows |
| Iceberg only | Great for analytics/backfills, cheap retention | Higher latency, not ideal for online decisions | Offline analytics/training pipelines |
| **Kafka + Iceberg (Netflix)** | Best of both: online + offline | Must keep sinks consistent, more ops | When you need both real-time and historical truth |

📄 From the source: Netflix explicitly does Kafka for immediate processing and Iceberg for long-term retention/historical analysis.

### 7.2 Flink vs alternatives

| Engine | Strength for this problem | Common tradeoff |
|---|---|
| Flink | Low-latency streaming + batch/backfill integration | Operational tuning, state management complexity (even if stateless jobs are simpler) |
| Spark Structured Streaming | Strong ecosystem, good batch integration | Typically higher latencies; micro-batch model can complicate strict low-latency needs |
| Kafka Streams | Great for simple stream transforms close to Kafka | Less suitable for very complex multi-sink pipelines or heavy enrichment at Netflix scale |

📄 From the source: Netflix chooses Flink for low latency and backfilling consistency.

### 7.3 Avro vs JSON/Protobuf for SOT events

🧠 Engineering knowledge: Avro is common in data platforms because it pairs schema evolution with efficient binary encoding.

| Format | Pros | Cons |
|---|---|---|
| JSON | Human-readable, flexible | Larger payloads, weak schema discipline |
| Protobuf | Great for RPC, strong schemas | Schema evolution differs; less “data lake native” in some stacks |
| **Avro (Netflix)** | Good for event streams + lake ingestion, evolution support | Tooling complexity; must enforce compatibility rules |

📄 From the source: Netflix structures enriched output using an Avro schema as the definitive SOT.

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Client release stops sending a field (e.g., `videoId`) | Column-level null rate spikes, alerts fire | Enrichment fails, SOT quality degrades, personalization impact | Roll back client, hotfix extractor defaults | Schema contracts, canary analysis, enforce required fields |
| Extractor bug misclassifies events | Metrics drift (volume drop), downstream consumer anomalies | Missing impressions or wrong event types in SOT | Replay from raw store, patch extractor | Tests on sampled traffic, shadow pipelines |
| Kafka cluster degradation (in one region) | Consumer lag grows, broker metrics | Increased end-to-end latency; possible data loss if retention exceeded | Shift traffic to another region (island model), expand capacity | Capacity planning, RF tuning, multi-AZ |
| Flink backpressure due to slow sink | Flink backpressure metrics + increasing lag | Pipeline falls behind; stale SOT | Scale sink, tune batching, temporarily disable heavy enrichment | Autoscalers, load shedding, circuit breakers |
| Iceberg commit/file sizing issues (too many small files) | Query slowdown, metadata bloat metrics | Historical analysis becomes slow/expensive | Compaction jobs, adjust sink file sizes | File compaction, partitioning strategy |
| Data quality alerts too noisy | Many false positives | Alert fatigue; real regressions missed | Tune thresholds, add anomaly detection | Better lineage + anomaly-based alerting (future work) |
| Region outage | Region health, missing data | Loss of that region’s events, or delayed processing | Failover/traffic shift, backfill | Island model + replay/backfill capabilities |

📄 From the source: Netflix calls out alert false positives, lack of lineage, and manual tuning as current operational pain points.

## 9. Critical evaluation

Strengths (what Netflix gets right, based on what they shared):

- **Canonicalization first**: 📄 From the source: they build an explicit SOT (Avro) rather than letting every downstream team interpret raw telemetry differently.
- **Dual availability**: 📄 From the source: Kafka + Iceberg supports both online and offline consumers cleanly.
- **Quality as a feature**: 📄 From the source: column metrics + dashboards + tiered alerts is the right mindset at this scale.
- **Regional isolation**: 📄 From the source: island model limits blast radius.

Gaps / open questions (not answered in the post, but critical in production):

- 🧠 Engineering knowledge: **Deduplication semantics**: is dedup done in extractor, in Flink, or downstream? The slides hint it’s use-case-dependent.
- 🧠 Engineering knowledge: **Exactly-once vs at-least-once**: what guarantees do Kafka/Flink/Iceberg sinks provide end-to-end, and how do consumers handle duplicates?
- 🧠 Engineering knowledge: **Privacy/retention**: impression history is behavioral data; what retention windows and deletion guarantees exist?
- 🧠 Engineering knowledge: **Enrichment dependency management**: where do “title details” come from, and how do you keep them consistent across regions?

Potential improvements (aligned with their future work):

- **Schema discipline at ingestion**: 📄 From the source: introduce schema management to reduce ambiguity.
- **Autoscaling tied to lag and sink health**: 📄 From the source: reduce manual tuning.
- **Anomaly-based quality signals + lineage**: 📄 From the source: reduce alert noise and improve root-cause speed.

## 10. Interview angle (Staff / Principal)

How to present this design in an interview:

- Start with the **product requirement**: “We need per-profile impression history to avoid overexposure, improve recommendations, and answer analytics questions.”
- Then state the **system constraints**: “~1–1.5M events/s globally, multi-region, strict latency for online use, long retention for offline use, correctness is critical.”
- Propose the **core architecture**: “Central ingestion → extractor → Flink enrichment/validation → Kafka for online + Iceberg for offline → strong data quality observability.”
- Emphasize **operational maturity**: dashboards, alerts, backfills, and isolation by region.

Follow-up questions (with model answers):

1) **How do you pick Kafka keys/partitions for impressions?**
<details><summary>Answer</summary>
🧠 Engineering knowledge: Key by `profileId` if you need per-profile ordering and good load distribution. If hot profiles exist, consider composite keys (`profileId + salt`) and accept that ordering becomes partial. The key choice should match downstream consumers’ ordering needs.
</details>

2) **How do you keep Kafka and Iceberg outputs consistent?**
<details><summary>Answer</summary>
🧠 Engineering knowledge: You need a strategy for dual writes: either accept eventual consistency and reconcile via backfills, or use transactional/2-phase commit sinks where supported. Monitor mismatches by comparing counts/hashes per time window across sinks, and make backfill a first-class capability (which the source hints Flink supports).
</details>

3) **What’s the biggest production risk in “enrichment”?**
<details><summary>Answer</summary>
🧠 Engineering knowledge: Enrichment often introduces remote dependencies (metadata services) that become your latency/availability bottleneck. You mitigate with local caches, bulk snapshots, circuit breakers, and designing your pipeline so enrichment failures degrade gracefully (e.g., output with `titleName="unknown"` plus metrics).
</details>

4) **How would you design data quality alerts to avoid false positives?**
<details><summary>Answer</summary>
🧠 Engineering knowledge: Prefer anomaly detection on seasonality-aware baselines (e.g., z-scores on moving windows) over hard thresholds; attach lineage (which client/app version, which region) so regressions localize quickly; and tier alerts by user impact (online consumers vs offline).
</details>

5) **Why is the “island model” worth the cost?**
<details><summary>Answer</summary>
🧠 Engineering knowledge: It reduces blast radius. At Netflix scale, a single global dependency outage can be catastrophic. The island model trades duplicated infrastructure for resiliency and allows traffic shifting. It also supports region-specific tuning.
</details>

6) **How do you backfill safely without double-counting?**
<details><summary>Answer</summary>
🧠 Engineering knowledge: Make the SOT idempotent by defining a stable event identity (e.g., `eventId` or deterministic hash of key fields), write to a table keyed on that identity, and make downstream consumers resilient to duplicates. If identity isn’t available, use time windows and dedup state during backfill jobs.
</details>

Common mistakes candidates make:

- Treating “events/sec” as the only scaling factor and ignoring **sink throughput and tail latency**.
- Skipping **data quality** and governance, assuming “the stream will be correct”.
- Not defining what “impression” means (rendered vs visible vs deduped), leading to ambiguous requirements.

## 11. Key insights & reusable patterns

- **Build a canonical event SOT early**: stop schema drift and “N teams, N interpretations”.
- **Dual-path data products** (stream + lake) are common when you need both online and offline consumers.
- **Instrument data like a service**: metrics, dashboards, and tiered alerts are not optional at scale.
- **Regional isolation** (“islands”) is a powerful reliability pattern when global failures are expensive.
- **Backfill is part of the design**, not a one-off operation: it’s how you recover from inevitable mistakes.

## 12. Common misconceptions

- **“If it’s in Kafka, it’s already usable.”** No: without validation/enrichment and a stable schema, downstream usage becomes brittle.
- **“Stateless jobs don’t need careful ops.”** Stateless avoids state-store headaches, but you can still be sink-bound, network-bound, or enrichment-bound.
- **“Data quality is an offline concern.”** For personalization, bad data becomes a product regression quickly, so online monitoring is mandatory.
- **“Caching always makes things consistent.”** Caches improve latency/load but can make staleness semantics tricky (the slides mention a 1-day lag).

## 13. Revision cheat sheet

- **Goal**: produce a trusted impression SOT usable for personalization + analytics.
- **Write path**: client raw events → centralized queue → extractor → Kafka+Iceberg (raw) → Flink (filter/enrich/validate) → Kafka+Iceberg (SOT).
- **Key numbers (blog)**: 1–1.5M events/s, ~1.2KB/event; Flink per region: 8 task managers × (8 cores, 32GB), parallelism 48.
- **Ops**: column metrics + dashboard + tiered alerts; island model for resiliency; backfills for consistency.
- **Follow-on (slides)**: impression history gRPC service, 200K+ RPS reads, caching reduces Cassandra load/latency ~50%.

## 14. Self-test questions

1) Why does Netflix write impressions to both Kafka and Iceberg?
<details><summary>Answer</summary>
📄 From the source: Kafka serves low-latency “immediate processing” needs, while Iceberg supports long-term retention and historical analysis/backfills.
</details>

2) What practical benefit does calling the Flink job “stateless” imply?
<details><summary>Answer</summary>
📄 From the source: It suggests the job focuses on filtering/enrichment rather than long-lived per-key state, which typically simplifies scaling and recovery. 🧠 Engineering knowledge: you still must manage backpressure and sink throughput.
</details>

3) What would you monitor to detect a client-side logging regression?
<details><summary>Answer</summary>
📄 From the source: column-level metrics (null rates, identifier validation, mismatch counts), dashboard trends, and tiered alerts.
</details>

4) In the scaling math, why can Kafka replication make network costs much higher than payload size?
<details><summary>Answer</summary>
🧠 Engineering knowledge: With replication factor \(>1\), each event is written across multiple brokers; add protocol overhead and cross-AZ traffic and total bytes moved increases beyond the raw payload.
</details>

5) What is the main risk of enrichment steps in a streaming pipeline?
<details><summary>Answer</summary>
🧠 Engineering knowledge: Enrichment often introduces remote dependencies (metadata services). Slowdowns or failures propagate backpressure, increasing lag and staleness of the SOT.
</details>

6) Why might an impression history cache intentionally have “1-day lag”?
<details><summary>Answer</summary>
📄 From the related slides: they describe a cache with 1-day lag. 🧠 Engineering knowledge: possible reasons include caching only stable/deduped histories, reducing write churn, avoiding correctness issues during rapid updates, or simplifying cache invalidation.
</details>

7) What does “island model” deployment buy you?
<details><summary>Answer</summary>
📄 From the source: high availability by isolating regions so one degraded region doesn’t break others, and enabling traffic shifting between regions.
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| (Blog) Intro definition | Impressions are images/assets shown while browsing and are key personalization signals | 📰 Part 1 (blog) intro; §5.1 |
| (Blog) Series statement | This is a multi-part series processing billions of impressions daily | 📰 Part 1 (blog) intro; Access notes |
| (Blog) Why impression history: enhanced personalization | Track what user saw but didn’t engage with to show fresh recs | 📰 Part 1 use cases; §2 |
| (Blog) Why impression history: frequency capping | Prevent over-exposure of same content | 📰 Part 1 use cases; TL;DR |
| (Blog) Why impression history: new releases | Monitor initial interactions and adjust merchandising | 📰 Part 1 use cases |
| (Blog) Why impression history: analytics | Answer questions about row effectiveness/merch strategy | 📰 Part 1 use cases |
| (Blog) Architecture overview: SOT is foundational | First step is creating SOT dataset for downstream workflows | 📰 Part 1; §2; §3 |
| (Blog) Collecting raw events | Client interactions generate raw events sent to servers into a centralized queue | 📰 Part 1; §4; §5.2 |
| (Blog) Extractor routes to Kafka + Iceberg | Extract impression events to Kafka for low latency and Iceberg for retention | 📰 Part 1; §3 diagram; §5.3; §5.5 |
| (Blog) Filtering & enriching in Flink | Stateless Flink filters invalid entries, enriches metadata, outputs Avro SOT | 📰 Part 1; §4; §5.4 |
| (Blog) Dual availability | Enriched data accessible via Kafka (real-time) and Iceberg (historical) | 📰 Part 1; §5.5; Self-test Q1 |
| (Blog) Ensuring high quality | Collect column-level metrics, dashboard, tiered threshold alerts | 📰 Part 1 quality; §5.6; §8 |
| (Blog) Column agreement corrections | Ensure columns agree and correct in place where possible | §5.4 worked example |
| (Blog) Dashboard example | Mismatch count between `entityId` and `videoId` | 📰 Part 1 quality; §5.4 |
| (Blog) Scale numbers | 1–1.5M events/s globally, ~1.2KB each | 📰 Part 1 config; §6.1; TL;DR |
| (Blog) Flink motivation | Low-latency stream processing + batch/stream for backfilling consistency | 📰 Part 1 config; §5.5; §7.2 |
| (Blog) Flink config | 8 task managers/region, 8 cores, 32GB, parallelism 48 | 📰 Part 1 config; TL;DR; §6.3 |
| (Blog) Data mesh connector outputs | Sink connector produces Kafka and Iceberg outputs | 📰 Part 1 config; diagram; §5.5 |
| (Blog) Island model | Deploy dependencies per region, isolate failures, shift traffic | 📰 Part 1 config; §5.7; Self-test Q7 |
| (Blog) Future work: unschematized events | Flexibility vs ambiguity for missing data; investigate schema management | 📰 Part 1 future work; §9; §2 |
| (Blog) Future work: autoscalers | Manual tuning today; integrate autoscalers | 📰 Part 1 future work; §6.4; §9 |
| (Blog) Future work: quality alerts + lineage | Business-rule alerts create false positives; need lineage/governance and smarter anomaly detection | 📰 Part 1 future work; §5.6; §9; §8 |
| (Blog) Conclusion teaser | Next part will build microservice providing impression histories | 📰 Part 1 conclusion; Access notes |
| (Blog) Acknowledgments | Credits colleagues contributing to Impressions | Mentioned in 📰 Part 1 conclusion (implicitly as conclusion content) |
| (Slides) 3-second timeout | Page loads enforce 3-second hard timeout + fallbacks | 📰 Follow-on; §5.8; Interview angle |
| (Slides) Fragmented construction | Claims 2.1-second P99 with fragmented page construction | 📰 Follow-on; §10 |
| (Slides) Impression history importance | Impression history is critical real-time data for personalization | 📰 Follow-on; §4.4 |
| (Slides) Definition hints | Impression depends on visibility %, scroll; dedup key varies by use case | §5.1; Keywords |
| (Slides) Read/write scale | 200K+ RPS reads, P99 ~120ms; 1.5K RPS writes; P90 ~10s | 📰 Follow-on; Keywords; §5.8 |
| (Slides) Evolution timeline | Library → gRPC+DB → caching → future iteration | 📰 Follow-on; §4.4 |
| (Slides) Cache design and rollout | Raw impression cache, time/size bounded, 1-day lag; shadow testing & dial-up | 📰 Follow-on; §5.8 |
| (Slides) Improvements | P90 latency >50% better, P50 ~10ms, 50% less Cassandra reads/CPU | 📰 Follow-on; TL;DR; §5.8 |

## References

- Netflix TechBlog: “Introducing Impressions at Netflix — Part 1: Creating the Source of Truth for Impressions” (Tulika Bhatt, Feb 15, 2025) — see Source at top.
- P99Conf slides (SlideShare): “Netflix's Scalable Page Construction with Real-Time Impression History” (Saurabh Jaluka, Tulika Bhatt, 2025) — see Related sources at top.
