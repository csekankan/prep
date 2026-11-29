# The foundations of Canva’s continuous data platform with Snowpipe Streaming — Explained

> **Source:** [The foundations of Canva’s continuous data platform with Snowpipe Streaming](https://www.canva.dev/blog/engineering/snowpipe-streaming/) · Canva · Jan 6, 2025
> **Concept:** 04-streaming-cdc-and-queues
> **Related sources used:** [Product analytics event collection (local note)](canva-product-analytics-events.md) (mentioned by the source, not available in this workspace snapshot)
> **Access notes:** Source text was provided locally (no live web fetch). Page images were not captured; all diagrams below are recreated from the article’s text.
> **Reading time:** ~40 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: Canva’s Product Analytics Platform serves many internal teams that ask questions about user behavior and feature impact. Over ~5 years, Canva grew from ~60M to **200M+ monthly active users**, and to **4500+ employees**. More users means more events; more teams means more questions; and the combination drives the need to scale analytics.

📄 From the source: The platform uses three “roadmap questions” as a decision filter:
- Bigger questions cost-effectively?
- Questions faster?
- Questions with greater correctness?

📄 From the source: Over time Canva improved schema management (for correctness), changed how they stream data, and improved performance to reduce cost. But one big remaining cost lever was **how they land streaming data into Snowflake**.

📄 From the source: Historically, they used **AWS Data Firehose** to land data into **Amazon S3**. S3 is a great “landing zone” because it lets you aggregate many producers, and it can produce right-sized files for batch consumers. This matters because data platforms often hit the **small files problem** (too many tiny files → expensive + slow metadata/listing + poor downstream scan efficiency).

📄 From the source: Firehose scaled well and still powers many Canva use cases. It offers features like **Dynamic Partitioning** and many destinations.

📄 From the source: The problem is cost. As data volume grew, Firehose cost grew until it was **nearly 50% of platform cost**. One key driver: Firehose billing has a **5 KB minimum record size**. For S3 destination, billing increases in **5 KB increments**. In an earlier post (not included here), they cited **25 billion records/day** throughput; plugging that into the AWS pricing calculator makes it clear why costs balloon.

📄 From the source: The “reduce Firehose cost” phase started with improvements that didn’t require redesigning the whole system:
- They switched from using **Kinesis Data Streams as a source** for Firehose to **Firehose Direct PUT**, which reduced the “landing data” cost by **30%**.
- They note a scaling downside: Firehose Direct PUT didn’t (at the time) auto-scale unless tied to an auto-scaling source; scaling up required a support ticket that could take ~24 hours. That pushes you to invest in monitoring/alerting so you pre-provision capacity. (They also note Firehose later released unannounced auto-scaling for Direct PUT.)

📄 From the source: Next they tried to reduce how much data Firehose processed by compressing/aggregating records before Firehose (something they had experience doing for Kinesis Data Streams). But that introduced downstream complexity: readers of the landed data now had to understand the new format and decompress.

📄 From the source: At that point, they saw two viable options:
- Add compression/aggregation before Firehose.
- Build their own S3 writer (or use open source).

📄 From the source: Then **Snowpipe Streaming** arrived and became the better option.

📄 From the source: Snowpipe Streaming (different from Snowpipe) is a partially managed Snowflake solution for **low-latency ingestion**. Instead of staging files and loading them, it lets you stream rows into Snowflake tables using an API designed for “real-time” sources like Kafka (Snowflake has a Kafka connector) or, at Canva, **Kinesis Data Streams**.

📄 From the source: A key cost win is where the bytes move. With Snowpipe Streaming, “major transfers happen between your host and S3,” and that traffic is “generally free” (within AWS network billing rules). The ingestion path no longer needs “push to aggregation service → S3 files → load into Snowflake”; instead, “write it once.”

📄 From the source: Snowpipe Streaming also provides managed features:
- **Automated compaction** via file migration
- **Exactly-once semantics**
- Ongoing roadmap
- Snowflake engineers handle complex buffering and flushing logic in the client

📄 From the source: The interface is not synchronous. Data is inserted through **channels**, each maintaining an **offset token / checkpoint** representing “the greatest point to which a logical stream has been committed.” The client inserts rows into channels, and the processor polls channels for the **committed offset** to know progress.

📄 From the source: Pricing has two parts:
- **Per-client charge**: **0.01 credits/hour** (about **$0.02/hour** for Snowflake Standard) billed in **1-second increments**. They call it an ~**11% markup** over S3 `PutObject` pricing.
- **Compute cost** to migrate data from intermediate format into Snowflake’s optimized format.

📄 From the source: They found this cost “extremely reasonable,” especially with maximum optimizations. The more interesting part for them was integrating Snowpipe Streaming with **Kinesis Data Streams**, since they don’t use Kafka.

📄 From the source: Integration options:
- Use **Kinesis Client Library (KCL)**.
- Build a custom connector directly against Kinesis APIs.

📄 From the source: Canva chose KCL for pragmatic speed: delivering value sooner mattered more than building the “perfect connector.”

📄 From the source: They also considered Firehose’s Snowflake destination (which uses Snowpipe Streaming) as a quick start. It avoids Firehose’s 5 KB minimum record size. But it is **3× more expensive** than Firehose-to-S3, so it didn’t meet their cost-reduction target.

📄 From the source: The conceptual mapping is neat: Kinesis scales via **shards**; Snowpipe Streaming uses **channels**; so they map **one channel per shard**. Each KCL `RecordProcessor` can poll its channel for the latest checkpoint and then hand that checkpoint to KCL.

📄 From the source: The biggest engineering challenge is **invalidated channels**.

📄 From the source: Why channels get invalidated:
- A channel can be invalidated if the client or Snowflake can’t maintain the delivery guarantee if it advances the offset token.
- If a different client opens a channel, the previous client’s channel is invalidated.

📄 From the source: This “different client opens a channel” happens routinely with KCL due to **shard stealing** (work stealing for load balancing). When a new worker starts, it acquires a shard lease and begins processing, but there’s no coordinated handoff, so **two RecordProcessors can process the same shard simultaneously** during the transition.

📄 From the source: This is especially painful because when **one channel is invalidated on a client, all channels are invalidated**. Reason: the Snowpipe Streaming client compacts multiple channels into blobs. If one channel becomes invalid, the client would need to surgically remove already-processed invalid data from the blob; instead it relies on the caller restarting from the latest committed offset token.

📄 From the source: With a custom connector, restarting from the committed offset is fine: you can move iterators backward and resume at the checkpoint for all channels. But **KCL RecordProcessors only move forward**, and KCL doesn’t provide a mechanism to “rewind” a processor. Implementing their own KCL was possible, but they chose another pragmatic workaround.

📄 From the source: The workaround: **one Snowflake client per shard**, hence per channel. That isolates invalidations so one shard/channel invalidation doesn’t invalidate all channels in a multi-channel client.

📄 From the source: Tradeoffs of one-client-per-shard:
- Higher cost (Snowflake charges per client).
- Performance loss (more threads, duplicated I/O and processing).
- Lower compressibility (smaller batches compress worse).

📄 From the source: Despite the downsides, it improved reliability enough, and the disadvantages “haven’t added up to enough of a reason” to build their own client yet.

📄 From the source: Another KCL mismatch: KCL has no mechanism to remove RecordProcessors when they stop processing records, and no restart mechanism when a shard becomes unhealthy for reasons other than shard stealing. Canva uses a hack: the processor declares itself unhealthy and **drops the lease** via the **LeaseCoordinator**. They say they “generally don’t recommend it” and are discussing it with the Kinesis team.

📄 From the source: To optimize cost, you choose latency vs buffering:
- If you can tolerate higher latency, increase client buffering.
- Their setup uses `MAX_CLIENT_LAG = 5 minutes`. Often they don’t hit it and instead flush when buffers are full.
- They also recommend “thicker clients” (packing more channels per client) to improve compression and reduce per-client charges (they haven’t done this yet).

📄 From the source: Results after 6+ months in production:
- **20.35 PiB** processed
- No significant downtime
- **Time-to-query latency ~10 minutes** (and they want to go faster)
- **45% overall cloud spend reduction**

📄 From the source: This enables “continuous workloads” in Snowflake that run in minutes, not hours, without deploying a separate stream processing system. They mention using Snowflake tools like **triggered tasks, Snowflake Streams, dynamic tables**, etc. They use these tools in a **deduplication pipeline**, which helps respond to data incidents and deliver fresher data.

📄 From the source: Looking forward, they’re interested in **Iceberg**, **schema evolution**, and simpler landing for end users. They expect costs to drop further as Snowflake adds tuning knobs for file migration and the client improves.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Product analytics | Measuring user behavior and feature impact from event data, then enabling internal teams to query/aggregate it. |
| Snowflake | A cloud data warehouse; here it is the destination where analytics data ends up for querying and downstream jobs. |
| AWS Data Firehose | AWS-managed ingestion service; here used to land many small “event” records into S3 for later loading/querying. |
| Amazon S3 | Object storage; here used as the landing zone and intermediate storage for analytics data and (in Snowpipe Streaming) staging/compaction artifacts. |
| Small files problem | Too many small objects/files create overhead (metadata, listing, compaction, query planning) and can raise costs/latency in downstream compute. |
| Dynamic Partitioning (Firehose) | Firehose feature that writes to dynamic S3 prefixes/partitions based on record content; helpful for organizing landed data. |
| Kinesis Data Streams (KDS) | AWS streaming service; here carries analytics events between Java workers and provides shard-based scaling. |
| Shard (Kinesis) | A Kinesis partition for scaling; each shard is processed by one consumer at a time under a lease, and provides ordering within the shard. |
| Kinesis Client Library (KCL) | AWS client framework for building Kinesis consumers; handles leases, scaling, and distributing shard work among workers. |
| RecordProcessor (KCL) | User code unit that processes records for a shard; KCL runs it for each leased shard and manages checkpoints. |
| Lease | KCL’s mechanism for deciding which worker owns which shard at a given moment; leases can be stolen during rebalancing. |
| Shard stealing | KCL load-balancing behavior where a new worker can take a shard lease from an existing worker; can cause two processors to overlap briefly. |
| Firehose Direct PUT | Firehose mode where producers push directly to Firehose instead of reading from a Kinesis stream; Canva used it to cut Firehose costs. |
| Minimum record size (5 KB) | Firehose billing granularity: records are billed as at least 5 KB (and in 5 KB increments) even if actual payloads are smaller. |
| Snowpipe | Snowflake ingestion mechanism that loads data from staged files; contrasted with Snowpipe Streaming, which streams rows without file staging. |
| Snowpipe Streaming | Snowflake low-latency ingestion API; data is written as streamed rows via a client that buffers/flushes and later migrates to Snowflake-optimized storage. |
| Channel (Snowpipe Streaming) | A logical stream within a Snowpipe Streaming client; rows are appended and progress is tracked with an offset token/checkpoint. |
| Offset token / checkpoint | A “how far we’ve committed” marker; used to resume and to coordinate exactly-once progress across failures/restarts. |
| Committed offset | The latest offset token Snowflake reports as durably committed for a channel; the processor polls for it to decide safe progress. |
| Exactly-once semantics | Guarantee that each source record is applied once in the destination table, despite retries or failures (typically by dedup/commit protocols). |
| Buffering | Holding rows in memory (or local staging) before flushing, trading latency for better batching/compression/cost. |
| Flushing | Sending buffered data to the service/storage; often triggered by buffer fullness or time thresholds (like `MAX_CLIENT_LAG`). |
| Compaction | Combining many smaller chunks into fewer larger ones; improves efficiency and reduces overhead downstream. |
| File migration (Snowflake) | Snowflake’s process that converts intermediate/staged ingestion files into Snowflake’s optimized storage format. |
| S3 `PutObject` | The API call that writes an object to S3; Snowpipe Streaming’s per-client pricing is described as a markup over this cost. |
| Credits (Snowflake) | Snowflake’s billing unit; Snowpipe Streaming charges per-client credits plus compute for migration. |
| Client (Snowpipe Streaming) | A logical/physical writer instance registered for streaming ingestion; billed per second and can hold one or more channels. |
| Invalidated channel | A channel state where the client can’t continue guaranteeing correctness; requires resuming from the latest committed offset. |
| “All channels invalidated” behavior | Snowflake client behavior where one invalid channel forces all channels in that client to invalidate due to multi-channel blob compaction. |
| “Thick client” | A design where one client hosts many channels, improving batch size and compression, and reducing per-client billing overhead. |
| `MAX_CLIENT_LAG` | A time-based flush bound; in Canva’s setup it’s 5 minutes, limiting how long data can remain buffered before flush. |
| Time-to-query latency | End-to-end delay from event production to being queryable in Snowflake; Canva reports ~10 minutes. |
| Triggered tasks (Snowflake) | Snowflake tasks that run on triggers/schedules; used for more continuous processing rather than big batch jobs. |
| Snowflake Streams | Snowflake feature for change tracking; mentioned as a building block for continuous pipelines in Snowflake. |
| Dynamic tables (Snowflake) | Snowflake feature for continuously maintained derived tables; used to turn batch pipelines into more incremental ones. |
| Deduplication pipeline | A pipeline stage that removes duplicates / ensures correctness; Canva uses continuous Snowflake tooling for this. |
| Apache Iceberg | An open table format; Canva mentions interest as part of the roadmap for data platform evolution. |
| Schema evolution | Changing event/table schemas over time without breaking ingestion/queries; mentioned as an area of interest going forward. |
| LeaseCoordinator (KCL) | KCL component that manages leases; Canva uses it in a “hack” to drop leases when processors become unhealthy. |

## TL;DR (5 bullets max)

- **Firehose-to-S3 got too expensive** at Canva scale, largely due to **5 KB minimum record billing**; Firehose became ~**50% of platform cost**.
- **Snowpipe Streaming** let Canva **stream rows into Snowflake** with managed buffering/compaction and **exactly-once semantics**, avoiding file staging and reducing spend.
- Integration used **KCL + 1 Snowpipe Streaming channel per Kinesis shard**, but **channel invalidation + shard stealing** broke assumptions.
- Pragmatic fix: **one Snowflake streaming client per shard** to isolate invalidations (higher per-client cost + lower compression, but better reliability).
- After **6+ months**: **20.35 PiB** processed, **~10 min time-to-query**, and **45% overall cloud spend reduction**.

## 1. Prerequisites — concepts you need first

### 1.1 Kinesis shards and ordered streams

**What it is:** Kinesis Data Streams partitions a stream into **shards**. A shard is an append-only ordered log of records.

**Why it matters here:** Canva maps **one Snowpipe Streaming channel per shard**. Ordering and ownership are shard-scoped.

**How it works (tiny example):** 💭 Suppose a stream has 2 shards: `shard-A`, `shard-B`.
- Events with partition key `user_id=42` hash to `shard-A`; `user_id=99` hashes to `shard-B`.
- Within `shard-A`, offsets are totally ordered: offset 1, 2, 3… and consumers see them in order.
- Across shards there is **no global order**; you process shards independently.

### 1.2 KCL leases and shard stealing (rebalancing)

**What it is:** KCL coordinates multiple consumer workers by assigning **leases** (ownership) for each shard. It can rebalance by “stealing” leases.

**Why it matters here:** During a rebalance, **two workers may overlap** briefly on the same shard, which can lead to channel conflicts with Snowpipe Streaming.

**How it works (tiny example):** 💭 Two workers exist, `W1` and `W2`.
- Initially: `W1` holds lease for `shard-A` and `shard-B`.
- `W2` starts. KCL decides to rebalance: `W2` steals lease for `shard-B`.
- For a short window, `W1` might still be running a `RecordProcessor` for `shard-B` while `W2` starts its own for `shard-B`.

### 1.3 Checkpoints / offset tokens (how consumers make progress safely)

**What it is:** A checkpoint is a durable marker of “the last record we can safely consider processed.” In KCL, checkpoints drive at-least-once/“effectively once” processing behavior.

**Why it matters here:** Snowpipe Streaming exposes a **committed offset token** per channel. Canva needs to feed that back to KCL to checkpoint correctly.

**How it works (tiny example):**
- 💭 Your processor reads records with offsets 101–150.
- You only checkpoint after you know they are durably written downstream.
- If you checkpoint at 150 but only 120 were committed downstream, a crash can lead to **data loss** (skipping 121–150 on restart).
- If you checkpoint at 120 when 150 were committed, a restart can cause **duplicates** (replay 121–150), which you must tolerate or dedup.

### 1.4 Snowpipe vs Snowpipe Streaming

**What it is:**
- **Snowpipe** loads staged files into Snowflake (file-based ingestion).
- **Snowpipe Streaming** streams rows using a client with internal buffering/flush and later “migration” into Snowflake’s optimized format.

**Why it matters here:** Canva’s cost + latency goals push them from “files in S3 then load” towards “stream rows once” with managed compaction and exactly-once semantics.

**How it works (tiny example):**
- Snowpipe: write `events_2025-01-06_12-00.parquet` to S3, then instruct Snowflake to load it.
- Snowpipe Streaming: call an API to append rows to a channel, and later those rows become part of the Snowflake table.

### 1.5 The small files problem (why “right-sized files” matter)

**What it is:** Many tiny files are expensive to list, scan, compact, and manage. Query engines and storage layers pay per-file overhead.

**Why it matters here:** Firehose-to-S3 exists partly to create “right-sized” files; Snowpipe Streaming also needs compaction/migration to avoid ingesting endless tiny blobs.

**How it works (tiny example):** 💭 If you create 10 million files/day of 50 KB each:
- Metadata operations (list/stat) explode.
- Downstream scans open too many files.
- Compaction jobs spend most time on overhead rather than data.

### 1.6 Channel invalidation (why you sometimes must “rewind”)

**What it is:** A Snowpipe Streaming **channel** can become invalidated, meaning the client can’t continue guaranteeing correctness if it advances offset tokens. Recovery requires restarting from the latest committed offset.

**Why it matters here:** Canva’s KCL processors can’t move backward, which conflicts with “rewind to committed offset” recovery.

**How it works (tiny example):**
- A channel reports committed offset token \(T=1000\).
- Your code attempted to send rows for 1001–1100, but then the channel becomes invalid.
- The safe recovery is: restart writing from \(T=1000\) (or 1001 depending on semantics) so Snowflake can enforce exactly-once.
- If your consumer framework can’t rewind, you need a workaround.

## 2. The problem

### Requirements (what they needed)

📄 From the source:
- **Cost**: Firehose costs rose with volume; Firehose became nearly **50%** of platform cost.
- **Latency**: They aim to answer questions faster; later they report ~**10 min** time-to-query.
- **Correctness**: They made schema improvements and need ingestion that supports correct pipelines (dedup, incident response).

🧠 Engineering knowledge: In high-volume event pipelines, ingestion cost often dominates when you pay per-record or per-API-call, especially for small events (hundreds of bytes to a few KB). Batching and compression are the main levers.

### Previous architecture (and why it was attractive)

📄 From the source: They used Firehose to land data into S3 as right-sized files. Firehose is serverless and easy.

Recreated from the article’s description:

```mermaid
flowchart LR
  P["Producers (product analytics events)"] --> KDS["Kinesis Data Streams (optional)"]
  KDS --> FH["AWS Data Firehose"]
  P -->|"Direct PUT (later optimization)"| FH
  FH --> S3["Amazon S3 (right-sized files)"]
  S3 --> SF["Snowflake (data platform)"]
```

### Why it broke (cost mechanics)

📄 From the source: Firehose billing has a **5 KB minimum record size**, and S3 destination billing increases in **5 KB increments**. With extremely high record counts (they cite **25B/day** in a prior post), even small per-record charges compound.

🧠 Engineering knowledge: If your average event payload is, say, 0.8 KB, billing at 5 KB is a \( \frac{5}{0.8} \approx 6.25\times \) inflation on the metered bytes. Even with compression downstream, you still pay the ingestion service for the “logical” record size it counts.

### Why a new design was necessary

📄 From the source: Incremental fixes helped (Direct PUT saved **30%**), but they still needed “one major change” to reduce costs: push data to Snowflake more efficiently than Firehose-to-S3.

## 3. The solution at a glance

📄 From the source: Replace Firehose-to-S3 landing for this workload with **Snowpipe Streaming** integrated with **Kinesis Data Streams** via **KCL**.

```mermaid
flowchart LR
  subgraph AWS["AWS"]
    KDS["Kinesis Data Streams"]
    W["Java workers (KCL consumers)"]
    S3["Amazon S3 (Snowpipe Streaming internal staging/compaction)"]
  end

  subgraph Snowflake["Snowflake"]
    SPS["Snowpipe Streaming service"]
    T["Target table (analytics events)"]
    MIG["File migration (to optimized format)"]
  end

  KDS --> W
  W -->|append rows| SPS
  SPS -->|bulk writes| S3
  S3 --> MIG --> T
  W <-->|poll committed offset tokens| SPS
```

One-paragraph explanation:

📄 From the source: Workers read events from Kinesis shards using KCL and write those events as rows through Snowpipe Streaming channels (one channel per shard). Snowpipe Streaming buffers and flushes asynchronously, then migrates intermediate files into Snowflake’s optimized storage. Workers poll committed offsets and checkpoint KCL only when Snowflake commits, preserving correctness while reducing cost.

## 4. How it works — step by step

### Running example: one user action becomes queryable

💭 Assumption / hypothetical: An event producer emits this JSON event (small, < 1 KB):

```json
{
  "event_id": "01JH1...ABC",
  "user_id": "u_42",
  "event_name": "design_exported",
  "ts": "2026-11-29T07:20:00Z",
  "properties": {
    "format": "png",
    "export_ms": 420
  }
}
```

Assume `user_id` partitions the stream so this lands on `shard-A`.

### Numbered ingestion flow (Kinesis → Snowpipe Streaming → Snowflake)

1. **Producer writes event** to Kinesis Data Streams with partition key `user_id=u_42`.
2. **KCL assigns shard lease**: worker `W1` holds the lease for `shard-A`, so it runs `RecordProcessor-A`.
3. **RecordProcessor reads records** in order from `shard-A`.
4. **RecordProcessor sends rows** to Snowpipe Streaming using a **channel** dedicated to `shard-A`.
5. **Snowpipe Streaming buffers and flushes** asynchronously; writes intermediate chunks (conceptually “blobs”) to S3.
6. **Snowflake reports a committed offset token** for the channel once it has durably committed data (exact mechanics are internal; the blog emphasizes “polling the channel”).
7. **RecordProcessor polls committed offset**, then **checkpoints KCL** using that committed offset, so restarts resume safely.
8. **File migration runs** to convert intermediate format into Snowflake’s optimized format; rows become queryable in the destination table.

### Sequence diagram (showing “poll then checkpoint”)

```mermaid
sequenceDiagram
  participant Prod as Producer
  participant KDS as Kinesis shard-A
  participant W as Worker W1 (KCL)
  participant SPS as Snowpipe Streaming
  participant S3 as S3 staging
  participant SF as Snowflake table

  Prod->>KDS: PutRecord(event_id=..., user_id=u_42)
  W->>KDS: GetRecords()
  KDS->>W: records[101..150]
  W->>SPS: AppendRows(channel=shard-A, rows[101..150])
  SPS->>S3: Write buffered blobs (async)
  W->>SPS: PollCommittedOffset(channel=shard-A)
  SPS->>W: committed_offset_token=T150
  W->>W: Checkpoint KCL at T150
  SPS->>SF: Migrate to optimized format (async compute)
```

## 5. Deep dive — internals

### 5.1 Why Firehose got expensive (the “5 KB floor”)

In simple terms: **Firehose billed Canva as if each event were at least 5 KB**, so tiny analytics events were “inflated” for billing, and at billions of events/day that dominates.

📄 From the source: Firehose has a **5 KB minimum record size**, and costs increase in 5 KB increments for S3 destination. Firehose was nearly **50%** of platform cost. Canva previously cited **25B records/day** throughput.

Worked example (cost intuition, not Canva’s exact numbers):

💭 Assumption / hypothetical:
- Average event payload \(= 800\) bytes
- Billing size \(= 5120\) bytes (5 KB floor)
- Daily records \(= 25 \times 10^9\)

Then “billed bytes/day” \( \approx 25e9 \times 5120 \approx 128e12 \) bytes \( \approx 116 \) TiB/day billed, even though “real bytes/day” \( \approx 25e9 \times 800 \approx 20 \) TiB/day.

🧠 Engineering knowledge: The point is not the exact TiB number; it’s that per-record minimums are brutal when records are small and the event count is huge.

### 5.2 The Snowpipe Streaming mental model: channels + async commit

In simple terms: Snowpipe Streaming is like “append rows to a log per shard,” but **commit is asynchronous** and you must **poll** to learn what’s safely committed.

📄 From the source:
- Insertion is managed through **channels**.
- Each channel has an **offset token/checkpoint** tracking the greatest committed point.
- The processor **polls** for committed offset to track progress.
- It’s “not synchronous” because there are buffers/handshakes.

Recreated channel view:

```mermaid
flowchart TD
  RP["RecordProcessor for shard-A"] --> C["Snowpipe Streaming channel (shard-A)"]
  C --> B["Buffered rows (client)"]
  B -->|"flush when full or lag limit"| BL["Blob written to S3 (intermediate)"]
  BL -->|"file migration"| T["Snowflake table (optimized)"]
  C -->|"poll committed offset token"| RP
```

Why the polling matters:

🧠 Engineering knowledge: In asynchronous ingestion, “send” does not mean “durably committed.” If you checkpoint the source too early, you can lose data. If you checkpoint too late, you replay and must deduplicate.

### 5.3 Mapping Kinesis shards to channels (why it fits)

In simple terms: **shards are already the unit of parallelism and ordering in Kinesis**, so making channels match shards keeps the system simple.

📄 From the source: One channel maps to one shard, and the KCL `RecordProcessor` polls the channel and provides that checkpoint to KCL.

Recreated mapping:

```mermaid
flowchart LR
  subgraph KDS["Kinesis Data Streams"]
    A["shard-A"]
    B["shard-B"]
  end

  subgraph Workers["Workers (KCL)"]
    RPA["RecordProcessor-A"]
    RPB["RecordProcessor-B"]
  end

  subgraph SPS["Snowpipe Streaming"]
    CA["channel-A"]
    CB["channel-B"]
  end

  A --> RPA --> CA
  B --> RPB --> CB
  CA -->|"committed offset token"| RPA
  CB -->|"committed offset token"| RPB
```

### 5.4 The core mismatch: KCL shard stealing vs “channel invalidation”

In simple terms: KCL can briefly run **two processors for the same shard**, but Snowpipe Streaming can treat “a different client opens the channel” as a correctness violation and **invalidate**.

📄 From the source:
- When a different client opens a channel, the previous client’s channel is invalidated.
- KCL shard stealing can cause two processors to process simultaneously due to no coordinated handoff.

Recreated scenario (two shards, new worker steals one shard):

```mermaid
sequenceDiagram
  participant W1 as Worker 1
  participant W2 as Worker 2
  participant LC as KCL LeaseCoordinator
  participant SA as Kinesis shard-A
  participant SB as Kinesis shard-B
  participant SPS as Snowpipe Streaming

  W1->>LC: Holds leases for shard-A and shard-B
  W2->>LC: Starts, requests leases
  LC->>W2: Assign lease for shard-B (steal)
  W2->>SB: Start processing shard-B
  W1->>SB: Still processing shard-B (overlap window)
  W2->>SPS: Open channel-B on Client-2
  SPS->>W1: Invalidate channel-B on Client-1
```

The “blast radius” problem:

📄 From the source: When one channel is invalidated on a client, **all channels are invalidated** on that client due to client compaction of channels into blobs. The client relies on the caller restarting from the committed offset.

Why invalidating all channels can be a rational design:

🧠 Engineering knowledge: If a single blob file contains data for multiple channels, and one channel’s state becomes invalid, you’d need to surgically remove/skip that channel’s invalid portion without harming the others. That requires complex metadata and per-channel segmentation within blobs. A simpler design is: declare the entire client’s state invalid and force a restart from known-good committed offsets.

### 5.5 Why a custom connector could recover, but KCL can’t

In simple terms: If your consumer can **rewind** to a checkpoint, channel invalidation is recoverable. KCL processors only move forward.

📄 From the source:
- Custom implementation can move iterators backward and resume at last committed offset.
- KCL `RecordProcessors` only advance forward; no restart mechanism.

Worked example of the “rewind” requirement:

💭 Assumption / hypothetical:
- `RecordProcessor-A` has read records up to offset 10,000 from shard-A.
- It sent rows to Snowpipe Streaming, but channel invalidation happens.
- Snowpipe reports committed offset token is only 9,500.

Recovery needs:
- Restart sending from 9,501 (or replay a window and dedup).
- That requires your Kinesis iterator to reset backwards to 9,501.

KCL limitation:
- If the KCL processor already advanced its internal iterator beyond 9,500, it can’t easily “rewind.”

### 5.6 Canva’s pragmatic workaround: one Snowpipe client per shard

In simple terms: Instead of one client holding many channels, Canva uses **one client per shard**, so an invalidation affects only that shard’s ingestion.

📄 From the source: They instantiate one Snowflake client per shard/channel. Downsides: per-client cost, more threads and duplicated I/O, worse compression. Upside: invalidations no longer take down all channels at once, improving reliability.

Recreated topology:

```mermaid
flowchart LR
  subgraph Worker["One worker process"]
    RPA["RecordProcessor-A"]
    RPB["RecordProcessor-B"]
    CA["Snowpipe client-A (channel-A only)"]
    CB["Snowpipe client-B (channel-B only)"]
  end

  RPA --> CA
  RPB --> CB
  CA --> SF["Snowflake"]
  CB --> SF
```

Tradeoff table (what you gain vs what you lose):

| Choice | Reliability under KCL shard stealing | Per-client cost | Compression efficiency | Operational complexity |
|---|---:|---:|---:|---:|
| One client, many channels (“thick”) | Worse (one invalidation can nuke all) | Lower | Better | Lower |
| One client per shard/channel | Better (blast radius = one shard) | Higher | Worse | Higher |

### 5.7 Handling unhealthy shards: dropping leases via LeaseCoordinator (a “hack”)

In simple terms: When a processor gets stuck in a bad state (not due to shard stealing), Canva forces KCL to move ownership by **dropping the lease**.

📄 From the source: KCL has no mechanism to restart processors when a shard becomes unhealthy for channel reasons. Canva uses LeaseCoordinator to declare unhealthy and drop the lease. They don’t recommend it generally, and are discussing it with the Kinesis team.

🧠 Engineering knowledge: Forcing lease drops is a form of self-eviction. It can restore liveness, but it also risks:
- Creating churn (frequent rebalances).
- Increasing duplicates (replays around checkpoints).
- Causing hot shards to bounce between workers.

Worked example (what the “lease drop” is doing):

💭 Assumption / hypothetical:
- `RecordProcessor-B` is processing `shard-B` and writing to `channel-B`.
- It keeps polling committed offset and it’s stuck at token `T5000` for several minutes, while Kinesis continues to have new records.
- This is not a normal rebalance case (no shard stealing event); it’s a “shard/channel got unhealthy” case.

A “lease drop” recovery sequence looks like this:

```mermaid
sequenceDiagram
  participant W1 as Worker 1
  participant LC as LeaseCoordinator
  participant KDS as Kinesis shard-B
  participant SPS as Snowpipe Streaming
  participant W2 as Worker 2

  W1->>KDS: GetRecords()
  KDS->>W1: records[5001..5200]
  W1->>SPS: AppendRows(channel=shard-B, rows[5001..5200])
  W1->>SPS: PollCommittedOffset(channel=shard-B)
  SPS->>W1: committed_offset_token=T5000 (stuck)
  W1->>LC: Declare unhealthy, drop lease for shard-B
  LC->>W2: Assign lease for shard-B
  W2->>KDS: Start processing shard-B from checkpoint
  W2->>SPS: Open channel-B and resume from committed token
```

### 5.8 Cost model of Snowpipe Streaming (and the two “knobs”)

In simple terms: Snowpipe Streaming cost is **(per-client time) + (migration compute)**, so you optimize by batching more per client and flushing less often (if latency allows).

📄 From the source:
- 0.01 credits/hour per client (billed per second), about $0.02/hour for Standard.
- Compute charged for file migration into optimized format.
- Increase buffering if you don’t need low latency.
- Canva uses `MAX_CLIENT_LAG = 5 minutes`.
- They recommend thicker clients for better compression and fewer clients.

Two knobs, and what they trade:

| Knob | Turn it up | What you get | What you risk |
|---|---|---|---|
| Buffer size / lag (`MAX_CLIENT_LAG`) | Larger buffers, longer max lag | Better compression, fewer flushes, potentially lower migration cost | Higher latency, bigger replay window if failure before commit |
| Channels per client (“thickness”) | More channels per client | Fewer clients billed, better batching | Larger blast radius if invalidation affects all channels in a client |

### 5.9 “Continuous processing units” in Snowflake (minutes not hours)

In simple terms: Once ingestion is fresh (~10 min), you can run incremental transforms inside Snowflake frequently, approximating streaming without running a separate stream processor.

📄 From the source: They are building “more continuous workloads” using Snowflake tools like triggered tasks, Streams, dynamic tables, etc., and apply them in a deduplication pipeline.

Recreated “continuous processing unit” (conceptual):

```mermaid
flowchart LR
  IN["Snowflake table: raw events"] --> DEDUP["Dedup job (tasks + streams)"]
  DEDUP --> CUR["Curated events table"]
  CUR --> MART["Analytics marts / aggregates"]
  MART --> Q["Internal users run queries"]
```

🧠 Engineering knowledge: This is a common “modern warehouse” pattern:
- Keep ingestion simple and reliable.
- Use warehouse-native incremental processing features.
- Accept minutes-level freshness instead of sub-second streaming if it meets product needs.

## 6. Scaling & performance math

### 6.1 Firehose billing inflation (why 5 KB minimum matters at scale)

📄 From the source: Firehose bills with a 5 KB minimum record size and 5 KB increments for S3 destination; Canva previously cited 25B records/day.

💭 Assumption / hypothetical: If your average payload is 1 KB, the billed size per record is 5 KB, so billed bytes are \(5\times\) “real” bytes. If your average payload is 0.5 KB, inflation is \(10\times\).

Key insight:

🧠 Engineering knowledge: Services that bill by “record units” rather than actual bytes create a hard floor on efficiency. Past a certain scale, you must either:
- Aggregate/compress before the billing boundary, or
- Replace the ingestion boundary entirely.

### 6.2 Per-client Snowpipe Streaming cost (order-of-magnitude)

📄 From the source: Snowpipe Streaming charges **0.01 credits/hour/client** billed per second, plus migration compute.

💭 Assumption / hypothetical: Suppose you have 200 shards total, and you run one client per shard (their pragmatic workaround).
- Clients = 200
- Cost per hour = \(200 \times 0.01 = 2\) credits/hour (plus migration compute)

If you instead run “thick clients” with 20 channels per client:
- Clients = \(200 / 20 = 10\)
- Cost per hour = \(10 \times 0.01 = 0.1\) credits/hour

🧠 Engineering knowledge: This is why they recommend thick clients eventually: client count is a first-order multiplier on the time-based charge. But thick clients can increase blast radius for invalidations.

### 6.3 Latency budgeting around ~10 minutes

📄 From the source: They reduced time-to-query latency to ~**10 minutes**.

💭 Assumption / hypothetical: A rough latency budget could look like:
- Up to 5 minutes buffering (`MAX_CLIENT_LAG`)
- 1–3 minutes for flush + S3 write + commit visibility
- 1–5 minutes for file migration and table availability

🧠 Engineering knowledge: The best lever depends on where the “long pole” is:
- If buffering dominates, lower lag at higher cost.
- If migration dominates, increase batch size and file sizes to reduce migration overhead and small-files effects.

### 6.4 What changes at 10× and 100×?

At 10× volume:
- **Firehose-like per-record floors** become even more painful (linearly more records).
- Snowpipe Streaming’s key pressure is likely **migration compute** and **internal buffering/flush throughput**, plus managing more shards/channels.

At 100× volume:
- The design pressure shifts to controlling **shard count** (Kinesis limits, consumer management) and avoiding per-shard overhead.
- “One client per shard” likely becomes too expensive/inefficient → you must solve invalidation blast radius in a thick-client world (or move away from KCL).

(These scale projections are general engineering reasoning; Canva’s exact inflection points are not stated.)

## 7. Design decisions & alternatives

### 7.1 Options Canva considered (from the post)

📄 From the source:
- Compress/aggregate before Firehose (cheaper Firehose usage; adds reader complexity).
- Implement own S3 writer / open source (engineering effort, operational burden).
- Snowpipe Streaming (managed buffering/compaction, exactly-once, low-latency).
- Firehose → Snowflake destination (uses Snowpipe Streaming, no 5 KB minimum, but **3×** cost vs S3 destination).

### 7.2 Comparison table (pragmatic engineering view)

| Option | Best when | Pros | Cons |
|---|---|---|---|
| Firehose → S3 (status quo) | You need simple landing + batch consumers | Managed, right-sized files, easy ops | Costs can explode with small events (5 KB floor), extra hop to Snowflake |
| Firehose Direct PUT → S3 | You can push directly from producers | 📄 30% cost reduction, fewer moving parts | (At the time) scaling friction, still per-record billing floor |
| Compress/aggregate before Firehose | Downstream can handle custom formats | Lower metered bytes, fewer records | More complexity for readers, schema/versioning burden |
| Custom S3 writer | You have strong platform team + need control | Full control over batching/compression | Build + operate ingestion and exactly-once logic yourself |
| Firehose → Snowflake destination | You want quick Snowflake ingestion | No 5 KB min for Snowflake dest | 📄 3× more expensive than S3 dest in their case |
| Kinesis + Snowpipe Streaming (chosen) | You want lower cost + low latency with managed features | Managed compaction, exactly-once, “write once” | Integration complexity (KCL mismatch), client/channel invalidation behavior |

### 7.3 When to choose what (rules of thumb)

🧠 Engineering knowledge:
- Choose **Firehose → S3** when you have primarily batch consumers and costs are acceptable; S3 is a great neutral landing zone.
- Choose **Snowpipe Streaming** when you need faster freshness in Snowflake and want to avoid building your own ingestion correctness layer.
- If you use Kinesis + KCL, plan explicitly for **rebalancing semantics** (overlap windows) and how your sink behaves when multiple writers exist.

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Channel invalidation due to another client opening channel | Snowpipe client errors; committed offset stops advancing | Ingestion for affected shard/client stalls; possible replay needed | Restart channel/client from latest committed offset token | Reduce overlapping writers; isolate clients per shard; build coordinated handoff |
| KCL shard stealing overlap window | KCL logs/metrics (lease transitions); two processors observed | Can trigger channel invalidation; duplicates possible | Allow KCL to reap old processor; ensure checkpoints use committed offsets | Tune worker scaling; add jitter; coordinate handoff if possible |
| “All channels invalidated” in thick client | Spike in invalidation events; multiple shards stop progressing at once | Large blast radius, ingestion outage | Restart whole client; rewind all shards to committed offsets | Avoid thick clients until you can handle rewind; isolate per shard |
| Worker crash mid-buffer | Worker exits; no new commits | Some in-flight buffered rows not committed yet | On restart, replay from last committed offset token | Checkpoint only on committed offset; run workers redundantly |
| Lease drop hack misfires | High lease churn; repeated shard movement | Duplicates, latency spikes, instability | Disable self-eviction; manual intervention | Add circuit breakers, backoff, and clear unhealthy criteria |
| Migration compute overload | Snowflake compute metrics; increased time-to-query | Fresher ingestion but slower queryability | Scale warehouse/resources; increase batching | Larger files via buffering/thick clients; avoid small blobs |
| S3/network transient errors | Client retries; error rates | Lag increases; potential invalidations | Retry with backoff; restart client if needed | Good retry policy; alerting on lag and commit stalling |

📄 From the source: Canva emphasizes monitoring/alerting for Firehose Direct PUT provisioning and uses operational workarounds (LeaseCoordinator) for KCL limitations.

## 9. Critical evaluation

### Strengths

- 📄 **Large cost win** (45% overall cloud spend reduction) with better freshness (~10 minutes).
- 📄 Uses **managed ingestion semantics** (exactly-once, compaction/file migration) instead of building them from scratch.
- 🧠 Keeps the model simple: shard ↔ channel mapping aligns ordering/ownership boundaries.

### Weaknesses / risks

- 🧠 The KCL integration is “impedance mismatched”: KCL tolerates overlap and assumes you can manage duplicates/restarts; Snowpipe Streaming enforces stricter channel ownership semantics via invalidation.
- 📄 One-client-per-shard improves reliability but pushes up:
  - cost (per-client billing),
  - resource usage (threads, I/O),
  - and reduces compression efficiency.

### Hidden assumptions

- 💭 Assumption / hypothetical: The “overlap window” in KCL is frequent enough to matter; if it is rare, a thick client might be acceptable with guardrails.
- 💭 Assumption / hypothetical: Migration compute cost scales strongly with small files/blobs; if it doesn’t, buffering/thickness matters less.

### Improvements to consider (beyond the post)

🧠 Engineering knowledge:
- Add a “handoff barrier”: ensure only one writer opens a channel for a shard at a time (e.g., coordinate channel ownership with the same lease store KCL uses).
- If Snowpipe client supports it, isolate channels within a client so one invalidation doesn’t poison all channels (more complex, but removes the blast radius).
- Consider a custom consumer framework (or modified KCL) that can **rewind** to committed offsets cleanly on invalidation.

## 10. Interview angle (Staff / Principal)

### How to present this design

Frame it as a cost-and-correctness re-architecture of ingestion:
- Start from the “unit economics”: per-record billing floors at billions/day.
- Show why “right-sized files in S3” is good for batch, but not cost-optimal for loading into Snowflake at this scale.
- Explain Snowpipe Streaming’s async commit model and why offset tokens are central.
- Call out the integration mismatch: KCL shard stealing vs channel invalidation, and how you limit blast radius.
- Close with measurable outcomes: 20.35 PiB, ~10 min time-to-query, 45% spend reduction.

### Follow-up questions (with model answers)

1) **How do you ensure exactly-once from Kinesis to Snowflake?**
<details><summary>Answer</summary>
Use the sink’s committed offset token as the only source of truth for checkpointing. Process records, append rows, then poll Snowpipe Streaming for committed offset and checkpoint KCL only up to that committed point. On restart, resume from last committed token, accepting replay within the uncommitted window.
</details>

2) **Why is shard stealing a problem if you can deduplicate by event_id?**
<details><summary>Answer</summary>
Dedup can address duplicates, but the issue described is channel invalidation: opening a channel from a second client can invalidate the first client’s channels, stalling ingestion. Even perfect dedup doesn’t solve “writer ownership” conflicts and the client’s internal compaction behavior.
</details>

3) **What’s the main cost lever in Snowpipe Streaming?**
<details><summary>Answer</summary>
From the post, cost is per-client time plus migration compute. So the levers are (a) reduce client count (thicker clients) and (b) increase batch sizes via buffering to reduce small-blob overhead and migration cost, trading off latency and blast radius.
</details>

4) **Why not just use Firehose’s Snowflake destination?**
<details><summary>Answer</summary>
The post says it avoids the 5 KB minimum record size, but was configured to be 3× more expensive than Firehose-to-S3 in their case. They needed deeper cost reductions than that.
</details>

5) **How would you remove the “LeaseCoordinator lease drop” hack?**
<details><summary>Answer</summary>
Design a restart mechanism for unhealthy processors that is first-class: detect stuck progress, stop the processor cleanly, close the Snowpipe channel/client, and resume from the committed offset token. This likely requires either custom KCL behavior or a wrapper that can reinitialize processors predictably.
</details>

6) **At 100× scale, what breaks first?**
<details><summary>Answer</summary>
Likely per-shard overhead and client count. One client per shard becomes expensive and inefficient; you’d need thicker clients and a better approach to handle invalidations without invalidating all channels, or a consumer framework with rewind/handshake semantics aligned to the sink.
</details>

### Common mistakes

- Treating “send succeeded” as “durably committed” and checkpointing Kinesis too early.
- Ignoring consumer rebalancing behavior (overlap windows) when integrating with sinks that assume single-writer semantics.
- Optimizing only per-client charges while accidentally increasing migration/small-files cost due to tiny flushes.

## 11. Key insights & reusable patterns

- **Unit-economics first:** find hidden “floors” (5 KB minimums, per-request costs) that dominate at scale.
- **Align boundaries:** map source partitions (shards) to sink partitions (channels) to preserve ordering and simplify correctness.
- **Checkpoint on commit, not on send:** always checkpoint using the sink’s committed progress.
- **Control blast radius:** isolate failure domains (one client per shard) before optimizing for efficiency (thick clients).
- **Minutes-level “continuous” can be enough:** you can get most of the value without full stream processing if your SLO is minutes, not seconds.

## 12. Common misconceptions

- “Snowpipe Streaming is just Snowpipe but faster.”  
  It’s a different interface and operational model (channels, async commit, per-client charges, file migration compute).

- “Exactly-once means no duplicates ever.”  
  Exactly-once is a system-level property that depends on how you checkpoint and recover; replays can still happen if you checkpoint conservatively.

- “Rebalancing is a minor detail.”  
  For sinks with strict writer semantics, rebalancing overlap windows can be the primary cause of correctness and availability issues.

## 13. Revision cheat sheet

- **Problem:** Firehose-to-S3 became too expensive due to 5 KB minimum record billing at massive event counts.
- **Change:** Use Kinesis + Snowpipe Streaming to stream rows into Snowflake with managed buffering/compaction.
- **Key mechanism:** Channels expose committed offset tokens; processors must poll and checkpoint only committed progress.
- **Main integration bug:** KCL shard stealing can create overlapping writers → channel invalidation.
- **Workaround:** One Snowpipe client per shard to reduce invalidation blast radius.
- **Results:** 20.35 PiB / 6+ months, ~10 min time-to-query, 45% spend reduction.

## 14. Self-test questions

1) Why does a 5 KB minimum record size matter more as event sizes get smaller?
<details><summary>Answer</summary>
Because metered bytes become dominated by the minimum floor, not the true payload size. At high record counts, you pay for “inflated” bytes, so cost scales with record count more than data volume.
</details>

2) What’s the correctness risk if you checkpoint Kinesis before Snowflake commits?
<details><summary>Answer</summary>
You can lose data: on restart you resume after the checkpoint and skip records that were never durably committed to Snowflake.
</details>

3) What does a Snowpipe Streaming channel’s committed offset token represent?
<details><summary>Answer</summary>
The latest point Snowflake considers durably committed for that logical stream, used to resume safely and to drive exactly-once checkpointing.
</details>

4) Why can KCL shard stealing cause Snowpipe Streaming channel invalidation?
<details><summary>Answer</summary>
Shard stealing can create an overlap where two workers write to the same shard/channel. If the sink treats a second client opening the channel as invalidating the first, the first client’s channel(s) can be invalidated.
</details>

5) What are the tradeoffs of “one client per shard” vs “thick clients”?
<details><summary>Answer</summary>
One client per shard reduces blast radius of invalidations but increases per-client charges and reduces compression efficiency. Thick clients reduce per-client cost and improve batching/compression but can magnify the impact of a single invalidation event.
</details>

6) How can increasing buffering reduce migration/small-file costs?
<details><summary>Answer</summary>
Larger buffers flush less frequently, producing larger intermediate files/blobs. That reduces overhead from many tiny objects and can make downstream file migration/compaction more efficient.
</details>

7) Why did Canva avoid Firehose’s Snowflake destination even though it removes the 5 KB minimum?
<details><summary>Answer</summary>
The post says it was configured to be 3× more expensive than Firehose-to-S3, and they needed deeper cost reduction.
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Title | Foundations of a continuous data platform with Snowpipe Streaming | Title + throughout |
| Intro: prior post | Product analytics role; mentions prior post and “Product analytics event collection” | 📰 + Related sources used |
| Growth numbers | MAUs tripled 60M→200M+; employees 4500+ | 📰 first section |
| Platform roadmap questions | Bigger questions cheaper, faster, more correct | 📰 + TL;DR |
| Incremental improvements | Schema management, stream changes, perf methods; one major change left | 📰 + Problem section |
| Existing landing | Used Firehose to land into S3 | 📰 + §2 + diagram in §2 |
| Why S3 helps | Aggregation and right-sized files; small files problem | 📰 + Prereq §1.5 |
| Firehose strengths | Scales well; Dynamic Partitioning; many destinations | 📰 + Keywords row |
| Cost share | Firehose nearly 50% platform cost | 📰 + TL;DR + §5.1 |
| Firehose billing limit | 5 KB minimum record size; 5 KB increments for S3 destination | 📰 + §5.1 + §6.1 |
| Throughput reference | Previously cited 25B records/day; pricing calculator shows cost | 📰 + §5.1 + scaling math |
| Extra cost notes | Larger than 5 KB not counted; Kinesis source increases costs by 30% | 📰 (noted) + §2 problem framing |
| Reduce cost: Direct PUT | Switched to Firehose Direct PUT; saved 30% | 📰 + TL;DR + §2 |
| Firehose scaling drawback | Direct PUT didn’t auto-scale; support ticket up to 24h; monitoring needed | 📰 + Failure/ops table |
| Note on auto-scaling | Firehose released unannounced auto-scaling for Direct PUT | 📰 |
| Compress before Firehose | Considered aggregation/compression; adds downstream decompression complexity | 📰 + alternatives table |
| Two options list | Compress/aggregate OR own S3 writer/open source | 📰 + §7 |
| Snowpipe Streaming intro | Not Snowpipe; partially managed; low latency; stream rows into tables | 📰 + Prereq §1.4 + §3 |
| Bypass file staging | Streams rows directly, bypassing file staging | 📰 + §3 explanation |
| Real-time sources | Designed for Kafka; Canva uses Kinesis | 📰 + §3 |
| Cost win claim | Major transfers between host and S3 are generally free | 📰 + §3 |
| Rationale | Why push to aggregation then S3 then load, instead write once | 📰 + §3 |
| Managed features | Compaction via file migration, exactly once, roadmap, buffering/flushing handled | 📰 + §5.2 + §5.8 |
| Async interface | Inserting isn’t synchronous; buffers/handshakes required | 📰 + §5.2 |
| Channels + tokens | Channels contain offset token/checkpoint; poll committed offset | 📰 + §4 sequence diagram + §5.2 |
| Pricing split | Per-client charge + migration compute cost | 📰 + §5.8 |
| Per-client price | 0.01 credits/hour, 0.02 USD standard; billed per second; ~11% markup | 📰 + §5.8 |
| Recommendation | Experiment to estimate charges | 📰 + §5.8 (noted) |
| Connector landscape | Snowflake has Kafka connector; Canva doesn’t use Kafka | 📰 |
| Integration options | Use KCL or custom connector | 📰 + §7 |
| Pragmatic choice | Use KCL to deliver value quickly | 📰 + §2/§7 |
| Firehose->Snowflake option | Firehose supports Snowflake destination without 5 KB min, but 3× cost vs S3 | 📰 + TL;DR + §7 |
| Shards ↔ channels | One channel maps to one shard; RecordProcessor polls checkpoint and gives to KCL | 📰 + §5.3 |
| Challenge: invalidations | Invalidated channels; offset token advancement can violate guarantee | 📰 + Prereq §1.6 + §5.4 |
| Invalidation cause | Different client opens channel → previous invalidated | 📰 + §5.4 |
| KCL overlap | Shard stealing and no coordinated handoff cause two processors simultaneously | 📰 + §5.4 + sequence diagram |
| All channels invalidated | One invalidation invalidates all channels on client due to compaction into blobs | 📰 + §5.4 |
| Caller must restart | Client relies on caller restarting from latest committed offset token | 📰 + §5.5 |
| Custom connector OK | Custom implementation can rewind iterator; KCL cannot | 📰 + §5.5 |
| Workaround chosen | One client per shard/channel | 📰 + TL;DR + §5.6 diagram |
| Tradeoffs listed | Higher cost, more threads/IO, less compression; but reliability improved | 📰 + §5.6 table |
| Second invalidation issue | KCL can’t remove processors / restart unhealthy shards | 📰 + §5.7 |
| LeaseCoordinator hack | Drop lease when unhealthy; not recommended; discussing with Kinesis team | 📰 + §5.7 + failures table |
| Optimize section | Choose latency vs buffering; increase buffering if no latency need | 📰 + §5.8 |
| MAX_CLIENT_LAG | Uses 5 minutes; flush often triggered by full buffers | 📰 + §5.8 + scaling latency |
| Thick clients suggestion | Pack more channels per client to optimize compression and per-client cost | 📰 + §5.8 |
| Assumption about small files | Larger files likely reduce migration cost too | 📰 + §5.8 + scaling |
| Production time | Running 6+ months | 📰 + TL;DR |
| Data processed | 20.35 PiB processed | 📰 + TL;DR |
| Downtime | No significant downtime | 📰 |
| Time-to-query | ~10 minutes | 📰 + scaling latency |
| Spend reduction | 45% overall cloud spend reduction | 📰 + TL;DR |
| Future improvements | Expect costs to drop with file migration parameters and client perf | 📰 + critical eval |
| Continuous workloads | Use triggered tasks, Streams, dynamic tables, etc. | 📰 + §5.9 |
| Dedup pipeline | Use Snowflake tools for dedup, incident response, fresher data | 📰 + §5.9 + failures |
| Roadmap interests | Iceberg, schema evolution, simplify landing | 📰 + final paragraphs + keywords |
| Thanks | Team acknowledgements | 📰 (end) |

## References

- Canva Engineering Blog: [The foundations of Canva’s continuous data platform with Snowpipe Streaming](https://www.canva.dev/blog/engineering/snowpipe-streaming/)
