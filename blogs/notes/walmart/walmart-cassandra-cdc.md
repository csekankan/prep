# Walmart’s Cassandra CDC Solution — Explained
> **Source:** [Walmart’s Cassandra CDC Solution](https://medium.com/walmartglobaltech/walmarts-cassandra-cdc-solution-6fc650031a3) · Walmart Global Tech · Jul 25, 2022
> **Concept:** 04-streaming-cdc-and-queues
> **Related sources used:** [Debezium Connector for Cassandra](https://debezium.io/documentation/reference/stable/connectors/cassandra.html) · [Redis Bloom filter](https://redis.io/docs/latest/develop/data-types/probabilistic/bloom-filter/)
> **Access notes:** The Medium article text was accessible. Several diagrams and performance tables are image-only (“view image in full size”) and were not extractable as text, so this note recreates the *architecture* of those diagrams and cites only the numeric results that appeared in text.
> **Reading time:** ~55 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)
📄 From the source: Walmart is building a modern data platform whose goal is to provide integrated, performant, automated **Change Data Capture (CDC)**: extract data changes from transactional databases and deliver them into the enterprise data lake. They say they are breaking down data silos “database by database.” As an example, their CDC implementation for Google Spanner reduced the time to enable a data pipeline from **days** to “a couple hours.”

📄 From the source: The team then tackled CDC for **Apache Cassandra**, focusing on **Cassandra 4.x**. Even though Cassandra 4.x improves CDC compared to Cassandra 3.x, they still consider Cassandra CDC “in its infancy” and call out several challenges that *must* be handled in a production pipeline:

- 📄 From the source: **Duplicate data** — one logical change can generate multiple CDC records because Cassandra replicates data across nodes. Their example deployment: **3 regions** (“3 rings”, one per region) with **replication factor = 3** in each ring, so one logical change can generate **\(3 \times 3 = 9\)** CDC log records.
- 📄 From the source: **Changed columns only** — Cassandra CDC logs contain only the columns that changed. If downstream needs full objects, you need a way to hydrate/merge changes.
- 📄 From the source: **Out of order** — change ordering is not guaranteed, so consumers must tolerate reordering.
- 📄 From the source: **Run local** — Cassandra exposes CDC via **CDC commit logs** on each node’s local filesystem. To read commit logs, it’s best to run an agent locally on every node. The agent must also remove processed CDC logs; if the local filesystem fills with CDC logs, it can take down the Cassandra node.
- 📄 From the source: **Missing changes** — Cassandra CDC commit logs do not capture changes from TTL expiration, range deletes, static columns, triggers, materialized views, secondary indices, or lightweight transactions (LWT). Walmart says they do not use these features, so they did not need to solve this.

📄 From the source: When Walmart started evaluating options for Cassandra 4.x CDC, there were only a couple:

- **Cassandra Commit Log Reader** — would require implementing an agent plus handlers for data changes.
- **DataStax Change Agent** — further along, but coupled to Pulsar (Walmart is heavily invested in Kafka).

📄 From the source: They then noticed a pull request adding a Cassandra 4.x commit log reader to **Debezium**, a popular open-source CDC platform. That pull request was merged into **Debezium 1.9**. This fit Walmart well because they were already using Debezium for other database CDC and publishing changes to Kafka.

📄 From the source: Debezium solved “read Cassandra commit logs → publish to Kafka,” but Walmart still needed to solve two hurdles:

1. **Near real-time processing**
2. **Duplicate data changes (deduplication)**

📄 From the source: **Near real-time processing.** They run Debezium on Cassandra nodes. Debezium monitors the Cassandra CDC commit log directory. The Cassandra 4.x Debezium connector (as described in the post) waits for an `.idx` file to be marked completed before processing the corresponding commit log file. The `.idx` name references the raw log filename (they give an example like `CommitLog-7-..._cdc.idx` tracking `CommitLog-7-....log`). Walmart enhanced Debezium by modifying code to continuously process commit logs as new data becomes available, instead of waiting for the commit log to be “completed” before sending messages to Kafka. They plan to later process files in parallel to keep up with high volume and catchup scenarios.

📄 From the source: **Deduplication.** Their key dedup requirements were:

- **Scale** — they could receive **60,000 data changes/second**.
- **State retention** — they do not want to send data already processed even if the process crashes and loses in-memory state.

📄 From the source: Flink seemed like a logical solution, but they chose a simpler approach by leveraging an existing internal tool called **DAQ (Data Acquisition Tool)**. DAQ already supported scaling via data partitioning and supported custom plug-ins, and it already ran for high-volume e-commerce databases. They asked: can they implement dedup as a DAQ plug-in? Answer: yes, by maintaining dedup state in a cache. They used **Redis**.

📄 From the source: Their end-to-end data flow is: Cassandra changes → Debezium reads commit logs and publishes CDC to “CDC Kafka” → DAQ consumes CDC Kafka, deduplicates via Redis (RedisBloom), and publishes to “deduplicated Kafka.” (This is their Diagram 2.)

📄 From the source: Redis helped with scale using **RedisBloom**, an implementation of a **Bloom filter**. Bloom filters are tiny in memory, and RedisBloom supports **bulk membership checks**, reducing network chattiness between DAQ and Redis.

📄 From the source: They also highlight Bloom filter disadvantages and how they mitigate them:

- **No deletion** — you cannot delete individual items from a Bloom filter. Their workaround is to partition Bloom filters by transaction time to the hour and set a Redis **TTL** on each hour’s filter. Keeping 3 days of state implies **72** hourly Bloom filters. They observed those 72 filters used around **5 GB** of Redis memory in their configuration.
- **False positives** — Bloom filters are probabilistic. A false positive in dedupe means the system might think it has seen a change before and drop it even though it hasn’t, which can cause missed data. They mitigate by hourly rotation and by setting a very low error rate such as **1 in 1,000,000**. They also recommend: if a use case cannot accept any data loss, use an **LRU cache** instead of a Bloom filter.

📄 From the source: **Performance.** They profiled Debezium Cassandra4 connector using `cassandra-stress-tool`, with clusters provisioned in Azure. Their described environment includes CDC Kafka with **24 partitions**, Cassandra with **3 nodes** (RF=3), each node **8 cores / 28 GB RAM**. They report Debezium JVM heap usage was **less than 1.75 GB** at **300K/min** processing rate. (The detailed chart values are image-only.)

📄 From the source: For the dedup solution, they ran three experiments (all on Azure). They describe environment: CDC Kafka with **15 partitions** for Experiments 1–2; DAQ dedupe app on **2 nodes** of **8 cores / 24 GB RAM**; Redis as a **6-node cluster** (3 masters + 3 replicas) with each node **8 cores / 16 GB**. For Experiments 1–2, they disabled writing to the deduplicated Kafka to stress Redis-based dedup at **1.5 million deduplicated records/minute**. In Experiment 3, they enabled a 24-partition deduplicated Kafka and increased CDC Kafka to **24 partitions**, ran on **3** DAQ VMs with error rate 1 in 1,000,000 and capacity 20 million, and reported **p95 batch processing time ~2 seconds** and throughput **623K/min**, claiming linear scaling by adding partitions and DAQ VMs. They also report Bloom filter memory with those settings: **~67 MB per hourly filter**, 72 filters → **~5.2 GB**.

📄 From the source: In conclusion, Cassandra CDC was an “interesting challenge.” They started with no good extraction solution and a complex dedupe design, then simplified the design (Occam’s Razor) into a scalable approach. Going forward, they plan to contribute back to Debezium with incremental commit log reading support, add an LRU cache option for dedupe, and continue to optimize.

## 📖 Keywords used in this note
| Term | Gist (what it means here) |
|---|---|
| CDC (Change Data Capture) | Streaming row changes (insert/update/delete) out of a source DB into downstream systems, instead of full reloads. |
| Cassandra | A distributed NoSQL database; writes are appended to a per-node commit log and replicated across nodes. |
| Cassandra 4.x | Cassandra major version that improves CDC plumbing, including index file updates that help more real-time reading. |
| Commit log | Cassandra’s local durable append-only log (write-ahead log) that records mutations; CDC is derived from it. |
| CDC commit logs / `cdc_raw` | Directory holding commit log segments relevant to CDC-enabled tables; consumers read and must delete them. |
| `.idx` file | An index file (Cassandra 4) that tracks safe offsets for commit log segments; used to avoid waiting for file completion. |
| Mutation | Cassandra internal unit representing one or more row updates in a commit log record. |
| Replication factor (RF) | Number of replicas per partition. RF=3 means three nodes store each partition’s data. |
| Region ring | Walmart’s term for a Cassandra deployment ring per region; multiple rings amplify duplicates. |
| Duplicate CDC events | Multiple records for one logical change due to replication and per-node CDC extraction. |
| Out-of-order delivery | CDC records may arrive in a different order than writes; consumers must reconcile by timestamps/versions. |
| Partial updates | CDC contains only changed columns (plus keys), not full row before/after images. |
| Hydration | Reconstructing a full object by merging partial updates into a stored “current state.” |
| Debezium | An open-source CDC platform that reads database logs and emits standardized change events, often to Kafka. |
| Debezium Cassandra connector | Debezium connector that reads Cassandra commit logs and publishes events; runs as a JVM process per node. |
| Kafka | Distributed log system used here as transport and buffering layer for CDC events and deduplicated events. |
| Kafka topic | A named Kafka log; Debezium typically writes per-table topics. |
| Kafka partition | A shard of a topic enabling parallelism; ordering is guaranteed only within a partition. |
| Consumer group | A group of consumers sharing partitions; each partition is processed by one consumer at a time in a group. |
| DAQ | Walmart internal Data Acquisition Tool that consumes Kafka, scales via partitioning, and supports plug-ins. |
| Plug-in | Custom extension logic within DAQ; used here to implement deduplication. |
| Deduplication | Removing replicated duplicates so downstream sees one logical change. |
| Redis | In-memory data store used as shared, durable-enough state cache for dedup across DAQ workers. |
| RedisBloom | Redis module implementing probabilistic structures like Bloom filters with bulk operations. |
| Bloom filter | Probabilistic set membership structure: “definitely not present” is exact, “present” can be false. |
| False positive | Bloom filter says an item exists when it was never inserted; in dedupe, this can drop true events. |
| Error rate | Target false-positive probability for Bloom filter initialization (e.g., \(10^{-6}\)). |
| Capacity | Expected number of items in Bloom filter; drives sizing. |
| TTL | Key expiration mechanism in Redis; used to drop entire per-hour Bloom filters. |
| LRU cache | Exact cache with eviction; avoids Bloom false positives but needs more memory. |
| Near real-time | CDC processing latency low enough to treat it as a stream (seconds-level), not batch-by-file. |
| Catchup | Backlog processing after downtime; requires higher throughput, often with parallelization. |
| `cassandra-stress-tool` | Tool used in the post to generate Cassandra load for profiling the connector. |
| `cdc_free_space_in_mb` | Cassandra config limiting CDC raw commit log space; if full, writes to CDC-enabled tables are rejected. |
| Snapshot | One-time reading of table contents to seed downstream state before streaming change logs. |

## TL;DR (5 bullets max)
- **Cassandra CDC produces duplicated, partial, and out-of-order change events**, so the pipeline must handle those explicitly.
- **Walmart uses Debezium on Cassandra nodes** to read commit logs and publish CDC into Kafka, and they modified it to process logs incrementally for **near real-time**.
- **Replication multiplies CDC volume** (example: 3 regions × RF=3 ⇒ **9** CDC records per logical change), making dedup mandatory.
- **Dedup is implemented in DAQ using RedisBloom**: hourly-partitioned Bloom filters with TTL provide scalable “seen” state across restarts.
- **Bloom filters trade correctness for efficiency**; Walmart recommends an **LRU cache** when even tiny data loss risk is unacceptable.

## 1. Prerequisites — concepts you need first

### 1.1 Cassandra replication and why it creates duplicates

**What it is:** Cassandra stores multiple replicas of each partition across nodes (RF). A write is applied on each replica.

**Why it matters here:** CDC reads per-node commit logs. If you read from all nodes (necessary), you see the same logical write replicated multiple times.

**How it works (tiny example):**

💭 Assumption / hypothetical: RF=3, one region.

- Row key `order_id=42` has replicas on nodes A, B, C.
- One logical UPDATE is written to A, B, C.
- CDC readers on A/B/C each emit an event → 3 duplicates.

Now add 3 regions (as in the blog’s example) and you can get 9 duplicates.

### 1.2 Kafka partitions and consumer groups (scaling knob)

**What it is:** A Kafka topic is split into partitions. A consumer group can read partitions in parallel.

**Why it matters here:** Walmart’s numbers and design revolve around partitions (15 vs 24). DAQ scales by partitioning; dedupe throughput depends on parallelism.

**How it works (tiny example):**

💭 Assumption / hypothetical: The CDC topic has 24 partitions and the consumer group has 8 DAQ instances. Each DAQ instance owns about 3 partitions, so total throughput scales roughly with partitions × instances (until Redis/Kafka becomes bottleneck).

### 1.3 Commit logs and “safe offsets” (why `.idx` matters)

**What it is:** A commit log segment is appended over time. A reader needs to know where it can safely stop reading without hitting partial records.

**Why it matters here:** The blog’s “near real-time” hurdle is specifically about avoiding waiting for a segment to be fully completed.

**How it works (tiny example):**

```text
Segment bytes:  [.....complete records.....][partial record being written]
Safe offset:                                 ^
```

If you read past the safe offset, parsing can fail or produce corrupt events.

### 1.4 Debezium’s job in a CDC pipeline (standardize events)

**What it is:** Debezium reads database logs and converts raw low-level changes into standardized “change events” with metadata.

**Why it matters here:** Walmart adopted Debezium because it was already their CDC framework for other databases and could publish into Kafka.

**How it works (tiny example):**

- Input: Cassandra commit log mutation: “PK=42, set status=SHIPPED”
- Output: Kafka event with key=42 and value containing operation type, changed columns, and source metadata.

### 1.5 Bloom filters (dedupe at massive scale)

**What it is:** A Bloom filter is a probabilistic set membership structure. It guarantees no false negatives, but allows false positives.

**Why it matters here:** Walmart needs to answer “have we seen this change?” at up to tens of thousands of events/sec with bounded memory.

**How it works (tiny numeric example):**

💭 Assumption / hypothetical: a Bloom filter uses a bit array of 16 bits and 2 hashes.

- Insert A sets bits at positions {3, 10}.
- Insert B sets bits at {10, 12}.
- Query C checks {3, 12} → both 1 → “present” (false positive).

In dedupe, that false positive can cause a real event to be dropped.

### 1.6 TTL rotation (making non-deletable state expire)

**What it is:** Because Bloom filters don’t support deletion, you rotate to a new filter per time bucket and expire old buckets using TTL.

**Why it matters here:** Walmart uses one Bloom filter per hour and keeps ~3 days (72 filters) to bound memory.

**How it works (tiny example):**

- Bloom keys: `bf:cdc:2022-07-25T10`, `bf:cdc:2022-07-25T11`, ...
- TTL: 72 hours
- As time moves forward, old keys disappear automatically.

## 2. The problem

### Context and requirements

📄 From the source: Walmart wants a CDC platform that is easy to onboard and runs “database by database.” For Cassandra CDC, they need:

- Kafka-based CDC output (not Pulsar)
- near real-time latency (avoid waiting for commit log completion)
- deduplication at scale (60k/sec)
- state retention across crashes
- operational safety on Cassandra nodes (don’t fill disks)
- tolerance for partial columns and out-of-order changes

### Previous approaches and why they didn’t fit

📄 From the source: Commit Log Reader meant building a custom agent + handlers. DataStax agent was tied to Pulsar. Both were misaligned with Walmart’s standardization on Debezium + Kafka.

### Why a new design is necessary

📄 From the source: Cassandra CDC constraints (duplicates, partial updates, out-of-order, local disk lifecycle) are fundamental properties, not “bugs.” So the pipeline must be designed end-to-end to handle them.

## 3. The solution at a glance

```mermaid
flowchart LR
  subgraph Cas["Cassandra cluster"]
    N["Nodes (per region, RF replicas)"]
  end

  subgraph NodeSide["Runs on every Cassandra node"]
    CR["cdc_raw commit log segments + .idx"]
    DZ["Debezium Cassandra connector (JVM)"]
  end

  subgraph Kafka["Kafka"]
    C1["CDC Kafka topics (per table)"]
    C2["Deduplicated Kafka topics"]
  end

  subgraph Dedupe["Walmart DAQ dedupe layer"]
    DQ["DAQ consumers (scaled by partitions)"]
    PL["Dedup plug-in"]
    RD["Redis cluster"]
    BF["RedisBloom hourly Bloom filters (TTL)"]
  end

  N --> CR
  DZ -->|"read commit logs incrementally"| CR
  DZ -->|"publish CDC events"| C1
  DQ -->|"consume CDC"| C1
  DQ --> PL
  PL <-->|"BF.MEXISTS / BF.MADD (bulk)"| BF
  BF --> RD
  PL -->|"publish deduped"| C2
```

📄 From the source: Debezium produces CDC events from Cassandra commit logs into Kafka. Because replication causes duplicates, DAQ consumes the CDC stream and deduplicates it at scale using RedisBloom. The output is a deduplicated Kafka stream that downstream systems can hydrate and load into the enterprise data lake.

## 4. How it works — step by step

### Running example (concrete data)

💭 Assumption / hypothetical: A CDC-enabled Cassandra table:

```sql
CREATE TABLE ecom.orders_by_id (
  order_id bigint PRIMARY KEY,
  status text,
  ship_city text,
  updated_at timestamp
) WITH cdc=true;
```

An app updates only two columns:

```sql
UPDATE ecom.orders_by_id
SET status='SHIPPED', updated_at='2022-07-25T10:03:12Z'
WHERE order_id=42;
```

### Numbered flow

1. 🧠 Engineering knowledge: Cassandra applies the write to multiple replicas (RF, potentially across regions).
2. 🧠 Engineering knowledge: Each replica appends a mutation to its local commit log; CDC-enabled segments become visible in `cdc_raw`.
3. 📄 From the source: Debezium on each node monitors CDC commit logs and (after Walmart’s enhancement) processes new data incrementally, emitting events to Kafka without waiting for segment completion.
4. 📄 From the source: Debezium publishes CDC records into Kafka (CDC Kafka topics).
5. 📄 From the source: DAQ consumes CDC Kafka and runs a dedup plug-in.
6. 📄 From the source: The plug-in checks RedisBloom hourly Bloom filters in bulk to see if events were already processed.
7. 📄 From the source: DAQ publishes unseen events to a deduplicated Kafka topic; duplicates are dropped.
8. 📄 From the source: Downstream can hydrate partial updates and load to the data lake.

### Sequence diagram

```mermaid
sequenceDiagram
  participant App as Application
  participant Cas as Cassandra replica
  participant Raw as cdc_raw + idx
  participant Dbz as Debezium (node-local)
  participant Cdc as Kafka: CDC topic
  participant Daq as DAQ consumer
  participant Red as RedisBloom
  participant Ded as Kafka: dedup topic

  App->>Cas: UPDATE order_id=42 (partial columns)
  Cas->>Raw: Append mutation to commit log segment
  Dbz->>Raw: Read new bytes safely (incremental)
  Dbz->>Cdc: Produce CDC event (partial columns)
  Daq->>Cdc: Poll batch
  Daq->>Red: BF.MEXISTS fingerprints[]
  alt not seen
    Daq->>Red: BF.MADD fingerprints[]
    Daq->>Ded: Produce deduped event
  else seen
    Note over Daq: Drop duplicate
  end
```

## 5. Deep dive — internals

### 5.1 Duplicate amplification: the “hidden multiplier” you must budget for

In simple terms: replication means the CDC stream can be many times larger than the logical write stream.

📄 From the source: With 3 regions and RF=3, a single logical change can create 9 CDC log records.

Worked example (math):

💭 Assumption / hypothetical:

- Logical writes: 60,000/sec (the scale number in the blog).
- Duplicate multiplier: 9 (blog example).

\[
60{,}000 \times 9 = 540{,}000 \text{ CDC records/sec}
\]

Even if the actual multiplier is smaller in many clusters, this illustrates why a naïve downstream “just process events” design can collapse without dedupe and partitioned scaling.

### 5.2 Cassandra 4 `.idx` files and incremental commit log reading (near real-time)

In simple terms: Cassandra 4 provides an index “high-water mark,” enabling a reader to tail commit logs safely instead of waiting for the file to complete.

📄 From the source: The connector originally waited for `.idx` completion; Walmart changed it to continuously process new data.

📄 From the related Debezium docs: Cassandra 4 updates an index file on every segment fsync and Debezium supports real-time processing via `commit.log.real.time.processing.enabled=true` (with polling controlled by `commit.log.marked.complete.poll.interval.ms`).

ASCII model:

```text
CommitLog-7-....log:  [ record ][ record ][ record ][ partial... ]
CommitLog-7-....idx:  "safe_offset = end of last complete record"
```

What “incremental processing” must do (worked checklist):

1. Read bytes from last_offset → safe_offset
2. Parse complete mutations only
3. Emit events to Kafka
4. Persist last_offset so restart resumes safely

### 5.3 Debezium Cassandra connector architecture (what runs where)

In simple terms: it’s a JVM process on each Cassandra node that reads local `cdc_raw` segments, transforms mutations into events, and publishes to Kafka.

📄 From the related Debezium docs: The connector must be deployed locally on each node and deletes commit logs after processing; deletion matters because CDC logs otherwise fill disk and can cause writes to be rejected.

Architecture sketch:

```mermaid
flowchart LR
  CR["Cassandra cdc_raw directory"] --> W["Watcher"]
  W --> R["CommitLogReader\n(deserialize mutations)"]
  R --> X["Transform → Debezium event\n(key + payload + metadata)"]
  X --> P["Kafka producer"]
  X --> S["Checkpoint store\n(file + position)"]
  P --> K["Kafka topics\n(prefix.keyspace.table)"]
```

Operational note (why per-node is non-negotiable):

📄 From the source: commit logs are local and must be read locally; you also need local cleanup to avoid disk filling.

### 5.4 Snapshot vs streaming (bootstrapping downstream correctness)

In simple terms: CDC logs usually don’t contain full history, so you often need a snapshot to seed downstream state before applying streaming changes.

📄 From the related Debezium docs: The Cassandra connector can perform an initial snapshot by default, and offers snapshot modes such as `initial`, `always`, and `never`.

Snapshot modes table (design view):

| Mode | When it runs | Why you’d choose it | Risk |
|---|---|---|---|
| `initial` | Once at first start | Bootstrap state, then stream | Load spike; incomplete snapshot restart repeats |
| `always` | When new CDC-enabled tables appear | Automatic onboarding | Repeated load; operational surprise |
| `never` | Never | Lowest startup cost | Missing history unless logs contain full history |

### 5.5 Event shape: partial columns and metadata (why hydration exists)

In simple terms: Cassandra commit logs don’t contain full “before” images, so CDC events often contain only changed columns and keys.

📄 From the source: “Change columns only.”

📄 From the related Debezium docs: Cassandra change events do not include a `before` field; commit logs record only modified columns (except keys).

Worked example (what a CDC event might look like):

💭 Assumption / hypothetical (schematic, not exact Debezium JSON):

```json
{
  "op": "u",
  "key": { "order_id": 42 },
  "after": { "status": "SHIPPED", "updated_at": "2022-07-25T10:03:12Z" },
  "source": {
    "keyspace": "ecom",
    "table": "orders_by_id",
    "commitlog_file": "CommitLog-7-...log",
    "commitlog_pos": 123456,
    "max_ts_micros": 1658743392000000
  }
}
```

Hydration merge sketch:

```text
state[42] = {status:"PAID", ship_city:"BLR", updated_at:t1}
event[42] = {status:"SHIPPED", updated_at:t2}
merge     = {status:"SHIPPED", ship_city:"BLR", updated_at:t2}
```

### 5.6 Deduplication fingerprints (why per-node offsets are the wrong key)

In simple terms: the dedupe key must be identical across replicas for the same logical change.

🧠 Engineering knowledge: Dedupe by `commitlog_file + position` fails because each replica writes to a different local commit log.

📄 From the related Debezium docs: event metadata includes affected keyspace/table and “maximum timestamp of the partition update in microseconds,” plus commit log file and position.

Worked example: same mutation on two replicas

💭 Assumption / hypothetical: Replicas share the mutation timestamp, but not file/pos.

| Replica | file:pos | PK | maxTsMicros | Dedupe fp candidate |
|---|---|---:|---:|---|
| Node A | `log1:120934` | 42 | 1658743392000000 | `hash(table,42,1658743392000000)` |
| Node B | `log9:88441` | 42 | 1658743392000000 | `hash(table,42,1658743392000000)` |

This dedupes across replicas because fp matches.

When it can fail (design caveats):

- concurrent writes with same timestamp resolution
- client-supplied timestamps with skew

If strict correctness is required, include a digest of changed column names/values in the fingerprint (at higher CPU cost).

### 5.7 RedisBloom bulk operations (why batching is the core optimization)

In simple terms: bulk membership checks turn “N Redis calls” into “1 Redis call per batch,” which is often the difference between working and not working.

📄 From the source: They used bulk calls to reduce network chattiness.

📄 From the related Redis docs: RedisBloom supports `BF.MEXISTS` and `BF.MADD` for bulk checks/inserts.

Worked example (ties to the blog’s “batch size 3.5K” mention):

```text
batch_size = 3500
fingerprints = [fp1, fp2, ... fp3500]

seen = BF.MEXISTS(bf:cdc:2022-07-25T10, fingerprints...)
new  = fingerprints where seen[i] == 0
BF.MADD(bf:cdc:2022-07-25T10, new...)
publish(new)
```

Back-of-envelope RPC math:

💭 Assumption / hypothetical: 25k events/sec (1.5M/min stress), batch=3500.

- batches/sec ≈ 7.1
- Redis calls/sec ≈ 2 × 7.1 ≈ 14

That’s much cheaper than per-event calls (≈50k/sec).

### 5.8 Hourly rotation + TTL (bounded state without deletion)

In simple terms: you can’t delete from a Bloom filter, so you expire the entire per-hour filter with TTL.

📄 From the source: They partition by hour and use TTL; 3 days retention → 72 filters.

Diagram:

```mermaid
flowchart TD
  E["Event has txn_time"] --> H["hour_bucket = floor(txn_time,1h)"]
  H --> K["Bloom key bf:cdc:YYYY-MM-DDTHH"]
  K --> Q["BF.MEXISTS / BF.MADD (bulk)"]
  K --> X["EXPIRE key 72h"]
```

Tradeoff: duplicates older than your retention window can reappear, because you “forget” once keys expire.

### 5.9 Bloom filter sizing and memory sanity-check (why ~67 MB makes sense)

In simple terms: Bloom size grows with capacity \(n\) and with \(\log(1/p)\) where \(p\) is false positive rate.

📄 From the source: For capacity 20 million and error rate 1e-6, they observed ~67 MB per hourly Bloom filter.

Worked math (engineering sanity check):

🧠 Engineering knowledge: Approx bits needed:

\[
m \approx - \frac{n \ln p}{(\ln 2)^2}
\]

Let \(n=20{,}000{,}000\), \(p=10^{-6}\).

```text
ln(p) ≈ -13.8155
(ln 2)^2 ≈ 0.48045
m ≈ 20,000,000 * 13.8155 / 0.48045 ≈ 575,000,000 bits
bytes ≈ 575,000,000 / 8 ≈ 71.9 MB
```

That’s in the same ballpark as the blog’s ~67 MB, which increases confidence that the reported number is realistic.

### 5.10 Cassandra CDC “missing changes” (what you must validate in your own system)

In simple terms: certain Cassandra features don’t produce CDC records, so your lake can silently diverge from source if you rely on those features.

📄 From the source: Not captured: TTL, range deletes, static columns, triggers, materialized views, secondary indices, LWT.

Impact table:

| Feature | What CDC misses | What breaks | Mitigation |
|---|---|---|---|
| TTL expiry | “row expired” transitions | Downstream retains stale rows | Reconciliation jobs; explicit expiry tracking |
| Range deletes | bulk deletes | Downstream retains deleted slices | App-level delete logs; avoid range deletes on CDC tables |
| Triggers/MVs | side-effect updates | Derived tables diverge | Treat derived tables as recomputable; CDC only source table |
| LWT | certain consensus writes | “important writes” might be missing | Validate assumptions; use alternate audit log |

📄 From the source: Walmart did not need to address this because they do not use those features.

### 5.11 Commit log lifecycle and disk safety (how CDC can hurt the source DB)

In simple terms: if you don’t delete processed `cdc_raw` segments fast enough, you can fill the directory and Cassandra can start rejecting writes.

📄 From the source: Reader must remove CDC commit logs; filling the filesystem can take down a node.

📄 From the related Debezium docs: If CDC free space fills, writes to CDC-enabled tables are rejected; the connector deletes logs by default.

Worked example (capacity pressure):

📄 From the related Debezium docs: `cdc_free_space_in_mb` default is 4096 MB.

💭 Assumption / hypothetical:

- Segment size ~32 MB
- Max segments ≈ \(4096/32 \approx 128\)

If the connector is down long enough that >128 segments accumulate, you are at risk of write rejection.

```text
cdc_raw capacity: 4096 MB
backlog segments: 130
result: Cassandra starts rejecting writes to CDC-enabled tables
```

### 5.12 Performance: mapping the blog’s numbers to pipeline stages

In simple terms: the post reports throughput at different places (Debezium, Redis dedupe stress, and end-to-end), so you must not compare them as if they are the same metric.

📄 From the source: They cite 60k changes/sec requirement, <1.75 GB heap at 300K/min Debezium rate, dedupe stress at 1.5M/min, and end-to-end 623K/min with p95 2 sec per batch.

Numbers map table:

| Metric | Converted | Pipeline stage | What it includes |
|---|---:|---|---|
| 60,000 changes/sec | 60k/sec | “input requirement” | Ambiguous whether logical changes or CDC records |
| 300K/min | 5k/sec | Debezium read+publish | Commit log read → Kafka produce |
| 1.5M/min | 25k/sec | Dedup stress | RedisBloom checks without writing dedup Kafka |
| 623K/min | 10.4k/sec | End-to-end | Read from CDC Kafka + dedupe + write to dedup Kafka |
| p95 2 sec/batch | — | End-to-end latency | Processing time across DAQ nodes (per blog) |

Interpretation guideline:

- If you enable writing to Kafka, you add serialization + broker IO, so throughput can drop (consistent with 25k/sec → 10k/sec).
- If duplicates are heavy, *input* can be much higher than *deduplicated output*, so you should track both separately.

## 6. Scaling & performance math

### Back-of-envelope: why batching matters more than raw CPU

💭 Assumption / hypothetical (based on blog’s batch mention):

- batch size \(B=3500\)
- throughput target \(R=25{,}000\) events/sec (1.5M/min)

Then:

- batches/sec \(= R/B \approx 7.1\)
- Redis calls/sec \(\approx 2 \times 7.1 \approx 14.2\) (one `BF.MEXISTS`, one `BF.MADD`)

If you instead did per-event calls, you’d need ~50,000 Redis ops/sec, which is much more likely to become the real bottleneck.

### 10x / 100x scaling

At 10x:

- Kafka partitions and DAQ workers must scale proportionally to keep lag bounded.
- Redis likely needs more shards/CPU, but memory can remain bounded by retention window (still 72 hourly filters if you keep 3 days).

At 100x:

- catchup becomes the dominant failure mode (backlog growth)
- you likely need parallel commit log processing (which the blog mentions as a future plan)
- you might need to revisit Bloom vs exact dedupe depending on correctness requirements

## 7. Design decisions & alternatives

### Why Debezium + Kafka

📄 From the source: Debezium Cassandra 4 support (merged in 1.9) fit Walmart’s existing Debezium usage and Kafka investment.

🧠 Engineering knowledge: Using Debezium typically reduces bespoke parsing/offset logic work and standardizes event formats, which makes downstream CDC consumers reusable across databases.

### Dedup options comparison

| Option | Pros | Cons | When to choose |
|---|---|---|---|
| RedisBloom (Bloom filter) | Tiny memory, fast bulk checks | False positives can drop events | Analytics / use cases tolerant of tiny miss risk |
| Exact LRU in Redis | Exact dedupe | Higher memory; tuning required | Correctness-critical pipelines |
| Kafka Streams state store | Kafka-native, exactly-once possible | Rebalances/state restore complexity | Teams already operating Kafka Streams |
| Flink state + checkpoints | Strong semantics, event-time tools | Operational complexity | Complex processing beyond dedupe |

📄 From the source: Walmart explicitly recommends LRU if no data loss can be tolerated.

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Debezium stops on node | Missing heartbeat/metrics | Lag grows; `cdc_raw` fills | Restart connector | Supervisor + alerts |
| `cdc_raw` full | Disk metrics; write errors | Writes rejected; node risk | Drain backlog; free space | Capacity + lag SLO |
| DAQ consumer lag | Kafka consumer lag | Delayed dedup output | Add partitions/DAQ | Autoscale on lag |
| Redis latency/outage | Redis metrics; timeouts | Dedupe stalls or misbehaves | Fail closed/open policy | Redis HA + circuit breakers |
| Bloom false positives | Hard; detect via reconciliation | Dropped events | Reprocess window | Lower error rate; exact store for strict use cases |
| TTL misconfigured | Key TTL monitoring | Dedupe forgets too early | Fix config; replay | Config validation |

## 9. Critical evaluation

Strengths:

- 📄 From the source: Simple end-to-end architecture that scales via Kafka partitions + DAQ workers.
- 📄 From the source: Bounded dedupe state memory via TTL rotation; reported ~5.2 GB for 72 filters in one config.
- 🧠 Engineering knowledge: Separating transport (Kafka) and state (Redis) makes operational responsibilities clear.

Risks / weaknesses:

- 📄 From the source: Bloom false positives can drop events (silent correctness risk).
- 🧠 Engineering knowledge: Hourly TTL rotation creates a dedupe window; duplicates older than the window reappear.
- 🧠 Engineering knowledge: “Partial + out-of-order” requires robust downstream merges; teams often underestimate this.

Improvements aligned with the post:

- 📄 From the source: Parallel commit log processing for catchup.
- 📄 From the source: Provide an LRU (exact) option for strict correctness.
- 🧠 Engineering knowledge: Add periodic reconciliation (snapshot vs lake) to detect silent misses early.

## 10. Interview angle (Staff / Principal)

### How to present it

Frame it as “Cassandra CDC constraints drive downstream design”:

- replication → duplicates
- commit logs → partial updates
- distributed writes → out-of-order
- local files → disk lifecycle risk

Then show how the design makes each constraint explicit and handled:

- Debezium per node to extract
- Kafka to buffer and parallelize
- DAQ + RedisBloom to dedupe at scale with bounded memory

### Follow-up questions (with answers)

1) How do you choose the dedupe fingerprint?

<details><summary>Answer</summary>
Use stable identifiers shared across replicas: table identity + primary key + mutation timestamp (or a hash of changed columns + timestamp). Do not use per-node commit log offsets. Validate by replaying known workloads and measuring dedupe effectiveness.</details>

2) What’s the consequence of a Bloom false positive in this design?

<details><summary>Answer</summary>
The system drops a real event because it mistakenly believes it was already processed, causing silent data loss. Mitigate by using a very low error rate, hourly rotation, and restricting Bloom-based dedupe to tolerant use cases; use an exact store (LRU/RocksDB/Flink) when strict correctness is required.</details>

3) Why is node-local CDC reading recommended?

<details><summary>Answer</summary>
Commit logs are local and reflect what that node stored. To capture all writes, you must read on every node; centralizing would miss writes stored on other nodes and also complicate disk lifecycle management.</details>

4) What’s the biggest operational risk?

<details><summary>Answer</summary>
Falling behind on processing and deletion of `cdc_raw` segments. If the directory fills its configured capacity, Cassandra can reject writes to CDC-enabled tables. You need lag/disk monitoring and reliable cleanup.</details>

5) How do you scale it?

<details><summary>Answer</summary>
Increase Kafka partitions and DAQ workers, and ensure Redis can handle bulk operations. For catchup, parallelize commit log processing and add backpressure to avoid overwhelming Cassandra disks.</details>

### Common mistakes

- Dedupe on commit log offsets (won’t dedupe across replicas).
- Assume CDC contains full rows, ignore hydration.
- Ignore `cdc_raw` disk lifecycle until it causes write failures.
- Use Bloom for strict correctness pipelines without reconciliation.

## 11. Key insights & reusable patterns

- **Replication-aware CDC always needs dedupe.**
- **Bulk state checks beat per-event RPCs** for throughput.
- **Time-bucketed probabilistic state** is a pragmatic way to bound memory when deletion isn’t supported.
- **Operate the source DB carefully**: CDC can create disk pressure and availability risk.

## 12. Common misconceptions

- “CDC provides ordered, complete row images.”  
  Cassandra CDC provides partial columns and ordering is not guaranteed.

- “Exactly-once Kafka eliminates duplicates.”  
  Duplicates can be generated before Kafka due to replication, so semantic dedupe is still needed.

- “Bloom filters are exact caches.”  
  Bloom filters can return false positives and cause dropped events.

## 13. Revision cheat sheet

- **Duplicate factor:** 3 regions × RF=3 ⇒ 9 CDC records/change (blog example).
- **Near real-time:** tail commit logs using `.idx` safe offsets (don’t wait for completion).
- **Dedup state:** RedisBloom hourly filters + TTL for bounded memory.
- **Correctness tradeoff:** Bloom = probabilistic; LRU/exact = safer.
- **Ops watchpoints:** `cdc_raw` disk usage, connector lag, consumer lag, Redis latency, TTL windows.

## 14. Self-test questions

1) Why does Cassandra CDC generate duplicates?

<details><summary>Answer</summary>
Because replication writes the same logical change to multiple nodes, and CDC reads each node’s commit log independently.</details>

2) Why does Cassandra CDC often contain only changed columns?

<details><summary>Answer</summary>
Commit logs store mutations (written columns + keys). Cassandra does not read the old row before writing, so CDC lacks a full “before” image.</details>

3) How does `.idx`-based incremental processing reduce latency?

<details><summary>Answer</summary>
It provides a safe offset boundary for a still-growing commit log segment, allowing the connector to process new complete records without waiting for the file to close.</details>

4) How does hourly TTL rotation help Bloom filter dedupe?

<details><summary>Answer</summary>
It bounds memory and effectively “deletes” old seen-state by expiring whole filters, since individual deletions aren’t possible in Bloom filters.</details>

5) When should you avoid Bloom filters?

<details><summary>Answer</summary>
When even tiny risk of dropped events is unacceptable. Use an exact store such as an LRU cache or a stateful streaming engine with checkpoints.</details>

6) What’s the primary availability risk of CDC on Cassandra?

<details><summary>Answer</summary>
If `cdc_raw` fills because the reader lags or fails to delete processed segments, Cassandra can reject writes to CDC-enabled tables and destabilize nodes.</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Data Acquisition goal | Provide integrated CDC into data lake, break silos database-by-database | 📰 plain English; §2 |
| Spanner onboarding result | Enable pipeline reduced from days to a couple hours | 📰 plain English |
| Focus | Discuss Cassandra 4.x CDC challenges and solution | 📰 plain English |
| Challenge: Duplicate Data | Replication causes duplicates; example 3 regions × RF=3 ⇒ 9 records/change | 📰 plain English; §5.1 |
| Challenge: Change Columns Only | CDC logs contain changed columns only; downstream hydrates | 📰 plain English; §5.5 |
| Challenge: Out of Order | Ordering not guaranteed; downstream must tolerate | 📰 plain English; §2; §12 |
| Challenge: Run Local | Best to run reader locally; must remove logs to prevent disk fill/node issues | 📰 plain English; §5.3; §5.11; §8 |
| Challenge: Missing Changes | TTL, range deletes, static cols, triggers, MV, secondary indexes, LWT not captured | 📰 plain English; §5.10 |
| Options | Commit Log Reader vs DataStax Change Agent; Pulsar mismatch | 📰 plain English; §2 |
| Debezium PR merged | Cassandra 4 commit log reader merged into Debezium 1.9 | 📰 plain English; §2 |
| Two hurdles | Need near real-time + dedupe | 📰 plain English; §2 |
| Diagram 1 gist | Connector monitors CDC dir, waits for `.idx` completion; `.idx` references `.log` | 📰 plain English; §5.2 |
| Enhancement | Modify to continuously process new data without waiting | 📰 plain English; §5.2 |
| Future plan | Process files in parallel for high volume/catchup | 📰 plain English; §9 improvements; §6 |
| Dedup requirements | Scale 60k/sec; retain state across crash | 📰 plain English; §2 |
| Flink considered | Flink logical; chose simpler approach | 📰 plain English; §7 |
| DAQ reuse | DAQ scales via partitioning; supports plug-ins | 📰 plain English; §3–§4; §7 |
| Redis dedup | Maintain state in Redis; use RedisBloom | 📰 plain English; §5.7 |
| Diagram 2 gist | Cassandra → Kafka (CDC) → DAQ dedupe → Kafka (dedup) | §3 diagram; §4 |
| Bloom filter pros | Small memory; bulk checks reduce chattiness | 📰 plain English; §5.7 |
| Bloom deletion workaround | Hourly partition + TTL; 3 days → 72 filters; ~5 GB example | 📰 plain English; §5.8 |
| Bloom false positives | Mitigate via rotation + low error rate; suggest LRU for strict correctness | 📰 plain English; §5.9; §7 |
| Debezium profiling env | Azure; CDC Kafka 24 partitions; Cassandra 3 nodes RF=3; 8 cores/28 GB | 📰 plain English |
| Heap result | Debezium heap < 1.75 GB at 300K/min | 📰 plain English; §5.12 |
| Dedupe test env | CDC Kafka 15 partitions; DAQ 2×8-core/24GB; Redis 6 nodes 8-core/16GB | 📰 plain English |
| Stress note | Disable writing to dedup Kafka to stress Redis dedupe at 1.5M/min | 📰 plain English; §5.12 |
| Scaling experiment | 24 partitions; 3 VMs; cap 20M; err 1e-6; p95 2s; 623K/min; linear scaling | 📰 plain English; §5.12; §6 |
| Bloom memory | ~67 MB per filter; 72 filters ~5.2 GB | 📰 plain English; §5.9 |
| Conclusion | Simplify design (Occam’s Razor), contribute back, add LRU option | 📰 plain English; §9 |

## References

- Walmart Global Tech: [Walmart’s Cassandra CDC Solution](https://medium.com/walmartglobaltech/walmarts-cassandra-cdc-solution-6fc650031a3)
- Debezium docs: [Debezium Connector for Cassandra](https://debezium.io/documentation/reference/stable/connectors/cassandra.html)
- Redis docs: [Bloom filter (RedisBloom)](https://redis.io/docs/latest/develop/data-types/probabilistic/bloom-filter/)
