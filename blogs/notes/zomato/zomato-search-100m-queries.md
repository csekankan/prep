# Zomato: Handling 100M+ Daily Search Queries (Solr) — Explained

> **Source:** Zomato 3-part series — (Part 1, Mar 31 2023) [Explained: How Zomato Handles 100 Million Daily Search Queries!](https://www.zomato.com/blog/explained-how-zomato-handles-100-million-daily-search-queries-p1/) · (Part 2, Apr 12 2023) [Explained: How Zomato Handles 100 Million Daily Search Queries!](https://www.zomato.com/blog/explained-how-we-handle-100million-daily-search-queries-pt2/) · (Part 3, Apr 25 2023) [Explained: How Zomato Handles 100 Million Daily Search Queries!](https://www.zomato.com/blog/explained-how-zomato-handles-100-million-daily-search-queries-part-three/) · Zomato  
> **Related sources used:** [Solr DocValues](https://solr.apache.org/guide/solr/latest/indexing-guide/docvalues.html) · [Solr nested documents](https://solr.apache.org/guide/solr/latest/indexing-guide/indexing-nested-documents.html) · [Solr block join query parser](https://solr.apache.org/guide/solr/latest/query-guide/block-join-query-parser.html) · [SolrCloud shards & replica types](https://solr.apache.org/guide/solr/latest/deployment-guide/solrcloud-shards-indexing.html) · [Solr leader election (API)](https://solr.apache.org/api/core/org/apache/solr/cloud/LeaderElector.html) · [Solr distributed requests (`shards`, `shards.preference`)](https://solr.apache.org/guide/solr/latest/deployment-guide/solrcloud-distributed-requests.html) · [Elasticsearch mapping field limit (default 1000)](https://www.elastic.co/docs/reference/elasticsearch/index-settings/mapping-limit)  
> **Access notes:** All 3 Zomato posts were fully accessible via WebFetch.  
> **Reading time:** ~45–60 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

This is a **three-part Zomato Engineering series** (Mar–Apr 2023) explaining how Zomato scaled its **Apache Solr / Lucene** search clusters as traffic and schema complexity grew. The series is written across parts by **Saurav Singh** (Part 1, credited), and **Nikhil Mishra** with Saurav Singh (Part 3, credited). Each part focuses on a different “it worked, until it didn’t” scaling bottleneck: memory (Part 1), schema/cardinality (Part 2), and cluster architecture/availability (Part 3).

### Part 1 — OOMs from Solr FieldCache, and why DocValues fixed it

1. **Context and scale (numbers they state).**
   - Zomato’s search system powers **100+ million search queries every day**.
   - Solr/Lucene is the base for key use cases: restaurant search, reviews search, cuisine search, sorting, grouping, etc.

2. **What broke at scale: Solr nodes kept dying with OOM.**
   - As traffic grew, single nodes couldn’t handle peak load, and instances started hitting **Out Of Memory (OOM)**.  
   - Because Solr is a **Java** process, memory pressure interacts with the **JVM heap** and **garbage collector**. They observed GC struggling to reclaim memory from **Old Gen**, leading to heap growth until OOM and process kill.
   - They also observed heap shrinking “back to normal” after a slave synced from the master (because some caches get purged/rebuilt).

3. **Their deployment model at the time: master–slave.**
   - Some clusters ran in **Master–Slave** mode: master handles **indexing (writes)**; slaves periodically **sync** the index and serve **query (read)** traffic behind a load balancer.

4. **The true root cause: Solr caches, especially FieldCache.**
   - Heap analysis and Solr admin monitoring pointed to Solr’s caches.  
   - The key issue was **FieldCache**, which (they state) cannot be configured with a hard max size/count “in general,” so it can grow without bound.

5. **What FieldCache is (their explanation, simplified).**
   - Many features (sorting/grouping/faceting) need fast access from **docID → field value** for many documents.  
   - Lucene stores data naturally for term lookup (**inverted index**), so for these “column-like” operations Solr can “**un-invert**” data at query time into a **column-oriented** in-memory structure — that’s essentially what FieldCache provides.  
   - The downside: if you have many fields (especially dynamic/unbounded ones), FieldCache growth becomes unbounded.

6. **A stopgap that reduced OOMs but crushed performance.**
   - Because slaves only purge caches when they sync a new index version, they started indexing a **mock document** frequently so slaves always saw a new index version and purged caches regularly.  
   - This prevented unbounded cache growth, but caused higher CPU usage, worse response time, and lower throughput because caches had to warm repeatedly and FieldCache had to be rebuilt at query time.

7. **The “right fix”: DocValues (with concrete results).**
   - They switched aggregation/sort fields to **DocValues**: Lucene’s columnar storage built at **index time**, rather than query-time uninversion on heap.  
   - DocValues are loaded via **`MMapDirectory`** (memory-mapped files), pushing memory pressure into the OS page cache rather than JVM heap, avoiding OOM.  
   - They report the outcome: **~10× throughput increase per slave node**, and cluster downsizing that cut costs by **~80%**, “close to **₹30L per month**,” across multiple Solr clusters.

8. **Nuance: DocValues + dynamic fields initially caused indexing pain.**
   - With **dynamic fields** (many sparse fields), DocValues caused slow indexing/segment merges because producers/consumers iterated through every document for each DocValues field even if only a few docs had a value.  
   - They cite an upstream Lucene issue **LUCENE-7253** fixed in **Lucene 7.0.0**, where iteration was improved to visit only docs with non-empty values.  
   - They mention forking Solr/Lucene for additional use-case-specific fixes and unit tests.
   - They upgraded clusters from **Solr 6.x → 7.6.0**, and later some to **8.7.0**, reporting better latency, cache hits, resiliency, and lower cost.

### Part 2 — “Mapping explosion” from dynamic fields, and a schema redesign using nested documents

1. **The persistent bottleneck: dynamic fields scaled field-count, not data.**
   - They used dynamic fields like `popularity_*` to store locality-specific values (e.g., popularity per delivery area).  
   - At Zomato’s scale, one restaurant can serve many locations, and the number of unique `popularity_{area_id}` fields can balloon. They state A/B tests can introduce additional dynamic fields (e.g., `popularity_v2_*`) and can increase field counts by **hundreds of thousands**.
   - They connect this to **field mapping explosion** (Elasticsearch defaults to a **1000 field** limit; Zomato exceeded that order of magnitude in some use cases).

2. **Why “store a map” wasn’t an option in Solr.**
   - A natural model is `popularity: { area1: 0.93, area2: 0.25, ... }`, but Solr can’t query “map keys” like `popularity.areaX` for filter/sort/aggregate out of the box.

3. **Their alternative: nested documents (parents + children) to represent high-cardinality attributes.**
   - They modeled each restaurant as a parent document, with child documents representing things like per-area popularity entries (and potentially dishes).  
   - Solr supports this by storing relationship fields such as `_root_`, `_nest_path_`, and `_nest_parent_` (they show schema definitions, including `solr.NestPathField`).
   - Net effect: replace “many dynamic fields” with “many small child docs,” avoiding unbounded unique-field growth.

4. **Query changes: Block Join Query Parser (BJQ).**
   - To query nested docs efficiently, they migrated to **Block Join Queries** so they could:
     - filter parents based on child attributes (e.g., restaurants with a popularity child for a given area), or
     - match children and return parents (e.g., dish child matches, return the parent restaurant).
   - They describe both parent-query and child-query styles using Solr’s query parser syntax.

5. **Outcome: field-count pressure went away, indexing got faster.**
   - They report that the nested-doc model slightly increased index size (more Lucene docs) but improved indexing speed by avoiding mapping explosion.

### Part 3 — SolrCloud migration, locality sharding, and availability fixes

1. **Master–slave stopped scaling due to hardware and operational limits (numbers).**
   - To keep performance, they ran slave nodes on extremely large machines: **120 GB RAM** with **~100 GB JVM heap**, which worsened **tail latency** because GC stop-the-world pauses get longer with big heaps.  
   - Cache warmups after sync got slower.  
   - They needed rapid autoscaling for lunch/dinner peaks, but it took about **~10 minutes** for a new replica to be query-ready.  
   - Master failovers required manual handling, hurting reliability/fault tolerance.

2. **They moved to SolrCloud to shard the index and scale horizontally.**
   - SolrCloud let them split indexes into shards and query across them, improving manageability for large datasets.  
   - They report improvements:
     - **~75% reduction** in per-instance CPU and memory requirements (smaller machines).  
     - improved average and tail latency,  
     - **~20%** better scale-up time due to smaller per-shard index.

3. **They aligned sharding with their business: locality-aware sharding.**
   - They implemented custom sharding so data for a locality lands in the same shard.  
   - Result: **~95% of queries** could be served by **a single shard**, reducing work and latency; only a small subset needed cross-shard queries.

4. **They “turned off distributed search” by routing directly to the right shard.**
   - Because they knew “locality → shard,” they routed queries to the specific shard and set `shards=...` and `shards.preference=local`, so a replica could answer from its local index without coordinator fan-out.  
   - They claim this reduced per-node load (“throughput on individual nodes”) by **~75%**, which reduced latency, network traffic, and cost (because fewer nodes were needed for the same traffic).

5. **A real outage taught them replica types matter.**
   - Their self-managed SolrCloud ran on **AWS spot instances** (nodes can disappear).  
   - They initially used only **NRT replicas**. During a leader-loss event plus an unlucky timing of a new replica join, leader election/recovery caused all nodes in a shard to enter recovery and stop serving reads. Traffic concentrated on one node while others downloaded **GBs** of data, creating a “download storm” that prevented the shard from becoming healthy; they ultimately cut traffic to recover.

6. **Fix: change replica mix to keep reads available.**
   - They compared replica types:
     - **NRT** (eligible for leader, has local index files that can diverge, can cause full-index downloads on leader changes)  
     - **TLOG** (eligible for leader, keeps a transaction log and syncs incrementally so index files match leader)  
     - **PULL** (not eligible for leader, pulls incrementals; can serve reads even during leader election)  
   - They chose **TLOG + PULL**: accept some delay in reflecting updates, but keep the cluster **highly available for reads** and avoid full-index download storms.

7. **Extra: faster scaling via seeding from S3 (numbers).**
   - To avoid many replicas simultaneously downloading full indexes from the leader, they built a custom solution:
     1) periodically snapshot index data to **AWS S3**,  
     2) new replicas download the latest snapshot from S3 first,  
     3) then apply only incremental changes from the leader.  
   - They state this lets them scale **hundreds of replicas** at the same time and also enables **point-in-time recovery** for an individual shard (restore from seed data + increments).

Their closing message is “only the paranoid survive”: scaling search is a sequence of bottlenecks where each fix shifts pressure elsewhere (memory → schema → architecture → failure recovery).

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Zomato | The platform whose search clusters are being scaled in the series. |
| Apache Solr | A distributed search server built on Lucene; Zomato’s primary search engine in this series. |
| Apache Lucene | The underlying search library providing indexes, queries, and low-level storage primitives. |
| Solr-Lucene | Shorthand used by Zomato for their Solr + Lucene stack. |
| Search queries/day (100M+) | The scale driver: the series states 100+ million daily search queries. |
| Node | A single Solr server instance in a cluster. |
| Cluster | A group of Solr nodes working together to serve queries and indexing. |
| Master–Slave | Architecture where one master handles writes/indexing and slaves replicate and serve reads. |
| Indexing (writes) | Ingesting/updating documents into Solr, creating segments and index files. |
| Query serving (reads) | Handling user searches by querying the index and returning results. |
| Load balancer | Component routing read traffic across slave nodes. |
| JVM | Java Virtual Machine; Solr runs in a JVM process. |
| Heap | JVM-managed memory where Java objects live; too much usage can trigger GC or OOM. |
| Old Gen | Heap region holding long-lived objects; pressure here can lead to long GC pauses or OOM. |
| Garbage collection (GC) | JVM process reclaiming memory; large heaps can increase stop-the-world pause times. |
| OOM (out of memory) | Failure where the JVM can’t allocate more heap and the process is killed. |
| Solr caches | In-memory caches Solr uses to speed queries; can be a major source of heap growth. |
| FieldCache | Solr/Lucene structure that builds a docID→value “column” at query time for sorting/faceting. |
| Uninversion | Building a column-oriented view from an inverted index at query time (FieldCache behavior). |
| Faceting | Aggregation-style queries (counts by field values) common in search/filter UIs. |
| Sorting / grouping | Query operations that need fast docID→field-value access, often driving FieldCache growth. |
| Auto-warming | Pre-populating caches after a new searcher/index version is opened to reduce cold-start latency. |
| Mock document | A synthetic doc Zomato indexed periodically to force index-version changes and cache purges. |
| Throughput | How many queries a node/cluster can serve per second; Part 1 reports ~10× per node gain. |
| DocValues | Lucene’s index-time columnar storage for fields, used for efficient sorting/faceting. |
| Column-oriented storage | Data stored “by field” rather than “by document,” enabling fast aggregations/sorts. |
| Index time vs query time | Shift work earlier (during indexing) to reduce per-query overhead and tail latency. |
| `docValues="true"` | Solr schema setting to enable DocValues on a field. |
| `MMapDirectory` | Lucene directory implementation that memory-maps index files and relies on OS paging. |
| OS page cache | OS-managed cache for file-backed data; DocValues can live here instead of JVM heap. |
| Load testing | Stress-testing in production-like conditions; used to validate the reported 10× improvement. |
| Dynamic fields | Solr schema pattern like `popularity_*` that creates many fields without enumerating them. |
| Cardinality | Number of distinct values/keys (e.g., many delivery areas) that can drive schema explosion. |
| Mapping explosion | Unbounded growth in field definitions; called out by comparing to Elasticsearch’s defaults. |
| Elasticsearch field limit (1000) | Elasticsearch default cap on total mapped fields; used as a reference point in Part 1. |
| Nested documents | Solr abstraction modeling parent/child docs within one logical entity (restaurant + children). |
| Parent / child document | Relationship where one “root” entity (restaurant) owns many sub-entities (popularity entries). |
| `_root_` | Solr field containing the root document ID for all docs in a nested hierarchy. |
| `_nest_path_` | Solr field storing the path within the nested hierarchy (non-root docs). |
| `_nest_parent_` | Solr field storing a document’s immediate parent ID. |
| `solr.NestPathField` | Solr field type used to encode nested-document paths. |
| Block Join Queries (BJQ) | Query approach for nested docs: match parents via children or vice versa. |
| `{!parent which=...}` | Solr parent-query syntax: match children, return parents satisfying a condition. |
| `{!child of=...}` | Solr child-query syntax: match parents, return children under those parents. |
| Join at query time | Alternative approach (runtime joins) that nested docs avoid by storing relationships in-index. |
| SolrCloud | Solr mode with sharding/replication coordinated by ZooKeeper; replaces master–slave. |
| Shard | Horizontal partition of a Solr collection; each shard covers a slice of the index. |
| Distributed search | Coordinated querying across multiple shards; Zomato later routes directly to target shard. |
| Locality sharding | Custom sharding so a geographic locality’s data is placed in the same shard. |
| `shards` / `shards.preference=local` | Solr request params to target a shard and prefer local replica execution. |
| Tail latency | High-percentile latency; worsened by big heaps and cold-cache events. |
| Spot instances | AWS instances that can be reclaimed at any time; contributed to leader-loss scenarios. |
| ZooKeeper | Coordination system SolrCloud uses for metadata, leader election, and cluster state. |
| Znode | ZooKeeper node entry; used in leader election ordering (monotonically increasing IDs). |
| Leader election | Process to choose the shard leader for writes; can trigger recovery and temporary unavailability. |
| Recovery mode | State where replicas sync index data and stop serving reads until consistent. |
| Replica types (NRT/TLOG/PULL) | SolrCloud replica roles with different update/leadership behaviors. |
| NRT replica | “Near real-time” replica eligible for leader; can cause full index downloads on leader changes. |
| TLOG replica | Replica that keeps a transaction log and syncs incrementally; eligible for leader. |
| PULL replica | Read-only-ish replica that pulls index updates; not eligible for leader, can serve reads during elections. |
| Transaction log (tlog) | Log where updates are recorded; key to TLOG/NRT replication behavior. |
| S3 snapshot seeding | Zomato’s custom approach: seed replicas from S3 snapshots, then apply incremental changes. |
| AWS S3 | Object storage used to store periodic index snapshots for fast replica bootstrap and recovery. |
| DataDir | Solr configuration pointing to where index data lives; used when bootstrapping from snapshots. |
| Point-in-time recovery | Restoring a shard to a known snapshot state, then replaying increments to recover quickly. |
| RCA | Root Cause Analysis; the process used after the shard outage to decide architecture changes. |

## TL;DR (5 bullets max)

- **📄 (Part 1)** Zomato hit Solr JVM **OOMs** because Solr’s on-heap **FieldCache / uninversion** grew without a hard cap when sorting/faceting over many (often dynamic) fields; **DocValues** shifted that workload to index-time columnar storage and **OS page cache**, yielding **~10× throughput** and large cost reduction.
- **📄 (Part 2)** Dynamic fields were causing a **field mapping explosion**; Zomato redesigned the schema using **nested documents** and migrated query patterns to **Block Join Queries** to preserve “per-locality” properties (e.g., popularity per delivery area) without unbounded field growth.
- **📄 (Part 3)** Master–slave replication stopped scaling (huge nodes, GC tail latency, slow warmup, slow scale-out, manual failover). Moving to **SolrCloud** + **custom locality sharding** made **~95% of queries single-shard**, improving tail latency and instance sizing.
- **📄 (Part 3)** A shard outage triggered by spot instance loss + all-NRT replicas led to a redesign: **TLOG + PULL replicas** to keep reads available during leader election and reduce “full index download” storms.
- **🧠** The core pattern: **avoid building query-time per-document columns on heap** (FieldCache) and **avoid schema patterns that grow unbounded with cardinality** (dynamic fields). Push work to **index time**, constrain cardinality, and design shard/replica behavior for failure.

## 1. Prerequisites — concepts you need first

- **Lucene inverted index**: Maps `term -> postings list (docIDs, positions)`. Great for “find docs containing X”, not great for “give me the value of field F for docID D”.
- **Sorting/faceting/grouping**: Needs a fast “docID -> value” lookup for a field across many docs; that is basically a **column store** view.
- **JVM heap / GC / Old Gen**: Java objects live on heap; long-lived objects move to Old Gen. If Old Gen fills and GC can’t reclaim, you get long stop-the-world pauses or OOM.
- **DocValues**: Lucene’s column-oriented storage for fields, built at index time. Used for sorting/faceting/grouping efficiently.
- **Memory-mapped IO (mmap)**: Maps a file into virtual memory so the OS pages in/out data; memory pressure shows up in OS page cache rather than JVM heap.
- **Dynamic fields (Solr)**: Schema pattern like `popularity_*` that lets you create many fields without explicitly defining each.
- **SolrCloud / ZooKeeper**: SolrCloud uses ZooKeeper for cluster metadata, leader election, and configuration distribution.
- **Shards / replicas**: A collection is split into shards (horizontal partition). Each shard has replicas (redundancy + read scaling). One replica is the leader for writes.

## 2. The problem

### Context and requirements

- **📄 (Part 1)** Zomato’s search system powers **100+ million search queries/day** and supports use cases like restaurant search, cuisine search, sorting/grouping, and other relevance features.
- **📄 (Part 1)** They run (at least some) clusters in **master–slave** mode: master handles indexing; slaves periodically sync and serve query traffic behind a load balancer.

### Previous architecture and why it broke

- **📄 (Part 1)** One Solr node couldn’t handle growing traffic; scaling up triggered frequent **OOM kills**.
- **📄 (Part 1)** Tweaking JVM settings didn’t fix it; heap analysis showed Solr caches were the root cause, especially **FieldCache** which “cannot be configured to limit its maximum size or count in general”.
- **📄 (Part 2)** Schema relied heavily on **dynamic fields** to encode localized attributes (example: `popularity_{area_id}`), which caused an effectively unbounded number of unique fields (“mapping explosion”) and made indexing/querying increasingly expensive.
- **📄 (Part 3)** Master–slave hit infrastructure bottlenecks: very large nodes (e.g., 120GB RAM, ~100GB heap), worse tail latency from GC pauses, slow cache warmup after sync, slow scale-out (~10 minutes until a new replica is query-ready), and manual failover.

### Why the new solution is necessary

- **🧠** At scale, “query-time derived structures on heap” + “unbounded schema cardinality” create two bad curves:
  - Heap usage grows with **(unique fields used in sort/facet/group) × (segments)** and is sticky for the lifetime of the searcher.
  - Schema growth (dynamic fields) increases **per-segment metadata**, indexing costs, and query-time overhead.
  - Operationally, monolithic indexes force large heaps → longer GC pauses and slower warmups; scaling becomes slow and failure-prone.

## 3. The solution at a glance

```mermaid
flowchart TD
  U["User (app/web)"] --> LB["Search LB"]
  LB --> Q["Solr query replicas (SolrCloud)"]
  W["Indexing pipeline"] --> L["Shard leader (SolrCloud)"]
  L --> T["TLOG replicas"]
  L --> P["PULL replicas (query-serving)"]
  Q -->|reads local shard| IDX["Lucene index + DocValues (mmap)"]
  Q -->|uses relationships| BJQ["Block Join Queries (nested docs)"]
  ZK["ZooKeeper"] --- Q
  ZK --- L
```

- **📄 (Part 1)** Replace FieldCache-heavy patterns with **DocValues** for sort/facet/group fields to avoid heap blowups.
- **📄 (Part 2)** Replace unbounded dynamic fields with **nested documents** + **block-join query paradigm**.
- **📄 (Part 3)** Replace master–slave with **SolrCloud** and apply **custom sharding** so most queries hit only one shard; adopt replica types (TLOG/PULL) to make reads resilient during leader elections; add **S3-based index seeding** for fast scale-out.

## 4. How it works — step by step

### Running example (we’ll trace this end-to-end)

We’ll trace a search request:

- **User intent**: “sushi”
- **User locality**: `area=Gurugram_GolfCourse` (a delivery/serving area)
- **Desired ranking**: prefer restaurants that (a) serve sushi dishes, (b) have higher popularity in this area, (c) meet other filters (open now, cuisine tags, etc.)

We’ll use three schema generations:

- **Schema A (old)**: dynamic fields: `popularity_{area_id}`  
- **Schema B (new)**: nested docs: restaurant parent + popularity child docs  
- **Architecture C (new)**: SolrCloud + locality sharding so “most searches stay on one shard”

### 4.1 Query path before fixes (why it OOMs)

1. **📄 (Part 1)** User hits a slave/query node.
2. **📄 (Part 1)** Query asks for sorting/grouping/faceting on fields that are **not stored as DocValues**.
3. **🧠** Lucene/Solr must build a **docID → fieldValue** view by “un-inverting” the inverted index into an on-heap structure (FieldCache / uninverted cache).
4. **📄 (Part 1)** With many unique (often dynamic) fields used in aggregations, the cache grows until heap pressure becomes unrecoverable → **Old Gen GC can’t reclaim** → OOM kill.
5. **📄 (Part 1)** When slaves sync from master (new searcher opens), caches may be purged and then rebuilt at query time, causing latency spikes and CPU cost.

### 4.2 Fix 1: DocValues (index-time columnar storage)

1. **📄 (Part 1)** Enable `docValues="true"` for sort/facet/group fields.
2. **🧠 (Solr docs)** DocValues store column-oriented values at index time and are more efficient for sorting/faceting/grouping than building an on-heap cache at query time.
3. **🧠** At query time, Solr reads DocValues via Lucene, often through **mmap** (e.g., `MMapDirectory`), so hot pages live in **OS page cache** rather than consuming JVM heap objects.
4. **📄 (Part 1)** Result: **~10× throughput per slave** and large cost reduction (the blog reports ~80% cost reduction for some clusters).

### 4.3 Fix 2: Nested documents + block join queries (schema without explosion)

1. **📄 (Part 2)** Old model used dynamic fields like `popularity_area123 = 0.93`. This explodes unique field count as areas × restaurants × experiments grow.
2. **📄 (Part 2)** New model represents area popularity as **child documents** under a restaurant:
   - Parent: `restaurant` doc
   - Children: `popularity` docs (one per area), `dish` docs, etc.
3. **🧠 (Solr docs)** Solr nested docs require `_root_` (indexed) and optionally `_nest_path_` / `_nest_parent_` so Solr can reconstruct hierarchies and query them.
4. **📄 (Part 2)** Queries migrate to **Block Join Query (BJQ)** so you can “match child, return parent” or “match parent, return children”.

### 4.4 Fix 3: SolrCloud + locality sharding + replica strategy

1. **📄 (Part 3)** Split the index into **shards** so each shard index is smaller, enabling smaller heaps, faster warmup, and better tail latency.
2. **📄 (Part 3)** Implement **custom sharding aligned with hyperlocal behavior** so ~95% of queries can be served by a single shard.
3. **🧠 (Solr docs)** If you can route queries to the right shard, you can limit distributed fan-out using `shards=...` (and optionally bias replica selection with `shards.preference`).
4. **📄 (Part 3)** After an outage incident with all-NRT replicas, switch to **TLOG + PULL replicas** and add **S3 snapshot seeding** to scale many replicas without crushing the leader.

### Sequence diagram (end-to-end after migration)

```mermaid
sequenceDiagram
  participant App as App/Web
  participant LB as Search LB
  participant Router as Routing layer
  participant Solr as Solr query node
  participant Shard as Target shard replica
  participant ZK as ZooKeeper

  App->>LB: GET /search?q=sushi&area=Gurugram_GolfCourse
  LB->>Router: forward request
  Router->>ZK: lookup shard for area
  ZK-->>Router: shard=shard7
  Router->>Solr: q=...&shards=shard7&shards.preference=replica.location:local
  Solr->>Shard: distributed query (single shard)
  Shard-->>Solr: top N restaurants (DocValues + BJQ)
  Solr-->>App: results
```

## 5. Deep dive — internals

### 5.1 FieldCache / uninversion vs DocValues (why OOM happened)

- **📄 (Part 1)** Zomato saw heap shrink back after syncing from master, implicating “per-searcher” structures; analysis pointed to cache growth, especially FieldCache.

**What Solr needs for sorting/faceting (intuition)**

- **🧠** The inverted index answers: “which docs contain value V?”
- Sorting/faceting/grouping often needs: “for doc D, what is its value of field F?”
- If you don’t have an index-time column store (DocValues), you must build that mapping at query time by scanning postings and “un-inverting” the field.

**Why this becomes sticky heap**

- **🧠** The uninverted/FieldCache structures are built per segment for a given searcher and kept around to make subsequent queries fast. They are not short-lived objects that GC can easily reclaim.
- When you open a new searcher (new commit / replication sync), you can end up rebuilding these caches.

**DocValues moves the memory pressure**

- **🧠 (Solr docs)** DocValues are “column-oriented fields with a document-to-value mapping built at index time”, intended to relieve memory requirements of FieldCache and speed up sorting/faceting/grouping.
- **🧠** With DocValues, the “doc → value” data is stored in Lucene files and typically accessed via **mmap**, letting the OS manage caching/eviction. Heap stays smaller; GC improves.

**Concrete micro-example**

Suppose 3 docs, field `rating`:

```text
Docs (stored fields):
  doc0: rating=4.0
  doc1: rating=4.5
  doc2: rating=3.8

Need to sort by rating descending.

Without DocValues:
  build array rating[docID] in heap: [4.0, 4.5, 3.8]
  keep it per segment/searcher

With DocValues:
  rating column already stored in DocValues at index time
  at query time, read docValues(docID) via mmap / OS page cache
```

**Tradeoff (important in real systems)**

- **🧠** DocValues increase index size and indexing work (index-time column build) but save heap and stabilize latency under load. For high-traffic systems, “disk is cheaper than heap”.

### 5.2 Dynamic fields → mapping explosion (why it’s fundamentally unbounded)

- **📄 (Part 2)** Example: storing per-area popularity as `popularity_{area_id}`.
- **📄 (Part 2)** A/B tests create new dimensions (`popularity_v2_*`) and can add “hundreds of thousands” of new unique fields.
- **🧠 (Elastic docs)** Elasticsearch defaults `index.mapping.total_fields.limit = 1000` to prevent “mapping explosion” because large field counts cause memory pressure and slower searches. Solr dynamic fields can bypass an equivalent hard cap unless you impose your own discipline.

**Why it hurts even if most docs don’t have most fields**

- **🧠** A field is still a field: schema metadata, per-field structures, and (if you query/sort/facet on it) per-field caches or DocValues. High unique-field counts multiply overhead even if individual docs are sparse.

### 5.3 Nested documents in Solr (what they really are)

- **📄 (Part 2)** Zomato notes nested docs are “NOT a construct at the Lucene level”; Solr abstracts it.
- **🧠** Under the hood, nested docs are stored as separate Lucene documents, typically indexed in a contiguous block (parent + children). Relationships are encoded via helper fields.

**Required/typical fields**

- **🧠 (Solr docs)** `_root_` is required and indexed; Solr populates it on all docs in the hierarchy with the root doc’s `id`.
- **🧠 (Solr docs)** `_nest_path_` (NestPathField) is recommended to preserve hierarchical paths for querying and the `[child]` transformer.
- **🧠 (Solr docs)** `_nest_parent_` can be stored/indexed to record immediate parent IDs.

**Schema B for our running example**

```json
{
  "id": "res1",
  "entity": "restaurant",
  "name": "Dynamic Pizza Store",
  "location": "89.998900, 28.8389300",
  "popularity": [
    {"id": "res1_areaGGC", "entity": "popularity", "area": "Gurugram_GolfCourse", "value": 0.93},
    {"id": "res1_areaOld", "entity": "popularity", "area": "Old_Gurugram", "value": 0.25}
  ],
  "dishes": [
    {"id": "res1_dish_sushi", "entity": "dish", "name": "Sushi", "veg": false}
  ]
}
```

**Important nuance**

- **🧠 (Solr docs)** Because all children are still “documents”, a field name can only be configured one way globally. This often forces you to avoid `required=true` for fields that don’t exist across all doc types.

### 5.4 Block Join Query (BJQ) patterns (how you query nested docs)

- **📄 (Part 2)** Zomato migrated “most use cases” to BJQ to query the new structure.

**Two canonical patterns**

- **🧠 (Solr docs)** `{!parent ...}<childQuery>`: match children, return parents  
- **🧠 (Solr docs)** `{!child ...}<parentQuery>`: match parents, return descendants

**Worked query (match popularity child, return restaurant parent)**

Goal: “restaurants that have popularity value > 0.8 for area `Gurugram_GolfCourse`”.

- **🧠** You’d match child docs where `entity:popularity AND area:Gurugram_GolfCourse AND value:[0.8 TO *]` and use `{!parent}` to return the restaurant root.

The exact parameterization depends on your parent identification strategy (`parentPath` vs `which`/blockMask). From Solr’s docs, `parentPath="/"` is recommended when `_nest_path_` is set up.

### 5.5 SolrCloud routing + “turning off distributed search”

- **📄 (Part 3)** Zomato ensured they “always knew which locality’s data was present in which shard”, then directed requests to that shard to query locally.

**How Solr normally queries in SolrCloud**

- **🧠** If you query a collection without specifying `shards`, Solr will typically fan out across all shards and merge results.

**How you limit fan-out**

- **🧠 (Solr docs)** You can restrict the shards queried via `shards=shard1` (or a list), which makes your query effectively single-shard if routing is correct.
- **🧠 (Solr docs)** You can bias replica selection using `shards.preference=replica.location:local` to avoid moving large result payloads across the network when a local replica exists.

**How you make routing deterministic**

- **🧠 (Solr docs)** Solr’s `compositeId` router supports co-locating documents by a route prefix (e.g., `areaKey!docId`) and querying that prefix with `_route_` to hit only the relevant shards.
- **💭 Assumption / hypothetical:** Zomato likely implemented a “locality → shard” mapping outside Solr (or via `_route_`) and injected `shards=...` (or route keys) at query time. The blog doesn’t specify the exact router implementation, only that they “knew which shard contains which locality’s data”.

### 5.6 Replica types (NRT/TLOG/PULL) and the outage mechanism

- **📄 (Part 3)** They ran on **spot instances**; a leader got reclaimed; a new replica had the newest index; other replicas went into recovery; traffic concentrated on the new leader while followers downloaded GBs → shard couldn’t become healthy until they cut traffic.

**Replica types (authoritative behavior)**

- **🧠 (Solr docs)**
  - **NRT**: has transaction log and indexes locally; leader-eligible; supports near-real-time behavior (soft commits).
  - **TLOG**: keeps transaction log but doesn’t index locally; periodically replicates index from leader; leader-eligible (replays tlog on promotion).
  - **PULL**: doesn’t keep tlog and doesn’t index updates; only replicates index; **not leader-eligible**.

**Why TLOG + PULL helps their failure case**

- **🧠** PULL replicas can continue serving reads even if leaders/TLOG replicas are in election/recovery (serving possibly stale data), improving availability.
- **🧠** If replicas mostly share the same index files via replication, leader changes avoid “throw away and re-download the whole index” storms (less disk IO and network).
- **📄 (Part 3)** Zomato accepted losing true near-real-time search in exchange for higher availability and easier scaling.

### 5.7 S3 snapshot seeding (scale-out without crushing the leader)

- **📄 (Part 3)** Their custom solution:
  1. Periodically snapshot index → store in S3.
  2. New node downloads latest snapshot from S3.
  3. Set replica `dataDir` to seeded index path.
  4. Replica downloads only incremental changes from leader.

**Why this works**

- **🧠** In a “many replicas spin up at once” scenario, having all replicas fetch full index from the leader makes the leader a bandwidth bottleneck. Seeding from object storage turns the leader into an “incremental updates” source only.
- **📄 (Part 3)** They also gained “restore a specific shard” behavior (point-in-time recovery style) by restoring a shard snapshot and catching up incrementally.

## 6. Scaling & performance math

### 6.1 Search QPS (what 100M/day means)

- **📄 (Part 1)** \(100\,000\,000\) queries/day.

Average QPS:

\[
\frac{100{,}000{,}000}{86{,}400} \approx 1{,}157\ \text{queries/sec}
\]

- **💭 Assumption / hypothetical:** Consumer apps have strong diurnal peaks. If peak is \(5\times\) average, peak QPS \(\approx 5{,}800\). If peak is \(10\times\), peak QPS \(\approx 11{,}600\).

### 6.2 Why heap-based caches collapse at scale

- **🧠** Very roughly, uninversion/FieldCache memory grows with:

\[
\text{memory} \approx \sum_{\text{segments}} \sum_{\text{queried fields}} (\text{docs in segment}) \times (\text{bytes/value + overhead})
\]

Dynamic fields inflate “queried fields” (and metadata) in unpredictable ways. Even if you clear caches periodically, rebuilding them under peak load costs CPU and latency, and the heap stays fragile.

### 6.3 Why SolrCloud improves tail latency

- **📄 (Part 3)** Large heaps led to poor tail latency due to longer stop-the-world GC.
- **🧠** Sharding reduces per-node index size → smaller heaps (or less heap pressure) → faster searcher warmup and less costly GC. Also, if 95% queries are single-shard, you avoid cross-shard fan-out and merge costs for most traffic.

## 7. Design decisions & alternatives

### 7.1 DocValues vs “just add more heap”

- **DocValues (chosen)**  
  - **Pros**: stable heap, better throughput, OS manages caching, avoids “build column at query time”.  
  - **Cons**: larger index, higher indexing cost; must reindex when enabling.
- **More heap**  
  - **Pros**: quick mitigation.  
  - **Cons**: worse GC tail latency, higher cost; doesn’t fix unbounded growth.

### 7.2 Dynamic fields vs nested documents vs “flattened” map-like fields

- **Dynamic fields**  
  - **Pros**: very convenient schema evolution.  
  - **Cons**: unbounded field counts → mapping explosion.
- **Nested documents (chosen)**  
  - **Pros**: bounded schema, preserves per-entity locality attributes without creating fields.  
  - **Cons**: more Lucene documents; more complex queries (BJQ); some schema constraints.
- **Alternative (not available in Solr out-of-box)**  
  - **📄 (Part 2)** Treat popularity as a `Map` and query `popularity.areaX` — Solr doesn’t natively support efficient filter+sort over such a structure.
- **If you were using Elasticsearch**  
  - **🧠 (Elastic docs)** Consider `flattened` or ignoring dynamic fields past limit to prevent explosions—tradeoffs in queryability.

### 7.3 Replica types: NRT vs TLOG vs PULL

- **All NRT**: best when you truly need near-real-time search and can tolerate recovery storms.
- **TLOG + PULL (chosen)**: favors read availability and cheaper scale-out at the cost of update freshness.

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention / mitigation |
|---|---|---|---|---|
| **📄 (Part 1) JVM OOM on query nodes** | Host OOM kills, JVM heap dashboards, GC “Old Gen” pressure | Query downtime / brownouts | Restart node, reduce traffic, purge caches | **DocValues**, limit dynamic field usage, tune query patterns, control caches |
| **📄 (Part 1) Cache purge after slave sync** | Latency spikes after replication, CPU spikes | Worse tail latency, lower throughput | Warm caches, slow down sync frequency | Avoid frequent full syncs; shard index (SolrCloud); pre-warm carefully |
| **📄 (Part 3) Leader spot reclaim + recovery storm** | Shard “no healthy hosts”, replica recovery state, network saturation | Shard downtime (especially if routing requires that shard) | Temporarily cut traffic; wait for recovery | Prefer replica mixes that serve reads during election (PULL); reduce full index copies; seed from S3 |
| **ZooKeeper issues** | ZK latency / session expirations | Cluster coordination failures; leader election flaps | Restart/repair ZK ensemble | Run healthy ZK ensemble; monitor ZK; isolate from noisy neighbors |
| **Hot shard due to locality imbalance** | Shard CPU/QPS skew, query latency | Tail latency, cost increase | Rebalance or split shard | Choose shard keys carefully; allow re-sharding / split-shard operations |
| **Index seeding snapshot stale/corrupt** | Replica fails to start, checksum errors | Slow scale-out; recovery loops | Re-seed from a newer snapshot; fall back to leader replication | Verify snapshots; version/metadata; canary restore |

## 9. Critical evaluation

- **Strengths**
  - **📄** Pragmatic progression: quick mitigation (DocValues) → schema redesign (nested docs) → architecture migration (SolrCloud) → operational hardening (replica types + seeding).
  - **🧠** Aligning shard strategy with business locality is powerful: makes the common case fast and cheap.
- **Weaknesses / hidden assumptions**
  - **📄/🧠** “95% single-shard queries” depends on good locality routing and user behavior. If cross-locality queries rise, fan-out returns.
  - **🧠** Nested docs increase document count; some queries become more complex and can be harder to optimize.
  - **📄** Accepting delayed update visibility (TLOG + PULL) is a product tradeoff; not all apps can do it.
- **Improvements to consider (general patterns)**
  - **🧠** Automate shard health-aware routing: if a shard is unhealthy, degrade gracefully (e.g., fallback shards, partial results) rather than hard outage.
  - **🧠** Build “field cardinality budgets” + schema linting so new dynamic-field-like patterns can’t slip back in.
  - **🧠** Continuous load testing with cache-warm/cold-start scenarios; tail latency driven by these transitions.

## 10. Interview angle (Staff / Principal)

### How to present this design in an interview

Tell it as a scaling story with crisp tradeoffs:

1. **Problem**: OOM + tail latency + cost at 100M+ queries/day due to heap-based query-time caches and unbounded schema growth.
2. **Constraints**: Must keep relevance features (sort/facet/group), handle peaks, keep infra costs sane, and reduce operational risk.
3. **Actions**:
   - Move sort/facet/group to **DocValues** (index-time columnar) to stabilize heap.
   - Replace dynamic-field explosion with **nested docs + BJQ**.
   - Migrate to **SolrCloud** and route by locality to reduce fan-out.
   - Adjust replica types and bootstrap process for failure and fast scale-out.
4. **Results**: Higher throughput, lower cost, improved tail latency, better availability posture.

### Follow-up questions (with model answers)

- **Q: Why did FieldCache cause OOM? Why doesn’t GC save you?**  
  **A:** Sorting/faceting need a doc→value column. Without DocValues, Solr builds and holds that mapping on heap per segment/searcher. It’s long-lived and grows with field count/segments, so Old Gen fills and GC can’t reclaim.

- **Q: Why are dynamic fields dangerous?**  
  **A:** They turn high-cardinality keys (area IDs, experiment versions) into schema fields. Field count becomes unbounded → metadata blowup + caches/indexing overhead. You want data cardinality to live in rows, not schema.

- **Q: What’s the tradeoff of nested docs?**  
  **A:** More Lucene docs and more complex queries (block-join), but bounded schema and better long-term evolvability. It’s often the right trade when you need “per-entity repeated attributes” without dynamic fields.

- **Q: When would you choose NRT replicas anyway?**  
  **A:** When update freshness is critical (soft commits) and you can tolerate more recovery cost/complexity; otherwise TLOG/PULL can yield better read availability under failures.

## 11. Key insights & reusable patterns

- **Push columnar views to index time** (DocValues) instead of building them under load.
- **Constrain schema cardinality**; don’t encode “unbounded keys” as fields.
- **Use sharding aligned to request locality** to make the common case single-shard.
- **Design for recovery storms**: many nodes failing/spinning up simultaneously is the hard case.
- **Accept explicit product tradeoffs** (freshness vs availability/cost) and encode them into replica strategy.

## 12. Common misconceptions

- **“OOM means you just need more heap.”**  
  Heap increases can worsen tail latency (GC) and delay the real fix (moving work off-heap / index-time).

- **“Dynamic fields are only a schema convenience.”**  
  They’re also an operational hazard when driven by high-cardinality dimensions.

- **“Nested docs are a Lucene primitive.”**  
  They’re a Solr abstraction layered on Lucene documents plus relationship fields and block indexing semantics.

## 13. Revision cheat sheet

- **FieldCache/uninversion**: query-time build of doc→value mapping on heap → OOM risk.  
- **DocValues**: index-time column store; faster sort/facet/group; uses OS cache via mmap.  
- **Dynamic-field explosion**: high-cardinality dimensions become unique fields → unbounded growth.  
- **Nested docs + BJQ**: model repeated attributes as child docs; query via `{!parent}` / `{!child}`.  
- **SolrCloud**: shards + replicas; ZooKeeper for coordination; route to avoid fan-out.  
- **Replica types**: NRT (fresh) vs TLOG (cheaper replication) vs PULL (read-serving during elections).  
- **Index seeding**: seed from object store to avoid leader bandwidth bottlenecks at scale-out.

## 14. Self-test questions

<details><summary>Answer</summary>

**1) Why does sorting require DocValues (or a FieldCache-like structure)?**  
Sorting needs a fast mapping from docID to the sort key value; the inverted index is term→docs, so you need the “uninverted” direction.

**2) What’s the root cause of schema “mapping explosion” with dynamic fields?**  
You are using “schema fields” to represent “data values” from an unbounded domain; the schema grows with data cardinality.

**3) Why does sharding often help tail latency?**  
Smaller per-shard indexes mean less heap pressure, faster warmups, and less work per query; if you also avoid cross-shard fan-out you remove merge overhead and network variance.

**4) What’s the availability benefit of PULL replicas?**  
They can keep serving reads while leaders/TLOG replicas participate in leader election or recovery, at the cost of freshness.

</details>

## References

- Zomato Engineering — Part 1: Solr OOM, FieldCache, DocValues: `https://www.zomato.com/blog/explained-how-zomato-handles-100-million-daily-search-queries-p1/`  
- Zomato Engineering — Part 2: Dynamic fields, nested docs, BJQ: `https://www.zomato.com/blog/explained-how-we-handle-100million-daily-search-queries-pt2/`  
- Zomato Engineering — Part 3: SolrCloud, sharding, replica types, outage + S3 seeding: `https://www.zomato.com/blog/explained-how-zomato-handles-100-million-daily-search-queries-part-three/`  
- Solr Reference Guide — DocValues: `https://solr.apache.org/guide/solr/latest/indexing-guide/docvalues.html`  
- Solr Reference Guide — Indexing nested documents: `https://solr.apache.org/guide/solr/latest/indexing-guide/indexing-nested-documents.html`  
- Solr Reference Guide — Block join query parser: `https://solr.apache.org/guide/solr/latest/query-guide/block-join-query-parser.html`  
- Solr Reference Guide — SolrCloud shards and replica types: `https://solr.apache.org/guide/solr/latest/deployment-guide/solrcloud-shards-indexing.html`  
- Solr Reference Guide — Distributed requests (`shards`, `shards.preference`): `https://solr.apache.org/guide/solr/latest/deployment-guide/solrcloud-distributed-requests.html`  
- Solr API — LeaderElector (ZooKeeper ephemeral sequential znodes): `https://solr.apache.org/api/core/org/apache/solr/cloud/LeaderElector.html`  
- Elasticsearch docs — Mapping limit settings (field limit default 1000): `https://www.elastic.co/docs/reference/elasticsearch/index-settings/mapping-limit`

