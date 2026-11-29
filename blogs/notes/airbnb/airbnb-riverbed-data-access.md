# Riverbed (Airbnb) — Optimizing data access at scale — Explained

> **Concept:** 04-streaming-cdc-and-queues
> **Source:** [Riverbed: Optimizing data access at Airbnb’s scale](https://medium.com/airbnb-engineering/riverbed-optimizing-data-access-at-airbnbs-scale-c37ecf6456d9) · Jul 25, 2023 · [Riverbed data hydration — Part 1](https://medium.com/airbnb-engineering/riverbed-data-hydration-part-1-e7011d62d946) · Sep 10, 2024 · Airbnb Engineering
> **Related sources used:** none
> **Access notes:** Both posts were read from local cached copies (no web access needed). The series references additional parts that are not in the local cache, so coverage is partial. Missing parts mentioned by the posts: a next post that will “discuss the Source Pipeline in detail” (especially its interaction with Notification Pipelines), plus future posts covering “design considerations”, “performance optimizations”, “future development directions”, and deeper coverage of Riverbed’s “batch system”. Images were not captured; diagrams were recreated from the text (some are necessarily conceptual, not exact).
> **Reading time:** ~55 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)
### 📰 Part 1 — Riverbed: Optimizing data access at Airbnb’s scale (Jul 25, 2023)


📄 From the source: Airbnb’s growth increased (1) the number of databases they run, (2) the variety of data types those databases serve, and (3) the number of “data-intensive services” that read from those databases. They also moved into a **Service-Oriented Architecture (SOA)** [many small services, each owning some data], which made the “dependency graph” harder to manage.

📄 From the source: Airbnb noticed a recurring pattern of “hard queries” on their read path:
- **Multiple data sources** must be read (not just one table).
- Lots of **hydration logic** [fetch related objects and stitch them into the shape the product needs].
- **Transformations** that are hard to optimize.

📄 From the source: They use the payment system as an example. After a monolith → SOA transition, data needed to compute fees, dates, currencies, amounts, and earnings became “scattered across various services and tables”. Serving read-heavy payment requests became hard to do “simply and performantly”.

📄 From the source: A common industry solution is to **pre-compute** the most-frequented query results into a **read-optimized table**, often called a **materialized view** [a table that stores the result of a query so reads are fast].

📄 From the source: But in SOA, those materialized views often depend on **multiple databases**, not just one. Implementations often combine:
- **Change Data Capture (CDC)** [turn database row changes into an event stream],
- **Stream processing** [consume and transform events continuously],
- A **database / sink** to store the final, denormalized results.

📄 From the source: They reference **Lambda** and **Kappa** architectures:
- **Lambda**: a real-time path + a batch path.
- **Kappa**: streaming only (simpler), but harder backfills and consistency with out-of-order events.

📄 From the source: To simplify building and operating “distributed materialized views” at Airbnb, they built **Riverbed**, described as “Lambda-like”. Product engineers can define the queries and business logic **declaratively** using **GraphQL** for both:
- **Online / streaming**: incremental updates as CDC events arrive.
- **Offline / batch**: fill missing data / backfill / reconcile.

📄 From the source: Riverbed’s job is to “efficiently execute queries, compute derived data, and write to one or more sinks”, while handling hard system problems like:
- concurrent writes,
- versioning,
- integrations with different infra components,
- correctness guarantees.

📄 From the source: Riverbed has two big subsystems:

### Streaming system (online path)

📄 From the source: The streaming system addresses incremental view materialization when “system-of-record tables” change. It:
1. Consumes CDC events via a Kafka-based system.
2. Converts those CDC events into **“notification” triggers**, associated with specific **document IDs** in the sink.
3. A notification trigger means: “refresh this document”.
4. This runs highly parallel with batched, out-of-order consumers.
5. Within each batch, notifications are **deduplicated**, then written to Kafka.

📄 From the source: A second process then consumes those notification triggers and:
- does joins / stitching / user-defined operations,
- transforms each “notification” into a **document**,
- “drains” the document to the sink.

📄 From the source: Whenever a source table changes, Riverbed replaces the affected sink document with a newer version, achieving **eventual consistency** [the sink converges to the correct state after some delay].

### Batch system (offline path)

📄 From the source: Riverbed assumes there can be **event loss** (CDC bugs, pipeline issues, etc). So it has a batch system to reconcile missing events and to bootstrap the view via backfill.

📄 From the source: But “reading and processing large volumes of data from online sources” is often infeasible (bottlenecks, heterogeneity). So Riverbed uses:
- **Apache Spark** for reconciliation / backfill,
- daily snapshots in an offline **data warehouse** as the source for the batch job.

📄 From the source: Riverbed generates **Spark SQL** from the client’s GraphQL queries, then reuses the **same business logic** as streaming to write to sinks.

### Concurrency and versioning

📄 From the source: Riverbed avoids race conditions from concurrent streaming updates by **serializing all changes for a given document using Kafka**:
- Incoming source mutations become intermediate events that contain only the sink document ID.
- These go to Kafka.
- A secondary process consumes them, materializes, and writes to the sink.

📄 From the source: Because the intermediate topic is **partitioned by document ID**, all events for the same document are processed in order by a single consumer, removing parallel-write races for that document.

📄 From the source: To handle races between streaming writes and batch writes, Riverbed stores a **version** (based on timestamps) in the sink. Each sink must only accept writes with version \( \ge \) the current version.

📄 From the source: Riverbed treats each mutation as a “hint” that something changed. The materializer always reads from the true sources of record at processing time, so it can generate the latest consistent document state. Processing is **idempotent** [safe to repeat], can happen multiple times and “in any order” (because the output is computed from sources of truth, and versioning prevents regressions).

### Results

📄 From the source: Riverbed’s reported impact at Airbnb:
- Processes **2.4B events/day** and writes **350M documents/day**.
- Powers **50+** materialized views.
- Used in features like payments, search within messages, review rendering, co-hosting, itineraries, and internal products.

📄 From the source: They conclude Riverbed improves latency and reliability for read-heavy workloads by providing a scalable, declarative, correctness-aware framework to maintain precomputed views. They also say “future posts” will cover Riverbed’s design considerations, performance optimizations, and future directions (but those posts are not included in our local cache).

### 📰 Part 2 — Riverbed data hydration — Part 1 (Sep 10, 2024)

📄 From the source: This post deep-dives the **streaming** aspect of Riverbed’s Lambda-like framework: how it consumes **CDC events** from online sources and keeps **secondary read-optimized stores** fresh by constructing and sinking **materialized-view documents**.

📄 From the source: The post focuses on the **Notification Pipeline**, especially the **Join** transformation, and explains new internal data structures designed for **memory efficiency** when joining high-cardinality relationships: `JoinConditionsDag` and `JoinResultsDag`.

📄 From the source: They introduce a simplified pipeline definition (reformatted, content unchanged):

```text
{
  Review {
    id @documentId
    review
    User { id firstName lastName }
  }
}
```

📄 From the source: In that definition:
- The pipeline integrates **Review** + **User** entities.
- The sink document ID is the **review ID** (via `id @documentId`).

📄 From the source: Riverbed generates two types of streaming pipelines from a customer pipeline definition:
- **Source Pipelines** (per source entity/table): consume CDC events and publish Kafka **NotificationEvents** indicating which documents should refresh.
- **Notification Pipeline**: consumes those NotificationEvents and constructs the materialized-view documents to be written to sink stores.

📄 From the source: **Source Pipeline** is the first component in Riverbed’s streaming system (auto-generated, listens to mutations in system-of-record sources). When changes occur it emits NotificationEvents to the Notification Kafka topic. The post notes Source Pipeline is central to concurrency/versioning, and says its details (and its interaction with Notification Pipelines) will be covered in the next series post.

📄 From the source: **Notification Pipeline** is the core component. It processes each NotificationEvent through these operations:
- **Ingestion**: consume from Kafka and deserialize into objects containing only **document ID** and **primary source ID**.
- **Join**: query dependent data sources to fetch all data needed for the view.
- **Stitch**: map join results into a comprehensive Java POJO called `StitchModel` so engineers can implement custom logic on it.
- **Operate**: apply an operator chain (filter/map/flatMap/…) with product-specific business logic to produce final sink document structure.
- **Sink**: drain documents into one or more sinks to refresh the materialized view.

📄 From the source: **JoinConditionsDag** is a DAG storing relationship metadata among data sources:
- node = a unique data source,
- edge = the join condition between two sources,
- root node = metadata for the NotificationEvent (document ID + primary source ID),
- root edge expresses the join condition to query the primary source.

📄 From the source: Example join walk-through (Listing pipeline):
- Given a NotificationEvent containing `primarySourceId`,
- Query `Listing` where `Listing.id = primarySourceId`,
- Use the fetched `Listing` to query `ListingDescription` and `Room` where `listingId = Listing.id`,
- Then query `RoomAmenity` where `roomId = Room.id`.

📄 From the source: **JoinResultsDag** is a DAG-like data structure to store join query results in a way that avoids the duplication explosion of a flat join table for 1:M and M:N relationships.
- `Cell` is the atomic container for one data record.
- Each `Cell` stores successor relationships: successor alias → `CellGroup`.
- `CellGroup` stores the joined records for one data source (each record in its own `Cell`).

📄 From the source: Join execution in Riverbed is roughly:
1. Initialize `JoinResultsDag` with the deserialized NotificationEvent as the root.
2. Guided by `JoinConditionsDag`, traverse in **depth-first search (DFS)** order.
3. For each visited data source: query the datastore using the join condition on the edge.
4. Wrap rows into `Cell`s and connect them into `JoinResultsDag`.
5. Continue until all dependent data sources are visited.

📄 From the source: **Stitching**: `StitchModel` is an intermediate Java POJO derived from the pipeline definition; it contains the joined data and metadata like document ID, version, and mutation source. Stitch maps `JoinResultsDag` into a JSON model with the same structure, then converts JSON to the POJO using **GSON**.

📄 From the source: **Sink**: Riverbed supports multiple sink targets, including **Apache Hive** and **Kafka**, and can ingest the same output into multiple locations. For performance it batches documents into one request and uses the sink’s batched write API.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Riverbed | Airbnb’s framework for building and operating distributed materialized views (precomputed read-optimized documents) using a streaming + batch architecture. |
| Read-heavy workload | A workload dominated by reads (queries) rather than writes, where precomputing results can drastically reduce read latency and load on OLTP sources. |
| High availability (HA) | Designing the system so it continues serving even when components fail, typically with redundancy and fast recovery. |
| SOA (Service-Oriented Architecture) | A style where many services own different pieces of data and logic; cross-service reads often require stitching data from multiple owners. |
| Dependency graph | The web of service → service dependencies that arises when services call each other or read each other’s data; it becomes hard to reason about at scale. |
| Hydration | Fetching related entities and building a richer object/document for the response (often many joins / service calls). |
| Denormalization | Storing data in a form optimized for reads (often duplicated) so queries avoid many joins and lookups at request time. |
| Materialized view | A stored, precomputed representation of a query result that can be refreshed incrementally or recomputed in batch. |
| Distributed materialized view | A materialized view derived from data spread across multiple databases/services, requiring cross-source joins and coordination. |
| System of record (source of truth) | The authoritative database/table/service for a piece of data; derived stores should be recomputed from it for correctness. |
| CDC (Change Data Capture) | A mechanism that emits an event stream of inserts/updates/deletes from a database so downstream systems can react. |
| Kafka | A partitioned, durable log used here to transport CDC events and Riverbed’s intermediate “notification” triggers. |
| Topic | A named stream in Kafka; producers append records, consumers read them. |
| Partition | A shard of a Kafka topic; records in a partition are ordered. Partition key selection controls per-key ordering and parallelism. |
| Consumer | A process that reads records from Kafka. Multiple consumers can share work by splitting partitions among them. |
| Out-of-order events | Events arriving in a different order than the original mutations occurred (or were committed), common in distributed pipelines. |
| Batched consumers | Consumers that process records in chunks (batches) to amortize overhead and increase throughput. |
| Deduplication | Removing duplicates so repeated triggers don’t cause redundant work; often needs an idempotency key and a time/window boundary. |
| Notification trigger | Riverbed’s intermediate event that says “document \(D\) needs refresh”, keyed by sink document ID. |
| Document | The derived, read-optimized output entity written to the sink (e.g., one row / record / JSON doc per document ID). |
| Sink | The target storage system(s) where derived documents are written (could be a database, key-value store, search index, etc.). |
| Eventual consistency | The sink may be temporarily stale, but will converge to the correct state after processing catches up. |
| Lambda architecture | An architecture with a real-time path plus a batch path, combining low latency with robust backfill/recompute. |
| Kappa architecture | An architecture where streaming is the only compute path; simpler, but backfill and consistency can be harder. |
| Backfill | (Re)computing the sink for historical data, typically used for bootstrapping, schema changes, or missed events. |
| Reconciliation | Detecting and repairing divergence between the sink and sources of truth, often by recomputing only affected items. |
| Offline data warehouse | A large analytical store holding snapshots/ETL’d data, used by Riverbed’s batch jobs to avoid hammering OLTP sources. |
| Daily snapshots | Periodic full copies of source tables in the warehouse, enabling recomputation even if streaming missed events. |
| Apache Spark | A distributed batch processing engine used here to run backfills/reconciliations at warehouse scale. |
| Spark SQL | SQL queries executed by Spark; Riverbed generates these from GraphQL definitions for batch computation. |
| GraphQL | A declarative query language used by Riverbed clients to specify what derived data to fetch/compute for both streaming and batch. |
| Joins | Combining rows from different sources based on keys; Riverbed’s materializer performs joins/stitching to build documents. |
| Data stitching | A general term for joining and assembling data from multiple sources into one output representation. |
| User-specified operations | Business logic transformations defined by product engineers (e.g., fee computation, currency conversion). |
| Concurrency | Multiple updates and writers operating at once; without control, can cause races and inconsistent sink state. |
| Race condition | A correctness bug where result depends on timing/order of concurrent operations; common in distributed writes. |
| Serializing by key | Ensuring all events for the same key (document ID) are processed by one ordered worker so updates don’t interleave. |
| Versioning | Attaching a monotonically increasing version (here: timestamp-based) to sink writes to prevent older results overwriting newer ones. |
| Timestamp-based version | A version derived from time; used to decide whether a sink write is “new enough” to apply. |
| Idempotency | The ability to run an operation multiple times without changing the outcome (beyond the first application). |
| Hint-based processing | Treating events as “something changed” and recomputing from sources of truth instead of applying deltas blindly. |
| Throughput | How much work per time (events/sec, documents/sec); Riverbed reports billions of events/day scale. |
| Materialization | The act of computing the derived document from sources (joins + business logic) and writing it to the sink. |
| NotificationEvent | A Kafka event produced by Source Pipelines that identifies which sink document should be refreshed (document ID) and the primary source ID that anchors the join. |
| Source Pipeline | An auto-generated per-source streaming pipeline that listens to CDC for one table and emits `NotificationEvent`s to the Notification Kafka topic. |
| Notification Pipeline | The core pipeline that consumes `NotificationEvent`s and runs ingestion → join → stitch → operate → sink to build derived documents. |
| Ingestion (Notification Pipeline) | The step that consumes notification events and deserializes them into small objects containing only document ID and primary source ID. |
| Primary source ID | The ID of the “root” entity record to start joining from (e.g., `Listing.id`), carried in the notification event. |
| JoinConditionsDag | A directed acyclic graph representing join relationships: nodes are sources, edges are join conditions, and the root is the notification metadata node. |
| JoinResultsDag | A DAG-like structure for storing join query results using `Cell` + `CellGroup` to reduce duplication compared to a flat join table. |
| DAG (Directed Acyclic Graph) | A directed graph with no cycles; used here to represent join relationships (`JoinConditionsDag`) and to store join results (`JoinResultsDag`). |
| DFS (Depth-first search) | A traversal method Riverbed uses to walk join relationships and fetch dependent sources in a structured order. |
| Cell (JoinResultsDag) | An atomic container holding one data record plus a mapping from successor aliases to successor `CellGroup`s. |
| CellGroup (JoinResultsDag) | A container holding multiple `Cell`s for one successor alias (one data source), representing a joined 1:M or M:N relationship. |
| StitchModel | A generated intermediate Java POJO containing joined data plus metadata (document ID, version, mutation source) used for custom operator logic. |
| Java POJO | “Plain Old Java Object”, a simple typed class used as the intermediate model for transformations. |
| GSON | A Java library used here to convert the JSON representation of join results into the typed `StitchModel` POJO. |
| Apache Hive | A data warehouse system; Riverbed supports sinking documents into Hive as one possible sink. |
| Operator chain | A sequence of transformations (filter/map/flatMap/…) applied to `StitchModel` to produce the final sink document. |
| Review (entity/table) | An example primary entity in the post’s sample pipeline definition; used to build a read-optimized document keyed by `Review.id`. |
| User (entity/table) | An example dependent entity joined into the `Review` document, providing fields like `firstName` and `lastName`. |
| Listing (entity/table) | An example primary entity used to illustrate join traversal from a primary source ID through dependent sources. |
| Room (entity/table) | A dependent entity joined from `Listing`, used in the example to illustrate 1:M relationships. |
| RoomAmenity (entity/table) | A further dependent entity joined from `Room`, used to illustrate join-result explosion in flat tables vs `JoinResultsDag`. |
| ListingDescription (entity/table) | Another dependent entity joined from `Listing` in the example relationship DAG. |

## TL;DR (5 bullets max)

- **Riverbed** is Airbnb’s framework for building **distributed materialized views**: precomputed, read-optimized documents derived from many source databases/services.
- It uses a **Lambda-like design**: a **streaming system** refreshes documents from **CDC** in near-real time, and a **batch system** (Spark + warehouse snapshots) backfills/reconciles when events are missed.
- Riverbed enforces per-document correctness by **serializing updates by document ID using Kafka partitions**, and uses **timestamp-based sink versioning** to prevent batch/stream races.
- Events are treated as **hints**: materializers read from the **sources of truth** and compute the latest consistent document state, enabling **idempotent** reprocessing.
- Reported scale: **2.4B events/day**, **350M documents/day**, **50+** views powering major Airbnb features.

## 1. Prerequisites — concepts you need first

### Materialized views (and why they matter for read latency)

**What it is:** A materialized view is a stored copy of a query’s result (often denormalized) so reads don’t pay the join/compute cost each time.

**Why it matters here:** Riverbed’s whole goal is “precompute the hard read query once, serve it many times” for read-heavy paths like payments.

**How it works (tiny example):** Suppose a UI needs `payout_total(host_id, week)` which depends on:
- `reservations(host_id, amount_usd, week)`
- `fees(host_id, fee_usd, week)`

Instead of calculating on every request, you store a row per `(host_id, week)`:
`payout_total = sum(amount_usd) - sum(fee_usd)`
Refreshing can be incremental (per change) or batch (recompute the week).

### CDC (Change Data Capture) as a stream of “row changed” facts

**What it is:** CDC turns committed changes in a database table into an ordered stream of events like “row X updated from … to …”.

**Why it matters here:** Riverbed uses CDC events as the trigger for “this derived document might be stale”.

**How it works (tiny example):** If a reservation row changes:
`reservation_id=R7 amount_usd: 120 → 150`
CDC emits something like:
`{table:"reservations", pk:"R7", op:"UPDATE", ts:...}`
Riverbed doesn’t necessarily apply the delta directly; it treats it as a hint to refresh the relevant document(s).

### Kafka partitions as “per-key serialization”

**What it is:** Kafka topics are split into partitions. Records within one partition are ordered. If you choose the partition key as `document_id`, all updates for that document go through one ordered lane.

**Why it matters here:** Riverbed’s concurrency story depends on processing all updates for one document serially to avoid races.

**How it works (tiny example):** If `document_id="payout:host123:week48"` is the key, then:
- event A and event B for that document land in the same Kafka partition
- one consumer reads them in order
- you can safely “replace the document with the latest version” without interleaving writes.

### Idempotency vs deduplication (they’re related but not identical)

**What it is:** Idempotency means “re-run does not change the final result”. Deduplication means “avoid doing the same work twice”.

**Why it matters here:** Riverbed deduplicates notification triggers within a batch, and also wants the materialization itself to be safe to rerun (e.g., after retries).

**How it works (tiny example):**
- Dedup: if you see 10 CDC events that all affect the same document, you can emit 1 “refresh document D” trigger for this batch.
- Idempotent refresh: running “refresh document D” twice should write the same final document (or a newer version), not double-count values.

### Lambda vs Kappa (and why Riverbed is Lambda-like)

**What it is:** Lambda = streaming + batch; Kappa = streaming only. Lambda is more complex but makes backfills/reconciliation explicit and robust.

**Why it matters here:** Riverbed explicitly has a batch system to handle missed events and bootstrapping, acknowledging CDC/pipeline isn’t perfect.

**How it works (tiny example):** If the sink missed a day of events:
- Kappa-only: you might have to replay the whole stream (if you even retained it) and deal with out-of-order effects.
- Lambda-like: you recompute from snapshots in the warehouse for the affected range and write with a newer version.

### GraphQL as a declarative contract for “what data to stitch”

**What it is:** GraphQL lets clients declare the shape of data they want; Riverbed uses it as the specification for both streaming materialization and batch SQL generation.

**Why it matters here:** Riverbed wants product engineers to focus on “what the derived document should contain” rather than how to build/operate the pipeline.

**How it works (tiny example):** A hypothetical GraphQL selection:
`PayoutDocument(id) { host { id } week totals { gross fees net } }`
can map to joins across reservation + fee + host metadata sources in both streaming and batch contexts.

## 2. The problem

📄 From the source: Airbnb’s SOA increased data spread across many databases/services. Read paths often require multi-source hydration and complex transformations, which become hard to optimize and expensive at scale.

📄 From the source: In payments, computing values like fees, transaction dates, currencies, and earnings requires pulling data from multiple sources. After migration, that data was scattered, making read-heavy queries hard to serve “in a simple and performant manner.”

🧠 Engineering knowledge: These “fan-out reads” often fail in production because:
- **Latency compounds**: 10 services × 20 ms each can easily become 200+ ms even without tail latency.
- **Load amplifies**: one user request can trigger many downstream reads.
- **Caching is hard**: correctness depends on many changing inputs, and cache invalidation becomes complex.

So Airbnb needed a way to:
- serve read-heavy endpoints from **one fast read-optimized store**,
- keep that store up to date from many sources,
- survive missed events and out-of-order delivery,
- and keep product iteration fast (no bespoke pipeline per view).

## 3. The solution at a glance

```mermaid
flowchart LR
  %% Riverbed at a glance (recreated from the blog text).
  %% Note: sink types/engines are not specified in the source.

  subgraph Online["Online (streaming) path"]
    A["System-of-record DBs\n(many services)"] -->|"CDC events"| B["Kafka-based CDC stream"]
    B --> C["Trigger builder\n(notification triggers)"]
    C -->|"dedup within batch"| D["Kafka topic\n(notification triggers)\n(keyed by document_id)"]
    D --> E["Materializer\n(GraphQL joins + logic)"]
    E --> F["Sink(s)\n(materialized view docs)\n(versioned writes)"]
  end

  subgraph Offline["Offline (batch) path"]
    W["Offline warehouse\n(daily snapshots)"] --> S["Spark job\n(GraphQL → Spark SQL)"]
    S --> E
  end
```

📄 From the source: Riverbed is “Lambda-like”: it continuously refreshes derived documents from CDC events (online) and also runs Spark-based backfills/reconciliation from warehouse snapshots (offline). Both paths share the same GraphQL-defined business logic, and sinks enforce version-based concurrency control.

## 4. How it works — step by step

We’ll trace one concrete (💭 hypothetical) running example end-to-end:

💭 Assumption / hypothetical: We want a read-optimized document for payments:
- **Document ID:** `payout:host123:week2026-11-23`
- **Used by:** a “Host earnings” page that’s read-heavy.
- **Inputs (sources of truth):**
  - `reservations` (amounts, dates)
  - `fees` (service fees, taxes)
  - `fx_rates` (currency conversion)
  - `hosts` (country, payout settings)

### Online/streaming refresh path (CDC → triggers → materialize → sink)

1. A reservation update commits in the `reservations` database: `reservation_id=R7 amount_usd 120→150`.
2. CDC emits an event into a Kafka-based CDC stream.
3. Riverbed’s first-stage consumer converts the CDC event into a **notification trigger**:  
   `{"document_id":"payout:host123:week2026-11-23","reason":"reservations changed","ts":...}`
4. Within its processing batch, Riverbed deduplicates triggers so the same `document_id` appears at most once in the emitted trigger batch.
5. The trigger is written to a Kafka topic **partitioned by `document_id`**.
6. The materializer consumes triggers. For each trigger:
   - executes the GraphQL-defined joins/stitching,
   - reads current values from sources of truth,
   - computes the updated payout document.
7. Riverbed writes the document to the sink, replacing the old version. The sink enforces **timestamp-based versioning** so older writes can’t overwrite newer ones.
8. The sink is now more up-to-date, and consumers of the sink see fresher data (eventually consistent).

### Offline/batch reconciliation path (snapshots → Spark → sink)

9. If some CDC events were lost (CDC bug / pipeline loss), the batch system runs reconciliation/backfill.
10. Riverbed generates Spark SQL from the same GraphQL definition and runs it over daily warehouse snapshots.
11. Spark computes the correct documents and writes them to the same sink, but only if the batch version is \( \ge \) the sink’s current version.

```mermaid
sequenceDiagram
  participant DB as Source DBs
  participant CDC as CDC stream
  participant T as Trigger builder
  participant K as Kafka topic
  participant M as Materializer
  participant S as Sink
  participant WH as Warehouse snapshots
  participant SP as Spark batch

  DB->>CDC: Row change committed
  CDC->>T: CDC event
  T->>K: Notification trigger (key=document_id)
  K->>M: Trigger for document_id
  M->>DB: Read sources of truth, join and compute
  M->>S: Write document with version

  WH->>SP: Snapshot data
  SP->>M: Reuse same logic, compute docs
  SP->>S: Write if version is newer
```

## 5. Deep dive — internals

### Streaming system: CDC → notification triggers

In simple terms: **convert “many row changes” into “refresh these document IDs”**, at high throughput.

📄 From the source: Riverbed consumes CDC events and converts them into “notification” triggers associated with sink document IDs. This happens highly-parallel with out-of-order, batched consumers, and triggers are deduplicated within each batch before writing to Kafka.

🧠 Engineering knowledge: This stage typically needs two mappings:
1. CDC event → affected document IDs (often 1-to-many).
2. affected document ID → trigger record.

💭 Assumption / hypothetical (mapping example):
| CDC event | Affected document IDs |
|---|---|
| `reservations:R7 updated` | `payout:host123:week2026-11-23` |
| `fees:F9 inserted` | `payout:host123:week2026-11-23` |
| `fx_rates:USD→EUR updated` | potentially many payout docs (danger: fan-out) |

Key implementation pressure points (why dedup matters):
- If one reservation update produces multiple CDC records (update + downstream updates), you still only need one refresh trigger per document per short window.
- Dedup reduces Kafka write volume and downstream materialization load.

### Notification Pipeline (streaming) — step-by-step operations

In simple terms: **a small Kafka notification (“refresh document D”) is expanded into a fully-joined document, transformed by business logic, then written to one or more sinks**.

📄 From the source: Notification Pipeline runs five operations for each NotificationEvent: Ingestion → Join → Stitch → Operate → Sink.

💭 Assumption / hypothetical (minimal payload after ingestion):
| Field | Example | Meaning |
|---|---|---|
| `documentId` | `review:987` | the sink document key to refresh |
| `primarySourceId` | `987` | anchor ID to begin joining from |

```mermaid
flowchart LR
  K["Kafka topic\n(NotificationEvents)"] --> I["Ingestion\n(deserialize documentId + primarySourceId)"]
  I --> J["Join\n(fetch dependent sources)"]
  J --> ST["Stitch\n(build StitchModel POJO)"]
  ST --> OP["Operate\n(filter/map/flatMap chain)"]
  OP --> SI["Sink\n(batched writes)\n(Hive, Kafka, ...)"]
```

### JoinConditionsDag — relationship metadata DAG

In simple terms: **a DAG that encodes “what to fetch next” and “how to join it”**, starting from the notification event.

📄 From the source: `JoinConditionsDag` stores relationship metadata: nodes are data sources and edges are join conditions. The root node is metadata for the notification event (document ID + primary source ID); the edge from the root describes how to query the primary source.

📄 From the source: Example walk-through: start from a Listing `primarySourceId`, fetch Listing, then ListingDescription + Room, then RoomAmenity.

```mermaid
flowchart TD
  N["NotificationEvent\n(documentId, primarySourceId)"] -->|"Listing.id = primarySourceId"| L["Listing"]
  L -->|"ListingDescription.listingId = Listing.id"| LD["ListingDescription"]
  L -->|"Room.listingId = Listing.id"| R["Room"]
  R -->|"RoomAmenity.roomId = Room.id"| RA["RoomAmenity"]
```

### JoinResultsDag — join results DAG (Cell + CellGroup)

In simple terms: **store join outputs as linked groups of records so shared ancestors aren’t duplicated like they would be in a flat join table**.

📄 From the source: `JoinResultsDag` has two components: `Cell` (one record) and `CellGroup` (records for one data source alias). Each `Cell` maintains successor relationships by mapping successor aliases to `CellGroup`s.

💭 Assumption / hypothetical (memory intuition): one Listing has 3 Rooms, each Room has 4 Amenities.
- Flat join table would contain \(3 \times 4 = 12\) rows, repeating Listing fields 12× and each Room’s fields 4×.
- `JoinResultsDag` stores Listing once, each Room once, each Amenity once, and uses pointers/edges for relationships.

| Component | Stores | Key idea |
|---|---|---|
| `Cell` | one record + successor-alias → `CellGroup` map | successor groups “hang off” each record |
| `CellGroup` | many `Cell`s for one alias (e.g., all `Room` rows) | 1:M / M:N relationships without duplicating ancestors |

### Join execution — DFS over JoinConditionsDag

In simple terms: **walk the relationship DAG depth-first, query each source using edge join conditions, and attach results as cells in the results DAG**.

📄 From the source: Join execution initializes `JoinResultsDag` with the deserialized notification event as root, then performs a depth-first traversal guided by `JoinConditionsDag`, querying each datastore, wrapping rows inside `Cell`s, and continuing until all dependencies are visited.

💭 Assumption / hypothetical (algorithm sketch):
```text
join(notificationEvent):
  resultsDag.root = Cell(notificationEvent)
  dfs(conditionsDag.root, resultsDag.root)

dfs(conditionNode, resultCell):
  for each edge (conditionNode -> childSource) with joinCondition:
    rows = query(childSource, joinCondition(resultCell))
    group = CellGroup(alias=childSource.alias)
    resultCell.successors[childSource.alias] = group
    for row in rows:
      childCell = Cell(row)
      group.add(childCell)
      dfs(childSource, childCell)
```

### Stitch — mapping JoinResultsDag into StitchModel (POJO)

In simple terms: **convert the join results graph into a typed Java model so business operators are easy to write and safe to evolve**.

📄 From the source: Stitch produces a `StitchModel` (Java POJO) derived from the pipeline definition. It includes joined data plus metadata (document ID, version, mutation source). Stitch maps `JoinResultsDag` into a JSON model and then converts JSON to the POJO using GSON.

```mermaid
flowchart LR
  JR["JoinResultsDag\n(cells + groups)"] -->|"map to JSON\n(same structure)"| JSON["JSON model"]
  JSON -->|"GSON"| POJO["StitchModel\n(Java POJO)"]
  POJO -->|"operators"| DOC["Final sink document"]
```

### Sink — writing documents to one or more sinks

In simple terms: **batch many final documents per request and send them via each sink’s write API, optionally to multiple sink types**.

📄 From the source: Riverbed supports multiple sinks including Apache Hive and Kafka. For performance it batches a collection of documents into an API request and uses each sink’s batched write API.

💭 Assumption / hypothetical (batching effect):
| Pattern | Requests for 10,000 docs | Why it matters |
|---|---:|---|
| 1 doc/request | 10,000 | overhead dominates (network, auth, serialization) |
| 500 docs/request | 20 | amortizes overhead, higher throughput |

### Streaming system: notification triggers → materialized document

In simple terms: **for each “refresh document D” trigger, rebuild D from sources of truth and write it to the sink**.

📄 From the source: A second process consumes notification triggers and, using joins/data stitching/user operations, transforms each notification into a document and drains it to the sink. When sources change, it replaces the affected sink document, providing eventual consistency.

🧠 Engineering knowledge: This “recompute document” approach (rather than “apply partial delta”) is a powerful correctness strategy:
- If events are duplicated, you recompute to the same state (idempotent).
- If events are out of order, you still recompute from current sources.

💭 Assumption / hypothetical (document shape):
```json
{
  "document_id": "payout:host123:week2026-11-23",
  "gross_usd": 1500,
  "fees_usd": 120,
  "net_usd": 1380,
  "reservation_ids": ["R7","R8","R9"],
  "version_ts": "2026-11-29T10:15:20Z"
}
```

### Concurrency: serialize per-document writes with Kafka partitioning

In simple terms: **make “one document” single-threaded by routing all its triggers to the same ordered Kafka partition**.

📄 From the source: Riverbed “serializes all changes for a given document using Kafka”. It writes intermediate events containing only the sink document ID to an intermediate Kafka topic partitioned by document ID, so all events for the same ID are processed serially by the same consumer.

🧠 Engineering knowledge: This is a common pattern to avoid distributed locking:
- Partition key = `document_id`.
- One consumer owns that partition’s offsets at a time.
- So for a given `document_id`, the materializer’s state transitions are linearizable *within Riverbed’s processing* (not globally across all systems, but ordered in this pipeline).

Potential pitfall:
- **Hot keys**: if a single document ID is updated extremely frequently (or maps from many CDC events), it can become a bottleneck partition.

💭 Assumption / hypothetical (partitioning example):
| document_id | Kafka partition (by key hash) | Active consumer |
|---|---|---|
| `payout:host123:week2026-11-23` | P7 | C3 |
| `payout:host555:week2026-11-23` | P2 | C1 |
| `payout:host123:week2026-11-30` | P7 | C3 |

The key point is that all triggers for the same `document_id` land on the **same partition**, so they’re processed serially by one consumer.

### Concurrency: prevent batch-vs-stream write races with versioning

In simple terms: **store a version in the sink and reject older writes**, so offline jobs can’t roll back streaming freshness (and vice versa).

📄 From the source: Riverbed stores a timestamp-based version in the sink. Each sink type must allow writes only if the incoming version is \( \ge \) the current version.

🧠 Engineering knowledge: This is effectively optimistic concurrency control at the sink:
- streaming write produces version \(v_s\),
- batch write produces version \(v_b\),
- sink applies only the max version.

💭 Assumption / hypothetical (race):
| Time | Event |
|---|---|
| 10:00 | Streaming computes doc with version 10:00 and writes it |
| 10:05 | Batch job recomputes doc from a snapshot timestamped 09:00 |
| 10:05 | Without versioning, batch could overwrite correct streaming state |
| 10:05 | With versioning, batch write \(v_b=09:00\) is rejected by sink |

### “Events are hints”: correctness via recompute-from-truth

In simple terms: **don’t trust the event to contain the full truth, use it only to decide *what to recompute***.

📄 From the source: Riverbed treats each mutation as a hint that something changed; the processor uses data from the source of truth, produces the latest consistent state as of processing time, and is idempotent and order-insensitive.

🧠 Engineering knowledge: This design trades extra reads/joins during materialization for simpler correctness:
- You avoid drift caused by missing one delta.
- Retries are safe.
- Dedup is an optimization, not a correctness requirement.

The tradeoff:
- Materialization can be expensive (joins, stitching, business logic).
- You need to engineer read load on sources (caching, read replicas, bounded recomputation).

💭 Assumption / hypothetical (why duplicates/out-of-order are survivable with recompute + versioning):
| Arrival order | Trigger(s) seen | What Riverbed does | Sink outcome |
|---|---|---|---|
| 1 | Refresh `D` due to `reservation R7 updated` | Recompute `D` from sources of truth, write version 10:05 | `D@10:05` |
| 2 | Refresh `D` due to `fee F9 inserted` (late) | Recompute `D` again (now includes fee), write version 10:06 | `D@10:06` |
| 3 | Duplicate of step 1 (retry) | Recompute `D` again, write version 10:07 | `D@10:07` (same logical state) |

Even if the triggers are duplicated or reordered, the system converges because each write is a full recompute and the sink rejects older versions.

### Batch system: backfill and reconciliation with Spark + warehouse snapshots

In simple terms: **use batch compute over snapshots to repair or bootstrap the sink without hammering OLTP sources**.

📄 From the source: Event loss can happen; batch reconciliation identifies changed data and supports backfill/bootstrapping. Direct backfills from online sources can be infeasible; Riverbed uses Spark and daily warehouse snapshots. It generates Spark SQL from GraphQL and reuses the same business logic to write to sinks.

🧠 Engineering knowledge: Using snapshots has two key benefits:
- You can compute consistent results over a time slice (snapshot is a stable point-in-time view).
- You avoid production blast radius (no large scans against OLTP).

💭 Assumption / hypothetical (Spark SQL generation idea):
- GraphQL says: “PayoutDocument needs reservations, fees, fx rates, host config”.
- Riverbed generates Spark SQL joins across snapshot tables:
  - `reservations_snapshot` JOIN `fees_snapshot` JOIN `fx_rates_snapshot` JOIN `hosts_snapshot`
- Spark produces one row per `document_id`, then writes to the sink with a batch version timestamp.

```mermaid
flowchart LR
  WH["Warehouse snapshots\n(daily)"] -->|"GraphQL → Spark SQL"| SP["Spark job"]
  SP -->|"rows keyed by document_id"| OUT["Computed docs\n(net,gross,fees,...)"]
  OUT -->|"versioned write"| SINK["Sink(s)"]
```

### Eventual consistency: what users experience

In simple terms: **reads from the sink are fast, but can be slightly stale until the pipeline catches up**.

📄 From the source: When a system-of-record table changes, Riverbed eventually replaces the affected document in the sink with a more up-to-date version.

🧠 Engineering knowledge: The user-visible staleness window depends on:
- CDC lag (how quickly DB changes appear in Kafka),
- trigger lag + dedup batching window,
- materializer compute time (joins),
- sink write latency.

💭 Assumption / hypothetical (staleness budget example for one update):
| Stage | Typical contributor | Example latency |
|---|---|---|
| DB commit → CDC event visible | CDC pipeline lag | 2 s |
| CDC visible → trigger emitted | batch window + processing | 3 s |
| trigger → materialized doc | joins + business logic | 8 s |
| write → sink visible | sink replication/indexing | 2 s |
| **Total “staleness window”** | sum of above | **15 s** |

This is why the sink is “eventually” consistent: there is a non-zero (and variable) time window before the latest source change is reflected in the derived document.

## 6. Scaling & performance math

📄 From the source: Riverbed processes **2.4B events/day** and writes **350M documents/day**.

Convert to per-second rates:
- Events/sec (average) \(= 2.4\times10^9 / 86{,}400 \approx 27{,}778\) events/sec
- Documents/sec (average) \(= 3.5\times10^8 / 86{,}400 \approx 4{,}051\) docs/sec

💭 Assumption / hypothetical: Peak can be 5× average (traffic + bursty CDC), so plan for:
- ~140k events/sec peak ingestion
- ~20k docs/sec peak materialization writes

### Where the real bottleneck usually is

🧠 Engineering knowledge: At this scale, the bottleneck is rarely “can Kafka append records”; it’s usually one of:
- **Materializer compute** (joins + stitching + business logic per trigger).
- **Source-of-truth read load** (materializer reads can stampede hot tables).
- **Hot keys / skew** (a few document IDs get most triggers).
- **Sink write throughput** (especially if sink has secondary indexes or replication overhead).

### Back-of-envelope partition sizing (why partition-by-document helps and hurts)

💭 Assumption / hypothetical:
- Materializer can compute+write ~50 docs/sec per core-equivalent worker (heavy joins).
- Need ~20k docs/sec at peak ⇒ ~400 workers’ worth of compute.

Because Riverbed serializes by `document_id`, parallelism is bounded by:
- number of Kafka partitions,
- distribution of document IDs (skew).

Rules of thumb (🧠):
- Partitions \( \ge \) 2–4× max consumers you want to run.
- Monitor per-partition lag; hot partitions indicate key skew.

### What changes at 10× and 100× scale

At **10×** (💭 24B events/day, 3.5B docs/day):
- You likely need to move from “recompute whole document” to more incremental recompute for some views, or add caching layers between materializer and sources.
- Stronger skew mitigation becomes mandatory (e.g., splitting a logical doc into sub-docs, or changing key design).

At **100×**:
- The cost of recompute-from-truth per trigger may become prohibitive for the hottest views.
- You’ll likely need multi-stage pipelines, specialized sinks, and explicit stateful stream processing with carefully managed correctness tradeoffs (exactly-once-ish semantics, state stores, etc.).

## 7. Design decisions & alternatives

📄 From the source: Riverbed aims to simplify construction/management of distributed materialized views, balancing performance, reliability, and consistency with a Lambda-like design.

### Alternative approaches (high-level)

| Approach | Pros | Cons | When it wins |
|---|---|---|---|
| “DIY per-view pipelines” (bespoke CDC + stream job + sink) | Can be highly optimized for one view | High dev/ops cost; inconsistent correctness; hard to evolve | Few views, high specialization |
| Kappa-style (streaming only) | Simpler architecture surface | Backfill and out-of-order correctness are hard; requires long retention/replay strategy | When you can replay safely and your stream semantics are strong |
| Riverbed (Lambda-like framework) | Shared platform, declarative queries, batch reconciliation, unified correctness patterns | Platform complexity; needs strong tooling/observability | Many views across org, need consistent correctness/ops |
| Database-native materialized views | Great for single-DB cases; fewer moving parts | Doesn’t cover multi-DB SOA joins; limited custom logic | When all inputs are in one DB engine |

🧠 Engineering knowledge: Riverbed’s “events are hints + recompute from truth” design is a conscious choice:
- It reduces reliance on perfect stream ordering/exactly-once.
- It increases compute/read cost, so it benefits from careful batching and deduplication.

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| CDC misses events (bug/outage) | Batch reconciliation detects divergence; downstream correctness monitors | Sink documents stale/incorrect until repaired | Run Spark reconciliation/backfill from snapshots; rewrite affected docs | CDC health monitoring; audits comparing sinks to sources; strong alerting |
| Kafka consumer lag spikes | Kafka lag metrics; sink staleness SLOs | Increased staleness window | Scale consumers; reduce batch window; add partitions (carefully) | Capacity planning; autoscaling; backpressure control |
| Duplicate triggers/events | Metrics show high dedup ratio; repeated recomputes | Extra compute cost | Rely on idempotent recompute; dedup within batch | Stable idempotency keys; bounded dedup windows |
| Out-of-order processing | Version conflicts; correctness drift checks | Potential temporary regressions without versioning | Sink versioning rejects older writes; recompute from truth | Use timestamp-based versioning; partition by document ID |
| Hot key / skewed document IDs | Per-partition lag; uneven CPU usage | One partition becomes bottleneck; backlog grows | Split document IDs (shard key); redesign doc granularity | Key design review; proactive skew tests |
| Source-of-truth read overload | DB QPS/latency; errors/timeouts | Materializer slows; production DB impacted | Throttle materializer; use read replicas/caches; batch more | Rate limits; caching; query optimization |
| Sink write contention/version conflicts | Sink rejects writes; error logs | Some updates dropped or delayed | Retry with recompute; ensure version monotonicity | Clear version model; idempotent writes |
| Batch job uses stale snapshots | Snapshot timestamp mismatch | Batch writes may be rejected; slower repair | Re-run with newer snapshot | Snapshot freshness SLOs; job scheduling and validation |
| Schema changes in sources | Materializer failures; Spark SQL errors | Pipeline break, docs not updated | Deploy coordinated schema changes; backfill | Schema evolution tooling; contract tests |

Operational essentials (🧠):
- Track **end-to-end freshness**: DB commit time → sink visible time.
- Track **correctness**: sampled comparisons between sink docs and recomputed truth.
- Track **cost**: recompute CPU + source read load + sink writes.

## 9. Critical evaluation

**Strengths (📄 + 🧠):**
- A platform approach reduces per-team reinvention for materialized views.
- Lambda-like design explicitly acknowledges reality: CDC/pipelines can lose events.
- Serializing per document ID is a clean concurrency solution without distributed locks.

**Weaknesses / risks (🧠):**
- “Recompute from truth” can be expensive for hot documents; might need incremental strategies later.
- Versioning by timestamps requires careful definition: which timestamp (event time, processing time, snapshot time) and how to ensure monotonicity.
- A platform must handle diverse sink types; weakest sink semantics can constrain global guarantees.

**Possible improvements (💭):**
- Add adaptive strategies: full recompute for low-QPS docs, incremental for hot docs.
- Introduce “change impact analysis” to avoid recomputing documents when a change cannot affect them (e.g., certain field updates).
- Invest heavily in observability: per-view freshness, recompute cost, skew diagnostics, correctness audits.

## 10. Interview angle (Staff / Principal)

### How to present Riverbed in an interview

Frame it as: “We needed to make read-heavy endpoints fast in an SOA world where data is scattered. We built a platform for distributed materialized views with a streaming refresh path and a batch reconciliation path, and we solved concurrency by serializing per-document updates and using versioned sink writes.”

### Follow-up questions (with answers)

1) **How do you choose the partition key?**  
Answer: Key by **document ID** so all updates for one output doc are serialized. Then measure skew; if hot keys appear, redesign the document granularity or introduce sharding within a logical doc.

2) **Why treat events as hints instead of applying deltas?**  
Answer: It improves correctness under duplicates and out-of-order delivery. If a CDC event is repeated or arrives late, recompute-from-truth converges to the correct state. The tradeoff is more compute/read load.

3) **How do you prevent batch from overwriting newer streaming data?**  
Answer: Use sink-side **version checks** (timestamp-based in the source). Only apply writes with version \( \ge \) current version.

4) **What’s your staleness SLO and how do you measure it?**  
Answer: Define a freshness metric like “\(p99\) time from source commit to sink update.” Measure it end-to-end with commit timestamps carried through triggers/documents and compare to SLO.

5) **How do you detect correctness regressions?**  
Answer: Sample docs and recompute from truth, then diff; maintain invariants (e.g., net = gross - fees) and alert on violations; run batch reconciliation regularly.

6) **When would you *not* use this pattern?**  
Answer: If the view can be handled by a single database-native materialized view, or if the workload is write-heavy/low-read where precompute doesn’t pay off, or where strict read-after-write consistency is required.

### Common mistakes

- Assuming Kafka guarantees global ordering; it only orders within a partition.
- Ignoring hot-key skew when keying by document ID.
- Treating deduplication as correctness-critical instead of relying on idempotency/versioning.
- Running backfills against OLTP sources without considering production blast radius.

## 11. Key insights & reusable patterns

- **Platformize repeated patterns**: distributed materialized views show up everywhere in SOA.
- **Serialize by key instead of locking**: Kafka partitioning can replace distributed locks for per-entity ordering.
- **Use batch as a correctness backstop**: pipelines lose events; design for repair from snapshots.
- **Events as hints** is a strong strategy when you can recompute from sources of truth.

## 12. Common misconceptions

- “Streaming-only (Kappa) is always simpler.”  
It’s simpler in components, but can be harder in practice if you need robust backfills, out-of-order handling, and long retention.

- “Deduplication guarantees correctness.”  
Dedup reduces work. Correctness should come from recompute-from-truth plus idempotency and version checks.

- “Partitioning by document ID solves all concurrency.”  
It solves per-document interleaving in the stream processor, but you still need sink write semantics and batch-vs-stream coordination.

## 13. Revision cheat sheet

- Riverbed goal: **fast reads** via **distributed materialized views** (documents in sinks).
- Online path: **CDC → notification triggers (key=document_id) → materializer (GraphQL joins/logic) → sink**.
- Offline path: **warehouse snapshots → Spark (GraphQL → SQL) → same logic → sink**.
- Concurrency: **serialize per document ID via Kafka partitions**.
- Batch vs stream race: **sink version checks (timestamp-based)**.
- Correctness stance: **events are hints; recompute from sources of truth; idempotent**.
- Scale reported: **2.4B events/day**, **350M docs/day**, **50+ views**.

## 14. Self-test questions

1) Why does SOA make read-heavy queries harder to serve efficiently?
<details><summary>Answer</summary>
Because the data needed for one user-facing response is scattered across many services/databases. Reads become fan-out calls/joins with compounded latency, higher load amplification, and harder caching/correctness.
</details>

2) What is the purpose of Riverbed’s “notification trigger” stage?
<details><summary>Answer</summary>
To map low-level CDC events into “refresh document D” tasks keyed by sink document ID, enabling batching, deduplication, and per-document serialization downstream.
</details>

3) How does partitioning by `document_id` avoid race conditions?
<details><summary>Answer</summary>
All triggers for the same `document_id` go to the same Kafka partition, which is consumed in order by a single consumer. That prevents concurrent materializations/writes interleaving for that document within the streaming pipeline.
</details>

4) Why does Riverbed still need a batch system if streaming exists?
<details><summary>Answer</summary>
Because events can be lost (CDC bugs, pipeline issues). Batch reconciliation/backfill from warehouse snapshots provides a repair and bootstrapping mechanism without scanning OLTP sources.
</details>

5) What problem does sink versioning solve?
<details><summary>Answer</summary>
It prevents older results (e.g., from a batch job over an older snapshot) from overwriting newer sink documents computed by streaming, and generally enforces monotonic progression of document state.
</details>

6) What are the most likely bottlenecks at Riverbed’s scale?
<details><summary>Answer</summary>
Materializer compute (joins/logic), source-of-truth read load, hot keys/skew limiting partition parallelism, and sink write throughput.
</details>

7) What’s the tradeoff of “events are hints + recompute from truth”?
<details><summary>Answer</summary>
It improves correctness under duplicates and out-of-order events and makes retries safe, but increases compute and read load because you may recompute documents frequently and must read sources of truth.
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| **(Part 2)** Title + subtitle | Riverbed data hydration Part 1, deep dive into streaming data hydration | 📰 Part 2 (plain English) |
| **(Part 2)** Authors + date | Xiangmin Liang (and co-authors), Sep 10, 2024 | 📰 Part 2 (plain English) |
| **(Part 2)** Overview | Recap Riverbed and focus on streaming + join transformation with DAG structures | 📰 Part 2; §5 Notification Pipeline; §5 join DAG subsections |
| **(Part 2)** Pipeline definition snippet | Example pipeline integrating Review + User, review id as @documentId | 📰 Part 2 (code); §5 Stitch subsection |
| **(Part 2)** Generated pipelines | Source Pipelines emit NotificationEvents; Notification Pipeline builds documents | 📰 Part 2; Keywords; §5 Notification Pipeline |
| **(Part 2)** Picture 1 | High-level system diagram (Source Pipeline as first component) | §5 Notification Pipeline diagram; 📰 Part 2 Source Pipeline |
| **(Part 2)** Source Pipeline section | Auto-generated, listens to changes, emits NotificationEvents to Notification topic; key to concurrency/versioning | 📰 Part 2 Source Pipeline; Keywords |
| **(Part 2)** “next post” note | Future post will explore Source Pipeline details and interaction with Notification Pipeline | Access notes; 📰 Part 2 Source Pipeline |
| **(Part 2)** Picture 2 | Notification Pipeline components diagram | §5 Notification Pipeline diagram |
| **(Part 2)** Notification operations list | Ingestion, Join, Stitch, Operate, Sink | 📰 Part 2; §5 Notification Pipeline |
| **(Part 2)** “Two types” of streaming pipelines | Source Pipelines + Notification Pipeline | 📰 Part 2; §5 Notification Pipeline |
| **(Part 2)** “Five operations” sequence | Ingestion → Join → Stitch → Operate → Sink | 📰 Part 2; §5 Notification Pipeline |
| **(Part 2)** Data source Join heading | Join starts from primary source id and fetches dependent sources by relationships | 📰 Part 2 Join; §5 JoinConditionsDag; §5 join execution |
| **(Part 2)** JoinConditionsDag heading | DAG encodes relationship metadata; root is notification metadata node | 📰 Part 2; §5 JoinConditionsDag |
| **(Part 2)** Picture 3 | Sample JoinConditionsDag | §5 JoinConditionsDag Mermaid diagram |
| **(Part 2)** Listing join example | Listing → ListingDescription/Room → RoomAmenity | 📰 Part 2; §5 JoinConditionsDag Mermaid diagram |
| **(Part 2)** JoinResultsDag heading | DAG-like results structure avoids memory blowups of flat joins | 📰 Part 2; §5 JoinResultsDag |
| **(Part 2)** Picture 4 | JoinResultsDag structure | §5 JoinResultsDag (table + explanation) |
| **(Part 2)** “Two major components” | JoinResultsDag consists of Cell + CellGroup | 📰 Part 2; §5 JoinResultsDag |
| **(Part 2)** Cell + CellGroup | Cell holds record and successor alias→CellGroup map; CellGroup stores records for one source | 📰 Part 2; §5 JoinResultsDag |
| **(Part 2)** Flat join duplication | Flat join tables duplicate data for high-cardinality 1:M / M:N relationships | §5 JoinResultsDag (worked example) |
| **(Part 2)** Picture 5 | JoinResultsDag example | §5 JoinResultsDag (worked example, conceptual) |
| **(Part 2)** Join algorithm summary | Init results DAG at event root, DFS guided by conditions DAG, query + wrap rows into cells | §5 join execution (DFS) |
| **(Part 2)** Stitching section | Build StitchModel POJO with metadata, map to JSON then GSON to POJO | 📰 Part 2; §5 Stitch diagram |
| **(Part 2)** Sink data section | Multiple sinks (Hive, Kafka) and batched writes for performance | 📰 Part 2; §5 Sink section |
| **(Part 2)** Summary section | Recap streaming join + preview Source Pipeline detail and batch system coverage | 📰 Part 2 Summary; Access notes |
| Title + subtitle | Riverbed optimizes data access for faster, reliable read-heavy workloads | 📰 plain English; TL;DR; §2 |
| Authors + date | Byline and contributor list, Jul 25, 2023 | Header; 📰 plain English |
| “Overview” (intro) | Riverbed is a data framework for fast reads and HA; series will cover objectives/design/features | 📰 plain English; Access notes (missing parts) |
| “Why was Riverbed created” | Growth increased DB count/variety and data-intensive services; SOA is hard to manage | 📰 plain English; §2 |
| Figure 1 (SOA dependency graph) | SOA creates complex dependency graph | §2 (discussion) |
| Query pattern | Multi-source access + hydration logic + transformations hard to optimize; read path heavy | 📰 plain English; §2 |
| Payments example | Payments needs many sources and complex business logic; data scattered after SOA migration | 📰 plain English; running example framing; §2 |
| Proposed idea | Register frequent queries and precompute denormalized payment data in a table (materialized view) | 📰 plain English; §1 (materialized view); §2 |
| Materialized views in distributed context | In SOA, views depend on multiple sources; often done with CDC + stream processing + sink | 📰 plain English; Keywords; §3–§5 |
| Lambda vs Kappa | Lambda combines batch+real-time; Kappa is streaming-only but backfill/consistency is hard | 📰 plain English; §1 (Lambda vs Kappa) |
| Motivation for Riverbed | Simplify building/maintaining distributed materialized views; Lambda-like abstraction | 📰 plain English; TL;DR; §3 |
| “Overview” (system) | Online for real-time changes + offline for missing data; GraphQL declarative interface | 📰 plain English; §3; §4 |
| “Streaming system” | CDC → notification triggers keyed by doc IDs; parallel, out-of-order batches; dedup within batch | 📰 plain English; §4; §5 (streaming triggers) |
| Figure 2 (streaming diagram) | Streaming pipeline components | §3 Mermaid architecture; §4 sequence diagram; §5 streaming sections |
| Materialization step | Second process consumes triggers; joins/stitching/ops; writes documents to sink; eventual consistency | 📰 plain English; §4; §5 materializer; eventual consistency |
| “Batch system” (event loss) | Event loss can happen; batch reconciles missing events and supports backfill/bootstrapping | 📰 plain English; §4; §5 batch system |
| Backfill constraint | Backfills from online sources can be infeasible due to performance/heterogeneity | 📰 plain English; §5 batch system |
| Spark + warehouse snapshots | Uses Spark and daily warehouse snapshots; generates Spark SQL from GraphQL; reuse business logic | 📰 plain English; §5 batch system; Keywords |
| Figure 3 (batch diagram) | Batch pipeline components | §3 Mermaid architecture; §5 batch section |
| “Concurrency/versioning” (serialize) | Serialize updates per document via Kafka intermediate topic partitioned by doc ID | 📰 plain English; §1 Kafka partitions; §5 concurrency (partitioning) |
| Streaming vs batch race | Use timestamp versions; sinks accept only writes with version >= current | 📰 plain English; §5 versioning; §4 |
| “Events are hints” | Processor reads sources of truth; latest consistent state; idempotent and order-insensitive | 📰 plain English; §5 hint-based processing; misconceptions |
| “Results” numbers | 2.4B events/day, 350M docs/day, 50+ views; powers multiple features | 📰 plain English; TL;DR; §6 math |
| “Summary and next steps” | Riverbed improves latency/reliability; future posts on design/perf/future directions | 📰 plain English; Access notes; §9 |
| “Acknowledgments” | Credits to contributors and editors | 📰 plain English (brief mention) |

## References

- Airbnb Engineering: “Riverbed: Optimizing data access at Airbnb’s scale” (Jul 25, 2023), `https://medium.com/airbnb-engineering/riverbed-optimizing-data-access-at-airbnbs-scale-c37ecf6456d9`
- Airbnb Engineering: “Riverbed data hydration — Part 1” (Sep 10, 2024), `https://medium.com/airbnb-engineering/riverbed-data-hydration-part-1-e7011d62d946`
- Apache Kafka documentation (conceptual reference), `https://kafka.apache.org/documentation/`
- Apache Spark documentation (conceptual reference), `https://spark.apache.org/docs/latest/`
- GraphQL specification (conceptual reference), `https://spec.graphql.org/`
- Nathan Marz, “Lambda Architecture” (conceptual reference), `https://lambda-architecture.net/`
- Jay Kreps, “Questioning the Lambda Architecture” (Kappa architecture discussion), `https://www.oreilly.com/radar/questioning-the-lambda-architecture/`
