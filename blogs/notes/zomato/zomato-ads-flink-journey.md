# Zomato Ads Real-Time Feedback Loop with Flink SQL + Reconciliation — Explained

> **Source:** [Eliminating Bottlenecks in Real-Time Data Streaming, A Zomato Ads Flink Journey](https://www.zomato.com/blog/eliminating-bottlenecks-in-real-time-data-streaming-a-zomato-ads-flink-journey/) · Zomato Engineering · April 22, 2025  
> **Related sources used:**  
> - Flink architecture and operator chaining: [Flink architecture (tasks, operator chains)](https://nightlies.apache.org/flink/flink-docs-stable/docs/concepts/flink-architecture/), [Operators overview (chaining controls)](https://nightlies.apache.org/flink/flink-docs-stable/docs/dev/datastream/operators/overview/)  
> - Flink state and checkpoints: [Stateful stream processing (keyed state, key groups)](https://nightlies.apache.org/flink/flink-docs-stable/docs/concepts/stateful-stream-processing/), [State backends (HashMapStateBackend vs EmbeddedRocksDBStateBackend, incremental checkpoints)](https://nightlies.apache.org/flink/flink-docs-stable/docs/ops/state/state_backends/), [Checkpointing (configuration)](https://nightlies.apache.org/flink/flink-docs-stable/docs/dev/datastream/fault-tolerance/checkpointing/), [Checkpointing under backpressure (unaligned checkpoints)](https://nightlies.apache.org/flink/flink-docs-stable/docs/ops/state/checkpointing_under_backpressure/)  
> - Flink SQL time and windows: [Time attributes + WATERMARK in SQL](https://nightlies.apache.org/flink/flink-docs-stable/docs/concepts/sql-table-concepts/time_attributes/), [Windowing TVF (TUMBLE)](https://nightlies.apache.org/flink/flink-docs-stable/docs/sql/reference/queries/window-tvf/)  
> **Access notes:** Fully accessible via the source URL above. (Architecture diagrams in the post appear as images; the note reconstructs them from the text and labels them accordingly.)  
> **Reading time:** ~65 min · **Level:** Beginner → Advanced

## TL;DR (5 bullets max)

- **📄 From the source:** Zomato’s Ads feedback pipeline hit reliability limits because Flink managed state (dedupe user IDs + late-event handling) grew beyond **150 GB**, causing checkpoint/restart pain and occasional state loss.
- **📄 From the source:** The key redesign was **incremental counts** (instead of “daily running totals”) plus a periodic **reconciliation job** (from S3 data lake) that backfills and corrects counts, limiting the blast radius of downtime/state loss.
- **📄 From the source:** They reduced dedupe TTL from **24 hours → 2 hours** by pushing “very late events” into reconciliation, shrinking state from **150 GB → 500 MB** (99% reduction), saving **>$3k/month**, and eliminating downtime.
- **🧠 Engineering knowledge:** In Flink, “large state” isn’t just RAM, it amplifies **checkpoint size, checkpoint duration, recovery time, and backpressure**, because state must be snapshotted and restored.
- **🧠 Engineering knowledge:** Watermarks and event-time windows trade off **latency vs late-event correctness**; reconciliation is a pragmatic way to keep the streaming job fast while still making the final counts correct.

## 1. Prerequisites — concepts you need first

- **Event time vs ingestion (processing) time**
  - **📄 From the source:** Zomato distinguishes “event time” (when a user clicked) from “ingestion time” (when Flink processes it).
  - **🧠 Engineering knowledge:** Event time gives replayable results when events arrive late/out-of-order; processing time is simpler but can miscount under delays.

- **Watermark**
  - **📄 From the source:** They use a watermark interval (example: 60 seconds) to allow slightly late events to still count in the intended window.
  - **🧠 Engineering knowledge (Flink):** A watermark is an engine signal meaning “we believe we’ve seen all events with timestamp \(\le t\) (up to bounded lateness).” When the watermark passes a window end, the window can close and emit results.

- **Deduplication**
  - **📄 From the source:** Old system deduped clicks/impressions per user per campaign using Flink managed state, retaining user IDs for long periods to handle late events.
  - **🧠 Engineering knowledge:** Exact dedupe is essentially maintaining a “seen set.” If TTL is large and cardinality is high, state can explode.

- **Flink keyed state**
  - **📄 From related docs:** Keyed state is local to the current key after `keyBy`; it is partitioned by key groups to support rescaling.

- **Checkpoint**
  - **🧠 Engineering knowledge:** A checkpoint is a consistent snapshot of operator state (and often source positions). Checkpoints let Flink recover without “losing” state updates, but they impose overhead proportional to state size and in-flight data.

- **Backpressure**
  - **🧠 Engineering knowledge:** Backpressure happens when downstream operators/sinks can’t keep up, causing upstream to slow and buffers to fill. Under heavy backpressure, aligned checkpoints can be delayed because barriers propagate slowly.

- **Operator chaining**
  - **📄 From related docs:** Flink chains compatible operators so multiple subtasks run in one thread, avoiding serialization and reducing overhead. This is great for throughput, but it can hide “which operator is slow” unless you inspect operator metrics.

## 2. The problem

### Context and requirements

- **📄 From the source:** Ads performance tracking needs accurate counts of:
  - impressions
  - clicks
  - conversions
  - ROI
- **📄 From the source:** This “feedback loop” drives billing and partner trust, so correctness and reliability have financial impact.

### Previous architecture and why it broke

- **📄 From the source:** Old system:
  - Flink **v1.8**
  - Java job
  - Dedup clicks/impressions “for a user with respect to a campaign” using **Flink Managed State**
  - Aggregate at campaign level and send to Ads Billing Engine **every minute**
  - Output was the **total daily updated count** per campaign (read-modify-write against state)
  - Another state stored **user IDs** for dedupe, which dominated total state size
- **📄 From the source:** Late events were allowed for “specific hours” after event time, expanding how long user IDs needed to be retained.

### Why the new solution is necessary

- **📄 From the source: observed issues**
  - **State loss** caused:
    - counters reset to zero (daily totals wiped)
    - incorrect dedup (double counting)
    - over-delivery and incorrect billing
  - **State size**:
    - impressions job state reached **~150 GB**
    - larger checkpoints caused restore/restart failures and downtime
    - memory spikes made jobs unstable at peak volume

**🧠 Engineering knowledge: root cause decomposition**
- “Large state” is multiplicative pain:
  - bigger snapshots → longer checkpoints → higher failure probability
  - longer restore times → longer downtime
  - larger RocksDB/heap footprints → higher I/O and GC pressure
- “Daily total” output is fragile:
  - if state is lost, you lose the entire day’s accumulated truth
  - correctness becomes “state continuity dependent”

## 3. The solution at a glance

### Old system (reconstructed from the text)

```mermaid
flowchart LR
  A["App"] --> G["Events Gateway"]
  G --> K["Kafka (raw ads events)"]
  K --> FJ["Flink v1.8 Java job"]
  FJ -->|minute-level publish| BE["Ads Billing Engine"]
  BE --> R["Redis (campaign counters)"]
```

**📄 From the source:** The old Flink job maintained campaign daily totals and a large dedupe state of user IDs, plus logic for late events.

### New system (reconstructed from the text)

```mermaid
flowchart LR
  subgraph RT["Real-time attribution flow"]
    A2["App"] --> G2["Events Gateway"]
    G2 --> K2["Kafka (raw ads events)"]
    K2 --> FS["Flink SQL job (event time + watermark)"]
    FS -->|incremental counts| BE2["Ads Billing Engine"]
    BE2 --> R2["Redis (campaign counters)"]
  end

  subgraph Recon["Reconciliation ETL flow"]
    S3["Data lake (S3 raw events)"] --> ETL["Recon job (fixed interval)"]
    ETL -->|hourly totals, excluding current hour| BE2
  end
```

**📄 From the source:** The new system publishes **incremental counts** in real time, and a separate **recon job** periodically writes **total counts per campaign per hour** (excluding current hour) from the data lake to correct gaps and handle very late events.

## 4. How it works — step by step

### Running example: impressions for one campaign with late events

We’ll track campaign `c_101` and user `u_42`.

**📄 From the source:** Late events can happen if the user clicks but the app is killed, and the event is sent later during a sync. Event time is still “when the click happened.”

**💭 Assumption / hypothetical:** Raw event record:

```json
{
  "event_type": "IMPRESSION",
  "campaign_id": "c_101",
  "user_id": "u_42",
  "event_ts": "2026-11-29T10:00:36Z",
  "ingest_ts": "2026-11-29T10:01:30Z"
}
```

### 4.1 Real-time Flink SQL path (incremental counts)

1. **Ingest raw events from Kafka**
   - **📄 From the source:** Events flow from app → gateway → Kafka; Flink SQL job processes them.

2. **Assign event time and watermark**
   - **📄 From the source:** They use event time and a fixed watermark interval (illustrated as 60 seconds).
   - **📄 From related docs:** In Flink SQL, you declare an event-time attribute via a `WATERMARK` clause in the table DDL.

3. **Window into 60-second tumbling windows**
   - **📄 From the source:** They explain a TUMBLE window of 60 seconds.
   - **📄 From related docs:** `TUMBLE(TABLE ..., DESCRIPTOR(timecol), INTERVAL '60' SECOND)` assigns each row to a fixed window.

4. **Deduplicate within the window / short TTL horizon**
   - **📄 From the source:** They implement an aggregate UDF `adsDedupeCount` written in Java and use a local cache (Guava) for dedupe.
   - **🧠 Engineering knowledge:** A local cache-based dedupe is approximate in durability: it’s fast, but not “recoverable state” unless backed by Flink managed state or an external store.

5. **Emit incremental counts to the billing engine / Redis**
   - **📄 From the source:** The Flink SQL job publishes incremental counts to Redis in the Ads billing engine.

### Watermark worked example (small numbers)

**📄 From the source:** With a 60-second watermark delay, events arriving up to ~60 seconds late can still be counted in the intended window.

Let the window be \([10:00:00, 10:01:00)\).

- Event 1: event at `10:00:12`, ingested `10:00:48` → on time.
- Event 2: event at `10:00:36`, ingested `10:01:30` → still accepted if watermark hasn’t passed `10:01:00` by more than 60 seconds.
- Event 3: event at `10:00:24`, ingested `10:02:15` → dropped by the streaming job and handled by recon.

**🧠 Engineering knowledge:** Increasing watermark delay increases correctness for late events but increases result latency and state retention, which increases checkpoint cost.

### 4.2 Reconciliation (late events + downtime safety net)

6. **Recon job reads raw events from S3**
   - **📄 From the source:** Recon starts from the data lake on S3 and runs at a fixed interval.

7. **Recon computes hourly totals per campaign**
   - **📄 From the source:** Recon sends total counts per campaign per hour, excluding the current hour.

8. **Recon updates Redis with “only overwrite if greater”**
   - **📄 From the source:** Recon overwrites only if the new data is greater, and includes a rate limiter.
   - **🧠 Engineering knowledge:** This is a monotonic merge strategy that can reduce double-count risks when the recon job reruns, but it assumes totals are non-decreasing and that the source-of-truth computation is correct.

### Sequence diagram (real-time + recon correction)

```mermaid
sequenceDiagram
  autonumber
  participant App as App
  participant EG as Events Gateway
  participant K as Kafka
  participant Fl as Flink SQL job
  participant BE as Billing Engine
  participant Red as Redis
  participant DL as Data lake "S3"
  participant Recon as Recon job

  App->>EG: Send impression/click events (possibly delayed)
  EG->>K: Produce raw ads events
  Fl->>K: Consume raw ads events
  Fl->>Fl: Event-time windows + watermark + dedupe
  Fl->>BE: Publish incremental deltas per campaign per minute
  BE->>Red: INCRBY campaign counters
  Recon->>DL: Read raw events (hourly partitions)
  Recon->>Recon: Aggregate totals per campaign per hour
  Recon->>BE: Write corrected hourly totals (excluding current hour)
  BE->>Red: Update counters (overwrite if greater)
```

## 5. Deep dive — internals

### 5.1 Why “daily totals” + large dedupe state is a worst-case design for stability

- **📄 From the source:** Old job stored daily updated totals and user IDs for dedupe, with late-event support. State reached 150 GB.

**🧠 Engineering knowledge: state growth mechanism**
- Suppose you dedupe per `(campaign_id, user_id)` for TTL \(T\).
- If the unique users per campaign per hour is \(U\), then state size is \(O(U \times T)\).
- Late event tolerance effectively forces larger TTL, even if most events are on time.

**🧠 Engineering knowledge: “daily totals” makes state a single point of truth**
- If you output “today’s total so far” from Flink state:
  - the state is the authoritative accumulator
  - losing it resets totals, requiring manual repair
- If you output incremental deltas:
  - losing state loses only *future* increments until recon corrects
  - historical truth can be recomputed from raw events

### 5.2 Flink keyed state, key groups, and why large state slows everything

**📄 From related docs:** Keyed state is partitioned with keyed streams; only local state for the current key is accessible. Keyed state is organized into key groups (unit of redistribution for rescaling).

**🧠 Engineering knowledge: what large keyed state implies operationally**
- **Restore time** scales with state size (you must load it).
- **Checkpoint size** scales with state size (you must snapshot it).
- Under load, state backend I/O can become the bottleneck (RocksDB compactions, snapshot uploads).

### 5.3 State backend choice: heap vs RocksDB (and incremental checkpoints)

**📄 From related docs:** Flink offers `HashMapStateBackend` (heap objects) and `EmbeddedRocksDBStateBackend` (serialized bytes in local RocksDB). RocksDB backend supports **incremental checkpoints**, but reads/writes are slower due to serialization.

**🧠 Engineering knowledge (practical guidance for 150 GB state)**
- 150 GB keyed state is rarely safe on-heap.
- It typically requires a RocksDB backend and careful tuning:
  - local disk IOPS
  - managed memory limits
  - checkpoint storage bandwidth

**Important boundary:**  
**📄 From the source:** Zomato does not explicitly say which backend they used. The backend discussion here is **🧠 engineering knowledge** about how Flink generally handles large state.

### 5.4 Checkpoints, backpressure, and why “big state” causes downtime

**📄 From the source:** Big checkpoints “complicated restoration” and caused “restart failures and significant downtime.”

**🧠 Engineering knowledge: checkpoint mechanics**
- In aligned checkpointing, barriers must propagate through the job.
- Under backpressure, barrier propagation slows, causing:
  - high “alignment time”
  - high checkpoint duration
  - higher chance of timeouts and restart loops

**📄 From related docs:** Flink supports **unaligned checkpoints** to mitigate heavy backpressure; unaligned checkpoints include in-flight buffered data, making checkpoint duration less dependent on barrier propagation.

### 5.5 Operator chaining: where it helps and where it can bite

**📄 From related docs:** Flink chains compatible operators into tasks, executed by a single thread, reducing overhead and improving throughput and latency.

**🧠 Engineering knowledge: implications for troubleshooting**
- Chaining can:
  - reduce serialization overhead (good)
  - make per-operator hotspots harder to isolate unless you inspect subtasks/metrics (tradeoff)
- If a sink (e.g., Redis writes) is slow, it can induce backpressure that propagates upstream, affecting window closure and checkpointing.

### 5.6 Watermarks: why Zomato moved late events to reconciliation

- **📄 From the source:** They picked a fixed watermark interval (illustrated 60 seconds) and noted events beyond that are rare and handled by recon.

**🧠 Engineering knowledge: the core trade**
- Larger watermark delay:
  - more late events counted in streaming path (better immediacy)
  - but longer windows stay “open,” increasing state retention and output latency
- Smaller watermark delay:
  - lower latency and smaller state
  - but more events are dropped and must be corrected later

**This is the architectural insight in the post:** use recon to keep the streaming job fast and bounded.

### 5.7 Recon job design: why “exclude current hour” is a correctness technique

**📄 From the source:** Recon sends totals per hour excluding the current hour.

**🧠 Engineering knowledge: why this helps**
- The “current hour” is still receiving events and late arrivals; recomputing it repeatedly can create churn and conflicting writes.
- By only reconciling “closed” hours, you:
  - reduce write amplification
  - make recon idempotency easier (hour partitions are stable)

## 6. Scaling & performance math

### 6.1 Interpreting the 150 GB → 500 MB state reduction

**📄 From the source:** State reduced from **150 GB to 500 MB**.

\[
\frac{150\ \text{GB}}{0.5\ \text{GB}} = 300\times
\]

That matches the post’s “>99% reduction” claim because:
\[
1 - \frac{0.5}{150} \approx 99.67\%
\]

### 6.2 Why TTL dominates state size (explicitly hypothetical)

**💭 Assumption / hypothetical:** Dedupe state stores a `(campaign_id, user_id)` key per unique user impression for TTL \(T\).

Let:
- \(E\) = raw events/sec
- \(p\) = fraction of events that are unique `(campaign, user)` pairs (after upstream duplicates)
- TTL in seconds = \(T\)

Expected state keys:
\[
N \approx E \times p \times T
\]

If you reduce TTL from 24h to 2h:
\[
\frac{24}{2} = 12\times \ \text{fewer keys}
\]

The observed reduction (~300×) suggests additional effects beyond TTL:
- eliminating “daily total” accumulator state size amplification
- replacing durable Flink managed state with a smaller cache-based dedupe in the SQL job (**📄** they used Guava cache)
- changing what needs to be retained at all (late events moved to recon)

### 6.3 Throughput to Redis: deltas vs totals

**📄 From the source:** Old system emitted “total daily updated count” every minute; new system emits incremental counts, and recon emits hourly totals.

**🧠 Engineering knowledge: why deltas scale better operationally**
- With totals, downstream must do “set value,” and if totals reset due to state loss, correctness breaks.
- With deltas, downstream can `INCRBY`, and recon can correct with periodic authoritative totals for closed hours.

## 7. Design decisions & alternatives

### 7.1 Stream-only dedupe vs stream + reconciliation

| Approach | Pros | Cons |
|---|---|---|
| **All dedupe in Flink streaming job** | Immediate correctness, simple mental model | Large TTL → huge state → checkpoint/recovery pain |
| **Bounded streaming + recon** (Zomato) | Bounded state, better stability, late events handled without inflating streaming TTL | Requires batch pipeline + merge semantics; “final correctness” arrives later |

### 7.2 Flink SQL vs DataStream Java

- **📄 From the source:** They migrated from Java to Flink SQL and upgraded from Flink 1.8 to 1.17.

**🧠 Engineering knowledge: tradeoffs**
- SQL can reduce custom code and centralize optimizations in the planner/runtime.
- But custom UDFs can reintroduce operational risk if they rely on local caches instead of managed state.

### 7.3 Other dedupe options (generic)

**🧠 Engineering knowledge:**
- Approximate dedupe (Bloom filter) to reduce memory (false positives must be acceptable).
- Kafka compacted topics keyed by `(campaign_id, user_id)` for dedupe (shifts cost and changes latency).
- External dedupe store (Redis/set) (adds dependency latency and operational complexity).

## 8. Failure scenarios & operations

### 8.1 Failure table (new design)

| Failure | Detection | Impact | Recovery | Prevention / mitigation |
|---|---|---|---|---|
| Flink SQL job downtime | Flink alerts, lag | Missed real-time deltas | Recon corrects closed hours; real-time resumes | HA deployment, autoscaling, safe upgrades |
| State loss / restart | Checkpoint failures, restart loops | Potential duplicate or missing deltas | Recon recomputes totals | Keep streaming state bounded, tune checkpoints, consider unaligned checkpoints under backpressure |
| Watermark too small | Late-event drop rate increases | Short-term undercount until recon | Recon corrects | Measure lateness distribution, tune watermark delay |
| Watermark too large | Output latency increases, more state retention | Slower feedback loop | Reduce delay | Use recon for rare late events; keep watermark bounded |
| Recon job lag | ETL monitoring | “Final truth” arrives late | Catch up by scaling ETL | Rate limiting + capacity planning; partitioned processing |
| Redis write failures | Error rates | Counters stale or wrong | Retry, replay deltas | Idempotent writes, backoff, dead-lettering |
| Timezone mismatch | Data validation checks | Incorrect window assignment | Fix config, replay | Explicit timestamp normalization and end-to-end tests |

### 8.2 Metrics to watch (what actually predicts failure)

**🧠 Engineering knowledge:**
- Flink:
  - checkpoint duration, alignment time, checkpoint failure reasons
  - backpressure metrics per operator/subtask
  - state size and (if RocksDB) compaction / I/O
- Pipeline correctness:
  - delta vs recon discrepancy rates
  - late-event distribution histogram
  - recon overwrite frequency (“overwrite if greater” triggers)

## 9. Critical evaluation

### Strengths

- **📄:** Bounded streaming state via TTL reduction and moving late events to recon.
- **📄:** Incremental counts reduce the “state loss resets everything” failure mode.
- **📄:** Shadow-mode migration and validation reduces rollout risk.

### Weaknesses / hidden assumptions

- **Local-cache dedupe durability**
  - **📄 From the source:** Dedup UDF uses a local cache (Guava).
  - **🧠 Engineering knowledge:** Cache-based dedupe may fail open on restarts/scaling unless carefully designed; recon must be treated as the true correctness backstop.

- **Monotonic overwrite rule**
  - **📄 From the source:** Recon overwrites only if the new data is greater.
  - **🧠 Engineering knowledge:** This assumes totals never decrease for “closed hours.” If late-arriving cancellations or corrections exist, “only if greater” could preserve an incorrect higher count.
  - **💭 Assumption / hypothetical:** For ads impressions/clicks, counts are likely monotonic, making this safe.

### Improvements (general, not Zomato-specific)

- Use an explicit “hourly partition key” in Redis so recon writes are idempotent per `(campaign, hour)` and a separate serving query sums hours.
- Track and alert on recon correction magnitude to detect upstream issues.
- If backpressure is a checkpoint issue, evaluate buffer debloating + unaligned checkpoints (Flink docs) rather than only scaling.

## 10. Interview angle (Staff / Principal)

### How to present this design in an interview

- Start with a reliability failure mode: **large Flink state → checkpoint pain → state loss → incorrect billing**.
- Show the key design pivot: **move from “state is the truth” to “raw events are the truth.”**
- Explain the two-layer pipeline:
  - streaming for low-latency deltas
  - batch recon for correctness and late events
- Define correctness clearly: “real-time is eventually correct within recon interval.”

### Follow-up questions with model answers

- **Q: Why does large Flink state cause downtime?**  
  **A:** Large state increases checkpoint size and duration and slows restores. Under backpressure, checkpoint barriers propagate slowly, raising timeout risk. Restarts become longer and more failure-prone.

- **Q: Why switch from daily totals to incremental deltas?**  
  **A:** Daily totals make the Flink state the single point of truth. Deltas let you rebuild truth from raw events and correct with recon, limiting the blast radius of state loss.

- **Q: How do watermarks relate to correctness and latency?**  
  **A:** Watermarks bound out-of-order tolerance. Larger delay improves late-event correctness but increases latency and state retention. Recon allows you to keep watermark delay small while still correcting rare late events.

### Common mistakes

- Treating “dedupe TTL” as just a business setting; it’s also a core scaling knob for state size and checkpointing.
- Using local caches in streaming UDFs without acknowledging restart semantics.
- Not defining a merge strategy between deltas and recon totals, causing double counting.

## 11. Key insights & reusable patterns

- **Bounded-state streaming + reconciliation** is a robust pattern for business-critical counters.
- **Incremental outputs** reduce dependence on long-lived state continuity.
- **Watermark delay** is a product decision as much as an engineering parameter.
- **State size is a first-class SLO input** because it determines checkpoint and recovery behavior.

## 12. Common misconceptions

- “If it’s real-time, reconciliation is unnecessary.”  
  Real-time pipelines fail; recon turns failures into bounded inaccuracies with automated correction.

- “Late events are rare, so you can ignore them.”  
  Late events can be financially meaningful. The right strategy is to bound real-time handling and correct later.

## 13. Revision cheat sheet

- Old design: Flink Java v1.8, daily totals + large dedupe state (user IDs) + late-event window → 150 GB state.
- New design: Flink SQL v1.17, incremental deltas + 2h dedupe TTL + watermark, plus S3-based recon emitting hourly totals.
- Flink internals to remember:
  - keyed state partitioning by key groups
  - state backend tradeoffs (heap vs RocksDB, incremental checkpoints)
  - backpressure impacts checkpoint barrier alignment
  - operator chaining reduces overhead but can hide hotspots

## 14. Self-test questions

Q1: Why does reducing dedupe TTL reduce state size so dramatically?
<details><summary>Answer</summary>
Because exact dedupe requires remembering “seen” keys for the full TTL horizon. If the rate of unique keys is roughly steady, the number of remembered keys is proportional to TTL. Smaller TTL means fewer retained keys, smaller snapshots, faster checkpoints, and faster recovery.
</details>

Q2: What is the main correctness difference between “daily totals” and “incremental deltas”?
<details><summary>Answer</summary>
Daily totals rely on continuous state correctness, losing state resets truth. Incremental deltas can be recomputed/validated from raw events and corrected by reconciliation, making state loss less catastrophic.
</details>

Q3: What does a watermark do in event-time processing?
<details><summary>Answer</summary>
A watermark signals progress in event time and allows the engine to close windows and emit results once it believes no earlier events will arrive within the lateness bound. It is the mechanism that trades off latency vs tolerance for late/out-of-order events.
</details>

## References

- Zomato Engineering: [Eliminating Bottlenecks in Real-Time Data Streaming, A Zomato Ads Flink Journey](https://www.zomato.com/blog/eliminating-bottlenecks-in-real-time-data-streaming-a-zomato-ads-flink-journey/)
- Flink:
  - [Flink architecture (tasks and operator chains)](https://nightlies.apache.org/flink/flink-docs-stable/docs/concepts/flink-architecture/)
  - [Operators overview (chaining controls)](https://nightlies.apache.org/flink/flink-docs-stable/docs/dev/datastream/operators/overview/)
  - [Stateful stream processing (keyed state)](https://nightlies.apache.org/flink/flink-docs-stable/docs/concepts/stateful-stream-processing/)
  - [State backends (RocksDB backend, incremental checkpoints)](https://nightlies.apache.org/flink/flink-docs-stable/docs/ops/state/state_backends/)
  - [Checkpointing](https://nightlies.apache.org/flink/flink-docs-stable/docs/dev/datastream/fault-tolerance/checkpointing/)
  - [Checkpointing under backpressure (unaligned checkpoints)](https://nightlies.apache.org/flink/flink-docs-stable/docs/ops/state/checkpointing_under_backpressure/)
  - [Time attributes + WATERMARK in SQL](https://nightlies.apache.org/flink/flink-docs-stable/docs/concepts/sql-table-concepts/time_attributes/)
  - [Windowing TVF (TUMBLE)](https://nightlies.apache.org/flink/flink-docs-stable/docs/sql/reference/queries/window-tvf/)
