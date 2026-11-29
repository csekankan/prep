# How Canva collects 25 billion events per day — Explained

> **Source:** [How Canva collects 25 billion events per day](https://www.canva.dev/blog/engineering/product-analytics-event-collection/) · Canva · Jul 10, 2024
> **Concept:** 04-streaming-cdc-and-queues
> **Related sources used:** none
> **Access notes:** Source was provided from a local cached copy (no web access). Inline images weren’t captured, so diagrams are recreated from the article text.
> **Reading time:** ~55 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: Canva relies on **product analytics** (events about user interactions) for A/B testing and for user-facing features like personalization and recommendations, design view statistics, insights on member activities, and template usage for admins.

📄 From the source: These use cases are powered by a stream of analytics events at **25 billion events/day** (about **800 billion/month**) with **99.999% uptime**. A dedicated **Product Analytics Platform** team owns the pipeline, aiming for **reliability**, **ergonomics** (easy to use correctly), and **cost effectiveness**.

📄 From the source: The team frames its mission as **Structure → Collect → Distribute**.

### 📰 Structure: every event must have a schema

📄 From the source: A key decision is that **every collected event must have a machine-readable, well-documented schema**.

📄 From the source: Canva engineers already use **Protocol Buffers (Protobuf)** to define microservice contracts, so Canva reused Protobuf (example shown as `syntax = "proto2";`) to define analytics event schemas.

📄 From the source: Canva adds an extra restrictive rule: event schemas must have **full transitive compatibility**:

- 📄 From the source: **Old data must be readable using a newer schema** (old client sends older version, pipeline must still process it).
- 📄 From the source: **New data must be readable using an older schema** (a consumer can be out of date or replaying history).

📄 From the source: This is stricter than typical service API compatibility because event schemas are effectively **persistence schemas**: the “shape of data stored at rest” (for example, tables in a data warehouse). Canva stores analytics events indefinitely, so a data scientist should be able to read event data from years ago using today’s schemas, and future tools should be able to read today’s data.

📄 From the source: Therefore, **breaking changes are not allowed**. The only way to make a breaking change (like adding/removing a required field) is to create a **completely new schema**. Otherwise Canva would need to migrate all historical data, which would be expensive and time-consuming at this scale.

📄 From the source: To enforce these rules, Canva built **Datumgen**, a custom code generator on top of `protoc`. Schemas live in the same repository as product code. When a schema is created/updated, Datumgen verifies compatibility and generates code in multiple languages to help with sending and consuming events.

📄 From the source: Datumgen generates:

- 📄 From the source: **TypeScript definitions** for compile-time type checks in the frontend.
- 📄 From the source: **Java definitions** to send events from backend services and to consume events in Java processes.
- 📄 From the source: **SQL definitions** to define table schemas in **Snowflake**.
- 📄 From the source: An **Event Catalog** UI to browse/search events, fields, and delivery destinations.

📄 From the source: The event catalog matters because Canva has **2000+ unique event types**, and that number grows weekly.

📄 From the source: Datumgen also enforces schema hygiene:

- 📄 From the source: Every event has **two owners**:
  - 📄 From the source: **Technical owner** (usually the engineer who owns the code firing the event).
  - 📄 From the source: **Business owner** (typically a data scientist who understands the event semantics).
- 📄 From the source: Every event has **comments** explaining purpose and field meanings, used as documentation in both the event catalog and Snowflake schemas.

📄 From the source: By enforcing schemas at the edge (before events reach the collection pipeline), Canva reduces downstream cleaning effort, avoids breaking consumers via incompatible schema changes, and helps people discover existing events to prevent duplicate work.

### 📰 Collect: accept events fast, enrich asynchronously

📄 From the source: Events start in the Canva app. Canva maintains analytics clients for multiple platforms, but to reduce maintenance surface area, they share a single **core TypeScript library** running in a **WebView** environment. The native app is only used to fetch device details.

📄 From the source: Canva collects events via an endpoint on a server-side service. The server **validates each event against a predefined schema** and then **asynchronously** sends valid events to an **ingest-worker** via an **Amazon Kinesis Data Stream (KDS)**. Invalid schema events are discarded.

📄 From the source: The ingest-worker performs transformations and enrichment:

- 📄 From the source: Country-level geolocation enrichment.
- 📄 From the source: User device detail enrichment.
- 📄 From the source: Correcting client-generated timestamps.

📄 From the source: This work is in the worker so the server endpoint stays fast (it can depend on other services without increasing request latency).

📄 From the source: After enrichment, events are forwarded to another KDS on their way to the **router**.

### 📰 Why Kinesis Data Streams (KDS) instead of SQS/SNS or Kafka?

📄 From the source: For the early MVP, Canva used **AWS SQS + SNS** between components because it’s easy, resilient, and autoscaling. But it was very expensive: **~80% of the cost** of running the entire service.

📄 From the source: Canva evaluated two AWS-native streaming options: **MSK (managed Kafka)** and **KDS** and ran load tests:

- 📄 From the source: **Cost**: MSK would cut cost by **40%** compared to SQS/SNS, but KDS reduced cost by **85%**.
- 📄 From the source: **Performance**: MSK latency ~**30% lower** than KDS, but in absolute terms only **10–20 ms** difference.
- 📄 From the source: **Maintenance**: KDS is low maintenance, mostly adjusting the **number of shards** to set throughput capacity. MSK requires tuning brokers, partitions, disk, memory, etc.

📄 From the source: They chose KDS. Moving from SQS/SNS to KDS reduced costs by **20×**.

### 📰 Compression: batch events, compress with zstd

📄 From the source: Canva then reduced KDS cost further by compressing. Instead of writing one event per record:

- 📄 From the source: Group events into **batches of a few hundred events**.
- 📄 From the source: Apply **zstd compression**.
- 📄 From the source: Send one compressed payload as a single stream record.

📄 From the source: Because analytics events contain lots of repeated fields, they achieved **~10× compression** with **~100 ms per batch** to compress/decompress.

📄 From the source: This saved an estimated **$600K/year** in AWS costs.

### 📰 SQS fallback: protect p99 latency and handle overload/outage

📄 From the source: KDS average latency is good (**~7 ms**), but tail latency can be high (**>500 ms**). Also, each KDS shard has a hard limit of **1 MB/s write throughput**, so shards can get briefly overloaded.

📄 From the source: The server could wait and retry, but that increases server response time (which Canva wants to avoid).

📄 From the source: Solution: if KDS is **throttling** or the server spends too long waiting for KDS, the server writes events to **SQS** as overflow protection.

📄 From the source: Outcome: server response time **p99 < 20 ms**, with SQS cost **< $100/month**.

📄 From the source: Bonus: in the unlikely event of KDS outage/degradation, Canva can redirect the entire stream to SQS and keep the service running without downtime.

### 📰 Distribute: router decouples producers from many consumers

📄 From the source: Canva decoupled the **router** from the ingest-worker. The pipeline supports many consumer types with different requirements. If routing were in the ingest-worker, a slow consumer could delay everyone.

📄 From the source: With a decoupled router, Canva can implement different router types based on consumer characteristics or priority.

📄 From the source: Consumers are declared in repository configuration files and deployed with the router.

📄 From the source: Canva delivers all event types into **Snowflake** using **Snowpipe Streaming**, which backs most models, dashboards, and analyses.

📄 From the source: The system is **at-least-once** end-to-end. If the server returns **200 OK**, the event is guaranteed to be delivered to subscribed consumers **at least once**—so consumers may receive duplicates and must deduplicate if needed.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Product analytics event | A record describing a user interaction (e.g., “page visited”) that is later used for analysis, experimentation, and features. |
| A/B test | A controlled experiment comparing variants; analytics events measure outcomes and guardrails. |
| Event schema | A strict definition of fields/types for an event, used to validate producers and keep consumers stable. |
| Protocol Buffers (Protobuf) | A binary serialization format + IDL (`.proto`) for typed messages; here used as the “language” to define event schemas. |
| `proto2` | A Protobuf syntax version; here it indicates the schemas are written using `syntax = "proto2";`. |
| `protoc` | The Protobuf compiler that generates code from `.proto` definitions; Datumgen builds on top of it. |
| Persistence schema | A schema that defines long-lived stored data (e.g., warehouse tables), where compatibility must hold for years. |
| Transitive compatibility | Canva’s rule that any schema version must be able to deserialize any event version, both forward and backward. |
| Forward compatible | Newer schema/tooling can read older data. |
| Backward compatible | Older schema/tooling can read newer data (within the constraints of evolution rules). |
| Breaking schema change | A schema evolution that makes old/new data unreadable (e.g., changing required fields); Canva forbids this and requires a new schema instead. |
| Data migration (historical backfill) | Rewriting stored historical data into a new schema format; expensive at multi-year, multi-billion-event scale. |
| Datumgen | Canva’s custom generator that enforces schema rules and generates TS/Java/SQL + an event catalog from `.proto` sources. |
| TypeScript definitions | Generated typings that make event emission type-safe in the frontend at compile time. |
| Java definitions | Generated classes/structs used by backend services and Java consumers to produce/consume events. |
| SQL definitions | Generated table schemas for Snowflake so the warehouse matches the event schema. |
| Event Catalog | A searchable UI that documents event types, fields, and destinations; key for discovery across 2000+ events. |
| Technical owner | The engineer accountable for the code that emits the event. |
| Business owner | The data scientist (typically) accountable for event meaning and analytic usefulness. |
| WebView | A native app container that runs web code; Canva runs the shared analytics client library inside it. |
| Collection endpoint | The server API that receives events, validates schema, and quickly hands off for async processing. |
| Validation (schema check) | Rejecting/discarding events whose fields don’t match a known schema, before they enter the pipeline. |
| Amazon Kinesis Data Streams (KDS) | AWS streaming service used as the main buffer/transport between pipeline stages. |
| KDS shard | A unit of parallelism/throughput in KDS; has a hard 1 MB/s write throughput limit (per shard). |
| Throttling | A service refusing/limiting writes because throughput limits (e.g., per-shard) are exceeded. |
| Tail latency | The slowest requests (e.g., p99/p999), which dominate perceived reliability at high QPS. |
| p99 latency | The latency under which 99% of requests complete; Canva targets p99 < 20 ms at the server endpoint. |
| SQS | AWS queue service; here used as overflow/fallback when KDS is slow or throttled. |
| SNS | AWS pub/sub service; used in the MVP but too expensive at scale. |
| MSK (Managed Kafka) | AWS managed Kafka; evaluated vs KDS for cost/latency/ops. |
| Router | A decoupled component that fans events out to multiple destinations/consumer types without coupling everyone. |
| Ingest-worker | The async worker that enriches/transforms events (geo, device, timestamps) without hurting request latency. |
| Enrichment | Adding derived/lookup fields (e.g., geolocation, device properties) before distribution/warehousing. |
| Timestamp correction | Normalizing/fixing client timestamps to improve data quality and ordering semantics. |
| zstd | A compression algorithm used on event batches to cut KDS payload bytes and cost. |
| Compression ratio | Here, ~10× fewer bytes after compression due to repeated fields across events. |
| Snowflake | The data warehouse used as a primary destination for analytics events. |
| Snowpipe Streaming | Snowflake ingestion mechanism used to stream events into Snowflake tables. |
| At-least-once delivery | Delivery guarantee allowing duplicates; correctness requires idempotent consumers or deduplication. |
| Deduplication | Consumer logic that removes duplicate events (typically using an event ID + time window). |

## TL;DR (5 bullets max)

- **Canva collects ~25B analytics events/day** with **99.999% uptime** by strictly structuring events, collecting them with low-latency ingestion, and distributing them via a decoupled router.
- **Schemas are Protobuf with “full transitive compatibility”** enforced by **Datumgen**, preventing breaking changes without expensive historical migrations.
- **Kinesis Data Streams (KDS)** replaced **SQS/SNS**, cutting costs **~20×**; **batching + zstd** compression yields **~10×** smaller payloads and saves **~$600K/year**.
- **SQS is kept as an overflow + failover path** to protect server **p99 < 20 ms** despite KDS tail latency and per-shard throttling.
- Delivery is **at-least-once**, so **deduplication is a consumer responsibility**.

## 1. Prerequisites — concepts you need first

### 1.1 Event schemas vs API schemas (persistence schemas are stricter)

**What it is:** An event schema defines the fields/types of data you store long-term. An API schema defines what you exchange between services “right now”.

**Why it matters here:** Canva treats analytics schemas as **persistence schemas** (stored indefinitely), so compatibility must hold for years, not weeks.

**How it works (tiny example):** Suppose you store `PageVisited(page_name, is_iframe_embedded)` forever. If you later rename `page_name` or make it required when it used to be optional, old records become unreadable or ambiguous. Avoiding that means you either never break the schema, or you pay for a full historical rewrite.

### 1.2 Protobuf compatibility and “transitive” evolution rules

**What it is:** Protobuf supports evolving messages by adding new optional fields with new field numbers, so old readers can ignore unknown fields.

**Why it matters here:** Canva requires **transitive** compatibility: any version of schema must deserialize any version of data (old↔new), even years apart.

**How it works (tiny example):** If v1 has field `1: page_name`, v2 can add `2: is_iframe_embedded` as optional. Old readers (v1) ignore field 2. New readers (v2) default field 2 when reading old data. But if v2 reuses a field number for a different meaning, you silently corrupt interpretation—hence strict enforcement.

### 1.3 Streaming throughput units: shards, partitions, and hot keys

**What it is:** Stream systems scale by splitting traffic into parallel lanes (KDS **shards**, Kafka **partitions**). Each lane has a throughput limit.

**Why it matters here:** Canva highlights a hard KDS write limit of **1 MB/s per shard**, which can cause throttling if too many writes map to one shard.

**How it works (tiny example):** If each shard can ingest 1 MB/s and you produce 10 MB/s, you need at least 10 shards (and a shard key strategy) or you’ll see throttling on the overloaded shards.

### 1.4 Tail latency and why p99 dominates user experience

**What it is:** Tail latency is the slowest fraction of requests (p99, p999). It often comes from queueing, throttling, retries, or downstream slowness.

**Why it matters here:** Canva’s server endpoint needs low p99, so it cannot block on slow KDS writes (tail > 500 ms).

**How it works (tiny example):** If KDS average is 7 ms but 1% of writes take 500 ms, then a synchronous write would make your endpoint’s p99 ~500 ms. Avoiding that requires async handoff, timeouts, or overflow buffering.

### 1.5 At-least-once delivery and consumer deduplication

**What it is:** At-least-once means a message may be delivered multiple times, but should not be lost after acknowledgement.

**Why it matters here:** Canva explicitly provides at-least-once (200 OK implies eventual delivery), so duplicates are expected and must be handled.

**How it works (tiny example):** If an event write succeeds but the acknowledgement is lost, the producer retries, creating a duplicate. A consumer can dedup by keeping a cache of recently seen `event_id`s for a time window.

### 1.6 Batching + compression tradeoffs

**What it is:** Combining many events into one compressed blob reduces bytes (cost), but introduces batch latency and failure blast radius.

**Why it matters here:** Canva batches “a few hundred events” and compresses with zstd to cut KDS cost and throughput.

**How it works (tiny example):** If 300 events average 400 bytes each (120 KB) compress to 12 KB (10×), you reduce stream throughput by ~108 KB per batch. But you might add up to ~100 ms batch latency (per Canva’s estimate).

## 2. The problem

📄 From the source: Canva needs product analytics data for experiments, internal analysis, and user-facing features. That demands:

- **High scale:** 25B events/day (800B/month).
- **High availability:** 99.999% uptime.
- **High data quality:** event schemas must be well-defined and discoverable.
- **Low ingestion latency:** the collection endpoint must be fast (p99 < 20 ms).
- **Low cost + low ops burden:** the team wants a solution that doesn’t require constant tuning.
- **Many downstream consumers:** different teams/tools need the data in different places.

📄 From the source: The early MVP architecture used SQS/SNS because it was easy and resilient. It “worked”, but the bill was unsustainable: SQS/SNS was ~80% of service cost.

📄 From the source: They also faced a classic streaming tension:

- The fastest path is to validate and accept events immediately.
- Enrichment needs more work and dependencies (geo/device lookups, timestamp corrections).
- Distribution must not be coupled such that one slow consumer hurts all others.

## 3. The solution at a glance

```mermaid
flowchart LR
  subgraph Clients["Clients (web, mobile, desktop)"]
    CL["Analytics client (shared TS core in WebView)"]
  end

  subgraph Collect["Collect (fast accept + async processing)"]
    SRV["Collection endpoint (server)\n- validate schema\n- ack fast"]
    KDS1["Kinesis Data Stream (raw)"]
    INW["Ingest-worker\n(enrich + transform)"]
    KDS2["Kinesis Data Stream (enriched)"]
  end

  subgraph Distribute["Distribute (fan-out)"]
    RTR["Router\n(config-driven consumers)"]
    SNF["Snowflake\n(Snowpipe Streaming)"]
    OTH["Other consumers\n(not detailed in source)"]
  end

  subgraph Overflow["Overflow / failover"]
    SQS["SQS overflow queue"]
  end

  CL --> SRV
  SRV -->|"write (normal)"| KDS1
  SRV -->|"write (overflow)"| SQS
  KDS1 --> INW --> KDS2 --> RTR
  RTR --> SNF
  RTR --> OTH
  SQS -->|"drain into pipeline\n(mode switch / replay)"| INW
```

📄 From the source: In short, Canva enforces strict schemas (Datumgen), accepts events quickly at a server endpoint, uses KDS for streaming between stages, enriches events asynchronously in a worker, and routes the enriched stream to many consumers (including Snowflake). To protect p99 latency and handle KDS tail/throttling, the server can overflow to SQS.

## 4. How it works — step by step

We’ll trace one concrete running example: a user opens the Canva editor in a mobile app embedded webview.

### 4.1 Running example: `page_visited`

📄 From the source: The blog shows an example Protobuf schema for a page visit event. We’ll use a simplified version consistent with the snippet:

- `event_type = "page_visited"`
- `page_name` (string)
- `is_iframe_embedded` (bool)

💭 Assumption / hypothetical: The emitted event also carries standard envelope fields (e.g., `event_id`, `user_id`, client timestamp) even if they are not shown in the snippet. This is typical for analytics pipelines and needed to reason about deduplication and routing.

Example event (conceptual):

| Field | Value |
|---|---|
| event_type | `page_visited` |
| page_name | `editor` |
| is_iframe_embedded | `true` |
| event_id | `01J2...` |
| user_id | `u_123` |
| client_ts | `2024-07-10T12:34:56.789Z` |

### 4.2 Numbered end-to-end flow

1. **Client chooses the schema definition.** Datumgen-generated TS types ensure the client can only emit known fields (compile-time).
2. **Client batches events.** The client library (or a shared emission layer) accumulates “a few hundred” events per batch.
3. **Client sends to server endpoint.** The collection endpoint is the “front door”.
4. **Server validates schema.** Invalid schema events are discarded (not allowed into the pipeline).
5. **Server writes to KDS (normal path).** Valid events are written asynchronously to the “raw” KDS stream.
6. **Server falls back to SQS (overflow).** If KDS throttles or is too slow (tail latency), the server writes the event batch to SQS instead.
7. **Ingest-worker reads from stream (and overflow).** The ingest-worker consumes events, performs enrichment (geo/device) and timestamp correction.
8. **Ingest-worker forwards to enriched KDS.** Post-enrichment events go into a second KDS stream.
9. **Router consumes enriched stream.** Router reads from KDS2 and fans out to configured consumers.
10. **Snowflake ingestion.** Router delivers event types into Snowflake via Snowpipe Streaming.
11. **Consumers deduplicate as needed.** Because delivery is at-least-once, downstream systems dedup if duplicates matter.

### 4.3 Sequence diagram (happy path + overflow)

```mermaid
sequenceDiagram
  participant C as Client (TS core)
  participant S as Collection server
  participant K as KDS (raw stream)
  participant Q as SQS (overflow)
  participant W as Ingest-worker
  participant E as KDS (enriched stream)
  participant R as Router
  participant F as Snowflake

  C->>S: POST /events (batched payload)
  S->>S: Validate payload vs schema
  alt KDS write fast enough
    S->>K: PutRecords (batch, maybe zstd)
    S-->>C: 200 OK
  else KDS throttled or slow
    S->>Q: SendMessage (batch)
    S-->>C: 200 OK
  end

  K->>W: Consume records
  Q->>W: Consume overflow messages
  W->>W: Enrich (geo, device), fix timestamps
  W->>E: PutRecords (enriched)
  E->>R: Consume enriched stream
  R->>F: Snowpipe Streaming ingest
```

## 5. Deep dive — internals

### 5.1 Schema lifecycle with Datumgen

In simple terms: **Datumgen turns `.proto` files into enforceable contracts + generated code**, so producers can’t “make up fields” and consumers don’t break when schemas evolve.

📄 From the source: Datumgen is a generator on top of `protoc` that:

- Verifies schema compatibility rules (full transitive compatibility).
- Generates TypeScript, Java, SQL, and an Event Catalog UI.
- Enforces metadata (two owners) and documentation comments.

Recreated “Datumgen” flow from the text:

```mermaid
flowchart TD
  DEV["Engineer edits event schema\n(.proto in repo)"] --> DG["Datumgen (on top of protoc)\n- compatibility checks\n- owner/comment rules"]

  DG --> TS["Generate TypeScript types\n(frontend emission)"]
  DG --> JV["Generate Java classes\n(backend emit + Java consume)"]
  DG --> SQL["Generate SQL schemas\n(Snowflake tables)"]
  DG --> CAT["Generate Event Catalog UI\n(search + documentation)"]
```

🧠 Engineering knowledge: “Full transitive compatibility” is best enforced mechanically. Humans get field-number reuse and required/optional semantics wrong under time pressure. A generator can block merges when a change would make old/new data unreadable.

💭 Assumption / hypothetical: Compatibility checks likely include rules like “never reuse a field number”, “never change a field type”, “never make optional → required”, and “only add new optional fields with new numbers”. The blog doesn’t enumerate specific checks, so treat these as illustrative.

### 5.2 Why persistence schemas force stricter evolution

In simple terms: **APIs can eventually stop supporting old versions; stored data can’t.**

📄 From the source: For service-to-service APIs, you often only keep compatibility long enough for producers/consumers to upgrade. For analytics events stored indefinitely, you need to read “any year” data with “any year” tooling.

Worked example (why breaking changes hurt):

| Time | Schema | Data stored | Tool reading it |
|---|---|---|---|
| 2024 | v1 has `page_name` optional | records may omit it | v1 reader handles missing |
| 2026 | v2 makes `page_name` required | old records don’t have it | v2 reader must choose a fake value or fail |

📄 From the source: Avoiding this at scale prevents expensive full-history migrations.

### 5.3 Client architecture: one shared analytics core

In simple terms: **multiple platforms share one event-emission brain**, so the analytics platform team maintains one codebase rather than N.

📄 From the source: Canva has analytics clients for different platforms, but they all share the same core library:

- Core is written in TypeScript.
- Runs inside a WebView environment.
- Native app surface is minimized to “retrieve information about the device”.

ASCII sketch:

```
Native app (iOS/Android/Desktop)
  ├─ Device APIs (small wrapper)
  └─ WebView
       └─ Analytics client core (TypeScript)
            └─ Emits schema-typed events
```

🧠 Engineering knowledge: This design reduces duplicated logic around batching, retries, compression, and schema enforcement, which are hard to keep consistent across multiple native clients.

### 5.4 Collection endpoint: validate fast, push async

In simple terms: **the server’s job is to accept quickly and reject bad data early.**

📄 From the source: The server endpoint:

- Validates each event against a predefined schema.
- Discards invalid-schema events.
- Sends valid events asynchronously to the ingest-worker through KDS.

Worked validation example (concrete):

📄 From the source: The system discards events with invalid schemas. Here’s what “invalid” can look like in practice.

💭 Assumption / hypothetical: The `page_visited` schema expects fields `page_name` (string) and `is_iframe_embedded` (bool).

| Incoming event payload | Schema check result | Why |
|---|---|---|
| `{ page_name: "editor", is_iframe_embedded: true }` | **ACCEPT** | Field names and types match the schema. |
| `{ pageTitle: "editor", is_iframe_embedded: true }` | **REJECT** | Unknown field name (`pageTitle`) means producers are drifting. |
| `{ page_name: 123, is_iframe_embedded: "yes" }` | **REJECT** | Type mismatch breaks downstream assumptions and warehouse typing. |

Why validate at the edge:

- 📄 From the source: Less downstream cleaning.
- 📄 From the source: Avoid breaking consumers with incompatible schema changes.
- 📄 From the source: Higher confidence for discovery and reuse.

💭 Assumption / hypothetical: The endpoint likely enforces authentication/authorization, rate limits, and basic sanity checks (size limits, required envelope fields). These are common for public-facing collection endpoints, but not stated in the source.

### 5.5 Kinesis Data Streams: shards, cost, and operations

In simple terms: **KDS is a low-ops way to move a huge event stream between components**, with explicit throughput scaling via shards.

📄 From the source: Canva chose KDS over MSK primarily for:

- Better cost (85% reduction vs SQS/SNS, and ~20× cheaper vs their MVP path).
- Lower ops overhead (shard count vs many Kafka knobs).

📄 From the source: KDS operational facts that matter here:

- Average latency around **7 ms** (good).
- Tail latency can exceed **500 ms** (bad for synchronous endpoints).
- Each shard has **1 MB/s write throughput** limit.

Visualizing shard limits (conceptual):

```mermaid
flowchart LR
  P["Producers"] --> S1["Shard 1\n<= 1 MB/s"]
  P --> S2["Shard 2\n<= 1 MB/s"]
  P --> S3["Shard 3\n<= 1 MB/s"]
  S1 --> C["Consumers"]
  S2 --> C
  S3 --> C
```

🧠 Engineering knowledge: In shard/partitioned systems, **hot keys** cause localized overload. Even if total throughput is under limits, one shard can throttle if too many records map to it.

### 5.6 Batching + zstd compression: why it saves real money

In simple terms: **you pay (directly or indirectly) for bytes moved and stored; compression attacks bytes.**

📄 From the source: Canva batches a few hundred events into one record and compresses with zstd:

- Achieves **~10× compression ratio**.
- Costs **~100 ms per batch** to compress and decompress.
- Saves an estimated **$600K/year**.

Worked “bytes math” (with clearly labelled assumptions):

💭 Assumption / hypothetical:

- Average event size uncompressed: 400 bytes
- Batch size: 300 events
- Compression ratio: 10× (from the source)

Then:

- Uncompressed batch size ≈ \(300 \times 400 = 120{,}000\) bytes ≈ 117 KB
- Compressed batch size ≈ \(120{,}000 / 10 = 12{,}000\) bytes ≈ 12 KB

So every batch avoids sending ~105 KB through KDS. At massive scale, this is the difference between “needs hundreds more shards” and “doesn’t”.

One-batch summary table:

| Quantity | Value |
|---|---|
| Events per batch (💭) | 300 |
| Bytes per event (💭) | 400 B |
| Uncompressed bytes | ~120,000 B (~117 KB) |
| Compression ratio (📄) | 10× |
| Compressed bytes | ~12,000 B (~12 KB) |
| Bytes avoided | ~108,000 B (~105 KB) |

Batch timing sketch (why you “pay” ~100 ms):

```
time →

[collect events into batch]----(zstd compress ~100ms)---->[send one record]
        (size-based or timer-based batching)
```

🧠 Engineering knowledge: A key tradeoff is latency. Batching means some events wait in memory until a batch is full or a timer fires. Canva judged ~100 ms per batch acceptable given cost savings.

### 5.7 SQS overflow and failover: protecting the collection SLO

In simple terms: **SQS is used as a “pressure relief valve”** so the server can keep responding quickly even when KDS is slow or throttling.

📄 From the source: The server sends to SQS when:

- A KDS shard throttles writes (1 MB/s limit exceeded).
- The server spends “too much time” waiting for a KDS response (tail latency issue).

Recreated overflow design:

```mermaid
flowchart TD
  SRV["Collection endpoint"] -->|"fast path"| KDS["KDS write"]
  SRV -->|"overflow when throttled or slow"| SQS["SQS queue"]

  KDS --> W["Ingest-worker"]
  SQS --> W

  note1["Goal: keep server p99 < 20 ms"]:::note
  SRV -.-> note1

  classDef note fill:#f6f6f6,stroke:#999,stroke-dasharray: 3 3;
```

📄 From the source: This keeps server p99 < 20 ms while spending < $100/month on SQS.

📄 From the source: It also enables failover: if KDS has an outage/degradation, Canva can route the entire stream to SQS to keep the service running.

🧠 Engineering knowledge: Overflow queues turn “backpressure” (slow downstream) into “buffering” (temporary storage). The correctness risk becomes “do we drain the buffer reliably?” rather than “did we time out and drop events?”

### 5.8 Ingest-worker: enrichment and timestamp correction

In simple terms: **the worker does heavier work so the endpoint stays fast.**

📄 From the source: The ingest-worker:

- Enriches with country-level geolocation.
- Enriches device details.
- Corrects client-generated timestamps.

Table: why each enrichment exists (generalized)

| Enrichment step | Why it helps analytics |
|---|---|
| Geolocation | Enables segmentation (country), compliance constraints, and regional product analysis. |
| Device details | Enables debugging, performance analysis, and platform segmentation. |
| Timestamp correction | Reduces skew from bad device clocks and improves time-based analytics accuracy. |

💭 Assumption / hypothetical: Timestamp correction might include clamping timestamps to server receive time or applying a skew estimate. The exact method isn’t in the blog.

### 5.9 Router: decoupling fan-out from enrichment

In simple terms: **the router prevents one slow consumer from slowing everyone else**, and keeps consumer logic out of the ingest-worker.

📄 From the source: Canva explicitly decouples router from ingest-worker because:

- Different consumer types have different performance and requirements.
- Putting routing in ingest-worker introduces heavy coupling.
- A delay on one consumer could delay all consumers.

📄 From the source: Consumers are declared in repo configuration and deployed with the router.

Config-driven fan-out sketch:

```mermaid
flowchart LR
  E["Enriched stream (KDS2)"] --> R["Router"]
  R -->|"consumer A (high priority)"| A["Destination A"]
  R -->|"consumer B (batchy)"| B["Destination B"]
  R -->|"Snowflake"| S["Snowflake (Snowpipe Streaming)"]
```

🧠 Engineering knowledge: This is a standard pattern: isolate multi-tenant fan-out behind a component that can enforce per-consumer buffering, retries, and rate limits.

### 5.10 Snowflake via Snowpipe Streaming

In simple terms: **Snowflake is the main analytics “landing zone”**, and Snowpipe Streaming is how events get there continuously.

📄 From the source: Canva delivers all event types into Snowflake using Snowpipe Streaming. Most models, dashboards, and analyses depend on this data source.

Worked mapping example (schema → warehouse table):

📄 From the source: Datumgen generates **SQL definitions** for Snowflake, so the warehouse schema stays aligned with event schemas.

💭 Assumption / hypothetical: A simplified Snowflake table for `page_visited` could look like this:

| Event schema field | Snowflake column | Type |
|---|---|---|
| `event_id` | `event_id` | STRING |
| `user_id` | `user_id` | STRING |
| `client_ts` | `client_ts` | TIMESTAMP |
| `page_name` | `page_name` | STRING |
| `is_iframe_embedded` | `is_iframe_embedded` | BOOLEAN |

💭 Assumption / hypothetical: One ingested row might be:

| event_id | user_id | client_ts | page_name | is_iframe_embedded |
|---|---|---|---|---|
| `01J2...` | `u_123` | `2024-07-10 12:34:56.789` | `editor` | `true` |

🧠 Engineering knowledge: Streaming into a warehouse usually means you care about:

- consistent schema mapping (hence generated SQL definitions),
- ingestion throughput,
- ordering and duplication semantics (hence at-least-once + dedup).

### 5.11 At-least-once: where duplicates come from and how to dedup

In simple terms: **retries happen; duplicates are normal; your consumer must be robust.**

📄 From the source: Canva provides at-least-once delivery: if the server responds 200 OK, the event will reach subscribed consumers at least once.

🧠 Engineering knowledge: Typical duplication causes include:

- producer retries after timeouts,
- consumer retries after partial failures,
- replaying stream history,
- failover paths (overflow queue drained later).

Worked dedup approach (conceptual):

💭 Assumption / hypothetical: Each event has a stable `event_id`.

1. Consumer receives event with `event_id = X`.
2. Consumer writes “X processed” into a fast store (or uses a warehouse dedup strategy).
3. If X arrives again within a window, drop it.

Tradeoff: dedup stores cost money. The “right” place to dedup depends on consumer semantics (some analyses tolerate duplicates; others don’t).

## 6. Scaling & performance math

We’ll do rough back-of-the-envelope calculations. Any numbers not stated in the blog are labelled as 💭.

### 6.1 Event rate

📄 From the source: 25 billion events/day.

Compute average events/sec:

\[
\frac{25 \times 10^9}{24 \times 3600} \approx 289{,}351 \text{ events/sec}
\]

So the average rate is ~**290k events/sec**. Peak can be much higher in real systems.

💭 Assumption / hypothetical: Peak could be 3× average (~870k events/sec) during global traffic spikes.

### 6.2 KDS shard throughput and why compression matters

📄 From the source: KDS has a hard per-shard write throughput limit of **1 MB/s**.

If each event were written individually at ~400 bytes (💭), total bytes/sec would be:

- 💭 \(290{,}000 \times 400 \approx 116{,}000{,}000\) bytes/sec ≈ **110 MB/s**
- Required shards (ignoring overhead): ~110 shards

With 10× compression (📄 from the source), the same payload becomes ~11 MB/s, needing ~11 shards.

Takeaway: **compression changes capacity planning by an order of magnitude**.

### 6.3 Latency budget: why overflow is worth the complexity

📄 From the source: KDS tail latency can be > 500 ms, but Canva holds server p99 < 20 ms.

The only way those facts can both be true is if:

- the server is not synchronously waiting for slow KDS writes (it uses async),
- and when KDS is slow/throttled, the system has another acceptance path (SQS overflow).

This is the core “SLO-protection” idea in the design.

### 6.4 What changes at 10× and 100× scale (conceptually)

If event volume grows:

- **10× events/day:** you likely need more shards (or more aggressive compression/batching) and higher parallelism in ingest-worker and router.
- **100× events/day:** “single region” assumptions often break; you may need multi-region ingestion, stronger routing isolation, more careful hot-key mitigation, and cost governance.

💭 Assumption / hypothetical: The blog doesn’t discuss multi-region, so treat these as general scaling expectations rather than Canva’s stated plan.

## 7. Design decisions & alternatives

### 7.1 Streaming backbone: SQS/SNS vs KDS vs MSK (Kafka)

📄 From the source: Canva compared these options (MVP vs two candidates).

| Option | Pros | Cons | When you’d choose it |
|---|---|---|---|
| SQS + SNS | Easy setup, resilient, autoscaling | 📄 Too expensive at Canva’s volume (80% of service cost) | Low-to-medium volume pipelines where simplicity beats cost |
| KDS | 📄 Lowest cost in tests (85% reduction vs SQS/SNS), low ops (mostly shard count), good average latency | 📄 Tail latency can be high, per-shard 1 MB/s limit requires careful scaling | Very high throughput where ops simplicity and cost dominate, and you can engineer around limits |
| MSK (Kafka) | Lower latency (📄 10–20 ms absolute improvement), rich ecosystem | Higher cost than KDS, higher ops complexity (brokers/partitions/disk/memory tuning) | When you need Kafka’s ecosystem/semantics and can invest in operations |

📄 From the source: Canva picked KDS because the small latency win from MSK didn’t outweigh extra maintenance effort and higher price.

### 7.2 Schema language: Protobuf vs JSON/Avro (conceptual)

📄 From the source: Canva chose Protobuf because engineers already used it for microservice contracts and it supports evolvable typed schemas.

🧠 Engineering knowledge:

- JSON is flexible but easy to drift into inconsistent fields and types.
- Avro is common for data pipelines (especially with Kafka) and has schema evolution rules, but would be another toolchain to teach and maintain.

Canva’s key principle is not “Protobuf specifically”, but “**schemas are mandatory and enforced early**”.

### 7.3 Router decoupling vs embedding routing in the worker

📄 From the source: Canva decouples routing from enrichment to avoid heavy coupling and to prevent one consumer’s delays from delaying all.

General rule: if you have many consumers with different SLAs, you need **isolation boundaries**. A router is a clean boundary.

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| KDS shard throttling (1 MB/s limit) | PutRecords errors / throttling metrics | Writes slow/fail on hot shards | 📄 Overflow to SQS, drain later | Better shard keying, more shards, compression, batching |
| KDS high tail latency (>500 ms) | p99/p999 write latency spikes | Server p99 would rise if waiting | 📄 Timeouts + overflow to SQS | Async design, aggressive timeouts, isolate downstream |
| KDS outage/degradation | Cloud health + error rates | Main stream path unavailable | 📄 Redirect entire stream to SQS | Pre-built failover mode, runbooks, load tests |
| SQS backlog grows | Queue depth/age metrics | Increased end-to-end delay | Scale ingest-worker consumers | Capacity planning, alarm on queue age |
| Invalid schema events | Server-side validation failures | Data dropped (by design) | Fix producers; schema corrections | Datumgen types + pre-deploy validation |
| Ingest-worker dependency outage (geo/device lookup) | Error rates, timeouts in enrichment | Enrichment fails or slows | Retry, degrade enrichment (if allowed) | Cache lookups, circuit breakers (conceptual) |
| Router consumer slows | Consumer lag, retries | Other consumers may remain OK if isolated | Backoff per consumer, buffering | Per-consumer isolation and quotas |
| Snowflake ingest issue | Snowpipe errors, lag | Warehouse data delays | Retry/replay from stream | Idempotent ingestion, alerting |
| Duplicate delivery | Dedup rate signals, downstream anomalies | Overcounted metrics if not handled | Dedup in consumer or queries | Standardize event IDs + dedup patterns |

🧠 Engineering knowledge: The main operational work is making sure overflow/failover paths don’t silently become the “primary path” forever, and that replays don’t explode duplicates.

## 9. Critical evaluation

- **Strict transitive compatibility is powerful but costly in flexibility.** You’ll sometimes prefer “new schema type” rather than evolving one, which increases catalog complexity. Canva accepts this to avoid historical migrations.
- **At-least-once shifts burden to consumers.** This is often the right trade at massive scale, but it means every consumer must choose a dedup strategy (or accept approximate counts).
- **Overflow to SQS protects latency but adds a second ingestion mode.** Operating two paths (KDS + SQS) introduces complexity: monitoring, draining semantics, replay behavior, and worst-case duplicate amplification.
- **Batch compression saves money but adds latency and failure blast radius.** If one compressed blob fails, you may replay a “few hundred events” together, potentially spiking duplicates.

💭 Assumption / hypothetical improvements (not stated in source):

- Standardize a global `event_id` and publish a “dedup recipe” for common destinations.
- Add per-tenant or per-event-type isolation in routing if some event types dominate volume.
- Add systematic load testing and chaos tests for KDS degradation + SQS drain behavior.

## 10. Interview angle (Staff / Principal)

### 10.1 How to present this design succinctly

Explain it as three deliberate choices:

1. **Quality at the edge:** strict schemas enforced before ingestion (Datumgen + validation).
2. **Low-latency ingestion:** server endpoint is fast; enrichment is async in a worker; costs are controlled via KDS + compression.
3. **Decoupled distribution:** router isolates consumers; at-least-once semantics are explicit; overflow path protects p99 and enables failover.

### 10.2 Follow-up questions (with model answers)

**Q1: Why is “full transitive compatibility” needed for event schemas?**

<details><summary>Answer</summary>
Because events are stored indefinitely and reprocessed years later. You can’t assume all readers/writers upgrade together. Transitive compatibility ensures any tool version can read any data version without historical migrations.
</details>

**Q2: If KDS is cheaper, why keep SQS at all?**

<details><summary>Answer</summary>
KDS has tail latency and shard throughput throttling. SQS acts as overflow so the server can keep p99 low, and it enables a failover mode if KDS degrades. It’s an SLO-protection buffer, not the primary stream.
</details>

**Q3: How does batching + compression change capacity planning?**

<details><summary>Answer</summary>
KDS capacity is limited per shard by bytes/sec. If you compress 10×, you reduce required shard count roughly 10× for the same event volume, which directly lowers cost and operational burden. The trade is added batching latency and larger replay units.
</details>

**Q4: What are the consequences of at-least-once delivery?**

<details><summary>Answer</summary>
Duplicates are expected. Consumers must implement deduplication (event IDs + window) or build queries that tolerate duplicates. The pipeline optimizes availability and throughput over exactly-once complexity.
</details>

**Q5: Why decouple routing from enrichment?**

<details><summary>Answer</summary>
Because consumers have different SLAs and performance. If routing is inside the enrichment worker, one slow destination can block all deliveries. A router isolates consumers and allows per-consumer retry/backoff policies.
</details>

**Q6: If a shard has a 1 MB/s limit, what could cause localized throttling even when total throughput is OK?**

<details><summary>Answer</summary>
Hot shard keys. If too many records map to the same shard (poor key choice or skewed traffic), that shard throttles while other shards are idle. You need good partitioning (shard keys) and sometimes resharding.
</details>

### 10.3 Common mistakes candidates make

- Treating “average latency” as sufficient while ignoring tail latency and p99 SLOs.
- Saying “exactly-once” without explaining cost/complexity and whether it’s required.
- Ignoring schema lifecycle and the long-term cost of breaking changes on stored data.
- Forgetting that cost is often dominated by **bytes**, not just CPU.

## 11. Key insights & reusable patterns

- **Schema-first analytics**: make data quality a property of the pipeline, not a downstream cleanup job.
- **Async enrichment**: keep ingestion endpoints fast by moving heavy work off the request path.
- **Cost wins from compression**: repeated fields compress extremely well; batching multiplies gains.
- **SLO protection via overflow**: add a cheaper/slower buffer (queue) to protect latency and survive tail events.
- **Decouple fan-out**: route to many destinations in a separate component to avoid coupling and cascading delays.

## 12. Common misconceptions

- “If we use Protobuf, compatibility is automatic.”  
  Compatibility is easy to break (field number reuse, required fields). Canva enforces rules via Datumgen.

- “At-least-once means unreliable.”  
  It’s reliable for durability, but not for uniqueness. You trade “no loss after ack” for “duplicates possible”.

- “Average latency is what matters.”  
  At high scale, p99/p999 dominates user-facing behavior and drives design (overflow, async handoff).

- “Queues are always cheaper than streams.”  
  Canva’s MVP showed the opposite at their volume: SQS/SNS dominated cost, and KDS was far cheaper.

## 13. Revision cheat sheet

- **Scale:** 25B/day (~290k/sec avg), 800B/month, 99.999% uptime (📄).
- **Structure:** Protobuf schemas + **full transitive compatibility**; breaking change → new schema (📄).
- **Enforcement:** Datumgen verifies compatibility and generates TS/Java/SQL + event catalog; two owners + comments required (📄).
- **Collect:** server validates schema and pushes async to KDS; ingest-worker enriches + fixes timestamps (📄).
- **Backbone decision:** SQS/SNS too costly (80% of service); KDS chosen over MSK (cost win, low ops) and cut costs ~20× (📄).
- **Optimization:** batch a few hundred events + zstd → 10× compression, ~100 ms per batch, saves ~$600K/year (📄).
- **SLO protection:** overflow to SQS when KDS slow/throttled → server p99 < 20 ms, SQS < $100/month (📄).
- **Distribute:** decoupled router, config-driven consumers, Snowflake via Snowpipe Streaming (📄).
- **Semantics:** at-least-once; consumers dedup (📄).

## 14. Self-test questions

**1) Why does a persistence schema require stricter compatibility rules than an API schema?**

<details><summary>Answer</summary>
Because stored data must remain readable for years. APIs can deprecate old versions once clients upgrade, but persisted events must remain readable by future tooling without rewriting all history.
</details>

**2) What does “full transitive compatibility” imply for schema evolution?**

<details><summary>Answer</summary>
Any schema version can read any data version, both forward and backward. In practice it forbids changes that would make old/new data ambiguous or unreadable, and often forces “new schema type” for breaking changes.
</details>

**3) Why can KDS tail latency break a synchronous ingestion endpoint?**

<details><summary>Answer</summary>
If even 1% of KDS writes take >500 ms, and the endpoint waits synchronously, the endpoint’s p99 becomes >500 ms. Canva avoids this with async handoff and SQS overflow.
</details>

**4) How does compression reduce streaming cost in a shard-limited system?**

<details><summary>Answer</summary>
Shard limits are bytes/sec. Compressing 10× reduces bytes/sec by ~10×, so you need fewer shards for the same event count, reducing cost and operational overhead.
</details>

**5) What is the main consequence of at-least-once delivery?**

<details><summary>Answer</summary>
Duplicates can occur. Consumers must deduplicate using event IDs or accept approximate results if duplicates are harmless.
</details>

**6) Why is a decoupled router useful when you have many consumer types?**

<details><summary>Answer</summary>
It isolates consumers so one slow destination doesn’t delay others, and it centralizes fan-out policy (priorities, retries, buffering) instead of baking it into the enrichment path.
</details>

**7) What can cause per-shard throttling even if overall KDS capacity seems sufficient?**

<details><summary>Answer</summary>
Hot shard keys that concentrate writes on a subset of shards. You need better key distribution or more shards to reduce per-shard load.
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Title + premise | Pipeline architecture for product analytics event delivery at scale | 📰 intro, §§2–4 |
| Motivation/use cases | A/B tests + personalization/recs + views + activity insights + template usage | 📰 intro |
| Scale + SLO | 25B/day, 800B/month, 99.999% uptime | 📰 intro, TL;DR, §6.1, cheat sheet |
| Mission framing | Team mission split into structure/collect/distribute | 📰 intro, §2 |
| Structure decision | Every collected event must have machine-readable documented schema | 📰 Structure, TL;DR |
| Protobuf choice | Reuse Protobuf language used for microservice contracts | 📰 Structure, Keywords |
| Transitive compatibility rule | Schemas must be forward/backward compatible for any version | 📰 Structure, §1.2 |
| Old data with newer schema | Must process events from old clients with outdated schema | 📰 Structure bullets |
| New data with older schema | Consumers can be out of date or replay history | 📰 Structure bullets |
| Breaking changes forbidden | Only way to break is a new schema | 📰 Structure, §5.2 |
| Why restrictive | Persistence schema needs years of readability; migrations too costly | 📰 Structure, §1.1, §5.2 |
| Datumgen exists | Custom generator on top of `protoc` validates + generates code | 📰 Structure, §5.1 |
| Schemas in repo | Event schemas stored alongside product code | 📰 Structure, §5.1 |
| Datumgen outputs (TS) | TypeScript definitions for frontend compile-time checks | 📰 Structure list, Keywords |
| Datumgen outputs (Java) | Java definitions for backend emit and Java consumers | 📰 Structure list, Keywords |
| Datumgen outputs (SQL) | SQL definitions for Snowflake table schemas | 📰 Structure list, Keywords |
| Datumgen outputs (catalog) | Searchable event catalog UI for discovery | 📰 Structure list, §5.1 |
| Event type count | 2000+ unique event types, more weekly | 📰 Structure, Keywords |
| Owners rule | Each event has technical + business owners | 📰 Structure, Keywords |
| Comments rule | Comments document purpose + fields for catalog and Snowflake | 📰 Structure |
| Benefits of schema enforcement | Less cleaning, avoid breaking consumers, empower discovery | 📰 Structure end, §5.4 |
| High-level collect architecture | Client → server validate → KDS → ingest-worker → KDS → router | 📰 Collect, §3 diagram, §4 |
| Shared client library | All front-end analytics clients share TS core in WebView | 📰 Collect, §5.3 |
| Native device API | Only use native app to retrieve device info | 📰 Collect, §5.3 |
| Server validation | Validate events against predefined schema; discard invalid | 📰 Collect, §4 flow, §5.4 |
| Async handoff | Server sends to ingest-worker asynchronously via KDS | 📰 Collect, §4 flow |
| Ingest-worker tasks | Enrich geo + device, fix timestamps | 📰 Collect, §5.8 |
| Separate worker rationale | Do more work/depend on services without hurting endpoint latency | 📰 Collect, §5.8 |
| Forward to router via KDS | After enrichment, forward to another KDS to router | 📰 Collect, §3 diagram, §4 |
| MVP tech | Early pipeline used SQS/SNS because easy/resilient/autoscale | 📰 Why KDS |
| MVP cost problem | SQS/SNS cost ~80% of total service cost | 📰 Why KDS, §7.1 |
| Options evaluated | Compared MSK and KDS on load tests | 📰 Why KDS, §7.1 |
| Cost result | MSK -40% vs SQS/SNS; KDS -85% vs SQS/SNS | 📰 Why KDS, §7.1 |
| Perf result | MSK latency 30% lower, but only 10–20 ms absolute | 📰 Why KDS, §7.1 |
| Ops result | KDS only needs shard count changes; MSK needs many tunings | 📰 Why KDS, §7.1 |
| Summary choice | Chose KDS; switching reduced cost 20× | 📰 Why KDS, TL;DR, cheat sheet |
| Compression method | Batch a few hundred events + zstd, send compressed record | 📰 Compression, §5.6 |
| Compression ratio | Achieved 10× compression | 📰 Compression, §5.6 |
| CPU time | Compression/decompression ~100 ms per batch | 📰 Compression |
| Cost savings | Compression saved ~$600K/year | 📰 Compression, TL;DR |
| KDS tail latency | Avg ~7 ms but tail > 500 ms | 📰 SQS fallback, Keywords |
| KDS shard limit | Each shard hard limit 1 MB/s write throughput | 📰 SQS fallback, §5.5 |
| Retry hurts endpoint | Waiting/retrying would raise server response time | 📰 SQS fallback, §1.4 |
| Overflow design | Use SQS when throttled or waiting too long | 📰 SQS fallback, §5.7 diagram |
| Endpoint SLO outcome | Kept server p99 < 20 ms, SQS cost < $100/month | 📰 SQS fallback, TL;DR |
| Failover mode | Redirect entire stream to SQS during KDS outage/degradation | 📰 SQS fallback, §8 |
| Router decoupling reason | Many consumer types; avoid coupling; one delay shouldn’t delay all | 📰 Distribute, §5.9 |
| Consumer config | Declare consumers in repo config; deploy with router | 📰 Distribute, §5.9 |
| Snowflake ingestion | Deliver all event types to Snowflake via Snowpipe Streaming | 📰 Distribute, §5.10 |
| Dedup note | At-least-once; duplicates possible; consumers dedup if needed | 📰 Deduplication, §5.11 |
| Acknowledgements | Named reviewers and contributors | Not technically relevant; omitted from explainer narrative |

## References

- Canva Engineering Blog (source): `https://www.canva.dev/blog/engineering/product-analytics-event-collection/`
- Protocol Buffers (overview): `https://protobuf.dev/`
- Amazon Kinesis Data Streams (concepts): `https://docs.aws.amazon.com/streams/latest/dev/introduction.html`
- Zstandard (zstd) compression: `https://github.com/facebook/zstd`
- Snowflake Snowpipe Streaming (product docs): `https://docs.snowflake.com/en/user-guide/data-load-snowpipe-streaming`

