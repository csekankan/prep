# Twitter Sparrow tackles data storage challenges of scale — Explained

> **Source:** [Twitter Sparrow tackles data storage challenges of scale](https://blog.x.com/en/engineering/twitter-sparrow-tackles-data-storage-challenges-of-scale) · X (Twitter) Engineering · 2022-06-28  
> **Related sources used:** [Google Cloud Pub/Sub overview](https://cloud.google.com/pubsub/docs/overview), [Google Cloud Dataflow streaming pipelines](https://cloud.google.com/dataflow/docs/concepts/streaming-pipelines), [Apache Beam programming guide](https://beam.apache.org/documentation/programming-guide/), [Apache Kafka docs](https://kafka.apache.org/documentation/)  
> **Access notes:** Main post accessible via `r.jina.ai` mirror (canonical host blocks some automated fetches). The linked IEEE paper is paywalled in this environment, so I use the blog text + official Beam/Dataflow/PubSub/Kafka docs to explain the omitted internals.  
> **Reading time:** ~50 min · **Level:** Beginner → Advanced

## TL;DR (5 bullets max)

- **📄 From the source:** Twitter Sparrow rebuilt a **batch log ingestion pipeline** into a **streaming-first** pipeline to reduce event availability latency from **hours** to **minutes/seconds**.
- **📄 From the source:** The new architecture is “Streaming Event Aggregator → message queue (Kafka or Pub/Sub) → Streaming Event Processor (Apache Beam on Google Dataflow) → storage (BigQuery, Cloud Storage)”.
- **🧠 Engineering knowledge:** The hard part at Twitter scale isn’t drawing the boxes; it’s **backpressure**, **hot keys**, **late/out-of-order events**, **schema evolution**, and **exactly-once vs at-least-once** semantics across multiple sinks.
- **🧠 Engineering knowledge:** For streaming analytics, the core correctness model is **event time + windows + watermarks + triggers** (Beam/Dataflow), otherwise “real-time” results become silently wrong.
- **🧠 Engineering knowledge:** A safe migration typically requires parallel run, dual writes, validation queries, and replay/backfill paths that keep historical batch jobs working.

## 1. Prerequisites — concepts you need first

- **Batch vs streaming**: batch processes a bounded dataset; streaming processes an unbounded event stream.
- **Message queue / log**: durable buffer between producers and consumers (e.g., Kafka, Pub/Sub).
- **Backpressure**: when consumers can’t keep up, buffers fill and latency grows.
- **Windowing**: group streaming events into finite chunks (e.g., 1-min tumbling windows).
- **Watermark**: a heuristic “we believe all data up to time T has arrived”; defines late data.
- **Exactly-once vs at-least-once**: delivery and processing guarantees under retries/failures.
- **Schema evolution**: adding/removing/changing event fields without breaking consumers.

## 2. The problem

### Context and requirements (functional + non-functional)

- **📄 From the source:** Twitter produces **trillions of events per day** from “tens of thousands of microservices”.
- **📄 From the source:** The existing pipeline was “optimized to support scale on the order of **billions of events per minute**” by batching for throughput, at the cost of **hours of end-to-end latency**.
- **📄 From the source:** New product/data-science needs required **near-real-time insights** (“move at the speed of Twitter”).

### Previous architecture and why it broke

- **📄 From the source:** The prior system was a **batch log ingestion pipeline**; batching reduces overhead but creates latency floors (you can’t consume until the batch closes + is processed).
- **🧠 Engineering knowledge:** At very high volume, batch pipelines often introduce multiple “latency accumulators”:
  - log shippers flush every \(N\) MB or \(T\) seconds
  - aggregators compact/merge batches
  - processors run periodic jobs (cron/airflow)
  - sinks ingest in bulk load jobs
  - downstream tables become queryable only after commit

### Why the new solution is necessary

- **📄 From the source:** To answer questions “that couldn’t even be considered previously” (near-real-time behavior analysis), Twitter needed a streaming pipeline that delivers data within seconds/minutes.

## 3. The solution at a glance

```mermaid
flowchart LR
  subgraph Producers["Event producers"]
    S1["Microservice A"] -->|events| A
    S2["Microservice B"] -->|events| A
    S3["Mobile/Web clients via services"] -->|events| A
  end

  A["Streaming Event Aggregator<br/>(collect, validate, batch lightly)"] --> Q["Message queue<br/>(Kafka or Pub/Sub)"]
  Q --> P["Streaming Event Processor<br/>(Apache Beam on Dataflow)"]
  P --> BQ["Analytics store<br/>(BigQuery)"]
  P --> GCS["Data lake/object store<br/>(Cloud Storage)"]
```

- **📄 From the source:** Sparrow’s conceptual redesign is “streaming-first”: get events into a queue quickly, then process continuously and stream into queryable storage.
- **🧠 Engineering knowledge:** In practice, you still keep a batch path for:
  - **replays/backfills** (late bug fixes, schema changes, ML feature regeneration)
  - **cost efficiency** for long historical scans

## 4. How it works — step by step

### Running example

We’ll trace one user action event:

- **Event type**: `tweet_like`
- **Fields** (simplified): `user_id`, `tweet_id`, `event_ts`, `client`, `country`, `experiment_buckets`

### Step-by-step flow

1. **📄 From the source:** A microservice emits an event for a user action.
2. **📄 From the source:** A **Streaming Event Aggregator** collects events from many services.
3. **📄 From the source:** Aggregator publishes events to a **message queue** (Kafka or Pub/Sub).
4. **📄 From the source:** A **Streaming Event Processor** (Beam on Dataflow) consumes events, applies transformations/format conversions, and streams to downstream stores (BigQuery, Cloud Storage).
5. **🧠 Engineering knowledge:** Queries/dashboards can now read near-real-time data from BigQuery (or incremental files in object storage).

### Sequence diagram

```mermaid
sequenceDiagram
  participant MS as Microservice
  participant AG as Event aggregator
  participant MQ as Queue
  participant DF as Dataflow job
  participant BQ as BigQuery
  participant DL as Data lake

  MS->>AG: Emit user action event
  AG->>MQ: Publish message
  DF->>MQ: Pull/subscribe to messages
  DF->>DF: Validate, enrich, window, transform
  DF->>BQ: Stream rows
  DF->>DL: Write files for replay/backfill
```

## 5. Deep dive — internals

## 5.1 Why streaming pipelines are “harder” than batch

- **📄 From the source:** Streaming gives “low-latency access to fresh data”, while batch is simpler for historical processing; Sparrow needed to support both.
- **🧠 Engineering knowledge:** Streaming correctness is a 3D problem:
  - **event time** (when the user action happened)
  - **processing time** (when it was processed)
  - **arrival time** (when it reached the queue)
  These diverge under retries, mobile offline, network partitions, and regional failover.

## 5.2 Queue choice: Kafka vs Pub/Sub (why the blog mentions both)

- **📄 From the source:** The aggregator can publish to “a message queue like Kafka or Google Pub/Sub.”
- **🧠 Engineering knowledge (high level):**
  - **Kafka**: partitioned log; ordering within a partition; consumer groups; retention-based replay.
  - **Pub/Sub**: managed service; per-message leasing/ack; high fanout; different ordering/replay model.
- **🧠 Engineering knowledge:** At “billions/minute” scale, the key is not “which is better”, but:
  - partition/keying strategy (Kafka) vs per-message parallelism (Pub/Sub)
  - replay semantics and retention costs
  - quotas and operational controls for spikes

## 5.3 Beam/Dataflow streaming model: windows, watermarks, triggers

- **🧠 Engineering knowledge:** Beam is the programming model; Dataflow is a runner that executes it.
- **🧠 Engineering knowledge:** For unbounded streams, you aggregate with:
  - **windows** (fixed/sliding/session)
  - **watermarks** (progress estimator)
  - **triggers** (when to emit partial/final results)
- **📄 From related docs:** Dataflow describes that unbounded collections require windows/watermarks/triggers, and that late data can arrive after watermark progress. (See Dataflow streaming concepts.)

**Worked example (windowing with late data):**

- **💭 Assumption / hypothetical:** You compute “likes per minute” per country with 1-minute fixed windows.
- You choose:
  - window = \([t, t+60s)\)
  - trigger = emit when watermark passes window end, plus early firings every 10s
  - allowed lateness = 5 minutes
- If a mobile client replays offline likes later, those events arrive late. With allowed lateness, you update aggregates instead of silently dropping them.

## 5.4 Transformations and format conversions (what “event processor” usually does)

- **📄 From the source:** The processor “applies transformations or format conversions”.
- **🧠 Engineering knowledge:** In log pipelines this typically includes:
  - schema validation (required fields, types)
  - normalization (IDs, timestamps, enums)
  - enrichment joins (geo lookup, experiment metadata)
  - privacy filters / PII removal
  - routing to multiple sinks (analytics vs long-term storage)

## 5.5 Multi-sink writes: BigQuery + Cloud Storage

- **📄 From the source:** Events stream into “downstream storage systems, such as Google BigQuery and Google Cloud Storage.”
- **🧠 Engineering knowledge:** Writing to two sinks raises consistency questions:
  - Does BigQuery reflect exactly the same set of events as the data lake?
  - What happens if one sink write succeeds and the other fails?
  - How do you make replays idempotent?

**A common pattern (🧠):**

- Treat the queue as at-least-once.
- Assign a stable `event_id` (or derive from producer + offset).
- Make sink writes idempotent:
  - BigQuery: dedupe on `event_id` in downstream tables or use merge jobs.
  - Data lake: write immutable files and maintain a manifest/compaction job.

## 5.6 Migration shape (what you need, even if the blog doesn’t spell it out)

- **📄 From the source:** Sparrow migrated to a streaming event pipeline and kept support for historical/batch processing use cases.
- **🧠 Engineering knowledge:** That usually implies:
  - **dual publishing** during migration
  - **validation queries** comparing old vs new outputs by time window
  - **replay/backfill** capability for correctness fixes
  - **schema registry / compatibility policy**

## 6. Scaling & performance math

### 6.1 Throughput math (order-of-magnitude)

- **📄 From the source:** Prior system scaled to “billions of events per minute”.
- **💭 Assumption / hypothetical:** \(1\) billion events/min \(\approx 16.7\) million events/sec.
- **💭 Assumption / hypothetical:** If the average event payload is 500 bytes after compression on the wire:
  - ingress bandwidth \(\approx 16.7M * 500 \approx 8.3\) GB/s
  - per day \(\approx 8.3 * 86400 \approx 717,000\) GB/day \(\approx 717\) TB/day
- **🧠 Engineering knowledge:** Even if these numbers are off by 2–5×, the key scaling constraints are:
  - network egress/ingress quotas
  - queue retention storage cost
  - streaming runner autoscaling + shuffle/state backend capacity
  - sink write quotas (BigQuery streaming/ingest limits)

### 6.2 Latency budget breakdown (why “hours → seconds” is plausible)

- **🧠 Engineering knowledge:** Batch pipelines often add:
  - flush interval (seconds–minutes)
  - job scheduling + batching (minutes)
  - bulk load commit windows (minutes)
  Multiply across stages and “hours” is common.
- **📄 From the source:** Streaming-first removes those “wait for batch boundaries” components, so the remaining latency is dominated by queue transit + processing + sink commit.

## 7. Design decisions & alternatives

| Decision | Chosen in Sparrow | Alternatives | Tradeoffs |
| --- | --- | --- | --- |
| Pipeline mode | Streaming-first + still support batch | Pure batch, pure streaming | Batch is cheaper for history; streaming required for freshness |
| Queue | Kafka or Pub/Sub | Pulsar, Kinesis, custom log | Ops model, ordering, replay, quotas |
| Processing model | Beam on Dataflow | Flink, Spark Structured Streaming, Storm | Semantics (event time), operational complexity, managed vs self-run |
| Storage | BigQuery + Cloud Storage | Bigtable, Druid, ClickHouse, Snowflake | Latency, cost, query model, ingestion limits |

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
| --- | --- | --- | --- | --- |
| Consumer lag/backpressure | Queue depth, age-of-oldest-message | Latency grows, “real-time” dashboards stale | Autoscale workers; shed load; throttle publishers | Capacity planning; per-tenant quotas; backpressure-aware SDKs |
| Hot key / skew | Per-key throughput metrics | One worker overloaded, pipeline stalls | Re-keying; add salting; redesign aggregation | Choose keys carefully; two-stage combine |
| Late/out-of-order events | Watermark lag, late data counters | Wrong aggregates if dropped | Allow lateness; replay and correct | Proper event-time semantics; idempotent updates |
| Duplicate delivery | Dedup rate metrics | Double counts | Dedupe by event_id; periodic compaction | Idempotent sinks; stable IDs |
| Schema break | Parser error rate, DLQ growth | Data loss or pipeline stop | Roll back schema; replay DLQ | Schema registry + compatibility checks |
| Sink quota throttling | BigQuery/Dataflow error logs | Increased retries and lag | Backoff; reroute to DLQ; buffer in lake | Rate limits; batching; staged writes |
| Region outage | Multi-region monitoring | Pipeline down | Fail over; replay from retention | Multi-region queue + runner; DR playbooks |

## 9. Critical evaluation

- **Strengths**
  - **📄 From the source:** Clear focus on removing the batch-latency floor to unlock new real-time use cases.
  - Uses industry-standard building blocks (queue + Beam/Dataflow + analytic store).
- **Weaknesses / missing details in the public post**
  - The post is light on the “hard parts”: consistency semantics, exactly-once boundaries, replay design, and BigQuery ingestion strategy.
  - “Kafka or Pub/Sub” hides very different operational and ordering models.
- **Improvements (💭)**
  - Publish a technical follow-up: replay strategy, dedupe/idempotency, and BigQuery sink details (streaming inserts vs batch loads).

## 10. Interview angle (Staff / Principal)

### How to present this design in an interview

- Frame it as a **latency vs throughput** redesign: remove “batch boundary” waiting time.
- Identify the **non-functional requirements**: data correctness, replayability, cost, privacy, and multi-tenancy.
- Explain the **streaming semantics**: event time, windowing, watermarks, triggers.
- Close with **operational plan**: quotas/backpressure, DLQs, schema governance, migration/validation.

### Follow-up questions with model answers

- **Q: Where do you enforce exactly-once?**  
  **A:** Usually you can’t make the whole end-to-end path exactly-once across multiple sinks; you aim for at-least-once transport + idempotent processing/writes, with dedupe keys and replay support.

- **Q: What’s the main bottleneck at “billions/minute”?**  
  **A:** Often the sink quotas and shuffle/state backends, not the queue. Hot keys and skew are the silent killers.

- **Q: How do you validate migration correctness?**  
  **A:** Dual publish/consume, compare aggregates per window, validate by sampling raw event IDs, then cut over gradually with rollback.

### Common mistakes

- Treating streaming as “just smaller batches” and ignoring watermarks/late data.
- Relying on “exactly-once” marketing without defining the boundary and failure semantics.
- No replay plan (you will need it).

## 11. Key insights & reusable patterns

- Replace “batch boundary” latency with continuous processing.
- Decouple producers/consumers with a durable queue.
- Use event-time semantics for correctness under real-world delays.
- Make everything replayable and idempotent.

## 12. Common misconceptions

- **“Streaming means no batching.”** In practice you still micro-batch internally for efficiency; the difference is you don’t wait minutes/hours to start.
- **“Managed cloud means no scaling work.”** At Twitter scale you still hit quotas/limits and must design around them.

## 13. Revision cheat sheet

- **Old**: batched log ingestion → hours of latency  
- **New**: aggregator → queue (Kafka/PubSub) → Beam/Dataflow streaming → BigQuery/GCS
- **Streaming correctness**: windows + watermarks + triggers + lateness
- **Ops**: lag/backpressure, hot keys, schema, duplicates, sink quotas, replay

## 14. Self-test questions

<details><summary>Why does batching often produce “hours” of end-to-end latency even if each step is efficient?</summary>
Because multiple stages wait for batch close + scheduling/commit boundaries. Each boundary adds a fixed delay; chained together they easily compound into hours.</details>

<details><summary>What’s the difference between event time and processing time, and why does it matter?</summary>
Event time is when the user action happened; processing time is when the pipeline processed it. Under retries/offline clients/outages, events arrive late, so event-time windowing + watermarks are required to compute correct aggregates.</details>

<details><summary>How do you avoid double-counting when the queue is at-least-once?</summary>
Use stable event IDs and make processing/sink writes idempotent (dedupe in BigQuery tables, immutable data-lake files + compaction), then support replay.</details>

## References

- X (Twitter) Engineering: [Twitter Sparrow tackles data storage challenges of scale](https://blog.x.com/en/engineering/twitter-sparrow-tackles-data-storage-challenges-of-scale)
- Google Cloud: [Pub/Sub overview](https://cloud.google.com/pubsub/docs/overview)
- Google Cloud: [Dataflow streaming pipelines](https://cloud.google.com/dataflow/docs/concepts/streaming-pipelines)
- Apache Beam: [Programming guide](https://beam.apache.org/documentation/programming-guide/)
- Apache Kafka: [Documentation](https://kafka.apache.org/documentation/)
