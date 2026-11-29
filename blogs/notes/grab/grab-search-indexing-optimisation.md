# Search indexing optimisation — Explained

> **Concept:** 01-search-and-autocomplete
> **Source:** [Search indexing optimisation](https://engineering.grab.com/search-indexing-optimisation) · Grab Engineering (Weilun Wu, YanGuang Hu) · 27 Sep 2021
> **Related sources used:** none
> **Access notes:** Source was provided locally at `sources/cache/grab-search-indexing-optimisation.md` (images not captured) so diagrams were recreated from text.
> **Reading time:** ~30 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: Grab Deliveries keeps **canonical data** in **MySQL** and serves **search** from **Elasticsearch**. In other words, MySQL is the “source of truth”, and Elasticsearch is a **derived store** built from MySQL so search queries are fast and flexible.

📄 From the source: They use a platform called **Food-Puxian** (a “Data Synchronisation Platform”, DSP) to keep Elasticsearch indexes up to date when MySQL rows change. This is **incremental sync**: each change in MySQL triggers a small “update event”, and DSP applies it to Elasticsearch.

📄 From the source: The original incremental sync sent MySQL table changes into **Kafka** from application code. DSP consumed those Kafka streams and handled events using an in-memory **Event Buffer** and per-event goroutines.

📄 From the source: That original design worked, but had five painful issues:

- **Heavy DB load**: events were treated like “notifications”, so consumers would read an event, then query MySQL (often joining multiple tables) to rebuild an Elasticsearch document. That created heavy MySQL traffic and made MySQL the bottleneck.
- **Data loss**: because events were produced in application code, changes made outside the app (for example via MySQL CLI tools) were not captured and never synced.
- **Tight coupling to table schema**: adding a MySQL column required producer code changes to add it into the stream format.
- **Redundant Elasticsearch updates**: producers emitted events even when changed fields were not part of what Elasticsearch stores, so DSP did wasted work.
- **Duplicate cascade updates**: when an update to “child” entity B requires reindexing related “parent” entity A, many B updates in a short time could cause many repeated cascades and extra DB traffic.

📄 From the source: The big shift in the optimized design is: **stop using app-produced table events** and use **MySQL binlog (row-based) Change Data Capture** instead. Grab’s **Caspian** team built CDC on MySQL row-based binlog. The result is a single, common Kafka event shape with:

- `Operation` ∈ {Create, Update, Delete}
- `PayloadBefore` (JSON string)
- `PayloadAfter` (JSON string)

📄 From the source: Once DSP sees both “before” and “after” JSON, it can do smarter indexing. Grab describes **four optimisations** in DSP’s stream consumer:

1) **Event handler optimisation 1 (filtering + fewer reads)**: parse only the subset of JSON fields that Elasticsearch cares about, compare before/after, and **drop events that don’t change indexed fields**. That also removes the need to read Elasticsearch to compare “new doc vs old doc”.

📄 From the source: Achievements for optimisation 1:

- No data loss (binlog captures CLT/DB tool changes too).
- No dependency on MySQL table definition (payloads are JSON).
- No redundant Elasticsearch updates and DB reads.
- **Elasticsearch read traffic reduced by 90%** (no longer reading original docs for comparison).
- **55% of irrelevant stream events filtered out.**
- **DB load reduced by 55%.**

2) **Event handler optimisation 2 (partial updates)**: instead of rebuilding a full Elasticsearch document (which may require joining multiple MySQL tables), apply a **partial update** using the fields that changed in the binlog event.

📄 From the source: Achievements for optimisation 2:

- Most relevant events become partial updates using stream event data.
- Elasticsearch load reduced (send only changed fields).
- **DB load reduced by 80% based on optimisation 1.**

3) **Event buffer optimisation (merge instead of replace)**: the old Event Buffer deduplicated by keeping only 1 event per primary key (replace old with new). With partial updates, “replace” can lose changes. So DSP merges events: if A then B arrives for the same key before handling, produce a merged event C with `PayloadBefore` from A and `PayloadAfter` from B.

4) **Cascade update optimisation (dedupe via partitioning + separate stream)**: instead of cascading immediately on handling a B event, the handler publishes a **cascade update event** to a new Kafka stream. Kafka ensures events with the same ID go to the same partition, and a partition is consumed by only one consumer instance. That means cascade updates for the same ID are co-located on one instance, so the in-memory Event Buffer can deduplicate them effectively.

📄 From the source: Achievements for cascade update optimisation:

- **Cascade update events deduplicated by 80%**, reducing DB load introduced by cascades.

📄 From the source: Summary results after the four optimisations + switching to binlog streams (provided by Grab’s Coban team):

- About **91% DB reads saved**.
- About **90% Elasticsearch reads saved**.
- Stream consumer throughput increased from **~200 QPS to ~800 QPS** on average.
- Peak throughput could go up to **1000+ QPS**.
- With higher QPS, sync latency (MySQL→Elasticsearch) decreased.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Derived storage | A read-optimized store (Elasticsearch) built from a primary store (MySQL), so you can serve queries that the primary DB is not optimized for. |
| Canonical data | The “source of truth” dataset (MySQL) where writes happen and correctness is enforced. |
| Elasticsearch index | Roughly analogous to a table, but for documents optimized for search and aggregation. |
| Elasticsearch document | A JSON-like record stored in an index and returned by search queries. |
| Incremental sync | Keeping a derived store up to date by applying small changes as they happen, instead of rebuilding everything. |
| Data Synchronisation Platform (DSP) | Grab’s service that consumes change events and applies updates into derived systems like Elasticsearch. |
| Food-Puxian | Grab-internal name for their DSP in this context. |
| Kafka | A distributed log used here to carry a stream of database change events from producers/CDC into DSP consumers. |
| Kafka stream | In this post, an unbounded ordered log of events you can replay, used as the backbone of incremental sync. |
| Partition | A shard of a Kafka topic; per-partition ordering is preserved, and one consumer in a group reads a partition at a time. |
| Consumer group | A set of consumer instances that share partitions of a topic for parallelism. |
| Offset / replay | Kafka’s cursor into a partition; consumers can rewind to re-process events, enabling recovery and backfill. |
| Binlog | MySQL binary log, an append-only record of row changes that can be used to build CDC. |
| Row-based logging | Binlog format where each event describes row-level before/after changes (instead of SQL statements). |
| Change Data Capture (CDC) | Capturing DB changes from the DB’s own logs (binlog) so all writes are captured, regardless of how they were performed. |
| Binlog stream event | The unified DSP event shape: `{Operation, PayloadBefore, PayloadAfter}` with JSON payloads. |
| Operation enum | Create/Delete/Update indicator that tells the consumer which kind of index mutation to apply. |
| PayloadBefore / PayloadAfter | The “before” and “after” row images (JSON strings) used to compute the delta. |
| Event dispatcher | Component that reads Kafka events, pushes them into a buffer, and spawns per-key handling work. |
| Event buffer | In-memory per-primary-key slot(s) used to deduplicate/coalesce multiple updates for the same entity. |
| Sub buffer | The per-key bucket (size 1 in the blog’s design) holding the latest / merged event for that key. |
| Event handler | The worker logic that turns a stream event into Elasticsearch index operations (create/update/delete). |
| Cascade update | A secondary update triggered because a related entity changed (e.g., update A when B changes). |
| Partial update | Updating only the changed fields of an existing Elasticsearch document rather than reindexing a full rebuilt document. |
| Field subset | A typed view of the payload that includes only fields that are indexed in Elasticsearch, used for relevance filtering. |
| Deduplication | Removing redundant work when multiple events for the same key occur in a short window. |
| Coalescing / merging | Combining multiple sequential updates into one “net effect” update (A→B), preserving correctness while reducing work. |
| Hot key / hot partition | A single ID that produces many events, causing one Kafka partition/consumer to become overloaded. |
| Backpressure | Slowing intake when processing cannot keep up, to avoid unbounded buffering or DB overload. |
| Version conflict | Elasticsearch update failures when two concurrent updates race and the document version changes. |
| Coban team | Grab team mentioned as providing the binlog stream infrastructure used by DSP. |
| Caspian team | Grab team mentioned as building the MySQL-binlog-based CDC system. |
| Goroutine | A lightweight Go concurrency unit; DSP spawns one per event in the original design. |

## TL;DR (5 bullets max)

- **Switching to MySQL binlog CDC** made the sync pipeline complete (no missed writes) and enabled before/after comparisons.
- **Filter events by indexed-field changes** to drop ~55% irrelevant events and cut MySQL and Elasticsearch reads.
- **Use partial updates** to avoid rebuilding documents from multiple MySQL table joins, cutting DB load further.
- **Merge buffered events per key** so bursty updates collapse into one net update, preserving correctness.
- **Move cascades to a dedicated stream** so partitioning + buffering deduplicates cascades (~80%), raising throughput (200→800 QPS, peak 1000+).

## 1. Prerequisites — concepts you need first

### 1.1 Derived index vs canonical database
**What it is:** A canonical DB (MySQL) is where the true, normalized data lives. A derived index (Elasticsearch) stores a denormalized, query-optimized projection.

**Why it matters here:** If the derived index must reflect the canonical DB, you need a reliable, scalable sync path—and you must avoid turning the canonical DB into your indexing bottleneck.

**How it works (tiny example):**
- 💭 MySQL tables: `restaurants(id, name)`, `menu_items(id, restaurant_id, name)`.
- Derived Elasticsearch doc for restaurant `r1`: `{id:"r1", name:"Burger Town", menu_item_names:["Cheeseburger","Fries"]}`.
- A single SQL update to `menu_items` may force rebuilding the derived doc unless you can do a targeted delta.

### 1.2 Kafka partitions and “same key goes together”
**What it is:** Kafka topics are split into partitions; within a partition, events are ordered. Producers often pick partition by key (like `restaurant_id`).

**Why it matters here:** Grab’s cascade optimization relies on “same ID → same partition → same consumer instance”, enabling **in-memory deduplication** of cascades.

**How it works (tiny example):**
- 💭 Topic has 4 partitions.
- Producer uses `key=aID` so all events for `aID=42` always land in the same partition.
- Only one consumer reads that partition, so coalescing in memory is safe (no cross-instance races for that key).

### 1.3 MySQL binlog + row-based CDC
**What it is:** MySQL writes changes to a binary log. With **row-based logging**, each event includes row images (before/after).

**Why it matters here:** CDC from binlog captures *all* updates (including CLI/tool changes) and provides the before/after data used for relevance filtering and partial updates.

**How it works (tiny example):**
- Row changes from `{id:1, status:"OPEN"}` to `{id:1, status:"CLOSED"}`.
- CDC emits: `Operation=Update`, `PayloadBefore={...OPEN...}`, `PayloadAfter={...CLOSED...}`.

### 1.4 Partial update vs full reindex
**What it is:** Full reindex rebuilds an entire document and replaces it. Partial update modifies only specific fields.

**Why it matters here:** Full rebuild often requires DB reads and joins; partial update can use the event payload directly, saving DB load.

**How it works (tiny example):**
- 💭 Document: `{id:1, name:"Burger Town", rating:4.2}`.
- Update event changes rating to 4.3.
- Partial update: `set rating=4.3` (no need to fetch `name`).

### 1.5 Deduplication vs coalescing
**What it is:** Deduplication drops identical or superseded work. Coalescing merges multiple updates into one net effect.

**Why it matters here:** The old buffer “replace old with new” can accidentally drop needed intermediate changes when you do partial updates. Coalescing preserves the correct net delta while still reducing work.

**How it works (tiny example):**
- Event1: `before x=1, after x=2`
- Event2: `before x=2, after x=3`
- Coalesced: `before x=1, after x=3` (correct net effect).

## 2. The problem

📄 From the source: Grab Deliveries uses MySQL for canonical data and Elasticsearch for search. DSP performs incremental sync: every write to MySQL should eventually be reflected in Elasticsearch.

📄 From the source: In the original design, application code produced one Kafka stream per MySQL table. DSP consumers treated each event as a **signal** and then queried MySQL (sometimes joining multiple tables) to reconstruct the latest Elasticsearch document.

📄 From the source: This led to:

- **MySQL bottleneck**: every event caused DB reads (and joins), even if the event didn’t affect indexed fields.
- **Completeness gaps**: DB updates outside application code were missed.
- **Schema coupling**: changing MySQL tables required changing producer code to publish new fields.
- **Waste**: redundant Elasticsearch updates and Elasticsearch reads (to compare old vs new).
- **Cascade storms**: child updates fanned out into many parent reindexes.

🧠 Engineering knowledge: Incremental sync pipelines usually fail for the same two reasons: (1) “notification-only” events force expensive lookups on the source DB, and (2) the sync layer lacks a well-defined change contract (before/after) to compute deltas safely.

## 3. The solution at a glance

📄 From the source: Grab switches to binlog-based CDC streams with a unified event structure and then applies four consumer-side optimisations (filtering, partial update, buffer merge, and cascade stream).

```mermaid
flowchart LR
  subgraph mysql["MySQL (canonical)"]
    T1[(Tables A1/A2/B...)]
    BL[(Row-based binlog)]
  end

  subgraph cdc["CDC (Caspian/Coban)"]
    CDCProc["CDC processor\n(emits unified events)"]
  end

  subgraph kafka["Kafka"]
    KMain["Main binlog stream(s)\n(unified event shape)"]
    KCascade["Cascade update stream\n(keyed by A ID)"]
  end

  subgraph dsp["DSP / Food-Puxian"]
    Disp[Event Dispatcher]
    Buf["Event Buffer<br/>(per ID coalescing)"]
    H1["Event Handler<br/>(filter + partial update)"]
    HC["Cascade handler\n(separate consumer)"]
  end

  subgraph es["Elasticsearch (derived)"]
    IDX[(Index A / A+B docs)]
  end

  T1 --> BL --> CDCProc --> KMain --> Disp --> Buf --> H1 --> IDX
  H1 -->|"publish cascade event"| KCascade --> HC --> IDX
```

One-paragraph explanation: instead of relying on app-generated table-specific events, Grab emits CDC events from MySQL’s own change log with both “before” and “after” payloads. DSP can drop irrelevant events, apply partial updates using the payload diff, merge bursty updates per key in memory, and route cascades to a dedicated stream to deduplicate them efficiently.

## 4. How it works — step by step

### Running example
💭 Assumption / hypothetical: We have two entities:

- **Entity A**: `restaurant`
- **Entity B**: `menu_item` (many items per restaurant)

MySQL tables:

- `restaurant_core` (A1): `{a_id, name, cuisine}`
- `restaurant_meta` (A2): `{a_id, is_open, rating}`
- `menu_item` (B): `{b_id, a_id, name, price}`

Elasticsearch indexes:

- `restaurants` (Index A): one doc per restaurant with some denormalized fields.
- `restaurants_with_items` (Index A+B): docs may include restaurant and searchable item names.

### Numbered flow (optimized pipeline)

1. **Write happens**: a row in MySQL changes (SQL via app, CLI, migration tool—doesn’t matter).
2. **Binlog captures it**: row-based binlog records the change with before/after images.
3. **CDC emits Kafka event**: CDC publishes a unified event with `Operation`, `PayloadBefore`, `PayloadAfter`.
4. **DSP consumes**: Event Dispatcher reads the event from Kafka.
5. **Coalesce in Event Buffer**: if there is already an unhandled event for the same key, merge them so only one “net effect” event remains.
6. **Filter**: Event Handler parses only fields relevant to Elasticsearch and drops the event if no indexed field changed.
7. **Apply to Elasticsearch**:
   - If the doc exists: do a partial update with only the changed fields.
   - If not: create a new doc (may require DB reads for initial build).
8. **Cascade (if needed)**: when B changes requires A reindexing, publish a cascade event keyed by `a_id` into the cascade stream.
9. **Cascade consumer handles it**: the dedicated cascade consumer coalesces duplicates (same `a_id`) and updates Elasticsearch.

### Sequence diagram

```mermaid
sequenceDiagram
  participant App as Writer (app/CLI/tool)
  participant My as MySQL
  participant CDC as CDC
  participant Km as Kafka main stream
  participant Dsp as DSP main consumer
  participant Kc as Kafka cascade stream
  participant Cas as DSP cascade consumer
  participant Es as Elasticsearch

  App->>My: Update row(s)
  My->>CDC: Row-based binlog events
  CDC->>Km: Emit unified event (before/after JSON)
  Km->>Dsp: Consume event
  Dsp->>Dsp: Coalesce by ID in Event Buffer
  Dsp->>Dsp: Filter if indexed fields changed
  alt Relevant change
    Dsp->>Es: Partial update / create
  else Irrelevant change
    Dsp->>Dsp: Drop event
  end
  opt Cascade required
    Dsp->>Kc: Publish cascade event (key=a_id)
    Kc->>Cas: Consume cascade event
    Cas->>Cas: Coalesce duplicates by a_id
    Cas->>Es: Update affected doc(s)
  end
```

## 5. Deep dive — internals

### 5.1 Original architecture: “notification events” + rebuild-from-DB

In simple terms: the original pipeline used Kafka events mostly as a trigger, then rebuilt Elasticsearch documents by querying MySQL for the latest state.

📄 From the source: Producers created **one Kafka stream per MySQL table**. Each insert/update/delete produced an event containing a copy of the table row *after* the operation.

📄 From the source: DSP created **different consumers per stream**, because each table’s events had different data structures.

🧠 Engineering knowledge: This is a common anti-pattern for derived indexes: if an event is not self-sufficient to apply a correct update, the consumer must fetch missing state from the source DB. At scale, the DB becomes the sync bottleneck.

Recreated diagram (“search data flow” + “Kafka to DSP”):

```mermaid
flowchart LR
  My[(MySQL)] -->|"row change"| Prod["Producer\n(app code)" ]
  Prod -->|"per-table events"| K[(Kafka)]
  K -->|"consume table streams"| DSP["DSP / Food-Puxian\n(stream consumers)" ]
  DSP -->|"index update"| ES[(Elasticsearch)]
```

### 5.2 Stream consumer infrastructure (original)

In simple terms: DSP reads from Kafka, puts events into an in-memory buffer keyed by primary key, and processes each key in a goroutine.

📄 From the source: Stream consumer has three components:

- **Event Dispatcher**: reads from Kafka, pushes to Event Buffer, and starts a goroutine for each event key if one is not already in the buffer.
- **Event Buffer**: caches per-key events in memory; each sub-buffer max size is 1.
- **Event Handler**: reads an event from the buffer and processes it.

Recreated diagram (“Stream Consumer infrastructure”):

```mermaid
flowchart LR
  K[(Kafka stream)] --> D[Event Dispatcher]
  D --> B["Event Buffer\n(sub-buffer per primary key, size=1)"]
  D -->|"spawn goroutine"| H[Event Handler]
  H --> B
  H --> ES[(Elasticsearch)]
  H --> DB[(MySQL)]
```

### 5.3 Event Buffer (original): replace-on-write dedup

In simple terms: if multiple events arrive for the same key before processing, keep only the latest one and drop the older one.

📄 From the source: the Event Buffer has many sub-buffers keyed by the event’s primary key (e.g. `aID`, `bID`). Each sub-buffer holds at most one event, so pushing a new event with the same ID replaces the old event.

Recreated diagram (“Pushing an event to the Event Buffer”):

```mermaid
flowchart TD
  E1["New event E (id=42)"] --> Q{Is sub-buffer 42 empty?}
  Q -->|Yes| Put["Store E in sub-buffer 42"]
  Q -->|No| Rep["Replace old event with E\n(old event is not handled)"]
```

🧠 Engineering knowledge: “Replace with latest” is often safe if your handler always rebuilds full state from DB (because you only need the latest ID to fetch latest rows). But it is **not safe** once the handler starts applying **partial** updates based on event deltas.

### 5.4 Event Handler (original): rebuild doc and compare with Elasticsearch

In simple terms: on each event, DSP rebuilds the document from DB, then reads the old document from Elasticsearch to see if anything changed, then maybe writes.

📄 From the source: the handler loads data from DB to create a new Elasticsearch document. Then it reads the original doc from Elasticsearch, compares fields, and decides whether it needs to update Elasticsearch.

📄 From the source: when handling an object B event, DSP also updates the related object A in Elasticsearch (cascade update).

Recreated flow (white = common, green = B-specific cascade):

```mermaid
flowchart TD
  Start["Handle event (A or B)"] --> DBLoad["Load data from MySQL\n(join tables to build doc)"]
  DBLoad --> NewDoc["Build new ES document"]
  NewDoc --> ESGet["Read original ES document"]
  ESGet --> Diff{Any field changed?}
  Diff -->|No| Stop["Stop (no ES write)"]
  Diff -->|Yes| ESWrite["Write new doc to ES"]

  ESWrite --> Type{Event is for B?}
  Type -->|No| Done[Done]
  Type -->|Yes| Cascade["Cascade update related A"] --> Done
```

### 5.5 Issues: why it hurt at scale

In simple terms: the pipeline did a lot of unnecessary work and depended on app code to correctly publish every relevant change.

📄 From the source (mapped to mechanics):

- **Heavy DB load**: each Kafka event triggered DB reads and joins even when the event had enough data or was irrelevant.
- **Data loss**: app-produced events miss changes done outside the app.
- **Schema coupling**: table-specific event formats require producer changes for new columns.
- **Redundant Elasticsearch updates**: producers publish changes that don’t affect indexed fields.
- **Duplicate cascade updates**: frequent B updates fan out to repeated A updates.

Recreated “issue → root mechanism” table (visual summary):

| Issue from the blog | What causes it internally | Why it hurts |
|---|---|---|
| Heavy DB load | Events are “notifications”, so the handler does DB reads/joins to rebuild documents | MySQL saturates first, throttling indexing throughput |
| Data loss | Producers are in app code, so non-app writes never emit Kafka events | Elasticsearch diverges from MySQL; search results become wrong/stale |
| Tight coupling | Per-table event schemas require producer changes for new columns | Slow iteration, risk of missing fields during schema evolution |
| Redundant ES updates | Events fire on any column change, even if ES doesn’t index that field | Wasted handler work and ES write amplification |
| Duplicate cascades | B updates trigger repeated A updates in a burst | Extra DB reads and ES writes for the same parent entity |

### 5.6 Optimized foundation: binlog CDC unified event

In simple terms: emit one consistent “before/after” event format from MySQL’s binlog so consumers can compute deltas safely and comprehensively.

📄 From the source: MySQL binlog contains all statements that update data. Grab uses row-based binlog for CDC. The unified event has three fields: `Operation`, `PayloadBefore`, `PayloadAfter`, with JSON payloads.

Recreated event shape:

```text
BinlogEvent {
  operation: Create | Update | Delete
  payloadBefore: JSON string (row image before)
  payloadAfter:  JSON string (row image after)
}
```

🧠 Engineering knowledge: The “before/after” representation is exactly what you need to build correct derived indexes without going back to the source DB for every update. It also supports replays (Kafka) to rebuild or repair derived state.

### 5.7 Optimisation 1: filter irrelevant events + remove ES read

In simple terms: compare before vs after, but only for fields Elasticsearch actually indexes. If nothing relevant changed, skip the event. If something did change, you can skip reading ES for “did it change?” checks.

📄 From the source: since payloads are JSON strings, DSP defines a data structure that includes only fields present in Elasticsearch (the “subset”), parses both payloads into that subset, and compares them.

Recreated flow (blue path from blog):

```mermaid
flowchart TD
  Start["Handle binlog event"] --> Parse["Parse PayloadBefore/After\ninto ES-field subset"]
  Parse --> Diff{Indexed fields changed?}
  Diff -->|No| Drop["Drop event (irrelevant)"]
  Diff -->|Yes| Build["Build update payload"] --> ESWrite["Write to Elasticsearch"]
```

📄 From the source: achievements include **90% reduction in Elasticsearch reads**, **55% irrelevant events filtered**, and **55% DB load reduction**.

🧠 Engineering knowledge: This works because the old design’s ES read was purely for “did anything change?” Once you compute the diff from source-of-truth before/after, you don’t need ES as a comparison oracle.

### 5.8 Optimisation 2: partial updates using event delta

In simple terms: update only what changed using the event’s before/after, instead of rebuilding an entire document via DB reads.

📄 From the source: the handler checks if the document exists first. If it exists (most of the time), apply the differences between PayloadBefore and PayloadAfter onto the existing Elasticsearch document.

Recreated flow (red path from blog):

```mermaid
flowchart TD
  Start["Handle relevant event"] --> Exists{Doc exists in ES?}
  Exists -->|No| Create["Create full document\n(may need DB reads)"] --> ESWrite["Index doc"]
  Exists -->|Yes| Delta["Compute field-level delta\nfrom Before vs After"] --> Partial["Send partial update (changed fields)"] --> ESWrite
```

📄 From the source: achievement: **DB load reduced by 80% based on optimisation 1**.

🧠 Engineering knowledge: Partial updates are especially valuable when an ES doc is built from multiple MySQL tables. If only one table changes, rebuilding requires multiple joins; the binlog delta can avoid that cost.

### 5.9 Event Buffer optimisation: merge events (coalesce) instead of replace

In simple terms: if multiple updates arrive for the same key before processing, merge them into one event that represents the net before/after, so partial updates remain correct.

📄 From the source: buffer sub-size remains 1, but on push to a non-empty slot, DSP merges old event A with new event B to produce event C where:

- `C.PayloadBefore = A.PayloadBefore`
- `C.PayloadAfter  = B.PayloadAfter`

Recreated merge diagram:

```mermaid
flowchart LR
  A["Old buffered event A\n(before=a0, after=a1)"] --> M["Merge"]
  B["New incoming event B\n(before=a1, after=a2)"] --> M
  M --> C["Merged event C\n(before=a0, after=a2)"]
```

🧠 Engineering knowledge: This is a form of **event coalescing**. It reduces write amplification while preserving correctness. It also reduces the risk of version conflicts in Elasticsearch because fewer updates race.

### 5.10 Cascade update optimisation: new stream keyed by ID

In simple terms: route cascades through a dedicated Kafka stream keyed by the parent ID so all cascades for the same parent are handled on the same consumer instance and can be deduplicated in memory.

📄 From the source: Kafka partitioning ensures events with the same ID go to the same partition. Each DSP instance has one consumer; each partition is consumed by only one consumer. Therefore cascade events with the same ID are processed on the same EC2 instance, enabling Event Buffer dedupe.

Recreated flow (green = old inline cascade, purple = new cascade stream):

```mermaid
flowchart TD
  BEvent["Handle B event"] --> Old["Old: cascade update A inline"]
  BEvent --> New["New: publish cascade event"]
  New --> KC["Kafka cascade stream\n(key=a_id)"]
  KC --> CasC["Cascade consumer\n(one partition -> one instance)"]
  CasC --> Dedupe["Event Buffer dedupe\n(coalesce by a_id)"]
  Dedupe --> ES[Elasticsearch update]
```

📄 From the source: achievement: **cascade update events deduplicated by 80%**.

🧠 Engineering knowledge: Sending cascades to their own stream also isolates hot-cascade workloads and makes it easier to tune consumer parallelism independently.

## 6. Scaling & performance math

In simple terms: the optimisations reduce “work per event” (DB reads, ES reads, ES writes) so throughput rises and latency drops.

💭 Assumption / hypothetical (to quantify impact):

- Incoming main-stream events: 800 QPS peak.
- In the original design, each event triggers:
  - 1 DB read for the core row + 2 joined-table reads on average ⇒ ~3 DB reads/event.
  - 1 ES read for comparison.
  - 1 ES write for relevant changes.

### 6.1 Original vs Optimised work per second

**Original (hypothetical):**
- DB reads/sec ≈ 800 events/sec × 3 reads/event = 2400 reads/sec
- ES reads/sec ≈ 800 (comparison read per event)

**After optimisation 1 (using reported numbers):**
- 📄 From the source: 55% events are irrelevant and filtered.
  - Relevant events/sec ≈ 800 × (1 - 0.55) = 360 events/sec
- 📄 From the source: ES reads reduced by 90%.
  - ES reads/sec ≈ 800 × (1 - 0.90) = 80 reads/sec (mostly for existence checks or other needs)
- 📄 From the source: DB load reduced by 55%.
  - If DB reads were 2400/sec, reduced to ≈ 1080/sec.

**After optimisation 2 (reported):**
- 📄 From the source: DB load reduced by 80% based on optimisation 1.
  - DB reads/sec ≈ 1080 × (1 - 0.80) = 216 reads/sec

Interpretation: even if the exact “reads per event” differs in production, the shape is consistent: filtering and partial update cut DB reads dramatically, removing the main bottleneck and enabling throughput to rise.

### 6.2 Why throughput goes 200→800 QPS

📄 From the source: stream consumer processed ~200 QPS before and ~800 QPS after; peak 1000+.

🧠 Engineering knowledge: throughput improves when the critical resource stops saturating. Here the critical resource was MySQL (DB reads + join cost). Once DB reads drop (91% saved overall per the source), consumer goroutines spend more time in cheap CPU work (JSON diff, merge) and network writes to ES, and less time blocked on DB.

### 6.3 10× / 100× scale considerations

- **10× events (e.g., 8k QPS):** filtering and coalescing become even more important; hot-key partition skew becomes the likely next bottleneck. You’d need more partitions and careful keying.
- **100× events (e.g., 80k QPS):** you likely need sharded indices, multi-cluster Elasticsearch, more aggressive compaction/coalescing, and possibly move from per-event handling to micro-batching (while preserving ordering per key).

## 7. Design decisions & alternatives

In simple terms: binlog CDC + delta-aware consumers is a robust pattern for derived indexes, but there are alternatives with different tradeoffs.

### 7.1 Why binlog CDC over app-produced events

| Approach | Pros | Cons | When it fits |
|---|---|---|---|
| App-produced per-table events (original) | Easy to start, can tailor payloads | Misses non-app writes, schema coupling, high DB read amplification | Small systems, low update rates, no strict completeness needs |
| MySQL binlog CDC (Grab) | Captures all writes, unified event shape, before/after deltas | Requires CDC infra + careful schema evolution + ordering semantics | Any serious derived index / search pipeline |

🧠 Engineering knowledge: Binlog-based CDC is also the foundation used by common stacks (e.g., Debezium-style patterns), because it decouples correctness from application behavior.

### 7.2 Alternatives for reducing Elasticsearch work

| Technique | Idea | Tradeoffs |
|---|---|---|
| Filter irrelevant updates (Grab opt 1) | Only process updates that change indexed fields | Requires mapping of ES fields and stable parsing of payloads |
| Use Elasticsearch `_update` with script | Apply patches server-side | Powerful but can increase ES CPU and complicate debugging |
| Batch updates | Group events per key/window | Lower overhead but higher latency and more complex failure recovery |

### 7.3 Alternatives for cascade updates

| Technique | Idea | Tradeoffs |
|---|---|---|
| Inline cascade (original) | When B changes, immediately update A | Simple but causes storms and duplicated DB reads |
| Dedicated cascade stream (Grab) | Route to keyed stream; dedupe by key | Adds one more topic/consumer but isolates workload |
| Materialized join table | Maintain a precomputed join table for ES | Shifts complexity into DB/data model; might still need CDC |

## 8. Failure scenarios & operations

In simple terms: CDC + Kafka + Elasticsearch introduces failure modes around ordering, replay, duplicates, and backpressure. You need operational guardrails.

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| CDC lag (binlog reader falls behind) | Growing Kafka consumer lag, binlog position delay | Elasticsearch becomes stale | Scale CDC, reduce load, replay from binlog offset | Capacity planning; monitoring lag SLO |
| Kafka partition hot spot (one ID dominates) | One partition lagging, uneven consumer CPU | High end-to-end latency for hot key | Increase partitions; change partitioning strategy; special-case hot keys | Key design review; adaptive throttling |
| Out-of-order events (across partitions) | Inconsistent doc fields, version conflicts | Wrong derived state | Rebuild from Kafka replay, enforce per-key ordering | Ensure all updates for a key use same partition key |
| Elasticsearch version conflicts | ES rejects update due to concurrent writes | Temporary sync failures | Retry with backoff; re-read current doc | Coalesce more; single-writer per key |
| Poison pill event (bad JSON / schema drift) | Handler errors, DLQ spikes | Consumer stalls or drops events | DLQ + fix + replay | Schema registry/validation, canary rollout |
| Buffer memory pressure | Memory growth, OOM | Consumer crash, lag | Reduce buffer size, apply backpressure, restart and replay | Bounded buffers; rate limiting; autoscaling |
| Cascade stream backlog | Lag on cascade topic | Parent docs stale, search inconsistency | Scale cascade consumers; replay | Separate quotas; isolate topic resources |

## 9. Critical evaluation

- **Strengths:**
  - 📄 From the source: large reductions in DB/ES reads and major throughput improvement.
  - 🧠 Engineering knowledge: CDC-based “before/after” events are a robust contract that supports replay and decouples indexing correctness from applications.

- **Weaknesses / hidden assumptions:**
  - 💭 Assumption / hypothetical: partial updates assume you can map a binlog delta cleanly onto the ES document model. If the ES doc is a complex denormalized join, some updates may still require DB reads.
  - The post doesn’t discuss **exactly-once** semantics. With Kafka replays and at-least-once delivery, idempotency/versioning is critical.
  - Event merging assumes updates for a key are processed sequentially on one consumer instance; if a key can move partitions or be processed concurrently, correctness breaks.

- **Improvements you might add in production:**
  - A formal schema / compatibility check for payload JSON.
  - A dead-letter queue and replay tooling.
  - Idempotency keys or ES external versioning to harden against duplicates.
  - Per-key rate limits for hot IDs.

## 10. Interview angle (Staff / Principal)

### How to present this design
Tell the story as: “derived index correctness + scalability”. Start with the symptoms (DB bottleneck, missed writes, redundant work), then introduce CDC + event-shaping, then the four optimisations and why each reduces work while preserving correctness.

### Follow-up questions (with answers)

1) **Why does switching to binlog CDC fix data loss?**

Because binlog records DB changes at the database layer, independent of which client performed them (app, CLI, admin tool). App-produced events only capture what the app publishes.

2) **Why is event coalescing needed once you use partial updates?**

With partial updates, each event represents a delta. If you simply replace older buffered deltas with newer ones, you can drop intermediate field changes. Coalescing preserves the net before/after.

3) **How does Kafka partitioning help deduplicate cascades?**

If you key cascade events by the parent ID, all cascades for that parent land in one partition and are consumed by one instance. Then an in-memory buffer can safely coalesce them without cross-instance coordination.

4) **What’s the biggest correctness risk in this system?**

Out-of-order or duplicate events leading to wrong derived state. You need per-key ordering, idempotent updates, and replay-based repair.

5) **What would you monitor?**

Consumer lag (main and cascade), error/DLQ rate, MySQL load, ES update latency and failure rate (including version conflicts), and end-to-end freshness (MySQL write timestamp vs ES visible timestamp).

6) **When would partial update be unsafe?**

When the ES doc is derived from multiple tables and the binlog event doesn’t contain enough context to update a denormalized field (e.g., “computed category” or “top-N nested objects”). In that case you may need a fallback full rebuild.

### Common mistakes

- Treating Kafka as exactly-once by default.
- Not keying events consistently, breaking per-entity ordering.
- Letting buffer size grow unbounded under backpressure.
- Skipping replay tooling, then being unable to recover from bugs.

## 11. Key insights & reusable patterns

- Use **CDC from the database log** for correctness and completeness.
- Prefer **unified before/after event shapes**; they simplify consumer logic.
- Reduce load by dropping work early: **filter irrelevant changes**.
- Prefer **partial updates** when full rebuild requires expensive joins.
- Use **per-key coalescing buffers** to collapse bursts and avoid write amplification.
- Route expensive secondary effects (cascades) through **keyed streams** so they can be deduplicated and scaled independently.

## 12. Common misconceptions

- “If we have Kafka events, we don’t need CDC.” (You still might miss non-app writes unless events are sourced from the DB.)
- “Replace buffered events is always safe.” (Safe for full rebuild, unsafe for delta updates.)
- “Partial updates are always cheaper.” (They can shift complexity to mapping deltas to documents; sometimes you still need rebuilds.)

## 13. Revision cheat sheet

- **Problem:** notification-style events → DB read amplification + missed writes + redundant ES work.
- **Key change:** CDC from MySQL row-based binlog emits unified `{op, before, after}` JSON.
- **Optimisation 1:** parse ES-field subset, diff before/after, drop irrelevant; remove ES read-for-compare.
- **Optimisation 2:** partial update using delta; avoid DB joins.
- **Optimisation 3:** buffer merge (coalesce) per key instead of replace.
- **Optimisation 4:** cascade stream keyed by parent ID; dedupe cascades on one instance.
- **Reported results:** ~91% DB reads saved, ~90% ES reads saved, 200→800 QPS, peak 1000+.

## 14. Self-test questions

1) Why does a derived index pipeline often overload the source DB?

<details><summary>Answer</summary>
If change events are treated as notifications, the consumer must read the latest state from the source DB for every event (often with joins). At high update rates, that turns indexing into a DB read amplifier.
</details>

2) What information does row-based binlog provide that statement-based logging may not?

<details><summary>Answer</summary>
Row-based binlog captures the before/after row images (or at least row-level changes), which enables field-level deltas. Statement-based logs store SQL statements, which can be harder to interpret deterministically without re-executing.
</details>

3) Why does filtering on “indexed field subset changed” reduce Elasticsearch reads?

<details><summary>Answer</summary>
Because you no longer need to read the current Elasticsearch document to check whether anything changed. You can compute change directly from the source-of-truth before/after values.
</details>

4) Give one scenario where partial update may still require DB reads.

<details><summary>Answer</summary>
If an Elasticsearch document includes denormalized fields from multiple tables and the binlog event only covers one table, updating a computed/aggregated field might require fetching related rows to recompute the document.
</details>

5) What is the correctness reason to merge buffered events (A then B) into before=A.before, after=B.after?

<details><summary>Answer</summary>
It preserves the net effect of the sequence of updates. Replacing A with B can lose intermediate changes when applying deltas, but merging produces an event that represents the full transition from the earliest known state to the latest.
</details>

6) How does keying cascade events help operationally?

<details><summary>Answer</summary>
It ensures all cascades for the same parent are processed by one consumer instance, enabling in-memory deduplication and simplifying ordering. It also allows independent scaling/monitoring of cascade workload.
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Intro | MySQL is canonical, Elasticsearch is derived; optimize incremental search indexing | 📰 plain English; §2; §1.1 |
| Search data flow (diagram) | Real-time DB updates → Kafka → DSP → Elasticsearch | §5.1 diagram; §3 architecture |
| Background | Food-Puxian is DSP for MySQL↔Elasticsearch sync | 📰; Keywords; §2 |
| Kafka to DSP | Kafka streams are unbounded, ordered, replayable, fault-tolerant | Keywords; §1.2; §5.1 |
| MySQL to Elasticsearch | ES index corresponds to MySQL table(s); joins; A has 1:N B | §4 running example; §1.1 |
| Keyword query example | Search “Burger” returns matching A and B objects in same index | §4 running example context |
| Original Kafka streams | One Kafka stream per MySQL table; send row copy after each change | §5.1; §2 |
| Stream consumer components | Event Dispatcher, Event Buffer, Event Handler | §5.2 |
| Event Buffer procedure | Sub-buffer per primary key, size 1; replace old event | §5.3 |
| Event Handler procedure | Build doc from DB, compare with ES, write if changed; cascade on B | §5.4 |
| Issues list | Heavy DB load, data loss, coupling, redundant ES updates, duplicate cascades | §2; §5.5 |
| MySQL binlog | Binlog definition; statement vs row-based | §1.3; §5.6 |
| Grab CDC (Caspian) | CDC built on row-based binlog captures all modifications | 📰; Keywords; §5.6 |
| Current Kafka streams | Unified event shape: Operation, PayloadBefore, PayloadAfter (JSON) | 📰; Keywords; §5.6 |
| Optimisation 1 | Filter irrelevant events by diffing subset fields; no ES read needed | §5.7 |
| Opt 1 achievements | No data loss; no schema dependency; 90% ES reads reduced; 55% filtered; 55% DB load reduced | 📰; §5.7 |
| Optimisation 2 | Use partial update from binlog deltas; check doc exists first | §5.8 |
| Opt 2 achievements | Most relevant events partial update; ES load reduced; DB load -80% vs opt1 | 📰; §5.8 |
| Event Buffer optimisation | Merge new/old events into before=A.before and after=B.after | §5.9 |
| Cascade update optimisation | New stream; key/partitioning makes same ID co-locate; buffer dedupe | §5.10; §1.2 |
| Cascade achievements | 80% cascade events deduplicated | 📰; §5.10 |
| Summary results | 91% DB reads saved, 90% ES reads saved, QPS 200→800, peak 1000+ | 📰; §6; cheat sheet |

## References

- Grab Engineering — “Search indexing optimisation” (27 Sep 2021): `https://engineering.grab.com/search-indexing-optimisation`
