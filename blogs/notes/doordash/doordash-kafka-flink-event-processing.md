# Building scalable real time event processing with Kafka and Flink — Explained

> **Source:** [Building scalable real time event processing with Kafka and Flink](https://careersatdoordash.com/blog/building-scalable-real-time-event-processing-with-kafka-and-flink/) · DoorDash · 2022-10-21
> **Concept:** 04-streaming-cdc-and-queues
> **Related sources used:** none
> **Access notes:** Wrote from a cached local copy of the post at `/Users/kjana/Downloads/blogs/sources/cache/doordash-kafka-flink-event-processing.md` (first line contains the URL). Images/figures were not captured, so diagrams are recreated from the text. The post references “the details … available in this blog” for Flink SQL abstraction, but that linked post was not available in the cached source.
> **Reading time:** ~55 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: DoorDash relies on real time events to understand and run the business, but “building a system capable of handling billions of real time events is challenging.” Events come from backend services and from user devices. They must be processed and delivered to multiple destinations.

📄 From the source: The post lists three representative use cases:

- 📄 **Business analytics**: almost all events must land in an OLAP warehouse (their main warehouse is Snowflake). Example: the Dasher assignment team (a **Dasher** is a DoorDash delivery driver) uses warehouse data to detect bugs in assignment algorithms.
- 📄 **Downstream processing**: some events are further processed to power systems such as the ML platform. Example: delivery events become real time features like “recent average wait times for restaurants.”
- 📄 **Monitoring/alerting**: some mobile events are integrated with a metrics backend. Example: checkout page load errors from the consumer app must be sent to Chronosphere (a third-party time-series monitoring backend).

📄 From the source: Historically, DoorDash had multiple separate pipelines that moved data from a legacy monolithic web app into Snowflake. Each pipeline was built differently, could handle only one event type, and used multiple hops (multiple messaging/queueing systems) before reaching the warehouse.

📄 From the source: This legacy approach had two big problems:

- 📄 It was **cost-inefficient** to build many parallel pipelines doing similar things.
- 📄 It was **hard to operate**: mixing several transport systems without carefully designed observability made operations difficult.

📄 From the source: The result was high data latency, significant cost, and operational overhead.

📄 From the source: Two years before the post, DoorDash began building a new real time event processing system called **Iguazu** (company-internal name; DoorDash’s unified events platform) to replace the legacy pipelines. They designed Iguazu for anticipated growth and listed requirements:

- 📄 **Heterogeneous sources and destinations**: ingest from monolith, microservices, and mobile/web devices; deliver to multiple internal/third-party destinations; “reliable and low latency” delivery to the warehouse is a high priority.
- 📄 **Easily accessible**: make it easy for teams/services to tap into streams and build processing logic.
- 📄 **End-to-end schema enforcement and evolution**: schema improves data quality and makes it easier to integrate with warehouses and SQL processing.
- 📄 **Scalable, fault-tolerant, easy to operate**: small team, minimal overhead.

📄 From the source: To meet those goals, DoorDash shifted away from heavy reliance on AWS managed services and third-party data services, and instead leaned on open source frameworks they could customize and integrate. They chose Apache Kafka and Apache Flink as foundational building blocks.

📄 From the source: Over two years they built and scaled Iguazu to process **hundreds of billions of events per day** with a **99.99% delivery rate**. The post then focuses on three major design areas:

- 📄 Simplifying event publishing via a unified API and event format
- 📄 Providing multiple abstractions for consuming events
- 📄 Automating onboarding using GitHub automations/workflows in an infrastructure-as-code environment

📄 From the source: For event producing, they chose Kafka as the pub/sub system because it unifies heterogeneous sources and provides high throughput and performance.

📄 From the source: They wanted every DoorDash service to easily produce events to Kafka. Directly embedding a Kafka client into every service had drawbacks: each service would need Kafka connection config (hard for teams unfamiliar with Kafka), producer configs would vary (hard to make uniform/optimized), and direct Kafka connections are infeasible for mobile/web apps.

📄 From the source: So DoorDash used Confluent’s open source **Kafka REST Proxy** as a centralized producer gateway. It exposes Kafka publishing over HTTP, removing the need for each producer to manage Kafka connectivity. Centralization also improved batching across many clients, which reduces broker CPU usage.

📄 From the source: Out of the box, the REST Proxy supports multiple payload formats (including JSON and binaries), batching, and integrates with Confluent Schema Registry to validate/convert JSON payloads using schemas.

📄 From the source: DoorDash customized the proxy further:

- 📄 Produce to multiple Kafka clusters (critical as events expanded to multiple clusters); they introduced an event-to-cluster mapping abstraction.
- 📄 **Asynchronous producing**: respond to clients immediately after validation + buffering, rather than waiting for broker acknowledgments. This reduced response time, improved batching, and improved overall availability. They acknowledged it can cause minor data loss if Kafka is unavailable, and mitigated with proxy-side retries and monitoring broker acknowledgments.
- 📄 **Warm-up on readiness**: pre-fetch topic metadata and produce test records in the Kubernetes pod readiness probe to avoid cold starts.
- 📄 Support Kafka headers in the produce request, because their event “envelope” is stored in Kafka record headers (covered later).

📄 From the source: They also optimized Kafka configuration for high-throughput event publishing (non-transactional) rather than maximum consistency defaults:

- 📄 Replication factor \(=2\) with minimal in-sync replicas \(=1\), instead of a typical 3-replica setup. This saved disk and reduced replication CPU while still providing “adequate” redundancy.
- 📄 Producer acks configured so the broker acknowledges after the leader persists data (not waiting for followers), reducing response time.
- 📄 Sticky partitioner + linger time 50–100ms to improve batching and reduce broker CPU.

📄 From the source: Together these tunings reduced Kafka broker CPU utilization by **30–40%**.

📄 From the source: DoorDash runs the REST Proxy in Kubernetes as an internal service, using their standard CI/CD. They enabled horizontal pod autoscaling based on CPU usage, reducing operational overhead and cost.

📄 From the source: For event processing/consuming, Iguazu aims to be a platform for easy processing. DoorDash chose Flink partly because its layered APIs let them offer different abstractions: Flink DataStream API and Flink SQL.

📄 From the source: They chose Apache Flink for low-latency processing, event-time processing, fault tolerance, and broad connector support (Kafka, Redis via third-party OSS, Elasticsearch, S3).

📄 From the source: For deployment, they provide a base Flink Docker image integrated with their Kubernetes environment, with high availability and metrics available by default. They deploy each Flink job in **standalone mode** as its own Kubernetes service to isolate failures and scale independently.

📄 From the source: For DataStream-based Flink applications, engineers:

- clone a Flink application template and add code,
- set job configs (parallelism, task manager count, etc.) in a Terraform template,
- build a Docker image containing the job JAR layered on DoorDash’s Flink base image,
- deploy via a generated Helm chart into a standalone Flink job cluster in Kubernetes.

📄 From the source: For Flink SQL, they provided a “declarative” way to define a job using a YAML file. The YAML captures wiring like Kafka sources, SQL transformations, and sinks, plus resources like task manager count and CPU/memory. Users create a PR with the YAML; on merge, a CD pipeline compiles YAML into a Flink application and deploys it.

📄 From the source: Next, DoorDash emphasizes a unified event format so producers and consumers can interoperate. Iguazu defines all events with an **envelope** + **payload**:

- 📄 Envelope: context (creation time, source), metadata (including encoding method), schema references, and a non-schematized properties blob (a flexible section that avoids formal schema evolution for some changes).
- 📄 Payload: the actual event content.

📄 From the source: For internal microservices, event payloads are schema-validated and encoded at the producer side; invalid payloads are dropped before producing. For mobile/web devices, events arrive as raw JSON and a separate stream processing application validates/transforms them into the schematized format for downstream consumers.

📄 From the source: DoorDash built serialization/deserialization libraries for producing and consuming this standard event format. In Kafka storage, the envelope lives in Kafka record headers and the payload in the record value. Consumers decode header+value to reconstruct the event.

📄 From the source: Most DoorDash microservices use gRPC and Protobuf; events are defined in Protobuf in a centrally shared Protobuf git repository. At the API level, an Event is a wrapper around a Protobuf message. But many destinations support Avro better than Protobuf, so the serialization library converts Protobuf↔Avro as needed (using Avro’s Protobuf support).

📄 From the source: They heavily used Confluent Schema Registry. With Schema Registry’s Protobuf schema support, they could do generic processing for both Protobuf and Avro. A key challenge was enforcing schema registration automatically.

📄 From the source: DoorDash did not want to register schemas at runtime when events are produced because it would (1) spike schema update requests and cause scale issues and (2) surface incompatible schema changes as runtime errors.

📄 From the source: Their solution was to integrate schema registry updates into CI/CD for the centralized Protobuf repository:

- CI validates proposed Protobuf changes against Schema Registry compatibility; incompatible changes fail CI.
- After merge, CD registers/updates schemas in Schema Registry.

📄 From the source: This automation reduces manual overhead and guarantees early detection of incompatible changes and consistency between released Protobuf binaries and Schema Registry schemas.

📄 From the source: For data warehouse integration, Snowflake remains their main warehouse. They wanted strong consistency and low latency delivery. They implemented a two-stage pipeline:

1. 📄 A Flink job consumes from Kafka and uploads to S3 as Parquet files. This decouples ingest from Snowflake so Snowflake failures don’t stop stream processing, and S3 can serve as a backfill source (Kafka retention is limited). The Parquet lake on S3 also enabled data lake exploration with their in-house Trino.
2. 📄 Snowpipe copies from S3 into Snowflake, triggered by SQS messages as soon as files are available. Snowpipe can also do simple transformations declaratively during load.

📄 From the source: For the S3 stage, they used Flink’s StreamingFileSink. When completing an upload as part of Flink checkpoints, StreamingFileSink provides strong consistency and exactly-once delivery. It also supports S3 “bucketing” (directory partitioning), which DoorDash used to reduce downstream load times for batch processors.

📄 From the source: An important operational choice: each event has its **own** stream processing app for S3 upload and its own Snowpipe. This allows per-event scaling and failure isolation.

📄 From the source: Finally, the post discusses “self-serve” operations. Because each event has its own pipeline (Flink job + Snowpipe) they needed automation to reduce operational burden.

📄 From the source: Initially onboarding a new event was support-heavy. DoorDash uses infrastructure-as-code, and creating resources (Kafka topic, service configs, etc.) required PRs across multiple Terraform repos, making automation hard.

📄 From the source: DoorDash worked with infrastructure teams to set up a pull-approval process and automate PRs via Git automation. They created a GitHub App and a controller service that programmatically creates and merges PRs. They used Cadence (workflow engine) to run the multi-step onboarding process as a reliable workflow. This reduced onboarding time from **days to minutes**.

📄 From the source: To make it even more self-serve, they built UIs in Retool for users to explore schemas and onboard events: search schemas by regex, select schema, start the workflow, and optionally customize Snowflake table schema and Snowpipe configuration.

📄 From the source: In learnings/future work, the author stresses a “platform mindset” over ad-hoc piles of technologies. They highlight choosing the right building blocks (Kafka, Flink, REST Proxy, Schema Registry) and using those frameworks’ “sweet spots” to reduce development and operations time. They also plan work such as a customer data platform on Iguazu, sessionization, improved Flink stateful processing (e.g., StatefulSet + persistent volumes), and exploring new deployment methods (Spinnaker), plus better data lake integration and replay/backfill patterns as an alternative to lambda architecture.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Iguazu | DoorDash’s company-internal name for their unified real time event processing platform built on Kafka + Flink. |
| Event | A record representing a business/user action, transported through Iguazu to destinations like Snowflake or monitoring. |
| Kafka | Distributed log-based pub/sub system used as Iguazu’s central ingestion and fan-out layer. |
| Kafka cluster | A group of Kafka brokers; Iguazu maps different event types to different clusters. |
| Topic | A Kafka stream name; events are appended to a topic, typically partitioned for throughput. |
| Partition | An ordered shard within a topic; scaling Kafka throughput typically means increasing partition count. |
| Leader / follower replica | Per-partition replicas where the leader handles writes/reads and followers replicate for redundancy. |
| Replication factor (RF) | Number of replicas per partition; the post uses RF=2 to reduce cost/CPU vs RF=3. |
| min in-sync replicas (min ISR) | Minimum replicas that must be “in sync” for writes to be accepted; the post uses min ISR=1. |
| Producer acknowledgments (“acks”) | The durability bar for a produce: DoorDash waits for leader persistence (not follower replication). |
| Sticky partitioner | Kafka partitioner that sticks to one partition for a while to improve batching and throughput. |
| linger time | Producer delay (50–100ms in the post) to accumulate a batch before sending to Kafka. |
| Record batching | Sending multiple records per request to reduce per-record overhead on producers and brokers. |
| Confluent Kafka REST Proxy | OSS service that exposes Kafka produce over HTTP, used as DoorDash’s centralized producer gateway. |
| Asynchronous producing | REST Proxy returns to the client after validation + buffering, without waiting for broker acks. |
| Event-to-cluster mapping | DoorDash abstraction that routes events to the correct Kafka cluster as they scaled to many clusters. |
| Kafka record headers | Metadata fields attached to a Kafka record; DoorDash stores the event envelope in headers. |
| Event envelope | Standard metadata wrapper (context + schema references + encoding + flexible properties) for every event. |
| Schema enforcement | Validating/encoding events against schemas to prevent bad data from entering the pipeline. |
| Schema evolution | Changing schemas over time while staying compatible with older producers/consumers. |
| Confluent Schema Registry | Service storing schemas and enforcing compatibility; used for both Avro and Protobuf schemas. |
| Protobuf | Message schema format used by DoorDash microservices and centrally defined for events. |
| Avro | Schema format often better supported by data/warehouse systems; used as a conversion target for events. |
| Flink | Stream processing engine used for low-latency processing, event-time semantics, and fault tolerance. |
| Flink DataStream API | Imperative API for building Flink jobs in code (Java/Scala), used by backend engineers. |
| Flink SQL | Declarative SQL layer over Flink; DoorDash offers it via YAML-defined jobs for broader users. |
| Event time | Processing events based on when they occurred (timestamps in data), not when they arrive. |
| Watermark | Flink mechanism to track event-time progress and handle out-of-order events (important for windows). |
| Checkpoint | Periodic snapshot of Flink state enabling failure recovery; also used to coordinate exactly-once sinks. |
| Exactly-once | Semantics where each record affects outputs once despite retries/failures; achieved via Flink + sink protocol. |
| StreamingFileSink | Flink sink writing files (Parquet) to S3 in a checkpoint-coordinated way for consistency. |
| Parquet | Columnar file format used for S3 staging to accelerate warehouse loads and batch processing. |
| Snowpipe | Snowflake continuous ingest from S3, triggered by SQS messages when new files land. |
| SQS | AWS queue service used to notify Snowpipe that new S3 files are available. |
| Trino | SQL engine used by DoorDash to query data on S3 (“data lake”) staged by Iguazu. |
| Kubernetes readiness probe | K8s health check; DoorDash uses it to warm REST Proxy caches and Kafka connections. |
| Horizontal pod autoscaling | K8s feature that scales pod replicas based on metrics (CPU in the post) for the REST Proxy service. |
| Standalone Flink job cluster | DoorDash deploys each Flink job separately as its own cluster/service for isolation and scaling. |
| Helm | Kubernetes packaging tool used to deploy generated charts for Flink jobs. |
| Terraform | Infrastructure-as-code tool used to define Flink job resources and configs, plus Kafka/Snowflake infra. |
| Riviera | DoorDash-internal compute abstraction referenced in YAML (`compute_spec.type: RIVIERA`) that compiles SQL/YAML into deployed Flink jobs. |
| Cadence | Workflow engine used to orchestrate multi-step onboarding automation reliably. |
| Retool | Low-code UI framework used to build self-serve schema exploration and onboarding tools. |
| Chronosphere | Third-party metrics backend receiving certain mobile events for monitoring/alerting. |
| Dasher | DoorDash term for delivery drivers; used in the post’s analytics example and naming conventions. |
| Spinnaker | Deployment system DoorDash is exploring for future Flink deployment improvements (mentioned as future work). |
| StatefulSet | Kubernetes workload type DoorDash mentions for better Flink stateful processing support (future work). |

## TL;DR (5 bullets max)

- **Iguazu** is DoorDash’s Kafka+Flink platform that scaled to **hundreds of billions of events/day** with **99.99% delivery** by standardizing event publishing, schemas, and downstream consumption.
- DoorDash centralized event publishing behind **Kafka REST Proxy**, added async produce + warmup, and tuned Kafka producer/topic settings to cut broker CPU **30–40%**.
- DoorDash offered two consumption abstractions: **Flink DataStream API** for engineers and **SQL/YAML-defined Flink jobs** for analysts/casual users.
- They standardized an **event envelope + payload** format, stored envelope in Kafka headers, enforced schemas, and automated **Schema Registry** updates at build time via CI/CD.
- For Snowflake, they used a **two-stage ingest**: Flink writes **Parquet to S3** (exactly-once via checkpoints), then **Snowpipe** loads into Snowflake (per-event isolation), plus onboarding automation (GitHub App + Cadence + Retool) reduced setup from **days to minutes**.

## 1. Prerequisites — concepts you need first

### Kafka partitions, replication, and acknowledgments

**What it is:** Kafka stores a topic as multiple **partitions** (ordered logs). Each partition can have **replicas** (leader + followers) for redundancy.

**Why it matters here:** Iguazu’s throughput (hundreds of billions/day) and durability are governed by partitioning, replication factor, min ISR, and producer ack choices.

**How it works (tiny example):** Suppose topic `checkout_errors` has 2 partitions (P0, P1) and replication factor 2. A record written to P0 is appended on the leader for P0 and replicated to its follower.

- With **acks=leader** (as in the post), the producer considers the write successful once the leader has persisted it.
- With **acks=all**, the leader would wait for followers to confirm replication before acknowledging.

DoorDash trades some durability margin for lower latency and less replication CPU by using RF=2, min ISR=1, and leader-only ack.

### Producer batching and sticky partitioning

**What it is:** Producing one record per request wastes CPU on both producer and broker. Batching groups many records into one request. Sticky partitioning improves batching by sending a run of records to the same partition for a short period.

**Why it matters here:** The post explicitly ties better batching (via REST Proxy centralization + linger 50–100ms) to lower broker CPU, reporting **30–40%** CPU reduction.

**How it works (tiny example):** Imagine 1,000 small events arrive in 100ms.

- Without batching: 1,000 produce requests.
- With batching (linger=50ms): maybe 2–4 requests, each carrying ~250–500 events.

Sticky partitioning helps because if each event randomly picks a partition, each partition gets tiny batches. If the producer sticks to one partition for a moment, that partition gets a larger contiguous batch.

### Kafka REST Proxy as a producer gateway

**What it is:** A centralized service that accepts produce requests and forwards them to Kafka using a shared producer pool.

**Why it matters here:** DoorDash uses REST Proxy so (a) producers don’t need Kafka connection config, (b) they can enforce uniform producer settings, (c) mobile/web can publish via a gateway, and (d) batching improves by aggregating across many producers.

**How it works (tiny example):** Instead of each service owning a Kafka producer, services send events to REST Proxy. The proxy validates the event, buffers it, and flushes batched records to Kafka on an interval or size threshold.

### Flink checkpoints and exactly-once outputs

**What it is:** Flink periodically snapshots its processing state (checkpoint). When sinks participate in the checkpoint protocol, Flink can provide **exactly-once** delivery despite failures.

**Why it matters here:** DoorDash relies on Flink’s StreamingFileSink to write Parquet to S3 “as part of checkpoint,” which they cite as giving “strong consistency and exactly-once delivery.”

**How it works (tiny example):** A Flink job aggregates events into files.

- It writes file data to a temporary location.
- On checkpoint completion, it “commits” the file (renames/moves to final path).
- If the job crashes before commit, Flink restarts from the last completed checkpoint and rewrites the uncommitted output.

This turns “at-least-once retries” into “exactly-once visible files.”

### Schema Registry compatibility checks (build-time, not runtime)

**What it is:** Schema Registry stores versions of schemas and can enforce compatibility rules (e.g., “new fields must be optional”). Build-time checks fail fast before deployment.

**Why it matters here:** DoorDash’s key operational insight is that runtime schema registration is risky: it can overwhelm Schema Registry during releases and cause runtime failures for incompatible changes.

**How it works (tiny example):** If v1 schema has field `store_id` required, and v2 removes it, CI checks fail against compatibility rules. Developers fix the schema change before any producer ships it.

### Two-stage warehouse ingest: S3 staging then Snowpipe

**What it is:** A pattern where you stage stream outputs in an object store (S3) as files, then have the warehouse ingest from that store.

**Why it matters here:** DoorDash uses this to decouple stream processing from Snowflake availability, enable backfills from S3, and isolate pipelines per event.

**How it works (tiny example):** A Flink job writes `s3://iguazu/events/checkout_errors/dt=2022-10-21/hr=10/part-*.parquet`. Snowpipe detects new files (via SQS) and loads them into the Snowflake table for `checkout_errors`.

## 2. The problem

📄 From the source: DoorDash’s legacy approach consisted of multiple independent pipelines moving events from their legacy monolithic web app to Snowflake. Pipelines were inconsistent, single-purpose, and used multiple intermediate systems (“multiple hops”).

### Context and requirements

- 📄 **Volume growth**: billions (and later hundreds of billions) of events per day.
- 📄 **Many producers**: monolith, microservices, and mobile/web devices.
- 📄 **Many consumers**: Snowflake, ML feature generation, monitoring (Chronosphere), and other downstream systems.
- 📄 **High priority**: reliable, low-latency ingest into Snowflake.
- 📄 **Small team operations**: easy to run, scale, and troubleshoot.
- 📄 **Data quality**: end-to-end schema enforcement and evolution.

### Previous architecture and why it broke

📄 From the source: The legacy model encouraged pipeline sprawl: multiple teams built separate ingest flows for different events. The use of multiple transport layers without strong observability created operational blind spots.

### Why a new design was necessary

📄 From the source: DoorDash needed a unified platform that standardizes producing, schemas, consuming abstractions, and onboarding automation—so they can scale data volume without scaling operational burden linearly.

## 3. The solution at a glance

```mermaid
flowchart LR
  subgraph Producers["Event producers"]
    SVC["Microservices (Protobuf events)"]
    MONO["Legacy monolith"]
    DEV["Mobile/Web devices (raw events)"]
  end

  RP["Kafka REST Proxy (Iguazu producer gateway)"]
  SR["Schema Registry"]

  subgraph KafkaLayer["Kafka (multiple clusters)"]
    K1["Kafka cluster A"]
    K2["Kafka cluster B"]
  end

  subgraph FlinkLayer["Flink processing (job-per-event)"]
    VJ["Validation/transform job (raw -> schematized)"]
    PJ["Processing jobs (DataStream API)"]
    SJ["SQL/YAML-compiled jobs (Flink SQL)"]
    S3J["S3 upload job (Parquet via StreamingFileSink)"]
  end

  S3["S3 (Parquet staging, bucketed paths)"]
  SQS["SQS notifications"]
  SP["Snowpipe (per event)"]
  SF["Snowflake (warehouse tables)"]
  CH["Chronosphere (monitoring)"]
  ML["ML platform (real time features)"]

  SVC --> RP
  MONO --> RP
  DEV --> RP

  RP <--> SR
  RP -->|"event-to-cluster mapping"| K1
  RP -->|"event-to-cluster mapping"| K2

  K1 --> VJ
  K2 --> VJ
  VJ --> PJ
  VJ --> SJ

  PJ --> ML
  PJ --> CH
  SJ --> ML
  SJ --> CH

  K1 --> S3J
  K2 --> S3J
  S3J --> S3
  S3 --> SQS
  SQS --> SP
  SP --> SF
```

In simple terms: Iguazu standardizes how events are published (REST Proxy + schemas), how they are processed (Flink jobs via code or SQL), and how they land in Snowflake (S3 staging + Snowpipe), while using automation to make onboarding fast and repeatable.

## 4. How it works — step by step

We’ll trace one running example end-to-end: a **mobile checkout page load error** that must end up both in Snowflake (analytics) and Chronosphere (monitoring).

💭 Assumption / hypothetical: The mobile app emits an event type `CheckoutPageLoadError` with fields:

- `user_id`: `"u_123"`
- `device_os`: `"ios"`
- `error_code`: `"TIMEOUT"`
- `occurred_at_ms`: `1666350000123` (event-time timestamp)

### Step-by-step flow

1. **Device publishes to Iguazu**  
   📄 From the source: Mobile/web devices cannot connect to Kafka directly, so they publish through Kafka REST Proxy.

2. **REST Proxy validates and buffers**  
   📄 From the source: DoorDash modified REST Proxy to validate payloads, support headers (envelope), and respond asynchronously (before broker acks) after buffering.  
   🧠 Engineering knowledge: Central buffering enables larger batches, reducing per-event overhead.

3. **REST Proxy routes to the right Kafka cluster/topic**  
   📄 From the source: Iguazu supports producing to multiple Kafka clusters, with an event-to-cluster mapping abstraction.

4. **Raw mobile event is validated/transformed**  
   📄 From the source: For mobile/web raw events, a separate stream processing application validates and transforms raw events into schematized format.

5. **Flink jobs consume using the right abstraction**  
   📄 From the source: Iguazu supports Flink DataStream API and Flink SQL. Different teams choose based on who is building (engineer vs analyst) and complexity.

6. **Warehouse path: Kafka → Flink → S3 Parquet (exactly-once) → Snowpipe → Snowflake**  
   📄 From the source: Flink writes Parquet to S3 using StreamingFileSink with exactly-once via checkpoints, then Snowpipe loads to Snowflake triggered by SQS.

7. **Monitoring path: Kafka → Flink → Chronosphere**  
   📄 From the source: Some mobile events are integrated with a metrics backend for monitoring/alerting.

### Sequence diagram (request + data movement)

```mermaid
sequenceDiagram
  participant D as Device app
  participant R as REST Proxy
  participant K as Kafka
  participant Fv as Flink validate/transform
  participant Fw as Flink warehouse sink
  participant S3 as S3
  participant Q as SQS
  participant P as Snowpipe
  participant W as Snowflake
  participant C as Chronosphere

  D->>R: POST event (raw)
  R->>R: Validate, add envelope header
  R->>R: Buffer for batching
  R->>D: 202 Accepted (async produce)
  R->>K: Produce batched records
  K->>Fv: Stream records
  Fv->>Fw: Schematized event
  Fv->>C: Emit monitoring metric/event
  Fw->>S3: Write Parquet (commit on checkpoint)
  S3->>Q: New file notification
  Q->>P: Trigger load
  P->>W: Copy into table
```

## 5. Deep dive — internals

### Legacy pipeline vs Iguazu platform

In simple terms: DoorDash replaced a patchwork of one-off pipelines with one platform that standardizes ingestion, schemas, processing, and warehouse delivery.

📄 From the source: The legacy system had multiple hops, multiple pipelines, high latency/cost, and operational burden.

**Recreated Figure 1 (legacy data pipeline, conceptual):**

```mermaid
flowchart LR
  A["Legacy monolith"] --> B["Pipeline A (custom)"]
  A --> C["Pipeline B (custom)"]
  A --> D["Pipeline C (custom)"]
  B --> X["Intermediate hop(s)"]
  C --> Y["Intermediate hop(s)"]
  D --> Z["Intermediate hop(s)"]
  X --> S["Snowflake"]
  Y --> S
  Z --> S
```

**What broke operationally (why hops hurt):**

- 🧠 Engineering knowledge: Each hop adds buffering, retries, and failure modes. Without clear end-to-end observability, you can’t easily answer, “Where did event X get stuck?”
- 🧠 Engineering knowledge: Multiple different pipelines mean config drift (different schemas, different retries, different quality filters), which increases data quality issues.

### Producing events: Kafka REST Proxy as a central gateway

In simple terms: REST Proxy turns “many services must be Kafka experts” into “one platform team hardens one gateway.”

📄 From the source: DoorDash chose REST Proxy over embedding Kafka clients everywhere due to operational burden, consistency of configuration, and supporting mobile/web producers.

**Recreated Figure 2 subset (producer side):**

```mermaid
flowchart LR
  P1["Microservice"] --> RP["REST Proxy (shared producers)"]
  P2["Mobile/Web"] --> RP
  P3["Monolith"] --> RP
  RP -->|"batching"| K["Kafka clusters"]
  RP <--> SR["Schema Registry"]
```

#### What DoorDash added on top of REST Proxy

📄 From the source: DoorDash implemented:

- **Multi-cluster produce** via event-to-cluster mapping  
  🧠 Engineering knowledge: This is a control-plane decision: “event type → cluster/topic,” decoupling producers from Kafka topology.

- **Async produce response** (respond after validation + buffering)  
  📄 From the source: This reduces response time and improves batching/availability.  
  🧠 Engineering knowledge: It changes failure semantics. A 2xx response means “accepted into proxy buffer,” not “durably stored in Kafka.” That is why monitoring broker acks + retries matters.

- **Readiness warm-up** (metadata prefetch + test produce)  
  📄 From the source: This mitigates cold starts by warming caches/connections before serving traffic.

- **Kafka header support** for the event envelope  
  📄 From the source: Envelope in headers lets consumers reconstruct consistent metadata regardless of payload encoding.

#### Async produce tradeoff: what you gain and what you risk

In simple terms: you trade slightly weaker durability for faster publishes and higher availability.

| Dimension | Sync produce (wait for broker ack) | Async produce (DoorDash approach) |
|---|---|---|
| Client latency | Higher | Lower |
| Batching efficiency | Lower (per-client) | Higher (shared buffer across clients) |
| Durability at response time | Stronger | Weaker (accepted, not necessarily persisted) |
| Failure mode | Client sees errors sooner | Some accepted events may be lost if Kafka is unavailable |

📄 From the source: DoorDash offsets the risk with proxy-side retries and close monitoring of broker acknowledgments.

### Kafka configuration tuning for throughput

In simple terms: the cheapest event is the one you write once, in big batches, with just enough replication for your risk tolerance.

📄 From the source: DoorDash tuning choices:

- RF=2 and min ISR=1 (instead of RF=3), reducing disk and replication CPU.
- Acknowledgment after leader persistence (not waiting for followers).
- Sticky partitioner with linger=50–100ms to improve batching.

**Worked example: how replication affects write work**

💭 Assumption / hypothetical: Suppose each event is 500 bytes and you ingest 2 million events/sec (\(\approx\) “hundreds of billions/day” scale). Raw write bandwidth is:

\[
2{,}000{,}000 \ \text{events/s} \times 500 \ \text{bytes} \approx 1 \ \text{GB/s}
\]

Replication multiplies broker work:

- RF=3 means ~3 GB/s of disk/network replication traffic (simplified view).
- RF=2 means ~2 GB/s.

That’s why lowering RF can materially reduce broker CPU and IO—at the cost of less redundancy.

📄 From the source: DoorDash reports these tunings reduced broker CPU by **30–40%**.

### Running REST Proxy in Kubernetes (autoscaling + cold-start mitigation)

In simple terms: Kubernetes gives DoorDash a standard way to deploy, scale, and health-check the gateway that all producers depend on.

📄 From the source: DoorDash deploys REST Proxy as an internal Kubernetes service with horizontal pod autoscaling based on CPU.

**Recreated Figure 3 (HPA effect, conceptual):**

```mermaid
flowchart TD
  L["CPU rises (more produce traffic)"] --> H["HPA scales up REST Proxy pods"]
  H --> B["More pods share buffering + outbound Kafka produces"]
  B --> L2["CPU per pod returns toward target"]
```

📄 From the source: They also used readiness probes to warm caches and Kafka connections to avoid cold start problems.

### Event processing: two consumption abstractions (DataStream API and SQL)

In simple terms: Iguazu gives power users a code API and casual users a SQL-like interface, both running on the same Flink foundation.

📄 From the source: Flink’s layered APIs fit Iguazu’s platform goal. DoorDash supports DataStream API and Flink SQL.

#### DataStream API jobs (engineer-focused)

📄 From the source: Engineers clone a template, write code, define job configs (parallelism, task managers) in Terraform, build a Docker image, and deploy via generated Helm charts into a standalone Flink job cluster.

**Recreated Figure 4 (build + deploy pipeline):**

```mermaid
flowchart LR
  Dev["Engineer clones template + writes DataStream code"] --> Build["Build JAR + Docker image (job JAR + base Flink image)"]
  Build --> IaC["Terraform template defines job config (parallelism, TMs, resources)"]
  IaC --> Chart["Generate Helm chart from templates"]
  Chart --> Deploy["Deploy standalone Flink job cluster on Kubernetes"]
  Deploy --> Run["JobManager + TaskManagers run the job"]
```

🧠 Engineering knowledge: Standalone-per-job improves failure isolation (one bad job doesn’t take down a shared cluster) and helps scale independently, at the cost of more clusters to manage.

#### SQL/YAML jobs (analyst/casual-user-focused)

In simple terms: a YAML file is the “source code” for a SQL job, and CI/CD turns it into a deployed Flink application.

📄 From the source: DoorDash provides a YAML abstraction. Users create a PR with YAML; on merge, CD compiles it into a Flink app and deploys it.

**From the source (YAML example, trimmed for readability):**

```yaml
sources:
  - name: canary_store_order_count
    type: REALTIME
    compute_spec:
      type: RIVIERA
      riviera_spec:
        kafka_sources:
          - cluster: default
            topic: store_timeline_events
            proto_class: "com.doordash.timeline_events.StoreTimelineEvent"
        sql: >-
          SELECT store_id as st,
                 SUM(CAST(has_store_order_confirmed_data AS INT)) as saf_st_p20mi_order_count_sum_canary
          FROM store_timeline_events
          GROUP BY HOP(_time, INTERVAL '20' SECONDS, INTERVAL '20' MINUTES), store_id
        resource_config:
          number_task_manager: 2
          memory: "1Gi"
          cpu: "2400m"
features:
  - name: canary_store_order_count
    source: canary_store_order_count
    materialize_spec:
      sink:
        - prod_canary_features
      feature_ttl: 1200
    metadata_spec:
      description: Store Order Sum over 20 minute
```

What this YAML implies (reading it like an engineer):

- It consumes `store_timeline_events` from Kafka.
- It runs a hopping window aggregation (20-minute windows hopping every 20 seconds).
- It deploys with explicit resource config (2 task managers, ~2.4 CPU each, 1Gi memory each).
- It writes a named feature to a sink `prod_canary_features` and sets TTL.

📄 From the source: DoorDash notes the detailed SQL abstraction platform is covered in another blog (not available in cached source).

### Unified event format: envelope in headers, payload in value

In simple terms: every event shares the same wrapper (envelope), regardless of what the payload is, and the wrapper lives in Kafka headers so consumers can always read it.

📄 From the source: Iguazu standardizes event format as envelope + payload. Envelope includes context, metadata/encoding, schema references, and a flexible properties blob.

**Recreated Figure 5 (storage vs runtime representation):**

```mermaid
flowchart LR
  subgraph KafkaRecord["Kafka record (storage)"]
    H["Headers: Event envelope (context, encoding, schema refs, properties)"]
    V["Value: Payload bytes (Protobuf/Avro/etc.)"]
  end

  Lib["Iguazu serialization library"] --> KafkaRecord
  KafkaRecord --> Lib2["Iguazu deserialization library"]
  Lib2 --> App["Consumer runtime Event object (envelope + decoded payload)"]
```

#### Schema enforcement paths: microservices vs mobile/web

📄 From the source:

- Microservice-produced events are validated/encoded at the producer; invalid payloads are dropped before producing.
- Mobile/web events arrive as raw JSON; a separate stream processing job validates/transforms them to the schematized format.

🧠 Engineering knowledge: This split is common because mobile/web clients are hard to keep in lockstep with schema changes, and raw events need normalization before strong downstream contracts.

### Protobuf ↔ Avro conversion for heterogeneous sinks

In simple terms: DoorDash keeps one canonical event definition in Protobuf, but converts to Avro where warehouse/tooling ecosystems expect it.

📄 From the source: Events are defined in a central Protobuf repo. The Iguazu library wraps Protobuf for microservices. For destinations that support Avro better, the library converts Protobuf to Avro (and back if needed), leveraging Avro’s Protobuf support.

🧠 Engineering knowledge: Central schemas reduce the “semantic drift” problem where different teams interpret events differently.

**Worked example (what “convert Protobuf to Avro” usually means):**

💭 Assumption / hypothetical: A Protobuf event payload might look like:

```proto
message CheckoutPageLoadError {
  string user_id = 1;
  int64 occurred_at_ms = 2;
  string error_code = 3;
}
```

When writing to warehouse-friendly sinks, the library can emit an Avro record with an Avro schema that mirrors the fields and types:

```json
{
  "type": "record",
  "name": "CheckoutPageLoadError",
  "fields": [
    { "name": "user_id", "type": "string" },
    { "name": "occurred_at_ms", "type": "long" },
    { "name": "error_code", "type": "string" }
  ]
}
```

Key mapping rules to watch in real systems (why a library is helpful):

- 🧠 Engineering knowledge: **Optional/nullable fields** often become Avro unions like `["null","string"]` with a default.
- 🧠 Engineering knowledge: **Enums and nested messages** need consistent naming and namespace handling so consumers can evolve schemas safely.
- 🧠 Engineering knowledge: **“oneof” fields** in Protobuf typically need a clear Avro representation (often a union of record types) to avoid ambiguous columns downstream.

### Build-time Schema Registry automation (CI/CD integration)

In simple terms: DoorDash moved schema registration left, so incompatible schema changes fail CI rather than failing production pipelines.

📄 From the source: They avoid runtime registration to prevent registry scaling issues and runtime failures on incompatibility.

**Recreated CI/CD flow (conceptual):**

```mermaid
flowchart LR
  PR["PR updates Protobuf definitions"] --> CI["CI checks compatibility vs Schema Registry"]
  CI -->|compatible| Merge["Merge PR"]
  CI -->|incompatible| Fail["Fail CI (block merge)"]
  Merge --> CD["CD registers/updates schemas in Schema Registry"]
  CD --> Release["Release Protobuf binaries + schemas stay consistent"]
```

📄 From the source: This guarantees early detection and consistency between released Protobuf binaries and Registry schemas.

### Data warehouse integration: Kafka → Flink → S3 (Parquet) → Snowpipe → Snowflake

In simple terms: Flink writes reliable Parquet files to S3, then Snowflake loads them as soon as they appear.

📄 From the source: This two-step approach decouples streaming ingest from Snowflake’s availability and enables backfills from S3.

**Recreated data path with failure isolation (per-event pipelines):**

```mermaid
flowchart LR
  K["Kafka topic (one event type)"] --> F["Flink job (S3 upload)"]
  F -->|"StreamingFileSink, commit on checkpoint"| S3["S3: parquet files (bucketed)"]
  S3 --> Q["SQS message"]
  Q --> P["Snowpipe (for this event)"]
  P --> S["Snowflake table (for this event)"]
```

#### Why StreamingFileSink helps with strong consistency

📄 From the source: StreamingFileSink completes uploads as part of Flink checkpoints, giving strong consistency and exactly-once delivery.

🧠 Engineering knowledge: For file sinks, the hard part is avoiding duplicates when a job retries. Checkpoint-coordinated commit is the standard solution: only “committed” files become visible to downstream loaders.

#### S3 bucketing (directory partitioning) as a performance lever

📄 From the source: StreamingFileSink supports custom bucketing; DoorDash used it to partition data at the S3 directory level and reduce downstream loading time.

💭 Assumption / hypothetical: A common pattern is `dt=YYYY-MM-DD/hr=HH/topic=.../part-*.parquet`, which lets loaders prune to the relevant time partitions.

### Working towards a self-serve platform (automation + UI)

In simple terms: DoorDash treats “onboarding a new event” as a workflow that can be automated end-to-end, rather than a human-run checklist across many repos.

📄 From the source: Each event has its own Flink job + Snowpipe for isolation, which increases infra setup. Initially onboarding required PRs across multiple Terraform repos.

**Recreated Figure 6 (automation orchestrating onboarding, conceptual):**

```mermaid
flowchart TD
  U["User requests new event onboarding"] --> UI["Retool UI or request form"]
  UI --> Ctrl["Controller service (creates PRs)"]
  Ctrl --> WF["Cadence workflow orchestrates steps"]
  WF --> R1["Repo A PR: Kafka topic + ACLs"]
  WF --> R2["Repo B PR: Flink job templates/config"]
  WF --> R3["Repo C PR: S3 bucket paths + IAM"]
  WF --> R4["Repo D PR: Snowflake table + Snowpipe"]
  R1 --> App["GitHub App merges after approvals"]
  R2 --> App
  R3 --> App
  R4 --> App
  App --> Done["Event pipeline created, ready to produce/consume"]
```

📄 From the source: This reduced onboarding time from **days to minutes**.

**Recreated Figure 7/8 (self-serve UI capabilities, conceptual):**

- **Schema exploration UI**: search schemas by regex, drill into subjects/versions, select the right schema.
- **Snowflake customization UI**: view/edit the target table schema and Snowpipe settings before provisioning.

## 6. Scaling & performance math

📄 From the source: Iguazu processes “hundreds of billions” of events/day with 99.99% delivery rate and reduced Kafka broker CPU by 30–40% via tuning.

### How big is “hundreds of billions/day” in throughput?

💭 Assumption / hypothetical: Use 300 billion events/day as an order-of-magnitude example.

\[
300 \times 10^9 \ \text{events/day} \div 86{,}400 \ \text{s/day} \approx 3.47 \times 10^6 \ \text{events/s (average)}
\]

Peak rates can be much higher than average (diurnal cycles, incidents, launches), so designs usually plan for multiples of the average.

### Bandwidth and broker work (back-of-envelope)

💭 Assumption / hypothetical: average encoded event payload (plus headers) is 600 bytes on Kafka.

\[
3.47 \times 10^6 \ \text{events/s} \times 600 \ \text{bytes} \approx 2.08 \ \text{GB/s}
\]

Now factor in replication:

- RF=2 → ~4.16 GB/s internal write/replication traffic (very simplified model).
- RF=3 → ~6.24 GB/s.

This is why DoorDash’s choice of RF=2 can materially lower broker CPU and IO compared to RF=3, especially when combined with improved batching.

### Where the real bottleneck tends to be

🧠 Engineering knowledge: For high-QPS event pipelines, bottlenecks often show up as:

- **Broker CPU** (per-request overhead, replication) when batches are small.
- **Network** (cross-AZ traffic) as throughput grows.
- **Partition hot-spots** if the keying strategy sends too much to one partition.
- **Downstream sink backpressure** (warehouse or object store throttling).

📄 From the source: DoorDash explicitly calls out batching and configuration tuning as a lever, with a quantified 30–40% CPU reduction.

### What changes at 10x / 100x scale?

At 10x events:

- You usually need more partitions and brokers to keep per-partition throughput reasonable.
- You need stronger operational automation (onboarding, schema enforcement) because manual steps become a bottleneck.

At 100x events:

- Control-plane scaling (schema registry, onboarding workflows, CI/CD throughput) becomes as important as data-plane scaling.
- Storage costs dominate; tuning replication factor and retention policies materially change cost.
- “Per-event pipeline” isolation may require standard templates and aggressive automation to avoid operational explosion.

## 7. Design decisions & alternatives

### Key choices DoorDash made (and why)

| Decision | Chosen in the post | Why it helps | Main downside / risk |
|---|---|---|---|
| Producer integration | REST Proxy gateway | Central config + mobile/web support + better batching | Extra hop, gateway becomes critical dependency |
| Produce response semantics | Async accept after buffer | Lower latency + higher availability + larger batches | Some accepted events can be lost if Kafka unavailable |
| Kafka durability settings | RF=2, min ISR=1, leader-only ack | Less replication overhead, lower broker CPU | Lower redundancy and durability margin than RF=3 + stricter acks |
| Processing engine | Flink | Low latency, event time, fault tolerance, broad connectors | Operational complexity, state management |
| Consumption UX | DataStream + SQL | Covers engineers and analysts | Two abstractions to support |
| Warehouse ingest | S3 Parquet then Snowpipe | Decouples from Snowflake, enables backfill/replay from S3 | Extra storage step + SQS/Snowpipe integration complexity |
| Isolation | One pipeline per event | Failure isolation and independent scaling | More infra objects per event (topics, jobs, pipes, tables) |

### Alternatives (when you might choose them)

- **Direct Kafka clients in every service**  
  Good when: you have a small number of producer services and strong Kafka expertise in teams.  
  Risk: config drift and inconsistent batching; hard to support mobile/web.

- **Managed ingestion tools (third-party or cloud-native)**  
  Good when: you want to reduce platform engineering effort.  
  Tradeoff: less customization; may not fit bespoke schema/envelope and multi-cluster routing needs (DoorDash’s motivation to shift strategy).

- **Stream-to-warehouse direct sinks (no S3 staging)**  
  Good when: the warehouse is stable, and you can tolerate coupling and fewer backfill options.  
  Tradeoff: sink failures can stall the streaming job; replay might be limited by Kafka retention (DoorDash explicitly wanted decoupling).

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Kafka cluster unavailable | REST Proxy produce error rates; broker ack monitoring | Async accepts may build backlog or drop; pipelines stall | Retry at proxy; fail over if multi-cluster; reprocess from source if needed | Capacity planning, broker health alerts, multi-AZ design |
| REST Proxy pod cold start | Latency spikes after deploy | Producers see slower accepts; smaller batches reduce efficiency | Warm caches via readiness probe | Keep warm-up checks, HPA tuning, staged rollouts |
| Schema incompatibility introduced | CI failures in Protobuf repo | Prevents schema deployment (good) | Fix schema change, re-run CI | Build-time compatibility checks (DoorDash approach) |
| Mobile raw events not transformed | Lag in validation/transform job | Downstream consumers receive raw/inconsistent format or miss data | Restart job; replay from Kafka retention | Dedicated validation job, monitoring on lag and drop rates |
| Flink checkpoint failures | Flink metrics/alerts | Exactly-once sinks may stall; output delays | Investigate state backend/resources; restart job from checkpoint | Resource sizing, stable storage, checkpoint interval tuning |
| S3 throttling or permission issues | Sink error metrics | Warehouse loads delayed; backlog accumulates | Retry; restore IAM; backfill from Kafka/S3 | Least-privilege reviews, load testing, partition/bucketing |
| Snowflake/Snowpipe outage | Load failures, SQS backlog | Data not available in Snowflake; S3 continues to accumulate | Snowpipe resumes; backfill from S3 | Decoupling via S3 stage; alerting on load lag |
| Hot partition in Kafka topic | Partition-level lag metrics | Throughput collapses for that partition | Repartition or adjust keying | Key design reviews, shard keys, canary tests |
| Onboarding automation stuck | Cadence workflow status | New event onboarding blocked | Rerun workflow; manual intervention | Idempotent steps, retries, human approvals where needed |

## 9. Critical evaluation

### Strengths

- 📄 **Quantified performance win**: the post provides a real number (30–40% broker CPU reduction) tied to concrete tuning (batching, sticky partitioner, replication/acks choices).
- 📄 **Platform thinking**: standardized producing + schemas + consuming abstractions + onboarding automation reduces “pipeline sprawl.”
- 📄 **Operational isolation**: job-per-event + Snowpipe-per-event isolates blast radius and allows targeted scaling.
- 🧠 **Decoupled warehouse ingest**: S3 staging is a pragmatic way to handle warehouse instability and retention limits.

### Weaknesses / hidden assumptions

- 🧠 **Durability tradeoffs may be unacceptable for some events**: RF=2, min ISR=1, and leader-only ack reduce redundancy. For high-criticality events, you may want stricter settings or separate topics.
- 🧠 **Async produce changes correctness contracts**: clients may assume accepted means durable. This requires careful semantics documentation and monitoring.
- 🧠 **Per-event pipelines can explode operational objects**: without strong templates and automation (which DoorDash built), this can become unmanageable.
- 🧠 **Schema Registry becomes a critical control-plane dependency**: build-time checks help, but outages still block schema evolution and potentially deployments.

### Improvements you might consider (hypothetical)

- 💭 Assumption / hypothetical: Use tiered durability profiles (e.g., “gold” topics use RF=3 + stricter acks; “bronze” uses RF=2) depending on event importance.
- 💭 Assumption / hypothetical: Add a dead-letter stream for invalid/unparseable events rather than dropping, when auditability matters.
- 💭 Assumption / hypothetical: Evaluate unified multi-tenant Flink clusters for some workloads if cluster-per-job overhead grows too large, while preserving isolation via quotas and namespaces.

## 10. Interview angle (Staff / Principal)

### How to present this design in an interview

Frame it as a platform evolution:

- Start from the legacy pain (pipeline sprawl, multi-hop ops blind spots, latency/cost).
- State requirements (heterogeneous producers/consumers, schema enforcement, low-latency warehouse ingest, small-team ops).
- Present the architecture: Kafka as central log, REST Proxy as ingest gateway, Flink as processing platform with dual abstractions, standardized event envelope, build-time schema automation, and S3→Snowpipe warehouse ingest.
- Emphasize tradeoffs and operational posture (durability vs throughput, job-per-event isolation, self-serve onboarding).

### Follow-up questions (with answers)

**Q1: Why choose REST Proxy instead of Kafka clients everywhere?**  
Answer: Centralizing producers reduces per-team Kafka expertise requirements, enforces uniform producer config, supports mobile/web producers, and improves batching by aggregating across many clients—directly tied to the post’s CPU reduction claim.

**Q2: How can async produce be safe?**  
Answer: It’s safe if the contract is “accepted into proxy buffer,” and you back it with retries, durable proxy behavior where possible, and monitoring of broker acknowledgments. For critical events, you can choose synchronous semantics or stronger durability settings.

**Q3: How does the S3 staging step help Snowflake ingest?**  
Answer: It decouples stream processing from Snowflake failures, enables replay/backfill from S3 (important given Kafka retention limits), and allows file-based optimizations (Parquet + bucketing) for faster loads.

**Q4: Why deploy one Flink job per event?**  
Answer: Failure isolation and independent scaling: a broken pipeline affects one event type, not all. The tradeoff is more infra objects, so you need strong automation and templates (DoorDash built GitHub App + Cadence workflows + Retool UI).

**Q5: What’s the riskiest choice in this design?**  
Answer: Durability choices (RF=2, min ISR=1, leader-only ack) and async produce can lead to data loss in failure modes. You mitigate with monitoring, retries, and using stricter settings for higher-criticality event classes.

**Q6: How do you keep schema evolution from breaking consumers?**  
Answer: Central schemas + Schema Registry + compatibility rules + build-time CI checks prevent incompatible changes from shipping. This shifts failures from runtime to CI where they’re easier to fix.

### Common mistakes candidates make

- Treating “events/day” scale as only a data-plane problem and ignoring control-plane scaling (schema, onboarding, CI/CD).
- Proposing exactly-once without explaining the sink commit protocol (DoorDash explicitly relies on checkpoint-coordinated file commits).
- Ignoring the contract change introduced by async produce responses.

## 11. Key insights & reusable patterns

- **Centralize ingestion to standardize correctness and performance** (REST Proxy as a choke point for config, batching, and schema enforcement).
- **Offer multiple developer abstractions on one engine** (DataStream for engineers, SQL for broader users).
- **Treat schema as a first-class product** (unified envelope + build-time registry automation).
- **Decouple warehouse ingest with object-store staging** (stream → S3 files → warehouse load).
- **Automate onboarding as a workflow** (controller + GitHub App + workflow engine + UI).

## 12. Common misconceptions

- “Kafka alone is the event platform.”  
  Kafka is the backbone log, but Iguazu’s value is in standard contracts (envelope/schemas), processing abstractions, warehouse delivery, and onboarding automation.

- “Exactly-once means no duplicates ever.”  
  Exactly-once is scoped to the parts that participate in the protocol (Flink job + sink). External consumers still need to handle retries and idempotency at boundaries.

- “Schema enforcement is just adding a schema registry.”  
  The hard part is operationalizing evolution: compatibility rules, build-time checks, and keeping binaries and schemas consistent (DoorDash’s CI/CD design).

## 13. Revision cheat sheet

- **Iguazu core**: REST Proxy gateway → Kafka (multi-cluster) → Flink jobs (DataStream + SQL) → sinks (S3/Snowflake, ML, Chronosphere)  
- **Key producer optimizations**: batching + sticky partitioner + linger 50–100ms + async accept + readiness warmup  
- **Durability settings (post)**: RF=2, min ISR=1, leader-only ack  
- **Schema strategy**: envelope in headers, payload in value, Schema Registry + CI/CD compatibility checks  
- **Warehouse path**: Flink StreamingFileSink → S3 Parquet (commit on checkpoint) → SQS → Snowpipe → Snowflake  
- **Ops scaling**: job-per-event isolation + automation (GitHub App + Cadence + Retool) reduced onboarding from days to minutes

## 14. Self-test questions

1. Why does centralizing producers behind REST Proxy improve batching compared to Kafka clients in each service?
2. What does “async produce” change about the meaning of a successful response?
3. How do Flink checkpoints enable exactly-once file outputs with StreamingFileSink?
4. Why is build-time schema compatibility checking safer than runtime schema registration?
5. What are the benefits of the S3 staging layer before Snowflake?
6. What is the operational tradeoff of “one pipeline per event”?
7. What risks do RF=2 and min ISR=1 introduce compared to RF=3 and stricter acks?

<details><summary>Answer</summary>
1) REST Proxy aggregates events across many clients into shared buffers/producers, forming larger batches and reducing per-request overhead. 2) Success means “validated and buffered” not necessarily “durably written to Kafka yet.” 3) Outputs are committed only on checkpoint completion, so retries after failure don’t make duplicate visible files. 4) It catches incompatible changes before deployment and avoids runtime spikes and failures. 5) It decouples stream processing from Snowflake availability and enables backfills/replays from S3. 6) Better isolation and scaling per event, but more infra objects and automation needs. 7) Lower redundancy and weaker durability guarantees during broker failures or partitions.
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Intro + motivation | Real time events are important; billions/day is challenging | 📰 plain English; §2 |
| Use case: OLAP warehouse | Almost all events go to Snowflake for analysis (Dasher assignment example) | 📰; §4 running example context |
| Use case: downstream processing | Delivery events feed ML feature generation | 📰; §3 diagram; §11 patterns |
| Use case: monitoring | Mobile checkout errors go to Chronosphere | 📰; §4 running example; §3 diagram |
| Legacy system worked | Multiple pipelines from monolith to Snowflake with multiple hops | 📰; §5 “Legacy pipeline” + recreated Figure 1 |
| Legacy problems | Cost inefficiency + ops difficulty → latency/cost/overhead | 📰; §2 |
| Introducing Iguazu | New system to replace legacy, built over 2 years | 📰; §2 |
| Iguazu objectives | Heterogeneous sources/dests, accessible, schema enforcement/evolution, scalable/fault-tolerant | 📰; §2 requirements |
| Strategy shift | Move from AWS/third-party reliance to OSS building blocks | 📰; §2 |
| Scale and delivery | Hundreds of billions/day, 99.99% delivery rate | 📰; §6 scaling math |
| Focus areas | Simplify publishing; multiple consumer abstractions; automate onboarding | 📰; §3–§5 |
| Choose Kafka | Kafka as pub/sub to unify sources and provide throughput | 📰; §1 prereq; §5 producer deep dive |
| REST Proxy rationale | Kafka client everywhere has disadvantages; mobile/web can’t connect | 📰; §5 REST Proxy section |
| REST Proxy OOTB features | Formats, batching, Schema Registry integration | 📰; §5 REST Proxy section |
| REST Proxy customizations | Multi-cluster produce, async requests, readiness warmup, headers support | 📰; §5 REST Proxy customizations |
| Producer config tuning | RF=2, min ISR=1, leader-only ack, sticky partitioner + linger 50–100ms | 📰; §1 prereqs; §5 Kafka tuning |
| Reported CPU reduction | Tuning reduced broker CPU 30–40% | 📰; §5 Kafka tuning; §6 |
| Run in Kubernetes | REST Proxy deployed in K8s with HPA on CPU | 📰; §5 Kubernetes section + recreated Figure 3 |
| Event processing abstractions | Support DataStream API and Flink SQL | 📰; §5 “two abstractions” |
| Flink selection reasons | Low latency, event time, fault tolerance, connectors | 📰; Keywords; §5 processing section |
| Deployment with Helm | Base image, HA, metrics; standalone job per service | 📰; §5 deployment section + recreated Figure 4 |
| SQL abstraction motivation | Data analysts need SQL; YAML defines wiring/logic/resources | 📰; §5 SQL/YAML section |
| YAML example | Example YAML with Kafka source, SQL hop window, resource config, feature TTL | §5 SQL/YAML section (included + explained) |
| PR-to-deploy flow | PR merge triggers CD to compile YAML and deploy Flink job | 📰; §5 SQL/YAML section |
| Unified event format | Standard envelope + payload; envelope includes flexible properties | 📰; §5 unified event format |
| Validation per source | Microservices validated/encoded; mobile/web raw then transformed by separate job | 📰; §5 schema enforcement paths |
| Serialization library | Envelope in headers, payload in value; consumers reconstruct Event | 📰; §5 Figure 5 recreation |
| Protobuf and central repo | Events defined in shared Protobuf repo; Event wraps Protobuf | 📰; §5 Protobuf/Avro |
| Avro conversion | Convert Protobuf to Avro for destinations, back when needed | 📰; §5 Protobuf↔Avro |
| Schema Registry use | Register all events; Protobuf schema support enables generic processing | 📰; §5 Schema Registry |
| Runtime registration problem | Runtime schema updates cause scale issues and runtime failures | 📰; §5 build-time automation |
| CI/CD solution | CI validates compatibility; CD updates Schema Registry on merge | 📰; §5 CI/CD flow diagram |
| Warehouse integration overview | Two-stage: Flink to S3 Parquet, then Snowpipe to Snowflake | 📰; §5 warehouse integration |
| Decouple from Snowflake | S3 staging avoids Snowflake failures impacting streaming; backfill from S3 | 📰; §5 warehouse integration; §6 |
| StreamingFileSink | Exactly-once/strong consistency via checkpoint commit; supports bucketing | 📰; §1 prereq; §5 sink consistency + bucketing |
| Snowpipe details | Triggered by SQS; allows simple transformations during copy | 📰; §5 warehouse integration |
| Per-event isolation | Each event has its own Flink app and its own Snowpipe | 📰; §5 per-event pipeline diagram; §7 tradeoffs |
| Self-serve platform problem | Infra-as-code across repos makes onboarding support-heavy | 📰; §5 self-serve section |
| Git automation | GitHub App + controller service creates/merges PRs | 📰; §5 onboarding automation |
| Cadence workflow | Orchestrates onboarding as reliable workflow | 📰; §5 automation diagram |
| Onboarding time reduced | Reduced from days to minutes | 📰; §5; TL;DR |
| Retool UI | UI for schema exploration + onboarding + Snowflake customization | 📰; §5 UI description |
| Learnings | Platform mindset beats ad-hoc tech piles | 📰; §11 insights |
| Future work | CDP, sessionization, better Flink stateful processing (StatefulSet/PVs), Spinnaker, data lake integration | 📰; §9 improvements; §11 patterns |
| Acknowledgements | Team members and collaborators thanked | Mentioned in 📰 (implicitly covered by full retelling) |

## References

- [Building scalable real time event processing with Kafka and Flink](https://careersatdoordash.com/blog/building-scalable-real-time-event-processing-with-kafka-and-flink/) (DoorDash, Allen Wang, 2022-10-21)
