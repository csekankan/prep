# How Agoda manages 1.8 trillion events/day on Kafka — Explained
> **Source:** [How Agoda manages 1.8 trillion Events per day on Kafka](https://medium.com/agoda-engineering/how-agoda-manages-1-8-trillion-events-per-day-on-kafka-1d6c3f4a7ad1) · Agoda Engineering · Sep 18, 2023 (originally published Jul 2021, later updated)
> **Concept:** 04-streaming-cdc-and-queues
> **Related sources used:** none (local cached mirror text only)
> **Access notes:** The source text was provided locally from a Freedium mirror; the **first line of the cached file is the Freedium mirror URL of the Medium post**. No images were captured, so diagrams below are recreated from the text.
> **Reading time:** ~55 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)
Agoda says they run Apache Kafka at a very large scale: **~1.8 trillion events/day** in 2023, with **~2× YoY growth on average**, and they have been using Kafka since **2015**.
They started with analytics use cases (feeding a data lake, near real-time monitoring and alerts), but over time Kafka also became:
- an **asynchronous API** inside the company,
- a way to **replicate data across on-premise data centers**,
- and a key part of **feeding and serving data** to/from ML pipelines.

At that scale, the post focuses less on “Kafka internals” and more on “operating Kafka as a platform”:

### 1) “Back to basics”: make producing to Kafka simple for most developers
In 2015 Agoda chose a **2-step logging architecture**:
- Applications use a **client library** that does *not* talk to Kafka directly.
  It only **writes events to disk** and handles simple file concerns (rotation, file locations).
- A separate daemon process on each host, called the **Forwarder**, reads the disk logs and **forwards events to Kafka**.
  The Forwarder also:
  - extracts metadata (topic, payload type),
  - tracks file offsets of what was sent,
  - deletes completed files.

Agoda calls out why they like this:
- It separates operational concerns away from app teams.
  The Kafka team owns the Forwarder rollout, monitoring, upgrades, and SLAs.
- The Kafka team can remotely reconfigure forwarding:
  route topics to different Kafka clusters, or block forwarding, without changing applications.
- The Kafka team can tune Kafka-producer behaviors (batching, compression, linger) centrally.
- They can roll out Kafka client fixes by upgrading the Forwarder instead of chasing app dependencies.
- The producer-side API is simplified: developers don’t need Kafka knowledge.
- They can enforce serialization standards (they mention **Avro** and **Schema Registry**).
- Disk write adds resilience during connectivity/Kafka issues.

They also acknowledge the key tradeoff:
- The architecture is more operationally complex (Forwarder must run everywhere),
- It increases latency, but gives resiliency and flexibility.

Agoda states this 2-step approach is **only for analytics data**.
They report **p99 end-to-end latency ~10s**, from app writing to disk → Forwarder sending → data ready to consume.
For some topics/clusters they can tune to **p99 ~1s** by using smaller batches (lower throughput).

For use cases needing **sub-second latency**, teams produce **directly to Kafka** using Kafka client libraries (bypassing the 2-step logging path).
They frame this as a balance:
- the bulk use case (they say **~85% of developers**) uses the 2-step simplicity,
- a smaller set uses direct Kafka for sub-second needs.

### 2) Cluster layout: many smaller clusters rather than one huge cluster per data center
They split Kafka clusters by **use case** rather than one “mega-cluster” per DC, for:
- isolation (limit blast radius),
- flexibility (hardware/config tailored to the use case).

Because Forwarders can be reconfigured per topic, they can transparently route a topic to a different cluster without changing producer apps.
They note consumers would still need changes, but routing changes are rare and often affect only a few teams (per-topic routing config).

They also call out a lesson: **“Don’t cheap out on ZooKeepers.”**
They provisioned dedicated physical ZooKeeper nodes (not colocated with Kafka brokers), with dedicated SSDs for ZK log and snapshot directories.
They say this has worked well, and they plan to migrate to newer Kafka versions that remove ZooKeeper dependency entirely.

### 3) Monitoring isn’t enough: build auditing so stakeholders trust the data
They started with classic monitoring:
- Kafka broker stats collected via **JMXTrans** → stored in **Graphite** → dashboards in **Grafana**.

But they wanted trust: that data is complete, reliable, accurate, and timely.
Inspired by **KAFKA-260**, they added **Kafka auditing**:
- A background thread in the client libraries (the same ecosystem used by the 2-step architecture) aggregates message counts into **time buckets** to generate audits asynchronously.
- Audit events are then delivered (again using the 2-step mechanism) into a separate Kafka cluster dedicated to audit information across all clusters.
- Audit data ends up in **Whitefalcon** (Agoda internal near real-time analytics platform) and **Hadoop**.
- The Kafka team uses Grafana and **Superset** to monitor and alert, and uses Whitefalcon to drill down and pinpoint issues.

The claimed benefit: at any point they can know how many events were sent across pipeline stages, giving a view into pipeline **accuracy and latency** beyond broker metrics alone.

### 4) Scaling: don’t use “% disk used” as the capacity signal
Their next challenge: knowing when a cluster needs more nodes.
They first used **% disk used**; they found it was a bad signal because Kafka retention is configurable per topic.

They moved to a holistic capacity measure:
- Choose a set of resource metrics (CPU, network, disk, partitions, etc.).
- For each metric, compare current value to an upper limit (max acceptable).
- Convert each to a utilization percentage.
- Take the **maximum** of these percentages as the cluster’s overall “capacity”.
  This yields a single number representing the dominant constraint.

Metrics they list (per cluster):
- Disk storage used
- Network utilization
- CPU utilization
- Total partitions per cluster
- Request handler average idle percentage

They set alert thresholds on the derived “overall capacity %” so the team can decide whether to investigate or expand.
They also found it useful when scaling down.

### 5) Healthy growth: attribute Kafka cost back to teams
They reached a point where Kafka and the data lake felt like a dumping ground.
To reduce waste, they attributed a **monetary cost** back to producers, similar to cloud cost allocation.

Their chosen allocation metric: **bytes sent** (producer usage).
They intentionally ignore consumer usage to avoid penalizing consumption and to keep the responsibility on producers to justify what they send/store.

They note a practical enabler: every topic has an owner team as part of topic creation.
For “cost per byte” they:
- take total Kafka cluster costs,
- combine with the cluster capacity model to extrapolate what “100% capacity” means in bytes/day,
- derive an estimated cost per byte for cost attribution models.

They report that this changed behavior: it incentivized teams to send less useless data, and later expanded into an Agoda-wide cost attribution effort.

### 6) Security maturity: authentication + ACLs
They describe a common evolution: at some point you need **Kafka authentication and ACLs**.
They started without it, when clusters were only for telemetry.
Later, they needed to:
- identify and deal with abusive users impacting cluster performance,
- and restrict access to some topics.

They say their 2-step approach gave some safeguards (they could block the Forwarder if there’s a flood),
but growth increased direct-to-Kafka usage and topic security requirements.

They built and released Kafka authentication & authorization in **2021**.
They also added extra components for credential generation/assignment and a self-service flow for teams to request credentials and ACLs.

They say this lets the Kafka team manage users, credential expiry, and topic-level allow/deny, and helps prevent sensitive data leaks.
They also mention they were testing certificate authentication and encrypted data over SSL (they expect a performance hit, but think it’s worth trying).

### 7) Operational scalability: invest in automation tooling
Finally, they emphasize tooling as cluster count grows.
They list examples:
- open-source tools: **Cruise Control**, **Kafka UI**,
- in-house: binary deployments, broker config propagation, rolling restarts,
- UIs for managing ACLs,
- and “constant lookout” for better tools.

### Conclusion + what’s next
They conclude that Kafka is scalable and robust, and that at scale the challenges are less about Kafka itself and more about:
- separating ops from dev teams,
- cluster layout and delivery mechanisms,
- knowing when to scale up/down,
- monitoring + auditing and visibility into usage and cost,
- safeguards for bad actors.

They also say one criticism of the Forwarder: because the app only writes to disk, it cannot get an acknowledgment that Kafka received the message.
They plan to improve the Forwarder by adding an endpoint that responds to the client library after Kafka has acknowledged the message.

## 📖 Keywords used in this note
| Term | Gist (what it means here) |
|---|---|
| Apache Kafka | A distributed append-only log used as a messaging/streaming backbone, where producers write records to topics and consumers read them. |
| Event | An application-emitted record (telemetry, analytics, replication signal, ML feature, etc.) sent through the Kafka pipeline. |
| Producer | The component that writes records into Kafka (either the Forwarder, or an app using Kafka client libs directly). |
| Consumer | The component that reads records from Kafka (analytics jobs, monitoring, replication, ML pipelines, etc.). |
| Broker | A Kafka server that stores partitions and serves produce/fetch requests. |
| Topic | A named stream of records in Kafka. A topic is split into partitions for scale. |
| Partition | An ordered shard of a topic. Order is guaranteed within a partition, not across partitions. |
| Offset | The monotonically increasing position of a record within a partition (and, in this blog, also “file offsets” for forwarder progress). |
| Retention | How long Kafka keeps records (time-based or size-based). Adjustable per topic, which breaks “% disk used” as a naive capacity signal. |
| 2-step logging architecture | Agoda’s producer path for analytics: app writes to disk via a simple client library, then a Forwarder daemon ships to Kafka. |
| Client library (disk logger) | The app-side library that writes events to disk and handles file rotation and file locations, without Kafka dependencies. |
| Forwarder | A Kafka-team-managed daemon that tails disk logs, batches/compresses, and produces into Kafka; also tracks progress and deletes completed files. |
| Daemon process | A long-running background service on a host (the Forwarder in this design). |
| Batching | Grouping many records into fewer produce requests to increase throughput at the cost of higher latency. |
| Compression | Compressing batches to reduce network and disk IO (CPU tradeoff). |
| Linger | A producer setting that waits briefly to accumulate a bigger batch (throughput up, latency up). |
| p99 latency | The 99th percentile end-to-end delay. The blog reports ~10s p99 for the 2-step analytics path, and tunable to ~1s p99 for some cases. |
| Asynchronous API | Using Kafka as a decoupled “send now, process later” interface between services and pipelines. |
| On-premise data center | Agoda’s physical data centers, across which Kafka is used for replication. |
| Data lake | A large analytic storage system fed by Kafka events (Agoda’s early Kafka use case). |
| Avro | A compact schema-based binary serialization format; mentioned as a standard the client libs can enforce. |
| Schema Registry | A service holding versioned schemas (e.g., Avro), used to enforce consistent serialization contracts across producers/consumers. |
| ZooKeeper | A coordination service used by older Kafka versions for metadata and controller election; Agoda runs it on dedicated nodes/SSDs and plans to migrate away. |
| SSD log/snapshot dirs (ZK) | ZooKeeper persists a transaction log and periodic snapshots; putting them on dedicated SSDs reduces IO contention and failure coupling. |
| JMX | Java Management Extensions, the mechanism Kafka exposes many broker/client metrics through. |
| JMXTrans | A tool that periodically reads JMX metrics and ships them to a metrics backend (Graphite in this post). |
| Graphite | A time-series metrics store used as the backend for Kafka broker metrics here. |
| Grafana | A dashboarding/alerting UI used to visualize Kafka metrics and the auditing pipeline’s health. |
| Auditing (Kafka pipeline) | Counting messages across pipeline stages and time buckets to validate completeness/timeliness beyond broker health metrics. |
| Time buckets | Fixed time windows (e.g., per minute) used to aggregate counts for auditing. |
| KAFKA-260 | A Kafka issue referenced as inspiration for adding auditing. |
| Audit cluster | A dedicated Kafka cluster whose purpose is to store audit events from all clusters. |
| Whitefalcon | Agoda’s internal near real-time analytics platform where audit data lands for drill-down and debugging. |
| Hadoop | A batch storage/compute ecosystem used here as an additional sink for audit data. |
| Apache Superset | A BI/analytics UI used for monitoring/drilldowns on audit data. |
| Cluster capacity % (max-of-metrics) | Agoda’s capacity signal: compute utilization% per resource vs upper limit, then take the maximum as the overall capacity. |
| Request handler avg idle % | A Kafka broker metric indicating how idle the request handling threads are (a proxy for saturation). |
| Bytes sent | The usage metric chosen for cost attribution, used to assign platform cost back to producing teams. |
| Topic ownership | A process where each topic has an owning team, enabling accountability for cost and access controls. |
| Authentication | Proving client identity when connecting to Kafka (e.g., SASL or mutual TLS). |
| Authorization / ACL | Rules defining who can read/write which topics. ACLs reduce abuse and prevent sensitive data leaks. |
| SSL/TLS | Encrypted transport; the blog mentions testing certificate auth and encrypted data over SSL despite a performance hit. |
| Cruise Control | An open-source tool for Kafka cluster balancing and resource-aware operations. |
| Kafka UI | A UI tool for inspecting Kafka clusters (topics, consumers, offsets), used operationally. |
| Rolling restart | Restarting brokers one by one to avoid taking the whole cluster down. |

## TL;DR (5 bullets max)
- **Agoda scaled Kafka to ~1.8T events/day** by treating it like a platform: operational separation, auditing, capacity modeling, cost allocation, and security.
- **Most producers don’t talk to Kafka**: apps log to disk; a Kafka-team-owned Forwarder batches/compresses and forwards to Kafka (p99 ~10s for analytics).
- **They run many clusters by use case**, not one mega-cluster, to isolate failures and tune hardware/config.
- **They added auditing** (time-bucket counts into a dedicated audit cluster, then Whitefalcon/Hadoop) so stakeholders trust completeness and timeliness.
- **They controlled growth** with a “max-of-metrics” capacity score and by attributing “bytes sent” cost to topic owner teams, plus auth+ACLs for abuse and data protection.

## 1. Prerequisites — concepts you need first
### Kafka’s log model: topics, partitions, offsets
**What it is:** Kafka stores records in append-only logs. A **topic** is split into **partitions**; each partition is an ordered sequence of records. Each record gets an **offset**.
**Why it matters here:** Agoda’s scale story depends on partitioning (parallelism), retention (storage), and offsets (both Kafka offsets and Forwarder file offsets).
**How it works (tiny example):** Suppose topic `booking_events` has 3 partitions. If you key by `booking_id`, all records for booking `B7` map to one partition, preserving order there:
```
P0: offset 100 ... 140
P1: offset 200 [B7 created] 201 [B7 paid] 202 [B7 cancelled]
P2: offset 300 ... 350
```
Consumers track “where they are” by remembering the last processed offset per partition.

### Producer throughput knobs: batching, compression, linger vs latency
**What it is:** A producer can accumulate records into a batch, optionally compress it, and send it as one request. `linger` (or similar buffering) can wait briefly to form bigger batches.
**Why it matters here:** Agoda’s Forwarder centralizes these knobs so the Kafka team can tune throughput/latency globally.
**How it works (tiny worked example):** Say you must publish **100,000 events/s**. If you send \(B\) events/request, then requests/s \(\approx 100{,}000/B\):
| Batch size \(B\) | Requests/s | Tradeoff |
|---:|---:|---|
| 1 | 100,000 | Low latency, very high overhead |
| 100 | 1,000 | Good throughput, moderate latency |
| 1,000 | 100 | Great throughput, higher tail latency |
Now add `linger`: if `linger=200ms`, the worst-case extra wait to fill a batch is ~200ms (plus any disk flush/poll delays in Agoda’s 2-step path). Bigger batches usually mean higher throughput, but higher p99 latency.

### Disk-as-buffer: durable local spooling before Kafka
**What it is:** Instead of producing directly to Kafka, you write events to disk first, then a separate process ships them to Kafka.
**Why it matters here:** This is Agoda’s main simplification mechanism (2-step logging). It trades latency for resilience and centralized operations.
**How it works (tiny example):** The app writes `event.log`. The Forwarder tails it. If Kafka is down for 2 minutes, events accumulate on disk, then ship once Kafka recovers (up to disk capacity and retention).

### Schema + serialization: Avro + Schema Registry (conceptually)
**What it is:** A schema defines fields and types. Avro encodes data compactly using a schema. A schema registry stores schema versions and IDs so producers/consumers agree.
**Why it matters here:** Agoda explicitly wants to enforce serialization standards centrally.
**How it works (tiny example):** A producer registers schema `SearchEvent:v3`, gets schema id `42`, then encodes each record as `[schema_id=42][avro-bytes...]`. Consumers decode using schema id 42.

### Capacity as “dominant constraint”: max-of-metrics model
**What it is:** Convert multiple resource metrics into comparable utilization percentages vs an upper bound, then take the maximum as the cluster “capacity used.”
**Why it matters here:** Agoda uses this to decide when to scale up/down, avoiding naive disk-only signals.
**How it works (tiny example):** Suppose limits are CPU 70%, Net 60%, Disk 75%, Partitions 200k. Current is CPU 50%, Net 58%, Disk 40%, Partitions 190k.
Utilizations: CPU \(50/70=71%\), Net \(58/60=97%\), Disk \(40/75=53%\), Partitions \(190/200=95%\). Overall capacity = max = **97%** (network bound).

### Kafka security basics: authentication vs authorization (ACLs)
**What it is:** Authentication answers “who are you?”; authorization (ACLs) answers “what are you allowed to do?”
**Why it matters here:** Once teams connect directly to Kafka, you need controls to prevent abuse and protect sensitive topics.
**How it works (tiny example):** Identity `team-ml` authenticates via SASL or mTLS, then ACLs allow `team-ml` to read `features_v1` but deny reading `payments_sensitive`.

## 2. The problem
- **Context (scale + diversity of use cases)** (📄 From the source): Kafka went from “analytics pipeline” to “platform backbone” with ~2× YoY growth on average, hitting ~1.8T events/day in 2023.
- **Platform challenge** (📄 From the source): More teams produce events; use cases include replication and ML pipelines, which introduces stricter requirements around reliability, security, and operations.
- **Operational reality** (🧠 Engineering knowledge): At large scale, the “hard part” becomes standardization (schemas, client behavior), blast-radius management (multi-cluster layouts), observability (audits, not just broker health), and incentives (cost attribution).
- **Why the new design is needed** (📄 From the source): Without platform mechanisms, Kafka becomes a dumping ground, scaling decisions are reactive or wrong, and abuse/sensitive-data risks grow as direct access increases.

## 3. The solution at a glance
```mermaid
flowchart LR
  subgraph Host["Application host"]
    App["App service"] --> Lib["Client lib (disk logger)"]
    Lib --> Disk["Local disk (rotating log files)"]
    Fwd["Forwarder daemon"] --> Disk
  end

  Fwd -->|"batch + compress + produce"| K1["Kafka cluster (analytics)"]
  Fwd -->|"audit events"| K2["Kafka cluster (audit)"]

  K1 --> C1["Consumers (ETL, monitoring, ML, replication)"]
  K2 --> W["Whitefalcon (internal)"]
  K2 --> H["Hadoop"]
```
Agoda’s high-level approach is to **centralize Kafka producer behavior** into a Kafka-team-operated Forwarder for most use cases, then scale operations with **multi-cluster layouts**, **auditing**, **capacity scoring**, **cost attribution**, and **auth+ACLs** for direct access.

## 4. How it works — step by step
We’ll trace one concrete event end-to-end.

### Running example: `SearchImpressionEvent`
💭 Assumption / hypothetical: A service `search-api` emits one event per user search page view:
- **Topic:** `search_impressions_v1`
- **Key:** `user_id` (keeps a user’s impressions ordered)
- **Payload:** Avro-encoded record (we show JSON here for readability)

Example logical payload:
```json
{
  "event_id": "01HAB...XYZ",
  "user_id": "u-123",
  "ts_ms": 1732860000123,
  "market": "TH",
  "query": "bangkok hotel",
  "results_shown": 25
}
```

### Numbered flow
1. **App writes to disk** (📄 From the source): `search-api` calls the client library. The library appends the record to a local file and handles file rotation + file locations.
2. **Forwarder tails disk logs** (📄 From the source): The Forwarder reads the file, parses event + metadata (topic, payload type), and keeps track of the “file offset” it has shipped.
3. **Forwarder batches + compresses** (📄 From the source): The Kafka team can tune batching/compression/linger centrally by Forwarder config.
4. **Forwarder produces to Kafka** (📄 From the source): It sends events to the chosen Kafka cluster for that topic.
5. **Forwarder deletes completed files** (📄 From the source): Once all records in a rotated file are confirmed shipped, it deletes the file.
6. **Audit thread aggregates counts** (📄 From the source): In parallel, a background thread aggregates message counts into time buckets and emits audit events.
7. **Audit events go to audit cluster** (📄 From the source): Audit events are delivered (via the same 2-step mechanism) into a dedicated audit Kafka cluster.
8. **Kafka team monitors end-to-end** (📄 From the source): Broker stats (JMXTrans→Graphite→Grafana) plus auditing (Whitefalcon/Hadoop + Superset) give a view of completeness + latency.

### Sequence diagram (producer path)
```mermaid
sequenceDiagram
  participant S as Search service
  participant L as Disk-logging client lib
  participant D as Local disk
  participant F as Forwarder daemon
  participant K as Kafka cluster

  S->>L: logEvent(topic, key, payload)
  L->>D: append record to rotating file
  F->>D: read next bytes from file offset
  F->>F: batch + compress + choose cluster
  F->>K: produce(batch)
  K-->>F: ack (per Forwarder settings)
  F->>F: persist new file offset
  F->>D: delete completed rotated file
```

## 5. Deep dive — internals
### 5.1 2-step logging architecture: what’s really happening on each host
In simple terms: **apps write to local disk; a daemon ships to Kafka** so the Kafka team can operate, tune, and reroute without app changes.

Recreated from the post’s description:
```
App (client lib)             Forwarder (daemon)
------------------          ----------------------------
append event to disk   -->  read disk files + metadata
rotate files                 batch + compress + linger
manage file locations        produce to Kafka
                             track file offsets shipped
                             delete completed files
```

#### Why it helps (mechanisms)
- **Centralized producer behavior** (📄 From the source): batching/compression/linger are set in the Forwarder, not per app.
- **Routing control** (📄 From the source): Forwarder can be configured remotely to send a topic to a different cluster (or block it) without app changes.
- **Upgrade independence** (📄 From the source): fix Kafka client bugs in Forwarder without waiting for app redeploys.
- **Resilience via local spooling** (📄 From the source): if Kafka or the network is down, disk buffers temporarily.

#### What the Forwarder must persist (to be safe)
🧠 Engineering knowledge: A Forwarder must persist at least:
- **“Where in the file am I?”** (file offset) so it can resume after a crash without duplicating too much.
- **“What files are complete?”** so it can delete only after safe acknowledgment.

💭 Assumption / hypothetical: A minimal per-file state might look like:
| Rotated file | bytes_shipped | last_flush_ts |
|---|---:|---|
| `events-2026-11-29T13-00.log` | 98,304,112 | 13:05:12 |

This state is the disk-world analog of Kafka consumer offsets.

### 5.2 Latency vs throughput: why p99 can be 10s, and how it can drop to ~1s
In simple terms: **bigger batches are efficient but add waiting time**; disk spooling adds more delay.

📄 From the source: Agoda reports **p99 ~10s** end-to-end for the analytics path, and says tuning can get **p99 ~1s** for some topic/cluster needs (smaller batches, lower throughput).

🧠 Engineering knowledge: Typical contributors in this design:
- **File flush cadence** (how quickly the logger flushes to disk)
- **Forwarder polling interval** (how often it checks for new bytes)
- **Batch accumulation time** (linger)
- **Network + broker latency**
- **Consumer readiness definition** (they count “ready for consumption”)

Recreated timing sketch (not from a captured image, derived from the described pipeline):
```
time →
App writes      Disk flush/persist     Forwarder polls      Linger/batch      Produce+ack
|----0–X ms----|------0–Y ms---------|----0–P ms---------|---0–L ms--------|--0–K ms--|
```

💭 Assumption / hypothetical worked example: If you run with:
- disk flush cadence \(Y=2000ms\) (writes buffered before fsync),
- Forwarder poll interval \(P=1000ms\),
- linger \(L=1000ms\) (to build a big batch),
- and produce+ack \(K=100ms\),
then a worst-ish-case event can see \(\approx 2.0 + 1.0 + 1.0 + 0.1 = 4.1s\) before it is safely in Kafka.
Add retries/throttling during bursts and you can plausibly reach **~10s p99**.
To push toward **~1s p99**, you reduce \(P\) and \(L\) (smaller batches) and ensure \(Y\) is small, which typically costs throughput.

### 5.3 Multi-cluster layout by use case: blast radius and routing
In simple terms: **run several smaller Kafka clusters** tuned for different workloads, and route topics to the right one.

📄 From the source: they chose many clusters rather than one per data center to isolate impact and tailor configs/hardware.

Recreated design sketch:
```mermaid
flowchart TD
  F["Forwarder (per host)"] -->|"topic A"| A["Kafka cluster A (analytics)"]
  F -->|"topic B"| B["Kafka cluster B (replication)"]
  F -->|"topic C"| C["Kafka cluster C (monitoring)"]

  A --> ACons["Consumers for analytics"]
  B --> BCons["Consumers for replication"]
  C --> CCons["Consumers for monitoring"]
```

🧠 Engineering knowledge: This reduces “noisy neighbor” risk:
- A replication workload with strict durability settings can’t starve an analytics workload.
- A sudden surge in one domain is contained.

Tradeoff:
- More clusters increases operational overhead (tooling, automation, standardized configs), which the post later addresses.

### 5.4 ZooKeeper: why dedicate hardware (and what changes when you remove it)
In simple terms: ZooKeeper was historically a critical coordination dependency for Kafka; if it’s unhealthy, the cluster becomes unstable.

📄 From the source: Agoda runs ZooKeeper on dedicated physical nodes with dedicated SSDs for log/snapshot dirs and not colocated with Kafka brokers.

Recreated layout sketch:
```mermaid
flowchart LR
  subgraph ZK["ZooKeeper ensemble (dedicated nodes)"]
    Z1["ZK node 1"] --- Z2["ZK node 2"]
    Z2 --- Z3["ZK node 3"]
    Z1 --- Z3
  end

  subgraph KF["Kafka brokers (separate nodes)"]
    B1["Broker 1"] --- B2["Broker 2"]
    B2 --- B3["Broker 3"]
  end

  B1 --> ZK
  B2 --> ZK
  B3 --> ZK
```

🧠 Engineering knowledge (why the SSD split matters): ZooKeeper persists:
| Path | What it stores | Why SSD + isolation helps |
|---|---|---|
| transaction log dir | every state change (fsync-heavy) | latency spikes here can destabilize the cluster |
| snapshot dir | periodic state snapshots | faster recovery, less IO contention |

🧠 Engineering knowledge: Dedicated resources help because:
- ZooKeeper is latency sensitive, especially on its transaction log fsync path.
- Co-locating with Kafka brokers couples failures and IO contention.

📄 From the source: They plan to migrate to Kafka versions that remove ZooKeeper as a dependency (Kafka KRaft mode).

### 5.5 Monitoring + auditing: building “trust” vs “health”
In simple terms: **metrics tell you brokers are up**; **auditing tells you the pipeline is correct**.

📄 From the source monitoring stack: JMXTrans → Graphite → Grafana.

📄 From the source auditing flow: client-lib background thread aggregates counts by time bucket; audits are sent to a separate audit cluster; audit data lands in Whitefalcon + Hadoop; Grafana + Superset used for monitoring and drill-down.

Recreated flow:
```mermaid
flowchart LR
  subgraph Prod["Producer side"]
    Lib["Client lib"] -->|"events to disk"| Disk["Disk logs"]
    Lib -->|"audit counts (time buckets)"| AuditGen["Audit aggregator thread"]
    Fwd["Forwarder"] --> Disk
  end

  Fwd --> Kmain["Kafka cluster (workload)"]
  AuditGen -->|"audit events"| Disk
  Fwd --> Kaudit["Kafka cluster (audit)"]
  Kaudit --> W["Whitefalcon"]
  Kaudit --> H["Hadoop"]
  W --> Sup["Superset drill-down"]
  Kmain --> JMX["JMX metrics"]
  JMX --> JMXT["JMXTrans"]
  JMXT --> G["Graphite"]
  G --> Graf["Grafana dashboards/alerts"]
```

#### What “audit counts in time buckets” might mean
🧠 Engineering knowledge: A common pattern is to count:
- **produced_count** (events the Forwarder attempted/acked),
- **consumed_count** (events observed downstream),
per \(\text{topic, cluster, time_bucket}\).

💭 Assumption / hypothetical example table:
| time_bucket | topic | produced_count | consumed_count | delta |
|---|---|---:|---:|---:|
| 13:05–13:06 | `search_impressions_v1` | 12,000,000 | 11,999,200 | 800 |

A persistent delta triggers investigation: producer retries, consumer lag, dropped messages, or accounting bugs.

### 5.6 Capacity planning: why “% disk used” fails, and why max-of-metrics works
In simple terms: Kafka capacity is multi-dimensional, so a single disk metric lies.

📄 From the source: disk% alone was a bad metric because retention is configurable per topic; they moved to a multi-metric capacity model and take the maximum utilization%.

Practical details (🧠 Engineering knowledge):
- **Disk**: driven by retention, compression, replication factor, and traffic burstiness.
- **Network**: driven by produce + fetch traffic (and replication).
- **CPU**: driven by compression, encryption, request handling, and background tasks.
- **Partitions**: too many partitions can overwhelm controller metadata, memory, and request overhead.
- **Request handler idle%**: low idle means brokers are saturated even if disk looks fine.

Worked example (recreating Agoda’s “max of percentages” idea with concrete numbers):
| Metric (per cluster) | Current | Upper limit | Utilization |
|---|---:|---:|---:|
| Disk storage used | 50% | 75% | \(50/75=67%\) |
| Network utilization | 58% | 60% | \(58/60=97%\) |
| CPU utilization | 52% | 70% | \(52/70=74%\) |
| Total partitions | 190,000 | 200,000 | \(190/200=95%\) |
| Request handler avg idle% | 8% idle | 20% idle (minimum) | \(20/8=250%\) (bad) |

Interpretation (🧠 Engineering knowledge): for “idle%”, **lower is worse**, so you often invert it (or map it into a saturation score). In this example the request handlers are the dominant constraint, even though disk looks fine.

### 5.7 Cost attribution: “bytes sent” as an incentive mechanism
In simple terms: charge producers for what they send so Kafka doesn’t become a dumping ground.

📄 From the source: Agoda uses bytes sent, not consumer usage, and relies on topic ownership.

🧠 Engineering knowledge: This works best when paired with:
- retention standards (don’t keep junk forever),
- schema governance (avoid bloated payloads),
- and dashboards that show top topics by bytes/day.

💭 Assumption / hypothetical: A cost report might show:
| team | top topic | bytes/day | estimated $/day |
|---|---|---:|---:|
| search | `search_impressions_v1` | 12 TB | 1,200 |
| pricing | `price_quotes_v2` | 8 TB | 800 |

Even if $ is approximate, ranking and trends drive behavior change.

### 5.8 Authentication + ACLs: controlling direct-to-Kafka access safely
In simple terms: once people connect directly, you need identity, permissions, and lifecycle controls.

📄 From the source: they built auth+authorization in 2021, plus components for credential generation/assignment and self-service requests.

Recreated conceptual components:
```mermaid
flowchart TD
  Team["Dev team"] --> Portal["Self-service access UI/API"]
  Portal --> Cred["Credential + ACL service"]
  Cred --> K["Kafka cluster"]
  KafkaTeam["Kafka team"] --> Cred
  Cred -->|"issue creds, set expiry, assign ACLs"| Team
```

🧠 Engineering knowledge:
- “Credential expiry” is crucial at scale to reduce long-lived leaked secrets.
- ACL automation reduces human error and makes security scalable.
- Encrypted transport (SSL/TLS) adds CPU cost but reduces exposure on internal networks.

### 5.9 Automated tooling: keeping operations scalable with many clusters
In simple terms: manual cluster operations don’t scale; you need repeatable automation.

📄 From the source: they use Cruise Control, Kafka UI, and in-house tools for binary deployments, broker config propagation, rolling restarts, and ACL UIs.

Concrete mapping of “what you must automate” to “what they mention”:
| Operational job | Why it matters | Tooling mentioned in the post |
|---|---|---|
| Rebalance partitions | Avoid hotspots, keep utilization even | Cruise Control |
| Inspect topics/consumers/lag | Debug incidents and capacity issues | Kafka UI |
| Roll out broker binaries | Reduce toil, standardize upgrades | In-house binary deployment tooling |
| Keep broker config consistent | Prevent drift across many clusters | In-house config propagation |
| Rolling restarts safely | Apply patches without full outages | In-house rolling restart tooling |
| Manage access controls | Scale auth+ACL ops across teams | In-house ACL UIs |

🧠 Engineering knowledge: With many clusters, standardize:
- broker config templates,
- upgrade playbooks,
- rebalancing rules,
- alert runbooks,
- and “golden signals” dashboards.

## 6. Scaling & performance math
📄 From the source: Agoda reports **~1.8 trillion events/day**.

Convert to per-second:
\[
1.8\times 10^{12}\ \text{events/day} \div 86400 \approx 20.8\times 10^{6}\ \text{events/s}
\]
So the platform may handle on the order of **~20.8 million events/s** across all clusters (aggregate).

Now estimate throughput in bytes/s.
💭 Assumption / hypothetical: average event size after Avro encoding is 400 bytes payload + 100 bytes overhead (key, headers, metadata) ≈ **500 bytes/event**.
\[
20.8M\ \text{events/s} \times 500\ \text{bytes} \approx 10.4\times 10^{9}\ \text{bytes/s} \approx 10.4\ \text{GB/s}
\]
That’s **~10 GB/s** of producer ingress across the fleet (aggregate).

Add replication overhead.
💭 Assumption / hypothetical: replication factor \(RF=3\) means ~3× storage writes and extra network for replication.
So broker-side write IO could be closer to **~30 GB/s** aggregated (very rough).

### The real bottleneck is usually not a single thing
🧠 Engineering knowledge: At this magnitude, bottlenecks often rotate between:
- network (produce + replication + fetch),
- disk IO (sequential writes are good, but sustained bandwidth matters),
- CPU (compression, SSL/TLS, request handling),
- and metadata/partition scaling (too many partitions increases overhead).

Agoda’s operational choices map to these:
- **2-step Forwarder**: centralizes compression/batching for throughput efficiency.
- **Multi-cluster layout**: isolates workloads and avoids “one cluster hits a wall and takes everything with it.”
- **Max-of-metrics capacity score**: focuses on the current dominant constraint.

### What changes at 10× / 100×?
💭 Assumption / hypothetical: If events/day grows 10×, aggregate ingress becomes ~100 GB/s equivalent at 500 bytes/event.
At that point:
- you must aggressively control payload size and retention,
- partitioning strategy becomes critical (avoid hot partitions),
- automation and governance dominate (topic lifecycle, ownership, cost),
- and security (auth + ACL + cert rotation) must be fully automated to avoid operational collapse.

## 7. Design decisions & alternatives
### Producer architecture options
| Option | Pros | Cons | When to choose |
|---|---|---|---|
| Direct-to-Kafka producers | Lowest latency, simpler pipeline | Dev teams must manage Kafka client configs, upgrades, errors; harder to enforce standards | Latency-sensitive paths (sub-second needs), small orgs, or teams with Kafka expertise |
| 2-step disk + Forwarder (Agoda default for analytics) | Centralized ops, tunable batching/compression, resilient buffering, simpler app API | Higher latency, Forwarder must run everywhere, disk management required | High-volume analytics/telemetry where p99 seconds are acceptable |
| Managed ingestion proxy (no disk) | Centralizes configs without local disk | Less resilient during network outages unless proxy is highly available; still adds hop | When you want central control but can’t spool on hosts |

📄 From the source: Agoda explicitly uses direct-to-Kafka for sub-second needs and 2-step for most analytics.

### Cluster layout: one mega-cluster vs many clusters
| Layout | Pros | Cons | When to choose |
|---|---|---|---|
| One large cluster per DC | Fewer clusters to operate; simple routing | Large blast radius; noisy neighbors; harder to tailor configs/hardware | Small-to-medium orgs, fewer distinct workloads |
| Many smaller clusters by use case (Agoda) | Isolation; workload-specific tuning; routing flexibility | More operational overhead; needs strong automation | Large org with diverse workloads and high scale |

### Observability: broker metrics alone vs audits
| Approach | What you learn | What you miss |
|---|---|---|
| Broker metrics (JMX) | Saturation, errors, latency, throughput, disk, request handler idle% | Silent drops/misroutes, end-to-end completeness, “did consumers see what producers sent?” |
| Auditing + metrics (Agoda) | End-to-end counts/latency, trust and debugging drill-down | Costs effort and can have false positives if counting is wrong |

## 8. Failure scenarios & operations
| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Forwarder daemon down on hosts | Host-level health checks, missing producer throughput, audit deltas | Events pile up on disk, increased latency, possible disk exhaustion | Restart daemon, drain backlog, throttle if needed | Auto-restart, fleet rollout tooling, SLOs for Forwarder |
| Local disk fills up (spooling path) | Disk alerts, Forwarder lag, app-side logger errors | Data loss (if logger drops), service impact if logging is blocking | Free space, expand disk, reduce logging, reroute topics | Disk quotas, backpressure policy, retention for local logs |
| Kafka cluster mis-sized (dominant resource saturated) | Capacity score spikes (max-of-metrics), request handler idle% low | Increased produce latency, throttling, client timeouts | Add brokers, rebalance partitions | Capacity modeling + proactive alerting (Agoda’s approach) |
| ZooKeeper instability (older Kafka) | ZK alerts, controller flaps, metadata issues | Cluster instability, leader elections, produce/fetch errors | Stabilize ZK, reduce load, failover | Dedicated ZK nodes/SSDs, migrate to KRaft (planned) |
| Bad actor floods Kafka directly | Broker saturation, auth logs, per-user throughput anomalies | Cluster degradation, multi-tenant pain | Block user/creds, rate-limit, move topic | Auth+ACLs, quotas, monitoring (blog motivation) |
| ACL misconfiguration blocks a team | AuthZ failures, sudden consumer lag | Outage for dependent pipelines | Roll back ACL, grant temporary access | Self-service with guardrails, review workflows, tests |
| Audit pipeline falls behind | Audit topic lag, missing time buckets | Loss of trust, delayed detection of data issues | Scale audit cluster, fix aggregator thread | Separate audit cluster, alerting, capacity for audit infra |
| Enabling TLS increases CPU | CPU utilization rises post-rollout | Higher latencies, reduced throughput | Tune TLS, scale brokers, adjust compression | Measure first, phased rollout, hardware acceleration if available |

## 9. Critical evaluation
### Strengths
- **Platform leverage:** Centralizing producer behavior into a Forwarder gives the Kafka team strong control over throughput knobs and upgrades.
- **Operational maturity:** Auditing and cost attribution address human and organizational failure modes, not just technical ones.
- **Blast radius reduction:** Multi-cluster per workload is a proven pattern at large org scale.

### Weaknesses / hidden assumptions
- **Disk spooling is a double-edged sword:** It improves resilience but can create failure modes (disk full, backlog storms after recovery).
- **Auditing correctness is hard:** Counting systems can be wrong; you must treat audits as a product with tests and clear semantics (what exactly is counted where).
- **Routing changes still hurt consumers:** The post notes consumers may need changes if topics move clusters; this can slow migrations.

### Improvements to consider (💭 hypothetical)
- Add explicit **backpressure semantics** to the disk logger (drop vs block vs sample) per topic.
- Provide a **unified producer SDK** that can transparently choose direct-to-Kafka vs Forwarder based on SLO tier.
- Consider **quotas and per-identity rate limits** as a first-class control alongside ACLs.

## 10. Interview angle (Staff / Principal)
### How to present this design
Frame it as: “Kafka is easy; Kafka as a platform is not.”
Then walk through:
- the producer abstraction (2-step + Forwarder),
- multi-cluster strategy,
- trust (auditing),
- proactive scaling (capacity score),
- incentives (cost attribution),
- and safety (auth+ACL automation).

### Follow-up questions (with answers)
**Q1: Why not force everyone to use direct Kafka producers?**  
<details><summary>Answer</summary>
Direct producers push operational burden onto every team (configs, upgrades, tuning, incident response). Agoda’s Forwarder centralizes those concerns and enforces standards, trading latency for scale and reliability for the analytics majority.
</details>

**Q2: What are the key risks of disk spooling?**  
<details><summary>Answer</summary>
Disk fill (data loss or app impact), backlog bursts after outages, and duplicated sends if file-offset state is not persisted correctly. You mitigate with monitoring, quotas, durable offset tracking, and clear drop/block policies.
</details>

**Q3: Why is “% disk used” a bad capacity metric for Kafka?**  
<details><summary>Answer</summary>
Retention can change per topic, so disk usage can jump or shrink without reflecting “cluster headroom.” Kafka capacity is constrained by CPU, network, partitions, and thread saturation, so a multi-metric model that highlights the dominant constraint is more actionable.
</details>

**Q4: What does auditing add beyond broker metrics?**  
<details><summary>Answer</summary>
Auditing checks end-to-end correctness: “did the data make it through stages, on time, in full?” Broker metrics can say “cluster is healthy” while certain topics are silently missing, misrouted, or delayed downstream.
</details>

**Q5: How do you make auth+ACL operationally scalable?**  
<details><summary>Answer</summary>
Automate credential issuance, expiration, and ACL assignment through self-service workflows with guardrails and observability. Manual ticket-based ACL changes don’t scale with hundreds of teams and topics.
</details>

**Q6: How would you decide between one mega-cluster and many clusters?**  
<details><summary>Answer</summary>
Consider blast radius, workload isolation needs, and operational maturity. Many clusters require strong automation but give isolation and tuning flexibility. Mega-clusters are simpler operationally but can suffer from noisy neighbors and large incidents.
</details>

### Common mistakes
- Treating Kafka as “just a queue” and ignoring partitions/retention/throughput knobs.
- Assuming broker metrics imply data correctness.
- Ignoring organizational scaling (ownership, cost, security workflows).

## 11. Key insights & reusable patterns
- **Disk spooling + forwarder** is a “platform producer” pattern: centralized control and resilience for non-latency-critical streams.
- **Multi-cluster by use case** is a blast-radius pattern: isolate and tune.
- **Auditing (counts + time buckets)** is a “trust” pattern: verify pipeline correctness, not just health.
- **Max-of-metrics capacity score** is a “dominant constraint” pattern: reduce many signals to an actionable number.
- **Cost attribution by producer bytes** is an incentives pattern: reduce waste by making costs visible to owners.

## 12. Common misconceptions
- **“Kafka scalability problems are mostly Kafka’s fault.”** At large scale, many issues come from operations, governance, and incentives.
- **“If Grafana says brokers are OK, data is OK.”** Health metrics don’t guarantee completeness or timeliness.
- **“Security can wait until later.”** Later arrives quickly when direct access grows; retrofitting auth+ACL needs careful automation.

## 13. Revision cheat sheet
- **2-step logging:** app writes to disk, Forwarder ships to Kafka.
- **Why it exists:** centralize Kafka client config and upgrades, simplify developer API, add resiliency.
- **Tradeoff:** added latency (Agoda reports p99 ~10s for analytics; tunable to ~1s for some cases).
- **Cluster layout:** many smaller clusters by use case to isolate issues and tailor configs.
- **Trust:** auditing (time-bucket counts) + broker metrics.
- **Scaling signal:** max-of-metrics capacity score (disk, net, CPU, partitions, request handler idle%).
- **Cost control:** allocate by bytes sent to topic owners.
- **Security:** auth + ACLs + self-service workflows; test TLS/cert auth despite perf cost.

## 14. Self-test questions
1) Why does disk spooling help resiliency, and what new failure does it introduce?  
<details><summary>Answer</summary>
It buffers during Kafka/network outages, but introduces disk-full and backlog burst risks; if disks fill, you can lose data or impact apps.
</details>

2) In Agoda’s model, why can’t “disk used %” alone predict when to scale?  
<details><summary>Answer</summary>
Because retention is configurable per topic. Disk utilization can change without reflecting the cluster’s ability to serve traffic, and other constraints like network or request handler saturation can dominate.
</details>

3) What is the operational advantage of tuning batching/compression/linger centrally?  
<details><summary>Answer</summary>
You can globally optimize throughput/latency and roll out fixes without coordinating dozens/hundreds of app teams to change client settings and redeploy.
</details>

4) What does auditing “by time bucket” let you do that broker metrics can’t?  
<details><summary>Answer</summary>
It lets you compare counts across stages per window to detect missing/late data, quantify end-to-end latency, and build trust that data is complete and timely.
</details>

5) Why split clusters by use case rather than one per data center?  
<details><summary>Answer</summary>
To reduce blast radius and noisy neighbors, and to tailor hardware/configs for each workload’s needs.
</details>

6) Why did auth+ACLs become necessary later in Agoda’s journey?  
<details><summary>Answer</summary>
As direct-to-Kafka usage grew, they needed to identify abusive users impacting performance and restrict access to sensitive topics. The Forwarder helped for spooled traffic but couldn’t govern all direct clients.
</details>

7) Why allocate Kafka cost by “bytes sent” rather than consumer usage?  
<details><summary>Answer</summary>
It puts responsibility on producers to justify sending/storing data and avoids discouraging consumption, which is often a goal of data democratization.
</details>

## ✅ Source coverage map
| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Intro: scale | ~1.8T events/day in 2023; ~2× YoY growth; Kafka since 2015 | 📰 intro; §6 math |
| Early use cases | Analytics pipeline, data lake, near real-time monitoring/alerting | 📰 intro |
| Expanded use cases | Async API, on-prem DC replication, ML pipelines | 📰 intro; Keywords |
| Section 1: 2-step architecture | Client lib writes to disk; Forwarder ships to Kafka | 📰 §1; §5.1; §4 diagrams |
| Client lib responsibilities | File rotation, write file locations | 📰 §1; §4 step 1; §5.1 |
| Forwarder responsibilities | Read files + metadata; send to Kafka; track offsets; delete files | 📰 §1; §4 step 2–5; §5.1 |
| Ops separation benefit | Kafka team manages Forwarder fleet | 📰 §1; §5.1 |
| Remote routing/blocking | Configure Forwarder to route topics or block without app changes | 📰 §1; §5.3 |
| Central tuning | Configure batching/compression/linger without dev intervention | 📰 §1; §5.2 |
| Upgrade independence | Upgrade Forwarder instead of chasing producer dependencies | 📰 §1; §5.1 |
| Simplified producer API | Producers send analytics without Kafka knowledge | 📰 §1 |
| Serialization enforcement | Enforce Avro via Schema Registry | 📰 §1; Prereq schema; Keywords |
| Resiliency via disk | Disk adds resilience during connectivity/Kafka issues | 📰 §1; Prereq disk buffer; §5.1 |
| Tradeoff: dependency on Forwarder | Kafka team must ensure Forwarder health everywhere | 📰 §1 “Tradeoffs”; §8 failure table |
| Tradeoff: latency | Increased latency for resiliency/flexibility | 📰 §1; §5.2 |
| p99 latency number | p99 ~10s end-to-end for 2-step analytics | 📰 §1; §5.2; Cheat sheet |
| Tunable latency number | Can tune to p99 ~1s with smaller batches | 📰 §1; §5.2 |
| Sub-second needs | Critical use cases produce directly via Kafka client libs | 📰 §1; §7 alternatives |
| 85% developers | 2-step suits bulk (~85%) without sub-second needs | 📰 §1; TL;DR |
| Section 2: cluster layout | Multiple smaller clusters per use case instead of 1 big per DC | 📰 §2; §5.3 |
| Reasons for multi-cluster | Isolation and flexible hardware/config | 📰 §2; §5.3 |
| Forwarder enables rerouting | Per-topic routing to different clusters without producer app changes | 📰 §2; §5.3 |
| Consumer changes | Consumer teams may need changes; routing changes rare | 📰 §2; §9 evaluation |
| 2a: ZooKeeper | Dedicated physical ZK nodes, not colocated with Kafka | 📰 §2a; §5.4 |
| ZK storage | Dedicated SSDs for ZK log + snapshot dirs | 📰 §2a; §5.4 |
| Future plan | Migrate to Kafka versions without ZooKeeper dependency | 📰 §2a; §5.4 |
| Section 3: monitoring stack | JMXTrans → Graphite → Grafana | 📰 §3; §5.5 |
| Trust quote | Broker stats not enough; need completeness/reliability/accuracy/timeliness | 📰 §3; §5.5 |
| Auditing inspiration | Inspired by KAFKA-260 | 📰 §3; Keywords |
| Audit generation | Background thread aggregates message counts in time buckets | 📰 §3; §5.5 |
| Audit storage | Audit events go to separate Kafka cluster | 📰 §3; §5.5 diagram |
| Audit sinks | Audit data ends in Whitefalcon + Hadoop | 📰 §3; §5.5; Keywords |
| Audit monitoring | Grafana + Superset for monitoring/alerts and drill-down | 📰 §3; §5.5; Keywords |
| Outcome | Know events across stages; view accuracy + latency | 📰 §3; §5.5 |
| Section 4: scaling signal | Disk% is bad due to retention; need holistic capacity | 📰 §4; §5.6 |
| Capacity method | Per-metric vs upper limit; take max% as overall capacity | 📰 §4; Prereq capacity; §5.6 |
| Metrics list | Disk, network, CPU, partitions, request handler idle% | 📰 §4; §5.6 |
| Alerts + scale down | Threshold alerts; also useful for scaling down | 📰 §4; §5.6 |
| Section 5: dumping ground | Data platform perceived as dumping ground | 📰 §5 |
| Cost attribution idea | Attribute $ value back to teams like cloud providers | 📰 §5; §5.7 |
| Allocation metric | Use bytes sent; ignore consumer usage | 📰 §5; Keywords; Self-test |
| Topic owners | Every topic has owner team | 📰 §5; Keywords |
| Cost/byte derivation | Use cluster cost + capacity extrapolation to 100% | 📰 §5; §5.7 |
| Impact | Incentivized proactive cost management; expanded wider | 📰 §5 |
| Section 6: need auth+ACL | Evolution requires auth+ACL; started without | 📰 §6; §5.8 |
| Abuse concern | Could not identify bad actors impacting performance | 📰 §6; §8 table |
| Forwarder safeguard | Can block Forwarder in flood events | 📰 §6; 📰 §6 paragraph; §8 |
| Direct-to-Kafka growth | More direct access and secured topics required | 📰 §6; §5.8 |
| Release year | AuthN/Z system released in 2021 | 📰 §6; §5.8 |
| Extra components | Credential generation/assignment + self-service requests | 📰 §6; §5.8 diagram |
| Benefits | Manage users, expiry, topic allow/deny; prevent sensitive leaks | 📰 §6; §5.8 |
| TLS testing | Testing cert auth + SSL encryption; perf hit but worth trying | 📰 §6; §8 TLS row |
| Section 7: tooling | Cruise Control, Kafka UI, in-house deploy/config/rolling restarts/ACL UIs | 📰 §7; §5.9 |
| Conclusion bullets | Main challenges are ops separation, layout, scaling, auditing/visibility, safeguards | 📰 Conclusion; TL;DR |
| What’s next | Improve Forwarder: client ack after Kafka ack | 📰 What’s next; §9 evaluation |
| Publication note | Originally Jul 2021, updated with new info | 📰 conclusion |

## References
- Apache Kafka documentation: `https://kafka.apache.org/documentation/`
- Kafka security (SASL/SSL, ACLs): `https://kafka.apache.org/documentation/#security`
- Kafka design overview (topics/partitions/offsets): `https://kafka.apache.org/documentation/#design`
- ZooKeeper overview: `https://zookeeper.apache.org/`
- Cruise Control (Kafka cluster balancing): `https://github.com/linkedin/cruise-control`
- Apache Avro: `https://avro.apache.org/`
- Apache Hadoop: `https://hadoop.apache.org/`
- Grafana: `https://grafana.com/`
- Graphite: `https://graphiteapp.org/`
- Apache Superset: `https://superset.apache.org/`
