# Uber Real-Time Exactly-Once Ad Event Processing — Explained

> **Source:** [Real-Time Exactly-Once Ad Event Processing with Apache Flink, Kafka, and Pinot](https://www.uber.com/in/en/blog/real-time-exactly-once-ad-event-processing/) · Uber Engineering · September 23, 2021  
> **Related sources used:**  
> - Kafka: [Producer configs (transactional.id)](https://kafka.apache.org/43/configuration/producer-configs/), [Consumer configs (isolation.level)](https://kafka.apache.org/43/configuration/consumer-configs/), [KafkaProducer javadoc (idempotent + transactional producer)](https://kafka.apache.org/44/javadoc/org/apache/kafka/clients/producer/KafkaProducer.html), [KIP-98 (transaction markers, read_committed)](https://cwiki.apache.org/confluence/spaces/KAFKA/pages/66854913/KIP-98+-+Exactly+Once+Delivery+and+Transactional+Messaging), [Transaction protocol (epochs; Kafka 4.0+)](https://kafka.apache.org/43/operations/transaction-protocol/)  
> - Flink: [Stateful stream processing (barriers, Chandy–Lamport)](https://nightlies.apache.org/flink/flink-docs-stable/docs/concepts/stateful-stream-processing/), [Fault tolerance (state backends)](https://nightlies.apache.org/flink/flink-docs-stable/docs/learn-flink/fault_tolerance/), [Checkpointing (configuration)](https://nightlies.apache.org/flink/flink-docs-stable/docs/dev/datastream/fault-tolerance/checkpointing/), [End-to-end exactly-once w/ Kafka (2PC sinks)](https://flink.apache.org/2018/02/28/an-overview-of-end-to-end-exactly-once-processing-in-apache-flink-with-apache-kafka-too/)  
> - Pinot: [Upsert (primary keys; “latest record wins”)](https://docs.pinot.apache.org/build-with-pinot/ingestion/upsert-dedup/upsert), [Dedup (drop duplicates by primary key)](https://docs.pinot.apache.org/build-with-pinot/ingestion/upsert-dedup/dedup)  
> **Access notes:** Fully accessible via the source URL above.  
> **Reading time:** ~55 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: Uber launched **Ads on UberEats**, which meant every served ad generates money-sensitive events like **impressions** and **clicks**. They needed an event processing system that was:

- **Fast** enough to power pacing/budget systems and customer-facing reporting quickly (near real time).
- **Reliable** enough to not lose events (lost events = lost revenue and wrong metrics).
- **Accurate** enough to not double count (double counting = overcharging advertisers and misleading reports).

📄 From the source: They built Uber’s first “near real-time” **exactly-once** event processing system using four open-source building blocks:

- **Apache Flink** for stream processing and checkpointing.
- **Apache Kafka** for durable transport with transactional semantics.
- **Apache Pinot** for low-latency OLAP queries over near-real-time data.
- **Apache Hive** for warehouse-style offline storage and analytics.

### The high-level architecture (what runs, in what order)

📄 From the source: The system is composed of **three Flink jobs**, deployed in **two regions** (“Region A” and “Region B”) for resiliency:

1. **Aggregation job** (per region) consumes raw ad events from Kafka and aggregates them.
2. **Attribution job** (per region) attributes orders to ads using stored ad events.
3. **Union & Load job** unions outputs from both regions and loads a unified view to downstream sinks (Pinot + Hive).

📄 From the source: Kafka/Flink are configured for **exactly-once semantics**, and downstream systems are made safe via **idempotency/deduplication keys**.

### How they get “exactly once” in practice (the concrete trick)

📄 From the source: The core trick is that **Flink writes to Kafka transactionally** and Kafka consumers read with `read_committed`.

1. The Aggregation job groups events into **1-minute tumbling windows** (minute buckets) using an ad identifier + truncated timestamp as part of a composite key.
2. Every minute, the window emits aggregated results to a Kafka sink, but those records are initially **uncommitted**.
3. Flink runs checkpoints; Uber sets the checkpoint interval to **every 2 minutes** (they note the default is **10 minutes**).
4. When the next checkpoint completes, Flink uses a **two-phase commit** approach to **commit** the Kafka transaction for the records emitted since the prior checkpoint.
5. Downstream consumers (including other Flink jobs) read with **`read_committed`**, so they ignore any uncommitted records that might exist due to failures.
6. If Flink fails and recovers, it reprocesses from the last completed checkpoint and re-emits; because uncommitted records were not visible, the pipeline avoids double counting *within the Kafka↔Flink portion*.

📄 From the source: They also generate **unique record UUIDs** for each aggregated result. Those UUIDs are used as:

- An **idempotency key** in an ad budget service.
- A **deduplication key** for Hive/offline ingestion.
- A **primary key** for Pinot ingestion so duplicates collapse to one row via upsert.

### What each Flink job does (in plain terms)

📄 From the source: **Aggregation job**

- **Cleans** events (validations like required fields / event age).
- **Deduplicates** events using Flink keyed state (protects against duplicates and some fraud patterns).
- **Persists “clean” events** to a Docstore table (built on Schemaless) with a TTL so the system keeps only as much history as the attribution window needs.
- **Aggregates** clicks/impressions per ad per minute using a 1-minute tumbling window.
- **Emits** aggregated results to Kafka with a per-record UUID so downstream can dedup.

📄 From the source: **Attribution job**

- Reads order events from Kafka, filters invalid ones.
- Looks up matching ad events from the Docstore table to attribute orders to ads.
- Calls an external service to enrich order details.
- Generates a deterministic UUID for downstream idempotency.
- Writes attributed orders to Kafka for downstream loading.

📄 From the source: **Union & Load job**

- Unions events from Region A and Region B into a shared output topic.
- Loads results to **Pinot** (for fast OLAP queries) and **Hive** (warehouse analytics).
- Exists because their Pinot deployment is **active-active** across regions and **does not replicate** between regions, so they need a job to ensure both regions see the same data.

### What limited “real time” (and what they did about it)

📄 From the source: The biggest latency cost is the Flink checkpoint interval: under exactly-once constraints, they need to wait for checkpoint completion before outputs are considered “processed/committed.”

📄 From the source: Uber’s main lever was reducing the checkpoint interval to **2 minutes**, yielding “near real-time” rather than instantaneous results.

📄 From the source: They also mention operational reliability measures, including **3-day Kafka topic retention** for disaster recovery scenarios.

### Where they landed (results)

📄 From the source: As of the blog’s writing, the system processes **hundreds of millions of ad events per week** and is growing.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Uber | The company building an exactly-once ad event processing system. |
| UberEats | The product surface where “Ads on UberEats” launched and emits impression/click events. |
| Ad event | A user interaction or delivery event such as an impression or click, used for billing and reporting. |
| Impression | An event meaning an ad was shown to a user. |
| Click | An event meaning a user clicked an ad. |
| Attribution | Linking downstream business outcomes (e.g., orders) back to ad events so ads can be evaluated/billed correctly. |
| Near real-time | “Fast but not instantaneous” processing; in this system it is constrained by checkpoint frequency. |
| Exactly-once | A processing goal where each logical input affects outputs once; in practice achieved via transactions + idempotency. |
| At-least-once | A weaker guarantee where duplicates can occur; downstream must deduplicate to get “effectively exactly-once” views. |
| Apache Flink | Stream processing engine used for stateful processing, windowing, and checkpoint-based fault tolerance. |
| Flink job | A deployed Flink pipeline; the system uses three jobs (Aggregation, Attribution, Union & Load). |
| Checkpoint | Flink’s consistent snapshot of operator state + source offsets used to recover without corrupting results. |
| Checkpoint interval | How often Flink checkpoints; Uber set it to 2 minutes (default they cite is 10 minutes). |
| Two-phase commit (2PC) | The pattern Flink uses to make a sink (Kafka) commit only when a checkpoint completes. |
| Apache Kafka | Durable message log used for ingestion topics and output topics; also provides transactional messaging. |
| Kafka topic | The Kafka stream where raw events and processed aggregates are stored. |
| Transactional messaging | Kafka feature where writes become visible only after commit; used to hide uncommitted output during failures. |
| `read_committed` | Kafka consumer isolation mode that reads only committed transactional messages. |
| Uncommitted message | A Kafka record written inside an open transaction that is not visible to `read_committed` consumers yet. |
| Aggregation job | Flink job that cleans, dedups, buckets, and aggregates click/impression events by minute. |
| Tumbling window | A fixed-size, non-overlapping time window; Uber uses 1-minute tumbling windows for aggregation buckets. |
| Keyed state | Flink state scoped by a key; used here for deduplication and per-key aggregation. |
| Deduplication (dedup) | Removing duplicates; done in-stream and also downstream (Hive/Pinot) via UUID keys. |
| Idempotency | Designing updates so reprocessing/retries do not change the final result (e.g., primary-key upserts). |
| Record UUID | A unique identifier generated for each output record so downstream consumers can deduplicate safely. |
| Docstore | Uber’s storage layer used to persist clean events for later attribution lookups. |
| Schemaless | Uber’s internal storage system underlying Docstore (used as a reliable, fast key-value/document store). |
| TTL (time to live) | A retention rule on stored events so Docstore keeps only the attribution window’s data. |
| Attribution job | Flink job that joins orders to prior ad events and writes “attributed orders” results. |
| Union & Load job | Flink job that unions per-region outputs and loads a consistent dataset to Pinot and Hive. |
| Region A / Region B | The two-region deployment used for resiliency and continued operation under regional issues. |
| Active-active | A multi-region mode where both regions serve; here, Pinot does not replicate across regions automatically. |
| Apache Pinot | Near-real-time OLAP store used for low-latency analytical queries; supports upsert/dedup by primary key. |
| Pinot upsert | Keeping a single “latest” row per primary key so duplicate ingestions collapse to one result row. |
| Apache Hive | Data warehouse used for offline analytics and reporting; requires dedup to handle retries/duplicates. |
| OLAP | Analytical query pattern (aggregations/scans) that Pinot is designed to serve with low latency. |
| Disaster recovery | Ability to recover from major failures; Uber notes Kafka retention and multi-region design as aids. |

## TL;DR (5 bullets max)

- **📄 Uber’s core idea:** Use **Flink checkpoints + Kafka transactions** so Flink’s outputs to Kafka become visible only when the corresponding checkpoint completes, while consumers use `read_committed` to ignore uncommitted/aborted data.
- **🧠 Exactly-once “inside the pipeline”:** Flink’s **Chandy–Lamport-style barriers** snapshot (a) operator state and (b) Kafka source offsets; a **two-phase-commit sink** ties “checkpoint complete” to “Kafka transaction commit.”
- **📄 Exactly-once “outside Kafka/Flink”:** Uber adds **record UUIDs** for idempotency/dedup in downstream systems; Pinot uses **upsert**, and Hive/offline paths use **dedup**.
- **🧠 Boundaries matter:** Kafka/Flink can give strong guarantees between Kafka topics, but **Pinot ingestion and offline ingestion** are separate systems—Uber turns “at-least-once ingestion” into “effectively exactly-once views” with primary keys + upsert/dedup.
- **📄 Main latency lever:** Uber lowered Flink’s checkpoint interval to **2 minutes** (vs a 10-minute default) and calls the result “near real-time.”

## 1. Prerequisites — concepts you need first

- **Kafka partition / offset**
  - **🧠 Engineering knowledge:** Kafka topics are split into partitions. Each record in a partition has a monotonically increasing offset. Consumers track progress by committing offsets.

- **Delivery vs processing semantics**
  - **🧠 Engineering knowledge:** “Exactly-once” can mean different things:
    - **Producer exactly-once**: retries don’t create duplicates in Kafka logs (idempotent producer).
    - **Transactional exactly-once**: a set of writes across partitions is atomically committed/aborted (transactions).
    - **Stream processor exactly-once**: each input affects managed state exactly once, even after failures (Flink checkpointing).
    - **End-to-end exactly-once**: sources + processor + sinks all coordinate; otherwise you often settle for “effectively exactly once” via idempotency.

- **Idempotency**
  - **🧠 Engineering knowledge:** An operation is idempotent if doing it multiple times has the same effect as once (e.g., “set value by primary key”).

- **Flink checkpoint barrier**
  - **📄 From the source (Flink docs):** Flink injects barriers into streams; barriers flow with records and define what belongs to snapshot \(n\) vs \(n+1\). Operators snapshot state when they receive barriers from all inputs.

- **State backend**
  - **📄 From the source (Flink docs):** Flink’s managed state can live in heap (`HashMapStateBackend`) or RocksDB (`EmbeddedRocksDBStateBackend`), and snapshots can be persisted asynchronously.

- **Kafka `read_committed`**
  - **📄 From the source (KIP-98):** With `isolation.level=read_committed`, the consumer returns only committed transactional messages (and non-transactional messages), in order.

- **Pinot upsert / dedup**
  - **📄 From the source (Pinot docs):**
    - Upsert: for a primary key, “latest wins” based on a comparison value (time column by default).
    - Dedup: if a primary key already exists, drop the new record.

## 2. The problem

- **📄 From the source: context**
  - Uber launched “Ads on UberEats.” Each served ad produces user events: **impressions** and **clicks**.

- **📄 From the source: requirements**
  - **Speed**: downstream systems (pacing/budget) need near real-time context; customers want fast reporting.
  - **Reliability**: events represent real money; losing events loses revenue and harms reporting.
  - **Accuracy**: overcounting is unacceptable (overcharging advertisers); attribution must be correct.

- **🧠 Why this is hard**
  - A streaming pipeline spans multiple failure domains:
    - Producer retries, broker failover, consumer retries.
    - Stream processor crashes mid-window or mid-checkpoint.
    - Downstream systems ingest “at least once” unless they implement exactly-once or idempotency.
  - You don’t get exactly-once “for free” just by picking Flink and Kafka—you must align:
    - **source offsets ↔ operator state ↔ sink visibility**
    - and then extend those guarantees to Pinot/Hive (or compensate with idempotency).

## 3. The solution at a glance

```mermaid
flowchart LR
  subgraph R1["Region A"]
    K1["Kafka: mobile_ad_events (raw)"] --> FA["Flink: Aggregation job"]
    FA -->|txn sink| KA["Kafka: aggregated_events (txn)"]
    KO["Kafka: orders (raw)"] --> FR["Flink: Attribution job"]
    FA --> DS["Docstore (TTL)"]
    DS --> FR
    FR -->|txn sink| KAT["Kafka: attributed_orders (txn)"]
    KA --> FU["Flink: Union & Load job"]
    KAT --> FU
    FU -->|to Kafka| KOUT["Kafka: ads_reporting_out (txn)"]
    KOUT --> PA["Pinot (Region A)"]
    KOUT --> HA["Hive / offline ingest (Region A)"]
  end

  subgraph R2["Region B"]
    K2["Kafka: mobile_ad_events (raw)"] --> FB["Flink: Aggregation job"]
    FB -->|txn sink| KB["Kafka: aggregated_events (txn)"]
    KO2["Kafka: orders (raw)"] --> FR2["Flink: Attribution job"]
    FB --> DS2["Docstore (TTL)"]
    DS2 --> FR2
    FR2 -->|txn sink| KBT["Kafka: attributed_orders (txn)"]
    KB --> FU2["Flink: Union & Load job"]
    KBT --> FU2
    FU2 -->|to Kafka| KOUT2["Kafka: ads_reporting_out (txn)"]
    KOUT2 --> PB["Pinot (Region B)"]
    KOUT2 --> HB["Hive / offline ingest (Region B)"]
  end
```

**📄 From the source:** Uber runs **three Flink jobs** (Aggregation, Attribution, Union & Load), deployed in **two regions** for resiliency. Exactly-once is enabled for Flink↔Kafka, consumers use `read_committed`, and downstream systems use **record UUIDs + Pinot upsert + Hive dedup** to avoid duplicates.

## 4. How it works — step by step

### Running example: one ad click event

We’ll trace a **single click** end-to-end:

- **Click**: user `u42` clicks ad `ad_123` at `2026-11-29T10:01:37.120Z`
- **Event identity**:
  - **💭 Assumption / hypothetical:** the raw mobile event has an `event_id` (UUID) that uniquely identifies the click emitted by the client SDK (or edge service).
  - **📄 From the source:** Uber later generates a **record UUID** for aggregated outputs (and deterministic UUID for attributed orders).

### Example Kafka records (concrete)

#### 1) Raw click produced to Kafka (mobile/edge → `mobile_ad_events`)

**💭 Assumption / hypothetical:** schema-like JSON for illustration.

```json
{
  "event_type": "CLICK",
  "event_id": "e-7b63d3c0-64b6-4c61-a7d0-6a2a3b8c7cbe",
  "user_id": "u42",
  "ad_id": "ad_123",
  "served_ad_request_id": "req_9001",
  "event_ts_ms": 1795956097120,
  "ingest_ts_ms": 1795956097450,
  "region": "A"
}
```

**🧠 Engineering knowledge:** Kafka record metadata:
- Topic: `mobile_ad_events`
- Partition key: often `user_id` or `ad_id` (tradeoff: per-user ordering vs per-ad aggregation locality)
- Offset: e.g., `(partition=12, offset=8811903)`

#### 2) Aggregated output written transactionally to Kafka (`aggregated_events`)

**📄 From the source:** The Aggregation job buckets by **minute**: truncates a timestamp to minute, and uses it with `ad_id` as a composite key. It also generates a **random record UUID** for each aggregated result.

**💭 Example aggregated record** for minute bucket `2026-11-29T10:01:00Z`:

```json
{
  "record_uuid": "agg-2f1d1c6b-8d23-4dc7-9fd8-9e1f61a3c86a",
  "ad_id": "ad_123",
  "minute_bucket_start_ms": 1795956060000,
  "click_count": 1,
  "impression_count": 0,
  "region": "A",
  "aggregation_job_version": "v17"
}
```

### Numbered execution flow (one click)

1. **Raw ingestion**
   - Click arrives on Kafka topic `mobile_ad_events`.

2. **Flink Aggregation job consumes with committed-read**
   - **📄 From the source:** Flink’s Kafka consumer uses `read_committed`, so it will only read committed transactional messages.
   - **🧠 Engineering knowledge:** This prevents Flink from processing “phantom writes” from aborted Kafka transactions in upstream topics.

3. **Data cleansing & input dedup**
   - **📄 From the source:** Filter invalid/too-old events; keyBy logical groupings; deduplicate in a map using keyed state to track “previously seen events.”
   - **💭 Example state (keyed by `event_id` or by `(user_id, event_id)`):**
     - `seen_events_state["e-7b63..."] = true (ttl=3 days)`

4. **Persist “clean” events to Docstore for attribution**
   - **📄 From the source:** write cleaned ad events to a Docstore table with TTL matching the attribution window.

5. **Aggregate into tumbling windows**
   - **📄 From the source:** key by `(ad_id, minute_bucket)` and use a **1-minute tumbling window** to count clicks/impressions.
   - **🧠 Engineering knowledge:** Flink maintains window state per key; only incremental aggregates are kept (not all events).

6. **Write aggregates to Kafka transactionally**
   - **📄 From the source:** Every minute, the window emits results into Kafka in an **uncommitted** state until the next checkpoint. At checkpoint completion (every 2 minutes), messages become **committed** using a **two-phase commit** protocol.

7. **Downstream consumers read committed only**
   - **📄 From the source:** downstream consumers (budget service, Union & Load) are configured to read committed events only.

8. **Union & Load ensures both regions get consistent analytics inputs**
   - **📄 From the source:** Union & Load unions outputs from both regions and writes to an output topic consumed by Pinot and Hive in both regions (because Pinot is active-active and does not replicate).
   - **📄 From the source:** Uber leverages Pinot upsert to maintain exactly-once semantics at the analytics layer.

### Sequence diagram (with the checkpoint/transaction boundary)

```mermaid
sequenceDiagram
  autonumber
  participant P as Producer (mobile/edge)
  participant K as Kafka
  participant F as Flink "Aggregation job"
  participant JM as Flink JobManager "checkpoint coordinator"
  participant TC as Kafka "transaction coordinator"
  participant C as Consumer "read_committed"

  P->>K: Produce raw click to "mobile_ad_events"
  F->>K: Fetch raw click (partition, offset)
  F->>F: Filter + dedup (keyed state)
  F->>F: Update tumbling window (ad_id, minute)
  F->>TC: beginTransaction (sink subtask transactional producer)
  F->>K: Produce aggregate to "aggregated_events" (uncommitted)
  JM->>F: Inject checkpoint barrier N
  F->>F: Snapshot state + source offsets at barrier N
  F->>TC: pre-commit transaction (2PC)
  JM-->>F: Checkpoint N completed
  F->>TC: commitTransaction (writes commit markers)
  C->>K: Fetch with isolation.level=read_committed
  K-->>C: Return only committed records (<= LSO)
```

## 5. Deep dive — internals

### 5.1 Kafka exactly-once: idempotent producers + transactions

Uber’s blog leans on two Kafka features that are easy to conflate:

- **Idempotent producer**: retries won’t create duplicates in the log (within a producer session).
- **Transactional producer**: group multiple writes (across partitions/topics and offsets) into an atomic “commit” or “abort,” enabling end-to-end exactly-once when paired with `read_committed` consumers.

#### Idempotent producer: what it guarantees (and what it doesn’t)

**📄 From the source (KafkaProducer javadoc):**
- Kafka has an “idempotent producer” mode that strengthens semantics so producer retries “will no longer introduce duplicates.”
- This does **not** deduplicate “application-level re-sends” (i.e., the app sending the same payload twice as two distinct sends).

**🧠 Engineering knowledge (mechanism):**
- Broker assigns the producer a **ProducerId (PID)**.
- For each partition, producer includes **sequence numbers** on batches.
- Broker deduplicates by rejecting / ignoring out-of-order or duplicate sequences for a given `(PID, partition)`.

**Boundary:** idempotence prevents duplicates from *retries*, not from “two different producers emitting the same business event,” and not necessarily across restarts unless you use transactions with stable identity.

#### Transactional producer: how `transactional.id` fences zombies

**📄 From the source (Kafka producer configs + KafkaProducer javadoc):**
- Setting `transactional.id` enables transactional delivery across producer sessions; it also implies idempotence.
- `initTransactions()` ensures any previous transactions with the same `transactional.id` are completed (aborted if needed) and obtains PID + epoch for future transactional messages.

**🧠 Engineering knowledge (why this matters):**
- Without fencing, a crashed producer instance might “come back” (network partition, GC pause, VM suspend) and continue writing, interleaving with a new instance.
- Kafka solves this with **epochs**: when a new instance initializes with the same `transactional.id`, the coordinator increments an epoch and **fences** older instances (their writes fail).

#### Transaction coordinator: where transaction state lives

**📄 From the source (Confluent explainer; consistent with Kafka design):**
- The coordinator is selected by hashing `transactional.id` to a partition of the internal `__transaction_state` topic; the broker hosting the leader of that partition is the coordinator.

**🧠 Engineering knowledge:**
- The coordinator stores the mapping `transactional.id → (PID, epoch)` and tracks “partitions involved in this transaction.”
- This tracking is required so it can later write **commit/abort markers** to each involved partition.

#### Transaction markers: commit/abort control records

**📄 From the source (KIP-98):**
- On commit/abort, the coordinator instructs each involved partition leader to write a **COMMIT(PID)** or **ABORT(PID)** control message.
- These markers tell consumers whether records from that PID should be delivered or dropped.

**🧠 Engineering knowledge:**
- Markers are written into the same partition logs as normal records as special control batches.
- This is how a consumer can “skip aborted data” without a separate side channel.

#### `read_committed`: the “visibility filter” for consumers

**📄 From the source (KIP-98; Kafka consumer configs):**
- `isolation.level=read_uncommitted`: see everything (including uncommitted).
- `isolation.level=read_committed`: see only committed transactional records (plus non-transactional).

**🧠 Engineering knowledge (LSO intuition):**
- Brokers expose a **Last Stable Offset (LSO)** for a partition: the first offset after which there might be uncommitted transactional data.
- `read_committed` consumers will not return records beyond the LSO; aborted transactional records below the LSO are filtered out.

#### Producer epochs: why they show up in “exactly once”

**📄 From the source (Kafka transaction protocol doc):**
- In Kafka 4.0+ with the strengthened transactional protocol, the producer epoch can be bumped every transaction to prevent duplicates spilling into subsequent transactions.

**🧠 Engineering knowledge (practical takeaway):**
- Epochs are part of fencing and correctness under retries/restarts.
- When you tune or debug EOS, epoch bumps show up as:
  - “zombie fenced” errors in producer logs
  - increased abort markers if producers churn

### 5.2 Flink checkpointing: Chandy–Lamport barriers in practice

Uber’s blog says: “every minute we emit, and every 2 minutes we checkpoint and commit.” That is the core trick: **delay visibility of outputs until the checkpoint that includes them completes**.

#### Barriers: how Flink decides “what belongs to checkpoint N”

**📄 From the source (Flink stateful processing docs):**
- Barriers are injected at sources and flow strictly in-line with records; they never overtake records.
- A barrier splits the stream into “records before barrier N” vs “after barrier N.”
- Operators with multiple inputs must **align barriers** before snapshotting, to avoid mixing epochs.

**🧠 Engineering knowledge (small worked example):**

Imagine a two-input operator (e.g., a join) with input streams A and B:

- A emits records: `a1 a2 barrier(N) a3 ...`
- B emits records: `b1 barrier(N) b2 ...`

If the operator processed `a3` (which is after `barrier(N)`) before it had seen `barrier(N)` from B, the snapshot would include some “after-N” effects for A but not for B—breaking consistency. Barrier alignment prevents this by temporarily buffering the faster input.

#### What Flink checkpoints contain in this pipeline

**📄 From the source (Flink docs):**
- Checkpoints include:
  - source positions (e.g., Kafka offsets)
  - operator state (keyed/window state)
  - pointers to where state is persisted (checkpoint storage)

**🧠 In this Uber design, that means:**
- Kafka source offsets for `mobile_ad_events` (and other inputs) are in checkpoint \(N\).
- Dedup state (the “seen set”) is in checkpoint \(N\).
- Window aggregates (counts per `(ad_id, minute_bucket)`) are in checkpoint \(N\).

So after a crash, restoring checkpoint \(N\) guarantees:
- Flink will re-read Kafka starting from the stored offsets.
- Flink state will match “effects of all records up through those offsets exactly once.”

#### State backends: heap vs RocksDB and what changes operationally

**📄 From the source (Flink fault tolerance docs):**
- `HashMapStateBackend`: fast (in-memory), but requires heap and can be GC-heavy.
- `EmbeddedRocksDBStateBackend`: allows larger-than-memory state using local disk (slower; serialization cost) and supports incremental snapshots.

**🧠 Engineering knowledge: which one fits dedup + windows**
- Dedup state can be large (key per event). If TTL is multiple days, RocksDB is often safer.
- Window aggregates are usually smaller (key per `(ad_id, minute)`), often fine in memory.
- A common production pattern is RocksDB backend + filesystem checkpoint storage (e.g., S3/HDFS) so restarts don’t lose state.

### 5.3 Two-phase commit sinks: how Flink ties Kafka commits to checkpoints

**📄 From the source (Uber blog):** “Messages are uncommitted until the next Flink checkpoint triggers… then committed using the two-phase commit protocol.”

**📄 From the source (Flink EOS blog):**
- The sink opens a transaction and writes output as part of that transaction.
- **Pre-commit** is tied to checkpoint start: the sink prepares external state (flush/prepare/mark).
- **Commit** is tied to checkpoint completion: only after checkpoint completes does the sink commit the external transaction.

**🧠 Engineering knowledge (why this is necessary):**
- In a parallel Flink job, multiple sink subtasks write concurrently. If subtask 0 commits but subtask 1 fails, you’d have a partial commit—breaking exactly-once. The checkpoint acts as the global coordination point.

#### A concrete timeline for Uber’s “1-minute windows, 2-minute checkpoints”

**📄 From the source:** window emits every minute; checkpoint interval is 2 minutes.

**💭 Timeline (illustration):**
- `10:01:00–10:01:59`: collect events for window minute 10:01
- `10:02:00`: window triggers and emits aggregate record(s) to Kafka but **still in an open transaction**
- `10:03:00`: next checkpoint completes; sink commits the Kafka transaction that includes the 10:01 window outputs (and possibly 10:02, depending on alignment)

**Key point:** This is why Uber calls it **near real-time**: the data becomes “visible” after checkpoint completion, not immediately at window trigger time.

### 5.4 Deduplication with record UUIDs: why it exists even with EOS

Uber uses dedup at two distinct places:

#### (A) Input dedup in Flink

**📄 From the source:** Aggregation job uses keyed state to “keep track of previously seen events” and removes duplicates (also fraud protection).

**🧠 Engineering knowledge: typical implementation**
- Key by some stable identifier (commonly `event_id`, or `(user_id, event_id)`).
- Keep state `seen[event_id] = last_seen_ts`.
- Use TTL so state doesn’t grow forever (e.g., 3 days retention mentioned for Kafka; TTL may align).

This dedup is **business-level**, not Kafka-level: it removes duplicates produced upstream (e.g., mobile retries, SDK bugs, replayed logs).

#### (B) Output idempotency / downstream dedup via “record UUID”

**📄 From the source:** Aggregation job generates a **record UUID** for each aggregated result; it’s used:
- as an idempotency key for budget service
- as an identifier for dedup in Hive
- for upsert in Pinot

**🧠 Engineering knowledge: why you still need it**
- Kafka/Flink EOS covers the path “Kafka → Flink → Kafka” (within their configuration).
- But Pinot ingestion from Kafka can be at-least-once under failures/restarts, and offline ingestion pipelines are often at-least-once.
- If Pinot/Hive see the same Kafka message twice, a stable idempotency key lets them collapse duplicates.

**Important nuance (UUID choice):**
- **📄 From the source:** Aggregation uses a **random** record UUID per aggregated output.
- **🧠 Engineering knowledge:** Random IDs are fine for “dedup of re-ingesting the same Kafka message,” because the Kafka message itself is stable (same UUID value) if reread.
- For cases where you recompute an aggregate and want it to overwrite the old one, you’d prefer a **deterministic** key (e.g., `hash(ad_id, minute_bucket, job_version)`); Uber says they use deterministic UUIDs for attributed orders.

### 5.5 Pinot upsert tables: turning at-least-once ingestion into exactly-once views

**📄 From the source (Uber blog):** Uber contributed upsert support to Pinot, enabling elimination of duplicates and “accurate view in real-time analytical results.”

#### Upsert mental model

**📄 From the source (Pinot upsert docs):**
- Define `primaryKeyColumns` in the schema.
- When multiple records for a key arrive, Pinot chooses the record with a “greater comparison value” (time column by default).

**🧠 Engineering knowledge: what this buys you**
- If Kafka-to-Pinot ingestion replays messages, Pinot can converge to the correct row per key.
- Queries read a “latest value view” rather than raw event history.

#### A concrete Pinot schema/table sketch for aggregated metrics

**💭 Assumption / hypothetical:** Use `record_uuid` as primary key (aligns with the blog’s “record UUID used for upsert”).

Schema fragment:

```json
{
  "schemaName": "AdAggregates",
  "primaryKeyColumns": ["record_uuid"],
  "dimensionFieldSpecs": [
    {"name": "record_uuid", "dataType": "STRING"},
    {"name": "ad_id", "dataType": "STRING"},
    {"name": "region", "dataType": "STRING"}
  ],
  "metricFieldSpecs": [
    {"name": "click_count", "dataType": "LONG"},
    {"name": "impression_count", "dataType": "LONG"}
  ],
  "dateTimeFieldSpecs": [
    {"name": "minute_bucket_start_ms", "dataType": "LONG", "format": "1:MILLISECONDS:EPOCH", "granularity": "1:MILLISECONDS"}
  ]
}
```

Table config fragment:

```json
{
  "tableName": "AdAggregates_REALTIME",
  "tableType": "REALTIME",
  "upsertConfig": {
    "mode": "FULL"
  }
}
```

**📄 From the source (Pinot upsert + dedup docs):** Pinot requires the stream to be partitioned by primary key (Kafka record key should be set), and for dedup it also requires strict replica-group routing for correctness.

**🧠 Engineering knowledge: Pinot upsert vs dedup**
- Upsert: keep latest per key (good if fields can change).
- Dedup: keep first and drop later (good if duplicates are identical).
- For “exactly-once analytics,” both are patterns to collapse duplicates from ingestion retries.

### 5.6 Hive / offline path: deduping an append-oriented warehouse

**📄 From the source:** Uber uses Hive as a data warehouse; they have automated ingestion from Kafka; record UUIDs are used for dedup.

**🧠 Engineering knowledge: why Hive needs a different strategy**
- Warehouses are typically **append-heavy** (write files/partitions).
- Exactly-once “row writes” are hard without transactional tables and careful commit protocols.
- Common approach: land raw/bronze data append-only, then dedup in a “silver/gold” table using primary keys.

**💭 One plausible dedup pattern using `record_uuid`**
- Ingest Kafka → daily partitioned staging table `ad_aggregates_staging(dt=2026-11-29)`.
- Build a deduped table:
  - Option A: `INSERT OVERWRITE` the day partition using `ROW_NUMBER() OVER (PARTITION BY record_uuid ORDER BY ingest_ts DESC)`.
  - Option B: use ACID Hive tables + `MERGE INTO` on `record_uuid`.

Example (conceptual SQL, syntax varies):

```sql
INSERT OVERWRITE TABLE ad_aggregates_dedup PARTITION (dt='2026-11-29')
SELECT record_uuid, ad_id, minute_bucket_start_ms, click_count, impression_count
FROM (
  SELECT *,
         ROW_NUMBER() OVER (PARTITION BY record_uuid ORDER BY ingest_ts_ms DESC) AS rn
  FROM ad_aggregates_staging
  WHERE dt='2026-11-29'
) t
WHERE rn = 1;
```

**Boundary:** this is not the same as “transactional exactly-once” in Kafka; it’s **idempotent batch correctness** built on stable keys.

### 5.7 The end-to-end exactly-once boundary (what’s truly guaranteed)

This is the staff-level takeaway: define your boundary precisely.

#### Strong guarantee: Kafka → Flink → Kafka

**📄 From the source:** Uber enables exactly-once in Flink+Kafka; Flink writes to Kafka transactionally; consumers read committed only.

**🧠 Engineering knowledge:** Under correct configuration, Flink + Kafka transactions can provide end-to-end exactly-once *between Kafka topics* because:
- Source offsets are part of checkpoints.
- Sink commits are tied to checkpoint completion.
- Consumers can ignore aborted/uncommitted writes with `read_committed`.

#### Weaker / different guarantee: Kafka → Pinot, Kafka → Hive

**📄 From the source:** Uber relies on record UUIDs + Pinot upsert + Hive dedup for correctness in analytics stores.

**🧠 Engineering knowledge:** That implies these paths are treated as “at least once” ingestion, compensated by idempotency.

#### Put differently

- **Exactly-once processing**: “each event affects Flink state exactly once” (Flink docs).
- **Exactly-once delivery/visibility**: “only committed Kafka transactions are visible” (`read_committed`).
- **Exactly-once analytical results**: “queries return one logical row per idempotency key” (Pinot upsert/dedup; Hive dedup).

They are related, but not identical.

## 6. Scaling & performance math

### 6.1 Throughput back-of-envelope (labelled)

**📄 From the source:** “hundreds of millions of ad events per week.”

Let \(E\) be weekly events.

- **💭 Assumption / hypothetical:** \(E = 300\,\text{million/week}\) (a concrete value inside “hundreds of millions”).
- Average events/sec:
  \[
  \frac{300\times 10^6}{7\times 24\times 3600}
  \approx \frac{300\times 10^6}{604800}
  \approx 496\ \text{events/sec}
  \]

**🧠 Engineering knowledge:** Peaks can be many times the average (diurnal patterns, campaigns). If peak is \(10\times\), that’s ~5k events/sec; if \(100\times\), ~50k events/sec. Those multiples are plausible but **💭 hypothetical**.

### 6.2 State size: dedup + window aggregates

#### Dedup keyed state

If you dedup by `event_id` with TTL:

- **💭 Assumption / hypothetical:** 3-day TTL (the source mentions 3-day Kafka retention; TTL might align).
- Peak events/day: suppose 100M/day (**💭**), then “seen set” might approach 300M keys.

This is why:
- **🧠 Engineering knowledge:** RocksDB state backend may be required (heap would be huge), and TTL must be tuned.

#### Window aggregate state

For 1-minute tumbling windows keyed by `(ad_id, minute_bucket)`:

- If you have \(A\) active ads in a minute, state is \(O(A)\).
- Each key stores 2 counters (click/impression) plus metadata.

Compared to dedup state, this is usually smaller unless ad cardinality is extreme.

### 6.3 Latency budget: checkpoint interval dominates visibility

**📄 From the source:** Uber’s checkpoint interval is **2 minutes**, and that’s “the main bottleneck for time.”

**🧠 Engineering knowledge:** End-to-end visibility latency for aggregates is roughly:

\[
\text{window size} + \text{checkpoint interval} + \text{checkpoint completion time jitter}
\]

With a 1-minute window + 2-minute checkpoints:
- best-case visibility might be a couple minutes
- worst-case can be larger if checkpoints are delayed by backpressure, barrier alignment, or slow state backend I/O

### 6.4 What changes at 10× and 100×

- **10× traffic**
  - Dedup state grows linearly with event rate (for a fixed TTL).
  - Kafka partitions may become the bottleneck (per-partition throughput + ordering constraints).
  - Checkpoints can slow if RocksDB + snapshot I/O saturates disks/network.

- **100× traffic**
  - You must revisit partitioning keys and parallelism.
  - Barrier alignment overhead becomes visible if there are joins/multi-input stages.
  - You may need unaligned checkpoints (Flink supports unaligned), but that changes the performance envelope and failure recovery behavior (Flink docs discuss aligned vs unaligned).

## 7. Design decisions & alternatives

### 7.1 Why Flink + Kafka transactions (vs “just dedup everything”)

- **📄 From the source:** Uber relies on Flink+Kafka exactly-once semantics and `read_committed`.

**🧠 Engineering knowledge: tradeoffs**
- Kafka transactions + Flink checkpoints provide a crisp correctness story inside the streaming core.
- Pure dedup/idempotency can work, but correctness becomes emergent and harder to reason about when multiple stages exist.

### 7.2 Alternatives for exactly-once / correctness

| Approach | How it works | Pros | Cons / gotchas |
|---|---|---|---|
| **Flink checkpoints + Kafka transactions** | 2PC sink commits Kafka txn on checkpoint completion; consumers read committed | Strong semantics inside Kafka/Flink; clean recovery | Adds latency (checkpoint interval); requires careful Kafka/Flink config |
| **Idempotent writes only (no transactions)** | Stable keys + idempotent sink operations | Simple conceptually; often faster | Hard to get “atomic across partitions” and hard to coordinate offsets with outputs |
| **Outbox / CDC pattern** | DB transaction writes outbox row; CDC streams it | Strong exactly-once at DB boundary | Different infra; still need downstream idempotency |
| **Pinot/Hive only dedup** | Accept duplicates, then collapse in analytics | Can work for reporting | Not safe for budget/pacing systems that act on near-real-time signals |

### 7.3 Pinot upsert vs keeping raw events

- Upsert/dedup tables trade off raw history for correct “current” results.
- If you need both:
  - keep raw events in a separate append-only table (or Kafka retention/object storage)
  - use upsert/dedup table for serving “corrected” analytics

## 8. Failure scenarios & operations

### 8.1 Failure table (pipeline-centric)

| Failure | Detection | Impact | Recovery | Prevention / mitigation |
|---|---|---|---|---|
| Flink task crash mid-window | Flink job restart; metrics/alerts | Temporary underreporting/lag; no duplicates if EOS holds | Restore from latest checkpoint; replay Kafka from stored offsets | Tune restart strategy; isolate noisy neighbors; right-size state backend I/O |
| Flink crash after emitting but before checkpoint completes | Downstream `read_committed` consumers don’t see uncommitted | No overcount; increased latency | On restart, outputs are aborted; recompute and re-emit | Ensure consumers are `read_committed` everywhere this assumption is required |
| Kafka broker failure during transaction | Producer errors; txn timeouts | Potential aborts → delayed visibility | Producer retries; coordinator fences stale epochs; txn completes | Ensure `transaction.state.log.replication.factor` is production-safe (Kafka docs note 3-broker recommendation) |
| “Zombie” Flink sink instance writes after restart | Producer fenced (epoch) | Prevents duplicates/corruption | New instance bumps epoch; old instance fails | Stable `transactional.id` per sink subtask; avoid duplicate IDs |
| Pinot server restart causes re-consumption | Pinot ingestion lag; duplicate ingestion attempts | Without upsert/dedup: duplicates in queries | Upsert/dedup collapses by primary key | Partition Kafka stream by primary key (Pinot requirement); monitor heap for metadata maps |
| Hive/offline ingest retries | Job retries; duplicate files/rows | Duplicate rows unless deduped | Dedup by `record_uuid` in downstream table build | Make batch steps idempotent; track processed offsets/files; use atomic partition commits |
| Regional outage (A or B) | Regional health checks | One region’s Pinot would miss data | Cross-region union ensures both regions get full dataset | Multi-region Kafka retention + failover runbooks |

### 8.2 Observability you should have (staff-level checklist)

**🧠 Engineering knowledge:**
- Kafka:
  - aborted transactions rate, producer error types, consumer lag (committed offset vs LEO)
  - `read_committed` consumer “fetch lag due to LSO” symptoms (stalled reads under long open txns)
- Flink:
  - checkpoint duration, alignment time, checkpoint failure causes
  - RocksDB state size, compaction, snapshot upload time
- Pinot:
  - realtime ingestion lag, upsert/dedup metadata map size, server heap
- Business:
  - click/impression rates; budget burn rate; pacing SLA

## 9. Critical evaluation

### Strengths

- **📄 + 🧠:** Clean correctness story where it matters most (budget/pacing): Flink+Kafka EOS + `read_committed`.
- **📄:** Separate mechanisms for analytics stores (Pinot upsert, Hive dedup) acknowledge real operational boundaries.
- **🧠:** Multi-region topology addresses regional failures without relying on Pinot replication.

### Weaknesses / hidden assumptions

- **Assumption: everyone reads `read_committed`**
  - If any consumer uses `read_uncommitted`, it can observe uncommitted/aborted aggregates and overcount.

- **Checkpoint interval is a product decision**
  - **📄 From the source:** 2-minute checkpoints define “near real-time.” For some ad use cases, 2 minutes might be too slow (fast pacing changes).

- **Dedup state can be expensive**
  - Keyed state for dedup can dominate memory/disk and checkpoint time if TTL is large.

- **UUID strategy matters**
  - Random UUIDs help dedup “same message ingested twice,” but do not support “recompute and overwrite” semantics unless the recomputed output reuses the same key. Uber uses deterministic UUIDs for attributed orders, which suggests they recognized this nuance.

### Potential improvements (generic, not Uber-specific)

- **🧠 Engineering knowledge:**
  - Reduce checkpoint interval only if checkpoint duration stays comfortably below the interval (avoid checkpoint queueing).
  - Consider unaligned checkpoints for backpressure-heavy DAGs, but understand recovery and I/O tradeoffs.
  - Use TTL + bloom-filter-like probabilistic structures for fraud-oriented dedup if exact dedup is too expensive (**must be carefully evaluated; could create false positives**).

## 10. Interview angle (Staff / Principal)

### How to present this design in an interview

- Start with the business constraint: **money + correctness** (no overcount).
- Define the failure model: “processors crash mid-flight; Kafka brokers fail; downstream ingestion retries.”
- State the key insight: **make output visibility conditional on checkpoint completion**, and require **committed-only reads**.
- Call out boundaries: “Kafka/Flink gives EOS inside streaming core; Pinot/Hive require idempotency keys.”

### Follow-up questions with model answers

- **Q: What does “exactly-once” mean here—processing, delivery, or end-to-end?**  
  **A:** Inside Flink, it means each event affects Flink-managed state exactly once (checkpoint restore + replay). Between Kafka topics, EOS comes from tying Kafka transaction commits to checkpoint completion and consuming with `read_committed`. For Pinot/Hive, it’s “effectively exactly once” via stable keys + upsert/dedup.

- **Q: Why does `read_committed` matter?**  
  **A:** It prevents consumers from seeing records produced into Kafka transactions that later abort due to Flink failures. This avoids double counting and “phantom aggregates.”

- **Q: What is `transactional.id` used for?**  
  **A:** It gives the producer a stable identity across restarts so the transaction coordinator can fence old instances (epoch bumps) and ensure only one active producer instance per ID can commit transactions.

- **Q: Where is transaction state stored?**  
  **A:** Kafka stores it in the internal `__transaction_state` topic; the transaction coordinator is the broker hosting the leader partition for a given `transactional.id` mapping.

- **Q: What’s the biggest performance bottleneck?**  
  **A:** The checkpoint interval and checkpoint completion time. Visibility is gated by completed checkpoints; large state (dedup) and slow state backend I/O can make checkpoints slow, increasing latency.

### Common mistakes

- Claiming “Kafka + Flink = exactly once everywhere” without defining the boundary.
- Forgetting to set consumers to `read_committed`.
- Using non-unique or unstable `transactional.id` values (causes fencing storms or correctness bugs).
- Ignoring state growth and checkpoint duration until production (then “near real-time” becomes “near never”).

## 11. Key insights & reusable patterns

- **Checkpoint-gated visibility** is a powerful pattern: don’t expose downstream effects until the system has a consistent snapshot to recover from.
- **Exactly-once is a boundary property**: be explicit about which edges are transactional vs idempotent.
- **Stable identifiers are the currency of correctness** across system boundaries (UUIDs, primary keys).
- **Analytics stores often need idempotency** even when streaming core is EOS.

## 12. Common misconceptions

- “Exactly-once means each event is processed once.”  
  **📄 From the source (Flink docs):** In Flink, it means each event affects state exactly once; the system may reprocess events after failures, but the final state is as-if once.

- “Idempotent producer equals transactions.”  
  Idempotence prevents duplicates from retries; transactions provide atomic visibility across partitions/topics and coordinate with `read_committed`.

- “If Kafka is exactly-once, Pinot/Hive automatically are.”  
  They are separate ingestion systems; you need upsert/dedup/2PC or accept at-least-once plus idempotency.

## 13. Revision cheat sheet

- **Kafka EOS knobs**
  - `transactional.id`: stable identity across restarts; enables transactions (and implies idempotence).
  - `isolation.level=read_committed`: consumers see only committed transactional records.
  - Transaction coordinator: stored in `__transaction_state`; writes commit/abort markers.

- **Flink EOS knobs**
  - Checkpoint interval: trades overhead vs recovery/latency; Uber uses 2 minutes.
  - State backend: heap vs RocksDB; RocksDB supports large state + incremental snapshots.
  - 2PC sink: pre-commit on checkpoint start, commit on checkpoint completion.

- **Downstream correctness**
  - Use stable IDs (`record_uuid`) for idempotent consumers.
  - Pinot upsert/dedup: define `primaryKeyColumns`; partition stream by key.
  - Hive: land raw; dedup in deterministic batch step keyed by UUID.

## 14. Self-test questions

Q1: In Uber’s design, why are aggregated Kafka messages “uncommitted” for up to ~2 minutes?
<details><summary>Answer</summary>
Because the Flink Kafka sink writes aggregates inside a Kafka transaction that is only committed when the next checkpoint completes. Until then, the records exist in Kafka but are not visible to `read_committed` consumers.
</details>

Q2: What problem does `transactional.id` solve that “enable idempotence” alone does not?
<details><summary>Answer</summary>
Idempotence alone is limited to a producer session. `transactional.id` gives a stable identity across restarts so the transaction coordinator can fence old producer instances (epoch bumps) and recover/abort incomplete transactions safely.
</details>

Q3: What is a Kafka transaction marker and who writes it?
<details><summary>Answer</summary>
It’s a control record (COMMIT or ABORT) written into each involved partition log. The transaction coordinator triggers partition leaders to write these markers so consumers can determine which transactional records are visible.
</details>

Q4: What exactly is in a Flink checkpoint for a Kafka→Flink→Kafka job?
<details><summary>Answer</summary>
It includes Kafka source positions (offsets) and snapshots of operator state (e.g., dedup keyed state and window aggregates), persisted to checkpoint storage via the configured state backend.
</details>

Q5: Why does Pinot require the Kafka stream to be partitioned by the primary key for upsert/dedup?
<details><summary>Answer</summary>
Because records with the same primary key must be processed by the same Pinot server/partition for consistent dedup/upsert metadata and correctness; Pinot docs explicitly call this out as a prerequisite.
</details>

## References

- Uber Engineering: [Real-Time Exactly-Once Ad Event Processing with Apache Flink, Kafka, and Pinot](https://www.uber.com/in/en/blog/real-time-exactly-once-ad-event-processing/)
- Kafka:
  - [Producer configs (`transactional.id`)](https://kafka.apache.org/43/configuration/producer-configs/)
  - [Consumer configs (`isolation.level`)](https://kafka.apache.org/43/configuration/consumer-configs/)
  - [KafkaProducer javadoc (idempotent + transactions)](https://kafka.apache.org/44/javadoc/org/apache/kafka/clients/producer/KafkaProducer.html)
  - [KIP-98 (exactly-once delivery; transaction markers; `read_committed`)](https://cwiki.apache.org/confluence/spaces/KAFKA/pages/66854913/KIP-98+-+Exactly+Once+Delivery+and+Transactional+Messaging)
  - [Transaction protocol (Kafka 4.0+ strengthened protocol)](https://kafka.apache.org/43/operations/transaction-protocol/)
- Flink:
  - [Stateful stream processing (barriers; Chandy–Lamport)](https://nightlies.apache.org/flink/flink-docs-stable/docs/concepts/stateful-stream-processing/)
  - [Fault tolerance (state backends; snapshots)](https://nightlies.apache.org/flink/flink-docs-stable/docs/learn-flink/fault_tolerance/)
  - [Checkpointing (configuration)](https://nightlies.apache.org/flink/flink-docs-stable/docs/dev/datastream/fault-tolerance/checkpointing/)
  - [End-to-end exactly-once with Kafka (2PC sinks)](https://flink.apache.org/2018/02/28/an-overview-of-end-to-end-exactly-once-processing-in-apache-flink-with-apache-kafka-too/)
- Pinot:
  - [Upsert](https://docs.pinot.apache.org/build-with-pinot/ingestion/upsert-dedup/upsert)
  - [Dedup](https://docs.pinot.apache.org/build-with-pinot/ingestion/upsert-dedup/dedup)

